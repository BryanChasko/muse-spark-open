"""cli entry: smoke check the tool config without a live model call."""

from . import TOOL_CONFIG


def main() -> None:
    assert "read_file" in TOOL_CONFIG
    assert "finish" not in TOOL_CONFIG
    print("spark-lab ok")


if __name__ == "__main__":
    main()
