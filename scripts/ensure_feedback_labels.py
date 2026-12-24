#!/usr/bin/env python3
"""Create the model-feedback and triaged labels if they are missing."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

from awlib import SITE

LABELS = (
    {
        "name": "model-feedback",
        "color": "B45309",
        "description": "Report a problem with a published catalog model",
    },
    {
        "name": "triaged",
        "color": "1F4D38",
        "description": "Model feedback has been reviewed",
    },
)


def request(method: str, url: str, token: str, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "agent-wiki-feedback",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            body = response.read().decode("utf-8")
            return response.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8") if exc.fp else ""
        return exc.code, body


def main():
    token = os.environ.get("GITHUB_TOKEN") or ""
    repo = os.environ.get("GITHUB_REPOSITORY") or SITE["repo"]
    if not token:
        print("skip label ensure: no GitHub token")
        return 0
    for label in LABELS:
        status, _ = request("GET", f"https://api.github.com/repos/{repo}/labels/{label['name']}", token)
        if status == 200:
            print("label exists", label["name"])
            continue
        status, body = request("POST", f"https://api.github.com/repos/{repo}/labels", token, label)
        if status not in {200, 201}:
            print("FAIL could not create label", label["name"], status, body)
            return 1
        print("created label", label["name"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
