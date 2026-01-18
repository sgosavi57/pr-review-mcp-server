from __future__ import annotations

import httpx
import respx

from mcp_pr_manager.github_client import GitHubClient


@respx.mock
def test_create_issue_comment():
    base = "https://api.github.test"
    repo = "owner/name"
    pr = 123

    route = respx.post(f"{base}/repos/{repo}/issues/{pr}/comments").mock(
        return_value=httpx.Response(201, json={"html_url": "https://github.test/c/1"})
    )

    gh = GitHubClient(base_api_url=base, token="t")
    url = gh.create_issue_comment(repo, pr, "hello")
    gh.close()

    assert route.called
    assert url == "https://github.test/c/1"
