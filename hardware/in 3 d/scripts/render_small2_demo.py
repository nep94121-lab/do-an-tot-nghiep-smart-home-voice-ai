"""Publication-grade Blender 5.2 + Python/PIL/Matplotlib Renderer for SMALL24 Demo 2.

Two modes:
  1) --mode blender (via Blender 5.2 headless): renders raw 3D views (ISO, top, packed tech base close-up,
     front door 0 deg & 90 deg, 45-deg hatched SG90 section at Y=120.5 + 3/4 close-up, and 34 part thumbs).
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

import small2_demo_spec as s2


HOUSE_PIDS = {
    "P01B_BASE_HOUSE", "P02_WALL_BACK", "P03_WALL_LEFT",
    "P04_WALL_RIGHT", "P05_WALL_FRONT", "P06_WALL_MID",
}
SG90_DOOR_PIDS = {
    "P07_SERVO_SHELF", "P08_DOOR_LEAF",
    "SUP10_DOOR_MORTISE_HINGE", "SUP10B_DOOR_HORN_COUPLER", "SUP11_SG90_SNAP_SADDLE",
}
NEW_PACKED_MOUNT_PIDS = {
    "SUP07_DUAL_RELAY_CADDY", "SUP14B_LM393_BASE_TRAY",
    "SUP15B_PUMP_CRADLE", "SUP19_SOIL_PROBE_CLIP",
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    ap = argparse.ArgumentParser(description="Render SMALL24 Demo 2 review images")
    ap.add_argument("--mode", choices=("blender", "compose"), required=True)
    ap.add_argument("--out-dir", type=str, default=str(s2.DEFAULT_DEMO2_OUT_DIR))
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
    D = s2.DEMO2_DIMS
    px_piv, py_piv = D["DOOR_PIVOT_X"], D["DOOR_PIVOT_Y"]  # (73.0, 120.5)

    parts_dir = out_dir / "parts"
    meta_dir = out_dir / "build_meta"
    raw_dir = out_dir / "_render_raw"
    thumb_dir = raw_dir / "thumbs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    metas = _load_metas(meta_dir)
    blr.clear_scene()
    blr.setup_studio_lights()
    cam = blr.create_camera("Demo2Cam")
    blr.setup_render_engine(1400, 920, samples=16)

    mat_tech_base = blr.make_material("Mat_S24_TechBase", (0.76, 0.84, 0.92), roughness=0.46, ao_strength=0.45)
    mat_house_solid = blr.make_material("Mat_S24_HouseSolid", (0.88, 0.92, 0.96), roughness=0.38, ao_strength=0.42)
    mat_house_floor = blr.make_material("Mat_S24_HouseFloor", (0.72, 0.87, 0.84), roughness=0.44, ao_strength=0.44)
    mat_door_leaf = blr.make_material("Mat_S24_DoorLeaf", (0.93, 0.76, 0.48), roughness=0.38, ao_strength=0.40)
    mat_servo_mech = blr.make_material("Mat_S24_ServoMech", (0.90, 0.36, 0.08), roughness=0.36, ao_strength=0.40)
    mat_support = blr.make_material("Mat_S24_Support", (0.20, 0.50, 0.82), roughness=0.42, ao_strength=0.42)
    mat_new_mount = blr.make_material("Mat_S24_NewMount", (0.14, 0.62, 0.68), roughness=0.40, ao_strength=0.42)
    mat_hatch_panel = blr.make_hatch_material("Mat_S24_HatchP", (0.82, 0.89, 0.99), (0.08, 0.22, 0.58), pitch_m=0.0026)
    mat_hatch_sup = blr.make_hatch_material("Mat_S24_HatchS", (0.99, 0.86, 0.76), (0.68, 0.20, 0.02), pitch_m=0.0024)
    mat_hatch_mod = blr.make_hatch_material("Mat_S24_HatchM", (0.80, 0.94, 0.99), (0.05, 0.26, 0.64), pitch_m=0.0024)

    def _mat_for_part(pid: str, meta: dict[str, Any]):
        src = meta.get("source_panel_id", pid)
        if src == "P08_DOOR_LEAF":
            return mat_door_leaf
        if src in SG90_DOOR_PIDS:
            return mat_servo_mech
        if src == "P01B_BASE_HOUSE":
            return mat_house_floor
        if src in HOUSE_PIDS:
            return mat_house_solid
        if pid in NEW_PACKED_MOUNT_PIDS:
            return mat_new_mount
        if meta["kind"] == "panel":
            return mat_tech_base
        return mat_support

    def _compose_demo2_support_mat_mm(meta: dict[str, Any], pl: dict[str, Any]) -> Matrix:
        cat = meta["category"]
        bx, by, _bz = [float(v) for v in meta["print_bbox_mm"]]
        x, y, z = float(pl["x"]), float(pl["y"]), float(pl["z"])
        rot_z = float(pl.get("rot_z", 0.0))
        if cat in ("dual_relay_caddy", "lm393_base_tray", "pump_cradle", "soil_probe_clip"):
            m = blr.mat_translate(-bx / 2.0, -by / 2.0, 0.0)
            if abs(rot_z) > 1e-6:
                m = blr.mat_rot_axis((0.0, 0.0, 1.0), rot_z) @ m
            return blr.mat_translate(x, y, z) @ m
        if cat == "door_horn_coupler":
            off = meta.get("world_origin_offset", [78.5, 111.0, 94.0])
            return blr.mat_translate(float(off[0]), float(off[1]), float(off[2]))
        if cat == "sg90_saddle":
            anc = meta.get("world_origin_anchor", [44.5, 130.8, 117.1])
            return blr.mat_translate(float(anc[0]), float(anc[1]), float(anc[2])) @ blr.mat_rot_axis((1.0, 0.0, 0.0), 180.0)
        return blr.compose_support_matrix_mm(meta, pl)

    # 1. Import all 34 real STLs and place in exact Demo 2 world coordinates
    raw_meshes: dict[str, bpy.types.Mesh] = {}
    sup10_meshes: tuple[bpy.types.Mesh, bpy.types.Mesh] | None = None
    all_printed: list[bpy.types.Object] = []
    moving_objs: list[bpy.types.Object] = []
    base_mats: dict[bpy.types.Object, Matrix] = {}
    obj_by_src: dict[str, list[bpy.types.Object]] = {}

    for pid, meta in sorted(metas.items()):
        mesh = blr.import_stl_mesh(parts_dir / f"{pid}.stl", pid)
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
                    px_w, py_w, pz_w = float(pl["x"]), float(pl["y"]), float(pl["z"])
                    for sub, smesh in (("LeafA", sup10_meshes[0]), ("LeafB", sup10_meshes[1])):
                        if sub == "LeafA":
                            m_mm = blr.mat_translate(px_w, py_w, pz_w) @ blr.mat_translate(-7.5, -3.0, -3.0)
                        else:
                            m_mm = blr.mat_translate(px_w, py_w, pz_w) @ blr.mat_rot_axis((0.0, 1.0, 0.0), 180.0) @ blr.mat_translate(-24.0, -3.0, -3.0)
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
                    m_mm = _compose_demo2_support_mat_mm(meta, pl)
                    obj = bpy.data.objects.new(f"{pid}#{idx}", raw_meshes[pid])
                    bpy.context.scene.collection.objects.link(obj)
                    obj.matrix_world = Matrix.Scale(blr.MM_TO_M, 4) @ m_mm
                    blr.set_obj_material(obj, mat)
                    all_printed.append(obj)
                    base_mats[obj] = obj.matrix_world.copy()
                    obj_by_src.setdefault(pid, []).append(obj)
                    if pid == "SUP10B_DOOR_HORN_COUPLER":
                        moving_objs.append(obj)

    # 2. Build real electronic modules and position every module at exact Demo 2 coordinates
    modules = blr.build_electronics_objects()
    all_mods: list[bpy.types.Object] = []
    dx_door, dy_door = D["DOOR_SHIFT_X"], D["DOOR_SHIFT_Y"]
    mod_shifts_mm = {
        "HW_PCB": (D["PCB_X"] - 122.0, D["PCB_Y"] - 104.0, D["PCB_Z0"] - 19.0),
        "HW_NODEMCU": (D["PCB_X"] - 122.0, D["PCB_Y"] - 104.0, D["PCB_Z0"] - 19.0),
        "HW_RELAY1": (D["DUAL_RLY_X"] - 226.0, D["RLY1_Y"] - 136.0, 0.0),
        "HW_RELAY2": (D["DUAL_RLY_X"] - 226.0, D["RLY2_Y"] - 92.0, 0.0),
        "HW_PAM8403": (D["PAM_X"] - 224.0, D["PAM_Y"] - 52.0, 0.0),
        "HW_SPEAKER": (D["SPK_X"] - 223.0, (D["TY_F"] + 5.6) - 15.6, D["SPK_Z"] - 26.0),
        "HW_DC_JACK": (D["DC_X"] - 30.0, (D["TY_F"] + 9.5) - 19.5, D["DC_Z"] - 22.0),
        "HW_LED_PWR": (D["LED_PWR_X"] - 57.0, (D["TY_F"] + 1.5) - 12.0, D["LED_PWR_Z"] - 22.0),
        "HW_SG90": (dx_door, dy_door, 0.0),
        "HW_SG90_HORN": (dx_door, dy_door, 0.0),
        "HW_KY037": (dx_door, dy_door, 0.0),
        "HW_BUZZER": (dx_door, dy_door, D["BUZZER_Z"] - 126.0),
        "HW_LED_LR": (dx_door, (D["Y_F"] + D["LED_LR_U"]) - 232.0, D["LED_Z"] - 126.0),
        "HW_LED_BR": (dx_door, (D["Y_F"] + D["LED_BR_U"]) - 258.0, D["LED_Z"] - 126.0),
        "HW_DHT11": (dx_door, (D["Y_F"] + D["DHT11_U"]) - 286.0, (D["DHT11_Z"] + 4.0) - 92.0),
        "HW_SOIL_PROBE": (D["SOIL_X"] - 358.0, D["SOIL_Y"] - 89.0, 35.0 - 32.0),
    }

    # Replace HW_LM393 (now horizontal in SUP14B) & HW_PUMP (now horizontal along X in SUP15B with +X nozzle)
    for repl_id in ("HW_LM393", "HW_PUMP"):
        for old_o in modules.pop(repl_id, []):
            bpy.data.objects.remove(old_o, do_unlink=True)

    # Custom horizontal LM393 visual inside SUP14B
    mat_lm_pcb = blr.make_material("Mat_S24_LM393", (0.10, 0.34, 0.78), roughness=0.35)
    mat_lm_pot = blr.make_material("Mat_S24_LMPot", (0.08, 0.45, 0.88), roughness=0.30)
    mat_pump = blr.make_material("Mat_S24_Pump", (0.94, 0.96, 0.98), roughness=0.32)
    mat_tube = blr.make_material("Mat_S24_Tube", (0.58, 0.84, 0.94), roughness=0.25)

    def _add_box(name: str, cx: float, cy: float, cz: float, sx: float, sy: float, sz: float, mat) -> bpy.types.Object:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        o = bpy.context.active_object
        o.name = name
        o.scale = (sx * blr.MM_TO_M, sy * blr.MM_TO_M, sz * blr.MM_TO_M)
        o.location = (cx * blr.MM_TO_M, cy * blr.MM_TO_M, cz * blr.MM_TO_M)
        blr.set_obj_material(o, mat)
        return o

    def _add_cyl(name: str, cx: float, cy: float, cz: float, r: float, L: float, rot_euler: tuple[float, float, float], mat) -> bpy.types.Object:
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=r * blr.MM_TO_M, depth=L * blr.MM_TO_M)
        o = bpy.context.active_object
        o.name = name
        o.rotation_euler = rot_euler
        o.location = (cx * blr.MM_TO_M, cy * blr.MM_TO_M, cz * blr.MM_TO_M)
        blr.set_obj_material(o, mat)
        return o

    lm_objs = [
        _add_box("S24_LM393_PCB", D["LM393_X"], D["LM393_Y"], 4.8 + 0.8, 32.0, 14.0, 1.6, mat_lm_pcb),
        _add_box("S24_LM393_Pot", D["LM393_X"] - 4.0, D["LM393_Y"], 4.8 + 1.6 + 4.8, 9.5, 9.5, 9.6, mat_lm_pot),
    ]
    modules["HW_LM393"] = lm_objs

    pmp_x, pmp_y = D["PUMP_X"], D["PUMP_Y"]
    pump_objs = [
        _add_cyl("S24_Pump_Body", pmp_x, pmp_y, 16.8, 12.0, 44.0, (0.0, math.pi / 2.0, 0.0), mat_pump),
        _add_cyl("S24_Pump_TopNozzle", pmp_x + 12.0, pmp_y, 31.0, 3.8, 9.0, (0.0, 0.0, 0.0), mat_pump),
        _add_cyl("S24_Pump_OutTube", pmp_x + 28.0, pmp_y, 16.8, 4.0, 18.0, (0.0, math.pi / 2.0, 0.0), mat_tube),
    ]
    modules["HW_PUMP"] = pump_objs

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
        piv_m = Vector((px_piv, py_piv, 0.0)) * blr.MM_TO_M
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

    # View 1: Overall ISO 3/4 front-left (clean margin, shows flat bottom 0 feet + packed bay + compact house)
    _render("_raw_01_iso_overall.png", 1400, 900, (-230.0, -240.0, 230.0), (140.0, 112.0, 48.0), 430.0)
    proj_meta["iso_overall"] = {
        "pcb": _proj_2d([(D["PCB_X"], D["PCB_Y"], 22.0)], 1400, 900)[0],
        "relays": _proj_2d([(D["DUAL_RLY_X"], D["DUAL_RLY_Y"], 24.0)], 1400, 900)[0],
        "pump": _proj_2d([(D["PUMP_X"], D["PUMP_Y"], 26.0)], 1400, 900)[0],
        "door_sg90": _proj_2d([(px_piv, py_piv, 118.0)], 1400, 900)[0],
        "house_wall": _proj_2d([(230.0, D["Y_B"], 100.0)], 1400, 900)[0],
        "flat_base": _proj_2d([(12.0, 4.0, -2.0)], 1400, 900)[0],
    }

    # View 2: Exact Top-Down for Demo 1 (406x182 + 346x146) vs Demo 2 (280x217) overlay!
    # Center shifted so both Demo 1 (0..406, 0..320) and summary card fit comfortably!
    _render("_raw_02_top_compare.png", 1400, 900, (165.0, 162.0, 680.0), (165.0, 162.0, 0.0), 660.0)
    proj_meta["top"] = {
        "w": 1400, "h": 900,
        # Demo 1 L-shape footprint (aligned at front-left origin (0,0) for true size comparison!)
        "demo1_poly": _proj_2d([
            (0, 0, 0), (406, 0, 0), (406, 174, 0), (346, 174, 0),
            (346, 320, 0), (0, 320, 0),
        ], 1400, 900),
        "demo1_house": _proj_2d([(10, 192, 0), (336, 192, 0), (336, 312, 0), (10, 312, 0)], 1400, 900),
        "demo2_base": _proj_2d([(0, 0, 0), (280, 0, 0), (280, 217, 0), (0, 217, 0)], 1400, 900),
        "demo2_p01a": _proj_2d([(0, 0, 0), (280, 0, 0), (280, 103, 0), (0, 103, 0)], 1400, 900),
        "demo2_house": _proj_2d([(6, 111, 0), (274, 111, 0), (274, 211, 0), (6, 211, 0)], 1400, 900),
        "door_pivot": _proj_2d([(px_piv, py_piv, 0.0)], 1400, 900)[0],
        "door_arc": _proj_2d([
            (px_piv + 57.79 * math.cos(math.radians(a)), py_piv + 57.79 * math.sin(math.radians(a)), 2.0)
            for a in range(0, 93, 4)
        ], 1400, 900),
    }

    # View 3: Close-up of PACKED TECH BASE (Hub PCB + 2 relays side-by-side + pump holder + PAM8403 + LM393 + YL-69 + DC-022)
    _render("_raw_03_tech_closeup.png", 1400, 900, (142.0, -95.0, 220.0), (142.0, 56.0, 14.0), 335.0)
    proj_meta["tech_closeup"] = {
        "dc022": _proj_2d([(D["DC_X"], D["TY_F"] + 10.0, D["DC_Z"])], 1400, 900)[0],
        "pcb": _proj_2d([(D["PCB_X"], D["PCB_Y"], 24.0)], 1400, 900)[0],
        "relays": _proj_2d([(D["DUAL_RLY_X"], D["DUAL_RLY_Y"], 25.0)], 1400, 900)[0],
        "speaker": _proj_2d([(D["SPK_X"], D["TY_F"] + 4.0, D["SPK_Z"])], 1400, 900)[0],
        "pam8403": _proj_2d([(D["PAM_X"], D["PAM_Y"], 9.0)], 1400, 900)[0],
        "lm393": _proj_2d([(D["LM393_X"], D["LM393_Y"], 14.0)], 1400, 900)[0],
        "pump": _proj_2d([(D["PUMP_X"], D["PUMP_Y"], 24.0)], 1400, 900)[0],
        "soil": _proj_2d([(D["SOIL_X"], D["SOIL_Y"], 45.0)], 1400, 900)[0],
    }

    # View 4: Front view door CLOSED 0 deg
    _render("_raw_04_front_closed_0deg.png", 1400, 900, (140.0, -390.0, 98.0), (140.0, 105.0, 58.0), 350.0)
    proj_meta["front_closed"] = {
        "door": _proj_2d([(102.0, D["Y_F"], 52.0)], 1400, 900)[0],
        "sg90": _proj_2d([(px_piv - 5.5, py_piv, 118.0)], 1400, 900)[0],
        "ky037": _proj_2d([(164.0, D["Y_F"], 26.0)], 1400, 900)[0],
        "buzzer": _proj_2d([(D["X_M"], D["Y_F"], D["BUZZER_Z"])], 1400, 900)[0],
        "flat_bottom": _proj_2d([(24.0, 3.0, -3.0)], 1400, 900)[0],
    }

    # View 5: Front-elevated view door OPEN 90 deg
    _set_door_angle(90.0)
    _render("_raw_05_front_open_90deg.png", 1400, 900, (135.0, -180.0, 260.0), (135.0, 152.0, 58.0), 340.0)
    proj_meta["front_open"] = {
        "door_pivot": _proj_2d([(px_piv, py_piv, 2.5)], 1400, 900)[0],
        "door_arc": _proj_2d([
            (px_piv + 57.79 * math.cos(math.radians(a)), py_piv + 57.79 * math.sin(math.radians(a)), 2.5)
            for a in range(0, 93, 4)
        ], 1400, 900),
        "door_tip_90": _proj_2d([(px_piv + 9.5, py_piv + 57.3, 2.5)], 1400, 900)[0],
        "p02_inner": _proj_2d([(px_piv + 9.5, D["Y_B"] - 3.0, 2.5)], 1400, 900)[0],
        "sg90": _proj_2d([(px_piv - 5.5, py_piv, 120.0)], 1400, 900)[0],
    }
    _set_door_angle(0.0)

    # View 6A: Hatched vertical section at Y = 120.5 mm (1:1 coaxial SG90 door drivetrain)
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
    coord_m = py_piv * blr.MM_TO_M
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
    _render("_raw_06_servo_section.png", 740, 880, (px_piv + 5.0, py_piv + 138.0, 66.0), (px_piv + 5.0, py_piv - 6.0, 66.0), 155.0)
    proj_meta["servo_section"] = {
        "axis_bot": _proj_2d([(px_piv, py_piv, 2.0)], 740, 880)[0],
        "axis_top": _proj_2d([(px_piv, py_piv, 134.0)], 740, 880)[0],
        "sg90": _proj_2d([(px_piv - 5.5, py_piv, 120.0)], 740, 880)[0],
        "sup11": _proj_2d([(px_piv - 25.0, py_piv, 115.0)], 740, 880)[0],
        "p07": _proj_2d([(px_piv - 17.0, py_piv, 110.0)], 740, 880)[0],
        "sup10b": _proj_2d([(px_piv + 9.0, py_piv, 99.0)], 740, 880)[0],
        "hinge_top": _proj_2d([(px_piv, py_piv, 78.0)], 740, 880)[0],
        "hinge_bot": _proj_2d([(px_piv, py_piv, 18.0)], 740, 880)[0],
        "p08": _proj_2d([(px_piv + 35.0, D["Y_F"] + 1.5, 42.0)], 740, 880)[0],
    }
    for s_obj in sec_copies + [cutter_panel, cutter_sup, cutter_mod]:
        bpy.data.objects.remove(s_obj, do_unlink=True)

    # View 6B: 3/4 close-up open 30 deg
    blr.set_visibility(sec_targets, True)
    _set_door_angle(30.0)
    _render("_raw_06_servo_closeup_iso.png", 600, 880, (px_piv + 71.0, py_piv + 93.0, 165.0), (px_piv, py_piv + 1.0, 96.0), 110.0)
    _set_door_angle(0.0)

    # View 8 thumbnails (all 34 Demo 2 parts)
    blr.set_visibility(all_scene, False)
    blr.setup_render_engine(240, 180, samples=10)
    for pid, meta in sorted(metas.items()):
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
    print(f"BLENDER MODE DONE in {time.time() - t0:.1f}s ({len(metas)} thumbs + 7 raw views)", flush=True)
    return 0


# ===========================================================================
# MODE 2: PYTHON PIL + MATPLOTLIB ANNOTATED COMPOSER (8 PNGs <= 1500 px)
# ===========================================================================
def run_compose_mode(out_dir: pathlib.Path) -> int:
    from PIL import Image, ImageDraw, ImageFont
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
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
        for c in (f"C:/Windows/Fonts/segoeui{'b' if bold else ''}.ttf", f"C:/Windows/Fonts/arial{'bd' if bold else ''}.ttf"):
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
        d.text((22, 10), title, fill=(255, 255, 255), font=font(21, True))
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
    n_unique = pm["total_unique_parts"]
    n_inst = pm["total_part_instances"]
    tot_g = sr["totals"]["total_filament_g"]
    tot_t = sr["totals"]["total_print_time_str"]
    door_gap = ar["door_swept_volume_check"]["door_to_back_wall_gap_mm"]
    tq_x = ar["door_swept_volume_check"]["torque_margin"]["worst_case_safety_margin_x"]

    # 1. 01_iso_overall.png
    im1 = banner(
        load_on_white(raw_dir / "_raw_01_iso_overall.png"),
        "DEMO 2 (SMALL24) - PHỐI CẢNH TỔNG THỂ SIÊU GỌN (ĐẾ PHẲNG 0 CHÂN ĐẾ)",
        f"Đế chữ nhật 280x217 mm (-49.8% sàn vs Demo 1) | Nhà 268x100x135 đặc 3mm | {n_unique} loại / {n_inst} bản thể / {n_plates} bàn 220x220",
    )
    d1 = ImageDraw.Draw(im1)
    p1 = proj["iso_overall"]
    callout(d1, p1["door_sg90"][0], p1["door_sg90"][1] + 76, 32, 108, "Cụm cửa SG90 GIỮ NGUYÊN 1:1 (trục 73.0, 120.5 | mô-men " + f"{tq_x}x)", (190, 62, 12))
    callout(d1, p1["house_wall"][0], p1["house_wall"][1] + 76, 845, 108, "Nhà đặc 268x100x135 mm - 0 lỗ tổ ong", (15, 92, 118))
    callout(d1, p1["pcb"][0], p1["pcb"][1] + 76, 32, 745, "Hub PCB 100x80 cắm thẳng SUP06 (bỏ P16, bỏ chân đế)", (16, 78, 139))
    callout(d1, p1["relays"][0], p1["relays"][1] + 76, 845, 755, "2 Relay xếp sát cạnh nhau (SUP07_DUAL)", (20, 88, 148))
    callout(d1, p1["pump"][0], p1["pump"][1] + 76, 945, 310, "Chỉ giữ giá máy bơm mini SUP15B (bỏ bể & chậu)", (14, 128, 116))
    callout(d1, p1["flat_base"][0], p1["flat_base"][1] + 76, 32, 800, "Đáy phẳng Z=-3 mm, ĐÃ BỎ toàn bộ chân đế SUP04", (95, 58, 16))
    im1.save(renders_dir / "01_iso_overall.png", optimize=True)

    # 2. 02_top_compare_demo1_vs_demo2.png (Demo 1 dashed red vs Demo 2 solid blue)
    im2 = banner(
        load_on_white(raw_dir / "_raw_02_top_compare.png"),
        "SO SÁNH MẶT SÀN DEMO 1 (ĐỎ ĐỨT) VS DEMO 2 (XANH ĐẶC) - NHÌN TỪ TRÊN",
        f"Tổng sàn: 121,100 -> 60,760 mm² (-49.8%) | Đế kỹ thuật: 406x182 -> 280x103 (-60.9%) | Bàn in: 10 -> {n_plates} bàn 220x220",
    )
    d2 = ImageDraw.Draw(im2)
    tp = proj["top"]
    YO = 76.0
    dashed_poly(d2, tp["demo1_poly"], (215, 38, 38), width=4, dash=12.0, closed=True, y_off=YO)
    dashed_poly(d2, tp["demo1_house"], (225, 110, 40), width=2, dash=8.0, closed=True, y_off=YO)
    nb = tp["demo2_base"]
    for i in range(4):
        pa, pb = nb[i], nb[(i + 1) % 4]
        d2.line([(pa[0], pa[1] + YO), (pb[0], pb[1] + YO)], fill=(12, 112, 165), width=3)
    arc_pts = [(pt[0], pt[1] + YO) for pt in tp["door_arc"]]
    piv = (tp["door_pivot"][0], tp["door_pivot"][1] + YO)
    d2.line([piv] + arc_pts + [piv], fill=(16, 152, 86), width=3)

    d1p = tp["demo1_poly"]
    callout(d2, d1p[4][0], d1p[4][1] + YO, 840, 100, "DEMO 1: Chữ L 406x182 + 346x146 (121,100 mm² | 10 bàn)", (205, 32, 32), 14)
    callout(d2, d1p[1][0], (d1p[1][1] + d1p[2][1]) / 2 + YO, 870, 885, "Phần vườn+bể Demo 1 đã cắt bỏ (~24,360 mm²)", (205, 32, 32), 13)
    callout(d2, nb[2][0], nb[2][1] + YO, 870, 290, "DEMO 2: Chữ nhật 280 x 217 mm (-49.8% sàn)", (12, 112, 165), 14)
    callout(d2, arc_pts[-1][0], arc_pts[-1][1], 24, 155, f"Cung mở cửa SG90 0°->92° (dư {door_gap} mm tới P02)", (14, 138, 76), 14)

    d2.rounded_rectangle([(14, 650), (344, 948)], radius=8, fill=(255, 255, 255), outline=(15, 45, 82), width=2)
    lines2 = [
        ("SO SÁNH DEMO 1 -> DEMO 2 (SMALL24)", True, (15, 45, 82)),
        ("• Tổng sàn: 121,100 -> 60,760 mm² (-49.8%)", False, (12, 112, 82)),
        ("• Đế P01A: 406x182 -> 280x103 (-60.9%)", False, (25, 38, 52)),
        ("• Nhà: 326x120x135 -> 268x100x135 (-31.5%)", False, (25, 38, 52)),
        ("• 2 Relay: cách 18mm -> sát vách 2mm (DUAL)", False, (25, 38, 52)),
        ("• Khu tưới: bỏ bể+chậu -> chỉ giá bơm SUP15B", False, (25, 38, 52)),
        ("• Chân đế SUP04: 5 -> 0 cái (đáy phẳng Z=-3)", False, (180, 52, 12)),
        (f"• Bàn 220x220: 10 -> {n_plates} bàn ({tot_g}g | {tot_t})", False, (12, 112, 82)),
    ]
    yy = 664
    for txt, is_b, col in lines2:
        d2.text((24, yy), txt, fill=col, font=font(11 if not is_b else 12, is_b))
        yy += 34
    im2.save(renders_dir / "02_top_compare_demo1_vs_demo2.png", optimize=True)

    # 3. 03_tech_base_packed_closeup.png (CLOSE-UP PACKED TECH BASE)
    im3 = banner(
        load_on_white(raw_dir / "_raw_03_tech_closeup.png"),
        "CẬN CẢNH ĐẾ KỸ THUẬT XẾP SÁT (280 x 103 mm - 2 RELAY SÁT NHAU + GIÁ MÁY BƠM)",
        "Hub PCB 100x80 cắm thẳng SUP06 | 2 Relay vách 2mm | Giá bơm SUP15B + rãnh ống 10mm | Khe đi dây 4-8 mm",
    )
    d3 = ImageDraw.Draw(im3)
    p3 = proj["tech_closeup"]
    callout(d3, p3["dc022"][0], p3["dc022"][1] + 76, 26, 770, "DC-022 + LED 3mm trên P15 (hành lang J1/J2 36 mm)", (22, 68, 122), 13)
    callout(d3, p3["pcb"][0], p3["pcb"][1] + 76, 26, 112, "Hub PCB 100x80 + NodeMCU trên SUP06 (khe dây 6-14 mm)", (16, 110, 62), 13)
    callout(d3, p3["relays"][0], p3["relays"][1] + 76, 470, 112, "2 Relay 5V XẾP SÁT NHAU (SUP07_DUAL, vách 2.0 mm)", (190, 42, 32), 13)
    callout(d3, p3["pump"][0], p3["pump"][1] + 76, 920, 112, "Giá giữ máy bơm mini SUP15B (rãnh ống 10mm +X)", (14, 128, 116), 13)
    callout(d3, p3["soil"][0], p3["soil"][1] + 76, 1130, 175, "Đầu dò YL-69 (SUP19)", (22, 118, 78), 13)
    callout(d3, p3["speaker"][0], p3["speaker"][1] + 76, 430, 845, "Loa 28 mm trên P15 liền 1 mảnh (206x47)", (76, 54, 138), 13)
    callout(d3, p3["pam8403"][0], p3["pam8403"][1] + 76, 775, 845, "PAM8403 (SUP08, cách Loa 6.4 mm)", (16, 118, 62), 13)
    callout(d3, p3["lm393"][0] + 46, p3["lm393"][1] + 76, 1080, 845, "LM393 khay sàn SUP14B (khe 5-6 mm)", (20, 78, 148), 13)
    im3.save(renders_dir / "03_tech_base_packed_closeup.png", optimize=True)

    # 4. 04_front_door_closed_0deg.png
    im4 = banner(
        load_on_white(raw_dir / "_raw_04_front_closed_0deg.png"),
        "NHÌN TRƯỚC MẶT TIỀN - CỬA CHÍNH ĐÓNG 0° (ĐÁY PHẲNG KHÔNG CHÂN ĐẾ)",
        "P15 liền 1 mảnh 206x47 mm | P05 p1 (207x138) liền khối cổng cửa + KY-037 + Buzzer | P08 đặc 56x100x3 mm",
    )
    d4 = ImageDraw.Draw(im4)
    p4 = proj["front_closed"]
    callout(d4, p4["sg90"][0], p4["sg90"][1] + 76, 36, 115, "Kệ P07 + Servo SG90 + Ngàm SUP11 (1:1)", (190, 62, 12))
    callout(d4, p4["door"][0], p4["door"][1] + 76, 36, 700, "Cánh cửa P08 ĐÓNG 0° (56x100x3 đặc, khe 2.0 mm)", (155, 92, 16))
    callout(d4, p4["flat_bottom"][0], p4["flat_bottom"][1] + 76, 36, 830, "Đáy phẳng tuyệt đối trên mặt bàn (0 chân đế SUP04)", (20, 92, 130))
    callout(d4, p4["ky037"][0] - 42, p4["ky037"][1] + 76, 920, 700, "Cảm biến âm thanh KY-037 (SUP13)", (165, 28, 36))
    callout(d4, p4["buzzer"][0], p4["buzzer"][1] + 76, 920, 115, "Còi Buzzer TMB12A05 (SUP18, Z=118)", (22, 68, 122))
    im4.save(renders_dir / "04_front_door_closed_0deg.png", optimize=True)

    # 5. 05_front_door_open_90deg.png
    im5 = banner(
        load_on_white(raw_dir / "_raw_05_front_open_90deg.png"),
        "NHÌN TRƯỚC CHẾCH CAO - CỬA CHÍNH MỞ 90° VÀO PHÒNG KHÁCH",
        f"Kiểm quét BRep 0° -> 92° (48 góc) + cữ -2°: 0.0000 mm³ va chạm | Dư {door_gap} mm tới tường sau P02",
    )
    d5 = ImageDraw.Draw(im5)
    p5 = proj["front_open"]
    arc5 = [(pt[0], pt[1] + 76.0) for pt in p5["door_arc"]]
    piv5 = (p5["door_pivot"][0], p5["door_pivot"][1] + 76.0)
    d5.line([piv5] + arc5 + [piv5], fill=(16, 158, 86), width=4)
    tip90 = (p5["door_tip_90"][0], p5["door_tip_90"][1] + 76.0)
    p02_i = (p5["p02_inner"][0], p5["p02_inner"][1] + 76.0)
    d5.line([tip90, p02_i], fill=(210, 48, 32), width=3)
    callout(d5, arc5[len(arc5) // 2][0], arc5[len(arc5) // 2][1], 36, 700, "Quỹ đạo quét cánh cửa 0° -> 92° (0 va chạm)", (14, 138, 76))
    callout(d5, (tip90[0] + p02_i[0]) / 2, (tip90[1] + p02_i[1]) / 2, 855, 115, f"Khoảng hở sau cửa mở 90° -> P02: {door_gap} mm", (198, 42, 28))
    callout(d5, p5["sg90"][0], p5["sg90"][1] + 76, 36, 115, "Trục đồng tâm SG90 + Bản lề SUP10 (73.0, 120.5)", (185, 62, 12))
    im5.save(renders_dir / "05_front_door_open_90deg.png", optimize=True)

    # 6. 06_servo_door_section_closeup.png
    sec_im = load_on_white(raw_dir / "_raw_06_servo_section.png")
    cls_im = load_on_white(raw_dir / "_raw_06_servo_closeup_iso.png")
    combo6 = Image.new("RGB", (1400, 910), (248, 250, 252))
    combo6.paste(sec_im, (20, 15))
    combo6.paste(cls_im, (780, 15))
    im6 = banner(
        combo6,
        "CẬN CẢNH & MẶT CẮT ĐỨNG CƠ CẤU CỬA SERVO SG90 (1:1 ĐỒNG TRỤC X=73.0, Y=120.5)",
        f"Giữ nguyên 1:1 không scale: P05 + P07 + SG90 + SUP11 + 2x SUP10 + SUP10B + P08 đặc | Cữ -2°/+92° | Mô-men {tq_x}x",
    )
    d6 = ImageDraw.Draw(im6)
    OX, OY = 20.0, 91.0
    d6.rectangle([(18, 89), (762, 972)], outline=(180, 194, 210), width=2)
    d6.rectangle([(778, 89), (1382, 972)], outline=(180, 194, 210), width=2)
    ps = proj["servo_section"]
    dashed_poly(d6, [[ps["axis_bot"][0] + OX, ps["axis_bot"][1] + OY], [ps["axis_top"][0] + OX, ps["axis_top"][1] + OY]], (215, 32, 32), width=2, dash=8.0, closed=False)
    callout(d6, ps["sg90"][0] + OX, ps["sg90"][1] + OY, 35, 110, "SG90 lật ngược (hốc 23.3x12.7)", (16, 78, 158), 13)
    callout(d6, ps["sup11"][0] + OX, ps["sup11"][1] + OY, 495, 110, "Ngàm SUP11 khóa tai SG90", (190, 62, 12), 13)
    callout(d6, ps["p07"][0] + OX, ps["p07"][1] + OY, 535, 275, "Kệ P07 (cữ -2° & trụ +92°)", (190, 62, 12), 13)
    callout(d6, ps["sup10b"][0] + OX, ps["sup10b"][1] + OY, 35, 220, "SUP10B rãnh chữ U 4.9mm ôm tay đòn", (190, 62, 12), 13)
    callout(d6, ps["hinge_top"][0] + OX, ps["hinge_top"][1] + OY, 470, 340, "Bản lề trên SUP10 (10A/10B, khe 0.3mm)", (14, 108, 145), 13)
    callout(d6, ps["p08"][0] + OX, ps["p08"][1] + OY, 35, 560, "Cánh cửa P08 ĐẶC 3.0mm", (155, 92, 16), 13)
    callout(d6, ps["hinge_bot"][0] + OX, ps["hinge_bot"][1] + OY, 470, 720, "Bản lề dưới SUP10 (Z=18mm)", (14, 108, 145), 13)
    d6.text((32, 940), "Mặt cắt đứng Y = 120.5 mm (gạch chéo 45°, trục đỏ X=73.0)", fill=(25, 42, 65), font=font(13, True))
    d6.text((792, 940), "Cận cảnh 3/4 cửa mở 30°: tay đòn trắng lồng rãnh U SUP10B", fill=(25, 42, 65), font=font(13, True))
    im6.save(renders_dir / "06_servo_door_section_closeup.png", optimize=True)

    # 7. 07_plates_220x220_overview.png (real true-shape projected STL footprints on 220x220 beds!)
    plates = pm["plates"]
    slice_by_id = {p["plate_id"]: p for p in sr["plates"]}
    ncols = 4
    nrows = math.ceil(len(plates) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(14.4, 3.55 * nrows + 0.9), dpi=100)
    axes_flat = np.array(axes).reshape(-1)
    grp_cols = {"base": "#5B9BD5", "walls": "#2A9D8F", "tech": "#4E79A7", "mounts": "#E76F51"}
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
                ax.add_collection(PolyCollection(tris_2d, facecolors=col, edgecolors="none", alpha=0.88, antialiased=False))
            tag = pid.split("_")[0]
            if it["w_mm"] >= 24 and it["h_mm"] >= 16:
                ax.text(float(m.centroid[0]), float(m.centroid[1]), tag, ha="center", va="center", fontsize=6.5, fontweight="bold", color="#FFFFFF",
                        bbox=dict(boxstyle="round,pad=0.12", fc="#0F172A", ec="none", alpha=0.55))
        ax.set_title(
            f"{pl['plate_id']} ({pl['part_count']} pcs)\n{gm.get('filament_g', 0):.1f} g | {gm.get('estimated_time_str', '?')}",
            fontsize=8.5, fontweight="bold", color="#0F223A", pad=4,
        )
        ax.set_xticks([0, 110, 220])
        ax.set_yticks([0, 110, 220])
        ax.tick_params(labelsize=6.5)
    fig.suptitle(
        f"TỔNG QUAN {len(plates)} BÀN IN 220x220 mm (DEMO 2 SMALL24) - {tot_g} g PLA | {tot_t} | 0% SUPPORT (GIẢM 10 -> {len(plates)} BÀN)",
        fontsize=12.0, fontweight="bold", color="#0F223A", y=0.985,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.945])
    fig.savefig(str(renders_dir / "07_plates_220x220_overview.png"), dpi=100)
    plt.close(fig)

    # 8. 08_parts_grid_overview.png (all 34 Demo 2 parts)
    pids_sorted = sorted(metas.keys())
    cols, rows_g = 7, math.ceil(len(pids_sorted) / 7)
    cw, ch = 200, 156
    GW, GH = cols * cw + 32, rows_g * ch + 96
    im8 = Image.new("RGB", (GW, GH), (248, 250, 252))
    d8 = ImageDraw.Draw(im8)
    d8.rectangle([(0, 0), (GW, 72)], fill=(15, 34, 58))
    d8.rectangle([(0, 68), (GW, 72)], fill=(30, 158, 148))
    d8.text((18, 10), f"LƯỚI TOÀN BỘ {len(pids_sorted)} CHI TIẾT DEMO 2 ({n_inst} BẢN THỂ - ĐẶC 3.0 mm, 0 CHÂN ĐẾ)", fill=(255, 255, 255), font=font(20, True))
    d8.text((18, 42), "Xanh ngọc: Nhà thu gọn | Xanh lam: Đế & P15 | Cam: Cụm cửa SG90 1:1 | Xanh lục lam: 4 ngàm mới (Relay đôi, Bơm, LM393, YL-69)", fill=(198, 224, 245), font=font(13, False))
    for idx, pid in enumerate(pids_sorted):
        r, c = divmod(idx, cols)
        x0, y0 = 16 + c * cw, 82 + r * ch
        meta = metas[pid]
        src = meta.get("source_panel_id", pid)
        border = (14, 132, 118) if src in HOUSE_PIDS else ((204, 82, 16) if src in SG90_DOOR_PIDS else ((12, 145, 158) if pid in NEW_PACKED_MOUNT_PIDS else (165, 180, 198)))
        d8.rounded_rectangle([(x0 + 3, y0 + 3), (x0 + cw - 4, y0 + ch - 4)], radius=6, fill=(255, 255, 255), outline=border, width=2)
        th_p = thumb_dir / f"{pid}.png"
        if th_p.exists():
            im8.paste(load_on_white(th_p).resize((168, 108), Image.Resampling.LANCZOS), (x0 + 16, y0 + 7))
        short_lbl = pid.replace("_BASE_TECH", "").replace("_BASE_HOUSE", "").replace("_WALL_", "_").replace("_piece", " p")
        if len(short_lbl) > 23:
            short_lbl = short_lbl[:22] + "."
        bb = meta["print_bbox_mm"]
        qty = int(meta.get("qty", 1))
        d8.text((x0 + 10, y0 + 118), f"{short_lbl} (x{qty})", fill=(15, 28, 46), font=font(11, True))
        d8.text((x0 + 10, y0 + 134), f"{bb[0]:.0f}x{bb[1]:.0f}x{bb[2]:.1f} mm", fill=(74, 88, 108), font=font(10, False))
    im8.save(renders_dir / "08_parts_grid_overview.png", optimize=True)

    # Clamp max dimension <= 1500 px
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
    out_dir = s2.assert_safe_demo2_out_dir(pathlib.Path(args.out_dir))
    if args.mode == "blender":
        return run_blender_mode(out_dir)
    return run_compose_mode(out_dir)


if __name__ == "__main__" or any(pathlib.Path(a).stem == __name__ for a in sys.argv):
    rc = main()
    if rc != 0:
        raise SystemExit(rc)
