"""evals/tasks.json validates: version, rules, and per-track acceptance and metrics."""

import json
from pathlib import Path

REQUIRED_RULES = {
    "no_live_calls_in_check",
    "fixtures_before_real_tasks",
    "live_calls_require_execute",
    "run_once",
    "experiment_budget_usd",
    "task_qualification",
}

REQUIRED_TRACK_KEYS = {"id", "model", "repository", "tasks", "acceptance", "metrics"}


def load_tasks():
    path = Path(__file__).resolve().parent.parent / "evals" / "tasks.json"
    return json.loads(path.read_text())


EVALS_DIR = Path(__file__).resolve().parent.parent / "evals"


def test_fixture_tasks_resolve_to_files():
    doc = load_tasks()
    for track in doc["tracks"]:
        for task in track["tasks"]:
            prompt = EVALS_DIR / task / "prompt.md"
            reference = EVALS_DIR / task / "reference.json"
            assert prompt.exists(), task
            assert prompt.read_text().strip(), task
            ref = json.loads(reference.read_text())
            assert ref.get("exact"), task


def test_tasks_json_has_version_rules_and_tracks():
    doc = load_tasks()
    assert doc["version"] == 1
    assert doc["status"] in ("planned", "active")
    assert REQUIRED_RULES <= set(doc["rules"])
    assert doc["rules"]["task_qualification"] == "base-fail-reference-pass"
    assert len(doc["tracks"]) >= 1
    seen = set()
    for track in doc["tracks"]:
        assert REQUIRED_TRACK_KEYS <= set(track), track.get("id")
        assert track["id"] not in seen
        seen.add(track["id"])
        assert track["tasks"], track["id"]
        assert track["acceptance"].strip(), track["id"]
        assert "passed" in track["metrics"], track["id"]
