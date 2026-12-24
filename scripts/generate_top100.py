#!/usr/bin/env python3
"""Generate first-version catalog records for the top 100 seed list.

Reads docs/seeds/top100-seeds.csv and writes one procedural submission for each
part that is not already in the catalog. Adafruit parts 4884, 2652, and 64 use
the MIT Adafruit CAD Parts STEP files, converted to GLB. Other parts are simple
envelope meshes from published or flagged dimensions. No logos are modeled.
"""

from __future__ import annotations

import csv
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "docs" / "seeds" / "top100-seeds.csv"
ADAFRUIT_DIR = Path("/tmp/adafruit-cad")
ACCESSED = "2026-12-24"

# width, height, depth in mm, shape, dimension status, note
# Axes are the catalog envelope: width, height, depth.
DIMS = {
    5: (85.0, 56.0, 20.0, "board", "approximate", "Board outline 85 x 56 mm is from the Raspberry Pi 5 mechanical drawing. Height 20 mm is estimated to include connectors."),
    6: (51.0, 3.8, 21.0, "board", "approximate", "Pico datasheet gives a 51 x 21 mm board. Height about 3.8 mm includes the USB connector and is approximate."),
    7: (51.0, 3.8, 21.0, "board", "approximate", "Pico 2 uses the same 51 x 21 mm form factor as Pico. Height is approximate."),
    8: (25.0, 24.0, 11.5, "board", "verified", "Raspberry Pi documentation lists Camera Module 3 at about 25 x 24 x 11.5 mm."),
    9: (55.0, 4.7, 40.0, "board", "verified", "Raspberry Pi lists Compute Module 5 as 55 x 40 x 4.7 mm."),
    10: (50.8, 7.0, 22.8, "board", "verified", "Adafruit lists Feather RP2040 as 50.8 x 22.8 x 7 mm without headers. The redistributed CAD mesh is the catalog geometry."),
    11: (25.2, 4.6, 18.0, "board", "verified", "Adafruit lists product 2652 as 25.2 x 18.0 x 4.6 mm. The CAD file in Adafruit_CAD_Parts measures smaller and is noted on the submission."),
    12: (25.4, 25.4, 1000.0, "extrusion", "verified", "80/20 1010 is a 1.00 x 1.00 in profile. This mesh is a 1000 mm sample length, not a sold cut length."),
    13: (27.0, 13.0, 34.7, "block", "verified", "HIWIN MGN12C block is 27 mm wide, 13 mm high, and 34.7 mm long. The rail is omitted."),
    14: (1200.0, 144.0, 800.0, "pallet", "verified", "EPAL 1 is 1200 x 800 x 144 mm."),
    15: (1219.0, 140.0, 1016.0, "pallet", "approximate", "GMA pallet footprint is 48 x 40 in. Height varies and is recorded as approximate."),
    16: (6058.0, 2591.0, 2438.0, "box", "verified", "ISO 668 20 ft container external envelope is about 6058 x 2438 x 2591 mm."),
    17: (1200.0, 1160.0, 1000.0, "box", "approximate", "Standard IBC tote envelope is about 1200 x 1000 x 1160 mm. Confirm against the Schutz sheet before treating as verified."),
    18: (35.0, 7.5, 500.0, "extrusion", "verified", "Phoenix Contact 1207650 is NS 35/7.5 rail, 500 mm long."),
    19: (22.0, 7.0, 22.0, "cylinder", "verified", "SKF 608-2Z is 22 mm outside diameter, 8 mm bore, and 7 mm wide. The bore is omitted in this first mesh."),
    20: (411.0, 660.0, 149.0, "box", "verified", "Tesla Gateway 3 datasheet lists 660 x 411 x 149 mm."),
    21: (108.0, 165.0, 232.2, "box", "verified", "Synology DS225+ is 165 mm high, 108 mm wide, and 232.2 mm deep."),
    22: (127.0, 50.0, 127.0, "box", "verified", "Apple lists Mac mini 2024 as 5.0 x 5.0 x 2.0 in."),
    23: (1133.0, 1721.0, 30.0, "panel", "verified", "CertainTeed CTM10400HC11-08 datasheet lists 1721 x 1133 x 30 mm."),
    24: (103.89, 103.89, 25.9, "disc", "verified", "ecobee lists Smart Thermostat Premium as 103.89 x 103.89 x 25.9 mm. The trim plate is omitted."),
    25: (68.6, 14.0, 53.4, "board", "verified", "Arduino UNO R3 length and width are 68.6 x 53.4 mm. Height including headers is approximate."),
    26: (54.3, 12.0, 27.9, "board", "approximate", "ESP32-DevKitC envelope is approximate pending a dimensioned outline check."),
    27: (45.0, 7.0, 18.0, "board", "approximate", "Nano Every envelope is approximate."),
    28: (101.6, 14.0, 53.3, "board", "approximate", "Mega 2560 envelope is approximate."),
    29: (21.0, 4.0, 17.5, "board", "approximate", "XIAO ESP32C3 envelope is approximate."),
    30: (86.4, 18.0, 53.3, "board", "approximate", "BeagleBone Black envelope is approximate. MPN is unverified."),
    31: (100.0, 29.0, 79.0, "box", "estimated", "Jetson Orin Nano developer kit envelope is estimated."),
    32: (42.3, 42.3, 62.0, "motor", "verified", "Pololu 2267 body is 42.3 mm square and 38 mm long, plus a 24 mm shaft."),
    33: (22.8, 22.5, 12.2, "servo", "approximate", "SG90 envelope is approximate."),
    34: (45.0, 20.0, 15.0, "board", "approximate", "HC-SR04 envelope is approximate."),
    35: (7.5, 9.8, 5.75, "block", "approximate", "JST B2B-XH-A envelope is approximate."),
    36: (12.0, 10.0, 8.0, "block", "estimated", "Molex 43025 is a series key. This mesh is a representative housing, not one circuit size."),
    37: (24.0, 8.0, 8.0, "block", "approximate", "Anderson 1327 housing envelope is approximate."),
    38: (5.5, 5.5, 23.0, "screw", "approximate", "ISO 4762 M3 sample is modeled as a 20 mm screw with head. Length is a catalog sample, not a sold length."),
    39: (16.0, 16.0, 20.0, "pulley", "approximate", "GT2 20 tooth pulley envelope is approximate. MPN is unverified."),
    40: (20.0, 20.0, 1000.0, "extrusion", "verified", "2020 extrusion is 20 x 20 mm. This mesh is a 1000 mm sample length. MPN is unverified."),
    41: (85.0, 9.7, 55.0, "board", "approximate", "Half-size breadboard envelope comes from the Adafruit CAD mesh."),
    42: (18.4, 65.0, 18.4, "cylinder", "approximate", "18650 format is about 18.4 mm diameter and 65.0 mm long."),
    43: (572.0, 851.0, 572.0, "cylinder", "approximate", "55 gallon closed head drum envelope is approximate. MPN is unverified."),
    44: (65.0, 5.0, 30.0, "board", "approximate", "Pi Zero 2 W envelope is approximate."),
    45: (180.0, 300.0, 90.0, "box", "estimated", "ChargePoint Home Flex envelope is estimated pending a datasheet check."),
    46: (160.0, 160.0, 70.0, "box", "estimated", "Wallbox Pulsar Plus envelope is estimated. MPN is unverified."),
    47: (180.0, 280.0, 80.0, "box", "estimated", "Emporia charger envelope is estimated. MPN is unverified."),
    48: (550.0, 700.0, 180.0, "box", "estimated", "Enphase IQ Battery 5P envelope is estimated pending the drawing check."),
    49: (600.0, 800.0, 200.0, "box", "estimated", "FranklinWH aPower 2 envelope is estimated pending the datasheet check."),
    50: (450.0, 550.0, 180.0, "box", "estimated", "SolarEdge Home Hub envelope is estimated."),
    51: (180.0, 40.0, 170.0, "box", "estimated", "Enphase IQ8M envelope is estimated."),
    52: (1134.0, 1762.0, 30.0, "panel", "approximate", "REC Alpha Pure-RX envelope is approximate. MPN is an unverified series."),
    53: (1134.0, 1722.0, 30.0, "panel", "approximate", "Qcells ML-G10+ envelope is approximate. MPN is an unverified series."),
    54: (360.0, 580.0, 140.0, "box", "estimated", "Victron MultiPlus-II 48/3000 envelope is estimated. MPN is unverified."),
    55: (400.0, 280.0, 210.0, "box", "estimated", "EcoFlow DELTA 2 envelope is estimated. MPN is unverified."),
    56: (170.0, 220.0, 400.0, "box", "approximate", "Eaton 5P1500 tower envelope is approximate."),
    57: (390.0, 500.0, 120.0, "box", "estimated", "Square D QO140M200PC envelope is estimated."),
    58: (390.0, 520.0, 120.0, "box", "estimated", "Eaton BR2040B200R envelope is estimated."),
    59: (360.0, 500.0, 110.0, "box", "estimated", "GE PowerMark Gold envelope is estimated. Exact model is unknown."),
    60: (1220.0, 700.0, 640.0, "box", "estimated", "Generac 7043 envelope is estimated pending the spec sheet check."),
    61: (740.0, 740.0, 740.0, "box", "estimated", "Goodman GSXN403610 envelope is estimated. This is a representative model, not a confirmed owned unit."),
    62: (740.0, 800.0, 740.0, "box", "estimated", "Carrier 24ACC636A003 envelope is estimated."),
    63: (900.0, 700.0, 320.0, "box", "estimated", "Mitsubishi MXZ outdoor unit envelope is estimated. MPN is an unverified series."),
    64: (560.0, 1400.0, 560.0, "cylinder", "approximate", "Rheem 81SV52D envelope is approximate."),
    65: (560.0, 1600.0, 560.0, "cylinder", "estimated", "Rheem XE40T10H45U1 envelope is estimated."),
    66: (560.0, 1600.0, 560.0, "cylinder", "estimated", "A. O. Smith HPTU-50N envelope is estimated."),
    67: (686.0, 984.0, 796.0, "box", "approximate", "GE Profile PFQ97HSPVDS envelope is approximate. MPN is unverified."),
    68: (686.0, 984.0, 796.0, "box", "approximate", "LG WM4000HWA envelope is approximate."),
    69: (686.0, 1100.0, 743.0, "box", "estimated", "Whirlpool WED4815EW envelope is estimated."),
    70: (598.0, 845.0, 600.0, "box", "approximate", "Bosch SHE53C85N envelope is approximate."),
    71: (598.0, 845.0, 620.0, "box", "estimated", "GE GDT630PYRFS envelope is estimated."),
    72: (908.0, 1778.0, 730.0, "box", "estimated", "Samsung RF29BB8600QL envelope is estimated."),
    73: (760.0, 1680.0, 800.0, "box", "estimated", "Kenmore 106.74259402 envelope is estimated. Low confidence."),
    74: (480.0, 830.0, 450.0, "box", "estimated", "GE WMR04BAPBBB envelope is estimated."),
    75: (940.0, 850.0, 560.0, "box", "estimated", "Magic Chef HMCF7W4 envelope is estimated."),
    76: (762.0, 80.0, 533.0, "panel", "estimated", "GE JP328SK2SS cooktop envelope is estimated."),
    77: (1200.0, 1200.0, 600.0, "box", "estimated", "Traeger Woodridge envelope is estimated. Low confidence. Family MPN."),
    78: (84.0, 84.0, 22.0, "disc", "approximate", "Nest Thermostat envelope is approximate."),
    79: (120.0, 70.0, 50.0, "box", "estimated", "Reolink Argus 4 Pro envelope is estimated. Low confidence. MPN is unverified."),
    80: (50.0, 130.0, 30.0, "box", "estimated", "Reolink Video Doorbell envelope is estimated. MPN is unverified."),
    81: (100.0, 30.0, 100.0, "box", "estimated", "Reolink Home Hub envelope is estimated. MPN is unverified."),
    82: (45.0, 110.0, 25.0, "box", "estimated", "Ring Video Doorbell Wired envelope is estimated. MPN is unverified."),
    83: (60.0, 110.0, 60.0, "cylinder", "estimated", "Ring Stick Up Cam envelope is estimated. MPN is unverified."),
    84: (75.0, 75.0, 160.0, "cylinder", "approximate", "UniFi G5 Bullet envelope is approximate."),
    85: (442.0, 44.0, 285.0, "box", "approximate", "UDM-Pro is a 1U rack gateway. Envelope is approximate."),
    86: (160.0, 33.0, 160.0, "disc", "approximate", "UniFi U6+ envelope is approximate."),
    87: (105.0, 105.0, 105.0, "cylinder", "estimated", "Deco X55 envelope is estimated."),
    88: (500.0, 300.0, 40.0, "panel", "estimated", "Starlink dish envelope is estimated. Generation is not recorded. MPN is unverified."),
    89: (80.0, 25.0, 80.0, "box", "approximate", "Hue Bridge envelope is approximate."),
    90: (120.0, 182.5, 130.5, "cylinder", "verified", "Sonos Era 100 is 182.5 x 120 x 130.5 mm."),
    91: (100.0, 89.0, 100.0, "sphere", "approximate", "Echo Dot 5th gen envelope is approximate. MPN is unverified."),
    92: (97.0, 84.0, 97.0, "sphere", "approximate", "HomePod mini envelope is approximate."),
    93: (180.0, 120.0, 70.0, "box", "estimated", "Nest Hub 2nd gen envelope is estimated. MPN is unverified."),
    94: (93.0, 31.0, 93.0, "box", "approximate", "Apple TV 4K envelope is approximate."),
    95: (1118.0, 650.0, 70.0, "panel", "approximate", "LG 50UA7700AUA envelope is approximate and excludes a stand."),
    96: (350.0, 97.0, 350.0, "disc", "approximate", "Roborock S8 envelope is approximate."),
    97: (304.1, 11.3, 215.0, "panel", "verified", "Apple lists MacBook Air 13 M4 as 30.41 x 21.5 x 1.13 cm closed."),
    98: (71.9, 150.0, 8.75, "panel", "verified", "Apple lists iPhone 17 Pro as 150.0 x 71.9 x 8.75 mm. Camera plateau is omitted."),
    99: (611.44, 385.18, 185.0, "box", "verified", "Dell U2723QE with stand compressed is 611.44 x 385.18 x 185.00 mm."),
    100: (623.0, 478.0, 168.0, "box", "approximate", "Studio Display envelope is approximate and includes a stand estimate."),
}

ADAFRUIT = {
    10: ("feather.glb", "4884 Feather RP2040.step", "https://github.com/adafruit/Adafruit_CAD_Parts/tree/main/4884%20Feather%20RP2040"),
    11: ("bme280.glb", "Adafruit BME280.step", "https://github.com/adafruit/Adafruit_CAD_Parts/tree/main/2652%20Adafruit%20BME280"),
    41: ("breadboard.glb", "64 Halfsize Breadboard.step", "https://github.com/adafruit/Adafruit_CAD_Parts/tree/main/64%20Halfsize%20Breadboard"),
}

SEEDED = {1, 2, 3, 4}


def slugify(value: str) -> str:
    value = value.lower().strip()
    value = value.replace("+", "plus").replace("/", "-").replace(" ", "-")
    value = re.sub(r"[^a-z0-9._-]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-._")
    return value or "unverified"


def manufacturer_slug(name: str) -> str:
    mapping = {
        "80/20": "8020",
        "GMA (standard)": "gma",
        "ISO (standard)": "iso",
        "IEC (standard)": "iec",
        "Generic (HC-SR04)": "generic",
        "Generic (GT2)": "generic",
        "Generic (2020)": "generic",
        "Generic (drum standard)": "generic",
        "BeagleBoard.org": "beagleboard",
        "A. O. Smith": "a-o-smith",
        "Square D (Schneider Electric)": "square-d",
        "GE (ABB)": "ge",
        "GE Profile": "ge-profile",
        "Seeed Studio": "seeed-studio",
        "Anderson Power Products": "anderson",
        "Phoenix Contact": "phoenix-contact",
        "Raspberry Pi": "raspberry-pi",
        "FranklinWH": "franklinwh",
        "SolarEdge": "solaredge",
        "Victron Energy": "victron",
        "Mitsubishi Electric": "mitsubishi-electric",
        "TP-Link": "tp-link",
        "Philips Hue": "philips-hue",
    }
    return mapping.get(name, slugify(name))


def mpn_for(row: dict) -> tuple[str, str]:
    raw = row["mpn"].strip()
    status = row["mpn_status"].strip()
    if status not in {"verified", "verified_family", "unverified"}:
        status = "unverified"
    if raw.lower().startswith("unverified") or raw.lower() == "unverified":
        return row["product_name"], "unverified"
    # Keep a short family key when the CSV lists several order codes.
    if row["rank"] == "5":
        return "SC1110-SC1403", "verified_family"
    if raw.startswith("43025"):
        return "43025", "verified_family"
    return raw, status


def box_mesh(w, h, d):
    mesh = trimesh.creation.box(extents=(w, h, d))
    mesh.apply_translation((0, h / 2, -d / 2))
    return mesh


def cylinder_mesh(diameter, height):
    mesh = trimesh.creation.cylinder(radius=diameter / 2, height=height, sections=32)
    mesh.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
    mesh.apply_translation((0, height / 2, 0))
    return mesh


def make_mesh(shape, w_mm, h_mm, d_mm):
    w, h, d = w_mm / 1000, h_mm / 1000, d_mm / 1000
    if shape == "cylinder":
        return cylinder_mesh(max(w, d), h)
    if shape == "disc":
        return cylinder_mesh(max(w, d), h)
    if shape == "sphere":
        mesh = trimesh.creation.icosphere(subdivisions=2, radius=max(w, h, d) / 2)
        mesh.apply_translation((0, h / 2, 0))
        return mesh
    if shape == "motor":
        body = box_mesh(w, h, 0.038)
        shaft = cylinder_mesh(0.005, 0.024)
        shaft.apply_translation((0, 0, -0.038 - 0.012))
        return trimesh.util.concatenate([body, shaft])
    if shape == "screw":
        shank = cylinder_mesh(0.003, 0.020)
        head = cylinder_mesh(0.0055, 0.003)
        head.apply_translation((0, 0.020, 0))
        return trimesh.util.concatenate([shank, head])
    if shape == "servo":
        body = box_mesh(w, h * 0.7, d)
        horn = cylinder_mesh(0.006, 0.004)
        horn.apply_translation((0, h * 0.7, -d / 2))
        return trimesh.util.concatenate([body, horn])
    if shape == "pallet":
        deck = box_mesh(w, h * 0.25, d)
        deck.apply_translation((0, h * 0.75, 0))
        base = box_mesh(w, h * 0.2, d)
        return trimesh.util.concatenate([base, deck])
    return box_mesh(w, h, d)


def render_preview(mesh: trimesh.Trimesh, path: Path):
    img = Image.new("RGB", (640, 480), (239, 232, 220))
    draw = ImageDraw.Draw(img)
    verts = np.asarray(mesh.vertices)
    # Simple isometric projection.
    x = verts[:, 0] - verts[:, 2] * 0.6
    y = -verts[:, 1] + verts[:, 2] * 0.35
    pad = 40
    minx, maxx = float(x.min()), float(x.max())
    miny, maxy = float(y.min()), float(y.max())
    scale = min((640 - 2 * pad) / max(maxx - minx, 1e-6), (480 - 2 * pad) / max(maxy - miny, 1e-6))
    faces = np.asarray(mesh.faces)
    # Draw a sample of faces for speed.
    step = max(1, len(faces) // 4000)
    for face in faces[::step]:
        pts = []
        for idx in face:
            px = pad + (x[idx] - minx) * scale
            py = 480 - pad - (y[idx] - miny) * scale
            pts.append((px, py))
        draw.polygon(pts, fill=(70, 68, 62), outline=(27, 25, 20))
    img.save(path)


def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def export_submission(mesh: trimesh.Trimesh, folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    glb = folder / "model.glb"
    stl = folder / "model.stl"
    mesh.export(glb)
    mesh.export(stl)
    subprocess.check_call([sys.executable, str(ROOT / "scripts" / "export_usdz.py"), str(glb), str(folder / "model.usdz")])
    render_preview(mesh, folder / "preview.png")
    extents = mesh.extents * 1000
    return {
        "width": round(float(extents[0]), 2),
        "height": round(float(extents[1]), 2),
        "depth": round(float(extents[2]), 2),
    }


def main():
    rows = list(csv.DictReader(CSV_PATH.open()))
    made = 0
    for row in rows:
        rank = int(row["rank"])
        if rank in SEEDED:
            continue
        width, height, depth, shape, dim_status, note = DIMS[rank]
        mfr_slug = manufacturer_slug(row["manufacturer"])
        mpn, mpn_status = mpn_for(row)
        mpn_slug = slugify(mpn)
        part_id = f"{mfr_slug}/{mpn_slug}"
        part_dir = ROOT / "catalog" / "parts" / mfr_slug / mpn_slug
        method = row["method"].strip()
        low = method == "C"
        source_url = row["best_dimension_source"].split(" ")[0]
        if not source_url.startswith("http"):
            source_url = row["mpn_source"] if row["mpn_source"].startswith("http") else "https://github.com/zachpippin/agent-wiki/blob/main/docs/seeds/top100-seeds.csv"
        cad_url = row["official_cad_url"].strip()
        cad_status = "none_found"
        cad_notes = "No redistributable official model was used."
        models = []
        submission_id = "agent-wiki-procedural-v1"
        source_tier = "community"
        license_spdx = "CC-BY-4.0"
        attribution = "Agent Wiki contributors"
        license_url = "https://creativecommons.org/licenses/by/4.0/"
        generator = "scripts/generate_top100.py"

        if rank in ADAFRUIT:
            glb_name, step_name, repo_url = ADAFRUIT[rank]
            src = ADAFRUIT_DIR / glb_name
            mesh = trimesh.load(src, force="mesh")
            # Adafruit CAD is millimeters. Convert to meters and sit on Y=0.
            if float(max(mesh.extents)) > 1.0:
                mesh.apply_scale(0.001)
            mesh.apply_translation((-(mesh.bounds[0][0] + mesh.bounds[1][0]) / 2, -mesh.bounds[0][1], -(mesh.bounds[0][2] + mesh.bounds[1][2]) / 2))
            cad_status = "redistributed"
            cad_notes = "Adafruit CAD Parts publishes this STEP under the MIT license. The catalog redistributes a GLB conversion with the MIT notice."
            models = [{"name": step_name, "url": repo_url, "license": "MIT", "format": "STEP"}]
            submission_id = "adafruit-cad-mit-v1"
            source_tier = "manufacturer_verified"
            license_spdx = "MIT"
            attribution = "Adafruit Industries"
            license_url = "https://github.com/adafruit/Adafruit_CAD_Parts/blob/main/LICENSE"
            generator = "Adafruit_CAD_Parts STEP converted with cascadio"
        else:
            mesh = make_mesh(shape, width, height, depth)
            if row["official_cad_status"].startswith("yes_3d"):
                cad_status = "link_only"
                cad_notes = "An official or library model was found, but redistribution is not confirmed. The catalog links the source and publishes an original envelope mesh."
                if cad_url:
                    models = [{"name": row["product_name"], "url": cad_url, "license": row["official_cad_license"], "format": "reference"}]

        folder = part_dir / "submissions" / submission_id
        measured = export_submission(mesh, folder)
        confidence = "low confidence" if low else dim_status
        part = {
            "id": part_id,
            "status": "draft",
            "manufacturer": {"name": row["manufacturer"], "slug": mfr_slug},
            "mpn": mpn,
            "mpn_slug": mpn_slug,
            "mpn_status": mpn_status,
            "gtin": None,
            "gtin_status": "none_found",
            "model_name": row["product_name"],
            "revision": None,
            "aliases": [mpn, row["product_name"]],
            "category": slugify(row["category"]),
            "summary": f"{row['product_name']} from {row['manufacturer']}. First catalog mesh is an envelope model for lookup and layout, not a detailed surface model.",
            "unofficial": True,
            "trademark_disclaimer": f"{row['manufacturer']} and {row['product_name']} are trademarks of their owners. This record is unofficial. No logo or wordmark is modeled.",
            "spec_dimensions": {
                "notes": note,
                "envelope_mm": {"width": width, "height": height, "depth": depth},
                "items": [
                    {"name": "Width", "mm": width, "in": round(width / 25.4, 3), "status": "verified" if dim_status == "verified" else "approximate" if dim_status == "approximate" else "estimated", "axis": "width"},
                    {"name": "Height", "mm": height, "in": round(height / 25.4, 3), "status": "verified" if dim_status == "verified" else "approximate" if dim_status == "approximate" else "estimated", "axis": "height"},
                    {"name": "Depth", "mm": depth, "in": round(depth / 25.4, 3), "status": "verified" if dim_status == "verified" else "approximate" if dim_status == "approximate" else "estimated", "axis": "depth"},
                ],
            },
            "manufacturer_models": {
                "status": cad_status,
                "searched_on": ACCESSED,
                "sources_checked": [u for u in [cad_url, source_url] if u],
                "notes": cad_notes,
                "models": models,
            },
            "provenance": [
                {
                    "title": f"{row['product_name']} dimension source",
                    "url": source_url,
                    "date": None,
                    "accessed": ACCESSED,
                    "kind": "datasheet" if "pdf" in source_url or "datasheet" in source_url else "spec_page",
                    "notes": note,
                }
            ],
            "accuracy_notes": note + (" Method C: low confidence first version." if low else ""),
            "submissions": [submission_id],
        }
        if mpn_status == "verified_family":
            part["part_family"] = {
                "pattern": mpn,
                "status": "verified_family",
                "notes": row["mpn"],
                "source_url": row["mpn_source"] or source_url,
            }
        write_json(part_dir / "part.json", part)
        submission = {
            "id": submission_id,
            "part_id": part_id,
            "version": "1.0.0",
            "author": attribution,
            "license": {"spdx": license_spdx, "attribution": attribution, "url": license_url},
            "source_tier": source_tier,
            "method": (
                "Converted from the MIT Adafruit CAD Parts STEP file. Logos and silkscreen are not relied on."
                if rank in ADAFRUIT
                else f"Procedural envelope mesh from published dimensions. Method {method}. Shape class: {shape}."
            ),
            "mesh": {
                "units": "m",
                "up_axis": "Y",
                "forward_axis": "-Z",
                "origin": "Centered on X and Z, bottom at Y = 0.",
                "scope": "Envelope or converted official solid. No logo geometry is added.",
            },
            "files": {
                "glb": "model.glb",
                "stl": "model.stl",
                "usdz": "model.usdz",
                "preview": "preview.png",
                "generator": generator,
            },
            "bounding_box_mm": measured,
            "dimension_tolerance_mm": 8.0 if dim_status == "verified" else 25.0,
            "provenance": part["provenance"],
            "accuracy_notes": part["accuracy_notes"] + f" Measured mesh box is {measured['width']} x {measured['height']} x {measured['depth']} mm. Confidence: {confidence}.",
            "vote_issue": None,
            "optimize_hook": "scripts/optimize.py",
        }
        write_json(folder / "submission.json", submission)
        made += 1
        print(f"wrote {part_id} rank {rank}")
    print(f"generated {made} parts")


if __name__ == "__main__":
    main()
