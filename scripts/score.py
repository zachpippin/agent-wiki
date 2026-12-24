#!/usr/bin/env python3
"""Score every submission and write catalog/scores.json.

Automated score, 0 to 100:
  35  dimension accuracy against the part envelope or manufacturer model
  15  scale and unit sanity
  15  mesh validity: loadable, manifold preference, watertight preference
  10  triangle count and file size budget
  15  provenance completeness
  10  metadata completeness

Ranking:
  Manufacturer verified models rank above community submissions.
  Community rank = 0.75 * automated_score + 0.25 * vote_score
  vote_score = 100 * votes / (votes + 5)
  One GitHub account can contribute one upvote, taken from the vote issue.

See docs/SCORING.md.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import trimesh

from awlib import ROOT, SITE, file_record, iter_assemblies, iter_parts, load_json, load_submission, submission_dir

SCORES_PATH = ROOT / "catalog" / "scores.json"
VOTES_PATH = ROOT / "catalog" / "votes.json"


def load_mesh(path: Path):
    loaded = trimesh.load(path, force="scene")
    if isinstance(loaded, trimesh.Scene):
        geom = loaded.to_geometry()
        if isinstance(geom, trimesh.Scene):
            meshes = [g for g in geom.geometry.values() if isinstance(g, trimesh.Trimesh)]
            if not meshes:
                raise ValueError(f"no mesh in {path}")
            return trimesh.util.concatenate(meshes)
        return geom
    return loaded


def bbox_mm(mesh) -> dict:
    extents = mesh.extents * (1000.0 if max(mesh.extents) < 20 else 1.0)
    # Meshes are stored in meters. If a file is already in millimeters, extents
    # would be hundreds; the unit sanity check catches that separately.
    if max(mesh.extents) < 20:
        extents = mesh.extents * 1000.0
    else:
        extents = mesh.extents
    ordered = sorted(float(v) for v in extents)
    return {
        "x": float(extents[0]),
        "y": float(extents[1]),
        "z": float(extents[2]),
        "sorted": ordered,
    }


def dimension_score(part: dict, mesh, manufacturer_mesh=None, submission=None) -> tuple[float, dict]:
    measured = bbox_mm(mesh)
    detail = {"measured_extents_mm": measured}
    submission = submission or {}
    declared = submission.get("bounding_box_mm") or submission.get("body_bounding_box_mm")
    if declared and manufacturer_mesh is None:
        targets = sorted(float(declared[k]) for k in ("width", "height", "depth") if k in declared)
        if len(targets) == 3:
            remaining = list(measured["sorted"])
            errs = []
            for target in targets:
                best_i = min(range(len(remaining)), key=lambda i: abs(remaining[i] - target))
                errs.append(abs(remaining.pop(best_i) - target) / max(target, 1.0))
            mean_err = sum(errs) / len(errs)
            score = max(0.0, 100.0 * (1.0 - mean_err / 0.08))
            # If a body box is declared, also compare it with the part envelope.
            body = submission.get("body_bounding_box_mm")
            envelope = (part.get("spec_dimensions") or {}).get("envelope_mm") or {}
            if body and envelope:
                body_vals = sorted(float(body[k]) for k in ("width", "height", "depth"))
                env_vals = sorted(float(envelope[k]) for k in ("width", "height", "depth") if k in envelope)
                if len(env_vals) == 3:
                    body_err = sum(abs(a - b) / max(b, 1.0) for a, b in zip(body_vals, env_vals)) / 3.0
                    score = 0.65 * score + 0.35 * max(0.0, 100.0 * (1.0 - body_err / 0.08))
                    detail["body_relative_error"] = body_err
            detail.update({"ground_truth": "declared_submission_box", "mean_relative_error": mean_err})
            return score, detail
    if manufacturer_mesh is not None:
        truth = bbox_mm(manufacturer_mesh)
        detail["ground_truth"] = "manufacturer_model"
        detail["truth_extents_mm"] = truth
        errs = [abs(a - b) / max(b, 1.0) for a, b in zip(measured["sorted"], truth["sorted"])]
        mean_err = sum(errs) / len(errs)
        score = max(0.0, 100.0 * (1.0 - mean_err / 0.15))
        detail["mean_relative_error"] = mean_err
        return score, detail

    envelope = part.get("spec_dimensions", {}).get("envelope_mm") or {}
    targets = [envelope.get("width"), envelope.get("height"), envelope.get("depth")]
    if not all(isinstance(v, (int, float)) for v in targets):
        return 40.0, {**detail, "ground_truth": "missing_envelope"}

    # Full assembly boxes can exceed the body envelope when a cable or roof is
    # included. Score the closest axis match, then penalize only if every axis
    # is far from every published envelope axis.
    truth = sorted(float(v) for v in targets)
    errs = []
    remaining = list(measured["sorted"])
    for t in truth:
        best_i = min(range(len(remaining)), key=lambda i: abs(remaining[i] - t))
        errs.append(abs(remaining.pop(best_i) - t) / max(t, 1.0))
    mean_err = sum(errs) / len(errs)
    # Allow assemblies to be larger than the body envelope without a hard fail.
    score = max(0.0, 100.0 * (1.0 - min(mean_err, 0.5) / 0.5))
    if mean_err > 0.35:
        score *= 0.7
    detail.update(
        {
            "ground_truth": "spec_envelope",
            "truth_extents_mm": {"sorted": truth},
            "mean_relative_error": mean_err,
        }
    )
    return score, detail


def unit_score(mesh) -> tuple[float, dict]:
    longest = float(max(mesh.extents))
    # Catalog meshes are meters. A 0.05 m to 5 m longest edge is sane for the
    # seed products and most appliances. Millimeter files land near 50 to 5000.
    if 0.02 <= longest <= 8.0:
        return 100.0, {"units_guess": "m", "longest_edge": longest}
    if 20.0 <= longest <= 8000.0:
        return 35.0, {"units_guess": "mm_or_wrong_scale", "longest_edge": longest}
    return 0.0, {"units_guess": "implausible", "longest_edge": longest}


def validity_score(mesh) -> tuple[float, dict]:
    detail = {
        "triangles": int(len(mesh.faces)),
        "vertices": int(len(mesh.vertices)),
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "volume": float(mesh.volume) if mesh.is_volume else None,
    }
    score = 40.0
    if len(mesh.faces) > 0 and len(mesh.vertices) > 0:
        score += 20.0
    if mesh.is_winding_consistent:
        score += 20.0
    if mesh.is_watertight:
        score += 20.0
    return score, detail


def budget_score(mesh, files: dict) -> tuple[float, dict]:
    tris = int(len(mesh.faces))
    glb_bytes = files.get("glb", {}).get("bytes") or 0
    detail = {"triangles": tris, "glb_bytes": glb_bytes}
    score = 100.0
    if tris < 12:
        score -= 50.0
    if tris > 250000:
        score -= 30.0
    if glb_bytes > 15_000_000:
        score -= 30.0
    if glb_bytes <= 0:
        score = 0.0
    return max(0.0, score), detail


def provenance_score(submission: dict) -> tuple[float, dict]:
    items = submission.get("provenance") or []
    score = 0.0
    if items:
        score += 40.0
    if all(i.get("url") and i.get("title") and i.get("accessed") for i in items):
        score += 40.0
    if any(i.get("date") for i in items):
        score += 20.0
    return score, {"sources": len(items)}


def metadata_score(submission: dict) -> tuple[float, dict]:
    required = ["author", "license", "mesh", "files", "accuracy_notes", "method", "version"]
    present = sum(1 for key in required if submission.get(key))
    mesh = submission.get("mesh") or {}
    axes = all(mesh.get(k) for k in ("units", "up_axis", "origin"))
    score = 70.0 * present / len(required) + (30.0 if axes else 0.0)
    return score, {"fields_present": present, "mesh_axes": axes}


def vote_score(votes: int) -> float:
    return 100.0 * votes / (votes + 5.0)


def score_submission(part_dir: Path, part: dict, submission: dict, votes: dict, manufacturer_mesh=None):
    files = file_record(part_dir, submission)
    glb = submission_dir(part_dir, submission["id"]) / submission["files"]["glb"]
    mesh = load_mesh(glb)
    dim, dim_detail = dimension_score(part, mesh, manufacturer_mesh, submission)
    units, unit_detail = unit_score(mesh)
    valid, valid_detail = validity_score(mesh)
    budget, budget_detail = budget_score(mesh, files)
    prov, prov_detail = provenance_score(submission)
    meta, meta_detail = metadata_score(submission)
    automated = (
        0.35 * dim
        + 0.15 * units
        + 0.15 * valid
        + 0.10 * budget
        + 0.15 * prov
        + 0.10 * meta
    )
    vote_count = int(votes.get(f"{part['id']}/{submission['id']}", 0))
    vscore = vote_score(vote_count)
    if submission.get("source_tier") == "manufacturer_verified":
        rank = 1000.0 + automated
    else:
        rank = 0.75 * automated + 0.25 * vscore
    return {
        "id": submission["id"],
        "part_id": part["id"],
        "source_tier": submission.get("source_tier"),
        "automated_score": round(automated, 2),
        "vote_issue": submission.get("vote_issue"),
        "vote_url": (
            f"{SITE['repo_url']}/issues/{submission['vote_issue']}"
            if submission.get("vote_issue")
            else None
        ),
        "vote_count": vote_count,
        "vote_score": round(vscore, 2),
        "rank_score": round(rank, 2),
        "components": {
            "dimension_accuracy": round(dim, 2),
            "scale_unit_sanity": round(units, 2),
            "mesh_validity": round(valid, 2),
            "budget": round(budget, 2),
            "provenance": round(prov, 2),
            "metadata": round(meta, 2),
        },
        "details": {
            "dimensions": dim_detail,
            "units": unit_detail,
            "validity": valid_detail,
            "budget": budget_detail,
            "provenance": prov_detail,
            "metadata": meta_detail,
        },
        "files": files,
    }


def find_manufacturer_mesh(part_dir: Path, part: dict):
    models = (part.get("manufacturer_models") or {}).get("models") or []
    for model in models:
        rel = model.get("glb")
        if rel:
            path = part_dir / rel
            if path.exists():
                return load_mesh(path)
    return None


def main():
    votes_doc = load_json(VOTES_PATH) if VOTES_PATH.exists() else {"submissions": {}}
    votes = votes_doc.get("submissions") or {}
    catalog = {"formula": "docs/SCORING.md", "parts": {}}
    for part_dir, part in iter_parts():
        manufacturer_mesh = find_manufacturer_mesh(part_dir, part)
        scored = []
        for submission_id in part["submissions"]:
            submission = load_submission(part_dir, submission_id)
            scored.append(score_submission(part_dir, part, submission, votes, manufacturer_mesh))
        scored.sort(key=lambda row: row["rank_score"], reverse=True)
        best = scored[0]["id"] if scored else None
        catalog["parts"][part["id"]] = {"best": best, "submissions": scored}
    catalog["assemblies"] = {}
    for assembly_dir, assembly in iter_assemblies():
        scored = []
        fake_part = {"id": assembly["id"], "spec_dimensions": {}}
        for submission_id in assembly["submissions"]:
            submission = load_submission(assembly_dir, submission_id)
            scored.append(score_submission(assembly_dir, fake_part, submission, votes, None))
        scored.sort(key=lambda row: row["rank_score"], reverse=True)
        catalog["assemblies"][assembly["id"]] = {
            "best": scored[0]["id"] if scored else None,
            "submissions": scored,
        }
    SCORES_PATH.write_text(json.dumps(catalog, indent=2) + "\n")
    print(f"wrote {SCORES_PATH}")


if __name__ == "__main__":
    main()
