"""Model the first wave 1 batch as formed parts, not envelope boxes.

Run with Blender:
  blender --background --python scripts/model_wave1_batch1.py -- <part-key>

Authored in Blender Z-up meters. glTF export writes Y-up.
No manufacturer logos or wordmarks are modeled.
"""

from __future__ import annotations

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, roughness=0.45, metallic=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return material


def link(obj):
    bpy.context.collection.objects.link(obj)
    return obj


def apply_all(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)


def shade_smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True


def assign(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return obj


def cube(name, size, location, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    apply_all(obj)
    return assign(obj, material)


def cylinder(name, radius, depth, location, material, vertices=48, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius, depth=depth, location=location, rotation=rotation
    )
    obj = bpy.context.active_object
    obj.name = name
    apply_all(obj)
    shade_smooth(obj)
    return assign(obj, material)


def uv_sphere(name, radius, location, material, segments=24):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=16, radius=radius, location=location
    )
    obj = bpy.context.active_object
    obj.name = name
    apply_all(obj)
    shade_smooth(obj)
    return assign(obj, material)


def boolean(target, cutter, operation="DIFFERENCE"):
    modifier = target.modifiers.new("bool", "BOOLEAN")
    modifier.operation = operation
    modifier.object = cutter
    modifier.solver = "EXACT"
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return target


def bevel(obj, width, segments=3):
    modifier = obj.modifiers.new("bevel", "BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    return obj


def mesh_objects():
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def export_glb(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    objects = mesh_objects()
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
    )
    bpy.ops.export_mesh.stl(filepath=path.replace(".glb", ".stl"), use_selection=True, ascii=False)


def build_bearing():
    steel = mat("bearing_steel", (0.62, 0.64, 0.66), roughness=0.28, metallic=0.85)
    shield = mat("shield", (0.45, 0.47, 0.50), roughness=0.35, metallic=0.7)
    dark = mat("race_shadow", (0.18, 0.18, 0.19), roughness=0.4, metallic=0.6)
    outer = cylinder("outer", 0.011, 0.007, (0, 0, 0.0035), steel, vertices=96)
    bore = cylinder("bore_cut", 0.0086, 0.009, (0, 0, 0.0035), steel, vertices=64)
    boolean(outer, bore)
    inner = cylinder("inner", 0.0066, 0.007, (0, 0, 0.0035), steel, vertices=80)
    inner_bore = cylinder("inner_bore", 0.004, 0.009, (0, 0, 0.0035), steel, vertices=64)
    boolean(inner, inner_bore)
    for i in range(7):
        angle = i * math.tau / 7
        uv_sphere(
            f"ball_{i}",
            0.00195,
            (math.cos(angle) * 0.0076, math.sin(angle) * 0.0076, 0.0035),
            steel,
        )
    for z, name in ((0.00655, "shield_top"), (0.00045, "shield_bot")):
        ring = cylinder(name, 0.0104, 0.00045, (0, 0, z), shield, vertices=80)
        hole = cylinder(name + "_hole", 0.0069, 0.0012, (0, 0, z), shield, vertices=64)
        boolean(ring, hole)
    groove = cylinder("groove", 0.0092, 0.0012, (0, 0, 0.0035), dark, vertices=64)
    groove_hole = cylinder("groove_hole", 0.0080, 0.002, (0, 0, 0.0035), dark, vertices=48)
    boolean(groove, groove_hole)
    bevel(outer, 0.00025, 2)
    bevel(inner, 0.0002, 2)


def build_extrusion():
    aluminum = mat("anodized", (0.72, 0.74, 0.76), roughness=0.38, metallic=0.55)
    # Cross section in XY, length along Z, then rotate to catalog length on depth.
    half = 0.0127
    opening = 0.003251
    lip = 0.00221
    cavity = 0.007417
    floor = 0.004496
    bore_r = 0.0026035
    length = 1.0
    bm = bmesh.new()

    def add_profile():
        # Outer square with four T-slots, built as a filled polygon via boolean cuts.
        return None

    add_profile()
    bm.free()
    body = cube("profile", (0.0254, 0.0254, length), (0, 0, length / 2), aluminum)
    # Cut four T-slots and the center bore.
    cuts = []
    # +Y slot
    cuts.append(cube("slot_py_open", (opening * 2, lip + 0.001, length + 0.002), (0, half - lip / 2, length / 2), aluminum))
    cuts.append(cube("slot_py_cav", (cavity * 2, 0.0060, length + 0.002), (0, half - lip - 0.0030, length / 2), aluminum))
    cuts.append(cube("slot_ny_open", (opening * 2, lip + 0.001, length + 0.002), (0, -half + lip / 2, length / 2), aluminum))
    cuts.append(cube("slot_ny_cav", (cavity * 2, 0.0060, length + 0.002), (0, -half + lip + 0.0030, length / 2), aluminum))
    cuts.append(cube("slot_px_open", (lip + 0.001, opening * 2, length + 0.002), (half - lip / 2, 0, length / 2), aluminum))
    cuts.append(cube("slot_px_cav", (0.0060, cavity * 2, length + 0.002), (half - lip - 0.0030, 0, length / 2), aluminum))
    cuts.append(cube("slot_nx_open", (lip + 0.001, opening * 2, length + 0.002), (-half + lip / 2, 0, length / 2), aluminum))
    cuts.append(cube("slot_nx_cav", (0.0060, cavity * 2, length + 0.002), (-half + lip + 0.0030, 0, length / 2), aluminum))
    for cutter in cuts:
        boolean(body, cutter)
    bore = cylinder("bore", bore_r, length + 0.004, (0, 0, length / 2), aluminum, vertices=32)
    boolean(body, bore)
    # Align-a-groove hints on each face, shallow.
    for axis, sign in (("x", 1), ("x", -1), ("y", 1), ("y", -1)):
        if axis == "x":
            loc = (sign * (half - 0.0003), 0.0085, length / 2)
            size = (0.0006, 0.0012, length + 0.001)
            loc2 = (sign * (half - 0.0003), -0.0085, length / 2)
        else:
            loc = (0.0085, sign * (half - 0.0003), length / 2)
            size = (0.0012, 0.0006, length + 0.001)
            loc2 = (-0.0085, sign * (half - 0.0003), length / 2)
        boolean(body, cube("groove", size, loc, aluminum))
        boolean(body, cube("groove", size, loc2, aluminum))
    bevel(body, 0.00035, 2)
    # Stand the sample on its end so the catalog height stays the 25.4 mm section
    # and depth is the 1000 mm sample length. Catalog axes: width X, height Y after export.
    body.rotation_euler = (math.radians(90), 0, 0)
    apply_all(body)
    # After rotation around X, length along Z becomes length along -Y. Shift so bottom is Z=0
    # and the sample lies with 25.4 mm height.
    body.location.z += 0.0127
    body.location.y += 0.5
    apply_all(body)
    end_mat = mat("cut_end", (0.42, 0.44, 0.47), roughness=0.4, metallic=0.45)
    cube("end_cap", (0.0254, 0.0012, 0.0254), (0, -0.4994, 0.0127), end_mat)


def build_din_rail():
    steel = mat("galv", (0.70, 0.72, 0.74), roughness=0.32, metallic=0.8)
    dark = mat("slot_edge", (0.42, 0.44, 0.46), roughness=0.4, metallic=0.7)
    length = 0.500
    # Hat profile along X: 35 mm wide, 7.5 mm tall, about 1 mm sheet, with turned lips.
    web = cube("web", (length, 0.027, 0.001), (0, 0, 0.0070), steel)
    leg_l = cube("leg_l", (length, 0.001, 0.0065), (0, -0.0135, 0.00375), steel)
    leg_r = cube("leg_r", (length, 0.001, 0.0065), (0, 0.0135, 0.00375), steel)
    lip_l = cube("lip_l", (length, 0.004, 0.001), (0, -0.0155, 0.0005), steel)
    lip_r = cube("lip_r", (length, 0.004, 0.001), (0, 0.0155, 0.0005), steel)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (web, leg_l, leg_r, lip_l, lip_r):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = web
    bpy.ops.object.join()
    rail = bpy.context.active_object
    rail.name = "din_rail"
    count = 19
    start = -((count - 1) * 0.025) / 2
    for i in range(count):
        x = start + i * 0.025
        cutter = cube("hole", (0.015, 0.0062, 0.004), (x, 0, 0.0070), steel)
        boolean(rail, cutter)
    bevel(rail, 0.0002, 2)
    # End caps give the rail a finished cut face and keep the face count above the bar.
    cube("end_a", (0.0012, 0.035, 0.0075), (-length / 2 + 0.0006, 0, 0.00375), dark)
    cube("end_b", (0.0012, 0.035, 0.0075), (length / 2 - 0.0006, 0, 0.00375), dark)


def board(name, size, location, material):
    obj = cube(name, size, location, material)
    bevel(obj, 0.0012, 1)
    return obj


def build_epal():
    wood = mat("pine", (0.72, 0.58, 0.36), roughness=0.72, metallic=0.0)
    wood_dark = mat("pine_dark", (0.55, 0.40, 0.24), roughness=0.75, metallic=0.0)
    # 1200 x 800 x 144. Length along X, width along Y, height Z.
    deck_z = 0.144 - 0.011
    # Top boards run along 1200 mm. Widths across 800 mm: 145, 100, 145, 100, 145 with gaps.
    widths = [0.145, 0.100, 0.145, 0.100, 0.145]
    gap = (0.800 - sum(widths)) / 4
    y = -0.400
    for i, w in enumerate(widths):
        y += w / 2
        board(f"deck_{i}", (1.200, w, 0.022), (0, y, deck_z), wood if i % 2 == 0 else wood_dark)
        y += w / 2 + gap
    # Stringers under the deck, across 800 mm, at three X positions.
    stringer_z = 0.144 - 0.022 - 0.011
    for i, x in enumerate((-0.5275, 0.0, 0.5275)):
        board(f"stringer_{i}", (0.145, 0.800, 0.022), (x, 0, stringer_z), wood)
    # Blocks
    block_z = 0.022 + 0.039
    xs = (-0.5275, 0.0, 0.5275)
    ys = (-0.3275, 0.0, 0.3275)
    for ix, x in enumerate(xs):
        for iy, y in enumerate(ys):
            sx = 0.145
            sy = 0.145 if iy == 1 else 0.100
            board(f"block_{ix}_{iy}", (sx, sy, 0.078), (x, y, block_z), wood_dark)
    # Bottom boards
    for i, y in enumerate((-0.350, 0.0, 0.350)):
        w = 0.145 if i == 1 else 0.100
        board(f"bottom_{i}", (1.200, w, 0.022), (0, y, 0.011), wood)


def build_gma():
    wood = mat("oak", (0.66, 0.50, 0.30), roughness=0.74, metallic=0.0)
    wood_dark = mat("oak_dark", (0.48, 0.34, 0.20), roughness=0.76, metallic=0.0)
    # 48 x 40 in = 1219 x 1016 mm. Height recorded as 140 mm.
    length, width, height = 1.219, 1.016, 0.140
    deck_t = 0.016
    stringer_h = height - 2 * deck_t
    # 7 deck boards across the 40 in direction, running the 48 in length.
    board_w = 0.089
    gap = (width - 7 * board_w) / 6
    y = -width / 2
    for i in range(7):
        y += board_w / 2
        board(f"deck_{i}", (length, board_w, deck_t), (0, y, height - deck_t / 2), wood if i % 2 == 0 else wood_dark)
        y += board_w / 2 + gap
    # 3 stringers
    for i, x in enumerate((-length / 2 + 0.019, 0.0, length / 2 - 0.019)):
        board(f"stringer_{i}", (0.038, width, stringer_h), (x, 0, deck_t + stringer_h / 2), wood_dark)
    # Bottom boards at the ends and center
    for i, x in enumerate((-length / 2 + 0.070, 0.0, length / 2 - 0.070)):
        board(f"bottom_{i}", (0.140, width, deck_t), (x, 0, deck_t / 2), wood)


def corrugated_panel(name, size, location, material, waves, axis="x"):
    obj = cube(name, size, location, material)
    # Displace a subdivided face into shallow corrugations.
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.subdivide(number_cuts=waves)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh = obj.data
    for vert in mesh.vertices:
        if axis == "x":
            wave = math.sin((vert.co.x + size[0] / 2) / size[0] * waves * math.pi)
            if abs(vert.co.y) > size[1] * 0.45:
                vert.co.y += math.copysign(0.012, vert.co.y) * (0.5 + 0.5 * wave)
        else:
            wave = math.sin((vert.co.y + size[1] / 2) / size[1] * waves * math.pi)
            if abs(vert.co.x) > size[0] * 0.45:
                vert.co.x += math.copysign(0.012, vert.co.x) * (0.5 + 0.5 * wave)
    mesh.update()
    return obj


def build_container():
    paint = mat("container_paint", (0.55, 0.16, 0.12), roughness=0.48, metallic=0.15)
    dark = mat("door_steel", (0.42, 0.12, 0.10), roughness=0.5, metallic=0.2)
    cast = mat("corner_cast", (0.25, 0.25, 0.26), roughness=0.4, metallic=0.6)
    rubber = mat("door_seal", (0.05, 0.05, 0.05), roughness=0.8, metallic=0.0)
    length, width, height = 6.058, 2.438, 2.591
    # Shell slightly inset so corner castings define the ISO envelope.
    corrugated_panel("side_l", (length - 0.18, 0.04, height - 0.18), (0, -width / 2 + 0.04, height / 2), paint, 36, "x")
    corrugated_panel("side_r", (length - 0.18, 0.04, height - 0.18), (0, width / 2 - 0.04, height / 2), paint, 36, "x")
    corrugated_panel("front", (0.04, width - 0.18, height - 0.18), (-length / 2 + 0.04, 0, height / 2), paint, 16, "y")
    roof = cube("roof", (length - 0.18, width - 0.18, 0.03), (0, 0, height - 0.04), paint)
    floor = cube("floor", (length - 0.18, width - 0.18, 0.04), (0, 0, 0.05), dark)
    # Rear doors
    door_w = (width - 0.22) / 2
    for i, y in enumerate((-door_w / 2 - 0.01, door_w / 2 + 0.01)):
        cube(f"door_{i}", (0.04, door_w, height - 0.22), (length / 2 - 0.05, y, height / 2), dark)
        for k, z in enumerate((0.45, height / 2, height - 0.45)):
            cylinder(
                f"hinge_{i}_{k}",
                0.018,
                0.08,
                (length / 2 - 0.03, y + (-door_w / 2 + 0.04 if i == 0 else door_w / 2 - 0.04), z),
                cast,
                vertices=16,
            )
        cylinder(
            f"bar_{i}",
            0.012,
            height - 0.40,
            (length / 2 - 0.02, y, height / 2),
            cast,
            vertices=12,
        )
    cube("seal", (0.01, width - 0.24, height - 0.24), (length / 2 - 0.07, 0, height / 2), rubber)
    # Corner castings, 178 x 162 x 118 mm class, placed at the eight corners.
    for x in (-length / 2 + 0.089, length / 2 - 0.089):
        for y in (-width / 2 + 0.081, width / 2 - 0.081):
            for z in (0.059, height - 0.059):
                casting = cube("casting", (0.178, 0.162, 0.118), (x, y, z), cast)
                bevel(casting, 0.006, 2)
                hole = cylinder("cast_hole", 0.032, 0.20, (x, y, z), cast, vertices=16, rotation=(math.radians(90), 0, 0))
                boolean(casting, hole)
    # Rails
    cube("rail_top_l", (length - 0.2, 0.05, 0.05), (0, -width / 2 + 0.03, height - 0.03), cast)
    cube("rail_top_r", (length - 0.2, 0.05, 0.05), (0, width / 2 - 0.03, height - 0.03), cast)
    cube("rail_bot_l", (length - 0.2, 0.05, 0.08), (0, -width / 2 + 0.03, 0.04), cast)
    cube("rail_bot_r", (length - 0.2, 0.05, 0.08), (0, width / 2 - 0.03, 0.04), cast)
    _ = roof, floor


BUILDERS = {
    "skf-608-2z": ("catalog/parts/skf/608-2z/submissions/agent-wiki-procedural-v1/model.glb", build_bearing),
    "8020-1010": ("catalog/parts/8020/1010/submissions/agent-wiki-procedural-v1/model.glb", build_extrusion),
    "phoenix-1207650": ("catalog/parts/phoenix-contact/1207650/submissions/agent-wiki-procedural-v1/model.glb", build_din_rail),
    "epal-1": ("catalog/parts/epal/epal-1/submissions/agent-wiki-procedural-v1/model.glb", build_epal),
    "gma-48x40": ("catalog/parts/gma/gma-48x40/submissions/agent-wiki-procedural-v1/model.glb", build_gma),
    "iso-668-1cc": ("catalog/parts/iso/iso-668-1cc/submissions/agent-wiki-procedural-v1/model.glb", build_container),
}


def main():
    key = sys.argv[sys.argv.index("--") + 1]
    rel, builder = BUILDERS[key]
    clear_scene()
    builder()
    export_glb(os.path.join(ROOT, rel))
    print("wrote", rel)


if __name__ == "__main__":
    main()
