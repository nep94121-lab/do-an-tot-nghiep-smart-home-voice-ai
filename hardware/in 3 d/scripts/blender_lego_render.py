"""Headless Blender 5.2 3D Renderer for LEGO19 Assembly Manual.

Loads real 3D-printed part STLs (`hardware/in 3 d/parts/*.stl`), places all 83 physical
instances using the exact rigid transforms from `world_assembly_v2.py` + `build_meta/*.json`,
loads real KiCad Hub PCB `.glb` and electronic modules, renders clean LEGO-style isometric
step views, part thumbnails, and 3D cable routes, and exports 2D camera projections for arrows.

Run via Blender 5.2 headless:
    "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup ^
        --python "hardware/in 3 d/scripts/blender_lego_render.py" -- --spec-json <path> --mode smoke
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
import time
from typing import Any

import bpy
import bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PRINT3D_ROOT = SCRIPT_DIR.parent
REPO_ROOT = PRINT3D_ROOT.parent.parent
PARTS_DIR = PRINT3D_ROOT / "parts"
META_DIR = PRINT3D_ROOT / "build_meta"
KICAD_HUB_GLB = REPO_ROOT / "hardware" / "kicad" / "smarthome_hub" / "3d" / "smarthome_hub.glb"
KICAD_MODULES_DIR = REPO_ROOT / "hardware" / "kicad" / "smarthome_assembly" / "3dmodels"
WIRE_LENGTHS_JSON = REPO_ROOT / "hardware" / "wire_lengths.json"

MM_TO_M = 0.001

# 3 extra perimeter base seam clips for SUP03 (slots open horizontally onto 3.0 mm base Z=[-3..0])
# Verified clear of SUP04 feet ([0..30],[376..406]), P15 (Y=10..13), and P03 (X=10..13)
EXTRA_SUP03_BASE_PLACEMENTS: list[dict[str, Any]] = [
    {"edge": "front_y0", "x": 147.0, "y": 0.0, "z": -1.5},
    {"edge": "front_y0", "x": 252.5, "y": 0.0, "z": -1.5},
    {"edge": "left_x0", "x": 0.0, "y": 261.625, "z": -1.5},
]

# Electronic module definitions (exact house mm from mica_design.py & world_assembly_v2.py)
# Distinctly colored and NEVER counted in the 83 3D-printed parts.
MODULE_COLORS: dict[str, tuple[float, float, float]] = {
    "HW_PCB": (0.07, 0.42, 0.16),
    "HW_NODEMCU": (0.10, 0.13, 0.19),
    "HW_RELAY1": (0.08, 0.34, 0.80),
    "HW_RELAY2": (0.76, 0.13, 0.15),
    "HW_PAM8403": (0.10, 0.56, 0.24),
    "HW_SPEAKER": (0.28, 0.30, 0.34),
    "HW_DC_JACK": (0.12, 0.12, 0.14),
    "HW_SG90": (0.09, 0.44, 0.88),
    "HW_SG90_HORN": (0.95, 0.95, 0.97),
    "HW_BUZZER": (0.11, 0.11, 0.13),
    "HW_LED_LR": (0.98, 0.78, 0.14),
    "HW_LED_BR": (0.96, 0.58, 0.12),
    "HW_DHT11": (0.12, 0.60, 0.90),
    "HW_KY037": (0.78, 0.16, 0.18),
    "HW_LM393": (0.12, 0.36, 0.76),
    "HW_SOIL_PROBE": (0.18, 0.20, 0.24),
    "HW_PUMP": (0.90, 0.93, 0.96),
}

WIRE_GROUP_COLORS: dict[str, tuple[float, float, float]] = {
    "power": (0.86, 0.14, 0.14),    # Red: PSU DC-022 -> J1
    "servo": (0.15, 0.42, 0.90),    # Royal Blue: SG90 -> J3
    "lights": (0.94, 0.68, 0.08),   # Gold: LEDs + Buzzer -> J4, J5, J6
    "pump": (0.05, 0.65, 0.55),     # Teal: Relay 1 + Pump -> J2, J7, J8
    "audio": (0.58, 0.22, 0.85),    # Purple: Relay 2 + PAM8403 + Speaker -> J9..J12
    "sensors": (0.90, 0.26, 0.56),  # Magenta: DHT11 + LM393/YL69 + KY037 -> J13..J15
}

WIRE_GROUP_MAP: dict[str, str] = {
    "Power Supply": "power",
    "Main Door (SG90)": "servo",
    "Living Room LED": "lights",
    "Bedroom LED": "lights",
    "Alarm Siren (Buzzer)": "lights",
    "Garden Pump (Relay 1)": "pump",
    "Garden Pump (Motor)": "pump",
    "Speaker Amp (Relay 2)": "audio",
    "Speaker Amp (PAM8403)": "audio",
    "Speaker Amp (Audio PWM)": "audio",
    "Speaker Output (BTL)": "audio",
    "DHT11 Sensor": "sensors",
    "Soil Sensor (LM393)": "sensors",
    "Soil Sensor (Probe)": "sensors",
    "Sound Sensor (KY-037)": "sensors",
}


def mat_translate(x: float, y: float, z: float) -> Matrix:
    return Matrix.Translation((x, y, z))


def mat_rot_axis(axis: tuple[float, float, float], deg: float, pivot: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> Matrix:
    ax = Vector(axis).normalized()
    r = Matrix.Rotation(math.radians(deg), 4, ax)
    if pivot == (0.0, 0.0, 0.0):
        return r
    px, py, pz = pivot
    return mat_translate(px, py, pz) @ r @ mat_translate(-px, -py, -pz)


def compose_panel_matrix_mm(meta: dict[str, Any], origin_override: list[float] | None = None) -> Matrix:
    """Exact 1:1 port of world_assembly_v2.place_panel_in_world in millimeters."""
    lmin = meta["local_bbox_min"]
    lmax = meta["local_bbox_max"]
    su = float(meta["shift_u"])
    sv = float(meta["shift_v"])

    m = Matrix.Identity(4)
    if meta.get("print_flipped_x180", False):
        m = mat_translate(float(lmin[0]), -float(lmax[1]), -float(lmax[2])) @ m
        m = mat_rot_axis((1.0, 0.0, 0.0), 180.0) @ m
        m = mat_translate(-su, -sv, 0.0) @ m
    else:
        m = mat_translate(float(lmin[0]) - su, float(lmin[1]) - sv, float(lmin[2])) @ m

    plane = meta["plane"]
    ox, oy, oz = origin_override if origin_override is not None else meta["origin_xyz"]
    ox, oy, oz = float(ox), float(oy), float(oz)

    if plane == "XY":
        m = mat_translate(ox, oy, oz) @ m
    elif plane == "XZ":
        t = float(meta["print_bbox_mm"][2])
        m = mat_rot_axis((1.0, 0.0, 0.0), 90.0) @ m
        m = mat_translate(ox, oy + t, oz) @ m
    elif plane == "YZ":
        m = mat_rot_axis((1.0, 0.0, 0.0), 90.0) @ m
        m = mat_rot_axis((0.0, 0.0, 1.0), 90.0) @ m
        m = mat_translate(ox, oy, oz) @ m
    else:
        raise ValueError(f"Unknown plane {plane}")
    return m


def compose_support_matrix_mm(meta: dict[str, Any], pl: dict[str, Any]) -> Matrix:
    """Exact 1:1 port of world_assembly_v2.place_support_in_world (single-solid supports) in mm."""
    cat = meta["category"]
    bx, by, bz = [float(v) for v in meta["print_bbox_mm"]]
    pr = meta.get("params", {})
    x, y, z = float(pl["x"]), float(pl["y"]), float(pl["z"])
    rot_z = float(pl.get("rot_z", 0.0))

    m = Matrix.Identity(4)
    if cat == "corner_clip":
        m = mat_rot_axis((1.0, 1.0, 0.0), 180.0) @ m
        m = mat_translate(0.0, 0.0, bz) @ m
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "t_clip":
        wt = float(pr["wall_t"])
        sw = float(pr["slot_w"])
        m = mat_translate(-bx / 2.0, -(wt + sw / 2.0), 0.0) @ m
        m = mat_rot_axis((1.0, 0.0, 0.0), 180.0) @ m
        m = mat_translate(0.0, 0.0, bz) @ m
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "seam_clip":
        m = mat_rot_axis((1.0, 0.0, 0.0), 180.0, pivot=(0.0, by / 2.0, bz / 2.0)) @ m
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "foot_clip":
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "tenon_riser":
        tc = meta.get("tenon_center_print", [bx / 2.0, by / 2.0, 1.5])
        m = mat_translate(-float(tc[0]), -float(tc[1]), -float(tc[2])) @ m
        m = mat_rot_axis((1.0, 0.0, 0.0), 90.0) @ m
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z + 3.0) @ m
        return m

    if cat == "tenon_peg":
        m = mat_translate(-bx / 2.0, 0.0, -bz / 2.0) @ m
        m = mat_rot_axis((1.0, 0.0, 0.0), 90.0) @ m
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat in ("pcb_carrier", "relay_caddy", "pam_tray", "water_liner"):
        m = mat_translate(-bx / 2.0, -by / 2.0, 0.0) @ m
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "speaker_retainer":
        bh = float(pr["bridge_h"])
        m = mat_translate(-bx / 2.0, -by / 2.0, -bh) @ m
        m = mat_rot_axis((1.0, 0.0, 0.0), 90.0) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "door_horn_coupler":
        off = meta.get("world_origin_offset", [82.5, 192.0, 94.0])
        return mat_translate(float(off[0]), float(off[1]), float(off[2]))

    if cat == "sg90_saddle":
        anc = meta.get("world_origin_anchor", [48.5, 211.8, 117.1])
        m = mat_rot_axis((1.0, 0.0, 0.0), 180.0) @ m
        m = mat_translate(float(anc[0]), float(anc[1]), float(anc[2])) @ m
        return m

    if cat == "wall_cradle":
        depth_h = float(pr["depth_h"])
        m = mat_translate(-bx / 2.0, -by / 2.0, -depth_h) @ m
        rot_hint = meta.get("print_rotation_for_world", "rot_x_90")
        angle = -90.0 if rot_hint == "rot_x_-90" else 90.0
        m = mat_rot_axis((1.0, 0.0, 0.0), angle) @ m
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "dc022_strain_relief":
        depth_h = float(pr["depth_h"])
        m = mat_translate(-bx / 2.0, -by / 2.0, -depth_h) @ m
        m = mat_rot_axis((1.0, 0.0, 0.0), 90.0) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "led5mm_collar":
        collar_h = float(pr["collar_h"])
        m = mat_translate(-bx / 2.0, -by / 2.0, -collar_h) @ m
        m = mat_rot_axis((1.0, 0.0, 0.0), 90.0) @ m
        if abs(rot_z) > 1e-6:
            m = mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
        m = mat_translate(x, y, z) @ m
        return m

    if cat == "buzzer_collar":
        depth_h = float(pr["depth_h"])
        m = mat_translate(-bx / 2.0, -by / 2.0, -depth_h) @ m
        m = mat_rot_axis((1.0, 0.0, 0.0), 90.0) @ m
        m = mat_translate(x, y, z) @ m
        return m

    raise ValueError(f"Unhandled support category: {cat}")


def compose_extra_sup03_base_matrix_mm(meta: dict[str, Any], pl: dict[str, Any]) -> Matrix:
    """Place horizontal perimeter SUP03 U-clip straddling 3.0 mm base edge (Z=-3..0).

    Print-pose SUP03: X in [0..26], Y in [0..7.6] (slot centered at Y=3.8), Z in [0..8.2]
    with closed bridge at Z=[0..2.2] and slot opening toward +Z (Z=[2.2..8.2]).
    """
    bx, by, bz = [float(v) for v in meta["print_bbox_mm"]]
    # Center X, center slot Y=by/2, shift bridge inner face Z=2.2 to Z=0
    m = mat_translate(-bx / 2.0, -by / 2.0, -2.2)
    edge = pl["edge"]
    if edge == "front_y0":
        # Rotate so +Z (slot opening) points to +Y, Y (slot thickness) points to Z
        m = mat_rot_axis((1.0, 0.0, 0.0), -90.0) @ m
        m = mat_translate(float(pl["x"]), float(pl["y"]), float(pl["z"])) @ m
    elif edge == "left_x0":
        # Slot opening +Z -> +X, length X -> Y, slot thickness Y -> Z
        m = mat_rot_axis((1.0, 0.0, 0.0), -90.0) @ m
        m = mat_rot_axis((0.0, 0.0, 1.0), -90.0) @ m
        m = mat_translate(float(pl["x"]), float(pl["y"]), float(pl["z"])) @ m
    else:
        raise ValueError(f"Unknown edge {edge}")
    return m


def make_material(name: str, rgb: tuple[float, float, float], roughness: float = 0.48, metallic: float = 0.0, ao_strength: float = 0.45) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        # Multiply Ambient Occlusion into Base Color for crisp LEGO crevice & bevel definition
        ao = nt.nodes.get("LegoAO") or nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.name = "LegoAO"
        ao.samples = 8
        ao.inputs["Distance"].default_value = 0.018
        ao.inputs["Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)

        mix = nt.nodes.get("LegoAOMix") or nt.nodes.new("ShaderNodeMix")
        mix.name = "LegoAOMix"
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = ao_strength
        mix.inputs[6].default_value = (rgb[0], rgb[1], rgb[2], 1.0)

        nt.links.new(ao.outputs["AO"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render_engine(width: int, height: int, samples: int = 20, freestyle: bool = False, line_px: float = 1.0) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples
    if hasattr(scene.eevee, "use_shadows"):
        scene.eevee.use_shadows = True

    # Balanced Standard transform with controlled exposure so light PLA walls never blow out
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.35

    scene.render.use_freestyle = False
    scene.view_layers[0].use_freestyle = False


def setup_studio_lights() -> None:
    scene = bpy.context.scene
    world = bpy.data.worlds.new("LegoStudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.94, 0.96, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 0.34

    def add_sun(name: str, rot_deg: tuple[float, float, float], energy: float, color: tuple[float, float, float], angle_deg: float = 10.0) -> None:
        ldata = bpy.data.lights.new(name=name, type="SUN")
        ldata.energy = energy
        ldata.color = color
        ldata.angle = math.radians(angle_deg)
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        scene.collection.objects.link(lobj)

    # Balanced 3-point architectural lighting with crisp directional shading across X/Y/Z faces
    add_sun("KeySun", (44.0, 18.0, -32.0), 1.55, (1.0, 0.98, 0.95), angle_deg=8.0)
    add_sun("FillSun", (58.0, -18.0, 125.0), 0.52, (0.86, 0.93, 1.0), angle_deg=22.0)
    add_sun("RimSun", (65.0, 0.0, 210.0), 0.36, (0.95, 0.97, 1.0), angle_deg=18.0)


def create_camera(name: str = "ManualCam") -> bpy.types.Object:
    cdata = bpy.data.cameras.new(name=name)
    cobj = bpy.data.objects.new(name=name, object_data=cdata)
    bpy.context.scene.collection.objects.link(cobj)
    bpy.context.scene.camera = cobj
    return cobj


def aim_camera(
    cam: bpy.types.Object,
    eye_mm: tuple[float, float, float],
    target_mm: tuple[float, float, float],
    ortho: bool = True,
    ortho_scale_mm: float = 520.0,
    lens_mm: float = 85.0,
) -> None:
    eye = Vector(eye_mm) * MM_TO_M
    tgt = Vector(target_mm) * MM_TO_M
    cam.location = eye
    direction = tgt - eye
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start = 0.005
    cam.data.clip_end = 10.0
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho_scale_mm * MM_TO_M
    else:
        cam.data.type = "PERSP"
        cam.data.lens = lens_mm


def import_stl_mesh(stl_path: pathlib.Path, name: str) -> bpy.types.Mesh:
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=str(stl_path))
    created = [o for o in bpy.data.objects if o not in before]
    if not created:
        raise RuntimeError(f"STL import produced no objects: {stl_path}")
    obj = created[0]
    mesh = obj.data
    mesh.name = f"Mesh_{name}"
    mesh.use_fake_user = True
    bpy.data.objects.remove(obj, do_unlink=True)
    return mesh


def split_sup10_meshes(base_mesh: bpy.types.Mesh) -> tuple[bpy.types.Mesh, bpy.types.Mesh]:
    """Split SUP10_DOOR_MORTISE_HINGE STL into Leaf A (X < 12 mm) and Leaf B (X >= 12 mm)."""
    bm = bmesh.new()
    bm.from_mesh(base_mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    visited: set[int] = set()
    components: list[set[int]] = []
    for v in bm.verts:
        if v.index in visited:
            continue
        comp: set[int] = set()
        stack = [v]
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.add(cur.index)
            for e in cur.link_edges:
                other = e.other_vert(cur)
                if other.index not in visited:
                    visited.add(other.index)
                    stack.append(other)
        components.append(comp)

    if len(components) != 2:
        bm.free()
        raise RuntimeError(f"Expected 2 connected solids in SUP10 STL, found {len(components)}")

    comp_means = []
    for comp in components:
        xs = [bm.verts[idx].co.x for idx in comp]
        comp_means.append((sum(xs) / len(xs), comp))
    comp_means.sort(key=lambda t: t[0])
    leaf_a_verts, leaf_b_verts = comp_means[0][1], comp_means[1][1]

    def build_submesh(keep_verts: set[int], subname: str) -> bpy.types.Mesh:
        sub_bm = bmesh.new()
        sub_bm.from_mesh(base_mesh)
        sub_bm.verts.ensure_lookup_table()
        del_verts = [v for v in sub_bm.verts if v.index not in keep_verts]
        bmesh.ops.delete(sub_bm, geom=del_verts, context="VERTS")
        m = bpy.data.meshes.new(subname)
        sub_bm.to_mesh(m)
        sub_bm.free()
        return m

    mesh_a = build_submesh(leaf_a_verts, "Mesh_SUP10_LeafA")
    mesh_b = build_submesh(leaf_b_verts, "Mesh_SUP10_LeafB")
    bm.free()
    return mesh_a, mesh_b


def set_obj_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    if obj.type != "MESH":
        return
    obj.data = obj.data  # ensure valid
    if len(obj.material_slots) == 0:
        obj.data.materials.append(mat)
    else:
        for i in range(len(obj.material_slots)):
            obj.material_slots[i].material = mat
    # Also assign per-object override so linked mesh data can have different colors per instance!
    for slot in obj.material_slots:
        slot.link = "OBJECT"
        slot.material = mat


def make_box_obj(name: str, center_mm: tuple[float, float, float], size_mm: tuple[float, float, float], mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    mesh = bpy.data.meshes.new(f"Mesh_{name}")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    cx, cy, cz = center_mm
    sx, sy, sz = size_mm
    obj.matrix_world = (
        Matrix.Scale(MM_TO_M, 4)
        @ mat_translate(cx, cy, cz)
        @ Matrix.Diagonal((sx, sy, sz, 1.0))
    )
    set_obj_material(obj, mat)
    return obj


def make_cyl_obj(
    name: str,
    base_center_mm: tuple[float, float, float],
    radius_mm: float,
    length_mm: float,
    axis: str,
    mat: bpy.types.Material,
    segments: int = 32,
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius_mm, radius2=radius_mm, depth=length_mm)
    # Shift so base sits at Z=0, top at Z=length_mm
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, length_mm / 2.0))
    mesh = bpy.data.meshes.new(f"Mesh_{name}")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bx, by, bz = base_center_mm
    rot = Matrix.Identity(4)
    if axis == "X":
        rot = mat_rot_axis((0.0, 1.0, 0.0), 90.0)
    elif axis == "-X":
        rot = mat_rot_axis((0.0, 1.0, 0.0), -90.0)
    elif axis == "Y":
        rot = mat_rot_axis((1.0, 0.0, 0.0), -90.0)
    elif axis == "-Y":
        rot = mat_rot_axis((1.0, 0.0, 0.0), 90.0)
    obj.matrix_world = Matrix.Scale(MM_TO_M, 4) @ mat_translate(bx, by, bz) @ rot
    set_obj_material(obj, mat)
    return obj


def build_electronics_objects() -> dict[str, list[bpy.types.Object]]:
    """Load real KiCad Hub PCB GLB and accurate SSOT multi-tier electronic modules (not counted in 83)."""
    modules: dict[str, list[bpy.types.Object]] = {}

    def mat_for(mid: str, suffix: str = "", rgb: tuple[float, float, float] | None = None, rough: float = 0.42, met: float = 0.0) -> bpy.types.Material:
        c = rgb if rgb is not None else MODULE_COLORS.get(mid, (0.2, 0.5, 0.3))
        return make_material(f"Mat_{mid}{suffix}", c, roughness=rough, metallic=met)

    # 1. HW_PCB: Real KiCad 3D GLB model of Hub PCB DIY v3.1 (100x80 mm)
    pcb_objs: list[bpy.types.Object] = []
    if KICAD_HUB_GLB.exists():
        before = set(bpy.data.objects)
        try:
            bpy.ops.import_scene.gltf(filepath=str(KICAD_HUB_GLB))
            imported = [o for o in bpy.data.objects if o not in before]
            mesh_objs = [o for o in imported if o.type == "MESH"]
            if mesh_objs:
                bpy.context.view_layer.update()
                # Compute world bbox of imported glb
                xs, ys, zs = [], [], []
                for o in mesh_objs:
                    for corner in o.bound_box:
                        wc = o.matrix_world @ Vector(corner)
                        xs.append(wc.x)
                        ys.append(wc.y)
                        zs.append(wc.z)
                dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
                # KiCad GLB may be in meters (0.100 x 0.080) or mm (100 x 80)
                scale = 1.0
                max_xy = max(dx, dy)
                if max_xy > 10.0:
                    scale = 0.001
                elif max_xy < 0.02:
                    scale = 10.0
                # Check if 80x100 vs 100x80 -> rotate 90 around Z if dy > dx
                need_rot90 = dy > dx * 1.05
                parent = bpy.data.objects.new("HW_PCB_ROOT", None)
                bpy.context.scene.collection.objects.link(parent)
                cx = (min(xs) + max(xs)) / 2.0
                cy = (min(ys) + max(ys)) / 2.0
                zmin = min(zs)
                # Shift imported meshes cleanly under parent at target (122.0, 104.0, 19.0) mm
                m_center = mat_translate(-cx, -cy, -zmin)
                m_scale = Matrix.Scale(scale, 4)
                m_rot = mat_rot_axis((0.0, 0.0, 1.0), 90.0) if need_rot90 else Matrix.Identity(4)
                m_target = mat_translate(122.0 * MM_TO_M, 104.0 * MM_TO_M, 19.0 * MM_TO_M)
                m_fix = m_target @ m_rot @ m_scale @ m_center
                for o in imported:
                    if o.parent is None:
                        o.matrix_world = m_fix @ o.matrix_world
                pcb_objs = mesh_objs
                bpy.data.objects.remove(parent, do_unlink=True)
                print(f"[GLB] Loaded smarthome_hub.glb ({len(mesh_objs)} meshes, raw={dx:.4f}x{dy:.4f}x{dz:.4f}, scale={scale}, rot90={need_rot90})", flush=True)
        except Exception as exc:
            print(f"[WARN] Failed to load smarthome_hub.glb ({exc}); using SSOT PCB fallback", flush=True)
    if not pcb_objs:
        pcb_objs = [make_box_obj("HW_PCB_Board", (122.0, 104.0, 19.8), (100.0, 80.0, 1.6), mat_for("HW_PCB"))]
    modules["HW_PCB"] = pcb_objs

    # 2. HW_NODEMCU (NodeMCU ESP8266 v2 Amica, plugged into U1/U2, USB facing front -Y toward P15)
    m_mcu_pcb = mat_for("HW_NODEMCU", "_pcb", (0.09, 0.11, 0.16))
    m_metal = mat_for("HW_NODEMCU", "_shield", (0.76, 0.78, 0.82), rough=0.25, met=0.85)
    modules["HW_NODEMCU"] = [
        make_box_obj("HW_NODEMCU_PCB", (122.0, 104.0, 30.0), (25.4, 48.3, 2.0), m_mcu_pcb),
        make_box_obj("HW_NODEMCU_ESP12", (122.0, 111.0, 32.6), (16.0, 24.0, 3.2), m_metal),
        make_box_obj("HW_NODEMCU_USB", (122.0, 81.5, 32.0), (8.0, 6.0, 3.0), m_metal),
    ]

    # 3. HW_RELAY1 (Blue 5V Pump D6) & HW_RELAY2 (Red Opto 5V Speaker Amp D7) — exact 2-tier geometry from world_assembly_v2
    m_blue_cube = mat_for("HW_RELAY1", "_cube", (0.05, 0.36, 0.84))
    m_dark_pcb = mat_for("HW_RELAY1", "_pcb", (0.08, 0.22, 0.56))
    m_term = mat_for("HW_RELAY1", "_term", (0.12, 0.55, 0.22))
    modules["HW_RELAY1"] = [
        make_box_obj("HW_RELAY1_PCB", (226.0, 136.0, 8.8), (50.0, 26.0, 1.6), m_dark_pcb),
        make_box_obj("HW_RELAY1_Cube", (222.0, 136.0, 17.6), (19.0, 15.5, 16.0), m_blue_cube),
        make_box_obj("HW_RELAY1_Term", (241.0, 136.0, 14.6), (10.0, 16.0, 10.0), m_term),
    ]
    m_red_pcb = mat_for("HW_RELAY2", "_pcb", (0.72, 0.10, 0.14))
    modules["HW_RELAY2"] = [
        make_box_obj("HW_RELAY2_PCB", (226.0, 92.0, 8.8), (50.0, 26.0, 1.6), m_red_pcb),
        make_box_obj("HW_RELAY2_Cube", (222.0, 92.0, 17.6), (19.0, 15.5, 16.0), m_blue_cube),
        make_box_obj("HW_RELAY2_Term", (241.0, 92.0, 14.6), (10.0, 16.0, 10.0), m_term),
    ]

    # 4. HW_PAM8403 (21x18x3.4 mm green amp stamp)
    modules["HW_PAM8403"] = [
        make_box_obj("HW_PAM8403_PCB", (224.0, 52.0, 5.6), (21.0, 18.0, 1.6), mat_for("HW_PAM8403")),
        make_box_obj("HW_PAM8403_IC", (224.0, 52.0, 7.2), (10.0, 6.0, 1.8), mat_for("HW_PAM8403", "_ic", (0.12, 0.12, 0.14))),
    ]

    # 5. HW_SPEAKER (Dia 28 x 5.2 mm behind P15)
    modules["HW_SPEAKER"] = [
        make_cyl_obj("HW_SPEAKER_Body", (223.0, 13.0, 26.0), 14.0, 5.2, "Y", mat_for("HW_SPEAKER")),
        make_cyl_obj("HW_SPEAKER_Mag", (223.0, 18.2, 26.0), 8.0, 2.5, "Y", m_metal),
    ]

    # 6. HW_DC_JACK (DC-022 barrel jack at X=30, Y=9..30, Z=22)
    modules["HW_DC_JACK"] = [
        make_cyl_obj("HW_DC_Flange", (30.0, 9.0, 22.0), 7.0, 1.2, "Y", m_metal),
        make_cyl_obj("HW_DC_Barrel", (30.0, 10.2, 22.0), 6.0, 19.8, "Y", mat_for("HW_DC_JACK")),
    ]

    # 7. HW_SG90 (Inverted TowerPro SG90 seated on P07, coaxial shaft at X=77, Y=201.5)
    m_sg90 = mat_for("HW_SG90")
    modules["HW_SG90"] = [
        make_box_obj("HW_SG90_Body", (71.5, 201.5, 118.65), (22.8, 12.2, 22.5), m_sg90),
        make_box_obj("HW_SG90_Ears", (71.5, 201.5, 112.75), (32.2, 12.2, 2.5), m_sg90),
        make_cyl_obj("HW_SG90_Hub", (77.0, 201.5, 103.2), 5.9, 4.2, "Z", m_sg90),
        make_cyl_obj("HW_SG90_Spline", (77.0, 201.5, 100.9), 2.4, 2.3, "Z", mat_for("HW_SG90_HORN")),
    ]

    # 8. HW_SG90_HORN (White single-arm horn at Z=99.3..100.9 fitting SUP10B fork)
    m_horn = mat_for("HW_SG90_HORN")
    modules["HW_SG90_HORN"] = [
        make_cyl_obj("HW_SG90_HornHub", (77.0, 201.5, 99.3), 3.0, 1.6, "Z", m_horn),
        make_box_obj("HW_SG90_HornArm", (77.0 + 7.625, 201.5, 100.1), (15.25, 4.5, 1.6), m_horn),
        make_cyl_obj("HW_SG90_HornTip", (77.0 + 15.25, 201.5, 99.3), 2.25, 1.6, "Z", m_horn),
    ]

    # 9. HW_BUZZER (TMB12A05 Dia 12x9.5 mm behind P05 at X=200, Y=192..201.5, Z=126)
    modules["HW_BUZZER"] = [
        make_cyl_obj("HW_BUZZER_Body", (200.0, 192.05, 126.0), 6.0, 9.5, "Y", mat_for("HW_BUZZER")),
    ]

    # 10. HW_LED_LR (5mm LED on -X face of P06 @ Y=232, Z=126) & HW_LED_BR (+X face @ Y=258, Z=126)
    modules["HW_LED_LR"] = [
        make_cyl_obj("HW_LED_LR_Flange", (197.4, 232.0, 126.0), 2.9, 1.0, "X", mat_for("HW_LED_LR")),
        make_cyl_obj("HW_LED_LR_Dome", (189.8, 232.0, 126.0), 2.5, 7.6, "X", mat_for("HW_LED_LR")),
    ]
    modules["HW_LED_BR"] = [
        make_cyl_obj("HW_LED_BR_Flange", (201.6, 258.0, 126.0), 2.9, 1.0, "X", mat_for("HW_LED_BR")),
        make_cyl_obj("HW_LED_BR_Dome", (202.6, 258.0, 126.0), 2.5, 7.6, "X", mat_for("HW_LED_BR")),
    ]

    # 11. HW_DHT11 (on P06 @ X=195, Y=286, Z=92)
    modules["HW_DHT11"] = [
        make_box_obj("HW_DHT11_PCB", (196.5, 286.0, 92.0), (2.0, 14.0, 28.0), mat_for("HW_DHT11", "_pcb", (0.12, 0.34, 0.72))),
        make_box_obj("HW_DHT11_Grid", (193.2, 286.0, 96.0), (5.5, 12.0, 15.5), mat_for("HW_DHT11")),
    ]

    # 12. HW_KY037 (on P05 @ X=168, Y=201.6, Z=26)
    modules["HW_KY037"] = [
        make_box_obj("HW_KY037_PCB", (168.0, 200.5, 26.0), (35.0, 2.0, 15.0), mat_for("HW_KY037")),
        make_cyl_obj("HW_KY037_Mic", (156.0, 194.5, 26.0), 4.85, 6.5, "Y", m_metal),
        make_box_obj("HW_KY037_Pot", (173.0, 204.5, 26.0), (9.5, 8.0, 9.5), m_blue_cube),
    ]

    # 13. HW_LM393 (dry back of P13 @ X=292, Y=158, Z=24)
    modules["HW_LM393"] = [
        make_box_obj("HW_LM393_PCB", (292.0, 156.0, 24.0), (32.0, 2.0, 14.0), mat_for("HW_LM393")),
        make_box_obj("HW_LM393_Pot", (294.0, 160.5, 24.0), (9.5, 8.0, 9.5), m_blue_cube),
    ]

    # 14. HW_SOIL_PROBE (YL-69 dropped through P14 @ X=358, Y=89, Z=32)
    m_prong = mat_for("HW_SOIL_PROBE", "_prong", (0.78, 0.72, 0.56), rough=0.3, met=0.7)
    modules["HW_SOIL_PROBE"] = [
        make_box_obj("HW_SOIL_Head", (358.0, 89.0, 56.0), (2.2, 20.0, 12.0), mat_for("HW_SOIL_PROBE")),
        make_box_obj("HW_SOIL_Prong1", (358.0, 83.5, 26.0), (1.6, 5.5, 48.0), m_prong),
        make_box_obj("HW_SOIL_Prong2", (358.0, 94.5, 26.0), (1.6, 5.5, 48.0), m_prong),
    ]

    # 15. HW_PUMP (Submersible 5V pump inside SUP15 liner floor Z=2.4..35.4)
    m_pump = mat_for("HW_PUMP")
    modules["HW_PUMP"] = [
        make_cyl_obj("HW_PUMP_Cyl", (292.0, 68.0, 16.5), 12.0, 42.0, "Y", m_pump),
        make_cyl_obj("HW_PUMP_Nozzle", (292.0, 89.0, 28.5), 4.0, 12.0, "Z", m_pump),
    ]

    return modules


def build_wire_route_objects() -> list[bpy.types.Object]:
    """Build 3D curved wire bundles directly from hardware/wire_lengths.json smooth_waypoints_house_mm."""
    if not WIRE_LENGTHS_JSON.exists():
        return []
    data = json.loads(WIRE_LENGTHS_JSON.read_text(encoding="utf-8"))
    wires = data.get("wires", [])
    mats = {k: make_material(f"Mat_Wire_{k}", rgb, roughness=0.35) for k, rgb in WIRE_GROUP_COLORS.items()}
    created: list[bpy.types.Object] = []
    for idx, w in enumerate(wires):
        pts = w.get("smooth_waypoints_house_mm") or w.get("waypoints_house_mm") or []
        if len(pts) < 2:
            continue
        grp_key = WIRE_GROUP_MAP.get(w.get("group", ""), "sensors")
        cdata = bpy.data.curves.new(name=f"Wire_{w.get('wire_id', idx)}", type="CURVE")
        cdata.dimensions = "3D"
        cdata.bevel_depth = 0.00095  # ~1.9 mm visual bundle thickness
        cdata.bevel_resolution = 2
        spline = cdata.splines.new("POLY")
        spline.points.add(len(pts) - 1)
        for pi, pt in enumerate(pts):
            spline.points[pi].co = (float(pt[0]) * MM_TO_M, float(pt[1]) * MM_TO_M, float(pt[2]) * MM_TO_M, 1.0)
        obj = bpy.data.objects.new(f"Wire_{w.get('wire_id', idx)}", cdata)
        bpy.context.scene.collection.objects.link(obj)
        cdata.materials.append(mats[grp_key])
        created.append(obj)
    return created


def load_all_part_metas() -> dict[str, dict[str, Any]]:
    skip = {"fit_table", "assembly_report", "plates_manifest", "slice_report", "user_like_test_report", "strength_report"}
    metas: dict[str, dict[str, Any]] = {}
    for p in sorted(META_DIR.glob("*.json")):
        if p.stem in skip:
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if "part_id" in d and "kind" in d:
            metas[d["part_id"]] = d
    return metas


def build_all_83_instances(metas: dict[str, dict[str, Any]]) -> tuple[dict[str, bpy.types.Mesh], dict[str, list[bpy.types.Object]]]:
    """Import all 51 real STLs and instantiate all 83 physical world-space objects."""
    raw_meshes: dict[str, bpy.types.Mesh] = {}
    instances_by_key: dict[str, list[bpy.types.Object]] = {}

    scale_m = Matrix.Scale(MM_TO_M, 4)

    for pid, meta in sorted(metas.items()):
        stl_path = PARTS_DIR / f"{pid}.stl"
        if not stl_path.exists():
            raise FileNotFoundError(f"Missing STL: {stl_path}")
        mesh = import_stl_mesh(stl_path, pid)
        raw_meshes[pid] = mesh

        kind = meta["kind"]
        if kind == "panel":
            origins: list[list[float]] = [meta["origin_xyz"]] + list(meta.get("extra_origins_xyz", []))
            for idx, orig in enumerate(origins):
                key = f"{pid}#{idx}"
                m_mm = compose_panel_matrix_mm(meta, origin_override=orig)
                obj = bpy.data.objects.new(key, mesh)
                bpy.context.scene.collection.objects.link(obj)
                obj.matrix_world = scale_m @ m_mm
                instances_by_key[key] = [obj]
        else:
            cat = meta["category"]
            pls = list(meta.get("assembly_placements", []))
            if cat == "door_hinge":
                mesh_a, mesh_b = split_sup10_meshes(mesh)
                for idx, pl in enumerate(pls):
                    key = f"{pid}#{idx}"
                    y, z = float(pl["y"]), float(pl["z"])
                    ma = mat_translate(77.0, y, z) @ mat_translate(-7.5, -3.0, -3.0)
                    mb = mat_translate(77.0, y, z) @ mat_rot_axis((0.0, 1.0, 0.0), 180.0) @ mat_translate(-24.0, -3.0, -3.0)
                    oa = bpy.data.objects.new(f"{key}_LeafA", mesh_a)
                    ob = bpy.data.objects.new(f"{key}_LeafB", mesh_b)
                    bpy.context.scene.collection.objects.link(oa)
                    bpy.context.scene.collection.objects.link(ob)
                    oa.matrix_world = scale_m @ ma
                    ob.matrix_world = scale_m @ mb
                    instances_by_key[key] = [oa, ob]
            else:
                for idx, pl in enumerate(pls):
                    key = f"{pid}#{idx}"
                    m_mm = compose_support_matrix_mm(meta, pl)
                    obj = bpy.data.objects.new(key, mesh)
                    bpy.context.scene.collection.objects.link(obj)
                    obj.matrix_world = scale_m @ m_mm
                    instances_by_key[key] = [obj]
                # Add the 3 verified perimeter base clips for SUP03 (indices 5, 6, 7)
                if pid == "SUP03_SEAM_U_CLIP":
                    base_idx = len(pls)
                    for e_i, epl in enumerate(EXTRA_SUP03_BASE_PLACEMENTS):
                        key = f"{pid}#{base_idx + e_i}"
                        m_mm = compose_extra_sup03_base_matrix_mm(meta, epl)
                        obj = bpy.data.objects.new(key, mesh)
                        bpy.context.scene.collection.objects.link(obj)
                        obj.matrix_world = scale_m @ m_mm
                        instances_by_key[key] = [obj]

    if len(instances_by_key) != 83:
        raise RuntimeError(f"Expected exactly 83 printed part instances, built {len(instances_by_key)}")
    return raw_meshes, instances_by_key


def set_visibility(objs: list[bpy.types.Object], visible: bool) -> None:
    for o in objs:
        o.hide_viewport = not visible
        o.hide_render = not visible


def world_bbox_of_objects_mm(objs: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    for o in objs:
        if o.type == "MESH":
            for c in o.bound_box:
                w = (o.matrix_world @ Vector(c)) / MM_TO_M
                xs.append(w.x)
                ys.append(w.y)
                zs.append(w.z)
    if not xs:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def render_thumbnails(
    raw_meshes: dict[str, bpy.types.Mesh],
    metas: dict[str, dict[str, Any]],
    all_scene_objs: list[bpy.types.Object],
    cam: bpy.types.Object,
    thumb_dir: pathlib.Path,
    only_ids: list[str] | None = None,
) -> None:
    """Render crisp isolated isometric thumbnails for each of the 51 real STL parts."""
    thumb_dir.mkdir(parents=True, exist_ok=True)
    set_visibility(all_scene_objs, False)
    setup_render_engine(420, 320, samples=16, freestyle=True, line_px=1.15)

    mat_panel = make_material("Mat_Thumb_Panel", (0.10, 0.32, 0.82), roughness=0.40)
    mat_sup = make_material("Mat_Thumb_Support", (0.88, 0.34, 0.04), roughness=0.40)

    pids = only_ids if only_ids else sorted(raw_meshes.keys())
    for idx, pid in enumerate(pids, 1):
        out_png = thumb_dir / f"{pid}.png"
        mesh = raw_meshes[pid]
        meta = metas[pid]
        tmp = bpy.data.objects.new(f"Thumb_{pid}", mesh)
        bpy.context.scene.collection.objects.link(tmp)

        # Put part in clean upright/readable pose centered at origin
        bx, by, bz = [float(v) for v in meta["print_bbox_mm"]]
        m = mat_translate(-bx / 2.0, -by / 2.0, -bz / 2.0)
        # Stand up flat walls slightly tilted or keep flat panels readable in iso
        if meta["kind"] == "panel" and meta["plane"] in ("XZ", "YZ"):
            m = mat_rot_axis((1.0, 0.0, 0.0), 65.0) @ m
        tmp.matrix_world = Matrix.Scale(MM_TO_M, 4) @ m
        set_obj_material(tmp, mat_panel if meta["kind"] == "panel" else mat_sup)

        bmin, bmax = world_bbox_of_objects_mm([tmp])
        center = (bmin + bmax) * 0.5
        ext = bmax - bmin
        diag = max(ext.length, 12.0)

        # Crisp front-right-top isometric angle tailored to bbox aspect
        eye = center + Vector((0.75, -0.92, 0.72)).normalized() * (diag * 2.4)
        # Compute projected ortho scale that fits tightly with 14% padding
        aim_camera(cam, tuple(eye), tuple(center), ortho=True, ortho_scale_mm=diag * 1.15)
        bpy.context.view_layer.update()

        # Tighten ortho_scale using exact camera-space projection of bbox corners
        corners = [
            Vector((x, y, z)) * MM_TO_M
            for x in (bmin.x, bmax.x)
            for y in (bmin.y, bmax.y)
            for z in (bmin.z, bmax.z)
        ]
        cam_inv = cam.matrix_world.inverted()
        c_pts = [cam_inv @ c for c in corners]
        span_x = max(p.x for p in c_pts) - min(p.x for p in c_pts)
        span_y = max(p.y for p in c_pts) - min(p.y for p in c_pts)
        aspect = 420.0 / 320.0
        cam.data.ortho_scale = max(span_x, span_y * aspect) * 1.18

        bpy.context.scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)

        bpy.data.objects.remove(tmp, do_unlink=True)
        if idx % 10 == 0 or idx == len(pids):
            print(f"[THUMB] {idx}/{len(pids)} rendered ({pid})", flush=True)


def render_step_views(
    spec: dict[str, Any],
    metas: dict[str, dict[str, Any]],
    instances_by_key: dict[str, list[bpy.types.Object]],
    modules_by_id: dict[str, list[bpy.types.Object]],
    wire_objs: list[bpy.types.Object],
    cam: bpy.types.Object,
    renders_dir: pathlib.Path,
    only_jobs: list[str] | None = None,
) -> dict[str, Any]:
    """Render cover, all assembly step views, insets, and final views + export 2D arrow projections."""
    renders_dir.mkdir(parents=True, exist_ok=True)

    mat_prev = make_material("Mat_Lego_PrevGrey", (0.50, 0.54, 0.60), roughness=0.52, ao_strength=0.55)
    mat_new_panel = make_material("Mat_Lego_NewPanel", (0.08, 0.28, 0.80), roughness=0.36, ao_strength=0.42)
    mat_new_sup = make_material("Mat_Lego_NewSupport", (0.90, 0.32, 0.04), roughness=0.35, ao_strength=0.42)
    mat_hero_panel = make_material("Mat_Lego_HeroPanel", (0.64, 0.69, 0.76), roughness=0.46, ao_strength=0.55)
    mat_hero_sup = make_material("Mat_Lego_HeroSupport", (0.14, 0.38, 0.78), roughness=0.40, ao_strength=0.42)
    mat_hero_accent = make_material("Mat_Lego_HeroAccent", (0.88, 0.36, 0.06), roughness=0.40, ao_strength=0.42)

    all_printed_objs = [o for lst in instances_by_key.values() for o in lst]
    all_module_objs = [o for lst in modules_by_id.values() for o in lst]
    all_objs = all_printed_objs + all_module_objs + wire_objs

    projections_out: dict[str, Any] = {}

    jobs = spec["render_jobs"]
    if only_jobs is not None:
        jobs = [j for j in jobs if j["job_id"] in only_jobs]

    for idx, job in enumerate(jobs, 1):
        jid = job["job_id"]
        w, h = int(job["width"]), int(job["height"])
        line_px = float(job.get("line_px", 1.05))
        setup_render_engine(w, h, samples=int(job.get("samples", 20)), freestyle=True, line_px=line_px)

        # Hide everything first
        set_visibility(all_objs, False)

        style = job.get("style", "step")  # "hero" | "step" | "inset"
        prev_keys: list[str] = job.get("prev_keys", [])
        new_keys: list[str] = job.get("new_keys", [])
        prev_mods: list[str] = job.get("prev_modules", [])
        new_mods: list[str] = job.get("new_modules", [])
        show_wires: bool = bool(job.get("show_wires", False))

        # Show previous printed parts
        for k in prev_keys:
            objs = instances_by_key[k]
            pid = k.split("#")[0]
            set_visibility(objs, True)
            for o in objs:
                if style == "hero":
                    if metas[pid]["kind"] == "panel":
                        set_obj_material(o, mat_hero_panel)
                    elif pid.startswith(("SUP01", "SUP02", "SUP10", "SUP11")):
                        set_obj_material(o, mat_hero_accent)
                    else:
                        set_obj_material(o, mat_hero_sup)
                else:
                    set_obj_material(o, mat_prev)

        # Show newly added printed parts in high-contrast LEGO accent colors
        for k in new_keys:
            objs = instances_by_key[k]
            pid = k.split("#")[0]
            set_visibility(objs, True)
            m_use = mat_new_panel if metas[pid]["kind"] == "panel" else mat_new_sup
            if style == "hero":
                m_use = mat_hero_panel if metas[pid]["kind"] == "panel" else mat_hero_sup
            for o in objs:
                set_obj_material(o, m_use)

        # Show electronic modules (keep real distinct module materials)
        for mid in prev_mods + new_mods:
            if mid in modules_by_id:
                set_visibility(modules_by_id[mid], True)

        if show_wires:
            set_visibility(wire_objs, True)

        # Aim camera
        c = job["camera"]
        aim_camera(
            cam,
            eye_mm=tuple(c["eye_mm"]),
            target_mm=tuple(c["target_mm"]),
            ortho=bool(c.get("ortho", True)),
            ortho_scale_mm=float(c.get("ortho_scale_mm", 540.0)),
            lens_mm=float(c.get("lens_mm", 85.0)),
        )
        bpy.context.view_layer.update()

        # Project requested arrows & callout anchors into exact 2D pixel space
        scene = bpy.context.scene
        arrows_2d = []
        for arr in job.get("arrows_3d", []):
            p_start = Vector(arr["start_mm"]) * MM_TO_M
            p_end = Vector(arr["end_mm"]) * MM_TO_M
            uv0 = world_to_camera_view(scene, cam, p_start)
            uv1 = world_to_camera_view(scene, cam, p_end)
            arrows_2d.append({
                "label": arr.get("label", ""),
                "x0": round(float(uv0.x) * w, 1),
                "y0": round((1.0 - float(uv0.y)) * h, 1),
                "x1": round(float(uv1.x) * w, 1),
                "y1": round((1.0 - float(uv1.y)) * h, 1),
            })

        # Also project locator box for inset overviews if requested
        locator_2d = None
        if "locator_box_mm" in job:
            lb = job["locator_box_mm"]
            bmin, bmax = Vector(lb["min"]), Vector(lb["max"])
            pts_u, pts_v = [], []
            for x in (bmin.x, bmax.x):
                for y in (bmin.y, bmax.y):
                    for z in (bmin.z, bmax.z):
                        uv = world_to_camera_view(scene, cam, Vector((x, y, z)) * MM_TO_M)
                        pts_u.append(float(uv.x) * w)
                        pts_v.append((1.0 - float(uv.y)) * h)
            locator_2d = [round(min(pts_u), 1), round(min(pts_v), 1), round(max(pts_u), 1), round(max(pts_v), 1)]

        # Project wire callout pins if requested
        pins_2d = []
        for pin in job.get("pins_3d", []):
            uv = world_to_camera_view(scene, cam, Vector(pin["xyz_mm"]) * MM_TO_M)
            pins_2d.append({
                "text": pin["text"],
                "color": pin.get("color", "power"),
                "x": round(float(uv.x) * w, 1),
                "y": round((1.0 - float(uv.y)) * h, 1),
            })

        projections_out[jid] = {
            "width": w,
            "height": h,
            "arrows": arrows_2d,
            "locator": locator_2d,
            "pins": pins_2d,
        }

        out_png = renders_dir / f"{jid}.png"
        scene.render.filepath = str(out_png)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[RENDER] {idx}/{len(jobs)} {jid}.png ({w}x{h}) in {time.time() - t0:.2f}s", flush=True)

    return projections_out


def main() -> int:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    ap = argparse.ArgumentParser()
    ap.add_argument("--spec-json", required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--mode", choices=["smoke", "thumbnails", "steps", "all"], required=True)
    args = ap.parse_args(argv)

    t_start = time.time()
    spec = json.loads(pathlib.Path(args.spec_json).read_text(encoding="utf-8"))
    cache_dir = pathlib.Path(args.cache_dir)
    thumb_dir = cache_dir / "thumbs"
    renders_dir = cache_dir / "renders"
    proj_path = cache_dir / "step_projections.json"

    clear_scene()
    setup_studio_lights()
    cam = create_camera("ManualCam")

    metas = load_all_part_metas()
    raw_meshes, instances_by_key = build_all_83_instances(metas)
    modules_by_id = build_electronics_objects()
    wire_objs = build_wire_route_objects()

    all_scene_objs = (
        [o for lst in instances_by_key.values() for o in lst]
        + [o for lst in modules_by_id.values() for o in lst]
        + wire_objs
    )
    print(
        f"[SCENE] Loaded {len(raw_meshes)} STLs, {len(instances_by_key)} printed instances, "
        f"{len(modules_by_id)} module groups, {len(wire_objs)} 3D wires in {time.time() - t_start:.2f}s",
        flush=True,
    )

    # Verify SUP10 hinge coaxial pivot accuracy
    for hi in (0, 1):
        objs = instances_by_key[f"SUP10_DOOR_MORTISE_HINGE#{hi}"]
        bmin, bmax = world_bbox_of_objects_mm(objs)
        print(f"[CHECK] SUP10#{hi} bbox_mm min={[round(v,2) for v in bmin]} max={[round(v,2) for v in bmax]}", flush=True)

    existing_proj: dict[str, Any] = {}
    if proj_path.exists():
        try:
            existing_proj = json.loads(proj_path.read_text(encoding="utf-8"))
        except Exception:
            existing_proj = {}

    if args.mode == "smoke":
        render_thumbnails(
            raw_meshes, metas, all_scene_objs, cam, thumb_dir,
            only_ids=["P01A_BASE_TECH_piece1of3", "P07_SERVO_SHELF", "SUP06_HUB_PCB_SNAP_CARRIER"],
        )
        proj = render_step_views(
            spec, metas, instances_by_key, modules_by_id, wire_objs, cam, renders_dir,
            only_jobs=["cover_hero", "step_01", "step_17"],
        )
        existing_proj.update(proj)
    elif args.mode == "thumbnails":
        render_thumbnails(raw_meshes, metas, all_scene_objs, cam, thumb_dir)
    elif args.mode == "steps":
        proj = render_step_views(spec, metas, instances_by_key, modules_by_id, wire_objs, cam, renders_dir)
        existing_proj.update(proj)
    elif args.mode == "all":
        render_thumbnails(raw_meshes, metas, all_scene_objs, cam, thumb_dir)
        proj = render_step_views(spec, metas, instances_by_key, modules_by_id, wire_objs, cam, renders_dir)
        existing_proj.update(proj)

    proj_path.write_text(json.dumps(existing_proj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] Mode={args.mode} finished in {time.time() - t_start:.2f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
