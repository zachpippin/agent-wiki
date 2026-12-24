#!/usr/bin/env python3
"""Read one-upvote-per-account counts from GitHub vote issues.

Each submission may name a vote_issue number. The scheduled Action calls this
script with GITHUB_TOKEN. Only +1 reactions count. GitHub already limits a
reaction type to one per account, which is the anti-gaming rule used here.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

from awlib import ROOT, SITE, iter_assemblies, iter_parts, load_submission

VOTES_PATH = ROOT / "catalog" / "votes.json"


def github_token() -> str | None:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def github_request(url: str, token: str | None):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "agent-wiki"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode())
        link = resp.headers.get("Link") or ""
    next_url = None
    for part in link.split(","):
        if 'rel="next"' in part:
            next_url = part[part.find("<") + 1 : part.find(">")]
            break
    return payload, next_url


def github_get_all(url: str, token: str | None):
    items = []
    while url:
        payload, url = github_request(url, token)
        if not isinstance(payload, list):
            raise RuntimeError(f"expected a list from {url}")
        items.extend(payload)
    return items


def catalog_records():
    records = []
    for part_dir, part in iter_parts():
        records.append((part_dir, part["id"], part["submissions"]))
    for assembly_dir, assembly in iter_assemblies():
        records.append((assembly_dir, assembly["id"], assembly["submissions"]))
    return records


def main():
    repo = os.environ.get("GITHUB_REPOSITORY", SITE["repo"])
    token = github_token()
    if not token:
        print("FAIL GITHUB_TOKEN is required to read vote issues", file=sys.stderr)
        return 1
    votes = {}
    issues = {}
    notes = []
    errors = []
    for part_dir, part_id, submission_ids in catalog_records():
        for submission_id in submission_ids:
            submission = load_submission(part_dir, submission_id)
            issue = submission.get("vote_issue")
            key = f"{part_id}/{submission_id}"
            issues[key] = issue
            if not issue:
                votes[key] = 0
                notes.append(f"{key}: no vote issue yet")
                continue
            url = f"https://api.github.com/repos/{repo}/issues/{issue}/reactions?per_page=100"
            try:
                reactions = github_get_all(url, token)
            except Exception as exc:
                errors.append(f"{key}: vote fetch failed for issue #{issue}: {exc}")
                continue
            users = {r["user"]["login"] for r in reactions if r.get("content") == "+1" and r.get("user")}
            votes[key] = len(users)
            notes.append(f"{key}: issue #{issue}, {len(users)} vote(s)")
    if errors:
        for message in errors:
            print("FAIL", message, file=sys.stderr)
        return 1
    doc = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": f"github:{repo}",
        "repository": repo,
        "submissions": votes,
        "issues": issues,
        "notes": notes,
    }
    VOTES_PATH.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"wrote {VOTES_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
