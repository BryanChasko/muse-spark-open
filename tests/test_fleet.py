"""spark_lab.fleet: budget, resume, truncation, and audit, all offline."""

import json

import pytest

from spark_lab import fleet
from spark_lab.fleet import Budget, BudgetExceeded


def write_tasks(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def test_load_tasks_rejects_bad_ids_and_empty_prompts(tmp_path):
    good = write_tasks(tmp_path / "t.jsonl", [{"id": "a-1", "prompt": "hi"}])
    assert fleet.load_tasks(good) == [{"id": "a-1", "prompt": "hi"}]
    bad_id = write_tasks(tmp_path / "b.jsonl", [{"id": "../x", "prompt": "hi"}])
    with pytest.raises(ValueError):
        fleet.load_tasks(bad_id)
    dup = write_tasks(
        tmp_path / "c.jsonl", [{"id": "a", "prompt": "x"}, {"id": "a", "prompt": "y"}]
    )
    with pytest.raises(ValueError):
        fleet.load_tasks(dup)
    empty = write_tasks(tmp_path / "d.jsonl", [{"id": "a", "prompt": "  "}])
    with pytest.raises(ValueError):
        fleet.load_tasks(empty)


def fake_reply(text="ok", stop="end_turn", usage=None):
    return type(
        "Reply",
        (),
        {
            "text": text,
            "stop_reason": stop,
            "seconds": 0.5,
            "usage": usage or {"prompt_tokens": 10, "completion_tokens": 5},
        },
    )()


def test_run_task_writes_result_and_usage_rows(tmp_path):
    out = tmp_path / "run"
    result = fleet.run_task(
        {"id": "t1", "prompt": "hi"},
        out_dir=out,
        model="m",
        max_tokens=64,
        budget=Budget(10_000),
        invoke=lambda prompt, model, max_tokens: fake_reply(),
        sleep=lambda s: None,
    )
    assert result["id"] == "t1" and result["text"] == "ok"
    rows = (out / "api_usage" / "t1.jsonl").read_text().splitlines()
    assert len(rows) == 1
    row = json.loads(rows[0])
    assert row["status"] == 200 and row["reply_ok"] is True
    assert row["usage"] == {"inputTokens": 10, "outputTokens": 5}
    assert row["estimated_cost_usd"] is None


def test_run_task_resumes_existing_result(tmp_path):
    out = tmp_path / "run"
    calls = []
    first = fleet.run_task(
        {"id": "t1", "prompt": "hi"},
        out_dir=out,
        model="m",
        max_tokens=64,
        budget=Budget(10_000),
        invoke=lambda prompt, model, max_tokens: calls.append(1) or fake_reply(),
        sleep=lambda s: None,
    )
    second = fleet.run_task(
        {"id": "t1", "prompt": "hi"},
        out_dir=out,
        model="m",
        max_tokens=64,
        budget=Budget(0),
        invoke=lambda prompt, model, max_tokens: calls.append(1) or fake_reply(),
        sleep=lambda s: None,
    )
    assert first == second and len(calls) == 1


def test_run_task_raises_on_truncation_and_budget(tmp_path):
    out = tmp_path / "run"
    with pytest.raises(fleet.OutputTruncated):
        fleet.run_task(
            {"id": "t1", "prompt": "hi"},
            out_dir=out,
            model="m",
            max_tokens=64,
            budget=Budget(10_000),
            invoke=lambda prompt, model, max_tokens: fake_reply(text="half", stop="length"),
            sleep=lambda s: None,
            attempts=1,
        )
    spent = Budget(5)
    spent.add({"inputTokens": 3, "outputTokens": 2})
    with pytest.raises(BudgetExceeded):
        fleet.run_task(
            {"id": "t2", "prompt": "hi"},
            out_dir=tmp_path / "run2",
            model="m",
            max_tokens=64,
            budget=spent,
            invoke=lambda prompt, model, max_tokens: fake_reply(),
            sleep=lambda s: None,
        )


def test_run_fleet_audits_and_reports_failures(tmp_path):
    manifest = write_tasks(
        tmp_path / "tasks.jsonl",
        [{"id": "ok", "prompt": "hi"}, {"id": "bad", "prompt": "hi"}],
    )
    tasks = fleet.load_tasks(manifest)

    def routing_invoke(prompt, model, max_tokens):
        raise RuntimeError("boom")

    report = fleet.run_fleet(
        [{"id": "ok", "prompt": "hi"}],
        out_dir=tmp_path / "out",
        workers=2,
        model="m",
        max_tokens=64,
        max_total_tokens=10_000,
        invoke=lambda prompt, model, max_tokens: fake_reply(),
        sleep=lambda s: None,
    )
    assert report["ok"] is True and report["tokens_used"] == 15
    assert tasks[0]["id"] == "ok"
    failing = fleet.run_fleet(
        [{"id": "bad", "prompt": "hi"}],
        out_dir=tmp_path / "out2",
        workers=1,
        model="m",
        max_tokens=64,
        max_total_tokens=10_000,
        invoke=routing_invoke,
        sleep=lambda s: None,
    )
    assert failing["ok"] is False and failing["failures"]


def test_normalize_usage_keeps_unknown_tokens_null():
    reply = type("Reply", (), {"usage": {}})()
    assert fleet.normalize_usage(reply) == {"inputTokens": None, "outputTokens": None}
    budget = Budget(10)
    budget.add({"inputTokens": None, "outputTokens": None})
    assert budget.total_tokens == 0


def test_unknown_usage_never_crashes_and_fleet_total_stays_null(tmp_path):
    reply = type("Reply", (), {"usage": None})()
    assert fleet.normalize_usage(reply) == {"inputTokens": None, "outputTokens": None}
    budget = Budget(10)
    budget.add(None)
    assert budget.total() is None
    empty_reply = type(
        "Reply",
        (),
        {"text": "ok", "stop_reason": "stop", "seconds": 0.1, "usage": {}},
    )()
    report = fleet.run_fleet(
        [{"id": "u1", "prompt": "hi"}],
        out_dir=tmp_path / "out",
        workers=1,
        model="m",
        max_tokens=64,
        max_total_tokens=10_000,
        invoke=lambda prompt, model, max_tokens: empty_reply,
        sleep=lambda s: None,
    )
    assert report["ok"] is True
    assert report["tokens_used"] is None
