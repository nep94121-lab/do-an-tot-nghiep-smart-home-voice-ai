"""Gate G3 220x220 Plate Nesting, Baked Solid 3MF Export & PrusaSlicer CLI Verification (SMALL24 Demo 2).

Usage:
    python "hardware/in 3 d/scripts/nest_and_verify_small2_demo.py" --out-dir "C:\\Users\\LENOVO\\Desktop\\DO_AN_SMART_HOME\\DEMO_NHA_GON_2_20261201" --workers 2
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import pathlib
import subprocess
import sys
import tempfile
import time
from typing import Any
import zipfile

import trimesh

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import lightweight_policy as lp
import nest_plates as np_mod
import small2_demo_spec as s2
import verify_plates_v2 as vp_mod


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Nest SMALL24 Demo 2 parts onto 220x220 plates and verify with PrusaSlicer CLI")
    ap.add_argument("--out-dir", type=str, default=str(s2.DEFAULT_DEMO2_OUT_DIR))
    ap.add_argument("--workers", type=int, default=2)
    return ap.parse_args()


def _load_demo2_pack_items(parts_dir: pathlib.Path, meta_dir: pathlib.Path) -> list[np_mod.PackItem]:
    items: list[np_mod.PackItem] = []
    for mp in sorted(meta_dir.glob("*.json")):
        if mp.stem in ("fit_table", "assembly_report", "plates_manifest", "slice_report", "strength_report"):
            continue
        meta = json.loads(mp.read_text(encoding="utf-8"))
        if "part_id" not in meta or "kind" not in meta:
            continue
        pid = meta["part_id"]
        kind = meta["kind"]
        qty = int(meta.get("qty", 1))
        stl_p = parts_dir / f"{pid}.stl"
        m = trimesh.load(str(stl_p), force="mesh")
        ext = m.extents
        w, h, z = round(float(ext[0]), 3), round(float(ext[1]), 3), round(float(ext[2]), 3)
        mask = np_mod._rasterize_mesh_xy_mask(m, step_mm=1.0, fill_small_holes_mm2=1500.0)
        solid_area = round(float(mask.sum()), 2)
        bbox_area = round(w * h, 2)
        if pid.startswith(("P01A", "P01B")):
            grp = "base"
        elif pid.startswith(("P02", "P03", "P04", "P05", "P06", "P07", "P08")):
            grp = "walls"
        elif pid.startswith("P15"):
            grp = "tech"
        else:
            grp = "mounts"
        for k in range(1, qty + 1):
            inst_id = pid if qty == 1 else f"{pid}_{k:02d}"
            items.append(np_mod.PackItem(
                inst_id=inst_id, part_id=pid, kind=kind, group=grp,
                w=w, h=h, z=z, solid_xy_area=solid_area, bbox_xy_area=bbox_area, stl_path=stl_p,
            ))
    return items


def _write_demo2_multi_object_3mf(
    out_3mf: pathlib.Path,
    objects: list[tuple[str, str, str, trimesh.Trimesh, list[float]]],
    plate_title: str,
) -> dict[str, dict[str, str]]:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        '  <Default Extension="config" ContentType="text/plain"/>\n'
        '</Types>\n'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>\n'
    )
    lines: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        f'  <metadata name="Title">{plate_title}</metadata>',
        f'  <metadata name="Application">{lp.SLICER_APPLICATION_TAG}</metadata>',
        '  <metadata name="Description">220x220x250 mm SMALL24 Demo 2 ultra-compact solid build plate, 0 honeycomb, 0 supports</metadata>',
        '  <resources>',
    ]
    model_cfg_lines: list[str] = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>']
    baked_overrides_by_inst: dict[str, dict[str, str]] = {}
    build_items: list[str] = []

    for obj_id, (inst_name, part_id, kind, base_mesh, tf_3mf) in enumerate(objects, start=1):
        m = base_mesh.copy()
        m.apply_translation(-m.bounds[0])
        verts, faces = m.vertices, m.faces
        n_tris = len(faces)
        lines.append(f'    <object id="{obj_id}" name="{inst_name}" type="model">')
        lines.append('      <mesh>')
        lines.append('        <vertices>')
        for v in verts:
            lines.append(f'          <vertex x="{v[0]:.4f}" y="{v[1]:.4f}" z="{v[2]:.4f}"/>')
        lines.append('        </vertices>')
        lines.append('        <triangles>')
        for f in faces:
            lines.append(f'          <triangle v1="{int(f[0])}" v2="{int(f[1])}" v3="{int(f[2])}"/>')
        lines.append('        </triangles>')
        lines.append('      </mesh>')
        lines.append('    </object>')
        tf_str = " ".join(f"{val:.4f}" for val in tf_3mf)
        build_items.append(f'    <item objectid="{obj_id}" transform="{tf_str}" printable="1"/>')

        overrides = s2.get_demo2_object_slicer_overrides(part_id, kind)
        baked_overrides_by_inst[inst_name] = dict(overrides)
        model_cfg_lines.append(f'  <object id="{obj_id}" instances_count="1">')
        model_cfg_lines.append(f'    <metadata type="object" key="name" value="{inst_name}"/>')
        for ok, ov in sorted(overrides.items()):
            model_cfg_lines.append(f'    <metadata type="object" key="{ok}" value="{ov}"/>')
        model_cfg_lines.append(f'    <volume firstid="0" lastid="{max(0, n_tris - 1)}">')
        model_cfg_lines.append(f'      <metadata type="volume" key="name" value="{inst_name}"/>')
        model_cfg_lines.append('      <metadata type="volume" key="source_object_id" value="0"/>')
        model_cfg_lines.append('      <metadata type="volume" key="source_volume_id" value="0"/>')
        model_cfg_lines.append('      <metadata type="volume" key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>')
        model_cfg_lines.append('    </volume>')
        model_cfg_lines.append('  </object>')

    lines.extend(['  </resources>', '  <build>', *build_items, '  </build>', '</model>'])
    model_cfg_lines.append('</config>')
    out_3mf.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(str(out_3mf), "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", "\n".join(lines) + "\n")
        zf.writestr("Metadata/Slic3r_PE.config", s2.format_demo2_slic3r_pe_config())
        zf.writestr("Metadata/Slic3r_PE_model.config", "\n".join(model_cfg_lines) + "\n")
    return baked_overrides_by_inst


def _verify_one_demo2_part(slicer_exe: pathlib.Path, stl_path: pathlib.Path, meta_dir: pathlib.Path, cfg: s2.Demo2PrintConfig) -> dict[str, Any]:
    part_id = stl_path.stem
    meta_p = meta_dir / f"{part_id}.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
    m_tri = trimesh.load(str(stl_path), force="mesh")
    watertight = bool(m_tri.is_watertight)
    ok, objs, raw = vp_mod.run_prusaslicer_info(slicer_exe, stl_path)
    if not ok:
        return {"part_id": part_id, "passed": False, "watertight": watertight, "error": raw[:300]}
    obj = objs[0]
    dx = round(float(obj.get("size_x", 0.0)), 3)
    dy = round(float(obj.get("size_y", 0.0)), 3)
    dz = round(float(obj.get("size_z", 0.0)), 3)
    min_z = round(float(obj.get("min_z", 999.0)), 6)
    manifold = all(bool(o.get("manifold", False)) for o in objs)
    flat_z0 = abs(min_z) <= 1e-3
    fits = (max(dx, dy) <= cfg.usable_x + 0.05) and (dz <= cfg.usable_z + 0.05)
    passed = bool(ok and manifold and watertight and flat_z0 and fits)
    return {
        "part_id": part_id, "kind": meta.get("kind", "unknown"), "qty": int(meta.get("qty", 1)),
        "size_mm": [dx, dy, dz], "min_z_mm": round(min_z, 4),
        "facets": int(obj.get("number_of_facets", 0)),
        "volume_mm3": round(float(obj.get("volume", 0.0)), 2),
        "manifold": manifold, "trimesh_watertight": watertight,
        "flat_z0": flat_z0, "fits_210x210": fits, "passed": passed,
    }


def _verify_one_demo2_plate(slicer_exe: pathlib.Path, out_dir: pathlib.Path, plate: dict[str, Any], cfg: s2.Demo2PrintConfig) -> dict[str, Any]:
    plate_id = plate["plate_id"]
    stl_p = out_dir / plate["stl_file"]
    mf_p = out_dir / plate["threemf_file"]
    expected_count = int(plate["part_count"])

    stl_ok, stl_objs, _ = vp_mod.run_prusaslicer_info(slicer_exe, stl_p)
    mf_ok, mf_objs, _ = vp_mod.run_prusaslicer_info(slicer_exe, mf_p)
    stl_manifold = bool(stl_ok and all(bool(o.get("manifold", False)) for o in stl_objs))
    mf_manifold = bool(mf_ok and all(bool(o.get("manifold", False)) for o in mf_objs))
    mf_count_ok = (len(mf_objs) == expected_count)

    t0 = time.time()
    gcode_metrics: dict[str, Any] = {}
    gcode_cfg_errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix=f"s24_{plate_id}_") as td:
        out_gcode = pathlib.Path(td) / f"{plate_id}.gcode"
        proc = subprocess.run(
            [str(slicer_exe), "--export-gcode", "--dont-arrange", "--output", str(out_gcode), str(mf_p)],
            capture_output=True, text=True, timeout=120,
        )
        slice_ok = (proc.returncode == 0) and out_gcode.exists() and (out_gcode.stat().st_size > 200)
        warn_info = vp_mod.extract_slicer_warnings(proc.stdout, proc.stderr)
        if slice_ok:
            gtxt = out_gcode.read_text(encoding="utf-8", errors="ignore")
            gcode_metrics = vp_mod.parse_gcode_full(gtxt)
            footer = vp_mod.parse_gcode_config_footer(gtxt)
            for k in ("fill_density", "fill_pattern", "perimeters", "top_solid_layers", "bottom_solid_layers", "support_material", "layer_height"):
                exp = s2.SLICER_DEMO2_GLOBAL_CONFIG[k]
                act = footer.get(k)
                if act != exp:
                    gcode_cfg_errors.append(f"{k}: {act!r} != {exp!r}")

    eb = gcode_metrics.get("extrusion_bounds_mm")
    bed_ok = bool(
        eb is not None
        and 0.0 <= eb["x_min"] < eb["x_max"] <= cfg.bed_x
        and 0.0 <= eb["y_min"] < eb["y_max"] <= cfg.bed_y
        and 0.0 < eb["z_max"] <= cfg.bed_z
    )
    passed = bool(
        stl_manifold and mf_manifold and mf_count_ok and slice_ok
        and len(gcode_cfg_errors) == 0 and bed_ok
        and (not warn_info["outside_volume_warning"])
        and (not warn_info["overhang_warning"])
    )
    return {
        "plate_index": int(plate["plate_index"]), "plate_id": plate_id,
        "expected_part_count": expected_count,
        "stl_manifold": stl_manifold, "all_objects_manifold": mf_manifold,
        "threemf_count_matches": mf_count_ok, "slice_ok": slice_ok,
        "gcode_config_errors": gcode_cfg_errors, "bed_bounds_ok": bed_ok,
        "outside_volume_warning": warn_info["outside_volume_warning"],
        "needs_supports": warn_info["overhang_warning"],
        "low_bed_adhesion_advisory": warn_info["low_bed_adhesion_advisory"],
        "elapsed_sec": round(time.time() - t0, 2),
        "gcode_metrics": gcode_metrics, "passed": passed,
    }


def _rebalance_singleton_plates(
    plates: list[list[np_mod.PlacedItem]],
    cfg: s2.Demo2PrintConfig,
) -> list[list[np_mod.PlacedItem]]:
    """Move a few small mounts from the fullest plate onto any singleton plate so all plates stay balanced."""
    def _repack_single_bin(bin_items: list[np_mod.PackItem]) -> list[np_mod.PlacedItem] | None:
        sub_plates, _ = np_mod.run_packing(bin_items, cfg)
        return sub_plates[0] if len(sub_plates) == 1 else None

    out = [list(pl) for pl in plates]
    for idx, pl in enumerate(out):
        if len(pl) == 1 and pl[0].item.bbox_xy_area < 0.45 * (cfg.usable_x * cfg.usable_y):
            donor_idx = max(
                (i for i in range(len(out)) if i != idx and sum(1 for p in out[i] if p.item.kind == "support") >= 2),
                key=lambda i: len(out[i]),
                default=-1,
            )
            if donor_idx < 0:
                continue
            donor_sups = [p for p in out[donor_idx] if p.item.kind == "support"]
            move_batch = sorted(donor_sups, key=lambda p: p.item.bbox_xy_area)[: min(6, len(donor_sups) - 1)]
            move_ids = {p.item.inst_id for p in move_batch}
            cand_target = _repack_single_bin([p.item for p in pl] + [p.item for p in move_batch])
            cand_donor = _repack_single_bin([p.item for p in out[donor_idx] if p.item.inst_id not in move_ids])
            if cand_target is not None and cand_donor is not None:
                out[idx] = cand_target
                out[donor_idx] = cand_donor
    return out


def main() -> int:
    t0 = time.time()
    args = parse_args()
    out_dir = s2.assert_safe_demo2_out_dir(pathlib.Path(args.out_dir))
    parts_dir = out_dir / "parts"
    plates_dir = out_dir / "plates"
    meta_dir = out_dir / "build_meta"
    reports_dir = out_dir / "reports"
    plates_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    s2.DEMO2_REPO_META_DIR.mkdir(parents=True, exist_ok=True)

    cfg = s2.Demo2PrintConfig()
    items = _load_demo2_pack_items(parts_dir, meta_dir)
    usable_area = cfg.usable_x * cfg.usable_y  # 44,100 mm^2
    total_bbox_area = round(sum(it.bbox_xy_area for it in items), 2)
    total_solid_area = round(sum(it.solid_xy_area for it in items), 2)

    print(f"=== SMALL24 DEMO 2 GATE G3 NESTING (220x220 bed, {len(items)} instances) ===", flush=True)
    plates, solid_masks_0 = np_mod.run_packing(items, cfg)
    plates = _rebalance_singleton_plates(plates, cfg)
    g3_errors = np_mod.verify_plates_gate_g3(items, plates, cfg, solid_masks_0)
    if g3_errors:
        for e in g3_errors:
            print(f"  [G3 NEST FAIL] {e}", flush=True)
        return 1

    for old in plates_dir.glob("PLATE*.*"):
        old.unlink()

    mesh_cache: dict[str, trimesh.Trimesh] = {}
    plate_records: list[dict[str, Any]] = []
    for idx, pl in enumerate(plates, start=1):
        slug = np_mod._plate_short_slug(pl)
        plate_id = f"PLATE{idx:02d}_{slug}"
        stl_out = plates_dir / f"{plate_id}.stl"
        mf_out = plates_dir / f"{plate_id}.3mf"

        positioned_meshes: list[trimesh.Trimesh] = []
        mf_objects: list[tuple[str, str, str, trimesh.Trimesh, list[float]]] = []
        item_records: list[dict[str, Any]] = []

        for pi in pl:
            if pi.item.part_id not in mesh_cache:
                mesh_cache[pi.item.part_id] = trimesh.load(str(pi.item.stl_path), force="mesh")
            base_m = mesh_cache[pi.item.part_id]
            pos_m, tf_3mf = np_mod._transform_mesh_for_plate(base_m, pi)
            positioned_meshes.append(pos_m)
            mf_objects.append((pi.item.inst_id, pi.item.part_id, pi.item.kind, base_m, tf_3mf))
            ov = s2.get_demo2_object_slicer_overrides(pi.item.part_id, pi.item.kind)
            eff = s2.get_demo2_effective_slicer_settings(pi.item.part_id, pi.item.kind)
            item_records.append({
                "inst_id": pi.item.inst_id, "part_id": pi.item.part_id, "kind": pi.item.kind, "group": pi.item.group,
                "x_mm": pi.x, "y_mm": pi.y, "w_mm": pi.w_placed, "h_mm": pi.h_placed, "z_mm": pi.item.z,
                "rotated_90": pi.rotated_90, "bbox_area_mm2": pi.item.bbox_xy_area, "solid_area_mm2": pi.item.solid_xy_area,
                "slicer_overrides": ov, "effective_perimeters": int(eff["perimeters"]),
                "effective_fill_density": eff["fill_density"], "effective_fill_pattern": eff["fill_pattern"],
            })

        combined = trimesh.util.concatenate(positioned_meshes)
        combined.export(str(stl_out), file_type="stl")
        baked_ov = _write_demo2_multi_object_3mf(mf_out, mf_objects, plate_id)
        bmin, bmax = combined.bounds[0], combined.bounds[1]
        used_w, used_h, max_z = round(float(bmax[0] - bmin[0]), 2), round(float(bmax[1] - bmin[1]), 2), round(float(bmax[2]), 2)
        plate_records.append({
            "plate_index": idx, "plate_id": plate_id,
            "stl_file": f"plates/{stl_out.name}", "threemf_file": f"plates/{mf_out.name}",
            "part_count": len(pl), "unique_parts": sorted({p.item.part_id for p in pl}),
            "bed_bounds_min_mm": [round(float(x), 2) for x in bmin],
            "bed_bounds_max_mm": [round(float(x), 2) for x in bmax],
            "used_bbox_mm": [used_w, used_h, max_z],
            "bbox_utilization_pct": round(100.0 * sum(p.item.bbox_xy_area for p in pl) / usable_area, 1),
            "solid_utilization_pct": round(100.0 * sum(p.item.solid_xy_area for p in pl) / usable_area, 1),
            "baked_slicer_config": dict(s2.SLICER_DEMO2_GLOBAL_CONFIG),
            "per_object_overrides": {k: v for k, v in baked_ov.items() if v},
            "items": item_records,
        })
        print(f"  {plate_id:28s}: {len(pl):2d} pcs | used {used_w:5.1f}x{used_h:5.1f}x{max_z:4.1f} mm", flush=True)

    plates_manifest = {
        "bed_mm": [cfg.bed_x, cfg.bed_y, cfg.bed_z],
        "margin_mm": cfg.bed_margin,
        "usable_mm": [cfg.usable_x, cfg.usable_y, cfg.usable_z],
        "min_spacing_mm": cfg.plate_spacing,
        "total_unique_parts": len({it.part_id for it in items}),
        "total_part_instances": len(items),
        "usable_area_mm2": usable_area,
        "total_bbox_area_mm2": total_bbox_area,
        "total_solid_area_mm2": total_solid_area,
        "theoretical_lower_bound_solid_ceil": math.ceil(total_solid_area / usable_area),
        "theoretical_lower_bound_bbox_ceil": math.ceil(total_bbox_area / usable_area),
        "achieved_plate_count": len(plate_records),
        "baked_slicer_config": dict(s2.SLICER_DEMO2_GLOBAL_CONFIG),
        "solid_100pct_parts": sorted(s2.SOLID_100PCT_DEMO2_PARTS),
        "gate_g3_nesting_passed": True,
        "plates": plate_records,
    }

    slicer_exe = vp_mod.DEFAULT_SLICER_EXE
    stl_files = sorted(parts_dir.glob("*.stl"))
    print(f"=== SMALL24 DEMO 2 GATE G3 PRUSASLICER CLI ({len(stl_files)} parts + {len(plate_records)} plates) ===", flush=True)
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        part_results = list(ex.map(lambda p: _verify_one_demo2_part(slicer_exe, p, meta_dir, cfg), stl_files))
        plate_results = list(ex.map(lambda pl: _verify_one_demo2_plate(slicer_exe, out_dir, pl, cfg), plate_records))

    parts_passed = sum(1 for r in part_results if r["passed"])
    plates_passed = sum(1 for r in plate_results if r["passed"])
    total_sec = sum(int(r.get("gcode_metrics", {}).get("estimated_time_sec", 0)) for r in plate_results)
    total_g = round(sum(float(r.get("gcode_metrics", {}).get("filament_g", 0.0)) for r in plate_results), 2)
    total_m = round(sum(float(r.get("gcode_metrics", {}).get("filament_m", 0.0)) for r in plate_results), 2)

    all_ok = (parts_passed == len(part_results)) and (plates_passed == len(plate_results))
    slice_report = {
        "all_passed": all_ok,
        "bed_mm": [cfg.bed_x, cfg.bed_y, cfg.bed_z],
        "usable_mm": [cfg.usable_x, cfg.usable_y, cfg.usable_z],
        "elapsed_sec": round(time.time() - t0, 2),
        "parts_total": len(part_results),
        "parts_passed": parts_passed,
        "plates_total": len(plate_results),
        "plates_passed": plates_passed,
        "totals": {
            "total_print_time_sec": total_sec,
            "total_print_time_str": vp_mod.format_duration(total_sec),
            "total_print_time_hours": round(total_sec / 3600.0, 2),
            "total_filament_g": total_g,
            "total_filament_m": total_m,
            "any_plate_needs_supports": any(bool(r.get("needs_supports")) for r in plate_results),
        },
        "parts": part_results,
        "plates": plate_results,
    }

    for dest in (reports_dir, meta_dir, s2.DEMO2_REPO_META_DIR):
        (dest / "plates_manifest.json").write_text(json.dumps(plates_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        (dest / "slice_report.json").write_text(json.dumps(slice_report, indent=2, ensure_ascii=False), encoding="utf-8")

    for r in part_results:
        if not r["passed"]:
            print(f"  [PART FAIL] {r}", flush=True)
    for r in plate_results:
        gm = r.get("gcode_metrics", {})
        print(
            f"  [{'PASS' if r['passed'] else 'FAIL'}] {r['plate_id']:28s} pcs={r['expected_part_count']:2d} "
            f"time={gm.get('estimated_time_str', '?'):>12s} g={gm.get('filament_g', 0):6.2f}g "
            f"manifold={r['stl_manifold']}/{r['all_objects_manifold']} cfg_err={len(r['gcode_config_errors'])}",
            flush=True,
        )
    print(
        f"GATE G3 SUMMARY: parts={parts_passed}/{len(part_results)}, plates={plates_passed}/{len(plate_results)} | "
        f"total={total_g}g ({total_m}m), time={slice_report['totals']['total_print_time_str']} -> {'PASS' if all_ok else 'FAIL'}",
        flush=True,
    )
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
