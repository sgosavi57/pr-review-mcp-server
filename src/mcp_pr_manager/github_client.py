from __future__ import annotations

from dataclasses import dataclass

import httpx


class GitHubError(RuntimeError):
    pass


@dataclass(frozen=True)
class PullRequest:
    number: int
    title: str
    body: str | None
    html_url: str


@dataclass(frozen=True)
class PullFile:
    filename: str
    status: str
    additions: int
    deletions: int
    patch: str | None


class GitHubClient:
    """Minimal GitHub REST client for PR operations.

    Supports github.com and GitHub Enterprise via configurable `base_api_url`.
    """

    def __init__(self, base_api_url: str, token: str, timeout_s: float = 30.0) -> None:
        self._base = base_api_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self._base,
            timeout=timeout_s,
            headers={
                "Authorization": f"token {token}",  # GitHub uses 'token' not 'Bearer'
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )

    def close(self) -> None:
        self._client.close()

    def _raise(self, r: httpx.Response) -> None:
        try:
            detail = r.json()
        except Exception:
            detail = r.text
        raise GitHubError(f"GitHub API error {r.status_code}: {detail}")

    def get_pull(self, repo: str, pull_number: int) -> PullRequest:
        r = self._client.get(f"/repos/{repo}/pulls/{pull_number}")
        if r.status_code >= 400:
            self._raise(r)
        j = r.json()
        return PullRequest(
            number=int(j["number"]),
            title=str(j.get("title") or ""),
            body=(str(j["body"]) if j.get("body") is not None else None),
            html_url=str(j.get("html_url") or ""),
        )

    def list_pull_files(self, repo: str, pull_number: int, per_page: int = 100) -> list[PullFile]:
        files: list[PullFile] = []
        page = 1
        while True:
            r = self._client.get(
                f"/repos/{repo}/pulls/{pull_number}/files",
                params={"per_page": per_page, "page": page},
            )
            if r.status_code >= 400:
                self._raise(r)
            batch = r.json()
            if not batch:
                break
            for j in batch:
                files.append(
                    PullFile(
                        filename=str(j.get("filename") or ""),
                        status=str(j.get("status") or ""),
                        additions=int(j.get("additions") or 0),
                        deletions=int(j.get("deletions") or 0),
                        patch=(str(j["patch"]) if j.get("patch") is not None else None),
                    )
                )
            if len(batch) < per_page:
                break
            page += 1
        return files

    def create_issue_comment(self, repo: str, pull_number: int, body: str) -> str:
        r = self._client.post(
            f"/repos/{repo}/issues/{pull_number}/comments",
            json={"body": body},
        )
        if r.status_code >= 400:
            self._raise(r)
        return str(r.json().get("html_url") or "")

    def create_review(self, repo: str, pull_number: int, body: str, event: str) -> str:
        r = self._client.post(
            f"/repos/{repo}/pulls/{pull_number}/reviews",
            json={"body": body, "event": event},
        )
        if r.status_code >= 400:
            self._raise(r)
        return str(r.json().get("html_url") or "")

    def merge_pull_request(
        self,
        repo: str,
        pull_number: int,
        *,
        commit_title: str | None = None,
        commit_message: str | None = None,
        merge_method: str = "merge",
    ) -> dict:
        """Merge a pull request.
        
        Args:
            repo: Repository in format 'owner/repo'
            pull_number: PR number to merge
            commit_title: Title for merge commit (optional)
            commit_message: Message for merge commit (optional)
            merge_method: Merge method - 'merge', 'squash', or 'rebase'
        """
        payload: dict = {"merge_method": merge_method}
        if commit_title:
            payload["commit_title"] = commit_title
        if commit_message:
            payload["commit_message"] = commit_message

        r = self._client.put(
            f"/repos/{repo}/pulls/{pull_number}/merge",
            json=payload,
        )
        if r.status_code >= 400:
            self._raise(r)
        return r.json()
