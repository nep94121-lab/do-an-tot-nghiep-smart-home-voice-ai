"""Blender 5.2 (bpy) Open-Cutaway Smart Home 3D Tabletop Model Builder — Demo 2 (SMALL24 / FINAL25).

Builds the official Demo 2 ultra-compact solid 3D-printed house (280x217 mm flat base, 0 feet,
0 garden box / water tank, 268x100x135 mm solid 3.0 mm house, packed tech base with PCB Hub DIY v3.1
+ D4 STS/R11 on SUP06, dual relay caddy SUP07, pump cradle SUP15B, LM393 floor tray SUP14B,
vertical YL-69 clip SUP19, PAM8403 tray SUP08, single-piece P15 fascia, 1:1 coaxial SG90 door at
pivot (73.0, 120.5)) synchronized 100% with:
  - `hardware/in 3 d/scripts/small2_demo_spec.py` (Demo 2 dimensional & hardware SSOT)
  - `hardware/component_dimensions_ssot.py` (canonical 26-item datasheet SSOT; NodeMCU v2 Amica 48.26x25.40 mm)
  - `hardware/kicad/smarthome_hub/3d/smarthome_hub.glb` (v3.1: 53 footprints / 49 soldered incl. C8/C9, R11 220R & D4 Red 5mm status LED)
  - `hardware/wire_lengths.json` (all 40 Demo 2 routed 3D wire polylines `smooth_waypoints_house_mm`, 4.00..25.26 cm, total 568.50 cm)

Coordinate contract (matches `scripts/compute_wire_lengths.py` `house_mm_to_three_mm` & `waypoints_threejs` to 0.00 mm):
  - House world mm (`small2_demo_spec.py`): X in [0..280], Y in [0..217], Z in [-3..135]
  - Three.js / glTF tabletop mm:            tx = hx - 140.0, ty = hz, tz = 108.5 - hy
  - glTF meters (`scale_mm_to_gltf`):       0.025 (25x tabletop scale, +Y up)
  - Blender world units (+Z up):            (tx * 0.025, -tz * 0.025, ty * 0.025)

Also supports `--annotate-demo2` mode under system Python (with Pillow) to composite crisp
Vietnamese callouts onto the Blender renders and stitch the 6 macro debossed STL closeups.
"""

from __future__ import annotations

import json
import math
import pathlib
import sys
from typing import Any

try:
    import bpy
    import bmesh
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Euler, Vector
    HAS_BPY = True
except ImportError:
    bpy = None  # type: ignore[assignment]
    bmesh = None  # type: ignore[assignment]
    world_to_camera_view = None  # type: ignore[assignment]
    Euler = None  # type: ignore[assignment]
    Vector = None  # type: ignore[assignment]
    HAS_BPY = False

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
MICA_DIR = REPO_ROOT / "hardware" / "mica"
if str(MICA_DIR) not in sys.path:
    sys.path.insert(0, str(MICA_DIR))
PRINT3D_SCRIPTS = REPO_ROOT / "hardware" / "in 3 d" / "scripts"
if str(PRINT3D_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PRINT3D_SCRIPTS))

from hardware.component_dimensions_ssot import COMPONENT_DIM_MAP, SG90_MECHANICAL_SPECS  # noqa: E402
from hardware.wiring_contract import HUB_CONNECTOR_MAP, HUB_CONNECTORS  # noqa: E402
import lightweight_policy as lw_policy  # noqa: E402
import small2_demo_spec as s2  # noqa: E402

KICAD_PCB_GLB = REPO_ROOT / "hardware" / "kicad" / "smarthome_hub" / "3d" / "smarthome_hub.glb"
WIRE_LENGTHS_JSON = REPO_ROOT / "hardware" / "wire_lengths.json"
OUT_BLEND = REPO_ROOT / "hardware" / "blender" / "smarthome_open_house.blend"
OUT_SPEC = REPO_ROOT / "hardware" / "blender" / "SCENE_SPEC.json"
OUT_GLB = REPO_ROOT / "web" / "models" / "smarthome_villa.glb"

DEFAULT_DEMO2_STL_DIR = pathlib.Path.home() / "datn-wt" / "agyfinal25_20261201" / "_demo2_numbered" / "parts"
DEFAULT_CLEAN_PNG = REPO_ROOT / "docs" / "bao_cao" / "assets" / "diagrams" / "house_3d_assembled_clean.png"
DEFAULT_CUTAWAY_PNG = REPO_ROOT / "docs" / "bao_cao" / "assets" / "demo" / "blender_cutaway_14modules.png"
DEFAULT_OVERVIEW_BANNER_PNG = REPO_ROOT / "docs" / "bao_cao" / "assets" / "demo" / "in3d_assembled_house.png"
DEFAULT_ENGRAVED_PNG = pathlib.Path.home() / "datn-wt" / "agyfinal25_20261201" / "screens" / "engraved_samples.png"

# Uniform display scale: 1 physical mm = 0.025 glTF units (25x tabletop scale).
SCENE_SCALE = 25.0
MM = 0.001 * SCENE_SCALE  # 0.025 units per mm

# Exact Demo 2 house_mm -> Three.js mm transform (synchronized with scripts/compute_wire_lengths.py)
HOUSE_TO_THREE_OFFSET_X = -140.0
HOUSE_TO_THREE_OFFSET_Y_INV = 108.5

D = s2.DEMO2_DIMS
HW_MAP = {h.part_id: h for h in s2.build_small2_demo_hardware_parts()}

PCB_W_MM = float(COMPONENT_DIM_MAP["hub_pcb"].dims_mm[0])  # 100.0
PCB_H_MM = float(COMPONENT_DIM_MAP["hub_pcb"].dims_mm[1])  # 80.0
_PCB_HOUSE = HW_MAP["HW_PCB"].center_xyz  # (94.0, 54.5, 10.8)


def house_to_three_mm(hx: float, hy: float, hz: float) -> tuple[float, float, float]:
    """Convert small2_demo_spec.py house world mm (X right, Y rear, Z up) to Three.js mm (X right, Y up, Z front)."""
    return (hx + HOUSE_TO_THREE_OFFSET_X, hz, HOUSE_TO_THREE_OFFSET_Y_INV - hy)


PCB_CX_MM, _PCB_CY_MM, PCB_CZ_MM = house_to_three_mm(_PCB_HOUSE[0], _PCB_HOUSE[1], _PCB_HOUSE[2])
PCB_BOT_Y_MM = float(D["PCB_Z0"])  # 10.0 mm directly on SUP06 over P01A (no P16 plate)

# Exact U1/U2 2x15 female socket center offset relative to 100x80 mm PCB center (bx=48.43, by=41.22):
NODEMCU_DX_MM = -1.57
NODEMCU_DZ_MM = -1.22

# 7 top-side 22AWG insulated wire jumpers (JP1..JP7) from hardware/kicad/smarthome_hub/build_diy_hub.py
DIY_TOP_JUMPERS: tuple[tuple[str, tuple[float, float], tuple[float, float], str], ...] = (
    ("JP1", (43.00, 33.70), (55.70, 33.70), "w_orange"),
    ("JP2", (40.50, 18.00), (22.72, 18.00), "w_orange"),
    ("JP3", (76.00, 33.30), (76.00, 25.68), "w_orange"),
    ("JP4", (36.50, 60.00), (72.06, 60.00), "w_red"),
    ("JP5", (85.50, 64.28), (85.50, 51.58), "w_red"),
    ("JP6", (85.50, 47.00), (85.50, 26.68), "w_red"),
    ("JP7", (85.50, 12.70), (60.10, 12.70), "w_red"),
)


def to_bpos_mm(tx_mm: float, ty_mm: float, tz_mm: float) -> Any:
    """Convert Three.js coords in mm (X right, Y up, Z front) to Blender world units (X, -Z, Y)."""
    return Vector((tx_mm * MM, -tz_mm * MM, ty_mm * MM))


def to_bsize_mm(sx_mm: float, sy_mm: float, sz_mm: float) -> tuple[float, float, float]:
    """Convert Three.js dimensions in mm (W_x, H_y, D_z) to Blender (X, Y_depth, Z_up)."""
    return (sx_mm * MM, sz_mm * MM, sy_mm * MM)


def hex_to_linear_rgba(hex_str: str) -> tuple[float, float, float, float]:
    """Convert #RRGGBB hex string to Blender linear RGBA tuple."""
    h = hex_str.lstrip("#")
    if len(h) != 6:
        return (0.5, 0.5, 0.5, 1.0)
    vals = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255.0
        lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        vals.append(lin)
    return (vals[0], vals[1], vals[2], 1.0)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene.world is None:
        bpy.context.scene.world = bpy.data.worlds.new("StudioWorld")


def make_mat(
    name: str,
    rgba: tuple[float, float, float, float],
    roughness: float = 0.48,
    metallic: float = 0.0,
    emission: tuple[float, float, float] | None = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
) -> Any:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if alpha < 1.0:
            bsdf.inputs["Alpha"].default_value = alpha
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
        if emission and emission_strength > 0.0:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_group(name: str, tx_mm: float, ty_mm: float, tz_mm: float, parent=None) -> Any:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 6.0 * MM
    bpy.context.collection.objects.link(empty)
    if parent is not None:
        empty.parent = parent
        empty.location = Vector((tx_mm * MM, -tz_mm * MM, ty_mm * MM))
    else:
        empty.location = to_bpos_mm(tx_mm, ty_mm, tz_mm)
    return empty


def add_box(
    name: str,
    tx_mm: float,
    ty_mm: float,
    tz_mm: float,
    sx_mm: float,
    sy_mm: float,
    sz_mm: float,
    mat: Any,
    parent=None,
    bevel_mm: float = 0.0,
    rot_three_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Any:
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bx, by, bz = to_bsize_mm(sx_mm, sy_mm, sz_mm)
    bmesh.ops.scale(bm, vec=(bx, by, bz), verts=bm.verts)
    if bevel_mm > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_mm * MM,
            segments=2,
            affect="EDGES",
            clamp_overlap=True,
        )
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
        obj.location = Vector((tx_mm * MM, -tz_mm * MM, ty_mm * MM))
    else:
        obj.location = to_bpos_mm(tx_mm, ty_mm, tz_mm)
    if any(abs(a) > 1e-6 for a in rot_three_deg):
        rx, ry, rz = [math.radians(a) for a in rot_three_deg]
        obj.rotation_euler = Euler((rx, -rz, ry), "XYZ")
    return obj


def add_box_house(
    name: str,
    hx0: float,
    hx1: float,
    hy0: float,
    hy1: float,
    hz0: float,
    hz1: float,
    mat: Any,
    parent=None,
    bevel_mm: float = 0.0,
) -> Any:
    """Create a box directly from Demo 2 house world mm bounds [hx0..hx1, hy0..hy1, hz0..hz1]."""
    cx, cy, cz = house_to_three_mm(0.5 * (hx0 + hx1), 0.5 * (hy0 + hy1), 0.5 * (hz0 + hz1))
    return add_box(name, cx, cy, cz, abs(hx1 - hx0), abs(hz1 - hz0), abs(hy1 - hy0), mat, parent=parent, bevel_mm=bevel_mm)


def add_cyl(
    name: str,
    tx_mm: float,
    ty_mm: float,
    tz_mm: float,
    radius_mm: float,
    height_mm: float,
    mat: Any,
    parent=None,
    axis: str = "Y",
    segs: int = 20,
) -> Any:
    """Create a cylinder oriented along Three.js axis ('X', 'Y'=vertical, 'Z'=front-back)."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=radius_mm * MM,
        radius2=radius_mm * MM,
        depth=height_mm * MM,
    )
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
        obj.location = Vector((tx_mm * MM, -tz_mm * MM, ty_mm * MM))
    else:
        obj.location = to_bpos_mm(tx_mm, ty_mm, tz_mm)
    if axis == "X":
        obj.rotation_euler = Euler((0.0, math.pi / 2.0, 0.0), "XYZ")
    elif axis == "Z":
        obj.rotation_euler = Euler((math.pi / 2.0, 0.0, 0.0), "XYZ")
    return obj


def add_sphere(
    name: str,
    tx_mm: float,
    ty_mm: float,
    tz_mm: float,
    radius_mm: float,
    mat: Any,
    parent=None,
    scale_xyz: tuple[float, float, float] = (1.0, 1.0, 1.0),
    segs: int = 16,
) -> Any:
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=12, radius=radius_mm * MM)
    if scale_xyz != (1.0, 1.0, 1.0):
        bmesh.ops.scale(bm, vec=(scale_xyz[0], scale_xyz[2], scale_xyz[1]), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
        obj.location = Vector((tx_mm * MM, -tz_mm * MM, ty_mm * MM))
    else:
        obj.location = to_bpos_mm(tx_mm, ty_mm, tz_mm)
    return obj


def add_tube(
    name: str,
    pts_three_mm: list[tuple[float, float, float]],
    radius_mm: float,
    mat: Any,
    parent=None,
    res: int = 4,
    bevel_res: int = 2,
) -> Any:
    """Create a smooth 3D tubular cable or silicone water tube through Three.js mm waypoints."""
    curve_data = bpy.data.curves.new(name + "_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = res
    curve_data.bevel_depth = radius_mm * MM
    curve_data.bevel_resolution = bevel_res
    curve_data.fill_mode = "FULL"
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("POLY")
    spline.points.add(len(pts_three_mm) - 1)
    for idx, (x, y, z) in enumerate(pts_three_mm):
        bv = to_bpos_mm(x, y, z)
        spline.points[idx].co = (bv.x, bv.y, bv.z, 1.0)

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def convert_curves_to_meshes() -> None:
    """Convert all CURVE wire/tube objects to clean low-poly MESH before GLB export."""
    bpy.ops.object.select_all(action="DESELECT")
    curves = [o for o in bpy.data.objects if o.type == "CURVE"]
    for obj in curves:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.convert(target="MESH")
        obj.select_set(False)


# ==============================================================================
# MATERIALS PALETTE
# ==============================================================================
def build_materials() -> dict[str, Any]:
    return {
        # Demo 2 Solid 3.0 mm Open-Cutaway Architectural Materials
        "plinth":      make_mat("BaseP01A_P01B",     (0.14, 0.19, 0.27, 1.0), roughness=0.42, metallic=0.10),
        "plinth_seam": make_mat("BaseSeamDovetail",  (0.24, 0.34, 0.48, 1.0), roughness=0.38, metallic=0.18),
        "tech_deck":   make_mat("TechBayDeck",       (0.17, 0.22, 0.30, 1.0), roughness=0.44, metallic=0.08),
        "oak_floor":   make_mat("OakFloorLiving",    (0.56, 0.39, 0.23, 1.0), roughness=0.40),
        "walnut_flr":  make_mat("WalnutFloorBed",    (0.38, 0.25, 0.16, 1.0), roughness=0.42),
        "wall_cream":  make_mat("WallSolidPLA",      (0.92, 0.91, 0.88, 1.0), roughness=0.58),
        "wall_trim":   make_mat("WallCharcoalCap",   (0.16, 0.20, 0.27, 1.0), roughness=0.40, metallic=0.18),
        "door_wood":   make_mat("MainDoorOak",       (0.45, 0.26, 0.13, 1.0), roughness=0.38),
        "glass":       make_mat("ClearGlass",        (0.68, 0.88, 0.98, 0.30), roughness=0.06, metallic=0.08, alpha=0.30),
        "water_tube":  make_mat("SiliconeTube",      (0.68, 0.90, 0.99, 0.68), roughness=0.16, alpha=0.68),

        # Demo 2 Color-Coded Screwless 3D-Printed Carriers & Clips
        "pla_mount":   make_mat("PLA_SnapMount",     (0.48, 0.64, 0.78, 1.0), roughness=0.40, metallic=0.04),
        "pla_pcb":     make_mat("PLA_SUP06_Carrier", (0.20, 0.50, 0.56, 1.0), roughness=0.40, metallic=0.05),
        "pla_rly":     make_mat("PLA_SUP07_Dual",    (0.24, 0.44, 0.76, 1.0), roughness=0.40, metallic=0.05),
        "pla_pump":    make_mat("PLA_SUP15B_Cradle", (0.14, 0.58, 0.72, 1.0), roughness=0.38, metallic=0.05),
        "pla_soil":    make_mat("PLA_SUP19_Clip",    (0.18, 0.62, 0.42, 1.0), roughness=0.40, metallic=0.04),
        "pla_coupler": make_mat("PLA_HornCoupler",   (0.92, 0.44, 0.10, 1.0), roughness=0.35, metallic=0.05),
        "pla_clip":    make_mat("PLA_WallClipAmber", (0.86, 0.58, 0.14, 1.0), roughness=0.38, metallic=0.05),

        # Real electronic component materials
        "pcb_black":   make_mat("PCB_NodeMCU_Blk",   (0.06, 0.07, 0.09, 1.0), roughness=0.36, metallic=0.08),
        "pcb_blue":    make_mat("PCB_Module_Blue",   (0.05, 0.24, 0.68, 1.0), roughness=0.35, metallic=0.05),
        "pcb_red":     make_mat("PCB_Module_Red",    (0.72, 0.08, 0.09, 1.0), roughness=0.35, metallic=0.05),
        "pcb_green":   make_mat("PCB_PAM8403_Grn",   (0.06, 0.44, 0.18, 1.0), roughness=0.35, metallic=0.05),
        "relay_cube":  make_mat("SongleRelayBlue",   (0.08, 0.45, 0.85, 1.0), roughness=0.32),
        "term_blue":   make_mat("ScrewTermBlue",     (0.09, 0.36, 0.72, 1.0), roughness=0.38),
        "sg90_blue":   make_mat("ServoSG90Blue",     (0.10, 0.42, 0.88, 0.88), roughness=0.25, alpha=0.88),
        "sg90_label":  make_mat("ServoSG90Sticker",  (0.92, 0.76, 0.12, 1.0), roughness=0.40),
        "dht_blue":    make_mat("DHT11HousingBlue",  (0.12, 0.56, 0.90, 1.0), roughness=0.36),
        "pump_white":  make_mat("PumpWhitePlastic",  (0.94, 0.95, 0.96, 1.0), roughness=0.34),
        "plastic_blk": make_mat("PlasticBlack",      (0.05, 0.05, 0.06, 1.0), roughness=0.42),
        "plastic_wht": make_mat("PlasticWhite",      (0.92, 0.93, 0.94, 1.0), roughness=0.35),
        "silver_mtl":  make_mat("BrushedSilver",     (0.80, 0.82, 0.85, 1.0), roughness=0.22, metallic=0.92),
        "brass":       make_mat("MachinedBrass",     (0.85, 0.67, 0.24, 1.0), roughness=0.24, metallic=0.90),
        "copper":      make_mat("GoldPinHeader",     (0.90, 0.72, 0.22, 1.0), roughness=0.20, metallic=0.95),
        "ic_black":    make_mat("IC_EpoxyBlack",     (0.07, 0.07, 0.08, 1.0), roughness=0.32),
        "pot_blue":    make_mat("TrimmerPotBlue",    (0.10, 0.38, 0.82, 1.0), roughness=0.38),
        "mic_felt":    make_mat("ElectretFelt",      (0.06, 0.06, 0.07, 1.0), roughness=0.92),
        "plug_yellow": make_mat("DCPlugYellowTip",   (0.95, 0.78, 0.06, 1.0), roughness=0.32),
        "led_lr":      make_mat("LED_LivingWarm",    (1.00, 0.92, 0.65, 1.0), roughness=0.12, emission=(1.0, 0.88, 0.48), emission_strength=6.5),
        "led_br":      make_mat("LED_BedroomWarm",   (1.00, 0.84, 0.48, 1.0), roughness=0.12, emission=(1.0, 0.76, 0.32), emission_strength=5.8),
        "led_lr_halo": make_mat("LED_LivingHalo",    (1.00, 0.90, 0.55, 0.24), roughness=0.10, emission=(1.0, 0.86, 0.42), emission_strength=3.5, alpha=0.24),
        "led_br_halo": make_mat("LED_BedroomHalo",   (1.00, 0.78, 0.40, 0.24), roughness=0.10, emission=(1.0, 0.74, 0.30), emission_strength=3.2, alpha=0.24),
        "led_red":     make_mat("LED_StatusRed",     (0.95, 0.14, 0.12, 1.0), roughness=0.18, emission=(0.95, 0.12, 0.10), emission_strength=1.4),
        "led_d4_halo": make_mat("LED_StatusD4Halo",  (1.00, 0.14, 0.12, 0.18), roughness=0.10, emission=(1.00, 0.12, 0.10), emission_strength=2.6, alpha=0.18),
        "led_grn":     make_mat("LED_StatusGreen",   (0.12, 0.88, 0.28, 1.0), roughness=0.18, emission=(0.12, 0.88, 0.28), emission_strength=1.8),
        "jumper_yel":  make_mat("JumperYellow",      (0.95, 0.76, 0.04, 1.0), roughness=0.34),
        "callout_j1":  make_mat("Callout_J1_In",     (0.95, 0.16, 0.14, 1.0), roughness=0.28, emission=(0.95, 0.20, 0.12), emission_strength=1.2),
        "callout_j2":  make_mat("Callout_J2_Pump",   (0.06, 0.74, 0.92, 1.0), roughness=0.28, emission=(0.06, 0.74, 0.92), emission_strength=1.0),
        "callout_sw":  make_mat("Callout_RelaySw",   (0.96, 0.68, 0.08, 1.0), roughness=0.28, emission=(0.96, 0.68, 0.08), emission_strength=1.0),
        "callout_amp": make_mat("Callout_AmpOut",    (0.14, 0.84, 0.42, 1.0), roughness=0.28, emission=(0.14, 0.84, 0.42), emission_strength=1.0),

        # Top-side PCB jumper wire materials
        "w_red":       make_mat("WireRed_5V",        (0.86, 0.12, 0.12, 1.0), roughness=0.38),
        "w_orange":    make_mat("WireOrange_Sig",    (0.95, 0.46, 0.08, 1.0), roughness=0.38),
    }


# ==============================================================================
# 1. DEMO 2 SOLID 3.0 MM OPEN-CUTAWAY HOUSE (280x217 mm FLAT BASE, 0 FEET, 0 GARDEN BOX)
# ==============================================================================
def build_open_cutaway_house(mats: dict[str, Any]) -> tuple[Any, int]:
    arch = make_group("OpenCutawayHouse", 0.0, 0.0, 0.0)

    BASE_L = D["BASE_L"]   # 280.0
    BASE_W = D["BASE_W"]   # 217.0
    Y_SEAM = D["Y_SEAM"]   # 103.0
    X_L, X_M, X_R = D["X_L"], D["X_M"], D["X_R"]  # 6, 196, 274
    Y_F, Y_B = D["Y_F"], D["Y_B"]                  # 111, 211
    WALL_H = D["WALL_H"]   # 135.0
    CUT_H = D["CUT_H"]     # 34.0
    TX_0, TX_L, TY_F = D["TX_0"], D["TX_L"], D["TY_F"]  # 4, 206, 3
    dx, dy = D["DOOR_SHIFT_X"], D["DOOR_SHIFT_Y"]       # -4.0, -81.0

    # Flat 3.0 mm solid rectangular base (Z = -3.0..0.0, 100% flat bottom, 0 feet, 0 P17 joiner)
    add_box_house("P01A_BaseTech",  0.0, BASE_L, 0.0, Y_SEAM - 0.125, -3.0, 0.0, mats["plinth"], parent=arch, bevel_mm=0.35)
    add_box_house("P01B_BaseHouse", 0.0, BASE_L, Y_SEAM + 0.125, BASE_W, -3.0, 0.0, mats["plinth"], parent=arch, bevel_mm=0.35)
    # 3 coplanar flat dovetail keys along Y_SEAM = 103.0 (X = 24, 110, 237)
    for idx, xc in enumerate(s2.Y_SEAM_DOVETAIL_XS, 1):
        add_box_house(f"BaseSeam_Dovetail_{idx}", xc - 4.0, xc + 4.0, Y_SEAM - 4.0, Y_SEAM + 0.3, -2.95, 0.05, mats["plinth_seam"], parent=arch)

    # Room floor finishes & packed Tech Bay mat (flush on Z=0)
    add_box_house("LivingRoomFloor", X_L + 3.0, X_M - 1.5, Y_F + 3.0, Y_B - 3.0, 0.0, 0.8, mats["oak_floor"], parent=arch)
    add_box_house("BedroomFloor",    X_M + 1.5, X_R - 3.0, Y_F + 3.0, Y_B - 3.0, 0.0, 0.8, mats["walnut_flr"], parent=arch)
    add_box_house("TechBayDeck",     4.0, BASE_L - 4.0, 3.0, Y_SEAM - 0.5, 0.0, 0.35, mats["tech_deck"], parent=arch)

    # ------------------------------------------------------------------
    # Packed Tech Bay 3D-Printed Screwless Carriers directly on P01A (Z = 0)
    # ------------------------------------------------------------------
    # SUP06_HUB_PCB_SNAP_CARRIER (104x84 mm directly on P01A via 4x SUP05B, PCB bottom at Z=10.0)
    pcb_x, pcb_y = D["PCB_X"], D["PCB_Y"]
    add_box_house("SUP06_BaseFrame_F", pcb_x - 52.0, pcb_x + 52.0, pcb_y - 42.0, pcb_y - 31.0, 0.0, 3.0, mats["pla_pcb"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP06_BaseFrame_B", pcb_x - 52.0, pcb_x + 52.0, pcb_y + 31.0, pcb_y + 42.0, 0.0, 3.0, mats["pla_pcb"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP06_BaseFrame_L", pcb_x - 52.0, pcb_x - 41.0, pcb_y - 31.0, pcb_y + 31.0, 0.0, 3.0, mats["pla_pcb"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP06_BaseFrame_R", pcb_x + 41.0, pcb_x + 52.0, pcb_y - 31.0, pcb_y + 31.0, 0.0, 3.0, mats["pla_pcb"], parent=arch, bevel_mm=0.25)
    for idx, (sx, sy) in enumerate([(-45.0, -35.0), (45.0, -35.0), (-45.0, 35.0), (45.0, 35.0)], 1):
        tx, ty, tz = house_to_three_mm(pcb_x + sx, pcb_y + sy, 6.5)
        add_cyl(f"SUP06_Post_{idx}", tx, ty, tz, 3.2, 7.0, mats["pla_pcb"], parent=arch, segs=14)
        add_cyl(f"SUP06_SnapPin_{idx}", tx, 11.4, tz, 1.45, 3.0, mats["pla_pcb"], parent=arch, segs=12)

    # SUP07_DUAL_RELAY_CADDY (54.4 x 58.8 x 11.4 mm, 2.0 mm central insulating divider)
    rx, ry = D["DUAL_RLY_X"], D["DUAL_RLY_Y"]
    add_box_house("SUP07_DualBase",    rx - 27.2, rx + 27.2, ry - 29.4, ry + 29.4, 0.0, 2.4, mats["pla_rly"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP07_WallFront",   rx - 27.2, rx + 27.2, ry - 29.4, ry - 27.4, 2.4, 11.4, mats["pla_rly"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP07_WallBack",    rx - 27.2, rx + 27.2, ry + 27.4, ry + 29.4, 2.4, 11.4, mats["pla_rly"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP07_CenterDiv",   rx - 27.2, rx + 27.2, ry - 1.0,  ry + 1.0,  2.4, 11.4, mats["pla_rly"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP07_WallLeft",    rx - 27.2, rx - 25.2, ry - 27.4, ry + 27.4, 2.4, 8.2,  mats["pla_rly"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP07_WallRight",   rx + 25.2, rx + 27.2, ry - 27.4, ry + 27.4, 2.4, 8.2,  mats["pla_rly"], parent=arch, bevel_mm=0.2)
    for r_idx, rcy in enumerate([D["RLY1_Y"], D["RLY2_Y"]], 1):
        for k, (ox, oy) in enumerate([(-22.25, -10.25), (22.25, -10.25), (-22.25, 10.25), (22.25, 10.25)], 1):
            tx, ty, tz = house_to_three_mm(rx + ox, rcy + oy, 5.2)
            add_cyl(f"SUP07_Bay{r_idx}_Post_{k}", tx, ty, tz, 2.1, 5.6, mats["pla_rly"], parent=arch, segs=10)

    # SUP08_PAM8403_SNAP_TRAY (36.0 x 24.0 x 6.0 mm centered at PAM_X, PAM_Y)
    px, py = D["PAM_X"], D["PAM_Y"]
    add_box_house("SUP08_PAM_Base",   px - 18.0, px + 18.0, py - 12.0, py + 12.0, 0.0, 4.8, mats["pla_mount"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP08_PAM_RimF",   px - 18.0, px + 18.0, py - 12.0, py - 9.5,  4.8, 7.2, mats["pla_mount"], parent=arch, bevel_mm=0.15)
    add_box_house("SUP08_PAM_RimB",   px - 18.0, px + 18.0, py + 9.5,  py + 12.0, 4.8, 7.2, mats["pla_mount"], parent=arch, bevel_mm=0.15)

    # SUP14B_LM393_BASE_TRAY (36.4 x 18.4 x 10.0 mm centered at LM393_X, LM393_Y)
    lmx, lmy = D["LM393_X"], D["LM393_Y"]
    add_box_house("SUP14B_Base",      lmx - 18.2, lmx + 18.2, lmy - 9.2, lmy + 9.2, 0.0, 4.8, mats["pla_rly"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP14B_WallF",     lmx - 18.2, lmx + 18.2, lmy - 9.2, lmy - 7.2, 4.8, 10.0, mats["pla_rly"], parent=arch, bevel_mm=0.15)
    add_box_house("SUP14B_WallB",     lmx - 18.2, lmx + 18.2, lmy + 7.2, lmy + 9.2, 4.8, 10.0, mats["pla_rly"], parent=arch, bevel_mm=0.15)

    # SUP15B_PUMP_CRADLE (51.0 x 30.0 x 22.0 mm, Dia 10 mm tube slot +X, wire notch -X)
    pmx, pmy = D["PUMP_X"], D["PUMP_Y"]
    add_box_house("SUP15B_Base",      pmx - 25.5, pmx + 25.5, pmy - 15.0, pmy + 15.0, 0.0, 4.8, mats["pla_pump"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP15B_WallF",     pmx - 25.5, pmx + 25.5, pmy - 15.0, pmy - 12.3, 4.8, 22.0, mats["pla_pump"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP15B_WallB",     pmx - 25.5, pmx + 25.5, pmy + 12.3, pmy + 15.0, 4.8, 22.0, mats["pla_pump"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP15B_EndL_Bot",  pmx - 25.5, pmx - 22.8, pmy - 12.3, pmy + 12.3, 4.8, 10.0, mats["pla_pump"], parent=arch, bevel_mm=0.15)
    add_box_house("SUP15B_EndL_F",    pmx - 25.5, pmx - 22.8, pmy - 12.3, pmy - 4.0, 10.0, 22.0, mats["pla_pump"], parent=arch, bevel_mm=0.15)
    add_box_house("SUP15B_EndL_B",    pmx - 25.5, pmx - 22.8, pmy + 4.0,  pmy + 12.3, 10.0, 22.0, mats["pla_pump"], parent=arch, bevel_mm=0.15)
    add_box_house("SUP15B_EndR_Bot",  pmx + 22.8, pmx + 25.5, pmy - 12.3, pmy + 12.3, 4.8, 11.0, mats["pla_pump"], parent=arch, bevel_mm=0.15)
    add_box_house("SUP15B_EndR_F",    pmx + 22.8, pmx + 25.5, pmy - 12.3, pmy - 5.2, 11.0, 22.0, mats["pla_pump"], parent=arch, bevel_mm=0.15)
    add_box_house("SUP15B_EndR_B",    pmx + 22.8, pmx + 25.5, pmy + 5.2,  pmy + 12.3, 11.0, 22.0, mats["pla_pump"], parent=arch, bevel_mm=0.15)

    # SUP19_SOIL_PROBE_CLIP (12.0 x 26.0 x 18.0 mm vertical clip for YL-69)
    slx, sly = D["SOIL_X"], D["SOIL_Y"]
    add_box_house("SUP19_Base",       slx - 6.0, slx + 6.0, sly - 13.0, sly + 13.0, 0.0, 5.0, mats["pla_soil"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP19_CheekL",     slx - 6.0, slx - 1.75, sly - 13.0, sly + 13.0, 5.0, 18.0, mats["pla_soil"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP19_CheekR",     slx + 1.75, slx + 6.0, sly - 13.0, sly + 13.0, 5.0, 18.0, mats["pla_soil"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP19_EndF",       slx - 1.75, slx + 1.75, sly - 13.0, sly - 11.0, 5.0, 18.0, mats["pla_soil"], parent=arch)
    add_box_house("SUP19_EndB",       slx - 1.75, slx + 1.75, sly + 11.0, sly + 13.0, 5.0, 18.0, mats["pla_soil"], parent=arch)

    # ------------------------------------------------------------------
    # SOLID 3.0 MM HOUSE WALLS (268 x 100 x 135 mm, 0 honeycomb cutouts!)
    # ------------------------------------------------------------------
    # P02_WALL_BACK: X=[6..274], Y=[208..211], Z=[0..135], Bedroom window X=[212..258], Z=[44..92]
    add_box_house("BackWallLiving",   X_L,   212.0, Y_B - 3.0, Y_B,   0.0, WALL_H, mats["wall_cream"], parent=arch, bevel_mm=0.2)
    add_box_house("BackWallBedBot",   212.0, 258.0, Y_B - 3.0, Y_B,   0.0,   44.0, mats["wall_cream"], parent=arch, bevel_mm=0.2)
    add_box_house("BackWallBedTop",   212.0, 258.0, Y_B - 3.0, Y_B,  92.0, WALL_H, mats["wall_cream"], parent=arch, bevel_mm=0.2)
    add_box_house("BackWallBedRight", 258.0,   X_R, Y_B - 3.0, Y_B,   0.0, WALL_H, mats["wall_cream"], parent=arch, bevel_mm=0.2)
    add_box_house("BedWindowGlass",   212.0, 258.0, Y_B - 2.4, Y_B - 0.6, 44.0, 92.0, mats["glass"], parent=arch)
    add_box_house("BedWindowFrmTop",  210.5, 259.5, Y_B - 3.4, Y_B + 0.4, 91.5, 94.0, mats["wall_trim"], parent=arch)
    add_box_house("BedWindowFrmBot",  210.5, 259.5, Y_B - 3.4, Y_B + 0.4, 42.0, 44.5, mats["wall_trim"], parent=arch)
    add_box_house("BackWallCap",      X_L,     X_R, Y_B - 3.4, Y_B + 0.4, WALL_H, WALL_H + 2.0, mats["wall_trim"], parent=arch)

    # P03_WALL_LEFT: X=[6..9], Y=[111..211], cutaway step at Y = 111 + 40 = 151.0
    add_box_house("LeftWallBack",     X_L, X_L + 3.0, 151.0, Y_B - 3.0, 0.0, WALL_H, mats["wall_cream"], parent=arch, bevel_mm=0.2)
    add_box_house("LeftWallFrontLow", X_L, X_L + 3.0, Y_F + 3.0, 151.0, 0.0,  CUT_H, mats["wall_cream"], parent=arch, bevel_mm=0.2)
    add_box_house("LeftWallCapBack",  X_L - 0.4, X_L + 3.4, 151.0, Y_B, WALL_H, WALL_H + 2.0, mats["wall_trim"], parent=arch)
    add_box_house("LeftWallCapFront", X_L - 0.4, X_L + 3.4, Y_F, 151.0, CUT_H,  CUT_H + 1.8,  mats["wall_trim"], parent=arch)

    # P04_WALL_RIGHT: X=[271..274], Y=[111..211], cutaway step at Y = 151.0
    add_box_house("RightWallBack",     X_R - 3.0, X_R, 151.0, Y_B - 3.0, 0.0, WALL_H, mats["wall_cream"], parent=arch, bevel_mm=0.2)
    add_box_house("RightWallFrontLow", X_R - 3.0, X_R, Y_F + 3.0, 151.0, 0.0,  CUT_H, mats["wall_cream"], parent=arch, bevel_mm=0.2)
    add_box_house("RightWallCapBack",  X_R - 3.4, X_R + 0.4, 151.0, Y_B, WALL_H, WALL_H + 2.0, mats["wall_trim"], parent=arch)
    add_box_house("RightWallCapFront", X_R - 3.4, X_R + 0.4, Y_F, 151.0, CUT_H,  CUT_H + 1.8,  mats["wall_trim"], parent=arch)

    # P06_WALL_MID: X=[194.5..197.5], Y=[114..208], doorway Y=[133..169] Z=[0..88], buzzer relief Y<133 Z>102
    add_box_house("MidWallFrontLower", X_M - 1.5, X_M + 1.5, Y_F + 3.0, 133.0,   0.0,  102.0, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("MidWallDoorHeader", X_M - 1.5, X_M + 1.5, 133.0,     169.0,  88.0, WALL_H, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("MidWallBack",       X_M - 1.5, X_M + 1.5, 169.0, Y_B - 3.0,   0.0, WALL_H, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("MidWallBackCap",    X_M - 1.9, X_M + 1.9, 133.0, Y_B - 3.0, WALL_H, WALL_H + 2.0, mats["wall_trim"], parent=arch)

    # P05_WALL_FRONT: X=[6..274], Y=[111..114] (1:1 DoorPortal X=[34..144], DoorOpening X=[72..132] Z=[0..104])
    add_box_house("FrontCutawayLeft",  X_L,    34.0, Y_F, Y_F + 3.0,   0.0,  CUT_H, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("FrontDoorPostL",    34.0,   72.0, Y_F, Y_F + 3.0,   0.0,  120.0, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("FrontDoorPostR",   132.0,  144.0, Y_F, Y_F + 3.0,   0.0,  120.0, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("FrontDoorHeader",   34.0,  144.0, Y_F, Y_F + 3.0, 104.0,  120.0, mats["wall_trim"],  parent=arch, bevel_mm=0.15)
    add_box_house("FrontKY037Ledge",  144.0,  184.0, Y_F, Y_F + 3.0,   0.0,   48.0, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("FrontCenterPillar",184.0,  208.0, Y_F, Y_F + 3.0,   0.0, WALL_H, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("FrontCenterCap",   183.6,  208.4, Y_F - 0.4, Y_F + 3.4, WALL_H, WALL_H + 2.0, mats["wall_trim"], parent=arch)
    add_box_house("FrontCutawayBed",  208.0,    X_R, Y_F, Y_F + 3.0,   0.0,  CUT_H, mats["wall_cream"], parent=arch, bevel_mm=0.15)
    add_box_house("FrontCutawayBedC", 208.0,    X_R, Y_F - 0.4, Y_F + 3.4, CUT_H,  CUT_H + 1.8, mats["wall_trim"], parent=arch)

    # Structural Corner & T Wall Clips (SUP01 x2, SUP01B x1, SUP02 x2, SUP03 x2)
    add_box_house("SUP01_RearLeft",   X_L - 2.0, X_L + 14.0, Y_B - 14.0, Y_B + 2.0, WALL_H - 10.0, WALL_H + 2.2, mats["pla_clip"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP01_RearRight",  X_R - 14.0, X_R + 2.0, Y_B - 14.0, Y_B + 2.0, WALL_H - 10.0, WALL_H + 2.2, mats["pla_clip"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP01B_MidTClip",  X_M - 10.0, X_M + 10.0, Y_B - 12.0, Y_B + 2.0, WALL_H - 10.0, WALL_H + 2.2, mats["pla_clip"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP02_FrontLeft",  X_L - 2.0, X_L + 12.0, Y_F - 2.0, Y_F + 12.0, CUT_H - 6.6, CUT_H + 2.0, mats["pla_clip"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP02_FrontRight", X_R - 12.0, X_R + 2.0, Y_F - 2.0, Y_F + 12.0, CUT_H - 6.6, CUT_H + 2.0, mats["pla_clip"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP03_SeamBack",   127.0, 153.0, Y_B - 5.3, Y_B + 2.3, WALL_H - 6.0, WALL_H + 2.2, mats["pla_clip"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP03_SeamFront",  209.0, 235.0, Y_F - 2.3, Y_F + 5.3, CUT_H - 6.0, CUT_H + 2.2, mats["pla_clip"], parent=arch, bevel_mm=0.2)

    # ------------------------------------------------------------------
    # 1:1 Coaxial Top-Jamb SG90 Door Hardware (rigidly shifted dx=-4, dy=-81 -> pivot (73.0, 120.5))
    # ------------------------------------------------------------------
    add_box_house("P07_ServoShelf_L",   47.0 + dx, 59.85 + dx, 195.125 + dy, 221.125 + dy, 108.5, 111.5, mats["wall_trim"], parent=arch, bevel_mm=0.2)
    add_box_house("P07_ServoShelf_R",   83.15 + dx, 96.0 + dx, 195.125 + dy, 221.125 + dy, 108.5, 111.5, mats["wall_trim"], parent=arch, bevel_mm=0.2)
    add_box_house("P07_ServoShelf_B",   59.85 + dx, 83.15 + dx, 207.85 + dy, 221.125 + dy, 108.5, 111.5, mats["wall_trim"], parent=arch, bevel_mm=0.2)
    add_box_house("P07_ServoShelf_Tab", 56.5 + dx, 86.5 + dx, 192.0 + dy, 195.15 + dy, 108.5, 111.5, mats["wall_trim"], parent=arch)

    # Integral non-stalling mechanical end-stop lugs on P07 underside (-2..+92 deg)
    add_box_house("P07_EndStop_Closed", 90.5 + dx, 94.5 + dx, 195.5 + dy, 198.7 + dy, 98.5, 108.5, mats["pla_coupler"], parent=arch, bevel_mm=0.2)
    add_box_house("P07_EndStop_Open",   70.3 + dx, 74.3 + dx, 212.0 + dy, 216.0 + dy, 98.5, 108.5, mats["pla_coupler"], parent=arch, bevel_mm=0.2)

    # SUP11_SG90_SNAP_SADDLE atop P07 (Z=111.5..115.2)
    add_box_house("SUP11_SG90_Saddle_L", 49.0 + dx, 59.7 + dx, 195.1 + dy, 207.9 + dy, 111.5, 115.2, mats["pla_mount"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP11_SG90_Saddle_R", 83.3 + dx, 93.0 + dx, 195.1 + dy, 207.9 + dy, 111.5, 115.2, mats["pla_mount"], parent=arch, bevel_mm=0.25)
    add_box_house("SUP11_SG90_Saddle_B", 49.0 + dx, 93.0 + dx, 207.9 + dy, 211.5 + dy, 111.5, 115.2, mats["pla_mount"], parent=arch, bevel_mm=0.25)

    # Cable_Servo_D1 grommet ring on P05 (X=44.0, Y=112.5, Z=110.0)
    gx, gy, gz = house_to_three_mm(44.0, Y_F + 1.5, 110.0)
    add_cyl("P05_CableServoGrommet", gx, gy, gz, 5.2, 3.6, mats["plastic_blk"], parent=arch, axis="Z", segs=20)

    # SUP10 fixed door-jamb hinge brackets on P05 at Z=18.0 and Z=78.0 -> coaxial pivot (73.0, 120.5)
    piv_x, piv_y = D["DOOR_PIVOT_X"], D["DOOR_PIVOT_Y"]
    for htag, hz in [("Bot", 18.0), ("Top", 78.0)]:
        add_box_house(f"SUP10_FixedArm_{htag}",  piv_x - 7.0, piv_x, Y_F + 3.0, piv_y, hz - 8.0, hz - 4.0, mats["pla_mount"], parent=arch, bevel_mm=0.2)
        add_box_house(f"SUP10_FixedArmU_{htag}", piv_x - 7.0, piv_x, Y_F + 3.0, piv_y, hz + 4.0, hz + 8.0, mats["pla_mount"], parent=arch, bevel_mm=0.2)
        kx, ky_l, kz = house_to_three_mm(piv_x, piv_y, hz - 6.0)
        add_cyl(f"SUP10_FixedKnuckleL_{htag}", kx, ky_l, kz, 2.8, 4.0, mats["pla_mount"], parent=arch, segs=16)
        add_cyl(f"SUP10_FixedKnuckleU_{htag}", kx, hz + 6.0, kz, 2.8, 4.0, mats["pla_mount"], parent=arch, segs=16)
        add_cyl(f"SUP10_HingePin_{htag}", kx, hz, kz, 1.35, 17.0, mats["silver_mtl"], parent=arch, segs=14)

    # SUP18_BUZZER_SNAP_COLLAR behind P05 CenterPillar (strictly inside P06 relief zone Y<133, Z>102)
    bz_z = D["BUZZER_Z"]  # 118.0
    add_box_house("SUP18_BuzzerSnapCollar_L", X_M - 7.0, X_M - 4.5, Y_F + 3.0, Y_F + 9.0, bz_z - 9.5, bz_z + 15.5, mats["pla_mount"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP18_BuzzerSnapCollar_R", X_M + 4.5, X_M + 7.0, Y_F + 3.0, Y_F + 9.0, bz_z - 9.5, bz_z + 15.5, mats["pla_mount"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP18_BuzzerSnapCollar_T", X_M - 7.0, X_M + 7.0, Y_F + 3.0, Y_F + 9.0, bz_z + 8.0, bz_z + 15.5, mats["pla_mount"], parent=arch, bevel_mm=0.2)
    add_box_house("SUP18_BuzzerSnapCollar_B", X_M - 7.0, X_M + 7.0, Y_F + 3.0, Y_F + 9.0, bz_z - 9.5, bz_z - 5.5, mats["pla_mount"], parent=arch, bevel_mm=0.2)

    # P15_TECH_FASCIA: Single-Piece Compact Front Tech Fascia (206 x 44 mm at X=[4..210], Y=[3..6])
    add_box_house("P15_PowerZone",   TX_0,          TX_0 + 36.0,  TY_F, TY_F + 3.0, 0.0, 42.0, mats["wall_trim"], parent=arch, bevel_mm=0.2)
    add_box_house("P15_USBCutaway",  TX_0 + 36.0,   TX_0 + 152.0, TY_F, TY_F + 3.0, 0.0, 14.0, mats["wall_trim"], parent=arch, bevel_mm=0.2)
    add_box_house("P15_SpkBaffle",   TX_0 + 152.0,  TX_0 + TX_L,  TY_F, TY_F + 3.0, 0.0, 44.0, mats["wall_trim"], parent=arch, bevel_mm=0.2)

    # Exterior 5V 2A power cord stub exiting DC-022 barrel plug in front of P15_TECH_FASCIA
    dc_tx, dc_ty, dc_tz = house_to_three_mm(D["DC_X"], TY_F, D["DC_Z"])
    add_tube(
        "DC022_ExtPowerCord",
        [
            (dc_tx,        dc_ty,        dc_tz + 15.5),
            (dc_tx - 1.0,  dc_ty - 0.5,  dc_tz + 21.0),
            (dc_tx - 6.0,  dc_ty - 6.5,  dc_tz + 26.0),
            (dc_tx - 14.0, dc_ty - 15.0, dc_tz + 28.0),
            (dc_tx - 22.0, 2.2,          dc_tz + 28.0),
        ],
        radius_mm=1.8,
        mat=mats["plastic_blk"],
        parent=arch,
        res=6,
        bevel_res=3,
    )

    print("[HOUSE] Built Demo 2 solid 3.0 mm house (280x217 flat base, 0 feet, 0 garden box/water tank, 0 honeycomb, 0 furniture)")
    return arch, 0


# ==============================================================================
# 2. DIRECT IMPORT OF ACTUAL KICAD 3D PCB (`kicad_pcb_hub`) + NODEMCU (`nodemcu_esp8266`)
# ==============================================================================
def pcb_pin_three_mm(x_rel_mm: float, y_rel_mm: float, z_top_offset_mm: float = 8.5) -> tuple[float, float, float]:
    """Convert KiCad PCB local mm (origin top-left 0..100, 0..80) to Three.js world mm."""
    tx = PCB_CX_MM + (x_rel_mm - PCB_W_MM * 0.5)
    tz = PCB_CZ_MM + (y_rel_mm - PCB_H_MM * 0.5)
    ty = PCB_BOT_Y_MM + 1.6 + z_top_offset_mm
    return (tx, ty, tz)


def import_kicad_pcb_and_nodemcu(mats: dict[str, Any]) -> tuple[Any, Any]:
    if not KICAD_PCB_GLB.exists():
        raise FileNotFoundError(f"KiCad 3D PCB GLB missing: {KICAD_PCB_GLB}")

    pcb_hub = make_group("kicad_pcb_hub", PCB_CX_MM, PCB_BOT_Y_MM, PCB_CZ_MM)

    # Import the actual KiCad-exported 3D PCB GLB (v3.1: 53 footprints / 49 soldered incl. C8/C9, R11 220R & D4 Red 5mm status LED)
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(KICAD_PCB_GLB))
    imported = [o for o in bpy.data.objects if o not in before_objs]
    imported_roots = [o for o in imported if o.parent is None]

    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    board_zmin_m = None
    for o in imported:
        if o.type == "MESH":
            mxs, mys, mzs = [], [], []
            for corner in o.bound_box:
                wc = o.matrix_world @ Vector(corner)
                xs.append(wc.x)
                ys.append(wc.y)
                zs.append(wc.z)
                mxs.append(wc.x)
                mys.append(wc.y)
                mzs.append(wc.z)
            dx_m = max(mxs) - min(mxs)
            dy_m = max(mys) - min(mys)
            dz_m = max(mzs) - min(mzs)
            if dx_m > 0.098 and dy_m > 0.078 and 0.001 < dz_m < 0.003:
                board_zmin_m = min(mzs)
    if not xs:
        raise RuntimeError("Imported KiCad PCB GLB contained zero mesh geometry!")

    cx_m = 0.5 * (min(xs) + max(xs))
    cy_m = 0.5 * (min(ys) + max(ys))
    z_align_m = board_zmin_m if board_zmin_m is not None else (min(zs) + 0.001905)
    print(
        f"[KICAD IMPORT] Imported {len(imported)} objects "
        f"extents_mm=({(max(xs)-min(xs))*1000:.2f}, {(max(ys)-min(ys))*1000:.2f}, {(max(zs)-min(zs))*1000:.2f}) "
        f"fr4_zmin_mm={z_align_m*1000:.3f}"
    )

    for r in imported_roots:
        r.parent = pcb_hub
        r.scale = (r.scale.x * SCENE_SCALE, r.scale.y * SCENE_SCALE, r.scale.z * SCENE_SCALE)
        r.location = Vector((
            (r.location.x - cx_m) * SCENE_SCALE,
            (r.location.y - cy_m) * SCENE_SCALE,
            (r.location.z - z_align_m) * SCENE_SCALE,
        ))

    bpy.context.view_layer.update()
    d4_lx, d4_ty, d4_lz = -20.0, 1.6 + 8.6, +1.32
    r11_lx, r11_ty, r11_lz = -20.5, 1.6 + 2.5, -10.12

    def _imported_subtree_center_three_mm(node_name: str) -> tuple[float, float, float] | None:
        root_o = bpy.data.objects.get(node_name)
        if root_o is None:
            return None
        stack = [root_o]
        pts = []
        while stack:
            cur = stack.pop()
            if cur.type == "MESH":
                for c in cur.bound_box:
                    pts.append(cur.matrix_world @ Vector(c))
            stack.extend(cur.children)
        if not pts:
            w = root_o.matrix_world.translation
            return (w.x / MM, w.z / MM, -w.y / MM)
        min_x = min(p.x for p in pts); max_x = max(p.x for p in pts)
        min_y = min(p.y for p in pts); max_y = max(p.y for p in pts)
        max_z = max(p.z for p in pts)
        return (0.5 * (min_x + max_x) / MM, max_z / MM, -0.5 * (min_y + max_y) / MM)

    kicad_d4_mm = _imported_subtree_center_three_mm("D4")
    kicad_r11_mm = _imported_subtree_center_three_mm("R11")
    if kicad_d4_mm is not None and math.hypot(kicad_d4_mm[0] - (PCB_CX_MM + d4_lx), kicad_d4_mm[2] - (PCB_CZ_MM + d4_lz)) <= 3.0:
        d4_lx = kicad_d4_mm[0] - PCB_CX_MM
        d4_ty = max(6.0, kicad_d4_mm[1] - PCB_BOT_Y_MM)
        d4_lz = kicad_d4_mm[2] - PCB_CZ_MM
    if kicad_r11_mm is not None and math.hypot(kicad_r11_mm[0] - (PCB_CX_MM + r11_lx), kicad_r11_mm[2] - (PCB_CZ_MM + r11_lz)) <= 3.0:
        r11_lx = kicad_r11_mm[0] - PCB_CX_MM
        r11_ty = max(2.5, kicad_r11_mm[1] - PCB_BOT_Y_MM)
        r11_lz = kicad_r11_mm[2] - PCB_CZ_MM

    status_d4 = make_group("status_led_d4", d4_lx, d4_ty, d4_lz, parent=pcb_hub)
    add_sphere("StatusLED_D4_GlowHalo", 0.0, -2.0, 0.0, 3.6, mats["led_d4_halo"], parent=status_d4, segs=16)
    make_group("resistor_r11", r11_lx, r11_ty, r11_lz, parent=pcb_hub)

    # 7 physical top-side 22AWG insulated wire jumpers (JP1..JP7)
    for jref, (x1, y1), (x2, y2), mkey in DIY_TOP_JUMPERS:
        lx1, lz1 = x1 - PCB_W_MM * 0.5, y1 - PCB_H_MM * 0.5
        lx2, lz2 = x2 - PCB_W_MM * 0.5, y2 - PCB_H_MM * 0.5
        dx_j, dz_j = lx2 - lx1, lz2 - lz1
        jlen = max(1e-3, math.hypot(dx_j, dz_j))
        ux, uz = dx_j / jlen, dz_j / jlen
        arch_y = 3.6
        jpts = [
            (lx1, 1.4, lz1),
            (lx1, arch_y - 0.5, lz1),
            (lx1 + ux * 0.9, arch_y, lz1 + uz * 0.9),
            (lx2 - ux * 0.9, arch_y, lz2 - uz * 0.9),
            (lx2, arch_y - 0.5, lz2),
            (lx2, 1.4, lz2),
        ]
        add_tube(f"DIY_Jumper_{jref}", jpts, radius_mm=0.55, mat=mats[mkey], parent=pcb_hub, res=4, bevel_res=2)

    # ESP8266 NodeMCU v2 Amica (48.26 x 25.40 x 1.60 mm PCB, 22.86 mm row spacing)
    nodemcu = make_group(
        "nodemcu_esp8266",
        PCB_CX_MM + NODEMCU_DX_MM,
        PCB_BOT_Y_MM + 10.1,
        PCB_CZ_MM + NODEMCU_DZ_MM,
    )
    for side, sx in [("L", -11.43), ("R", 11.43)]:
        add_box(f"NodeMCU_MaleHdrStrip_{side}", sx, 1.27, 0.0, 2.54, 2.54, 38.10, mats["plastic_blk"], parent=nodemcu)
    add_box("NodeMCU_PCB", 0.0, 3.34, 0.0, 25.40, 1.60, 48.26, mats["pcb_black"], parent=nodemcu, bevel_mm=0.2)
    add_box("NodeMCU_ESP12_Shield", 0.0, 5.64, -7.0, 16.0, 3.0, 12.0, mats["silver_mtl"], parent=nodemcu, bevel_mm=0.2)
    add_box("NodeMCU_WiFi_AntennaArea", 0.0, 4.29, -18.5, 16.0, 0.3, 7.0, mats["pcb_black"], parent=nodemcu)
    for k in range(5):
        add_box(f"NodeMCU_AntTrace_{k}", -6.0 + k * 3.0, 4.49, -18.5, 0.7, 0.15, 5.8, mats["copper"], parent=nodemcu)
    add_box("NodeMCU_CP2102", 0.0, 4.64, 9.5, 5.0, 1.0, 5.0, mats["ic_black"], parent=nodemcu)
    add_box("NodeMCU_AMS1117", -6.5, 4.89, 15.0, 6.5, 1.5, 3.5, mats["ic_black"], parent=nodemcu)
    add_box("NodeMCU_MicroUSB", 0.0, 5.54, 22.5, 7.8, 2.8, 5.6, mats["silver_mtl"], parent=nodemcu, bevel_mm=0.2)
    add_box("NodeMCU_Btn_RST", -6.2, 4.89, 20.5, 3.2, 1.5, 2.4, mats["silver_mtl"], parent=nodemcu)
    add_box("NodeMCU_Btn_FLASH", 6.2, 4.89, 20.5, 3.2, 1.5, 2.4, mats["silver_mtl"], parent=nodemcu)
    add_box("NodeMCU_StatusLED", 6.2, 4.54, -12.5, 1.6, 0.8, 0.8, mats["dht_blue"], parent=nodemcu)
    for side, sx in [("L", -11.43), ("R", 11.43)]:
        add_box(f"NodeMCU_HeaderBar_{side}", sx, 4.64, 0.0, 1.4, 1.0, 37.5, mats["copper"], parent=nodemcu)

    return pcb_hub, nodemcu


# ==============================================================================
# 3. ALL 6 REAL DEVICES + 3 REAL SENSORS + DC-022 POWER (EXACT DEMO 2 COORDS)
# ==============================================================================
def build_hardware_devices_and_sensors(mats: dict[str, Any]) -> None:
    """Build every contract device and sensor at exact 1:1 SSOT dimensions & Demo 2 positions."""

    def C(part_id: str) -> tuple[float, float, float]:
        hx, hy, hz = HW_MAP[part_id].center_xyz
        return house_to_three_mm(hx, hy, hz)

    X_M = D["X_M"]     # 196.0
    Y_F = D["Y_F"]     # 111.0
    piv_tx, _, piv_tz = house_to_three_mm(D["DOOR_PIVOT_X"], D["DOOR_PIVOT_Y"], 0.0)  # (-67.0, 0.0, -12.0)

    # ------------------------------------------------------------------
    # DEVICE 1: main_door (`door_pivot` / `main_door_leaf`) + Coaxial Top-Jamb Servo SG90 (D1)
    # 1:1 rigid shift to pivot (73.0, 120.5) -> Three.js (-67.0, 0.0, -12.0)
    # ------------------------------------------------------------------
    door_pivot = make_group("door_pivot", piv_tx, 0.0, piv_tz)
    add_box("main_door_leaf", 29.0, 52.0, 8.0, 56.0, 100.0, 3.0, mats["door_wood"], parent=door_pivot, bevel_mm=0.4)
    add_box("MainDoorWindow", 29.0, 71.0, 8.0, 26.0, 30.0, 3.6, mats["glass"], parent=door_pivot)
    add_box("MainDoorHandle", 49.0, 48.0, 10.8, 4.0, 10.0, 2.6, mats["brass"], parent=door_pivot, bevel_mm=0.3)

    for htag, hz in [("Bot", 18.0), ("Top", 78.0)]:
        add_cyl(f"SUP10_DoorKnuckle_{htag}", 0.0, hz, 0.0, 2.8, 7.6, mats["pla_mount"], parent=door_pivot, segs=16)
        add_box(f"SUP10_DoorArm_{htag}", 3.5, hz, 4.0, 7.0, 7.2, 6.2, mats["pla_mount"], parent=door_pivot, bevel_mm=0.2)
        add_box(f"SUP10_DoorTab_{htag}", 6.5, hz, 6.4, 5.0, 7.2, 2.0, mats["pla_mount"], parent=door_pivot, bevel_mm=0.15)

    add_box("SUP10B_CouplerBase",   11.0,  97.2,  5.7, 8.0, 6.8, 1.8, mats["pla_coupler"], parent=door_pivot, bevel_mm=0.2)
    add_box("SUP10B_CouplerBridge", 11.0,  97.8,  2.5, 6.5, 2.2, 6.4, mats["pla_coupler"], parent=door_pivot, bevel_mm=0.2)
    add_box("SUP10B_ForkFloor",     10.5,  98.2,  0.0, 7.2, 1.4, 8.5, mats["pla_coupler"], parent=door_pivot, bevel_mm=0.15)
    add_box("SUP10B_ForkWallF",     10.5, 100.3,  3.35, 7.2, 3.6, 1.8, mats["pla_coupler"], parent=door_pivot, bevel_mm=0.15)
    add_box("SUP10B_ForkWallB",     10.5, 100.3, -3.35, 7.2, 3.6, 1.8, mats["pla_coupler"], parent=door_pivot, bevel_mm=0.15)

    sgx, sgy, sgz = C("HW_SG90")
    sg90 = make_group("SG90_DoorServo", sgx, sgy, sgz)
    add_box("SG90_Body", 0.0, 0.0, 0.0, 22.8, 22.5, 12.2, mats["sg90_blue"], parent=sg90, bevel_mm=0.35)
    add_box("SG90_Flange", 0.0, -5.9, 0.0, 32.2, 2.5, 12.2, mats["sg90_blue"], parent=sg90)
    add_box("SG90_Sticker_In",  0.0, 1.5, -6.06, 12.0, 10.0, 0.08, mats["sg90_label"], parent=sg90)
    add_box("SG90_Sticker_Out", 0.0, 1.5,  6.06, 12.0, 10.0, 0.08, mats["sg90_label"], parent=sg90)
    add_cyl("SG90_GearHub", 5.5, -13.35, 0.0, 5.9, 4.2, mats["sg90_blue"], parent=sg90)
    add_cyl("SG90_OutputShaft", 5.5, -16.60, 0.0, 2.4, 2.3, mats["plastic_wht"], parent=sg90)
    sg90_horn_pivot = make_group("sg90_horn_pivot", 5.5, -18.55, 0.0, parent=sg90)
    add_cyl("SG90_HornHub", 0.0, 0.0, 0.0, 3.0, 2.4, mats["plastic_wht"], parent=sg90_horn_pivot, segs=18)
    add_box("SG90_WhiteHorn", 3.35, 0.0, 0.0, 14.5, 1.6, 4.5, mats["plastic_wht"], parent=sg90_horn_pivot, bevel_mm=0.25)

    # ------------------------------------------------------------------
    # DEVICE 2: led_living_room (5mm LED on D0, P06 -X face at X=194.5 -> tx=+54.5)
    # ------------------------------------------------------------------
    _lrx, lry, lrz = C("HW_LED_LR")
    p06_lx = (X_M - 1.5) + HOUSE_TO_THREE_OFFSET_X  # +54.5
    p06_rx = (X_M + 1.5) + HOUSE_TO_THREE_OFFSET_X  # +57.5
    led_lr = make_group("led_living_room", p06_lx, lry, lrz)
    add_box("SUP17_LED_LR_Collar", -0.80, 0.0, 0.0, 1.8, 10.0, 14.0, mats["pla_mount"], parent=led_lr, bevel_mm=0.25)
    add_cyl("LED_LR_Flange", -0.50, 0.0, 0.0, 2.9, 1.0, mats["led_lr"], parent=led_lr, axis="X", segs=24)
    add_cyl("LED_LR_Body",   -3.55, 0.0, 0.0, 2.5, 5.1, mats["led_lr"], parent=led_lr, axis="X", segs=24)
    add_sphere("LED_LR_Dome",-6.10, 0.0, 0.0, 2.5, mats["led_lr"], parent=led_lr, segs=20)
    add_sphere("LED_LR_GlowHalo", -5.2, 0.0, 0.0, 6.8, mats["led_lr_halo"], parent=led_lr, segs=18)
    add_box("LED_LR_LeadA",   1.50,  1.27, 0.0, 3.0, 0.5, 0.5, mats["silver_mtl"], parent=led_lr)
    add_box("LED_LR_LeadK",   1.50, -1.27, 0.0, 3.0, 0.5, 0.5, mats["silver_mtl"], parent=led_lr)

    # ------------------------------------------------------------------
    # DEVICE 3: led_bedroom (5mm LED on D4 Active-LOW, P06 +X face at X=197.5 -> tx=+57.5)
    # ------------------------------------------------------------------
    _brx, bry, brz = C("HW_LED_BR")
    led_br = make_group("led_bedroom", p06_rx, bry, brz)
    add_box("SUP17_LED_BR_Collar",  0.80, 0.0, 0.0, 1.8, 10.0, 14.0, mats["pla_mount"], parent=led_br, bevel_mm=0.25)
    add_cyl("LED_BR_Flange",  0.50, 0.0, 0.0, 2.9, 1.0, mats["led_br"], parent=led_br, axis="X", segs=24)
    add_cyl("LED_BR_Body",    3.55, 0.0, 0.0, 2.5, 5.1, mats["led_br"], parent=led_br, axis="X", segs=24)
    add_sphere("LED_BR_Dome", 6.10, 0.0, 0.0, 2.5, mats["led_br"], parent=led_br, segs=20)
    add_sphere("LED_BR_GlowHalo", 5.2, 0.0, 0.0, 6.8, mats["led_br_halo"], parent=led_br, segs=18)
    add_box("LED_BR_LeadA",  -1.50,  1.27, 0.0, 3.0, 0.5, 0.5, mats["silver_mtl"], parent=led_br)
    add_box("LED_BR_LeadK",  -1.50, -1.27, 0.0, 3.0, 0.5, 0.5, mats["silver_mtl"], parent=led_br)

    # ------------------------------------------------------------------
    # DEVICE 4: garden_pump (`pump_unit`, `water_tube`, `relay1_pump`)
    # Demo 2: horizontal mini pump inside SUP15B cradle (NO water tank / NO garden box!)
    # HW_PUMP = (237.9, 74.4, 21.3) -> Three.js (+97.9, 21.3, +34.1)
    # ------------------------------------------------------------------
    pmx, pmy, pmz = C("HW_PUMP")
    pump = make_group("pump_unit", pmx, pmy, pmz)
    # Horizontal white pump body along X inside SUP15B (Z=4.8..28.8 -> local y=-4.5)
    add_cyl("Pump_WhiteBody",    -4.0, -4.5, 0.0, 11.8, 35.0, mats["pump_white"], parent=pump, axis="X", segs=24)
    add_cyl("Pump_FrontIntake",  17.5, -4.5, 0.0,  4.0,  9.5, mats["pump_white"], parent=pump, axis="X", segs=16)
    add_cyl("Pump_OutletNozzle",  7.0, 11.5, 0.0,  3.75, 9.5, mats["pump_white"], parent=pump, axis="Y", segs=16)

    # Compact translucent Ø8 mm silicone tube stub exiting SUP15B's +X Dia 10 mm outlet slot
    add_tube(
        "water_tube",
        [
            (pmx + 7.0,  35.5, pmz),
            (pmx + 12.0, 41.0, pmz),
            (pmx + 25.0, 41.0, pmz),
            (pmx + 36.0, 31.0, pmz),
            (pmx + 41.0, 18.0, pmz),
        ],
        radius_mm=3.8,
        mat=mats["water_tube"],
        res=8,
        bevel_res=4,
    )

    # Relay 1 (BLUE 5V 1-ch relay, 50x18.5x26 mm) in SUP07 rear bay: HW_RELAY1 = (179.2, 81.3, 17.25)
    r1x, _r1y, r1z = C("HW_RELAY1")
    rly1 = make_group("relay1_pump", r1x, 8.0, r1z)
    for idx, (fx, fz) in enumerate([(-22.25, -10.25), (22.25, -10.25), (-22.25, 10.25), (22.25, 10.25)]):
        add_cyl(f"Rly1_Foot_{idx}", fx, 0.75, fz, 1.4, 1.5, mats["brass"], parent=rly1, segs=10)
    add_box("Rly1_BluePCB", 0.0, 2.3, 0.0, 50.0, 1.6, 26.0, mats["pcb_blue"], parent=rly1, bevel_mm=0.2)
    add_box("Rly1_SongleCube", -2.5, 10.8, 0.0, 19.0, 15.4, 15.5, mats["relay_cube"], parent=rly1, bevel_mm=0.3)
    add_box("Rly1_ScrewTerm", 17.0, 8.1, 0.0, 8.0, 10.0, 15.24, mats["term_blue"], parent=rly1, bevel_mm=0.2)
    for k in range(3):
        add_cyl(f"Rly1_Screw_{k}", 17.0, 13.2, (k - 1) * 5.08, 1.8, 0.6, mats["silver_mtl"], parent=rly1)
    add_box("Rly1_PinHeader", -21.5, 6.0, 0.0, 2.54, 7.0, 7.62, mats["plastic_blk"], parent=rly1)
    add_box("Rly1_LED_Pwr", -14.5, 3.6, -6.5, 2.2, 1.0, 1.4, mats["led_red"], parent=rly1)
    add_box("Rly1_LED_Trig", -14.5, 3.6,  6.5, 2.2, 1.0, 1.4, mats["led_grn"], parent=rly1)

    # ------------------------------------------------------------------
    # DEVICE 5: alarm_siren (`buzzer_alarm`, TMB12A05 Ø12.0 x 9.5 mm)
    # HW_BUZZER = (196.0, 115.8, 118.0) on P05 interior face Y=114.0 -> tz=-5.5
    # ------------------------------------------------------------------
    bzx, bzy, _bzz = C("HW_BUZZER")
    p05_in_tz = HOUSE_TO_THREE_OFFSET_Y_INV - (Y_F + 3.0)  # -5.5
    buzzer = make_group("buzzer_alarm", bzx, bzy, p05_in_tz)
    add_cyl("Buzzer_CylBody", 0.0, 0.0, 4.75, 6.0, 9.5, mats["plastic_blk"], parent=buzzer, axis="Z", segs=24)
    add_cyl("Buzzer_SoundHole", 0.0, 0.0, 9.35, 1.5, 0.3, mats["silver_mtl"], parent=buzzer, axis="Z", segs=16)
    add_cyl("Buzzer_PinPos", -3.8, 0.0, 0.1, 0.35, 0.2, mats["silver_mtl"], parent=buzzer, axis="Z", segs=10)
    add_cyl("Buzzer_PinNeg",  3.8, 0.0, 0.1, 0.35, 0.2, mats["silver_mtl"], parent=buzzer, axis="Z", segs=10)

    # ------------------------------------------------------------------
    # DEVICE 6: speaker_amp (`relay2_speaker`, `pam8403_module`, `speaker_mini`)
    # ------------------------------------------------------------------
    # Relay 2 (RED opto 5V 1-ch relay) in SUP07 front bay: HW_RELAY2 = (179.2, 52.9, 17.25)
    r2x, _r2y, r2z = C("HW_RELAY2")
    rly2 = make_group("relay2_speaker", r2x, 8.0, r2z)
    for idx, (fx, fz) in enumerate([(-22.25, -10.25), (22.25, -10.25), (-22.25, 10.25), (22.25, 10.25)]):
        add_cyl(f"Rly2_Foot_{idx}", fx, 0.75, fz, 1.4, 1.5, mats["brass"], parent=rly2, segs=10)
    add_box("Rly2_RedPCB", 0.0, 2.3, 0.0, 50.0, 1.6, 26.0, mats["pcb_red"], parent=rly2, bevel_mm=0.2)
    add_box("Rly2_SongleCube", -2.0, 10.8, 0.0, 19.0, 15.4, 15.5, mats["relay_cube"], parent=rly2, bevel_mm=0.3)
    add_box("Rly2_ScrewTerm", 17.0, 8.1, 0.0, 8.0, 10.0, 15.24, mats["term_blue"], parent=rly2, bevel_mm=0.2)
    for k in range(3):
        add_cyl(f"Rly2_Screw_{k}", 17.0, 13.2, (k - 1) * 5.08, 1.8, 0.6, mats["silver_mtl"], parent=rly2)
    add_box("Rly2_Optocoupler", -14.5, 4.7, 0.0, 4.6, 3.2, 6.5, mats["ic_black"], parent=rly2)
    add_box("Rly2_JumperH", -14.5, 6.0, -7.5, 5.2, 5.8, 2.6, mats["jumper_yel"], parent=rly2)
    add_box("Rly2_PinHeader", -21.5, 6.0, 0.0, 2.54, 7.0, 7.62, mats["plastic_blk"], parent=rly2)
    add_box("Rly2_LED_Pwr", -15.0, 3.6, -7.5, 2.2, 1.0, 1.4, mats["led_grn"], parent=rly2)
    add_box("Rly2_LED_Trig", -15.0, 3.6,  7.5, 2.2, 1.0, 1.4, mats["led_red"], parent=rly2)

    # PAM8403 Audio Amplifier in SUP08 tray: HW_PAM8403 = (230.4, 18.5, 6.5)
    pax, _pay, paz = C("HW_PAM8403")
    pam = make_group("pam8403_module", pax, 4.8, paz)
    add_box("PAM8403_GreenPCB", 0.0, 0.8, 0.0, 21.0, 1.6, 18.0, mats["pcb_green"], parent=pam, bevel_mm=0.15)
    add_box("PAM8403_SOIC16", 0.0, 2.35, 0.0, 3.9, 1.5, 9.9, mats["ic_black"], parent=pam)
    for sx in (-2.48, 2.48):
        for k in range(8):
            add_box(f"PAM_Pin_{sx}_{k}", sx, 1.75, -4.445 + k * 1.27, 1.05, 0.25, 0.42, mats["silver_mtl"], parent=pam)
    for px_p, pz_p in [(-7.5, -7.2), (-4.5, -7.2), (4.5, -7.2), (7.5, -7.2), (-7.0, 7.2), (-4.0, 7.2), (4.5, 7.2), (7.5, 7.2)]:
        add_cyl(f"PAM_Pad_{px_p}_{pz_p}", px_p, 1.65, pz_p, 0.9, 0.2, mats["copper"], parent=pam, segs=12)

    # Mini Round Speaker 28mm behind single-piece P15_TECH_FASCIA: HW_SPEAKER = (183.0, 8.6, 24.0)
    spx, spy, spz = C("HW_SPEAKER")
    spk = make_group("speaker_mini", spx, spy, spz)
    add_cyl("Speaker_SilverRim", 0.0, 0.0,  0.3, 14.0, 4.6, mats["silver_mtl"], parent=spk, axis="Z", segs=28)
    add_cyl("Speaker_InnerCone", 0.0, 0.0,  2.3, 11.5, 0.6, mats["plastic_blk"], parent=spk, axis="Z", segs=24)
    add_cyl("Speaker_CenterCap", 0.0, 0.0, -2.3,  5.2, 0.6, mats["silver_mtl"], parent=spk, axis="Z", segs=20)
    add_box("SUP09_SpkRetainer", 0.0, 0.0, -4.2, 34.0, 12.0, 3.2, mats["pla_mount"], parent=spk, bevel_mm=0.25)

    # DC-022 5V 2A Panel-Mount Barrel Power Jack + SUP16 Strain-Relief Collar + Exterior Plug
    dcx, dcy, dcz = C("HW_DC_JACK")
    dcj = make_group("psu_5v_dc_jack", dcx, dcy, dcz)
    add_cyl("DC022_BarrelBody",     0.0,  0.0, -1.5, 6.0, 18.0, mats["plastic_blk"], parent=dcj, axis="Z", segs=20)
    add_cyl("DC022_FrontFlange",    0.0,  0.0,  9.0, 7.0,  3.0, mats["silver_mtl"],  parent=dcj, axis="Z", segs=20)
    add_box("SUP16_DC022_Collar",   0.0,  0.0,  3.8, 22.0, 15.0, 4.2, mats["pla_mount"], parent=dcj, bevel_mm=0.3)
    add_cyl("DC022_ExtPlug_Tip",    0.0,  0.0, 11.2, 4.6,  2.2, mats["plug_yellow"], parent=dcj, axis="Z", segs=18)
    add_cyl("DC022_ExtPlug_Barrel", 0.0,  0.0, 17.5, 4.9, 11.0, mats["plastic_blk"], parent=dcj, axis="Z", segs=18)
    add_cyl("DC022_ExtPlug_Boot",   0.0,  0.0, 25.0, 2.8,  5.5, mats["plastic_blk"], parent=dcj, axis="Z", segs=16)
    add_box("DC022_TermPos",        0.0,  2.5, -10.5, 2.2, 1.0, 3.0, mats["copper"],     parent=dcj)
    add_box("DC022_TermNeg",        0.0, -2.5, -10.5, 2.2, 1.0, 3.0, mats["silver_mtl"], parent=dcj)

    plx, ply, plz = C("HW_LED_PWR")
    pled = make_group("led_power_3mm", plx, ply, plz)
    add_cyl("PowerLED_Flange", 0.0, 0.0, 0.5, 1.9, 1.0, mats["led_grn"], parent=pled, axis="Z", segs=16)
    add_cyl("PowerLED_Body",   0.0, 0.0, 2.6, 1.5, 3.3, mats["led_grn"], parent=pled, axis="Z", segs=16)
    add_sphere("PowerLED_Dome",0.0, 0.0, 4.3, 1.5, mats["led_grn"], parent=pled, segs=14)

    # ------------------------------------------------------------------
    # SENSOR 1: sensor_dht11 (P06_WALL_MID Living Room -X face at X=194.5 -> tx=+54.5)
    # HW_DHT11 = (191.0, 188.0, 80.0)
    # ------------------------------------------------------------------
    _dhx, dhy, dhz = C("HW_DHT11")
    dht = make_group("sensor_dht11", p06_lx, dhy, dhz)
    add_box("DHT11_BreakoutPCB", -0.80,  0.0, 0.0, 1.6, 28.0, 14.0, mats["pcb_blue"], parent=dht)
    add_box("DHT11_BlueGridBox", -4.35,  3.5, 0.0, 5.5, 15.5, 12.0, mats["dht_blue"], parent=dht, bevel_mm=0.25)
    for row in range(3):
        for col in range(3):
            add_box(f"DHT11_Vent_{row}_{col}", -6.90, -0.5 + row * 4.0, -3.2 + col * 3.2, 0.4, 1.9, 1.9, mats["plastic_blk"], parent=dht)
    add_box("DHT11_Pins", -2.87, -11.5, 0.0, 2.54, 5.0, 7.62, mats["silver_mtl"], parent=dht)

    # ------------------------------------------------------------------
    # SENSOR 2: sensor_soil (YL-69 in SUP19 vertical clip) + soil_lm393_board (horizontal in SUP14B tray)
    # HW_SOIL_PROBE = (261.4, 33.0, 35.0)
    # HW_LM393      = (230.6, 44.2, 10.8)
    # ------------------------------------------------------------------
    slx, sly, slz = C("HW_SOIL_PROBE")
    soil = make_group("sensor_soil", slx, sly, slz)
    add_box("SoilProbe_Head",   0.0, 21.0,  0.0, 1.6, 18.0, 20.0, mats["pcb_black"], parent=soil)
    add_box("SoilProbe_Hdr",    0.0, 29.0,  0.0, 2.54, 5.0, 5.08, mats["copper"], parent=soil)
    add_box("SoilProbe_ProngL", 0.0, -9.0, -5.0, 1.6, 42.0,  5.0, mats["silver_mtl"], parent=soil)
    add_box("SoilProbe_ProngR", 0.0, -9.0,  5.0, 1.6, 42.0,  5.0, mats["silver_mtl"], parent=soil)

    # Horizontal LM393 board seated flat in SUP14B floor tray (Z_bot = 4.8 mm, 4-pin header facing -X)
    lmx, _lmy, lmz = C("HW_LM393")
    lm393 = make_group("soil_lm393_board", lmx, 4.8, lmz)
    add_box("Soil_LM393_PCB",    0.0, 0.80, 0.0, 32.0,  1.6, 14.0, mats["pcb_blue"], parent=lm393, bevel_mm=0.2)
    add_box("Soil_LM393_Pot",    2.0, 6.35, 0.0,  9.5,  9.5,  4.8, mats["pot_blue"], parent=lm393)
    add_cyl("Soil_LM393_Screw",  4.5, 11.4, 0.0,  1.2,  1.0,       mats["brass"],    parent=lm393, axis="Y")
    add_box("Soil_LM393_IC",    -5.0, 2.30, 0.0,  5.0,  1.4,  4.0, mats["ic_black"], parent=lm393)
    add_box("Soil_LM393_Hdr",  -14.0, 3.80, 0.0,  2.54, 6.0, 10.16, mats["silver_mtl"], parent=lm393)

    # ------------------------------------------------------------------
    # SENSOR 3: sensor_mic_ky037 (behind P05_WALL_FRONT KY037_Ledge at Y=114 -> tz=-5.5)
    # HW_KY037 = (164.0, 120.6, 26.0)
    # ------------------------------------------------------------------
    kyx, kyy, _kyz = C("HW_KY037")
    ky = make_group("sensor_mic_ky037", kyx, kyy, p05_in_tz)
    add_box("KY037_RedPCB",     0.0,  0.0, -0.80, 35.0, 15.0,  1.6, mats["pcb_red"], parent=ky, bevel_mm=0.2)
    add_cyl("KY037_MicCan",   -11.5,  0.0, -4.95, 4.85,  6.7,       mats["silver_mtl"], parent=ky, axis="Z", segs=22)
    add_cyl("KY037_MicFelt",  -11.5,  0.0, -8.25, 4.30,  0.3,       mats["mic_felt"],   parent=ky, axis="Z", segs=22)
    add_box("KY037_TrimPot",    2.0, -3.5, -6.60,  9.5,  4.8, 10.0, mats["pot_blue"],   parent=ky)
    add_cyl("KY037_PotScrew",   5.0, -3.5,-12.35,  1.2,  1.5,       mats["brass"],      parent=ky, axis="Z")
    add_box("KY037_LM393",      1.5,  3.8, -2.30,  5.0,  4.0,  1.4, mats["ic_black"],   parent=ky)
    add_cyl("KY037_MountHole", 10.5,  0.0, -1.60,  1.5,  1.8,       mats["silver_mtl"], parent=ky, axis="Z")
    add_box("KY037_PinHeader", 15.5,  0.0, -2.87,  3.5, 10.16, 2.54, mats["plastic_blk"], parent=ky)


# ==============================================================================
# 4. ALL 40 ROUTED 3D WIRES FROM hardware/wire_lengths.json (`smooth_waypoints_house_mm`)
# ==============================================================================
def _wire_node_suffix(hub_ref: str, module_pin: str) -> str:
    """Produce node suffix compatible with BOTH W01..W40 and web/house3d.js inferGlbWireMeta()."""
    mapping = {
        "J1": "J1_PWR",
        "J2": "J2_PUMP",
        "J3": "J3_SERVO",
        "J4": "J4_LR_LED",
        "J5": "J5_BR_LED",
        "J6": "J6_BUZZ",
        "J7": "J7_RLY1",
        "J8": "J8_RLY1",
        "J9": "J9_RLY2",
        "J10": "J10_RLY2",
        "J11": "J11_AMP_PWR",
        "J12": "J12_AUDIO",
        "J13": "J13_DHT11",
        "J14": "J14_SOIL",
        "J15": "J15_KY037",
        "LM393": "J14_SOIL_Probe",
    }
    if hub_ref == "PAM8403":
        return "PAM_Spk_Pos" if "+" in module_pin else "PAM_Spk_Neg"
    return mapping.get(hub_ref, hub_ref)


def build_routed_40_wires(mats: dict[str, Any]) -> tuple[Any, int]:
    """Build all 40 routed 3D wire tubes from hardware/wire_lengths.json + PCB Dupont plugs."""
    if not WIRE_LENGTHS_JSON.exists():
        raise FileNotFoundError(f"Missing wire_lengths.json: {WIRE_LENGTHS_JSON}")
    wire_data = json.loads(WIRE_LENGTHS_JSON.read_text(encoding="utf-8"))
    wires_list = wire_data.get("wires", [])
    if len(wires_list) != 40:
        raise RuntimeError(f"Expected 40 wires in {WIRE_LENGTHS_JSON}, got {len(wires_list)}")

    harness = make_group("DupontWiringHarness", 0.0, 0.0, 0.0)

    # 1. Black 2.54mm Dupont plug housings on all 13 PCB 2.54mm headers (J3..J15)
    for conn in HUB_CONNECTORS:
        if conn.kind != "header_254":
            continue
        n = len(conn.pins)
        xs = [p[1] for p in conn.pins]
        ys = [p[2] for p in conn.pins]
        cx_rel = sum(xs) / n
        cy_rel = sum(ys) / n
        is_horiz = (abs(max(xs) - min(xs)) > abs(max(ys) - min(ys)))
        tx, ty, tz = pcb_pin_three_mm(cx_rel, cy_rel, z_top_offset_mm=9.5)
        sx = 2.54 * n if is_horiz else 2.54
        sz = 2.54 if is_horiz else 2.54 * n
        tag = _wire_node_suffix(conn.ref, "")
        add_box(f"DupontPlug_{tag}", tx, ty, tz, sx, 9.0, sz, mats["plastic_blk"], parent=harness, bevel_mm=0.1)

    # 1b. Colored collar markers on PCB J1 (5V input) & switched outputs
    callout_specs = [
        ("J1",  "callout_j1",  13.2),
        ("J2",  "callout_j2",  13.2),
        ("J8",  "callout_sw",  14.2),
        ("J10", "callout_sw",  14.2),
        ("J11", "callout_amp", 14.2),
    ]
    for cref, mkey, z_off in callout_specs:
        conn = HUB_CONNECTOR_MAP[cref]
        cx_rel = sum(p[1] for p in conn.pins) / len(conn.pins)
        cy_rel = sum(p[2] for p in conn.pins) / len(conn.pins)
        tx, ty, tz = pcb_pin_three_mm(cx_rel, cy_rel, z_top_offset_mm=z_off)
        add_cyl(f"PCB_CalloutMarker_{cref}", tx, ty, tz, 2.1, 0.9, mats[mkey], parent=harness, segs=16)

    # 2. All 40 routed 3D wire polylines colored by exact `color_hex`
    WR = 0.72
    color_mats: dict[str, Any] = {}
    for w in wires_list:
        wid = str(w["wire_id"])
        chexc = str(w.get("color_hex", "#94A3B8")).upper()
        cname = str(w.get("color", "Wire"))
        mkey = f"WireHex_{cname}_{chexc.lstrip('#')}"
        if mkey not in color_mats:
            color_mats[mkey] = make_mat(mkey, hex_to_linear_rgba(chexc), roughness=0.36, metallic=0.04)

        pts_house = w["smooth_waypoints_house_mm"]
        pts_three = [house_to_three_mm(float(p[0]), float(p[1]), float(p[2])) for p in pts_house]
        suffix = _wire_node_suffix(str(w["hub_ref"]), str(w.get("module_pin", "")))
        wname = f"Wire_{wid}_{suffix}"
        add_tube(wname, pts_three, radius_mm=WR, mat=color_mats[mkey], parent=harness, res=3, bevel_res=2)

    print(f"[WIRES] Built {len(wires_list)} Demo 2 routed 3D wire tubes from {WIRE_LENGTHS_JSON.name}")
    return harness, len(wires_list)


# ==============================================================================
# 5. STUDIO LIGHTING, CAMERAS, SCENE_SPEC.json & DEMO 2 RENDERS
# ==============================================================================
def setup_studio_lighting() -> None:
    scene = bpy.context.scene
    world = scene.world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.11, 0.15, 0.23, 1.0)
        bg.inputs["Strength"].default_value = 0.42

    def add_light(name: str, ltype: str, pos_mm: tuple[float, float, float], target_mm: tuple[float, float, float],
                  energy: float, color=(1.0, 1.0, 1.0), size_mm: float = 180.0) -> None:
        ldata = bpy.data.lights.new(name=name, type=ltype)
        ldata.energy = energy
        ldata.color = color
        if ltype == "AREA":
            ldata.size = size_mm * MM
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = to_bpos_mm(*pos_mm)
        direction = to_bpos_mm(*target_mm) - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    add_light("KeyLight",  "AREA", (220.0, 320.0, 260.0),  (0.0, 35.0, 10.0),    1350.0, (1.00, 0.97, 0.92), 200.0)
    add_light("FillLight", "AREA", (-260.0, 220.0, 220.0), (-20.0, 25.0, 40.0),   680.0, (0.86, 0.93, 1.00), 220.0)
    add_light("RimLight",  "AREA", (30.0, 240.0, -260.0),  (0.0, 35.0, -10.0),    540.0, (0.88, 0.95, 1.00), 200.0)
    add_light("TechSpot",  "AREA", (-20.0, 180.0, 210.0),  (-10.0, 18.0, 55.0),   420.0, (1.00, 0.98, 0.95), 130.0)
    # Warm local point lights right next to the 5mm Living Room & Bedroom LEDs
    lrx, lry, lrz = house_to_three_mm(*HW_MAP["HW_LED_LR"].center_xyz)
    brx, bry, brz = house_to_three_mm(*HW_MAP["HW_LED_BR"].center_xyz)
    add_light("Light_LED_Living",  "POINT", (lrx - 8.0, lry, lrz), (lrx - 16.0, lry - 6.0, lrz), 32.0, (1.00, 0.88, 0.48))
    add_light("Light_LED_Bedroom", "POINT", (brx + 8.0, bry, brz), (brx + 16.0, bry - 6.0, brz), 28.0, (1.00, 0.78, 0.36))


def create_camera(name: str, eye_mm: tuple[float, float, float], target_mm: tuple[float, float, float], lens_mm: float = 38.0) -> Any:
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens_mm
    cdata.clip_start = 0.05
    cdata.clip_end = 200.0
    cam = bpy.data.objects.new(name, cdata)
    bpy.context.collection.objects.link(cam)
    cam.location = to_bpos_mm(*eye_mm)
    direction = to_bpos_mm(*target_mm) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def spherical_from_eye_target(eye_mm: tuple[float, float, float], tgt_mm: tuple[float, float, float]) -> dict[str, Any]:
    """Compute house3d.js spherical camera preset (theta, phi, radius, targetX/Y/Z) in glTF units."""
    ex, ey, ez = [v * MM for v in eye_mm]
    tx, ty, tz = [v * MM for v in tgt_mm]
    dx_c, dy_c, dz_c = ex - tx, ey - ty, ez - tz
    radius = math.sqrt(dx_c * dx_c + dy_c * dy_c + dz_c * dz_c)
    phi = math.acos(max(-1.0, min(1.0, dy_c / radius)))
    theta = math.atan2(dx_c, dz_c)
    return {
        "theta": round(theta, 4),
        "phi": round(phi, 4),
        "radius": round(radius, 4),
        "targetX": round(tx, 4),
        "targetY": round(ty, 4),
        "targetZ": round(tz, 4),
        "eye_gltf": [round(ex, 4), round(ey, 4), round(ez, 4)],
        "target_gltf": [round(tx, 4), round(ty, 4), round(tz, 4)],
    }


def collect_contract_nodes() -> list[str]:
    return [
        "door_pivot",
        "main_door_leaf",
        "SG90_DoorServo",
        "sg90_horn_pivot",
        "led_living_room",
        "led_bedroom",
        "pump_unit",
        "water_tube",
        "relay1_pump",
        "relay2_speaker",
        "buzzer_alarm",
        "speaker_mini",
        "pam8403_module",
        "sensor_dht11",
        "sensor_soil",
        "soil_lm393_board",
        "sensor_mic_ky037",
        "psu_5v_dc_jack",
        "kicad_pcb_hub",
        "nodemcu_esp8266",
    ]


def write_scene_spec(wire_count: int, honeycomb_count: int = 0) -> None:
    bpy.context.view_layer.update()
    gmin = [1e9, 1e9, 1e9]
    gmax = [-1e9, -1e9, -1e9]
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            for c in obj.bound_box:
                w = obj.matrix_world @ Vector(c)
                gx, gy, gz = w.x, w.z, -w.y
                gmin[0] = min(gmin[0], gx)
                gmin[1] = min(gmin[1], gy)
                gmin[2] = min(gmin[2], gz)
                gmax[0] = max(gmax[0], gx)
                gmax[1] = max(gmax[1], gy)
                gmax[2] = max(gmax[2], gz)

    node_positions = {}
    for nname in collect_contract_nodes():
        obj = bpy.data.objects.get(nname)
        if obj is not None:
            w = obj.matrix_world.translation
            node_positions[nname] = {
                "gltf_xyz": [round(w.x, 4), round(w.z, 4), round(-w.y, 4)],
                "physical_mm": [round(w.x / MM, 2), round(w.z / MM, 2), round(-w.y / MM, 2)],
            }

    onboard_status_nodes = {}
    for nname in ("status_led_d4", "resistor_r11"):
        obj = bpy.data.objects.get(nname)
        if obj is not None:
            w = obj.matrix_world.translation
            onboard_status_nodes[nname] = {
                "gltf_xyz": [round(w.x, 4), round(w.z, 4), round(-w.y, 4)],
                "physical_mm": [round(w.x / MM, 2), round(w.z / MM, 2), round(-w.y / MM, 2)],
            }

    piv_tx, _, piv_tz = house_to_three_mm(D["DOOR_PIVOT_X"], D["DOOR_PIVOT_Y"], 0.0)

    spec = {
        "schema_version": "4.0-demo2",
        "model_variant": "Demo 2 (SMALL24 / FINAL25)",
        "pcb_version": "3.1-DIY",
        "pcb_footprint_count": 53,
        "pcb_soldered_components": 49,
        "architecture": "pcb_direct_no_breadboard",
        "breadboard_used": False,
        "furniture_removed": True,
        "base_feet_count": 0,
        "garden_box_removed": True,
        "water_tank_removed": True,
        "wall_thinning_mm": 3.0,
        "honeycomb_cutouts_enabled": False,
        "honeycomb_cutout_count": int(honeycomb_count),
        "routed_wires_count": wire_count,
        "authoritative_module_count": 14,
        "contract_node_count": len(node_positions),
        "door_servo_mechanism": SG90_MECHANICAL_SPECS["drive_mechanism"],
        "door_hinge_pivot_house_mm": [D["DOOR_PIVOT_X"], D["DOOR_PIVOT_Y"]],
        "door_hinge_pivot_three_mm": [round(piv_tx, 2), 0.0, round(piv_tz, 2)],
        "sg90_horn_pivot_three_mm": [round(piv_tx, 2), 100.1, round(piv_tz, 2)],
        "model_file": "web/models/smarthome_villa.glb",
        "blend_file": "hardware/blender/smarthome_open_house.blend",
        "kicad_pcb_source": "hardware/kicad/smarthome_hub/3d/smarthome_hub.glb",
        "wire_routes_source": "hardware/wire_lengths.json",
        "units": "glTF meters (uniformly scaled 25x from 1:1 physical Demo 2 tabletop millimeters; synced to small2_demo_spec.py & wire_lengths.json)",
        "scale_mm_to_gltf": MM,
        "physical_scale_ratio": SCENE_SCALE,
        "house_to_three_transform": {
            "tx_mm": "hx - 140.0",
            "ty_mm": "hz",
            "tz_mm": "108.5 - hy",
        },
        "physical_dimensions_mm": {
            "flat_base_total": [280.0, 3.0, 217.0],
            "p01a_base_tech": [280.0, 3.0, 103.0],
            "p01b_base_house": [280.0, 3.0, 117.9],
            "open_cutaway_house": [268.0, 135.0, 100.0],
            "p15_tech_fascia": [206.0, 44.0, 3.0],
            "kicad_pcb_hub": [100.0, 17.3, 80.0],
            "nodemcu_esp8266": [25.4, 7.14, 49.4],
            "sg90_servo_body": [22.8, 22.5, 12.2],
            "sg90_servo_envelope": [32.2, 31.0, 12.2],
            "psu_5v_dc_jack": [14.0, 14.0, 21.0],
            "relay1_pump": [50.0, 18.5, 26.0],
            "relay2_speaker": [50.0, 18.5, 26.0],
            "sup07_dual_relay_caddy": [54.4, 11.4, 58.8],
            "pam8403_module": [21.0, 3.1, 18.0],
            "speaker_mini": [28.0, 28.0, 5.2],
            "pump_unit": [45.0, 33.0, 24.0],
            "sup15b_pump_cradle": [51.0, 22.0, 30.0],
            "buzzer_alarm": [12.0, 12.0, 9.5],
            "led_5mm_body": [8.6, 5.8, 5.8],
            "sensor_dht11": [7.1, 28.0, 14.0],
            "soil_probe_yl69": [1.6, 60.0, 20.0],
            "soil_lm393_board": [32.0, 12.0, 14.0],
            "sensor_mic_ky037": [35.0, 15.0, 13.1],
        },
        "bounding_box_gltf": {
            "min": [round(v, 4) for v in gmin],
            "max": [round(v, 4) for v in gmax],
            "extents": [round(gmax[i] - gmin[i], 4) for i in range(3)],
        },
        "camera_presets": {
            "overview": spherical_from_eye_target((160.0, 240.0, 355.0), (0.0, 40.0, 2.0)),
            "living":   spherical_from_eye_target((-15.0, 170.0, 135.0), (-38.0, 46.0, -48.0)),
            "bedroom":  spherical_from_eye_target((145.0, 165.0, 125.0), (92.0, 46.0, -52.0)),
            "door":     spherical_from_eye_target((-15.0, 115.0, 145.0), (-52.0, 62.0, -8.0)),
            "garden":   spherical_from_eye_target((160.0, 125.0, 205.0), (96.0, 20.0, 54.0)),
            "board":    spherical_from_eye_target((-46.0, 140.0, 185.0), (-42.0, 18.0, 54.0)),
        },
        "contract_nodes": node_positions,
        "onboard_status_led_nodes": onboard_status_nodes,
        "removed_devices": [
            "fan",
            "ac",
            "ir_vs1838b",
            "ir_led_940nm",
            "breadboard",
            "garden_box",
            "water_tank",
            "base_feet",
            *lw_policy.REMOVED_BLENDER_FURNITURE_PREFIXES,
        ],
        "removed_furniture_ids": list(lw_policy.REMOVED_FURNITURE_IDS),
    }
    OUT_SPEC.parent.mkdir(parents=True, exist_ok=True)
    OUT_SPEC.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(f"[SPEC] Wrote {OUT_SPEC}")


def _collect_callout_anchors_blender() -> dict[str, Any]:
    """Return exact Blender world positions of all 14 modules + PCB + NodeMCU + Demo 2 structural features."""
    bpy.context.view_layer.update()
    anchors: dict[str, Any] = {}
    obj_targets = {
        "SG90_DoorServo":     ("SG90_Body", Vector((0.0, 0.0, 0.0))),
        "sg90_horn_pivot":    ("SG90_WhiteHorn", Vector((0.0, 0.0, 0.0))),
        "main_door_leaf":     ("main_door_leaf", Vector((0.0, 0.0, 0.0))),
        "psu_5v_dc_jack":     ("DC022_ExtPlug_Barrel", Vector((0.0, 0.0, 0.0))),
        "kicad_pcb_hub":      ("kicad_pcb_hub", Vector((0.0, 0.0, 4.0 * MM))),
        "status_led_d4":      ("status_led_d4", Vector((0.0, 0.0, 0.0))),
        "resistor_r11":       ("resistor_r11", Vector((0.0, 0.0, 0.0))),
        "nodemcu_esp8266":    ("NodeMCU_ESP12_Shield", Vector((0.0, 0.0, 0.0))),
        "led_living_room":    ("LED_LR_Dome", Vector((0.0, 0.0, 0.0))),
        "led_bedroom":        ("LED_BR_Dome", Vector((0.0, 0.0, 0.0))),
        "buzzer_alarm":       ("Buzzer_CylBody", Vector((0.0, 0.0, 0.0))),
        "sensor_mic_ky037":   ("KY037_RedPCB", Vector((0.0, 0.0, 0.0))),
        "sensor_dht11":       ("DHT11_BlueGridBox", Vector((0.0, 0.0, 0.0))),
        "soil_lm393_board":   ("Soil_LM393_PCB", Vector((0.0, 0.0, 0.0))),
        "sensor_soil":        ("SoilProbe_Head", Vector((0.0, 0.0, 0.0))),
        "pump_unit":          ("Pump_WhiteBody", Vector((0.0, 0.0, 0.0))),
        "water_tube":         ("water_tube", Vector((0.0, 0.0, 0.0))),
        "speaker_mini":       ("Speaker_SilverRim", Vector((0.0, 0.0, 0.0))),
        "pam8403_module":     ("PAM8403_GreenPCB", Vector((0.0, 0.0, 0.0))),
        "relay1_pump":        ("Rly1_SongleCube", Vector((0.0, 0.0, 0.0))),
        "relay2_speaker":     ("Rly2_SongleCube", Vector((0.0, 0.0, 0.0))),
        "PCB_J1_Input":       ("PCB_CalloutMarker_J1", Vector((0.0, 0.0, 0.0))),
        "SUP07_CenterDiv":    ("SUP07_CenterDiv", Vector((0.0, 0.0, 0.0))),
        "P15_Fascia":         ("P15_USBCutaway", Vector((0.0, 0.0, 0.0))),
        "BaseSeam":           ("BaseSeam_Dovetail_2", Vector((0.0, 0.0, 0.0))),
        "BackWallLiving":     ("BackWallLiving", Vector((-55.0 * MM, 0.0, 46.0 * MM))),
    }
    for key, (oname, offset) in obj_targets.items():
        obj = bpy.data.objects.get(oname)
        if obj is None:
            continue
        if obj.type == "MESH":
            pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
            ctr = sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)
            anchors[key] = ctr + offset
        else:
            anchors[key] = obj.matrix_world.translation + offset
    return anchors


def _configure_eevee(w: int, h: int, exposure: float = -0.15) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
    scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"
    scene.view_settings.exposure = exposure


def render_demo2_studio_assets(
    clean_png: pathlib.Path,
    raw_dir: pathlib.Path,
    proj_json: pathlib.Path,
) -> None:
    """Render clean Demo 2 exterior iso, top cutaway raw, and overview banner raw + exact 2D projections (all <= 1500 px)."""
    scene = bpy.context.scene
    raw_dir.mkdir(parents=True, exist_ok=True)
    clean_png.parent.mkdir(parents=True, exist_ok=True)

    views = [
        ("clean_iso",        "Cam_Demo2_CleanIso",      1440, 960, (178.0, 248.0, 368.0), ( -2.0, 42.0,  0.0), 35.0, clean_png),
        ("cutaway_14modules","Cam_Demo2_Cutaway14",     1440, 900, (  2.0, 505.0, 185.0), (  2.0, 26.0, 12.0), 33.0, raw_dir / "raw_cutaway_14modules.png"),
        ("overview_banner",  "Cam_Demo2_OverviewBanner",1440, 960, (-192.0, 272.0, 388.0),(  4.0, 44.0,  2.0), 34.0, raw_dir / "raw_overview_banner.png"),
    ]

    projections: dict[str, Any] = {"views": {}}
    for vkey, cname, W, H, eye_mm, tgt_mm, lens_mm, out_png in views:
        _configure_eevee(W, H, exposure=-0.12)
        bpy.context.view_layer.update()
        cam = create_camera(cname, eye_mm, tgt_mm, lens_mm=lens_mm)
        scene.camera = cam
        out_png.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        print(f"[DEMO2 RENDER] {vkey} -> {out_png} ({W}x{H}, {out_png.stat().st_size:,} bytes)")

        anchors = _collect_callout_anchors_blender()
        pts_2d: dict[str, list[float]] = {}
        for akey, wpos in anchors.items():
            co = world_to_camera_view(scene, cam, wpos)
            px = round(float(co.x) * W, 1)
            py = round((1.0 - float(co.y)) * H, 1)
            pts_2d[akey] = [px, py, round(float(co.z), 3)]
        projections["views"][vkey] = {
            "raw_png": str(out_png),
            "resolution": [W, H],
            "points": pts_2d,
        }

    proj_json.parent.mkdir(parents=True, exist_ok=True)
    proj_json.write_text(json.dumps(projections, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[DEMO2 PROJ] Saved exact 2D projections to {proj_json}")


# ==============================================================================
# 6. DEBossed STL MACRO CLOSEUP RENDERER (6 SAMPLES -> engraved_samples.png)
# ==============================================================================
ENGRAVED_SAMPLES_SPEC: tuple[dict[str, Any], ...] = (
    {
        "code": "#01",
        "file": "P01A_BASE_TECH_piece1of2.stl",
        "title": "#01 · P01A_BASE_TECH (mảnh 1/2)",
        "subtitle": "Khắc chìm '01' mặt +Z (sâu 0.7 mm, cao 5.5 mm)",
        "face": "+Z",
        "target_mm": (74.5, 49.5, 3.0),
        "eye_offset_mm": (-8.0, -14.0, 34.0),
        "lens_mm": 62.0,
        "pla_rgba": (0.76, 0.85, 0.93, 1.0),
    },
    {
        "code": "#13",
        "file": "P08_DOOR_LEAF.stl",
        "title": "#13 · P08_DOOR_LEAF (cánh cửa 3 mm)",
        "subtitle": "Khắc chìm '13' mặt +Z (sâu 0.7 mm, cao 5.5 mm)",
        "face": "+Z",
        "target_mm": (28.0, 40.9, 3.0),
        "eye_offset_mm": (-7.0, -13.0, 32.0),
        "lens_mm": 64.0,
        "pla_rgba": (0.86, 0.78, 0.68, 1.0),
    },
    {
        "code": "#19",
        "file": "SUP05B_CARRIER_TENON_PEG.stl",
        "title": "#19 · SUP05B (chốt mộng 6×6×3 mm)",
        "subtitle": "Khắc chìm '19' đỉnh +Z (sâu 0.4 mm, cao 3.0 mm)",
        "face": "+Z",
        "target_mm": (3.0, 3.0, 3.0),
        "eye_offset_mm": (-2.5, -5.0, 12.5),
        "lens_mm": 65.0,
        "pla_rgba": (0.78, 0.86, 0.90, 1.0),
    },
    {
        "code": "#21",
        "file": "SUP07_DUAL_RELAY_CADDY.stl",
        "title": "#21 · SUP07_DUAL_RELAY_CADDY",
        "subtitle": "Khắc chìm '21' mặt hông trước −Y (sâu 0.6 mm)",
        "face": "-Y",
        "target_mm": (27.2, 0.0, 5.4),
        "eye_offset_mm": (-8.0, -34.0, 12.0),
        "lens_mm": 58.0,
        "pla_rgba": (0.72, 0.82, 0.95, 1.0),
    },
    {
        "code": "#24",
        "file": "SUP10_DOOR_MORTISE_HINGE.stl",
        "title": "#24 · SUP10_DOOR_MORTISE_HINGE (24A | 24B)",
        "subtitle": "Khắc chìm '24A' (khung) & '24B' (cánh) mặt +Z",
        "face": "+Z",
        "target_mm": (10.6, 5.4, 6.2),
        "eye_offset_mm": (-1.5, -15.0, 38.0),
        "lens_mm": 46.0,
        "pla_rgba": (0.94, 0.84, 0.68, 1.0),
    },
    {
        "code": "#30",
        "file": "SUP15B_PUMP_CRADLE.stl",
        "title": "#30 · SUP15B_PUMP_CRADLE (giá máy bơm)",
        "subtitle": "Khắc chìm '30' mặt hông trước −Y (sâu 0.7 mm)",
        "face": "-Y",
        "target_mm": (25.5, 0.0, 11.0),
        "eye_offset_mm": (-9.0, -40.0, 13.0),
        "lens_mm": 56.0,
        "pla_rgba": (0.72, 0.88, 0.92, 1.0),
    },
)


def _make_engraved_cavity_mat(name: str, pla_rgba: tuple[float, float, float, float]) -> Any:
    """Create a Cycles material with strong Ambient Occlusion cavity darkening so debossed digits pop crisply."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Metallic"].default_value = 0.02

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.only_local = True
    ao.inputs["Distance"].default_value = 1.6  # 1.6 mm in STL unit space (1 BU = 1 mm)

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.50
    ramp.color_ramp.elements[0].color = (0.04, 0.07, 0.13, 1.0)
    ramp.color_ramp.elements[1].position = 0.86
    ramp.color_ramp.elements[1].color = pla_rgba

    nt.links.new(ao.outputs["AO"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def render_engraved_stl_tiles(
    stl_dir: pathlib.Path,
    tiles_dir: pathlib.Path,
    only_indices: set[int] | None = None,
) -> None:
    """Import 6 debossed Demo 2 STLs into clean Cycles studio scenes and render macro closeup tiles."""
    tiles_dir.mkdir(parents=True, exist_ok=True)
    for idx, item in enumerate(ENGRAVED_SAMPLES_SPEC, 1):
        if only_indices is not None and idx not in only_indices:
            continue
        stl_path = stl_dir / item["file"]
        if not stl_path.exists():
            raise FileNotFoundError(f"Missing debossed STL: {stl_path}")

        clear_scene()
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
        scene.cycles.use_denoising = True
        scene.render.resolution_x = 460
        scene.render.resolution_y = 350
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"

        world = scene.world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.08, 0.11, 0.18, 1.0)
            bg.inputs["Strength"].default_value = 0.55

        # Import STL (1 BU = 1 mm directly)
        bpy.ops.wm.stl_import(filepath=str(stl_path))
        mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
        if not mesh_objs:
            raise RuntimeError(f"STL import produced no mesh: {stl_path}")
        mat = _make_engraved_cavity_mat(f"PLA_Engraved_{idx}", item["pla_rgba"])
        for obj in mesh_objs:
            obj.data.materials.clear()
            obj.data.materials.append(mat)

        # Target & camera
        tx, ty, tz = item["target_mm"]
        ox, oy, oz = item["eye_offset_mm"]
        tgt = Vector((tx, ty, tz))
        eye = Vector((tx + ox, ty + oy, tz + oz))

        cdata = bpy.data.cameras.new(f"Cam_STL_{idx}")
        cdata.lens = float(item["lens_mm"])
        cdata.clip_start = 0.1
        cdata.clip_end = 1000.0
        cam = bpy.data.objects.new(f"Cam_STL_{idx}", cdata)
        bpy.context.collection.objects.link(cam)
        cam.location = eye
        cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam

        # Raking directional SUN light to carve crisp shadows inside 0.4..0.7 mm debossed grooves
        sun_data = bpy.data.lights.new(name="RakingSun", type="SUN")
        sun_data.energy = 3.8
        sun_data.angle = math.radians(3.5)
        sun_obj = bpy.data.objects.new("RakingSun", sun_data)
        bpy.context.collection.objects.link(sun_obj)
        if item["face"] == "+Z":
            sun_dir = Vector((0.75, 0.55, -0.35))
        else:
            sun_dir = Vector((0.68, 0.36, -0.62))
        sun_obj.rotation_euler = sun_dir.to_track_quat("-Z", "Y").to_euler()

        # Soft opposite fill light so shadows stay readable
        fill_data = bpy.data.lights.new(name="SoftFill", type="SUN")
        fill_data.energy = 1.15
        fill_data.color = (0.86, 0.93, 1.0)
        fill_obj = bpy.data.objects.new("SoftFill", fill_data)
        bpy.context.collection.objects.link(fill_obj)
        fill_dir = Vector((-0.6, -0.4, -0.7)) if item["face"] == "+Z" else Vector((-0.6, 0.65, -0.3))
        fill_obj.rotation_euler = fill_dir.to_track_quat("-Z", "Y").to_euler()

        tile_path = tiles_dir / f"tile_{idx:02d}_{item['code'].lstrip('#')}.png"
        scene.render.filepath = str(tile_path)
        bpy.ops.render.render(write_still=True)
        print(f"[ENGRAVE TILE] {item['code']} {item['file']} -> {tile_path} ({tile_path.stat().st_size:,} bytes)")


# ==============================================================================
# 7. PILLOW ANNOTATOR & COMPOSITOR (SYSTEM PYTHON `--annotate-demo2`)
# ==============================================================================
def _load_font(size: int, bold: bool = False) -> Any:
    from PIL import ImageFont
    fonts_dir = pathlib.Path(r"C:\Windows\Fonts")
    candidates = (
        ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
    )
    for fn in candidates:
        fp = fonts_dir / fn
        if fp.exists():
            return ImageFont.truetype(str(fp), size=size)
    return ImageFont.load_default()


def _draw_callout_group(
    draw: Any,
    items: list[tuple[str, tuple[float, float], float, float, str, tuple[int, int, int]]],
    font: Any,
) -> None:
    """Two-pass callout drawing (Pass 1: all leader lines + dots; Pass 2: all pills + text) so no line crosses text."""
    prepared = []
    for text, anchor_xy, box_x, box_y, side, accent_rgb in items:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        pad_x, pad_y = 10, 6
        bw = tw + 2 * pad_x
        bh = th + 2 * pad_y
        if side == "right":
            x0, x1, edge_x = box_x - bw, box_x, box_x - bw
        else:
            x0, x1, edge_x = box_x, box_x + bw, box_x + bw
        y0, y1 = box_y - bh / 2.0, box_y + bh / 2.0
        prepared.append((text, anchor_xy, (x0, y0, x1, y1), edge_x, box_y, side, accent_rgb, pad_x, pad_y))

    # Pass 1: leader lines & target dots
    for _text, (ax, ay), _rect, edge_x, box_y, side, accent_rgb, _px, _py in prepared:
        elbow_x = edge_x + (16 if side == "left" else -16)
        pts = [(edge_x, box_y), (elbow_x, box_y), (ax, ay)]
        draw.line(pts, fill=(10, 15, 25, 235), width=4)
        draw.line(pts, fill=(*accent_rgb, 255), width=2)
        r = 5
        draw.ellipse((ax - r - 2, ay - r - 2, ax + r + 2, ay + r + 2), fill=(15, 23, 42, 240))
        draw.ellipse((ax - r, ay - r, ax + r, ay + r), fill=(255, 255, 255, 255), outline=(*accent_rgb, 255), width=2)

    # Pass 2: crisp opaque pills + text on top of all leader lines
    for text, _anchor, (x0, y0, x1, y1), _edge_x, _by, _side, accent_rgb, pad_x, pad_y in prepared:
        draw.rounded_rectangle((x0, y0, x1, y1), radius=6, fill=(15, 23, 42, 242), outline=(*accent_rgb, 255), width=2)
        draw.rounded_rectangle((x0 + 2, y0 + 2, x0 + 6, y1 - 2), radius=2, fill=(*accent_rgb, 255))
        draw.text((x0 + pad_x + 3, y0 + pad_y - 1), text, fill=(248, 250, 252, 255), font=font)


def annotate_demo2_outputs(
    raw_dir: pathlib.Path,
    proj_json: pathlib.Path,
    tiles_dir: pathlib.Path,
    cutaway_out: pathlib.Path,
    overview_out: pathlib.Path,
    engraved_out: pathlib.Path,
) -> None:
    """Compose labeled Demo 2 PNGs and 6-tile engraved STL composite (all <= 1500 px)."""
    from PIL import Image, ImageDraw

    proj = json.loads(proj_json.read_text(encoding="utf-8"))
    f_title = _load_font(22, bold=True)
    f_sub = _load_font(13, bold=False)
    f_pill = _load_font(14, bold=True)
    f_foot = _load_font(12, bold=False)

    # ------------------------------------------------------------------
    # 1. blender_cutaway_14modules.png (1440 x 900)
    # ------------------------------------------------------------------
    cut_info = proj["views"]["cutaway_14modules"]
    pts_c = cut_info["points"]
    im = Image.open(cut_info["raw_png"]).convert("RGBA")
    W, H = im.size
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # Top header banner & footer strip
    draw.rectangle((0, 0, W, 64), fill=(11, 18, 32, 235))
    draw.rectangle((0, 62, W, 65), fill=(56, 189, 248, 255))
    draw.text((20, 10), "Demo 2 (SMALL24/FINAL25) — Mặt Cắt 14 Mô-Đun, PCB Hub v3.1 & 40 Dây Nối 3D", fill=(248, 250, 252, 255), font=f_title)
    draw.text((20, 40), "Đế phẳng 280×217 mm (0 chân, 0 hộp vườn/bể nước) · Nhà đặc 3.0 mm (268×100×135 mm) · 40 dây 4.00–25.26 cm (tổng 568.50 cm ≤ 30 cm)", fill=(148, 163, 184, 255), font=f_sub)

    draw.rectangle((0, H - 30, W, H), fill=(11, 18, 32, 232))
    draw.text((20, H - 23), "Smart Home Voice AI · Demo 2 (SMALL24) · PCB Hub DIY v3.1 (53 FP / 49 LK + D4 STS/R11) · Khay đôi SUP07 · Giá bơm SUP15B · LM393 SUP14B · Kẹp YL-69 SUP19", fill=(203, 213, 225, 255), font=f_foot)

    left_callouts = [
        ("sensor_dht11",    "7. Cảm biến nhiệt/ẩm DHT11 (D2 · J13)",           140, (236, 72, 153)),
        ("led_living_room", "3. Đèn LED 5mm Phòng khách (D0 · SUP17)",         215, (250, 204, 21)),
        ("SG90_DoorServo",  "1. Servo SG90 đồng trục 1:1 (D1 · pivot 73,120.5)",295, (56, 189, 248)),
        ("sensor_mic_ky037","6. Cảm biến âm thanh KY-037 (D5 · J15)",          375, (244, 114, 182)),
        ("nodemcu_esp8266", "NodeMCU ESP8266 v2 Amica (U1/U2)",                545, (74, 222, 128)),
        ("kicad_pcb_hub",   "PCB Hub DIY v3.1 (53 FP · gắn trực tiếp SUP06)",  610, (34, 197, 94)),
        ("status_led_d4",   "LED trạng thái D4 STS (Đỏ 5mm · SD3/GPIO10 + R11)",675, (239, 68, 68)),
        ("PCB_J1_Input",    "Cầu đấu J1: Nguồn vào +5V / GND (từ DC-022)",     740, (248, 113, 113)),
        ("psu_5v_dc_jack",  "2. Nguồn 5V 2A + Giắc DC-022 & SUP16 (P15)",      818, (244, 63, 94)),
    ]
    right_callouts = [
        ("led_bedroom",     "4. Đèn LED 5mm Phòng ngủ (D4 · SUP17)",           160, (250, 204, 21)),
        ("buzzer_alarm",    "5. Còi báo động 5V TMB12A05 (D8 · SUP18)",        265, (168, 85, 247)),
        ("relay1_pump",     "13. Rơ-le 1 Bơm (D6 · Khay đôi SUP07 vách 2mm)",  410, (59, 130, 246)),
        ("pump_unit",       "10. Máy bơm chìm 5V (Giá SUP15B + ống Ø10mm)",    485, (14, 165, 233)),
        ("relay2_speaker",  "14. Rơ-le 2 Loa (D7 · Khay đôi SUP07)",           560, (239, 68, 68)),
        ("soil_lm393_board","8. Mạch so sánh đất LM393 (A0 · Khay sàn SUP14B)",635, (16, 185, 129)),
        ("sensor_soil",     "9. Đầu dò đất YL-69 (Kẹp đứng SUP19)",            710, (20, 184, 166)),
        ("pam8403_module",  "12. Mạch loa PAM8403 3W (Khay SUP08)",            785, (168, 85, 247)),
        ("speaker_mini",    "11. Loa mini 28mm (8Ω BTL · mặt nạ liền P15)",    842, (192, 132, 252)),
    ]
    cut_batch = []
    for akey, label, by, rgb in left_callouts:
        if akey in pts_c:
            cut_batch.append((label, (pts_c[akey][0], pts_c[akey][1]), 16.0, float(by), "left", rgb))
    for akey, label, by, rgb in right_callouts:
        if akey in pts_c:
            cut_batch.append((label, (pts_c[akey][0], pts_c[akey][1]), float(W - 16), float(by), "right", rgb))
    _draw_callout_group(draw, cut_batch, f_pill)

    out_im = Image.alpha_composite(im, ov).convert("RGB")
    cutaway_out.parent.mkdir(parents=True, exist_ok=True)
    out_im.save(cutaway_out, format="PNG", optimize=True)
    print(f"[ANNOTATE] Saved {cutaway_out} ({out_im.size[0]}x{out_im.size[1]}, {cutaway_out.stat().st_size:,} bytes)")

    # ------------------------------------------------------------------
    # 2. in3d_assembled_house.png (1440 x 960 labeled Demo 2 overview banner)
    # ------------------------------------------------------------------
    ov_info = proj["views"]["overview_banner"]
    pts_o = ov_info["points"]
    im2 = Image.open(ov_info["raw_png"]).convert("RGBA")
    W2, H2 = im2.size
    ov2 = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(ov2)

    d2.rectangle((0, 0, W2, 68), fill=(11, 18, 32, 238))
    d2.rectangle((0, 66, W2, 69), fill=(16, 185, 129, 255))
    d2.text((20, 10), "MÔ HÌNH NHÀ THÔNG MINH DEMO 2 (SMALL24 / FINAL25) — 280×217 mm · 34 CHI TIẾT · 53 BẢN THỂ · 7 KHAY IN", fill=(248, 250, 252, 255), font=_load_font(20, bold=True))
    d2.text((20, 41), "PCB Hub DIY v3.1 (53 FP / 49 LK + D4 STS & R11)  |  Đế phẳng 0 chân · 3 mộng đuôi én đồng phẳng  |  Nhà đặc 3.0 mm (268×100×135 mm)  |  0 ốc vít · 0 keo · 0 support", fill=(148, 163, 184, 255), font=f_sub)

    d2.rectangle((0, H2 - 34, W2, H2), fill=(11, 18, 32, 236))
    d2.text((20, H2 - 25), "Thông số Demo 2: Khổ in 220×220 mm (7 khay, 0 support) · 40 dây nối 4.00–25.26 cm (tổng 568.50 cm, 40/40 ≤ 30 cm) · Khắc số SSOT 01..34 trên 100% chi tiết", fill=(203, 213, 225, 255), font=f_foot)

    ov_left = [
        ("SG90_DoorServo",   "Cửa chính 1:1 · SG90 đồng tâm (pivot 73.0, 120.5)", 150, (56, 189, 248)),
        ("BackWallLiving",   "Vách đặc 3.0 mm (268×100×135 · 0 tổ ong)",          245, (250, 204, 21)),
        ("kicad_pcb_hub",    "PCB Hub v3.1 (53 FP + D4/R11) · Khay SUP06",        565, (34, 197, 94)),
        ("psu_5v_dc_jack",   "Mặt nạ liền mảnh P15 (206×44) · DC-022 + Loa",      710, (244, 63, 94)),
        ("BaseSeam",         "Đế phẳng 280×217 (0 chân · 3 mộng Y=103 mm)",       835, (96, 165, 250)),
    ]
    ov_right = [
        ("buzzer_alarm",     "Còi SUP18 + 2× LED 5mm SUP17 + DHT11 SUP12",        155, (168, 85, 247)),
        ("pump_unit",        "Giá bơm SUP15B (rãnh ống Ø10 · bỏ bể nước)",        465, (14, 165, 233)),
        ("SUP07_CenterDiv",  "Khay đôi 2 Relay SUP07 (vách cách điện 2 mm)",      565, (59, 130, 246)),
        ("soil_lm393_board", "Khay sàn LM393 SUP14B + Kẹp đứng YL-69 SUP19",      685, (16, 185, 129)),
        ("pam8403_module",   "Khay loa PAM8403 SUP08 + Loa 28 mm SUP09",          815, (192, 132, 252)),
    ]
    ov_batch = []
    for akey, label, by, rgb in ov_left:
        if akey in pts_o:
            ov_batch.append((label, (pts_o[akey][0], pts_o[akey][1]), 16.0, float(by), "left", rgb))
    for akey, label, by, rgb in ov_right:
        if akey in pts_o:
            ov_batch.append((label, (pts_o[akey][0], pts_o[akey][1]), float(W2 - 16), float(by), "right", rgb))
    _draw_callout_group(d2, ov_batch, f_pill)

    out_im2 = Image.alpha_composite(im2, ov2).convert("RGB")
    overview_out.parent.mkdir(parents=True, exist_ok=True)
    out_im2.save(overview_out, format="PNG", optimize=True)
    print(f"[ANNOTATE] Saved {overview_out} ({out_im2.size[0]}x{out_im2.size[1]}, {overview_out.stat().st_size:,} bytes)")

    # ------------------------------------------------------------------
    # 3. engraved_samples.png (1440 x 900 composite of 6 macro debossed STL tiles)
    # ------------------------------------------------------------------
    CW, CH = 1440, 900
    canvas = Image.new("RGB", (CW, CH), (13, 19, 33))
    cd = ImageDraw.Draw(canvas)

    cd.rectangle((0, 0, CW, 68), fill=(15, 23, 42))
    cd.rectangle((0, 66, CW, 69), fill=(56, 189, 248))
    cd.text((22, 10), "DEMO 2 (SMALL24) — KIỂM CHỨNG KHẮC CHÌM MÃ SỐ SSOT (01..34) TRÊN FILE STL THỰC TẾ", fill=(248, 250, 252), font=_load_font(20, bold=True))
    cd.text((22, 41), "6 mẫu chi tiết cắt từ bộ 34 file STL khắc chìm (_demo2_numbered/parts/) · Chiều sâu 0.4–0.7 mm · Thành còn lại ≥ 1.4 mm · Không cần support khi in", fill=(148, 163, 184), font=f_sub)

    pad_x, pad_y = 20, 82
    gap_x, gap_y = 14, 14
    card_w = (CW - 2 * pad_x - 2 * gap_x) // 3  # 457
    card_h = (CH - pad_y - 38 - gap_y) // 2     # 383
    f_card_t = _load_font(14, bold=True)
    f_card_s = _load_font(12, bold=False)

    for idx, item in enumerate(ENGRAVED_SAMPLES_SPEC):
        row = idx // 3
        col = idx % 3
        x0 = pad_x + col * (card_w + gap_x)
        y0 = pad_y + row * (card_h + gap_y)

        cd.rounded_rectangle((x0, y0, x0 + card_w, y0 + card_h), radius=8, fill=(22, 32, 51), outline=(56, 189, 248), width=2)
        tile_path = tiles_dir / f"tile_{idx+1:02d}_{item['code'].lstrip('#')}.png"
        if tile_path.exists():
            t_im = Image.open(tile_path).convert("RGB")
            img_w = card_w - 12
            img_h = card_h - 56
            t_resized = t_im.resize((img_w, img_h), Image.Resampling.LANCZOS)
            canvas.paste(t_resized, (x0 + 6, y0 + 6))

        # Caption bar inside card
        cap_y = y0 + card_h - 46
        cd.rectangle((x0 + 2, cap_y, x0 + card_w - 2, y0 + card_h - 2), fill=(15, 23, 42))
        cd.text((x0 + 12, cap_y + 5), item["title"], fill=(248, 250, 252), font=f_card_t)
        cd.text((x0 + 12, cap_y + 24), item["subtitle"], fill=(125, 211, 252), font=f_card_s)

    cd.rectangle((0, CH - 28, CW, CH), fill=(11, 18, 32))
    cd.text((22, CH - 21), "Nguồn SSOT: hardware/in 3 d/demo_small24/part_codes_ssot.json · Render Cycles 3D trực tiếp từ 6 file STL khắc chìm (_demo2_numbered/parts/)", fill=(148, 163, 184), font=f_foot)

    engraved_out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(engraved_out, format="PNG", optimize=True)
    print(f"[ANNOTATE] Saved {engraved_out} ({CW}x{CH}, {engraved_out.stat().st_size:,} bytes)")


# ==============================================================================
# 8. CLI ENTRYPOINT (BLENDER BUILD / EXPORT / RENDER + SYSTEM PYTHON ANNOTATE)
# ==============================================================================
def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]

    def _get_arg(flag: str, default: pathlib.Path | None = None) -> pathlib.Path | None:
        if flag in args:
            idx = args.index(flag)
            if idx + 1 < len(args):
                return pathlib.Path(args[idx + 1])
        return default

    raw_dir = _get_arg("--raw-dir", REPO_ROOT / "hardware" / "blender" / "_demo2_raw")
    proj_json = _get_arg("--proj-json", REPO_ROOT / "hardware" / "blender" / "render_projections_demo2.json")
    tiles_dir = _get_arg("--tiles-dir", REPO_ROOT / "hardware" / "blender" / "_engraved_tiles")
    clean_png = _get_arg("--clean-png", DEFAULT_CLEAN_PNG)
    cutaway_png = _get_arg("--cutaway-png", DEFAULT_CUTAWAY_PNG)
    overview_png = _get_arg("--overview-banner-png", DEFAULT_OVERVIEW_BANNER_PNG)
    engraved_png = _get_arg("--engraved-samples-png", DEFAULT_ENGRAVED_PNG)
    stl_dir = _get_arg("--stl-dir", DEFAULT_DEMO2_STL_DIR)

    if "--annotate-demo2" in args:
        assert raw_dir and proj_json and tiles_dir and cutaway_png and overview_png and engraved_png
        annotate_demo2_outputs(
            raw_dir=raw_dir,
            proj_json=proj_json,
            tiles_dir=tiles_dir,
            cutaway_out=cutaway_png,
            overview_out=overview_png,
            engraved_out=engraved_png,
        )
        return

    if not HAS_BPY:
        raise RuntimeError("This mode requires Blender 5.2 (bpy). Run with blender.exe --background --python ...")

    if "--engraved-only" in args:
        assert stl_dir and tiles_dir
        render_engraved_stl_tiles(stl_dir=stl_dir, tiles_dir=tiles_dir)
        return

    clear_scene()
    mats = build_materials()
    _arch, honeycomb_count = build_open_cutaway_house(mats)
    import_kicad_pcb_and_nodemcu(mats)
    build_hardware_devices_and_sensors(mats)
    _harness, wire_count = build_routed_40_wires(mats)
    convert_curves_to_meshes()
    setup_studio_lighting()

    cam_default = create_camera("Camera", (145.0, 225.0, 330.0), (0.0, 34.0, 8.0), lens_mm=38.0)
    bpy.context.scene.camera = cam_default

    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[BLEND] Saved {OUT_BLEND} ({OUT_BLEND.stat().st_size:,} bytes)")

    write_scene_spec(wire_count, honeycomb_count=honeycomb_count)

    # Export optimized PBR GLB (exclude lights & cameras)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.type not in ("CAMERA", "LIGHT"):
            obj.select_set(True)

    OUT_GLB.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    print(f"[GLB] Exported {OUT_GLB} ({OUT_GLB.stat().st_size:,} bytes / {OUT_GLB.stat().st_size / (1024*1024):.3f} MB)")

    if "--demo2-renders" in args:
        assert clean_png and raw_dir and proj_json
        render_demo2_studio_assets(clean_png=clean_png, raw_dir=raw_dir, proj_json=proj_json)
        if "--with-engraved" in args and stl_dir and tiles_dir:
            only_idx = None
            if "--only-tile" in args:
                oi = args.index("--only-tile")
                if oi + 1 < len(args):
                    only_idx = {int(x) for x in args[oi + 1].split(",") if x.strip()}
            render_engraved_stl_tiles(stl_dir=stl_dir, tiles_dir=tiles_dir, only_indices=only_idx)


if __name__ == "__main__":
    main()
