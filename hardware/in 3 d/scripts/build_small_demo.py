"""Headless FreeCAD 1.1 Builder for SMALL23 Compact Solid 3D-Print Demo (44 unique parts, 0 honeycomb).

Outputs strictly into `--out-dir` (default: C:\\Users\\LENOVO\\Desktop\\DO_AN_SMART_HOME\\DEMO_NHA_NHO_20261201):
  - `parts/*.step` and `parts/*.stl` (44 watertight solid parts, Z_min=0, <= 210x210 mm)
  - `build_meta/*.json` (per-part CAD + assembly metadata)

Never touches legacy `hardware/in 3 d/parts/`, `plates/`, or protected Desktop folders.

Usage:
    & "C:\\Users\\LENOVO\\AppData\\Local\\Programs\\FreeCAD 1.1\\bin\\freecadcmd.exe" ^
        "hardware/in 3 d/scripts/build_small_demo.py" -- --out-dir "C:\\Users\\LENOVO\\Desktop\\DO_AN_SMART_HOME\\DEMO_NHA_NHO_20261201"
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

import FreeCAD  # noqa: F401
import Part  # noqa: F401

import build_mounts_v2 as bmv2
import build_panels_v2 as bpv2
import cad_common as cc
import kicad_pcb_ssot as pcb_ssot
import small_demo_spec as sds


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = [a for a in argv if not a.endswith(".py")]
    ap = argparse.ArgumentParser(description="Build SMALL23 solid compact demo STLs/STEPs")
    ap.add_argument("--out-dir", type=str, default=str(sds.DEFAULT_DEMO_OUT_DIR))
    args, _ = ap.parse_known_args(argv)
    return args


def main() -> int:
    t0 = time.time()
    args = parse_args()
    out_dir = sds.assert_safe_demo_out_dir(pathlib.Path(args.out_dir))
    parts_dir = out_dir / "parts"
    meta_dir = out_dir / "build_meta"
    parts_dir.mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)

    cfg = sds.SmallDemoPrintConfig()
    pcb = pcb_ssot.parse_kicad_hub_pcb(run_cli_check=False)
    panels_raw, _ = sds.build_small_demo_design()
    panel_map = {ps.panel_id: ps for ps in panels_raw}
    mortise_map = sds.build_small_demo_mortise_map(cfg)
    pieces, _split_summary = sds.build_small_demo_piece_specs(cfg)
    supports = sds.build_small_demo_support_specs(cfg, pcb)

    # Clean stale demo files inside out_dir only
    expected_ids = {pc.part_id for pc in pieces} | {s.part_id for s in supports}
    for folder, exts in ((parts_dir, (".stl", ".step")), (meta_dir, (".json",))):
        for fp in folder.iterdir():
            if fp.is_file() and fp.suffix.lower() in exts and fp.stem not in expected_ids:
                if fp.stem not in ("assembly_report", "fit_table", "plates_manifest", "slice_report", "strength_report"):
                    fp.unlink()

    base_cache: dict[str, tuple[Any, dict[str, Any]]] = {}
    failures: list[str] = []

    print(f"=== SMALL23 GATE G1 CAD BUILD -> {out_dir} ===", flush=True)
    for piece in pieces:
        shape, meta = bpv2.build_panel_piece_solid(
            piece, panel_map[piece.source_panel_id], cfg, mortise_map, base_cache,
            solid_no_honeycomb=True,
        )
        step_p, stl_p, facets = cc.export_part_step_stl(shape, piece.part_id, parts_dir=parts_dir)
        meta["step_file"] = f"parts/{step_p.name}"
        meta["stl_file"] = f"parts/{stl_p.name}"
        meta["stl_facets"] = facets
        cc.save_part_meta(piece.part_id, meta, meta_dir=meta_dir)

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
            f"[{'OK' if ok else 'FAIL'}] {piece.part_id:30s} bbox={meta['print_bbox_mm']} "
            f"vol={meta['volume_mm3']:8.1f} hex={lw.get('cutout_count')} eng={meta['engraved_ok']} facets={facets}",
            flush=True,
        )
        if not ok:
            failures.append(piece.part_id)

    for sup in supports:
        shape, meta = bmv2.build_mount_solid(sup, cfg)
        step_p, stl_p, facets = cc.export_part_step_stl(shape, sup.part_id, linear_deflection=0.04, parts_dir=parts_dir)
        meta["step_file"] = f"parts/{step_p.name}"
        meta["stl_file"] = f"parts/{stl_p.name}"
        meta["stl_facets"] = facets
        cc.save_part_meta(sup.part_id, meta, meta_dir=meta_dir)

        ok = bool(
            meta["valid"]
            and meta["solids"] == meta["expected_solids"]
            and meta["bed_fit"]
            and abs(meta["print_z_min"]) <= 0.005
        )
        print(
            f"[{'OK' if ok else 'FAIL'}] {sup.part_id:30s} bbox={meta['print_bbox_mm']} "
            f"solids={meta['solids']} vol={meta['volume_mm3']:8.1f} eng={meta['engraved_ok']} facets={facets}",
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
