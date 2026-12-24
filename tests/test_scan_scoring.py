#!/usr/bin/env python3
"""Unit tests for scan verification, scoring, and points awards."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import trimesh
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from awlib import sha256_file  # noqa: E402
from scanlib import award_points, quality_from_components, rules_payload  # noqa: E402
from verify_submission import render_comment, verify_folder  # noqa: E402

SAMPLE_GLB = ROOT / "catalog" / "parts" / "adafruit" / "64" / "submissions" / "adafruit-cad-mit-v1" / "model.glb"


def write_nameplate(path: Path, text: str = "MPN 64") -> None:
    image = Image.new("RGB", (1280, 720), (236, 228, 214))
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 40, 1240, 680), outline=(27, 25, 20), width=4)
    draw.text((80, 300), text, fill=(27, 25, 20))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, "JPEG", quality=90)


def write_unique_glb(path: Path, extents=(0.05, 0.03, 0.02)) -> None:
    mesh = trimesh.creation.box(extents=extents)
    mesh = mesh.subdivide().subdivide()
    path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(path)


def make_submission(folder: Path, unique_mesh: bool = True, **overrides) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    if unique_mesh:
        write_unique_glb(folder / "model.glb")
    else:
        shutil.copy2(SAMPLE_GLB, folder / "model.glb")
    write_nameplate(folder / "photos" / "nameplate.jpg")
    meta = {
        "part_number": "ZZ-UNMODELED-1",
        "manufacturer": "Fixture Works",
        "contributor_github": "fixture-bot",
        "device": "fixture-camera",
        "capture_method": "cad",
        "measured_dims_mm": {"w": 50.0, "h": 30.0, "d": 20.0},
        "created_at": "2026-12-24T00:00:00Z",
        "license": "CC-BY-4.0",
        "sha256": sha256_file(folder / "model.glb"),
    }
    meta.update(overrides)
    if "sha256" not in overrides:
        meta["sha256"] = sha256_file(folder / "model.glb")
    (folder / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta


class ScanScoringTests(unittest.TestCase):
    def test_new_part_award_formula(self):
        points, award = award_points("new_part", 80, None)
        self.assertEqual(points, 140)
        self.assertEqual(award["kind"], "new_part")

    def test_improvement_requires_beating_best(self):
        points, award = award_points("improvement", 70, 70)
        self.assertEqual(points, 0)
        self.assertIn("does not beat", award["reason"])
        points, award = award_points("improvement", 90, 70)
        self.assertGreater(points, 0)
        self.assertLessEqual(points, 80)

    def test_quality_weights_sum_to_one(self):
        weights = rules_payload()["quality_weights"]
        self.assertEqual(sum(weights.values()), 100)
        score = quality_from_components(
            {
                "scale": 100,
                "geometry_density": 100,
                "texture_resolution": 100,
                "completeness": 100,
                "evidence": 100,
                "comparison": 100,
            }
        )
        self.assertEqual(score, 100)

    def test_rules_are_bragging_rights_only(self):
        rules = rules_payload()
        self.assertFalse(rules["money"])
        self.assertFalse(rules["prizes"])
        self.assertFalse(rules["payouts"])

    def test_valid_submission_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "fixture-works-zz-unmodeled-1" / "scan-fixture-1"
            make_submission(folder)
            report = verify_folder(folder)
            self.assertTrue(report["passed"], report["errors"])
            self.assertGreater(report["quality_score"], 0)
            self.assertIn("components", report)
            comment = render_comment([report])
            self.assertIn("Scan verification", comment)
            self.assertIn("Proposed points", comment)
            self.assertNotIn("\u2014", comment)
            self.assertNotIn("\u2013", comment)

    def test_missing_nameplate_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "adafruit-64" / "scan-fixture-2"
            make_submission(folder)
            (folder / "photos" / "nameplate.jpg").unlink()
            Image.new("RGB", (640, 480), (200, 200, 200)).save(folder / "photos" / "side.jpg")
            report = verify_folder(folder)
            self.assertFalse(report["passed"])
            self.assertTrue(any("nameplate" in error for error in report["errors"]))
            self.assertEqual(report["points"], 0)

    def test_hash_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "adafruit-64" / "scan-fixture-3"
            make_submission(folder, sha256="0" * 64)
            report = verify_folder(folder)
            self.assertFalse(report["passed"])
            self.assertTrue(any("sha256" in error for error in report["errors"]))

    def test_duplicate_catalog_hash_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "adafruit-64" / "scan-fixture-4"
            make_submission(folder, unique_mesh=False, part_number="64", manufacturer="Adafruit")
            report = verify_folder(folder)
            self.assertFalse(report["passed"])
            self.assertTrue(any("duplicate hash" in error for error in report["errors"]))

    def test_install_setup_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "combo" / "scan-fixture-5"
            make_submission(
                folder,
                manufacturer="Adafruit and Tesla",
                notes="personal install on a garage wall",
            )
            report = verify_folder(folder)
            self.assertFalse(report["passed"])
            self.assertTrue(any("install" in error or "single maker" in error for error in report["errors"]))

    def test_schema_rejects_wrong_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "adafruit-64" / "scan-fixture-6"
            make_submission(folder, license="MIT")
            report = verify_folder(folder)
            self.assertFalse(report["passed"])
            self.assertTrue(any("schema" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
