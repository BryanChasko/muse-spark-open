"""redact before write, check before push, ledger from rows."""

import json
import re
from pathlib import Path

ACCOUNT = re.compile(r"\b\d{12}\b")
HOME = re.compile(r"/home/[a-z0-9_-]+")
BEARER = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/=]+")


def redact(text: str) -> str:
    text = HOME.sub("~", text)
    text = ACCOUNT.sub("<account>", text)
    text = BEARER.sub("Bearer <redacted>", text)
    return text


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(redact(json.dumps(row, sort_keys=True)) + "\n")


def check_runs(runs_dir: Path) -> list[str]:
    findings = []
    if not runs_dir.exists():
        return findings
    for p in runs_dir.rglob("*.jsonl"):
        text = p.read_text(encoding="utf-8", errors="replace")
        if ACCOUNT.search(text):
            findings.append(f"{p}: unredacted account id")
        if "Bearer " in text and "<redacted>" not in text:
            findings.append(f"{p}: unredacted bearer token")
    return findings
