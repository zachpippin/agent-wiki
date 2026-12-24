#!/usr/bin/env python3
"""Shared catalog helpers for Agent Wiki."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog" / "parts"
ASSEMBLIES = ROOT / "catalog" / "assemblies"
SITE = json.loads((ROOT / "config" / "site.json").read_text())


def load_json(path: Path):
    return json.loads(path.read_text())


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def part_status(part: dict) -> str:
    return part.get("status") or "draft"


def is_published(part: dict) -> bool:
    return part_status(part) == "published"


def iter_parts():
    if not CATALOG.exists():
        return
    for manufacturer in sorted(CATALOG.iterdir()):
        if not manufacturer.is_dir():
            continue
        for part_dir in sorted(manufacturer.iterdir()):
            part_file = part_dir / "part.json"
            if part_file.exists():
                yield part_dir, load_json(part_file)


def iter_published_parts():
    for part_dir, part in iter_parts():
        if is_published(part):
            yield part_dir, part


def iter_assemblies():
    if not ASSEMBLIES.exists():
        return
    for assembly_dir in sorted(ASSEMBLIES.iterdir()):
        assembly_file = assembly_dir / "assembly.json"
        if assembly_file.exists():
            yield assembly_dir, load_json(assembly_file)


def submission_dir(part_dir: Path, submission_id: str) -> Path:
    return part_dir / "submissions" / submission_id


def load_submission(part_dir: Path, submission_id: str):
    path = submission_dir(part_dir, submission_id) / "submission.json"
    return load_json(path)


def file_record(part_dir: Path, submission: dict) -> dict:
    base = submission_dir(part_dir, submission["id"])
    out = {}
    for key, name in submission.get("files", {}).items():
        if key == "generator":
            out[key] = name
            continue
        path = base / name
        rec = {"path": name, "exists": path.exists()}
        if path.exists():
            rec["bytes"] = path.stat().st_size
            rec["sha256"] = sha256_file(path)
        out[key] = rec
    return out


def part_url(part: dict) -> str:
    return f"/parts/{part['manufacturer']['slug']}/{part['mpn_slug']}"
