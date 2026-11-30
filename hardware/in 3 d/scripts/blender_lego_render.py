"""Headless Blender 5.2 3D Renderer for LEGO21 Assembly Manual (v6).

Loads real 3D-printed part STLs (`hardware/in 3 d/parts/*.stl`), places all 83 physical
instances using exact rigid transforms from `world_assembly_v2.py` + `build_meta/*.json`,
loads real KiCad Hub PCB `.glb` and upgraded SSOT electronic modules (never counted in 83),
and supports v6 LEGO instruction features:
  - Per-step main views, 2x-3x close-up insets, and overview thumbnails with red locator
  - Exploded before -> after joint views (`exploded_offsets_mm`)
  - Rigid workbench sub-assembly transforms (`group_transform` + optional `workbench_plane`)
  - Local occlusion hiding (`hide_keys`) and SUP10 LeafA/LeafB sub-key control
  - Coaxial door swing rotation (`door_angle_deg` 0..90 deg around (77.0, 201.5))
  - Real planar cross-section views (`section_clip` via Boolean Difference + 45-deg hatched cut faces)
  - Module-group filtered 3D wire routes (`wire_groups` from `hardware/wire_lengths.json`)
  - 3D -> 2D projections for arrows, centerlines, matching tab/slot labels (A-A, B-B...), pins, and anchors
  - Resumable chunked rendering (`--shard i/N`, `--skip-existing`, `--only-jobs`)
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
WIRE_LENGTHS_JSON = REPO_ROOT / "hardware" / "wire_lengths.json"

MM_TO_M = 0.001

# 3 extra perimeter base seam clips for SUP03 (slots open horizontally onto 3.0 mm base Z=[-3..0])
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
    "HW_SG90": (0.08, 0.42, 0.90),
    "HW_SG90_HORN": (0.96, 0.96, 0.98),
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
    "power": (0.86, 0.14, 0.14),          # Red: PSU DC-022 -> J1
    "servo": (0.12, 0.44, 0.92),          # Royal Blue: SG90 -> J3
    "pump": (0.04, 0.64, 0.54),           # Teal: Relay 1 + Pump -> J2, J7, J8
    "audio": (0.58, 0.20, 0.86),          # Purple: Relay 2 + PAM8403 + Speaker -> J9..J12
    "lights_led": (0.95, 0.66, 0.06),     # Gold: Living/Bedroom 5mm LEDs -> J4, J5
    "lights_buzzer": (0.90, 0.36, 0.08),  # Deep Orange: Active 5V Buzzer -> J6
    "sensors_wall": (0.88, 0.22, 0.56),   # Magenta: DHT11 + KY-037 -> J13, J15
    "sensors_soil": (0.16, 0.68, 0.24),   # Emerald: LM393 + YL-69 -> J14
}

WIRE_GROUP_MAP: dict[str, str] = {
    "Power Supply": "power",
    "Main Door (SG90)": "servo",
    "Living Room LED": "lights_led",
    "Bedroom LED": "lights_led",
    "Alarm Siren (Buzzer)": "lights_buzzer",
    "Garden Pump (Relay 1)": "pump",
    "Garden Pump (Motor)": "pump",
    "Speaker Amp (Relay 2)": "audio",
    "Speaker Amp (PAM8403)": "audio",
    "Speaker Amp (Audio PWM)": "audio",
    "Speaker Output (BTL)": "audio",
    "DHT11 Sensor": "sensors_wall",
    "Sound Sensor (KY-037)": "sensors_wall",
    "Soil Sensor (LM393)": "sensors_soil",
    "Soil Sensor (Probe)": "sensors_soil",
}

DOOR_MOVING_KEYS = {
    "P08_DOOR_LEAF#0",
    "SUP10_DOOR_MORTISE_HINGE#0:LeafB",
    "SUP10_DOOR_MORTISE_HINGE#1:LeafB",
    "SUP10B_DOOR_HORN_COUPLER#0",
}
DOOR_MOVING_MODULES = {"HW_SG90_HORN"}
DOOR_PIVOT_XY_MM = (77.0, 201.5)


def mat_translate(x: float, y: float, z: float) -> Matrix:
    return Matrix.Translation((x, y, z))


def mat_rot_axis(
    axis: tuple[float, float, float],
    deg: float,
    pivot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Matrix:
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
    """Place horizontal perimeter SUP03 U-clip straddling 3.0 mm base edge (Z=-3..0)."""
    bx, by, _bz = [float(v) for v in meta["print_bbox_mm"]]
    m = mat_translate(-bx / 2.0, -by / 2.0, -2.2)
    edge = pl["edge"]
    if edge == "front_y0":
        m = mat_rot_axis((1.0, 0.0, 0.0), -90.0) @ m
        m = mat_translate(float(pl["x"]), float(pl["y"]), float(pl["z"])) @ m
    elif edge == "left_x0":
        m = mat_rot_axis((1.0, 0.0, 0.0), -90.0) @ m
        m = mat_rot_axis((0.0, 0.0, 1.0), -90.0) @ m
        m = mat_translate(float(pl["x"]), float(pl["y"]), float(pl["z"])) @ m
    else:
        raise ValueError(f"Unknown edge {edge}")
    return m


def make_material(
    name: str,
    rgb: tuple[float, float, float],
    roughness: float = 0.48,
    metallic: float = 0.0,
    ao_strength: float = 0.45,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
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


def make_hatch_material(
    name: str,
    fill_rgb: tuple[float, float, float] = (0.95, 0.90, 0.86),
    stripe_rgb: tuple[float, float, float] = (0.28, 0.14, 0.12),
    pitch_m: float = 0.0028,
    duty: float = 0.28,
) -> bpy.types.Material:
    """Create a crisp 45-degree technical hatching shader in world meters for section cut caps."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.65
    bsdf.inputs["Metallic"].default_value = 0.0

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    add1 = nt.nodes.new("ShaderNodeMath")
    add1.operation = "ADD"
    add2 = nt.nodes.new("ShaderNodeMath")
    add2.operation = "ADD"
    fmod = nt.nodes.new("ShaderNodeMath")
    fmod.operation = "FLOORED_MODULO"
    fmod.inputs[1].default_value = pitch_m
    lt = nt.nodes.new("ShaderNodeMath")
    lt.operation = "LESS_THAN"
    lt.inputs[1].default_value = pitch_m * duty

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (fill_rgb[0], fill_rgb[1], fill_rgb[2], 1.0)
    mix.inputs[7].default_value = (stripe_rgb[0], stripe_rgb[1], stripe_rgb[2], 1.0)

    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["X"], add1.inputs[0])
    nt.links.new(sep.outputs["Y"], add1.inputs[1])
    nt.links.new(add1.outputs["Value"], add2.inputs[0])
    nt.links.new(sep.outputs["Z"], add2.inputs[1])
    nt.links.new(add2.outputs["Value"], fmod.inputs[0])
    nt.links.new(fmod.outputs["Value"], lt.inputs[0])
    nt.links.new(lt.outputs["Value"], mix.inputs["Factor"])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
        nt.links.new(mix.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.22
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def compose_group_transform_mm(gt: dict[str, Any] | None) -> Matrix:
    """Build rigid 4x4 transform matrix in mm for workbench sub-assembly views."""
    if not gt:
        return Matrix.Identity(4)
    piv = tuple(float(v) for v in gt.get("pivot_mm", [0.0, 0.0, 0.0]))
    rx = float(gt.get("rot_x_deg", 0.0))
    ry = float(gt.get("rot_y_deg", 0.0))
    rz = float(gt.get("rot_z_deg", 0.0))
    tx, ty, tz = [float(v) for v in gt.get("translate_mm", [0.0, 0.0, 0.0])]

    m = Matrix.Identity(4)
    if abs(rx) > 1e-6:
        m = mat_rot_axis((1.0, 0.0, 0.0), rx, pivot=piv) @ m
    if abs(ry) > 1e-6:
        m = mat_rot_axis((0.0, 1.0, 0.0), ry, pivot=piv) @ m
    if abs(rz) > 1e-6:
        m = mat_rot_axis((0.0, 0.0, 1.0), rz, pivot=piv) @ m
    if abs(tx) > 1e-6 or abs(ty) > 1e-6 or abs(tz) > 1e-6:
        m = mat_translate(tx, ty, tz) @ m
    return m


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render_engine(width: int, height: int, samples: int = 16) -> None:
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
        bg.inputs["Strength"].default_value = 0.36

    def add_sun(
        name: str,
        rot_deg: tuple[float, float, float],
        energy: float,
        color: tuple[float, float, float],
        angle_deg: float = 10.0,
    ) -> None:
        ldata = bpy.data.lights.new(name=name, type="SUN")
        ldata.energy = energy
        ldata.color = color
        ldata.angle = math.radians(angle_deg)
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        scene.collection.objects.link(lobj)

    add_sun("KeySun", (44.0, 18.0, -32.0), 1.55, (1.0, 0.98, 0.95), angle_deg=8.0)
    add_sun("FillSun", (58.0, -18.0, 125.0), 0.56, (0.86, 0.93, 1.0), angle_deg=22.0)
    add_sun("RimSun", (65.0, 0.0, 210.0), 0.40, (0.95, 0.97, 1.0), angle_deg=18.0)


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
    up_axis: str = "Y",
) -> None:
    eye = Vector(eye_mm) * MM_TO_M
    tgt = Vector(target_mm) * MM_TO_M
    cam.location = eye
    direction = tgt - eye
    # Handle near-vertical top-down / bottom-up cameras cleanly
    if abs(direction.normalized().z) > 0.995:
        q = direction.to_track_quat("-Z", "X")
        cam.rotation_euler = q.to_euler()
        # Ensure +Y points up in screen space for top-down views
        if direction.z < 0:
            cam.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        else:
            cam.rotation_euler = Euler((math.pi, 0.0, 0.0), "XYZ")
    else:
        cam.rotation_euler = direction.to_track_quat("-Z", up_axis).to_euler()
    cam.data.clip_start = 0.002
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
    if len(obj.material_slots) == 0:
        obj.data.materials.append(mat)
    for slot in obj.material_slots:
        slot.link = "OBJECT"
        slot.material = mat


def make_box_obj(
    name: str,
    center_mm: tuple[float, float, float],
    size_mm: tuple[float, float, float],
    mat: bpy.types.Material,
) -> bpy.types.Object:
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
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius_mm,
        radius2=radius_mm,
        depth=length_mm,
    )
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
    elif axis == "-Z":
        rot = mat_rot_axis((1.0, 0.0, 0.0), 180.0)
    obj.matrix_world = Matrix.Scale(MM_TO_M, 4) @ mat_translate(bx, by, bz) @ rot
    set_obj_material(obj, mat)
    return obj


def build_electronics_objects() -> dict[str, list[bpy.types.Object]]:
    """Load real KiCad Hub PCB GLB and upgraded SSOT electronic modules (not counted in 83)."""
    modules: dict[str, list[bpy.types.Object]] = {}

    def mat_for(
        mid: str,
        suffix: str = "",
        rgb: tuple[float, float, float] | None = None,
        rough: float = 0.42,
        met: float = 0.0,
    ) -> bpy.types.Material:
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
                xs, ys, zs = [], [], []
                for o in mesh_objs:
                    for corner in o.bound_box:
                        wc = o.matrix_world @ Vector(corner)
                        xs.append(wc.x)
                        ys.append(wc.y)
                        zs.append(wc.z)
                dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
                scale = 1.0
                max_xy = max(dx, dy)
                if max_xy > 10.0:
                    scale = 0.001
                elif max_xy < 0.02:
                    scale = 10.0
                need_rot90 = dy > dx * 1.05
                cx = (min(xs) + max(xs)) / 2.0
                cy = (min(ys) + max(ys)) / 2.0
                zmin = min(zs)
                m_center = mat_translate(-cx, -cy, -zmin)
                m_scale = Matrix.Scale(scale, 4)
                m_rot = mat_rot_axis((0.0, 0.0, 1.0), 90.0) if need_rot90 else Matrix.Identity(4)
                m_target = mat_translate(122.0 * MM_TO_M, 104.0 * MM_TO_M, 19.0 * MM_TO_M)
                m_fix = m_target @ m_rot @ m_scale @ m_center
                for o in imported:
                    if o.parent is None:
                        o.matrix_world = m_fix @ o.matrix_world
                # Flush hierarchy transforms and bake world matrices onto mesh objects directly
                bpy.context.view_layer.update()
                for o in mesh_objs:
                    baked = o.matrix_world.copy()
                    o.parent = None
                    o.matrix_world = baked
                for o in imported:
                    if o not in mesh_objs:
                        bpy.data.objects.remove(o, do_unlink=True)
                bpy.context.view_layer.update()
                pcb_objs = mesh_objs
                print(
                    f"[GLB] Loaded smarthome_hub.glb ({len(mesh_objs)} meshes, raw={dx:.4f}x{dy:.4f}x{dz:.4f}, scale={scale}, rot90={need_rot90})",
                    flush=True,
                )
        except Exception as exc:
            print(f"[WARN] Failed to load smarthome_hub.glb ({exc}); using SSOT PCB fallback", flush=True)
    if not pcb_objs:
        pcb_objs = [make_box_obj("HW_PCB_Board", (122.0, 104.0, 19.8), (100.0, 80.0, 1.6), mat_for("HW_PCB"))]
    modules["HW_PCB"] = pcb_objs

    # 2. HW_NODEMCU (NodeMCU ESP8266 v2 Amica, USB facing front -Y toward P15)
    m_mcu_pcb = mat_for("HW_NODEMCU", "_pcb", (0.09, 0.11, 0.16))
    m_metal = mat_for("HW_NODEMCU", "_shield", (0.76, 0.78, 0.82), rough=0.25, met=0.85)
    modules["HW_NODEMCU"] = [
        make_box_obj("HW_NODEMCU_PCB", (122.0, 104.0, 30.0), (25.4, 48.3, 2.0), m_mcu_pcb),
        make_box_obj("HW_NODEMCU_ESP12", (122.0, 111.0, 32.6), (16.0, 24.0, 3.2), m_metal),
        make_box_obj("HW_NODEMCU_USB", (122.0, 81.5, 32.0), (8.0, 6.0, 3.0), m_metal),
    ]

    # 3. HW_RELAY1 & HW_RELAY2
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

    # 4. HW_PAM8403
    modules["HW_PAM8403"] = [
        make_box_obj("HW_PAM8403_PCB", (224.0, 52.0, 5.6), (21.0, 18.0, 1.6), mat_for("HW_PAM8403")),
        make_box_obj("HW_PAM8403_IC", (224.0, 52.0, 7.2), (10.0, 6.0, 1.8), mat_for("HW_PAM8403", "_ic", (0.12, 0.12, 0.14))),
    ]

    # 5. HW_SPEAKER
    modules["HW_SPEAKER"] = [
        make_cyl_obj("HW_SPEAKER_Body", (223.0, 13.0, 26.0), 14.0, 5.2, "Y", mat_for("HW_SPEAKER")),
        make_cyl_obj("HW_SPEAKER_Mag", (223.0, 18.2, 26.0), 8.0, 2.5, "Y", m_metal),
    ]

    # 6. HW_DC_JACK
    modules["HW_DC_JACK"] = [
        make_cyl_obj("HW_DC_Flange", (30.0, 9.0, 22.0), 7.0, 1.2, "Y", m_metal),
        make_cyl_obj("HW_DC_Barrel", (30.0, 10.2, 22.0), 6.0, 19.8, "Y", mat_for("HW_DC_JACK")),
    ]

    # 7. Upgraded HW_SG90 (Inverted TowerPro SG90 on P07, shaft at X=77.0, Y=201.5, cable exiting -X)
    m_sg90 = mat_for("HW_SG90", "_body", (0.07, 0.42, 0.90), rough=0.32)
    m_sg90_cap = mat_for("HW_SG90", "_cap", (0.14, 0.56, 0.96), rough=0.28)
    m_sg90_lbl = mat_for("HW_SG90", "_lbl", (0.94, 0.95, 0.98), rough=0.45)
    m_wire_org = mat_for("HW_SG90", "_worg", (0.94, 0.42, 0.05), rough=0.35)
    m_wire_red = mat_for("HW_SG90", "_wred", (0.86, 0.12, 0.12), rough=0.35)
    m_wire_brn = mat_for("HW_SG90", "_wbrn", (0.36, 0.20, 0.10), rough=0.38)
    m_spline = mat_for("HW_SG90_HORN", "_spline", (0.96, 0.96, 0.98), rough=0.30)
    modules["HW_SG90"] = [
        make_box_obj("HW_SG90_Body", (71.5, 201.5, 118.65), (22.8, 12.2, 22.5), m_sg90),
        make_box_obj("HW_SG90_Ears", (71.5, 201.5, 112.75), (32.2, 12.2, 2.5), m_sg90_cap),
        make_box_obj("HW_SG90_Label", (71.5, 195.3, 121.5), (16.5, 0.35, 9.5), m_sg90_lbl),
        make_cyl_obj("HW_SG90_Hub", (77.0, 201.5, 103.2), 5.9, 4.2, "Z", m_sg90_cap),
        make_cyl_obj("HW_SG90_AuxHub", (71.0, 201.5, 104.8), 2.8, 2.6, "Z", m_sg90_cap),
        make_cyl_obj("HW_SG90_Spline", (77.0, 201.5, 100.9), 2.4, 2.3, "Z", m_spline, segments=20),
        # Cable strain-relief boot & 3-wire pigtail exit on -X side (toward Cable_Servo_D1 at X=48, Z=110)
        make_box_obj("HW_SG90_CableBoot", (59.2, 201.5, 124.2), (2.4, 4.8, 2.2), m_sg90_cap),
        make_cyl_obj("HW_SG90_StubOrg", (58.2, 200.2, 124.2), 0.65, 9.5, "-X", m_wire_org, segments=12),
        make_cyl_obj("HW_SG90_StubRed", (58.2, 201.5, 124.2), 0.65, 9.5, "-X", m_wire_red, segments=12),
        make_cyl_obj("HW_SG90_StubBrn", (58.2, 202.8, 124.2), 0.65, 9.5, "-X", m_wire_brn, segments=12),
    ]

    # 8. Upgraded HW_SG90_HORN (White single-arm horn at Z=99.3..100.9, 17.5 mm center-to-tip)
    m_horn = mat_for("HW_SG90_HORN", "_white", (0.97, 0.97, 0.99), rough=0.28)
    m_horn_hole = mat_for("HW_SG90_HORN", "_hole", (0.28, 0.32, 0.40), rough=0.40)
    horn_objs = [
        make_cyl_obj("HW_SG90_HornHub", (77.0, 201.5, 99.3), 3.0, 1.6, "Z", m_horn),
        make_box_obj("HW_SG90_HornArm", (77.0 + 7.625, 201.5, 100.1), (15.25, 4.5, 1.6), m_horn),
        make_cyl_obj("HW_SG90_HornTip", (77.0 + 15.25, 201.5, 99.3), 2.25, 1.6, "Z", m_horn),
        make_cyl_obj("HW_SG90_HornCenter", (77.0, 201.5, 99.2), 1.1, 1.8, "Z", m_horn_hole, segments=16),
    ]
    for idx_h, r_mm in enumerate((6.5, 9.0, 11.5, 14.0), 1):
        horn_objs.append(
            make_cyl_obj(f"HW_SG90_HornHole{idx_h}", (77.0 + r_mm, 201.5, 99.2), 0.55, 1.8, "Z", m_horn_hole, segments=12)
        )
    modules["HW_SG90_HORN"] = horn_objs

    # 9. HW_BUZZER
    modules["HW_BUZZER"] = [
        make_cyl_obj("HW_BUZZER_Body", (200.0, 192.05, 126.0), 6.0, 9.5, "Y", mat_for("HW_BUZZER")),
    ]

    # 10. HW_LED_LR & HW_LED_BR
    modules["HW_LED_LR"] = [
        make_cyl_obj("HW_LED_LR_Flange", (197.4, 232.0, 126.0), 2.9, 1.0, "X", mat_for("HW_LED_LR")),
        make_cyl_obj("HW_LED_LR_Dome", (189.8, 232.0, 126.0), 2.5, 7.6, "X", mat_for("HW_LED_LR")),
    ]
    modules["HW_LED_BR"] = [
        make_cyl_obj("HW_LED_BR_Flange", (201.6, 258.0, 126.0), 2.9, 1.0, "X", mat_for("HW_LED_BR")),
        make_cyl_obj("HW_LED_BR_Dome", (202.6, 258.0, 126.0), 2.5, 7.6, "X", mat_for("HW_LED_BR")),
    ]

    # 11. HW_DHT11
    modules["HW_DHT11"] = [
        make_box_obj("HW_DHT11_PCB", (196.5, 286.0, 92.0), (2.0, 14.0, 28.0), mat_for("HW_DHT11", "_pcb", (0.12, 0.34, 0.72))),
        make_box_obj("HW_DHT11_Grid", (193.2, 286.0, 96.0), (5.5, 12.0, 15.5), mat_for("HW_DHT11")),
    ]

    # 12. HW_KY037
    modules["HW_KY037"] = [
        make_box_obj("HW_KY037_PCB", (168.0, 200.5, 26.0), (35.0, 2.0, 15.0), mat_for("HW_KY037")),
        make_cyl_obj("HW_KY037_Mic", (156.0, 194.5, 26.0), 4.85, 6.5, "Y", m_metal),
        make_box_obj("HW_KY037_Pot", (173.0, 204.5, 26.0), (9.5, 8.0, 9.5), m_blue_cube),
    ]

    # 13. HW_LM393
    modules["HW_LM393"] = [
        make_box_obj("HW_LM393_PCB", (292.0, 156.0, 24.0), (32.0, 2.0, 14.0), mat_for("HW_LM393")),
        make_box_obj("HW_LM393_Pot", (294.0, 160.5, 24.0), (9.5, 8.0, 9.5), m_blue_cube),
    ]

    # 14. HW_SOIL_PROBE
    m_prong = mat_for("HW_SOIL_PROBE", "_prong", (0.78, 0.72, 0.56), rough=0.3, met=0.7)
    modules["HW_SOIL_PROBE"] = [
        make_box_obj("HW_SOIL_Head", (358.0, 89.0, 56.0), (2.2, 20.0, 12.0), mat_for("HW_SOIL_PROBE")),
        make_box_obj("HW_SOIL_Prong1", (358.0, 83.5, 26.0), (1.6, 5.5, 48.0), m_prong),
        make_box_obj("HW_SOIL_Prong2", (358.0, 94.5, 26.0), (1.6, 5.5, 48.0), m_prong),
    ]

    # 15. HW_PUMP
    m_pump = mat_for("HW_PUMP")
    modules["HW_PUMP"] = [
        make_cyl_obj("HW_PUMP_Cyl", (292.0, 68.0, 16.5), 12.0, 42.0, "Y", m_pump),
        make_cyl_obj("HW_PUMP_Nozzle", (292.0, 89.0, 28.5), 4.0, 12.0, "Z", m_pump),
    ]

    return modules


def build_wire_route_objects() -> dict[str, list[bpy.types.Object]]:
    """Build 3D curved wire bundles grouped by module group from hardware/wire_lengths.json."""
    by_group: dict[str, list[bpy.types.Object]] = {k: [] for k in WIRE_GROUP_COLORS}
    if not WIRE_LENGTHS_JSON.exists():
        return by_group
    data = json.loads(WIRE_LENGTHS_JSON.read_text(encoding="utf-8"))
    wires = data.get("wires", [])
    mats = {k: make_material(f"Mat_Wire_{k}", rgb, roughness=0.32) for k, rgb in WIRE_GROUP_COLORS.items()}
    for idx, w in enumerate(wires):
        pts = w.get("smooth_waypoints_house_mm") or w.get("waypoints_house_mm") or []
        if len(pts) < 2:
            continue
        grp_key = WIRE_GROUP_MAP.get(w.get("group", ""), "sensors_wall")
        cdata = bpy.data.curves.new(name=f"Wire_{w.get('wire_id', idx)}", type="CURVE")
        cdata.dimensions = "3D"
        cdata.bevel_depth = 0.0012  # ~2.4 mm clear visual bundle thickness
        cdata.bevel_resolution = 2
        spline = cdata.splines.new("POLY")
        spline.points.add(len(pts) - 1)
        for pi, pt in enumerate(pts):
            spline.points[pi].co = (float(pt[0]) * MM_TO_M, float(pt[1]) * MM_TO_M, float(pt[2]) * MM_TO_M, 1.0)
        obj = bpy.data.objects.new(f"Wire_{w.get('wire_id', idx)}", cdata)
        bpy.context.scene.collection.objects.link(obj)
        cdata.materials.append(mats[grp_key])
        by_group.setdefault(grp_key, []).append(obj)
    return by_group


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


def build_all_83_instances(
    metas: dict[str, dict[str, Any]],
) -> tuple[dict[str, bpy.types.Mesh], dict[str, list[bpy.types.Object]], dict[str, list[bpy.types.Object]]]:
    """Import all 51 real STLs and instantiate all 83 physical world-space objects + SUP10 sub-keys."""
    raw_meshes: dict[str, bpy.types.Mesh] = {}
    instances_by_key: dict[str, list[bpy.types.Object]] = {}
    subkeys_map: dict[str, list[bpy.types.Object]] = {}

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
                    subkeys_map[f"{key}:LeafA"] = [oa]
                    subkeys_map[f"{key}:LeafB"] = [ob]
            else:
                for idx, pl in enumerate(pls):
                    key = f"{pid}#{idx}"
                    m_mm = compose_support_matrix_mm(meta, pl)
                    obj = bpy.data.objects.new(key, mesh)
                    bpy.context.scene.collection.objects.link(obj)
                    obj.matrix_world = scale_m @ m_mm
                    instances_by_key[key] = [obj]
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
    return raw_meshes, instances_by_key, subkeys_map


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


def build_section_cutter_obj(
    axis: str,
    coord_m: float,
    keep: str,
    hatch_mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create a solid half-space cutter cube spanning the discarded side of a section plane."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    span = 2.0
    half = span * 0.5
    if axis == "Y":
        cy = (coord_m - half) if keep == "pos" else (coord_m + half)
        scale_vec = (span, span, span)
        center_vec = (0.0, cy, 0.0)
    elif axis == "X":
        cx = (coord_m - half) if keep == "pos" else (coord_m + half)
        scale_vec = (span, span, span)
        center_vec = (cx, 0.0, 0.0)
    else:
        cz = (coord_m - half) if keep == "pos" else (coord_m + half)
        scale_vec = (span, span, span)
        center_vec = (0.0, 0.0, cz)

    m = mat_translate(*center_vec) @ Matrix.Diagonal((scale_vec[0], scale_vec[1], scale_vec[2], 1.0))
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    cmesh = bpy.data.meshes.new("Mesh_SectionCutterTmp")
    cmesh.materials.append(hatch_mat)
    bm.to_mesh(cmesh)
    bm.free()
    cobj = bpy.data.objects.new("Obj_SectionCutterTmp", cmesh)
    bpy.context.scene.collection.objects.link(cobj)
    cobj.hide_viewport = True
    cobj.hide_render = True
    return cobj


def make_section_cut_copy(
    src_obj: bpy.types.Object,
    plane_co_m: Vector,
    plane_no: Vector,
    src_fallback_mat: bpy.types.Material,
    hatch_mat: bpy.types.Material,
    cutter_obj: bpy.types.Object | None = None,
) -> bpy.types.Object:
    """Create a real planar section cut with 45-degree hatched cut faces (Boolean Difference + bmesh fallback)."""
    src_mat = src_fallback_mat
    if len(src_obj.material_slots) > 0 and src_obj.material_slots[0].material is not None:
        src_mat = src_obj.material_slots[0].material

    # Bake src_obj into world meters first so Object coordinates == world meters for uniform hatch pitch
    bm_world = bmesh.new()
    bm_world.from_mesh(src_obj.data)
    bmesh.ops.transform(bm_world, matrix=src_obj.matrix_world, verts=bm_world.verts)
    raw_mesh = bpy.data.meshes.new(f"SecRaw_{src_obj.name}")
    bm_world.to_mesh(raw_mesh)
    bm_world.free()
    raw_mesh.materials.append(src_mat)
    raw_mesh.materials.append(hatch_mat)

    eval_mesh: bpy.types.Mesh | None = None
    if cutter_obj is not None:
        tmp_obj = bpy.data.objects.new(f"SecWork_{src_obj.name}", raw_mesh)
        bpy.context.scene.collection.objects.link(tmp_obj)
        mod = tmp_obj.modifiers.new(name="SecBool", type="BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = cutter_obj
        for solver in ("EXACT", "FLOAT"):
            try:
                mod.solver = solver
            except Exception:
                continue
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            ev_obj = tmp_obj.evaluated_get(deps)
            cand = bpy.data.meshes.new_from_object(ev_obj)
            if len(cand.polygons) > 0:
                eval_mesh = cand
                break
            bpy.data.meshes.remove(cand)
        bpy.data.objects.remove(tmp_obj, do_unlink=True)

    if eval_mesh is None:
        # Deterministic bmesh bisect fallback
        bm = bmesh.new()
        bm.from_mesh(raw_mesh)
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        if geom:
            res = bmesh.ops.bisect_plane(
                bm,
                geom=geom,
                dist=1e-5,
                plane_co=plane_co_m,
                plane_no=plane_no,
                use_snap_center=False,
                clear_outer=True,
                clear_inner=False,
            )
            cut_edges = [g for g in res.get("geom_cut", []) if isinstance(g, bmesh.types.BMEdge)]
            if cut_edges:
                try:
                    bmesh.ops.edgenet_fill(bm, edges=cut_edges)
                except Exception:
                    pass
        eval_mesh = bpy.data.meshes.new(f"SecMesh_{src_obj.name}")
        bm.to_mesh(eval_mesh)
        bm.free()

    bpy.data.meshes.remove(raw_mesh)
    eval_mesh.materials.clear()
    eval_mesh.materials.append(src_mat)
    eval_mesh.materials.append(hatch_mat)

    # Guarantee every polygon lying on the cut plane uses slot 1 (45-deg hatch)
    for poly in eval_mesh.polygons:
        if abs(poly.normal.dot(plane_no)) > 0.94 and abs((poly.center - plane_co_m).dot(plane_no)) < 3.5e-4:
            poly.material_index = 1
        else:
            poly.material_index = 0

    sec_obj = bpy.data.objects.new(f"SecObj_{src_obj.name}", eval_mesh)
    bpy.context.scene.collection.objects.link(sec_obj)
    return sec_obj


def render_thumbnails(
    raw_meshes: dict[str, bpy.types.Mesh],
    metas: dict[str, dict[str, Any]],
    all_scene_objs: list[bpy.types.Object],
    cam: bpy.types.Object,
    thumb_dir: pathlib.Path,
    only_ids: list[str] | None = None,
    skip_existing: bool = False,
) -> None:
    """Render crisp isolated isometric thumbnails for each of the 51 real STL parts."""
    thumb_dir.mkdir(parents=True, exist_ok=True)
    set_visibility(all_scene_objs, False)
    setup_render_engine(420, 320, samples=14)

    mat_panel = make_material("Mat_Thumb_Panel", (0.10, 0.32, 0.82), roughness=0.40)
    mat_sup = make_material("Mat_Thumb_Support", (0.88, 0.34, 0.04), roughness=0.40)

    pids = only_ids if only_ids else sorted(raw_meshes.keys())
    for idx, pid in enumerate(pids, 1):
        out_png = thumb_dir / f"{pid}.png"
        if skip_existing and out_png.exists() and out_png.stat().st_size > 2048:
            continue
        mesh = raw_meshes[pid]
        meta = metas[pid]
        tmp = bpy.data.objects.new(f"Thumb_{pid}", mesh)
        bpy.context.scene.collection.objects.link(tmp)

        bx, by, bz = [float(v) for v in meta["print_bbox_mm"]]
        m = mat_translate(-bx / 2.0, -by / 2.0, -bz / 2.0)
        if meta["kind"] == "panel" and meta["plane"] in ("XZ", "YZ"):
            m = mat_rot_axis((1.0, 0.0, 0.0), 65.0) @ m
        tmp.matrix_world = Matrix.Scale(MM_TO_M, 4) @ m
        set_obj_material(tmp, mat_panel if meta["kind"] == "panel" else mat_sup)

        bmin, bmax = world_bbox_of_objects_mm([tmp])
        center = (bmin + bmax) * 0.5
        ext = bmax - bmin
        diag = max(ext.length, 12.0)

        eye = center + Vector((0.75, -0.92, 0.72)).normalized() * (diag * 2.4)
        aim_camera(cam, tuple(eye), tuple(center), ortho=True, ortho_scale_mm=diag * 1.15)
        bpy.context.view_layer.update()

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
    subkeys_map: dict[str, list[bpy.types.Object]],
    modules_by_id: dict[str, list[bpy.types.Object]],
    wire_objs_by_group: dict[str, list[bpy.types.Object]],
    base_matrices: dict[bpy.types.Object, Matrix],
    cam: bpy.types.Object,
    renders_dir: pathlib.Path,
    only_jobs: list[str] | None = None,
    shard: tuple[int, int] | None = None,
    skip_existing: bool = False,
) -> dict[str, Any]:
    """Render cover, step views, close-ups, before->after, section views, and overviews."""
    renders_dir.mkdir(parents=True, exist_ok=True)

    mat_prev = make_material("Mat_Lego_PrevGrey", (0.52, 0.56, 0.62), roughness=0.52, ao_strength=0.55)
    mat_new_panel = make_material("Mat_Lego_NewPanel", (0.08, 0.30, 0.84), roughness=0.35, ao_strength=0.40)
    mat_new_sup = make_material("Mat_Lego_NewSupport", (0.92, 0.34, 0.04), roughness=0.34, ao_strength=0.40)
    mat_hero_panel = make_material("Mat_Lego_HeroPanel", (0.66, 0.71, 0.78), roughness=0.46, ao_strength=0.55)
    mat_hero_sup = make_material("Mat_Lego_HeroSupport", (0.14, 0.38, 0.78), roughness=0.40, ao_strength=0.42)
    mat_hero_accent = make_material("Mat_Lego_HeroAccent", (0.88, 0.36, 0.06), roughness=0.40, ao_strength=0.42)
    mat_sec_default = make_material("Mat_Lego_Sec", (0.85, 0.25, 0.15), roughness=0.40)
    mat_workbench = make_material("Mat_Lego_Workbench", (0.91, 0.93, 0.96), roughness=0.72, ao_strength=0.18)
    mat_hatch_panel = make_hatch_material("Mat_Hatch_Panel", (0.82, 0.89, 0.99), (0.06, 0.22, 0.62), pitch_m=0.0026)
    mat_hatch_sup = make_hatch_material("Mat_Hatch_Support", (0.99, 0.87, 0.78), (0.68, 0.20, 0.02), pitch_m=0.0024)
    mat_hatch_mod = make_hatch_material("Mat_Hatch_Module", (0.80, 0.94, 0.99), (0.05, 0.26, 0.64), pitch_m=0.0024)
    mat_hatch_grey = make_hatch_material("Mat_Hatch_Grey", (0.88, 0.90, 0.93), (0.28, 0.32, 0.38), pitch_m=0.0028)

    def resolve_key(k: str) -> list[bpy.types.Object]:
        if k in subkeys_map:
            return subkeys_map[k]
        return instances_by_key[k]

    def part_id_of(k: str) -> str:
        return k.split("#")[0]

    all_printed_objs = [o for lst in instances_by_key.values() for o in lst]
    all_module_objs = [o for lst in modules_by_id.values() for o in lst]
    all_wire_objs = [o for lst in wire_objs_by_group.values() for o in lst]
    all_objs = all_printed_objs + all_module_objs + all_wire_objs

    jobs = list(spec["render_jobs"])
    if only_jobs is not None:
        only_set = set(only_jobs)
        jobs = [j for j in jobs if j["job_id"] in only_set]
    elif shard is not None:
        s_idx, s_tot = shard
        jobs = [j for i, j in enumerate(jobs) if (i % s_tot) == (s_idx - 1)]

    projections_out: dict[str, Any] = {}
    total_jobs = len(jobs)

    for idx, job in enumerate(jobs, 1):
        jid = job["job_id"]
        w, h = int(job["width"]), int(job["height"])
        out_png = renders_dir / f"{jid}.png"

        # Aim camera first so 2D projections are always exact even when skipping existing PNGs
        c = job["camera"]
        aim_camera(
            cam,
            eye_mm=tuple(c["eye_mm"]),
            target_mm=tuple(c["target_mm"]),
            ortho=bool(c.get("ortho", True)),
            ortho_scale_mm=float(c.get("ortho_scale_mm", 540.0)),
            lens_mm=float(c.get("lens_mm", 85.0)),
            up_axis=str(c.get("up_axis", "Y")),
        )
        scene = bpy.context.scene
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        bpy.context.view_layer.update()

        m_grp_mm = compose_group_transform_mm(job.get("group_transform"))
        has_grp_tf = bool(job.get("group_transform"))
        m_grp_m = Matrix.Scale(MM_TO_M, 4) @ m_grp_mm @ Matrix.Scale(1.0 / MM_TO_M, 4) if has_grp_tf else Matrix.Identity(4)

        def xform_pt_m(pt_mm: list[float], raw: bool = False) -> Vector:
            v = Vector(pt_mm)
            if has_grp_tf and not raw:
                v = m_grp_mm @ v
            return v * MM_TO_M

        arrows_2d = []
        for arr in job.get("arrows_3d", []):
            raw_c = bool(arr.get("raw_coords", False))
            p_start = xform_pt_m(arr["start_mm"], raw=raw_c)
            p_end = xform_pt_m(arr["end_mm"], raw=raw_c)
            uv0 = world_to_camera_view(scene, cam, p_start)
            uv1 = world_to_camera_view(scene, cam, p_end)
            arrows_2d.append({
                "label": arr.get("label", ""),
                "color": arr.get("color", "red"),
                "x0": round(float(uv0.x) * w, 1),
                "y0": round((1.0 - float(uv0.y)) * h, 1),
                "x1": round(float(uv1.x) * w, 1),
                "y1": round((1.0 - float(uv1.y)) * h, 1),
            })

        centerlines_2d = []
        for cl in job.get("centerlines_3d", []):
            raw_c = bool(cl.get("raw_coords", False))
            p_start = xform_pt_m(cl["start_mm"], raw=raw_c)
            p_end = xform_pt_m(cl["end_mm"], raw=raw_c)
            uv0 = world_to_camera_view(scene, cam, p_start)
            uv1 = world_to_camera_view(scene, cam, p_end)
            centerlines_2d.append({
                "label": cl.get("label", ""),
                "color": cl.get("color", "red"),
                "x0": round(float(uv0.x) * w, 1),
                "y0": round((1.0 - float(uv0.y)) * h, 1),
                "x1": round(float(uv1.x) * w, 1),
                "y1": round((1.0 - float(uv1.y)) * h, 1),
            })

        labels_2d = []
        for lb in job.get("labels_3d", []):
            raw_c = bool(lb.get("raw_coords", False))
            uv = world_to_camera_view(scene, cam, xform_pt_m(lb["xyz_mm"], raw=raw_c))
            labels_2d.append({
                "text": lb["text"],
                "color": lb.get("color", "blue"),
                "x": round(float(uv.x) * w, 1),
                "y": round((1.0 - float(uv.y)) * h, 1),
                "dx": float(lb.get("dx", 0.0)),
                "dy": float(lb.get("dy", 0.0)),
            })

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

        callout_anchor_2d = None
        if "callout_anchor_mm" in job:
            uv = world_to_camera_view(scene, cam, xform_pt_m(job["callout_anchor_mm"]))
            callout_anchor_2d = [round(float(uv.x) * w, 1), round((1.0 - float(uv.y)) * h, 1)]

        pins_2d = []
        for pin in job.get("pins_3d", []):
            uv = world_to_camera_view(scene, cam, xform_pt_m(pin["xyz_mm"]))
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
            "centerlines": centerlines_2d,
            "labels": labels_2d,
            "locator": locator_2d,
            "callout_anchor": callout_anchor_2d,
            "pins": pins_2d,
        }

        if skip_existing and out_png.exists() and out_png.stat().st_size > 2048:
            if idx % 20 == 0 or idx == total_jobs:
                print(f"[SKIP] {idx}/{total_jobs} {jid}.png exists", flush=True)
            continue

        # Restore canonical world matrices before configuring this job
        for o, bm_mat in base_matrices.items():
            o.matrix_world = bm_mat.copy()

        setup_render_engine(w, h, samples=int(job.get("samples", 16)))
        set_visibility(all_objs, False)

        style = job.get("style", "step")
        prev_keys: list[str] = job.get("prev_keys", [])
        new_keys: list[str] = job.get("new_keys", [])
        prev_mods: list[str] = job.get("prev_modules", [])
        new_mods: list[str] = job.get("new_modules", [])
        hide_keys: set[str] = set(job.get("hide_keys", []))
        show_wires: bool = bool(job.get("show_wires", False))
        wire_groups: list[str] = list(job.get("wire_groups", []))
        door_angle_deg: float = float(job.get("door_angle_deg", 0.0))
        exploded_offsets: dict[str, list[float]] = job.get("exploded_offsets_mm", {})
        part_rotations: dict[str, dict[str, Any]] = job.get("part_rotations_deg", {})

        visible_mesh_objs: list[bpy.types.Object] = []

        # Show previous printed parts
        for k in prev_keys:
            if k in hide_keys:
                continue
            objs = resolve_key(k)
            pid = part_id_of(k)
            set_visibility(objs, True)
            for o in objs:
                visible_mesh_objs.append(o)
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
            if k in hide_keys:
                continue
            objs = resolve_key(k)
            pid = part_id_of(k)
            set_visibility(objs, True)
            m_use = mat_new_panel if metas[pid]["kind"] == "panel" else mat_new_sup
            if style == "hero":
                m_use = mat_hero_panel if metas[pid]["kind"] == "panel" else mat_hero_sup
            for o in objs:
                visible_mesh_objs.append(o)
                set_obj_material(o, m_use)

        # Explicitly hide any subkey/key requested in hide_keys (even if parent key was in prev_keys)
        for hk in hide_keys:
            if hk in subkeys_map or hk in instances_by_key:
                h_objs = resolve_key(hk)
                set_visibility(h_objs, False)
                visible_mesh_objs = [o for o in visible_mesh_objs if o not in h_objs]
            elif hk in modules_by_id:
                set_visibility(modules_by_id[hk], False)

        # Show electronic modules
        for mid in prev_mods + new_mods:
            if mid in hide_keys:
                continue
            if mid in modules_by_id:
                set_visibility(modules_by_id[mid], True)
                visible_mesh_objs.extend(modules_by_id[mid])

        # Show wire routes (all or filtered by wire_groups)
        if show_wires:
            set_visibility(all_wire_objs, True)
        elif wire_groups:
            for wg in wire_groups:
                if wg in wire_objs_by_group:
                    set_visibility(wire_objs_by_group[wg], True)

        # Apply coaxial door swing rotation around (77.0, 201.5) +Z
        if abs(door_angle_deg) > 1e-4:
            piv_m = (DOOR_PIVOT_XY_MM[0] * MM_TO_M, DOOR_PIVOT_XY_MM[1] * MM_TO_M, 0.0)
            m_door_rot = mat_rot_axis((0.0, 0.0, 1.0), door_angle_deg, pivot=piv_m)
            for dk in DOOR_MOVING_KEYS:
                for o in resolve_key(dk):
                    o.matrix_world = m_door_rot @ o.matrix_world
            for dm in DOOR_MOVING_MODULES:
                for o in modules_by_id.get(dm, []):
                    o.matrix_world = m_door_rot @ o.matrix_world

        # Apply optional custom part rotations (e.g., LeafB pre-flip orientation illustration)
        for rk, rspec in part_rotations.items():
            rot_objs = resolve_key(rk) if (rk in subkeys_map or rk in instances_by_key) else modules_by_id.get(rk, [])
            ax = tuple(float(v) for v in rspec["axis"])
            deg = float(rspec["deg"])
            piv = tuple(float(v) * MM_TO_M for v in rspec["pivot_mm"])
            m_rot = mat_rot_axis(ax, deg, pivot=piv)
            for o in rot_objs:
                o.matrix_world = m_rot @ o.matrix_world

        # Apply exploded before -> after translation offsets in mm
        for ek, dxyz in exploded_offsets.items():
            dx, dy, dz = [float(v) * MM_TO_M for v in dxyz]
            m_off = mat_translate(dx, dy, dz)
            if ek in subkeys_map or ek in instances_by_key:
                for o in resolve_key(ek):
                    o.matrix_world = m_off @ o.matrix_world
            elif ek in modules_by_id:
                for o in modules_by_id[ek]:
                    o.matrix_world = m_off @ o.matrix_world

        # Apply rigid sub-assembly workbench transform after local exploded offsets
        if has_grp_tf:
            seen_g: set[int] = set()
            for o in visible_mesh_objs:
                if id(o) in seen_g or o.hide_render:
                    continue
                seen_g.add(id(o))
                o.matrix_world = m_grp_m @ o.matrix_world

        # Optional workbench tabletop surface for flat sub-assembly steps
        temp_sec_objs: list[bpy.types.Object] = []
        hidden_for_sec: list[bpy.types.Object] = []
        wb_cfg = job.get("workbench_plane")
        if wb_cfg:
            cx, cy = [float(v) for v in wb_cfg["center_xy_mm"]]
            sx, sy = [float(v) for v in wb_cfg["size_xy_mm"]]
            z_top = float(wb_cfg["z_top_mm"])
            wb_obj = make_box_obj("Tmp_Workbench", (cx, cy, z_top - 0.6), (sx, sy, 1.2), mat_workbench)
            temp_sec_objs.append(wb_obj)

        # Optional planar cross-section cut (Boolean Difference + 45-deg hatched cut faces)
        sec_cfg = job.get("section_clip")
        cutter_obj: bpy.types.Object | None = None
        if sec_cfg:
            axis = str(sec_cfg["axis"]).upper()
            axis_idx = {"X": 0, "Y": 1, "Z": 2}[axis]
            coord_m = float(sec_cfg["coord_mm"]) * MM_TO_M
            keep = str(sec_cfg.get("keep", "pos")).lower()
            if axis == "Y":
                p_co = Vector((0.0, coord_m, 0.0))
                p_no = Vector((0.0, -1.0 if keep == "pos" else 1.0, 0.0))
            elif axis == "X":
                p_co = Vector((coord_m, 0.0, 0.0))
                p_no = Vector((-1.0 if keep == "pos" else 1.0, 0.0, 0.0))
            else:
                p_co = Vector((0.0, 0.0, coord_m))
                p_no = Vector((0.0, 0.0, -1.0 if keep == "pos" else 1.0))

            cutter_obj = build_section_cutter_obj(axis, coord_m, keep, mat_hatch_grey)
            exclude_set = set(sec_cfg.get("exclude_objs", []))
            bpy.context.view_layer.update()
            seen_o: set[int] = set()
            eps_m = 1.5e-4
            for o in visible_mesh_objs:
                if o.type != "MESH" or id(o) in seen_o or o.hide_render:
                    continue
                seen_o.add(id(o))
                if any(ex in o.name for ex in exclude_set):
                    continue
                # Fast world-space AABB classification along the cut axis
                coords = [(o.matrix_world @ Vector(c))[axis_idx] for c in o.bound_box]
                c_min, c_max = min(coords), max(coords)
                if keep == "neg":
                    if c_max <= coord_m + eps_m:
                        continue  # Entirely on kept side (e.g., P05 and P08 behind Y=201.5)
                    if c_min >= coord_m - eps_m:
                        o.hide_viewport = True
                        o.hide_render = True
                        hidden_for_sec.append(o)
                        continue
                else:
                    if c_min >= coord_m - eps_m:
                        continue
                    if c_max <= coord_m + eps_m:
                        o.hide_viewport = True
                        o.hide_render = True
                        hidden_for_sec.append(o)
                        continue

                # Choose category-tinted 45-degree hatch material for clear visual separation
                o_mat = o.material_slots[0].material if len(o.material_slots) > 0 else None
                if o_mat == mat_new_panel:
                    h_mat = mat_hatch_panel
                elif o_mat == mat_new_sup:
                    h_mat = mat_hatch_sup
                elif o.name.startswith("HW_"):
                    h_mat = mat_hatch_mod
                else:
                    h_mat = mat_hatch_grey

                sec_copy = make_section_cut_copy(o, p_co, p_no, mat_sec_default, h_mat, cutter_obj=cutter_obj)
                temp_sec_objs.append(sec_copy)
                o.hide_viewport = True
                o.hide_render = True
                hidden_for_sec.append(o)

        bpy.context.view_layer.update()
        scene.render.filepath = str(out_png)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        if idx % 5 == 0 or idx == total_jobs or dt > 2.5:
            print(f"[RENDER] {idx}/{total_jobs} {jid}.png ({w}x{h}) in {dt:.2f}s", flush=True)

        # Clean up temporary section/workbench objects & restore visibility
        if cutter_obj is not None:
            cm_tmp = cutter_obj.data
            bpy.data.objects.remove(cutter_obj, do_unlink=True)
            if cm_tmp is not None and cm_tmp.users == 0:
                bpy.data.meshes.remove(cm_tmp)
        for so in temp_sec_objs:
            m_tmp = so.data
            bpy.data.objects.remove(so, do_unlink=True)
            if m_tmp is not None and m_tmp.users == 0:
                bpy.data.meshes.remove(m_tmp)
        for ho in hidden_for_sec:
            ho.hide_viewport = False
            ho.hide_render = False

    # Restore canonical matrices cleanly on exit
    for o, bm_mat in base_matrices.items():
        o.matrix_world = bm_mat.copy()

    return projections_out


def parse_shard(s: str | None) -> tuple[int, int] | None:
    if not s:
        return None
    parts = s.split("/")
    if len(parts) != 2:
        raise ValueError(f"Invalid --shard format (expected i/N): {s}")
    a, b = int(parts[0]), int(parts[1])
    if a < 1 or b < 1 or a > b:
        raise ValueError(f"Invalid --shard bounds: {s}")
    return (a, b)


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
    ap.add_argument("--shard", default="")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--only-jobs", default="")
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
    raw_meshes, instances_by_key, subkeys_map = build_all_83_instances(metas)
    modules_by_id = build_electronics_objects()
    wire_objs_by_group = build_wire_route_objects()

    all_scene_objs = (
        [o for lst in instances_by_key.values() for o in lst]
        + [o for lst in modules_by_id.values() for o in lst]
        + [o for lst in wire_objs_by_group.values() for o in lst]
    )
    base_matrices: dict[bpy.types.Object, Matrix] = {o: o.matrix_world.copy() for o in all_scene_objs}
    total_wires = sum(len(v) for v in wire_objs_by_group.values())
    print(
        f"[SCENE] Loaded {len(raw_meshes)} STLs, {len(instances_by_key)} printed instances, "
        f"{len(modules_by_id)} module groups, {total_wires} 3D wires in {time.time() - t_start:.2f}s",
        flush=True,
    )

    existing_proj: dict[str, Any] = {}
    if proj_path.exists():
        try:
            existing_proj = json.loads(proj_path.read_text(encoding="utf-8"))
        except Exception:
            existing_proj = {}

    shard_tuple = parse_shard(args.shard)
    only_jobs_list = [x.strip() for x in args.only_jobs.split(",") if x.strip()] if args.only_jobs else None

    if args.mode == "smoke":
        render_thumbnails(
            raw_meshes,
            metas,
            all_scene_objs,
            cam,
            thumb_dir,
            only_ids=["P01A_BASE_TECH_piece1of3", "P07_SERVO_SHELF", "SUP10_DOOR_MORTISE_HINGE"],
            skip_existing=args.skip_existing,
        )
        smoke_jobs = [
            "cover_hero",
            "step_01_main",
            "step_01_before",
            "step_01_closeup",
            "step_42_main",
            "step_48_main",
            "step_52_section",
            "step_53_open90",
        ]
        proj = render_step_views(
            spec,
            metas,
            instances_by_key,
            subkeys_map,
            modules_by_id,
            wire_objs_by_group,
            base_matrices,
            cam,
            renders_dir,
            only_jobs=smoke_jobs,
            skip_existing=args.skip_existing,
        )
        existing_proj.update(proj)
    elif args.mode == "thumbnails":
        render_thumbnails(
            raw_meshes, metas, all_scene_objs, cam, thumb_dir, skip_existing=args.skip_existing
        )
    elif args.mode == "steps":
        proj = render_step_views(
            spec,
            metas,
            instances_by_key,
            subkeys_map,
            modules_by_id,
            wire_objs_by_group,
            base_matrices,
            cam,
            renders_dir,
            only_jobs=only_jobs_list,
            shard=shard_tuple,
            skip_existing=args.skip_existing,
        )
        existing_proj.update(proj)
    elif args.mode == "all":
        render_thumbnails(
            raw_meshes, metas, all_scene_objs, cam, thumb_dir, skip_existing=args.skip_existing
        )
        proj = render_step_views(
            spec,
            metas,
            instances_by_key,
            subkeys_map,
            modules_by_id,
            wire_objs_by_group,
            base_matrices,
            cam,
            renders_dir,
            only_jobs=only_jobs_list,
            shard=shard_tuple,
            skip_existing=args.skip_existing,
        )
        existing_proj.update(proj)

    proj_path.write_text(json.dumps(existing_proj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] Mode={args.mode} shard={args.shard or 'all'} finished in {time.time() - t_start:.2f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
