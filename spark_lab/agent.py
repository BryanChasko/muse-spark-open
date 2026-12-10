"""minimal spark agent loop: one tool call per turn, finish gate, worktree owned by caller."""

from . import TOOL_CONFIG


def allowed_tool(name: str) -> bool:
    return name in TOOL_CONFIG


def finished(tool_name: str) -> bool:
    return tool_name == "finish"
