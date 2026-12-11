"""spark_lab.agent: turn loop, tool dispatch, verifier-gated finish."""

import pytest

from spark_lab import agent
from spark_lab.agent import Budget, Turn, WorkTools


def test_allowlist_and_finish_gate():
    assert agent.allowed_tool("read_file")
    assert not agent.allowed_tool("run_shell")
    assert agent.finished("finish")
    assert not agent.finished("read_file")


def scripted(turns):
    calls = {"n": 0}

    def converse(messages, model, max_tokens):
        turn = turns[min(calls["n"], len(turns) - 1)]
        calls["n"] += 1
        return turn

    return converse


def test_done_task_reads_then_finishes(tmp_path):
    (tmp_path / "note.txt").write_text("hello\n")
    turns = [
        Turn(
            text='{"tool": "read_file", "input": {"path": "note.txt"}}',
            usage={"inputTokens": 10, "outputTokens": 5},
        ),
        Turn(
            text='{"tool": "finish", "input": {"summary": "saw it"}}',
            usage={"inputTokens": 10, "outputTokens": 5},
        ),
    ]
    report = agent.run_agent(
        {"id": "t1", "prompt": "read the note"},
        out_dir=tmp_path / "out",
        workdir=tmp_path,
        model="m",
        max_tokens=64,
        budget=Budget(10_000),
        converse=scripted(turns),
        verifier=lambda root: (True, "ok"),
    )
    assert report["status"] == "done"
    assert report["turns"] == 2 and report["tool_calls"] == 2
    assert report["usage"] == {"inputTokens": 20, "outputTokens": 10}
    assert report["estimated_cost_usd"] is None
    assert (tmp_path / "out" / "t1" / "report.json").exists()


def test_prose_gets_a_nudge_and_finish_needs_verifier(tmp_path):
    turns = [
        Turn(text="i will read the file now", usage={"inputTokens": 1, "outputTokens": 1}),
        Turn(
            text='{"tool": "finish", "input": {}}',
            usage={"inputTokens": 1, "outputTokens": 1},
        ),
        Turn(
            text='{"tool": "finish", "input": {}}',
            usage={"inputTokens": 1, "outputTokens": 1},
        ),
    ]
    verdicts = iter([(False, "tests red"), (True, "green")])
    report = agent.run_agent(
        {"id": "t2", "prompt": "finish when green"},
        out_dir=tmp_path / "out",
        workdir=tmp_path,
        model="m",
        max_tokens=64,
        budget=Budget(10_000),
        converse=scripted(turns),
        verifier=lambda root: next(verdicts),
        max_turns=4,
    )
    assert report["status"] == "done"
    assert report["turns"] == 3


def test_truncation_escalates_then_blocks(tmp_path):
    turns = [Turn(text="half", stop_reason="length", usage={})]
    report = agent.run_agent(
        {"id": "t3", "prompt": "long"},
        out_dir=tmp_path / "out",
        workdir=tmp_path,
        model="m",
        max_tokens=agent.MAX_TOKENS_CAP,
        budget=Budget(10_000),
        converse=scripted(turns),
        max_turns=3,
    )
    assert report["status"] == "blocked"
    assert "cap" in report["blocked_reason"]


def test_budget_trip_stops_the_loop(tmp_path):
    from spark_lab.fleet import BudgetExceeded

    spent = Budget(1)
    spent.add({"inputTokens": 1, "outputTokens": 0})
    with pytest.raises(BudgetExceeded):
        agent.run_agent(
            {"id": "t4", "prompt": "x"},
            out_dir=tmp_path / "out",
            workdir=tmp_path,
            model="m",
            max_tokens=64,
            budget=spent,
            converse=scripted([Turn(text="{}", usage={})]),
        )


def test_tools_write_edit_and_guard_paths(tmp_path):
    tools = WorkTools(root=tmp_path)
    out, err = tools.execute("write_file", {"path": "a.txt", "content": "x"})
    assert not err and (tmp_path / "a.txt").exists()
    out, err = tools.execute("write_file", {"path": "a.txt", "content": "y"})
    assert err
    out, err = tools.execute("edit_file", {"path": "a.txt", "old": "x", "new": "y"})
    assert not err and (tmp_path / "a.txt").read_text() == "y"
    out, err = tools.execute("read_file", {"path": "../escape.txt"})
    assert err
    out, err = tools.execute("nope", {})
    assert err


def test_report_usage_stays_null_when_turns_report_none(tmp_path):
    turns = [Turn(text='{"tool": "finish", "input": {}}', usage={})]
    report = agent.run_agent(
        {"id": "t9", "prompt": "x"},
        out_dir=tmp_path / "out",
        workdir=tmp_path,
        model="m",
        max_tokens=64,
        budget=Budget(10_000),
        converse=scripted(turns),
        max_turns=2,
    )
    assert report["status"] == "done"
    assert report["usage"] == {"inputTokens": None, "outputTokens": None}


def test_turn_with_null_usage_object_stays_null(tmp_path):
    turns = [Turn(text='{"tool": "finish", "input": {}}', usage=None)]
    report = agent.run_agent(
        {"id": "t10", "prompt": "x"},
        out_dir=tmp_path / "out",
        workdir=tmp_path,
        model="m",
        max_tokens=64,
        budget=Budget(10_000),
        converse=scripted(turns),
        max_turns=2,
    )
    assert report["status"] == "done"
    assert report["usage"] == {"inputTokens": None, "outputTokens": None}
