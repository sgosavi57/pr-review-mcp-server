from __future__ import annotations

from mcp_pr_manager.github_client import PullFile, PullRequest
from mcp_pr_manager.instructions import InstructionSource
from mcp_pr_manager.reviewer import CheckResult, draft_review


def test_draft_review_requests_changes_on_failed_checks():
    pr = PullRequest(number=1, title="t", body=None, html_url="u")
    files = [PullFile(filename="a.py", status="modified", additions=1, deletions=0, patch=None)]
    instructions = InstructionSource(language="python", text="x", origin="test")

    checks = [CheckResult(name="ruff", ok=False, output="bad")]
    draft = draft_review(mcp=None, pr=pr, files=files, instructions=instructions, checks=checks)

    assert draft.decision == "REQUEST_CHANGES"
    assert "REQUEST CHANGES" in draft.body
    assert draft.can_auto_merge is False
    assert "Blocked" in draft.body
    assert len(draft.checks) == 1
    assert draft.checks[0].ok is False
