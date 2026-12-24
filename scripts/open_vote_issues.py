#!/usr/bin/env python3
"""Open a GitHub vote issue for each merged submission that does not have one.

The merge Action runs this with the workflow GITHUB_TOKEN. It creates an issue
labeled vote, then writes the issue number into submission.json. Existing vote
issues are reused when the title already matches the submission.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

from awlib import SITE, iter_assemblies, iter_parts, load_submission, submission_dir

VOTE_LABEL = "vote"


def github_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required to open vote issues")
    return token


def github_request(method: str, url: str, token: str, body: dict | None = None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "agent-wiki",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    last_error = None
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode() or "null")
                link = resp.headers.get("Link") or ""
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode()
            last_error = RuntimeError(f"{method} {url} failed: {exc.code} {detail}")
            if exc.code == 403 and "secondary rate limit" in detail and attempt < 5:
                time.sleep(30 * (attempt + 1))
                continue
            raise last_error from exc
    else:
        raise last_error
    next_url = None
    for part in link.split(","):
        if 'rel="next"' in part:
            next_url = part[part.find("<") + 1 : part.find(">")]
            break
    return payload, next_url


def github_get_all(url: str, token: str):
    items = []
    while url:
        payload, url = github_request("GET", url, token)
        if not isinstance(payload, list):
            raise RuntimeError("expected a list of issues")
        items.extend(payload)
    return items


def vote_catalog_id(record: dict, kind: str) -> str:
    if kind == "assembly":
        return record["slug"]
    return record["id"]


def issue_title(catalog_id: str, submission_id: str) -> str:
    return f"Vote: {catalog_id} / {submission_id}"


def issue_body(catalog_id: str, submission: dict) -> str:
    return (
        "## Submission\n\n"
        f"- Part or manufacturer kit id: {catalog_id}\n"
        f"- Submission id: {submission['id']}\n"
        f"- Author: {submission['author']}\n\n"
        "## How to vote\n\n"
        "React with +1 on this issue to vote for this submission. GitHub counts one +1 per account. "
        "The scheduled score rebuild reads those reactions.\n"
    )


def catalog_records():
    records = []
    for part_dir, part in iter_parts():
        records.append(("part", part_dir, part, vote_catalog_id(part, "part")))
    for assembly_dir, assembly in iter_assemblies():
        records.append(("assembly", assembly_dir, assembly, vote_catalog_id(assembly, "assembly")))
    return records


def existing_issue_map(issues: list[dict]) -> dict[str, int]:
    found = {}
    for issue in issues:
        if issue.get("pull_request"):
            continue
        title = issue.get("title") or ""
        found[title] = issue["number"]
    return found


def write_vote_issue(part_dir, submission_id: str, issue_number: int):
    path = submission_dir(part_dir, submission_id) / "submission.json"
    submission = json.loads(path.read_text())
    submission["vote_issue"] = issue_number
    path.write_text(json.dumps(submission, indent=2) + "\n")


def main():
    dry_run = "--dry-run" in sys.argv
    repo = os.environ.get("GITHUB_REPOSITORY", SITE["repo"])
    token = None if dry_run and not (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")) else github_token()
    issues = []
    if token:
        issues = github_get_all(
            f"https://api.github.com/repos/{repo}/issues?labels={VOTE_LABEL}&state=all&per_page=100",
            token,
        )
    by_title = existing_issue_map(issues)
    opened = []
    reused = []
    skipped = []
    for kind, part_dir, record, catalog_id in catalog_records():
        for submission_id in record["submissions"]:
            submission = load_submission(part_dir, submission_id)
            key = f"{record['id']}/{submission_id}"
            if submission.get("vote_issue"):
                skipped.append(f"{key}: already recorded as #{submission['vote_issue']}")
                continue
            title = issue_title(catalog_id, submission_id)
            alt_title = issue_title(record["id"], submission_id)
            existing = by_title.get(title) or by_title.get(alt_title)
            if existing:
                if not dry_run:
                    write_vote_issue(part_dir, submission_id, existing)
                reused.append(f"{key}: reused #{existing}")
                continue
            if dry_run:
                opened.append(f"{key}: would open {title}")
                continue
            created, _ = github_request(
                "POST",
                f"https://api.github.com/repos/{repo}/issues",
                token,
                {
                    "title": title,
                    "body": issue_body(catalog_id, submission),
                    "labels": [VOTE_LABEL],
                },
            )
            number = created["number"]
            write_vote_issue(part_dir, submission_id, number)
            by_title[title] = number
            opened.append(f"{key}: opened #{number}")
            time.sleep(2)
    for line in skipped + reused + opened:
        print(line)
    print(f"skipped {len(skipped)}, reused {len(reused)}, opened {len(opened)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
