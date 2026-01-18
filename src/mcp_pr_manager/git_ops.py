from __future__ import annotations

import subprocess
from dataclasses import dataclass


class GitError(RuntimeError):
    pass


@dataclass(frozen=True)
class CheckoutResult:
    branch: str


def _run_git(args: list[str]) -> str:
    p = subprocess.run(
        ["git", *args],
        check=False,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0:
        raise GitError(p.stderr.strip() or p.stdout.strip() or f"git failed: {' '.join(args)}")
    return p.stdout.strip()


def ensure_git_repo() -> None:
    out = _run_git(["rev-parse", "--is-inside-work-tree"])
    if out.strip().lower() != "true":
        raise GitError("Not inside a git repository")


def checkout_pull_request(pull_number: int, remote: str = "origin") -> CheckoutResult:
    """Fetch and checkout a PR by number.

    Works for GitHub remotes using the special ref: `pull/<n>/head`.
    """

    ensure_git_repo()
    branch = f"pr-{pull_number}"

    _run_git(["fetch", remote, f"pull/{pull_number}/head:{branch}"])
    _run_git(["checkout", branch])

    return CheckoutResult(branch=branch)
