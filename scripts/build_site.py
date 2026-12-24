#!/usr/bin/env python3
"""Build the static Agent Wiki site into dist/."""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path
from urllib.parse import urlencode

from awlib import ROOT, SITE, file_record, iter_assemblies, iter_published_parts, load_json, load_submission, part_url, submission_dir
from game_site import (
    crown_block,
    leaderboard_payload,
    render_contributor,
    render_leaderboard,
    render_scoring,
    render_wanted,
    scan_history_for_part,
    wanted_payload,
)
from scanlib import rules_payload
from score import main as score_main

DIST = ROOT / "dist"
SCORES = ROOT / "catalog" / "scores.json"


def e(value) -> str:
    return html.escape("" if value is None else str(value))


def page(title: str, body: str, path_hint: str = "") -> str:
    name = SITE["name"]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(title)} · {e(name)}</title>
  <link rel="canonical" href="{e(SITE['site_url'])}{e(path_hint)}">
  <meta property="og:url" content="{e(SITE['site_url'])}{e(path_hint)}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,560;9..144,640&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/site.css">
  <script type="module" src="https://unpkg.com/@google/model-viewer/dist/model-viewer.min.js"></script>
</head>
<body>
  <header class="mast">
    <a class="brand" href="/">{e(name)}<span>Open shelf of dimensioned product models</span></a>
    <nav>
      <a href="/catalog">Catalog</a>
      <a href="/wanted">Wanted</a>
      <a href="/leaderboard">Leaderboard</a>
      <a href="/docs/scoring">Scoring</a>
      <a href="/llms.txt">llms.txt</a>
      <a href="{e(SITE['repo_url'])}">GitHub</a>
    </nav>
  </header>
  <main class="wrap">
    {body}
  </main>
  <footer>
    {e(name)} is an unofficial catalog. Product names identify real parts. Meshes are independently modeled.
    Code is {e(SITE['code_license'])}. Original assets default to {e(SITE['default_asset_license'])}.
    Owner: {e(SITE['owner'])}.
  </footer>
</body>
</html>
"""


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def copy_file(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def submission_payload(base_dir: Path, submission: dict, score_row: dict | None, public_prefix: str) -> dict:
    files = file_record(base_dir, submission)
    public_files = {}
    for key, rec in files.items():
        if key == "generator":
            public_files[key] = rec
            continue
        if rec.get("exists"):
            public_files[key] = {
                "url": f"{public_prefix}/{rec['path']}",
                "bytes": rec["bytes"],
                "sha256": rec["sha256"],
            }
    payload = dict(submission)
    payload["files"] = public_files
    issue = submission.get("vote_issue")
    if issue:
        payload["vote_url"] = f"{SITE['repo_url']}/issues/{issue}"
    if score_row:
        payload["score"] = {
            "automated_score": score_row["automated_score"],
            "vote_issue": score_row.get("vote_issue", issue),
            "vote_count": score_row["vote_count"],
            "vote_score": score_row["vote_score"],
            "rank_score": score_row["rank_score"],
            "components": score_row["components"],
        }
    return payload


def vote_issue_url(submission: dict) -> str | None:
    issue = submission.get("vote_issue")
    if not issue:
        return None
    return f"{SITE['repo_url']}/issues/{issue}"


def vote_line(submission: dict, score: dict) -> str:
    count = score.get("vote_count")
    url = vote_issue_url(submission)
    if url:
        return (
            f"votes {e(count)} · "
            f"<a href='{e(url)}'>vote issue #{e(submission.get('vote_issue'))}</a>"
        )
    return f"votes {e(count)} · vote issue pending"


def md_part(part: dict, submissions: list[dict], best: str) -> str:
    lines = [
        f"# {part['manufacturer']['name']} {part['mpn']}",
        "",
        part["summary"],
        "",
        f"- Identity: `{part['id']}`",
        f"- MPN status: {part['mpn_status']}",
        f"- GTIN: {part.get('gtin') or 'none recorded'} ({part.get('gtin_status')})",
        f"- Best submission: `{best}`",
        f"- JSON: `{part_url(part)}.json`",
        "",
        "## Dimensions",
        "",
    ]
    for item in part["spec_dimensions"]["items"]:
        lines.append(f"- {item['name']}: {item['in']} in / {item['mm']} mm ({item['status']})")
    lines += ["", "## Manufacturer models", "", part["manufacturer_models"]["notes"], ""]
    if part.get("compatible_products"):
        lines += ["## Compatible products", ""]
        for item in part["compatible_products"]:
            lines.append(f"- {item['name']}: {item['note']}")
        lines.append("")
    lines += ["## Submissions", ""]
    for sub in submissions:
        score = sub.get("score") or {}
        vote_url = vote_issue_url(sub)
        vote_bit = f"vote issue {vote_url}" if vote_url else "vote issue pending"
        lines.append(
            f"- `{sub['id']}` by {sub['author']}: automated {score.get('automated_score')}, "
            f"votes {score.get('vote_count')}, {vote_bit}, license {sub['license']['spdx']}"
        )
    lines += ["", "## Disclaimer", "", part["trademark_disclaimer"], ""]
    return "\n".join(lines)


def render_home(parts, assemblies) -> str:
    cards = []
    for part_dir, part in parts:
        best = None
        scores = load_json(SCORES)
        best_id = scores["parts"][part["id"]]["best"]
        preview = f"/files/{part['manufacturer']['slug']}/{part['mpn_slug']}/{best_id}/preview.png"
        cards.append(
            f"""<a class="card" href="{part_url(part)}">
              <img src="{preview}" alt="{e(part['model_name'])} preview">
              <div class="meta">{e(part['manufacturer']['name'])} · {e(part['mpn'])}</div>
              <h2>{e(part['model_name'])}</h2>
              <div class="meta">{len(part['submissions'])} submissions · best {e(best_id)}</div>
            </a>"""
        )
    for assembly_dir, assembly in assemblies:
        cards.append(
            f"""<a class="card" href="/assemblies/{assembly['slug']}">
              <img src="/files/assemblies/{assembly['slug']}/{assembly['submissions'][0]}/preview.png" alt="{e(assembly['name'])} preview">
              <div class="meta">Assembly</div>
              <h2>{e(assembly['name'])}</h2>
              <div class="meta">References {len(assembly['parts'])} parts</div>
            </a>"""
        )
    body = f"""
    <section class="hero">
      <div>
        <div class="kicker">Agent-first catalog</div>
        <h1>Grab the model. Do not rebuild the part.</h1>
        <p class="lede">{e(SITE['name'])} is an open shelf of dimensioned 3D models of specific real products. Agents can fetch a GLB, the millimeter envelope, the license, and the sources, instead of spending tokens remodeling a charger or a stand from scratch.</p>
        <p class="lede">Each record is keyed by manufacturer and manufacturer part number. Every page has a JSON twin and a Markdown twin. Submissions are scored in the open and can be compared side by side.</p>
      </div>
      <div>
        <div class="kicker">Lookup</div>
        <p class="dim">/parts/tesla/1734412-02-x</p>
        <p class="dim">/parts/tesla/1734412-02-x.json</p>
        <p class="dim">/api/index.json</p>
        <p class="dim">/api/lookup.json</p>
        <p>No user counts, partner logos, or invented adoption claims are published here.</p>
      </div>
    </section>
    <section>
      <div class="kicker">Seed shelf</div>
      <div class="grid">{''.join(cards)}</div>
    </section>
    """
    return page(SITE["name"], body, "/")


def render_catalog(parts, assemblies) -> str:
    rows = []
    scores = load_json(SCORES)
    for _, part in parts:
        best = scores["parts"][part["id"]]["best"]
        rows.append(
            f"<tr><td><a href='{part_url(part)}'>{e(part['manufacturer']['name'])}</a></td>"
            f"<td class='dim'>{e(part['mpn'])}</td><td>{e(part['model_name'])}</td>"
            f"<td>{len(part['submissions'])}</td><td class='dim'>{e(best)}</td></tr>"
        )
    for _, assembly in assemblies:
        rows.append(
            f"<tr><td>Assembly</td><td class='dim'>{e(assembly['slug'])}</td>"
            f"<td><a href='/assemblies/{assembly['slug']}'>{e(assembly['name'])}</a></td>"
            f"<td>{len(assembly['submissions'])}</td><td class='dim'>assembly</td></tr>"
        )
    body = f"""
    <div class="kicker">Catalog</div>
    <h1>Parts by manufacturer and MPN</h1>
    <table>
      <thead><tr><th>Maker</th><th>MPN</th><th>Name</th><th>Submissions</th><th>Best</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    """
    return page("Catalog", body, "/catalog")


def dim_table(part: dict) -> str:
    rows = []
    for item in part["spec_dimensions"]["items"]:
        rows.append(
            f"<tr><td>{e(item['name'])}</td><td class='dim'>{item['mm']} mm</td>"
            f"<td class='dim'>{item['in']} in</td><td>{e(item['status'])}</td></tr>"
        )
    return "<table class='spec'><thead><tr><th>Dimension</th><th>mm</th><th>in</th><th>Status</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def submission_block(part_or_assembly_id: str, submissions: list[dict], best: str, file_prefix: str) -> str:
    cards = []
    for sub in submissions:
        score = sub.get("score") or {}
        files = sub.get("files") or {}
        glb = (files.get("glb") or {}).get("url", "")
        preview = (files.get("preview") or {}).get("url", "")
        badges = []
        if sub["id"] == best:
            badges.append("<span class='badge best'>Best</span>")
        if sub.get("source_tier") == "manufacturer_verified":
            badges.append("<span class='badge verified'>Manufacturer verified</span>")
        downloads = []
        for key, label in (("glb", "GLB LOD"), ("glb_full", "GLB full"), ("stl", "STL"), ("usdz", "USDZ")):
            if key in files:
                downloads.append(f"<a href='{e(files[key]['url'])}'>{label}</a>")
        cards.append(
            f"""<article class="card">
              <img src="{e(preview)}" alt="{e(sub['id'])} preview">
              <div>{' '.join(badges)}</div>
              <h3>{e(sub['id'])}</h3>
              <p class="meta">{e(sub['author'])} · {e(sub['license']['spdx'])}</p>
              <p>Automated {e(score.get('automated_score'))} · {vote_line(sub, score)} · rank {e(score.get('rank_score'))}</p>
              <div class="viewer-shell"><model-viewer src="{e(glb)}" camera-controls touch-action="pan-y" camera-orbit="35deg 75deg auto" shadow-intensity="0.6" exposure="1" alt="{e(sub['id'])}"></model-viewer></div>
              <div class="downloads">{''.join(downloads)}</div>
              <p>{e(sub.get('accuracy_notes'))}</p>
            </article>"""
        )
    return "<div class='grid'>" + "".join(cards) + "</div>"


def render_part(part_dir: Path, part: dict) -> str:
    scores = load_json(SCORES)["parts"][part["id"]]
    best = scores["best"]
    score_map = {row["id"]: row for row in scores["submissions"]}
    submissions = []
    for sid in part["submissions"]:
        sub = load_submission(part_dir, sid)
        prefix = f"/files/{part['manufacturer']['slug']}/{part['mpn_slug']}/{sid}"
        submissions.append(submission_payload(part_dir, sub, score_map.get(sid), prefix))
    best_sub = next(s for s in submissions if s["id"] == best)
    glb = best_sub["files"]["glb"]["url"]
    downloads = []
    for key, label in (("glb", "GLB"), ("glb_full", "GLB full"), ("stl", "STL"), ("usdz", "USDZ"), ("preview", "Preview")):
        if key in best_sub["files"]:
            downloads.append(f"<a href='{e(best_sub['files'][key]['url'])}'>{label}</a>")
    related = "".join(
        f"<li>{e(item['mpn'])}: {e(item['note'])} ({e(item['status'])})</li>" for item in part.get("related_mpns") or []
    ) or "<li>None recorded.</li>"
    compatible = "".join(
        f"<li>{e(item['name'])}: {e(item['note'])}</li>" for item in part.get("compatible_products") or []
    )
    provenance = "".join(
        f"<li><a href='{e(src['url'])}'>{e(src['title'])}</a> · {e(src.get('date') or 'undated')} · accessed {e(src['accessed'])}</li>"
        for src in part["provenance"]
    )
    feedback_query = urlencode(
        {
            "labels": "model-feedback",
            "title": f"Model feedback: {part['mpn']}",
            "body": (
                f"Part: {part['id']}\n"
                f"MPN: {part['mpn']}\n"
                f"Page: {SITE['site_url']}{part_url(part)}\n\n"
                "What looks wrong with this model?\n"
            ),
        }
    )
    feedback_url = f"{SITE['repo_url']}/issues/new?{feedback_query}"
    body = f"""
    <div class="kicker">{e(part['manufacturer']['name'])} · {e(part['mpn'])} · {e(part['mpn_status'])}</div>
    <h1>{e(part['model_name'])}</h1>
    <p class="lede">{e(part['summary'])}</p>
    <p class="disclaimer">{e(part['trademark_disclaimer'])}</p>
    <div class="part">
      <div>
        <div class="viewer-shell">
          <model-viewer src="{e(glb)}" camera-controls touch-action="pan-y" camera-orbit="35deg 75deg auto" shadow-intensity="0.7" exposure="1" alt="{e(part['model_name'])}"></model-viewer>
        </div>
        <div class="downloads">{''.join(downloads)}</div>
        <p class="meta">Viewer shows the current best submission: {e(best)}. <a href="{part_url(part)}.json">JSON</a> · <a href="{part_url(part)}.md">Markdown</a></p>
        <p class="feedback"><a href="{e(feedback_url)}">Report a problem with this model</a></p>
      </div>
      <div>
        <h2>Dimensions</h2>
        {dim_table(part)}
        <p class="note">{e(part['spec_dimensions']['notes'])}</p>
        <h2>Identity</h2>
        <table class="spec">
          <tr><th>MPN</th><td class="dim">{e(part['mpn'])}</td></tr>
          <tr><th>GTIN</th><td>{e(part.get('gtin') or 'none recorded')} · {e(part.get('gtin_status'))}</td></tr>
          <tr><th>Revision</th><td>{e(part.get('revision') or 'not stated')}</td></tr>
          <tr><th>Official CAD</th><td>{e(part['manufacturer_models']['status'])}</td></tr>
        </table>
      </div>
    </div>
    <section class="compare">
      <div class="kicker">Submissions</div>
      <h2>Side by side</h2>
      <p>Best is chosen by the published rank. Manufacturer verified models, when present, rank above community submissions. Votes use one GitHub +1 per account on the submission vote issue. Formula: <a href="/docs/scoring">scoring</a>.</p>
      {submission_block(part['id'], submissions, best, '')}
    </section>
    <section>
      <h2>Related part numbers</h2>
      <ul>{related}</ul>
      {f"<h2>Compatible products</h2><ul>{compatible}</ul>" if compatible else ""}
      <h2>Provenance</h2>
      <ul>{provenance}</ul>
      <h2>Accuracy</h2>
      <p>{e(part.get('accuracy_notes'))}</p>
      <h2>Manufacturer models</h2>
      <p>{e(part['manufacturer_models']['notes'])}</p>
    </section>
    {crown_block(e, part)}
    """
    return page(f"{part['manufacturer']['name']} {part['mpn']}", body, part_url(part))


def render_assembly(assembly_dir: Path, assembly: dict) -> str:
    scores = load_json(SCORES)["assemblies"][assembly["id"]]
    best = scores["best"]
    score_map = {row["id"]: row for row in scores["submissions"]}
    submissions = []
    for sid in assembly["submissions"]:
        sub = load_submission(assembly_dir, sid)
        prefix = f"/files/assemblies/{assembly['slug']}/{sid}"
        submissions.append(submission_payload(assembly_dir, sub, score_map.get(sid), prefix))
    best_sub = next(s for s in submissions if s["id"] == best)
    parts = "".join(
        f"<li><a href='/parts/{e(p['part_id'])}'>{e(p['part_id'])}</a>: {e(p['role'])}</li>" for p in assembly["parts"]
    )
    body = f"""
    <div class="kicker">Assembly</div>
    <h1>{e(assembly['name'])}</h1>
    <p class="lede">{e(assembly['summary'])}</p>
    <p class="disclaimer">{e(assembly.get('trademark_disclaimer'))}</p>
    <div class="viewer-shell">
      <model-viewer src="{e(best_sub['files']['glb']['url'])}" camera-controls touch-action="pan-y" shadow-intensity="0.7" alt="{e(assembly['name'])}"></model-viewer>
    </div>
    <div class="downloads">
      <a href="{e(best_sub['files']['glb']['url'])}">GLB</a>
      {f"<a href='{e(best_sub['files']['glb_full']['url'])}'>GLB full</a>" if 'glb_full' in best_sub['files'] else ''}
      <a href="/assemblies/{assembly['slug']}.json">JSON</a>
      <a href="/assemblies/{assembly['slug']}.md">Markdown</a>
    </div>
    <h2>Referenced parts</h2>
    <ul>{parts}</ul>
    <h2>Accuracy</h2>
    <p>{e(assembly['accuracy_notes'])}</p>
    {submission_block(assembly['id'], submissions, best, '')}
    """
    return page(assembly["name"], body, f"/assemblies/{assembly['slug']}")


def build_index(parts, assemblies) -> dict:
    scores = load_json(SCORES)
    items = []
    lookup = {"mpn": {}, "gtin": {}, "id": {}}
    for _, part in parts:
        url = part_url(part)
        best = scores["parts"][part["id"]]["best"]
        item = {
            "id": part["id"],
            "manufacturer": part["manufacturer"],
            "mpn": part["mpn"],
            "mpn_status": part["mpn_status"],
            "gtin": part.get("gtin"),
            "model_name": part["model_name"],
            "url": SITE["site_url"] + url,
            "json": SITE["site_url"] + url + ".json",
            "markdown": SITE["site_url"] + url + ".md",
            "path": url,
            "best_submission": best,
            "submissions": part["submissions"],
        }
        items.append(item)
        absolute = SITE["site_url"] + url
        lookup["id"][part["id"]] = absolute
        lookup["mpn"][part["mpn"].lower()] = absolute
        lookup["mpn"][part["mpn_slug"]] = absolute
        for alias in part.get("aliases") or []:
            lookup["mpn"][alias.lower()] = absolute
        if part.get("gtin"):
            lookup["gtin"][str(part["gtin"])] = absolute
    assembly_items = []
    for _, assembly in assemblies:
        assembly_items.append(
            {
                "id": assembly["id"],
                "slug": assembly["slug"],
                "name": assembly["name"],
                "url": f"/assemblies/{assembly['slug']}",
                "json": f"/assemblies/{assembly['slug']}.json",
                "parts": assembly["parts"],
            }
        )
    return {
        "name": SITE["name"],
        "site_url": SITE["site_url"],
        "parts": items,
        "assemblies": assembly_items,
        "lookup": lookup,
    }


def llms_text(index: dict, full: bool) -> str:
    lines = [
        f"# {SITE['name']}",
        "",
        SITE["tagline"],
        "",
        "Agent Wiki publishes dimensioned 3D models of specific real products.",
        "Canonical identity is manufacturer plus manufacturer part number.",
        f"Canonical site: {SITE['site_url']}",
        "Fetch the JSON twin of a part page for dimensions, license, hashes, and submissions.",
        "The MCP server is not hosted. Run python3 mcp/server.py from a clone of the repository.",
        "",
        "## Parts",
        "",
    ]
    for part in index["parts"]:
        lines.append(f"- [{part['manufacturer']['name']} {part['mpn']}]({SITE['site_url']}{part['json']}): {part['model_name']}")
        if full:
            lines.append(f"  - page: {SITE['site_url']}{part['url']}")
            lines.append(f"  - markdown: {SITE['site_url']}{part['markdown']}")
            lines.append(f"  - best: {part['best_submission']}")
    if index["assemblies"]:
        lines += ["", "## Manufacturer kits and bundles", ""]
        for assembly in index["assemblies"]:
            lines.append(f"- [{assembly['name']}]({assembly['json']})")
    lines += [
        "",
        "## Other endpoints",
        "",
        f"- {SITE['site_url']}/api/index.json",
        f"- {SITE['site_url']}/api/lookup.json",
        f"- {SITE['site_url']}/api/leaderboard.json",
        f"- {SITE['site_url']}/api/wanted.json",
        f"- {SITE['site_url']}/api/rules.json",
        f"- {SITE['site_url']}/leaderboard",
        f"- {SITE['site_url']}/wanted",
        f"- {SITE['site_url']}/docs/scoring",
        f"- {SITE['site_url']}/schema/part.schema.json",
        f"- {SITE['site_url']}/schema/submission.schema.json",
        f"- {SITE['site_url']}/schema/catalog-submission.schema.json",
        f"- {SITE['site_url']}/schema/assembly.schema.json",
        f"- {SITE['site_url']}/docs/scoring.md",
        f"- {SITE['site_url']}/docs/submissions.md",
        f"- {SITE['site_url']}/docs/scan-scoring.md",
        "",
    ]
    return "\n".join(lines)


def main():
    score_main()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    copy_file(ROOT / "web" / "site.css", DIST / "site.css")
    for schema in (ROOT / "schema").glob("*.json"):
        copy_file(schema, DIST / "schema" / schema.name)
    for doc in (ROOT / "docs").glob("*"):
        if doc.is_file():
            copy_file(doc, DIST / "docs" / doc.name.lower())
            if doc.suffix == ".md":
                if doc.stem.lower() != "scoring":
                    write(DIST / "docs" / doc.stem.lower() / "index.html", page(doc.stem, f"<pre>{e(doc.read_text())}</pre>", f"/docs/{doc.stem.lower()}"))
                copy_file(doc, DIST / "docs" / f"{doc.stem.lower()}.md")
        elif doc.is_dir() and doc.name == "previews":
            for preview in doc.rglob("*"):
                if preview.is_file():
                    copy_file(preview, DIST / "docs" / "previews" / preview.relative_to(doc))

    parts = list(iter_published_parts())
    assemblies = list(iter_assemblies())
    scores = load_json(SCORES)

    write(DIST / "index.html", render_home(parts, assemblies))
    write(DIST / "catalog" / "index.html", render_catalog(parts, assemblies))
    write(DIST / "leaderboard" / "index.html", page("Leaderboard", render_leaderboard(e), "/leaderboard"))
    write(DIST / "wanted" / "index.html", page("Wanted", render_wanted(e), "/wanted"))
    write(DIST / "docs" / "scoring" / "index.html", page("How scoring works", render_scoring(e), "/docs/scoring"))

    for part_dir, part in parts:
        url = part_url(part).lstrip("/")
        best = scores["parts"][part["id"]]["best"]
        score_map = {row["id"]: row for row in scores["parts"][part["id"]]["submissions"]}
        submissions = []
        for sid in part["submissions"]:
            sub = load_submission(part_dir, sid)
            prefix = f"/files/{part['manufacturer']['slug']}/{part['mpn_slug']}/{sid}"
            submissions.append(submission_payload(part_dir, sub, score_map.get(sid), prefix))
            src_dir = submission_dir(part_dir, sid)
            for key, name in sub["files"].items():
                if key == "generator":
                    continue
                src = src_dir / name
                if src.exists():
                    copy_file(src, DIST / "files" / part["manufacturer"]["slug"] / part["mpn_slug"] / sid / name)
        payload = dict(part)
        payload["best_submission"] = best
        payload["submissions"] = submissions
        payload["scoreboard"] = scores["parts"][part["id"]]
        payload["scan_crown"] = scan_history_for_part(part)
        write(DIST / url / "index.html", render_part(part_dir, part))
        write(DIST / f"{url}.json", json.dumps(payload, indent=2) + "\n")
        write(DIST / f"{url}.md", md_part(part, submissions, best))

    for assembly_dir, assembly in assemblies:
        best = scores["assemblies"][assembly["id"]]["best"]
        score_map = {row["id"]: row for row in scores["assemblies"][assembly["id"]]["submissions"]}
        submissions = []
        for sid in assembly["submissions"]:
            sub = load_submission(assembly_dir, sid)
            prefix = f"/files/assemblies/{assembly['slug']}/{sid}"
            submissions.append(submission_payload(assembly_dir, sub, score_map.get(sid), prefix))
            src_dir = submission_dir(assembly_dir, sid)
            for key, name in sub["files"].items():
                if key == "generator":
                    continue
                src = src_dir / name
                if src.exists():
                    copy_file(src, DIST / "files" / "assemblies" / assembly["slug"] / sid / name)
        payload = dict(assembly)
        payload["best_submission"] = best
        payload["submissions"] = submissions
        write(DIST / "assemblies" / assembly["slug"] / "index.html", render_assembly(assembly_dir, assembly))
        write(DIST / "assemblies" / f"{assembly['slug']}.json", json.dumps(payload, indent=2) + "\n")
        md_lines = [
            f"# {assembly['name']}",
            "",
            assembly["summary"],
            "",
            assembly["accuracy_notes"],
            "",
            "## Submissions",
            "",
        ]
        for sub in submissions:
            score = sub.get("score") or {}
            vote_url = vote_issue_url(sub)
            vote_bit = f"vote issue {vote_url}" if vote_url else "vote issue pending"
            md_lines.append(
                f"- `{sub['id']}` by {sub['author']}: automated {score.get('automated_score')}, "
                f"votes {score.get('vote_count')}, {vote_bit}, license {sub['license']['spdx']}"
            )
        md_lines.append("")
        write(DIST / "assemblies" / f"{assembly['slug']}.md", "\n".join(md_lines))

    index = build_index(parts, assemblies)
    write(DIST / "api" / "index.json", json.dumps(index, indent=2) + "\n")
    write(DIST / "api" / "lookup.json", json.dumps(index["lookup"], indent=2) + "\n")
    write(DIST / "api" / "leaderboard.json", json.dumps(leaderboard_payload(), indent=2) + "\n")
    write(DIST / "api" / "wanted.json", json.dumps(wanted_payload(), indent=2) + "\n")
    write(DIST / "api" / "rules.json", json.dumps(rules_payload(), indent=2) + "\n")
    leaders = leaderboard_payload()["leaders"]
    contributor_links = "".join(
        f"<li><a href='/contributors/{e(row['github'])}'>{e(row['github'])}</a> · {e(row['finalized_points'])} finalized</li>"
        for row in leaders
    ) or "<li>No scan contributors yet.</li>"
    write(
        DIST / "contributors" / "index.html",
        page(
            "Contributors",
            f"<div class='kicker'>Contributors</div><h1>Scan contributors</h1><p>Profile pages appear after a GitHub contributor lands a scan submission.</p><ul>{contributor_links}</ul>",
            "/contributors",
        ),
    )
    for row in leaders:
        body = render_contributor(e, row["github"])
        if body:
            write(DIST / "contributors" / row["github"] / "index.html", page(row["github"], body, f"/contributors/{row['github']}"))
    write(DIST / "llms.txt", llms_text(index, full=False))
    write(DIST / "llms-full.txt", llms_text(index, full=True))
    write(DIST / "CNAME", "agentwiki.zachpippin.com\n")
    write(DIST / ".nojekyll", "")
    print(f"built {DIST}")


if __name__ == "__main__":
    main()
