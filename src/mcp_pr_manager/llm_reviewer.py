"""LLM-powered code review using OpenAI or Anthropic."""

from __future__ import annotations

import os
from dataclasses import dataclass

from mcp_pr_manager.context_pruner import ContextPruner, PruningStrategy
from mcp_pr_manager.github_client import PullFile, PullRequest
from mcp_pr_manager.instructions import InstructionSource
from mcp_pr_manager.reviewer import CheckResult


@dataclass
class LLMConfig:
    """Configuration for LLM provider."""

    provider: str  # "openai" or "anthropic"
    api_key: str
    model: str  # e.g., "gpt-4" or "claude-3-5-sonnet-20241022"


def get_llm_config() -> LLMConfig | None:
    """Load LLM configuration from environment variables."""
    provider = os.getenv("LLM_PROVIDER", "openai").lower()

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        model = os.getenv("OPENAI_MODEL", "gpt-4o")
    elif provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
    else:
        return None

    if not api_key:
        return None

    return LLMConfig(provider=provider, api_key=api_key, model=model)


def review_with_llm(
    *,
    pr: PullRequest,
    files: list[PullFile],
    instructions: InstructionSource,
    checks: list[CheckResult],
    llm_config: LLMConfig,
    pruning_enabled: bool = True,
    pruning_strategy: str = "smart",
) -> str:
    """Call LLM to review the PR and return severity-tagged feedback.

    Args:
        pr: Pull request data
        files: Changed files in the PR
        instructions: Review instructions/prompt
        checks: Local check results
        llm_config: LLM provider configuration
        pruning_enabled: Enable smart context pruning to reduce tokens
        pruning_strategy: "full", "smart", or "minimal"

    Returns a string with severity-tagged issues like:
    [CRITICAL] SQL injection vulnerability in database.py
    [HIGH] Missing error handling for API calls
    [MEDIUM] Function lacks type hints
    [LOW] Variable name could be more descriptive
    """

    # Initialize pruner if enabled
    pruner = None
    if pruning_enabled:
        try:
            strategy_enum = PruningStrategy(pruning_strategy)
            pruner = ContextPruner(strategy=strategy_enum)
        except ValueError:
            # Invalid strategy, disable pruning
            pruner = None

    # Track token savings
    total_original_lines = 0
    total_pruned_lines = 0

    # Build context for LLM
    context_parts: list[str] = []
    context_parts.append(f"# Pull Request #{pr.number}: {pr.title}")
    if pr.body:
        context_parts.append(f"\n## Description\n{pr.body}")

    context_parts.append("\n## Files Changed")
    for file in files:
        context_parts.append(f"\n### {file.filename} ({file.status})")
        context_parts.append(f"Additions: {file.additions}, Deletions: {file.deletions}")
        if file.patch:
            # Apply smart pruning if enabled
            if pruner and file.status in ("modified", "added"):
                try:
                    # Extract full content from patch (simplified - in production, fetch full file)
                    # For now, we'll prune the patch itself as a proxy
                    pruned_result = pruner.prune_file(file.filename, file.patch)
                    total_original_lines += pruned_result.original_lines
                    total_pruned_lines += pruned_result.pruned_lines
                    
                    patch_to_show = pruned_result.content
                    if pruned_result.reduction_percent > 0:
                        context_parts.append(
                            f"*[Pruned: {pruned_result.reduction_percent}% reduction, "
                            f"{pruned_result.original_lines}→{pruned_result.pruned_lines} lines]*"
                        )
                except Exception:
                    # If pruning fails, fall back to original
                    patch_to_show = file.patch
            else:
                patch_to_show = file.patch
            
            # Limit patch size to avoid token limits
            patch_preview = patch_to_show[:2000] + (
                "...[truncated]" if len(patch_to_show) > 2000 else ""
            )
            context_parts.append(f"\n```diff\n{patch_preview}\n```")

    # Add check results
    context_parts.append("\n## Local Check Results")
    for check in checks:
        status = "PASS" if check.ok else "FAIL"
        context_parts.append(f"- {check.name}: {status}")
        if not check.ok and check.output:
            context_parts.append(f"  Output: {check.output[:500]}")

    context = "\n".join(context_parts)

    # Log pruning statistics if enabled
    if pruner and total_original_lines > 0:
        reduction_pct = ((total_original_lines - total_pruned_lines) / total_original_lines * 100)
        print(
            f"🔍 Context Pruning: {total_original_lines} → {total_pruned_lines} lines "
            f"({reduction_pct:.1f}% reduction)"
        )

    # Build prompt
    prompt = f"""{instructions.text}

---

{context}

---

Analyze this PR and provide your review. For each issue, start the line with a severity tag:
[CRITICAL] for security vulnerabilities, crashes, data loss
[HIGH] for significant bugs, missing critical features
[MEDIUM] for code quality issues, minor bugs
[LOW] for style violations, suggestions

For [MEDIUM] and [LOW] issues that are simple to fix (like typos, missing types,
simple logic errors), provide a suggested fix in a markdown code block immediately
after the issue description. Preface the code block with "Suggested Fix:".

Example format:
[CRITICAL] SQL injection vulnerability in database.py line 45
[HIGH] Missing error handling for network requests
[MEDIUM] Function lacks type hints
Suggested Fix:
```python
def my_func(a: int) -> str:
    pass
```
[LOW] Variable name could be more descriptive
"""

    # Call LLM based on provider
    if llm_config.provider == "openai":
        return _call_openai(prompt, llm_config)
    elif llm_config.provider == "anthropic":
        return _call_anthropic(prompt, llm_config)
    else:
        raise ValueError(f"Unsupported LLM provider: {llm_config.provider}")


def _call_openai(prompt: str, config: LLMConfig) -> str:
    """Call OpenAI API for code review."""
    try:
        import openai
    except ImportError as e:
        raise ImportError(
            "openai package not installed. Install with: pip install openai"
        ) from e

    client = openai.OpenAI(api_key=config.api_key)
    response = client.chat.completions.create(
        model=config.model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an expert code reviewer. "
                    "Analyze code changes and provide severity-tagged feedback."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=2000,
    )

    return response.choices[0].message.content or ""


def _call_anthropic(prompt: str, config: LLMConfig) -> str:
    """Call Anthropic API for code review."""
    try:
        import anthropic
    except ImportError as e:
        raise ImportError(
            "anthropic package not installed. Install with: pip install anthropic"
        ) from e

    client = anthropic.Anthropic(api_key=config.api_key)
    message = client.messages.create(
        model=config.model,
        max_tokens=2000,
        temperature=0.3,
        messages=[{"role": "user", "content": prompt}],
    )

    return message.content[0].text if message.content else ""
