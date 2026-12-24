#!/usr/bin/env python3
"""Validate part and submission records, then check mesh scale against specs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import trimesh

from awlib import ROOT, is_published, iter_assemblies, iter_parts, load_json, load_submission, submission_dir
from score import bbox_mm, load_mesh

PART_SCHEMA = load_json(ROOT / "schema" / "part.schema.json")
SUB_SCHEMA = load_json(ROOT / "schema" / "catalog-submission.schema.json")
ASSEMBLY_SCHEMA = load_json(ROOT / "schema" / "assembly.schema.json")


def fail(errors, message):
    errors.append(message)
    print("FAIL", message)


def check_declared_box(label, declared, mesh, tolerance, errors):
    if not declared:
        return
    measured = bbox_mm(mesh)
    targets = sorted(float(declared[k]) for k in ("width", "height", "depth") if k in declared)
    if len(targets) != 3:
        fail(errors, f"{label}: declared bounding box is incomplete")
        return
    remaining = list(measured["sorted"])
    for target in targets:
        best = min(remaining, key=lambda v: abs(v - target))
        if abs(best - target) <= max(tolerance, target * 0.02):
            remaining.remove(best)
            continue
        fail(
            errors,
            f"{label}: declared axis {target:.2f} mm not found in mesh extents "
            f"{[round(v, 2) for v in measured['sorted']]} within {tolerance} mm",
        )


def material_colors(mesh_or_scene):
    colors = set()
    geoms = []
    if isinstance(mesh_or_scene, trimesh.Scene):
        geoms = list(mesh_or_scene.geometry.values())
    else:
        geoms = [mesh_or_scene]
    for geom in geoms:
        visual = getattr(geom, "visual", None)
        material = getattr(visual, "material", None) if visual is not None else None
        if material is None:
            continue
        color = getattr(material, "baseColorFactor", None)
        if color is None:
            color = getattr(material, "main_color", None)
        if color is None:
            continue
        colors.add(tuple(int(round(float(channel))) for channel in list(color)[:3]))
    return colors


def submission_clears_quality_bar(glb_path: Path) -> tuple[bool, str]:
    loaded = trimesh.load(glb_path, force="scene")
    if isinstance(loaded, trimesh.Scene):
        geoms = list(loaded.geometry.values())
        faces = sum(len(geom.faces) for geom in geoms)
        colors = material_colors(loaded)
        objects = len(geoms)
    else:
        faces = len(loaded.faces)
        colors = material_colors(loaded)
        objects = 1
    if faces < 400:
        return False, f"{faces} faces is below the 400 face floor"
    if len(colors) < 2 and objects < 3:
        return False, "needs at least 2 material colors or 3 mesh objects"
    if faces <= 24 and objects == 1:
        return False, "plain box meshes cannot be published"
    return True, "clears the published quality bar"


def check_body_envelope(part, submission, mesh, errors):
    tolerance = float(submission.get("dimension_tolerance_mm") or 5.0)
    declared = submission.get("bounding_box_mm")
    if declared:
        check_declared_box(f"{part['id']}/{submission['id']}", declared, mesh, tolerance, errors)
        body = submission.get("body_bounding_box_mm")
        envelope = part.get("spec_dimensions", {}).get("envelope_mm") or {}
        if body and envelope:
            for key in ("width", "height", "depth"):
                if key in body and key in envelope and abs(float(body[key]) - float(envelope[key])) > tolerance:
                    fail(
                        errors,
                        f"{part['id']}/{submission['id']}: body {key} {body[key]} mm "
                        f"differs from spec {envelope[key]} mm",
                    )
        return
    envelope = part.get("spec_dimensions", {}).get("envelope_mm") or {}
    if not envelope:
        return
    measured = bbox_mm(mesh)
    targets = sorted(float(envelope[k]) for k in ("width", "height", "depth") if k in envelope)
    if len(targets) != 3:
        return
    remaining = list(measured["sorted"])
    scope = (submission.get("mesh") or {}).get("scope", "").lower()
    assembly = any(word in scope for word in ("cable", "assembled", "roof", "assembly"))
    for target in targets:
        best = min(remaining, key=lambda v: abs(v - target))
        if abs(best - target) <= tolerance or (assembly and best + 1e-6 >= target - tolerance):
            remaining.remove(best)
            continue
        fail(
            errors,
            f"{part['id']}/{submission['id']}: envelope axis {target:.2f} mm "
            f"not found in mesh extents {measured['sorted']} within {tolerance} mm",
        )


def main():
    errors = []
    count = 0
    seen_vote_issues = {}
    for part_dir, part in iter_parts():
        count += 1
        try:
            jsonschema.validate(part, PART_SCHEMA)
        except jsonschema.ValidationError as exc:
            fail(errors, f"{part.get('id')}: part schema: {exc.message}")
        expected_id = f"{part['manufacturer']['slug']}/{part['mpn_slug']}"
        if part.get("id") != expected_id:
            fail(errors, f"{part_dir}: id {part.get('id')} does not match path {expected_id}")
        if part.get("status") not in {"draft", "published"}:
            fail(errors, f"{part.get('id')}: status must be draft or published")
        cleared = False
        quality_notes = []
        for submission_id in part.get("submissions") or []:
            submission = load_submission(part_dir, submission_id)
            try:
                jsonschema.validate(submission, SUB_SCHEMA)
            except jsonschema.ValidationError as exc:
                fail(errors, f"{part['id']}/{submission_id}: submission schema: {exc.message}")
            vote_issue = submission.get("vote_issue")
            if vote_issue:
                previous = seen_vote_issues.get(vote_issue)
                label = f"{part['id']}/{submission_id}"
                if previous:
                    fail(errors, f"{label}: vote issue #{vote_issue} is already used by {previous}")
                else:
                    seen_vote_issues[vote_issue] = label
            base = submission_dir(part_dir, submission_id)
            glb = base / submission["files"]["glb"]
            preview = base / submission["files"]["preview"]
            if not glb.exists():
                fail(errors, f"{part['id']}/{submission_id}: missing GLB")
                continue
            if not preview.exists():
                fail(errors, f"{part['id']}/{submission_id}: missing preview PNG")
            try:
                mesh = load_mesh(glb)
            except Exception as exc:
                fail(errors, f"{part['id']}/{submission_id}: GLB failed to load: {exc}")
                continue
            if len(mesh.faces) < 1:
                fail(errors, f"{part['id']}/{submission_id}: mesh has no faces")
            longest = float(max(mesh.extents))
            if not (0.004 <= longest <= 8.0):
                fail(
                    errors,
                    f"{part['id']}/{submission_id}: longest edge {longest:.4f} is not a meter-scale model",
                )
            check_body_envelope(part, submission, mesh, errors)
            ok, note = submission_clears_quality_bar(glb)
            quality_notes.append(f"{submission_id}: {note}")
            if ok:
                cleared = True
        if is_published(part) and not cleared:
            fail(
                errors,
                f"{part['id']}: published part does not clear the quality bar ({'; '.join(quality_notes)})",
            )
    for assembly_dir, assembly in iter_assemblies():
        try:
            jsonschema.validate(assembly, ASSEMBLY_SCHEMA)
        except jsonschema.ValidationError as exc:
            fail(errors, f"{assembly.get('id')}: assembly schema: {exc.message}")
        if assembly.get("kind") not in {"manufacturer_kit", "manufacturer_bundle"}:
            fail(errors, f"{assembly.get('id')}: assembly kind must be a manufacturer kit or bundle")
        manufacturer = assembly.get("manufacturer") or {}
        if not manufacturer.get("source_url"):
            fail(errors, f"{assembly.get('id')}: manufacturer kit or bundle needs a manufacturer source URL")
        for submission_id in assembly.get("submissions") or []:
            submission = load_submission(assembly_dir, submission_id)
            try:
                jsonschema.validate(submission, SUB_SCHEMA)
            except jsonschema.ValidationError as exc:
                fail(errors, f"{assembly['id']}/{submission_id}: submission schema: {exc.message}")
            vote_issue = submission.get("vote_issue")
            if vote_issue:
                previous = seen_vote_issues.get(vote_issue)
                label = f"{assembly['id']}/{submission_id}"
                if previous:
                    fail(errors, f"{label}: vote issue #{vote_issue} is already used by {previous}")
                else:
                    seen_vote_issues[vote_issue] = label
            glb = submission_dir(assembly_dir, submission_id) / submission["files"]["glb"]
            if not glb.exists():
                fail(errors, f"{assembly['id']}/{submission_id}: missing GLB")
                continue
            mesh = load_mesh(glb)
            check_declared_box(
                f"{assembly['id']}/{submission_id}",
                submission.get("bounding_box_mm"),
                mesh,
                float(submission.get("dimension_tolerance_mm") or 8.0),
                errors,
            )
            if submission.get("license", {}).get("spdx") not in {
                "CC-BY-4.0",
                "CC-BY-SA-4.0",
                "CC0-1.0",
                "MIT",
                "Apache-2.0",
            }:
                fail(errors, f"{assembly['id']}/{submission_id}: license is not an accepted open SPDX id")
    if count == 0:
        fail(errors, "no parts found")
    if errors:
        print(f"{len(errors)} validation error(s)")
        return 1
    print(f"validated {count} part(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
