"""spark_lab.cli: offline-safe subcommands, no live calls."""

import json
import subprocess
import sys
from pathlib import Path

from spark_lab import cli


def test_config_lists_model_endpoint_and_tools(capsys):
    assert cli.main(["config"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["tools"] and "read_file" in payload["tools"]
    assert payload["model"] and payload["endpoint"]


def test_check_on_missing_runs_is_clean(tmp_path):
    assert cli.main(["check", str(tmp_path / "nope")]) == 0


def test_ledger_and_summary_on_missing_runs_fail(tmp_path):
    missing = str(tmp_path / "nope")
    assert cli.main(["ledger", missing]) == 2
    assert cli.main(["summary", missing]) == 2


def test_module_entry_runs_config():
    proc = subprocess.run(
        [sys.executable, "-m", "spark_lab", "config"],
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parent.parent),
    )
    assert proc.returncode == 0
    assert "read_file" in proc.stdout
