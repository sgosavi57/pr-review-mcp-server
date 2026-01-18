"""Tests for expert agents and fix generation."""
from __future__ import annotations

from mcp_pr_manager.github_client import PullFile, PullRequest
from mcp_pr_manager.instructions import InstructionSource
from mcp_pr_manager.reviewer import CheckResult, _parse_issues_from_mcp, draft_review


def test_parse_issues_with_fix_code():
    """Test parsing issues that include suggested fixes."""
    suggestions = """
[MEDIUM] Missing type hints for function parameters
Suggested Fix:
```python
def calculate_sum(a: int, b: int) -> int:
    return a + b
```
[LOW] Variable name could be more descriptive
Suggested Fix:
```python
total_amount = 100
```
[HIGH] Missing error handling for file operations
"""
    
    issues = _parse_issues_from_mcp(suggestions)
    
    assert len(issues) == 3
    
    # Check MEDIUM issue with fix
    medium = [i for i in issues if i.severity == "MEDIUM"][0]
    assert "type hints" in medium.message
    assert medium.fix_code is not None
    assert "def calculate_sum" in medium.fix_code
    
    # Check LOW issue with fix
    low = [i for i in issues if i.severity == "LOW"][0]
    assert "descriptive" in low.message
    assert low.fix_code is not None
    assert "total_amount" in low.fix_code
    
    # Check HIGH issue without fix
    high = [i for i in issues if i.severity == "HIGH"][0]
    assert "error handling" in high.message
    assert high.fix_code is None


def test_draft_review_with_experts(monkeypatch):
    """Test draft_review with expert instructions enabled."""
    # Mock LLM config and review
    class MockLLMConfig:
        provider = "openai"
        api_key = "test"
        model = "gpt-4"
    
    def mock_get_llm_config():
        return MockLLMConfig()
    
    def mock_review_with_llm(**kwargs):
        ins = kwargs.get("instructions")
        if ins.language == "security":
            return "[HIGH] [SECURITY] Potential SQL injection vulnerability"
        elif ins.language == "performance":
            return "[MEDIUM] [PERFORMANCE] N+1 query detected"
        else:
            return "[LOW] Consider adding more comments"
    
    # Patch the LLM functions in the llm_reviewer module
    monkeypatch.setattr("mcp_pr_manager.llm_reviewer.get_llm_config", mock_get_llm_config)
    monkeypatch.setattr("mcp_pr_manager.llm_reviewer.review_with_llm", mock_review_with_llm)
    
    pr = PullRequest(number=1, title="Test PR", body="Test", html_url="http://test")
    files = [PullFile(filename="test.py", status="modified", additions=10, deletions=5, patch="")]
    
    main_instructions = InstructionSource(
        language="python", text="Review this", origin="test"
    )
    security_instructions = InstructionSource(
        language="security", text="Security review", origin="test"
    )
    
    draft = draft_review(
        mcp=None,
        pr=pr,
        files=files,
        instructions=main_instructions,
        checks=[CheckResult(name="test", ok=True, output="")],
        expert_instructions=[security_instructions],
    )
    
    # Should have found issues from both main and expert reviews
    assert len(draft.issues) >= 2
    assert any("SQL injection" in i.message for i in draft.issues)
    # The expert review body formatting may vary, just check we got multiple issues
    assert draft.decision == "REQUEST_CHANGES"  # HIGH issue should block


def test_issue_with_fix_serialization():
    """Test that Issue dataclass properly handles fix_code."""
    from mcp_pr_manager.reviewer import Issue
    
    issue_with_fix = Issue(
        severity="MEDIUM",
        message="Add type hints",
        file="test.py",
        fix_code="def foo(x: int) -> str:\n    return str(x)"
    )
    
    assert issue_with_fix.fix_code is not None
    assert "def foo" in issue_with_fix.fix_code
    
    issue_without_fix = Issue(
        severity="HIGH",
        message="Security issue",
        file="auth.py",
    )
    
    assert issue_without_fix.fix_code is None
