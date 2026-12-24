#!/usr/bin/env python3
"""Procedural Powerwall 3 and Expansion meshes from published dimensions.

No Tesla logos or wordmarks are modeled.
Authored Z-up in meters. glTF export converts to Y-up.
"""

from __future__ import annotations

import os
import sys

import bpy
from mathutils import Vector

MM = 0.001
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, roughness, metallic):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return m


def box(name, size, location, material):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    return obj


def export(path_stem, objects):
    os.makedirs(os.path.dirname(path_stem), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=path_stem + ".glb",
        export_format="GLB",
        use_selection=True,
        export_apply=True,
    )
    bpy.ops.export_mesh.stl(filepath=path_stem + ".stl", use_selection=True, ascii=False)


def build(kind):
    clear()
    body = mat("enclosure", (0.12, 0.12, 0.13), 0.37, 0.52)
    glass = mat("glass_front", (0.86, 0.87, 0.88), 0.19, 0.0)
    cover = mat("port_cover", (0.08, 0.08, 0.09), 0.4, 0.3)
    # Published enclosure with glass: 609.6 x 1104.9 mm.
    # Powerwall 3 depth 193.0 mm. Expansion depth 167.6 mm.
    width = 609.6 * MM
    height = 1104.9 * MM
    depth = (193.0 if kind == "powerwall3" else 167.6) * MM
    # Origin: bottom center of the back face. Front faces -Y in Blender, which
    # becomes -Z after the usual Y-up export only if we author front as -Y.
    # Build with back at Y=0 and front toward -Y so glTF Y-up keeps front at -Z
    # when export_yup maps Blender -Y to glTF -Z? Blender glTF yup: (x, y, z) -> (x, z, -y).
    # If front is Blender -Y, glTF Z = -(-Y) = +Y wait.
    # We document the exported axes after measuring. Place back at Y=0, body extends -Y
    # so the front faces Blender -Y.
    enclosure = box("enclosure", (width, depth, height), (0, -depth * 0.5, height * 0.5), body)
    glass_t = 0.006
    glass_obj = box(
        "glass_front_cover",
        (width * 0.98, glass_t, height * 0.98),
        (0, -depth + glass_t * 0.5 + 0.001, height * 0.5),
        glass,
    )
    port = 16.8 * MM
    left = box("side_port_cover_left", (port, depth * 0.35, 80 * MM), (-width * 0.5 - port * 0.5, -depth * 0.45, height * 0.22), cover)
    right = box("side_port_cover_right", (port, depth * 0.35, 80 * MM), (width * 0.5 + port * 0.5, -depth * 0.45, height * 0.22), cover)
    objs = [enclosure, glass_obj, left, right]
    if kind == "powerwall3":
        switch = box("on_off_switch", (7 * MM, 18 * MM, 28 * MM), (-width * 0.5 - 3.5 * MM, -depth * 0.7, height * 0.18), cover)
        objs.append(switch)
    return objs


def main():
    kind = sys.argv[sys.argv.index("--") + 1]
    out = {
        "powerwall3": os.path.join(ROOT, "catalog/parts/tesla/1707000-xx-y/submissions/agent-wiki-procedural-v1/model"),
        "expansion": os.path.join(ROOT, "catalog/parts/tesla/1807000-xx-y/submissions/agent-wiki-procedural-v1/model"),
    }[kind]
    objs = build(kind)
    export(out, objs)
    print("wrote", out)


if __name__ == "__main__":
    main()
