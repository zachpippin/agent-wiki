#!/usr/bin/env python3
"""Render-and-compare checks for every published part.

Checks:
  - mesh loads and has finite vertices and faces
  - bounding box matches the part spec within the submission tolerance
  - a committed preview PNG exists and has catalog render dimensions
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np

from awlib import iter_published_parts, load_submission, submission_dir
from score import bbox_mm, load_mesh
from validate import submission_clears_quality_bar

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def fail(errors, message):
    errors.append(message)
    print("FAIL", message)


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if not data.startswith(PNG_MAGIC) or len(data) < 24:
        raise ValueError("not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def box_matches(targets, measured, tolerance, assembly=False) -> bool:
    if len(targets) != 3 or len(measured) != 3:
        return False
    remaining = list(measured)
    for target in targets:
        best = min(remaining, key=lambda v: abs(v - target))
        limit = max(tolerance, target * 0.02)
        if abs(best - target) <= limit or (assembly and best + 1e-6 >= target - limit):
            remaining.remove(best)
            continue
        return False
    return True


def submission_matches_spec(part, submission, mesh) -> bool:
    envelope = part.get("spec_dimensions", {}).get("envelope_mm") or {}
    spec = sorted(float(envelope[k]) for k in ("width", "height", "depth") if k in envelope)
    tolerance = float(submission.get("dimension_tolerance_mm") or 8.0)
    body = submission.get("body_bounding_box_mm")
    if body:
        body_targets = sorted(float(body[k]) for k in ("width", "height", "depth") if k in body)
        return box_matches(spec, body_targets, tolerance)
    scope = (submission.get("mesh") or {}).get("scope", "").lower()
    assembly = any(word in scope for word in ("cable", "assembled", "roof", "assembly"))
    return box_matches(spec, bbox_mm(mesh)["sorted"], tolerance, assembly)


def mesh_is_valid(mesh) -> str | None:
    if mesh is None or len(getattr(mesh, "faces", [])) < 1:
        return "mesh has no faces"
    vertices = np.asarray(mesh.vertices)
    if vertices.size == 0:
        return "mesh has no vertices"
    if not np.isfinite(vertices).all():
        return "mesh has non-finite vertices"
    extents = np.asarray(mesh.extents)
    if not np.isfinite(extents).all() or float(np.min(extents)) <= 0:
        return "mesh extents are not positive"
    return None


def main():
    errors = []
    checked = 0
    for part_dir, part in iter_published_parts():
        quality_ok = False
        dimension_ok = False
        for submission_id in part.get("submissions") or []:
            submission = load_submission(part_dir, submission_id)
            base = submission_dir(part_dir, submission_id)
            glb = base / submission["files"]["glb"]
            preview = base / submission["files"]["preview"]
            label = f"{part['id']}/{submission_id}"
            if not glb.exists():
                fail(errors, f"{label}: missing GLB")
                continue
            if not preview.exists():
                fail(errors, f"{label}: missing committed preview render")
                continue
            try:
                mesh = load_mesh(glb)
            except Exception as exc:
                fail(errors, f"{label}: GLB failed to load: {exc}")
                continue
            problem = mesh_is_valid(mesh)
            if problem:
                fail(errors, f"{label}: {problem}")
                continue
            try:
                width, height = png_size(preview)
            except Exception as exc:
                fail(errors, f"{label}: preview is not a readable PNG: {exc}")
                continue
            ok, note = submission_clears_quality_bar(glb)
            preview_ok = width >= 400 and height >= 400 and preview.stat().st_size >= 5000
            if not preview_ok:
                print("NOTE", f"{label}: preview {width}x{height} is not a catalog render")
            spec_ok = submission_matches_spec(part, submission, mesh)
            if ok and preview_ok:
                quality_ok = True
            if spec_ok:
                dimension_ok = True
            if not spec_ok:
                print("NOTE", f"{label}: bounding box does not match spec within tolerance")
            if not ok:
                print("NOTE", f"{label}: {note}")
            checked += 1
        if not quality_ok:
            fail(errors, f"{part['id']}: no submission has a valid mesh, quality bar, and committed preview")
        if not dimension_ok:
            fail(errors, f"{part['id']}: no submission bounding box matches the spec within tolerance")
    if checked == 0:
        fail(errors, "no published submissions checked")
    if errors:
        print(f"{len(errors)} published-part check failure(s)")
        return 1
    print(f"checked {checked} published submission(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
