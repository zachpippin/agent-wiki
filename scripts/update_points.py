#!/usr/bin/env python3
"""Rebuild data/points.json from merged scan submissions and vote flags.

Points finalize only after a maintainer merge and only when community votes
do not flag the scan. Without a GitHub token, merged scans stay pending.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from awlib import ROOT, SITE, load_json
from scanlib import POINTS_PATH, iter_scan_dirs, utc_now
from verify_submission import verify_folder
from scanlib import catalog_index

FLAG_LABEL = "flagged"


def github_get(url: str, token: str):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "agent-wiki-points",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def vote_state(issue_number: int | None, token: str, repo: str) -> dict:
    if not issue_number or not token:
        return {"flagged": False, "checked": False, "reason": "vote issue not checked"}
    try:
        issue = github_get(f"https://api.github.com/repos/{repo}/issues/{issue_number}", token)
    except urllib.error.HTTPError as exc:
        return {"flagged": False, "checked": False, "reason": f"vote issue lookup failed: {exc.code}"}
    labels = {str(label.get("name") or "").lower() for label in issue.get("labels") or []}
    reactions = issue.get("reactions") or {}
    plus = int(reactions.get("+1") or 0)
    minus = int(reactions.get("-1") or 0)
    flagged = FLAG_LABEL in labels or minus > plus
    return {
        "flagged": flagged,
        "checked": True,
        "plus": plus,
        "minus": minus,
        "labels": sorted(labels),
        "reason": "flagged by community votes" if flagged else "votes did not flag the scan",
    }


def load_ledger() -> dict:
    if POINTS_PATH.exists():
        return load_json(POINTS_PATH)
    return {
        "updated_at": None,
        "policy": "bragging-rights",
        "contributors": {},
        "pending": [],
        "finalized": [],
        "history": [],
    }


def main():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    repo = os.environ.get("GITHUB_REPOSITORY") or SITE["repo"]
    previous = load_ledger()
    previous_votes = {
        row.get("id"): row.get("vote_issue")
        for row in (previous.get("pending") or []) + (previous.get("finalized") or [])
        if row.get("id")
    }
    index = catalog_index()
    pending = []
    finalized = []
    history = []
    contributors = {}

    for part_slug, submission_id, folder in iter_scan_dirs():
        report = verify_folder(folder, index)
        meta = load_json(folder / "meta.json")
        github = meta.get("contributor_github")
        award_id = f"{part_slug}/{submission_id}"
        vote_issue = None
        vote_path = folder / "vote.json"
        if vote_path.exists():
            vote_issue = (load_json(vote_path) or {}).get("vote_issue")
        vote_issue = vote_issue or previous_votes.get(award_id)
        votes = vote_state(vote_issue, token, repo)
        merged = True
        entry = {
            "id": award_id,
            "part_slug": part_slug,
            "submission_id": submission_id,
            "contributor_github": github,
            "part_number": meta.get("part_number"),
            "manufacturer": meta.get("manufacturer"),
            "quality_score": report.get("quality_score"),
            "points": report.get("points") if report.get("passed") else 0,
            "award": report.get("award"),
            "passed": report.get("passed"),
            "vote_issue": vote_issue,
            "votes": votes,
            "merged": merged,
        }
        contributor = contributors.setdefault(
            github,
            {
                "github": github,
                "finalized_points": 0,
                "pending_points": 0,
                "scans": [],
            },
        )
        contributor["scans"].append(award_id)
        can_finalize = (
            report.get("passed")
            and merged
            and votes.get("checked")
            and not votes.get("flagged")
            and int(entry["points"] or 0) > 0
        )
        if can_finalize:
            entry["status"] = "finalized"
            finalized.append(entry)
            contributor["finalized_points"] += int(entry["points"])
        else:
            entry["status"] = "pending"
            if votes.get("flagged"):
                entry["hold_reason"] = "community votes flagged this scan"
            elif not votes.get("checked"):
                entry["hold_reason"] = "waiting for vote review"
            elif not report.get("passed"):
                entry["hold_reason"] = "verification failed"
            else:
                entry["hold_reason"] = "no points to finalize"
            pending.append(entry)
            contributor["pending_points"] += int(entry["points"] or 0)
        history.append(
            {
                "id": award_id,
                "status": entry["status"],
                "points": entry["points"],
                "at": utc_now(),
            }
        )

    ledger = {
        "updated_at": utc_now(),
        "policy": "bragging-rights",
        "note": "Scan points are bragging rights only. No money, prizes, or payouts. Points finalize after a maintainer merge and only when community votes do not flag the scan.",
        "contributors": contributors,
        "pending": pending,
        "finalized": finalized,
        "history": history,
    }
    POINTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    POINTS_PATH.write_text(json.dumps(ledger, indent=2) + "\n")
    print(f"wrote {POINTS_PATH}: {len(finalized)} finalized, {len(pending)} pending")
    return 0


if __name__ == "__main__":
    sys.exit(main())
