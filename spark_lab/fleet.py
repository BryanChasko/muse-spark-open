"""fleet runner: bounded parallel tasks with a token budget and resume.

same shape as ergo_lab.fleet: load_tasks validates ids, run_task retries with
the budget checked before every attempt, every attempt lands in
api_usage/<task>.jsonl, usable replies land in out/<task>.json, and audit
proves every task has exactly one good result. usage rows use the ledger
vocabulary (inputTokens/outputTokens); serving replies are normalized here.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from spark_lab import serving
from spark_lab.runlog import redact

ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")
TRUNCATED_REASONS = ("max_tokens", "length")


class BudgetExceeded(RuntimeError):
    pass


class OutputTruncated(RuntimeError):
    pass


class Budget:
    def __init__(self, max_total_tokens: int):
        self.max_total_tokens = max_total_tokens
        self.total_tokens = 0
        self._known = False
        self._lock = threading.Lock()

    def total(self) -> int | None:
        """tokens spent, or None when no reply reported any usage"""
        return self.total_tokens if self._known else None

    def check(self) -> None:
        if self.max_total_tokens <= 0:
            return
        with self._lock:
            if self.total_tokens >= self.max_total_tokens:
                raise BudgetExceeded(
                    f"token budget reached: {self.total_tokens}/{self.max_total_tokens}"
                )

    def add(self, usage: dict[str, Any] | None) -> None:
        usage = usage or {}
        with self._lock:
            for key in ("inputTokens", "outputTokens"):
                value = usage.get(key)
                if value is not None:
                    self.total_tokens += int(value)
                    self._known = True


def load_tasks(path: Path) -> list[dict[str, str]]:
    tasks: list[dict[str, str]] = []
    seen: set[str] = set()
    for line_number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        task = json.loads(line)
        task_id = task.get("id", "")
        prompt = task.get("prompt", "")
        if not ID_PATTERN.fullmatch(task_id):
            raise ValueError(f"{path}:{line_number}: unsafe or empty task id")
        if task_id in seen:
            raise ValueError(f"{path}:{line_number}: duplicate task id {task_id}")
        if not prompt.strip():
            raise ValueError(f"{path}:{line_number}: empty prompt")
        seen.add(task_id)
        tasks.append({"id": task_id, "prompt": prompt})
    if not tasks:
        raise ValueError(f"{path}: no tasks")
    return tasks


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(redact(json.dumps(record, sort_keys=True)) + "\n")


def write_json(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(redact(json.dumps(record, indent=2, sort_keys=True) + "\n"))
    temporary.replace(path)


def default_invoke(prompt: str, *, model: str, max_tokens: int) -> serving.Reply:
    """one serving call for a fleet task. live network; tests inject a fake."""
    return serving.invoke(
        [{"role": "user", "content": prompt}],
        endpoint=serving.resolve_endpoint(),
        model=model,
        max_tokens=max_tokens,
    )


def normalize_usage(reply: serving.Reply) -> dict[str, Any]:
    """serving usage (prompt_tokens/completion_tokens) into ledger vocabulary.

    missing counts stay None: unknown is null, never zero.
    """
    usage = reply.usage or {}
    raw_in = usage.get("prompt_tokens")
    raw_out = usage.get("completion_tokens")
    return {
        "inputTokens": int(raw_in) if raw_in is not None else None,
        "outputTokens": int(raw_out) if raw_out is not None else None,
    }


def run_task(
    task: dict[str, str],
    *,
    out_dir: Path,
    model: str,
    max_tokens: int,
    budget: Budget,
    invoke: Callable[..., serving.Reply] = default_invoke,
    sleep: Callable[[float], None] = time.sleep,
    attempts: int = 8,
) -> dict[str, Any]:
    task_id = task["id"]
    result_path = out_dir / "out" / f"{task_id}.json"
    usage_path = out_dir / "api_usage" / f"{task_id}.jsonl"
    if result_path.exists():
        return json.loads(result_path.read_text())

    last_error: Exception | None = None
    for attempt in range(attempts):
        budget.check()
        started = time.monotonic()
        try:
            reply = invoke(task["prompt"], model=model, max_tokens=max_tokens)
        except Exception as exc:  # one attempt record, then retry policy
            retryable = bool(getattr(exc, "retryable", True))
            append_jsonl(
                usage_path,
                {
                    "id": task_id,
                    "attempt": attempt + 1,
                    "seconds": round(time.monotonic() - started, 3),
                    "status": "error",
                    "error": str(exc),
                    "retryable": retryable,
                    "reply_ok": False,
                },
            )
            last_error = exc
            if not retryable:
                raise
        else:
            usage = normalize_usage(reply)
            budget.add(usage)
            truncated = reply.stop_reason in TRUNCATED_REASONS
            usable = bool(reply.text.strip()) and not truncated
            append_jsonl(
                usage_path,
                {
                    "id": task_id,
                    "attempt": attempt + 1,
                    "seconds": round(reply.seconds, 3),
                    "status": 200,
                    "usage": usage,
                    "stop_reason": reply.stop_reason,
                    "estimated_cost_usd": None,
                    "reply_ok": usable,
                },
            )
            if truncated:
                raise OutputTruncated(
                    f"{task_id}: hit {reply.stop_reason}; "
                    "increase max-tokens instead of retrying the same request"
                )
            if usable:
                result = {
                    "id": task_id,
                    "model": model,
                    "text": reply.text,
                    "usage": usage,
                    "stop_reason": reply.stop_reason,
                    "estimated_cost_usd": None,
                }
                write_json(result_path, result)
                return result
            last_error = RuntimeError("empty text response")
        if attempt < attempts - 1:
            sleep(min(60.0, 2.0**attempt))
    raise RuntimeError(f"{task_id}: failed after {attempts} attempts: {last_error}")


def audit(tasks: list[dict[str, str]], out_dir: Path) -> dict[str, Any]:
    expected = {task["id"] for task in tasks}
    found: set[str] = set()
    errors: list[str] = []
    for task_id in sorted(expected):
        path = out_dir / "out" / f"{task_id}.json"
        if not path.exists():
            errors.append(f"missing result: {task_id}")
            continue
        result = json.loads(path.read_text())
        if result.get("id") != task_id or not result.get("text", "").strip():
            errors.append(f"invalid result: {task_id}")
            continue
        found.add(task_id)
    return {
        "expected": len(expected),
        "found": len(found),
        "ok": not errors and found == expected,
        "errors": errors,
    }


def run_fleet(
    tasks: list[dict[str, str]],
    *,
    out_dir: Path,
    workers: int,
    model: str,
    max_tokens: int,
    max_total_tokens: int,
    invoke: Callable[..., serving.Reply] = default_invoke,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(
        out_dir / "manifest.json",
        {
            "model": model,
            "max_tokens": max_tokens,
            "max_total_tokens": max_total_tokens,
            "tasks": tasks,
        },
    )
    budget = Budget(max_total_tokens)
    failures: list[str] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(
                run_task,
                task,
                out_dir=out_dir,
                model=model,
                max_tokens=max_tokens,
                budget=budget,
                invoke=invoke,
                sleep=sleep,
            ): task["id"]
            for task in tasks
        }
        for future in as_completed(futures):
            task_id = futures[future]
            try:
                future.result()
            except Exception as exc:
                failures.append(f"{task_id}: {exc}")
    report = audit(tasks, out_dir)
    report["tokens_used"] = budget.total()
    report["failures"] = failures
    if failures:
        report["ok"] = False
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path, help="JSONL id/prompt tasks")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--model", default=serving.DEFAULT_MODEL)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--max-total-tokens", type=int, default=20_000)
    args = parser.parse_args(argv)

    tasks = load_tasks(args.manifest)
    report = run_fleet(
        tasks,
        out_dir=args.out,
        workers=args.workers,
        model=args.model,
        max_tokens=args.max_tokens,
        max_total_tokens=args.max_total_tokens,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
