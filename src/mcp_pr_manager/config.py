from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomli_w

try:
    import tomllib  # py3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


DEFAULT_CONFIG_FILENAME = ".mcp_pr_manager.toml"


@dataclass
class InstructionSelection:
    """How to select prompt/instructions for a repo's review."""

    language: str | None = None
    file: str | None = None


@dataclass
class GitHubSettings:
    """GitHub connection settings.

    - `url` is the web URL (e.g. https://github.com or https://github.company.com)
    - `api_url` is the REST API base (e.g. https://api.github.com or https://github.company.com/api/v3)
    """

    url: str = "https://github.com"
    api_url: str | None = None
    token_env: str = "GITHUB_TOKEN"
    default_repo: str | None = None


@dataclass
class MCPSettings:
    server_url: str = "http://localhost:8000"


@dataclass
class PruningSettings:
    """Smart context pruning settings to reduce token costs."""

    enabled: bool = True
    strategy: str = "smart"  # Options: "full", "smart", "minimal"


@dataclass
class AppConfig:
    github: GitHubSettings = field(default_factory=GitHubSettings)
    mcp: MCPSettings = field(default_factory=MCPSettings)
    instructions: InstructionSelection = field(default_factory=InstructionSelection)
    pruning: PruningSettings = field(default_factory=PruningSettings)


def default_config_path(cwd: str | Path | None = None) -> Path:
    base = Path(cwd) if cwd is not None else Path.cwd()
    return base / DEFAULT_CONFIG_FILENAME


def _derive_api_url(github_url: str) -> str:
    url = github_url.rstrip("/")
    if url.lower() == "https://github.com" or url.lower().endswith("github.com"):
        return "https://api.github.com"
    return f"{url}/api/v3"


def load_config(path: Path | None = None) -> AppConfig:
    cfg_path = path or default_config_path()

    # Allow a very light .env workflow without forcing it. If python-dotenv is
    # installed, it will populate environment variables.
    try:  # pragma: no cover
        from dotenv import load_dotenv

        load_dotenv(override=False)
    except Exception:
        pass

    if not cfg_path.exists():
        return AppConfig()

    raw = tomllib.loads(cfg_path.read_text(encoding="utf-8"))

    github = raw.get("github", {})
    mcp = raw.get("mcp", {})
    pruning = raw.get("pruning", {})
    instructions = raw.get("instructions", {})

    gh = GitHubSettings(
        url=str(github.get("url", "https://github.com")).rstrip("/"),
        api_url=(str(github["api_url"]) if "api_url" in github and github["api_url"] else None),
        token_env=str(github.get("token_env", "GITHUB_TOKEN")),
        default_repo=(str(github["default_repo"]) if "default_repo" in github else None),
    )
    if gh.api_url is None:
        gh.api_url = _derive_api_url(gh.url)

    return AppConfig(
        github=gh,
        mcp=MCPSettings(server_url=str(mcp.get("server_url", "http://localhost:8000"))),
        instructions=InstructionSelection(
            language=(str(instructions["language"]) if instructions.get("language") else None),
            file=(str(instructions["file"]) if instructions.get("file") else None),
        ),
        pruning=PruningSettings(
            enabled=bool(pruning.get("enabled", True)),
            strategy=str(pruning.get("strategy", "smart")),
        ),
    )


def _strip_nones(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_nones(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_strip_nones(v) for v in obj]
    return obj


def save_config(config: AppConfig, path: Path | None = None) -> Path:
    cfg_path = path or default_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)

    data: dict[str, Any] = {
        "github": {
            "url": config.github.url,
            "api_url": config.github.api_url or _derive_api_url(config.github.url),
            "token_env": config.github.token_env,
            "default_repo": config.github.default_repo,
        },
        "mcp": {"server_url": config.mcp.server_url},
        "pruning": {
            "enabled": config.pruning.enabled,
            "strategy": config.pruning.strategy,
        },
        "instructions": {
            "language": config.instructions.language,
            "file": config.instructions.file,
        },
    }

    cfg_path.write_text(tomli_w.dumps(_strip_nones(data)), encoding="utf-8")
    return cfg_path


def github_token_from_env(config: AppConfig) -> str | None:
    return os.environ.get(config.github.token_env)
