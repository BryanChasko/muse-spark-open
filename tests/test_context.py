"""spark_lab.context: staged excerpts with hashes, guards on paths."""

import pytest

from spark_lab import context
from spark_lab.context import Excerpt


def test_build_context_stages_excerpts_and_facts(tmp_path):
    (tmp_path / "a.py").write_text("l1\nl2\nl3\n")
    out = tmp_path / "ctx"
    manifest = context.build_context(
        tmp_path,
        [Excerpt(path="a.py", start=2, end=3, label="core")],
        out,
        facts={"goal": "stage me"},
    )
    staged = out / manifest["files"][0]["path"]
    assert "l2" in staged.read_text() and "l3" in staged.read_text()
    assert (out / "facts.md").read_text().count("stage me") == 1
    assert (out / "context.json").exists()
    prompt = context.context_prompt(manifest)
    assert "in this order" in prompt and "facts.md" in prompt


def test_source_path_rejects_escape_and_git(tmp_path):
    out = tmp_path / "ctx"
    with pytest.raises(ValueError):
        context.build_context(tmp_path, [Excerpt(path="../x.py", start=1, end=1)], out)
    with pytest.raises(ValueError):
        context.build_context(tmp_path, [Excerpt(path=".git/config", start=1, end=1)], out)


def test_empty_context_prompt_names_no_files():
    assert "no staged context" in context.context_prompt({"files": []})
