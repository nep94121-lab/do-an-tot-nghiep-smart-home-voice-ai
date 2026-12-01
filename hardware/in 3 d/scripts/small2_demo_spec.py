"""Single-source-of-truth parametric spec for SMALL24 Demo 2 (ultra-compact solid 3D-print house).

Design contract (Demo 2 on top of Demo 1 commit 064edf1):
  - Packed rectangular tech base P01A_BASE_TECH: 280.0 x 103.0 mm (2 pieces <= 149x103 -> both fit on 1 bed).
    * Remove P16_PCB_PLATE & 4x SUP05: mount SUP06 (104x84) directly onto P01A via 4x SUP05B (10 mm under-PCB).
    * Place 2x 5V relays side-by-side inside a single dual caddy SUP07_DUAL_RELAY (2.0 mm insulating divider).
    * Replace entire garden/water box (P09..P14, SUP15) with compact pump-only cradle SUP15B_PUMP_CRADLE
      (with Dia 10 mm tube exit), floor tray SUP14B_LM393_BASE_TRAY, and vertical clip SUP19_SOIL_PROBE_CLIP.
    * Compact single-piece front fascia P15_TECH_FASCIA (206 x 47 mm): DC-022 + 3mm Power LED + USB cutaway + 28mm speaker.
  - Remove ALL stand-off base feet (SUP04 = 0) and underside P17_BASE_JOINER (= 0); join P01A <-> P01B with
    3 coplanar 4.0 mm flat dovetails at Y_SEAM = 103.0 so bottom face is 100% flat at Z_min = -3.0 mm.
  - Shrink house to match new base: P01B 280.0 x 117.9 mm (2 pieces), House 268 x 100 x 135 mm
    (Living Room 190 mm preserved for SG90 + KY-037, Bedroom 78 mm, depth 100 mm -> 30.2 mm clearance behind 92-deg door).
  - Keep entire coaxial SG90 door drivetrain strictly 1:1 (rigid translation (-4.0, -81.0, 0.0) to pivot (73.0, 120.5)).
  - Solid 3.0 mm everywhere: 0 honeycomb/hex/lattice cutouts, 0 coffered 2.2 mm recesses.
  - Bed envelope: 220 x 220 x 250 mm (5 mm margin -> 210 x 210 x 245 mm usable).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import pathlib
import sys
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PRINT3D_ROOT = SCRIPT_DIR.parent
HARDWARE_ROOT = PRINT3D_ROOT.parent
MICA_DIR = HARDWARE_ROOT / "mica"

for _p in (str(SCRIPT_DIR), str(MICA_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import kicad_pcb_ssot as pcb_ssot
import mica_design as md
import print_domain as pd_mod


DEFAULT_DEMO2_OUT_DIR = pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\DEMO_NHA_GON_2_20261201")
DEMO2_REPO_META_DIR = PRINT3D_ROOT / "demo_small24" / "build_meta"

FORBIDDEN_DEMO2_DIR_TOKENS: tuple[str, ...] = (
    "\\in 3 d\\parts",
    "\\in 3 d\\plates",
    "\\in 3 d\\build_meta",
    "\\in 3 d\\demo_small23",
    "\\desktop\\in 3 d",
    "demo_nha_nho_20261201",
    "huong_dan_lap_mo_hinh_3d",
    "mach_hub_diy",
    "\\huong_dan",
    "benmark",
    "đồ án tốt nghiệp",
)


def assert_safe_demo2_out_dir(out_dir: pathlib.Path) -> pathlib.Path:
    """Hard guard: reject legacy repo STL/plates, Demo 1 output, or any protected Desktop folder."""
    resolved = out_dir.resolve()
    low = str(resolved).lower()
    if resolved in (
        (PRINT3D_ROOT / "parts").resolve(),
        (PRINT3D_ROOT / "plates").resolve(),
        (PRINT3D_ROOT / "build_meta").resolve(),
        (PRINT3D_ROOT / "demo_small23").resolve(),
        PRINT3D_ROOT.resolve(),
    ):
        raise ValueError(f"Refusing to overwrite legacy/demo1 repo folder: {resolved}")
    for tok in FORBIDDEN_DEMO2_DIR_TOKENS:
        if tok in low:
            raise ValueError(f"Refusing to write inside protected path ({tok}): {resolved}")
    return resolved


# ---------------------------------------------------------------------------
# Slicer Policy for Solid 220x220 Demo 2 (Baked into every .3mf)
# ---------------------------------------------------------------------------
SLICER_DEMO2_GLOBAL_CONFIG: dict[str, str] = {
    "bed_shape": "0x0,220x0,220x220,0x220",
    "max_print_height": "250",
    "nozzle_diameter": "0.4",
    "filament_diameter": "1.75",
    "filament_density": "1.24",
    "layer_height": "0.2",
    "first_layer_height": "0.2",
    "perimeters": "3",
    "fill_density": "20%",
    "fill_pattern": "rectilinear",
    "top_solid_layers": "4",
    "bottom_solid_layers": "4",
    "top_solid_min_thickness": "0.8",
    "bottom_solid_min_thickness": "0.8",
    "support_material": "0",
    "skirts": "1",
    "skirt_distance": "2",
    "elefant_foot_compensation": "0.15",
}

SOLID_100PCT_DEMO2_PARTS: frozenset[str] = frozenset({
    "P07_SERVO_SHELF",
    "P08_DOOR_LEAF",
    "SUP01_CORNER_CLIP_WALL",
    "SUP01B_T_CLIP_WALL",
    "SUP02_CORNER_CLIP_LOW",
    "SUP03_SEAM_U_CLIP",
    "SUP05B_CARRIER_TENON_PEG",
    "SUP06_HUB_PCB_SNAP_CARRIER",
    "SUP07_DUAL_RELAY_CADDY",
    "SUP08_PAM8403_SNAP_TRAY",
    "SUP09_SPEAKER_SNAP_RETAINER",
    "SUP10_DOOR_MORTISE_HINGE",
    "SUP10B_DOOR_HORN_COUPLER",
    "SUP11_SG90_SNAP_SADDLE",
    "SUP12_DHT11_SNAP_CRADLE",
    "SUP13_KY037_SNAP_CRADLE",
    "SUP14B_LM393_BASE_TRAY",
    "SUP15B_PUMP_CRADLE",
    "SUP16_DC022_STRAIN_RELIEF",
    "SUP17_LED5MM_RETAINING_COLLAR",
    "SUP18_BUZZER_SNAP_COLLAR",
    "SUP19_SOIL_PROBE_CLIP",
})


def get_demo2_object_slicer_overrides(part_id: str, kind: str = "panel") -> dict[str, str]:
    _ = kind
    if part_id in SOLID_100PCT_DEMO2_PARTS:
        return {"fill_density": "100%"}
    return {}


def get_demo2_effective_slicer_settings(part_id: str, kind: str = "panel") -> dict[str, str]:
    eff = dict(SLICER_DEMO2_GLOBAL_CONFIG)
    eff.update(get_demo2_object_slicer_overrides(part_id, kind))
    return eff


def format_demo2_slic3r_pe_config() -> str:
    lines = ["; generated by PrusaSlicer 2.9.7+win64 on 2026-12-01 at 14:00:00 UTC"]
    for key, val in SLICER_DEMO2_GLOBAL_CONFIG.items():
        lines.append(f"; {key} = {val}")
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class Demo2PrintConfig(pd_mod.PrintConfig):
    bed_x: float = 220.0
    bed_y: float = 220.0
    bed_z: float = 250.0
    bed_margin: float = 5.0
    plate_spacing: float = 3.0
    T_mm: float = 3.0
    tab_clr: float = 0.25


# ---------------------------------------------------------------------------
# Authoritative Demo 2 Dimensional Constants (280.0 x 217.0 rectangular base)
# ---------------------------------------------------------------------------
DEMO2_DIMS: dict[str, float] = {
    "BASE_L": 280.0,
    "BASE_W": 217.0,
    "Y_SEAM": 103.0,
    "Y_SEAM_DT_DEPTH": 4.0,
    "Y_SEAM_DT_NECK": 5.5,
    "Y_SEAM_DT_HEAD": 8.0,
    "X_L": 6.0,
    "X_M": 196.0,         # Living Room width 190.0 mm preserved for 1:1 SG90 + KY-037
    "X_R": 274.0,         # Bedroom outer width 78.0 mm
    "HOUSE_L": 268.0,
    "Y_F": 111.0,
    "Y_B": 211.0,
    "HOUSE_D": 100.0,
    "WALL_H": 135.0,
    "CUT_H": 34.0,
    "DOOR_W": 60.0,       # 1:1 preserved
    "DOOR_H": 104.0,      # 1:1 preserved
    "DOOR_SHIFT_X": -4.0, # 6.0 - 10.0
    "DOOR_SHIFT_Y": -81.0,# 111.0 - 192.0
    "DOOR_PIVOT_X": 73.0, # 77.0 - 4.0
    "DOOR_PIVOT_Y": 120.5,# 201.5 - 81.0
    # Tech fascia P15 (single 206 x 47 mm piece!)
    "TX_0": 4.0,
    "TX_L": 206.0,
    "TY_F": 3.0,
    "DC_X": 22.0,
    "DC_Z": 22.0,
    "LED_PWR_X": 22.0,
    "LED_PWR_Z": 36.0,
    "SPK_X": 183.0,
    "SPK_Z": 24.0,
    # Packed tech base module centers (Z=0 is top of P01A)
    "PCB_X": 94.0,
    "PCB_Y": 54.5,
    "PCB_Z0": 10.0,       # Direct SUP06 on P01A (10 mm clearance underneath PCB)
    "DUAL_RLY_X": 179.2,
    "DUAL_RLY_Y": 67.1,
    "RLY1_Y": 81.3,       # Rear bay (Pump D6)
    "RLY2_Y": 52.9,       # Front bay (Audio D7) -> 28.4 mm pitch, 2.0 mm solid divider wall
    "PAM_X": 230.4,
    "PAM_Y": 18.5,
    "LM393_X": 230.6,
    "LM393_Y": 44.2,
    "PUMP_X": 237.9,
    "PUMP_Y": 74.4,
    "SOIL_X": 261.4,
    "SOIL_Y": 33.0,
    # Wall-mounted house sensors
    "BUZZER_Z": 118.0,
    "BUZZ_RELIEF_U": 22.0,
    "BUZZ_RELIEF_V": 102.0,
    "LED_LR_U": 34.0,
    "LED_BR_U": 60.0,
    "LED_Z": 114.0,
    "DHT11_U": 77.0,
    "DHT11_Z": 76.0,
    "CABLE_FRONT_BR_U": 224.0,
}

# Coplanar Y_SEAM flat dovetail centers (X) replacing underside P17_BASE_JOINER & SUP04 feet
Y_SEAM_DOVETAIL_XS: tuple[float, ...] = (24.0, 110.0, 237.0)


def get_y_seam_dovetails(cfg: Demo2PrintConfig | None = None) -> tuple[pd_mod.DovetailJointSpec, ...]:
    cfg = cfg or Demo2PrintConfig()
    return tuple(
        pd_mod.DovetailJointSpec(
            axis="V",
            cut_pos=DEMO2_DIMS["Y_SEAM"],
            center_along=xc,
            depth=DEMO2_DIMS["Y_SEAM_DT_DEPTH"],
            neck_w=DEMO2_DIMS["Y_SEAM_DT_NECK"],
            head_w=DEMO2_DIMS["Y_SEAM_DT_HEAD"],
            clearance=cfg.dovetail_clearance,
            male_side=+1,  # male protrudes -Y from P01B into P01A female cutout -> P01A stays <= 103.0 mm!
        )
        for xc in Y_SEAM_DOVETAIL_XS
    )


# ---------------------------------------------------------------------------
# Demo 2 Hardware Specs (All 17 hardware items with exact datasheet sizes)
# ---------------------------------------------------------------------------
def build_small2_demo_hardware_parts() -> list[md.HardwarePartSpec]:
    D = DEMO2_DIMS
    dx, dy = D["DOOR_SHIFT_X"], D["DOOR_SHIFT_Y"]
    out: list[md.HardwarePartSpec] = []
    for h in md.HARDWARE_PARTS:
        pid = h.part_id
        if pid == "HW_PCB":
            c = (D["PCB_X"], D["PCB_Y"], D["PCB_Z0"] + 0.8)
            sz = h.size_xyz
        elif pid == "HW_NODEMCU":
            # U1/U2 centered at pcb_local x=48.43 (-1.57 from PCB center), y=59.0 (+19.0 from PCB center? Wait: center is 40..59)
            # In mica_design, NodeMCU sat at PCB center; real KiCad U1/U2 center is (48.43, 49.7) -> align cleanly inside PCB
            c = (D["PCB_X"] - 1.57, D["PCB_Y"] + 9.7, D["PCB_Z0"] + 1.6 + 8.5 + 3.55)
            sz = h.size_xyz
        elif pid == "HW_RELAY1":
            c = (D["DUAL_RLY_X"], D["RLY1_Y"], 17.25)
            sz = h.size_xyz
        elif pid == "HW_RELAY2":
            c = (D["DUAL_RLY_X"], D["RLY2_Y"], 17.25)
            sz = h.size_xyz
        elif pid == "HW_PAM8403":
            c = (D["PAM_X"], D["PAM_Y"], 6.5)
            sz = h.size_xyz
        elif pid == "HW_SPEAKER":
            c = (D["SPK_X"], D["TY_F"] + 5.6, D["SPK_Z"])
            sz = h.size_xyz
        elif pid == "HW_DC_JACK":
            c = (D["DC_X"], D["TY_F"] + 9.5, D["DC_Z"])
            sz = h.size_xyz
        elif pid == "HW_LED_PWR":
            c = (D["LED_PWR_X"], D["TY_F"] + 1.5, D["LED_PWR_Z"])
            sz = h.size_xyz
        elif pid == "HW_SG90":
            c = (71.5 + dx, 201.5 + dy, 118.65)
            sz = h.size_xyz
        elif pid == "HW_BUZZER":
            c = (D["X_M"], D["Y_F"] + 4.8, D["BUZZER_Z"])
            sz = h.size_xyz
        elif pid == "HW_LED_LR":
            c = (D["X_M"] - 3.0, D["Y_F"] + D["LED_LR_U"], D["LED_Z"])
            sz = h.size_xyz
        elif pid == "HW_LED_BR":
            c = (D["X_M"] + 3.0, D["Y_F"] + D["LED_BR_U"], D["LED_Z"])
            sz = h.size_xyz
        elif pid == "HW_DHT11":
            c = (D["X_M"] - 5.0, D["Y_F"] + D["DHT11_U"], D["DHT11_Z"] + 4.0)
            sz = h.size_xyz
        elif pid == "HW_KY037":
            c = (168.0 + dx, 201.6 + dy, 26.0)
            sz = h.size_xyz
        elif pid == "HW_SOIL_PROBE":
            # Vertical probe inserted into SUP19 slot (Z=5..65)
            c = (D["SOIL_X"], D["SOIL_Y"], 35.0)
            sz = (1.6, 20.0, 60.0)
        elif pid == "HW_LM393":
            # Horizontal board seated in SUP14B floor tray (Z=4.8..16.8)
            c = (D["LM393_X"], D["LM393_Y"], 10.8)
            sz = (32.0, 14.0, 12.0)
        elif pid == "HW_PUMP":
            # Horizontal mini submersible pump along X inside SUP15B cradle (Z=4.8..37.8)
            c = (D["PUMP_X"], D["PUMP_Y"], 21.3)
            sz = (45.0, 24.0, 33.0)
        else:
            c, sz = h.center_xyz, h.size_xyz
        out.append(md.HardwarePartSpec(
            part_id=h.part_id, name=h.name, room=h.room, mount_panel=h.mount_panel,
            fasteners=h.fasteners, center_xyz=tuple(round(v, 3) for v in c), size_xyz=sz,
            color_rgb=h.color_rgb, datasheet_dims=h.datasheet_dims,
            source_name=h.source_name, source_url=h.source_url,
        ))
    return out


def check_demo2_hardware_clearances(
    min_cluster_gap_mm: float = 5.0,
    min_relay_pair_gap_mm: float = 2.0,
) -> dict[str, Any]:
    """Verify packed-layout 3D bounding-box wiring clearances between all non-mated hardware modules."""
    hw_parts = build_small2_demo_hardware_parts()
    mated_pairs = {frozenset(("HW_PCB", "HW_NODEMCU"))}
    relay_pair = frozenset(("HW_RELAY1", "HW_RELAY2"))

    min_cluster = float("inf")
    min_cluster_pair = ("", "")
    relay_gap = 0.0
    violations: list[dict[str, Any]] = []
    pair_count = 0

    for i in range(len(hw_parts)):
        a = hw_parts[i]
        ax0, ay0, az0 = (a.center_xyz[k] - a.size_xyz[k] / 2.0 for k in range(3))
        ax1, ay1, az1 = (a.center_xyz[k] + a.size_xyz[k] / 2.0 for k in range(3))
        for j in range(i + 1, len(hw_parts)):
            b = hw_parts[j]
            pair_set = frozenset((a.part_id, b.part_id))
            if pair_set in mated_pairs:
                continue
            pair_count += 1
            bx0, by0, bz0 = (b.center_xyz[k] - b.size_xyz[k] / 2.0 for k in range(3))
            bx1, by1, bz1 = (b.center_xyz[k] + b.size_xyz[k] / 2.0 for k in range(3))
            gx = max(0.0, bx0 - ax1, ax0 - bx1)
            gy = max(0.0, by0 - ay1, ay0 - by1)
            gz = max(0.0, bz0 - az1, az0 - bz1)
            gap_cheb = max(gx, gy, gz)
            gap_euclid = math.sqrt(gx * gx + gy * gy + gz * gz)
            if pair_set == relay_pair:
                relay_gap = gap_cheb
                if gap_cheb < min_relay_pair_gap_mm - 1e-6:
                    violations.append({
                        "pair": [a.part_id, b.part_id],
                        "gap_cheb_mm": round(gap_cheb, 3),
                        "required_mm": min_relay_pair_gap_mm,
                    })
            else:
                if gap_cheb < min_cluster:
                    min_cluster = gap_cheb
                    min_cluster_pair = (a.part_id, b.part_id)
                if gap_cheb < min_cluster_gap_mm - 1e-6:
                    violations.append({
                        "pair": [a.part_id, b.part_id],
                        "gap_cheb_mm": round(gap_cheb, 3),
                        "gap_euclid_mm": round(gap_euclid, 3),
                        "required_mm": min_cluster_gap_mm,
                        "axis_gaps": [round(gx, 3), round(gy, 3), round(gz, 3)],
                    })

    return {
        "hardware_count": len(hw_parts),
        "checked_pairs": pair_count,
        "excluded_mated_pairs": [["HW_PCB", "HW_NODEMCU"]],
        "required_min_cluster_gap_mm": min_cluster_gap_mm,
        "required_min_relay_pair_gap_mm": min_relay_pair_gap_mm,
        "measured_min_cluster_gap_mm": round(min_cluster, 3),
        "closest_cluster_pair": list(min_cluster_pair),
        "measured_relay_pair_gap_mm": round(relay_gap, 3),
        "violations": violations,
        "passed": len(violations) == 0,
    }


# ---------------------------------------------------------------------------
# Parametric Builders for All 10 Demo 2 Source Panels (14 Pieces Total)
# Removed vs Demo 1: P09..P14 (garden/tank), P16 (PCB subplate), P17 (underside joiners)
# ---------------------------------------------------------------------------
def build_small2_demo_design() -> tuple[list[md.PanelSpec], list[md.JointPair]]:
    orig_panels, _ = md.build_design()
    orig_map = {ps.panel_id: ps for ps in orig_panels}

    D = DEMO2_DIMS
    BASE_L = D["BASE_L"]      # 280.0
    BASE_W = D["BASE_W"]      # 217.0
    Y_SEAM = D["Y_SEAM"]      # 103.0
    X_L, X_M, X_R = D["X_L"], D["X_M"], D["X_R"]
    HOUSE_L = D["HOUSE_L"]    # 268.0
    Y_F, Y_B = D["Y_F"], D["Y_B"]
    HOUSE_D = D["HOUSE_D"]    # 100.0
    WALL_H = D["WALL_H"]      # 135.0
    CUT_H = D["CUT_H"]        # 34.0
    DOOR_W = D["DOOR_W"]      # 60.0
    DOOR_H = D["DOOR_H"]      # 104.0
    TX_0, TX_L, TY_F = D["TX_0"], D["TX_L"], D["TY_F"]

    TAB_W = 18.0
    TAB_MID = 22.0
    TAB_G = 14.0

    # Verified tab coordinates (clear of all cuts, doors, holes, and Y_SEAM dovetails)
    fascia_base_xs = [24.0, 104.0, 183.0]
    back_base_xs = [42.0, 108.0, 224.0, 254.0]
    side_base_ys = [139.0, 183.0]
    front_base_xs = [52.0, 162.0, 252.0]
    mid_base_ys = [188.0]  # single strong 22 mm tab in rear solid section u=58..97

    rear_vert_zs = [24.0, 67.0, 110.0]
    front_corner_zs = [17.0]
    mid_front_zs = [32.0, 76.0]

    panels: list[md.PanelSpec] = []
    joints: list[md.JointPair] = []

    def _add_base_slot_x(slot_list: list[md.RectOp], base_pid: str, prefix: str, src_panel: str, xs: list[float], y_ctr: str, tw: float) -> None:
        for idx, xc in enumerate(xs, 1):
            jid = f"J_{src_panel}_{base_pid}_{idx}"
            slot_list.append(md.RectOp(
                name=f"Slot_{prefix}_{idx}",
                u0=f"{xc} - ({tw} + Params.tab_clr) / 2.0",
                v0=f"({y_ctr}) - Params.slot_w / 2.0",
                du=f"{tw} + Params.tab_clr",
                dv="Params.slot_w",
                kind="slot",
                note=f"Receives {src_panel} bottom tab #{idx}",
                joint_id=jid,
            ))
            joints.append(md.JointPair(
                jid, src_panel, base_pid, "X",
                (xc, y_ctr, "-(Params.T_mm / 2.0)"),
                tw, f"{tw} + Params.tab_clr", "Params.T_mm", "Params.slot_w", "slot",
            ))

    def _add_base_slot_y(slot_list: list[md.RectOp], base_pid: str, prefix: str, src_panel: str, x_ctr: str, ys: list[float], tw: float) -> None:
        for idx, yc in enumerate(ys, 1):
            jid = f"J_{src_panel}_{base_pid}_{idx}"
            slot_list.append(md.RectOp(
                name=f"Slot_{prefix}_{idx}",
                u0=f"({x_ctr}) - Params.slot_w / 2.0",
                v0=f"{yc} - ({tw} + Params.tab_clr) / 2.0",
                du="Params.slot_w",
                dv=f"{tw} + Params.tab_clr",
                kind="slot",
                note=f"Receives {src_panel} bottom tab #{idx}",
                joint_id=jid,
            ))
            joints.append(md.JointPair(
                jid, src_panel, base_pid, "Y",
                (x_ctr, yc, "-(Params.T_mm / 2.0)"),
                tw, f"{tw} + Params.tab_clr", "Params.T_mm", "Params.slot_w", "slot",
            ))

    # 1. P01A_BASE_TECH (280.0 x 102.875 mm body; coplanar Y_SEAM female dovetails applied in build_small2_demo.py)
    p01a_adds = [md.RectOp("BaseTechBody", 0.0, 0.0, BASE_L, f"{Y_SEAM} - Params.tab_clr / 2.0", "add")]
    p01a_cuts: list[md.RectOp] = []
    _add_base_slot_x(p01a_cuts, "P01A_BASE_TECH", "Fascia", "P15_TECH_FASCIA", fascia_base_xs, f"{TY_F} + Params.T_mm / 2.0", TAB_W)
    p01a_poly: list[tuple[str | float, str | float]] = [
        (0.0, 0.0), (BASE_L, 0.0),
        (BASE_L, f"{Y_SEAM} - Params.tab_clr / 2.0"),
        (0.0, f"{Y_SEAM} - Params.tab_clr / 2.0"),
    ]
    panels.append(md.PanelSpec(
        panel_id="P01A_BASE_TECH",
        name="Base Plate Front Packed (280x103, flat bottom, 0 feet)",
        qty=1, plane="XY",
        origin_xyz=(0.0, 0.0, "-Params.T_mm"),
        explode_xyz=(0.0, -28.0, -45.0),
        add_rects=p01a_adds, cut_rects=p01a_cuts, cut_circles=[],
        outer_poly_expr=p01a_poly,
        notes="Packed 280x103 mm tech base (solid 3.0 mm, 2 pieces fit on 1 bed, 3 coplanar Y_SEAM dovetails, 0 feet).",
        color_rgb=(0.66, 0.83, 0.94),
    ))

    # 2. P01B_BASE_HOUSE (280.0 x 113.875 mm body + 4.0 mm male Y_SEAM dovetails = 117.9 mm)
    p01b_adds = [
        md.RectOp(
            "BaseHouseBody", 0.0, f"{Y_SEAM} + Params.tab_clr / 2.0",
            BASE_L, f"{BASE_W - Y_SEAM} - Params.tab_clr / 2.0", "add",
        ),
    ]
    p01b_cuts: list[md.RectOp] = []
    _add_base_slot_x(p01b_cuts, "P01B_BASE_HOUSE", "Back", "P02_WALL_BACK", back_base_xs, f"{Y_B} - Params.T_mm / 2.0", TAB_W)
    _add_base_slot_y(p01b_cuts, "P01B_BASE_HOUSE", "Left", "P03_WALL_LEFT", f"{X_L} + Params.T_mm / 2.0", side_base_ys, TAB_W)
    _add_base_slot_y(p01b_cuts, "P01B_BASE_HOUSE", "Right", "P04_WALL_RIGHT", f"{X_R} - Params.T_mm / 2.0", side_base_ys, TAB_W)
    _add_base_slot_x(p01b_cuts, "P01B_BASE_HOUSE", "Front", "P05_WALL_FRONT", front_base_xs, f"{Y_F} + Params.T_mm / 2.0", TAB_W)
    _add_base_slot_y(p01b_cuts, "P01B_BASE_HOUSE", "Mid", "P06_WALL_MID", f"{X_M}", mid_base_ys, TAB_MID)
    p01b_poly: list[tuple[str | float, str | float]] = [
        (0.0, f"{Y_SEAM} + Params.tab_clr / 2.0"),
        (BASE_L, f"{Y_SEAM} + Params.tab_clr / 2.0"),
        (BASE_L, BASE_W),
        (0.0, BASE_W),
    ]
    panels.append(md.PanelSpec(
        panel_id="P01B_BASE_HOUSE",
        name="Base Plate Rear Compact House (280x118, flat bottom)",
        qty=1, plane="XY",
        origin_xyz=(0.0, 0.0, "-Params.T_mm"),
        explode_xyz=(0.0, 28.0, -45.0),
        add_rects=p01b_adds, cut_rects=p01b_cuts, cut_circles=[],
        outer_poly_expr=p01b_poly,
        notes="Compact rectangular rear house base (280x118 mm with 3 coplanar male dovetails, solid 3.0 mm, 2 pieces).",
        color_rgb=(0.70, 0.85, 0.95),
    ))

    # 3. P02_WALL_BACK (268 x 135 mm + 3 mm tabs; Bedroom window 46x48)
    back_local_tabs = [x - X_L for x in back_base_xs]
    p02_adds = [md.RectOp("BackBody", 0.0, 0.0, HOUSE_L, WALL_H, "add")]
    for idx, uc in enumerate(back_local_tabs, 1):
        p02_adds.append(md.RectOp(f"BackTab_{idx}", uc - TAB_W / 2.0, "-Params.T_mm", TAB_W, "Params.T_mm", "add"))
    p02_cuts: list[md.RectOp] = [
        md.RectOp("BedWindow", 206.0, 44.0, 46.0, 48.0, "window", "Compact Bedroom window (46x48)"),
    ]
    for idx, zc in enumerate(rear_vert_zs, 1):
        p02_cuts.append(md.RectOp(
            f"NotchLeft_{idx}", -1.0, f"{zc} - ({TAB_W} + Params.tab_clr) / 2.0",
            "Params.T_mm + Params.tab_clr / 2.0 + 1.0", f"{TAB_W} + Params.tab_clr",
            "notch", f"Receives P03 rear tab #{idx}", f"J_P03_P02_{idx}",
        ))
        p02_cuts.append(md.RectOp(
            f"NotchRight_{idx}", f"{HOUSE_L} - Params.T_mm - Params.tab_clr / 2.0", f"{zc} - ({TAB_W} + Params.tab_clr) / 2.0",
            "Params.T_mm + Params.tab_clr / 2.0 + 1.0", f"{TAB_W} + Params.tab_clr",
            "notch", f"Receives P04 rear tab #{idx}", f"J_P04_P02_{idx}",
        ))
        p02_cuts.append(md.RectOp(
            f"SlotMid_{idx}", "190.0 - Params.slot_w / 2.0", f"{zc} - ({TAB_W} + Params.tab_clr) / 2.0",
            "Params.slot_w", f"{TAB_W} + Params.tab_clr",
            "slot", f"Receives P06 rear tab #{idx}", f"J_P06_P02_{idx}",
        ))
    p02_circles = [
        md.CircleOp("Cable_Rear_LR", 34.0, 20.0, "Params.cable_d", "cable", "Living Room rear Dupont routing"),
        md.CircleOp("Cable_Rear_BR", 229.0, 20.0, "Params.cable_d", "cable", "Bedroom rear Dupont routing"),
    ]
    p02_poly: list[tuple[str | float, str | float]] = []
    p02_poly.extend(md._tab_edge_poly_bottom(0.0, HOUSE_L, back_local_tabs, TAB_W))
    p02_poly.extend(md._notch_edge_poly_vertical(HOUSE_L, 0.0, WALL_H, rear_vert_zs, TAB_W, inward_sign=-1))
    p02_poly.extend([(HOUSE_L, WALL_H), (0.0, WALL_H)])
    p02_poly.extend(md._notch_edge_poly_vertical(0.0, WALL_H, 0.0, rear_vert_zs, TAB_W, inward_sign=+1))
    panels.append(md.PanelSpec(
        panel_id="P02_WALL_BACK",
        name="Rear Wall Ultra-Compact (268x135)",
        qty=1, plane="XZ",
        origin_xyz=(X_L, f"{Y_B} - Params.T_mm", 0.0),
        explode_xyz=(0.0, 65.0, 0.0),
        add_rects=p02_adds, cut_rects=p02_cuts, cut_circles=p02_circles, outer_poly_expr=p02_poly,
        notes="Ultra-compact solid rear wall (268x135, 46x48 Bedroom window, 2 pieces).",
        color_rgb=(0.80, 0.92, 0.99),
    ))

    # 4 & 5. P03_WALL_LEFT & P04_WALL_RIGHT (100 x 135 mm, stepped cutaway step_u=40.0)
    side_local_tabs = [y - Y_F for y in side_base_ys]
    u_front_body = "Params.T_mm + Params.tab_clr / 2.0"
    u_rear_body = f"{HOUSE_D} - Params.T_mm - Params.tab_clr / 2.0"

    def _make_side(pid: str, name: str, x_orig: str, exp_x: float, step_u: float, add_cable: bool) -> md.PanelSpec:
        adds = [
            md.RectOp("FrontLowBody", u_front_body, 0.0, f"{step_u} - ({u_front_body})", CUT_H, "add"),
            md.RectOp("RearFullBody", step_u, 0.0, f"({u_rear_body}) - {step_u}", WALL_H, "add"),
        ]
        for idx, uc in enumerate(side_local_tabs, 1):
            adds.append(md.RectOp(f"BotTab_{idx}", uc - TAB_W / 2.0, "-Params.T_mm", TAB_W, "Params.T_mm", "add"))
        for idx, zc in enumerate(rear_vert_zs, 1):
            adds.append(md.RectOp(f"RearTab_{idx}", u_rear_body, zc - TAB_W / 2.0, u_front_body, TAB_W, "add"))
        for idx, zc in enumerate(front_corner_zs, 1):
            adds.append(md.RectOp(f"FrontTab_{idx}", 0.0, zc - TAB_G / 2.0, u_front_body, TAB_G, "add"))
        circles = [md.CircleOp("Cable_Left_Service", 66.0, 20.0, "Params.cable_d", "cable", "Left service Dupont pass-through")] if add_cable else []
        poly: list[tuple[str | float, str | float]] = [(u_front_body, 0.0)]
        for c in sorted(side_local_tabs):
            poly.extend([(c - TAB_W / 2.0, 0.0), (c - TAB_W / 2.0, "-Params.T_mm"), (c + TAB_W / 2.0, "-Params.T_mm"), (c + TAB_W / 2.0, 0.0)])
        poly.append((u_rear_body, 0.0))
        poly.extend(md._tab_edge_poly_vertical(u_rear_body, 0.0, WALL_H, rear_vert_zs, TAB_W, HOUSE_D))
        poly.extend([(u_rear_body, WALL_H), (step_u, WALL_H), (step_u, CUT_H), (u_front_body, CUT_H)])
        poly.extend(md._tab_edge_poly_vertical(u_front_body, CUT_H, 0.0, front_corner_zs, TAB_G, 0.0))
        return md.PanelSpec(
            panel_id=pid, name=name, qty=1, plane="YZ",
            origin_xyz=(x_orig, Y_F, 0.0), explode_xyz=(exp_x, 0.0, 0.0),
            add_rects=adds, cut_rects=[], cut_circles=circles, outer_poly_expr=poly,
            notes=f"Ultra-compact solid side wall (100x135, cutaway step u={int(step_u)}).",
            color_rgb=(0.78, 0.91, 0.98),
        )

    panels.append(_make_side("P03_WALL_LEFT", "Left Cutaway Side Wall (100x135)", f"{X_L}", -70.0, 40.0, True))
    panels.append(_make_side("P04_WALL_RIGHT", "Right Cutaway Side Wall (100x135)", f"{X_R} - Params.T_mm", 70.0, 40.0, False))

    # 6. P05_WALL_FRONT (268 x 135 mm; DoorPortal 28..138 & KY037 138..178 100% preserved 1:1!)
    front_local_tabs = [x - X_L for x in front_base_xs]
    p05_adds = [
        md.RectOp("FrontLeftLow", 0.0, 0.0, 28.0, CUT_H, "add"),
        md.RectOp("DoorPortal", 28.0, 0.0, 110.0, 120.0, "add"),
        md.RectOp("KY037_Ledge", 138.0, 0.0, 40.0, 48.0, "add"),
        md.RectOp("CenterPillar", 178.0, 0.0, 24.0, WALL_H, "add"),
        md.RectOp("BedFrontLow", 202.0, 0.0, HOUSE_L - 202.0, CUT_H, "add"),
    ]
    for idx, uc in enumerate(front_local_tabs, 1):
        p05_adds.append(md.RectOp(f"FrontTab_{idx}", uc - TAB_W / 2.0, "-Params.T_mm", TAB_W, "Params.T_mm", "add"))
    p05_cuts = [
        md.RectOp("MainDoorOpening", 66.0, -1.0, DOOR_W, DOOR_H + 1.0, "door", "Main Door opening (60x104)"),
        md.RectOp("NotchLeft_1", -1.0, f"17.0 - ({TAB_G} + Params.tab_clr) / 2.0", "Params.T_mm + Params.tab_clr / 2.0 + 1.0", f"{TAB_G} + Params.tab_clr", "notch", "Receives P03 front tab", "J_P03_P05_1"),
        md.RectOp("NotchRight_1", f"{HOUSE_L} - Params.T_mm - Params.tab_clr / 2.0", f"17.0 - ({TAB_G} + Params.tab_clr) / 2.0", "Params.T_mm + Params.tab_clr / 2.0 + 1.0", f"{TAB_G} + Params.tab_clr", "notch", "Receives P04 front tab", "J_P04_P05_1"),
        md.RectOp("SlotServoShelf", "61.5 - (30.0 + Params.tab_clr) / 2.0", "110.0 - Params.slot_w / 2.0", "30.0 + Params.tab_clr", "Params.slot_w", "slot", "Receives P07_SERVO_SHELF coaxial top-jamb tab (30mm)", "J_P07_P05_1"),
    ]
    for idx, zc in enumerate(mid_front_zs, 1):
        p05_cuts.append(md.RectOp(
            f"SlotMidFront_{idx}", "190.0 - Params.slot_w / 2.0", f"{zc} - ({TAB_W} + Params.tab_clr) / 2.0",
            "Params.slot_w", f"{TAB_W} + Params.tab_clr", "slot", f"Receives P06 front tab #{idx}", f"J_P06_P05_{idx}",
        ))
    p05_circles = [
        md.CircleOp("Buzzer_12mm", 190.0, D["BUZZER_Z"], "Params.buzzer_d", "buzzer", "12mm Active Buzzer TMB12A05 (D8)"),
        md.CircleOp("KY037_Mic_Aperture", 148.0, 26.0, "Params.mic_d", "mic", "KY-037 electret mic acoustic window"),
        md.CircleOp("KY037_Mount_M3", 168.0, 26.0, "Params.m3_mod_d", "m3", "KY-037 PCB M3 (stripped)"),
        md.CircleOp("Cable_Front_LR", 16.0, 17.0, "Params.cable_d", "cable", "Tech Bay to Living Room cable pass-through"),
        md.CircleOp("Cable_Servo_D1", 38.0, 110.0, 10.0, "cable", "Dedicated SG90 servo 3-wire cable pass-through (X=44, Z=110)"),
        md.CircleOp("Cable_Front_BR", D["CABLE_FRONT_BR_U"], 17.0, "Params.cable_d", "cable", "Tech Bay to Bedroom cable pass-through (world X=230)"),
    ]
    p05_poly: list[tuple[str | float, str | float]] = [(0.0, 0.0)]
    c1 = front_local_tabs[0]
    p05_poly.extend([(c1 - TAB_W / 2.0, 0.0), (c1 - TAB_W / 2.0, "-Params.T_mm"), (c1 + TAB_W / 2.0, "-Params.T_mm"), (c1 + TAB_W / 2.0, 0.0)])
    p05_poly.extend([(66.0, 0.0), (66.0, DOOR_H), (126.0, DOOR_H), (126.0, 0.0)])
    for c in front_local_tabs[1:]:
        p05_poly.extend([(c - TAB_W / 2.0, 0.0), (c - TAB_W / 2.0, "-Params.T_mm"), (c + TAB_W / 2.0, "-Params.T_mm"), (c + TAB_W / 2.0, 0.0)])
    p05_poly.append((HOUSE_L, 0.0))
    p05_poly.extend(md._notch_edge_poly_vertical(HOUSE_L, 0.0, CUT_H, front_corner_zs, TAB_G, inward_sign=-1))
    p05_poly.extend([
        (HOUSE_L, CUT_H), (202.0, CUT_H),
        (202.0, WALL_H), (178.0, WALL_H),
        (178.0, 48.0), (138.0, 48.0),
        (138.0, 120.0), (28.0, 120.0),
        (28.0, CUT_H), (0.0, CUT_H),
    ])
    p05_poly.extend(md._notch_edge_poly_vertical(0.0, CUT_H, 0.0, front_corner_zs, TAB_G, inward_sign=+1))
    panels.append(md.PanelSpec(
        panel_id="P05_WALL_FRONT",
        name="Front Cutaway Facade & Door Portal (268x135)",
        qty=1, plane="XZ",
        origin_xyz=(X_L, Y_F, 0.0), explode_xyz=(0.0, -50.0, 0.0),
        add_rects=p05_adds, cut_rects=p05_cuts, cut_circles=p05_circles, outer_poly_expr=p05_poly,
        notes="Ultra-compact solid front facade: preserves 1:1 DoorPortal+SG90+KY037+CenterPillar in Piece 1 (207x138).",
        color_rgb=(0.76, 0.90, 0.98),
    ))

    # 7. P06_WALL_MID (100 x 135 mm, doorway 36x88, buzzer relief u<22 Z>102, 2x LEDs Z=114, DHT11 u=77 Z=76)
    mid_local_tabs = [y - Y_F for y in mid_base_ys]
    BUZZ_RELIEF_U = D["BUZZ_RELIEF_U"]
    BUZZ_RELIEF_V = D["BUZZ_RELIEF_V"]
    INT_DOOR_W, INT_DOOR_H = 36.0, 88.0
    p06_adds = [
        md.RectOp("MidFrontLower", u_front_body, 0.0, f"{BUZZ_RELIEF_U} - ({u_front_body})", BUZZ_RELIEF_V, "add"),
        md.RectOp("MidMainBody", BUZZ_RELIEF_U, 0.0, f"{HOUSE_D} - {BUZZ_RELIEF_U} - Params.T_mm - Params.tab_clr / 2.0", WALL_H, "add"),
    ]
    for idx, uc in enumerate(mid_local_tabs, 1):
        p06_adds.append(md.RectOp(f"MidBotTab_{idx}", uc - TAB_MID / 2.0, "-Params.T_mm", TAB_MID, "Params.T_mm", "add"))
    for idx, zc in enumerate(rear_vert_zs, 1):
        p06_adds.append(md.RectOp(f"MidRearTab_{idx}", u_rear_body, zc - TAB_W / 2.0, u_front_body, TAB_W, "add"))
    for idx, zc in enumerate(mid_front_zs, 1):
        p06_adds.append(md.RectOp(f"MidFrontTab_{idx}", 0.0, zc - TAB_W / 2.0, u_front_body, TAB_W, "add"))
    p06_cuts = [
        md.RectOp("InteriorDoorway", 22.0, -1.0, INT_DOOR_W, INT_DOOR_H + 1.0, "door", "Compact Living-Bedroom doorway (36x88)"),
        md.RectOp(
            "DHT11_Airflow",
            f"{D['DHT11_U']} - Params.dht_w / 2.0",
            f"{D['DHT11_Z']} - Params.dht_h / 2.0",
            "Params.dht_w", "Params.dht_h", "window", "DHT11 sensor airflow vent (12.5x16.0)",
        ),
    ]
    p06_circles = [
        md.CircleOp("LED_Living_5mm", D["LED_LR_U"], D["LED_Z"], "Params.led5_d", "led", "Living Room 5mm LED (D0)"),
        md.CircleOp("LED_Bedroom_5mm", D["LED_BR_U"], D["LED_Z"], "Params.led5_d", "led", "Bedroom 5mm LED (D4)"),
        md.CircleOp("DHT11_Mount_M3", D["DHT11_U"], D["DHT11_Z"] + 16.0, "Params.m3_mod_d", "m3", "DHT11 M3 (stripped)"),
        md.CircleOp("Cable_Mid_Rooms", 77.0, 20.0, "Params.cable_d", "cable", "Living Room to Bedroom cable pass-through"),
    ]
    p06_poly: list[tuple[str | float, str | float]] = [
        (u_front_body, 0.0), (22.0, 0.0), (22.0, INT_DOOR_H), (22.0 + INT_DOOR_W, INT_DOOR_H), (22.0 + INT_DOOR_W, 0.0),
    ]
    for c in sorted(mid_local_tabs):
        p06_poly.extend([(c - TAB_MID / 2.0, 0.0), (c - TAB_MID / 2.0, "-Params.T_mm"), (c + TAB_MID / 2.0, "-Params.T_mm"), (c + TAB_MID / 2.0, 0.0)])
    p06_poly.append((u_rear_body, 0.0))
    p06_poly.extend(md._tab_edge_poly_vertical(u_rear_body, 0.0, WALL_H, rear_vert_zs, TAB_W, HOUSE_D))
    p06_poly.extend([(u_rear_body, WALL_H), (BUZZ_RELIEF_U, WALL_H), (BUZZ_RELIEF_U, BUZZ_RELIEF_V), (u_front_body, BUZZ_RELIEF_V)])
    p06_poly.extend(md._tab_edge_poly_vertical(u_front_body, BUZZ_RELIEF_V, 0.0, mid_front_zs, TAB_W, 0.0))
    panels.append(md.PanelSpec(
        panel_id="P06_WALL_MID",
        name="Center Dividing Wall Ultra-Compact (100x135)",
        qty=1, plane="YZ",
        origin_xyz=(f"{X_M} - Params.T_mm / 2.0", Y_F, 0.0), explode_xyz=(0.0, 0.0, 90.0),
        add_rects=p06_adds, cut_rects=p06_cuts, cut_circles=p06_circles, outer_poly_expr=p06_poly,
        notes="Ultra-compact solid center wall (100x135): 36x88 doorway, 2x LEDs Z=114, DHT11 u=77 Z=76, buzzer relief Z>102.",
        color_rgb=(0.74, 0.89, 0.97),
    ))

    # 8 & 9. P07_SERVO_SHELF & P08_DOOR_LEAF: 100% 1:1 GEOMETRY, RIGIDLY TRANSLATED (-4.0, -81.0, 0.0)!
    p07_orig = orig_map["P07_SERVO_SHELF"]
    panels.append(md.PanelSpec(
        panel_id=p07_orig.panel_id,
        name=p07_orig.name,
        qty=p07_orig.qty,
        plane=p07_orig.plane,
        origin_xyz=(47.0 + D["DOOR_SHIFT_X"], f"{Y_F} + Params.T_mm + Params.tab_clr / 2.0", "110.0 - Params.T_mm / 2.0"),
        explode_xyz=p07_orig.explode_xyz,
        add_rects=list(p07_orig.add_rects),
        cut_rects=list(p07_orig.cut_rects),
        cut_circles=list(p07_orig.cut_circles),
        outer_poly_expr=list(p07_orig.outer_poly_expr),
        notes="1:1 preserved coaxial top-jamb SG90 shelf rigidly translated to pivot (73.0, 120.5).",
        color_rgb=p07_orig.color_rgb,
    ))
    p08_orig = orig_map["P08_DOOR_LEAF"]
    panels.append(md.PanelSpec(
        panel_id=p08_orig.panel_id,
        name=p08_orig.name,
        qty=p08_orig.qty,
        plane=p08_orig.plane,
        origin_xyz=(X_L + 68.0, Y_F, 2.0),
        explode_xyz=p08_orig.explode_xyz,
        add_rects=list(p08_orig.add_rects),
        cut_rects=list(p08_orig.cut_rects),
        cut_circles=list(p08_orig.cut_circles),
        outer_poly_expr=list(p08_orig.outer_poly_expr),
        notes="1:1 preserved solid 3.0 mm door leaf (56x100) rigidly translated to pivot (73.0, 120.5).",
        color_rgb=p08_orig.color_rgb,
    ))

    # 10. P15_TECH_FASCIA (SINGLE PIECE 206 x 44 mm + 3 mm tabs = 206 x 47 mm!)
    fascia_local_tabs = [x - TX_0 for x in fascia_base_xs]
    dc_u = D["DC_X"] - TX_0      # 18.0
    led_u = D["LED_PWR_X"] - TX_0 # 18.0
    spk_u = D["SPK_X"] - TX_0    # 179.0
    p15_adds = [
        md.RectOp("PowerZone", 0.0, 0.0, 36.0, 42.0, "add"),
        md.RectOp("USB_LowCut", 36.0, 0.0, 116.0, 14.0, "add"),
        md.RectOp("SpeakerBaffle", 152.0, 0.0, 54.0, 44.0, "add"),
    ]
    for idx, uc in enumerate(fascia_local_tabs, 1):
        p15_adds.append(md.RectOp(f"FasciaTab_{idx}", uc - TAB_W / 2.0, "-Params.T_mm", TAB_W, "Params.T_mm", "add"))
    p15_circles: list[md.CircleOp] = [
        md.CircleOp("DC022_Power_Jack", dc_u, D["DC_Z"], "Params.dcjack_d", "dcjack", "DC-022 5V 2A barrel jack (Dia 12.5mm)"),
        md.CircleOp("LED_Power_3mm", led_u, D["LED_PWR_Z"], "Params.led3_d", "led", "3mm Power Indicator LED (Dia 3.5mm)"),
        md.CircleOp("Spk_Grille_00", spk_u, D["SPK_Z"], "Params.spk_hd", "grille", "Speaker grille center"),
    ]
    for k in range(6):
        ang = math.radians(k * 60.0)
        p15_circles.append(md.CircleOp(
            f"Spk_Grille_I{k+1}", round(spk_u + 6.0 * math.cos(ang), 3), round(D["SPK_Z"] + 6.0 * math.sin(ang), 3),
            "Params.spk_hd", "grille", "Speaker grille inner ring",
        ))
    for k in range(12):
        ang = math.radians(k * 30.0 + 15.0)
        p15_circles.append(md.CircleOp(
            f"Spk_Grille_O{k+1:02d}", round(spk_u + 12.0 * math.cos(ang), 3), round(D["SPK_Z"] + 12.0 * math.sin(ang), 3),
            "Params.spk_hd", "grille", "Speaker grille outer ring",
        ))
    p15_poly: list[tuple[str | float, str | float]] = []
    p15_poly.extend(md._tab_edge_poly_bottom(0.0, TX_L, fascia_local_tabs, TAB_W))
    p15_poly.extend([
        (TX_L, 44.0), (152.0, 44.0),
        (152.0, 14.0), (36.0, 14.0),
        (36.0, 42.0), (0.0, 42.0),
    ])
    panels.append(md.PanelSpec(
        panel_id="P15_TECH_FASCIA",
        name="Tech Bay Power & Speaker Fascia Single Piece (206x44)",
        qty=1, plane="XZ",
        origin_xyz=(TX_0, TY_F, 0.0), explode_xyz=(-20.0, -75.0, 12.0),
        add_rects=p15_adds, cut_rects=[], cut_circles=p15_circles, outer_poly_expr=p15_poly,
        notes="Single-piece compact tech fascia (206x47 with tabs <= 210x210): DC-022 + 3mm LED + 116mm USB cutaway + 28mm speaker.",
        color_rgb=(0.70, 0.87, 0.98),
    ))

    return panels, joints


# ---------------------------------------------------------------------------
# Demo 2 Mortise Map (All screwless mortises on packed P01A + compact walls)
# ---------------------------------------------------------------------------
def build_small2_demo_mortise_map(cfg: Demo2PrintConfig | None = None) -> dict[str, list[pd_mod.MortiseSlotSpec]]:
    cfg = cfg or Demo2PrintConfig()
    D = DEMO2_DIMS
    c2 = 2.0 * cfg.mortise_clr_per_side  # +0.30 mm total clearance

    def m(name: str, cx: float, cy: float, tenon_u: float, tenon_v: float, purpose: str) -> pd_mod.MortiseSlotSpec:
        return pd_mod.MortiseSlotSpec(
            name=name, cx=round(cx, 3), cy=round(cy, 3),
            du=round(tenon_u + c2, 3), dv=round(tenon_v + c2, 3), purpose=purpose,
        )

    pcb_x, pcb_y = D["PCB_X"], D["PCB_Y"]
    rly_x, rly1_y, rly2_y = D["DUAL_RLY_X"], D["RLY1_Y"], D["RLY2_Y"]
    pam_x, pam_y = D["PAM_X"], D["PAM_Y"]
    lm_x, lm_y = D["LM393_X"], D["LM393_Y"]
    pmp_x, pmp_y = D["PUMP_X"], D["PUMP_Y"]
    sl_x, sl_y = D["SOIL_X"], D["SOIL_Y"]

    dc_u = D["DC_X"] - D["TX_0"]   # 18.0
    spk_u = D["SPK_X"] - D["TX_0"] # 179.0

    dht_u, dht_vs = D["DHT11_U"], D["DHT11_Z"] + 3.0
    led_lr_u, led_br_u, led_vs = D["LED_LR_U"], D["LED_BR_U"], D["LED_Z"] + 3.0

    return {
        "P01A_BASE_TECH": [
            # 4x SUP06_HUB_PCB_SNAP_CARRIER direct floor mortises (90x70 pitch centered at PCB_X, PCB_Y)
            m("MORT_PCB_C1", pcb_x - 45.0, pcb_y - 35.0, 6.0, 3.0, "SUP06 direct base floating tenon 1"),
            m("MORT_PCB_C2", pcb_x + 45.0, pcb_y - 35.0, 6.0, 3.0, "SUP06 direct base floating tenon 2"),
            m("MORT_PCB_C3", pcb_x - 45.0, pcb_y + 35.0, 6.0, 3.0, "SUP06 direct base floating tenon 3"),
            m("MORT_PCB_C4", pcb_x + 45.0, pcb_y + 35.0, 6.0, 3.0, "SUP06 direct base floating tenon 4"),
            # 4x SUP07_DUAL_RELAY_CADDY floor mortises (2 per bay, 32 mm X-span)
            m("MORT_RLY1_L", rly_x - 16.0, rly1_y, 6.0, 3.0, "SUP07_DUAL_RELAY rear bay left tenon"),
            m("MORT_RLY1_R", rly_x + 16.0, rly1_y, 6.0, 3.0, "SUP07_DUAL_RELAY rear bay right tenon"),
            m("MORT_RLY2_L", rly_x - 16.0, rly2_y, 6.0, 3.0, "SUP07_DUAL_RELAY front bay left tenon"),
            m("MORT_RLY2_R", rly_x + 16.0, rly2_y, 6.0, 3.0, "SUP07_DUAL_RELAY front bay right tenon"),
            # 2x SUP08_PAM8403_SNAP_TRAY floor mortises (26 mm span)
            m("MORT_PAM_L", pam_x - 13.0, pam_y, 6.0, 3.0, "SUP08_PAM8403_SNAP_TRAY left tenon"),
            m("MORT_PAM_R", pam_x + 13.0, pam_y, 6.0, 3.0, "SUP08_PAM8403_SNAP_TRAY right tenon"),
            # 2x SUP14B_LM393_BASE_TRAY floor mortises (22 mm span)
            m("MORT_LM393_L", lm_x - 11.0, lm_y, 6.0, 3.0, "SUP14B_LM393_BASE_TRAY left tenon"),
            m("MORT_LM393_R", lm_x + 11.0, lm_y, 6.0, 3.0, "SUP14B_LM393_BASE_TRAY right tenon"),
            # 2x SUP15B_PUMP_CRADLE floor mortises (32 mm span)
            m("MORT_PUMP_L", pmp_x - 16.0, pmp_y, 6.0, 3.0, "SUP15B_PUMP_CRADLE left tenon"),
            m("MORT_PUMP_R", pmp_x + 16.0, pmp_y, 6.0, 3.0, "SUP15B_PUMP_CRADLE right tenon"),
            # 1x SUP19_SOIL_PROBE_CLIP floor mortise
            m("MORT_SOIL_C", sl_x, sl_y, 6.0, 3.0, "SUP19_SOIL_PROBE_CLIP center tenon"),
        ],
        "P01B_BASE_HOUSE": [],
        "P02_WALL_BACK": [],
        "P03_WALL_LEFT": [],
        "P04_WALL_RIGHT": [],
        "P05_WALL_FRONT": [
            m("MORT_KY037_L", 138.0, 29.0, 3.0, 6.0, "SUP13_KY037_SNAP_CRADLE left tenon"),
            m("MORT_KY037_R", 178.0, 29.0, 3.0, 6.0, "SUP13_KY037_SNAP_CRADLE right tenon"),
            m("MORT_HINGE_BOT", 62.5, 21.0, 4.0, 6.0, "SUP10_DOOR_MORTISE_HINGE bottom jamb tenon"),
            m("MORT_HINGE_TOP", 62.5, 81.0, 4.0, 6.0, "SUP10_DOOR_MORTISE_HINGE top jamb tenon (Z=78)"),
            m("MORT_BUZZ_BOT", 190.0, D["BUZZER_Z"] + 3.0 - 11.0, 6.0, 3.0, "SUP18_BUZZER_SNAP_COLLAR bottom tenon"),
            m("MORT_BUZZ_TOP", 190.0, D["BUZZER_Z"] + 3.0 + 11.0, 6.0, 3.0, "SUP18_BUZZER_SNAP_COLLAR top tenon"),
        ],
        "P06_WALL_MID": [
            m("MORT_DHT11_L", dht_u - 11.0, dht_vs, 3.0, 6.0, "SUP12_DHT11_SNAP_CRADLE left tenon"),
            m("MORT_DHT11_R", dht_u + 11.0, dht_vs, 3.0, 6.0, "SUP12_DHT11_SNAP_CRADLE right tenon"),
            m("MORT_LED_LR_L", led_lr_u - 8.0, led_vs, 3.0, 6.0, "SUP17_LED5MM_RETAINING_COLLAR living room left tenon"),
            m("MORT_LED_LR_R", led_lr_u + 8.0, led_vs, 3.0, 6.0, "SUP17_LED5MM_RETAINING_COLLAR living room right tenon"),
            m("MORT_LED_BR_L", led_br_u - 8.0, led_vs, 3.0, 6.0, "SUP17_LED5MM_RETAINING_COLLAR bedroom left tenon"),
            m("MORT_LED_BR_R", led_br_u + 8.0, led_vs, 3.0, 6.0, "SUP17_LED5MM_RETAINING_COLLAR bedroom right tenon"),
        ],
        "P07_SERVO_SHELF": [
            m("MORT_SG90_L", 3.5, 9.5, 3.0, 6.0, "SUP11_SG90_SNAP_SADDLE left tenon"),
            m("MORT_SG90_R", 43.5, 9.5, 3.0, 6.0, "SUP11_SG90_SNAP_SADDLE right tenon"),
        ],
        "P08_DOOR_LEAF": [
            m("MORT_DOOR_HBOT", 5.5, 16.0, 4.0, 6.0, "SUP10_DOOR_MORTISE_HINGE bottom door tenon"),
            m("MORT_DOOR_HTOP", 5.5, 76.0, 4.0, 6.0, "SUP10_DOOR_MORTISE_HINGE top door tenon (Z=78)"),
            m("MORT_DOOR_LINK", 10.0, 95.0, 4.0, 6.0, "SUP10B_DOOR_HORN_COUPLER coaxial top-jamb fork tenon"),
        ],
        "P15_TECH_FASCIA": [
            m("MORT_DC022_L", dc_u - 12.0, D["DC_Z"] + 3.0, 4.0, 6.0, "SUP16_DC022_STRAIN_RELIEF left tenon"),
            m("MORT_DC022_R", dc_u + 12.0, D["DC_Z"] + 3.0, 4.0, 6.0, "SUP16_DC022_STRAIN_RELIEF right tenon"),
            m("MORT_SPK_L", spk_u - 18.0, D["SPK_Z"] + 3.0, 4.0, 6.0, "SUP09_SPEAKER_SNAP_RETAINER left tenon"),
            m("MORT_SPK_R", spk_u + 18.0, D["SPK_Z"] + 3.0, 4.0, 6.0, "SUP09_SPEAKER_SNAP_RETAINER right tenon"),
        ],
    }


def evaluate_demo2_panel_2d(
    pspec: md.PanelSpec,
    cfg: Demo2PrintConfig | None = None,
    mort_map: dict[str, list[pd_mod.MortiseSlotSpec]] | None = None,
) -> dict[str, Any]:
    cfg = cfg or Demo2PrintConfig()
    mort_map = mort_map if mort_map is not None else build_small2_demo_mortise_map(cfg)
    ev = md.evaluate_panel_2d(pspec, T_mm=cfg.T_mm, tab_clr=cfg.tab_clr)
    mortises = mort_map.get(pspec.panel_id, [])
    kept_circles = [c for c in ev["circles"] if c.get("kind", "") not in pd_mod.STRIPPED_FASTENER_KINDS]
    stripped_names = [c["name"] for c in ev["circles"] if c.get("kind", "") in pd_mod.STRIPPED_FASTENER_KINDS]
    inner_rects = list(ev["inner_rects"])
    for mt in mortises:
        inner_rects.append({
            "name": mt.name, "u0": mt.cx - mt.du / 2.0, "v0": mt.cy - mt.dv / 2.0,
            "du": mt.du, "dv": mt.dv, "kind": "mortise", "note": mt.purpose,
        })
    out = dict(ev)
    out["circles"] = kept_circles
    out["inner_rects"] = inner_rects
    out["mortises"] = mortises
    out["stripped_fastener_holes"] = stripped_names
    out["kept_functional_holes"] = [c["name"] for c in kept_circles]
    return out


# ---------------------------------------------------------------------------
# Explicit Clean Panel Splits for 220 x 220 mm Bed (210 x 210 mm Usable)
# ---------------------------------------------------------------------------
EXPLICIT_DEMO2_SPLITS: dict[str, dict[str, Any]] = {
    # P01A (280 x 102.875): u_cut=149.0 sits strictly in gap between SUP06 (X<=146) and SUP07_DUAL (X>=152)
    "P01A_BASE_TECH": {"u_cuts": [149.0], "v_cuts": [], "male_side": +1, "compact": True},
    # P01B (280 x 113.875 + 4mm Y_SEAM dovetails = 117.9): u_cut=142.0 clears all wall slots & Y_SEAM dovetails
    "P01B_BASE_HOUSE": {"u_cuts": [142.0], "v_cuts": [], "male_side": +1, "compact": False},
    # P02 (268 x 138): u_cut=134.0 -> Piece 1 = 134x138, Piece 2 = 140x138
    "P02_WALL_BACK": {"u_cuts": [134.0], "v_cuts": [], "male_side": +1, "compact": False},
    # P05 (268 x 138): u_cut=207.0 compact (4mm) -> Piece 1 = 207x138 (entire 1:1 DoorPortal+KY037+CenterPillar), Piece 2 = 65x37
    "P05_WALL_FRONT": {"u_cuts": [207.0], "v_cuts": [], "male_side": +1, "compact": True},
    # P15 (206 x 47): SINGLE PIECE (not split!)
}


def _build_demo2_seam_dovetails(
    ev: dict[str, Any], axis: str, cut_pos: float, span_lo: float, span_hi: float,
    cfg: Demo2PrintConfig, male_side: int = +1, force_compact: bool = False,
) -> list[pd_mod.DovetailJointSpec]:
    dts = pd_mod._build_seam_dovetails(ev, axis, cut_pos, span_lo, span_hi, cfg)
    out: list[pd_mod.DovetailJointSpec] = []
    for dt in dts:
        depth = cfg.compact_dovetail_depth if force_compact else dt.depth
        neck = cfg.compact_dovetail_neck if force_compact else dt.neck_w
        head = cfg.compact_dovetail_head if force_compact else dt.head_w
        out.append(pd_mod.DovetailJointSpec(
            axis=dt.axis, cut_pos=dt.cut_pos, center_along=dt.center_along,
            depth=depth, neck_w=neck, head_w=head, clearance=dt.clearance, male_side=male_side,
        ))
    return out


def _choose_solid_engrave_spec(
    part_id: str, piece_w: float, piece_h: float, T_mm: float,
    ev: dict[str, Any], u_lo: float, u_hi: float, v_lo: float, v_hi: float,
    dovetails: list[pd_mod.DovetailJointSpec], piece_index: int, piece_count: int,
) -> pd_mod.EngraveSpec:
    ev_no_rim = dict(ev)
    ev_no_rim["panel_id"] = "SOLID_DEMO2"
    return pd_mod._choose_engrave_spec(
        part_id=part_id, piece_w=piece_w, piece_h=piece_h, T_mm=T_mm,
        ev=ev_no_rim, u_lo=u_lo, u_hi=u_hi, v_lo=v_lo, v_hi=v_hi,
        dovetails=dovetails, piece_index=piece_index, piece_count=piece_count,
    )


def build_small2_demo_piece_specs(
    cfg: Demo2PrintConfig | None = None,
) -> tuple[list[pd_mod.PanelPieceSpec], dict[str, Any]]:
    cfg = cfg or Demo2PrintConfig()
    params = md.default_param_values(T_mm=cfg.T_mm, tab_clr=cfg.tab_clr)
    panels, _ = build_small2_demo_design()
    mort_map = build_small2_demo_mortise_map(cfg)

    pieces: list[pd_mod.PanelPieceSpec] = []
    split_summary: dict[str, Any] = {}

    for pspec in panels:
        ev = evaluate_demo2_panel_2d(pspec, cfg, mort_map)
        sp_cfg = EXPLICIT_DEMO2_SPLITS.get(pspec.panel_id)
        if sp_cfg is not None:
            u_cuts = list(sp_cfg["u_cuts"])
            v_cuts = list(sp_cfg["v_cuts"])
            m_side = int(sp_cfg["male_side"])
            f_comp = bool(sp_cfg["compact"])
        else:
            u_cuts, v_cuts = [], []
            m_side, f_comp = +1, False

        u_bounds = [0.0] + u_cuts + [ev["width"]]
        v_bounds = [0.0] + v_cuts + [ev["height"]]
        nx = len(u_bounds) - 1
        ny = len(v_bounds) - 1
        total_pieces = nx * ny

        orig = tuple(round(md.eval_expr(c, params), 4) for c in pspec.origin_xyz)
        extra_origs = tuple(tuple(round(md.eval_expr(c, params), 4) for c in eo) for eo in pspec.extra_origins_xyz)

        seam_u_dts: dict[tuple[int, int], list[pd_mod.DovetailJointSpec]] = {}
        for iu in range(nx - 1):
            for iv in range(ny):
                seam_u_dts[(iu, iv)] = _build_demo2_seam_dovetails(
                    ev, "U", u_cuts[iu], v_bounds[iv], v_bounds[iv + 1], cfg, male_side=m_side, force_compact=f_comp
                )
        seam_v_dts: dict[tuple[int, int], list[pd_mod.DovetailJointSpec]] = {}
        for iu in range(nx):
            for iv in range(ny - 1):
                seam_v_dts[(iu, iv)] = _build_demo2_seam_dovetails(
                    ev, "V", v_cuts[iv], u_bounds[iu], u_bounds[iu + 1], cfg, male_side=m_side, force_compact=f_comp
                )

        piece_ids: list[str] = []
        k = 0
        for iv in range(ny):
            for iu in range(nx):
                k += 1
                u_lo, u_hi = u_bounds[iu], u_bounds[iu + 1]
                v_lo, v_hi = v_bounds[iv], v_bounds[iv + 1]
                part_id = pspec.panel_id if total_pieces == 1 else f"{pspec.panel_id}_piece{k}of{total_pieces}"
                piece_ids.append(part_id)

                local_dts: list[pd_mod.DovetailJointSpec] = []
                if iu > 0:
                    local_dts.extend(seam_u_dts[(iu - 1, iv)])
                if iu < nx - 1:
                    local_dts.extend(seam_u_dts[(iu, iv)])
                if iv > 0:
                    local_dts.extend(seam_v_dts[(iu, iv - 1)])
                if iv < ny - 1:
                    local_dts.extend(seam_v_dts[(iu, iv)])

                add_u = max(
                    (d.depth for d in local_dts if d.axis == "U" and ((abs(u_lo - d.cut_pos) < 1e-3 and d.male_side == +1) or (abs(u_hi - d.cut_pos) < 1e-3 and d.male_side == -1))),
                    default=0.0,
                )
                add_v = max(
                    (d.depth for d in local_dts if d.axis == "V" and ((abs(v_lo - d.cut_pos) < 1e-3 and d.male_side == +1) or (abs(v_hi - d.cut_pos) < 1e-3 and d.male_side == -1))),
                    default=0.0,
                )
                if pspec.panel_id == "P01B_BASE_HOUSE":
                    add_v = max(add_v, DEMO2_DIMS["Y_SEAM_DT_DEPTH"])

                piece_w = round((u_hi - u_lo) + add_u, 2)
                piece_h = round((v_hi - v_lo) + add_v, 2)
                piece_mortises = tuple(
                    mt for mt in ev["mortises"]
                    if (u_lo - 0.1 <= mt.cx <= u_hi + 0.1) and (v_lo - 0.1 <= mt.cy <= v_hi + 0.1)
                )
                engrave = _choose_solid_engrave_spec(
                    part_id=part_id, piece_w=piece_w, piece_h=piece_h, T_mm=cfg.T_mm,
                    ev=ev, u_lo=u_lo, u_hi=u_hi, v_lo=v_lo, v_hi=v_hi,
                    dovetails=local_dts, piece_index=k, piece_count=total_pieces,
                )
                pieces.append(pd_mod.PanelPieceSpec(
                    part_id=part_id, source_panel_id=pspec.panel_id,
                    piece_index=k, piece_count=total_pieces, qty=pspec.qty,
                    plane=pspec.plane, origin_xyz=orig, extra_origins_xyz=extra_origs,
                    explode_xyz=pspec.explode_xyz, shift_u=ev["shift_u"], shift_v=ev["shift_v"],
                    u_range=(round(u_lo, 4), round(u_hi, 4)), v_range=(round(v_lo, 4), round(v_hi, 4)),
                    dovetails=tuple(local_dts), mortises=piece_mortises, engrave=engrave,
                    vi_name=pd_mod.VI_PANEL_NAMES.get(pspec.panel_id, pspec.name),
                    notes=pspec.notes, color_rgb=pspec.color_rgb,
                    stripped_fastener_holes=tuple(ev["stripped_fastener_holes"]),
                    kept_functional_holes=tuple(ev["kept_functional_holes"]),
                ))

        split_summary[pspec.panel_id] = {
            "source_width_mm": ev["width"],
            "source_height_mm": ev["height"] + (DEMO2_DIMS["Y_SEAM_DT_DEPTH"] if pspec.panel_id == "P01B_BASE_HOUSE" else 0.0),
            "T_mm": cfg.T_mm,
            "is_split": total_pieces > 1,
            "grid": [nx, ny],
            "piece_count": total_pieces,
            "u_cuts_mm": u_cuts,
            "v_cuts_mm": v_cuts,
            "dovetail_clearance_mm": cfg.dovetail_clearance,
            "pieces": piece_ids,
        }

    return pieces, split_summary


# ---------------------------------------------------------------------------
# Demo 2 Support Specs (20 unique types / 39 physical instances; 0 SUP04 feet, 0 SUP05, 0 SUP15)
# ---------------------------------------------------------------------------
def build_small2_demo_support_specs(
    cfg: Demo2PrintConfig | None = None,
    pcb: pcb_ssot.PcbSpec | None = None,
) -> list[pd_mod.SupportSpec]:
    cfg = cfg or Demo2PrintConfig()
    pcb = pcb or pcb_ssot.parse_kicad_hub_pcb(run_cli_check=False)
    base_sups = {s.part_id: s for s in pd_mod.build_support_specs(cfg, pcb)}
    D = DEMO2_DIMS

    X_L, X_M, X_R = D["X_L"], D["X_M"], D["X_R"]
    Y_F, Y_B = D["Y_F"], D["Y_B"]
    WALL_H, CUT_H = D["WALL_H"], D["CUT_H"]
    dx, dy = D["DOOR_SHIFT_X"], D["DOOR_SHIFT_Y"]
    pcb_x, pcb_y = D["PCB_X"], D["PCB_Y"]
    rly_x, rly_y = D["DUAL_RLY_X"], D["DUAL_RLY_Y"]
    rly1_y, rly2_y = D["RLY1_Y"], D["RLY2_Y"]
    pam_x, pam_y = D["PAM_X"], D["PAM_Y"]
    lm_x, lm_y = D["LM393_X"], D["LM393_Y"]
    pmp_x, pmp_y = D["PUMP_X"], D["PUMP_Y"]
    sl_x, sl_y = D["SOIL_X"], D["SOIL_Y"]

    sup01_wt, sup01_h = 2.0, 12.0
    sup01_z = WALL_H - (sup01_h - sup01_wt)  # 125.0
    sup02_wt, sup02_h = 1.9, 8.5
    sup02_drop = sup02_h - sup02_wt  # 6.6
    sup03_len, sup03_wt, sup03_h = 26.0, 2.2, 8.2
    slot_u = round(cfg.T_mm + cfg.clip_slot_clr, 2)  # 3.20
    sup03_half_w = round((slot_u + 2.0 * sup03_wt) / 2.0, 2)  # 3.80
    sup03_drop = round(sup03_h - sup03_wt, 2)  # 6.00

    p02_cut_x = X_L + 134.0  # 140.0 (clears SUP01B X=182..210)
    sup03_placements = (
        {"x": round(p02_cut_x - sup03_len / 2.0, 2), "y": round((Y_B - 1.5) - sup03_half_w, 2), "z": round(WALL_H - sup03_drop, 2), "rot_z": 0.0},
        # P05 seam at X=213.0 -> place clip X=209.0..235.0 (clears CenterPillar X<=208.0 & SUP02 X>=256)
        {"x": 209.0, "y": round((Y_F + 1.5) - sup03_half_w, 2), "z": round(CUT_H - sup03_drop, 2), "rot_z": 0.0},
    )

    sup05b_placements = (
        # 4x SUP06 direct onto P01A (Z=-3..3)
        {"x": round(pcb_x - 45.0, 3), "y": round(pcb_y - 35.0, 3), "z": -3.0, "rot_z": 0.0},
        {"x": round(pcb_x + 45.0, 3), "y": round(pcb_y - 35.0, 3), "z": -3.0, "rot_z": 0.0},
        {"x": round(pcb_x - 45.0, 3), "y": round(pcb_y + 35.0, 3), "z": -3.0, "rot_z": 0.0},
        {"x": round(pcb_x + 45.0, 3), "y": round(pcb_y + 35.0, 3), "z": -3.0, "rot_z": 0.0},
        # 4x SUP07_DUAL_RELAY onto P01A
        {"x": round(rly_x - 16.0, 3), "y": rly1_y, "z": -3.0, "rot_z": 0.0},
        {"x": round(rly_x + 16.0, 3), "y": rly1_y, "z": -3.0, "rot_z": 0.0},
        {"x": round(rly_x - 16.0, 3), "y": rly2_y, "z": -3.0, "rot_z": 0.0},
        {"x": round(rly_x + 16.0, 3), "y": rly2_y, "z": -3.0, "rot_z": 0.0},
        # 2x SUP08_PAM8403 onto P01A
        {"x": round(pam_x - 13.0, 3), "y": pam_y, "z": -3.0, "rot_z": 0.0},
        {"x": round(pam_x + 13.0, 3), "y": pam_y, "z": -3.0, "rot_z": 0.0},
        # 2x SUP14B_LM393 onto P01A
        {"x": round(lm_x - 11.0, 3), "y": lm_y, "z": -3.0, "rot_z": 0.0},
        {"x": round(lm_x + 11.0, 3), "y": lm_y, "z": -3.0, "rot_z": 0.0},
        # 2x SUP15B_PUMP_CRADLE onto P01A
        {"x": round(pmp_x - 16.0, 3), "y": pmp_y, "z": -3.0, "rot_z": 0.0},
        {"x": round(pmp_x + 16.0, 3), "y": pmp_y, "z": -3.0, "rot_z": 0.0},
        # 1x SUP19_SOIL_PROBE_CLIP onto P01A
        {"x": sl_x, "y": sl_y, "z": -3.0, "rot_z": 0.0},
    )

    out: list[pd_mod.SupportSpec] = [
        # 1. SUP01 (2x rear wall top corners)
        pd_mod.SupportSpec(**{
            **base_sups["SUP01_CORNER_CLIP_WALL"].__dict__,
            "assembly_placements": (
                {"x": X_L - sup01_wt - 0.1, "y": Y_B + sup01_wt + 0.1, "z": sup01_z, "rot_z": -90.0},
                {"x": X_R + sup01_wt + 0.1, "y": Y_B + sup01_wt + 0.1, "z": sup01_z, "rot_z": 180.0},
            ),
        }),
        # 2. SUP01B (1x center wall T-clip)
        pd_mod.SupportSpec(**{
            **base_sups["SUP01B_T_CLIP_WALL"].__dict__,
            "assembly_placements": ({"x": X_M, "y": Y_B - 1.5, "z": sup01_z, "rot_z": 0.0},),
        }),
        # 3. SUP02 (2x front cutaway corners only; 4 garden clips removed!)
        pd_mod.SupportSpec(**{
            **base_sups["SUP02_CORNER_CLIP_LOW"].__dict__,
            "qty": 2,
            "assembly_placements": (
                {"x": X_L - sup02_wt - 0.1, "y": Y_F - sup02_wt - 0.1, "z": CUT_H - sup02_drop, "rot_z": 0.0},
                {"x": X_R + sup02_wt + 0.1, "y": Y_F - sup02_wt - 0.1, "z": CUT_H - sup02_drop, "rot_z": 90.0},
            ),
        }),
        # 4. SUP03 (2x wall seam clips: P02 + P05; P15 is 1 piece, base is flat on table)
        pd_mod.SupportSpec(**{
            **base_sups["SUP03_SEAM_U_CLIP"].__dict__,
            "qty": 2,
            "assembly_placements": sup03_placements,
        }),
        # 5. SUP05B (15x floating tenons for all floor-mounted tech bay carriers)
        pd_mod.SupportSpec(**{
            **base_sups["SUP05B_CARRIER_TENON_PEG"].__dict__,
            "qty": len(sup05b_placements),
            "assembly_placements": sup05b_placements,
        }),
        # 6. SUP06 (1x Hub PCB snap carrier mounted directly onto P01A at Z=0.0!)
        pd_mod.SupportSpec(**{
            **base_sups["SUP06_HUB_PCB_SNAP_CARRIER"].__dict__,
            "assembly_placements": ({"x": pcb_x, "y": pcb_y, "z": 0.0, "rot_z": 0.0},),
        }),
        # 7. NEW SUP07_DUAL_RELAY_CADDY (1x side-by-side dual relay caddy with 2.0 mm solid divider!)
        pd_mod.SupportSpec(
            part_id="SUP07_DUAL_RELAY_CADDY",
            vi_name="Khay doi lien khoi xep sat 2 Relay 5V (vach cach dien 2.0mm)",
            category="dual_relay_caddy",
            qty=1,
            size_xyz=(54.4, 58.8, 11.4),
            engrave=pd_mod.EngraveSpec("SUP07x2", "RLY1+2", 27.2, 29.4, 2.0, False),
            params={
                "pcb_x": 50.0, "pcb_y": 26.0, "pcb_t": 1.6,
                "cavity_x": round(50.0 + 2.0 * cfg.edge_rail_clr_per_side, 2),  # 50.4
                "cavity_y": round(26.0 + 2.0 * cfg.edge_rail_clr_per_side, 2),  # 26.4
                "wall_t": 2.0,
                "divider_t": 2.0,
                "bay_pitch_y": 28.4,
                "pitch_x": 44.5, "pitch_y": 20.5,
                "peg_od": round(3.1 - cfg.snap_peg_dia_clr, 2),  # 2.90
                "standoff_h": 8.0, "base_h": 2.4, "rim_h": 1.8,
                "tenon_span": 32.0, "tenon_x": 6.0, "tenon_y": 3.0, "tenon_h": 3.0,
            },
            mating_source="2x Relay 50x26 mm (44.5x20.5 holes Dia 3.1) side-by-side + 4x SUP05B into P01A",
            assembly_placements=({"x": rly_x, "y": rly_y, "z": 0.0, "rot_z": 0.0},),
            notes="Khay doi xep sat 2 Relay 5V canh nhau qua vach ngan cach dien 2.0 mm, giu 4 chot snap-fit moi khoang.",
            color_rgb=(0.24, 0.48, 0.84),
        ),
        # 8. SUP08 (1x PAM8403 snap tray relocated cleanly)
        pd_mod.SupportSpec(**{
            **base_sups["SUP08_PAM8403_SNAP_TRAY"].__dict__,
            "assembly_placements": ({"x": pam_x, "y": pam_y, "z": 0.0, "rot_z": 0.0},),
        }),
        # 9. SUP09 (1x Speaker retainer behind compact P15)
        pd_mod.SupportSpec(**{
            **base_sups["SUP09_SPEAKER_SNAP_RETAINER"].__dict__,
            "assembly_placements": ({"x": D["SPK_X"], "y": D["TY_F"] + 3.0, "z": D["SPK_Z"], "rot_z": 0.0},),
        }),
        # 10. SUP10 (2x Door hinges 1:1 rigidly translated to pivot (73.0, 120.5))
        pd_mod.SupportSpec(**{
            **base_sups["SUP10_DOOR_MORTISE_HINGE"].__dict__,
            "assembly_placements": (
                {"x": D["DOOR_PIVOT_X"], "y": Y_F + 3.0, "z": 18.0, "rot_z": 0.0},
                {"x": D["DOOR_PIVOT_X"], "y": Y_F + 3.0, "z": 78.0, "rot_z": 0.0},
            ),
        }),
        # 11. SUP10B (1x Door horn coupler 1:1 rigidly translated)
        pd_mod.SupportSpec(**{
            **base_sups["SUP10B_DOOR_HORN_COUPLER"].__dict__,
            "assembly_placements": ({"x": 88.0 + dx, "y": Y_F + 3.0, "z": 97.0, "rot_z": 0.0},),
        }),
        # 12. SUP11 (1x SG90 snap saddle 1:1 rigidly translated)
        pd_mod.SupportSpec(**{
            **base_sups["SUP11_SG90_SNAP_SADDLE"].__dict__,
            "assembly_placements": ({"x": 71.5 + dx, "y": D["DOOR_PIVOT_Y"], "z": 111.5, "rot_z": 0.0},),
        }),
        # 13. SUP12 (1x DHT11 cradle on P06 u=77, Z=76)
        pd_mod.SupportSpec(**{
            **base_sups["SUP12_DHT11_SNAP_CRADLE"].__dict__,
            "assembly_placements": ({"x": X_M - 1.5, "y": Y_F + D["DHT11_U"], "z": D["DHT11_Z"], "rot_z": -90.0},),
        }),
        # 14. SUP13 (1x KY-037 cradle on P05 rigidly translated)
        pd_mod.SupportSpec(**{
            **base_sups["SUP13_KY037_SNAP_CRADLE"].__dict__,
            "assembly_placements": ({"x": 168.0 + dx, "y": Y_F + 3.0, "z": 26.0, "rot_z": 0.0},),
        }),
        # 15. NEW SUP14B_LM393_BASE_TRAY (1x compact floor tray for LM393 after removing garden box)
        pd_mod.SupportSpec(
            part_id="SUP14B_LM393_BASE_TRAY",
            vi_name="Khay mong gan san giu mach so sanh am dat LM393",
            category="lm393_base_tray",
            qty=1,
            size_xyz=(36.4, 18.4, 10.0),
            engrave=pd_mod.EngraveSpec("S14B", "LM393", 18.2, 9.2, 1.9, False),
            params={
                "outer_x": 36.4, "outer_y": 18.4, "base_h": 4.8, "wall_h": 10.0,
                "cavity_x": round(32.0 + 2.0 * cfg.edge_rail_clr_per_side, 2),  # 32.4
                "cavity_y": round(14.0 + 2.0 * cfg.edge_rail_clr_per_side, 2),  # 14.4
                "wire_slot_w": 9.0,
                "tenon_span": 22.0, "tenon_x": 6.0, "tenon_y": 3.0, "tenon_h": 3.0,
            },
            mating_source="LM393 PCB 32.0x14.0x12.0 mm + 2x SUP05B into P01A (22.0 mm span)",
            assembly_placements=({"x": lm_x, "y": lm_y, "z": 0.0, "rot_z": 0.0},),
            notes="Khay cai san gon cho LM393 thay the vach vuon P13, giu khe day 2 dau va 2 chot mong SUP05B.",
            color_rgb=(0.16, 0.42, 0.78),
        ),
        # 16. NEW SUP15B_PUMP_CRADLE (1x pump-only U-cradle with Dia 10 mm tube exit; replaces entire water tank & planter!)
        pd_mod.SupportSpec(
            part_id="SUP15B_PUMP_CRADLE",
            vi_name="Gia giu may bom mini 5V (chi giu bom, co ranh ra ong 10mm)",
            category="pump_cradle",
            qty=1,
            size_xyz=(51.0, 30.0, 22.0),
            engrave=pd_mod.EngraveSpec("S15B", "PUMP", 25.5, 15.0, 2.2, False),
            params={
                "outer_x": 51.0, "outer_y": 30.0, "base_h": 4.8, "wall_h": 22.0,
                "cavity_x": 45.6,  # 45.0 + 0.30/side
                "cavity_y": 24.6,  # 24.0 + 0.30/side
                "tube_slot_w": 10.4,  # clears OD 8.0 mm silicone tube (+1.2 mm/side)
                "tube_slot_z0": 11.0,
                "wire_slot_w": 8.0,
                "wire_slot_z0": 10.0,
                "tenon_span": 32.0, "tenon_x": 6.0, "tenon_y": 3.0, "tenon_h": 3.0,
            },
            mating_source="Mini 5V Pump 45x24x33 mm (OD 8mm tube) + 2x SUP05B into P01A (32.0 mm span)",
            assembly_placements=({"x": pmp_x, "y": pmp_y, "z": 0.0, "rot_z": 0.0},),
            notes="Gia chu U giu rieng may bom mini (bo be nuoc & chau cay), co ranh ong nuoc 10mm huong +X va ranh day huong -X.",
            color_rgb=(0.16, 0.64, 0.78),
        ),
        # 17. SUP16 (1x DC-022 strain relief behind compact P15)
        pd_mod.SupportSpec(**{
            **base_sups["SUP16_DC022_STRAIN_RELIEF"].__dict__,
            "assembly_placements": ({"x": D["DC_X"], "y": D["TY_F"] + 3.0, "z": D["DC_Z"], "rot_z": 0.0},),
        }),
        # 18. SUP17 (2x LED 5mm collars on P06)
        pd_mod.SupportSpec(**{
            **base_sups["SUP17_LED5MM_RETAINING_COLLAR"].__dict__,
            "assembly_placements": (
                {"x": X_M - 1.5, "y": Y_F + D["LED_LR_U"], "z": D["LED_Z"], "rot_z": 90.0, "face_sign": -1},
                {"x": X_M + 1.5, "y": Y_F + D["LED_BR_U"], "z": D["LED_Z"], "rot_z": -90.0, "face_sign": +1},
            ),
        }),
        # 19. SUP18 (1x Buzzer snap collar on P05)
        pd_mod.SupportSpec(**{
            **base_sups["SUP18_BUZZER_SNAP_COLLAR"].__dict__,
            "assembly_placements": ({"x": X_M, "y": Y_F + 3.0, "z": D["BUZZER_Z"], "rot_z": 0.0},),
        }),
        # 20. NEW SUP19_SOIL_PROBE_CLIP (1x compact vertical drop-in holder for YL-69 soil probe)
        pd_mod.SupportSpec(
            part_id="SUP19_SOIL_PROBE_CLIP",
            vi_name="Khe dung gon giu dau do am dat YL-69 (co the rut cam chau ngoai)",
            category="soil_probe_clip",
            qty=1,
            size_xyz=(12.0, 26.0, 18.0),
            engrave=pd_mod.EngraveSpec("S19", "", 6.0, 2.0, 1.4, False),
            params={
                "outer_x": 12.0, "outer_y": 26.0, "base_h": 5.0, "wall_h": 18.0,
                "slot_x": 3.5,   # clears 1.6 mm PCB probe
                "slot_y": 22.0,  # clears 20.0 mm probe width
                "tenon_x": 6.0, "tenon_y": 3.0, "tenon_h": 3.0,
            },
            mating_source="YL-69 soil probe 60x20x1.6 mm + 1x SUP05B into P01A",
            assembly_placements=({"x": sl_x, "y": sl_y, "z": 0.0, "rot_z": 0.0},),
            notes="Khe dung sieu gon (12x26x18) giu dau do am dat YL-69 canh LM393, thay the cau P14 va chau dat lon.",
            color_rgb=(0.24, 0.72, 0.48),
        ),
    ]
    return out


def run_gate_g0_self_check() -> int:
    """Gate G0 deterministic check for Demo 2: 0 fastener holes, 0 feet, <=210x210, packed clearances PASS."""
    cfg = Demo2PrintConfig()
    pcb = pcb_ssot.parse_kicad_hub_pcb(run_cli_check=False)
    panels, _ = build_small2_demo_design()
    mort_map = build_small2_demo_mortise_map(cfg)
    pieces, split_summary = build_small2_demo_piece_specs(cfg)
    supports = build_small2_demo_support_specs(cfg, pcb)
    hw_clr = check_demo2_hardware_clearances(min_cluster_gap_mm=5.0, min_relay_pair_gap_mm=2.0)

    errors: list[str] = []
    # Confirm 0 stand-off feet & 0 legacy tank/planter/P16/P17 parts
    forbidden_pids = {"SUP04_BASE_FOOT_CLIP", "SUP05_P16_TENON_RISER", "SUP15_WATER_TANK_LINER", "P16_PCB_PLATE", "P17_BASE_JOINER"}
    for item in list(pieces) + list(supports):
        if item.part_id in forbidden_pids:
            errors.append(f"Removed Demo 1 part still present: {item.part_id}")

    for ps in panels:
        ev = evaluate_demo2_panel_2d(ps, cfg, mort_map)
        for c in ev["circles"]:
            if c.get("kind") in pd_mod.STRIPPED_FASTENER_KINDS:
                errors.append(f"Fastener hole leaked on {ps.panel_id}: {c['name']}")

    for pc in pieces:
        add_u = max(
            (d.depth for d in pc.dovetails if d.axis == "U" and ((abs(pc.u_range[0] - d.cut_pos) < 1e-3 and d.male_side == +1) or (abs(pc.u_range[1] - d.cut_pos) < 1e-3 and d.male_side == -1))),
            default=0.0,
        )
        add_v = max(
            (d.depth for d in pc.dovetails if d.axis == "V" and ((abs(pc.v_range[0] - d.cut_pos) < 1e-3 and d.male_side == +1) or (abs(pc.v_range[1] - d.cut_pos) < 1e-3 and d.male_side == -1))),
            default=0.0,
        )
        if pc.source_panel_id == "P01B_BASE_HOUSE":
            add_v = max(add_v, DEMO2_DIMS["Y_SEAM_DT_DEPTH"])
        pw = (pc.u_range[1] - pc.u_range[0]) + add_u
        ph = (pc.v_range[1] - pc.v_range[0]) + add_v
        if max(pw, ph) > cfg.usable_x + 0.05:
            errors.append(f"Bed 210x210 overflow on {pc.part_id}: {pw:.2f} x {ph:.2f} mm")
        if pc.piece_count > 1 and len(pc.dovetails) == 0:
            errors.append(f"Split piece has 0 dovetails: {pc.part_id}")

    # Verify P01A cut u=149.0 clears every mortise & fascia slot by >= 3.0 mm
    p01a_ev = evaluate_demo2_panel_2d(next(p for p in panels if p.panel_id == "P01A_BASE_TECH"), cfg, mort_map)
    for r in p01a_ev["inner_rects"]:
        if r["u0"] - 3.0 < 149.0 < r["u0"] + r["du"] + 3.0:
            errors.append(f"P01A cut u=149.0 too close to {r['name']} ([{r['u0']:.1f}..{r['u0']+r['du']:.1f}])")

    # Verify Y_SEAM dovetails clear P01A mortises
    for xc in Y_SEAM_DOVETAIL_XS:
        for mt in mort_map["P01A_BASE_TECH"]:
            if abs(mt.cx - xc) < 8.0 and mt.cy + mt.dv / 2.0 > 96.0:
                errors.append(f"Y_SEAM dovetail at X={xc} too close to {mt.name}")

    for sup in supports:
        if max(sup.size_xyz[0], sup.size_xyz[1]) > cfg.usable_x + 0.05 or sup.size_xyz[2] > cfg.usable_z + 0.05:
            errors.append(f"Support bed overflow on {sup.part_id}: {sup.size_xyz}")

    if not hw_clr["passed"]:
        errors.append(f"Hardware clearance violation: {hw_clr['violations']}")

    print("=== SMALL24 DEMO 2 GATE G0 SELF-CHECK ===")
    print(f"Base envelope: {DEMO2_DIMS['BASE_L']} x {DEMO2_DIMS['BASE_W']} mm rectangular (P01A 280x103 + P01B 280x118, 0 feet)")
    print(f"House outer:   {DEMO2_DIMS['HOUSE_L']} x {DEMO2_DIMS['HOUSE_D']} x {DEMO2_DIMS['WALL_H']} mm (SG90 1:1 pivot ({DEMO2_DIMS['DOOR_PIVOT_X']}, {DEMO2_DIMS['DOOR_PIVOT_Y']}))")
    print(f"Panel pieces:  {len(pieces)} unique ({sum(p.qty for p in pieces)} instances) from {len(panels)} panels")
    for pid, info in split_summary.items():
        if info["is_split"]:
            print(f"  SPLIT {pid:18s}: {info['source_width_mm']:.1f}x{info['source_height_mm']:.1f} -> {info['piece_count']} pcs u={info['u_cuts_mm']}")
    print(f"Supports:      {len(supports)} unique ({sum(s.qty for s in supports)} instances)")
    print(f"Total parts:   {len(pieces) + len(supports)} unique / {sum(p.qty for p in pieces) + sum(s.qty for s in supports)} physical instances")
    print(f"HW clearances: min_cluster={hw_clr['measured_min_cluster_gap_mm']} mm ({hw_clr['closest_cluster_pair']}), relay_pair={hw_clr['measured_relay_pair_gap_mm']} mm, passed={hw_clr['passed']}")
    if errors:
        for e in errors:
            print(f"  [FAIL] {e}")
        return 1
    print("GATE G0: PASS (0 errors)")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_gate_g0_self_check())
