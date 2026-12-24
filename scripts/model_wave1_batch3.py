"""Model the third wave 1 batch as formed parts, not envelope boxes.

Run with Blender:
  blender --background --python scripts/model_wave1_batch3.py -- <part-key>

Authored in Blender Z-up meters. glTF export writes Y-up.
No manufacturer logos or wordmarks are modeled.
Front faces look toward -Y so the catalog camera sees ports and controls.
"""

from __future__ import annotations

import math
import os
import sys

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


def cut_slot(target, name, size, location, material):
    cutter = cube(name, size, location, material)
    boolean(target, cutter)
    return target


def build_gateway():
    # Light gray outdoor cabinet. Keep the body darker than the studio so the door reads.
    white = mat("enclosure", (0.46, 0.47, 0.48), roughness=0.52, metallic=0.08)
    dark = mat("seam", (0.12, 0.13, 0.14), roughness=0.5, metallic=0.1)
    metal = mat("latch", (0.38, 0.39, 0.41), roughness=0.32, metallic=0.7)
    led = mat("status", (0.18, 0.62, 0.32), roughness=0.3, metallic=0.0)
    # Datasheet envelope: 411 mm wide, 660 mm high, 149 mm deep.
    body = rounded_slab("body", (0.411, 0.138, 0.660), (0, 0.003, 0.330), white, 0.012, 4)
    door = rounded_slab("door", (0.388, 0.008, 0.620), (0, -0.068, 0.336), white, 0.006, 3)
    seam = cube("door_seam", (0.396, 0.002, 0.628), (0, -0.064, 0.336), dark)
    latch = cube("latch", (0.014, 0.006, 0.042), (0.184, -0.073, 0.330), metal)
    bevel(latch, 0.0015, 2)
    cylinder("status_led", 0.0045, 0.003, (-0.150, -0.073, 0.560), led, vertices=16, rotation=(math.radians(90), 0, 0))
    for z in (0.18, 0.34, 0.50):
        cylinder(f"hinge_{z}", 0.006, 0.018, (-0.198, -0.066, z), metal, vertices=16, rotation=(math.radians(90), 0, 0))
    for x in (-0.12, 0.0, 0.12):
        cut_slot(body, "knockout", (0.030, 0.024, 0.016), (x, -0.010, 0.010), dark)
        cylinder("conduit", 0.013, 0.008, (x, -0.010, 0.006), dark, vertices=20)
    for i, x in enumerate((-0.14, -0.07, 0.0, 0.07, 0.14)):
        cube(f"vent_{i}", (0.028, 0.003, 0.006), (x, -0.073, 0.070), dark)
    _ = door, seam
    recenter_on_ground()


def build_ds225():
    case = mat("chassis", (0.10, 0.105, 0.11), roughness=0.48, metallic=0.15)
    tray = mat("tray", (0.18, 0.185, 0.19), roughness=0.42, metallic=0.08)
    dark = mat("bay", (0.03, 0.03, 0.032), roughness=0.55, metallic=0.05)
    led = mat("led", (0.25, 0.75, 0.32), roughness=0.25, metallic=0.0)
    blue = mat("power", (0.15, 0.35, 0.75), roughness=0.35, metallic=0.1)
    metal = mat("port", (0.45, 0.46, 0.48), roughness=0.3, metallic=0.75)
    # 108 mm wide, 165 mm high, 232.2 mm deep. Keep trays and fan inside the envelope.
    body = rounded_slab("body", (0.108, 0.2322, 0.165), (0, 0, 0.0825), case, 0.004, 3)
    for i, x in enumerate((-0.024, 0.024)):
        cut_slot(body, f"bay_{i}", (0.046, 0.016, 0.130), (x, -0.110, 0.086), dark)
        bay = cube(f"tray_{i}", (0.042, 0.010, 0.124), (x, -0.110, 0.086), tray)
        bevel(bay, 0.0012, 2)
        handle = cube(f"handle_{i}", (0.026, 0.004, 0.009), (x, -0.114, 0.030), dark)
        _ = handle
    for i, z in enumerate((0.138, 0.126, 0.114, 0.102, 0.090)):
        cylinder(f"led_{i}", 0.0022, 0.0024, (-0.042, -0.115, z), led, vertices=12, rotation=(math.radians(90), 0, 0))
    cylinder("power_btn", 0.006, 0.003, (0.040, -0.115, 0.028), blue, vertices=20, rotation=(math.radians(90), 0, 0))
    cut_slot(body, "usb_front", (0.012, 0.010, 0.005), (0.040, -0.112, 0.048), dark)
    cut_slot(body, "fan_cut", (0.090, 0.010, 0.090), (0.0, 0.112, 0.095), dark)
    fan = cylinder("fan", 0.042, 0.003, (0.0, 0.113, 0.095), dark, vertices=40, rotation=(math.radians(90), 0, 0))
    hub = cylinder("fan_hub", 0.011, 0.0035, (0.0, 0.1135, 0.095), case, vertices=20, rotation=(math.radians(90), 0, 0))
    for x, z in ((-0.030, 0.040), (-0.008, 0.040), (0.016, 0.040), (0.034, 0.062)):
        cut_slot(body, "rear_port", (0.014, 0.012, 0.012), (x, 0.112, z), metal)
        cube("rear_port_dark", (0.012, 0.002, 0.010), (x, 0.114, z), dark)
    for x, y in ((-0.038, -0.090), (0.038, -0.090), (-0.038, 0.090), (0.038, 0.090)):
        cylinder("foot", 0.008, 0.006, (x, y, 0.003), dark, vertices=16)
    _ = fan, hub
    recenter_on_ground()


def build_mac_mini():
    silver = mat("aluminum", (0.48, 0.49, 0.51), roughness=0.38, metallic=0.78)
    black = mat("foot", (0.04, 0.04, 0.045), roughness=0.55, metallic=0.05)
    port = mat("port", (0.02, 0.02, 0.022), roughness=0.4, metallic=0.2)
    led = mat("led", (0.85, 0.9, 0.95), roughness=0.2, metallic=0.0)
    # 127 x 127 x 50 mm. Front ports face -Y.
    body = rounded_slab("body", (0.127, 0.127, 0.046), (0, 0, 0.027), silver, 0.018, 6)
    foot = cylinder("foot", 0.046, 0.006, (0, 0, 0.003), black, vertices=64)
    for i in range(36):
        angle = i * math.tau / 36
        slot = cube(
            "vent",
            (0.0032, 0.010, 0.004),
            (math.cos(angle) * 0.052, math.sin(angle) * 0.052, 0.004),
            black,
        )
        slot.rotation_euler[2] = angle
        apply_all(slot)
    cylinder("power", 0.0032, 0.002, (0.048, -0.048, 0.0045), silver, vertices=16)
    for x in (-0.028, -0.014):
        cut_slot(body, "usbc_front", (0.009, 0.008, 0.0034), (x, -0.062, 0.018), port)
        cube("usbc_front_dark", (0.0082, 0.0012, 0.0028), (x, -0.0628, 0.018), port)
    cylinder("jack", 0.0026, 0.006, (0.030, -0.062, 0.018), port, vertices=16, rotation=(math.radians(90), 0, 0))
    cylinder("front_led", 0.0014, 0.002, (0.018, -0.0635, 0.018), led, vertices=12, rotation=(math.radians(90), 0, 0))
    cut_slot(body, "power_in", (0.016, 0.010, 0.012), (-0.042, 0.062, 0.020), port)
    cube("power_in_dark", (0.014, 0.0012, 0.010), (-0.042, 0.0628, 0.020), port)
    cut_slot(body, "ethernet", (0.016, 0.010, 0.014), (-0.016, 0.062, 0.020), port)
    cube("ethernet_dark", (0.014, 0.0012, 0.012), (-0.016, 0.0628, 0.020), port)
    cut_slot(body, "hdmi", (0.015, 0.010, 0.006), (0.006, 0.062, 0.020), port)
    cube("hdmi_dark", (0.013, 0.0012, 0.0046), (0.006, 0.0628, 0.020), port)
    for x in (0.024, 0.034, 0.044):
        cut_slot(body, "tb", (0.009, 0.008, 0.0034), (x, 0.062, 0.020), port)
        cube("tb_dark", (0.0082, 0.0012, 0.0028), (x, 0.0628, 0.020), port)
    _ = foot
    recenter_on_ground()


def build_ecobee():
    glass = mat("glass", (0.03, 0.035, 0.04), roughness=0.12, metallic=0.05)
    metal = mat("zinc", (0.42, 0.43, 0.45), roughness=0.34, metallic=0.8)
    screen = mat("screen", (0.015, 0.02, 0.03), roughness=0.18, metallic=0.0)
    sensor = mat("sensor", (0.08, 0.10, 0.12), roughness=0.2, metallic=0.1)
    hole = mat("grille", (0.05, 0.05, 0.055), roughness=0.5, metallic=0.2)
    # 103.89 mm square-round face, 25.9 mm deep. Stand upright facing -Y.
    body = cylinder("body", 0.0519, 0.020, (0, 0.002, 0.052), metal, vertices=64, rotation=(math.radians(90), 0, 0))
    face = cylinder("face", 0.0505, 0.0035, (0, -0.010, 0.052), glass, vertices=64, rotation=(math.radians(90), 0, 0))
    display = cylinder("display", 0.041, 0.0014, (0, -0.0120, 0.052), screen, vertices=64, rotation=(math.radians(90), 0, 0))
    rim = cylinder("rim", 0.0519, 0.0026, (0, -0.0084, 0.052), metal, vertices=64, rotation=(math.radians(90), 0, 0))
    cylinder("occupancy", 0.0042, 0.0016, (0.0, -0.0124, 0.086), sensor, vertices=20, rotation=(math.radians(90), 0, 0))
    for i, x in enumerate((-0.012, -0.006, 0.0, 0.006, 0.012)):
        cylinder(f"speaker_{i}", 0.0013, 0.0014, (x, -0.0123, 0.022), hole, vertices=10, rotation=(math.radians(90), 0, 0))
    _ = body, face, display, rim
    recenter_on_ground()


def build_certainteed():
    frame = mat("frame", (0.04, 0.04, 0.045), roughness=0.38, metallic=0.55)
    glass = mat("glass", (0.08, 0.10, 0.14), roughness=0.12, metallic=0.15)
    cell = mat("cell", (0.05, 0.08, 0.16), roughness=0.28, metallic=0.2)
    bus = mat("busbar", (0.62, 0.64, 0.66), roughness=0.3, metallic=0.7)
    box = mat("jbox", (0.06, 0.06, 0.065), roughness=0.5, metallic=0.1)
    # 1133 mm wide, 1721 mm high, 30 mm deep. Stand upright facing -Y.
    width, height, depth = 1.133, 1.721, 0.030
    rail = 0.030
    body = cube("frame", (width, depth, height), (0, 0, height * 0.5), frame)
    bevel(body, 0.002, 2)
    glass_face = cube(
        "glass",
        (width - 2 * rail, 0.004, height - 2 * rail),
        (0, -0.012, height * 0.5),
        glass,
    )
    cols, rows = 6, 18
    inner_w = width - 2 * rail - 0.016
    inner_h = height - 2 * rail - 0.016
    cell_w = inner_w / cols - 0.004
    cell_h = inner_h / rows - 0.003
    origin_x = -inner_w * 0.5 + (inner_w / cols) * 0.5
    origin_z = rail + 0.008 + (inner_h / rows) * 0.5
    for row in range(rows):
        for col in range(cols):
            x = origin_x + col * (inner_w / cols)
            z = origin_z + row * (inner_h / rows)
            cube(f"cell_{row}_{col}", (cell_w, 0.0012, cell_h), (x, -0.0144, z), cell)
        z = origin_z + row * (inner_h / rows)
        cube(f"bus_{row}", (inner_w, 0.0006, 0.0014), (0, -0.0150, z), bus)
    jbox = cube("junction", (0.120, 0.006, 0.090), (0.0, 0.016, 1.40), box)
    bevel(jbox, 0.002, 2)
    _ = glass_face
    recenter_on_ground()


BUILDERS = {
    "tesla-gateway": (
        "catalog/parts/tesla/1841000-x1-y/submissions/agent-wiki-procedural-v1/model.glb",
        build_gateway,
    ),
    "synology-ds225": (
        "catalog/parts/synology/ds225plus/submissions/agent-wiki-procedural-v1/model.glb",
        build_ds225,
    ),
    "apple-mac-mini": (
        "catalog/parts/apple/a3238/submissions/agent-wiki-procedural-v1/model.glb",
        build_mac_mini,
    ),
    "ecobee-premium": (
        "catalog/parts/ecobee/eb-state6-01/submissions/agent-wiki-procedural-v1/model.glb",
        build_ecobee,
    ),
    "certainteed-panel": (
        "catalog/parts/certainteed/ctm10400hc11-08/submissions/agent-wiki-procedural-v1/model.glb",
        build_certainteed,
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
