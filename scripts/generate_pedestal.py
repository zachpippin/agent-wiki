#!/usr/bin/env python3
"""Procedurally model the Ufixed UEVST-05 pedestal from the published diagram.

Diagram dimensions:
  4 in square post
  11 in x 7.17 in overhanging flat roof
  16.5 in tall flat back panel
  7.9 in base plate
  about 47 in to the hood
  1 in callout near the panel-to-post joint

Unmarked thicknesses and panel width are estimates and are labeled as such
in the part record. No Ufixed logos are used. Authored Z-up in meters.
"""

from __future__ import annotations

import os
import sys

import bpy
from mathutils import Vector

IN = 0.0254
POST = 4.0 * IN
ROOF_W = 11.0 * IN
ROOF_D = 7.17 * IN
PANEL_H = 16.5 * IN
BASE = 7.9 * IN
HOOD_H = 47.0 * IN
GAP = 1.0 * IN

BASE_T = 0.18 * IN
ROOF_T = 0.35 * IN
PANEL_T = 0.12 * IN
PANEL_W = 11.0 * IN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.environ.get(
    "AW_OUT",
    os.path.join(
        ROOT,
        "catalog/parts/ufixed/uevst-05/submissions/agent-wiki-procedural-v1",
    ),
)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, roughness=0.5, metallic=0.15):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return m


def box(name, size, location):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def world_bbox(objects):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in objects:
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            mins.x, mins.y, mins.z = min(mins.x, w.x), min(mins.y, w.y), min(mins.z, w.z)
            maxs.x, maxs.y, maxs.z = max(maxs.x, w.x), max(maxs.y, w.y), max(maxs.z, w.z)
    return mins, maxs


def setup_render(path, objects):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 1500
    scene.render.filepath = path
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 64

    world = bpy.data.worlds.new("studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.78, 0.75, 0.70, 1.0)
    bg.inputs[1].default_value = 0.7

    mins, maxs = world_bbox(objects)
    center = (mins + maxs) * 0.5
    height = maxs.z - mins.z

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 45
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.location = Vector((1.15, -1.85, 0.78))
    cam.rotation_euler = (Vector((0.0, 0.04, 0.60)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    def add_light(name, loc, energy, size):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.size = size
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = (center - obj.location).to_track_quat("-Z", "Y").to_euler()

    add_light("key", center + Vector((1.1, -1.3, 1.2)), 140, 1.6)
    add_light("fill", center + Vector((-1.2, -0.8, 0.6)), 55, 1.8)
    add_light("rim", center + Vector((0.2, 1.1, 0.9)), 40, 1.2)

    bpy.ops.mesh.primitive_plane_add(size=5.0, location=(0.0, 0.0, -0.001))
    ground = bpy.context.active_object
    ground.data.materials.append(mat("ground", (0.72, 0.69, 0.63), roughness=0.95, metallic=0.0))
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ground, do_unlink=True)


def export_all(objects, stem):
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(OUT_DIR, f"{stem}.glb"),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
    )
    bpy.ops.export_mesh.stl(
        filepath=os.path.join(OUT_DIR, f"{stem}.stl"),
        use_selection=True,
        ascii=False,
    )
    try:
        bpy.ops.wm.usd_export(
            filepath=os.path.join(OUT_DIR, f"{stem}.usdz"),
            selected_objects_only=True,
            export_materials=True,
        )
    except Exception as exc:
        print("USDZ export failed:", exc, file=sys.stderr)


def main():
    clear_scene()
    steel = mat("powder_black", (0.03, 0.03, 0.032), roughness=0.40, metallic=0.28)

    base = box("base", (BASE, BASE, BASE_T), (0.0, 0.0, BASE_T * 0.5))
    post_h = HOOD_H - BASE_T
    post = box("post", (POST, POST, post_h), (0.0, 0.0, BASE_T + post_h * 0.5))

    panel_bottom = HOOD_H - GAP - PANEL_H
    panel = box(
        "back_panel",
        (PANEL_W, PANEL_T, PANEL_H),
        (0.0, POST * 0.5 + PANEL_T * 0.5, panel_bottom + PANEL_H * 0.5),
    )
    roof = box(
        "roof",
        (ROOF_W, ROOF_D, ROOF_T),
        (0.0, POST * 0.5 + PANEL_T + ROOF_D * 0.5 - 0.35 * IN, HOOD_H + ROOF_T * 0.5),
    )
    hook = box(
        "cable_hook",
        (0.7 * IN, 1.1 * IN, 0.28 * IN),
        (0.0, -(POST * 0.5 + 0.45 * IN), 28.0 * IN),
    )

    objs = [base, post, panel, roof, hook]
    for obj in objs:
        obj.data.materials.append(steel)

    os.makedirs(OUT_DIR, exist_ok=True)
    setup_render(os.path.join(OUT_DIR, "preview.png"), objs)

    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = "pedestal"
    export_all([joined], "model")
    mins, maxs = world_bbox([joined])
    print("BBOX_M", [round(v, 5) for v in mins], [round(v, 5) for v in maxs], [round(v, 5) for v in (maxs - mins)])


if __name__ == "__main__":
    main()
