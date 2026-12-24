"""Model the second wave 1 batch as formed parts, not envelope boxes.

Run with Blender:
  blender --background --python scripts/model_wave1_batch2.py -- <part-key>

Authored in Blender Z-up meters. glTF export writes Y-up.
No manufacturer logos or wordmarks are modeled.
"""

from __future__ import annotations

import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADAFRUIT_FEATHER_GLB = "/tmp/adafruit-cad/feather.glb"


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


def world_bbox(objects):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in objects:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            mins.x, mins.y, mins.z = min(mins.x, world.x), min(mins.y, world.y), min(mins.z, world.z)
            maxs.x, maxs.y, maxs.z = max(maxs.x, world.x), max(maxs.y, world.y), max(maxs.z, world.z)
    return mins, maxs


def recenter_on_ground():
    objects = mesh_objects()
    mins, maxs = world_bbox(objects)
    shift = Vector((-(mins.x + maxs.x) * 0.5, -(mins.y + maxs.y) * 0.5, -mins.z))
    for obj in objects:
        obj.location += shift
        apply_all(obj)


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


def rounded_slab(name, size, location, material, radius, segments=4):
    obj = cube(name, size, location, material)
    bevel(obj, radius, segments)
    return obj


def feather_material(name):
    key = name.lower()
    if key.startswith("board"):
        return mat("pcb_black", (0.02, 0.02, 0.025), roughness=0.55, metallic=0.05)
    if "usb" in key:
        return mat("usb_steel", (0.72, 0.74, 0.76), roughness=0.28, metallic=0.9)
    if "jst" in key:
        return mat("jst_cream", (0.86, 0.82, 0.70), roughness=0.42, metallic=0.0)
    if "btn" in key or "sw" in key:
        return mat("button_metal", (0.62, 0.63, 0.65), roughness=0.32, metallic=0.75)
    if "led" in key:
        return mat("led_clear", (0.75, 0.82, 0.55), roughness=0.2, metallic=0.0)
    if "crystal" in key:
        return mat("crystal", (0.70, 0.72, 0.74), roughness=0.25, metallic=0.8)
    if any(token in key for token in ("qfn", "soic", "sot", "sod")):
        return mat("ic_black", (0.04, 0.04, 0.045), roughness=0.4, metallic=0.1)
    if "0805" in key or "0603" in key or "chipled" in key:
        return mat("passive", (0.18, 0.16, 0.12), roughness=0.45, metallic=0.15)
    return mat("component", (0.12, 0.12, 0.13), roughness=0.4, metallic=0.2)


def build_feather():
    if not os.path.exists(ADAFRUIT_FEATHER_GLB):
        raise SystemExit("missing Adafruit Feather GLB conversion at " + ADAFRUIT_FEATHER_GLB)
    bpy.ops.import_scene.gltf(filepath=ADAFRUIT_FEATHER_GLB)
    # CAD arrives standing on the long edge, components toward -Y.
    bpy.ops.object.select_all(action="DESELECT")
    meshes = mesh_objects()
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH":
            bpy.data.objects.remove(obj, do_unlink=True)
    from mathutils import Matrix
    rot = Matrix.Rotation(math.radians(-90), 4, "X")
    for obj in mesh_objects():
        obj.matrix_world = rot @ obj.matrix_world
        apply_all(obj)
        assign(obj, feather_material(obj.name))
        if "board" in obj.name.lower() or "usb" in obj.name.lower():
            shade_smooth(obj)
    recenter_on_ground()
    mins, maxs = world_bbox(mesh_objects())
    print("feather blender size", tuple(round(v, 5) for v in (maxs - mins)))


def add_plated_hole(board, x, y, z, radius, depth, gold):
    hole = cylinder("hole", radius, depth, (x, y, z), gold, vertices=20)
    boolean(board, hole)
    ring = cylinder("pad", radius + 0.00055, 0.00012, (x, y, z + 0.00078), gold, vertices=20)
    ring_hole = cylinder("pad_hole", radius, 0.0003, (x, y, z + 0.00078), gold, vertices=16)
    boolean(ring, ring_hole)
    return ring


def build_stemma(name, x, y, facing, cream, dark):
    # JST SH 4-pin housing, about 6.0 x 4.8 x 2.9 mm, opening toward the short edge.
    body = cube(name, (0.0048, 0.0060, 0.0029), (x, y, 0.0016 + 0.00145), cream)
    bevel(body, 0.00018, 2)
    slot = cube(name + "_slot", (0.0024, 0.0044, 0.0016), (x + facing * 0.0019, y, 0.00305), dark)
    boolean(body, slot)
    mouth = cube(name + "_mouth", (0.00035, 0.0040, 0.0014), (x + facing * 0.00245, y, 0.00305), dark)
    latch = cube(name + "_latch", (0.0016, 0.0034, 0.00045), (x - facing * 0.0006, y, 0.00455), cream)
    _ = mouth
    return body, latch


def build_bme280():
    pcb = mat("pcb_black", (0.012, 0.012, 0.014), roughness=0.52, metallic=0.04)
    gold = mat("enig_gold", (0.78, 0.60, 0.22), roughness=0.28, metallic=0.85)
    cream = mat("stemma_cream", (0.90, 0.86, 0.74), roughness=0.4, metallic=0.0)
    metal = mat("sensor_can", (0.62, 0.63, 0.65), roughness=0.28, metallic=0.82)
    dark = mat("ic_black", (0.04, 0.04, 0.045), roughness=0.4, metallic=0.1)
    tan = mat("passive", (0.32, 0.24, 0.14), roughness=0.45, metallic=0.1)
    board = rounded_slab("pcb", (0.0252, 0.0180, 0.0016), (0, 0, 0.0008), pcb, 0.0016, 5)
    # Photo layout: header on the near long edge, STEMMA QT on both short ends,
    # one mounting hole by the header and one on the far corner.
    add_plated_hole(board, -0.0104, -0.0064, 0.0008, 0.00125, 0.003, gold)
    add_plated_hole(board, 0.0104, 0.0064, 0.0008, 0.00125, 0.003, gold)
    for x in (-0.00762, -0.00508, -0.00254, 0.0, 0.00254, 0.00508, 0.00762):
        add_plated_hole(board, x, -0.0067, 0.0008, 0.0005, 0.003, gold)
    build_stemma("stemma_left", -0.0094, 0.0034, -1, cream, dark)
    build_stemma("stemma_right", 0.0094, 0.0034, 1, cream, dark)
    sensor = cube("bme280", (0.0025, 0.0025, 0.00095), (0.0004, 0.0006, 0.00215), metal)
    bevel(sensor, 0.00008, 1)
    vent = cylinder("sensor_vent", 0.00028, 0.0004, (0.0004, 0.0006, 0.00255), dark, vertices=12)
    cube("regulator", (0.0029, 0.0016, 0.00105), (-0.0034, 0.0024, 0.00215), dark)
    cube("level", (0.0030, 0.0030, 0.0009), (0.0036, 0.0018, 0.0021), dark)
    cube("sot", (0.0029, 0.0015, 0.0010), (-0.0012, -0.0024, 0.00215), dark)
    for i, (x, y, sx, sy) in enumerate(
        (
            (-0.0052, 0.0012, 0.0016, 0.0008),
            (-0.0030, -0.0006, 0.0016, 0.0008),
            (0.0022, -0.0022, 0.0008, 0.0016),
            (0.0048, -0.0014, 0.0016, 0.0008),
            (0.0056, 0.0036, 0.0008, 0.0016),
            (-0.0060, -0.0028, 0.0016, 0.0008),
            (0.0014, 0.0038, 0.0016, 0.0008),
        )
    ):
        cube(f"passive_{i}", (sx, sy, 0.0005), (x, y, 0.0019), tan)
    _ = vent
    recenter_on_ground()


def build_mgn12c():
    steel = mat("block_steel", (0.55, 0.57, 0.60), roughness=0.28, metallic=0.85)
    dark = mat("end_cap", (0.06, 0.06, 0.07), roughness=0.5, metallic=0.05)
    seal = mat("end_seal", (0.12, 0.12, 0.13), roughness=0.7, metallic=0.0)
    body = cube("block", (0.027, 0.0284, 0.013), (0, 0, 0.0065), steel)
    bevel(body, 0.0006, 3)
    channel = cube("rail_channel", (0.0126, 0.032, 0.0090), (0, 0, 0.0032), steel)
    boolean(body, channel)
    # Side relief so the U profile reads from a three-quarter view.
    for x in (-0.0124, 0.0124):
        relief = cube("relief", (0.0024, 0.024, 0.0045), (x, 0, 0.0024), steel)
        boolean(body, relief)
    for x in (-0.010, 0.010):
        for y in (-0.0075, 0.0075):
            hole = cylinder("mount", 0.00135, 0.016, (x, y, 0.008), steel, vertices=24)
            boolean(body, hole)
            cbore = cylinder("cbore", 0.0026, 0.0022, (x, y, 0.0122), steel, vertices=24)
            boolean(body, cbore)
            liner = cylinder("hole_liner", 0.00115, 0.004, (x, y, 0.0104), dark, vertices=16)
            _ = liner
    for y, name in ((-0.01585, "cap_rear"), (0.01585, "cap_front")):
        cap = cube(name, (0.0262, 0.00315, 0.0122), (0, y, 0.0064), dark)
        bevel(cap, 0.0003, 2)
        seal_cut = cube(name + "_seal", (0.0134, 0.0042, 0.0092), (0, y, 0.0036), seal)
        boolean(cap, seal_cut)
        grease = cylinder(
            name + "_lube",
            0.0007,
            0.004,
            (0.008, y, 0.0085),
            dark,
            vertices=12,
            rotation=(math.radians(90), 0, 0),
        )
        boolean(cap, grease)
    for x in (-0.0126, 0.0126):
        cover = cube("return", (0.0016, 0.022, 0.0065), (x, 0, 0.0072), steel)
        bevel(cover, 0.0002, 1)
    recenter_on_ground()


def tube(name, radius, depth, location, material, rotation=(0, 0, 0)):
    return cylinder(name, radius, depth, location, material, vertices=16, rotation=rotation)


def build_ibc():
    bottle = mat("hdpe", (0.86, 0.88, 0.90), roughness=0.38, metallic=0.0)
    steel = mat("galv", (0.62, 0.64, 0.66), roughness=0.34, metallic=0.75)
    pallet = mat("pallet_steel", (0.28, 0.30, 0.32), roughness=0.45, metallic=0.55)
    cap = mat("fill_cap", (0.72, 0.08, 0.08), roughness=0.4, metallic=0.05)
    valve = mat("valve", (0.15, 0.28, 0.55), roughness=0.4, metallic=0.1)
    white = mat("valve_body", (0.9, 0.9, 0.88), roughness=0.4, metallic=0.0)
    cube("deck", (1.190, 0.990, 0.014), (0, 0, 0.118), pallet)
    for x in (-0.52, 0.0, 0.52):
        cube("runner", (0.11, 0.990, 0.110), (x, 0, 0.055), pallet)
    for y in (-0.42, 0.42):
        cube("cross", (1.190, 0.09, 0.05), (0, y, 0.090), pallet)
    body = cube("bottle", (1.120, 0.920, 0.960), (0, 0, 0.130 + 0.480), bottle)
    bevel(body, 0.080, 5)
    well = cylinder("well", 0.100, 0.036, (0.0, 0.0, 1.055), bottle, vertices=36)
    boolean(body, well)
    neck = cylinder("neck", 0.078, 0.030, (0.0, 0.0, 1.068), bottle, vertices=36)
    lid = cylinder("lid", 0.084, 0.024, (0.0, 0.0, 1.092), cap, vertices=36)
    bevel(lid, 0.003, 2)
    for i in range(12):
        angle = i * math.tau / 12
        rib = cube(
            "cap_rib",
            (0.006, 0.012, 0.018),
            (math.cos(angle) * 0.078, math.sin(angle) * 0.078, 1.092),
            cap,
        )
        rib.rotation_euler[2] = angle
        apply_all(rib)
    # Valve sits in the front recess. Preview camera looks from -Y, so the
    # discharge spout has to clear the cage bars to read at a glance.
    recess = cube("valve_recess", (0.22, 0.08, 0.16), (0.0, -0.445, 0.195), bottle)
    boolean(body, recess)
    outlet = cylinder(
        "outlet", 0.034, 0.060, (0.0, -0.448, 0.188), white, vertices=28, rotation=(math.radians(90), 0, 0)
    )
    flange = cylinder(
        "flange", 0.046, 0.012, (0.0, -0.478, 0.188), white, vertices=28, rotation=(math.radians(90), 0, 0)
    )
    handle = cube("handle", (0.110, 0.018, 0.016), (0.0, -0.492, 0.228), valve)
    spout = cylinder(
        "spout", 0.026, 0.040, (0.0, -0.496, 0.178), white, vertices=24, rotation=(math.radians(90), 0, 0)
    )
    cap_end = cylinder(
        "spout_cap", 0.028, 0.010, (0.0, -0.516, 0.178), white, vertices=24, rotation=(math.radians(90), 0, 0)
    )
    radius = 0.009
    corner_r = 0.055
    half_x, half_y = 0.591, 0.491
    xs = [-0.50 + i * (1.00 / 6) for i in range(7)]
    ys = [-0.38 + i * (0.76 / 5) for i in range(6)]
    z0, z1 = 0.140, 1.145
    height = z1 - z0
    mid_z = (z0 + z1) * 0.5
    for x in xs:
        tube("bar_front", radius, height, (x, half_y, mid_z), steel)
        tube("bar_back", radius, height, (x, -half_y, mid_z), steel)
    for y in ys:
        tube("bar_left", radius, height, (-half_x, y, mid_z), steel)
        tube("bar_right", radius, height, (half_x, y, mid_z), steel)
    ring_z = (0.20, 0.42, 0.64, 0.86, 1.06, 1.145)
    for z in ring_z:
        tube("ring_front", radius, 1.08, (0, half_y, z), steel, rotation=(0, math.radians(90), 0))
        tube("ring_back", radius, 1.08, (0, -half_y, z), steel, rotation=(0, math.radians(90), 0))
        tube("ring_left", radius, 0.88, (-half_x, 0, z), steel, rotation=(math.radians(90), 0, 0))
        tube("ring_right", radius, 0.88, (half_x, 0, z), steel, rotation=(math.radians(90), 0, 0))
        for sx, sy, a0 in (
            (1, 1, 0.0),
            (-1, 1, math.pi / 2),
            (-1, -1, math.pi),
            (1, -1, 3 * math.pi / 2),
        ):
            cx = sx * (half_x - corner_r)
            cy = sy * (half_y - corner_r)
            for step in range(5):
                ang = a0 + (step + 0.5) * (math.pi / 2) / 5
                px = cx + math.cos(ang) * corner_r
                py = cy + math.sin(ang) * corner_r
                tube("corner_ring", radius, corner_r * 0.42, (px, py, z), steel, rotation=(0, 0, ang))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx = sx * (half_x - corner_r)
            cy = sy * (half_y - corner_r)
            for step in range(4):
                ang = (0 if sx > 0 and sy > 0 else math.pi / 2 if sx < 0 and sy > 0 else math.pi if sx < 0 else 3 * math.pi / 2)
                ang += (step + 0.5) * (math.pi / 2) / 4
                px = cx + math.cos(ang) * corner_r
                py = cy + math.sin(ang) * corner_r
                tube("corner_bar", radius + 0.0005, height, (px, py, mid_z), steel)
    _ = neck, outlet, flange, handle, spout, cap_end
    recenter_on_ground()


BUILDERS = {
    "adafruit-4884": (
        "catalog/parts/adafruit/4884/submissions/adafruit-cad-mit-v1/model.glb",
        build_feather,
    ),
    "adafruit-2652": (
        "catalog/parts/adafruit/2652/submissions/adafruit-cad-mit-v1/model.glb",
        build_bme280,
    ),
    "hiwin-mgn12c": (
        "catalog/parts/hiwin/mgn12c/submissions/agent-wiki-procedural-v1/model.glb",
        build_mgn12c,
    ),
    "schutz-ibc": (
        "catalog/parts/schutz/ecobulk-mx-1000/submissions/agent-wiki-procedural-v1/model.glb",
        build_ibc,
    ),
}


def main():
    key = sys.argv[sys.argv.index("--") + 1]
    rel, builder = BUILDERS[key]
    clear_scene()
    builder()
    export_glb(os.path.join(ROOT, rel))
    mins, maxs = world_bbox(mesh_objects())
    size = (maxs - mins) * 1000.0
    print("wrote", rel, "bbox_mm", tuple(round(v, 2) for v in size), "objects", len(mesh_objects()))


if __name__ == "__main__":
    main()
