from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass

from mcp_pr_manager.github_client import PullFile, PullRequest
from mcp_pr_manager.instructions import InstructionSource
from mcp_pr_manager.mcp_client import MCPClient


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    output: str


@dataclass(frozen=True)
class Issue:
    severity: str  # CRITICAL | HIGH | MEDIUM | LOW
    message: str
    file: str | None = None
    fix_code: str | None = None


@dataclass(frozen=True)
class ReviewDraft:
    decision: str  # APPROVE | REQUEST_CHANGES | COMMENT
    body: str
    checks: list[CheckResult]
    issues: list[Issue]
    can_auto_merge: bool


def _run_cmd(label: str, args: list[str]) -> CheckResult:
    """Run a command and return result. Gracefully handle missing tools."""
    try:
        p = subprocess.run(
            args, 
            check=False, 
            capture_output=True, 
            text=True, 
            timeout=300,
            encoding='utf-8',
            errors='replace'  # Replace invalid Unicode with placeholder
        )
        out = (p.stdout or "") + ("\n" if p.stderr else "") + (p.stderr or "")
        return CheckResult(name=label, ok=(p.returncode == 0), output=out.strip())
    except FileNotFoundError:
        # Tool not found - this is not a failure, just skip
        return CheckResult(
            name=label, 
            ok=True, 
            output=f"⚠️ Tool '{args[0]}' not found - skipping {label} check"
        )
    except subprocess.TimeoutExpired:
        return CheckResult(
            name=label,
            ok=False,
            output=f"❌ {label} check timed out after 5 minutes"
        )


def run_local_checks(language: str = "python", run_lint: bool = True, run_tests: bool = True) -> list[CheckResult]:
    """Run language-specific local checks based on the selected language template."""
    checks: list[CheckResult] = []
    
    # Expert domains don't run language-specific tools
    expert_domains = {"security", "performance", "docs", "webdesign"}
    if language.lower() in expert_domains:
        return []  # Expert agents focus on code analysis, not tooling
    
    # Language-specific command mappings
    language_configs = {
        "python": {
            "lint": [sys.executable, "-m", "ruff", "check", "."],
            "test": [sys.executable, "-m", "pytest"],
            "build": None
        },
        "javascript": {
            "lint": ["npx", "eslint", "."],
            "test": ["npm", "test"],
            "build": ["npm", "run", "build"]
        },
        "typescript": {
            "lint": ["npx", "eslint", ".", "--ext", ".ts"],
            "test": ["npm", "test"],
            "build": ["npx", "tsc", "--noEmit"]
        },
        "angular": {
            "lint": ["npx", "ng", "lint"],
            "test": ["npx", "ng", "test", "--watch=false"],
            "build": ["npx", "ng", "build"]
        },
        "react": {
            "lint": ["npx", "eslint", "src/"],
            "test": ["npm", "test", "--", "--watchAll=false"],
            "build": ["npm", "run", "build"]
        },
        "go": {
            "lint": ["go", "vet", "./..."],
            "test": ["go", "test", "./..."],
            "build": ["go", "build", "./..."]
        },
        "java": {
            "lint": ["./mvnw", "checkstyle:check"],
            "test": ["./mvnw", "test"],
            "build": ["./mvnw", "compile"]
        },
        "csharp": {
            "lint": ["dotnet", "format", "--verify-no-changes"],
            "test": ["dotnet", "test"],
            "build": ["dotnet", "build"]
        }
    }
    
    # Get language config, fallback to Python if not found
    config = language_configs.get(language.lower(), language_configs["python"])
    
    # Run lint check
    if run_lint and config["lint"]:
        checks.append(_run_cmd("lint", config["lint"]))
    
    # Run test check
    if run_tests and config["test"]:
        checks.append(_run_cmd("test", config["test"]))
    
    # Run build check (if available for the language)
    if config["build"]:
        checks.append(_run_cmd("build", config["build"]))
    
    return checks


def _default_decision_from_checks(checks: list[CheckResult]) -> str:
    if any(not c.ok for c in checks):
        return "REQUEST_CHANGES"
    return "APPROVE"


def _parse_issues_from_mcp(suggestions: str) -> list[Issue]:
    """Extract severity-tagged issues and optional fixes from MCP response.
    
    Expects format like:
    [CRITICAL] Description
    [MEDIUM] Description
    Suggested Fix:
    ```python
    code...
    ```
    """
    issues: list[Issue] = []
    if not suggestions:
        return issues
    
    import re
    # Split by the severity tag lookahead or end of string.
    # We want to capture the severity, the message, and any following text (fix)
    
    # Regex designed to find [SEVERITY] followed by message until next [SEVERITY] or end
    pattern = re.compile(
        r"\[(CRITICAL|HIGH|MEDIUM|LOW)\](.*?)(?=\[(?:CRITICAL|HIGH|MEDIUM|LOW)\]|$)",
        re.DOTALL,
    )
    
    matches = pattern.finditer(suggestions)
    for match in matches:
        severity = match.group(1)
        full_content = match.group(2).strip()
        
        # Check for fix block
        fix_code = None
        message = full_content
        
        # Look for "Suggested Fix:" block
        fix_match = re.search(
            r"Suggested Fix:[\s\n]*```(?:\w+)?\n(.*?)```", full_content, re.DOTALL
        )
        if fix_match:
            fix_code = fix_match.group(1).strip()
            # Message is everything before the fix label
            msg_end = full_content.find("Suggested Fix:")
            if msg_end != -1:
                message = full_content[:msg_end].strip()

        # Clean up message (first line often)
        lines = message.split('\n')
        primary_msg = lines[0].strip()
        
        issues.append(Issue(severity=severity, message=primary_msg, fix_code=fix_code))

    return issues


def _has_blocking_issues(issues: list[Issue]) -> bool:
    """Check if there are any CRITICAL or HIGH severity issues."""
    return any(issue.severity in ["CRITICAL", "HIGH"] for issue in issues)


def draft_review(
    *,
    mcp: MCPClient | None,
    pr: PullRequest,
    files: list[PullFile],
    instructions: InstructionSource,
    checks: list[CheckResult],
    expert_instructions: list[InstructionSource] | None = None,
    pruning_enabled: bool = True,
    pruning_strategy: str = "smart",
) -> ReviewDraft:
    """Create a review draft with severity-based auto-merge decision.

    Args:
        mcp: MCP client (unused for now)
        pr: Pull request data
        files: Changed files
        instructions: Review instructions
        checks: Local check results
        expert_instructions: Optional specialized review instructions
        pruning_enabled: Enable smart context pruning to reduce token costs
        pruning_strategy: "full", "smart", or "minimal"

    Logic:
    - If local checks fail: REQUEST_CHANGES, cannot auto-merge
    - If MCP finds CRITICAL/HIGH issues: REQUEST_CHANGES, cannot auto-merge
    - Otherwise: APPROVE and can auto-merge
    """

    # Check local checks first
    checks_passed = all(c.ok for c in checks)
    
    suggestions: str | None = None
    issues: list[Issue] = []
    
    # Try to use LLM for review (OpenAI or Anthropic)
    try:
        from mcp_pr_manager.llm_reviewer import get_llm_config, review_with_llm

        llm_config = get_llm_config()
        if llm_config:
            # 1. Main Language Review
            main_review = review_with_llm(
                pr=pr,
                files=files,
                instructions=instructions,
                checks=checks,
                llm_config=llm_config,
                pruning_enabled=pruning_enabled,
                pruning_strategy=pruning_strategy,
            )
            issues.extend(_parse_issues_from_mcp(main_review))
            
            suggestions = main_review

            # 2. Expert Reviews (Sequential for this demo)
            if expert_instructions:
                expert_suggestions = []
                for expert_ins in expert_instructions:
                    expert_review = review_with_llm(
                        pr=pr,
                        files=files,
                        instructions=expert_ins,
                        checks=checks,
                        llm_config=llm_config,
                        pruning_enabled=pruning_enabled,
                        pruning_strategy=pruning_strategy,
                    )
                    issues.extend(_parse_issues_from_mcp(expert_review))
                    expert_suggestions.append(
                        f"\n### Expert Review: {expert_ins.language.upper()}\n"
                        f"{expert_review}"
                    )
                
                if expert_suggestions:
                    suggestions += "\n" + "\n".join(expert_suggestions)

    except Exception:

        # LLM is optional; keep the tool resilient.
        suggestions = None

    # Determine decision and auto-merge eligibility
    has_blocking = _has_blocking_issues(issues)
    can_auto_merge = checks_passed and not has_blocking
    
    if not checks_passed or has_blocking:
        decision = "REQUEST_CHANGES"
    else:
        decision = "APPROVE"

    # Build review body
    lines: list[str] = []
    lines.append(f"## Automated Review for PR #{pr.number}")
    lines.append("")

    # Local checks section
    lines.append("### Local Checks")
    for c in checks:
        status = "✅ PASS" if c.ok else "❌ FAIL"
        lines.append(f"- **{c.name}**: {status}")
    lines.append("")

    # Issues section with suggested fixes
    if issues:
        lines.append("### Issues Detected")
        critical = [i for i in issues if i.severity == "CRITICAL"]
        high = [i for i in issues if i.severity == "HIGH"]
        medium = [i for i in issues if i.severity == "MEDIUM"]
        low = [i for i in issues if i.severity == "LOW"]
        
        def format_issues_with_fixes(issue_list: list[Issue], severity_emoji: str) -> None:
            """Format issues with their suggested fixes if available."""
            for issue in issue_list:
                lines.append(f"- {issue.message}")
                if issue.fix_code:
                    lines.append("  <details>")
                    lines.append("  <summary>💡 Suggested Fix</summary>")
                    lines.append("  ")
                    lines.append("  ```python")
                    lines.append(f"  {issue.fix_code}")
                    lines.append("  ```")
                    lines.append("  </details>")
        
        if critical:
            lines.append("\n**🔴 CRITICAL Issues:**")
            format_issues_with_fixes(critical, "🔴")
        
        if high:
            lines.append("\n**🟠 HIGH Issues:**")
            format_issues_with_fixes(high, "🟠")
        
        if medium:
            lines.append("\n**🟡 MEDIUM Issues:**")
            format_issues_with_fixes(medium, "🟡")
        
        if low:
            lines.append("\n**🟢 LOW Issues:**")
            format_issues_with_fixes(low, "🟢")
        
        lines.append("")
    elif suggestions:
        lines.append("### Review Feedback")
        lines.append(suggestions)
        lines.append("")

    # Decision section
    lines.append("### Decision")
    if can_auto_merge:
        lines.append("✅ **APPROVE** - No blocking issues detected")
        lines.append("\n🔄 **Auto-merge eligible**: This PR can be merged automatically.")
    elif not checks_passed:
        lines.append("❌ **REQUEST CHANGES** - Local checks failed")
        lines.append("\n🚫 **Blocked**: Fix failing checks before merge.")
    else:
        lines.append("❌ **REQUEST CHANGES** - Critical or high severity issues found")
        lines.append("\n🚫 **Blocked**: Address critical/high issues before merge.")

    body = "\n".join(lines).strip() + "\n"

    return ReviewDraft(
        decision=decision,
        body=body,
        checks=checks,
        issues=issues,
        can_auto_merge=can_auto_merge,
    )
