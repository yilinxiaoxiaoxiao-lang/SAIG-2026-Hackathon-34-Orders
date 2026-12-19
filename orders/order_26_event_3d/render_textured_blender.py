"""Blender 5.3.1 real-photo texture-mapped 3D reconstruction renderer for SAIG #26 & #22."""

import math
import os
import sys
import bpy


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_textured_mat(name, img_path, emission_strength=0.0, roughness=0.55):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if img_path and os.path.isfile(img_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(img_path)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_solid_mat(name, rgba, roughness=0.45, metallic=0.0, emission=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission > 0:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def add_box(name, loc, scale, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    return obj


def add_textured_plane(name, loc, size_x, size_y, rot, mat):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (size_x, size_y, 1.0)
    obj.data.materials.append(mat)
    return obj


def setup_render(scene, width=1440, height=840):
    # Blender 5.x EEVEE Next / EEVEE fast high-quality render
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        try:
            scene.render.engine = eng
            break
        except Exception:
            continue
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Standard"
    scene.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.06, 0.08, 0.12, 1.0)
        bg.inputs["Strength"].default_value = 0.8


def setup_camera_and_lights(cam_loc, target_loc, lens=32.0):
    bpy.ops.object.camera_add(location=cam_loc)
    cam = bpy.context.active_object
    direction = (
        target_loc[0] - cam_loc[0],
        target_loc[1] - cam_loc[1],
        target_loc[2] - cam_loc[2],
    )
    import mathutils
    rot_quat = mathutils.Vector(direction).to_track_quat("-Z", "Y")
    cam.rotation_euler = rot_quat.to_euler()
    cam.data.lens = lens
    bpy.context.scene.camera = cam

    # Warm key sun
    bpy.ops.object.light_add(type="SUN", location=(8, -10, 14), rotation=(math.radians(48), math.radians(15), math.radians(32)))
    sun = bpy.context.active_object
    sun.data.energy = 2.8
    sun.data.color = (1.0, 0.93, 0.84)

    # Cool architectural fill area light
    bpy.ops.object.light_add(type="AREA", location=(-10, -8, 9), rotation=(math.radians(55), 0, math.radians(-42)))
    fill = bpy.context.active_object
    fill.data.energy = 900.0
    fill.data.size = 6.0
    fill.data.color = (0.76, 0.88, 1.0)

    # Stage warm accent spot
    bpy.ops.object.light_add(type="AREA", location=(0, 3.5, 6.2), rotation=(math.radians(18), 0, 0))
    stage_l = bpy.context.active_object
    stage_l.data.energy = 650.0
    stage_l.data.size = 5.0
    stage_l.data.color = (1.0, 0.86, 0.68)


def render_venue_26(street_photo, kv_photo, out_png, is_market=False):
    clear_scene()
    scene = bpy.context.scene
    setup_render(scene, 1440, 840)

    mat_floor = make_solid_mat("Floor", (0.16, 0.17, 0.19, 1.0), roughness=0.72)
    mat_carpet = make_solid_mat("Carpet", (0.48, 0.16, 0.12, 1.0) if not is_market else (0.14, 0.36, 0.31, 1.0), roughness=0.85)
    mat_stage = make_solid_mat("Stage", (0.11, 0.13, 0.16, 1.0), roughness=0.4)
    mat_wood = make_solid_mat("Wood", (0.46, 0.28, 0.16, 1.0), roughness=0.5)
    mat_gold = make_solid_mat("Gold", (0.85, 0.65, 0.24, 1.0), roughness=0.28, metallic=0.85)
    mat_white = make_solid_mat("White", (0.92, 0.91, 0.88, 1.0), roughness=0.55)
    mat_teal = make_solid_mat("Teal", (0.06, 0.45, 0.43, 1.0), roughness=0.4)
    mat_awning = make_solid_mat("Awning", (0.78, 0.28, 0.20, 1.0), roughness=0.6)

    mat_street = make_textured_mat("StreetWall", street_photo, emission_strength=0.18, roughness=0.65)
    mat_led = make_textured_mat("StageLED", kv_photo, emission_strength=1.35, roughness=0.2)

    # Venue floor & central walkway carpet
    add_box("Floor", (0, 0, -0.1), (20, 12, 0.2), mat_floor)
    add_box("CenterAisle", (0, -0.6, 0.015), (3.0, 10.6, 0.03), mat_carpet)

    # Real Wuhan Street Photo textured architectural backdrop wall!
    add_textured_plane("StreetBackdropWall", (0, 6.0, 3.6), 20.0, 7.2, (math.radians(90), 0, 0), mat_street)
    add_textured_plane("LeftHeritageWall", (-10.0, 0.0, 3.6), 12.0, 7.2, (math.radians(90), 0, math.radians(-90)), mat_street)

    # Main stage + Emissive LED screen with Fengniao KV texture
    add_box("MainStage", (0, 3.8, 0.3), (9.6, 3.2, 0.6), mat_stage)
    add_box("StageTrim", (0, 2.2, 0.61), (9.6, 0.12, 0.06), mat_gold)
    add_box("LEDFrame", (0, 4.95, 2.7), (8.2, 0.25, 3.9), mat_stage)
    add_textured_plane("LEDScreen", (0, 4.80, 2.7), 7.8, 3.55, (math.radians(90), 0, 0), mat_led)

    # Seating rows or coffee market booths
    if not is_market:
        for side in (-1, 1):
            for row in range(4):
                for col in range(5):
                    x = side * (2.2 + col * 1.15)
                    y = 0.8 - row * 1.25
                    add_box(f"Chair_{side}_{row}_{col}", (x, y, 0.28), (0.52, 0.52, 0.56), mat_white)
                    add_box(f"Back_{side}_{row}_{col}", (x, y - 0.22, 0.62), (0.52, 0.08, 0.42), mat_wood)
    else:
        for bx in (-6.2, -3.2, 3.2, 6.2):
            for by in (-0.8, -3.6):
                add_box(f"Booth_{bx}_{by}", (bx, by, 0.5), (2.2, 1.3, 1.0), mat_wood)
                add_box(f"Counter_{bx}_{by}", (bx, by, 1.04), (2.35, 1.4, 0.08), mat_white)
                add_box(f"Canopy_{bx}_{by}", (bx, by, 2.45), (2.5, 1.6, 0.12), mat_awning, rot=(math.radians(10), 0, 0))
                for px in (-1.05, 1.05):
                    add_box(f"Post_{bx}_{by}_{px}", (bx + px, by - 0.55, 1.25), (0.08, 0.08, 2.5), mat_gold)

    # Side exhibition booths & check-in arch
    for bx in (-7.8, 7.8):
        add_box(f"SideBooth_{bx}", (bx, 2.2, 1.3), (1.4, 3.0, 2.6), mat_teal)
        add_box(f"SideDesk_{bx}", (bx - (0.9 if bx > 0 else -0.9), 2.2, 0.5), (0.7, 2.2, 1.0), mat_white)

    # Entrance check-in arch
    add_box("ArchL", (-2.2, -5.0, 1.6), (0.35, 0.35, 3.2), mat_gold)
    add_box("ArchR", (2.2, -5.0, 1.6), (0.35, 0.35, 3.2), mat_gold)
    add_box("ArchTop", (0, -5.0, 3.2), (4.9, 0.45, 0.55), mat_teal)

    setup_camera_and_lights((11.5, -11.5, 7.2), (0.0, 1.5, 1.8), lens=30.0)
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)


def render_merch_22(art_photo, out_png):
    clear_scene()
    scene = bpy.context.scene
    setup_render(scene, 1440, 900)

    mat_table = make_solid_mat("Table", (0.90, 0.86, 0.79, 1.0), roughness=0.6)
    mat_wall = make_solid_mat("BgWall", (0.14, 0.22, 0.21, 1.0), roughness=0.7)
    mat_canvas = make_solid_mat("Canvas", (0.95, 0.92, 0.86, 1.0), roughness=0.85)
    mat_gold = make_solid_mat("Brass", (0.82, 0.62, 0.24, 1.0), roughness=0.25, metallic=0.88)
    mat_art = make_textured_mat("HankouArt", art_photo, emission_strength=0.08, roughness=0.4)

    # Studio table & backdrop
    add_box("Table", (0, 0, -0.1), (12, 8, 0.2), mat_table)
    add_box("Wall", (0, 3.2, 3.0), (12, 0.2, 6.5), mat_wall)

    # 1. Tote bag standing on left
    add_box("ToteBody", (-1.8, 0.6, 1.45), (2.1, 0.45, 2.6), mat_canvas, rot=(0, 0, math.radians(14)))
    add_textured_plane("TotePrint", (-1.73, 0.36, 1.48), 1.55, 1.95, (math.radians(90), 0, math.radians(14)), mat_art)

    # 2. Framed Postcard resting in center
    add_box("PostcardBase", (0.9, 0.1, 0.72), (1.7, 0.08, 1.25), mat_gold, rot=(math.radians(-16), 0, math.radians(-8)))
    add_textured_plane("PostcardArt", (0.89, 0.04, 0.73), 1.52, 1.10, (math.radians(74), 0, math.radians(-8)), mat_art)

    # 3. Ceramic Fridge Magnet lying in front-right
    add_box("MagnetBase", (2.5, -0.7, 0.09), (0.95, 0.72, 0.14), mat_gold, rot=(0, 0, math.radians(-18)))
    add_textured_plane("MagnetArt", (2.5, -0.7, 0.17), 0.84, 0.62, (0, 0, math.radians(-18)), mat_art)

    setup_camera_and_lights((0.6, -5.8, 3.4), (0.4, 0.2, 0.9), lens=42.0)
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    raise SystemExit("请用当前方案的 blender_scene.py 渲染，避免覆盖其他项目。")
