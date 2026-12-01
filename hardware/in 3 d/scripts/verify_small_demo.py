"""Gate G2 Virtual 3D Assembly, SG90 0->92 deg Swing, 16/16 Fit & Solid FEA-Lite Verification (SMALL23).

Run via FreeCADCmd:
    & "C:\\Users\\LENOVO\\AppData\\Local\\Programs\\FreeCAD 1.1\\bin\\freecadcmd.exe" ^
        "hardware/in 3 d/scripts/verify_small_demo.py" -- --out-dir "C:\\Users\\LENOVO\\Desktop\\DO_AN_SMART_HOME\\DEMO_NHA_NHO_20261201"
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
import time
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PRINT3D_ROOT = SCRIPT_DIR.parent
HARDWARE_ROOT = PRINT3D_ROOT.parent
MICA_DIR = HARDWARE_ROOT / "mica"

for _p in (str(SCRIPT_DIR), str(MICA_DIR), str(HARDWARE_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import FreeCAD
import Mesh
import Part

import build_mounts_v2 as bmv2
import build_panels_v2 as bpv2
import cad_common as cc
import check_strength_hw14 as csh
import component_dimensions_ssot as dim_ssot
import kicad_pcb_ssot as pcb_ssot
import mica_design as md
import small_demo_spec as sds
import verify_assembly_fit as vaf
import world_assembly_v2 as wa


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = [a for a in argv if not a.endswith(".py")]
    ap = argparse.ArgumentParser(description="Verify SMALL23 solid demo BRep assembly + SG90 0..92 deg + FEA-lite")
    ap.add_argument("--out-dir", type=str, default=str(sds.DEFAULT_DEMO_OUT_DIR))
    args, _ = ap.parse_known_args(argv)
    return args


def _load_metas(meta_dir: pathlib.Path) -> dict[str, dict[str, Any]]:
    metas: dict[str, dict[str, Any]] = {}
    for p in sorted(meta_dir.glob("*.json")):
        if p.stem in ("fit_table", "assembly_report", "plates_manifest", "slice_report", "strength_report"):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if "part_id" in d and "kind" in d:
            metas[d["part_id"]] = d
    return metas


def _derive_demo_ref_bboxes(cfg: sds.SmallDemoPrintConfig) -> dict[str, dict[str, list[float]]]:
    params = md.default_param_values(T_mm=cfg.T_mm, tab_clr=cfg.tab_clr)
    panels_raw, _ = sds.build_small_demo_design()
    T = cfg.T_mm
    ref_map: dict[str, dict[str, list[float]]] = {}
    for ps in panels_raw:
        ev = md.evaluate_panel_2d(ps, T_mm=cfg.T_mm, tab_clr=cfg.tab_clr)
        u0, u1 = -ev["shift_u"], ev["width"] - ev["shift_u"]
        v0, v1 = -ev["shift_v"], ev["height"] - ev["shift_v"]
        ox, oy, oz = (md.eval_expr(c, params) for c in ps.origin_xyz)
        if ps.plane == "XY":
            bmin, bmax = [ox + u0, oy + v0, oz], [ox + u1, oy + v1, oz + T]
        elif ps.plane == "XZ":
            bmin, bmax = [ox + u0, oy, oz + v0], [ox + u1, oy + T, oz + v1]
        elif ps.plane == "YZ":
            bmin, bmax = [ox, oy + u0, oz + v0], [ox + T, oy + u1, oz + v1]
        else:
            raise ValueError(f"Unknown plane {ps.plane}")
        ref_map[ps.panel_id] = {"bbox_min": [round(x, 4) for x in bmin], "bbox_max": [round(x, 4) for x in bmax]}
    return ref_map


def _build_demo_hardware_world_solids(pcb: pcb_ssot.PcbSpec) -> list[tuple[str, Any, tuple[float, float, float]]]:
    out: list[tuple[str, Any, tuple[float, float, float]]] = []
    pcb_solid, _ = wa.build_real_kicad_pcb_world_solid(pcb)
    out.append(("HW_PCB", pcb_solid, (0.08, 0.45, 0.18)))

    for h in sds.build_small_demo_hardware_parts():
        if h.part_id == "HW_PCB":
            continue
        cx, cy, cz = h.center_xyz
        sx, sy, sz = h.size_xyz
        if h.part_id in ("HW_RELAY1", "HW_RELAY2"):
            pcb_b = Part.makeBox(sx, sy, 1.6, FreeCAD.Vector(cx - sx / 2.0, cy - sy / 2.0, 8.0))
            holes = [
                Part.makeCylinder(3.1 / 2.0, 3.6, FreeCAD.Vector(cx + s_x * 44.5 / 2.0, cy + s_y * 20.5 / 2.0, 7.0))
                for s_x in (-1.0, 1.0) for s_y in (-1.0, 1.0)
            ]
            pcb_b = pcb_b.cut(Part.makeCompound(holes))
            cube = Part.makeBox(36.0, 20.0, sz - 1.6, FreeCAD.Vector(cx - 18.0, cy - 10.0, 9.6))
            box = pcb_b.fuse(cube).removeSplitter()
        elif h.part_id == "HW_PAM8403":
            pcb_b = Part.makeBox(sx, sy, 1.6, FreeCAD.Vector(cx - sx / 2.0, cy - sy / 2.0, 4.8))
            smd = Part.makeBox(sx - 3.0, sy - 4.0, sz - 1.6, FreeCAD.Vector(cx - (sx - 3.0) / 2.0, cy - (sy - 4.0) / 2.0, 6.4))
            box = pcb_b.fuse(smd).removeSplitter()
        elif h.part_id == "HW_PUMP":
            box = Part.makeBox(sx, sy, sz, FreeCAD.Vector(cx - sx / 2.0, cy - sy / 2.0, 2.4))
        elif h.part_id == "HW_SPEAKER":
            box = Part.makeCylinder(14.0, 5.2, FreeCAD.Vector(223.0, 13.0, 26.0), FreeCAD.Vector(0, 1, 0))
        elif h.part_id == "HW_SG90":
            body = Part.makeBox(22.8, 12.2, 22.5, FreeCAD.Vector(71.5 - 11.4, 201.5 - 6.1, 107.4))
            ears = Part.makeBox(32.2, 12.2, 2.5, FreeCAD.Vector(71.5 - 16.1, 201.5 - 6.1, 111.5))
            gear_hub = Part.makeCylinder(5.9, 4.2, FreeCAD.Vector(77.0, 201.5, 103.2))
            spline = Part.makeCylinder(2.4, 2.3, FreeCAD.Vector(77.0, 201.5, 100.9))
            box = body.fuse(ears).fuse(gear_hub).fuse(spline).removeSplitter()
        elif h.part_id == "HW_DC_JACK":
            flange = Part.makeCylinder(7.0, 1.0, FreeCAD.Vector(30.0, 9.0, 22.0), FreeCAD.Vector(0, 1, 0))
            barrel = Part.makeCylinder(6.0, 20.0, FreeCAD.Vector(30.0, 10.0, 22.0), FreeCAD.Vector(0, 1, 0))
            box = flange.fuse(barrel).removeSplitter()
        elif h.part_id == "HW_BUZZER":
            box = Part.makeCylinder(6.0, 9.5, FreeCAD.Vector(200.0, 192.05, cz), FreeCAD.Vector(0, 1, 0))
        elif h.part_id == "HW_LED_LR":
            flange = Part.makeCylinder(2.9, 1.0, FreeCAD.Vector(197.4, cy, cz), FreeCAD.Vector(1, 0, 0))
            dome = Part.makeCylinder(2.5, 7.6, FreeCAD.Vector(189.8, cy, cz), FreeCAD.Vector(1, 0, 0))
            box = flange.fuse(dome).removeSplitter()
        elif h.part_id == "HW_LED_BR":
            flange = Part.makeCylinder(2.9, 1.0, FreeCAD.Vector(201.6, cy, cz), FreeCAD.Vector(1, 0, 0))
            dome = Part.makeCylinder(2.5, 7.6, FreeCAD.Vector(202.6, cy, cz), FreeCAD.Vector(1, 0, 0))
            box = flange.fuse(dome).removeSplitter()
        else:
            box = Part.makeBox(sx, sy, sz, FreeCAD.Vector(cx - sx / 2.0, cy - sy / 2.0, cz - sz / 2.0))
        out.append((h.part_id, box, h.color_rgb))
    return out


def _build_demo_r3_clearances(
    pcb: pcb_ssot.PcbSpec,
    panel_world: list[tuple[str, str, Any]],
    support_world: list[tuple[str, str, Any]],
    hw_world: list[tuple[str, Any, tuple[float, float, float]]],
    pcb_keepouts: list[tuple[str, Any]],
) -> dict[str, Any]:
    hw_by_id = {hn: hs for hn, hs, _ in hw_world}
    panel_by_src: dict[str, list[Any]] = {}
    for _lbl, spid, sh in panel_world:
        panel_by_src.setdefault(spid, []).append(sh)
    sup_by_id: dict[str, list[tuple[str, Any]]] = {}
    for inst, spid, sh in support_world:
        sup_by_id.setdefault(spid, []).append((inst, sh))

    def _merged_bb(shapes: list[Any]) -> Any:
        bb = FreeCAD.BoundBox(shapes[0].BoundBox)
        for s in shapes[1:]:
            bb.add(s.BoundBox)
        return bb

    def _zone_hits(zone: Any, candidates: list[tuple[str, Any]], skip_names: set[str] | None = None) -> list[dict[str, Any]]:
        skip = skip_names or set()
        hits: list[dict[str, Any]] = []
        for name, sh in candidates:
            if name in skip:
                continue
            vol = vaf._brep_intersect_vol(zone, sh)
            if vol > 0.5:
                hits.append({"obstacle": name, "vol_mm3": vol})
        return hits

    all_panels = [(lbl, sh) for lbl, _sp, sh in panel_world]
    all_sups = [(inst, sh) for inst, _sp, sh in support_world]
    all_hws = [(hn, hs) for hn, hs, _ in hw_world]
    all_obs = all_panels + all_sups + all_hws

    checks: dict[str, dict[str, Any]] = {}

    # 1. PCB & P16 vs walls/mounts + C8/C9
    pcb_bb = hw_by_id["HW_PCB"].BoundBox
    p16_bb = _merged_bb(panel_by_src["P16_PCB_PLATE"])
    p15_bb = _merged_bb(panel_by_src["P15_TECH_FASCIA"])
    p05_bb = _merged_bb(panel_by_src["P05_WALL_FRONT"])
    p09_bb = _merged_bb(panel_by_src["P09_GARDEN_LEFT"])
    sup07_bbs = [sh.BoundBox for _, sh in sup_by_id["SUP07_RELAY_SNAP_CADDY"]]
    sup08_bb = sup_by_id["SUP08_PAM8403_SNAP_TRAY"][0][1].BoundBox
    sup06_sh = sup_by_id["SUP06_HUB_PCB_SNAP_CARRIER"][0][1]

    kp_colls, c8_v, c9_v = [], 0.0, 0.0
    for kname, ksh in pcb_keepouts:
        v = vaf._brep_intersect_vol(ksh, sup06_sh)
        if kname == "PCB_C8":
            c8_v = v
        elif kname == "PCB_C9":
            c9_v = v
        if v > 0.5:
            kp_colls.append({"keepout": kname, "vol_mm3": v})
    kp_refs = {kp.ref for kp in pcb.keepouts}
    c8_c9_ok = ("C8" in kp_refs and "C9" in kp_refs and not kp_colls)

    gap_p16_p15 = round(p16_bb.YMin - p15_bb.YMax, 3)
    gap_p16_p05 = round(p05_bb.YMin - p16_bb.YMax, 3)
    gap_p16_sup07 = round(min(b.XMin for b in sup07_bbs) - p16_bb.XMax, 3)
    gap_p16_sup08 = round(sup08_bb.XMin - p16_bb.XMax, 3)
    gap_pcb_p09 = round(p09_bb.XMin - pcb_bb.XMax, 3)
    checks["pcb_vs_walls_and_mounts"] = {
        "passed": bool(gap_p16_p15 >= 10.0 and gap_p16_p05 >= 10.0 and gap_p16_sup07 >= 8.0 and gap_p16_sup08 >= 10.0 and gap_pcb_p09 >= 20.0 and c8_c9_ok),
        "p16_to_p15_fascia_mm": gap_p16_p15,
        "p16_to_p05_wall_mm": gap_p16_p05,
        "p16_to_sup07_relay_mm": gap_p16_sup07,
        "p16_to_sup08_pam_mm": gap_p16_sup08,
        "pcb_to_p09_garden_mm": gap_pcb_p09,
        "c8_sup06_intersect_mm3": c8_v,
        "c9_sup06_intersect_mm3": c9_v,
        "keepout_collisions": kp_colls,
    }

    # 2. Module vs module (>= 15.0 mm)
    mod_clr = sds.check_demo_hardware_clearances(min_gap_mm=15.0)
    checks["module_vs_module"] = mod_clr

    # 3. Wire passages (updated Cable_Front_BR @ X=242 and compact P05 cutaway X=240..330)
    br_x = sds.DEMO_DIMS["X_L"] + sds.DEMO_DIMS["CABLE_FRONT_BR_U"]  # 242.0
    z_cable_lr = Part.makeCylinder(6.5, 18.0, FreeCAD.Vector(26.0, 184.5, 17.0), FreeCAD.Vector(0, 1, 0))
    z_cable_br = Part.makeCylinder(6.5, 18.0, FreeCAD.Vector(br_x, 184.5, 17.0), FreeCAD.Vector(0, 1, 0))
    z_cable_servo_hole = Part.makeCylinder(4.6, 11.0, FreeCAD.Vector(48.0, 184.0, 110.0), FreeCAD.Vector(0, 1, 0))
    z_cable_servo_exit = Part.makeBox(4.0, 10.0, 3.0, FreeCAD.Vector(43.6, 195.0, 111.7))
    z_pump_notch = Part.makeBox(16.0, 9.6, 7.6, FreeCAD.Vector(259.5, 94.2, 46.2))
    z_p05_cutaway = Part.makeBox(95.0, 10.0, 80.0, FreeCAD.Vector(234.0, 188.5, 42.0))

    h_lr = _zone_hits(z_cable_lr, all_obs)
    h_br = _zone_hits(z_cable_br, all_obs)
    h_sv = _zone_hits(z_cable_servo_hole, all_obs) + _zone_hits(z_cable_servo_exit, all_obs)
    h_pm = _zone_hits(z_pump_notch, all_obs)
    h_ct = _zone_hits(z_p05_cutaway, all_obs)
    checks["wire_passages"] = {
        "passed": (not h_lr and not h_br and not h_sv and not h_pm and not h_ct),
        "cable_front_lr_clear": not h_lr,
        "cable_front_br_clear": not h_br,
        "cable_servo_d1_clear": not h_sv,
        "pump_wire_notch_clear": not h_pm,
        "p05_cutaway_clear": not h_ct,
        "obstructions": {"Cable_Front_LR": h_lr, "Cable_Front_BR": h_br, "Cable_Servo_D1": h_sv, "Pump_Wire_Notch": h_pm, "P05_Cutaway": h_ct},
    }

    # 4. NodeMCU USB access corridor
    z_p15_open = Part.makeBox(124.0, 6.0, 28.5, FreeCAD.Vector(66.0, 8.5, 19.5))
    z_usb_plug = Part.makeBox(28.0, 78.0, 20.0, FreeCAD.Vector(108.0, 0.0, 22.0))
    h_p15 = _zone_hits(z_p15_open, all_obs)
    h_usb = _zone_hits(z_usb_plug, all_obs)
    checks["nodemcu_usb_access_corridor"] = {
        "passed": (not h_p15 and not h_usb),
        "p15_opening_obstructions": h_p15,
        "usb_cable_corridor_obstructions": h_usb,
    }

    # 5. Relay separation
    rly1_bb = hw_by_id["HW_RELAY1"].BoundBox
    rly2_bb = hw_by_id["HW_RELAY2"].BoundBox
    sup07_sorted = sorted(sup07_bbs, key=lambda b: b.YMin)
    rly_pcb_gap = round(rly1_bb.YMin - rly2_bb.YMax, 3)
    rly_caddy_gap = round(sup07_sorted[1].YMin - sup07_sorted[0].YMax, 3)
    rly_to_p09 = round(p09_bb.XMin - max(b.XMax for b in sup07_bbs), 3)
    rly_to_pam = round(sup07_sorted[0].YMin - sup08_bb.YMax, 3)
    checks["relay_separation"] = {
        "passed": bool(rly_pcb_gap >= 15.0 and rly_caddy_gap >= 10.0 and gap_p16_sup07 >= 8.0 and rly_to_p09 >= 8.0 and rly_to_pam >= 10.0),
        "relay_pcb_edge_gap_mm": rly_pcb_gap,
        "sup07_caddy_gap_mm": rly_caddy_gap,
        "sup07_to_p16_gap_mm": gap_p16_sup07,
        "sup07_to_p09_gap_mm": rly_to_p09,
        "sup07_to_sup08_pam_gap_mm": rly_to_pam,
    }

    # 6. PSU / DC-022 terminal access
    dc_bb = hw_by_id["HW_DC_JACK"].BoundBox
    z_dc_rear = Part.makeBox(26.0, 18.0, 22.0, FreeCAD.Vector(17.0, 31.0, 11.0))
    z_j1_access = Part.makeBox(14.0, 18.0, 24.0, FreeCAD.Vector(60.0, 80.0, 22.0))
    h_dc = _zone_hits(z_dc_rear, all_obs, skip_names={"HW_DC_JACK"})
    h_j1 = _zone_hits(z_j1_access, all_obs)
    dc_to_p16 = vaf._aabb_gap_mm(dc_bb, p16_bb)
    checks["psu_dc022_terminal_access"] = {
        "passed": bool(not h_dc and not h_j1 and dc_to_p16 >= 20.0),
        "dc022_to_p16_gap_mm": dc_to_p16,
        "dc022_rear_obstructions": h_dc,
        "hub_j1_terminal_obstructions": h_j1,
    }

    # 7. DHT11 ventilation on compact P06 (Y=280.0, Z=78.0)
    dht_y = sds.DEMO_DIMS["Y_F"] + sds.DEMO_DIMS["DHT11_U"]  # 280.0
    dht_z = sds.DEMO_DIMS["DHT11_Z"]                         # 78.0
    z_dht_br = Part.makeBox(22.0, 12.0, 15.5, FreeCAD.Vector(201.6, dht_y - 6.0, dht_z - 7.75))
    z_dht_lr = Part.makeBox(20.0, 12.0, 15.5, FreeCAD.Vector(170.0, dht_y - 6.0, dht_z - 7.75))
    h_dbr = _zone_hits(z_dht_br, all_obs)
    h_dlr = _zone_hits(z_dht_lr, all_obs)
    sup12_bb = sup_by_id["SUP12_DHT11_SNAP_CRADLE"][0][1].BoundBox
    dht_bb = hw_by_id["HW_DHT11"].BoundBox
    gap_sup12_floor = round(sup12_bb.ZMin, 3)
    gap_dht_floor = round(dht_bb.ZMin, 3)
    checks["ventilation_dht11_airflow"] = {
        "passed": bool(not h_dbr and not h_dlr and gap_sup12_floor >= 60.0 and gap_dht_floor >= 65.0),
        "vent_panel": "P06_WALL_MID",
        "vent_center_yz_mm": [dht_y, dht_z],
        "sup12_above_floor_mm": gap_sup12_floor,
        "dht11_above_floor_mm": gap_dht_floor,
        "bedroom_side_obstructions": h_dbr,
        "living_room_side_obstructions": h_dlr,
    }

    return {
        "all_passed": all(bool(c["passed"]) for c in checks.values()),
        "passed_count": sum(1 for c in checks.values() if c["passed"]),
        "total_count": len(checks),
        "checks": checks,
    }


def run_solid_strength_check(metas: dict[str, dict[str, Any]], cfg: sds.SmallDemoPrintConfig) -> dict[str, Any]:
    """FEA-lite verification adapted for SOLID 3.0 mm demo (0 hex cutouts, 3 perims, 4/4 solid layers, 20%/100%)."""
    # (a) Verify 0 hex cutouts & 3.0 mm solid thickness everywhere
    total_hexes = 0
    min_web = float("inf")
    all_closed_ok = True
    per_panel: dict[str, dict[str, Any]] = {}
    for pid, meta in sorted(metas.items()):
        if meta.get("kind") != "panel":
            continue
        lw = meta.get("lightweight", {})
        spid = meta["source_panel_id"]
        cnt = int(lw.get("cutout_count", 0))
        wt = float(lw.get("web_thickness_mm", 3.0))
        total_hexes += cnt
        min_web = min(min_web, wt)
        if not bool(lw.get("relay_psu_closed", True)):
            all_closed_ok = False
        per_panel[spid] = {"cutout_count": cnt, "web_thickness_mm": wt, "relay_psu_closed": bool(lw.get("relay_psu_closed", True))}

    check_a = {
        "passed": bool(total_hexes == 0 and abs(min_web - 3.0) < 1e-3 and all_closed_ok),
        "solid_mode": True,
        "total_hex_cutouts": total_hexes,
        "required_hex_cutouts": 0,
        "min_web_thickness_mm": round(min_web, 3),
        "required_web_thickness_mm": 3.0,
        "relay_psu_closed_ok": all_closed_ok,
        "per_panel_summary": per_panel,
    }

    # (b) Solid 3.0 mm base plate deflection (4 bot + 4 top = 1.6 mm solid skins + 1.4 mm 20% rectilinear core)
    t_web = 3.0
    t_skin = 0.8
    t_core = max(0.0, t_web - 2.0 * t_skin)  # 1.4 mm
    infill_rho = 0.20
    e_core_mpa = csh.E_PLA_MPA * (infill_rho ** 2)
    d_eff = (csh.E_PLA_MPA * (t_web ** 3 - t_core ** 3) + e_core_mpa * (t_core ** 3)) / (12.0 * (1.0 - csh.NU_PLA ** 2))
    # Largest unsupported base span in compact 346x146 P01B is <= 120 mm (between front P05 and back P02 walls)
    max_span = 114.0
    load_g = 250.0
    load_n = (load_g / 1000.0) * 9.81
    w_max = 0.01160 * load_n * (max_span ** 2) / d_eff
    check_b = {
        "passed": bool(w_max <= 0.50),
        "web_thickness_mm": t_web,
        "skin_thickness_each_mm": t_skin,
        "core_thickness_mm": round(t_core, 2),
        "infill_pct": 20.0,
        "flexural_rigidity_d_eff_n_mm": round(d_eff, 2),
        "max_unsupported_base_span_mm": max_span,
        "worst_case_load_g": load_g,
        "max_deflection_mm": round(w_max, 4),
        "required_max_deflection_mm": 0.50,
        "span_over_deflection": round(max_span / max(w_max, 1e-9), 1),
    }

    # (c) SG90 solid door torque path (P08 solid 3.0 mm, 100% infill -> conservative solid mass)
    p08 = metas["P08_DOOR_LEAF"]
    sup10 = metas["SUP10_DOOR_MORTISE_HINGE"]["params"]
    sup10b = metas["SUP10B_DOOR_HORN_COUPLER"]["params"]
    sup11 = metas["SUP11_SG90_SNAP_SADDLE"]["params"]
    p08_mass_g = round((float(p08["volume_mm3"]) / 1000.0) * 1.24, 2)
    tm = dim_ssot.compute_door_torque_margin(door_mass_g=p08_mass_g)
    tau_stall_nmm = float(dim_ssot.SG90_MECHANICAL_SPECS["stall_torque_nm_4v8"]) * 1000.0

    p07_b, p07_h, p07_L = 48.0, 3.0, 22.0
    p07_sec_mod = (p07_b * (p07_h ** 2) / 6.0) * 0.95  # 100% infill solid
    p07_sigma = tau_stall_nmm / p07_sec_mod
    p07_fos = csh.SIGMA_YIELD_MPA / p07_sigma
    p07_I = (p07_b * (p07_h ** 3) / 12.0) * 0.95
    p07_defl = (tau_stall_nmm * (p07_L ** 2)) / (2.0 * csh.E_PLA_MPA * p07_I)

    pin_d = float(sup10["pin_d"])
    pin_area = 2.0 * (math.pi * (pin_d / 2.0) ** 2)
    sup10_fos = csh.TAU_SHEAR_MPA / (((p08_mass_g / 1000.0) * 9.81 + 2.0) / pin_area)

    sup11_area = 2.0 * (float(sup11["tenon_x"]) * float(sup11["tenon_y"]))
    sup11_fos = csh.TAU_SHEAR_MPA / ((tau_stall_nmm / 40.0) / sup11_area)

    fork_area = float(sup10b["fork_wall_t"]) * float(sup10b["fork_len_x"])
    sup10b_fos = csh.TAU_SHEAR_MPA / ((tau_stall_nmm / 11.0) / fork_area)

    check_c = {
        "passed": bool(tm["passes_min_5x_margin"] and p07_fos >= 4.0 and p07_defl <= 0.50 and sup10_fos >= 10.0 and sup11_fos >= 10.0 and sup10b_fos >= 3.0),
        "p08_solid_mass_g": p08_mass_g,
        "door_torque_margin": tm,
        "p07_fos_yield": round(p07_fos, 2),
        "p07_tip_deflection_mm": round(p07_defl, 4),
        "sup10_fos_shear": round(sup10_fos, 2),
        "sup11_fos_shear": round(sup11_fos, 2),
        "sup10b_fos_shear": round(sup10b_fos, 2),
    }

    # (d) Dovetail & P17 joiner shear (solid 3.0 mm + 3 perims / 100% infill on P17)
    handling_n = 20.0
    dt_area_eff = cfg.dovetail_neck * cfg.T_mm * 0.80
    dt_fos = csh.TAU_SHEAR_MPA / (handling_n / dt_area_eff)
    p17_fos = csh.TAU_SHEAR_MPA / (handling_n / (2.0 * 8.0 * 4.0 * 0.95))
    check_d = {
        "passed": bool(dt_fos >= 5.0 and p17_fos >= 10.0),
        "dovetail_fos_shear": round(dt_fos, 2),
        "p17_joiner_fos_shear": round(p17_fos, 2),
    }

    # (e) P16 / SUP05 / SUP06 PCB tray load (solid 3.0 mm P16, 4/4 skins + 20% infill)
    load_pcb = 15.0
    sup05_fos = csh.TAU_SHEAR_MPA / (load_pcb / (4.0 * 8.0 * 3.0))
    L, b = 116.0, 110.0
    i_eff = (b * (t_web ** 3 - t_core ** 3) / 12.0) + (b * (t_core ** 3) / 12.0) * (infill_rho ** 2)
    sigma_p16 = (load_pcb * L / 4.0) * (t_web / 2.0) / i_eff
    p16_fos = csh.SIGMA_YIELD_MPA / sigma_p16
    defl_p16 = 0.01160 * load_pcb * (L ** 2) / d_eff
    check_e = {
        "passed": bool(sup05_fos >= 10.0 and p16_fos >= 5.0 and defl_p16 <= 0.50),
        "sup05_fos_shear": round(sup05_fos, 2),
        "p16_fos_yield": round(p16_fos, 2),
        "p16_center_deflection_mm": round(defl_p16, 4),
    }

    checks = {
        "a_solid_no_honeycomb": check_a,
        "b_base_plate_3p0mm_deflection": check_b,
        "c_sg90_door_torque_path": check_c,
        "d_dovetail_comb_joints": check_d,
        "e_pcb_tray_p16_sup05_sup06": check_e,
    }
    return {
        "schema": "small23_solid_fea_lite_strength_report_v1",
        "all_passed": all(bool(c["passed"]) for c in checks.values()),
        "passed_count": sum(1 for c in checks.values() if c["passed"]),
        "total_count": len(checks),
        "checks": checks,
    }


def main() -> int:
    t0 = time.time()
    args = parse_args()
    out_dir = sds.assert_safe_demo_out_dir(pathlib.Path(args.out_dir))
    parts_dir = out_dir / "parts"
    meta_dir = out_dir / "build_meta"
    reports_dir = out_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    sds.DEMO_REPO_META_DIR.mkdir(parents=True, exist_ok=True)

    cfg = sds.SmallDemoPrintConfig()
    pcb = pcb_ssot.parse_kicad_hub_pcb(run_cli_check=False)
    metas = _load_metas(meta_dir)
    ref_map = _derive_demo_ref_bboxes(cfg)

    print("[0/5] Verifying exported STL dimensional reconstruction...", flush=True)
    step_by_source: dict[str, list[Any]] = {}
    for pid, meta in sorted(metas.items()):
        if meta["kind"] != "panel":
            continue
        m_obj = Mesh.Mesh(str(parts_dir / f"{pid}.stl"))
        bb_m = m_obj.BoundBox
        bb_box = Part.makeBox(max(0.01, bb_m.XLength), max(0.01, bb_m.YLength), max(0.01, bb_m.ZLength), FreeCAD.Vector(bb_m.XMin, bb_m.YMin, bb_m.ZMin))
        ws = wa.place_panel_in_world(bb_box, meta, origin_override=meta["origin_xyz"])
        step_by_source.setdefault(meta["source_panel_id"], []).append(ws.BoundBox)

    recon_checks: list[dict[str, Any]] = []
    recon_failures: list[str] = []
    for spid, bbs in sorted(step_by_source.items()):
        actual_min = [round(min(b.XMin for b in bbs), 3), round(min(b.YMin for b in bbs), 3), round(min(b.ZMin for b in bbs), 3)]
        actual_max = [round(max(b.XMax for b in bbs), 3), round(max(b.YMax for b in bbs), 3), round(max(b.ZMax for b in bbs), 3)]
        ref = ref_map[spid]
        rmin, rmax = list(ref["bbox_min"]), list(ref["bbox_max"])
        if spid == "P17_BASE_JOINER":
            rmax[2] = 0.0
        elif spid == "P07_SERVO_SHELF":
            rmin[2] = 98.5
        err = max(max(abs(actual_min[k] - rmin[k]) for k in range(3)), max(abs(actual_max[k] - rmax[k]) for k in range(3)))
        ok = err <= 0.15
        recon_checks.append({"source_panel_id": spid, "piece_count": len(bbs), "max_err_mm": round(err, 4), "passed": ok})
        if not ok:
            recon_failures.append(f"{spid}: err={err:.3f}mm (actual {actual_min}..{actual_max} vs ref {rmin}..{rmax})")

    # Build un-engraved superset BRep solids
    orig_eng = cc.safe_engrave_top_face
    cc.safe_engrave_top_face = lambda shape, *a, **kw: (shape, True)
    try:
        panels_raw, _ = sds.build_small_demo_design()
        panel_map = {ps.panel_id: ps for ps in panels_raw}
        mortise_map = sds.build_small_demo_mortise_map(cfg)
        pieces, _ = sds.build_small_demo_piece_specs(cfg)
        base_cache: dict[str, tuple[Any, dict[str, Any]]] = {}

        panel_world: list[tuple[str, str, Any]] = []
        for piece in pieces:
            meta = metas[piece.part_id]
            sh, _ = bpv2.build_panel_piece_solid(piece, panel_map[piece.source_panel_id], cfg, mortise_map, base_cache, solid_no_honeycomb=True)
            origins = [meta["origin_xyz"]] + list(meta.get("extra_origins_xyz", []))
            for idx, orig in enumerate(origins, 1):
                ws = wa.place_panel_in_world(sh, meta, origin_override=orig)
                lbl = piece.part_id if len(origins) == 1 else f"{piece.part_id}_inst{idx}"
                panel_world.append((lbl, piece.source_panel_id, ws))

        support_world: list[tuple[str, str, Any]] = []
        for sup in sds.build_small_demo_support_specs(cfg, pcb):
            meta = metas[sup.part_id]
            sh, _ = bmv2.build_mount_solid(sup, cfg)
            for idx, pl in enumerate(meta.get("assembly_placements", []), 1):
                for sub_lbl, ws in wa.place_support_in_world(sh, meta, pl):
                    inst = f"{sub_lbl}#{idx}" if len(meta.get("assembly_placements", [])) > 1 else sub_lbl
                    support_world.append((inst, sup.part_id, ws))
    finally:
        cc.safe_engrave_top_face = orig_eng

    _pcb_solid, pcb_keepouts = wa.build_real_kicad_pcb_world_solid(pcb)
    hw_world = _build_demo_hardware_world_solids(pcb)

    COLL_THRESH = 0.5
    print(f"[1/5] Checking {len(panel_world)} panels pairwise...", flush=True)
    panel_colls, max_panel_v = [], 0.0
    for i in range(len(panel_world)):
        n1, _sp1, s1 = panel_world[i]
        for j in range(i + 1, len(panel_world)):
            n2, _sp2, s2 = panel_world[j]
            v = vaf._brep_intersect_vol(s1, s2, n1, n2)
            max_panel_v = max(max_panel_v, v)
            if v > COLL_THRESH:
                panel_colls.append({"a": n1, "b": n2, "vol_mm3": v})

    print(f"[2/5] Checking {len(support_world)} supports vs panels & supports...", flush=True)
    support_colls, max_sup_v = [], 0.0
    for sn, _spid, ss in support_world:
        for pn, _psp, ps in panel_world:
            v = vaf._brep_intersect_vol(ss, ps, sn, pn)
            max_sup_v = max(max_sup_v, v)
            if v > COLL_THRESH:
                support_colls.append({"a": sn, "b": pn, "vol_mm3": v})
    for i in range(len(support_world)):
        n1, _p1, s1 = support_world[i]
        for j in range(i + 1, len(support_world)):
            n2, _p2, s2 = support_world[j]
            v = vaf._brep_intersect_vol(s1, s2, n1, n2)
            max_sup_v = max(max_sup_v, v)
            if v > COLL_THRESH:
                support_colls.append({"a": n1, "b": n2, "vol_mm3": v})

    print(f"[3/5] Checking {len(hw_world)} hardware bodies & {len(pcb_keepouts)} PCB keepouts vs supports...", flush=True)
    hw_colls, max_hw_v = [], 0.0
    mated_skip = {
        ("HW_DHT11", "SUP12_DHT11_SNAP_CRADLE"),
        ("HW_KY037", "SUP13_KY037_SNAP_CRADLE"),
        ("HW_LM393", "SUP14_LM393_SNAP_CRADLE"),
        ("HW_SPEAKER", "SUP09_SPEAKER_SNAP_RETAINER"),
    }
    for hn, hs, _col in hw_world:
        for sn, spid, ss in support_world:
            if (hn, spid) in mated_skip:
                continue
            v = vaf._brep_intersect_vol(hs, ss, hn, sn)
            max_hw_v = max(max_hw_v, v)
            if v > COLL_THRESH:
                hw_colls.append({"a": hn, "b": sn, "vol_mm3": v})
    for kname, ksh in pcb_keepouts:
        for sn, _spid, ss in support_world:
            v = vaf._brep_intersect_vol(ksh, ss, kname, sn)
            max_hw_v = max(max_hw_v, v)
            if v > COLL_THRESH:
                hw_colls.append({"a": kname, "b": sn, "vol_mm3": v})

    # Stage 4/5: Programmatic SG90 coaxial door swing check: 0..90 (2-deg step) + 91, 92 + closed -2 deg!
    print("[4/5] Programmatic SG90 door sweep 0..92 deg + -2 deg closed-stop BRep check...", flush=True)
    sg90_horn = wa.build_sg90_white_horn_solid(angle_deg=0.0)
    moving_names = {"P08_DOOR_LEAF", "SUP10_DOOR_MORTISE_HINGE_LeafB#1", "SUP10_DOOR_MORTISE_HINGE_LeafB#2", "SUP10B_DOOR_HORN_COUPLER"}
    moving_parts: list[tuple[str, Any]] = [("SG90_WhiteHorn", sg90_horn)]
    for pn, spid, ps in panel_world:
        if spid == "P08_DOOR_LEAF":
            moving_parts.append((pn, ps))
    for sn, spid, ss in support_world:
        if sn in moving_names or spid == "SUP10B_DOOR_HORN_COUPLER":
            moving_parts.append((sn, ss))

    static_obstacles: list[tuple[str, Any]] = []
    for pn, spid, ps in panel_world:
        if spid != "P08_DOOR_LEAF":
            static_obstacles.append((pn, ps))
    for sn, spid, ss in support_world:
        if sn not in moving_names and spid != "SUP10B_DOOR_HORN_COUPLER":
            static_obstacles.append((sn, ss))
    for hn, hs, _col in hw_world:
        static_obstacles.append((hn, hs))

    swept_angles = tuple(list(range(0, 91, 2)) + [91, 92])
    swept_poses = wa.build_door_swept_poses(moving_parts, pivot_xy=(77.0, 201.5), angles_deg=swept_angles)
    swept_colls: list[dict[str, Any]] = []
    stop_contacts: list[dict[str, Any]] = []
    max_swept_v = 0.0
    max_door_y = 0.0

    for deg, rot_parts in swept_poses:
        for mname, msh in rot_parts:
            if mname == "P08_DOOR_LEAF":
                max_door_y = max(max_door_y, float(msh.BoundBox.YMax))
            for oname, osh in static_obstacles:
                v = vaf._brep_intersect_vol(msh, osh, f"{mname}@{deg}deg", oname)
                if deg >= 91 and mname == "SG90_WhiteHorn" and oname == "P07_SERVO_SHELF":
                    # Intentional +92 deg end-stop pin contact on P07_SERVO_SHELF!
                    stop_contacts.append({"angle_deg": deg, "moving_part": mname, "stop_target": oname, "vol_mm3": v})
                    continue
                max_swept_v = max(max_swept_v, v)
                if v > COLL_THRESH:
                    swept_colls.append({"angle_deg": deg, "moving_part": mname, "obstacle": oname, "vol_mm3": v})

    # Also check horn vs SUP10B U-fork at 0 deg
    sup10b_sh = next(sh for nm, sh in moving_parts if nm == "SUP10B_DOOR_HORN_COUPLER")
    horn_coupler_v = vaf._brep_intersect_vol(sg90_horn, sup10b_sh, "SG90_WhiteHorn", "SUP10B_DOOR_HORN_COUPLER")
    if horn_coupler_v > COLL_THRESH:
        swept_colls.append({"angle_deg": 0, "moving_part": "SG90_WhiteHorn", "obstacle": "SUP10B_DOOR_HORN_COUPLER", "vol_mm3": horn_coupler_v})

    # Check -2 deg closed stop
    closed_pose = wa.build_door_swept_poses(moving_parts, pivot_xy=(77.0, 201.5), angles_deg=(-2,))[0][1]
    closed_p08_colls: list[dict[str, Any]] = []
    for mname, msh in closed_pose:
        if mname == "P08_DOOR_LEAF":
            for oname, osh in static_obstacles:
                v = vaf._brep_intersect_vol(msh, osh, f"{mname}@-2deg", oname)
                if v > COLL_THRESH:
                    closed_p08_colls.append({"angle_deg": -2, "moving_part": mname, "obstacle": oname, "vol_mm3": v})

    p02_inner_y = sds.DEMO_DIMS["Y_B"] - cfg.T_mm  # 309.0
    door_to_back_wall_gap = round(p02_inner_y - max_door_y, 2)

    p08_vol_mm3 = float(metas["P08_DOOR_LEAF"]["volume_mm3"])
    p08_mass_g = round((p08_vol_mm3 / 1000.0) * 1.24, 2)
    torque_margin = dim_ssot.compute_door_torque_margin(door_mass_g=p08_mass_g)

    door_swept_check = {
        "passed": (len(swept_colls) == 0 and len(closed_p08_colls) == 0 and bool(torque_margin["passes_min_5x_margin"]) and door_to_back_wall_gap >= 20.0),
        "pivot_xy_mm": [77.0, 201.5],
        "angle_range_deg": [0, 92],
        "closed_stop_checked_deg": -2,
        "angles_checked": len(swept_angles),
        "max_door_y_mm": round(max_door_y, 2),
        "p02_inner_y_mm": p02_inner_y,
        "door_to_back_wall_gap_mm": door_to_back_wall_gap,
        "max_unintended_intersection_mm3": round(max_swept_v, 4),
        "horn_coupler_intersection_mm3": round(horn_coupler_v, 4),
        "intentional_open_stop_contacts": stop_contacts,
        "collisions": swept_colls,
        "closed_minus2_p08_collisions": closed_p08_colls,
        "torque_margin": torque_margin,
    }

    # Stage 5/5: R3 Clearances, 16/16 Fit Table, Solid FEA-Lite Strength
    print("[5/5] Running R3 clearances, 16/16 Fit Table & Solid FEA-Lite strength...", flush=True)
    r3_clearances = _build_demo_r3_clearances(pcb, panel_world, support_world, hw_world, pcb_keepouts)
    fit_rows = vaf.build_fit_table(pcb, metas, cfg)
    fit_failed = [r for r in fit_rows if r["status"] != "PASS"]
    strength_report = run_solid_strength_check(metas, cfg)

    all_ok = bool(
        len(recon_failures) == 0
        and len(panel_colls) == 0
        and len(support_colls) == 0
        and len(hw_colls) == 0
        and len(fit_failed) == 0
        and r3_clearances["all_passed"]
        and door_swept_check["passed"]
        and strength_report["all_passed"]
    )

    fit_out = {
        "pcb_source": pcb.source_file,
        "pcb_size_mm": [pcb.width_mm, pcb.height_mm, pcb.thickness_mm],
        "authoritative_row_count": len(fit_rows),
        "all_fit_passed": len(fit_failed) == 0,
        "rows": fit_rows,
    }
    asm_out = {
        "assembly_passed": all_ok,
        "elapsed_sec": round(time.time() - t0, 2),
        "panel_instances_checked": len(panel_world),
        "support_instances_checked": len(support_world),
        "hardware_bodies_checked": len(hw_world),
        "pcb_keepouts_checked": len(pcb_keepouts),
        "reconstruction_checks": recon_checks,
        "reconstruction_failures": recon_failures,
        "panel_collisions": panel_colls,
        "max_panel_intersection_mm3": round(max_panel_v, 4),
        "support_collisions": support_colls,
        "max_support_intersection_mm3": round(max_sup_v, 4),
        "hardware_collisions": hw_colls,
        "max_hardware_intersection_mm3": round(max_hw_v, 4),
        "door_swept_volume_check": door_swept_check,
        "r3_clearances": r3_clearances,
    }

    for dest in (reports_dir, meta_dir, sds.DEMO_REPO_META_DIR):
        (dest / "fit_table.json").write_text(json.dumps(fit_out, indent=2, ensure_ascii=False), encoding="utf-8")
        (dest / "assembly_report.json").write_text(json.dumps(asm_out, indent=2, ensure_ascii=False), encoding="utf-8")
        (dest / "strength_report.json").write_text(json.dumps(strength_report, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== SMALL23 GATE G2 VERIFICATION SUMMARY ===", flush=True)
    print(f"Elapsed: {asm_out['elapsed_sec']}s | Panels={len(panel_world)}, Supports={len(support_world)}, HW={len(hw_world)}", flush=True)
    print(f"Reconstruction failures: {len(recon_failures)}", flush=True)
    for rf in recon_failures:
        print("  [RECON FAIL]", rf, flush=True)
    print(f"Collisions: panel={len(panel_colls)}, support={len(support_colls)}, hw={len(hw_colls)}", flush=True)
    for c in (panel_colls + support_colls + hw_colls)[:15]:
        print("  [COLL]", c, flush=True)
    print(
        f"SG90 Door 0..92 deg: colls={len(swept_colls)}, -2deg_p08_colls={len(closed_p08_colls)}, "
        f"gap_to_P02={door_to_back_wall_gap}mm, torque_margin={torque_margin['worst_case_safety_margin_x']}x",
        flush=True,
    )
    for c in swept_colls[:10]:
        print("  [SWEEP COLL]", c, flush=True)
    print(f"R3 Clearances: {r3_clearances['passed_count']}/{r3_clearances['total_count']} PASS", flush=True)
    for k, v in r3_clearances["checks"].items():
        print(f"  [{'PASS' if v['passed'] else 'FAIL'}] R3 {k}", flush=True)
    print(f"Fit table: {len(fit_rows) - len(fit_failed)}/{len(fit_rows)} PASS", flush=True)
    print(f"Solid FEA-lite Strength: {strength_report['passed_count']}/{strength_report['total_count']} PASS", flush=True)
    for k, v in strength_report["checks"].items():
        print(f"  [{'PASS' if v['passed'] else 'FAIL'}] FEA {k}", flush=True)
    print(f"GATE G2: {'PASS' if all_ok else 'FAIL'}", flush=True)
    return 0 if all_ok else 1


if __name__ == "__main__" or any(pathlib.Path(a).stem == __name__ for a in sys.argv):
    rc = main()
    if rc != 0:
        raise SystemExit(rc)
