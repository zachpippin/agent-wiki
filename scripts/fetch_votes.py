#!/usr/bin/env python3
"""Read one-upvote-per-account counts from GitHub vote issues.

Each submission may name a vote_issue number. The scheduled Action calls this
script with GITHUB_TOKEN. Only +1 reactions count. GitHub already limits a
reaction type to one per account, which is the anti-gaming rule used here.
"""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone

from awlib import ROOT, iter_assemblies, iter_parts, load_submission

VOTES_PATH = ROOT / "catalog" / "votes.json"


def github_get(url: str, token: str | None):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "agent-wiki"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def main():
    repo = os.environ.get("GITHUB_REPOSITORY", "zachpippin/agent-wiki")
    token = os.environ.get("GITHUB_TOKEN")
    votes = {}
    notes = []
    records = [(part_dir, part["id"], part["submissions"]) for part_dir, part in iter_parts()]
    records += [(assembly_dir, assembly["id"], assembly["submissions"]) for assembly_dir, assembly in iter_assemblies()]
    for part_dir, part_id, submission_ids in records:
        for submission_id in submission_ids:
            submission = load_submission(part_dir, submission_id)
            issue = submission.get("vote_issue")
            key = f"{part_id}/{submission_id}"
            if not issue:
                votes[key] = 0
                notes.append(f"{key}: no vote issue yet")
                continue
            url = f"https://api.github.com/repos/{repo}/issues/{issue}/reactions?per_page=100"
            try:
                reactions = github_get(url, token)
            except Exception as exc:
                notes.append(f"{key}: vote fetch failed: {exc}")
                votes[key] = 0
                continue
            users = {r["user"]["login"] for r in reactions if r.get("content") == "+1" and r.get("user")}
            votes[key] = len(users)
    doc = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": f"github:{repo}",
        "submissions": votes,
        "notes": notes,
    }
    VOTES_PATH.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"wrote {VOTES_PATH}")


if __name__ == "__main__":
    main()
