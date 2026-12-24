#!/usr/bin/env python3
"""Render a catalog preview PNG from a GLB.

Usage:
  blender --background --python scripts/render_preview.py -- model.glb preview.png
"""

from __future__ import annotations

import sys

import bpy
from mathutils import Vector


def world_bbox(objects):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            mins.x, mins.y, mins.z = min(mins.x, w.x), min(mins.y, w.y), min(mins.z, w.z)
            maxs.x, maxs.y, maxs.z = max(maxs.x, w.x), max(maxs.y, w.y), max(maxs.z, w.z)
    return mins, maxs


def main():
    src, dst = sys.argv[sys.argv.index("--") + 1 :]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    mins, maxs = world_bbox(meshes)
    center = (mins + maxs) * 0.5
    extent = max((maxs - mins).length, 0.01)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 1200
    scene.render.filepath = dst
    scene.render.image_settings.file_format = "PNG"
    world = bpy.data.worlds.new("studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.78, 0.75, 0.70, 1)
    bg.inputs[1].default_value = 0.8

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 50
    cam_data.clip_start = max(extent * 0.01, 0.0001)
    cam_data.clip_end = max(extent * 20.0, 10.0)
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    # Look from above and to the side so thin boards show the component face.
    cam.location = center + Vector((extent * 0.95, -extent * 1.15, extent * 1.35))
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()

    scale = max(extent, 0.02)
    light = bpy.data.lights.new("key", "AREA")
    light.energy = 18.0 * scale * scale
    light.size = scale * 0.8
    light_obj = bpy.data.objects.new("key", light)
    bpy.context.collection.objects.link(light_obj)
    light_obj.location = center + Vector((scale * 0.9, -scale * 1.1, scale * 1.3))

    fill = bpy.data.lights.new("fill", "AREA")
    fill.energy = 6.0 * scale * scale
    fill.size = scale
    fill_obj = bpy.data.objects.new("fill", fill)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.location = center + Vector((-scale * 1.1, scale * 0.6, scale * 0.8))

    bpy.ops.render.render(write_still=True)
    print("wrote", dst)


if __name__ == "__main__":
    main()
