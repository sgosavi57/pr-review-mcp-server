"""
Smart Context Pruning for LLM Code Reviews.

This module implements AST-based code pruning to reduce token costs
and improve review accuracy by sending only relevant code to the LLM.

Supports:
- Python (ast module)
- JavaScript/TypeScript (regex-based extraction)
- Go (regex-based extraction)
- Other languages (fallback to full content with comment stripping)
"""

import ast
import re
from dataclasses import dataclass
from enum import Enum


class PruningStrategy(Enum):
    """Strategy for context pruning."""

    FULL = "full"  # Send entire file (no pruning)
    SMART = "smart"  # Extract functions, classes, imports (default)
    MINIMAL = "minimal"  # Extract only function signatures and class definitions


@dataclass
class PrunedContent:
    """Result of context pruning."""

    original_lines: int
    pruned_lines: int
    content: str
    reduction_percent: float
    strategy_used: str


class ContextPruner:
    """
    Prune code files to reduce token costs while preserving review quality.
    """

    def __init__(self, strategy: PruningStrategy = PruningStrategy.SMART):
        self.strategy = strategy

    def prune_file(self, filepath: str, content: str) -> PrunedContent:
        """
        Prune file content based on language and strategy.

        Args:
            filepath: Path to the file (used to detect language)
            content: Full file content

        Returns:
            PrunedContent with pruned text and statistics
        """
        if self.strategy == PruningStrategy.FULL:
            return self._no_pruning(content)

        # Detect language and apply appropriate pruning
        if filepath.endswith(".py"):
            return self._prune_python(content)
        elif filepath.endswith((".js", ".jsx", ".ts", ".tsx")):
            return self._prune_javascript(content)
        elif filepath.endswith(".go"):
            return self._prune_go(content)
        else:
            # Fallback: strip comments and blank lines
            return self._prune_generic(content)

    def _no_pruning(self, content: str) -> PrunedContent:
        """Return content as-is (FULL strategy)."""
        lines = content.count("\n") + 1
        return PrunedContent(
            original_lines=lines,
            pruned_lines=lines,
            content=content,
            reduction_percent=0.0,
            strategy_used="full",
        )

    def _prune_python(self, content: str) -> PrunedContent:
        """Prune Python code using AST."""
        original_lines = content.count("\n") + 1

        try:
            tree = ast.parse(content)
        except SyntaxError:
            # If syntax error, return full content to let LLM see the error
            return self._no_pruning(content)

        if self.strategy == PruningStrategy.MINIMAL:
            pruned = self._extract_python_signatures(tree, content)
        else:  # SMART
            pruned = self._extract_python_smart(tree, content)

        pruned_lines = pruned.count("\n") + 1
        reduction = (
            ((original_lines - pruned_lines) / original_lines * 100)
            if original_lines > 0
            else 0
        )

        return PrunedContent(
            original_lines=original_lines,
            pruned_lines=pruned_lines,
            content=pruned,
            reduction_percent=round(reduction, 2),
            strategy_used=self.strategy.value,
        )

    def _extract_python_signatures(self, tree: ast.AST, content: str) -> str:
        """Extract only function/class signatures (MINIMAL strategy)."""
        lines = content.split("\n")
        extracted = []

        # Add imports
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                if hasattr(node, "lineno"):
                    extracted.append(lines[node.lineno - 1])

        if extracted:  # Only add blank line if there were imports
            extracted.append("")

        # Add class and function definitions (signatures only)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if hasattr(node, "lineno"):
                    # Get class definition line
                    class_line = lines[node.lineno - 1]
                    extracted.append(class_line)
                    extracted.append("    ...")  # Placeholder for body
            elif isinstance(node, ast.FunctionDef):
                if hasattr(node, "lineno"):
                    # Get function signature
                    func_line = lines[node.lineno - 1]
                    extracted.append(func_line)
                    extracted.append("    ...")  # Placeholder for body

        return "\n".join(extracted)

    def _extract_python_smart(self, tree: ast.AST, content: str) -> str:
        """Extract functions and classes with full bodies (SMART strategy)."""
        lines = content.split("\n")
        extracted = []

        # Add imports
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                if hasattr(node, "lineno"):
                    extracted.append(lines[node.lineno - 1])

        if extracted:  # Only add blank line if there were imports
            extracted.append("")

        # Add top-level classes and functions with bodies
        for node in tree.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                start = node.lineno - 1
                # Find end of node (next node's start or EOF)
                end = node.end_lineno if hasattr(node, "end_lineno") else start + 1
                extracted.extend(lines[start:end])
                extracted.append("")

        return "\n".join(extracted)

    def _prune_javascript(self, content: str) -> PrunedContent:
        """Prune JavaScript/TypeScript using regex patterns."""
        original_lines = content.count("\n") + 1

        # Extract imports, exports, function/class definitions
        patterns = [
            r"^import\s+.*?;?\s*$",  # import statements
            r"^export\s+.*?;?\s*$",  # export statements
            r"^(export\s+)?(async\s+)?function\s+\w+.*?\{",  # function definitions
            r"^(export\s+)?(class|interface|type)\s+\w+.*?\{",  # class/interface/type
            r"^const\s+\w+\s*=\s*\(.*?\)\s*=>",  # arrow functions
        ]

        extracted = []
        lines = content.split("\n")

        for line in lines:
            line_stripped = line.strip()
            for pattern in patterns:
                if re.match(pattern, line_stripped, re.MULTILINE):
                    extracted.append(line)
                    break

        pruned_content = "\n".join(extracted) if extracted else content
        pruned_lines = pruned_content.count("\n") + 1
        reduction = (
            ((original_lines - pruned_lines) / original_lines * 100)
            if original_lines > 0
            else 0
        )

        return PrunedContent(
            original_lines=original_lines,
            pruned_lines=pruned_lines,
            content=pruned_content,
            reduction_percent=round(reduction, 2),
            strategy_used=self.strategy.value,
        )

    def _prune_go(self, content: str) -> PrunedContent:
        """Prune Go code using regex patterns."""
        original_lines = content.count("\n") + 1

        # Extract package, imports, and function/struct definitions
        patterns = [
            r"^package\s+\w+",  # package declaration
            r"^import\s+(\(|\")",  # import statements
            r"^(type\s+\w+\s+(struct|interface))",  # type definitions
            r"^func\s+(\(\w+\s+\*?\w+\)\s+)?\w+\(",  # function definitions
        ]

        extracted = []
        lines = content.split("\n")
        in_import_block = False

        for line in lines:
            line_stripped = line.strip()

            # Handle multi-line import blocks
            if line_stripped.startswith("import ("):
                in_import_block = True
                extracted.append(line)
                continue
            elif in_import_block:
                extracted.append(line)
                if line_stripped == ")":
                    in_import_block = False
                continue

            for pattern in patterns:
                if re.match(pattern, line_stripped):
                    extracted.append(line)
                    break

        pruned_content = "\n".join(extracted) if extracted else content
        pruned_lines = pruned_content.count("\n") + 1
        reduction = (
            ((original_lines - pruned_lines) / original_lines * 100)
            if original_lines > 0
            else 0
        )

        return PrunedContent(
            original_lines=original_lines,
            pruned_lines=pruned_lines,
            content=pruned_content,
            reduction_percent=round(reduction, 2),
            strategy_used=self.strategy.value,
        )

    def _prune_generic(self, content: str) -> PrunedContent:
        """Generic pruning: strip comments and excessive whitespace."""
        original_lines = content.count("\n") + 1

        lines = content.split("\n")
        extracted = []

        for line in lines:
            stripped = line.strip()
            # Skip blank lines and single-line comments
            if stripped and not stripped.startswith(("#", "//", "/*", "*")):
                extracted.append(line)

        pruned_content = "\n".join(extracted)
        pruned_lines = pruned_content.count("\n") + 1
        reduction = (
            ((original_lines - pruned_lines) / original_lines * 100)
            if original_lines > 0
            else 0
        )

        return PrunedContent(
            original_lines=original_lines,
            pruned_lines=pruned_lines,
            content=pruned_content,
            reduction_percent=round(reduction, 2),
            strategy_used="generic",
        )

    def estimate_tokens(self, content: str) -> int:
        """
        Rough token estimation (1 token ≈ 4 characters for English text).
        
        For more accurate counting, integrate tiktoken (OpenAI) or similar.
        """
        return len(content) // 4
