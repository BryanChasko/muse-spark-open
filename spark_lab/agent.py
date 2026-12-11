"""agent loop: one model turn, one tool call, verifier-gated finish.

same shape as ergo_lab.agent.run_agent, adapted to plain chat completions:
the model answers each turn with exactly one JSON tool call, the harness runs
it in the task worktree, and the transcript decides. only the verifier counts
as a pass; the model saying it is done does not. usage rows use the ledger
vocabulary (inputTokens/outputTokens); the converse callable normalizes.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from spark_lab import fleet
from spark_lab.fleet import Budget

TOOL_CONFIG = [
    "list_files",
    "read_file",
    "search_text",
    "write_file",
    "edit_file",
    "merge_reference_map",
]

TOOL_SPECS = [
    {
        "toolSpec": {
            "name": "list_files",
            "description": "List files under a directory in the task worktree.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"path": {"type": "string", "default": "."}},
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "read_file",
            "description": "Read a UTF-8 text file in the task worktree.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "offset": {"type": "integer", "default": 0},
                        "limit": {"type": "integer", "default": 300},
                    },
                    "required": ["path"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "search_text",
            "description": (
                "Find a regular expression in worktree text files and return "
                "path, line number, and matching line."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "pattern": {"type": "string"},
                        "path": {"type": "string", "default": "."},
                        "max_results": {"type": "integer", "default": 40},
                    },
                    "required": ["pattern"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "write_file",
            "description": "Create a new text file in the task worktree.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                    },
                    "required": ["path", "content"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "edit_file",
            "description": "Replace one unique exact text block in a UTF-8 file.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "old": {"type": "string"},
                        "new": {"type": "string"},
                    },
                    "required": ["path", "old", "new"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "merge_reference_map",
            "description": (
                "Merge one JSON entry from a staged file into a JSON map file, "
                "keyed by the entry id."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "entry_path": {"type": "string"},
                        "map_path": {"type": "string"},
                        "id": {"type": "string"},
                    },
                    "required": ["entry_path", "map_path", "id"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "finish",
            "description": (
                "End the task. Passes only when the verifier passes; otherwise "
                "the harness reports the failure and the loop continues."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"summary": {"type": "string", "default": ""}},
                }
            },
        }
    },
]

MAX_TOKENS_CAP = 32768

NUDGE_SHORT = "your last reply hit the output limit. answer with one JSON tool call."
NUDGE_JSON = "that was not one JSON tool call. answer with one JSON object."


@dataclass
class Turn:
    text: str
    tool_uses: list[dict[str, Any]] = field(default_factory=list)
    stop_reason: str = ""
    usage: dict[str, Any] = field(default_factory=dict)
    seconds: float = 0.0


def allowed_tool(name: str) -> bool:
    return name in TOOL_CONFIG


def finished(tool_name: str) -> bool:
    return tool_name == "finish"


def agent_prompt(task: dict[str, Any]) -> str:
    return (
        f"Task {task['id']}: {task.get('prompt', '')}\n"
        "Answer every turn with exactly one JSON object on one line, either "
        '{"tool": "<name>", "input": {...}} or '
        '{"tool": "finish", "input": {"summary": "..."}}. '
        "One tool call per turn, no prose outside the JSON. "
        "Call finish only after every check in the task passes."
    )


def _safe_path(root: Path, relative: str) -> Path:
    if not relative or relative.startswith(("/", "~")):
        raise ValueError("path must be relative to the worktree root")
    base = root.resolve()
    candidate = (base / relative).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise ValueError("path escapes the worktree root") from exc
    if ".git" in Path(relative).parts:
        raise ValueError("git internals are not available")
    return candidate


class WorkTools:
    """root-bound implementations of the six worktree tools plus finish."""

    def __init__(
        self,
        root: Path,
        verifier: Callable[[Path], tuple[bool, str]] | None = None,
    ):
        self.root = root
        self.verifier = verifier
        self.state: dict[str, Any] = {"finished": False}

    def execute(self, name: str, arguments: dict[str, Any]) -> tuple[str, bool]:
        try:
            if name == "list_files":
                return self._list_files(arguments)
            if name == "read_file":
                return self._read_file(arguments)
            if name == "search_text":
                return self._search_text(arguments)
            if name == "write_file":
                return self._write_file(arguments)
            if name == "edit_file":
                return self._edit_file(arguments)
            if name == "merge_reference_map":
                return self._merge_reference_map(arguments)
            if name == "finish":
                return self._finish(arguments)
            return f"unknown tool: {name}", True
        except (ValueError, OSError) as exc:
            return f"{name} failed: {exc}", True

    def _list_files(self, arguments: dict[str, Any]) -> tuple[str, bool]:
        target = _safe_path(self.root, str(arguments.get("path", ".")))
        names = sorted(p.name for p in target.iterdir())
        return json.dumps(names), False

    def _read_file(self, arguments: dict[str, Any]) -> tuple[str, bool]:
        path = _safe_path(self.root, str(arguments["path"]))
        lines = path.read_text(encoding="utf-8").splitlines()
        offset = int(arguments.get("offset", 0))
        limit = int(arguments.get("limit", 300))
        return "\n".join(lines[offset : offset + limit]), False

    def _search_text(self, arguments: dict[str, Any]) -> tuple[str, bool]:
        pattern = re.compile(str(arguments["pattern"]))
        target = _safe_path(self.root, str(arguments.get("path", ".")))
        limit = int(arguments.get("max_results", 40))
        hits = []
        files = [target] if target.is_file() else sorted(target.rglob("*"))
        for path in files:
            if len(hits) >= limit or not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="strict")
            except (OSError, UnicodeError):
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if pattern.search(line):
                    hits.append(f"{path.relative_to(self.root)}:{number}:{line}")
                    if len(hits) >= limit:
                        break
        return "\n".join(hits), False

    def _write_file(self, arguments: dict[str, Any]) -> tuple[str, bool]:
        path = _safe_path(self.root, str(arguments["path"]))
        if path.exists():
            return f"refusing to overwrite existing file: {arguments['path']}", True
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(arguments.get("content", "")), encoding="utf-8")
        return f"wrote {arguments['path']}", False

    def _edit_file(self, arguments: dict[str, Any]) -> tuple[str, bool]:
        path = _safe_path(self.root, str(arguments["path"]))
        text = path.read_text(encoding="utf-8")
        old = str(arguments["old"])
        if text.count(old) != 1:
            return f"old block matches {text.count(old)} times, need exactly 1", True
        path.write_text(text.replace(old, str(arguments["new"])), encoding="utf-8")
        return f"edited {arguments['path']}", False

    def _merge_reference_map(self, arguments: dict[str, Any]) -> tuple[str, bool]:
        entry_path = _safe_path(self.root, str(arguments["entry_path"]))
        map_path = _safe_path(self.root, str(arguments["map_path"]))
        entry_id = str(arguments["id"])
        entry = json.loads(entry_path.read_text(encoding="utf-8"))
        mapping = json.loads(map_path.read_text(encoding="utf-8")) if map_path.exists() else {}
        mapping[entry_id] = entry
        map_path.parent.mkdir(parents=True, exist_ok=True)
        map_path.write_text(json.dumps(mapping, indent=2, sort_keys=True) + "\n")
        return f"merged {entry_id} into {arguments['map_path']}", False

    def _finish(self, arguments: dict[str, Any]) -> tuple[str, bool]:
        if self.verifier is None:
            self.state["finished"] = True
            return str(arguments.get("summary", "")), False
        ok, detail = self.verifier(self.root)
        self.state["finished"] = bool(ok)
        self.state["gate_ok"] = bool(ok)
        if ok:
            return str(arguments.get("summary", "")), False
        return f"verifier failed: {detail}", True


def parse_turn(text: str) -> tuple[str, dict[str, Any]] | None:
    """one JSON tool call per turn; prose is not a tool call."""
    try:
        payload = json.loads(text.strip())
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    name = payload.get("tool")
    if not isinstance(name, str):
        return None
    arguments = payload.get("input", {})
    if not isinstance(arguments, dict):
        return None
    return name, arguments


def run_agent(
    task: dict[str, Any],
    *,
    out_dir: Path,
    workdir: Path,
    model: str,
    max_tokens: int,
    budget: Budget,
    converse: Callable[..., Turn],
    verifier: Callable[[Path], tuple[bool, str]] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    max_turns: int = 35,
    attempts: int = 6,
) -> dict[str, Any]:
    task_id = task["id"]
    task_out = out_dir / task_id
    task_out.mkdir(parents=True, exist_ok=True)
    tools = WorkTools(root=workdir, verifier=verifier)
    messages: list[dict[str, Any]] = [{"role": "user", "content": agent_prompt(task)}]
    usage: dict[str, Any] = {"inputTokens": None, "outputTokens": None}
    calls = 0
    blocked_reason: str | None = None
    report: dict[str, Any] = {"id": task_id, "status": "progress"}

    turn = 0
    for turn in range(1, max_turns + 1):
        budget.check()
        reply: Turn | None = None
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                reply = converse(messages, model=model, max_tokens=max_tokens)
                break
            except Exception as exc:
                last_error = exc
                retryable = bool(getattr(exc, "retryable", True))
                fleet.append_jsonl(
                    task_out / "api.jsonl",
                    {
                        "turn": turn,
                        "attempt": attempt + 1,
                        "status": "error",
                        "error": str(exc),
                        "retryable": retryable,
                    },
                )
                if not retryable:
                    raise
                if attempt < attempts - 1:
                    sleep(min(60.0, 2.0**attempt))
        if reply is None:
            raise RuntimeError(f"{task_id}: no reply after {attempts} attempts: {last_error}")
        budget.add(reply.usage)
        for key in usage:
            value = (reply.usage or {}).get(key)
            if value is not None:
                usage[key] = int(value) if usage[key] is None else usage[key] + int(value)
        fleet.append_jsonl(
            task_out / "api.jsonl",
            {
                "turn": turn,
                "status": 200,
                "usage": reply.usage,
                "stop_reason": reply.stop_reason,
                "seconds": reply.seconds,
                "estimated_cost_usd": None,
            },
        )
        if reply.stop_reason in ("max_tokens", "length"):
            if max_tokens >= MAX_TOKENS_CAP:
                blocked_reason = f"{task_id}: reply hit limit at cap {max_tokens}"
                break
            max_tokens = min(2 * max_tokens, MAX_TOKENS_CAP)
            messages.append({"role": "user", "content": NUDGE_SHORT})
            continue
        messages.append({"role": "assistant", "content": reply.text})
        parsed = parse_turn(reply.text)
        if parsed is None:
            fleet.append_jsonl(
                task_out / "transcript.jsonl",
                {"turn": turn, "assistant": reply.text, "stop_reason": reply.stop_reason},
            )
            messages.append({"role": "user", "content": NUDGE_JSON})
            continue
        name, arguments = parsed
        calls += 1
        output, is_error = tools.execute(name, arguments)
        fleet.append_jsonl(
            task_out / "transcript.jsonl",
            {
                "turn": turn,
                "call": calls,
                "tool": name,
                "input": arguments,
                "output": output,
                "is_error": is_error,
            },
        )
        messages.append({"role": "user", "content": output})
        if name == "finish" and not is_error:
            report["finish_summary"] = arguments.get("summary", "")
        if tools.state["finished"]:
            break

    report.update(
        {
            "status": "done" if tools.state["finished"] else "blocked",
            "state": tools.state,
            "tool_calls": calls,
            "usage": usage,
            "estimated_cost_usd": None,
            "turns": turn,
        }
    )
    if blocked_reason:
        report["blocked_reason"] = blocked_reason
    fleet.write_json(task_out / "report.json", report)
    return report
