"""Shared FreeCAD 1.1 CAD engraving, export, and bed-fit helpers for 3D-Print Set v2 builders.

Imported by:
  - build_panels_v2.py
  - build_mounts_v2.py
  - build_furniture_v2.py
Outputs STEP + binary STL directly into `hardware/in 3 d/parts/` and metadata into `build_meta/`.
"""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PRINT3D_ROOT = SCRIPT_DIR.parent
MICA_DIR = PRINT3D_ROOT.parent / "mica"

for _p in (str(SCRIPT_DIR), str(MICA_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import FreeCAD
import MeshPart
import Part

import print_domain as pd_mod

PARTS_DIR = PRINT3D_ROOT / "parts"
META_DIR = PRINT3D_ROOT / "build_meta"

FONT_DIR = "C:/Windows/Fonts/"
PRIMARY_FONT = "consolab.ttf"
FALLBACK_FONT = "arialbd.ttf"
BOLD_ENGRAVE_FONT = "arialbd.ttf"

# When True, legacy safe_engrave_top_face() is bypassed so Demo 2 can apply one SSOT code cleanly.
SKIP_LEGACY_ENGRAVE: bool = False


def _wires_to_faces_with_holes(wires: list[Any]) -> list[Any]:
    face_infos: list[tuple[float, Any]] = []
    for w in wires:
        if not w.isClosed():
            continue
        try:
            f = Part.Face(w)
            if f.Area > 1e-4:
                face_infos.append((f.Area, f))
        except Exception:
            continue
    if not face_infos:
        return []
    face_infos.sort(key=lambda item: item[0], reverse=True)
    used = [False] * len(face_infos)
    result_faces: list[Any] = []
    for i, (_area_i, fi) in enumerate(face_infos):
        if used[i]:
            continue
        used[i] = True
        cur = fi
        bbi = fi.BoundBox
        for j in range(i + 1, len(face_infos)):
            if used[j]:
                continue
            fj = face_infos[j][1]
            bbj = fj.BoundBox
            if (
                bbj.XMin >= bbi.XMin - 0.05
                and bbj.XMax <= bbi.XMax + 0.05
                and bbj.YMin >= bbi.YMin - 0.05
                and bbj.YMax <= bbi.YMax + 0.05
            ):
                try:
                    cut_res = cur.cut(fj)
                    if cut_res.Faces:
                        cur = cut_res
                        used[j] = True
                except Exception:
                    pass
        result_faces.append(cur)
    return result_faces


def make_text_extrusion(
    line1: str,
    line2: str,
    font_h: float,
    depth: float,
    cx: float,
    cy: float,
    z_bottom: float,
    rotated_90: bool = False,
    font_file: str = PRIMARY_FONT,
) -> Any | None:
    lines = [s for s in (line1.strip(), line2.strip()) if s]
    if not lines:
        return None
    line_shapes: list[Any] = []
    line_gap = font_h * 1.38
    total_h = font_h if len(lines) == 1 else (font_h + line_gap)

    for idx, txt in enumerate(lines):
        try:
            char_wires_list = Part.makeWireString(txt, FONT_DIR, font_file, float(font_h), 0.0)
        except Exception:
            char_wires_list = Part.makeWireString(txt, FONT_DIR, FALLBACK_FONT, float(font_h), 0.0)

        char_solids: list[Any] = []
        for cwires in char_wires_list:
            faces = _wires_to_faces_with_holes(cwires)
            for f in faces:
                try:
                    ext = f.extrude(FreeCAD.Vector(0, 0, float(depth)))
                    if ext.Volume > 1e-5:
                        char_solids.append(ext)
                except Exception:
                    continue
        if not char_solids:
            continue
        comp = Part.makeCompound(char_solids)
        bb = comp.BoundBox
        y_off = (total_h / 2.0 - font_h) if (idx == 0 and len(lines) == 2) else (-total_h / 2.0 if len(lines) == 2 else -font_h / 2.0)
        comp.translate(FreeCAD.Vector(-(bb.XMin + bb.XMax) / 2.0, y_off - bb.YMin, 0.0))
        line_shapes.append(comp)

    if not line_shapes:
        return None

    all_txt = Part.makeCompound(line_shapes)
    if rotated_90:
        all_txt.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 90.0)
    all_txt.translate(FreeCAD.Vector(float(cx), float(cy), float(z_bottom)))
    return all_txt


def safe_engrave_top_face(
    shape: Any,
    engrave: pd_mod.EngraveSpec,
    z_top: float,
    engrave_depth: float,
) -> tuple[Any, bool]:
    """Cut crisp engraved text into flat top face at Z = z_top, verifying single valid solid."""
    if SKIP_LEGACY_ENGRAVE:
        return shape, False
    for font_file in (PRIMARY_FONT, FALLBACK_FONT):
        txt_solid = make_text_extrusion(
            line1=engrave.line1,
            line2=engrave.line2,
            font_h=engrave.font_h,
            depth=engrave_depth + 0.25,
            cx=engrave.cx,
            cy=engrave.cy,
            z_bottom=z_top - engrave_depth,
            rotated_90=engrave.rotated_90,
            font_file=font_file,
        )
        if txt_solid is None:
            continue
        try:
            cut_shape = shape.cut(txt_solid)
            if len(cut_shape.Solids) == 1 and cut_shape.isValid() and cut_shape.Volume > shape.Volume * 0.85:
                return cut_shape, True
        except Exception:
            pass

    cur = shape
    cut_any = False
    for line_idx, txt in enumerate((engrave.line1, engrave.line2)):
        if not txt.strip():
            continue
        y_shift = (engrave.font_h * 0.68) if line_idx == 0 else (-engrave.font_h * 0.68)
        cx_l = engrave.cx - (y_shift if engrave.rotated_90 else 0.0)
        cy_l = engrave.cy + (0.0 if engrave.rotated_90 else y_shift)
        txt_s = make_text_extrusion(
            line1=txt,
            line2="",
            font_h=engrave.font_h,
            depth=engrave_depth + 0.25,
            cx=cx_l,
            cy=cy_l,
            z_bottom=z_top - engrave_depth,
            rotated_90=engrave.rotated_90,
            font_file=FALLBACK_FONT,
        )
        if txt_s is None:
            continue
        for sub in txt_s.Solids:
            try:
                cand = cur.cut(sub)
                if len(cand.Solids) == 1 and cand.isValid():
                    cur = cand
                    cut_any = True
            except Exception:
                continue
    return cur, cut_any


def make_calibrated_text_prism(
    text: str,
    target_cap_h: float,
    z_lo: float,
    z_hi: float,
    stroke_offset_mm: float = 0.0,
    rotated_90: bool = False,
    font_file: str = BOLD_ENGRAVE_FONT,
) -> tuple[Any | None, dict[str, float]]:
    """Build bold 3D text centered at XY=(0,0) extruded on Z=[z_lo, z_hi], calibrated to exact cap height."""
    txt = text.strip()
    if not txt:
        return None, {}
    em_guess = float(target_cap_h) / 0.716
    try:
        char_wires_list = Part.makeWireString(txt, FONT_DIR, font_file, em_guess, 0.0)
    except Exception:
        char_wires_list = Part.makeWireString(txt, FONT_DIR, PRIMARY_FONT, em_guess, 0.0)

    raw_faces: list[Any] = []
    for cwires in char_wires_list:
        faces = _wires_to_faces_with_holes(cwires)
        for f in faces:
            if stroke_offset_mm > 1e-4:
                try:
                    off = f.makeOffset2D(float(stroke_offset_mm), 0, False, False, False)
                    if off.Faces:
                        raw_faces.extend(off.Faces)
                        continue
                except Exception:
                    pass
            raw_faces.append(f)

    if not raw_faces:
        return None, {}

    flat_comp = Part.makeCompound(raw_faces)
    bb0 = flat_comp.BoundBox
    actual_h = max(bb0.YLength, 1e-3)
    scale = float(target_cap_h) / actual_h

    mat = FreeCAD.Matrix()
    mat.scale(scale, scale, 1.0)
    scaled_faces: list[Any] = []
    for f in raw_faces:
        try:
            sf = f.transformGeometry(mat) if abs(scale - 1.0) > 1e-3 else f.copy()
            scaled_faces.append(sf)
        except Exception:
            scaled_faces.append(f.copy())

    scaled_comp = Part.makeCompound(scaled_faces)
    bb1 = scaled_comp.BoundBox
    cx0 = 0.5 * (bb1.XMin + bb1.XMax)
    cy0 = 0.5 * (bb1.YMin + bb1.YMax)

    dz = float(z_hi - z_lo)
    solids: list[Any] = []
    for sf in scaled_faces:
        sf_c = sf.copy()
        sf_c.translate(FreeCAD.Vector(-cx0, -cy0, float(z_lo)))
        try:
            ext = sf_c.extrude(FreeCAD.Vector(0.0, 0.0, dz))
            if ext.Volume > 1e-5:
                solids.append(ext)
        except Exception:
            continue
    if not solids:
        return None, {}

    comp = Part.makeCompound(solids)
    if rotated_90:
        comp.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 90.0)
    bb2 = comp.BoundBox
    metrics = {
        "actual_cap_h_mm": round(float(bb2.YLength if not rotated_90 else bb2.XLength), 3),
        "actual_width_mm": round(float(bb2.XLength if not rotated_90 else bb2.YLength), 3),
        "em_used_mm": round(float(em_guess * scale), 3),
    }
    return comp, metrics


def _orient_prism_to_face(prism: Any, face: str, u: float, v: float, face_coord: float) -> Any:
    """Orient an XY-centered Z=[-depth, +overcut] prism onto a target axis-aligned face."""
    p = prism.copy()
    if face == "+Z":
        p.translate(FreeCAD.Vector(u, v, face_coord))
    elif face == "-Z":
        p.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(1, 0, 0), 180.0)
        p.translate(FreeCAD.Vector(u, v, face_coord))
    elif face == "-Y":
        p.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(1, 0, 0), 90.0)
        p.translate(FreeCAD.Vector(u, face_coord, v))
    elif face == "+Y":
        p.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(1, 0, 0), 90.0)
        p.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 180.0)
        p.translate(FreeCAD.Vector(u, face_coord, v))
    elif face == "-X":
        p.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(1, 0, 0), 90.0)
        p.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), -90.0)
        p.translate(FreeCAD.Vector(face_coord, u, v))
    elif face == "+X":
        p.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(1, 0, 0), 90.0)
        p.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 90.0)
        p.translate(FreeCAD.Vector(face_coord, u, v))
    else:
        raise ValueError(f"Unsupported engrave face: {face}")
    return p


def safe_engrave_face(
    shape: Any,
    text: str,
    face: str,
    u: float,
    v: float,
    cap_h_mm: float,
    depth_mm: float,
    stroke_offset_mm: float = 0.0,
    rotated_90: bool = False,
    face_coord: float | None = None,
    allow_emboss_fallback: bool = True,
) -> tuple[Any, bool, str, dict[str, Any]]:
    """Deboss (default) or emboss (fallback only) calibrated bold SSOT code onto an axis-aligned face."""
    bb = shape.BoundBox
    if face_coord is None:
        face_coord = {
            "+Z": bb.ZMax, "-Z": bb.ZMin,
            "+Y": bb.YMax, "-Y": bb.YMin,
            "+X": bb.XMax, "-X": bb.XMin,
        }[face]

    expected_solids = len(shape.Solids)
    orig_vol = float(shape.Volume)

    for font_file in (BOLD_ENGRAVE_FONT, PRIMARY_FONT):
        for off in (stroke_offset_mm, 0.0) if stroke_offset_mm > 1e-4 else (0.0,):
            prism, metrics = make_calibrated_text_prism(
                text=text,
                target_cap_h=cap_h_mm,
                z_lo=-float(depth_mm),
                z_hi=0.30,
                stroke_offset_mm=off,
                rotated_90=rotated_90,
                font_file=font_file,
            )
            if prism is None:
                continue
            cutter = _orient_prism_to_face(prism, face, u, v, float(face_coord))
            try:
                cut_shape = shape.cut(cutter)
                vol_delta = orig_vol - float(cut_shape.Volume)
                if (
                    len(cut_shape.Solids) == expected_solids
                    and cut_shape.isValid()
                    and vol_delta > 0.05
                    and float(cut_shape.Volume) > orig_vol * 0.70
                ):
                    metrics.update({
                        "engrave_mode": "deboss",
                        "face": face,
                        "face_coord_mm": round(float(face_coord), 3),
                        "u_mm": round(float(u), 3),
                        "v_mm": round(float(v), 3),
                        "depth_mm": round(float(depth_mm), 3),
                        "stroke_offset_mm": round(float(off), 3),
                        "volume_removed_mm3": round(vol_delta, 3),
                        "font_file": font_file,
                    })
                    return cut_shape, True, "deboss", metrics
            except Exception:
                pass

            # Per-solid incremental cut fallback for multi-character boolean resilience
            cur = shape
            cut_any = False
            for sub in cutter.Solids:
                try:
                    cand = cur.cut(sub)
                    if len(cand.Solids) == expected_solids and cand.isValid() and float(cand.Volume) < float(cur.Volume) - 1e-3:
                        cur = cand
                        cut_any = True
                except Exception:
                    continue
            if cut_any and (orig_vol - float(cur.Volume)) > 0.05:
                metrics.update({
                    "engrave_mode": "deboss",
                    "face": face,
                    "face_coord_mm": round(float(face_coord), 3),
                    "u_mm": round(float(u), 3),
                    "v_mm": round(float(v), 3),
                    "depth_mm": round(float(depth_mm), 3),
                    "stroke_offset_mm": round(float(off), 3),
                    "volume_removed_mm3": round(orig_vol - float(cur.Volume), 3),
                    "font_file": font_file,
                })
                return cur, True, "deboss", metrics

    if allow_emboss_fallback:
        emb_h = min(float(depth_mm), 0.45)
        prism, metrics = make_calibrated_text_prism(
            text=text,
            target_cap_h=cap_h_mm,
            z_lo=-0.20,
            z_hi=emb_h,
            stroke_offset_mm=0.0,
            rotated_90=rotated_90,
            font_file=BOLD_ENGRAVE_FONT,
        )
        if prism is not None:
            boss = _orient_prism_to_face(prism, face, u, v, float(face_coord))
            try:
                fused = shape.fuse(boss)
                if len(fused.Solids) == expected_solids and fused.isValid() and float(fused.Volume) > orig_vol + 0.02:
                    metrics.update({
                        "engrave_mode": "emboss",
                        "face": face,
                        "face_coord_mm": round(float(face_coord), 3),
                        "u_mm": round(float(u), 3),
                        "v_mm": round(float(v), 3),
                        "depth_mm": round(emb_h, 3),
                        "volume_added_mm3": round(float(fused.Volume) - orig_vol, 3),
                        "font_file": BOLD_ENGRAVE_FONT,
                    })
                    return fused, True, "emboss", metrics
            except Exception:
                pass

    return shape, False, "none", {"face": face, "u_mm": u, "v_mm": v}


def fits_bed_rotatable(bbox_mm: list[float], cfg: pd_mod.PrintConfig) -> bool:
    """True if part fits usable 170x190x245 mm bed envelope (allowing 0 or 90 deg XY rotation)."""
    lo = min(bbox_mm[0], bbox_mm[1])
    hi = max(bbox_mm[0], bbox_mm[1])
    return (lo <= cfg.usable_x + 0.05) and (hi <= cfg.usable_y + 0.05) and (bbox_mm[2] <= cfg.usable_z + 0.05)


def export_part_step_stl(
    shape: Any,
    part_id: str,
    linear_deflection: float = 0.05,
    parts_dir: pathlib.Path | None = None,
) -> tuple[pathlib.Path, pathlib.Path, int]:
    """Export exact BRep STEP and watertight binary STL into parts_dir (default: hardware/in 3 d/parts/)."""
    out_dir = parts_dir if parts_dir is not None else PARTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    step_path = out_dir / f"{part_id}.step"
    stl_path = out_dir / f"{part_id}.stl"

    shape.exportStep(str(step_path))
    mesh_obj = MeshPart.meshFromShape(
        Shape=shape,
        LinearDeflection=linear_deflection,
        AngularDeflection=0.25,
        Relative=False,
    )
    mesh_obj.write(str(stl_path), Format="STL")
    return step_path, stl_path, int(mesh_obj.CountFacets)


def save_part_meta(
    part_id: str,
    meta: dict[str, Any],
    meta_dir: pathlib.Path | None = None,
) -> pathlib.Path:
    out_dir = meta_dir if meta_dir is not None else META_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{part_id}.json"
    with out.open("w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return out
