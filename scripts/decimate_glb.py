#!/usr/bin/env python3
"""Create a web-friendly LOD from a GLB while leaving the source file unchanged.

Usage:
  blender --background --python scripts/decimate_glb.py -- input.glb output.glb 0.18
"""

from __future__ import annotations

import sys

import bpy


def argv_after_dash():
    if "--" not in sys.argv:
        raise SystemExit("expected -- input.glb output.glb ratio")
    args = sys.argv[sys.argv.index("--") + 1 :]
    if len(args) != 3:
        raise SystemExit("expected -- input.glb output.glb ratio")
    return args[0], args[1], float(args[2])


def main():
    src, dst, ratio = argv_after_dash()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    for obj in meshes:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        # Keep small hardware readable. Decimate the dense cable and housing.
        faces = len(obj.data.polygons)
        if faces < 400:
            obj.select_set(False)
            continue
        mod = obj.modifiers.new("lod", "DECIMATE")
        mod.ratio = max(0.05, min(1.0, ratio if faces > 2000 else max(ratio, 0.45)))
        bpy.ops.object.modifier_apply(modifier="lod")
        obj.select_set(False)
    bpy.ops.export_scene.gltf(
        filepath=dst,
        export_format="GLB",
        export_apply=True,
    )
    total = 0
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            total += len(obj.data.polygons)
    print("LOD_FACES", total)


if __name__ == "__main__":
    main()
