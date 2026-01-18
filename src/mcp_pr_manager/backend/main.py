from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from mcp_pr_manager.backend.mcp_service import MCPService
from mcp_pr_manager.config import load_config
from mcp_pr_manager.instructions import SUPPORTED_LANGUAGES


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize MCP client on startup."""
    config = load_config()
    app.state.mcp_service = MCPService(config)
    await app.state.mcp_service.connect()
    yield
    await app.state.mcp_service.disconnect()


app = FastAPI(title="MCP PR Manager Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConfigUpdate(BaseModel):
    github_url: str | None = None
    repo: str | None = None
    mcp_server_url: str | None = None
    instructions_language: str | None = None
    pruning_enabled: bool | None = None
    pruning_strategy: str | None = None


class PRReviewRequest(BaseModel):
    repo: str
    pr_number: int
    language: str | None = None
    run_checks: bool = True
    post_review: bool = False
    enable_security: bool = False
    enable_performance: bool = False
    enable_docs: bool = False
    pruning_enabled: bool = True
    pruning_strategy: str = "smart"  # full, smart, minimal


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/config")
async def get_config():
    """Get current configuration."""
    cfg = load_config()
    return {
        "github_url": cfg.github.url,
        "default_repo": cfg.github.default_repo,
        "mcp_server_url": cfg.mcp.server_url,
        "instructions_language": cfg.instructions.language,
        "supported_languages": list(SUPPORTED_LANGUAGES),
        "pruning_enabled": cfg.pruning.enabled,
        "pruning_strategy": cfg.pruning.strategy,
    }


@app.get("/stats")
async def get_stats():
    """Get aggregated usage statistics."""
    from dataclasses import asdict

    from mcp_pr_manager.stats_store import get_summary
    return asdict(get_summary())


@app.post("/config")
async def update_config(update: ConfigUpdate):
    """Update configuration."""
    from mcp_pr_manager.config import save_config

    cfg = load_config()
    if update.github_url:
        cfg.github.url = update.github_url
    if update.repo:
        cfg.github.default_repo = update.repo
    if update.mcp_server_url:
        cfg.mcp.server_url = update.mcp_server_url
    if update.instructions_language:
        cfg.instructions.language = update.instructions_language

    save_config(cfg)
    return {"status": "updated"}


@app.get("/debug/mcp-tools")
async def debug_mcp_tools():
    """Return MCP tool metadata (for debugging only)."""
    mcp_svc: MCPService = app.state.mcp_service
    if not mcp_svc.mcp_client:
        raise HTTPException(status_code=503, detail="MCP client not connected")

    # Note: This returns only tool metadata (names + schemas) provided by the MCP server.
    return {"tools": getattr(mcp_svc.mcp_client, "_tools", [])}


@app.get("/debug/auth")
async def debug_auth():
    """Return whether expected auth env vars are present.

    This endpoint intentionally does NOT return token values.
    """
    cfg = load_config()
    token_env = cfg.github.token_env
    token = os.environ.get(token_env)
    gh_token = os.environ.get("GH_TOKEN")
    return {
        "token_env": token_env,
        "token_present": bool(token),
        "token_length": len(token) if token else 0,
        "gh_token_present": bool(gh_token),
        "gh_token_length": len(gh_token) if gh_token else 0,
    }


def _parse_mcp_result_payload(result):
    """Best-effort parse of MCP tool result payload.

    The GitHub MCP server often returns JSON serialized into a text content item.
    """
    if isinstance(result, list):
        for item in result:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                s = item["text"].strip()
                if not s:
                    continue
                if s.startswith("[") or s.startswith("{"):
                    try:
                        return json.loads(s)
                    except Exception:
                        return s
                return s
    return result


@app.get("/debug/repo-access/{owner}/{repo}")
async def debug_repo_access(owner: str, repo: str):
    """Diagnose whether the running MCP process can see and read a repository."""
    mcp_svc: MCPService = app.state.mcp_service
    if not mcp_svc.mcp_client:
        raise HTTPException(status_code=503, detail="MCP client not connected")

    full = f"{owner}/{repo}"

    # 1) Repository visibility via search
    search_resp = mcp_svc.mcp_client.call_tool(
        "search_repositories",
        {
            # GitHub repo search supports free text and qualifiers; keep it simple.
            "query": f"{owner}/{repo}",
            "perPage": 5,
            "page": 1,
        },
    )
    search_err = search_resp.get("error")
    search_payload = _parse_mcp_result_payload(search_resp.get("result"))
    search_items = None
    if isinstance(search_payload, dict) and isinstance(search_payload.get("items"), list):
        search_items = search_payload.get("items")

    # 2) Try listing PRs (open)
    prs = None
    prs_error = None
    try:
        prs = await mcp_svc.list_pull_requests(full, include_diffs=False)
    except Exception as e:
        prs_error = str(e)

    # 3) Try fetching a known PR (#2) if PR listing failed/empty (helps debug 404)
    pr2 = None
    pr2_error = None
    try:
        pr2 = await mcp_svc.get_pull_request(full, 2)
    except Exception as e:
        pr2_error = str(e)

    return {
        "repo": full,
        "search_repositories": {
            "ok": search_err is None,
            "error": (
                (search_err.get("message") if isinstance(search_err, dict) else str(search_err))
                if search_err
                else None
            ),
            "item_count": (len(search_items) if isinstance(search_items, list) else None),
            "top_matches": [
                {
                    "full_name": i.get("full_name"),
                    "private": i.get("private"),
                    "html_url": i.get("html_url"),
                }
                for i in (search_items or [])
                if isinstance(i, dict)
            ],
        },
        "list_pull_requests": {
            "ok": prs_error is None,
            "error": prs_error,
            "count": (len(prs) if isinstance(prs, list) else None),
        },
        "get_pull_request_2": {
            "ok": pr2_error is None,
            "error": pr2_error,
            "has_files": bool(pr2 and isinstance(pr2, dict) and pr2.get("files")),
        },
    }


@app.get("/repos/{owner}/{repo}/pulls")
async def list_pulls(owner: str, repo: str, include_diffs: bool = False):
    """List pull requests for a repository."""
    mcp_svc: MCPService = app.state.mcp_service
    try:
        pulls = await mcp_svc.list_pull_requests(f"{owner}/{repo}", include_diffs=include_diffs)
        return {"pulls": pulls}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/repos/{owner}/{repo}/pulls/{pr_number}")
async def get_pull(owner: str, repo: str, pr_number: int):
    """Get PR details."""
    mcp_svc: MCPService = app.state.mcp_service
    try:
        pr_data = await mcp_svc.get_pull_request(f"{owner}/{repo}", pr_number)
        return pr_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/review")
async def run_review(request: PRReviewRequest):
    """Run automated PR review."""
    mcp_svc: MCPService = app.state.mcp_service
    try:
        result = await mcp_svc.review_pull_request(
            repo=request.repo,
            pr_number=request.pr_number,
            language=request.language,
            run_checks=request.run_checks,
            post_review=request.post_review,
            enable_security=request.enable_security,
            enable_performance=request.enable_performance,
            enable_docs=request.enable_docs,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


def run():
    """Entry point for mcp-backend command."""
    import uvicorn

    port = int(os.environ.get("BACKEND_PORT", "8000"))
    uvicorn.run("mcp_pr_manager.backend.main:app", host="0.0.0.0", port=port, reload=True)


if __name__ == "__main__":
    run()
