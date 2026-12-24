#!/usr/bin/env python3
"""Verify scan submissions and write a transparent score breakdown.

Usage:
  python3 scripts/verify_submission.py
  python3 scripts/verify_submission.py submissions/<part-slug>/<submission-id>
  python3 scripts/verify_submission.py --comment-out /tmp/scan-comment.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import jsonschema

from awlib import ROOT, load_json, sha256_file
from scanlib import (
    SUBMISSIONS,
    award_points,
    catalog_detail_score,
    catalog_index,
    completeness_score,
    density_score,
    evidence_score,
    existing_scan_best,
    find_catalog_part,
    find_nameplate_photo,
    hole_metrics,
    iter_scan_dirs,
    known_hashes,
    load_scan_mesh,
    load_scan_schema,
    looks_like_install,
    primary_model_path,
    quality_from_components,
    scale_score,
    texture_resolution,
    texture_score,
    utc_now,
)

SCHEMA = load_scan_schema()


def fail_report(folder: Path, errors: list[str], meta: dict | None = None) -> dict:
    return {
        "path": str(folder.relative_to(ROOT)) if folder.is_relative_to(ROOT) else str(folder),
        "passed": False,
        "errors": errors,
        "quality_score": 0,
        "points": 0,
        "award": {"kind": "none", "reason": "failed verification"},
        "meta": meta or {},
        "checked_at": utc_now(),
    }


def verify_folder(folder: Path, index: dict | None = None) -> dict:
    folder = folder.resolve()
    errors = []
    index = index or catalog_index()
    meta_path = folder / "meta.json"
    if not meta_path.exists():
        return fail_report(folder, ["missing meta.json"])
    try:
        meta = load_json(meta_path)
    except Exception as exc:
        return fail_report(folder, [f"meta.json is not valid JSON: {exc}"])
    try:
        jsonschema.validate(meta, SCHEMA)
    except jsonschema.ValidationError as exc:
        errors.append(f"schema: {exc.message}")

    part_slug = folder.parent.name
    submission_id = folder.name
    install = looks_like_install(meta, folder)
    if install:
        errors.append(install)

    model = primary_model_path(folder)
    if model is None:
        errors.append("missing model.usdz and model.glb")
    nameplate = find_nameplate_photo(folder, meta)
    if nameplate is None:
        errors.append("photos/ must include a nameplate or label photo showing the part number")

    declared_hash = str(meta.get("sha256") or "").lower()
    actual_hash = sha256_file(model) if model and model.exists() else ""
    if model and declared_hash and actual_hash and declared_hash != actual_hash:
        errors.append("sha256 does not match the primary model file")
    hashes = known_hashes(index, skip=folder)
    if actual_hash and actual_hash in hashes:
        errors.append(f"duplicate hash already used by {hashes[actual_hash]}")

    mesh = None
    loaded_from = None
    if model is not None:
        try:
            mesh, loaded_from = load_scan_mesh(folder)
        except Exception as exc:
            errors.append(str(exc))
        if mesh is not None and len(mesh.faces) < 1:
            errors.append("mesh has no faces")

    hard_fail = bool(errors)
    catalog = find_catalog_part(meta, part_slug, index)
    part = catalog["part"] if catalog else None
    part_dir = catalog["part_dir"] if catalog else None

    components = {
        "scale": 0.0,
        "geometry_density": 0.0,
        "texture_resolution": 0.0,
        "completeness": 0.0,
        "evidence": 0.0,
        "comparison": 0.0,
    }
    details = {}
    quality = 0.0
    comparison = {"catalog_part": None if not part else part["id"], "current_best_scan": None}

    if mesh is not None and model is not None:
        scale, scale_detail = scale_score(mesh, meta, part)
        density, density_detail = density_score(mesh, loaded_from or model)
        textures = texture_resolution(folder, mesh)
        tex, tex_detail = texture_score(textures, str(meta.get("capture_method") or ""))
        complete, complete_detail = completeness_score(hole_metrics(mesh))
        evidence, evidence_detail = evidence_score(folder, meta, nameplate)
        components.update(
            {
                "scale": round(scale, 2),
                "geometry_density": round(density, 2),
                "texture_resolution": round(tex, 2),
                "completeness": round(complete, 2),
                "evidence": round(evidence, 2),
            }
        )
        details = {
            "scale": scale_detail,
            "geometry_density": density_detail,
            "texture_resolution": tex_detail,
            "completeness": complete_detail,
            "evidence": evidence_detail,
            "model_file": None if loaded_from is None else loaded_from.name,
            "sha256": actual_hash,
        }

        catalog_best = catalog_detail_score(part_dir, part) if part_dir and part else None
        scan_best = existing_scan_best(part_slug, skip=folder)
        comparison["catalog_best"] = catalog_best
        comparison["current_best_scan"] = scan_best
        comparison_score = 70.0
        if catalog_best:
            if quality_from_components({**components, "comparison": 70}) > catalog_best["detail_score"]:
                comparison_score = 90.0
            else:
                comparison_score = 45.0
            manufacturer = catalog_best.get("manufacturer_verified")
            if manufacturer:
                comparison["manufacturer_verified"] = manufacturer
                if catalog_best.get("source_tier") == "manufacturer_verified":
                    mfr_score = float(catalog_best.get("automated_score") or catalog_best["detail_score"])
                    if scale < 70 or density < 50:
                        comparison_score = min(comparison_score, 35.0)
                        comparison["manufacturer_note"] = (
                            "manufacturer-verified model exists and this scan does not beat it on scale and detail"
                        )
                    else:
                        comparison["manufacturer_score"] = mfr_score
        if scan_best and quality_from_components({**components, "comparison": comparison_score}) <= scan_best["quality_score"]:
            comparison_score = min(comparison_score, 40.0)
        components["comparison"] = round(comparison_score, 2)
        quality = 0.0 if hard_fail else round(quality_from_components(components), 2)

    points = 0
    award = {"kind": "none", "reason": "failed verification" if hard_fail else "no award"}
    if not hard_fail:
        if catalog is None:
            points, award = award_points("new_part", quality, None)
        else:
            current = None
            if comparison.get("current_best_scan"):
                current = comparison["current_best_scan"]["quality_score"]
            elif comparison.get("catalog_best"):
                current = comparison["catalog_best"]["detail_score"]
            manufacturer_block = (comparison.get("catalog_best") or {}).get("source_tier") == "manufacturer_verified"
            if manufacturer_block and comparison.get("manufacturer_note"):
                points, award = 0, {
                    "kind": "none",
                    "reason": comparison["manufacturer_note"],
                }
            else:
                points, award = award_points("improvement", quality, current)

    report = {
        "path": str(folder.relative_to(ROOT)) if str(folder).startswith(str(ROOT)) else str(folder),
        "part_slug": part_slug,
        "submission_id": submission_id,
        "passed": not hard_fail,
        "errors": errors,
        "quality_score": quality,
        "points": points,
        "award": award,
        "components": components,
        "details": details,
        "comparison": comparison,
        "meta": {
            "part_number": meta.get("part_number"),
            "manufacturer": meta.get("manufacturer"),
            "contributor_github": meta.get("contributor_github"),
            "capture_method": meta.get("capture_method"),
            "device": meta.get("device"),
        },
        "checked_at": utc_now(),
        "policy": "bragging-rights",
    }
    return report


def render_comment(reports: list[dict]) -> str:
    lines = [
        "## Scan verification",
        "",
        "Points are bragging rights only. No money, prizes, or payouts.",
        "A proposed award stays pending until a maintainer merges this pull request and community votes do not flag the scan.",
        "",
    ]
    if not reports:
        lines += [
            "No scan submissions were found under `submissions/<part-slug>/<submission-id>/`.",
            "",
            "See `docs/SUBMISSIONS.md` for the shared contract.",
            "",
        ]
        return "\n".join(lines)
    for report in reports:
        meta = report.get("meta") or {}
        lines += [
            f"### `{report.get('path')}`",
            "",
            f"- Part number: `{meta.get('part_number') or 'unknown'}`",
            f"- Manufacturer: {meta.get('manufacturer') or 'unknown'}",
            f"- Contributor: `{meta.get('contributor_github') or 'unknown'}`",
            f"- Result: {'passed' if report.get('passed') else 'failed'}",
            f"- Quality score: **{report.get('quality_score')}** / 100",
            f"- Proposed points: **{report.get('points')}**",
            "",
        ]
        if report.get("errors"):
            lines.append("Hard checks:")
            for error in report["errors"]:
                lines.append(f"- {error}")
            lines.append("")
        components = report.get("components") or {}
        if components:
            lines += [
                "| Check | Weight | Score |",
                "| --- | --- | --- |",
                f"| Real-world scale | 25 | {components.get('scale')} |",
                f"| Geometry density | 20 | {components.get('geometry_density')} |",
                f"| Texture resolution | 15 | {components.get('texture_resolution')} |",
                f"| Completeness and holes | 20 | {components.get('completeness')} |",
                f"| Nameplate evidence | 10 | {components.get('evidence')} |",
                f"| Comparison with current best | 10 | {components.get('comparison')} |",
                "",
            ]
        award = report.get("award") or {}
        lines.append(f"Award: `{award.get('kind')}`")
        if award.get("formula"):
            lines.append(f"Formula: `{award['formula']}`")
        if award.get("reason"):
            lines.append(f"Reason: {award['reason']}")
        comparison = report.get("comparison") or {}
        if comparison.get("catalog_part"):
            lines.append(f"Catalog part: `{comparison['catalog_part']}`")
        if comparison.get("current_best_scan"):
            best = comparison["current_best_scan"]
            lines.append(
                f"Current best scan: `{best['submission_id']}` at {best['quality_score']}"
            )
        catalog_best = comparison.get("catalog_best") or {}
        if catalog_best:
            lines.append(
                f"Catalog detail score: {catalog_best.get('detail_score')} from `{catalog_best.get('submission_id')}`"
            )
        lines.append("")
    lines += [
        "Formula reference: `docs/SCAN-SCORING.md`.",
        "",
    ]
    return "\n".join(lines)


def collect_folders(paths: list[str]) -> list[Path]:
    if paths:
        folders = []
        for raw in paths:
            path = Path(raw)
            if not path.is_absolute():
                path = ROOT / path
            if (path / "meta.json").exists():
                folders.append(path)
            elif path.is_dir():
                for child in sorted(path.rglob("meta.json")):
                    folders.append(child.parent)
        return folders
    return [folder for _, _, folder in iter_scan_dirs()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--comment-out", default="")
    parser.add_argument("--json-out", default="")
    parser.add_argument("--write-score", action="store_true")
    args = parser.parse_args()
    folders = collect_folders(args.paths)
    index = catalog_index()
    reports = [verify_folder(folder, index) for folder in folders]
    if args.write_score:
        for folder, report in zip(folders, reports):
            (folder / "score.json").write_text(json.dumps(report, indent=2) + "\n")
    comment = render_comment(reports)
    if args.comment_out:
        Path(args.comment_out).write_text(comment)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(reports, indent=2) + "\n")
    print(comment)
    failed = [report for report in reports if not report.get("passed")]
    if args.paths and failed:
        return 1
    if failed and not args.paths:
        # Repo-wide verify reports failures but does not fail CI when the
        # submissions tree is empty or holds only README files.
        print(f"{len(failed)} scan submission(s) failed verification")
        return 1
    print(f"verified {len(reports)} scan submission(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
