#!/usr/bin/env python3
"""Shared helpers for scan submissions, scoring, wanted parts, and the points ledger."""

from __future__ import annotations

import json
import math
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

from awlib import ROOT, iter_parts, load_json, load_submission, sha256_file, submission_dir
from score import bbox_mm, load_mesh

SUBMISSIONS = ROOT / "submissions"
POINTS_PATH = ROOT / "data" / "points.json"
SCAN_SCHEMA_PATH = ROOT / "schema" / "submission.schema.json"
SCORES_PATH = ROOT / "catalog" / "scores.json"

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff"}
NAMEPLATE_HINTS = ("nameplate", "label", "mpn", "part-number", "part_number", "partnumber")
INSTALL_HINTS = (
    "personal install",
    "site layout",
    "garage install",
    "mounted on",
    "install combo",
    "house twin",
    "whole home",
    "home install",
)
SLUG_RE = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")
ID_RE = re.compile(r"^[a-z0-9._-]+$")

NEW_PART_BASE = 100
IMPROVE_BASE = 20
IMPROVE_CAP = 80
FACE_MIN = 400
FACE_MAX = 250000
FILE_MAX_BYTES = 40_000_000
TEXTURE_TARGET = 2048


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(value: str) -> str:
    text = (value or "").strip().lower()
    text = text.replace("/", "-").replace(" ", "-")
    text = re.sub(r"[^a-z0-9._-]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-._")
    return text or "part"


def part_slug_for(manufacturer: str, part_number: str) -> str:
    return f"{slugify(manufacturer)}-{slugify(part_number)}"


def load_scan_schema() -> dict:
    return load_json(SCAN_SCHEMA_PATH)


def iter_scan_dirs(root: Path | None = None):
    base = root or SUBMISSIONS
    if not base.exists():
        return
    for part_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        for sub_dir in sorted(p for p in part_dir.iterdir() if p.is_dir()):
            if (sub_dir / "meta.json").exists():
                yield part_dir.name, sub_dir.name, sub_dir


def primary_model_path(folder: Path) -> Path | None:
    glb = folder / "model.glb"
    usdz = folder / "model.usdz"
    if glb.exists():
        return glb
    if usdz.exists():
        return usdz
    return None


def list_photos(folder: Path) -> list[Path]:
    photos = folder / "photos"
    if not photos.is_dir():
        return []
    return sorted(
        path
        for path in photos.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )


def find_nameplate_photo(folder: Path, meta: dict) -> Path | None:
    declared = meta.get("nameplate_photo")
    if declared:
        candidate = folder / declared if not str(declared).startswith("photos/") else folder / declared
        if not candidate.exists():
            candidate = folder / "photos" / Path(str(declared)).name
        if candidate.exists():
            return candidate
    for photo in list_photos(folder):
        name = photo.name.lower()
        if any(hint in name for hint in NAMEPLATE_HINTS):
            return photo
    return None


def looks_like_install(meta: dict, folder: Path) -> str | None:
    manufacturer = str(meta.get("manufacturer") or "")
    part_number = str(meta.get("part_number") or "")
    notes = str(meta.get("notes") or "")
    hay = " ".join([manufacturer, part_number, notes, folder.name]).lower()
    if " + " in manufacturer or " and " in manufacturer.lower():
        return "manufacturer must name a single maker"
    if " + " in part_number:
        return "part number looks like a combined install"
    for hint in INSTALL_HINTS:
        if hint in hay:
            return f"personal install setups are not accepted ({hint})"
    products = meta.get("products")
    if isinstance(products, list) and len(products) > 1:
        return "submission lists more than one product"
    return None


def _mesh_from_usd(path: Path):
    from pxr import Usd, UsdGeom

    stage = Usd.Stage.Open(str(path))
    if stage is None:
        raise ValueError(f"could not open USD stage {path}")
    meshes = []
    for prim in stage.Traverse():
        if not prim.IsA(UsdGeom.Mesh):
            continue
        mesh = UsdGeom.Mesh(prim)
        points = mesh.GetPointsAttr().Get()
        counts = mesh.GetFaceVertexCountsAttr().Get()
        indices = mesh.GetFaceVertexIndicesAttr().Get()
        if not points or not counts or not indices:
            continue
        verts = np.array([[p[0], p[1], p[2]] for p in points], dtype=np.float64)
        faces = []
        cursor = 0
        for count in counts:
            ids = list(indices[cursor : cursor + count])
            cursor += count
            if count < 3:
                continue
            for i in range(1, count - 1):
                faces.append([ids[0], ids[i], ids[i + 1]])
        if faces:
            meshes.append(trimesh.Trimesh(vertices=verts, faces=np.array(faces), process=False))
    if not meshes:
        raise ValueError(f"no mesh in {path}")
    if len(meshes) == 1:
        return meshes[0]
    return trimesh.util.concatenate(meshes)


def load_scan_mesh(folder: Path):
    glb = folder / "model.glb"
    usdz = folder / "model.usdz"
    errors = []
    if glb.exists():
        try:
            return load_mesh(glb), glb
        except Exception as exc:
            errors.append(f"model.glb failed to load: {exc}")
    if usdz.exists():
        try:
            return load_mesh(usdz), usdz
        except Exception as exc:
            errors.append(f"trimesh could not load model.usdz: {exc}")
        try:
            return _mesh_from_usd(usdz), usdz
        except Exception as exc:
            errors.append(f"USD load failed: {exc}")
    if not glb.exists() and not usdz.exists():
        raise FileNotFoundError("missing model.usdz and model.glb")
    raise ValueError("; ".join(errors) or "model failed to load")


def texture_resolution(folder: Path, mesh) -> dict:
    sizes = []
    visual = getattr(mesh, "visual", None)
    material = getattr(visual, "material", None) if visual is not None else None
    for attr in ("baseColorTexture", "image", "baseColorTexture"):
        image = getattr(material, attr, None) if material is not None else None
        if image is None:
            continue
        size = getattr(image, "size", None)
        if size:
            sizes.append((int(size[0]), int(size[1])))
    usdz = folder / "model.usdz"
    if usdz.exists() and zipfile.is_zipfile(usdz):
        with zipfile.ZipFile(usdz) as zf:
            for name in zf.namelist():
                suffix = Path(name).suffix.lower()
                if suffix not in IMAGE_SUFFIXES:
                    continue
                try:
                    with zf.open(name) as fh:
                        with Image.open(fh) as image:
                            sizes.append((int(image.size[0]), int(image.size[1])))
                except Exception:
                    continue
    for photo in list_photos(folder):
        try:
            with Image.open(photo) as image:
                sizes.append((int(image.size[0]), int(image.size[1])))
        except Exception:
            continue
    if not sizes:
        return {"max_edge": 0, "maps": 0}
    max_edge = max(max(w, h) for w, h in sizes)
    return {"max_edge": int(max_edge), "maps": len(sizes), "sizes": sizes[:12]}


def hole_metrics(mesh) -> dict:
    faces = int(len(mesh.faces))
    watertight = bool(mesh.is_watertight)
    winding = bool(mesh.is_winding_consistent)
    boundary = 0
    try:
        edges = mesh.edges_sorted
        if len(edges):
            unique, counts = np.unique(edges, axis=0, return_counts=True)
            boundary = int((counts == 1).sum())
    except Exception:
        boundary = 0
    return {
        "triangles": faces,
        "vertices": int(len(mesh.vertices)),
        "watertight": watertight,
        "winding_consistent": winding,
        "boundary_edges": boundary,
    }


def catalog_index():
    by_slug = {}
    by_mpn = {}
    hashes = {}
    for part_dir, part in iter_parts():
        slug = part_slug_for(part["manufacturer"]["name"], part["mpn"])
        rec = {
            "part_dir": part_dir,
            "part": part,
            "slug": slug,
            "id": part["id"],
        }
        by_slug[slug] = rec
        by_slug[part["mpn_slug"]] = rec
        by_slug[slugify(part["id"].replace("/", "-"))] = rec
        by_mpn[part["mpn"].lower()] = rec
        by_mpn[part["mpn_slug"]] = rec
        for alias in part.get("aliases") or []:
            by_mpn[str(alias).lower()] = rec
        for sid in part.get("submissions") or []:
            sub = load_submission(part_dir, sid)
            base = submission_dir(part_dir, sid)
            for key, name in (sub.get("files") or {}).items():
                if key == "generator":
                    continue
                path = base / name
                if path.exists() and path.suffix.lower() in {".glb", ".usdz", ".stl"}:
                    hashes[sha256_file(path)] = f"catalog:{part['id']}/{sid}/{name}"
    return {"by_slug": by_slug, "by_mpn": by_mpn, "hashes": hashes}


def find_catalog_part(meta: dict, part_slug: str, index: dict):
    mpn = str(meta.get("part_number") or "").lower()
    if mpn and mpn in index["by_mpn"]:
        return index["by_mpn"][mpn]
    if part_slug in index["by_slug"]:
        return index["by_slug"][part_slug]
    manufacturer = slugify(str(meta.get("manufacturer") or ""))
    guess = f"{manufacturer}-{slugify(mpn)}"
    return index["by_slug"].get(guess)


def datasheet_dims(part: dict | None) -> list[float] | None:
    if not part:
        return None
    envelope = (part.get("spec_dimensions") or {}).get("envelope_mm") or {}
    values = [envelope.get("width"), envelope.get("height"), envelope.get("depth")]
    if all(isinstance(v, (int, float)) for v in values):
        return sorted(float(v) for v in values)
    return None


def axis_error(measured: list[float], target: list[float]) -> float:
    remaining = list(measured)
    errs = []
    for value in target:
        best_i = min(range(len(remaining)), key=lambda i: abs(remaining[i] - value))
        errs.append(abs(remaining.pop(best_i) - value) / max(value, 1.0))
    return sum(errs) / len(errs)


def scale_score(mesh, meta: dict, part: dict | None) -> tuple[float, dict]:
    measured_mesh = bbox_mm(mesh)["sorted"]
    declared = meta.get("measured_dims_mm") or {}
    declared_vals = sorted(float(declared[k]) for k in ("w", "h", "d") if k in declared)
    detail = {
        "mesh_extents_mm": measured_mesh,
        "measured_dims_mm": declared,
    }
    score = 40.0
    if len(declared_vals) == 3:
        declared_err = axis_error(measured_mesh, declared_vals)
        detail["mesh_vs_measured_error"] = declared_err
        score = max(0.0, 100.0 * (1.0 - declared_err / 0.12))
    sheet = datasheet_dims(part)
    if sheet:
        sheet_err = axis_error(measured_mesh, sheet)
        detail["datasheet_extents_mm"] = sheet
        detail["mesh_vs_datasheet_error"] = sheet_err
        sheet_score = max(0.0, 100.0 * (1.0 - min(sheet_err, 0.5) / 0.5))
        if sheet_err > 0.35:
            sheet_score *= 0.7
        score = 0.45 * score + 0.55 * sheet_score
        detail["ground_truth"] = "datasheet"
    else:
        detail["ground_truth"] = "measured_dims_only"
    longest = float(max(mesh.extents))
    detail["longest_edge"] = longest
    if not (0.004 <= longest <= 8.0 or 20.0 <= longest <= 8000.0):
        score *= 0.3
        detail["units_guess"] = "implausible"
    elif longest >= 20:
        detail["units_guess"] = "mm"
    else:
        detail["units_guess"] = "m"
    return max(0.0, min(100.0, score)), detail


def density_score(mesh, model_path: Path) -> tuple[float, dict]:
    tris = int(len(mesh.faces))
    extents = [max(float(v), 1e-6) for v in mesh.extents]
    volume = extents[0] * extents[1] * extents[2]
    density = tris / volume
    size = model_path.stat().st_size if model_path.exists() else 0
    detail = {"triangles": tris, "density": density, "bytes": size}
    score = 100.0
    if tris < 12:
        score = 0.0
    elif tris < FACE_MIN:
        score -= 45.0
    if tris > FACE_MAX:
        score -= 35.0
    if size > FILE_MAX_BYTES:
        score -= 25.0
    if size <= 0:
        score = 0.0
    if tris >= FACE_MIN and density < 50:
        score -= 10.0
    return max(0.0, score), detail


def texture_score(info: dict, capture_method: str) -> tuple[float, dict]:
    edge = int(info.get("max_edge") or 0)
    if edge <= 0:
        if capture_method == "cad":
            return 45.0, {**info, "note": "CAD capture has no texture maps"}
        return 10.0, {**info, "note": "no texture or photo resolution found"}
    score = min(100.0, 100.0 * edge / TEXTURE_TARGET)
    if edge < 512:
        score *= 0.6
    return score, info


def completeness_score(metrics: dict) -> tuple[float, dict]:
    score = 35.0
    if metrics["triangles"] > 0 and metrics["vertices"] > 0:
        score += 20.0
    if metrics["winding_consistent"]:
        score += 15.0
    if metrics["watertight"]:
        score += 20.0
    boundary = metrics["boundary_edges"]
    if boundary == 0:
        score += 10.0
    elif boundary < 40:
        score += 4.0
    else:
        score -= min(20.0, boundary / 50.0)
    return max(0.0, min(100.0, score)), metrics


def evidence_score(folder: Path, meta: dict, nameplate: Path | None) -> tuple[float, dict]:
    photos = list_photos(folder)
    score = 0.0
    if photos:
        score += 30.0
    if nameplate is not None:
        score += 50.0
    required = [
        "part_number",
        "manufacturer",
        "contributor_github",
        "device",
        "capture_method",
        "measured_dims_mm",
        "created_at",
        "license",
        "sha256",
    ]
    present = sum(1 for key in required if meta.get(key))
    score += 20.0 * present / len(required)
    return score, {"photos": len(photos), "nameplate": bool(nameplate), "fields_present": present}


def catalog_detail_score(part_dir: Path, part: dict) -> dict | None:
    scores = load_json(SCORES_PATH) if SCORES_PATH.exists() else {"parts": {}}
    row = (scores.get("parts") or {}).get(part["id"]) or {}
    best_id = row.get("best")
    if not best_id:
        return None
    best = next((item for item in row.get("submissions") or [] if item["id"] == best_id), None)
    submission = load_submission(part_dir, best_id)
    glb = submission_dir(part_dir, best_id) / submission["files"]["glb"]
    mesh = load_mesh(glb)
    density, density_detail = density_score(mesh, glb)
    textures = texture_resolution(part_dir, mesh)
    tex, tex_detail = texture_score(textures, "cad")
    complete, complete_detail = completeness_score(hole_metrics(mesh))
    quality = 0.40 * density + 0.20 * tex + 0.40 * complete
    manufacturer = None
    models = (part.get("manufacturer_models") or {}).get("models") or []
    for model in models:
        rel = model.get("glb")
        if rel and (part_dir / rel).exists():
            manufacturer = {
                "path": rel,
                "source_tier": "manufacturer_verified",
            }
            break
    if (part.get("manufacturer_models") or {}).get("status") == "verified" or any(
        (load_submission(part_dir, sid).get("source_tier") == "manufacturer_verified")
        for sid in part.get("submissions") or []
    ):
        manufacturer = manufacturer or {"source_tier": "manufacturer_verified"}
    return {
        "submission_id": best_id,
        "automated_score": None if not best else best.get("automated_score"),
        "detail_score": round(quality, 2),
        "components": {
            "geometry_density": round(density, 2),
            "texture_resolution": round(tex, 2),
            "completeness": round(complete, 2),
        },
        "details": {
            "density": density_detail,
            "texture": tex_detail,
            "completeness": complete_detail,
        },
        "manufacturer_verified": manufacturer,
        "source_tier": submission.get("source_tier"),
    }


def existing_scan_best(part_slug: str, skip: Path | None = None) -> dict | None:
    best = None
    folder = SUBMISSIONS / part_slug
    if not folder.is_dir():
        return None
    for sub in sorted(p for p in folder.iterdir() if p.is_dir()):
        if skip is not None and sub.resolve() == skip.resolve():
            continue
        report_path = sub / "score.json"
        if not report_path.exists():
            continue
        report = load_json(report_path)
        if not report.get("passed"):
            continue
        quality = float(report.get("quality_score") or 0)
        if best is None or quality > best["quality_score"]:
            best = {
                "submission_id": sub.name,
                "quality_score": quality,
                "path": str(sub.relative_to(ROOT)),
            }
    return best


def catalog_contributors() -> list[dict]:
    counts = {}
    for part_dir, part in iter_parts():
        for sid in part.get("submissions") or []:
            author = (load_submission(part_dir, sid) or {}).get("author") or "unknown"
            rec = counts.setdefault(author, {"name": author, "catalog_submissions": 0, "kind": "catalog"})
            rec["catalog_submissions"] += 1
    return sorted(counts.values(), key=lambda row: (-row["catalog_submissions"], row["name"]))


def wanted_items() -> list[dict]:
    items = []
    catalog_mpns = set()
    for part_dir, part in iter_parts():
        catalog_mpns.add(part["mpn"].lower())
        catalog_mpns.add(part["mpn_slug"])
        status = part.get("status") or "draft"
        slug = part_slug_for(part["manufacturer"]["name"], part["mpn"])
        scan_best = existing_scan_best(slug)
        if status != "published":
            items.append(
                {
                    "kind": "draft_part",
                    "id": part["id"],
                    "part_slug": slug,
                    "manufacturer": part["manufacturer"]["name"],
                    "part_number": part["mpn"],
                    "name": part["model_name"],
                    "reason": "Hidden draft part. A higher-detail scan can beat the current catalog model.",
                    "points_available": IMPROVE_CAP,
                    "award_kind": "improvement",
                    "current_best_scan": scan_best,
                }
            )
        elif scan_best is None:
            items.append(
                {
                    "kind": "published_unscanned",
                    "id": part["id"],
                    "part_slug": slug,
                    "manufacturer": part["manufacturer"]["name"],
                    "part_number": part["mpn"],
                    "name": part["model_name"],
                    "reason": "Published catalog model with no verified scan yet. A better scan can earn improvement points.",
                    "points_available": IMPROVE_CAP,
                    "award_kind": "improvement",
                    "page": f"/parts/{part['id']}",
                    "current_best_scan": None,
                }
            )
        for related in part.get("related_mpns") or []:
            mpn = str(related.get("mpn") or "")
            if not mpn or mpn.lower() in catalog_mpns:
                continue
            if related.get("status") not in {"verified", "verified_family"}:
                continue
            items.append(
                {
                    "kind": "unmodeled_part_number",
                    "id": None,
                    "part_slug": part_slug_for(part["manufacturer"]["name"], mpn),
                    "manufacturer": part["manufacturer"]["name"],
                    "part_number": mpn,
                    "name": related.get("note") or mpn,
                    "reason": "Related manufacturer part number with no catalog model yet.",
                    "points_available": NEW_PART_BASE + 50,
                    "award_kind": "new_part",
                    "status": related.get("status"),
                }
            )
            catalog_mpns.add(mpn.lower())
    items.sort(key=lambda row: (-int(row["points_available"]), row["manufacturer"], row["part_number"]))
    return items


def rules_payload() -> dict:
    return {
        "policy": "bragging-rights",
        "money": False,
        "prizes": False,
        "payouts": False,
        "quality_weights": {
            "scale": 25,
            "geometry_density": 20,
            "texture_resolution": 15,
            "completeness": 20,
            "evidence": 10,
            "comparison": 10,
        },
        "new_part": {
            "formula": "100 + round(quality_score / 2)",
            "base": NEW_PART_BASE,
            "max": NEW_PART_BASE + 50,
        },
        "improvement": {
            "formula": "min(80, 20 + round((quality_score - current_best) * 1.5))",
            "base": IMPROVE_BASE,
            "cap": IMPROVE_CAP,
            "requires_beat_current_best": True,
        },
        "human_verification": [
            "A maintainer must merge the pull request.",
            "Community votes must not flag the scan.",
        ],
        "docs": {
            "submissions": "/docs/submissions.md",
            "scan_scoring": "/docs/scan-scoring.md",
            "catalog_scoring": "/docs/scoring.md",
        },
        "contract": {
            "schema": "/schema/submission.schema.json",
            "folder": "submissions/<part-slug>/<submission-id>/",
            "license": "CC-BY-4.0",
        },
    }


def known_hashes(index: dict, skip: Path | None = None) -> dict:
    hashes = dict(index["hashes"])
    for part_slug, submission_id, folder in iter_scan_dirs():
        if skip is not None and folder.resolve() == skip.resolve():
            continue
        model = primary_model_path(folder)
        if model and model.exists():
            hashes[sha256_file(model)] = f"scan:{part_slug}/{submission_id}/{model.name}"
        meta_path = folder / "meta.json"
        if meta_path.exists():
            declared = (load_json(meta_path) or {}).get("sha256")
            if declared:
                hashes.setdefault(declared.lower(), f"scan:{part_slug}/{submission_id}/declared")
    return hashes


def award_points(kind: str, quality: float, current_best: float | None) -> tuple[int, dict]:
    if kind == "new_part":
        points = NEW_PART_BASE + int(round(quality / 2.0))
        return points, {
            "kind": "new_part",
            "base": NEW_PART_BASE,
            "quality_bonus": int(round(quality / 2.0)),
            "formula": "100 + round(quality_score / 2)",
        }
    if kind == "improvement":
        best = 0.0 if current_best is None else float(current_best)
        if quality <= best:
            return 0, {
                "kind": "improvement",
                "reason": "does not beat the current best",
                "quality_score": quality,
                "current_best": best,
            }
        raw = IMPROVE_BASE + int(round((quality - best) * 1.5))
        points = min(IMPROVE_CAP, raw)
        return points, {
            "kind": "improvement",
            "base": IMPROVE_BASE,
            "delta": round(quality - best, 2),
            "formula": "min(80, 20 + round((quality_score - current_best) * 1.5))",
            "current_best": best,
        }
    return 0, {"kind": "none", "reason": "no award"}


def quality_from_components(components: dict) -> float:
    return (
        0.25 * components["scale"]
        + 0.20 * components["geometry_density"]
        + 0.15 * components["texture_resolution"]
        + 0.20 * components["completeness"]
        + 0.10 * components["evidence"]
        + 0.10 * components["comparison"]
    )
