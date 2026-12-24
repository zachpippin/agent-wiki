"""Model the Raspberry Pi wave 1 boards and camera as formed parts.

Run with Blender:
  blender --background --python scripts/model_wave1_batch4.py -- <part-key>

Authored in Blender Z-up meters. glTF export writes Y-up.
No manufacturer logos or wordmarks are modeled.
Boards lie flat so the catalog camera sees the component face.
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


def cylinder(name, radius, depth, location, material, vertices=32, rotation=(0, 0, 0)):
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


def add_hole(board, x, y, z, radius, depth, liner):
    cutter = cylinder("hole", radius, depth, (x, y, z), liner, vertices=16)
    boolean(board, cutter)
    cylinder("liner", radius * 0.82, 0.0004, (x, y, z + 0.0007), liner, vertices=16)


def add_header(name, x, y, cols, rows, pitch, plastic, gold):
    width = (cols - 1) * pitch + 0.0024
    depth = (rows - 1) * pitch + 0.0024
    cube(name, (width, depth, 0.0025), (x, y, 0.00285), plastic)
    for col in range(cols):
        for row in range(rows):
            px = x + (col - (cols - 1) / 2) * pitch
            py = y + (row - (rows - 1) / 2) * pitch
            cube(f"{name}_pin_{col}_{row}", (0.00064, 0.00064, 0.006), (px, py, 0.0054), gold)


def build_pi5():
    pcb = mat("pcb", (0.05, 0.28, 0.12), roughness=0.48, metallic=0.04)
    gold = mat("gold", (0.78, 0.60, 0.22), roughness=0.28, metallic=0.85)
    metal = mat("shield", (0.62, 0.63, 0.65), roughness=0.28, metallic=0.82)
    dark = mat("ic", (0.04, 0.04, 0.045), roughness=0.4, metallic=0.1)
    plastic = mat("plastic", (0.08, 0.08, 0.09), roughness=0.5, metallic=0.05)
    usb = mat("usb", (0.55, 0.56, 0.58), roughness=0.3, metallic=0.7)
    # 85 x 56 mm board. Height stays near the 20 mm connector envelope.
    board = rounded_slab("pcb", (0.085, 0.056, 0.0016), (0, 0, 0.0008), pcb, 0.003, 4)
    for x, y in ((-0.029, -0.0245), (0.029, -0.0245), (-0.029, 0.0245), (0.029, 0.0245)):
        add_hole(board, x, y, 0.0008, 0.00135, 0.004, gold)
    add_header("gpio", 0.0, 0.0235, 20, 2, 0.00254, plastic, gold)
    cube("soc", (0.015, 0.015, 0.0014), (-0.006, -0.002, 0.0023), metal)
    cube("rp1", (0.012, 0.012, 0.0012), (0.016, -0.004, 0.0022), dark)
    cube("ram", (0.010, 0.008, 0.0011), (-0.018, 0.008, 0.00215), dark)
    cube("usb_c", (0.009, 0.0074, 0.0032), (-0.036, -0.018, 0.0024), metal)
    cube("hdmi0", (0.0075, 0.0062, 0.0030), (-0.022, -0.024, 0.0023), metal)
    cube("hdmi1", (0.0075, 0.0062, 0.0030), (-0.010, -0.024, 0.0023), metal)
    cube("usb3", (0.014, 0.013, 0.0178), (0.018, -0.020, 0.0097), usb)
    cube("usb2", (0.014, 0.013, 0.0178), (0.034, -0.020, 0.0097), usb)
    cube("ethernet", (0.016, 0.014, 0.0155), (0.034, 0.016, 0.0085), metal)
    cube("csi", (0.022, 0.0034, 0.0022), (-0.028, 0.010, 0.0020), plastic)
    cube("dsi", (0.022, 0.0034, 0.0022), (-0.028, 0.002, 0.0020), plastic)
    cube("fan", (0.006, 0.004, 0.0024), (0.006, 0.012, 0.0020), plastic)
    cube("pcie", (0.016, 0.0032, 0.0020), (0.010, -0.008, 0.0019), plastic)
    recenter_on_ground()


def build_pico(chip_size=0.007):
    pcb = mat("pcb", (0.05, 0.28, 0.12), roughness=0.48, metallic=0.04)
    gold = mat("gold", (0.78, 0.60, 0.22), roughness=0.28, metallic=0.85)
    dark = mat("ic", (0.04, 0.04, 0.045), roughness=0.4, metallic=0.1)
    metal = mat("usb", (0.62, 0.63, 0.65), roughness=0.28, metallic=0.82)
    button = mat("button", (0.12, 0.12, 0.13), roughness=0.45, metallic=0.1)
    led = mat("led", (0.25, 0.75, 0.32), roughness=0.25, metallic=0.0)
    board = rounded_slab("pcb", (0.051, 0.021, 0.0010), (0, 0, 0.0005), pcb, 0.001, 3)
    cube("usb", (0.0075, 0.0056, 0.0026), (-0.0208, 0.0, 0.0018), metal)
    cube("mcu", (chip_size, chip_size, 0.0009), (0.002, 0.0, 0.00145), dark)
    cube("flash", (0.004, 0.003, 0.0008), (0.012, 0.0, 0.0014), dark)
    if chip_size > 0.007:
        cube("pmic", (0.0032, 0.0032, 0.0008), (0.016, 0.005, 0.0014), dark)
    cube("bootsel", (0.0032, 0.0024, 0.0014), (-0.010, 0.006, 0.0017), button)
    cube("led", (0.0016, 0.0008, 0.0006), (-0.010, -0.006, 0.0013), led)
    for i in range(20):
        x = -0.022 + i * 0.00254
        add_hole(board, x, 0.0086, 0.0005, 0.0005, 0.003, gold)
        add_hole(board, x, -0.0086, 0.0005, 0.0005, 0.003, gold)
        cylinder(f"cast_t_{i}", 0.00055, 0.0010, (x, 0.0097, 0.0005), gold, vertices=10)
        cylinder(f"cast_b_{i}", 0.00055, 0.0010, (x, -0.0097, 0.0005), gold, vertices=10)
    for i, (x, y) in enumerate(((-0.006, 0.004), (0.008, 0.004), (0.008, -0.004), (-0.004, -0.004), (0.016, 0.003))):
        cube(f"passive_{i}", (0.0016, 0.0008, 0.0005), (x, y, 0.00125), gold)
    recenter_on_ground()


def build_pico2():
    build_pico(chip_size=0.0072)


def build_zero2w():
    pcb = mat("pcb", (0.05, 0.28, 0.12), roughness=0.48, metallic=0.04)
    gold = mat("gold", (0.78, 0.60, 0.22), roughness=0.28, metallic=0.85)
    dark = mat("ic", (0.04, 0.04, 0.045), roughness=0.4, metallic=0.1)
    metal = mat("shield", (0.62, 0.63, 0.65), roughness=0.28, metallic=0.82)
    plastic = mat("plastic", (0.08, 0.08, 0.09), roughness=0.5, metallic=0.05)
    board = rounded_slab("pcb", (0.065, 0.030, 0.0012), (0, 0, 0.0006), pcb, 0.002, 3)
    for x, y in ((-0.029, -0.0115), (0.029, -0.0115), (-0.029, 0.0115), (0.029, 0.0115)):
        add_hole(board, x, y, 0.0006, 0.00135, 0.003, gold)
    for i in range(20):
        x = -0.024 + i * 0.00254
        add_hole(board, x, 0.0122, 0.0006, 0.0005, 0.003, gold)
        add_hole(board, x, -0.0122, 0.0006, 0.0005, 0.003, gold)
    cube("soc", (0.012, 0.012, 0.0011), (0.004, 0.0, 0.00175), dark)
    cube("shield", (0.010, 0.008, 0.0014), (-0.016, 0.004, 0.0019), metal)
    cube("mini_hdmi", (0.011, 0.0064, 0.0030), (-0.024, -0.010, 0.0021), metal)
    cube("usb_data", (0.0075, 0.0056, 0.0026), (-0.008, -0.012, 0.0019), metal)
    cube("usb_pwr", (0.0075, 0.0056, 0.0026), (0.004, -0.012, 0.0019), metal)
    cube("csi", (0.016, 0.0032, 0.0020), (0.022, 0.008, 0.0018), plastic)
    recenter_on_ground()


def build_camera3():
    pcb = mat("pcb", (0.05, 0.28, 0.12), roughness=0.48, metallic=0.04)
    gold = mat("gold", (0.78, 0.60, 0.22), roughness=0.28, metallic=0.85)
    dark = mat("lens", (0.04, 0.04, 0.045), roughness=0.35, metallic=0.15)
    glass = mat("glass", (0.12, 0.16, 0.22), roughness=0.08, metallic=0.2)
    metal = mat("barrel", (0.35, 0.36, 0.38), roughness=0.3, metallic=0.7)
    plastic = mat("fpc", (0.08, 0.08, 0.09), roughness=0.5, metallic=0.05)
    # 25 x 24 x 11.5 mm including the lens.
    board = rounded_slab("pcb", (0.025, 0.024, 0.0012), (0, 0, 0.0006), pcb, 0.0015, 3)
    for x, y in ((-0.0105, -0.0095), (0.0105, -0.0095), (-0.0105, 0.0095), (0.0105, 0.0095)):
        add_hole(board, x, y, 0.0006, 0.0011, 0.003, gold)
    cylinder("barrel", 0.0072, 0.0085, (0, 0, 0.0054), metal, vertices=32)
    cylinder("lens", 0.0054, 0.0022, (0, 0, 0.0102), glass, vertices=32)
    cylinder("aperture", 0.0024, 0.0006, (0, 0, 0.0112), dark, vertices=20)
    cube("fpc", (0.016, 0.0030, 0.0016), (0, -0.010, 0.0016), plastic)
    cube("sensor", (0.006, 0.005, 0.0008), (0, 0, 0.0016), dark)
    recenter_on_ground()


def build_cm5():
    pcb = mat("pcb", (0.05, 0.28, 0.12), roughness=0.48, metallic=0.04)
    gold = mat("gold", (0.78, 0.60, 0.22), roughness=0.28, metallic=0.85)
    dark = mat("ic", (0.04, 0.04, 0.045), roughness=0.4, metallic=0.1)
    metal = mat("shield", (0.62, 0.63, 0.65), roughness=0.28, metallic=0.82)
    plastic = mat("conn", (0.08, 0.08, 0.09), roughness=0.5, metallic=0.05)
    # 55 x 40 x 4.7 mm. Show the connector face so the dual 100-pin rows read.
    board = rounded_slab("pcb", (0.055, 0.040, 0.0012), (0, 0, 0.0035), pcb, 0.0015, 3)
    cube("soc", (0.015, 0.015, 0.0010), (0.0, 0.000, 0.0024), metal)
    cube("ram", (0.010, 0.008, 0.0008), (-0.016, 0.006, 0.0025), dark)
    cube("emmc", (0.012, 0.010, 0.0008), (0.016, 0.006, 0.0025), dark)
    cube("conn_a", (0.034, 0.0046, 0.0018), (0.0, -0.0162, 0.0049), plastic)
    cube("conn_b", (0.034, 0.0046, 0.0018), (0.0, 0.0162, 0.0049), plastic)
    for i in range(24):
        x = -0.0155 + i * 0.00135
        cube(f"pin_a_{i}", (0.0004, 0.0018, 0.0004), (x, -0.0162, 0.0059), gold)
        cube(f"pin_b_{i}", (0.0004, 0.0018, 0.0004), (x, 0.0162, 0.0059), gold)
    for x, y in ((-0.024, -0.016), (0.024, -0.016), (-0.024, 0.016), (0.024, 0.016)):
        add_hole(board, x, y, 0.0035, 0.0011, 0.003, gold)
    recenter_on_ground()


BUILDERS = {
    "pi5": (
        "catalog/parts/raspberry-pi/sc1110-sc1403/submissions/agent-wiki-procedural-v1/model.glb",
        build_pi5,
    ),
    "pico": (
        "catalog/parts/raspberry-pi/sc0915/submissions/agent-wiki-procedural-v1/model.glb",
        build_pico,
    ),
    "pico2": (
        "catalog/parts/raspberry-pi/sc1631/submissions/agent-wiki-procedural-v1/model.glb",
        build_pico2,
    ),
    "zero2w": (
        "catalog/parts/raspberry-pi/sc0510/submissions/agent-wiki-procedural-v1/model.glb",
        build_zero2w,
    ),
    "camera3": (
        "catalog/parts/raspberry-pi/sc0872/submissions/agent-wiki-procedural-v1/model.glb",
        build_camera3,
    ),
    "cm5": (
        "catalog/parts/raspberry-pi/raspberry-pi-compute-module-5/submissions/agent-wiki-procedural-v1/model.glb",
        build_cm5,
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
