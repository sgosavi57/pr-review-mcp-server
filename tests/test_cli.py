from __future__ import annotations

from mcp_pr_manager.cli import main


def test_cli_instructions_list_smoke(capsys):
    assert main(["instructions", "list"]) == 0
    out = capsys.readouterr().out
    assert "python" in out
