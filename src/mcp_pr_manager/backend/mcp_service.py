from __future__ import annotations

import json
from typing import Any

from mcp_pr_manager.config import AppConfig, github_token_from_env
from mcp_pr_manager.instructions import load_instructions
from mcp_pr_manager.mcp_client import MCPClient, MCPClientConfig
from mcp_pr_manager.reviewer import draft_review, run_local_checks


class MCPService:
    """Service layer for MCP-based PR operations.

    Wraps MCP client and orchestrates PR workflows by calling GitHub MCP server tools.
    """

    def __init__(self, config: AppConfig):
        self.config = config
        self.mcp_client: MCPClient | None = None

    async def connect(self):
        """Initialize MCP client connection."""
        # Try stdio MCP server first (proper MCP demonstration)
        import platform
        import shutil
        
        # Find the correct npx command for the platform
        npx_cmd = "npx.cmd" if platform.system() == "Windows" else "npx"
        npx_path = shutil.which(npx_cmd)
        
        if npx_path:
            server_cmd = [npx_path, "--yes", "@modelcontextprotocol/server-github"]
        else:
            server_cmd = ["npx", "--yes", "@modelcontextprotocol/server-github"]
        
        stdio_config = MCPClientConfig(
            server_command=server_cmd,
            github_token=github_token_from_env(self.config)
        )
        
        self.mcp_client = MCPClient(stdio_config)
        
        # Attempt stdio connection
        if await self.mcp_client.connect():
            print("Connected to GitHub MCP server via stdio (proper MCP)")
        else:
            raise RuntimeError("Failed to connect to GitHub MCP server via stdio")

    async def disconnect(self):
        """Clean up connections."""
        if self.mcp_client:
            await self.mcp_client.disconnect()

    def _hint_for_not_found(self, repo: str) -> str:
        return (
            "GitHub returned 404 (Not Found). If the repo/PR definitely exists, this is almost always a permissions issue. "
            "If you're using a fine-grained PAT, ensure it has at least: Repository access = the target repo, "
            "Permissions: Pull requests = Read, Contents = Read, Metadata = Read. "
            "If the repo is in an org with SSO, ensure the token is SSO-authorized. "
            f"Repo: {repo}"
        )

    def _raise_on_mcp_error(self, resp: dict[str, Any], *, repo: str) -> None:
        err = resp.get("error")
        if not err:
            return
        msg = str(err.get("message") or err)
        if "Not Found" in msg or "404" in msg:
            raise RuntimeError(f"MCP GitHub error: {msg}. {self._hint_for_not_found(repo)}")
        raise RuntimeError(f"MCP GitHub error: {msg}")

    def _parse_pr_list_content(self, repo: str, content: Any) -> list[dict[str, Any]]:
        """Parse PR list content returned by MCP into a normalized list of dicts."""
        pr_list: list[dict[str, Any]] = []

        def norm_from_pr_dict(pr: dict[str, Any]) -> dict[str, Any]:
            user = pr.get("user") or {}
            return {
                "number": pr.get("number"),
                "title": pr.get("title") or "",
                "html_url": pr.get("html_url") or f"{self.config.github.url}/{repo}/pull/{pr.get('number')}",
                "state": pr.get("state") or "open",
                "author": user.get("login") or pr.get("author") or "unknown",
                "created_at": pr.get("created_at") or "",
                "updated_at": pr.get("updated_at") or "",
            }

        # MCP generally returns result.content: [{"type":"text","text": "[...]"}]
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and "text" in item:
                    text = item.get("text")
                    if isinstance(text, str):
                        s = text.strip()
                        # Prefer JSON payloads
                        if s.startswith("[") or s.startswith("{"):
                            try:
                                parsed = json.loads(s)
                                if isinstance(parsed, list):
                                    for pr in parsed:
                                        if isinstance(pr, dict):
                                            pr_list.append(norm_from_pr_dict(pr))
                                    continue
                            except Exception:
                                pass

                        # Fallback: parse text/markdown using regex
                        import re

                        pr_pattern = r"#(\d+)[:\s-]+([^\n]+)"
                        for num, title in re.findall(pr_pattern, s):
                            pr_list.append(
                                {
                                    "number": int(num),
                                    "title": title.strip(),
                                    "html_url": f"{self.config.github.url}/{repo}/pull/{int(num)}",
                                    "state": "open",
                                    "author": "unknown",
                                    "created_at": "",
                                    "updated_at": "",
                                }
                            )
                elif isinstance(item, dict) and "number" in item and "title" in item:
                    pr_list.append(norm_from_pr_dict(item))
        elif isinstance(content, dict) and "number" in content and "title" in content:
            pr_list.append(norm_from_pr_dict(content))

        # Deduplicate by PR number
        seen: set[int] = set()
        deduped: list[dict[str, Any]] = []
        for pr in pr_list:
            n = pr.get("number")
            if isinstance(n, int) and n not in seen:
                seen.add(n)
                deduped.append(pr)
        return deduped

    async def _get_pull_request_files(self, repo: str, pr_number: int) -> list[dict[str, Any]]:
        if not self.mcp_client:
            raise RuntimeError("MCP client not connected")
        resp = self.mcp_client.call_tool(
            "get_pull_request_files",
            {"repository": repo, "pull_number": pr_number},
        )
        self._raise_on_mcp_error(resp, repo=repo)
        content = resp.get("result")

        # Same pattern: content -> text -> JSON list
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and isinstance(item.get("text"), str):
                    s = item["text"].strip()
                    try:
                        parsed = json.loads(s)
                        if isinstance(parsed, list):
                            return [p for p in parsed if isinstance(p, dict)]
                    except Exception:
                        pass

        if isinstance(content, list) and all(isinstance(x, dict) for x in content):
            return content  # type: ignore[return-value]

        return []

    async def list_pull_requests(self, repo: str, include_diffs: bool = False) -> list[dict[str, Any]]:
        """List PRs for a repo using MCP server (proper MCP demonstration)."""
        if not self.mcp_client:
            raise RuntimeError("MCP client not connected")

        try:
            resp = self.mcp_client.call_tool(
                "list_pull_requests",
                {"repository": repo, "state": "open"},
            )
            self._raise_on_mcp_error(resp, repo=repo)

            content = resp.get("result")
            prs = self._parse_pr_list_content(repo, content)

            if include_diffs and prs:
                for pr in prs:
                    pr_number = pr.get("number")
                    if isinstance(pr_number, int):
                        files = await self._get_pull_request_files(repo, pr_number)
                        pr["files"] = files

            return prs
                        
        except Exception as e:
            raise RuntimeError(f"Failed to list pull requests via MCP: {e}")

    async def get_pull_request(self, repo: str, pr_number: int) -> dict[str, Any]:
        """Get PR details using MCP server."""
        if not self.mcp_client:
            raise RuntimeError("MCP client not connected")

        try:
            pr_resp = self.mcp_client.call_tool(
                "get_pull_request",
                {"repository": repo, "pull_number": pr_number},
            )
            self._raise_on_mcp_error(pr_resp, repo=repo)

            content = pr_resp.get("result")
            pr_data: dict[str, Any] | None = None

            # Try to parse JSON response if returned as text
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and isinstance(item.get("text"), str):
                        s = item["text"].strip()
                        try:
                            parsed = json.loads(s)
                            if isinstance(parsed, dict):
                                pr_data = parsed
                                break
                        except Exception:
                            pass
                    elif isinstance(item, dict) and "number" in item:
                        pr_data = item
                        break

            if pr_data is None:
                pr_data = {} if isinstance(content, dict) else {}

            # Always fetch files explicitly (GitHub PR endpoints usually don't inline file patches)
            files = await self._get_pull_request_files(repo, pr_number)
            pr_data["files"] = files
            return pr_data
        except Exception as e:
            raise RuntimeError(f"Failed to get pull request via MCP: {e}")

    async def review_pull_request(
        self,
        repo: str,
        pr_number: int,
        language: str | None = None,
        run_checks: bool = True,
        post_review: bool = False,
        enable_security: bool = False,
        enable_performance: bool = False,
        enable_docs: bool = False,
        **kwargs,
    ) -> dict[str, Any]:
        """Run automated review using MCP only.
        
        Workflow:
        1. Fetch PR details and files via MCP
        2. Run local checks (ruff, pytest)
        3. Generate review with MCP (includes severity analysis)
        """
        if not self.mcp_client:
            raise RuntimeError("MCP client not connected")

        start_time = __import__("time").time()

        # Get PR details via MCP
        pr_data = await self.get_pull_request(repo, pr_number)

        if not pr_data or not pr_data.get("files"):
            # Prevent generating nonsense reviews when we couldn't retrieve PR details/files.
            raise RuntimeError(
                f"Cannot review PR #{pr_number} for {repo}: failed to retrieve PR details/files from GitHub MCP. "
                f"{self._hint_for_not_found(repo)}"
            )
        
        # Convert dict to PullRequest and PullFile objects for compatibility
        from dataclasses import dataclass

        from mcp_pr_manager.github_client import PullFile
        
        # Create PullRequest object from dict
        @dataclass
        class PRObj:
            number: int
            title: str
            body: str | None
            html_url: str
        
        pr_obj = PRObj(
            number=pr_data.get("number", pr_number),
            title=pr_data.get("title", f"PR #{pr_number}"),
            body=pr_data.get("body", ""),
            html_url=pr_data.get("html_url", f"{self.config.github.url}/{repo}/pull/{pr_number}")
        )
        
        # Convert files dict to PullFile objects
        files_list = []
        for f in pr_data.get("files", []):
            files_list.append(PullFile(
                filename=f.get("filename", ""),
                status=f.get("status", "modified"),
                additions=f.get("additions", 0),
                deletions=f.get("deletions", 0),
                patch=f.get("patch")
            ))
        
        instructions = load_instructions(
            language or self.config.instructions.language,
            self.config.instructions.file,
        )

        # Load expert instructions if requested
        expert_instructions = []
        if enable_security:
            expert_instructions.append(load_instructions("security", None))
        if enable_performance:
            expert_instructions.append(load_instructions("performance", None))
        if enable_docs:
            expert_instructions.append(load_instructions("docs", None))

        checks = run_local_checks(
            language=language, 
            run_lint=run_checks, 
            run_tests=run_checks
        ) if run_checks else []

        # Generate review draft with severity analysis
        draft = draft_review(
            mcp=self.mcp_client,
            pr=pr_obj,
            files=files_list,
            instructions=instructions,
            checks=checks,
            expert_instructions=expert_instructions,
            pruning_enabled=kwargs.get("pruning_enabled", True),
            pruning_strategy=kwargs.get("pruning_strategy", "smart"),
        )

        result: dict[str, Any] = {
            "decision": draft.decision,
            "body": draft.body,
            "checks": [{ "name": c.name, "ok": c.ok, "output": c.output} for c in draft.checks],
            "issues": [
                {
                    "severity": i.severity,
                    "message": i.message,
                    "file": i.file,
                    "fix_code": i.fix_code
                }
                for i in draft.issues
            ],
            "can_auto_merge": draft.can_auto_merge,
        }
        
        # Log statistics
        try:
            from mcp_pr_manager.stats_store import ReviewEvent, log_review
            
            end_time = __import__("time").time()
            issues_map = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
            for i in draft.issues:
                if i.severity in issues_map:
                    issues_map[i.severity] += 1

            log_review(ReviewEvent(
                timestamp=start_time,
                repo=repo,
                pr_number=pr_number,
                duration_s=end_time - start_time,
                decision=draft.decision,
                auto_merged=False,  # No auto-merge in MCP-only mode
                issues_critical=issues_map["CRITICAL"],
                issues_high=issues_map["HIGH"],
                issues_medium=issues_map["MEDIUM"],
                issues_low=issues_map["LOW"],
            ))
        except Exception:
            # Stats failure should not fail request
            pass

        return result
