"""stage deterministic excerpt files, a facts file, and a context manifest."""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class Excerpt:
    path: str
    start: int
    end: int
    label: str = ""


def _source_path(root: Path, relative: str) -> Path:
    if not relative or relative.startswith(("/", "~")):
        raise ValueError("path must be relative to the root")
    base = root.resolve()
    candidate = (base / relative).resolve()
    try:
        resolved_relative = candidate.relative_to(base)
    except ValueError as exc:
        raise ValueError("path escapes the root") from exc
    if ".git" in Path(relative).parts or ".git" in resolved_relative.parts:
        raise ValueError("git internals are not available")
    return candidate


def _safe_name(path: str) -> str:
    name = _SAFE_CHARS.sub("-", path).strip("-.")
    return name or "excerpt"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _facts_text(facts: dict[str, str]) -> str:
    lines = ["# facts"]
    for key in sorted(facts):
        lines.extend(["", f"## {key}", "", facts[key].strip("\n")])
    return "\n".join(lines).rstrip("\n") + "\n"


def build_context(
    root: Path,
    excerpts: list[Excerpt],
    out_dir: Path,
    facts: dict[str, str] | None = None,
) -> dict:
    """write staged excerpts and facts under out_dir and return the manifest."""
    root = Path(root)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    files: list[dict] = []
    for number, excerpt in enumerate(excerpts, start=1):
        source_path = _source_path(root, excerpt.path)
        lines = source_path.read_text(encoding="utf-8").splitlines()

        start = max(1, excerpt.start)
        end = min(excerpt.end, len(lines))
        body = lines[start - 1 : end] if end >= start else []
        label = " ".join(excerpt.label.split())
        header = f"# {excerpt.path} lines {start}-{end}"
        if label:
            header = f"{header} {label}"

        text = "\n".join([header, *body]) + "\n"
        data = text.encode("utf-8")
        name = f"{number}-{_safe_name(excerpt.path)}.md"
        (out_dir / name).write_bytes(data)
        files.append(
            {
                "path": name,
                "sha256": _sha256(data),
                "source": {
                    "path": excerpt.path,
                    "start": start,
                    "end": end,
                    "label": label,
                },
            }
        )

    fact_map = dict(facts or {})
    fact_data = _facts_text(fact_map).encode("utf-8")
    (out_dir / "facts.md").write_bytes(fact_data)
    files.append(
        {
            "path": "facts.md",
            "sha256": _sha256(fact_data),
            "source": {"facts": sorted(fact_map)},
        }
    )

    context = {"dir": Path(os.path.relpath(out_dir, root)).as_posix(), "files": files}
    manifest = json.dumps(context, indent=2, sort_keys=True) + "\n"
    (out_dir / "context.json").write_bytes(manifest.encode("utf-8"))
    return context


def context_prompt(context: dict) -> str:
    """return a short paragraph naming the staged files in reading order."""
    names = [entry["path"] for entry in context.get("files", [])]
    if not names:
        return "no staged context files were written; read the task prompt first."
    directory = context.get("dir", "")
    ordered = ", ".join(
        f"{number}. {directory + '/' if directory else ''}{name}"
        for number, name in enumerate(names, start=1)
    )
    return (
        "read the staged context files first, in this order: "
        f"{ordered}. they are in the {directory or 'context'} directory."
    )
