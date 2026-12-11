"""spark_lab.runlog: redact at write, fail at push, null-never-zero ledger."""

import json
from pathlib import Path

from spark_lab import runlog

# built at runtime so no credential-shaped literal lands in this file
EXAMPLE_KEY = "AK" + "IA" + "X" * 16


def test_redact_replaces_paths_and_ids():
    text = (
        "at /home/bryanchasko/code/x arn:aws:bedrock:us-west-2:123456789012:model/y "
        "i-0abc1234 on rocm-aibox"
    )
    out = runlog.redact(text)
    assert "/home/bryanchasko" not in out
    assert "123456789012" not in out
    assert "i-0abc1234" not in out
    assert "~" in out and "<account>" in out and "<instance>" in out and "gpu-host" in out


def test_check_tree_finds_secret_profanity_and_unredacted(tmp_path):
    (tmp_path / "a.jsonl").write_text(json.dumps({"k": EXAMPLE_KEY}) + "\n")
    (tmp_path / "b.md").write_text("this shit breaks the gate\n")
    (tmp_path / "c.txt").write_text("path /home/bryanchasko/x\n")
    findings = runlog.check_tree(tmp_path)
    assert any("aws access key id" in f for f in findings)
    assert any("profanity" in f for f in findings)
    assert any("unredacted" in f for f in findings)


def test_append_jsonl_redacts_at_write(tmp_path):
    path = tmp_path / "trace.jsonl"
    runlog.append_jsonl(path, {"p": "/home/bryanchasko/code"})
    assert "/home/bryanchasko" not in path.read_text()
    assert "~" in path.read_text()


def _fixture_run(root: Path) -> None:
    task = root / "demo" / "fixture"
    task.mkdir(parents=True)
    (root / "demo" / "manifest.json").write_text(json.dumps({"model": "muse-spark-open"}))
    (task / "api.jsonl").write_text(
        json.dumps(
            {
                "turn": 1,
                "attempt": 1,
                "status": 200,
                "stop_reason": "end_turn",
                "usage": {"inputTokens": 100, "outputTokens": 10},
                "seconds": 1.5,
                "estimated_cost_usd": 0.0001,
            }
        )
        + "\n"
    )
    (task / "report.json").write_text(
        json.dumps({"id": "fixture", "status": "done", "turns": 3, "tool_calls": 5})
    )


def test_ledger_round_trip_and_nulls(tmp_path):
    _fixture_run(tmp_path)
    assert runlog.write_ledger(tmp_path) == {"calls.jsonl": 1, "tasks.jsonl": 1}
    assert runlog.stale_ledger(tmp_path) == []
    calls = (tmp_path / "ledger" / "calls.jsonl").read_text()
    assert "gen_ai.usage.input_tokens" in calls
    # usage fields missing from a row stay null, never zero
    (tmp_path / "demo" / "other" / "api.jsonl").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "demo" / "other" / "api.jsonl").write_text(
        json.dumps({"turn": 1, "status": "error", "error": "boom"}) + "\n"
    )
    rows = [r for r in runlog.call_rows(tmp_path) if r["task"] == "other"]
    assert rows and rows[0]["gen_ai.usage.input_tokens"] is None


def test_summary_keeps_calls_without_tasks(tmp_path):
    _fixture_run(tmp_path)
    (tmp_path / "lonely" / "t" / "api.jsonl").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "lonely" / "manifest.json").write_text(json.dumps({"model": "m"}))
    (tmp_path / "lonely" / "t" / "api.jsonl").write_text(
        json.dumps({"turn": 1, "status": 200, "estimated_cost_usd": 0.5}) + "\n"
    )
    by_run = {row["run"]: row for row in runlog.run_summary(tmp_path)}
    assert by_run["lonely"]["tasks"] is None
    assert by_run["lonely"]["cost_usd"] == 0.5


def test_summary_all_null_costs_stay_null(tmp_path):
    task = tmp_path / "nocost" / "fixture"
    task.mkdir(parents=True)
    (tmp_path / "nocost" / "manifest.json").write_text(json.dumps({"model": "m"}))
    (task / "api.jsonl").write_text(
        json.dumps({"turn": 1, "status": 200, "estimated_cost_usd": None}) + "\n"
    )
    (task / "report.json").write_text(json.dumps({"id": "fixture", "status": "done", "turns": 1}))
    row = runlog.run_summary(tmp_path)[0]
    assert row["cost_usd"] is None
    assert row["cost_per_done_task_usd"] is None


def test_call_rows_keep_explicit_null_usage_null(tmp_path):
    task = tmp_path / "demo" / "fixture"
    task.mkdir(parents=True)
    (tmp_path / "demo" / "manifest.json").write_text(json.dumps({"model": "m"}))
    (task / "api.jsonl").write_text(
        json.dumps(
            {
                "turn": 1,
                "status": 200,
                "usage": {"inputTokens": None, "outputTokens": None},
            }
        )
        + "\n"
    )
    rows = runlog.call_rows(tmp_path)
    assert rows and rows[0]["gen_ai.usage.input_tokens"] is None
    assert rows[0]["gen_ai.usage.output_tokens"] is None
