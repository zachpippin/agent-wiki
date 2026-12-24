#!/usr/bin/env python3
"""Post or update the scan verification comment on a pull request."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

MARKER = "<!-- agent-wiki-scan-score -->"


def github(method: str, url: str, token: str, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "agent-wiki-scan-score",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read().decode("utf-8")
        return json.loads(body) if body else {}


def main():
    token = os.environ.get("GITHUB_TOKEN") or ""
    repo = os.environ.get("GITHUB_REPOSITORY") or ""
    pr = os.environ.get("PR_NUMBER") or ""
    comment_path = Path(os.environ.get("COMMENT_PATH") or "scan-comment.md")
    if not token or not repo or not pr:
        print("missing GITHUB_TOKEN, GITHUB_REPOSITORY, or PR_NUMBER")
        return 1
    body = MARKER + "\n" + comment_path.read_text()
    comments = github("GET", f"https://api.github.com/repos/{repo}/issues/{pr}/comments?per_page=100", token)
    existing = next((row for row in comments if MARKER in str(row.get("body") or "")), None)
    if existing:
        github(
            "PATCH",
            f"https://api.github.com/repos/{repo}/issues/comments/{existing['id']}",
            token,
            {"body": body},
        )
        print(f"updated comment {existing['id']}")
    else:
        created = github(
            "POST",
            f"https://api.github.com/repos/{repo}/issues/{pr}/comments",
            token,
            {"body": body},
        )
        print(f"created comment {created.get('id')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
