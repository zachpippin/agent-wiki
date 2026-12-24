#!/usr/bin/env python3
"""Write a simple USDZ from a GLB mesh using USDA text and zip packaging.

USDZ is a zip archive with the default USD layer first and no compression.
This exporter is intentionally small so the catalog does not depend on Pixar USD.
"""

from __future__ import annotations

import argparse
import os
import zipfile

import numpy as np
import trimesh


def mesh_to_usda(mesh: trimesh.Trimesh, name: str = "Model") -> str:
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    points = ", ".join(f"({v[0]:.6f}, {v[1]:.6f}, {v[2]:.6f})" for v in verts)
    counts = ", ".join("3" for _ in faces)
    indices = ", ".join(str(int(i)) for i in faces.reshape(-1))
    return f"""#usda 1.0
(
    defaultPrim = "{name}"
    metersPerUnit = 1
    upAxis = "Y"
)

def Xform "{name}"
{{
    def Mesh "mesh"
    {{
        uniform token subdivisionScheme = "none"
        int[] faceVertexCounts = [{counts}]
        int[] faceVertexIndices = [{indices}]
        point3f[] points = [{points}]
    }}
}}
"""


def glb_to_usdz(glb_path: str, usdz_path: str) -> None:
    loaded = trimesh.load(glb_path, force="scene")
    if isinstance(loaded, trimesh.Scene):
        mesh = loaded.dump(concatenate=True)
    else:
        mesh = loaded
    usda = mesh_to_usda(mesh)
    os.makedirs(os.path.dirname(usdz_path) or ".", exist_ok=True)
    with zipfile.ZipFile(usdz_path, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("model.usda", usda)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("glb")
    parser.add_argument("usdz")
    args = parser.parse_args()
    glb_to_usdz(args.glb, args.usdz)
    print(args.usdz)


if __name__ == "__main__":
    main()
