"""Headless FreeCAD 1.1 Builder for SMALL24 Demo 2 (34 unique parts, 0 feet, 0 honeycomb).

Outputs strictly into `--out-dir` (default: C:\\Users\\LENOVO\\Desktop\\DO_AN_SMART_HOME\\DEMO_NHA_GON_2_20261201):
  - `parts/*.step` and `parts/*.stl` (34 watertight solid parts, Z_min=0, <= 210x210 mm)
  - `build_meta/*.json` (per-part CAD + assembly metadata)

Never touches legacy `hardware/in 3 d/parts/`, `plates/`, Demo 1 output, or protected Desktop folders.

Usage:
    & "C:\\Users\\LENOVO\\AppData\\Local\\Programs\\FreeCAD 1.1\\bin\\freecadcmd.exe" ^
        "hardware/in 3 d/scripts/build_small2_demo.py" -- --out-dir "C:\\Users\\LENOVO\\Desktop\\DO_AN_SMART_HOME\\DEMO_NHA_GON_2_20261201"
"""

from __future__ import annotations

import argparse
import pathlib
import sys
import time
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PRINT3D_ROOT = SCRIPT_DIR.parent
MICA_DIR = PRINT3D_ROOT.parent / "mica"

for _p in (str(SCRIPT_DIR), str(MICA_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import FreeCAD
import Part

import build_mounts_v2 as bmv2
import build_panels_v2 as bpv2
import cad_common as cc
import kicad_pcb_ssot as pcb_ssot
import part_codes_ssot as ssot_mod
import print_domain as pd_mod
import small2_demo_spec as s2


def _apply_demo2_ssot_engraving(
    shape_print: Any,
    part_id: str,
    meta: dict[str, Any],
    piece: pd_mod.PanelPieceSpec | None = None,
) -> tuple[Any, dict[str, Any]]:
    """Apply crisp SSOT debossed part code (01..34, 24A/24B) in print coordinates."""
    entry = ssot_mod.PART_CODE_BY_ID[part_id]
    bb = shape_print.BoundBox

    # Multi-solid part (SUP10 door hinge: Leaf A = 24A, Leaf B = 24B)
    if entry.sub_engraves:
        solids = list(shape_print.Solids)
        # Sort solids left-to-right by XMin so solid 0 is Leaf A and solid 1 is Leaf B
        solids.sort(key=lambda s: float(s.BoundBox.XMin))
        new_solids: list[Any] = []
        sub_results: list[dict[str, Any]] = []
        all_ok = len(solids) == len(entry.sub_engraves)
        for sub_spec in entry.sub_engraves:
            idx = int(sub_spec["solid_index"])
            if idx >= len(solids):
                all_ok = False
                continue
            s_cur = solids[idx]
            su, sv = sub_spec["uv"]
            s_out, ok_s, mode_s, met_s = cc.safe_engrave_face(
                s_cur,
                text=str(sub_spec["text"]),
                face=str(sub_spec["face"]),
                u=float(su),
                v=float(sv),
                cap_h_mm=float(sub_spec["cap_h_mm"]),
                depth_mm=float(sub_spec["depth_mm"]),
                stroke_offset_mm=float(sub_spec.get("stroke_offset_mm", 0.0)),
                face_coord=6.0 if str(sub_spec["face"]) == "+Z" else None,
            )
            new_solids.append(s_out)
            sub_results.append({"text": sub_spec["text"], "ok": ok_s, "mode": mode_s, **met_s})
            all_ok = all_ok and ok_s
        if new_solids:
            shape_print = Part.makeCompound(new_solids)
        meta["ssot_code"] = entry.code
        meta["engrave_text"] = entry.engrave_text
        meta["engraved_ok"] = bool(all_ok)
        meta["engrave_mode"] = "deboss" if all(r.get("mode") == "deboss" for r in sub_results) else "mixed"
        meta["remaining_wall_mm"] = entry.remaining_wall_mm
        meta["engrave_metrics"] = {"sub_engraves": sub_results}
        meta["volume_mm3"] = round(float(shape_print.Volume), 3)
        meta["solids"] = len(shape_print.Solids)
        meta["valid"] = bool(shape_print.isValid()) and all(s.isValid() and s.Volume > 1e-3 for s in shape_print.Solids)
        return shape_print, meta

    face = entry.engrave_face
    face_coord: float | None = None
    rotated_90 = False
    if face == "auto_panel_top":
        face = "+Z"
        face_coord = 3.0
        lmin = meta.get("local_bbox_min", [0.0, 0.0, 0.0])
        if piece is not None:
            u = float(piece.engrave.cx) - float(lmin[0])
            v = float(piece.engrave.cy) - float(lmin[1])
            rotated_90 = bool(piece.engrave.rotated_90)
        else:
            u, v = 0.5 * bb.XLength, 0.5 * bb.YLength
    else:
        assert entry.engrave_uv is not None
        u, v = float(entry.engrave_uv[0]), float(entry.engrave_uv[1])
        if part_id in ("P07_SERVO_SHELF", "SUP06_HUB_PCB_SNAP_CARRIER", "SUP11_SG90_SNAP_SADDLE"):
            face_coord = 3.0

    shape_eng, eng_ok, eng_mode, eng_met = cc.safe_engrave_face(
        shape_print,
        text=entry.engrave_text,
        face=face,
        u=u,
        v=v,
        cap_h_mm=entry.cap_h_mm,
        depth_mm=entry.depth_mm,
        stroke_offset_mm=entry.stroke_offset_mm,
        rotated_90=rotated_90,
        face_coord=face_coord,
        allow_emboss_fallback=True,
    )
    # Re-normalize so ZMin stays 0.0 even if emboss fallback happened
    bb2 = shape_eng.BoundBox
    if abs(bb2.XMin) > 1e-4 or abs(bb2.YMin) > 1e-4 or abs(bb2.ZMin) > 1e-4:
        shape_eng.translate(FreeCAD.Vector(-bb2.XMin, -bb2.YMin, -bb2.ZMin))
        bb2 = shape_eng.BoundBox

    meta["ssot_code"] = entry.code
    meta["engrave_text"] = entry.engrave_text
    meta["engraved_ok"] = bool(eng_ok)
    meta["engrave_mode"] = eng_mode
    meta["remaining_wall_mm"] = entry.remaining_wall_mm
    meta["engrave_metrics"] = eng_met
    meta["print_bbox_mm"] = [round(bb2.XLength, 3), round(bb2.YLength, 3), round(bb2.ZLength, 3)]
    meta["print_z_min"] = round(bb2.ZMin, 4)
    meta["volume_mm3"] = round(float(shape_eng.Volume), 3)
    meta["solids"] = len(shape_eng.Solids)
    meta["valid"] = bool(shape_eng.isValid()) and all(s.isValid() and s.Volume > 1e-3 for s in shape_eng.Solids)
    return shape_eng, meta


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = [a for a in argv if not a.endswith(".py")]
    ap = argparse.ArgumentParser(description="Build SMALL24 Demo 2 solid ultra-compact STLs/STEPs with SSOT debossed codes")
    ap.add_argument("--out-dir", type=str, default=str(s2.DEFAULT_DEMO2_OUT_DIR))
    ap.add_argument("--sync-repo-meta", action="store_true", help="Copy build_meta JSONs into hardware/in 3 d/demo_small24/build_meta")
    args, _ = ap.parse_known_args(argv)
    return args


def _make_exact_z_dovetail(dt: pd_mod.DovetailJointSpec, is_female: bool, T_mm: float, z0: float, zh: float) -> Any:
    """Build trapezoidal dovetail prism extruded strictly on [z0, z0+zh]."""
    clr = dt.clearance if is_female else 0.0
    depth = dt.depth + clr
    half_neck = dt.neck_w / 2.0 + clr
    half_head = dt.head_w / 2.0 + clr
    c = dt.cut_pos
    ca = dt.center_along
    ext_sign = -1.0 if dt.male_side == +1 else +1.0
    back_off = -ext_sign * 0.8

    if dt.axis == "U":
        pts_2d = [
            (c + back_off, ca - half_neck),
            (c, ca - half_neck),
            (c + ext_sign * depth, ca - half_head),
            (c + ext_sign * depth, ca + half_head),
            (c, ca + half_neck),
            (c + back_off, ca + half_neck),
        ]
    else:
        pts_2d = [
            (ca - half_neck, c + back_off),
            (ca - half_neck, c),
            (ca - half_head, c + ext_sign * depth),
            (ca + half_head, c + ext_sign * depth),
            (ca + half_neck, c),
            (ca + half_neck, c + back_off),
        ]
    vecs = [FreeCAD.Vector(x, y, z0) for (x, y) in pts_2d]
    vecs.append(vecs[0])
    face = Part.Face(Part.makePolygon(vecs))
    return face.extrude(FreeCAD.Vector(0, 0, zh))


def build_demo2_panel_piece_solid(
    piece: pd_mod.PanelPieceSpec,
    pspec: Any,
    cfg: s2.Demo2PrintConfig,
    mortise_map: dict[str, list[pd_mod.MortiseSlotSpec]],
    base_cache: dict[str, tuple[Any, dict[str, Any]]],
) -> tuple[Any, dict[str, Any]]:
    """Build panel piece solid; injects 3 coplanar flat Y_SEAM dovetails between P01A and P01B."""
    spid = piece.source_panel_id
    if spid not in base_cache:
        full_solid, ev = bpv2.build_flat_panel_solid(pspec, cfg, mortise_map, solid_no_honeycomb=True)
        if spid == "P01A_BASE_TECH":
            # Cut 3 female Y_SEAM dovetail sockets into P01A top edge (Y_SEAM = 103.0, shift_v = 0.0)
            sockets = [
                _make_exact_z_dovetail(dt, is_female=True, T_mm=cfg.T_mm, z0=-1.0, zh=cfg.T_mm + 2.0)
                for dt in s2.get_y_seam_dovetails(cfg)
            ]
            full_solid = full_solid.cut(Part.makeCompound(sockets)).removeSplitter()
        elif spid == "P01B_BASE_HOUSE":
            # Fuse 3 male Y_SEAM dovetail tongues onto P01B front edge (v_local = Y_SEAM + shift_v = -0.125)
            sv = float(ev["shift_v"])  # -103.125
            for dt in s2.get_y_seam_dovetails(cfg):
                dt_local = pd_mod.DovetailJointSpec(
                    axis="V", cut_pos=round(dt.cut_pos + sv, 4), center_along=dt.center_along,
                    depth=dt.depth, neck_w=dt.neck_w, head_w=dt.head_w, clearance=dt.clearance, male_side=+1,
                )
                tongue = _make_exact_z_dovetail(dt_local, is_female=False, T_mm=cfg.T_mm, z0=0.0, zh=cfg.T_mm)
                full_solid = full_solid.fuse(tongue)
            full_solid = full_solid.removeSplitter()
        base_cache[spid] = (full_solid, ev)

    if spid != "P01B_BASE_HOUSE":
        return bpv2.build_panel_piece_solid(
            piece, pspec, cfg, mortise_map, base_cache, solid_no_honeycomb=True
        )

    # Custom mask for P01B so m_v0 = -6.0 preserves the 4.0 mm male Y_SEAM dovetails protruding to v = -4.125
    full_solid, ev = base_cache[spid]
    u_lo, u_hi = piece.u_range
    v_lo, v_hi = piece.v_range
    seam_half_gap = 0.05
    m_u0 = (u_lo + seam_half_gap) if u_lo > 1e-3 else -2.0
    m_u1 = (u_hi - seam_half_gap) if u_hi < ev["width"] - 1e-3 else (ev["width"] + 2.0)
    m_v0 = -6.0  # preserves Y_SEAM male dovetails down to v = -4.125
    m_v1 = ev["height"] + 2.0

    mask = Part.makeBox(m_u1 - m_u0, m_v1 - m_v0, cfg.T_mm + 2.0, FreeCAD.Vector(m_u0, m_v0, -1.0))
    for dt in piece.dovetails:
        piece_is_plus = abs(u_lo - dt.cut_pos) < 1e-3
        piece_is_minus = abs(u_hi - dt.cut_pos) < 1e-3
        if not (piece_is_plus or piece_is_minus):
            continue
        owns_male = (piece_is_plus and dt.male_side == +1) or (piece_is_minus and dt.male_side == -1)
        if owns_male:
            mask = mask.fuse(bpv2._make_dovetail_prism(dt, is_female=False, T_mm=cfg.T_mm))
        else:
            mask = mask.cut(bpv2._make_dovetail_prism(dt, is_female=True, T_mm=cfg.T_mm))

    shape = full_solid.common(mask).removeSplitter()
    bb_pre = shape.BoundBox
    real_engrave = pd_mod.EngraveSpec(
        line1=piece.engrave.line1,
        line2=f"{bb_pre.XLength:.0f}x{bb_pre.YLength:.0f}x{bb_pre.ZLength:.0f}mm",
        cx=piece.engrave.cx, cy=piece.engrave.cy,
        font_h=piece.engrave.font_h, rotated_90=piece.engrave.rotated_90,
    )
    shape_eng, engraved_ok = cc.safe_engrave_top_face(shape, real_engrave, cfg.T_mm, cfg.engrave_depth)
    bb_local = shape_eng.BoundBox
    local_min = (round(bb_local.XMin, 4), round(bb_local.YMin, 4), round(bb_local.ZMin, 4))
    local_max = (round(bb_local.XMax, 4), round(bb_local.YMax, 4), round(bb_local.ZMax, 4))

    shape_print = shape_eng.copy()
    shape_print.translate(FreeCAD.Vector(-bb_local.XMin, -bb_local.YMin, -bb_local.ZMin))
    bb_p = shape_print.BoundBox
    print_bbox = [round(bb_p.XLength, 3), round(bb_p.YLength, 3), round(bb_p.ZLength, 3)]

    meta = {
        "part_id": piece.part_id,
        "kind": "panel",
        "source_panel_id": piece.source_panel_id,
        "piece_index": piece.piece_index,
        "piece_count": piece.piece_count,
        "qty": piece.qty,
        "vi_name": piece.vi_name,
        "plane": piece.plane,
        "origin_xyz": list(piece.origin_xyz),
        "extra_origins_xyz": [list(e) for e in piece.extra_origins_xyz],
        "explode_xyz": list(piece.explode_xyz),
        "shift_u": piece.shift_u,
        "shift_v": piece.shift_v,
        "local_bbox_min": list(local_min),
        "local_bbox_max": list(local_max),
        "print_flipped_x180": False,
        "print_bbox_mm": print_bbox,
        "print_z_min": round(bb_p.ZMin, 4),
        "volume_mm3": round(shape_print.Volume, 3),
        "solids": len(shape_print.Solids),
        "valid": bool(shape_print.isValid()),
        "engraved_ok": engraved_ok,
        "engrave_text": f"{real_engrave.line1} | {real_engrave.line2}",
        "dovetail_count": len(piece.dovetails) + sum(1 for xc in s2.Y_SEAM_DOVETAIL_XS if u_lo <= xc <= u_hi),
        "mortise_count": len(piece.mortises),
        "stripped_fastener_holes": list(piece.stripped_fastener_holes),
        "kept_functional_holes": list(piece.kept_functional_holes),
        "bed_fit": cc.fits_bed_rotatable(print_bbox, cfg),
        "color_rgb": list(piece.color_rgb),
        "lightweight": {
            "lightweight_enabled": False,
            "web_thickness_mm": cfg.T_mm,
            "rim_thickness_mm": cfg.T_mm,
            "pocket_depth_mm": 0.0,
            "cutout_count": 0,
            "relay_psu_closed": True,
        },
        "notes": piece.notes,
    }
    return shape_print, meta


# ---------------------------------------------------------------------------
# Builders for the 4 New Demo 2 Screwless Mounts (0 overhangs, 0 supports)
# ---------------------------------------------------------------------------
def _build_dual_relay_caddy(sup: pd_mod.SupportSpec, cfg: s2.Demo2PrintConfig) -> tuple[Any, dict[str, Any]]:
    """Side-by-side dual 5V relay caddy (54.4 x 58.8 x 11.4 mm) with 2.0 mm solid insulating divider wall."""
    pr = sup.params
    cav_x = float(pr["cavity_x"])   # 50.4
    cav_y = float(pr["cavity_y"])   # 26.4
    wt = float(pr["wall_t"])        # 2.0
    div_t = float(pr["divider_t"])  # 2.0
    ox = round(cav_x + 2.0 * wt, 3)               # 54.4
    oy = round(2.0 * cav_y + 2.0 * wt + div_t, 3) # 58.8
    base_h = float(pr["base_h"])     # 2.4
    standoff_h = float(pr["standoff_h"])  # 8.0
    rim_h = float(pr["rim_h"])       # 1.8
    total_wall_h = standoff_h + rim_h # 9.8
    px = float(pr["pitch_x"])        # 44.5
    py = float(pr["pitch_y"])        # 20.5
    pcb_t = float(pr["pcb_t"])       # 1.6
    peg_od = float(pr["peg_od"])     # 2.90
    peg_h = 3.4
    boss_od = 6.4

    c2 = 2.0 * cfg.mortise_clr_per_side
    mort_du = round(float(pr["tenon_x"]) + c2, 3)  # 6.30
    mort_dv = round(float(pr["tenon_y"]) + c2, 3)  # 3.30
    mort_d = float(pr["tenon_h"])  # 3.0
    tenon_span = float(pr["tenon_span"])  # 32.0

    outer = Part.makeBox(ox, oy, total_wall_h, FreeCAD.Vector(0.0, 0.0, 0.0))
    bay_y0s = (wt, wt + cav_y + div_t)  # (2.0, 30.4) -> centers (15.2, 43.6)
    bay_cutters: list[Any] = []
    for by0 in bay_y0s:
        bay_cutters.append(Part.makeBox(cav_x, cav_y, total_wall_h - base_h + 2.0, FreeCAD.Vector(wt, by0, base_h)))
        by_ctr = by0 + cav_y / 2.0
        bay_cutters.append(Part.makeBox(20.0, 12.0, base_h + 2.0, FreeCAD.Vector((ox - 20.0) / 2.0, by_ctr - 6.0, -1.0)))
    shape = outer.cut(Part.makeCompound(bay_cutters))

    cutters: list[Any] = []
    for by0 in bay_y0s:
        by_ctr = by0 + cav_y / 2.0
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bx = ox / 2.0 + sx * px / 2.0
                by = by_ctr + sy * py / 2.0
                boss = Part.makeCylinder(boss_od / 2.0, standoff_h, FreeCAD.Vector(bx, by, 0.0))
                peg, slot = bmv2._make_split_snap_peg_and_slot(
                    bx, by, standoff_h, peg_od=peg_od, peg_h=peg_h, board_t=pcb_t, slot_w=0.75, barb_radial=0.22,
                )
                shape = shape.fuse(boss).fuse(peg)
                cutters.append(slot)
        # 2 underside vaulted mortise pads per bay (4 total)
        pad_x, pad_y, pad_h = 10.0, 8.0, 5.4
        for sx in (-1.0, 1.0):
            mx = ox / 2.0 + sx * tenon_span / 2.0
            pad = Part.makeBox(pad_x, pad_y, pad_h, FreeCAD.Vector(mx - pad_x / 2.0, by_ctr - pad_y / 2.0, 0.0))
            shape = shape.fuse(pad)
            cutters.append(bmv2._make_vaulted_mortise_pocket(mx, by_ctr, mort_du, mort_dv, mort_d, z0=0.0))

    shape = shape.cut(Part.makeCompound(cutters)).removeSplitter()
    eng_spec = pd_mod.EngraveSpec("S07x2", "", ox / 2.0, wt + cav_y + div_t / 2.0, 1.4, False)
    shape, eng_ok = cc.safe_engrave_top_face(shape, eng_spec, total_wall_h, 0.35)
    return shape, {
        "engraved_ok": eng_ok,
        "engrave_text": "S07x2",
        "print_rotation_for_world": "identity",
    }


def _build_lm393_base_tray(sup: pd_mod.SupportSpec, cfg: s2.Demo2PrintConfig) -> tuple[Any, dict[str, Any]]:
    """Compact horizontal floor snap tray for LM393 (36.4 x 18.4 x 10.0 mm, 0 overhangs)."""
    pr = sup.params
    ox, oy = float(pr["outer_x"]), float(pr["outer_y"])
    base_h, wall_h = float(pr["base_h"]), float(pr["wall_h"])
    cav_x, cav_y = float(pr["cavity_x"]), float(pr["cavity_y"])
    wire_w = float(pr["wire_slot_w"])
    tenon_span = float(pr["tenon_span"])
    c2 = 2.0 * cfg.mortise_clr_per_side
    mort_du = round(float(pr["tenon_x"]) + c2, 3)
    mort_dv = round(float(pr["tenon_y"]) + c2, 3)
    mort_d = float(pr["tenon_h"])

    outer = Part.makeBox(ox, oy, wall_h, FreeCAD.Vector(0.0, 0.0, 0.0))
    cav_x0, cav_y0 = (ox - cav_x) / 2.0, (oy - cav_y) / 2.0
    pocket = Part.makeBox(cav_x, cav_y, wall_h - base_h + 2.0, FreeCAD.Vector(cav_x0, cav_y0, base_h))
    wire_ch = Part.makeBox(ox + 2.0, wire_w, wall_h - base_h + 2.0, FreeCAD.Vector(-1.0, (oy - wire_w) / 2.0, base_h))

    cutters = [pocket, wire_ch]
    for sx in (-1.0, 1.0):
        mx = ox / 2.0 + sx * tenon_span / 2.0
        cutters.append(bmv2._make_vaulted_mortise_pocket(mx, oy / 2.0, mort_du, mort_dv, mort_d, z0=0.0))
    shape = outer.cut(Part.makeCompound(cutters))

    rib_x0, rib_x1 = ox / 2.0 - 8.0, ox / 2.0 + 8.0
    rib_z0 = base_h + 1.75
    r_f = bmv2._make_snap_rib_x(rib_x0, rib_x1, cav_y0, +1.0, rib_z0, protrude=0.35, land_h=0.40)
    r_b = bmv2._make_snap_rib_x(rib_x0, rib_x1, cav_y0 + cav_y, -1.0, rib_z0, protrude=0.35, land_h=0.40)
    shape = shape.fuse(r_f).fuse(r_b).removeSplitter()

    eng_spec = pd_mod.EngraveSpec("S14B", "LM393", ox / 2.0, oy / 2.0, 1.8, False)
    shape, eng_ok = cc.safe_engrave_top_face(shape, eng_spec, base_h, 0.35)
    return shape, {
        "engraved_ok": eng_ok,
        "engrave_text": "S14B LM393",
        "print_rotation_for_world": "identity",
    }


def _build_pump_cradle(sup: pd_mod.SupportSpec, cfg: s2.Demo2PrintConfig) -> tuple[Any, dict[str, Any]]:
    """Pump-only horizontal U-cradle (51.0 x 30.0 x 22.0 mm) with Dia 10 mm tube exit (+X) & wire notch (-X)."""
    pr = sup.params
    ox, oy = float(pr["outer_x"]), float(pr["outer_y"])
    base_h, wall_h = float(pr["base_h"]), float(pr["wall_h"])
    cav_x, cav_y = float(pr["cavity_x"]), float(pr["cavity_y"])
    tube_w, tube_z0 = float(pr["tube_slot_w"]), float(pr["tube_slot_z0"])
    wire_w, wire_z0 = float(pr["wire_slot_w"]), float(pr["wire_slot_z0"])
    tenon_span = float(pr["tenon_span"])
    c2 = 2.0 * cfg.mortise_clr_per_side
    mort_du = round(float(pr["tenon_x"]) + c2, 3)
    mort_dv = round(float(pr["tenon_y"]) + c2, 3)
    mort_d = float(pr["tenon_h"])

    outer = Part.makeBox(ox, oy, wall_h, FreeCAD.Vector(0.0, 0.0, 0.0))
    cav_x0, cav_y0 = (ox - cav_x) / 2.0, (oy - cav_y) / 2.0
    cavity = Part.makeBox(cav_x, cav_y, wall_h - base_h + 2.0, FreeCAD.Vector(cav_x0, cav_y0, base_h))
    # +X end: U-slot (width 10.4 mm) for OD 8.0 mm silicone tube exit
    tube_slot = Part.makeBox(ox - cav_x0 - cav_x + 3.0, tube_w, wall_h - tube_z0 + 2.0, FreeCAD.Vector(cav_x0 + cav_x - 1.0, (oy - tube_w) / 2.0, tube_z0))
    # -X end: U-slot (width 8.0 mm) for pump 2-wire power lead toward Relay #1
    wire_slot = Part.makeBox(cav_x0 + 3.0, wire_w, wall_h - wire_z0 + 2.0, FreeCAD.Vector(-1.0, (oy - wire_w) / 2.0, wire_z0))

    cutters = [cavity, tube_slot, wire_slot]
    for sx in (-1.0, 1.0):
        mx = ox / 2.0 + sx * tenon_span / 2.0
        cutters.append(bmv2._make_vaulted_mortise_pocket(mx, oy / 2.0, mort_du, mort_dv, mort_d, z0=0.0))
    shape = outer.cut(Part.makeCompound(cutters)).removeSplitter()

    eng_spec = pd_mod.EngraveSpec("S15B", "PUMP", ox / 2.0, oy / 2.0, 2.2, False)
    shape, eng_ok = cc.safe_engrave_top_face(shape, eng_spec, base_h, 0.40)
    return shape, {
        "engraved_ok": eng_ok,
        "engrave_text": "S15B PUMP",
        "print_rotation_for_world": "identity",
    }


def _build_soil_probe_clip(sup: pd_mod.SupportSpec, cfg: s2.Demo2PrintConfig) -> tuple[Any, dict[str, Any]]:
    """Compact vertical drop-in slot holder for YL-69 soil probe (12.0 x 26.0 x 18.0 mm, 0 overhangs)."""
    pr = sup.params
    ox, oy = float(pr["outer_x"]), float(pr["outer_y"])
    base_h, wall_h = float(pr["base_h"]), float(pr["wall_h"])
    sx, sy = float(pr["slot_x"]), float(pr["slot_y"])
    c2 = 2.0 * cfg.mortise_clr_per_side
    mort_du = round(float(pr["tenon_x"]) + c2, 3)
    mort_dv = round(float(pr["tenon_y"]) + c2, 3)
    mort_d = float(pr["tenon_h"])

    outer = Part.makeBox(ox, oy, wall_h, FreeCAD.Vector(0.0, 0.0, 0.0))
    slot = Part.makeBox(sx, sy, wall_h - base_h + 2.0, FreeCAD.Vector((ox - sx) / 2.0, (oy - sy) / 2.0, base_h))
    mort = bmv2._make_vaulted_mortise_pocket(ox / 2.0, oy / 2.0, mort_du, mort_dv, mort_d, z0=0.0)
    shape = outer.cut(Part.makeCompound([slot, mort])).removeSplitter()

    eng_spec = pd_mod.EngraveSpec("S19", "", ox / 2.0, 1.6, 1.3, False)
    shape, eng_ok = cc.safe_engrave_top_face(shape, eng_spec, wall_h, 0.35)
    return shape, {
        "engraved_ok": eng_ok,
        "engrave_text": "S19",
        "print_rotation_for_world": "identity",
    }


def build_demo2_mount_solid(sup: pd_mod.SupportSpec, cfg: s2.Demo2PrintConfig) -> tuple[Any, dict[str, Any]]:
    """Build exact BRep solid for any Demo 2 support (4 new categories + 16 reused from build_mounts_v2)."""
    cat = sup.category
    if cat in ("dual_relay_caddy", "lm393_base_tray", "pump_cradle", "soil_probe_clip"):
        if cat == "dual_relay_caddy":
            shape, extra = _build_dual_relay_caddy(sup, cfg)
        elif cat == "lm393_base_tray":
            shape, extra = _build_lm393_base_tray(sup, cfg)
        elif cat == "pump_cradle":
            shape, extra = _build_pump_cradle(sup, cfg)
        else:
            shape, extra = _build_soil_probe_clip(sup, cfg)

        bb = shape.BoundBox
        shape.translate(FreeCAD.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
        bb = shape.BoundBox
        bbox_mm = [round(bb.XLength, 3), round(bb.YLength, 3), round(bb.ZLength, 3)]
        expected_solids = int(extra.pop("expected_solids", 1))
        valid_solids = bool(shape.isValid()) and all(s.isValid() and s.Volume > 1e-3 for s in shape.Solids)
        meta: dict[str, Any] = {
            "part_id": sup.part_id,
            "kind": "support",
            "category": sup.category,
            "qty": sup.qty,
            "vi_name": sup.vi_name,
            "mating_source": sup.mating_source,
            "params": dict(sup.params),
            "assembly_placements": [dict(p) for p in sup.assembly_placements],
            "print_bbox_mm": bbox_mm,
            "print_z_min": round(bb.ZMin, 4),
            "volume_mm3": round(float(shape.Volume), 3),
            "solids": len(shape.Solids),
            "expected_solids": expected_solids,
            "valid": valid_solids,
            "bed_fit": cc.fits_bed_rotatable(bbox_mm, cfg),
            "color_rgb": list(sup.color_rgb),
            "notes": sup.notes,
            **extra,
        }
        return shape, meta

    shape, meta = bmv2.build_mount_solid(sup, cfg)
    # Apply exact rigid translation (-4.0, -81.0, 0.0) to 1:1 SG90 door anchors in metadata
    dx, dy = s2.DEMO2_DIMS["DOOR_SHIFT_X"], s2.DEMO2_DIMS["DOOR_SHIFT_Y"]
    if sup.part_id == "SUP10B_DOOR_HORN_COUPLER":
        meta["world_origin_offset"] = [round(82.5 + dx, 3), round(192.0 + dy, 3), 94.0]
    elif sup.part_id == "SUP11_SG90_SNAP_SADDLE":
        meta["world_origin_anchor"] = [round(48.5 + dx, 3), round(211.8 + dy, 3), 117.1]
    return shape, meta


def main() -> int:
    t0 = time.time()
    args = parse_args()
    out_dir = s2.assert_safe_demo2_out_dir(pathlib.Path(args.out_dir))
    parts_dir = out_dir / "parts"
    meta_dir = out_dir / "build_meta"
    parts_dir.mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)

    cfg = s2.Demo2PrintConfig()
    pcb = pcb_ssot.parse_kicad_hub_pcb(run_cli_check=False)
    panels_raw, _ = s2.build_small2_demo_design()
    panel_map = {ps.panel_id: ps for ps in panels_raw}
    mortise_map = s2.build_small2_demo_mortise_map(cfg)
    pieces, _ = s2.build_small2_demo_piece_specs(cfg)
    supports = s2.build_small2_demo_support_specs(cfg, pcb)

    expected_ids = {pc.part_id for pc in pieces} | {s.part_id for s in supports}
    for folder, exts in ((parts_dir, (".stl", ".step")), (meta_dir, (".json",))):
        for fp in folder.iterdir():
            if fp.is_file() and fp.suffix.lower() in exts and fp.stem not in expected_ids:
                if fp.stem not in ("assembly_report", "fit_table", "plates_manifest", "slice_report", "strength_report"):
                    fp.unlink()

    base_cache: dict[str, tuple[Any, dict[str, Any]]] = {}
    failures: list[str] = []

    print(f"=== SMALL24 DEMO 2 GATE G1 CAD BUILD (SSOT DEBOSSED 01..34) -> {out_dir} ===", flush=True)
    cc.SKIP_LEGACY_ENGRAVE = True
    ssot_mod.export_ssot_json(meta_dir / "part_codes_ssot.json")
    if args.sync_repo_meta:
        ssot_mod.export_ssot_json()

    for piece in pieces:
        shape, meta = build_demo2_panel_piece_solid(piece, panel_map[piece.source_panel_id], cfg, mortise_map, base_cache)
        shape, meta = _apply_demo2_ssot_engraving(shape, piece.part_id, meta, piece=piece)
        step_p, stl_p, facets = cc.export_part_step_stl(shape, piece.part_id, parts_dir=parts_dir)
        meta["step_file"] = f"parts/{step_p.name}"
        meta["stl_file"] = f"parts/{stl_p.name}"
        meta["stl_facets"] = facets
        cc.save_part_meta(piece.part_id, meta, meta_dir=meta_dir)
        if args.sync_repo_meta:
            cc.save_part_meta(piece.part_id, meta, meta_dir=s2.DEMO2_REPO_META_DIR)

        lw = meta.get("lightweight", {})
        ok = bool(
            meta["valid"]
            and meta["solids"] == 1
            and meta["bed_fit"]
            and meta["engraved_ok"]
            and abs(meta["print_z_min"]) < 1e-3
            and int(lw.get("cutout_count", -1)) == 0
            and abs(float(lw.get("web_thickness_mm", 0.0)) - 3.0) < 1e-3
        )
        print(
            f"[{'OK' if ok else 'FAIL'}] #{meta.get('ssot_code','??'):2s} {piece.part_id:28s} bbox={meta['print_bbox_mm']} "
            f"mode={meta.get('engrave_mode')} cap={meta.get('engrave_metrics',{}).get('actual_cap_h_mm')} eng={meta['engraved_ok']} facets={facets}",
            flush=True,
        )
        if not ok:
            failures.append(piece.part_id)

    for sup in supports:
        shape, meta = build_demo2_mount_solid(sup, cfg)
        shape, meta = _apply_demo2_ssot_engraving(shape, sup.part_id, meta, piece=None)
        step_p, stl_p, facets = cc.export_part_step_stl(shape, sup.part_id, linear_deflection=0.04, parts_dir=parts_dir)
        meta["step_file"] = f"parts/{step_p.name}"
        meta["stl_file"] = f"parts/{stl_p.name}"
        meta["stl_facets"] = facets
        cc.save_part_meta(sup.part_id, meta, meta_dir=meta_dir)
        if args.sync_repo_meta:
            cc.save_part_meta(sup.part_id, meta, meta_dir=s2.DEMO2_REPO_META_DIR)

        ok = bool(
            meta["valid"]
            and meta["solids"] == meta["expected_solids"]
            and meta["bed_fit"]
            and meta["engraved_ok"]
            and abs(meta["print_z_min"]) <= 0.005
        )
        print(
            f"[{'OK' if ok else 'FAIL'}] #{meta.get('ssot_code','??'):2s} {sup.part_id:28s} bbox={meta['print_bbox_mm']} "
            f"solids={meta['solids']} mode={meta.get('engrave_mode')} cap={meta.get('engrave_metrics',{}).get('actual_cap_h_mm')} eng={meta['engraved_ok']} facets={facets}",
            flush=True,
        )
        if not ok:
            failures.append(sup.part_id)

    elapsed = round(time.time() - t0, 2)
    total = len(pieces) + len(supports)
    print(f"GATE G1 DONE: built {total} parts in {elapsed}s (failures={len(failures)})", flush=True)
    if failures:
        print("FAILURES:", failures, flush=True)
        return 1
    return 0


if __name__ == "__main__" or any(pathlib.Path(a).stem == __name__ for a in sys.argv):
    rc = main()
    if rc != 0:
        raise SystemExit(rc)
