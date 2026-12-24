#!/usr/bin/env python3
"""Fail when a published part has an open model-feedback issue that is not triaged.

An issue is triaged when it carries the `triaged` label. The check reads GitHub
issues labeled `model-feedback`. Without a token it exits 0 after printing that
the live issue check was skipped, so local catalog work can continue.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from awlib import SITE, iter_published_parts

FEEDBACK_LABEL = "model-feedback"
TRIAGE_LABEL = "triaged"


def github_get(url: str, token: str):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "agent-wiki-feedback",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def issue_matches_part(issue: dict, part: dict) -> bool:
    haystack = f"{issue.get('title') or ''}\n{issue.get('body') or ''}".lower()
    needles = [
        str(part.get("id") or "").lower(),
        str(part.get("mpn") or "").lower(),
        str(part.get("mpn_slug") or "").lower(),
    ]
    return any(needle and needle in haystack for needle in needles)


def main():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    repo = os.environ.get("GITHUB_REPOSITORY") or SITE["repo"]
    if not token:
        print("skip model-feedback check: no GitHub token")
        return 0
    issues = []
    page = 1
    while True:
        query = urllib.parse.urlencode(
            {"labels": FEEDBACK_LABEL, "state": "open", "per_page": 100, "page": page}
        )
        url = f"https://api.github.com/repos/{repo}/issues?{query}"
        try:
            batch = github_get(url, token)
        except urllib.error.HTTPError as exc:
            if exc.code in {401, 403} and os.environ.get("GITHUB_ACTIONS") != "true":
                print(f"skip model-feedback check: GitHub returned HTTP {exc.code}")
                return 0
            print(f"FAIL could not read model-feedback issues: HTTP {exc.code}")
            return 1
        if not batch:
            break
        issues.extend(item for item in batch if "pull_request" not in item)
        if len(batch) < 100:
            break
        page += 1

    published = [part for _, part in iter_published_parts()]
    errors = []
    for issue in issues:
        labels = {label.get("name") for label in issue.get("labels") or []}
        if TRIAGE_LABEL in labels:
            continue
        matched = [part["id"] for part in published if issue_matches_part(issue, part)]
        if matched:
            errors.append(
                f"issue #{issue.get('number')} is open model feedback for {', '.join(matched)} and is not labeled {TRIAGE_LABEL}"
            )
        else:
            errors.append(
                f"issue #{issue.get('number')} is open model feedback and is not labeled {TRIAGE_LABEL}"
            )
    if errors:
        for message in errors:
            print("FAIL", message)
        print("A part stays published only while its open model-feedback issues are triaged.")
        return 1
    print(f"model-feedback issues triaged: {len(issues)} open")
    return 0


if __name__ == "__main__":
    sys.exit(main())
