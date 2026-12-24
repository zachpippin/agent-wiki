#!/usr/bin/env python3
"""Smoke-test a built or deployed Agent Wiki site.

Usage:
  python3 scripts/smoke_site.py
  python3 scripts/smoke_site.py --base-url https://agentwiki.zachpippin.com
  python3 scripts/smoke_site.py --dist dist
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

from awlib import ROOT, SITE, iter_parts, iter_published_parts, part_url


def fail(errors, message):
    errors.append(message)
    print("FAIL", message)


def fetch(url: str) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": "agent-wiki-smoke"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read() if exc.fp else b""


def local_get(dist: Path, path: str) -> tuple[int, bytes]:
    rel = path.lstrip("/")
    if path.endswith("/") or path == "":
        candidate = dist / rel / "index.html"
    else:
        candidate = dist / rel
        if candidate.is_dir():
            candidate = candidate / "index.html"
    if not candidate.exists() and not path.endswith(".json") and not path.endswith(".txt") and not path.endswith(".md"):
        html_candidate = dist / (rel + "/index.html")
        if html_candidate.exists():
            candidate = html_candidate
        elif (dist / (rel + ".html")).exists():
            candidate = dist / (rel + ".html")
    if not candidate.exists():
        return 404, b""
    return 200, candidate.read_bytes()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="")
    parser.add_argument("--dist", default="")
    args = parser.parse_args()
    dist = Path(args.dist) if args.dist else None
    base = args.base_url.rstrip("/")
    if not base and dist is None:
        dist = ROOT / "dist"
    errors = []

    def get(path: str) -> tuple[int, bytes]:
        if dist is not None:
            return local_get(dist, path)
        return fetch(base + path)

    for path in (
        "/",
        "/catalog",
        "/leaderboard",
        "/wanted",
        "/contributors",
        "/docs/scoring",
        "/api/index.json",
        "/api/lookup.json",
        "/api/leaderboard.json",
        "/api/wanted.json",
        "/api/rules.json",
        "/llms.txt",
        "/schema/submission.schema.json",
        "/schema/catalog-submission.schema.json",
    ):
        status, body = get(path)
        if status != 200 or not body:
            fail(errors, f"{path} returned {status}")

    status, body = get("/leaderboard")
    if status == 200:
        text = body.decode("utf-8", "replace")
        if "No verified scan points yet" not in text and "Finalized" not in text:
            fail(errors, "/leaderboard is missing the empty state or the score table")
        if "placeholder" in text.lower() and "No placeholder names" not in text:
            fail(errors, "/leaderboard looks like it contains placeholder users")

    status, body = get("/wanted")
    if status == 200:
        text = body.decode("utf-8", "replace")
        if "Points available" not in text:
            fail(errors, "/wanted is missing points available")

    status, body = get("/docs/scoring")
    if status == 200:
        text = body.decode("utf-8", "replace")
        if "bragging rights" not in text.lower() and "bragging-rights" not in text.lower():
            fail(errors, "/docs/scoring does not state the bragging-rights policy")

    status, body = get("/api/leaderboard.json")
    if status == 200:
        try:
            payload = json.loads(body)
            if payload.get("policy") != "bragging-rights":
                fail(errors, "/api/leaderboard.json is missing the bragging-rights policy")
            if not isinstance(payload.get("leaders"), list):
                fail(errors, "/api/leaderboard.json leaders is not a list")
        except Exception as exc:
            fail(errors, f"/api/leaderboard.json is not valid JSON: {exc}")

    status, body = get("/api/wanted.json")
    if status == 200:
        try:
            payload = json.loads(body)
            if not payload.get("items"):
                fail(errors, "/api/wanted.json has no wanted items")
        except Exception as exc:
            fail(errors, f"/api/wanted.json is not valid JSON: {exc}")

    status, body = get("/api/rules.json")
    if status == 200:
        try:
            payload = json.loads(body)
            if payload.get("payouts") is not False:
                fail(errors, "/api/rules.json must state that payouts are off")
        except Exception as exc:
            fail(errors, f"/api/rules.json is not valid JSON: {exc}")

    status, body = get("/api/index.json")
    published_ids = []
    if status == 200:
        try:
            index = json.loads(body)
            published_ids = [row["id"] if isinstance(row, dict) else row for row in index.get("parts") or []]
        except Exception as exc:
            fail(errors, f"/api/index.json is not valid JSON: {exc}")

    expected = [part["id"] for _, part in iter_published_parts()]
    for part_id in expected:
        if part_id not in published_ids:
            fail(errors, f"published part {part_id} missing from /api/index.json")
    for part_id in published_ids:
        if part_id not in expected:
            fail(errors, f"index lists {part_id}, which is not a published catalog part")

    draft_ids = [part["id"] for _, part in iter_parts() if part["id"] not in expected]
    for part_id in draft_ids:
        if part_id in published_ids:
            fail(errors, f"draft part {part_id} is listed on the public index")

    for _, part in iter_published_parts():
        path = part_url(part)
        status, body = get(path)
        if status != 200:
            fail(errors, f"{path} returned {status}")
            continue
        text = body.decode("utf-8", "replace")
        if "Report a problem with this model" not in text:
            fail(errors, f"{path} is missing the model feedback link")
        if "Current best" not in text:
            fail(errors, f"{path} is missing the current best scan crown")
        if part["mpn"] not in text:
            fail(errors, f"{path} does not show MPN {part['mpn']}")
        status, body = get(path + ".json")
        if status != 200:
            fail(errors, f"{path}.json returned {status}")
        else:
            try:
                payload = json.loads(body)
                if payload.get("id") != part["id"]:
                    fail(errors, f"{path}.json id mismatch")
            except Exception as exc:
                fail(errors, f"{path}.json is not valid JSON: {exc}")

    status, body = get("/llms.txt")
    if status == 200:
        text = body.decode("utf-8", "replace")
        for part_id in expected:
            slug_path = "/parts/" + part_id
            if slug_path not in text and part_id not in text:
                # llms.txt uses manufacturer and MPN labels, plus the JSON path.
                manufacturer, mpn = part_id.split("/", 1)
                if f"/parts/{manufacturer}/{mpn}.json" not in text:
                    fail(errors, f"llms.txt missing {part_id}")
        for endpoint in ("/api/leaderboard.json", "/api/wanted.json", "/api/rules.json"):
            if endpoint not in text:
                fail(errors, f"llms.txt missing {endpoint}")

    if errors:
        print(f"{len(errors)} smoke failure(s)")
        return 1
    target = str(dist) if dist is not None else base or SITE["site_url"]
    print(f"smoke ok for {target}: {len(expected)} published part(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
