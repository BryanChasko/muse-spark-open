"""cli entry: offline-safe subcommands. nothing here makes a live model call."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence

from . import TOOL_CONFIG
from .runlog import main as runlog_main
from .serving import DEFAULT_ENDPOINT, DEFAULT_MODEL


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spark-lab", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    config = sub.add_parser("config", help="show the model, endpoint, and tool allowlist")
    config.add_argument("--model", default=DEFAULT_MODEL)
    config.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    ledger = sub.add_parser("ledger", help="rebuild runs/ledger from committed rows")
    ledger.add_argument("root", nargs="?", default="runs")
    summary = sub.add_parser("summary", help="print per-run totals from the ledger")
    summary.add_argument("root", nargs="?", default="runs")
    check = sub.add_parser("check", help="fail on secrets, unredacted text, or a stale ledger")
    check.add_argument("root", nargs="?", default="runs")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "config":
        print(
            json.dumps(
                {
                    "model": args.model,
                    "endpoint": args.endpoint,
                    "tools": TOOL_CONFIG,
                    "rates": "see docs/references/official.md; unmeasured here",
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.command == "ledger":
        return runlog_main(["ledger", args.root])
    if args.command == "summary":
        return runlog_main(["summary", args.root])
    if args.command == "check":
        return runlog_main(["check", args.root])
    raise SystemExit(f"spark-lab: unknown command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
