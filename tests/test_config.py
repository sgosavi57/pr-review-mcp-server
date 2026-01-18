from __future__ import annotations

from pathlib import Path

from mcp_pr_manager.config import AppConfig, default_config_path, load_config, save_config


def test_config_roundtrip(tmp_path: Path):
    cfg = AppConfig()
    cfg.github.url = "https://github.example.com"
    cfg.github.default_repo = "octo-org/octo-repo"
    cfg.mcp.server_url = "http://localhost:9999"
    cfg.instructions.language = "python"

    p = tmp_path / ".mcp_pr_manager.toml"
    save_config(cfg, p)

    loaded = load_config(p)
    assert loaded.github.url == "https://github.example.com"
    assert loaded.github.api_url is not None
    assert loaded.github.default_repo == "octo-org/octo-repo"
    assert loaded.mcp.server_url == "http://localhost:9999"
    assert loaded.instructions.language == "python"


def test_default_config_path_uses_cwd(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert default_config_path() == tmp_path / ".mcp_pr_manager.toml"
