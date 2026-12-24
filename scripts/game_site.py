#!/usr/bin/env python3
"""HTML and JSON payloads for the scan-and-score pages."""

from __future__ import annotations

from awlib import ROOT, SITE, load_json
from scanlib import (
    POINTS_PATH,
    catalog_contributors,
    existing_scan_best,
    iter_scan_dirs,
    part_slug_for,
    rules_payload,
    wanted_items,
)


def ledger() -> dict:
    if POINTS_PATH.exists():
        return load_json(POINTS_PATH)
    return {"contributors": {}, "pending": [], "finalized": [], "history": []}


def leaderboard_payload() -> dict:
    data = ledger()
    rows = []
    for github, rec in (data.get("contributors") or {}).items():
        if not github:
            continue
        rows.append(
            {
                "github": github,
                "finalized_points": int(rec.get("finalized_points") or 0),
                "pending_points": int(rec.get("pending_points") or 0),
                "scans": rec.get("scans") or [],
                "url": f"{SITE['site_url']}/contributors/{github}",
            }
        )
    rows.sort(key=lambda row: (-row["finalized_points"], -row["pending_points"], row["github"]))
    return {
        "policy": "bragging-rights",
        "note": "Scan points are bragging rights only. The board lists finalized points after merge and community review.",
        "updated_at": data.get("updated_at"),
        "leaders": rows,
        "catalog_contributors": catalog_contributors(),
    }


def wanted_payload() -> dict:
    items = wanted_items()
    return {
        "policy": "bragging-rights",
        "note": "Points available are the maximum award for that listing. A scan still has to pass verification.",
        "count": len(items),
        "items": items,
    }


def scan_history_for_part(part: dict) -> dict:
    slug = part_slug_for(part["manufacturer"]["name"], part["mpn"])
    history = []
    for part_slug, submission_id, folder in iter_scan_dirs():
        if part_slug != slug:
            continue
        score_path = folder / "score.json"
        meta = load_json(folder / "meta.json")
        report = load_json(score_path) if score_path.exists() else {}
        history.append(
            {
                "submission_id": submission_id,
                "contributor_github": meta.get("contributor_github"),
                "quality_score": report.get("quality_score"),
                "points": report.get("points"),
                "passed": report.get("passed"),
                "created_at": meta.get("created_at"),
            }
        )
    history.sort(key=lambda row: float(row.get("quality_score") or 0), reverse=True)
    return {
        "part_slug": slug,
        "current_best_scan": existing_scan_best(slug),
        "history": history,
    }


def render_leaderboard(e) -> str:
    payload = leaderboard_payload()
    leaders = payload["leaders"]
    if leaders:
        rows = "".join(
            f"<tr><td class='dim'>{i}</td><td><a href='/contributors/{e(row['github'])}'>{e(row['github'])}</a></td>"
            f"<td class='dim'>{e(row['finalized_points'])}</td><td class='dim'>{e(row['pending_points'])}</td>"
            f"<td>{e(len(row['scans']))}</td></tr>"
            for i, row in enumerate(leaders, start=1)
        )
        table = (
            "<table><thead><tr><th>Rank</th><th>Contributor</th><th>Finalized</th>"
            "<th>Pending</th><th>Scans</th></tr></thead><tbody>"
            + rows
            + "</tbody></table>"
        )
    else:
        table = (
            "<div class='empty'>"
            "<p>No verified scan points yet.</p>"
            "<p>The board stays empty until a maintainer merges a scan and community votes do not flag it. "
            "No placeholder names or invented totals are shown.</p>"
            "</div>"
        )
    catalog_rows = "".join(
        f"<tr><td>{e(row['name'])}</td><td class='dim'>{e(row['catalog_submissions'])}</td></tr>"
        for row in payload["catalog_contributors"]
    )
    return f"""
    <div class="kicker">Scan and score</div>
    <h1>Leaderboard</h1>
    <p class="lede">Verified scans earn bragging-rights points. There is no money, prize, or payout. Finalized points appear only after a maintainer merge and community review.</p>
    {table}
    <p class="meta"><a href="/api/leaderboard.json">/api/leaderboard.json</a> · <a href="/docs/scoring">How scoring works</a></p>
    <section>
      <div class="kicker">Existing catalog contributions</div>
      <h2>Shelf authors already on record</h2>
      <p>These names come from catalog submission records. They are not scan-point totals.</p>
      <table>
        <thead><tr><th>Author</th><th>Catalog submissions</th></tr></thead>
        <tbody>{catalog_rows}</tbody>
      </table>
    </section>
    """


def render_wanted(e) -> str:
    payload = wanted_payload()
    rows = []
    for item in payload["items"]:
        page = item.get("page")
        name = f"<a href='{e(page)}'>{e(item['name'])}</a>" if page else e(item["name"])
        rows.append(
            "<tr>"
            f"<td>{e(item['manufacturer'])}</td>"
            f"<td class='dim'>{e(item['part_number'])}</td>"
            f"<td>{name}</td>"
            f"<td>{e(item['kind'].replace('_', ' '))}</td>"
            f"<td class='dim'>{e(item['points_available'])}</td>"
            f"<td>{e(item['reason'])}</td>"
            "</tr>"
        )
    return f"""
    <div class="kicker">Wanted</div>
    <h1>Parts that still need a better scan</h1>
    <p class="lede">This board lists hidden draft parts, published parts with no verified scan, and related manufacturer part numbers that are not modeled yet. Points shown are the maximum award. A scan still has to pass verification.</p>
    <p class="meta">{e(payload['count'])} listings · <a href="/api/wanted.json">/api/wanted.json</a></p>
    <table class="wanted">
      <thead><tr><th>Maker</th><th>MPN</th><th>Name</th><th>Kind</th><th>Points available</th><th>Why it is listed</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    """


def render_contributor(e, github: str) -> str | None:
    payload = leaderboard_payload()
    rec = next((row for row in payload["leaders"] if row["github"].lower() == github.lower()), None)
    data = ledger()
    awards = [
        row
        for row in (data.get("finalized") or []) + (data.get("pending") or [])
        if str(row.get("contributor_github") or "").lower() == github.lower()
    ]
    if rec is None and not awards:
        return None
    rows = "".join(
        "<tr>"
        f"<td class='dim'>{e(row.get('id'))}</td>"
        f"<td>{e(row.get('part_number'))}</td>"
        f"<td class='dim'>{e(row.get('quality_score'))}</td>"
        f"<td class='dim'>{e(row.get('points'))}</td>"
        f"<td>{e(row.get('status'))}</td>"
        "</tr>"
        for row in awards
    ) or "<tr><td colspan='5'>No scan awards recorded.</td></tr>"
    finalized = 0 if rec is None else rec["finalized_points"]
    pending = 0 if rec is None else rec["pending_points"]
    return f"""
    <div class="kicker">Contributor</div>
    <h1>{e(github)}</h1>
    <p class="lede">Finalized scan points: {e(finalized)}. Pending: {e(pending)}. Points are bragging rights only.</p>
    <table>
      <thead><tr><th>Scan</th><th>Part number</th><th>Quality</th><th>Points</th><th>Status</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
    """


def render_scoring(e) -> str:
    rules = rules_payload()
    weights = "".join(
        f"<tr><td>{e(name.replace('_', ' '))}</td><td class='dim'>{e(weight)}</td></tr>"
        for name, weight in rules["quality_weights"].items()
    )
    return f"""
    <div class="kicker">How scoring works</div>
    <h1>Scan, verify, then earn points</h1>
    <p class="lede">People scan a real product, open a pull request, and CI scores the capture. Points come from a new unique part number, or from a better scan that beats the current best. Points are bragging rights only. Zach has not approved money, prizes, or payouts.</p>
    <h2>Quality score</h2>
    <table>
      <thead><tr><th>Check</th><th>Weight</th></tr></thead>
      <tbody>{weights}</tbody>
    </table>
    <h2>Awards</h2>
    <p>New unique part number: <span class="dim">{e(rules['new_part']['formula'])}</span>.</p>
    <p>Better scan of an existing part: <span class="dim">{e(rules['improvement']['formula'])}</span>. The scan must beat the current best.</p>
    <h2>Human verification</h2>
    <ul>
      <li>A maintainer must merge the pull request.</li>
      <li>Community votes must not flag the scan.</li>
    </ul>
    <h2>Catalog rank</h2>
    <p>Shelf models still use the catalog formula in <a href="/docs/scoring.md">docs/SCORING.md</a>. Manufacturer verified models rank above community submissions.</p>
    <p class="meta"><a href="/api/rules.json">/api/rules.json</a> · <a href="/docs/submissions.md">Submission contract</a> · <a href="/docs/scan-scoring.md">Scan scoring notes</a></p>
    """


def crown_block(e, part: dict) -> str:
    info = scan_history_for_part(part)
    best = info.get("current_best_scan")
    if best:
        crown = (
            f"<p class='crown'><span class='badge best'>Current best scan</span> "
            f"<span class='dim'>{e(best['submission_id'])}</span> · quality {e(best['quality_score'])}</p>"
        )
    else:
        crown = (
            "<p class='crown'><span class='badge'>No verified scan yet</span> "
            "The catalog model remains the current best until a scan beats it.</p>"
        )
    if info["history"]:
        rows = "".join(
            "<tr>"
            f"<td class='dim'>{e(row['submission_id'])}</td>"
            f"<td>{e(row.get('contributor_github'))}</td>"
            f"<td class='dim'>{e(row.get('quality_score'))}</td>"
            f"<td class='dim'>{e(row.get('points'))}</td>"
            f"<td>{e(row.get('created_at'))}</td>"
            "</tr>"
            for row in info["history"]
        )
        history = (
            "<table><thead><tr><th>Scan</th><th>Contributor</th><th>Quality</th>"
            "<th>Points</th><th>Captured</th></tr></thead><tbody>"
            + rows
            + "</tbody></table>"
        )
    else:
        history = "<p>No scan submissions are on record for this part.</p>"
    return f"""
    <section class="compare">
      <div class="kicker">Scan crown</div>
      <h2>Current best</h2>
      {crown}
      <h3>Score history</h3>
      {history}
    </section>
    """
