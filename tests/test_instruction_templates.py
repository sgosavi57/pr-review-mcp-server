"""Tests for instruction templates."""
from __future__ import annotations

from mcp_pr_manager.instructions import SUPPORTED_LANGUAGES, load_builtin_instructions


def test_all_language_templates_exist():
    """Verify all supported languages have instruction templates."""
    for lang in SUPPORTED_LANGUAGES:
        instructions = load_builtin_instructions(lang)
        assert instructions.language == lang
        assert len(instructions.text) > 0
        assert instructions.origin == f"builtin:{lang}"


def test_security_template_content():
    """Test that security template has proper structure."""
    security = load_builtin_instructions("security")
    assert "SECURITY" in security.text
    assert "[CRITICAL]" in security.text
    assert "SQL injection" in security.text or "SQLi" in security.text


def test_performance_template_content():
    """Test that performance template has proper structure."""
    perf = load_builtin_instructions("performance")
    assert "PERFORMANCE" in perf.text
    assert "N+1" in perf.text or "complexity" in perf.text.lower()


def test_docs_template_content():
    """Test that docs template has proper structure."""
    docs = load_builtin_instructions("docs")
    assert "Documentation" in docs.text
    assert "accuracy" in docs.text.lower() or "completeness" in docs.text.lower()


def test_severity_tags_in_all_templates():
    """Ensure all templates mention severity tags."""
    for lang in SUPPORTED_LANGUAGES:
        instructions = load_builtin_instructions(lang)
        text = instructions.text
        # Check for severity mentions
        assert any(sev in text for sev in ["CRITICAL", "HIGH", "MEDIUM", "LOW"])
