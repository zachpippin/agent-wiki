#!/usr/bin/env python3
"""Procedurally model the Tesla Universal Wall Connector from public dimensions.

Body envelope from the Tesla datasheet dated 2023-12-12:
  13.6 in H x 6.1 in W x 5.9 in D  (345 mm x 155 mm x 150 mm)

Authored in Blender Z-up meters. glTF export converts to Y-up.
No Tesla logos, wordmarks, or product photography are used.
The charging cable is a representative stow, not the full cable length.
"""

from __future__ import annotations

import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

IN = 0.0254
BODY_H = 13.6 * IN
BODY_W = 6.1 * IN
BODY_D = 5.9 * IN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.environ.get(
    "AW_OUT",
    os.path.join(
        ROOT,
        "catalog/parts/tesla/1734412-02-x/submissions/agent-wiki-procedural-v1",
    ),
)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, roughness=0.45, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return m


def link(obj):
    bpy.context.collection.objects.link(obj)
    return obj


def mesh_from_bm(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    return link(obj)


def apply_all(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)


def shade_smooth(obj, angle=40):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(angle)


def world_bbox(objects):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in objects:
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            mins.x, mins.y, mins.z = min(mins.x, w.x), min(mins.y, w.y), min(mins.z, w.z)
            maxs.x, maxs.y, maxs.z = max(maxs.x, w.x), max(maxs.y, w.y), max(maxs.z, w.z)
    return mins, maxs


def make_faceplate():
    """White curved glass face. Front is +Y, height is Z."""
    nx, ny = 32, 56
    bm = bmesh.new()
    grid = []
    y_back = BODY_D * 0.38
    thickness = 0.0065
    for j in range(ny + 1):
        v = j / ny
        z = (v - 0.5) * BODY_H * 0.992
        taper = 0.88 + 0.12 * (v ** 0.7)
        half_w = BODY_W * 0.5 * taper
        bow = math.sin(v * math.pi) ** 1.05
        row = []
        for i in range(nx + 1):
            u = i / nx
            x = (u - 0.5) * 2.0 * half_w
            hx = max(0.0, 1.0 - (x / max(half_w, 1e-6)) ** 2)
            y = y_back + 0.016 + 0.034 * bow * hx
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    ret = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    extruded = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=extruded, vec=(0.0, -thickness, 0.0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_from_bm("faceplate", bm)


def make_rear_housing():
    """Charcoal rear housing with a sloped crown, from the datasheet side view."""
    bm = bmesh.new()
    hw = BODY_W * 0.455
    z0, z1 = -BODY_H * 0.5, BODY_H * 0.5
    # Profile in YZ: wall at y=0, front toward +Y.
    profile = [
        (0.000, z0 + 0.003),
        (BODY_D * 0.40, z0 + 0.003),
        (BODY_D * 0.52, z0 + BODY_H * 0.16),
        (BODY_D * 0.54, z0 + BODY_H * 0.52),
        (BODY_D * 0.42, z1 - BODY_H * 0.18),
        (BODY_D * 0.16, z1 - 0.002),
        (0.000, z1 - 0.002),
    ]
    rings = []
    for x in (-hw, hw):
        rings.append([bm.verts.new((x, y, z)) for y, z in profile])
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = mesh_from_bm("rear_housing", bm)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bevel = obj.modifiers.new("bevel", "BEVEL")
    bevel.width = 0.0035
    bevel.segments = 3
    bpy.ops.object.modifier_apply(modifier="bevel")
    obj.select_set(False)
    return obj


def make_cable_and_handle():
    objs = []
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.009,
        depth=0.026,
        location=(0.0, BODY_D * 0.30, -BODY_H * 0.5 - 0.01),
    )
    gland = bpy.context.active_object
    gland.name = "cable_gland"
    objs.append(gland)

    curve = bpy.data.curves.new("cable_curve", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.0072
    curve.bevel_resolution = 5
    curve.resolution_u = 16
    spline = curve.splines.new("NURBS")
    pts = [
        (0.000, BODY_D * 0.30, -BODY_H * 0.5 - 0.022),
        (0.012, BODY_D * 0.36, -BODY_H * 0.5 - 0.070),
        (0.040, BODY_D * 0.42, -BODY_H * 0.42),
    ]
    cx, cy = BODY_W * 0.62, BODY_D * 0.18
    for k, radius in enumerate((0.058, 0.074, 0.090)):
        for t in range(18):
            a = -math.pi * 0.15 + (t / 17.0) * math.pi * 1.85
            x = cx + math.cos(a) * radius
            z = -0.01 - k * 0.01 + math.sin(a) * radius * 1.15
            y = cy + 0.012 * math.sin(a)
            pts.append((x, y, z))
    pts.extend(
        [
            (BODY_W * 0.58, BODY_D * 0.40, 0.01),
            (BODY_W * 0.54, BODY_D * 0.50, 0.05),
        ]
    )
    spline.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        spline.points[i].co = (p[0], p[1], p[2], 1.0)
    spline.use_endpoint_u = True
    spline.order_u = 4
    cable = bpy.data.objects.new("cable", curve)
    link(cable)
    bpy.ops.object.select_all(action="DESELECT")
    cable.select_set(True)
    bpy.context.view_layer.objects.active = cable
    bpy.ops.object.convert(target="MESH")
    cable = bpy.context.active_object
    cable.name = "cable"
    objs.append(cable)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(BODY_W * 0.54, BODY_D * 0.52, 0.055))
    handle = bpy.context.active_object
    handle.name = "nacs_handle"
    handle.scale = (0.030, 0.036, 0.095)
    apply_all(handle)
    bpy.context.view_layer.objects.active = handle
    handle.select_set(True)
    bevel = handle.modifiers.new("bevel", "BEVEL")
    bevel.width = 0.005
    bevel.segments = 3
    bpy.ops.object.modifier_apply(modifier="bevel")
    handle.select_set(False)
    objs.append(handle)

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.011,
        depth=0.030,
        location=(BODY_W * 0.54, BODY_D * 0.52, 0.118),
    )
    tip = bpy.context.active_object
    tip.name = "nacs_tip"
    objs.append(tip)
    return objs


def fit_body(body_objs):
    mins, maxs = world_bbox(body_objs)
    size = maxs - mins
    sx = BODY_W / size.x
    sy = BODY_D / size.y
    sz = BODY_H / size.z
    for obj in body_objs:
        obj.scale = (obj.scale.x * sx, obj.scale.y * sy, obj.scale.z * sz)
        apply_all(obj)
    mins, maxs = world_bbox(body_objs)
    center = (mins + maxs) * 0.5
    offset = Vector((-center.x, -mins.y, -center.z))
    for obj in body_objs:
        obj.location += offset
        apply_all(obj)


def setup_render(path, objects):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1400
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
    extent = max((maxs - mins).length, 0.2)

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("cam", cam_data)
    link(cam)
    scene.camera = cam
    cam.location = Vector((0.48, 0.92, 0.10))
    cam.rotation_euler = (Vector((0.04, 0.05, -0.02)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    def add_light(name, loc, energy, size):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.size = size
        obj = bpy.data.objects.new(name, data)
        link(obj)
        obj.location = loc
        obj.rotation_euler = (center - obj.location).to_track_quat("-Z", "Y").to_euler()

    add_light("key", center + Vector((0.55, 0.85, 0.70)), 90, 0.9)
    add_light("fill", center + Vector((-0.70, 0.55, 0.25)), 35, 1.2)
    add_light("rim", center + Vector((0.15, -0.55, 0.45)), 28, 0.8)

    bpy.ops.mesh.primitive_plane_add(size=3.0, location=(center.x, center.y, mins.z - 0.08))
    ground = bpy.context.active_object
    ground.data.materials.append(mat("ground", (0.72, 0.69, 0.63), roughness=0.95))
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
    usdz = os.path.join(OUT_DIR, f"{stem}.usdz")
    try:
        bpy.ops.wm.usd_export(filepath=usdz, selected_objects_only=True, export_materials=True)
    except Exception as exc:
        print("USDZ export failed:", exc, file=sys.stderr)


def main():
    clear_scene()
    white = mat("face_glass", (0.90, 0.90, 0.88), roughness=0.22)
    charcoal = mat("housing", (0.10, 0.10, 0.11), roughness=0.46)
    black = mat("cable", (0.015, 0.015, 0.018), roughness=0.62)
    handle_mat = mat("handle", (0.04, 0.04, 0.045), roughness=0.40)

    face = make_faceplate()
    rear = make_rear_housing()
    face.data.materials.append(white)
    rear.data.materials.append(charcoal)
    shade_smooth(face)
    shade_smooth(rear)
    fit_body([face, rear])

    extras = make_cable_and_handle()
    extras[0].data.materials.clear()
    extras[1].data.materials.clear()
    extras[2].data.materials.clear()
    extras[3].data.materials.clear()
    extras[0].data.materials.append(black)
    extras[1].data.materials.append(black)
    extras[2].data.materials.append(handle_mat)
    extras[3].data.materials.append(handle_mat)
    for obj in extras:
        shade_smooth(obj)
        apply_all(obj)

    all_objs = [face, rear] + extras
    os.makedirs(OUT_DIR, exist_ok=True)
    setup_render(os.path.join(OUT_DIR, "preview.png"), all_objs)
    export_all(all_objs, "model")

    mins, maxs = world_bbox([face, rear])
    print("BODY_BBOX_M", [round(v, 5) for v in mins], [round(v, 5) for v in maxs], [round(v, 5) for v in (maxs - mins)])
    mins, maxs = world_bbox(all_objs)
    print("FULL_BBOX_M", [round(v, 5) for v in mins], [round(v, 5) for v in maxs], [round(v, 5) for v in (maxs - mins)])


if __name__ == "__main__":
    main()
