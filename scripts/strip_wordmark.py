#!/usr/bin/env python3
"""Remove manufacturer wordmarks and logo meshes from a GLB.

Usage:
  blender --background --python scripts/strip_wordmark.py -- input.glb output.glb
"""

from __future__ import annotations

import sys

import bpy


def args():
    if "--" not in sys.argv:
        raise SystemExit("expected -- input.glb output.glb")
    rest = sys.argv[sys.argv.index("--") + 1 :]
    if len(rest) != 2:
        raise SystemExit("expected -- input.glb output.glb")
    return rest


def main():
    src, dst = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)

    for obj in list(bpy.context.scene.objects):
        name = (obj.name or "").lower()
        if "logo" in name or "wordmark" in name:
            bpy.data.objects.remove(obj, do_unlink=True)

    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        lowered = (mat.name or "").lower()
        face = "face" in lowered or "glass" in lowered
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED" and face:
                node.inputs["Base Color"].default_value = (0.86, 0.87, 0.88, 1.0)
        # Drop image links so the face is a plain plate.
        links = mat.node_tree.links
        for link in list(links):
            if link.from_node.type == "TEX_IMAGE":
                links.remove(link)

    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_apply=True)
    print("wrote", dst)


if __name__ == "__main__":
    main()
