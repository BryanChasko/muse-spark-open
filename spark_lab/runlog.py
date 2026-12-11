"""run logs: redact at write time, check before push, and build a ledger.

every spark run writes text logs under runs/. the logs are committed, so they
are scrubbed when written (redact) and checked before every push (check). the
ledger rolls every call and every task into two jsonl files that the readme and
field notes quote. a field that was not captured is null, never zero.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

TEXT_SUFFIXES = {".json", ".jsonl", ".log", ".txt", ".md", ".patch", ".sh", ".py", ".kv", ".env"}
LEDGER_DIR = "ledger"

HOME_PATH = re.compile(r"/home/[A-Za-z0-9._-]+(?=/|\b)")
ARN_ACCOUNT = re.compile(r"(arn:aws[a-z-]*:[a-z0-9-]+:[a-z0-9-]*:)\d{12}")
ACCOUNT_ID = re.compile(r"(?<![\d.])\d{12}(?!\d)")
INSTANCE_ID = re.compile(r"\bi-[0-9a-f]{8,17}\b")
HOST_NAME = re.compile(r"\b(?:rocm-aibox|rocmaibox|macmini|mac-mini)\b", re.IGNORECASE)

# public logs should not carry profanity or slurs. the check fails on a match;
# the writer fixes the log rather than silently rewriting quoted model output.
PROFANITY = re.compile(
    r"\b(?:fuck\w*|shit\w*|bitch\w*|bastard\w*|asshole\w*|cunt\w*|dick\w*|piss\w*|"
    r"crap\w*|damn\w*|whore\w*|slut\w*|fag\w*|retard\w*|nigg\w*|kike\w*|spic\w*|"
    r"chink\w*|tranny\w*)\b",
    re.IGNORECASE,
)

# patterns that must never reach a commit. redact does not rewrite these:
# a secret in a log is a bug in the writer, so check fails and a person fixes it.
SECRETS = {
    "aws access key id": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "aws secret key field": re.compile(
        r"aws_secret_access_key\s*[=:]\s*\S+|\"SecretAccessKey\"\s*:", re.IGNORECASE
    ),
    "aws session token field": re.compile(
        r"aws_session_token\s*[=:]\s*\S+|\"SessionToken\"\s*:", re.IGNORECASE
    ),
    "bearer token": re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{20,}"),
    "bedrock api key": re.compile(r"AWS_BEARER_TOKEN_BEDROCK\s*=\s*\S{20,}"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "meta api key field": re.compile(
        r"MODEL_API_KEY\s*[=:]\s*\S+|\"model_api_key\"\s*:", re.IGNORECASE
    ),
}


def redact(text: str) -> str:
    """replace local paths and infrastructure identifiers with public labels."""
    text = HOME_PATH.sub("~", text)
    text = ARN_ACCOUNT.sub(r"\1<account>", text)
    text = ACCOUNT_ID.sub("<account>", text)
    text = INSTANCE_ID.sub("<instance>", text)
    return HOST_NAME.sub(
        lambda match: "gpu-host" if "rocm" in match.group().lower() else "file-host", text
    )


def text_files(root: Path) -> Iterable[Path]:
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            yield path


def scrub_tree(root: Path) -> list[Path]:
    """redact every text file under root in place. returns the files changed."""
    changed = []
    for path in text_files(root):
        original = path.read_text(errors="replace")
        cleaned = redact(original)
        if cleaned != original:
            path.write_text(cleaned)
            changed.append(path)
    return changed


def check_tree(root: Path) -> list[str]:
    """return one finding per file and problem. empty means the tree is clean."""
    findings = []
    for path in text_files(root):
        text = path.read_text(errors="replace")
        for label, pattern in SECRETS.items():
            if pattern.search(text):
                findings.append(f"{path}: {label}")
        if PROFANITY.search(text):
            findings.append(f"{path}: profanity")
        if redact(text) != text:
            findings.append(f"{path}: unredacted home path or infrastructure identifier")
    return findings


def append_jsonl(path: Path, row: dict) -> None:
    """append one redacted json row. a write failure raises: no silent loss."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(redact(json.dumps(row, sort_keys=True)) + "\n")


def check_runs(root: Path) -> list[str]:
    """back-compat gate: secrets, profanity, and redaction over runs/."""
    return check_tree(root)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            rows.append(value)
    return rows


def _manifest_model(run_dir: Path) -> str | None:
    manifest = run_dir / "manifest.json"
    if not manifest.exists():
        return None
    try:
        value = json.loads(manifest.read_text())
    except json.JSONDecodeError:
        return None
    model = value.get("model") if isinstance(value, dict) else None
    return model if isinstance(model, str) else None


def _usage(row: dict[str, Any], key: str) -> int | None:
    usage = row.get("usage")
    if not isinstance(usage, dict):
        return None
    value = usage.get(key)
    return int(value) if value is not None else None


def call_rows(root: Path) -> list[dict[str, Any]]:
    """one row per logged model call or failed attempt.

    sources: <run>/<task>/api.jsonl (agent runs) and <run>/api_usage/<task>.jsonl
    (fleet runs). unknown fields stay null, never zero.
    """
    rows = []
    for path in sorted(root.rglob("*.jsonl")):
        if LEDGER_DIR in path.relative_to(root).parts:
            continue
        if path.name == "api.jsonl":
            task_dir = path.parent
            task = task_dir.name
        elif path.parent.name == "api_usage":
            task_dir = path.parent.parent
            task = path.stem
        else:
            continue
        run_dir = task_dir if path.parent.name == "api_usage" else task_dir.parent
        model = _manifest_model(run_dir) or _manifest_model(run_dir.parent)
        for index, row in enumerate(_read_jsonl(path)):
            if "event" in row:
                continue
            rows.append(
                {
                    "run": str(run_dir.relative_to(root)),
                    "task": task,
                    "row": index,
                    "turn": row.get("turn"),
                    "attempt": row.get("attempt"),
                    "status": row.get("status"),
                    "gen_ai.request.model": row.get("model", model),
                    "gen_ai.response.finish_reason": row.get("stop_reason"),
                    "gen_ai.usage.input_tokens": _usage(row, "inputTokens"),
                    "gen_ai.usage.output_tokens": _usage(row, "outputTokens"),
                    "cache_read_input_tokens": _usage(row, "cacheReadInputTokens"),
                    "cache_write_input_tokens": _usage(row, "cacheWriteInputTokens"),
                    "seconds": row.get("seconds"),
                    "estimated_cost_usd": row.get("estimated_cost_usd"),
                    "error": row.get("error"),
                    "source": str(path.relative_to(root)),
                }
            )
    return rows


def task_rows(root: Path) -> list[dict[str, Any]]:
    """one row per agent task, from <run>/<task>/report.json."""
    rows = []
    for path in sorted(root.rglob("report.json")):
        if LEDGER_DIR in path.relative_to(root).parts:
            continue
        try:
            report = json.loads(path.read_text())
        except json.JSONDecodeError:
            continue
        if not isinstance(report, dict):
            continue
        state = report.get("state") if isinstance(report.get("state"), dict) else {}
        usage = report.get("usage") if isinstance(report.get("usage"), dict) else {}
        rows.append(
            {
                "run": str(path.parent.parent.relative_to(root)),
                "task": report.get("id", path.parent.name),
                "status": report.get("status"),
                "finished": state.get("finished"),
                "tests_ok": state.get("tests_ok"),
                "checks_ok": state.get("checks_ok"),
                "gate_ok": state.get("gate_ok"),
                "turns": report.get("turns"),
                "tool_calls": report.get("tool_calls"),
                "gen_ai.usage.input_tokens": usage.get("inputTokens"),
                "gen_ai.usage.output_tokens": usage.get("outputTokens"),
                "estimated_cost_usd": report.get("estimated_cost_usd"),
                "blocked_reason": report.get("blocked_reason"),
                "source": str(path.relative_to(root)),
            }
        )
    return rows


def ledger_bodies(root: Path) -> dict[str, tuple[str, int]]:
    bodies = {}
    for name, rows in (("calls.jsonl", call_rows(root)), ("tasks.jsonl", task_rows(root))):
        body = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)
        bodies[name] = (redact(body), len(rows))
    return bodies


def write_ledger(root: Path) -> dict[str, int]:
    out = root / LEDGER_DIR
    out.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name, (body, count) in ledger_bodies(root).items():
        (out / name).write_text(body)
        counts[name] = count
    return counts


def stale_ledger(root: Path) -> list[str]:
    """names of ledger files that differ from a fresh build."""
    stale = []
    for name, (body, _count) in ledger_bodies(root).items():
        path = root / LEDGER_DIR / name
        if not path.exists() or path.read_text() != body:
            stale.append(str(path))
    return stale


def run_summary(root: Path) -> list[dict[str, Any]]:
    """per-run totals from the ledger rows: the numbers to compare between runs.

    runs with call rows but no task reports still appear, with task fields null,
    so the denominator is never silently smaller than what was spent.
    """
    calls = call_rows(root)
    tasks = task_rows(root)
    runs = sorted({row["run"] for row in calls} | {row["run"] for row in tasks})
    out = []
    for run in runs:
        run_calls = [row for row in calls if row["run"] == run]
        run_tasks = [row for row in tasks if row["run"] == run]
        costs = [
            row["estimated_cost_usd"] for row in run_calls if row["estimated_cost_usd"] is not None
        ]
        cost = round(sum(costs), 4) if costs else None
        finished = [row for row in run_tasks if row["status"] == "done"]
        turns = [row["turns"] for row in run_tasks if row["turns"] is not None]
        out.append(
            {
                "run": run,
                "calls_ok": sum(1 for row in run_calls if row["status"] == 200),
                "calls_failed": sum(1 for row in run_calls if row["status"] != 200),
                "cost_usd": cost,
                "tasks": len(run_tasks) if run_tasks else None,
                "tasks_done": len(finished) if run_tasks else None,
                "turns_total": sum(turns) if turns else None,
                "cost_per_done_task_usd": (
                    round(cost / len(finished), 4) if finished and cost is not None else None
                ),
            }
        )
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spark-lab-logs", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("scrub", "redact home paths and account ids in place"),
        ("check", "fail on secrets, profanity, unredacted text, or a stale ledger"),
        ("ledger", "write runs/ledger/calls.jsonl and tasks.jsonl"),
        ("summary", "print per-run calls, cost, tasks done, and cost per done task"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("root", nargs="?", default="runs", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root: Path = args.root
    if not root.is_dir():
        print(f"spark-lab-logs: no run directory at {root}", file=sys.stderr)
        return 0 if args.command == "check" else 2
    if args.command == "scrub":
        for path in scrub_tree(root):
            print(path)
        return 0
    if args.command == "check":
        findings = check_tree(root)
        findings += [f"{path}: stale; run ledger" for path in stale_ledger(root)]
        for finding in findings:
            print(finding, file=sys.stderr)
        return 1 if findings else 0
    if args.command == "summary":
        for row in run_summary(root):
            print(json.dumps(row, sort_keys=True))
        return 0
    print(json.dumps(write_ledger(root), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
