"""Publication-grade Blender 5.2 + Python/PIL/Matplotlib Renderer for SMALL23 Compact Solid Demo.

Two modes:
  1) --mode blender (via Blender 5.2 headless): renders raw 3D views, 45-deg hatched SG90 section,
     and 44 isolated part thumbnails + exact 3D->2D projection metadata.
  2) --mode compose (via system Python): composites 8 crisp annotated review PNGs (<= 1500 px)
     into `<out-dir>/renders/01_*.png .. 08_*.png`.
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
MICA_DIR = PRINT3D_ROOT.parent / "mica"
for _p in (str(SCRIPT_DIR), str(MICA_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import small_demo_spec as sds


SHRUNK_HOUSE_PIDS = {
    "P01B_BASE_HOUSE", "P02_WALL_BACK", "P03_WALL_LEFT",
    "P04_WALL_RIGHT", "P05_WALL_FRONT", "P06_WALL_MID",
}
SG90_DOOR_PIDS = {
    "P07_SERVO_SHELF", "P08_DOOR_LEAF",
    "SUP10_DOOR_MORTISE_HINGE", "SUP10B_DOOR_HORN_COUPLER", "SUP11_SG90_SNAP_SADDLE",
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    ap = argparse.ArgumentParser(description="Render SMALL23 compact solid demo review images")
    ap.add_argument("--mode", choices=("blender", "compose"), required=True)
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


# ===========================================================================
# MODE 1: BLENDER 5.2 HEADLESS RENDERER
# ===========================================================================
def run_blender_mode(out_dir: pathlib.Path) -> int:
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Matrix, Vector
    import blender_lego_render as blr

    t0 = time.time()
    parts_dir = out_dir / "parts"
    meta_dir = out_dir / "build_meta"
    raw_dir = out_dir / "_render_raw"
    thumb_dir = raw_dir / "thumbs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    metas = _load_metas(meta_dir)
    blr.clear_scene()
    blr.setup_studio_lights()
    cam = blr.create_camera("SmallDemoCam")
    blr.setup_render_engine(1400, 920, samples=16)

    # Distinct clean architectural materials
    mat_tech_base = blr.make_material("Mat_S23_TechBase", (0.76, 0.84, 0.92), roughness=0.46, ao_strength=0.45)
    mat_house_solid = blr.make_material("Mat_S23_HouseSolid", (0.88, 0.92, 0.96), roughness=0.38, ao_strength=0.42)
    mat_house_floor = blr.make_material("Mat_S23_HouseFloor", (0.72, 0.87, 0.84), roughness=0.44, ao_strength=0.44)
    mat_garden = blr.make_material("Mat_S23_Garden", (0.64, 0.86, 0.78), roughness=0.44, ao_strength=0.42)
    mat_door_leaf = blr.make_material("Mat_S23_DoorLeaf", (0.93, 0.76, 0.48), roughness=0.38, ao_strength=0.40)
    mat_servo_mech = blr.make_material("Mat_S23_ServoMech", (0.90, 0.36, 0.08), roughness=0.36, ao_strength=0.40)
    mat_support = blr.make_material("Mat_S23_Support", (0.20, 0.50, 0.82), roughness=0.42, ao_strength=0.42)
    mat_hatch_panel = blr.make_hatch_material("Mat_S23_HatchP", (0.82, 0.89, 0.99), (0.08, 0.22, 0.58), pitch_m=0.0026)
    mat_hatch_sup = blr.make_hatch_material("Mat_S23_HatchS", (0.99, 0.86, 0.76), (0.68, 0.20, 0.02), pitch_m=0.0024)
    mat_hatch_mod = blr.make_hatch_material("Mat_S23_HatchM", (0.80, 0.94, 0.99), (0.05, 0.26, 0.64), pitch_m=0.0024)

    def _mat_for_part(pid: str, meta: dict[str, Any]):
        src = meta.get("source_panel_id", pid)
        if src == "P08_DOOR_LEAF":
            return mat_door_leaf
        if src in SG90_DOOR_PIDS:
            return mat_servo_mech
        if src == "P01B_BASE_HOUSE":
            return mat_house_floor
        if src in SHRUNK_HOUSE_PIDS:
            return mat_house_solid
        if src.startswith(("P09", "P10", "P11", "P12", "P13", "P14")):
            return mat_garden
        if meta["kind"] == "panel":
            return mat_tech_base
        return mat_support

    # 1. Import all 44 real STLs and place in exact assembled world coordinates
    raw_meshes: dict[str, bpy.types.Mesh] = {}
    sup10_meshes: tuple[bpy.types.Mesh, bpy.types.Mesh] | None = None
    all_printed: list[bpy.types.Object] = []
    moving_objs: list[bpy.types.Object] = []
    base_mats: dict[bpy.types.Object, Matrix] = {}
    obj_by_src: dict[str, list[bpy.types.Object]] = {}

    for pid, meta in sorted(metas.items()):
        stl_p = parts_dir / f"{pid}.stl"
        mesh = blr.import_stl_mesh(stl_p, pid)
        raw_meshes[pid] = mesh
        if pid == "SUP10_DOOR_MORTISE_HINGE":
            sup10_meshes = blr.split_sup10_meshes(mesh)

    for pid, meta in sorted(metas.items()):
        mat = _mat_for_part(pid, meta)
        src = meta.get("source_panel_id", pid)
        if meta["kind"] == "panel":
            origins = [meta["origin_xyz"]] + list(meta.get("extra_origins_xyz", []))
            for idx, orig in enumerate(origins):
                m_mm = blr.compose_panel_matrix_mm(meta, origin_override=orig)
                obj = bpy.data.objects.new(f"{pid}#{idx}", raw_meshes[pid])
                bpy.context.scene.collection.objects.link(obj)
                obj.matrix_world = Matrix.Scale(blr.MM_TO_M, 4) @ m_mm
                blr.set_obj_material(obj, mat)
                all_printed.append(obj)
                base_mats[obj] = obj.matrix_world.copy()
                obj_by_src.setdefault(src, []).append(obj)
                if src == "P08_DOOR_LEAF":
                    moving_objs.append(obj)
        else:
            for idx, pl in enumerate(meta.get("assembly_placements", [])):
                if pid == "SUP10_DOOR_MORTISE_HINGE":
                    assert sup10_meshes is not None
                    py_w, pz_w = float(pl["y"]), float(pl["z"])
                    for sub, smesh in (("LeafA", sup10_meshes[0]), ("LeafB", sup10_meshes[1])):
                        if sub == "LeafA":
                            m_mm = blr.mat_translate(77.0, py_w, pz_w) @ blr.mat_translate(-7.5, -3.0, -3.0)
                        else:
                            m_mm = blr.mat_translate(77.0, py_w, pz_w) @ blr.mat_rot_axis((0.0, 1.0, 0.0), 180.0) @ blr.mat_translate(-24.0, -3.0, -3.0)
                        obj = bpy.data.objects.new(f"{pid}#{idx}_{sub}", smesh)
                        bpy.context.scene.collection.objects.link(obj)
                        obj.matrix_world = Matrix.Scale(blr.MM_TO_M, 4) @ m_mm
                        blr.set_obj_material(obj, mat)
                        all_printed.append(obj)
                        base_mats[obj] = obj.matrix_world.copy()
                        obj_by_src.setdefault(pid, []).append(obj)
                        if sub == "LeafB":
                            moving_objs.append(obj)
                else:
                    m_mm = blr.compose_support_matrix_mm(meta, pl)
                    obj = bpy.data.objects.new(f"{pid}#{idx}", raw_meshes[pid])
                    bpy.context.scene.collection.objects.link(obj)
                    obj.matrix_world = Matrix.Scale(blr.MM_TO_M, 4) @ m_mm
                    blr.set_obj_material(obj, mat)
                    all_printed.append(obj)
                    base_mats[obj] = obj.matrix_world.copy()
                    obj_by_src.setdefault(pid, []).append(obj)
                    if pid == "SUP10B_DOOR_HORN_COUPLER":
                        moving_objs.append(obj)

    # 2. Build electronic modules using blr.build_electronics_objects() and shift the 4 moved wall sensors!
    modules = blr.build_electronics_objects()
    all_mods: list[bpy.types.Object] = []
    # Shift moved modules to exact small23 demo coordinates:
    # HW_BUZZER: Z 126 -> 118 (-8); HW_LED_LR: Y 232->228 (-4), Z 126->116 (-10);
    # HW_LED_BR: Y 258->252 (-6), Z 126->116 (-10); HW_DHT11: Y 286->280 (-6), Z 92->82 (-10)
    mod_shifts_mm = {
        "HW_BUZZER": (0.0, 0.0, sds.DEMO_DIMS["BUZZER_Z"] - 126.0),
        "HW_LED_LR": (0.0, (sds.DEMO_DIMS["Y_F"] + sds.DEMO_DIMS["LED_LR_U"]) - 232.0, sds.DEMO_DIMS["LED_Z"] - 126.0),
        "HW_LED_BR": (0.0, (sds.DEMO_DIMS["Y_F"] + sds.DEMO_DIMS["LED_BR_U"]) - 258.0, sds.DEMO_DIMS["LED_Z"] - 126.0),
        "HW_DHT11": (0.0, (sds.DEMO_DIMS["Y_F"] + sds.DEMO_DIMS["DHT11_U"]) - 286.0, (sds.DEMO_DIMS["DHT11_Z"] + 4.0) - 92.0),
    }
    for mid, objs in modules.items():
        dx, dy, dz = mod_shifts_mm.get(mid, (0.0, 0.0, 0.0))
        t_m = Matrix.Translation((dx * blr.MM_TO_M, dy * blr.MM_TO_M, dz * blr.MM_TO_M))
        for o in objs:
            if dx or dy or dz:
                o.matrix_world = t_m @ o.matrix_world
            all_mods.append(o)
            base_mats[o] = o.matrix_world.copy()
            if mid == "HW_SG90_HORN":
                moving_objs.append(o)

    all_scene = all_printed + all_mods

    def _set_door_angle(deg: float) -> None:
        piv_m = Vector((77.0, 201.5, 0.0)) * blr.MM_TO_M
        rot = Matrix.Translation(piv_m) @ Matrix.Rotation(math.radians(deg), 4, "Z") @ Matrix.Translation(-piv_m)
        for o in moving_objs:
            o.matrix_world = (rot @ base_mats[o]) if abs(deg) > 1e-6 else base_mats[o].copy()

    def _proj_2d(pts_mm: list[tuple[float, float, float]], w: int, h: int) -> list[list[float]]:
        scene = bpy.context.scene
        out_pts = []
        for x, y, z in pts_mm:
            uv = world_to_camera_view(scene, cam, Vector((x, y, z)) * blr.MM_TO_M)
            out_pts.append([round(float(uv.x) * w, 2), round((1.0 - float(uv.y)) * h, 2)])
        return out_pts

    def _render(fname: str, w: int, h: int, eye: tuple[float, float, float], tgt: tuple[float, float, float], scale: float, up: str = "Y") -> None:
        scene = bpy.context.scene
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        blr.aim_camera(cam, eye, tgt, ortho=True, ortho_scale_mm=scale, up_axis=up)
        bpy.context.view_layer.update()
        scene.render.filepath = str(raw_dir / fname)
        bpy.ops.render.render(write_still=True)
        print(f"[RENDER] {fname} ({w}x{h})", flush=True)

    proj_meta: dict[str, Any] = {}
    blr.set_visibility(all_scene, True)
    _set_door_angle(0.0)

    # View 1: Overall ISO (3/4 front-left, full margin around all 5 feet)
    _render("_raw_01_iso_overall.png", 1400, 900, (-280.0, -300.0, 280.0), (200.0, 165.0, 50.0), 560.0)
    proj_meta["iso_overall"] = {
        "tech_bay": _proj_2d([(122.0, 104.0, 32.0)], 1400, 900)[0],
        "garden": _proj_2d([(335.0, 89.0, 48.0)], 1400, 900)[0],
        "door_sg90": _proj_2d([(77.0, 201.5, 118.0)], 1400, 900)[0],
        "house_wall": _proj_2d([(265.0, 312.0, 100.0)], 1400, 900)[0],
    }

    # View 2: Rear-top ISO showing solid walls & interior modules (full margin)
    _render("_raw_02_iso_rear_interior.png", 1400, 900, (520.0, 580.0, 360.0), (195.0, 180.0, 46.0), 555.0)
    proj_meta["iso_rear"] = {
        "led_lr": _proj_2d([(197.0, 228.0, 116.0)], 1400, 900)[0],
        "led_br": _proj_2d([(203.0, 252.0, 116.0)], 1400, 900)[0],
        "dht11": _proj_2d([(195.0, 280.0, 82.0)], 1400, 900)[0],
        "bed_win": _proj_2d([(268.0, 312.0, 72.0)], 1400, 900)[0],
    }

    # View 3: Exact orthographic top-down (shifted right so left margin holds summary box cleanly)
    _render("_raw_03_top_raw.png", 1400, 900, (145.0, 195.0, 720.0), (145.0, 195.0, 0.0), 700.0)
    # Project key world reference points for exact pixel-accurate dimension overlay
    proj_meta["top"] = {
        "w": 1400, "h": 900,
        "old_base": _proj_2d([(0, 0, 0), (406, 0, 0), (406, 390, 0), (0, 390, 0)], 1400, 900),
        "old_house": _proj_2d([(10, 192, 0), (396, 192, 0), (396, 382, 0), (10, 382, 0)], 1400, 900),
        "new_p01a": _proj_2d([(0, 0, 0), (406, 0, 0), (406, 174, 0), (0, 174, 0)], 1400, 900),
        "new_p01b": _proj_2d([(0, 174, 0), (346, 174, 0), (346, 320, 0), (0, 320, 0)], 1400, 900),
        "new_house": _proj_2d([(10, 192, 0), (336, 192, 0), (336, 312, 0), (10, 312, 0)], 1400, 900),
        "door_pivot": _proj_2d([(77.0, 201.5, 0.0)], 1400, 900)[0],
        "door_arc": _proj_2d([
            (77.0 + 57.79 * math.cos(math.radians(a)), 201.5 + 57.79 * math.sin(math.radians(a)), 2.0)
            for a in range(0, 93, 4)
        ], 1400, 900),
        "p02_inner": _proj_2d([(83.0, 309.0, 0.0)], 1400, 900)[0],
    }

    # View 4: Front view, door closed 0 deg
    _render("_raw_04_front_closed_0deg.png", 1400, 900, (195.0, -450.0, 120.0), (195.0, 165.0, 62.0), 460.0)
    proj_meta["front_closed"] = {
        "door": _proj_2d([(106.0, 192.0, 52.0)], 1400, 900)[0],
        "sg90": _proj_2d([(71.5, 201.5, 118.0)], 1400, 900)[0],
        "ky037": _proj_2d([(168.0, 192.0, 26.0)], 1400, 900)[0],
        "buzzer": _proj_2d([(200.0, 192.0, 118.0)], 1400, 900)[0],
    }

    # View 5: Front-elevated view, door open 90 deg (+ swing arc projection)
    _set_door_angle(90.0)
    _render("_raw_05_front_open_90deg.png", 1400, 900, (165.0, -210.0, 300.0), (165.0, 225.0, 62.0), 390.0)
    proj_meta["front_open"] = {
        "door_pivot": _proj_2d([(77.0, 201.5, 2.5)], 1400, 900)[0],
        "door_arc": _proj_2d([
            (77.0 + 57.79 * math.cos(math.radians(a)), 201.5 + 57.79 * math.sin(math.radians(a)), 2.5)
            for a in range(0, 93, 4)
        ], 1400, 900),
        "door_tip_90": _proj_2d([(86.5, 258.5, 2.5)], 1400, 900)[0],
        "p02_inner": _proj_2d([(86.5, 309.0, 2.5)], 1400, 900)[0],
        "sg90": _proj_2d([(71.5, 201.5, 120.0)], 1400, 900)[0],
    }
    _set_door_angle(0.0)

    # View 6A: Hatched vertical section at Y=201.5 (keep Y <= 201.5, looking from +Y -> -Y)
    sec_targets = (
        obj_by_src.get("P05_WALL_FRONT", [])
        + obj_by_src.get("P07_SERVO_SHELF", [])
        + obj_by_src.get("P08_DOOR_LEAF", [])
        + obj_by_src.get("SUP10_DOOR_MORTISE_HINGE", [])
        + obj_by_src.get("SUP10B_DOOR_HORN_COUPLER", [])
        + obj_by_src.get("SUP11_SG90_SNAP_SADDLE", [])
        + modules.get("HW_SG90", [])
        + modules.get("HW_SG90_HORN", [])
    )
    blr.set_visibility(all_scene, False)
    coord_m = 201.5 * blr.MM_TO_M
    plane_co_m = Vector((0.0, coord_m, 0.0))
    plane_no = Vector((0.0, 1.0, 0.0))
    cutter_panel = blr.build_section_cutter_obj("Y", coord_m, "neg", mat_hatch_panel)
    cutter_sup = blr.build_section_cutter_obj("Y", coord_m, "neg", mat_hatch_sup)
    cutter_mod = blr.build_section_cutter_obj("Y", coord_m, "neg", mat_hatch_mod)
    sec_copies: list[bpy.types.Object] = []
    for o in sec_targets:
        if o in all_mods:
            hmat, c_obj = mat_hatch_mod, cutter_mod
        elif o.name.startswith("SUP"):
            hmat, c_obj = mat_hatch_sup, cutter_sup
        else:
            hmat, c_obj = mat_hatch_panel, cutter_panel
        s_obj = blr.make_section_cut_copy(o, plane_co_m, plane_no, mat_house_solid, hmat, cutter_obj=c_obj)
        if s_obj is not None:
            sec_copies.append(s_obj)
    _render("_raw_06_servo_section.png", 740, 880, (82.0, 340.0, 66.0), (82.0, 195.0, 66.0), 155.0)
    proj_meta["servo_section"] = {
        "axis_bot": _proj_2d([(77.0, 201.5, 2.0)], 740, 880)[0],
        "axis_top": _proj_2d([(77.0, 201.5, 134.0)], 740, 880)[0],
        "sg90": _proj_2d([(71.5, 201.5, 120.0)], 740, 880)[0],
        "sup11": _proj_2d([(52.0, 201.5, 115.0)], 740, 880)[0],
        "p07": _proj_2d([(60.0, 201.5, 110.0)], 740, 880)[0],
        "sup10b": _proj_2d([(86.0, 201.5, 99.0)], 740, 880)[0],
        "hinge_top": _proj_2d([(77.0, 201.5, 78.0)], 740, 880)[0],
        "hinge_bot": _proj_2d([(77.0, 201.5, 18.0)], 740, 880)[0],
        "p08": _proj_2d([(112.0, 193.5, 42.0)], 740, 880)[0],
        "p05": _proj_2d([(45.0, 193.5, 62.0)], 740, 880)[0],
    }
    for s_obj in sec_copies + [cutter_panel, cutter_sup, cutter_mod]:
        bpy.data.objects.remove(s_obj, do_unlink=True)

    # View 6B: Close-up 3/4 ISO of top-jamb SG90 mechanism (open 35 deg so horn & fork & stops are crystal clear!)
    blr.set_visibility(sec_targets, True)
    _set_door_angle(30.0)
    _render("_raw_06_servo_closeup_iso.png", 600, 880, (148.0, 295.0, 165.0), (77.0, 202.0, 96.0), 110.0)
    _set_door_angle(0.0)

    # View 7 thumbnails: skip if already rendered cleanly
    blr.set_visibility(all_scene, False)
    blr.setup_render_engine(240, 180, samples=10)
    for pid, meta in sorted(metas.items()):
        th_out = thumb_dir / f"{pid}.png"
        if th_out.exists() and th_out.stat().st_size > 1500:
            continue
        tmp = bpy.data.objects.new(f"Th_{pid}", raw_meshes[pid])
        bpy.context.scene.collection.objects.link(tmp)
        bx, by, bz = [float(v) for v in meta["print_bbox_mm"]]
        m = blr.mat_translate(-bx / 2.0, -by / 2.0, -bz / 2.0)
        if meta["kind"] == "panel" and meta["plane"] in ("XZ", "YZ"):
            m = blr.mat_rot_axis((1.0, 0.0, 0.0), 62.0) @ m
        tmp.matrix_world = Matrix.Scale(blr.MM_TO_M, 4) @ m
        blr.set_obj_material(tmp, _mat_for_part(pid, meta))
        bmin, bmax = blr.world_bbox_of_objects_mm([tmp])
        center = (bmin + bmax) * 0.5
        diag = max((bmax - bmin).length, 10.0)
        eye = center + Vector((0.75, -0.92, 0.72)).normalized() * (diag * 2.4)
        blr.aim_camera(cam, tuple(eye), tuple(center), ortho=True, ortho_scale_mm=diag * 1.15)
        bpy.context.view_layer.update()
        corners = [Vector((x, y, z)) * blr.MM_TO_M for x in (bmin.x, bmax.x) for y in (bmin.y, bmax.y) for z in (bmin.z, bmax.z)]
        cinv = cam.matrix_world.inverted()
        cpts = [cinv @ c for c in corners]
        span_x = max(p.x for p in cpts) - min(p.x for p in cpts)
        span_y = max(p.y for p in cpts) - min(p.y for p in cpts)
        cam.data.ortho_scale = max(span_x, span_y * (240.0 / 180.0)) * 1.16
        bpy.context.scene.render.filepath = str(thumb_dir / f"{pid}.png")
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(tmp, do_unlink=True)

    (raw_dir / "projections.json").write_text(json.dumps(proj_meta, indent=2), encoding="utf-8")
    print(f"BLENDER MODE DONE in {time.time() - t0:.1f}s (44 thumbs + 7 raw views)", flush=True)
    return 0


# ===========================================================================
# MODE 2: PYTHON PIL + MATPLOTLIB ANNOTATED COMPOSER (8 PNGs <= 1500 px)
# ===========================================================================
def run_compose_mode(out_dir: pathlib.Path) -> int:
    from PIL import Image, ImageDraw, ImageFont
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    import numpy as np
    import trimesh

    t0 = time.time()
    raw_dir = out_dir / "_render_raw"
    thumb_dir = raw_dir / "thumbs"
    renders_dir = out_dir / "renders"
    reports_dir = out_dir / "reports"
    meta_dir = out_dir / "build_meta"
    renders_dir.mkdir(parents=True, exist_ok=True)

    proj = json.loads((raw_dir / "projections.json").read_text(encoding="utf-8"))
    metas = _load_metas(meta_dir)
    pm = json.loads((reports_dir / "plates_manifest.json").read_text(encoding="utf-8"))
    sr = json.loads((reports_dir / "slice_report.json").read_text(encoding="utf-8"))
    ar = json.loads((reports_dir / "assembly_report.json").read_text(encoding="utf-8"))

    def font(sz: int, bold: bool = False):
        cands = [
            f"C:/Windows/Fonts/segoeui{'b' if bold else ''}.ttf",
            f"C:/Windows/Fonts/arial{'bd' if bold else ''}.ttf",
        ]
        for c in cands:
            if pathlib.Path(c).exists():
                return ImageFont.truetype(c, sz)
        return ImageFont.load_default()

    def load_on_white(path: pathlib.Path) -> Image.Image:
        im = Image.open(path).convert("RGBA")
        bg = Image.new("RGBA", im.size, (248, 250, 252, 255))
        return Image.alpha_composite(bg, im).convert("RGB")

    def banner(im: Image.Image, title: str, sub: str) -> Image.Image:
        W, H = im.size
        BH = 76
        canvas = Image.new("RGB", (W, H + BH), (248, 250, 252))
        canvas.paste(im, (0, BH))
        d = ImageDraw.Draw(canvas)
        d.rectangle([(0, 0), (W, BH)], fill=(15, 34, 58))
        d.rectangle([(0, BH - 4), (W, BH)], fill=(30, 158, 148))
        d.text((22, 10), title, fill=(255, 255, 255), font=font(22, True))
        d.text((22, 44), sub, fill=(198, 224, 245), font=font(14, False))
        return canvas

    def callout(d: ImageDraw.ImageDraw, ax: float, ay: float, lx: float, ly: float, text: str, col: tuple[int, int, int] = (15, 58, 102), fsz: int = 14) -> None:
        f = font(fsz, True)
        tb = d.textbbox((0, 0), text, font=f)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        px, py = 8, 5
        rect = [lx, ly, lx + tw + 2 * px, ly + th + 2 * py]
        cx, cy = (rect[0] + rect[2]) / 2.0, (rect[1] + rect[3]) / 2.0
        ex = rect[0] if ax < rect[0] else (rect[2] if ax > rect[2] else cx)
        ey = rect[1] if ay < rect[1] else (rect[3] if ay > rect[3] else cy)
        d.line([(ax, ay), (ex, ey)], fill=(255, 255, 255), width=5)
        d.line([(ax, ay), (ex, ey)], fill=col, width=2)
        d.ellipse([(ax - 5, ay - 5), (ax + 5, ay + 5)], fill=col, outline=(255, 255, 255), width=2)
        d.rounded_rectangle(rect, radius=6, fill=(255, 255, 255), outline=col, width=2)
        d.text((lx + px, ly + py - 1), text, fill=(16, 28, 44), font=f)

    def dashed_poly(d: ImageDraw.ImageDraw, pts: list[list[float]], col: tuple[int, int, int], width: int = 3, dash: float = 12.0, closed: bool = True, y_off: float = 0.0) -> None:
        n = len(pts)
        segs = [(pts[i], pts[(i + 1) % n]) for i in range(n if closed else n - 1)]
        for p0, p1 in segs:
            x0, y0 = p0[0], p0[1] + y_off
            x1, y1 = p1[0], p1[1] + y_off
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 1.0:
                continue
            steps = max(1, int(L / (dash * 1.6)))
            for k in range(steps):
                t0 = (k * dash * 1.6) / L
                t1 = min(1.0, (k * dash * 1.6 + dash) / L)
                d.line([(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0), (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)], fill=col, width=width)

    n_plates = pm["achieved_plate_count"]
    tot_g = sr["totals"]["total_filament_g"]
    tot_t = sr["totals"]["total_print_time_str"]
    door_gap = ar["door_swept_volume_check"]["door_to_back_wall_gap_mm"]
    tq_x = ar["door_swept_volume_check"]["torque_margin"]["worst_case_safety_margin_x"]

    # 1. 01_iso_overall.png
    im1 = banner(
        load_on_white(raw_dir / "_raw_01_iso_overall.png"),
        "DEMO SMALL23 - PHỐI CẢNH TỔNG THỂ (NHÀ THU NHỎ ĐẶC + ĐẾ KỸ THUẬT GIỮ NGUYÊN)",
        f"44 loại / 74 bản thể / {n_plates} bàn 220x220 mm | 0 lỗ tổ ong (tấm đặc 3.0 mm) | Cửa SG90 hoạt động (dự trữ mô-men {tq_x}x)",
    )
    d1 = ImageDraw.Draw(im1)
    p1 = proj["iso_overall"]
    callout(d1, p1["tech_bay"][0], p1["tech_bay"][1] + 76, 40, 680, "Đế kỹ thuật GIỮ NGUYÊN 406x182 (Hub PCB 100x80 + 2 Relay + PAM8403 + Loa)", (16, 78, 139))
    callout(d1, p1["garden"][0], p1["garden"][1] + 76, 910, 740, "Bể nước + Bơm 5V + Chậu đất YL-69 GIỮ NGUYÊN", (20, 115, 78))
    callout(d1, p1["door_sg90"][0], p1["door_sg90"][1] + 76, 40, 115, "Cụm cửa Servo SG90 đồng trục (77, 201.5) GIỮ NGUYÊN 1:1", (190, 62, 12))
    callout(d1, p1["house_wall"][0], p1["house_wall"][1] + 76, 860, 115, "Nhà thu nhỏ 326x120x135 mm - Tường đặc 3.0 mm, 0 lỗ tổ ong", (15, 92, 118))
    im1.save(renders_dir / "01_iso_overall.png", optimize=True)

    # 2. 02_iso_rear_interior.png
    im2 = banner(
        load_on_white(raw_dir / "_raw_02_iso_rear_interior.png"),
        "GÓC NHÌN SAU & BÊN TRONG 2 PHÒNG THU GỌN (ĐẶC 3.0 mm, KHÔNG LỖ TỔ ONG)",
        "Phòng khách 190x120 mm + Phòng ngủ 136x120 mm | Vách giữa P06 lắp 2x LED 5mm (Z=116) + DHT11 (u=88, Z=78)",
    )
    d2 = ImageDraw.Draw(im2)
    p2 = proj["iso_rear"]
    callout(d2, p2["led_lr"][0], p2["led_lr"][1] + 76, 900, 115, "LED 5mm Phòng khách (D0, P06 Z=116)", (180, 110, 10))
    callout(d2, p2["led_br"][0], p2["led_br"][1] + 76, 900, 165, "LED 5mm Phòng ngủ (D4, P06 Z=116)", (180, 90, 10))
    callout(d2, p2["dht11"][0], p2["dht11"][1] + 76, 40, 130, "Cảm biến DHT11 + ô gió 12.5x16 (P06 u=88, Z=78, thông thoáng 2 mặt)", (14, 102, 155))
    callout(d2, p2["bed_win"][0], p2["bed_win"][1] + 76, 40, 740, "Cửa sổ phòng ngủ thu gọn 82x54 mm trên tường sau P02 đặc 3.0 mm", (22, 68, 122))
    im2.save(renders_dir / "02_iso_rear_interior.png", optimize=True)

    # 3. 03_top_footprint_compare.png (EXACT OLD vs NEW OVERLAY!)
    im3 = banner(
        load_on_white(raw_dir / "_raw_03_top_raw.png"),
        "SO SÁNH MẶT SÀN CŨ (ĐỎ ĐỨT) VS MỚI (XANH ĐẶC) - NHÌN TỪ TRÊN",
        f"Sàn nhà P01B: 406x216 -> 346x146 (-42.4%) | Nhà: 386x190 -> 326x120 (-46.7% diện tích, -51.0% thể tích) | Bàn in: 16 -> {n_plates} bàn 220x220",
    )
    d3 = ImageDraw.Draw(im3)
    tp = proj["top"]
    YO = 76.0
    # Draw OLD footprint (406 x 390) and OLD house (386 x 190) in dashed red
    dashed_poly(d3, tp["old_base"], (215, 38, 38), width=4, dash=12.0, closed=True, y_off=YO)
    dashed_poly(d3, tp["old_house"], (225, 110, 40), width=2, dash=8.0, closed=True, y_off=YO)
    # Draw NEW house & stepped P01B outlines in crisp blue/teal
    nb = tp["new_p01b"]
    for i in range(4):
        p_a, p_b = nb[i], nb[(i + 1) % 4]
        d3.line([(p_a[0], p_a[1] + YO), (p_b[0], p_b[1] + YO)], fill=(12, 112, 165), width=3)
    # Draw Door 0->92 deg swing arc in emerald green
    arc_pts = [(pt[0], pt[1] + YO) for pt in tp["door_arc"]]
    piv = (tp["door_pivot"][0], tp["door_pivot"][1] + YO)
    d3.line([piv] + arc_pts + [piv], fill=(16, 152, 86), width=3)
    # Dimension labels on top view
    ob = tp["old_base"]
    callout(d3, ob[2][0], ob[2][1] + YO, 880, 95, "MẶT SÀN CŨ: 406 x 390 mm (158,340 mm² | 9 mảnh sàn)", (205, 32, 32), 14)
    callout(d3, nb[2][0], nb[2][1] + YO, 930, 230, "SÀN NHÀ MỚI P01B: 346 x 146 mm (-42.4% | 2 mảnh)", (12, 112, 165), 14)
    na = tp["new_p01a"]
    callout(d3, na[1][0], (na[1][1] + na[2][1]) / 2 + YO, 920, 900, "ĐẾ KỸ THUẬT P01A: GIỮ 406 x 182 mm (2 mảnh)", (20, 75, 130), 14)
    callout(d3, arc_pts[-1][0], arc_pts[-1][1], 24, 150, f"Cung mở cửa SG90 0°->92° (dư {door_gap} mm tới tường P02)", (14, 138, 76), 14)
    # Summary info box bottom-left (cleanly in left white margin!)
    d3.rounded_rectangle([(20, 680), (370, 948)], radius=8, fill=(255, 255, 255), outline=(15, 45, 82), width=2)
    lines3 = [
        ("TÓM TẮT THU NHỎ (DEMO SMALL23)", True, (15, 45, 82)),
        ("• Mặt sàn tổng: 406x390 -> Chữ L (~121,100 mm², -23.5%)", False, (25, 38, 52)),
        ("• Bao nhà: 386x190x147 -> 326x120x135 mm (-46.7% S)", False, (25, 38, 52)),
        ("• Mảnh sàn P01A+P01B: 9 mảnh -> 4 mảnh (2+2)", False, (25, 38, 52)),
        ("• Tổng chi tiết: 51 loại/83 bản thể -> 44 loại/74 bản thể", False, (25, 38, 52)),
        (f"• Bàn in: 16 bàn (180x200) -> {n_plates} bàn (220x220)", False, (12, 112, 82)),
        (f"• Nhựa / Thời gian (đặc): {tot_g} g | {tot_t}", False, (25, 38, 52)),
        ("• Lỗ tổ ong: 288 -> 0 (tấm đặc phẳng 3.0 mm)", False, (180, 52, 12)),
    ]
    yy = 694
    for txt, is_b, col in lines3:
        d3.text((36, yy), txt, fill=col, font=font(12 if not is_b else 13, is_b))
        yy += 27
    im3.save(renders_dir / "03_top_footprint_compare.png", optimize=True)

    # 4. 04_front_door_closed_0deg.png
    im4 = banner(
        load_on_white(raw_dir / "_raw_04_front_closed_0deg.png"),
        "NHÌN TRƯỚC MẶT TIỀN - TRẠNG THÁI CỬA CHÍNH ĐÓNG 0°",
        "P05 Piece 1 (207x138) liền khối cổng cửa + KY-037 + trụ giữa Buzzer | P08 cánh đặc 56x100x3 mm (khe hở 2.0 mm)",
    )
    d4 = ImageDraw.Draw(im4)
    p4 = proj["front_closed"]
    callout(d4, p4["sg90"][0], p4["sg90"][1] + 76, 40, 120, "Kệ P07 + Servo SG90 + Ngàm SUP11 (Z=108.5..129.9)", (190, 62, 12))
    callout(d4, p4["door"][0], p4["door"][1] + 76, 40, 680, "Cánh cửa P08 ĐÓNG 0° (56x100x3 đặc, khe hở 2.0 mm)", (155, 92, 16))
    callout(d4, p4["ky037"][0], p4["ky037"][1] + 76, 920, 680, "Cảm biến âm thanh KY-037 (SUP13) giữ nguyên vị trí", (165, 28, 36))
    callout(d4, p4["buzzer"][0], p4["buzzer"][1] + 76, 920, 120, "Còi Buzzer TMB12A05 (SUP18, Z=118) trong khuyết P06", (22, 68, 122))
    im4.save(renders_dir / "04_front_door_closed_0deg.png", optimize=True)

    # 5. 05_front_door_open_90deg.png
    im5 = banner(
        load_on_white(raw_dir / "_raw_05_front_open_90deg.png"),
        "NHÌN TRƯỚC CHẾCH CAO - TRẠNG THÁI CỬA MỞ 90° VÀO PHÒNG KHÁCH",
        f"Kiểm quét BRep 0° -> 92° (48 góc) + cữ đóng -2°: 0.0000 mm³ va chạm | Dư {door_gap} mm tới tường sau P02",
    )
    d5 = ImageDraw.Draw(im5)
    p5 = proj["front_open"]
    arc5 = [(pt[0], pt[1] + 76.0) for pt in p5["door_arc"]]
    piv5 = (p5["door_pivot"][0], p5["door_pivot"][1] + 76.0)
    d5.line([piv5] + arc5 + [piv5], fill=(16, 158, 86), width=4)
    tip90 = (p5["door_tip_90"][0], p5["door_tip_90"][1] + 76.0)
    p02_i = (p5["p02_inner"][0], p5["p02_inner"][1] + 76.0)
    d5.line([tip90, p02_i], fill=(210, 48, 32), width=3)
    callout(d5, arc5[len(arc5)//2][0], arc5[len(arc5)//2][1], 40, 680, "Quỹ đạo quét cánh cửa 0° -> 92° (0 va chạm)", (14, 138, 76))
    callout(d5, (tip90[0] + p02_i[0]) / 2, (tip90[1] + p02_i[1]) / 2, 860, 120, f"Khoảng hở sau cửa mở 90° -> P02: {door_gap} mm", (198, 42, 28))
    callout(d5, p5["sg90"][0], p5["sg90"][1] + 76, 40, 120, "Trục đồng tâm SG90 + Bản lề SUP10 (X=77, Y=201.5)", (185, 62, 12))
    im5.save(renders_dir / "05_front_door_open_90deg.png", optimize=True)

    # 6. 06_servo_door_section_closeup.png (Left: 45-deg hatched section Y=201.5 | Right: 3/4 closeup + -2/+92 stops)
    sec_im = load_on_white(raw_dir / "_raw_06_servo_section.png")   # 740x880
    cls_im = load_on_white(raw_dir / "_raw_06_servo_closeup_iso.png")  # 600x880
    combo6 = Image.new("RGB", (1400, 910), (248, 250, 252))
    combo6.paste(sec_im, (20, 15))
    combo6.paste(cls_im, (780, 15))
    im6 = banner(
        combo6,
        "CẬN CẢNH & MẶT CẮT ĐỨNG CƠ CẤU CỬA SERVO SG90 (ĐỒNG TRỤC X=77.0, Y=201.5)",
        f"Giữ 1:1 không scale đều: P05 + P07 + SG90 + SUP11 + 2x SUP10 (10A/10B) + SUP10B + P08 đặc | Cữ -2° / +92° | Mô-men {tq_x}x",
    )
    d6 = ImageDraw.Draw(im6)
    OX, OY = 20.0, 91.0
    d6.rectangle([(18, 89), (762, 972)], outline=(180, 194, 210), width=2)
    d6.rectangle([(778, 89), (1382, 972)], outline=(180, 194, 210), width=2)
    ps = proj["servo_section"]
    # Draw dashed coaxial centerline X=77.0, Y=201.5
    dashed_poly(d6, [[ps["axis_bot"][0] + OX, ps["axis_bot"][1] + OY], [ps["axis_top"][0] + OX, ps["axis_top"][1] + OY]], (215, 32, 32), width=2, dash=8.0, closed=False)
    callout(d6, ps["sg90"][0] + OX, ps["sg90"][1] + OY, 35, 110, "SG90 lật ngược (hốc 23.3x12.7)", (16, 78, 158), 13)
    callout(d6, ps["sup11"][0] + OX, ps["sup11"][1] + OY, 470, 110, "Ngàm SUP11 khóa tai SG90", (190, 62, 12), 13)
    callout(d6, ps["p07"][0] + OX, ps["p07"][1] + OY, 470, 160, "Kệ P07 (cữ -2° & trụ +92°)", (190, 62, 12), 13)
    callout(d6, ps["sup10b"][0] + OX, ps["sup10b"][1] + OY, 35, 220, "SUP10B rãnh chữ U 4.9mm ôm tay đòn", (190, 62, 12), 13)
    callout(d6, ps["hinge_top"][0] + OX, ps["hinge_top"][1] + OY, 470, 340, "Bản lề trên SUP10 (10A/10B, khe 0.3mm)", (14, 108, 145), 13)
    callout(d6, ps["p08"][0] + OX, ps["p08"][1] + OY, 35, 560, "Cánh cửa P08 ĐẶC 3.0mm", (155, 92, 16), 13)
    callout(d6, ps["hinge_bot"][0] + OX, ps["hinge_bot"][1] + OY, 470, 720, "Bản lề dưới SUP10 (Z=18mm)", (14, 108, 145), 13)
    d6.text((32, 940), "Mặt cắt đứng Y = 201.5 mm (gạch chéo 45°, trục đỏ X=77.0)", fill=(25, 42, 65), font=font(13, True))
    d6.text((792, 940), "Cận cảnh 3/4 cửa mở 30°: tay đòn trắng lồng rãnh U SUP10B", fill=(25, 42, 65), font=font(13, True))
    im6.save(renders_dir / "06_servo_door_section_closeup.png", optimize=True)

    # 7. 07_parts_grid_overview.png (8x6 grid of all 44 real parts, <= 1500 px)
    pids_sorted = sorted(metas.keys())
    cols, rows_g = 8, math.ceil(len(pids_sorted) / 8)
    cw, ch = 180, 152
    GW, GH = cols * cw + 32, rows_g * ch + 96
    im7 = Image.new("RGB", (GW, GH), (248, 250, 252))
    d7 = ImageDraw.Draw(im7)
    d7.rectangle([(0, 0), (GW, 72)], fill=(15, 34, 58))
    d7.rectangle([(0, 68), (GW, 72)], fill=(30, 158, 148))
    d7.text((18, 10), f"LƯỚI TOÀN BỘ {len(pids_sorted)} CHI TIẾT MỚI (DEMO SMALL23 - KHỐI ĐẶC 3.0 mm, VỪA BÀN 220x220)", fill=(255, 255, 255), font=font(20, True))
    d7.text((18, 42), "Trắng/Xanh ngọc: Nhà thu nhỏ đặc | Xanh nhạt/Xanh lá: Đế kỹ thuật & Vườn giữ nguyên | Cam/Vàng: Cụm cửa SG90 | Xanh đậm: Kẹp/Ngàm", fill=(198, 224, 245), font=font(13, False))
    for idx, pid in enumerate(pids_sorted):
        r, c = divmod(idx, cols)
        x0, y0 = 16 + c * cw, 82 + r * ch
        meta = metas[pid]
        src = meta.get("source_panel_id", pid)
        border = (14, 132, 118) if src in SHRUNK_HOUSE_PIDS else ((204, 82, 16) if src in SG90_DOOR_PIDS else (165, 180, 198))
        d7.rounded_rectangle([(x0 + 3, y0 + 3), (x0 + cw - 4, y0 + ch - 4)], radius=6, fill=(255, 255, 255), outline=border, width=2)
        th_p = thumb_dir / f"{pid}.png"
        if th_p.exists():
            th = load_on_white(th_p).resize((156, 104), Image.Resampling.LANCZOS)
            im7.paste(th, (x0 + 12, y0 + 7))
        short_lbl = pid.replace("_BASE_TECH", "").replace("_BASE_HOUSE", "").replace("_WALL_", "_").replace("_piece", " p")
        if len(short_lbl) > 21:
            short_lbl = short_lbl[:20] + "."
        bb = meta["print_bbox_mm"]
        qty = int(meta.get("qty", 1))
        d7.text((x0 + 9, y0 + 114), f"{short_lbl} (x{qty})", fill=(15, 28, 46), font=font(11, True))
        d7.text((x0 + 9, y0 + 130), f"{bb[0]:.0f}x{bb[1]:.0f}x{bb[2]:.1f} mm", fill=(74, 88, 108), font=font(10, False))
    im7.save(renders_dir / "07_parts_grid_overview.png", optimize=True)

    # 8. 08_plates_220x220_overview.png (real true-shape projected STL footprints on 220x220 beds!)
    import nest_plates as np_mod
    from matplotlib.collections import PolyCollection

    plates = pm["plates"]
    slice_by_id = {p["plate_id"]: p for p in sr["plates"]}
    ncols = 4
    nrows = math.ceil(len(plates) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(14.4, 3.35 * nrows + 0.9), dpi=100)
    axes_flat = np.array(axes).reshape(-1)
    grp_cols = {"base": "#5B9BD5", "walls": "#2A9D8F", "garden": "#6ABF8B", "tech": "#4E79A7", "mounts": "#E76F51"}
    parts_dir = out_dir / "parts"
    mesh_cache: dict[str, trimesh.Trimesh] = {}

    for idx, ax in enumerate(axes_flat):
        if idx >= len(plates):
            ax.axis("off")
            continue
        pl = plates[idx]
        sinfo = slice_by_id.get(pl["plate_id"], {})
        gm = sinfo.get("gcode_metrics", {})
        ax.set_xlim(0, 220)
        ax.set_ylim(0, 220)
        ax.set_aspect("equal")
        ax.add_patch(Rectangle((0, 0), 220, 220, facecolor="#F8FAFC", edgecolor="#1E293B", linewidth=1.4))
        ax.add_patch(Rectangle((5, 5), 210, 210, facecolor="none", edgecolor="#94A3B8", linestyle="--", linewidth=0.9))
        for it in pl["items"]:
            pid = it["part_id"]
            if pid not in mesh_cache:
                mesh_cache[pid] = trimesh.load(str(parts_dir / f"{pid}.stl"), force="mesh")
            m = mesh_cache[pid].copy()
            m.apply_translation(-m.bounds[0])
            if it["rotated_90"]:
                m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2.0, [0, 0, 1]))
                m.apply_translation([it["w_mm"], 0.0, 0.0])
            m.apply_translation([it["x_mm"], it["y_mm"], 0.0])
            up = m.face_normals[:, 2] > 0.3
            tris_2d = m.vertices[m.faces[up]][:, :, :2]
            col = grp_cols.get(it["group"], "#64748B")
            if len(tris_2d) > 0:
                pc = PolyCollection(tris_2d, facecolors=col, edgecolors="none", alpha=0.88, antialiased=False)
                ax.add_collection(pc)
            tag = pid.split("_")[0]
            if it["w_mm"] >= 24 and it["h_mm"] >= 16:
                cx = float(m.centroid[0])
                cy = float(m.centroid[1])
                ax.text(cx, cy, tag, ha="center", va="center", fontsize=6.5, fontweight="bold", color="#FFFFFF",
                        bbox=dict(boxstyle="round,pad=0.12", fc="#0F172A", ec="none", alpha=0.55))
        ax.set_title(
            f"{pl['plate_id']} ({pl['part_count']} pcs)\n{gm.get('filament_g', 0):.1f} g | {gm.get('estimated_time_str', '?')}",
            fontsize=8.5, fontweight="bold", color="#0F223A", pad=4,
        )
        ax.set_xticks([0, 110, 220])
        ax.set_yticks([0, 110, 220])
        ax.tick_params(labelsize=6.5)
    fig.suptitle(
        f"TỔNG QUAN {len(plates)} BÀN IN 220x220 mm (DEMO SMALL23 KHỐI ĐẶC) - {tot_g} g PLA | {tot_t} | 0% SUPPORT",
        fontsize=12.5, fontweight="bold", color="#0F223A", y=0.985,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.955])
    out8 = renders_dir / "08_plates_220x220_overview.png"
    fig.savefig(str(out8), dpi=100)
    plt.close(fig)
    # Clamp max dimension <= 1500 px just in case
    for png in sorted(renders_dir.glob("*.png")):
        im_chk = Image.open(png)
        if max(im_chk.size) > 1500:
            ratio = 1500.0 / max(im_chk.size)
            im_chk = im_chk.resize((int(im_chk.size[0] * ratio), int(im_chk.size[1] * ratio)), Image.Resampling.LANCZOS)
            im_chk.save(png, optimize=True)
        print(f"[FINAL PNG] {png.name}: {im_chk.size[0]}x{im_chk.size[1]} ({png.stat().st_size // 1024} KB)", flush=True)

    print(f"COMPOSE MODE DONE in {time.time() - t0:.1f}s (8/8 PNGs ready)", flush=True)
    return 0


def main() -> int:
    args = parse_args()
    out_dir = sds.assert_safe_demo_out_dir(pathlib.Path(args.out_dir))
    if args.mode == "blender":
        return run_blender_mode(out_dir)
    return run_compose_mode(out_dir)


if __name__ == "__main__" or any(pathlib.Path(a).stem == __name__ for a in sys.argv):
    rc = main()
    if rc != 0:
        raise SystemExit(rc)
