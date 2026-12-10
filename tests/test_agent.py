from spark_lab import agent


def test_only_allowlisted_tools_finish():
    assert agent.allowed_tool("read_file")
    assert not agent.allowed_tool("run_shell")
    assert agent.finished("finish")
    assert not agent.finished("read_file")
