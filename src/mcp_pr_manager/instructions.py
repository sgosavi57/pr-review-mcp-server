from __future__ import annotations

import importlib.resources as importlib_resources
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_LANGUAGES: tuple[str, ...] = (
    "angular",
    "csharp",
    "docs",
    "go",
    "java",
    "javascript",
    "performance",
    "python",
    "react",
    "security",
    "typescript",
    "webdesign",
)


@dataclass(frozen=True)
class InstructionSource:
    language: str
    text: str
    origin: str


def load_builtin_instructions(language: str) -> InstructionSource:
    lang = language.strip().lower()
    if lang not in SUPPORTED_LANGUAGES:
        supported = ", ".join(SUPPORTED_LANGUAGES)
        raise ValueError(f"Unsupported language: {language}. Supported: {supported}")

    pkg = importlib_resources.files("mcp_pr_manager") / "instruction_templates" / f"{lang}.md"
    text = pkg.read_text(encoding="utf-8")
    return InstructionSource(language=lang, text=text, origin=f"builtin:{lang}")


def load_instructions(language: str | None, file: str | None) -> InstructionSource:
    if file:
        p = Path(file)
        text = p.read_text(encoding="utf-8")
        lang = (language or p.stem).lower()
        return InstructionSource(language=lang, text=text, origin=str(p))

    if not language:
        # Default to python if unspecified.
        language = "python"

    return load_builtin_instructions(language)
