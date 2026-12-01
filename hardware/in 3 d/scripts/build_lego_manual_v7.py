"""FINAL25 — Official Generator for Demo 2 Vietnamese LEGO-Style 3D Assembly Manual (v7).

Builds the complete 56-page A4 landscape (2339x1654 @ 200 DPI) official manual for Demo 2
(280x217 mm flat-base solid 3.0 mm model, 34 unique debossed parts / 53 physical instances /
7 plates 220x220 mm / ~499.15 g PLA / 0% support / 0 feet):
  - Page 01:      Cover (Demo 2 specs + debossed code legend 01..34 & 24A/24B + Hero 3D)
  - Pages 02-04:  Dedicated SSOT Parts Index (Bảng tra mã chi tiết 01..34, 24A/24B)
  - Page 05:      Inventory Overview (7 plates 220x220 previews & table + 16 hardware modules)
  - Pages 06-09:  Chapter 1 — Flat Base (0 feet, P01A + P01B + 3 coplanar dovetails at Y=103)
  - Pages 10-17:  Chapter 2 — House Walls (P02..P06) & Corner/Seam Clips (#15..#18)
  - Pages 18-22:  Chapter 3 — Wall LEDs (#32), Buzzer (#33), DHT11 (#27), KY-037 (#28)
  - Pages 23-31:  Chapter 4 — Packed Tech Base (P01A: #19 pegs, #20 Hub, #21 Dual Relay, #22 PAM8403, #29 LM393, #30 Pump, #34 YL-69)
  - Pages 32-45:  Chapter 5 (Highlight) — Main Door + Coaxial Servo SG90 (X=73.0, Y=120.5) — 13 steps incl. workbench, hatched section, -2/+92 stops, 0 vs 90 deg, 6 mistakes
  - Pages 46-55:  Chapter 6 — Single-piece P15 Fascia on workbench (#14+#31+#23) + 40-wire grouped wiring (4.00..25.26 cm)
  - Page 56:      Final Safety Checkout (5V 2A power-on, J1 vs USB warning, D3 green & D4 red LED)

Usage:
    python "hardware/in 3 d/scripts/build_lego_manual_v7.py" --audit-only
    python "hardware/in 3 d/scripts/build_lego_manual_v7.py" --render-thumbnails
    python "hardware/in 3 d/scripts/build_lego_manual_v7.py" --render-steps --shard 1/4 --skip-existing
    python "hardware/in 3 d/scripts/build_lego_manual_v7.py" --compose
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import subprocess
import time
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas as pdf_canvas

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PRINT3D_ROOT = SCRIPT_DIR.parent
REPO_ROOT = PRINT3D_ROOT.parent.parent

DEMO2_NUMBERED_DIR = pathlib.Path(r"C:\Users\LENOVO\datn-wt\agyfinal25_20261201\_demo2_numbered")
PARTS_DIR = DEMO2_NUMBERED_DIR / "parts"
PLATES_DIR = DEMO2_NUMBERED_DIR / "plates"
META_DIR = DEMO2_NUMBERED_DIR / "build_meta"
SSOT_JSON = PRINT3D_ROOT / "demo_small24" / "part_codes_ssot.json"
WIRE_LENGTHS_JSON = REPO_ROOT / "hardware" / "wire_lengths.json"

BLENDER_EXE = pathlib.Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")
BLENDER_SCRIPT = SCRIPT_DIR / "blender_lego_render_v7.py"

DEFAULT_OUT_DIR = pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v7")
DEFAULT_CACHE_DIR = pathlib.Path(r"C:\Users\LENOVO\datn-wt\agyfinal25_20261201\_manual_v7_cache")
PDF_FILENAME = "HUONG_DAN_LAP_MO_HINH_3D_LEGO_v7.pdf"

FORBIDDEN_OUT_DIRS = {
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v5").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v6").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\DEMO_NHA_GON_2_20261201").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\MACH_HUB_DIY_v3.1").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\in 3 d").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\.smarthome_server\manual_v6").resolve(),
}

# A4 Landscape @ 200 DPI (297 x 210 mm)
PAGE_W = 2339
PAGE_H = 1654

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_SEMI = r"C:\Windows\Fonts\seguisb.ttf"

# Clean high-contrast palette (tested for both color web and B&W laser print legibility)
C_BG = (247, 249, 252)
C_WHITE = (255, 255, 255)
C_BLACK = (12, 18, 28)
C_NAVY = (15, 36, 72)
C_BLUE = (29, 78, 216)
C_BLUE_LIGHT = (232, 241, 254)
C_BLUE_BORDER = (147, 197, 253)
C_ORANGE = (217, 72, 15)
C_ORANGE_BG = (255, 247, 237)
C_ORANGE_BORDER = (253, 186, 116)
C_RED = (185, 28, 28)
C_RED_BG = (254, 242, 242)
C_RED_BORDER = (252, 165, 165)
C_EMERALD = (4, 120, 87)
C_EMERALD_BG = (236, 253, 245)
C_EMERALD_BORDER = (110, 231, 183)
C_AMBER = (161, 70, 8)
C_AMBER_BG = (255, 251, 235)
C_AMBER_BORDER = (252, 211, 77)
C_SLATE = (45, 58, 76)
C_MUTED = (90, 106, 128)
C_BORDER = (185, 198, 214)
C_GREY_PART = (176, 184, 196)


def cam(eye: list[float], target: list[float], scale: float, up_axis: str = "Y") -> dict[str, Any]:
    return {
        "eye_mm": eye,
        "target_mm": target,
        "ortho": True,
        "ortho_scale_mm": scale,
        "up_axis": up_axis,
    }


def closeup_cam(center: list[float], offset: list[float], scale: float) -> dict[str, Any]:
    return cam([center[0] + offset[0], center[1] + offset[1], center[2] + offset[2]], center, scale)


# Authoritative Demo 2 cameras (footprint 280 x 217 mm, height 135 mm, bottom Z = -3.0 mm)
CAM_ISO_MAIN = cam([415.0, -245.0, 315.0], [140.0, 108.0, 58.0], 505.0)
CAM_ISO_FRONT_LEFT = cam([-135.0, -245.0, 310.0], [140.0, 108.0, 58.0], 505.0)
CAM_ISO_BASE = cam([400.0, -230.0, 325.0], [140.0, 108.0, 4.0], 435.0)
CAM_OVERVIEW = cam([405.0, -240.0, 305.0], [140.0, 108.0, 56.0], 495.0)

CAM_TECH_BASE = cam([275.0, -155.0, 215.0], [144.0, 52.0, 14.0], 305.0)
CAM_HUB = cam([215.0, -110.0, 175.0], [94.0, 54.5, 16.0], 178.0)
CAM_RELAYS = cam([285.0, -90.0, 165.0], [180.0, 66.0, 14.0], 145.0)
CAM_RIGHT_BAY = cam([355.0, -85.0, 165.0], [236.0, 48.0, 18.0], 155.0)
CAM_WALL_MID = cam([315.0, -25.0, 210.0], [192.0, 158.0, 92.0], 205.0)
CAM_WALL_FRONT_IN = cam([245.0, 285.0, 180.0], [168.0, 114.0, 68.0], 195.0)
CAM_FASCIA = cam([225.0, -155.0, 130.0], [107.0, 12.0, 24.0], 255.0)

# Dedicated Door + Servo SG90 cameras (coaxial axis X=73.0, Y=120.5)
CAM_DOOR_TOP_ISO = cam([176.0, -19.0, 215.0], [72.0, 119.0, 106.0], 128.0)
CAM_DOOR_FRONT_ISO = cam([241.0, -106.0, 205.0], [84.0, 115.0, 68.0], 230.0)
CAM_DOOR_INTERIOR_ISO = cam([226.0, 289.0, 190.0], [88.0, 119.0, 68.0], 200.0)
CAM_DOOR_CABLE = cam([215.0, -145.0, 195.0], [84.0, 82.0, 66.0], 245.0)
CAM_DOOR_SECTION_FRONT = cam([86.0, 259.0, 64.0], [86.0, 114.0, 64.0], 148.0)
CAM_DOOR_SIDE_STOPS = cam([161.0, 131.0, 102.0], [78.0, 123.5, 103.5], 42.0)
CAM_DOOR_TOP_PLAN = cam([98.0, 143.0, 360.0], [98.0, 143.0, 60.0], 148.0)

# Flat workbench transform for Door P08 (#13) sub-assembly
DOOR_WORKBENCH_TRANSFORM: dict[str, Any] = {
    "pivot_mm": [74.0, 111.0, 2.0],
    "rot_x_deg": 90.0,
    "rot_y_deg": 0.0,
    "rot_z_deg": 0.0,
    "translate_mm": [0.0, 0.0, 0.0],
}
DOOR_WORKBENCH_PLANE: dict[str, Any] = {
    "center_xy_mm": [102.0, 61.0],
    "size_xy_mm": [112.0, 148.0],
    "z_top_mm": 2.0,
}
CAM_DOOR_WORKBENCH_HINGE = cam([6.0, -35.0, 118.0], [99.0, 61.0, 8.0], 138.0)
CAM_DOOR_WORKBENCH_COUPLER = cam([20.0, -51.0, 112.0], [96.0, 55.0, 9.0], 132.0)

# Flat workbench transform for single-piece P15 Fascia (#14 + #31 + #23) sub-assembly
FASCIA_WORKBENCH_TRANSFORM: dict[str, Any] = {
    "pivot_mm": [107.0, 3.0, 0.0],
    "rot_x_deg": 90.0,
    "rot_y_deg": 0.0,
    "rot_z_deg": 0.0,
    "translate_mm": [0.0, 0.0, 0.0],
}
FASCIA_WORKBENCH_PLANE: dict[str, Any] = {
    "center_xy_mm": [107.0, -20.5],
    "size_xy_mm": [236.0, 86.0],
    "z_top_mm": 0.0,
}
CAM_FASCIA_WORKBENCH = cam([225.0, -165.0, 155.0], [107.0, -22.0, 10.0], 245.0)

CHAPTERS: list[dict[str, Any]] = [
    {
        "id": 1,
        "code": "Chương 1",
        "short": "Ch.1 Đế phẳng",
        "title": "CHƯƠNG 1: LẮP ĐẾ PHẲNG KHÔNG CHÂN ĐẾ (0 CHÂN)",
        "subtitle": "Ghép 4 mảnh đế đặc 3.0 mm (#01–#04) trên mặt bàn phẳng và lồng 3 mộng đuôi én đồng phẳng tại Y=103 mm tạo mặt đáy phẳng tuyệt đối Z=-3.0 mm.",
        "steps_range": (1, 3),
        "color": C_BLUE,
        "highlight": False,
        "bullets": [
            "4 mảnh in 3D (#01, #02 trên PLATE01; #03 trên PLATE02; #04 trên PLATE03) · 3 bước đơn giản.",
            "Demo 2 bỏ hoàn toàn chân đế nâng và thanh nối dưới đáy — đặt trực tiếp phẳng kín trên mặt bàn.",
            "Luôn đọc mã số khắc chìm #01..#04 quay lên trên mặt sàn trước khi trượt khớp đuôi én.",
        ],
    },
    {
        "id": 2,
        "code": "Chương 2",
        "short": "Ch.2 Tường nhà",
        "title": "CHƯƠNG 2: DỰNG HỆ TƯỜNG NHÀ & KHÓA KẸP GÓC",
        "subtitle": "Dựng tường sau (#05, #06), vách ngăn giữa (#11), tường hồi (#07, #08), mặt tiền (#09, #10) và khóa cứng các góc/mối nối bằng #15, #16, #17, #18.",
        "steps_range": (4, 10),
        "color": C_BLUE,
        "highlight": False,
        "bullets": [
            "14 bản thể in 3D (#05–#11, 2x #15, #16, 2x #17, 2x #18) · 7 bước tuần tự.",
            "Tất cả tường Demo 2 là tấm đặc 3.0 mm không lỗ tổ ong (chịu lực cao, in nhanh, 0% support).",
            "Ghép mộng đuôi én tường sau (#05+#06) và mặt tiền (#09+#10) phẳng trên bàn rồi khóa #18 trước khi cắm xuống đế.",
        ],
    },
    {
        "id": 3,
        "code": "Chương 3",
        "short": "Ch.3 Đèn & CB",
        "title": "CHƯƠNG 3: ĐÈN LED TƯỜNG, CÒI 5V & CẢM BIẾN TƯỜNG",
        "subtitle": "Lắp 2 đèn LED 5 mm (#32) và DHT11 (#27) trên vách ngăn #11; lắp còi báo động 5V (#33) và cảm biến âm thanh KY-037 (#28) trên tường mặt tiền #09.",
        "steps_range": (11, 14),
        "color": C_EMERALD,
        "highlight": False,
        "bullets": [
            "5 bản thể in 3D (2x #32, #33, #27, #28) + 5 mô-đun điện tử tường · 4 bước thao tác.",
            "Lắp cụm đèn và cảm biến tường TRƯỚC khi chật khoang kỹ thuật để dễ luồn dây và căn thẳng mặt tường.",
            "CẢNH BÁO 3.3V: DHT11 và KY-037 chỉ cấp nguồn +3.3V từ J13/J15 (không cấp 5V).",
        ],
    },
    {
        "id": 4,
        "code": "Chương 4",
        "short": "Ch.4 Khoang KT",
        "title": "CHƯƠNG 4: KHOANG KỸ THUẬT GỌN TRÊN ĐẾ P01A",
        "subtitle": "Lắp 15 chốt mộng #19 và 6 khay đỡ trực tiếp lên P01A: PCB Hub v3.1 (#20), Khay đôi 2 Relay (#21), PAM8403 (#22), LM393 (#29), Giá bơm ngang (#30) & Kẹp đầu dò YL-69 (#34).",
        "steps_range": (15, 22),
        "color": C_EMERALD,
        "highlight": False,
        "bullets": [
            "21 bản thể in 3D (15x #19, #20, #21, #22, #29, #30, #34) + 8 mô-đun điện tử · 8 bước rõ ràng.",
            "Khay #20 nâng PCB Hub v3.1 cao 10 mm trực tiếp trên P01A; NodeMCU v2 quay cổng Micro-USB ra trước (-Y).",
            "Khay đôi #21 xếp sát 2 Relay có vách cách điện 2.0 mm (Relay 1 xanh sau, Relay 2 đỏ trước jumper H); giá #30 chừa khe ống Ø10 mm hướng +X.",
        ],
    },
    {
        "id": 5,
        "code": "Chương 5",
        "short": "Ch.5 Cửa + Servo",
        "title": "CHƯƠNG 5 (TRỌNG TÂM): CỬA CHÍNH & SERVO SG90 ĐỒNG TÂM",
        "subtitle": "13 bước chuyên sâu 1:1 tại trục (X=73.0, Y=120.5): Kệ #12, SG90 lật ngược, ngàm #26, dây J3 (15.7 cm), đưa về 0°, tay đòn, 2 lá #24A, cụm phụ #13 trên bàn (2x #24B + #25), mặt cắt 45°, 0° vs 90° & 6 lỗi thường gặp.",
        "steps_range": (23, 35),
        "color": C_ORANGE,
        "highlight": True,
        "bullets": [
            "6 bản thể in 3D (#12, #26, 2x #24 [24A/24B], #13, #25) + Servo SG90 + tay đòn trắng 1 nhánh · 13 bước chuyên sâu.",
            "Cơ cấu đồng tâm 1:1 tại (X=73.0, Y=120.5 mm), cữ chặn đúc liền -2° / +92° dưới kệ #12, mở 90° thoáng 30.2 mm tới tường sau.",
            "BẮT BUỘC đưa Servo SG90 về góc 0° bằng firmware/Web UI TRƯỚC KHI gắn tay đòn; lắp cụm phụ cửa #13 nằm ngang trên bàn trước khi treo.",
        ],
    },
    {
        "id": 6,
        "code": "Chương 6",
        "short": "Ch.6 Mặt nạ & Dây",
        "title": "CHƯƠNG 6: MẶT NẠ P15 LIỀN MẢNH & ĐI 40 DÂY THEO NHÓM",
        "subtitle": "Lắp cụm mặt nạ liền mảnh #14 trên bàn (DC-022 + #31, LED nguồn 3 mm, Loa 28 mm + #23), cắm xuống P01A rồi đấu 7 nhóm dây Demo 2 gọn nhẹ (4.00–25.26 cm <= 30 cm).",
        "steps_range": (36, 44),
        "color": C_NAVY,
        "highlight": False,
        "bullets": [
            "3 bản thể in 3D (#14, #31, #23) + 3 linh kiện mặt nạ + 7 bước đi dây theo nhóm mô-đun.",
            "Toàn bộ 40/40 dây Demo 2 ngắn từ 4.00 đến 25.26 cm (tổng 568.5 cm), dùng dây chuẩn 10/20/30 cm không cần nối dài.",
            "An toàn điện: tuyệt đối không cắm đồng thời nguồn 5V J1 và cáp USB; ngõ loa BTL PAM8403 không nối GND.",
        ],
    },
]


def step_def(
    step: int,
    chapter: int,
    title: str,
    caption: str,
    orient: str,
    new_keys: list[str],
    camera: dict[str, Any],
    closeup_camera: dict[str, Any],
    callout_anchor_mm: list[float],
    locator_box_mm: dict[str, list[float]],
    arrows_3d: list[dict[str, Any]] | None = None,
    main_labels_3d: list[dict[str, Any]] | None = None,
    closeup_arrows_3d: list[dict[str, Any]] | None = None,
    closeup_labels_3d: list[dict[str, Any]] | None = None,
    before_offsets_mm: dict[str, list[float]] | None = None,
    before_arrows_3d: list[dict[str, Any]] | None = None,
    before_labels_3d: list[dict[str, Any]] | None = None,
    new_modules: list[str] | None = None,
    module_labels: list[str] | None = None,
    hide_keys: list[str] | None = None,
    turn_model: str = "",
    overview_camera: dict[str, Any] | None = None,
    wire_groups: list[str] | None = None,
    door_angle_deg: float = 0.0,
    extra_visible_keys: list[str] | None = None,
    render_new_keys_override: list[str] | None = None,
    render_prev_keys_drop: list[str] | None = None,
    part_rotations_deg: dict[str, dict[str, Any]] | None = None,
    special_layout: str = "",
    wiring_card: dict[str, Any] | None = None,
    subassembly_only: bool = False,
    subassembly_prev_keys: list[str] | None = None,
    group_transform: dict[str, Any] | None = None,
    workbench_plane: dict[str, Any] | None = None,
    subpart_notes: list[str] | None = None,
    subassembly_card: dict[str, Any] | None = None,
    main_size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    return {
        "step": step,
        "chapter": chapter,
        "title": title,
        "caption": caption,
        "orient": orient,
        "new_keys": new_keys,
        "new_modules": new_modules or [],
        "module_labels": module_labels or [],
        "camera": camera,
        "closeup_camera": closeup_camera,
        "callout_anchor_mm": callout_anchor_mm,
        "locator_box_mm": locator_box_mm,
        "overview_camera": overview_camera or CAM_OVERVIEW,
        "arrows_3d": arrows_3d or [],
        "main_labels_3d": main_labels_3d or [],
        "closeup_arrows_3d": closeup_arrows_3d or [],
        "closeup_labels_3d": closeup_labels_3d or [],
        "before_offsets_mm": before_offsets_mm or {},
        "before_arrows_3d": before_arrows_3d or [],
        "before_labels_3d": before_labels_3d or [],
        "hide_keys": hide_keys or [],
        "turn_model": turn_model,
        "wire_groups": wire_groups or [],
        "door_angle_deg": door_angle_deg,
        "extra_visible_keys": extra_visible_keys or [],
        "render_new_keys_override": render_new_keys_override,
        "render_prev_keys_drop": render_prev_keys_drop or [],
        "part_rotations_deg": part_rotations_deg or {},
        "special_layout": special_layout,
        "wiring_card": wiring_card,
        "subassembly_only": subassembly_only,
        "subassembly_prev_keys": subassembly_prev_keys or [],
        "group_transform": group_transform,
        "workbench_plane": workbench_plane,
        "subpart_notes": subpart_notes or [],
        "subassembly_card": subassembly_card,
        "main_size": main_size,
    }


HIDE_BACK_FOR_DOOR: list[str] = [
    "P02_WALL_BACK_piece1of2#0",
    "P02_WALL_BACK_piece2of2#0",
    "P06_WALL_MID#0",
    "SUP01_CORNER_CLIP_WALL#0",
    "SUP01_CORNER_CLIP_WALL#1",
    "SUP01B_T_CLIP_WALL#0",
    "SUP03_SEAM_U_CLIP#0",
    "SUP17_LED5MM_RETAINING_COLLAR#0",
    "SUP17_LED5MM_RETAINING_COLLAR#1",
    "SUP12_DHT11_SNAP_CRADLE#0",
    "HW_LED_LR",
    "HW_LED_BR",
    "HW_DHT11",
]

# 44 Numbered LEGO Assembly Steps covering 100% of all 53 physical Demo 2 printed instances (#01..#34)
STEPS: list[dict[str, Any]] = [
    # ================= CHAPTER 1: FLAT BASE (0 FEET, Steps 01-03) =================
    step_def(
        1, 1,
        "Ghép mộng đuôi én 2 mảnh đế kỹ thuật [#01] + [#02] (P01A)",
        "Đặt phẳng [#01] (trái) và [#02] (phải) trên mặt bàn; ấn thẳng mộng đuôi én D1-D1 tại X=145 mm cho phẳng mặt.",
        "Số khắc chìm 01 và 02 quay LÊN TRÊN; rãnh mộng hình chữ nhật của các khay mạch nằm ở mặt trên Z=0.",
        ["P01A_BASE_TECH_piece1of2#0", "P01A_BASE_TECH_piece2of2#0"],
        cam([320.0, -210.0, 240.0], [140.0, 52.0, 0.0], 335.0),
        closeup_cam([145.0, 52.0, 0.0], [60.0, -68.0, 82.0], 82.0),
        [145.0, 52.0, 0.0],
        {"min": [0.0, 0.0, -3.0], "max": [280.0, 103.0, 2.0]},
        arrows_3d=[{"start_mm": [182.0, 52.0, 18.0], "end_mm": [149.0, 52.0, 1.0], "label": "#02 -> #01"}],
        main_labels_3d=[
            {"xyz_mm": [62.0, 52.0, 2.0], "text": "#01", "color": "navy"},
            {"xyz_mm": [222.0, 52.0, 2.0], "text": "#02", "color": "navy"},
        ],
        closeup_arrows_3d=[{"start_mm": [168.0, 52.0, 12.0], "end_mm": [147.0, 52.0, 1.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [133.0, 38.0, 2.0], "text": "#01 (D1)", "color": "blue"},
            {"xyz_mm": [159.0, 38.0, 2.0], "text": "#02 (D1)", "color": "orange"},
        ],
        before_offsets_mm={"P01A_BASE_TECH_piece2of2#0": [18.0, 0.0, 0.0]},
        before_arrows_3d=[{"start_mm": [172.0, 52.0, 4.0], "end_mm": [149.0, 52.0, 1.0]}],
        before_labels_3d=[
            {"xyz_mm": [132.0, 38.0, 2.0], "text": "#01", "color": "blue"},
            {"xyz_mm": [174.0, 38.0, 2.0], "text": "#02", "color": "orange"},
        ],
    ),
    step_def(
        2, 1,
        "Ghép mộng đuôi én 2 mảnh đế sàn nhà [#03] + [#04] (P01B)",
        "Đặt phẳng [#03] (phòng khách) và [#04] (phòng ngủ) trên bàn; trượt khít mối đuôi én D2-D2 tại X=138 mm.",
        "Số khắc 03, 04 quay lên trên; 3 mộng đuôi én nhô ở cạnh trước (-Y) hướng thẳng về phía đế kỹ thuật P01A.",
        ["P01B_BASE_HOUSE_piece1of2#0", "P01B_BASE_HOUSE_piece2of2#0"],
        CAM_ISO_BASE,
        closeup_cam([138.0, 160.0, 0.0], [64.0, -70.0, 86.0], 86.0),
        [138.0, 160.0, 0.0],
        {"min": [0.0, 99.0, -3.0], "max": [280.0, 217.0, 2.0]},
        arrows_3d=[{"start_mm": [176.0, 160.0, 20.0], "end_mm": [142.0, 160.0, 1.0], "label": "#04 -> #03"}],
        main_labels_3d=[
            {"xyz_mm": [66.0, 162.0, 2.0], "text": "#03", "color": "navy"},
            {"xyz_mm": [216.0, 162.0, 2.0], "text": "#04", "color": "navy"},
        ],
        closeup_arrows_3d=[{"start_mm": [162.0, 160.0, 12.0], "end_mm": [140.0, 160.0, 1.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [126.0, 146.0, 2.0], "text": "#03 (D2)", "color": "blue"},
            {"xyz_mm": [152.0, 146.0, 2.0], "text": "#04 (D2)", "color": "orange"},
        ],
        before_offsets_mm={
            "P01B_BASE_HOUSE_piece1of2#0": [0.0, 16.0, 0.0],
            "P01B_BASE_HOUSE_piece2of2#0": [18.0, 16.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [170.0, 176.0, 4.0], "end_mm": [142.0, 176.0, 1.0]}],
        before_labels_3d=[
            {"xyz_mm": [126.0, 164.0, 2.0], "text": "#03", "color": "blue"},
            {"xyz_mm": [170.0, 164.0, 2.0], "text": "#04", "color": "orange"},
        ],
    ),
    step_def(
        3, 1,
        "Lồng 3 mộng đuôi én đồng phẳng Y=103 nối P01A với P01B (0 chân đế)",
        "Đẩy phẳng P01A ([#01/#02]) khớp vào 3 mộng đuôi én đồng phẳng trên P01B ([#03/#04]) tại X=24, 110, 237 mm.",
        "ĐÁY PHẲNG 100% (Z=-3.0 mm): Demo 2 không dùng chân đế SUP04 và không cần thanh nối dưới đáy P17.",
        [],
        CAM_ISO_BASE,
        closeup_cam([110.0, 103.0, 0.0], [58.0, -68.0, 84.0], 90.0),
        [110.0, 103.0, 0.0],
        {"min": [0.0, 92.0, -3.0], "max": [280.0, 114.0, 2.0]},
        arrows_3d=[
            {"start_mm": [24.0, 74.0, 14.0], "end_mm": [24.0, 101.0, 1.0]},
            {"start_mm": [110.0, 74.0, 14.0], "end_mm": [110.0, 101.0, 1.0], "label": "Y=103"},
            {"start_mm": [237.0, 74.0, 14.0], "end_mm": [237.0, 101.0, 1.0]},
        ],
        main_labels_3d=[
            {"xyz_mm": [110.0, 103.0, 6.0], "text": "3 mộng Y=103", "color": "blue"},
        ],
        closeup_arrows_3d=[{"start_mm": [110.0, 80.0, 12.0], "end_mm": [110.0, 101.0, 1.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [96.0, 94.0, 2.0], "text": "P01A (#01)", "color": "blue"},
            {"xyz_mm": [96.0, 114.0, 2.0], "text": "P01B (#03)", "color": "orange"},
        ],
        before_offsets_mm={
            "P01A_BASE_TECH_piece1of2#0": [0.0, -16.0, 0.0],
            "P01A_BASE_TECH_piece2of2#0": [0.0, -16.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [110.0, 76.0, 4.0], "end_mm": [110.0, 101.0, 1.0]}],
        before_labels_3d=[
            {"xyz_mm": [96.0, 76.0, 2.0], "text": "#01", "color": "blue"},
            {"xyz_mm": [96.0, 112.0, 2.0], "text": "#03", "color": "orange"},
        ],
    ),
    # ================= CHAPTER 2: HOUSE WALLS & CLIPS (Steps 04-10) =================
    step_def(
        4, 2,
        "Ghép tường sau [#05]+[#06], khóa kẹp [#18] rồi cắm xuống P01B",
        "Ghép phẳng [#05] và [#06] qua mộng đuôi én W1-W1, trượt kẹp chữ U [#18] khóa đỉnh mối nối (X=127), rồi cắm đứng vào rãnh sau P01B.",
        "Số khắc 05 và 06 hướng vào MẶT TRONG nhà (-Y); hàng răng lược chân tường cắm ngập sát mặt sàn P01B.",
        ["P02_WALL_BACK_piece1of2#0", "P02_WALL_BACK_piece2of2#0", "SUP03_SEAM_U_CLIP#0"],
        CAM_ISO_MAIN,
        closeup_cam([138.0, 209.5, 128.0], [54.0, -76.0, 48.0], 78.0),
        [138.0, 209.5, 128.0],
        {"min": [6.0, 204.0, 0.0], "max": [274.0, 214.0, 138.0]},
        arrows_3d=[
            {"start_mm": [138.0, 209.5, 168.0], "end_mm": [138.0, 209.5, 139.0], "label": "#18"},
            {"start_mm": [72.0, 209.5, 165.0], "end_mm": [72.0, 209.5, 138.0]},
        ],
        main_labels_3d=[
            {"xyz_mm": [70.0, 208.0, 72.0], "text": "#05", "color": "navy"},
            {"xyz_mm": [210.0, 208.0, 72.0], "text": "#06", "color": "navy"},
            {"xyz_mm": [138.0, 209.5, 144.0], "text": "#18", "color": "orange"},
        ],
        closeup_arrows_3d=[{"start_mm": [138.0, 209.5, 158.0], "end_mm": [138.0, 209.5, 136.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [122.0, 208.0, 116.0], "text": "#05", "color": "blue"},
            {"xyz_mm": [155.0, 208.0, 116.0], "text": "#06", "color": "blue"},
            {"xyz_mm": [138.0, 208.0, 142.0], "text": "#18", "color": "orange"},
        ],
        before_offsets_mm={
            "P02_WALL_BACK_piece1of2#0": [-14.0, 0.0, 12.0],
            "P02_WALL_BACK_piece2of2#0": [14.0, 0.0, 12.0],
            "SUP03_SEAM_U_CLIP#0": [0.0, 0.0, 30.0],
        },
        before_arrows_3d=[{"start_mm": [138.0, 209.5, 168.0], "end_mm": [138.0, 209.5, 142.0]}],
    ),
    step_def(
        5, 2,
        "Dựng vách ngăn phòng khách / phòng ngủ [#11] (P06_WALL_MID)",
        "Hạ thẳng vách ngăn [#11] từ trên xuống khớp rãnh giữa P01B (X=196) và lồng hàng mộng sau vào rãnh đứng trên P02 (T2-T2).",
        "Gờ khuyết tránh còi (phía trên trước) và 2 lỗ đèn LED 5 mm quay ra phía trước (-Y); ô cửa thông phòng ở sát sàn.",
        ["P06_WALL_MID#0"],
        CAM_ISO_MAIN,
        closeup_cam([196.0, 206.0, 74.0], [66.0, -76.0, 52.0], 95.0),
        [196.0, 206.0, 74.0],
        {"min": [188.0, 111.0, 0.0], "max": [204.0, 212.0, 138.0]},
        arrows_3d=[{"start_mm": [196.0, 160.0, 172.0], "end_mm": [196.0, 160.0, 138.0], "label": "#11"}],
        main_labels_3d=[{"xyz_mm": [196.0, 160.0, 88.0], "text": "#11", "color": "navy"}],
        closeup_arrows_3d=[{"start_mm": [196.0, 180.0, 102.0], "end_mm": [196.0, 206.0, 78.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [192.0, 188.0, 92.0], "text": "#11 (T2)", "color": "blue"},
            {"xyz_mm": [208.0, 209.0, 92.0], "text": "#06 (T2)", "color": "orange"},
        ],
        before_offsets_mm={"P06_WALL_MID#0": [0.0, -14.0, 20.0]},
        before_arrows_3d=[{"start_mm": [196.0, 178.0, 108.0], "end_mm": [196.0, 206.0, 78.0]}],
    ),
    step_def(
        6, 2,
        "Dựng tường hồi trái [#07] (P03_WALL_LEFT)",
        "Hạ thẳng tường hồi trái [#07] xuống rãnh mép trái P01B (X=6) và lồng khớp răng lược góc sau trái với [#05] (T3-T3).",
        "Cạnh cao 135 mm ở phía sau (+Y) khớp với P02; cạnh thấp 34 mm ở phía trước (-Y) mở thoáng tầm nhìn.",
        ["P03_WALL_LEFT#0"],
        CAM_ISO_MAIN,
        closeup_cam([8.0, 208.0, 70.0], [78.0, -78.0, 52.0], 98.0),
        [8.0, 208.0, 70.0],
        {"min": [2.0, 111.0, 0.0], "max": [18.0, 212.0, 138.0]},
        arrows_3d=[{"start_mm": [8.0, 160.0, 172.0], "end_mm": [8.0, 160.0, 138.0], "label": "#07"}],
        main_labels_3d=[{"xyz_mm": [8.0, 160.0, 78.0], "text": "#07", "color": "navy"}],
        closeup_arrows_3d=[{"start_mm": [8.0, 184.0, 98.0], "end_mm": [8.0, 206.0, 72.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [8.0, 186.0, 82.0], "text": "#07 (T3)", "color": "blue"},
            {"xyz_mm": [22.0, 208.0, 82.0], "text": "#05 (T3)", "color": "orange"},
        ],
        before_offsets_mm={"P03_WALL_LEFT#0": [-14.0, 0.0, 20.0]},
        before_arrows_3d=[{"start_mm": [-6.0, 188.0, 98.0], "end_mm": [8.0, 206.0, 74.0]}],
    ),
    step_def(
        7, 2,
        "Dựng tường hồi phải [#08] (P04_WALL_RIGHT)",
        "Hạ thẳng tường hồi phải [#08] xuống rãnh mép phải P01B (X=271) và lồng khớp răng lược góc sau phải với [#06] (T4-T4).",
        "Cạnh cao 135 mm ở phía sau (+Y) khớp vuông góc với P02; cạnh thấp 34 mm quay ra mặt tiền (-Y).",
        ["P04_WALL_RIGHT#0"],
        CAM_ISO_MAIN,
        closeup_cam([272.0, 208.0, 70.0], [72.0, -78.0, 52.0], 98.0),
        [272.0, 208.0, 70.0],
        {"min": [264.0, 111.0, 0.0], "max": [278.0, 212.0, 138.0]},
        arrows_3d=[{"start_mm": [272.0, 160.0, 172.0], "end_mm": [272.0, 160.0, 138.0], "label": "#08"}],
        main_labels_3d=[{"xyz_mm": [272.0, 160.0, 78.0], "text": "#08", "color": "navy"}],
        closeup_arrows_3d=[{"start_mm": [288.0, 186.0, 98.0], "end_mm": [272.0, 206.0, 72.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [272.0, 186.0, 82.0], "text": "#08 (T4)", "color": "blue"},
            {"xyz_mm": [254.0, 208.0, 82.0], "text": "#06 (T4)", "color": "orange"},
        ],
        before_offsets_mm={"P04_WALL_RIGHT#0": [14.0, 0.0, 20.0]},
        before_arrows_3d=[{"start_mm": [288.0, 188.0, 98.0], "end_mm": [272.0, 206.0, 74.0]}],
    ),
    step_def(
        8, 2,
        "Ghép tường mặt tiền [#09]+[#10], khóa kẹp [#18] rồi cắm xuống P01B",
        "Ghép phẳng [#09] (cửa chính + trụ giữa) và [#10] (góc thấp phải) qua mộng đuôi én W2-W2, khóa kẹp [#18] rồi cắm xuống rãnh trước P01B (Y=111).",
        "Khung cửa chính nằm bên trái (-X); lỗ micro KY-037 và lỗ còi nằm trên trụ giữa; mép dưới khớp cả 3 tường P03, P06, P04.",
        ["P05_WALL_FRONT_piece1of2#0", "P05_WALL_FRONT_piece2of2#0", "SUP03_SEAM_U_CLIP#1"],
        CAM_ISO_MAIN,
        closeup_cam([214.0, 112.5, 28.0], [58.0, -76.0, 52.0], 78.0),
        [214.0, 112.5, 28.0],
        {"min": [6.0, 108.0, 0.0], "max": [274.0, 118.0, 138.0]},
        arrows_3d=[
            {"start_mm": [110.0, 112.5, 168.0], "end_mm": [110.0, 112.5, 138.0], "label": "#09"},
            {"start_mm": [222.0, 112.5, 62.0], "end_mm": [222.0, 112.5, 38.0], "label": "#18"},
        ],
        main_labels_3d=[
            {"xyz_mm": [115.0, 111.0, 76.0], "text": "#09", "color": "navy"},
            {"xyz_mm": [244.0, 111.0, 22.0], "text": "#10", "color": "navy"},
            {"xyz_mm": [216.0, 111.0, 42.0], "text": "#18", "color": "orange"},
        ],
        closeup_arrows_3d=[{"start_mm": [222.0, 112.5, 56.0], "end_mm": [222.0, 112.5, 36.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [198.0, 111.0, 24.0], "text": "#09", "color": "blue"},
            {"xyz_mm": [232.0, 111.0, 24.0], "text": "#10", "color": "blue"},
            {"xyz_mm": [222.0, 111.0, 42.0], "text": "#18", "color": "orange"},
        ],
        before_offsets_mm={
            "P05_WALL_FRONT_piece1of2#0": [0.0, -14.0, 16.0],
            "P05_WALL_FRONT_piece2of2#0": [14.0, -14.0, 16.0],
            "SUP03_SEAM_U_CLIP#1": [0.0, -14.0, 32.0],
        },
        before_arrows_3d=[{"start_mm": [222.0, 98.0, 72.0], "end_mm": [222.0, 112.5, 36.0]}],
    ),
    step_def(
        9, 2,
        "Khóa 2x kẹp góc cao [#15] & 1x kẹp chữ T [#16] trên đỉnh tường sau",
        "Trượt thẳng từ trên xuống 2 kẹp góc 90° [#15] ở 2 góc sau (P03-P02 & P04-P02) và 1 kẹp chữ T [#16] ở giao điểm vách ngăn P06-P02.",
        "Số khắc 15 và 16 nằm trên mặt ngoài thẳng đứng; đẩy sát chạm vai đỉnh tường Z=135 mm để khung vuông góc cứng vững.",
        ["SUP01_CORNER_CLIP_WALL#0", "SUP01_CORNER_CLIP_WALL#1", "SUP01B_T_CLIP_WALL#0"],
        CAM_ISO_MAIN,
        closeup_cam([196.0, 209.5, 132.0], [64.0, -76.0, 56.0], 78.0),
        [196.0, 209.5, 132.0],
        {"min": [2.0, 198.0, 120.0], "max": [278.0, 218.0, 142.0]},
        arrows_3d=[
            {"start_mm": [8.0, 209.5, 168.0], "end_mm": [8.0, 209.5, 139.0], "label": "#15"},
            {"start_mm": [196.0, 209.5, 168.0], "end_mm": [196.0, 209.5, 139.0], "label": "#16"},
            {"start_mm": [272.0, 209.5, 168.0], "end_mm": [272.0, 209.5, 139.0], "label": "#15"},
        ],
        main_labels_3d=[
            {"xyz_mm": [12.0, 210.0, 146.0], "text": "#15", "color": "orange"},
            {"xyz_mm": [196.0, 210.0, 146.0], "text": "#16", "color": "orange"},
            {"xyz_mm": [270.0, 210.0, 146.0], "text": "#15", "color": "orange"},
        ],
        closeup_arrows_3d=[{"start_mm": [196.0, 209.5, 160.0], "end_mm": [196.0, 209.5, 138.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [196.0, 206.0, 142.0], "text": "#16 (chữ T)", "color": "orange"},
            {"xyz_mm": [182.0, 208.0, 122.0], "text": "P02 + P06", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP01_CORNER_CLIP_WALL#0": [0.0, 0.0, 18.0],
            "SUP01_CORNER_CLIP_WALL#1": [0.0, 0.0, 18.0],
            "SUP01B_T_CLIP_WALL#0": [0.0, 0.0, 18.0],
        },
        before_arrows_3d=[{"start_mm": [196.0, 209.5, 168.0], "end_mm": [196.0, 209.5, 138.0]}],
    ),
    step_def(
        10, 2,
        "Khóa 2x kẹp góc tường thấp [#17] ở 2 góc mặt tiền P05",
        "Trượt 2 kẹp góc thấp [#17] (SUP02) từ trên xuống khóa chặt góc trước-trái (P03-P05) và góc trước-phải (P04-P05) tại Z=34 mm.",
        "Số khắc 17 nằm trên mặt ngoài; ấn kịch vai để cố định hai góc mặt tiền vuông vắn 90°.",
        ["SUP02_CORNER_CLIP_LOW#0", "SUP02_CORNER_CLIP_LOW#1"],
        CAM_ISO_MAIN,
        closeup_cam([272.0, 112.0, 32.0], [56.0, -76.0, 52.0], 72.0),
        [272.0, 112.0, 32.0],
        {"min": [2.0, 106.0, 22.0], "max": [278.0, 124.0, 44.0]},
        arrows_3d=[
            {"start_mm": [8.0, 112.0, 66.0], "end_mm": [8.0, 112.0, 38.0], "label": "#17"},
            {"start_mm": [272.0, 112.0, 66.0], "end_mm": [272.0, 112.0, 38.0], "label": "#17"},
        ],
        main_labels_3d=[
            {"xyz_mm": [8.0, 112.0, 46.0], "text": "#17", "color": "orange"},
            {"xyz_mm": [272.0, 112.0, 46.0], "text": "#17", "color": "orange"},
        ],
        closeup_arrows_3d=[{"start_mm": [272.0, 112.0, 58.0], "end_mm": [272.0, 112.0, 37.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [272.0, 110.0, 40.0], "text": "#17", "color": "orange"},
            {"xyz_mm": [256.0, 111.0, 24.0], "text": "P05 + P04", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP02_CORNER_CLIP_LOW#0": [0.0, 0.0, 16.0],
            "SUP02_CORNER_CLIP_LOW#1": [0.0, 0.0, 16.0],
        },
        before_arrows_3d=[{"start_mm": [272.0, 112.0, 62.0], "end_mm": [272.0, 112.0, 36.0]}],
    ),
    # ================= CHAPTER 3: WALL LEDS, BUZZER & SENSORS (Steps 11-14) =================
    step_def(
        11, 3,
        "Lắp 2x đèn LED 5 mm (D0/D4) & khóa bằng 2x vòng giữ [#32]",
        "Đưa đầu bóng LED 5 mm qua lỗ trên vách ngăn [#11] (P06) tại Z=114 mm, rồi ép 2 vòng giữ [#32] khóa chặt 2 chốt mộng L1/L2.",
        "LED Phòng khách (D0, Y=145) chiếu sang TRÁI (-X); LED Phòng ngủ (D4, Y=171) chiếu sang PHẢI (+X). Nhớ chân dài (+), chân ngắn (-).",
        ["SUP17_LED5MM_RETAINING_COLLAR#0", "SUP17_LED5MM_RETAINING_COLLAR#1"],
        CAM_WALL_MID,
        closeup_cam([196.0, 158.0, 114.0], [64.0, -76.0, 42.0], 78.0),
        [196.0, 158.0, 114.0],
        {"min": [182.0, 134.0, 102.0], "max": [210.0, 184.0, 128.0]},
        new_modules=["HW_LED_LR", "HW_LED_BR"],
        module_labels=["2x Đèn LED 5 mm (Phòng khách D0 & Phòng ngủ D4)"],
        arrows_3d=[
            {"start_mm": [170.0, 145.0, 114.0], "end_mm": [191.0, 145.0, 114.0], "label": "#32"},
            {"start_mm": [222.0, 171.0, 114.0], "end_mm": [201.0, 171.0, 114.0], "label": "#32"},
        ],
        main_labels_3d=[
            {"xyz_mm": [186.0, 145.0, 124.0], "text": "#32 (PK)", "color": "orange"},
            {"xyz_mm": [206.0, 171.0, 124.0], "text": "#32 (PN)", "color": "orange"},
        ],
        closeup_arrows_3d=[
            {"start_mm": [174.0, 145.0, 114.0], "end_mm": [191.0, 145.0, 114.0]},
            {"start_mm": [218.0, 171.0, 114.0], "end_mm": [201.0, 171.0, 114.0]},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [186.0, 145.0, 122.0], "text": "#32 D0 (-X)", "color": "orange"},
            {"xyz_mm": [205.0, 171.0, 122.0], "text": "#32 D4 (+X)", "color": "orange"},
        ],
        before_offsets_mm={
            "SUP17_LED5MM_RETAINING_COLLAR#0": [-12.0, 0.0, 0.0],
            "HW_LED_LR": [-8.0, 0.0, 0.0],
            "SUP17_LED5MM_RETAINING_COLLAR#1": [12.0, 0.0, 0.0],
            "HW_LED_BR": [8.0, 0.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [172.0, 145.0, 114.0], "end_mm": [192.0, 145.0, 114.0]}],
    ),
    step_def(
        12, 3,
        "Lắp còi báo động 5V TMB12A05 & khóa vòng chụp [#33] sau P05",
        "Đặt còi 5V áp vào lỗ âm thanh trên đỉnh trụ tường [#09] (X=196, Z=118), rồi ấn vòng chụp [#33] từ mặt trong (+Y -> -Y) khóa 2 chốt B1-B1.",
        "Lỗ phát âm (có dấu +) quay ra phía trước (-Y); 2 chân còi thò qua lỗ mặt sau vòng [#33] để cắm dây J6.",
        ["SUP18_BUZZER_SNAP_COLLAR#0"],
        CAM_WALL_FRONT_IN,
        closeup_cam([196.0, 118.0, 118.0], [52.0, 68.0, 32.0], 66.0),
        [196.0, 118.0, 118.0],
        {"min": [184.0, 108.0, 104.0], "max": [208.0, 128.0, 132.0]},
        new_modules=["HW_BUZZER"],
        module_labels=["Còi báo động chủ động 5V TMB12A05 (D8 · J6)"],
        turn_model="XOAY NHÌN MẶT TRONG TƯỜNG P05",
        arrows_3d=[{"start_mm": [196.0, 148.0, 118.0], "end_mm": [196.0, 124.0, 118.0], "label": "#33"}],
        main_labels_3d=[{"xyz_mm": [196.0, 124.0, 128.0], "text": "#33 (Còi)", "color": "orange"}],
        closeup_arrows_3d=[{"start_mm": [196.0, 140.0, 118.0], "end_mm": [196.0, 124.0, 118.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [196.0, 124.0, 128.0], "text": "#33", "color": "orange"},
            {"xyz_mm": [196.0, 112.0, 108.0], "text": "Trụ #09", "color": "blue"},
        ],
        before_offsets_mm={"SUP18_BUZZER_SNAP_COLLAR#0": [0.0, 14.0, 0.0], "HW_BUZZER": [0.0, 8.0, 0.0]},
        before_arrows_3d=[{"start_mm": [196.0, 144.0, 118.0], "end_mm": [196.0, 116.0, 118.0]}],
    ),
    step_def(
        13, 3,
        "Lắp cảm biến nhiệt ẩm DHT11 (3.3V) vào giá gài [#27] trên P06",
        "Đặt module DHT11 vào giá gài [#27] (lưới xanh quay qua ô thoáng phòng khách -X), rồi ấn 2 chốt mộng vào vách [#11] tại Y=188, Z=76 mm.",
        "3 chân VCC/DATA/GND của DHT11 quay xuống dưới (-Z) thuận chiều đi dây về J13 (+3.3V). Tránh chạm nhiệt nguồn.",
        ["SUP12_DHT11_SNAP_CRADLE#0"],
        CAM_WALL_MID,
        closeup_cam([191.0, 188.0, 76.0], [56.0, -72.0, 40.0], 72.0),
        [191.0, 188.0, 76.0],
        {"min": [182.0, 172.0, 56.0], "max": [202.0, 204.0, 96.0]},
        new_modules=["HW_DHT11"],
        module_labels=["Cảm biến nhiệt độ - độ ẩm DHT11 (D2 · J13 · 3.3V)"],
        turn_model="XOAY LẠI MẶT TRƯỚC-PHẢI",
        arrows_3d=[{"start_mm": [162.0, 188.0, 76.0], "end_mm": [186.0, 188.0, 76.0], "label": "#27"}],
        main_labels_3d=[{"xyz_mm": [186.0, 188.0, 96.0], "text": "#27 (DHT11)", "color": "orange"}],
        closeup_arrows_3d=[{"start_mm": [168.0, 188.0, 76.0], "end_mm": [186.0, 188.0, 76.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [188.0, 188.0, 92.0], "text": "#27", "color": "orange"},
            {"xyz_mm": [197.0, 188.0, 62.0], "text": "Ô thoáng #11", "color": "blue"},
        ],
        before_offsets_mm={"SUP12_DHT11_SNAP_CRADLE#0": [-14.0, 0.0, 0.0], "HW_DHT11": [-14.0, 0.0, 0.0]},
        before_arrows_3d=[{"start_mm": [166.0, 188.0, 76.0], "end_mm": [192.0, 188.0, 76.0]}],
    ),
    step_def(
        14, 3,
        "Lắp cảm biến âm thanh KY-037 (3.3V) vào giá gài [#28] sau P05",
        "Đặt module KY-037 vào giá [#28] (đầu micro tròn quay ra lỗ Ø10.5 mm trên tường [#09]) rồi ép 2 chốt mộng vào mặt trong P05 tại X=164, Z=26 mm.",
        "Biến trở chỉnh ngưỡng màu xanh quay vào phòng khách (+Y) để dễ chỉnh bằng tua-vít; chỉ nối 3 dây (+3.3V, GND, DO -> J15).",
        ["SUP13_KY037_SNAP_CRADLE#0"],
        CAM_WALL_FRONT_IN,
        closeup_cam([164.0, 119.0, 26.0], [52.0, 70.0, 36.0], 74.0),
        [164.0, 119.0, 26.0],
        {"min": [138.0, 110.0, 10.0], "max": [190.0, 132.0, 44.0]},
        new_modules=["HW_KY037"],
        module_labels=["Cảm biến âm thanh KY-037 (D5 · J15 · 3.3V)"],
        turn_model="XOAY NHÌN MẶT TRONG TƯỜNG P05",
        arrows_3d=[{"start_mm": [164.0, 152.0, 26.0], "end_mm": [164.0, 126.0, 26.0], "label": "#28"}],
        main_labels_3d=[{"xyz_mm": [164.0, 126.0, 40.0], "text": "#28 (KY-037)", "color": "orange"}],
        closeup_arrows_3d=[{"start_mm": [164.0, 144.0, 26.0], "end_mm": [164.0, 126.0, 26.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [164.0, 124.0, 38.0], "text": "#28", "color": "orange"},
            {"xyz_mm": [152.0, 113.0, 18.0], "text": "Lỗ micro", "color": "blue"},
        ],
        before_offsets_mm={"SUP13_KY037_SNAP_CRADLE#0": [0.0, 14.0, 0.0], "HW_KY037": [0.0, 14.0, 0.0]},
        before_arrows_3d=[{"start_mm": [164.0, 146.0, 26.0], "end_mm": [164.0, 118.0, 26.0]}],
    ),
    # ================= CHAPTER 4: PACKED TECH BASE ON P01A (Steps 15-22) =================
    step_def(
        15, 4,
        "Cắm 4x chốt mộng rời [#19] (#0–#3) vùng bo mạch Hub trên P01A",
        "Ấn đứng 4 chốt mộng [#19] (6×6×3 mm) vào 4 rãnh góc vùng Hub trung tâm trên đế [#01] tại (49/139, 19.5/89.5 mm).",
        "Mặt đáy chốt chạm phẳng mặt bàn Z=-3.0 mm; phần mộng nhô lên đúng 3.0 mm phía trên sàn P01A để định vị khay #20.",
        [
            "SUP05B_CARRIER_TENON_PEG#0",
            "SUP05B_CARRIER_TENON_PEG#1",
            "SUP05B_CARRIER_TENON_PEG#2",
            "SUP05B_CARRIER_TENON_PEG#3",
        ],
        CAM_HUB,
        closeup_cam([49.0, 19.5, 2.0], [42.0, -56.0, 56.0], 54.0),
        [49.0, 19.5, 2.0],
        {"min": [40.0, 12.0, -3.0], "max": [148.0, 96.0, 8.0]},
        turn_model="XOAY LẠI MẶT TRƯỚC KHOANG KỸ THUẬT",
        arrows_3d=[
            {"start_mm": [49.0, 19.5, 28.0], "end_mm": [49.0, 19.5, 5.0], "label": "#19"},
            {"start_mm": [139.0, 19.5, 28.0], "end_mm": [139.0, 19.5, 5.0]},
            {"start_mm": [49.0, 89.5, 28.0], "end_mm": [49.0, 89.5, 5.0]},
            {"start_mm": [139.0, 89.5, 28.0], "end_mm": [139.0, 89.5, 5.0]},
        ],
        main_labels_3d=[{"xyz_mm": [94.0, 19.5, 16.0], "text": "4x #19", "color": "orange"}],
        closeup_arrows_3d=[{"start_mm": [49.0, 19.5, 20.0], "end_mm": [49.0, 19.5, 4.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [49.0, 19.5, 10.0], "text": "#19", "color": "orange"},
            {"xyz_mm": [58.0, 19.5, 1.0], "text": "Rãnh #01", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP05B_CARRIER_TENON_PEG#0": [0.0, 0.0, 12.0],
            "SUP05B_CARRIER_TENON_PEG#1": [0.0, 0.0, 12.0],
            "SUP05B_CARRIER_TENON_PEG#2": [0.0, 0.0, 12.0],
            "SUP05B_CARRIER_TENON_PEG#3": [0.0, 0.0, 12.0],
        },
        before_arrows_3d=[{"start_mm": [49.0, 19.5, 24.0], "end_mm": [49.0, 19.5, 3.0]}],
    ),
    step_def(
        16, 4,
        "Ấn khay [#20] (SUP06), cài PCB Hub DIY v3.1 & cắm NodeMCU v2",
        "Hạ khay [#20] chụp lên 4 chốt [#19] (nâng thoáng 10 mm dưới bo), ấn bo PCB Hub DIY v3.1 vào 4 ngàm đàn hồi rồi cắm NodeMCU v2 vào U1/U2.",
        "QUAN TRỌNG: Cổng Micro-USB của NodeMCU v2 PHẢI quay thẳng ra phía trước (-Y) đối diện cửa sổ trên mặt nạ P15; cầu đấu J1/J2 quay sang TRÁI (-X).",
        ["SUP06_HUB_PCB_SNAP_CARRIER#0"],
        CAM_HUB,
        closeup_cam([94.0, 54.5, 16.0], [58.0, -76.0, 62.0], 112.0),
        [94.0, 54.5, 16.0],
        {"min": [40.0, 10.0, 0.0], "max": [148.0, 98.0, 32.0]},
        new_modules=["HW_PCB", "HW_NODEMCU"],
        module_labels=[
            "Bo mạch PCB Hub DIY v3.1 (100×80 mm, tụ C1/C2/C8/C9)",
            "NodeMCU ESP8266 v2 Amica CP2102 (USB quay ra -Y)",
        ],
        arrows_3d=[
            {"start_mm": [94.0, 54.5, 58.0], "end_mm": [94.0, 54.5, 28.0], "label": "#20 + Hub"},
            {"start_mm": [92.4, 38.0, 23.0], "end_mm": [92.4, 18.0, 23.0], "color": "blue", "label": "USB (-Y)"},
        ],
        main_labels_3d=[
            {"xyz_mm": [94.0, 12.0, 12.0], "text": "#20", "color": "orange"},
            {"xyz_mm": [94.0, 62.0, 32.0], "text": "NodeMCU + PCB", "color": "emerald"},
        ],
        closeup_arrows_3d=[{"start_mm": [94.0, 54.5, 48.0], "end_mm": [94.0, 54.5, 26.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [52.0, 38.0, 18.0], "text": "J1/J2 (-X)", "color": "red"},
            {"xyz_mm": [92.4, 34.0, 24.0], "text": "Micro-USB (-Y)", "color": "blue"},
            {"xyz_mm": [132.0, 18.0, 8.0], "text": "#20", "color": "orange"},
        ],
        before_offsets_mm={
            "SUP06_HUB_PCB_SNAP_CARRIER#0": [0.0, 0.0, 8.0],
            "HW_PCB": [0.0, 0.0, 18.0],
            "HW_NODEMCU": [0.0, 0.0, 30.0],
        },
        before_arrows_3d=[{"start_mm": [94.0, 54.5, 58.0], "end_mm": [94.0, 54.5, 16.0]}],
    ),
    step_def(
        17, 4,
        "Cắm 4x chốt [#19] (#4–#7) & ấn khay đôi Relay [#21] (SUP07)",
        "Cắm 4 chốt [#19] vào 4 rãnh vùng Relay trên đế [#02], rồi ấn thẳng khay đôi [#21] (có vách cách điện 2.0 mm ở giữa) chụp xuống khóa chặt.",
        "Số khắc 21 nằm trên mặt hông trước (-Y) dễ quan sát; 2 khoang xếp sát nhau (sau = Relay 1 Bơm, trước = Relay 2 Loa).",
        [
            "SUP05B_CARRIER_TENON_PEG#4",
            "SUP05B_CARRIER_TENON_PEG#5",
            "SUP05B_CARRIER_TENON_PEG#6",
            "SUP05B_CARRIER_TENON_PEG#7",
            "SUP07_DUAL_RELAY_CADDY#0",
        ],
        CAM_RELAYS,
        closeup_cam([179.2, 67.1, 8.0], [52.0, -68.0, 56.0], 84.0),
        [179.2, 67.1, 8.0],
        {"min": [150.0, 36.0, -3.0], "max": [208.0, 98.0, 16.0]},
        arrows_3d=[{"start_mm": [179.2, 67.1, 42.0], "end_mm": [179.2, 67.1, 14.0], "label": "#21 + 4x #19"}],
        main_labels_3d=[
            {"xyz_mm": [179.2, 38.0, 14.0], "text": "#21", "color": "orange"},
            {"xyz_mm": [163.2, 52.9, 6.0], "text": "4x #19", "color": "navy"},
        ],
        closeup_arrows_3d=[{"start_mm": [179.2, 67.1, 34.0], "end_mm": [179.2, 67.1, 12.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [179.2, 38.0, 10.0], "text": "#21 (mặt -Y)", "color": "orange"},
            {"xyz_mm": [179.2, 67.1, 14.0], "text": "Vách 2 mm", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP05B_CARRIER_TENON_PEG#4": [0.0, 0.0, 6.0],
            "SUP05B_CARRIER_TENON_PEG#5": [0.0, 0.0, 6.0],
            "SUP05B_CARRIER_TENON_PEG#6": [0.0, 0.0, 6.0],
            "SUP05B_CARRIER_TENON_PEG#7": [0.0, 0.0, 6.0],
            "SUP07_DUAL_RELAY_CADDY#0": [0.0, 0.0, 18.0],
        },
        before_arrows_3d=[{"start_mm": [179.2, 67.1, 38.0], "end_mm": [179.2, 67.1, 6.0]}],
    ),
    step_def(
        18, 4,
        "Cài Relay 1 (xanh D6) & Relay 2 (đỏ D7, jumper H) vào khay [#21]",
        "Ấn Relay 1 xanh (Bơm D6) vào khoang SAU (Y=81.3) và Relay 2 đỏ opto (Loa D7) vào khoang TRƯỚC (Y=52.9) của khay đôi [#21].",
        "Đầu chân điều khiển 3 pin quay sang TRÁI (-X, hướng về J7/J9 trên PCB Hub); cầu đấu vít COM/NO quay sang PHẢI (+X). Jumper Relay 2 đặt chữ H!",
        [],
        CAM_RELAYS,
        closeup_cam([179.2, 67.1, 16.0], [52.0, -68.0, 56.0], 86.0),
        [179.2, 67.1, 16.0],
        {"min": [152.0, 38.0, 4.0], "max": [206.0, 96.0, 28.0]},
        new_modules=["HW_RELAY1", "HW_RELAY2"],
        module_labels=[
            "Relay 1 xanh 5V 1 kênh (Bơm D6 · khoang sau)",
            "Relay 2 đỏ opto 5V (Loa D7 · khoang trước · Jumper H)",
        ],
        arrows_3d=[
            {"start_mm": [179.2, 81.3, 46.0], "end_mm": [179.2, 81.3, 26.0], "label": "Relay 1"},
            {"start_mm": [179.2, 52.9, 46.0], "end_mm": [179.2, 52.9, 26.0], "label": "Relay 2"},
        ],
        main_labels_3d=[
            {"xyz_mm": [179.2, 81.3, 28.0], "text": "RLY1 (Bơm)", "color": "blue"},
            {"xyz_mm": [179.2, 52.9, 28.0], "text": "RLY2 (Jmp H)", "color": "red"},
        ],
        closeup_arrows_3d=[
            {"start_mm": [179.2, 81.3, 38.0], "end_mm": [179.2, 81.3, 24.0]},
            {"start_mm": [179.2, 52.9, 38.0], "end_mm": [179.2, 52.9, 24.0]},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [160.0, 81.3, 18.0], "text": "IN -> J7", "color": "blue"},
            {"xyz_mm": [160.0, 52.9, 18.0], "text": "IN -> J9", "color": "red"},
            {"xyz_mm": [196.0, 67.1, 18.0], "text": "COM/NO (+X)", "color": "emerald"},
        ],
        before_offsets_mm={"HW_RELAY1": [0.0, 0.0, 14.0], "HW_RELAY2": [0.0, 0.0, 14.0]},
        before_arrows_3d=[{"start_mm": [179.2, 67.1, 40.0], "end_mm": [179.2, 67.1, 16.0]}],
    ),
    step_def(
        19, 4,
        "Cắm 2x chốt [#19] (#8–#9), ấn khay [#22] & cài mạch loa PAM8403",
        "Cắm 2 chốt [#19] ở góc trước-phải P01A (Y=18.5), ấn khay [#22] chụp xuống rồi cài mạch khuếch đại loa PAM8403 vào hốc đàn hồi.",
        "Số khắc 22 quay ra mặt trước (-Y); ngõ loa L_OUT+/L_OUT- quay sang trái (-X) gần sát vị trí Loa 28 mm trên mặt nạ P15.",
        ["SUP05B_CARRIER_TENON_PEG#8", "SUP05B_CARRIER_TENON_PEG#9", "SUP08_PAM8403_SNAP_TRAY#0"],
        CAM_RIGHT_BAY,
        closeup_cam([230.4, 18.5, 6.0], [46.0, -58.0, 50.0], 62.0),
        [230.4, 18.5, 6.0],
        {"min": [210.0, 4.0, -3.0], "max": [250.0, 32.0, 14.0]},
        new_modules=["HW_PAM8403"],
        module_labels=["Mạch khuếch đại âm thanh mini PAM8403 (J11/J12)"],
        arrows_3d=[{"start_mm": [230.4, 18.5, 36.0], "end_mm": [230.4, 18.5, 11.0], "label": "#22 + PAM"}],
        main_labels_3d=[{"xyz_mm": [230.4, 18.5, 16.0], "text": "#22 (PAM8403)", "color": "orange"}],
        closeup_arrows_3d=[{"start_mm": [230.4, 18.5, 28.0], "end_mm": [230.4, 18.5, 9.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [230.4, 7.0, 6.0], "text": "#22", "color": "orange"},
            {"xyz_mm": [230.4, 18.5, 12.0], "text": "PAM8403", "color": "emerald"},
        ],
        before_offsets_mm={
            "SUP05B_CARRIER_TENON_PEG#8": [0.0, 0.0, 5.0],
            "SUP05B_CARRIER_TENON_PEG#9": [0.0, 0.0, 5.0],
            "SUP08_PAM8403_SNAP_TRAY#0": [0.0, 0.0, 12.0],
            "HW_PAM8403": [0.0, 0.0, 22.0],
        },
        before_arrows_3d=[{"start_mm": [230.4, 18.5, 34.0], "end_mm": [230.4, 18.5, 6.0]}],
    ),
    step_def(
        20, 4,
        "Cắm 2x chốt [#19] (#10–#11), ấn khay sàn [#29] & đặt mạch LM393",
        "Cắm 2 chốt [#19] tại Y=44.2 mm trên [#02], ấn khay sàn [#29] (SUP14B) rồi đặt nằm ngang mạch so sánh ẩm đất LM393 vào lòng khay.",
        "Số khắc 29 hướng ra mặt trước (-Y); biến trở xanh hướng lên trên dễ vặn chỉnh; 4 chân tín hiệu hướng sang trái (-X) về J14 (+3.3V).",
        ["SUP05B_CARRIER_TENON_PEG#10", "SUP05B_CARRIER_TENON_PEG#11", "SUP14B_LM393_BASE_TRAY#0"],
        CAM_RIGHT_BAY,
        closeup_cam([230.6, 44.2, 8.0], [46.0, -58.0, 50.0], 64.0),
        [230.6, 44.2, 8.0],
        {"min": [210.0, 32.0, -3.0], "max": [252.0, 56.0, 18.0]},
        new_modules=["HW_LM393"],
        module_labels=["Mạch so sánh độ ẩm đất LM393 (A0 · J14 · 3.3V)"],
        arrows_3d=[{"start_mm": [230.6, 44.2, 38.0], "end_mm": [230.6, 44.2, 16.0], "label": "#29 + LM393"}],
        main_labels_3d=[{"xyz_mm": [230.6, 44.2, 20.0], "text": "#29 (LM393)", "color": "orange"}],
        closeup_arrows_3d=[{"start_mm": [230.6, 44.2, 30.0], "end_mm": [230.6, 44.2, 14.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [230.6, 35.0, 8.0], "text": "#29", "color": "orange"},
            {"xyz_mm": [230.6, 44.2, 16.0], "text": "LM393 (3.3V)", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP05B_CARRIER_TENON_PEG#10": [0.0, 0.0, 5.0],
            "SUP05B_CARRIER_TENON_PEG#11": [0.0, 0.0, 5.0],
            "SUP14B_LM393_BASE_TRAY#0": [0.0, 0.0, 12.0],
            "HW_LM393": [0.0, 0.0, 22.0],
        },
        before_arrows_3d=[{"start_mm": [230.6, 44.2, 36.0], "end_mm": [230.6, 44.2, 8.0]}],
    ),
    step_def(
        21, 4,
        "Cắm 2x chốt [#19] (#12–#13), ấn giá bơm [#30] & đặt Bơm chìm 5V",
        "Cắm 2 chốt [#19] tại Y=74.4 mm trên [#02], ấn giá kẹp ngang [#30] (SUP15B) rồi đặt máy bơm chìm 5V nằm ngang (vòi nước thò qua khe +X).",
        "Demo 2 bỏ bể nước rời — giá [#30] giữ gọn thân bơm trên P01A; khe ống nước Ø10.4 mm quay sang PHẢI (+X) ra mép đế; dây nguồn bơm đi về trái (-X).",
        ["SUP05B_CARRIER_TENON_PEG#12", "SUP05B_CARRIER_TENON_PEG#13", "SUP15B_PUMP_CRADLE#0"],
        CAM_RIGHT_BAY,
        closeup_cam([237.9, 74.4, 16.0], [52.0, -64.0, 52.0], 78.0),
        [237.9, 74.4, 16.0],
        {"min": [210.0, 56.0, -3.0], "max": [272.0, 92.0, 36.0]},
        new_modules=["HW_PUMP"],
        module_labels=["Bơm chìm mini 5V (J2 · D6) + ống silicon ra hướng +X"],
        arrows_3d=[
            {"start_mm": [237.9, 74.4, 52.0], "end_mm": [237.9, 74.4, 30.0], "label": "#30 + Bơm"},
            {"start_mm": [262.0, 74.4, 16.8], "end_mm": [282.0, 74.4, 16.8], "color": "blue", "label": "Ống +X"},
        ],
        main_labels_3d=[{"xyz_mm": [237.9, 74.4, 34.0], "text": "#30 (Bơm 5V)", "color": "orange"}],
        closeup_arrows_3d=[
            {"start_mm": [237.9, 74.4, 42.0], "end_mm": [237.9, 74.4, 28.0]},
            {"start_mm": [258.0, 74.4, 16.8], "end_mm": [276.0, 74.4, 16.8], "color": "blue"},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [237.9, 59.0, 12.0], "text": "#30", "color": "orange"},
            {"xyz_mm": [268.0, 74.4, 24.0], "text": "Khe ống +X", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP05B_CARRIER_TENON_PEG#12": [0.0, 0.0, 5.0],
            "SUP05B_CARRIER_TENON_PEG#13": [0.0, 0.0, 5.0],
            "SUP15B_PUMP_CRADLE#0": [0.0, 0.0, 14.0],
            "HW_PUMP": [0.0, 0.0, 28.0],
        },
        before_arrows_3d=[{"start_mm": [237.9, 74.4, 50.0], "end_mm": [237.9, 74.4, 16.0]}],
    ),
    step_def(
        22, 4,
        "Cắm chốt [#19] (#14), ấn kẹp đứng [#34] & cắm đầu dò đất YL-69",
        "Cắm chốt cuối cùng [#19] (#14) tại mép phải (261.4, 33.0), ấn kẹp đứng [#34] (SUP19) rồi cắm thẳng đầu dò 2 nhánh YL-69 vào khe đứng.",
        "Số khắc 34 ở mặt hông trái (-X); 2 chân cắm dây của đầu dò YL-69 nằm phía trên cao (Z~60 mm) để nối 2 dây ngắn 5.8 cm sang LM393.",
        ["SUP05B_CARRIER_TENON_PEG#14", "SUP19_SOIL_PROBE_CLIP#0"],
        CAM_RIGHT_BAY,
        closeup_cam([261.4, 33.0, 24.0], [48.0, -64.0, 48.0], 78.0),
        [261.4, 33.0, 24.0],
        {"min": [250.0, 18.0, -3.0], "max": [274.0, 50.0, 68.0]},
        new_modules=["HW_SOIL_PROBE"],
        module_labels=["Đầu dò độ ẩm đất 2 nhánh YL-69 (nối LM393)"],
        arrows_3d=[{"start_mm": [261.4, 33.0, 86.0], "end_mm": [261.4, 33.0, 66.0], "label": "#34 + YL-69"}],
        main_labels_3d=[{"xyz_mm": [261.4, 33.0, 68.0], "text": "#34 (YL-69)", "color": "orange"}],
        closeup_arrows_3d=[{"start_mm": [261.4, 33.0, 72.0], "end_mm": [261.4, 33.0, 56.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [255.0, 33.0, 12.0], "text": "#34", "color": "orange"},
            {"xyz_mm": [261.4, 33.0, 62.0], "text": "YL-69", "color": "emerald"},
        ],
        before_offsets_mm={
            "SUP05B_CARRIER_TENON_PEG#14": [0.0, 0.0, 5.0],
            "SUP19_SOIL_PROBE_CLIP#0": [0.0, 0.0, 14.0],
            "HW_SOIL_PROBE": [0.0, 0.0, 26.0],
        },
        before_arrows_3d=[{"start_mm": [261.4, 33.0, 80.0], "end_mm": [261.4, 33.0, 26.0]}],
    ),
    # ================= CHAPTER 5 (HIGHLIGHT): MAIN DOOR + COAXIAL SERVO SG90 (13 STEPS: 23-35) =================
    step_def(
        23, 5,
        "Lắp kệ Servo [#12] (P07) lên khe đỉnh khung cửa P05 (Z=108.5)",
        "Trượt ngàm rộng 30 mm của kệ [#12] từ mặt trong (+Y -> -Y) vào khe đỉnh khung cửa [#09] (S1-S1). Kệ tháo trượt nhanh khi bảo trì.",
        "QUAN TRỌNG: 2 vấu cữ chặn đúc liền (-2° hộp, +92° trụ Ø3 mm) PHẢI QUAY XUỐNG DƯỚI (-Z); mặt đáy khắc số 12 ở mặt dưới kệ.",
        ["P07_SERVO_SHELF#0"],
        CAM_DOOR_TOP_ISO,
        closeup_cam([68.0, 119.0, 108.0], [58.0, -72.0, -34.0], 72.0),
        [68.0, 119.0, 110.0],
        {"min": [40.0, 107.0, 96.0], "max": [96.0, 143.0, 120.0]},
        arrows_3d=[{"start_mm": [68.0, 151.0, 110.0], "end_mm": [68.0, 123.0, 110.0], "label": "#12"}],
        main_labels_3d=[{"xyz_mm": [68.0, 124.0, 116.0], "text": "#12 (P07)", "color": "blue"}],
        closeup_arrows_3d=[{"start_mm": [68.0, 141.0, 110.0], "end_mm": [68.0, 117.0, 110.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [68.0, 115.0, 112.0], "text": "#12 (S1)", "color": "blue"},
            {"xyz_mm": [87.0, 115.5, 103.0], "text": "Cữ -2°", "color": "red"},
            {"xyz_mm": [68.3, 133.0, 99.0], "text": "Cữ +92°", "color": "red"},
        ],
        before_offsets_mm={"P07_SERVO_SHELF#0": [0.0, 18.0, 0.0]},
        before_arrows_3d=[{"start_mm": [68.0, 144.0, 110.0], "end_mm": [68.0, 115.0, 110.0]}],
        before_labels_3d=[
            {"xyz_mm": [68.0, 131.0, 112.0], "text": "#12", "color": "blue"},
            {"xyz_mm": [68.0, 111.0, 112.0], "text": "Khe #09", "color": "orange"},
        ],
    ),
    step_def(
        24, 5,
        "Đặt thân Servo SG90 lật ngược vào hốc kệ [#12]",
        "Hạ thân Servo SG90 lật ngược vào lỗ khoét 23.3×12.7 mm trên kệ [#12]: 2 tai nhựa tựa phẳng mặt trên kệ (Z=111.5 mm).",
        "Trục răng cưa Ø4.8 mm quay XUỐNG DƯỚI lệch về bên PHẢI (+X, đúng tâm trục X=73.0, Y=120.5); bó dây 3 màu đi ra bên TRÁI (-X).",
        [],
        CAM_DOOR_TOP_ISO,
        closeup_cam([67.5, 120.5, 115.0], [56.0, -72.0, 44.0], 68.0),
        [67.5, 120.5, 116.0],
        {"min": [41.0, 107.0, 98.0], "max": [96.0, 141.0, 134.0]},
        new_modules=["HW_SG90"],
        module_labels=["Servo SG90 9g (D1 · J3 · đặt lật ngược trục xuống -Z)"],
        arrows_3d=[
            {"start_mm": [67.5, 120.5, 148.0], "end_mm": [67.5, 120.5, 130.0], "label": "SG90"},
            {"start_mm": [54.0, 120.5, 124.0], "end_mm": [42.0, 120.5, 124.0], "color": "blue"},
        ],
        main_labels_3d=[{"xyz_mm": [67.5, 120.5, 134.0], "text": "SG90 (Dây -X)", "color": "blue"}],
        closeup_arrows_3d=[
            {"start_mm": [73.0, 120.5, 108.0], "end_mm": [73.0, 120.5, 98.0]},
            {"start_mm": [54.0, 120.5, 124.2], "end_mm": [43.0, 120.5, 124.2], "color": "blue"},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [73.0, 120.5, 100.0], "text": "Trục (73, 120.5)", "color": "red"},
            {"xyz_mm": [46.0, 120.5, 127.0], "text": "Dây ra -X", "color": "blue"},
        ],
        before_offsets_mm={"HW_SG90": [0.0, 0.0, 16.0]},
        before_arrows_3d=[{"start_mm": [67.5, 120.5, 148.0], "end_mm": [67.5, 120.5, 122.0]}],
    ),
    step_def(
        25, 5,
        "Khóa 2 tai Servo SG90 bằng ngàm chụp [#26] (SUP11)",
        "Úp ngàm chụp [#26] thẳng từ trên xuống ôm thân xanh SG90, ép 2 chốt mộng vào 2 rãnh trái/phải trên kệ [#12] (S2-S2, S3-S3).",
        "Cửa sổ chữ U hở quay ra phía trước (-Y) tránh chạm P05; sống lưng phẳng khắc số 26 quay ra phía sau (+Y).",
        ["SUP11_SG90_SNAP_SADDLE#0"],
        CAM_DOOR_TOP_ISO,
        closeup_cam([67.5, 120.5, 114.0], [54.0, -70.0, 44.0], 68.0),
        [67.5, 120.5, 114.0],
        {"min": [41.0, 109.0, 104.0], "max": [94.0, 139.0, 134.0]},
        arrows_3d=[{"start_mm": [67.5, 120.5, 146.0], "end_mm": [67.5, 120.5, 118.0], "label": "#26"}],
        main_labels_3d=[{"xyz_mm": [67.5, 120.5, 126.0], "text": "#26", "color": "orange"}],
        closeup_arrows_3d=[
            {"start_mm": [46.5, 120.5, 132.0], "end_mm": [46.5, 120.5, 115.0]},
            {"start_mm": [86.5, 120.5, 132.0], "end_mm": [86.5, 120.5, 115.0]},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [46.5, 118.0, 116.0], "text": "#26 (S2)", "color": "orange"},
            {"xyz_mm": [86.5, 118.0, 116.0], "text": "#26 (S3)", "color": "orange"},
        ],
        before_offsets_mm={"SUP11_SG90_SNAP_SADDLE#0": [0.0, 0.0, 16.0]},
        before_arrows_3d=[{"start_mm": [46.5, 120.5, 134.0], "end_mm": [46.5, 120.5, 111.5]}],
    ),
    step_def(
        26, 5,
        "Luồn dây đuôi Servo SG90 (15.7 cm) qua lỗ Cable_Servo_D1 về J3",
        "Luồn bó 3 dây đuôi sẵn của SG90 (dài 25 cm — tuyến Demo 2 chỉ cần 15.70–15.77 cm!) qua lỗ Ø10 mm (X=44, Z=110) xuống cắm thẳng cổng J3.",
        "Thứ tự 3 chân J3: J3.1 Cam (PWM D1/GPIO5), J3.2 Đỏ (+5V lọc tụ C1 470 uF), J3.3 Nâu/Đen (GND). Không cần dây nối dài!",
        [],
        CAM_DOOR_CABLE,
        closeup_cam([44.0, 111.0, 110.0], [48.0, -76.0, 40.0], 68.0),
        [44.0, 111.0, 110.0],
        {"min": [34.0, 60.0, 16.0], "max": [116.0, 130.0, 128.0]},
        wire_groups=["servo"],
        main_size=(1120, 1100),
        wiring_card={
            "group_title": "DÂY SERVO SG90 (D1 · J3)",
            "color": (29, 78, 216),
            "wires": [
                "W03 (Cam · 15.70 cm): J3.1 (D1/GPIO5) -> SG90 PWM",
                "W04 (Đỏ · 15.72 cm): J3.2 (+5V lọc C1) -> SG90 VCC",
                "W05 (Nâu/Đen · 15.77 cm): J3.3 (GND) -> SG90 GND",
            ],
            "note": "Dây đuôi SG90 sẵn 25 cm dư gọn để cắm thẳng vào J3 (luồn qua lỗ Ø10 mm X=44, Z=110 tránh cung quét cửa).",
        },
        arrows_3d=[
            {"start_mm": [54.0, 120.5, 124.0], "end_mm": [44.0, 110.0, 111.0], "color": "blue", "label": "W03-W05"},
            {"start_mm": [76.0, 96.0, 56.0], "end_mm": [102.0, 84.0, 28.0], "color": "blue"},
        ],
        closeup_arrows_3d=[{"start_mm": [54.0, 120.5, 122.0], "end_mm": [43.0, 108.0, 111.0], "color": "blue"}],
        closeup_labels_3d=[
            {"xyz_mm": [44.0, 110.0, 116.0], "text": "Lỗ Cable_Servo_D1", "color": "blue"},
            {"xyz_mm": [58.0, 120.5, 126.0], "text": "15.7 cm -> J3", "color": "orange"},
        ],
    ),
    step_def(
        27, 5,
        "BẮT BUỘC: Đưa Servo SG90 về góc 0° TRƯỚC KHI gắn tay đòn trắng",
        "KHÔNG gắn tay đòn vội. Cấp nguồn chạy firmware esp8266_smarthome.ino (tự gọi doorServo.write(0) lúc khởi động) hoặc bấm Đóng cửa trên Web UI.",
        "Chỉ dùng đúng góc trong repo: 0° (Đóng) và 90° (Mở). Khi khởi động hoặc ngoại tuyến (Addendum A3), firmware luôn tự khóa về 0°.",
        [],
        cam([166.0, 234.0, 92.0], [74.0, 120.5, 108.0], 112.0),
        cam([112.0, 169.0, 88.0], [74.0, 120.5, 102.0], 46.0),
        [73.0, 120.5, 101.0],
        {"min": [51.0, 107.0, 94.0], "max": [96.0, 137.0, 132.0]},
        main_size=(840, 1240),
        hide_keys=HIDE_BACK_FOR_DOOR,
        arrows_3d=[{"start_mm": [73.0, 143.0, 94.0], "end_mm": [73.0, 122.0, 101.0]}],
        closeup_labels_3d=[{"xyz_mm": [73.0, 120.5, 98.5], "text": "TRỤC 0° (CHƯA GẮN TAY ĐÒN)", "color": "red"}],
        special_layout="servo_zero_center",
    ),
    step_def(
        28, 5,
        "Chọn tay đòn trắng 1 nhánh và lắp lên trục răng SG90 ở góc 0°",
        "Chọn tay đòn trắng 1 nhánh (dài tâm-đầu 17.5 mm, rộng 4.5 mm, dày 1.6 mm). Khi trục đang ở 0°, ấn tay đòn hướng ngang sang phải (+X).",
        "Tay đòn nằm ngang song song mặt tường [#09] (P05) tại Z=99.3..100.9 mm, hướng thẳng về phía bản lề cánh cửa (+X).",
        [],
        cam([176.0, 237.0, 90.0], [78.0, 120.5, 104.0], 112.0),
        cam([116.0, 171.0, 88.0], [80.0, 120.5, 100.5], 48.0),
        [80.0, 120.5, 100.5],
        {"min": [62.0, 111.0, 94.0], "max": [100.0, 133.0, 114.0]},
        new_modules=["HW_SG90_HORN"],
        module_labels=["Tay đòn trắng 1 nhánh SG90 (17.5 × 4.5 × 1.6 mm)"],
        hide_keys=HIDE_BACK_FOR_DOOR,
        arrows_3d=[{"start_mm": [80.0, 120.5, 80.0], "end_mm": [80.0, 120.5, 98.0], "label": "Tay đòn 0°"}],
        closeup_arrows_3d=[
            {"start_mm": [73.0, 120.5, 86.0], "end_mm": [73.0, 120.5, 98.5]},
            {"start_mm": [77.0, 120.5, 97.5], "end_mm": [91.0, 120.5, 97.5], "color": "emerald"},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [70.0, 120.5, 103.0], "text": "Tâm 0°", "color": "blue"},
            {"xyz_mm": [88.0, 120.5, 96.0], "text": "Hướng +X", "color": "emerald"},
        ],
        before_offsets_mm={"HW_SG90_HORN": [0.0, 0.0, -10.0]},
        before_arrows_3d=[{"start_mm": [73.0, 120.5, 84.0], "end_mm": [73.0, 120.5, 99.0]}],
    ),
    step_def(
        29, 5,
        "Phân biệt [#24A]/[#24B] và cắm 2x lá [#24A] vào khung cửa [#09]",
        "Mỗi bộ bản lề [#24] gồm 2 lá khắc rõ mã: [#24A] (có chốt trục Ø2.7 mm) và [#24B] (có lỗ Ø3.0 mm). Cắm 2 lá [#24A] vào P05 tại Z=18 & Z=78 mm.",
        "Cắm từ mặt trong phòng khách (+Y -> -Y); đầu chốt trục Ø2.7 mm của cả 2 lá [#24A] đều hướng THẲNG LÊN TRÊN (+Z). Giữ 2 lá [#24B] cho Bước 30.",
        ["SUP10_DOOR_MORTISE_HINGE#0", "SUP10_DOOR_MORTISE_HINGE#1"],
        CAM_DOOR_INTERIOR_ISO,
        closeup_cam([71.0, 117.0, 78.0], [48.0, 62.0, 34.0], 52.0),
        [71.0, 117.0, 78.0],
        {"min": [60.0, 107.0, 10.0], "max": [84.0, 131.0, 88.0]},
        subpart_notes=["Lắp 2 lá khắc [#24A] vào khung #09 ở bước này; giữ 2 lá [#24B] để lắp lên cánh cửa #13 trên bàn ở Bước 30."],
        hide_keys=HIDE_BACK_FOR_DOOR + ["SUP10_DOOR_MORTISE_HINGE#0:LeafB", "SUP10_DOOR_MORTISE_HINGE#1:LeafB"],
        render_new_keys_override=["SUP10_DOOR_MORTISE_HINGE#0:LeafA", "SUP10_DOOR_MORTISE_HINGE#1:LeafA"],
        turn_model="XOAY NHÌN MẶT TRONG KHUNG CỬA",
        arrows_3d=[
            {"start_mm": [70.0, 147.0, 18.0], "end_mm": [70.0, 121.0, 18.0], "label": "#24A"},
            {"start_mm": [70.0, 147.0, 78.0], "end_mm": [70.0, 121.0, 78.0], "label": "#24A"},
        ],
        main_labels_3d=[
            {"xyz_mm": [66.0, 124.0, 84.0], "text": "#24A (Z=78)", "color": "orange"},
            {"xyz_mm": [66.0, 124.0, 24.0], "text": "#24A (Z=18)", "color": "orange"},
        ],
        closeup_arrows_3d=[
            {"start_mm": [70.0, 137.0, 78.0], "end_mm": [70.0, 121.0, 78.0]},
            {"start_mm": [73.0, 120.5, 78.0], "end_mm": [73.0, 120.5, 88.0], "color": "emerald"},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [69.0, 120.0, 83.0], "text": "#24A", "color": "orange"},
            {"xyz_mm": [77.0, 122.0, 84.0], "text": "Chốt +Z", "color": "emerald"},
        ],
        before_offsets_mm={
            "SUP10_DOOR_MORTISE_HINGE#0:LeafA": [0.0, 12.0, 0.0],
            "SUP10_DOOR_MORTISE_HINGE#1:LeafA": [0.0, 12.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [70.0, 139.0, 78.0], "end_mm": [70.0, 115.0, 78.0]}],
    ),
    step_def(
        30, 5,
        "Cụm phụ trên bàn (1/2): đặt cửa [#13] nằm ngang & gắn 2x lá [#24B]",
        "Đặt cánh cửa [#13] nằm ngang trên mặt bàn phẳng (mặt trong khắc số 13 ngửa lên trên), lật 180° hai lá [#24B] rồi ép xuống 2 rãnh H3/H4.",
        "Mặt ngoài cửa [#13] úp phẳng xuống bàn; 2 lá [#24B] xoay 180° để ống lỗ Ø3.0 mm hướng về đáy cửa, khớp đồng trục (73.0, 120.5).",
        ["P08_DOOR_LEAF#0"],
        CAM_DOOR_WORKBENCH_HINGE,
        cam([28.0, -13.0, 62.0], [78.0, 35.0, 8.0], 44.0),
        [78.0, 118.0, 78.0],
        {"min": [68.0, 107.0, 2.0], "max": [134.0, 133.0, 102.0]},
        subassembly_only=True,
        subassembly_prev_keys=[],
        group_transform=DOOR_WORKBENCH_TRANSFORM,
        workbench_plane=DOOR_WORKBENCH_PLANE,
        subpart_notes=["Kèm 2x lá khắc [#24B] đã tách từ bộ [#24] ở Bước 29 (không tính trùng vào 53 chi tiết)."],
        render_new_keys_override=[
            "P08_DOOR_LEAF#0",
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB",
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB",
        ],
        turn_model="CỤM PHỤ TRÊN BÀN · MẶT TRONG #13 NGỬA LÊN",
        arrows_3d=[
            {"start_mm": [79.5, 143.0, 18.0], "end_mm": [79.5, 121.0, 18.0], "label": "#24B"},
            {"start_mm": [79.5, 143.0, 78.0], "end_mm": [79.5, 121.0, 78.0], "label": "#24B"},
        ],
        main_labels_3d=[
            {"xyz_mm": [108.0, 115.0, 50.0], "text": "#13 (P08)", "color": "blue"},
            {"xyz_mm": [79.5, 124.0, 78.0], "text": "#24B", "color": "orange"},
        ],
        closeup_arrows_3d=[{"start_mm": [79.5, 137.0, 78.0], "end_mm": [79.5, 120.0, 78.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [79.5, 122.0, 84.0], "text": "#24B lật 180°", "color": "orange"},
            {"xyz_mm": [79.5, 113.0, 72.0], "text": "Rãnh #13", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB": [0.0, 14.0, 0.0],
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB": [0.0, 14.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [79.5, 138.0, 78.0], "end_mm": [79.5, 115.0, 78.0]}],
    ),
    step_def(
        31, 5,
        "Cụm phụ trên bàn (2/2): gắn ngàm chữ U [#25] lên đỉnh cửa [#13]",
        "Giữ nguyên cánh cửa [#13] nằm ngang trên bàn (đã có 2x #24B); ép chốt mộng của ngàm chữ U [#25] (SUP10B) vào rãnh đỉnh U1.",
        "Rãnh chữ U rộng 4.9 mm mở về phía đỉnh cửa (+Z khi dựng đứng); trụ chặn -2° cao 11.5 mm nằm phía bên phải (+X).",
        ["SUP10B_DOOR_HORN_COUPLER#0"],
        CAM_DOOR_WORKBENCH_COUPLER,
        cam([40.0, -33.0, 62.0], [83.0, 15.0, 14.0], 48.0),
        [83.5, 119.0, 97.5],
        {"min": [72.0, 107.0, 88.0], "max": [100.0, 133.0, 108.0]},
        subassembly_only=True,
        subassembly_prev_keys=[
            "P08_DOOR_LEAF#0",
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB",
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB",
        ],
        group_transform=DOOR_WORKBENCH_TRANSFORM,
        workbench_plane=DOOR_WORKBENCH_PLANE,
        turn_model="TIẾP TỤC CỤM PHỤ TRÊN BÀN",
        arrows_3d=[{"start_mm": [84.0, 143.0, 97.5], "end_mm": [84.0, 123.0, 97.5], "label": "#25"}],
        main_labels_3d=[{"xyz_mm": [84.0, 124.0, 102.0], "text": "#25 (SUP10B)", "color": "orange"}],
        closeup_arrows_3d=[{"start_mm": [84.0, 137.0, 97.5], "end_mm": [84.0, 123.0, 97.5]}],
        closeup_labels_3d=[
            {"xyz_mm": [80.5, 120.5, 102.0], "text": "Rãnh U 4.9 mm", "color": "emerald"},
            {"xyz_mm": [87.5, 117.5, 105.0], "text": "Trụ -2° (#25)", "color": "red"},
        ],
        before_offsets_mm={"SUP10B_DOOR_HORN_COUPLER#0": [0.0, 14.0, 0.0]},
        before_arrows_3d=[{"start_mm": [84.0, 138.0, 97.5], "end_mm": [84.0, 115.0, 97.5]}],
    ),
    step_def(
        32, 5,
        "Treo cụm phụ cửa [#13] (đã có #24B & #25) lên chốt [#24A] & tay đòn",
        "Nhấc nguyên cụm phụ cánh cửa [#13] hạ thẳng 2 lỗ [#24B] lên 2 chốt [#24A] tại (73.0, 120.5), đồng thời đưa tay đòn trắng vào giữa rãnh U [#25].",
        "Mẹo thao tác thực tế: trượt nhẹ kệ [#12] ra sau ~10 mm để hạ [#24B] xuống chốt [#24A] rồi đẩy kệ [#12] về lại khớp rãnh U [#25] ở góc 0°.",
        [],
        CAM_DOOR_INTERIOR_ISO,
        closeup_cam([78.0, 120.5, 100.0], [46.0, 62.0, 28.0], 54.0),
        [78.0, 120.5, 100.0],
        {"min": [64.0, 107.0, 2.0], "max": [136.0, 135.0, 116.0]},
        render_prev_keys_drop=["P08_DOOR_LEAF#0", "SUP10B_DOOR_HORN_COUPLER#0"],
        render_new_keys_override=[
            "P08_DOOR_LEAF#0",
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB",
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB",
            "SUP10B_DOOR_HORN_COUPLER#0",
        ],
        subassembly_card={
            "title": "CỤM PHỤ ĐÃ LẮP XONG (BƯỚC 30–31)",
            "items": [
                "1x [#13] Cánh cửa chính P08 (PLATE04)",
                "2x [#24B] Lá bản lề cánh ở rãnh H3/H4",
                "1x [#25] Ngàm chữ U SUP10B ở đỉnh U1",
            ],
            "note": "Toàn bộ chi tiết đã kiểm kê ở Bước 29–31 (không tính trùng vào 53).",
        },
        turn_model="QUAY LẠI KHUNG NHÀ · TREO CỤM CỬA",
        hide_keys=HIDE_BACK_FOR_DOOR,
        arrows_3d=[
            {"start_mm": [73.0, 120.5, 92.0], "end_mm": [73.0, 120.5, 81.0], "label": "#24B -> #24A"},
            {"start_mm": [73.0, 120.5, 32.0], "end_mm": [73.0, 120.5, 21.0]},
            {"start_mm": [101.0, 120.5, 116.0], "end_mm": [83.0, 120.5, 101.0], "color": "emerald"},
        ],
        closeup_arrows_3d=[{"start_mm": [81.0, 120.5, 114.0], "end_mm": [81.0, 120.5, 101.0], "color": "emerald"}],
        closeup_labels_3d=[
            {"xyz_mm": [81.0, 120.5, 101.0], "text": "Tay đòn trong #25", "color": "emerald"},
            {"xyz_mm": [73.0, 120.5, 82.0], "text": "Trục #24A/#24B", "color": "blue"},
        ],
        before_offsets_mm={
            "P08_DOOR_LEAF#0": [0.0, 0.0, 8.0],
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB": [0.0, 0.0, 8.0],
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB": [0.0, 0.0, 8.0],
            "SUP10B_DOOR_HORN_COUPLER#0": [0.0, 0.0, 8.0],
            "P07_SERVO_SHELF#0": [0.0, 14.0, 0.0],
            "SUP11_SG90_SNAP_SADDLE#0": [0.0, 14.0, 0.0],
            "HW_SG90": [0.0, 14.0, 0.0],
            "HW_SG90_HORN": [0.0, 14.0, 0.0],
        },
        before_arrows_3d=[
            {"start_mm": [84.0, 120.5, 116.0], "end_mm": [84.0, 120.5, 104.0]},
            {"start_mm": [73.0, 141.0, 110.0], "end_mm": [73.0, 121.0, 110.0], "color": "blue"},
        ],
    ),
    step_def(
        33, 5,
        "Mặt cắt đứng 45° tại (X=73, Y=120.5) & chiếu cạnh cữ chặn -2°/+92°",
        "Đối chiếu mặt cắt đứng thật có gạch chéo 45° qua trục đồng tâm (73.0, 120.5 mm) thấy rõ khung [#09], cửa [#13], [#24A/#24B], [#25] & cữ -2°/+92° trên [#12].",
        "Hành trình chuẩn: 0° (Đóng) đến 90° (Mở); 2 vấu đúc liền dưới kệ [#12] chặn cơ khí ở -2° (trụ #25) và +92° (trụ Ø3 mm chặn tay đòn).",
        [],
        CAM_DOOR_SECTION_FRONT,
        CAM_DOOR_SIDE_STOPS,
        [73.0, 120.5, 102.0],
        {"min": [44.0, 107.0, 2.0], "max": [134.0, 141.0, 134.0]},
        special_layout="door_section_views",
    ),
    step_def(
        34, 5,
        "So sánh trạng thái Cửa Đóng 0° và Cửa Mở 90° vào phòng khách",
        "Quan sát cánh cửa [#13] xoay êm quanh trục (73.0, 120.5 mm) từ 0° (khít khung #09) vào phòng khách tới 90° (thoáng 30.2 mm tới tường sau P02, 0 va chạm).",
        "Cửa mở vào phòng khách (+Y). Kiểm tra bó dây SG90 đi sát lỗ bên trái (-X), tuyệt đối không võng vào cung quét R=58 mm.",
        [],
        CAM_DOOR_INTERIOR_ISO,
        cam([114.0, 177.0, 126.0], [74.0, 127.0, 100.0], 54.0),
        [91.0, 134.0, 62.0],
        {"min": [58.0, 107.0, 2.0], "max": [136.0, 184.0, 126.0]},
        door_angle_deg=90.0,
        hide_keys=HIDE_BACK_FOR_DOOR,
        special_layout="door_open_closed",
    ),
    step_def(
        35, 5,
        "Kiểm tra vận hành Cửa + Servo SG90 & Hộp 6 lỗi thường gặp",
        "Xoay nhẹ cửa [#13] bằng tay khi tắt nguồn (0°–90° trơn êm), rồi cấp nguồn kiểm tra mở/đóng trực tuyến trên Web UI (/ hoặc /wokwi).",
        "Bảo mật Addendum A3: khi mất mạng hoặc ngoại tuyến, firmware khóa cứng cửa ở 0° (HTTP 403 DOOR_OPEN_FORBIDDEN_OFFLINE).",
        [],
        CAM_DOOR_FRONT_ISO,
        cam([122.0, 185.0, 114.0], [80.0, 120.5, 100.0], 52.0),
        [76.0, 120.5, 102.0],
        {"min": [44.0, 107.0, 2.0], "max": [136.0, 141.0, 134.0]},
        main_size=(800, 820),
        hide_keys=HIDE_BACK_FOR_DOOR,
        special_layout="door_check_mistakes",
    ),
    # ================= CHAPTER 6: SINGLE-PIECE P15 FASCIA & 40-WIRE ROUTING (Steps 36-44) =================
    step_def(
        36, 6,
        "Cụm phụ trên bàn: lắp DC-022 [#31], LED 3 mm & Loa [#23] lên mặt nạ [#14]",
        "Đặt phẳng mặt nạ liền mảnh [#14] (206×47 mm, mặt sau ngửa lên bàn): luồn giắc DC-022 + khóa [#31], cài LED nguồn 3 mm, đặt Loa Ø28 mm + khóa [#23].",
        "Demo 2 dùng mặt nạ [#14] LIỀN MẢNH duy nhất (không cần ghép 2 nửa): giắc DC-022 & LED ở trái (X=22), cửa USB ở giữa, lưới 19 lỗ loa ở phải (X=183).",
        ["P15_TECH_FASCIA#0", "SUP16_DC022_STRAIN_RELIEF#0", "SUP09_SPEAKER_SNAP_RETAINER#0"],
        CAM_FASCIA_WORKBENCH,
        cam([220.0, -78.0, 62.0], [183.0, -24.0, 10.0], 68.0),
        [183.0, 10.0, 24.0],
        {"min": [4.0, 0.0, 0.0], "max": [210.0, 24.0, 48.0]},
        new_modules=["HW_DC_JACK", "HW_LED_PWR", "HW_SPEAKER"],
        module_labels=[
            "Giắc nguồn DC-022 5.5×2.1 mm + LED nguồn 3 mm",
            "Loa mini Ø28 mm 8 Ohm 0.5W",
        ],
        subassembly_only=True,
        subassembly_prev_keys=[],
        group_transform=FASCIA_WORKBENCH_TRANSFORM,
        workbench_plane=FASCIA_WORKBENCH_PLANE,
        turn_model="CỤM PHỤ MẶT NẠ [#14] NẰM NGANG TRÊN BÀN",
        arrows_3d=[
            {"start_mm": [22.0, 34.0, 22.0], "end_mm": [22.0, 14.0, 22.0], "label": "#31 (DC-022)"},
            {"start_mm": [183.0, 34.0, 24.0], "end_mm": [183.0, 14.0, 24.0], "label": "#23 (Loa)"},
        ],
        main_labels_3d=[
            {"xyz_mm": [107.0, 6.0, 8.0], "text": "#14 (P15 liền mảnh)", "color": "blue"},
            {"xyz_mm": [22.0, 16.0, 22.0], "text": "#31", "color": "orange"},
            {"xyz_mm": [183.0, 16.0, 24.0], "text": "#23", "color": "orange"},
        ],
        closeup_arrows_3d=[{"start_mm": [183.0, 30.0, 24.0], "end_mm": [183.0, 14.0, 24.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [183.0, 16.0, 32.0], "text": "#23", "color": "orange"},
            {"xyz_mm": [183.0, 10.0, 12.0], "text": "Loa 28 mm", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP16_DC022_STRAIN_RELIEF#0": [0.0, 14.0, 0.0],
            "SUP09_SPEAKER_SNAP_RETAINER#0": [0.0, 14.0, 0.0],
            "HW_SPEAKER": [0.0, 8.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [183.0, 32.0, 24.0], "end_mm": [183.0, 10.0, 24.0]}],
    ),
    step_def(
        37, 6,
        "Cắm nguyên cụm mặt nạ [#14] (đã gắn DC-022 & Loa) xuống rãnh P01A",
        "Nhấc nguyên cụm mặt nạ [#14] đã lắp sẵn DC-022 ([#31]), LED 3 mm và Loa ([#23]) cắm thẳng từ trên xuống hàng rãnh mép trước P01A (Y=3 mm).",
        "Đầu giắc DC-022 và lưới loa quay ra ngoài (-Y); cửa sổ chữ nhật giữa mặt nạ mở thẳng vào cổng Micro-USB của NodeMCU v2.",
        [],
        CAM_FASCIA,
        closeup_cam([107.0, 6.0, 18.0], [56.0, -78.0, 48.0], 98.0),
        [107.0, 6.0, 18.0],
        {"min": [2.0, 0.0, -3.0], "max": [212.0, 24.0, 50.0]},
        render_prev_keys_drop=["P15_TECH_FASCIA#0", "SUP16_DC022_STRAIN_RELIEF#0", "SUP09_SPEAKER_SNAP_RETAINER#0"],
        render_new_keys_override=["P15_TECH_FASCIA#0", "SUP16_DC022_STRAIN_RELIEF#0", "SUP09_SPEAKER_SNAP_RETAINER#0"],
        subassembly_card={
            "title": "CỤM MẶT NẠ ĐÃ LẮP XONG (BƯỚC 36)",
            "items": [
                "1x [#14] Mặt nạ kỹ thuật liền mảnh P15",
                "1x [#31] Vòng đỡ DC-022 + LED nguồn 3 mm",
                "1x [#23] Ngàm ép giữ Loa Ø28 mm",
            ],
            "note": "Toàn bộ chi tiết đã kiểm kê ở Bước 36 (không tính trùng vào 53).",
        },
        turn_model="QUAY LẠI MÔ HÌNH · CẮM MẶT NẠ [#14]",
        arrows_3d=[
            {"start_mm": [52.0, 4.5, 76.0], "end_mm": [52.0, 4.5, 49.0], "label": "#14"},
            {"start_mm": [162.0, 4.5, 76.0], "end_mm": [162.0, 4.5, 49.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [107.0, 4.5, 42.0], "end_mm": [107.0, 4.5, 16.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [94.0, 4.0, 26.0], "text": "Cửa USB NodeMCU", "color": "blue"},
            {"xyz_mm": [107.0, 4.0, 6.0], "text": "Rãnh P01A", "color": "orange"},
        ],
        before_offsets_mm={
            "P15_TECH_FASCIA#0": [0.0, 0.0, 18.0],
            "SUP16_DC022_STRAIN_RELIEF#0": [0.0, 0.0, 18.0],
            "SUP09_SPEAKER_SNAP_RETAINER#0": [0.0, 0.0, 18.0],
            "HW_DC_JACK": [0.0, 0.0, 18.0],
            "HW_LED_PWR": [0.0, 0.0, 18.0],
            "HW_SPEAKER": [0.0, 0.0, 18.0],
        },
        before_arrows_3d=[{"start_mm": [107.0, 4.5, 58.0], "end_mm": [107.0, 4.5, 22.0]}],
    ),
    step_def(
        38, 6,
        "Đi dây Nhóm 1: Nguồn 5V 2A (DC-022 -> J1 · 4.00–4.23 cm)",
        "Đấu 2 dây nguồn 22AWG W01 (Đỏ +5V · 4.23 cm) và W02 (Đen GND · 4.00 cm) từ giắc DC-022 vào cầu đấu vít J1 trên PCB Hub; thử cắm cáp Micro-USB.",
        "CẢNH BÁO: Kiểm tra đúng cực +5V vào J1.1 và GND vào J1.2. KHÔNG cấp adapter 5V qua J1 cùng lúc với cáp USB nạp code.",
        [],
        cam([225.0, -145.0, 185.0], [72.0, 44.0, 18.0], 210.0),
        closeup_cam([36.0, 30.0, 18.0], [48.0, -64.0, 52.0], 74.0),
        [36.0, 30.0, 18.0],
        {"min": [12.0, 2.0, 0.0], "max": [110.0, 72.0, 36.0]},
        wire_groups=["power"],
        wiring_card={
            "group_title": "NHÓM 1: NGUỒN DC-022 -> J1 (2 DÂY)",
            "color": (185, 28, 28),
            "wires": [
                "W01 (Đỏ · 4.23 cm · chuẩn 10 cm): DC-022 (+) -> J1.1 (+5V)",
                "W02 (Đen · 4.00 cm · chuẩn 10 cm): DC-022 (-) -> J1.2 (GND)",
                "Cửa P15 [#14]: Thoáng 110×22 mm cắm cáp Micro-USB NodeMCU",
            ],
            "note": "Bảo vệ nguồn trên PCB v3.1: C1/C2 470 uF + C3 100 nF + LED D3 xanh lá (5V) + LED D4 đỏ (trạng thái).",
        },
    ),
    step_def(
        39, 6,
        "Đi dây Nhóm 2: Relay 1 (D6) & Bơm chìm 5V (J7, J8, J2 · 7 dây)",
        "Cắm 3 dây điều khiển Relay 1 (W10–W12 · 5.57 cm -> J7), 2 dây đóng cắt COM/NO (W13–W14 · 15.5 cm -> J8) và 2 dây nguồn Bơm 5V (W15–W16 · 23.4 cm -> J2).",
        "Relay 1 nằm khoang sau khay [#21]; dây bơm đi gọn từ J2 vòng sang giá [#30]. Diode D1 (1N4007) chống xung ngược đã hàn sẵn trên PCB.",
        [],
        CAM_TECH_BASE,
        closeup_cam([188.0, 74.0, 16.0], [58.0, -72.0, 58.0], 112.0),
        [188.0, 74.0, 16.0],
        {"min": [45.0, 36.0, 0.0], "max": [265.0, 96.0, 38.0]},
        wire_groups=["pump"],
        wiring_card={
            "group_title": "NHÓM 2: RELAY 1 & BƠM CHÌM 5V (7 DÂY)",
            "color": (4, 120, 87),
            "wires": [
                "W10–W12 (5.57 cm · chuẩn 10 cm): J7 (VCC/GND/IN D6) -> Relay 1",
                "W13–W14 (15.46–15.49 cm · 20 cm): J8 (+5V/PUMP) -> COM / NO",
                "W15–W16 (23.23–23.39 cm · 30 cm): J2 (PUMP_OUT +/-) -> Bơm 5V",
            ],
            "note": "Firmware tự ngắt bơm tối đa 120 giây và tự tưới khi độ ẩm đất <40% (tắt khi >=70%).",
        },
    ),
    step_def(
        40, 6,
        "Đi dây Nhóm 3: Relay 2 (D7), PAM8403 & Loa Ø28 mm (J9..J12 · 11 dây)",
        "Cắm bó dây Relay 2 (W19–W21 · 4.49 cm -> J9; W22–W23 · 16.6 cm -> J10), nguồn/tín hiệu PAM8403 (W24–W27 · 16–18.9 cm -> J11/J12) và 2 dây loa BTL (4.7–5.9 cm).",
        "CẢNH BÁO: Ngõ loa L_OUT+/L_OUT- (W28–W29) là mạch cầu BTL, TUYỆT ĐỐI không nối GND; kiểm tra jumper Relay 2 đặt chữ H.",
        [],
        CAM_TECH_BASE,
        closeup_cam([206.0, 36.0, 14.0], [54.0, -68.0, 56.0], 108.0),
        [206.0, 36.0, 14.0],
        {"min": [80.0, 4.0, 0.0], "max": [250.0, 74.0, 34.0]},
        wire_groups=["audio"],
        wiring_card={
            "group_title": "NHÓM 3: RELAY 2, PAM8403 & LOA (11 DÂY)",
            "color": (126, 34, 206),
            "wires": [
                "W19–W21 (4.49 cm · chuẩn 10 cm): J9 (DC+/DC-/IN D7) -> Relay 2",
                "W22–W23 (16.44–16.60 cm · 20 cm): J10 -> Relay 2 COM / NO",
                "W24–W27 (15.97–18.88 cm · 20 cm): J11 (5V) & J12 (D3) -> PAM",
                "W28–W29 (4.72–5.92 cm · 10 cm): PAM L_OUT+/- -> Loa (BTL)",
            ],
            "note": "Tụ C6 100 nF + C9 100 uF (J11) và bộ lọc RC C4/R5/R6/C5 (J12) đã hàn sẵn trên PCB v3.1.",
        },
    ),
    step_def(
        41, 6,
        "Đi dây Nhóm 4: 2x Đèn LED 5 mm Phòng khách (J4) & Phòng ngủ (J5)",
        "Luồn cặp dây LED Phòng khách (W06–W07 · 20.25–20.78 cm -> J4) và Phòng ngủ (W08–W09 · 25.12–25.26 cm -> J5) qua lỗ sàn P05 xuống PCB Hub.",
        "Chú ý đúng chân Anode (+) dài và Cathode (-) ngắn: LED phòng ngủ đấu Active-LOW an toàn boot qua trở R2 220 Ohm trên PCB.",
        [],
        CAM_ISO_MAIN,
        closeup_cam([196.0, 158.0, 114.0], [62.0, -76.0, 48.0], 98.0),
        [196.0, 158.0, 114.0],
        {"min": [80.0, 65.0, 12.0], "max": [214.0, 184.0, 128.0]},
        wire_groups=["lights_led"],
        wiring_card={
            "group_title": "NHÓM 4: 2x ĐÈN LED 5 MM (4 DÂY)",
            "color": (161, 70, 8),
            "wires": [
                "W06–W07 (20.25–20.78 cm · 30 cm): J4 (LED_LR D0) -> LED PK",
                "W08–W09 (25.12–25.26 cm · 30 cm): J5 (LED_BR D4) -> LED PN",
            ],
            "note": "Điện trở R1/R2 220 Ohm và trở kéo lên R7 10k trên GPIO2 (D4) đã tích hợp trên PCB Hub.",
        },
    ),
    step_def(
        42, 6,
        "Đi dây Nhóm 5: Còi báo động 5V TMB12A05 (J6 · D8 · 2 dây)",
        "Luồn cặp dây còi W17 (Đỏ +5V · 22.48 cm) và W18 (Cam Q1 · 23.26 cm) từ sau vòng [#33] qua lỗ cáp trên P05 xuống cổng J6 trên PCB Hub.",
        "Còi có dấu (+) nối J6.1 (+5V); chân (-) nối J6.2 đóng cắt qua transistor Q1 S8050 + diode D2 1N4007 trên PCB.",
        [],
        CAM_ISO_MAIN,
        closeup_cam([196.0, 118.0, 118.0], [60.0, -76.0, 48.0], 88.0),
        [196.0, 118.0, 118.0],
        {"min": [80.0, 65.0, 12.0], "max": [212.0, 130.0, 132.0]},
        wire_groups=["lights_buzzer"],
        wiring_card={
            "group_title": "NHÓM 5: CÒI BÁO ĐỘNG 5V (2 DÂY)",
            "color": (217, 72, 15),
            "wires": [
                "W17 (Đỏ · 22.48 cm · chuẩn 30 cm): J6.1 (+5V) -> Còi (+)",
                "W18 (Cam · 23.26 cm · chuẩn 30 cm): J6.2 (Q1) -> Còi (-)",
            ],
            "note": "R9 10k pull-down giữ GPIO15 (D8) im lặng khi khởi động; tự tắt sau 30 giây nếu mất kết nối.",
        },
    ),
    step_def(
        43, 6,
        "Đi dây Nhóm 6: Cảm biến tường DHT11 (J13) & KY-037 (J15 · 6 dây)",
        "Cắm bó 3 dây DHT11 (W30–W32 · 16.66–17.67 cm -> J13) và bó 3 dây KY-037 (W38–W40 · 8.65–9.72 cm -> J15, bỏ trống chân AO).",
        "AN TOÀN 3.3V: Cả DHT11 và KY-037 đều lấy nguồn +3.3V trực tiếp từ J13/J15 (tuyệt đối không nối 5V để bảo vệ chân GPIO ESP8266).",
        [],
        CAM_ISO_MAIN,
        closeup_cam([176.0, 145.0, 56.0], [64.0, -82.0, 56.0], 116.0),
        [176.0, 145.0, 56.0],
        {"min": [80.0, 65.0, 12.0], "max": [206.0, 198.0, 96.0]},
        wire_groups=["sensors_wall"],
        wiring_card={
            "group_title": "NHÓM 6: DHT11 (D2) & KY-037 (D5) (6 DÂY)",
            "color": (190, 24, 93),
            "wires": [
                "W30–W32 (16.66–17.67 cm · 20 cm): J13 (+3.3V/DATA/GND) -> DHT11",
                "W38–W40 (8.65–9.72 cm · 10 cm): J15 (+3.3V/GND/DO) -> KY-037",
            ],
            "note": "KY-037 chỉ dùng ngõ ra số DO bắt tiếng vỗ tay/âm thanh lớn (lọc nhiễu debounce >= 400 ms).",
        },
    ),
    step_def(
        44, 6,
        "Đi dây Nhóm 7: Độ ẩm đất LM393 + YL-69 (J14) & Tổng kiểm 40 dây",
        "Cắm 3 dây LM393 (W33–W35 · 20.89–21.90 cm -> J14, lấy chân AO) và 2 dây đầu dò YL-69 (W36–W37 · 5.80 cm). Kiểm tra đủ 40/40 dây 4.00–25.26 cm.",
        "AN TOÀN ADC0: LM393 bắt buộc cấp +3.3V từ J14.1, bỏ trống chân DO. Đối chiếu toàn bộ 40 dây tại docs/phan_cung/WIRE_LIST_LENGTHS.md và /wokwi.",
        [],
        CAM_TECH_BASE,
        closeup_cam([244.0, 40.0, 24.0], [56.0, -70.0, 52.0], 88.0),
        [244.0, 40.0, 24.0],
        {"min": [80.0, 20.0, 0.0], "max": [274.0, 64.0, 68.0]},
        wire_groups=["sensors_soil"],
        wiring_card={
            "group_title": "NHÓM 7: LM393 + YL-69 & TỔNG 40 DÂY",
            "color": (4, 120, 87),
            "wires": [
                "W33–W35 (20.89–21.90 cm · 30 cm): J14 (+3.3V/GND/AO) -> LM393",
                "W36–W37 (5.80 cm · chuẩn 10 cm): LM393 (2-pin) -> Đầu dò YL-69",
                "Tổng kết Demo 2: 40/40 dây 4.00–25.26 cm (tổng 568.5 cm <= 30 cm)",
            ],
            "note": "Mua dây chuẩn: 15×10 cm, 14×20 cm, 11×30 cm · Xem 3D tương tác tại /wokwi.",
        },
    ),
]


def load_font(size: int, bold: bool = False, semi: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else (FONT_SEMI if semi else FONT_REG)
    if pathlib.Path(path).exists():
        return ImageFont.truetype(path, size)
    return ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", size)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        cand = f"{cur} {w}"
        if draw.textbbox((0, 0), cand, font=font)[2] <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def assert_safe_out_dir(out_dir: pathlib.Path) -> None:
    resolved = out_dir.resolve()
    for bad in FORBIDDEN_OUT_DIRS:
        if resolved == bad or bad in resolved.parents:
            raise RuntimeError(f"BLOCKED: Refusing to write into protected path: {resolved}")
    if resolved.name in (
        "HUONG_DAN_LAP_MO_HINH_3D",
        "HUONG_DAN_LAP_MO_HINH_3D_v5",
        "HUONG_DAN_LAP_MO_HINH_3D_v6",
    ):
        raise RuntimeError(f"BLOCKED: Refusing to touch v4/v5/v6 folder: {resolved}")


def audit_ssot(out_dir: pathlib.Path) -> dict[str, Any]:
    """Gate G0: Strict verification of Demo 2 SSOT (34 unique / 53 instances / 7 plates / 44 steps / 56 pages)."""
    errors: list[str] = []
    try:
        assert_safe_out_dir(out_dir)
    except RuntimeError as exc:
        errors.append(str(exc))

    ssot = json.loads(SSOT_JSON.read_text(encoding="utf-8"))
    parts_ssot = ssot["parts"]
    if len(parts_ssot) != 34:
        errors.append(f"SSOT unique parts expected 34, got {len(parts_ssot)}")
    if sum(int(p["qty"]) for p in parts_ssot) != 53:
        errors.append(f"SSOT total instances expected 53, got {sum(int(p['qty']) for p in parts_ssot)}")

    plates_manifest = json.loads((META_DIR / "plates_manifest.json").read_text(encoding="utf-8"))
    slice_report = json.loads((META_DIR / "slice_report.json").read_text(encoding="utf-8"))
    plates = plates_manifest["plates"]
    if len(plates) != 7:
        errors.append(f"Expected 7 Demo 2 plates, got {len(plates)}")

    part_plate_map: dict[str, list[tuple[int, str]]] = {}
    plate_part_qty: dict[str, int] = {}
    for idx, pl in enumerate(plates, 1):
        for it in pl["items"]:
            pid = it["part_id"]
            plate_part_qty[pid] = plate_part_qty.get(pid, 0) + 1
            part_plate_map.setdefault(pid, []).append((idx, pl["plate_id"]))

    if len(plate_part_qty) != 34 or sum(plate_part_qty.values()) != 53:
        errors.append(f"plates_manifest mismatch: {len(plate_part_qty)} / {sum(plate_part_qty.values())}")

    stl_ids = sorted(p.stem for p in PARTS_DIR.glob("*.stl"))
    if len(stl_ids) != 34:
        errors.append(f"Expected 34 debossed STLs in {PARTS_DIR}, got {len(stl_ids)}")

    ssot_by_id = {p["part_id"]: p for p in parts_ssot}
    for pid, pq in plate_part_qty.items():
        if pid not in ssot_by_id:
            errors.append(f"Missing SSOT entry for {pid}")
        elif int(ssot_by_id[pid]["qty"]) != pq:
            errors.append(f"Qty mismatch for {pid}: ssot={ssot_by_id[pid]['qty']} vs plates={pq}")
        if pid not in stl_ids:
            errors.append(f"Missing debossed STL for {pid}")

    # Step coverage check: exact 53/53 physical instances
    expected_keys: set[str] = {f"{pid}#{i}" for pid, qty in plate_part_qty.items() for i in range(qty)}
    seen_keys: list[str] = []
    introduced_keys: set[str] = set()
    introduced_mods: set[str] = set()
    door_steps = [st for st in STEPS if st["chapter"] == 5]
    if len(door_steps) != 13:
        errors.append(f"Door+Servo chapter expected 13 steps, got {len(door_steps)}")

    for idx_s, st in enumerate(STEPS, 1):
        if st["step"] != idx_s:
            errors.append(f"Step numbering discontinuity at {idx_s}: got {st['step']}")
        nk = st["new_keys"]
        nm = st["new_modules"]
        avail_keys = introduced_keys | set(nk)
        avail_mods = introduced_mods | set(nm)
        for evk in st["extra_visible_keys"]:
            if evk.split(":")[0] not in avail_keys:
                errors.append(f"Step {st['step']} references unintroduced extra_visible_key: {evk}")
        for spk in st["subassembly_prev_keys"]:
            if spk.split(":")[0] not in avail_keys:
                errors.append(f"Step {st['step']} references unintroduced subassembly_prev_key: {spk}")
        for ovk in st["render_new_keys_override"] or []:
            if ovk.split(":")[0] not in avail_keys:
                errors.append(f"Step {st['step']} references unintroduced render_new_keys_override: {ovk}")
        for bk in st["before_offsets_mm"]:
            if bk.split(":")[0] not in avail_keys and bk not in avail_mods:
                errors.append(f"Step {st['step']} before_offsets_mm references unintroduced: {bk}")
        seen_keys.extend(nk)
        introduced_keys.update(nk)
        introduced_mods.update(nm)

    seen_set = set(seen_keys)
    if len(seen_keys) != 53 or len(seen_set) != 53:
        errors.append(f"Step breakdown total keys={len(seen_keys)}, unique={len(seen_set)} (expected 53)")
    if expected_keys - seen_set:
        errors.append(f"Missing instances in steps: {sorted(expected_keys - seen_set)}")
    if seen_set - expected_keys:
        errors.append(f"Unknown instances in steps: {sorted(seen_set - expected_keys)}")

    # Build ordered inventory (01..34) & plate lookup
    inventory: list[dict[str, Any]] = []
    part_plate_lookup: dict[str, str] = {}
    for p in parts_ssot:
        pid = p["part_id"]
        pl_counts: dict[int, int] = {}
        for pl_num, _pl_id in part_plate_map[pid]:
            pl_counts[pl_num] = pl_counts.get(pl_num, 0) + 1
        plate_tags = [f"PLATE{n:02d}(x{c})" if c > 1 else f"PLATE{n:02d}" for n, c in sorted(pl_counts.items())]
        p_str = ", ".join(plate_tags)
        part_plate_lookup[pid] = p_str
        inventory.append({
            "code": p["code"],
            "engrave_text": p["engrave_text"],
            "part_id": pid,
            "vi_name": p["vi_name"],
            "kind": p["kind"],
            "qty": int(p["qty"]),
            "plates_str": p_str,
            "plate_nums": sorted(pl_counts.keys()),
            "engrave_face": p["engrave_face"],
            "engrave_note": p["engrave_note"],
        })

    # Plate summaries for Inventory Page 5
    id2code = {p["part_id"]: p["code"] for p in parts_ssot}
    plate_rows: list[dict[str, Any]] = []
    for idx, (pl, sp) in enumerate(zip(plates, slice_report["plates"]), 1):
        gm = sp["gcode_metrics"]
        cnt: dict[str, int] = {}
        for it in pl["items"]:
            cnt[it["part_id"]] = cnt.get(it["part_id"], 0) + 1
        code_tags = [
            f"#{id2code[pid]}×{q}" if q > 1 else f"#{id2code[pid]}"
            for pid, q in sorted(cnt.items(), key=lambda kv: id2code[kv[0]])
        ]
        plate_rows.append({
            "index": idx,
            "plate_id": pl["plate_id"],
            "part_count": int(pl["part_count"]),
            "filament_g": round(float(gm["filament_g"]), 1),
            "time_str": str(gm["estimated_time_str"]),
            "codes_str": ", ".join(code_tags),
        })

    # Exact page map: 1 cover + 3 parts index + 1 inventory + 6 dividers + 44 steps + 1 final = 56 pages
    total_pages = 1 + 3 + 1 + len(CHAPTERS) + len(STEPS) + 1
    chapters_manifest: list[dict[str, Any]] = [
        {
            "id": "cover",
            "code": "Bìa",
            "short": "Bìa",
            "title": "Bìa sách · Hướng dẫn lắp Demo 2 (v7)",
            "start_page": 1,
            "end_page": 1,
            "steps": "",
            "highlight": False,
        },
        {
            "id": "parts_index",
            "code": "Bảng tra mã",
            "short": "Bảng tra mã",
            "title": "Bảng tra mã chi tiết khắc chìm SSOT 01–34 (24A/24B)",
            "start_page": 2,
            "end_page": 4,
            "steps": "34 mã / 53 chi tiết",
            "highlight": False,
        },
        {
            "id": "inventory",
            "code": "Kiểm kê",
            "short": "7 bàn & 16 MĐ",
            "title": "Kiểm kê 7 bàn in 220×220 mm (~499 g PLA) & 16 mô-đun điện tử",
            "start_page": 5,
            "end_page": 5,
            "steps": "PLATE01–07",
            "highlight": False,
        },
    ]
    cur_p = 6
    for ch in CHAPTERS:
        s0, s1 = ch["steps_range"]
        n_st = s1 - s0 + 1
        end_p = cur_p + n_st
        chapters_manifest.append({
            "id": f"ch{ch['id']}",
            "code": ch["code"],
            "short": ch["short"],
            "title": ch["title"].capitalize() if False else f"{ch['code']}: {ch['title'].split(': ', 1)[-1].title() if False else ch['title']}",
            "start_page": cur_p,
            "end_page": end_p,
            "steps": f"Bước {s0:02d}–{s1:02d}" + (f" ({n_st} bước)" if ch["highlight"] else ""),
            "highlight": bool(ch["highlight"]),
        })
        cur_p = end_p + 1
    chapters_manifest.append({
        "id": "final",
        "code": "Nghiệm thu",
        "short": "Nghiệm thu",
        "title": "Hoàn thiện mô hình & kiểm tra an toàn trước cấp nguồn 5V 2A",
        "start_page": total_pages,
        "end_page": total_pages,
        "steps": "",
        "highlight": False,
    })

    # Clean human-friendly Vietnamese chapter titles in manifest
    pretty_titles = {
        "ch1": "Chương 1: Lắp đế phẳng không chân đế (P01A + P01B)",
        "ch2": "Chương 2: Dựng hệ tường nhà & khóa kẹp góc",
        "ch3": "Chương 3: Đèn LED 5 mm, còi 5V & cảm biến tường",
        "ch4": "Chương 4: Khoang kỹ thuật gọn trên đế P01A",
        "ch5": "Chương 5 (Trọng tâm): Cửa chính & Servo SG90 đồng tâm",
        "ch6": "Chương 6: Mặt nạ P15 liền mảnh & đi 40 dây theo nhóm",
    }
    for cm in chapters_manifest:
        if cm["id"] in pretty_titles:
            cm["title"] = pretty_titles[cm["id"]]

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "unique_types": len(plate_part_qty),
        "total_instances": sum(plate_part_qty.values()),
        "plate_count": len(plates),
        "total_filament_g": round(float(slice_report["totals"]["total_filament_g"]), 2),
        "total_print_time_str": str(slice_report["totals"]["total_print_time_str"]),
        "step_count": len(STEPS),
        "door_step_count": len(door_steps),
        "total_pages": total_pages,
        "inventory": inventory,
        "ssot_by_id": ssot_by_id,
        "part_plate_lookup": part_plate_lookup,
        "plate_rows": plate_rows,
        "chapters_manifest": chapters_manifest,
    }


def build_render_spec(audit: dict[str, Any]) -> dict[str, Any]:
    all_53_keys = [f"{it['part_id']}#{i}" for it in audit["inventory"] for i in range(it["qty"])]
    all_modules = [
        "HW_PCB", "HW_NODEMCU", "HW_RELAY1", "HW_RELAY2", "HW_PAM8403",
        "HW_SPEAKER", "HW_DC_JACK", "HW_LED_PWR", "HW_SG90", "HW_SG90_HORN",
        "HW_BUZZER", "HW_LED_LR", "HW_LED_BR", "HW_DHT11", "HW_KY037",
        "HW_LM393", "HW_SOIL_PROBE", "HW_PUMP",
    ]

    jobs: list[dict[str, Any]] = [
        {
            "job_id": "cover_hero",
            "style": "hero",
            "width": 1680,
            "height": 1080,
            "samples": 20,
            "prev_keys": all_53_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_MAIN,
        },
        {
            "job_id": "final_front_right",
            "style": "hero",
            "width": 1060,
            "height": 860,
            "samples": 18,
            "prev_keys": all_53_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_MAIN,
        },
        {
            "job_id": "final_front_left",
            "style": "hero",
            "width": 1060,
            "height": 860,
            "samples": 18,
            "prev_keys": all_53_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_FRONT_LEFT,
        },
    ]

    ch_end_keys: dict[int, list[str]] = {}
    ch_end_mods: dict[int, list[str]] = {}
    ch_new_keys: dict[int, list[str]] = {}
    ch_new_mods: dict[int, list[str]] = {}
    run_k: list[str] = []
    run_m: list[str] = []
    for ch in CHAPTERS:
        cid = ch["id"]
        s0, s1 = ch["steps_range"]
        nk_ch: list[str] = []
        nm_ch: list[str] = []
        for st in STEPS:
            if s0 <= st["step"] <= s1:
                nk_ch.extend(st["new_keys"])
                nm_ch.extend(st["new_modules"])
        ch_end_keys[cid] = list(run_k)
        ch_end_mods[cid] = list(run_m)
        ch_new_keys[cid] = nk_ch
        ch_new_mods[cid] = nm_ch
        run_k.extend(nk_ch)
        run_m.extend(nm_ch)

    ch_cams = {
        1: CAM_ISO_BASE,
        2: CAM_ISO_MAIN,
        3: CAM_WALL_MID,
        4: CAM_TECH_BASE,
        5: CAM_DOOR_FRONT_ISO,
        6: CAM_ISO_MAIN,
    }
    for ch in CHAPTERS:
        cid = ch["id"]
        jobs.append({
            "job_id": f"ch_{cid:02d}_hero",
            "style": "step",
            "width": 1160,
            "height": 880,
            "samples": 16,
            "prev_keys": ch_end_keys[cid],
            "new_keys": ch_new_keys[cid],
            "prev_modules": ch_end_mods[cid],
            "new_modules": ch_new_mods[cid],
            "show_wires": cid == 6,
            "camera": ch_cams[cid],
        })

    cum_keys: list[str] = []
    cum_mods: list[str] = []
    for st in STEPS:
        sn = st["step"]
        nk = list(st["new_keys"])
        nm = list(st["new_modules"])

        r_prev_full = [k for k in cum_keys if k not in st["render_prev_keys_drop"]] + list(st["extra_visible_keys"])
        r_new = list(st["render_new_keys_override"]) if st["render_new_keys_override"] is not None else list(nk)
        if st["subassembly_only"]:
            r_prev_view = list(st["subassembly_prev_keys"])
            r_mods_prev: list[str] = []
        else:
            r_prev_view = r_prev_full
            r_mods_prev = list(cum_mods)

        mw, mh = st["main_size"] if st["main_size"] else (1240, 940)

        main_job: dict[str, Any] = {
            "job_id": f"step_{sn:02d}_main",
            "style": "step",
            "width": mw,
            "height": mh,
            "samples": 14,
            "prev_keys": r_prev_view,
            "new_keys": r_new,
            "prev_modules": r_mods_prev,
            "new_modules": list(nm),
            "hide_keys": list(st["hide_keys"]),
            "wire_groups": list(st["wire_groups"]),
            "door_angle_deg": st["door_angle_deg"],
            "part_rotations_deg": st["part_rotations_deg"],
            "camera": st["camera"],
            "arrows_3d": st["arrows_3d"],
            "labels_3d": st["main_labels_3d"],
            "callout_anchor_mm": st["callout_anchor_mm"],
        }
        if st["group_transform"]:
            main_job["group_transform"] = st["group_transform"]
        if st["workbench_plane"]:
            main_job["workbench_plane"] = st["workbench_plane"]
        jobs.append(main_job)

        closeup_job: dict[str, Any] = {
            "job_id": f"step_{sn:02d}_closeup",
            "style": "step",
            "width": 460,
            "height": 460,
            "samples": 14,
            "prev_keys": r_prev_view,
            "new_keys": r_new,
            "prev_modules": r_mods_prev,
            "new_modules": list(nm),
            "hide_keys": list(st["hide_keys"]),
            "wire_groups": list(st["wire_groups"]),
            "door_angle_deg": st["door_angle_deg"],
            "camera": st["closeup_camera"],
            "arrows_3d": st["closeup_arrows_3d"],
            "labels_3d": st["closeup_labels_3d"],
        }
        if st["group_transform"]:
            closeup_job["group_transform"] = st["group_transform"]
        if st["workbench_plane"]:
            closeup_job["workbench_plane"] = st["workbench_plane"]
        jobs.append(closeup_job)

        jobs.append({
            "job_id": f"step_{sn:02d}_overview",
            "style": "step",
            "width": 360,
            "height": 250,
            "samples": 10,
            "prev_keys": r_prev_full,
            "new_keys": r_new,
            "prev_modules": list(cum_mods),
            "new_modules": list(nm),
            "wire_groups": list(st["wire_groups"]),
            "camera": st["overview_camera"],
            "locator_box_mm": st["locator_box_mm"],
        })

        if st["before_offsets_mm"]:
            before_job: dict[str, Any] = {
                "job_id": f"step_{sn:02d}_before",
                "style": "step",
                "width": 460,
                "height": 340,
                "samples": 12,
                "prev_keys": r_prev_view,
                "new_keys": r_new,
                "prev_modules": r_mods_prev,
                "new_modules": list(nm),
                "hide_keys": list(st["hide_keys"]),
                "exploded_offsets_mm": st["before_offsets_mm"],
                "camera": st["closeup_camera"],
                "arrows_3d": st["before_arrows_3d"],
                "labels_3d": st["before_labels_3d"],
            }
            if st["group_transform"]:
                before_job["group_transform"] = st["group_transform"]
            if st["workbench_plane"]:
                before_job["workbench_plane"] = st["workbench_plane"]
            jobs.append(before_job)

        # Special multi-view renders for Door+Servo Steps 33 & 34
        if st["special_layout"] == "door_section_views":
            jobs.append({
                "job_id": f"step_{sn:02d}_section",
                "style": "step",
                "width": 850,
                "height": 1260,
                "samples": 16,
                "prev_keys": r_prev_full,
                "new_keys": [
                    "P07_SERVO_SHELF#0", "SUP11_SG90_SNAP_SADDLE#0",
                    "SUP10_DOOR_MORTISE_HINGE#0", "SUP10_DOOR_MORTISE_HINGE#1",
                    "SUP10B_DOOR_HORN_COUPLER#0", "P08_DOOR_LEAF#0",
                ],
                "prev_modules": list(cum_mods),
                "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                "hide_keys": HIDE_BACK_FOR_DOOR,
                "section_clip": {
                    "axis": "Y",
                    "coord_mm": 120.5,
                    "keep": "neg",
                    "exclude_objs": ["HW_SG90_Spline", "HW_SG90_Horn"],
                },
                "camera": CAM_DOOR_SECTION_FRONT,
                "centerlines_3d": [
                    {
                        "start_mm": [73.0, 120.5, -5.0],
                        "end_mm": [73.0, 120.5, 134.0],
                        "color": "red",
                        "label": "Trục đồng tâm X=73.0, Y=120.5",
                    }
                ],
                "labels_3d": [
                    {"xyz_mm": [67.5, 120.5, 124.0], "text": "SG90 (lật ngược)", "color": "blue"},
                    {"xyz_mm": [85.0, 120.5, 114.5], "text": "#26 khóa tai", "color": "orange"},
                    {"xyz_mm": [52.0, 120.5, 110.0], "text": "Kệ #12 (Z=108.5)", "color": "blue"},
                    {"xyz_mm": [84.0, 120.5, 100.1], "text": "Tay đòn + #25", "color": "emerald"},
                    {"xyz_mm": [73.0, 120.5, 78.0], "text": "#24 trên (Z=78)", "color": "orange"},
                    {"xyz_mm": [108.0, 114.0, 54.0], "text": "Cánh cửa #13", "color": "blue"},
                    {"xyz_mm": [52.0, 114.0, 48.0], "text": "Khung #09", "color": "navy"},
                    {"xyz_mm": [73.0, 120.5, 18.0], "text": "#24 dưới (Z=18)", "color": "orange"},
                ],
            })
            jobs.append({
                "job_id": f"step_{sn:02d}_stops",
                "style": "step",
                "width": 860,
                "height": 580,
                "samples": 16,
                "prev_keys": r_prev_full,
                "new_keys": ["P07_SERVO_SHELF#0", "SUP10B_DOOR_HORN_COUPLER#0"],
                "prev_modules": list(cum_mods),
                "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                "hide_keys": ["P02_WALL_BACK_piece1of2#0", "P02_WALL_BACK_piece2of2#0"],
                "camera": cam([131.0, 174.0, 74.0], [76.0, 122.5, 102.5], 62.0),
                "labels_3d": [
                    {"xyz_mm": [87.0, 115.5, 104.5], "text": "Cữ đóng -2° (#12)", "color": "red"},
                    {"xyz_mm": [68.3, 133.0, 101.0], "text": "Cữ mở +92° (Ø3 mm)", "color": "red"},
                    {"xyz_mm": [81.0, 120.5, 99.5], "text": "Rãnh U #25 (4.9 mm)", "color": "emerald"},
                ],
            })
            jobs.append({
                "job_id": f"step_{sn:02d}_side_stops",
                "style": "step",
                "width": 480,
                "height": 380,
                "samples": 16,
                "prev_keys": r_prev_full,
                "new_keys": ["P07_SERVO_SHELF#0", "SUP10B_DOOR_HORN_COUPLER#0", "P08_DOOR_LEAF#0"],
                "prev_modules": list(cum_mods),
                "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                "hide_keys": HIDE_BACK_FOR_DOOR + [
                    "P04_WALL_RIGHT#0", "P05_WALL_FRONT_piece2of2#0",
                    "SUP03_SEAM_U_CLIP#1", "SUP13_KY037_SNAP_CRADLE#0",
                    "SUP18_BUZZER_SNAP_COLLAR#0", "HW_KY037", "HW_BUZZER",
                ],
                "camera": CAM_DOOR_SIDE_STOPS,
                "labels_3d": [
                    {"xyz_mm": [87.0, 115.5, 105.5], "text": "Cữ -2°", "color": "red"},
                    {"xyz_mm": [86.5, 117.3, 102.0], "text": "Trụ #25", "color": "orange"},
                    {"xyz_mm": [68.3, 133.0, 102.0], "text": "Cữ +92°", "color": "red"},
                    {"xyz_mm": [78.0, 120.5, 99.5], "text": "Tay đòn 0°", "color": "emerald"},
                ],
            })

        if st["special_layout"] == "door_open_closed":
            door_hi = ["P08_DOOR_LEAF#0", "SUP10B_DOOR_HORN_COUPLER#0"]
            for tag, ang in [("closed0", 0.0), ("open90", 90.0)]:
                jobs.append({
                    "job_id": f"step_{sn:02d}_{tag}",
                    "style": "step",
                    "width": 840,
                    "height": 640,
                    "samples": 16,
                    "prev_keys": r_prev_full,
                    "new_keys": door_hi,
                    "prev_modules": list(cum_mods),
                    "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                    "hide_keys": HIDE_BACK_FOR_DOOR,
                    "door_angle_deg": ang,
                    "camera": cam([226.0, 294.0, 195.0], [92.0, 134.0, 66.0], 208.0),
                })
                jobs.append({
                    "job_id": f"step_{sn:02d}_top_{tag}",
                    "style": "step",
                    "width": 540,
                    "height": 420,
                    "samples": 14,
                    "prev_keys": r_prev_full,
                    "new_keys": door_hi,
                    "prev_modules": list(cum_mods),
                    "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                    "door_angle_deg": ang,
                    "camera": CAM_DOOR_TOP_PLAN,
                })

        cum_keys.extend(nk)
        cum_mods.extend(nm)

    return {"version": "v7", "demo": "Demo 2 (SMALL24/FINAL25)", "render_jobs": jobs}


# ---------------- DRAWING HELPERS ----------------
def paste_fit(
    canvas_img: Image.Image,
    src_path: pathlib.Path,
    box: tuple[int, int, int, int],
    pad: int = 0,
) -> tuple[int, int, float, int, int]:
    im = Image.open(src_path).convert("RGBA")
    bx0, by0, bx1, by1 = box
    bw = max(1, (bx1 - bx0) - 2 * pad)
    bh = max(1, (by1 - by0) - 2 * pad)
    scale = min(bw / im.width, bh / im.height)
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    ox = bx0 + pad + (bw - nw) // 2
    oy = by0 + pad + (bh - nh) // 2
    canvas_img.paste(resized, (ox, oy), resized)
    return ox, oy, scale, nw, nh


def draw_code_badge(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    code_text: str,
    is_panel: bool = True,
    font_size: int = 24,
) -> tuple[int, int]:
    """Draw a high-contrast B&W-readable bold code badge e.g. [#01] or [#24A/B]."""
    txt = f"[#{code_text}]"
    f = load_font(font_size, bold=True)
    bb = draw.textbbox((0, 0), txt, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pw, ph = tw + 18, th + 12
    fill = C_NAVY if is_panel else C_BLACK
    outline = C_BLUE if is_panel else C_ORANGE
    draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=9, fill=fill, outline=outline, width=3)
    draw.text((x0 + 9, y0 + 3), txt, fill=C_WHITE, font=f)
    return pw, ph


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    color: tuple[int, int, int] = C_RED,
    width: int = 7,
    head_len: float = 24.0,
    head_w: float = 18.0,
) -> None:
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 4.0:
        return
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux
    hx = x1 - ux * head_len
    hy = y1 - uy * head_len
    # White halo for crisp visibility on both color and B&W print
    draw.line([(x0, y0), (hx, hy)], fill=C_WHITE, width=width + 5)
    tri_bg = [
        (x1 + ux * 3, y1 + uy * 3),
        (hx + px * (head_w * 0.5 + 3), hy + py * (head_w * 0.5 + 3)),
        (hx - px * (head_w * 0.5 + 3), hy - py * (head_w * 0.5 + 3)),
    ]
    draw.polygon(tri_bg, fill=C_WHITE)
    draw.line([(x0, y0), (hx, hy)], fill=color, width=width)
    tri = [
        (x1, y1),
        (hx + px * (head_w * 0.5), hy + py * (head_w * 0.5)),
        (hx - px * (head_w * 0.5), hy - py * (head_w * 0.5)),
    ]
    draw.polygon(tri, fill=color)


def draw_label_pill(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    color: str = "navy",
    font_size: int = 16,
    bounds: tuple[int, int, int, int] | None = None,
) -> None:
    cmap = {
        "blue": (C_BLUE, C_WHITE),
        "orange": (C_ORANGE, C_WHITE),
        "red": (C_RED, C_WHITE),
        "emerald": (C_EMERALD, C_WHITE),
        "navy": (C_NAVY, C_WHITE),
    }
    fill, fg = cmap.get(color, (C_NAVY, C_WHITE))
    f = load_font(font_size, bold=True)
    bb = draw.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pw, ph = tw + 16, th + 10
    x0 = cx - pw / 2.0
    y0 = cy - ph / 2.0
    if bounds is not None:
        x0 = max(bounds[0] + 4, min(bounds[2] - pw - 4, x0))
        y0 = max(bounds[1] + 4, min(bounds[3] - ph - 4, y0))
    draw.rounded_rectangle([x0 - 2, y0 - 2, x0 + pw + 2, y0 + ph + 2], radius=9, fill=C_WHITE)
    draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=7, fill=fill, outline=C_BLACK, width=1)
    draw.text((x0 + 8, y0 + 2), text, fill=fg, font=f)


def draw_label_pills_non_overlapping(
    draw: ImageDraw.ImageDraw,
    items: list[dict[str, Any]],
    font_size: int = 16,
    bounds: tuple[int, int, int, int] | None = None,
    with_leader: bool = False,
) -> None:
    cmap = {
        "blue": (C_BLUE, C_WHITE),
        "orange": (C_ORANGE, C_WHITE),
        "red": (C_RED, C_WHITE),
        "emerald": (C_EMERALD, C_WHITE),
        "navy": (C_NAVY, C_WHITE),
    }
    f = load_font(font_size, bold=True)
    placed: list[tuple[float, float, float, float]] = []

    def overlaps(r1: tuple[float, float, float, float], r2: tuple[float, float, float, float]) -> bool:
        return not (r1[2] + 4 < r2[0] or r1[0] - 4 > r2[2] or r1[3] + 4 < r2[1] or r1[1] - 4 > r2[3])

    for it in items:
        text = it["text"]
        fill, fg = cmap.get(it.get("color", "navy"), (C_NAVY, C_WHITE))
        ax, ay = float(it["ax"]), float(it["ay"])
        tx = float(it.get("tx", ax))
        ty = float(it.get("ty", ay))
        bb = draw.textbbox((0, 0), text, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pw, ph = tw + 16, th + 10
        x0 = tx - pw / 2.0
        y0 = ty - ph / 2.0
        if bounds is not None:
            bx0, by0, bx1, by1 = bounds
            x0 = max(bx0 + 4, min(bx1 - pw - 4, x0))
            y0 = max(by0 + 4, min(by1 - ph - 4, y0))

        cand = (x0, y0, x0 + pw, y0 + ph)
        if any(overlaps(cand, p) for p in placed):
            for step_n in range(1, 10):
                for sign in (1, -1):
                    ny0 = y0 + sign * step_n * (ph + 5)
                    if bounds is not None:
                        ny0 = max(bounds[1] + 4, min(bounds[3] - ph - 4, ny0))
                    c2 = (x0, ny0, x0 + pw, ny0 + ph)
                    if not any(overlaps(c2, p) for p in placed):
                        cand = c2
                        break
                else:
                    continue
                break

        x0, y0, x1, y1 = cand
        placed.append(cand)
        if with_leader and math.hypot((x0 + x1) / 2.0 - ax, (y0 + y1) / 2.0 - ay) > 18.0:
            edge_x = x1 if (x0 + x1) / 2.0 < ax else x0
            edge_y = (y0 + y1) / 2.0
            draw.line([(ax, ay), (edge_x, edge_y)], fill=C_WHITE, width=5)
            draw.line([(ax, ay), (edge_x, edge_y)], fill=fill, width=2)
            draw.ellipse([ax - 5, ay - 5, ax + 5, ay + 5], fill=fill, outline=C_WHITE, width=2)
        draw.rounded_rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], radius=9, fill=C_WHITE)
        draw.rounded_rectangle([x0, y0, x1, y1], radius=7, fill=fill, outline=C_BLACK, width=1)
        draw.text((x0 + 8, y0 + 2), text, fill=fg, font=f)


def draw_dashed_line(
    draw: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    color: tuple[int, int, int] = C_RED,
    width: int = 3,
    dash_len: float = 14.0,
    gap_len: float = 8.0,
) -> None:
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 2.0:
        return
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    step = dash_len + gap_len
    while pos < dist:
        e = min(dist, pos + dash_len)
        p0 = (x0 + ux * pos, y0 + uy * pos)
        p1 = (x0 + ux * e, y0 + uy * e)
        draw.line([p0, p1], fill=C_WHITE, width=width + 3)
        draw.line([p0, p1], fill=color, width=width)
        pos += step


def draw_turn_model_icon(draw: ImageDraw.ImageDraw, x0: int, y0: int, text: str) -> None:
    f = load_font(16, bold=True)
    tw = draw.textbbox((0, 0), text, font=f)[2]
    pw = tw + 56
    draw.rounded_rectangle([x0, y0, x0 + pw, y0 + 44], radius=12, fill=C_AMBER_BG, outline=C_AMBER, width=3)
    cx, cy = x0 + 22, y0 + 22
    draw.arc([cx - 12, cy - 12, cx + 12, cy + 12], start=35, end=315, fill=C_AMBER, width=3)
    draw.polygon([(cx + 9, cy - 10), (cx + 16, cy - 3), (cx + 7, cy - 1)], fill=C_AMBER)
    draw.text((x0 + 42, y0 + 11), text, fill=C_NAVY, font=f)


def paste_circle_closeup(
    canvas_img: Image.Image,
    src_path: pathlib.Path,
    cx: int,
    cy: int,
    radius: int,
    proj: dict[str, Any],
    border_col: tuple[int, int, int] = C_BLUE,
) -> None:
    diam = radius * 2
    im = Image.open(src_path).convert("RGBA")
    scale = max(diam / im.width, diam / im.height)
    nw = int(round(im.width * scale))
    nh = int(round(im.height * scale))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - diam) // 2
    top = (nh - diam) // 2
    cropped = resized.crop((left, top, left + diam, top + diam))

    disc = Image.new("RGBA", (diam, diam), (255, 255, 255, 255))
    disc.alpha_composite(cropped)

    dd = ImageDraw.Draw(disc)
    arr_cmap = {"red": C_RED, "blue": C_BLUE, "emerald": C_EMERALD, "orange": C_ORANGE}
    for arr in proj.get("arrows", []):
        draw_arrow(
            dd,
            arr["x0"] * scale - left,
            arr["y0"] * scale - top,
            arr["x1"] * scale - left,
            arr["y1"] * scale - top,
            color=arr_cmap.get(arr.get("color", "red"), C_RED),
            width=6,
            head_len=20,
            head_w=15,
        )

    lbl_items = [
        {
            "ax": lb["x"] * scale - left,
            "ay": lb["y"] * scale - top,
            "tx": lb["x"] * scale - left + lb.get("dx", 0.0),
            "ty": lb["y"] * scale - top + lb.get("dy", 0.0),
            "text": lb["text"],
            "color": lb.get("color", "navy"),
        }
        for lb in proj.get("labels", [])
    ]
    draw_label_pills_non_overlapping(dd, lbl_items, font_size=15, bounds=(22, 22, diam - 22, diam - 22), with_leader=False)

    mask = Image.new("L", (diam, diam), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, diam - 1, diam - 1], fill=255)
    canvas_img.paste(disc, (cx - radius, cy - radius), mask)
    cd = ImageDraw.Draw(canvas_img)
    cd.ellipse([cx - radius - 4, cy - radius - 4, cx + radius + 4, cy + radius + 4], outline=C_WHITE, width=6)
    cd.ellipse([cx - radius - 1, cy - radius - 1, cx + radius + 1, cy + radius + 1], outline=border_col, width=5)


def draw_footer(draw: ImageDraw.ImageDraw, page_num: int, total_pages: int, left_text: str) -> None:
    f_foot = load_font(20, semi=True)
    f_pg = load_font(24, bold=True)
    draw.line([(42, PAGE_H - 64), (PAGE_W - 42, PAGE_H - 64)], fill=C_BORDER, width=2)
    draw.text((48, PAGE_H - 49), left_text, fill=C_MUTED, font=f_foot)
    pg_str = f"Trang {page_num:02d} / {total_pages:02d}"
    bb = draw.textbbox((0, 0), pg_str, font=f_pg)
    draw.text((PAGE_W - 48 - (bb[2] - bb[0]), PAGE_H - 52), pg_str, fill=C_NAVY, font=f_pg)


# ---------------- PAGE COMPOSERS ----------------
def compose_cover_page(audit: dict[str, Any], cache_dir: pathlib.Path, total_pages: int) -> Image.Image:
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    # Top Navy Banner
    draw.rounded_rectangle([42, 34, PAGE_W - 42, 265], radius=24, fill=C_NAVY)
    draw.rectangle([42, 248, PAGE_W - 42, 265], fill=C_ORANGE)
    draw.text(
        (82, 54),
        "SMART HOME VOICE AI · BỘ IN 3D DEMO 2 ĐẶC 3.0 MM KHẮC SỐ SSOT (01–34)",
        fill=(147, 197, 253),
        font=load_font(24, bold=True),
    )
    draw.text(
        (82, 100),
        "HƯỚNG DẪN LẮP MÔ HÌNH NHÀ THÔNG MINH 3D (v7 · DEMO 2)",
        fill=C_WHITE,
        font=load_font(50, bold=True),
    )
    draw.text(
        (82, 182),
        "Đế phẳng 280×217 mm (0 chân đế) · 34 mã khắc chìm 01–34 · 44 bước kiểu LEGO · 13 bước Cửa + Servo SG90",
        fill=(226, 232, 240),
        font=load_font(25, semi=True),
    )

    draw.rounded_rectangle([PAGE_W - 245, 70, PAGE_W - 82, 174], radius=20, fill=C_ORANGE, outline=C_WHITE, width=3)
    f_v = load_font(52, bold=True)
    bb = draw.textbbox((0, 0), "v7", font=f_v)
    draw.text((PAGE_W - 245 + (163 - (bb[2] - bb[0])) // 2, 88), "v7", fill=C_WHITE, font=f_v)

    # Main hero card + Debossed SSOT Code Legend panel on right
    draw.rounded_rectangle([42, 288, 1650, 1360], radius=24, fill=C_WHITE, outline=C_BORDER, width=3)
    hero_png = cache_dir / "renders" / "cover_hero.png"
    if hero_png.exists():
        paste_fit(img, hero_png, (64, 304, 1628, 1344), pad=8)

    # Right panel: Debossed Code Legend (01..34 & 24A/24B) — B&W print readable
    lx0, ly0, lx1, ly1 = 1674, 288, PAGE_W - 42, 1360
    draw.rounded_rectangle([lx0, ly0, lx1, ly1], radius=24, fill=C_WHITE, outline=C_NAVY, width=3)
    draw.rounded_rectangle([lx0 + 2, ly0 + 2, lx1 - 2, ly0 + 62], radius=20, fill=C_NAVY)
    draw.text((lx0 + 22, ly0 + 16), "QUY ƯỚC MÃ KHẮC CHÌM SSOT", fill=C_WHITE, font=load_font(24, bold=True))

    legend_blocks = [
        ("01–04", "Đế phẳng P01A & P01B (4 mảnh, 0 chân đế)", True),
        ("05–11", "Hệ tường nhà đặc 3.0 mm (P02–P06)", True),
        ("12–13", "Kệ Servo P07 & Cánh cửa chính P08", True),
        ("14", "Mặt nạ kỹ thuật liền mảnh P15 (206×47)", True),
        ("15–18", "Kẹp góc 90°, chữ T & chữ U khóa tường", False),
        ("19", "15x Chốt mộng rời nối khay xuống P01A", False),
        ("20–22", "Khay PCB Hub, Khay đôi Relay & PAM8403", False),
        ("23, 31", "Ngàm giữ Loa 28 mm & vòng đỡ DC-022", False),
        ("24A/24B", "Bản lề cửa 2 lá (24A khung, 24B cánh)", False),
        ("25–26", "Ngàm chữ U kéo cửa & ngàm khóa SG90", False),
        ("27–28", "Giá cài cảm biến tường DHT11 & KY-037", False),
        ("29–30", "Khay sàn LM393 & giá kẹp bơm ngang", False),
        ("32–34", "Vòng LED 5 mm, còi 5V & kẹp YL-69", False),
    ]
    cy = ly0 + 82
    for code_r, desc_r, is_p in legend_blocks:
        pw, _ = draw_code_badge(draw, lx0 + 18, cy, code_r, is_panel=is_p, font_size=18)
        draw.text((lx0 + 26 + pw, cy + 5), desc_r, fill=C_NAVY, font=load_font(18, semi=True))
        cy += 64

    draw.rounded_rectangle([lx0 + 18, ly1 - 126, lx1 - 18, ly1 - 18], radius=14, fill=C_AMBER_BG, outline=C_AMBER, width=2)
    draw.text((lx0 + 32, ly1 - 114), "ĐỌC SỐ TRỰC TIẾP TRÊN CHI TIẾT IN 3D:", fill=C_AMBER, font=load_font(18, bold=True))
    draw.text((lx0 + 32, ly1 - 84), "Mọi chi tiết in 3D đều khắc chìm sâu 0.5–0.7 mm", fill=C_NAVY, font=load_font(17, semi=True))
    draw.text((lx0 + 32, ly1 - 56), "đúng mã [#01]..[#34] (xem chi tiết tại Trang 02–04).", fill=C_NAVY, font=load_font(17, semi=True))

    # Bottom 4 spec cards
    specs = [
        ("280 × 217 × 135 MM", "Đế phẳng Z=-3 mm · 0 chân · 0 ốc", C_NAVY),
        ("34 MÃ / 53 CHI TIẾT", "Khắc chìm 01–34 & 24A/24B rõ nét", C_BLUE),
        ("7 BÀN · ~499 G PLA", f"220×220 mm · 0% support · {audit['total_print_time_str']}", C_ORANGE),
        ("16 MÔ-ĐUN + 40 DÂY", "40/40 dây gọn 4.00–25.26 cm <= 30 cm", C_EMERALD),
    ]
    card_w = (PAGE_W - 84 - 3 * 22) // 4
    y0, y1 = 1384, 1560
    for idx, (head, desc, col) in enumerate(specs):
        x0 = 42 + idx * (card_w + 22)
        x1 = x0 + card_w
        draw.rounded_rectangle([x0, y0, x1, y1], radius=18, fill=C_WHITE, outline=col, width=3)
        draw.rectangle([x0, y0 + 18, x0 + 12, y1 - 18], fill=col)
        draw.text((x0 + 26, y0 + 24), head, fill=col, font=load_font(28, bold=True))
        draw.text((x0 + 26, y0 + 82), desc, fill=C_SLATE, font=load_font(20, semi=True))

    draw_footer(draw, 1, total_pages, "Demo 2 (SMALL24 / FINAL25) · SSOT: part_codes_ssot.json · 34 debossed STLs · Đọc tốt cả in đen trắng")
    return img


def compose_parts_index_pages(audit: dict[str, Any], cache_dir: pathlib.Path, total_pages: int) -> list[Image.Image]:
    """Pages 2-4: Dedicated SSOT Parts Index (Bảng tra mã chi tiết khắc chìm 01..34, 24A/24B)."""
    inv = audit["inventory"]
    pages: list[Image.Image] = []
    cols, rows = 4, 3
    per_page = cols * rows
    thumb_dir = cache_dir / "thumbs"

    for p_idx in range(3):
        chunk = inv[p_idx * per_page : (p_idx + 1) * per_page]
        img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle([42, 32, PAGE_W - 42, 128], radius=18, fill=C_NAVY)
        draw.text(
            (72, 48),
            f"BẢNG TRA MÃ CHI TIẾT KHẮC CHÌM SSOT 01–34 (TRANG {p_idx + 1}/3)",
            fill=C_WHITE,
            font=load_font(36, bold=True),
        )
        badge_txt = "34 mã · 53 bản thể · 7 bàn 220×220 mm"
        f_sub = load_font(22, bold=True)
        bb = draw.textbbox((0, 0), badge_txt, font=f_sub)
        bx0 = PAGE_W - 72 - (bb[2] - bb[0]) - 36
        draw.rounded_rectangle([bx0, 52, PAGE_W - 64, 106], radius=14, fill=C_ORANGE)
        draw.text((bx0 + 18, 62), badge_txt, fill=C_WHITE, font=f_sub)

        gx0, gy0 = 42, 148
        gap_x, gap_y = 18, 18
        cw = (PAGE_W - 84 - (cols - 1) * gap_x) // cols
        ch = (PAGE_H - 86 - gy0 - (rows - 1) * gap_y) // rows

        for i, item in enumerate(chunk):
            r, c = i // cols, i % cols
            x0 = gx0 + c * (cw + gap_x)
            y0 = gy0 + r * (ch + gap_y)
            x1, y1 = x0 + cw, y0 + ch
            is_panel = item["kind"] == "panel"
            accent = C_BLUE if is_panel else C_ORANGE

            draw.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=C_WHITE, outline=C_NAVY, width=2)
            # Top strip with HUGE B&W-readable code badge + qty + plate pill
            draw.rounded_rectangle([x0 + 2, y0 + 2, x1 - 2, y0 + 58], radius=14, fill=C_BLUE_LIGHT if is_panel else C_ORANGE_BG)
            code_disp = "24A/24B" if item["code"] == "24" else item["code"]
            pw, _ = draw_code_badge(draw, x0 + 10, y0 + 8, code_disp, is_panel=is_panel, font_size=22)

            q_txt = f"SL: x{item['qty']}"
            f_qty = load_font(21, bold=True)
            qw = draw.textbbox((0, 0), q_txt, font=f_qty)[2] + 20
            draw.rounded_rectangle([x1 - qw - 10, y0 + 10, x1 - 10, y0 + 48], radius=10, fill=accent, outline=C_BLACK, width=1)
            draw.text((x1 - qw, y0 + 14), q_txt, fill=C_WHITE, font=f_qty)

            # Plate badge between code and qty
            p_short = item["plates_str"].replace("PLATE", "P")
            draw.text((x0 + 20 + pw, y0 + 18), p_short, fill=C_NAVY, font=load_font(17, bold=True))

            # Thumbnail oriented to show debossed number
            tpath = thumb_dir / f"{item['part_id']}.png"
            if tpath.exists():
                paste_fit(img, tpath, (x0 + 12, y0 + 62, x1 - 12, y1 - 118), pad=4)

            # Bottom metadata: Vietnamese name + canonical CAD part_id + plate
            draw.line([(x0 + 12, y1 - 114), (x1 - 12, y1 - 114)], fill=C_BORDER, width=2)
            vlines = wrap_text(draw, item["vi_name"], load_font(19, bold=True), cw - 28)
            vy = y1 - 106
            for vl in vlines[:2]:
                draw.text((x0 + 14, vy), vl, fill=C_NAVY, font=load_font(19, bold=True))
                vy += 24
            draw.rounded_rectangle([x0 + 12, y1 - 46, x1 - 12, y1 - 10], radius=8, fill=(241, 245, 249), outline=C_BORDER, width=1)
            cad_txt = f"{item['part_id']}  ·  {item['plates_str']}"
            f_cad = load_font(15, semi=True)
            if draw.textbbox((0, 0), cad_txt, font=f_cad)[2] > cw - 36:
                cad_txt = item["part_id"]
            draw.text((x0 + 18, y1 - 40), cad_txt, fill=C_SLATE, font=f_cad)

        # Page 4 has 10 parts (slots 0..9) -> fill slots 10..11 with B&W Reading Guide & Deboss Legend!
        if p_idx == 2:
            ex0 = gx0 + 2 * (cw + gap_x)
            ey0 = gy0 + 2 * (ch + gap_y)
            ex1 = gx0 + 4 * cw + 3 * gap_x
            ey1 = ey0 + ch
            draw.rounded_rectangle([ex0, ey0, ex1, ey1], radius=18, fill=C_EMERALD_BG, outline=C_EMERALD, width=3)
            draw.rounded_rectangle([ex0 + 2, ey0 + 2, ex1 - 2, ey0 + 54], radius=14, fill=C_EMERALD)
            draw.text((ex0 + 22, ey0 + 13), "HƯỚNG DẪN ĐỐI CHIẾU MÃ KHẮC CHÌM KHI LẮP RÁP", fill=C_WHITE, font=load_font(23, bold=True))
            notes = [
                "1. Mỗi chi tiết in 3D đều khắc chìm mã số [#01]–[#34] sâu 0.5–0.7 mm ngay trên bề mặt phẳng.",
                "2. Riêng bản lề [#24] (SUP10) gồm 2 lá rời in chung: lá có chốt trục khắc [#24A] (lắp khung P05),",
                "   lá có lỗ tròn khắc [#24B] (lắp mặt sau cánh cửa #13 trên bàn ở Bước 30).",
                "3. Chốt mộng [#19] có 15 cái giống hệt nhau (in trên PLATE04, 05, 07) dùng khóa 6 khay trên đế P01A.",
                "4. Các khung mã [#XX] in đậm viền đen dễ đọc ngay cả khi in tài liệu bằng máy in laser đen trắng.",
            ]
            ny = ey0 + 76
            for ln in notes:
                draw.text((ex0 + 22, ny), ln, fill=C_NAVY, font=load_font(20, semi=True))
                ny += 52

        draw_footer(draw, 2 + p_idx, total_pages, f"Bảng tra mã SSOT 01–34 (Demo 2 v7) · Phần {p_idx + 1}/3 · Hình mẫu xoay đúng mặt khắc số")
        pages.append(img)
    return pages


def compose_inventory_page(audit: dict[str, Any], cache_dir: pathlib.Path, total_pages: int) -> Image.Image:
    """Page 5: 7 Plates (220x220 mm) Overview + 16 Hardware Modules Inventory."""
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([42, 32, PAGE_W - 42, 128], radius=18, fill=C_NAVY)
    draw.text((72, 48), "KIỂM KÊ 7 BÀN IN 220×220 MM & 16 MÔ-ĐUN ĐIỆN TỬ RỜI", fill=C_WHITE, font=load_font(36, bold=True))
    badge_txt = f"53 chi tiết · {audit['total_filament_g']:.1f} g PLA · {audit['total_print_time_str']} · 0% Support"
    f_b = load_font(21, bold=True)
    bw = draw.textbbox((0, 0), badge_txt, font=f_b)[2] + 34
    draw.rounded_rectangle([PAGE_W - 64 - bw, 52, PAGE_W - 64, 106], radius=14, fill=C_ORANGE)
    draw.text((PAGE_W - 64 - bw + 17, 63), badge_txt, fill=C_WHITE, font=f_b)

    # Left half: 7 Plates 220x220 table + top-down plate previews
    lx0, ly0, lx1, ly1 = 42, 148, 1345, PAGE_H - 82
    draw.rounded_rectangle([lx0, ly0, lx1, ly1], radius=20, fill=C_WHITE, outline=C_BLUE, width=3)
    draw.rounded_rectangle([lx0 + 2, ly0 + 2, lx1 - 2, ly0 + 54], radius=16, fill=C_BLUE)
    draw.text((lx0 + 22, ly0 + 13), "7 BÀN IN 220×220 MM (PLATE01–PLATE07 · 0% SUPPORT · NHỰA PLA 1.75 MM)", fill=C_WHITE, font=load_font(22, bold=True))

    # Row of 7 top-down plate thumbnails
    thumb_dir = cache_dir / "thumbs"
    p_gap = 10
    p_w = (lx1 - lx0 - 36 - 6 * p_gap) // 7
    p_y0, p_y1 = ly0 + 68, ly0 + 68 + p_w + 34
    for idx in range(1, 8):
        px0 = lx0 + 18 + (idx - 1) * (p_w + p_gap)
        px1 = px0 + p_w
        draw.rounded_rectangle([px0, p_y0, px1, p_y1], radius=10, fill=(248, 250, 252), outline=C_BORDER, width=2)
        pp = thumb_dir / f"plate_{idx:02d}.png"
        if pp.exists():
            paste_fit(img, pp, (px0 + 4, p_y0 + 4, px1 - 4, p_y1 - 30), pad=2)
        draw.text((px0 + 14, p_y1 - 26), f"PLATE{idx:02d}", fill=C_NAVY, font=load_font(16, bold=True))

    # 7-plate detailed table
    ty = p_y1 + 22
    cols_x = [lx0 + 20, lx0 + 255, lx0 + 340, lx0 + 445, lx0 + 575]
    headers = ["Bàn in (.3mf)", "SL", "PLA (g)", "Giờ in", "Danh sách mã chi tiết khắc chìm (#01–#34)"]
    draw.rounded_rectangle([lx0 + 16, ty, lx1 - 16, ty + 44], radius=10, fill=C_NAVY)
    for cx, htxt in zip(cols_x, headers):
        draw.text((cx, ty + 10), htxt, fill=C_WHITE, font=load_font(18, bold=True))
    ty += 52

    for r_i, pr in enumerate(audit["plate_rows"]):
        row_h = 122 if pr["index"] in (4, 5) else 88
        bg_c = (248, 250, 252) if r_i % 2 == 0 else C_WHITE
        draw.rounded_rectangle([lx0 + 16, ty, lx1 - 16, ty + row_h - 6], radius=10, fill=bg_c, outline=C_BORDER, width=1)
        draw.text((cols_x[0], ty + 14), pr["plate_id"], fill=C_NAVY, font=load_font(18, bold=True))
        draw.text((cols_x[1], ty + 14), f"{pr['part_count']}", fill=C_BLUE, font=load_font(20, bold=True))
        draw.text((cols_x[2], ty + 14), f"{pr['filament_g']:.1f} g", fill=C_SLATE, font=load_font(18, semi=True))
        draw.text((cols_x[3], ty + 14), pr["time_str"], fill=C_SLATE, font=load_font(17, semi=True))
        clines = wrap_text(draw, pr["codes_str"], load_font(17, bold=True), (lx1 - 28) - cols_x[4])
        cy_c = ty + 12
        for cln in clines[:3]:
            draw.text((cols_x[4], cy_c), cln, fill=C_BLACK, font=load_font(17, bold=True))
            cy_c += 26
        ty += row_h

    # Total bar
    draw.rounded_rectangle([lx0 + 16, ly1 - 74, lx1 - 16, ly1 - 16], radius=12, fill=C_BLUE_LIGHT, outline=C_BLUE, width=2)
    draw.text(
        (lx0 + 30, ly1 - 58),
        f"TỔNG CỘNG: 7 bàn · 34 mã · 53 bản thể · {audit['total_filament_g']:.2f} g PLA (~1 cuộn 1 kg) · {audit['total_print_time_str']} · 0% support",
        fill=C_NAVY,
        font=load_font(19, bold=True),
    )

    # Right half: 16 Hardware Modules & Wiring Summary
    rx0, ry0, rx1, ry1 = 1368, 148, PAGE_W - 42, PAGE_H - 82
    draw.rounded_rectangle([rx0, ry0, rx1, ry1], radius=20, fill=C_WHITE, outline=C_EMERALD, width=3)
    draw.rounded_rectangle([rx0 + 2, ry0 + 2, rx1 - 2, ry0 + 54], radius=16, fill=C_EMERALD)
    draw.text((rx0 + 22, ry0 + 13), "16 MÔ-ĐUN ĐIỆN TỬ RỜI (NGOÀI 53 CHI TIẾT IN 3D)", fill=C_WHITE, font=load_font(22, bold=True))

    hw_items = [
        ("01", "Bo mạch PCB Hub DIY v3.1 (100×80 mm, đã hàn 49 linh kiện)", "Khay #20"),
        ("02", "NodeMCU ESP8266 v2 Amica CP2102 (USB quay ra -Y)", "Cắm U1/U2"),
        ("03", "Nguồn Adapter 5V 2A + Giắc âm DC-022 5.5×2.1 mm", "Mặt nạ #14/#31"),
        ("04", "LED báo nguồn 3 mm (gắn trên mặt nạ P15)", "Mặt nạ #14"),
        ("05", "Relay 1 xanh 5V 1 kênh (Bơm tưới · D6 · J7/J8)", "Khay #21 sau"),
        ("06", "Relay 2 đỏ opto 5V (Loa · D7 · J9/J10 · Jumper H)", "Khay #21 trước"),
        ("07", "Mạch khuếch đại loa PAM8403 (ngõ BTL · J11/J12)", "Khay #22"),
        ("08", "Loa mini Ø28 mm 8 Ohm 0.5W (mặt sau lưới P15)", "Mặt nạ #14/#23"),
        ("09", "Servo SG90 9g + tay đòn trắng 1 nhánh (D1 · J3)", "Kệ #12/#26"),
        ("10", "Còi báo động chủ động 5V TMB12A05 (D8 · J6)", "Tường #09/#33"),
        ("11", "Đèn LED 5 mm Phòng khách (D0 · J4)", "Vách #11/#32"),
        ("12", "Đèn LED 5 mm Phòng ngủ (D4 Active-LOW · J5)", "Vách #11/#32"),
        ("13", "Cảm biến nhiệt ẩm DHT11 3 chân (+3.3V · D2 · J13)", "Vách #11/#27"),
        ("14", "Cảm biến âm thanh KY-037 (+3.3V · DO · D5 · J15)", "Tường #09/#28"),
        ("15", "Mạch so sánh độ ẩm đất LM393 (+3.3V · AO · J14)", "Khay #29"),
        ("16", "Đầu dò ẩm đất YL-69 + Bơm chìm 5V & ống silicon 6/8", "Kẹp #34 & #30"),
    ]
    hy = ry0 + 68
    for idx_h, h_desc, h_loc in hw_items:
        bg_h = (246, 253, 249) if int(idx_h) % 2 == 1 else C_WHITE
        draw.rounded_rectangle([rx0 + 14, hy, rx1 - 14, hy + 68], radius=10, fill=bg_h, outline=(209, 234, 222), width=1)
        draw.rounded_rectangle([rx0 + 22, hy + 12, rx0 + 68, hy + 56], radius=8, fill=C_EMERALD)
        draw.text((rx0 + 32, hy + 20), idx_h, fill=C_WHITE, font=load_font(20, bold=True))
        draw.text((rx0 + 80, hy + 10), h_desc, fill=C_NAVY, font=load_font(18, bold=True))
        draw.text((rx0 + 80, hy + 38), f"Vị trí lắp: {h_loc}", fill=C_SLATE, font=load_font(16, semi=True))
        hy += 72

    # Bottom wire summary card on right
    draw.rounded_rectangle([rx0 + 14, ry1 - 160, rx1 - 14, ry1 - 16], radius=14, fill=C_AMBER_BG, outline=C_AMBER, width=2)
    draw.text((rx0 + 28, ry1 - 148), "DÂY CẮM DUPONT 2.54 MM & DÂY NGUỒN (40/40 DÂY <= 30 CM):", fill=C_AMBER, font=load_font(18, bold=True))
    draw.text((rx0 + 28, ry1 - 116), "• 15 dây chuẩn 10 cm  ·  14 dây chuẩn 20 cm  ·  11 dây chuẩn 30 cm", fill=C_NAVY, font=load_font(18, bold=True))
    draw.text((rx0 + 28, ry1 - 84), "• Độ dài thực tế: 4.00–25.26 cm (tổng 568.5 cm) · Dây SG90 sẵn 25 cm (chỉ cần 15.77 cm).", fill=C_SLATE, font=load_font(17, semi=True))
    draw.text((rx0 + 28, ry1 - 54), "• Không cần ốc vít khung vỏ (100% khớp mộng tự khóa · 0 keo · 0 ốc).", fill=C_SLATE, font=load_font(17, semi=True))

    draw_footer(draw, 5, total_pages, "Kiểm kê tổng thể Demo 2 (v7) · Khớp 100% plates_manifest.json, slice_report.json & wire_lengths.json")
    return img


def compose_chapter_divider(ch: dict[str, Any], page_num: int, total_pages: int, cache_dir: pathlib.Path) -> Image.Image:
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)
    col = ch["color"]
    s0, s1 = ch["steps_range"]

    draw.rounded_rectangle([42, 42, 1020, PAGE_H - 86], radius=24, fill=C_WHITE, outline=col, width=4)
    draw.rounded_rectangle([42, 42, 1020, 174], radius=22, fill=col)
    draw.text((78, 72), f"CHƯƠNG {ch['id']} / {len(CHAPTERS)} · BƯỚC {s0:02d} ĐẾN {s1:02d}", fill=C_WHITE, font=load_font(36, bold=True))

    ty = 212
    for ln in wrap_text(draw, ch["title"], load_font(42, bold=True), 880):
        draw.text((78, ty), ln, fill=C_NAVY, font=load_font(42, bold=True))
        ty += 56

    ty += 16
    for ln in wrap_text(draw, ch["subtitle"], load_font(24, semi=True), 880):
        draw.text((78, ty), ln, fill=C_SLATE, font=load_font(24, semi=True))
        ty += 36

    ty += 24
    draw.rounded_rectangle([70, ty, 988, PAGE_H - 122], radius=18, fill=C_BG, outline=C_BORDER, width=2)
    draw.text((98, ty + 22), "LƯU Ý TRỌNG TÂM TRONG CHƯƠNG NÀY:", fill=col, font=load_font(23, bold=True))
    by = ty + 72
    for b in ch["bullets"]:
        for bl in wrap_text(draw, f"• {b}", load_font(22, semi=True), 840):
            draw.text((98, by), bl, fill=C_NAVY, font=load_font(22, semi=True))
            by += 35
        by += 16

    draw.rounded_rectangle([1048, 42, PAGE_W - 42, PAGE_H - 86], radius=24, fill=C_WHITE, outline=C_BORDER, width=3)
    draw.rounded_rectangle([1072, 66, 1540, 118], radius=12, fill=C_BLUE_LIGHT)
    draw.text((1092, 78), "MỤC TIÊU HOÀN THÀNH CHƯƠNG", fill=C_NAVY, font=load_font(22, bold=True))
    hpath = cache_dir / "renders" / f"ch_{ch['id']:02d}_hero.png"
    if hpath.exists():
        paste_fit(img, hpath, (1068, 134, PAGE_W - 62, PAGE_H - 110), pad=10)

    draw_footer(draw, page_num, total_pages, f"Hướng dẫn lắp mô hình Demo 2 (v7) · {ch['title']}")
    return img


def draw_step_header(draw: ImageDraw.ImageDraw, step: dict[str, Any]) -> None:
    sn = step["step"]
    ch_id = step["chapter"]
    draw.rounded_rectangle([42, 24, PAGE_W - 42, 114], radius=18, fill=C_WHITE, outline=C_BORDER, width=2)

    badge_col = C_ORANGE if ch_id == 5 else C_NAVY
    draw.rounded_rectangle([54, 34, 224, 104], radius=14, fill=badge_col, outline=C_BLACK, width=1)
    draw.text((68, 54), "BƯỚC", fill=(226, 232, 240), font=load_font(21, bold=True))
    draw.text((144, 32), f"{sn:02d}", fill=C_WHITE, font=load_font(52, bold=True))

    f_ph = load_font(15, bold=True)
    px = PAGE_W - 56
    for ch in reversed(CHAPTERS):
        txt = ch["short"]
        pw = draw.textbbox((0, 0), txt, font=f_ph)[2] + 18
        px0 = px - pw
        active = ch["id"] == ch_id
        done = ch["id"] < ch_id
        fill = (C_ORANGE if ch_id == 5 else C_BLUE) if active else ((226, 232, 240) if done else C_BG)
        tcol = C_WHITE if active else (C_NAVY if done else C_MUTED)
        draw.rounded_rectangle([px0, 50, px, 88], radius=10, fill=fill)
        draw.text((px0 + 9, 59), txt, fill=tcol, font=f_ph)
        px = px0 - 6

    max_tw = max(400, px - 246 - 14)
    title_font = load_font(30, bold=True)
    for sz in (30, 27, 24, 22, 20):
        cand = load_font(sz, bold=True)
        if draw.textbbox((0, 0), step["title"], font=cand)[2] <= max_tw:
            title_font = cand
            break
    th = draw.textbbox((0, 0), step["title"], font=title_font)[3]
    draw.text((242, 24 + (90 - th) // 2 - 2), step["title"], fill=C_NAVY, font=title_font)


def draw_left_parts_panel(
    img: Image.Image,
    draw: ImageDraw.ImageDraw,
    step: dict[str, Any],
    cache_dir: pathlib.Path,
    audit: dict[str, Any],
) -> None:
    cbox = (42, 130, 514, PAGE_H - 172)
    is_door = step["chapter"] == 5
    draw.rounded_rectangle(list(cbox), radius=22, fill=C_ORANGE_BG if is_door else C_BLUE_LIGHT, outline=C_ORANGE_BORDER if is_door else C_BLUE_BORDER, width=3)
    draw.rounded_rectangle([cbox[0] + 2, cbox[1] + 2, cbox[2] - 2, cbox[1] + 50], radius=18, fill=C_ORANGE if is_door else C_BLUE)
    draw.text((cbox[0] + 20, cbox[1] + 12), "CHI TIẾT DÙNG TRONG BƯỚC NÀY", fill=C_WHITE, font=load_font(21, bold=True))

    # Orientation box anchored at bottom
    orient_lines = wrap_text(draw, step["orient"], load_font(17, semi=True), (cbox[2] - cbox[0]) - 56)
    oh = 46 + len(orient_lines) * 24 + 14
    oy1 = cbox[3] - 14
    oy0 = oy1 - oh
    draw.rounded_rectangle([cbox[0] + 14, oy0, cbox[2] - 14, oy1], radius=14, fill=C_AMBER_BG, outline=C_AMBER, width=2)
    draw.text((cbox[0] + 28, oy0 + 10), "CHIỀU ĐẶT & ĐỊNH HƯỚNG:", fill=C_AMBER, font=load_font(17, bold=True))
    ly = oy0 + 38
    for ln in orient_lines:
        draw.text((cbox[0] + 28, ly), ln, fill=C_NAVY, font=load_font(17, semi=True))
        ly += 24

    counts: dict[str, int] = {}
    order: list[str] = []
    for k in step["new_keys"]:
        pid = k.split("#")[0]
        if pid not in counts:
            order.append(pid)
            counts[pid] = 0
        counts[pid] += 1
    grouped = [(pid, counts[pid]) for pid in order]

    ssot_by_id = audit["ssot_by_id"]
    plate_lookup = audit["part_plate_lookup"]
    thumb_dir = cache_dir / "thumbs"
    cur_y = cbox[1] + 62
    max_y = oy0 - 12

    if grouped:
        mod_reserve = (68 + len(step["module_labels"]) * 34) if step["module_labels"] else 0
        sub_reserve = 105 if step["subpart_notes"] else 0
        avail = max(120, max_y - cur_y - mod_reserve - sub_reserve)
        row_h = min(200, max(132, avail // len(grouped) - 10))
        for pid, qty in grouped:
            se = ssot_by_id[pid]
            is_panel = se["kind"] == "panel"
            code_disp = "24A/24B" if se["code"] == "24" else se["code"]
            pstr = plate_lookup.get(pid, "")
            ry0, ry1 = cur_y, cur_y + row_h
            draw.rounded_rectangle([cbox[0] + 14, ry0, cbox[2] - 14, ry1], radius=14, fill=C_WHITE, outline=C_NAVY, width=2)
            tpath = thumb_dir / f"{pid}.png"
            if tpath.exists():
                paste_fit(img, tpath, (cbox[0] + 20, ry0 + 6, cbox[0] + 166, ry1 - 6), pad=2)

            # Large bold B&W-readable code badge!
            pw, _ = draw_code_badge(draw, cbox[0] + 174, ry0 + 10, code_disp, is_panel=is_panel, font_size=21)

            # Qty badge
            qtxt = f"x{qty}"
            fq = load_font(22, bold=True)
            qw = draw.textbbox((0, 0), qtxt, font=fq)[2] + 20
            col = C_BLUE if is_panel else C_ORANGE
            draw.rounded_rectangle([cbox[2] - qw - 22, ry0 + 10, cbox[2] - 22, ry0 + 46], radius=9, fill=col, outline=C_BLACK, width=1)
            draw.text((cbox[2] - qw - 12, ry0 + 12), qtxt, fill=C_WHITE, font=fq)

            # Vietnamese name
            vlines = wrap_text(draw, se["vi_name"], load_font(16, bold=True), (cbox[2] - 24) - (cbox[0] + 174))
            vy = ry0 + 54
            for vl in vlines[:2]:
                draw.text((cbox[0] + 174, vy), vl, fill=C_NAVY, font=load_font(16, bold=True))
                vy += 22

            # Plate pill
            draw.rounded_rectangle([cbox[0] + 174, ry1 - 36, cbox[2] - 24, ry1 - 10], radius=7, fill=(241, 245, 249), outline=C_BORDER, width=1)
            draw.text((cbox[0] + 182, ry1 - 32), pstr, fill=C_SLATE, font=load_font(14, bold=True))
            cur_y = ry1 + 10

    elif step["wiring_card"]:
        wc = step["wiring_card"]
        wcol = wc["color"]
        draw.rounded_rectangle([cbox[0] + 14, cur_y, cbox[2] - 14, max_y], radius=16, fill=C_WHITE, outline=wcol, width=3)
        draw.rounded_rectangle([cbox[0] + 16, cur_y + 2, cbox[2] - 16, cur_y + 46], radius=14, fill=wcol)
        draw.text((cbox[0] + 26, cur_y + 12), wc["group_title"], fill=C_WHITE, font=load_font(17, bold=True))
        wy = cur_y + 62
        for wl in wc["wires"]:
            for ln in wrap_text(draw, f"• {wl}", load_font(17, semi=True), (cbox[2] - cbox[0]) - 56):
                draw.text((cbox[0] + 26, wy), ln, fill=C_NAVY, font=load_font(17, semi=True))
                wy += 26
            wy += 10
        wy += 10
        draw.line([(cbox[0] + 26, wy), (cbox[2] - 26, wy)], fill=C_BORDER, width=2)
        wy += 14
        for ln in wrap_text(draw, wc["note"], load_font(16, semi=True), (cbox[2] - cbox[0]) - 56):
            draw.text((cbox[0] + 26, wy), ln, fill=C_SLATE, font=load_font(16, semi=True))
            wy += 24
        wy += 16
        if wy + 100 < max_y:
            draw.rounded_rectangle([cbox[0] + 24, wy, cbox[2] - 24, min(max_y - 12, wy + 108)], radius=12, fill=C_EMERALD_BG, outline=C_EMERALD, width=2)
            draw.text((cbox[0] + 36, wy + 10), "BẢNG 40 DÂY DEMO 2:", fill=C_EMERALD, font=load_font(16, bold=True))
            draw.text((cbox[0] + 36, wy + 36), "• docs/phan_cung/WIRE_LIST_LENGTHS.md", fill=C_NAVY, font=load_font(15, semi=True))
            draw.text((cbox[0] + 36, wy + 60), "• docs/phan_cung/WIRING_TABLE.md", fill=C_NAVY, font=load_font(15, semi=True))
            draw.text((cbox[0] + 36, wy + 84), "• Trang Web 3D tương tác /wokwi", fill=C_NAVY, font=load_font(15, semi=True))

    elif step["subassembly_card"]:
        scard = step["subassembly_card"]
        items_s = scard["items"]
        sh = 62 + len(items_s) * 34 + 66
        sy0, sy1 = cur_y, min(max_y, cur_y + sh)
        draw.rounded_rectangle([cbox[0] + 14, sy0, cbox[2] - 14, sy1], radius=16, fill=C_WHITE, outline=C_ORANGE, width=3)
        draw.rounded_rectangle([cbox[0] + 16, sy0 + 2, cbox[2] - 16, sy0 + 46], radius=14, fill=C_ORANGE)
        draw.text((cbox[0] + 24, sy0 + 12), scard["title"], fill=C_WHITE, font=load_font(16, bold=True))
        iy = sy0 + 58
        for it_txt in items_s:
            draw.text((cbox[0] + 26, iy), f"• {it_txt}", fill=C_NAVY, font=load_font(17, semi=True))
            iy += 32
        draw.line([(cbox[0] + 24, iy + 4), (cbox[2] - 24, iy + 4)], fill=C_BORDER, width=2)
        ny = iy + 12
        for ln in wrap_text(draw, scard["note"], load_font(15, semi=True), (cbox[2] - cbox[0]) - 56):
            draw.text((cbox[0] + 26, ny), ln, fill=C_SLATE, font=load_font(15, semi=True))
            ny += 22
        cur_y = sy1 + 12

    else:
        ny0, ny1 = cur_y, cur_y + 100
        draw.rounded_rectangle([cbox[0] + 14, ny0, cbox[2] - 14, ny1], radius=14, fill=C_WHITE, outline=C_BORDER, width=2)
        draw.text((cbox[0] + 26, ny0 + 16), "Bước lắp mô-đun / căn chỉnh", fill=C_NAVY, font=load_font(20, bold=True))
        draw.text((cbox[0] + 26, ny0 + 50), "Không thêm chi tiết in 3D mới ở bước này.", fill=C_SLATE, font=load_font(17, semi=True))
        cur_y = ny1 + 14

    if step["subpart_notes"]:
        s_lines: list[str] = []
        for note in step["subpart_notes"]:
            s_lines.extend(wrap_text(draw, f"• {note}", load_font(16, semi=True), (cbox[2] - cbox[0]) - 56))
        ny0 = cur_y + 2
        ny1 = min(max_y, ny0 + 44 + len(s_lines) * 24 + 10)
        draw.rounded_rectangle([cbox[0] + 14, ny0, cbox[2] - 14, ny1], radius=14, fill=C_WHITE, outline=C_ORANGE, width=2)
        draw.text((cbox[0] + 26, ny0 + 10), "LƯU Ý BỘ PHẬN CỤM PHỤ:", fill=C_ORANGE, font=load_font(16, bold=True))
        ly = ny0 + 36
        for ln in s_lines:
            draw.text((cbox[0] + 26, ly), ln, fill=C_NAVY, font=load_font(16, semi=True))
            ly += 24
        cur_y = ny1 + 10

    if step["module_labels"]:
        my0 = cur_y + 4
        my1 = min(max_y, my0 + 54 + len(step["module_labels"]) * 36)
        draw.rounded_rectangle([cbox[0] + 14, my0, cbox[2] - 14, my1], radius=14, fill=C_EMERALD_BG, outline=C_EMERALD, width=3)
        draw.text((cbox[0] + 26, my0 + 10), "MÔ-ĐUN ĐIỆN TỬ (ngoài 53 chi tiết in):", fill=C_EMERALD, font=load_font(16, bold=True))
        ly = my0 + 40
        for ml in step["module_labels"]:
            for ln in wrap_text(draw, f"• {ml}", load_font(16, semi=True), (cbox[2] - cbox[0]) - 56):
                draw.text((cbox[0] + 26, ly), ln, fill=C_NAVY, font=load_font(16, semi=True))
                ly += 22
            ly += 6


def draw_bottom_action_bar(draw: ImageDraw.ImageDraw, step: dict[str, Any]) -> None:
    by0, by1 = PAGE_H - 156, PAGE_H - 78
    draw.rounded_rectangle([42, by0, PAGE_W - 42, by1], radius=16, fill=C_WHITE, outline=C_BORDER, width=2)

    f_tag = load_font(18, bold=True)
    tag_txt = "THAO TÁC"
    tag_w = draw.textbbox((0, 0), tag_txt, font=f_tag)[2] + 28
    draw.rounded_rectangle([54, by0 + 14, 54 + tag_w, by1 - 14], radius=10, fill=C_ORANGE)
    draw.text((54 + 14, by0 + 25), tag_txt, fill=C_WHITE, font=f_tag)

    f_leg = load_font(16, semi=True)
    legend_items = (
        [("Tuyến dây nhóm", C_EMERALD), ("Đã lắp", C_GREY_PART)]
        if step["wire_groups"]
        else [("Đã lắp", C_GREY_PART), ("Tấm mới", C_BLUE), ("Kẹp/Khay mới", C_ORANGE), ("Hướng lắp", C_RED)]
    )
    leg_cursor = PAGE_W - 58
    for lbl, col in reversed(legend_items):
        tw = draw.textbbox((0, 0), lbl, font=f_leg)[2]
        ix0 = leg_cursor - (20 + 8 + tw)
        draw.rounded_rectangle([ix0, by0 + 29, ix0 + 20, by0 + 49], radius=5, fill=col)
        draw.text((ix0 + 28, by0 + 28), lbl, fill=C_SLATE, font=f_leg)
        leg_cursor = ix0 - 16

    cap_x = 54 + tag_w + 18
    max_cap_w = max(400, leg_cursor - cap_x - 16)
    cap_font = load_font(22, semi=True)
    for sz in (22, 20, 18, 17, 16, 15):
        cand = load_font(sz, semi=True)
        if draw.textbbox((0, 0), step["caption"], font=cand)[2] <= max_cap_w:
            cap_font = cand
            break
    cap_h = draw.textbbox((0, 0), step["caption"], font=cap_font)[3]
    draw.text((cap_x, by0 + (78 - cap_h) // 2 - 2), step["caption"], fill=C_NAVY, font=cap_font)


def draw_overview_card(
    img: Image.Image,
    draw: ImageDraw.ImageDraw,
    jid_prefix: str,
    box: tuple[int, int, int, int],
    cache_dir: pathlib.Path,
    projections: dict[str, Any],
) -> None:
    ov_path = cache_dir / "renders" / f"{jid_prefix}_overview.png"
    draw.rounded_rectangle(list(box), radius=14, fill=(248, 250, 252), outline=C_NAVY, width=3)
    draw.rounded_rectangle([box[0] + 2, box[1] + 2, box[2] - 2, box[1] + 32], radius=11, fill=C_NAVY)
    draw.text((box[0] + 12, box[1] + 5), "VỊ TRÍ TRÊN TOÀN MÔ HÌNH", fill=C_WHITE, font=load_font(15, bold=True))
    if ov_path.exists():
        ox, oy, sc, _, _ = paste_fit(img, ov_path, (box[0] + 6, box[1] + 34, box[2] - 6, box[3] - 6), pad=2)
        loc = projections.get(f"{jid_prefix}_overview", {}).get("locator")
        if loc:
            lx0 = max(box[0] + 8, ox + loc[0] * sc - 5)
            ly0 = max(box[1] + 36, oy + loc[1] * sc - 5)
            lx1 = min(box[2] - 8, ox + loc[2] * sc + 5)
            ly1 = min(box[3] - 8, oy + loc[3] * sc + 5)
            draw.rounded_rectangle([lx0, ly0, lx1, ly1], radius=6, outline=C_RED, width=4)


def compose_step_page(
    step: dict[str, Any],
    page_num: int,
    total_pages: int,
    cache_dir: pathlib.Path,
    projections: dict[str, Any],
    audit: dict[str, Any],
) -> Image.Image:
    sn = step["step"]
    jid_pre = f"step_{sn:02d}"
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    draw_step_header(draw, step)
    draw_left_parts_panel(img, draw, step, cache_dir, audit)

    stage = (532, 130, PAGE_W - 42, PAGE_H - 172)
    draw.rounded_rectangle(list(stage), radius=24, fill=C_WHITE, outline=C_BORDER, width=2)

    special = step["special_layout"]
    arr_cmap = {"red": C_RED, "blue": C_BLUE, "emerald": C_EMERALD, "orange": C_ORANGE}

    if special == "servo_zero_center":
        main_box = (stage[0] + 18, stage[1] + 20, stage[0] + 855, stage[3] - 20)
        mpath = cache_dir / "renders" / f"{jid_pre}_main.png"
        ox, oy, sc, _, _ = paste_fit(img, mpath, main_box, pad=8)
        for arr in projections.get(f"{jid_pre}_main", {}).get("arrows", []):
            draw_arrow(draw, ox + arr["x0"] * sc, oy + arr["y0"] * sc, ox + arr["x1"] * sc, oy + arr["y1"] * sc, color=C_RED)

        gx0, gy0, gx1, gy1 = stage[0] + 870, stage[1] + 20, stage[2] - 20, stage[1] + 680
        draw.rounded_rectangle([gx0, gy0, gx1, gy1], radius=18, fill=C_RED_BG, outline=C_RED, width=3)
        draw.rounded_rectangle([gx0 + 2, gy0 + 2, gx1 - 2, gy0 + 56], radius=15, fill=C_RED)
        draw.text((gx0 + 22, gy0 + 14), "BẮT BUỘC: ĐƯA SERVO VỀ 0° TRƯỚC KHI GẮN TAY ĐÒN", fill=C_WHITE, font=load_font(22, bold=True))

        steps_txt = [
            ("Cách 1: Tự động bằng Firmware ESP8266 (Khuyên dùng):", C_NAVY, True),
            ("1. Rút tay đòn trắng ra khỏi trục răng SG90 (trục để trần).", C_SLATE, False),
            ("2. Cấp nguồn 5V 2A qua DC-022 hoặc cáp USB đã nạp firmware:", C_SLATE, False),
            ("   firmware/esp8266_smarthome/esp8266_smarthome.ino (flash_mode=dio)", C_BLUE, True),
            ("3. Ngay trong setup(), firmware gọi doorServo.attach(D1) và", C_SLATE, False),
            ("   setMainDoorState(false) -> ghi doorServo.write(0) (0° Đóng).", C_NAVY, True),
            ("4. Chờ 2 giây để bánh răng SG90 dừng hẳn ở 0° rồi ngắt nguồn.", C_SLATE, False),
            ("", C_SLATE, False),
            ("Cách 2: Xác nhận qua giao diện Web UI (/ hoặc /wokwi):", C_NAVY, True),
            ("1. Khi ESP8266 kết nối Backend (cổng 8088), mở / hoặc /wokwi,", C_SLATE, False),
            ("   kiểm tra thẻ Cửa chính (main_door) đang ở trạng thái ĐÓNG (0°).", C_SLATE, False),
            ("2. An toàn Addendum A3: khi ngoại tuyến cửa tự khóa về 0°.", C_SLATE, False),
            ("", C_SLATE, False),
            ("Góc chuẩn Demo 2: 0° (Đóng) / 90° (Mở) · Cữ #12: -2° / +92°.", C_RED, True),
        ]
        ty = gy0 + 74
        for txt, col, is_b in steps_txt:
            if txt:
                draw.text((gx0 + 24, ty), txt, fill=col, font=load_font(19, bold=is_b, semi=not is_b))
            ty += 38 if txt else 16

        cp = cache_dir / "renders" / f"{jid_pre}_closeup.png"
        if cp.exists():
            paste_circle_closeup(img, cp, gx0 + 210, stage[3] - 210, 175, projections.get(f"{jid_pre}_closeup", {}), border_col=C_RED)
            draw_label_pill(draw, gx0 + 210, stage[3] - 392, "CẬN CẢNH TRỤC 0° (2.5x)", "red", 16)
        draw_overview_card(img, draw, jid_pre, (stage[2] - 380, stage[3] - 265, stage[2] - 20, stage[3] - 18), cache_dir, projections)

    elif special == "door_section_views":
        sec_box = (stage[0] + 18, stage[1] + 56, stage[0] + 868, stage[3] - 18)
        draw.rounded_rectangle([stage[0] + 18, stage[1] + 14, stage[0] + 868, stage[3] - 16], radius=18, fill=(248, 250, 252), outline=C_BLUE, width=2)
        draw.rounded_rectangle([stage[0] + 20, stage[1] + 16, stage[0] + 866, stage[1] + 54], radius=14, fill=C_BLUE)
        draw.text((stage[0] + 32, stage[1] + 24), "MẶT CẮT ĐỨNG GẠCH CHÉO 45° (X=73.0, Y=120.5 · NHÌN +Y -> -Y)", fill=C_WHITE, font=load_font(18, bold=True))
        sec_p = cache_dir / "renders" / f"{jid_pre}_section.png"
        if sec_p.exists():
            ox, oy, sc, _, _ = paste_fit(img, sec_p, sec_box, pad=6)
            sec_proj = projections.get(f"{jid_pre}_section", {})
            for cl in sec_proj.get("centerlines", []):
                draw_dashed_line(draw, ox + cl["x0"] * sc, oy + cl["y0"] * sc, ox + cl["x1"] * sc, oy + cl["y1"] * sc, color=C_RED, width=3)
                if cl.get("label"):
                    draw_label_pill(draw, ox + cl["x0"] * sc, sec_box[3] - 24, cl["label"], "red", 14, bounds=sec_box)
            left_rail_texts = {"#26 khóa tai", "Tay đòn + #25", "#24 trên (Z=78)", "Cánh cửa #13"}
            sec_items = []
            for lb in sec_proj.get("labels", []):
                px, py = ox + lb["x"] * sc, oy + lb["y"] * sc
                side = -1 if lb["text"] in left_rail_texts else 1
                tx = (sec_box[0] + 132) if side < 0 else (sec_box[2] - 142)
                sec_items.append({"ax": px, "ay": py, "tx": tx, "ty": py, "text": lb["text"], "color": lb.get("color", "blue")})
            draw_label_pills_non_overlapping(draw, sec_items, font_size=15, bounds=(sec_box[0], sec_box[1], sec_box[2], sec_box[3] - 44), with_leader=True)

        st_box = (stage[0] + 886, stage[1] + 14, stage[2] - 18, stage[1] + 640)
        draw.rounded_rectangle(list(st_box), radius=18, fill=(248, 250, 252), outline=C_ORANGE, width=2)
        draw.rounded_rectangle([st_box[0] + 2, st_box[1] + 2, st_box[2] - 2, st_box[1] + 40], radius=14, fill=C_ORANGE)
        draw.text((st_box[0] + 18, st_box[1] + 10), "HÌNH CHIẾU MẶT DƯỚI KỆ #12: 2 VẤU CỮ CHẶN -2° / +92°", fill=C_WHITE, font=load_font(18, bold=True))
        stp_p = cache_dir / "renders" / f"{jid_pre}_stops.png"
        if stp_p.exists():
            ox2, oy2, sc2, _, _ = paste_fit(img, stp_p, (st_box[0] + 8, st_box[1] + 44, st_box[2] - 8, st_box[3] - 8), pad=6)
            stp_items = [
                {
                    "ax": ox2 + lb["x"] * sc2,
                    "ay": oy2 + lb["y"] * sc2,
                    "tx": ox2 + lb["x"] * sc2 + (-85 if i == 0 else (85 if i == 1 else -45)),
                    "ty": oy2 + lb["y"] * sc2 + (55 if i == 2 else -48),
                    "text": lb["text"],
                    "color": lb.get("color", "red"),
                }
                for i, lb in enumerate(projections.get(f"{jid_pre}_stops", {}).get("labels", []))
            ]
            draw_label_pills_non_overlapping(draw, stp_items, font_size=16, bounds=st_box, with_leader=True)

        side_box = (stage[0] + 886, stage[1] + 658, stage[2] - 398, stage[3] - 16)
        draw.rounded_rectangle(list(side_box), radius=18, fill=(248, 250, 252), outline=C_RED, width=2)
        draw.rounded_rectangle([side_box[0] + 2, side_box[1] + 2, side_box[2] - 2, side_box[1] + 38], radius=14, fill=C_RED)
        draw.text((side_box[0] + 14, side_box[1] + 9), "CHIẾU CẠNH CỮ CHẶN -2° / +92°", fill=C_WHITE, font=load_font(16, bold=True))
        sd_p = cache_dir / "renders" / f"{jid_pre}_side_stops.png"
        if sd_p.exists():
            ox3, oy3, sc3, _, _ = paste_fit(img, sd_p, (side_box[0] + 6, side_box[1] + 42, side_box[2] - 6, side_box[3] - 6), pad=4)
            sd_items = []
            for i, lb in enumerate(projections.get(f"{jid_pre}_side_stops", {}).get("labels", [])):
                tx3 = (side_box[0] + 92) if i in (0, 1) else (side_box[2] - 92)
                ty3 = (side_box[1] + 82) if i in (0, 2) else (side_box[3] - 46)
                sd_items.append({"ax": ox3 + lb["x"] * sc3, "ay": oy3 + lb["y"] * sc3, "tx": tx3, "ty": ty3, "text": lb["text"], "color": lb.get("color", "red")})
            draw_label_pills_non_overlapping(draw, sd_items, font_size=14, bounds=(side_box[0] + 4, side_box[1] + 42, side_box[2] - 4, side_box[3] - 4), with_leader=True)

        draw_overview_card(img, draw, jid_pre, (stage[2] - 380, stage[3] - 285, stage[2] - 18, stage[3] - 16), cache_dir, projections)

    elif special == "door_open_closed":
        col_w = (stage[2] - stage[0] - 54) // 2
        for idx_c, (tag, hdr, col, desc) in enumerate([
            ("closed0", "TRẠNG THÁI 1: CỬA ĐÓNG 0° (MẶC ĐỊNH AN TOÀN)", C_BLUE, "Cánh cửa #13 phẳng khít khung #09 · Trụ #25 dừng trước cữ -2°"),
            ("open90", "TRẠNG THÁI 2: CỬA MỞ 90° VÀO PHÒNG KHÁCH", C_EMERALD, "Quay 90° quanh (73.0, 120.5) · Thoáng 30.2 mm tới P02 · Cữ +92°"),
        ]):
            bx0 = stage[0] + 18 + idx_c * (col_w + 18)
            bx1 = bx0 + col_w
            draw.rounded_rectangle([bx0, stage[1] + 14, bx1, stage[3] - 16], radius=18, fill=(248, 250, 252), outline=col, width=3)
            draw.rounded_rectangle([bx0 + 2, stage[1] + 16, bx1 - 2, stage[1] + 58], radius=15, fill=col)
            draw.text((bx0 + 18, stage[1] + 26), hdr, fill=C_WHITE, font=load_font(18, bold=True))

            p_iso = cache_dir / "renders" / f"{jid_pre}_{tag}.png"
            if p_iso.exists():
                paste_fit(img, p_iso, (bx0 + 10, stage[1] + 64, bx1 - 10, stage[1] + 740), pad=6)

            p_top = cache_dir / "renders" / f"{jid_pre}_top_{tag}.png"
            tbox = (bx0 + 14, stage[1] + 754, bx0 + 460, stage[3] - 62)
            draw.rounded_rectangle(list(tbox), radius=14, fill=C_WHITE, outline=C_BORDER, width=2)
            draw.text((tbox[0] + 12, tbox[1] + 6), "CHIẾU BẰNG TỪ TRÊN XUỐNG", fill=C_NAVY, font=load_font(15, bold=True))
            if p_top.exists():
                paste_fit(img, p_top, (tbox[0] + 6, tbox[1] + 28, tbox[2] - 6, tbox[3] - 6), pad=2)

            if idx_c == 0:
                cp = cache_dir / "renders" / f"{jid_pre}_closeup.png"
                if cp.exists():
                    paste_circle_closeup(img, cp, bx1 - 182, stage[3] - 220, 142, projections.get(f"{jid_pre}_closeup", {}), border_col=C_BLUE)
                    draw_label_pill(draw, bx1 - 182, stage[3] - 370, "CẬN CẢNH TRỤC 0°–90°", "blue", 14)
            else:
                draw_overview_card(img, draw, jid_pre, (bx1 - 365, stage[3] - 310, bx1 - 14, stage[3] - 62), cache_dir, projections)

            draw.rounded_rectangle([bx0 + 14, stage[3] - 54, bx1 - 14, stage[3] - 22], radius=8, fill=C_WHITE)
            draw.text((bx0 + 22, stage[3] - 48), desc, fill=C_NAVY, font=load_font(15, semi=True))

    elif special == "door_check_mistakes":
        main_box = (stage[0] + 18, stage[1] + 18, stage[0] + 716, stage[1] + 740)
        mpath = cache_dir / "renders" / f"{jid_pre}_main.png"
        if mpath.exists():
            paste_fit(img, mpath, main_box, pad=8)
        cp = cache_dir / "renders" / f"{jid_pre}_closeup.png"
        if cp.exists():
            paste_circle_closeup(img, cp, stage[0] + 198, stage[3] - 205, 162, projections.get(f"{jid_pre}_closeup", {}), border_col=C_ORANGE)
            draw_label_pill(draw, stage[0] + 198, stage[3] - 376, "KIỂM TRA RÃNH U [#25]", "orange", 15)
        draw_overview_card(img, draw, jid_pre, (stage[0] + 378, stage[3] - 265, stage[0] + 720, stage[3] - 18), cache_dir, projections)

        rx0, rx1 = stage[0] + 740, stage[2] - 20
        ck_box = (rx0, stage[1] + 18, rx1, stage[1] + 440)
        draw.rounded_rectangle(list(ck_box), radius=18, fill=C_EMERALD_BG, outline=C_EMERALD, width=3)
        draw.rounded_rectangle([rx0 + 2, ck_box[1] + 2, rx1 - 2, ck_box[1] + 52], radius=15, fill=C_EMERALD)
        draw.text((rx0 + 22, ck_box[1] + 14), "KIỂM TRA VẬN HÀNH CỬA (THỦ CÔNG & WEB UI)", fill=C_WHITE, font=load_font(21, bold=True))
        checks = [
            "1. Kiểm tra nguội (tắt nguồn): Nhẹ tay xoay cửa [#13] từ 0° đến 90°.",
            "   Cửa quay trơn trên 2 bản lề [#24A/#24B], không cấn sàn, cách P02 30.2 mm.",
            "2. Kiểm tra điện khởi động: Cấp nguồn 5V 2A qua DC-022. Cửa giữ yên ở 0°,",
            "   không rung giật hay phát tiếng rít kẹt bánh răng.",
            "3. Kiểm tra Web UI trực tuyến: Mở / hoặc /wokwi khi ESP8266 kết nối Backend,",
            "   bấm Mở/Đóng Cửa chính -> cửa mở mượt 90° và đóng phẳng 0°.",
            "4. Kiểm tra an toàn ngoại tuyến: Ngắt Backend -> khóa mở cửa (HTTP 403).",
        ]
        cy = ck_box[1] + 68
        for ln in checks:
            draw.text((rx0 + 22, cy), ln, fill=C_NAVY, font=load_font(18, semi=True))
            cy += 46

        mk_box = (rx0, stage[1] + 462, rx1, stage[3] - 18)
        draw.rounded_rectangle(list(mk_box), radius=18, fill=C_RED_BG, outline=C_RED, width=3)
        draw.rounded_rectangle([rx0 + 2, mk_box[1] + 2, rx1 - 2, mk_box[1] + 52], radius=15, fill=C_RED)
        draw.text((rx0 + 22, mk_box[1] + 14), "HỘP CẢNH BÁO: 6 LỖI THƯỜNG GẶP & CÁCH KHẮC PHỤC", fill=C_WHITE, font=load_font(21, bold=True))
        mistakes = [
            ("1. Đặt ngược thân SG90:", "Trục lệch khỏi (73.0, 120.5) -> Xoay trục sang phải (+X), bó dây đi sang trái (-X)."),
            ("2. Gắn tay đòn trước 0°:", "Đập cữ -2°/+92° gây gãy răng -> Tháo tay đòn, chạy firmware về 0° rồi mới gắn."),
            ("3. Kẹp dây Cable_Servo_D1:", "Dây võng vào cung quét cửa -> Luồn gọn qua lỗ Ø10 mm (X=44, Z=110) sang J3."),
            ("4. Tuột khỏi rãnh [#25]:", "Cửa không quay theo servo -> Đặt tay đòn 4.5 mm lọt giữa rãnh U 4.9 mm trên #25."),
            ("5. Quên lật 180° [#24B]:", "Lỗ Ø3.0 mm không úp được chốt [#24A] -> Tháo #24B xoay 180° quanh trục đứng."),
            ("6. Lắp ngược kệ [#12]:", "2 vấu cữ -2°/+92° quay lên trên -> Lật mặt khắc số 12 & 2 vấu cữ quay xuống (-Z)."),
        ]
        my = mk_box[1] + 68
        for m_h, m_b in mistakes:
            draw.text((rx0 + 22, my), m_h, fill=C_RED, font=load_font(18, bold=True))
            w_h = draw.textbbox((0, 0), m_h, font=load_font(18, bold=True))[2] + 10
            blines = wrap_text(draw, m_b, load_font(17, semi=True), (rx1 - rx0) - 44 - w_h)
            if blines:
                draw.text((rx0 + 22 + w_h, my + 1), blines[0], fill=C_NAVY, font=load_font(17, semi=True))
                for extra in blines[1:]:
                    my += 24
                    draw.text((rx0 + 40, my), extra, fill=C_NAVY, font=load_font(17, semi=True))
            my += 44

    else:
        has_before = bool(step["before_offsets_mm"]) and (cache_dir / "renders" / f"{jid_pre}_before.png").exists()
        main_y1 = (stage[3] - 258) if has_before else (stage[3] - 18)
        main_box = (stage[0] + 16, stage[1] + 16, stage[2] - 430, main_y1)
        mpath = cache_dir / "renders" / f"{jid_pre}_main.png"
        ox, oy, sc, _, _ = paste_fit(img, mpath, main_box, pad=8)

        mproj = projections.get(f"{jid_pre}_main", {})
        for arr in mproj.get("arrows", []):
            ax0 = ox + arr["x0"] * sc
            ay0 = oy + arr["y0"] * sc
            ax1 = ox + arr["x1"] * sc
            ay1 = oy + arr["y1"] * sc
            draw_arrow(draw, ax0, ay0, ax1, ay1, color=arr_cmap.get(arr.get("color", "red"), C_RED), width=7, head_len=24, head_w=18)
            if arr.get("label"):
                draw_label_pill(draw, ax0, ay0 - 20, arr["label"], "navy", 16, bounds=main_box)

        # Code callout badges directly on the main 3D render!
        main_lbl_items = [
            {
                "ax": ox + lb["x"] * sc,
                "ay": oy + lb["y"] * sc,
                "tx": ox + lb["x"] * sc + lb.get("dx", 0.0),
                "ty": oy + lb["y"] * sc + lb.get("dy", 0.0),
                "text": lb["text"],
                "color": lb.get("color", "navy"),
            }
            for lb in mproj.get("labels", [])
        ]
        if main_lbl_items:
            draw_label_pills_non_overlapping(draw, main_lbl_items, font_size=17, bounds=main_box, with_leader=False)

        if step["turn_model"]:
            draw_turn_model_icon(draw, stage[0] + 18, stage[1] + 18, step["turn_model"])

        ccx = stage[2] - 216
        ccy = stage[1] + 242
        crad = 186
        anchor = mproj.get("callout_anchor")
        if anchor:
            ax = ox + anchor[0] * sc
            ay = oy + anchor[1] * sc
            draw.line([(ax, ay), (ccx, ccy)], fill=C_WHITE, width=7)
            draw.line([(ax, ay), (ccx, ccy)], fill=C_ORANGE if step["chapter"] == 5 else C_BLUE, width=3)
            draw.ellipse([ax - 10, ay - 10, ax + 10, ay + 10], fill=C_WHITE, outline=C_RED, width=4)

        cp = cache_dir / "renders" / f"{jid_pre}_closeup.png"
        if cp.exists():
            paste_circle_closeup(
                img, cp, ccx, ccy, crad, projections.get(f"{jid_pre}_closeup", {}),
                border_col=C_ORANGE if step["chapter"] == 5 else C_BLUE,
            )
            draw_label_pill(draw, ccx, ccy - crad - 16, "PHÓNG CẬN CẢNH MỐI GHÉP (2.5x)", "orange" if step["chapter"] == 5 else "blue", 15)

        draw_overview_card(img, draw, jid_pre, (stage[2] - 398, stage[3] - 266, stage[2] - 18, stage[3] - 18), cache_dir, projections)

        if has_before:
            strip = (stage[0] + 18, stage[3] - 250, stage[2] - 420, stage[3] - 18)
            draw.rounded_rectangle(list(strip), radius=16, fill=(248, 250, 252), outline=C_BLUE_BORDER, width=2)
            draw.rounded_rectangle([strip[0] + 2, strip[1] + 2, strip[2] - 2, strip[1] + 34], radius=13, fill=C_NAVY)
            draw.text((strip[0] + 16, strip[1] + 6), "PHÂN RÃ KHỚP MỘNG: TRƯỚC KHI LẮP  ->  SAU KHI KHỚP KÍN", fill=C_WHITE, font=load_font(16, bold=True))

            mid_x = (strip[0] + strip[2]) // 2
            b_box = (strip[0] + 10, strip[1] + 40, mid_x - 36, strip[3] - 10)
            a_box = (mid_x + 36, strip[1] + 40, strip[2] - 10, strip[3] - 10)
            draw.rounded_rectangle(list(b_box), radius=10, fill=C_WHITE, outline=C_BORDER, width=1)
            draw.rounded_rectangle(list(a_box), radius=10, fill=C_WHITE, outline=C_EMERALD, width=2)

            bp = cache_dir / "renders" / f"{jid_pre}_before.png"
            bx, by, bsc, _, _ = paste_fit(img, bp, b_box, pad=4)
            bproj = projections.get(f"{jid_pre}_before", {})
            for arr in bproj.get("arrows", []):
                ax0 = max(b_box[0] + 8, min(b_box[2] - 8, bx + arr["x0"] * bsc))
                ay0 = max(b_box[1] + 8, min(b_box[3] - 8, by + arr["y0"] * bsc))
                ax1 = max(b_box[0] + 8, min(b_box[2] - 8, bx + arr["x1"] * bsc))
                ay1 = max(b_box[1] + 8, min(b_box[3] - 8, by + arr["y1"] * bsc))
                draw_arrow(draw, ax0, ay0, ax1, ay1, color=C_RED, width=5, head_len=16, head_w=12)
            b_items = [
                {"ax": bx + lb["x"] * bsc, "ay": by + lb["y"] * bsc, "text": lb["text"], "color": lb.get("color", "blue")}
                for lb in bproj.get("labels", [])
            ]
            draw_label_pills_non_overlapping(draw, b_items, font_size=12, bounds=b_box, with_leader=False)

            ap_p = cache_dir / "renders" / f"{jid_pre}_closeup.png"
            ax0, ay0, asc, _, _ = paste_fit(img, ap_p, a_box, pad=4)
            a_items = [
                {"ax": ax0 + lb["x"] * asc, "ay": ay0 + lb["y"] * asc, "text": lb["text"], "color": lb.get("color", "blue")}
                for lb in projections.get(f"{jid_pre}_closeup", {}).get("labels", [])
            ]
            draw_label_pills_non_overlapping(draw, a_items, font_size=12, bounds=a_box, with_leader=False)

            draw_label_pill(draw, b_box[0] + 54, b_box[1] + 18, "TRƯỚC", "orange", 13)
            draw_label_pill(draw, a_box[0] + 46, a_box[1] + 18, "SAU", "emerald", 13)
            draw_arrow(draw, mid_x - 28, (b_box[1] + b_box[3]) // 2, mid_x + 28, (b_box[1] + b_box[3]) // 2, color=C_BLUE, width=8, head_len=20, head_w=18)

    draw_bottom_action_bar(draw, step)
    draw_footer(draw, page_num, total_pages, f"Hướng dẫn lắp mô hình Demo 2 (v7) · Bước {sn:02d}/{len(STEPS)} · Tra mã chi tiết tại Trang 02–04")
    return img


def compose_final_page(cache_dir: pathlib.Path, total_pages: int) -> Image.Image:
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([42, 32, PAGE_W - 42, 128], radius=18, fill=C_NAVY)
    draw.text((72, 48), "HOÀN THIỆN MÔ HÌNH DEMO 2 & KIỂM TRA AN TOÀN TRƯỚC CẤP NGUỒN", fill=C_WHITE, font=load_font(35, bold=True))
    f_fb = load_font(21, bold=True)
    fb_txt = "53/53 CHI TIẾT · 34 MÃ · 0 ỐC · 0 KEO · ĐÁY PHẲNG"
    fb_w = draw.textbbox((0, 0), fb_txt, font=f_fb)[2] + 36
    draw.rounded_rectangle([PAGE_W - 64 - fb_w, 52, PAGE_W - 64, 106], radius=14, fill=C_EMERALD)
    draw.text((PAGE_W - 64 - fb_w + 18, 63), fb_txt, fill=C_WHITE, font=f_fb)

    box_l = (42, 148, PAGE_W // 2 - 14, 1140)
    box_r = (PAGE_W // 2 + 14, 148, PAGE_W - 42, 1140)
    for box, png_name, cap in [
        (box_l, "final_front_right.png", "Góc trước-phải: Khoang KT gọn P01A (Hub, Dual Relay, PAM8403, LM393, Bơm, YL-69)"),
        (box_r, "final_front_left.png", "Góc trước-trái: Mặt nạ P15 liền mảnh (#14), DC-022, cửa USB & Cửa Servo SG90"),
    ]:
        draw.rounded_rectangle(list(box), radius=20, fill=C_WHITE, outline=C_BORDER, width=2)
        p = cache_dir / "renders" / png_name
        if p.exists():
            paste_fit(img, p, (box[0] + 14, box[1] + 14, box[2] - 14, box[3] - 64), pad=6)
        draw.rounded_rectangle([box[0] + 16, box[3] - 54, box[2] - 16, box[3] - 12], radius=10, fill=C_BLUE_LIGHT)
        draw.text((box[0] + 28, box[3] - 44), cap, fill=C_NAVY, font=load_font(18, bold=True))

    # Red critical warning banner: J1 vs USB + LED D3 green & D4 red!
    draw.rounded_rectangle([42, 1160, PAGE_W - 42, 1300], radius=16, fill=C_RED_BG, outline=C_RED, width=3)
    draw.rounded_rectangle([58, 1176, 396, 1284], radius=12, fill=C_RED)
    draw.text((78, 1194), "CẢNH BÁO AN TOÀN", fill=C_WHITE, font=load_font(26, bold=True))
    draw.text((78, 1234), "NGUỒN J1 vs USB", fill=(254, 226, 226), font=load_font(22, bold=True))
    draw.text(
        (418, 1174),
        "• TUYỆT ĐỐI KHÔNG cắm đồng thời Adapter 5V 2A vào DC-022/J1 và cáp Micro-USB máy tính khi nạp code!",
        fill=C_RED,
        font=load_font(22, bold=True),
    )
    draw.text(
        (418, 1212),
        "• Khi nạp firmware (board_build.flash_mode = dio): rút nguồn 5V J1 trước rồi mới cắm cáp Micro-USB.",
        fill=C_NAVY,
        font=load_font(20, semi=True),
    )
    draw.text(
        (418, 1248),
        "• Khi vận hành đầy đủ (có Servo SG90 & Bơm 5V): rút cáp USB, chỉ cấp nguồn Adapter 5V 2A qua giắc DC-022.",
        fill=C_NAVY,
        font=load_font(20, semi=True),
    )

    # Bottom checklist card including D3 green & D4 red status LEDs
    draw.rounded_rectangle([42, 1318, PAGE_W - 42, 1568], radius=18, fill=C_WHITE, outline=C_EMERALD, width=3)
    draw.text((68, 1334), "BẢNG KIỂM TRA NGHIỆM THU TRƯỚC & KHI CẤP NGUỒN 5V 2A:", fill=C_EMERALD, font=load_font(23, bold=True))
    checks = [
        ("1. Đèn LED trạng thái PCB Hub v3.1 (D3 & D4)", "LED D3 (XANH LÁ) sáng ổn định báo nguồn +5V hợp lệ; LED D4 (ĐỎ · SD3/GPIO10) nháy báo trạng thái/cảnh báo."),
        ("2. An toàn nguồn 3.3V & ngõ loa BTL", "DHT11 (J13), KY-037 (J15), LM393 (J14) chỉ cấp +3.3V; Relay 2 jumper H; loa BTL (W28-W29) không nối GND."),
        ("3. Cơ khí 53/53 chi tiết & Cửa SG90", "Đủ 34 mã [#01..#34], đáy phẳng 0 chân; cửa #13 quay mượt 0°–90° trước cữ -2°/+92° (thoáng P02 30.2 mm)."),
        ("4. Tổng kiểm 40/40 dây gọn <= 30 cm", "40/40 dây dài 4.00–25.26 cm; kiểm tra thông mạch +5V/GND không chạm chập trước khi đóng nguồn 5V 2A."),
    ]
    cw = (PAGE_W - 140) // 2
    for idx, (h_txt, b_txt) in enumerate(checks):
        cx = 68 + (idx % 2) * (cw + 28)
        cy = 1380 + (idx // 2) * 88
        draw.text((cx, cy), h_txt, fill=C_NAVY, font=load_font(20, bold=True))
        blines = wrap_text(draw, b_txt, load_font(17, semi=True), cw)
        by = cy + 30
        for bl in blines[:2]:
            draw.text((cx, by), bl, fill=C_SLATE, font=load_font(17, semi=True))
            by += 24

    draw_footer(draw, total_pages, total_pages, "Hoàn thành lắp ghép mô hình Demo 2 · Smart Home Voice AI (Sách hướng dẫn v7)")
    return img


def compose_all_pages_and_pdf(audit: dict[str, Any], cache_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    assert_safe_out_dir(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    proj_path = cache_dir / "step_projections.json"
    projections: dict[str, Any] = json.loads(proj_path.read_text(encoding="utf-8")) if proj_path.exists() else {}
    for sp in sorted(cache_dir.glob("step_projections_s*.json")):
        try:
            projections.update(json.loads(sp.read_text(encoding="utf-8")))
        except Exception:
            pass

    total_pages = audit["total_pages"]
    pages: list[Image.Image] = []
    pages.append(compose_cover_page(audit, cache_dir, total_pages))
    pages.extend(compose_parts_index_pages(audit, cache_dir, total_pages))
    pages.append(compose_inventory_page(audit, cache_dir, total_pages))

    door_page_numbers: list[int] = []
    pnum = 6
    for ch in CHAPTERS:
        pages.append(compose_chapter_divider(ch, pnum, total_pages, cache_dir))
        if ch["id"] == 5:
            door_page_numbers.append(pnum)
        pnum += 1
        s0, s1 = ch["steps_range"]
        for st in STEPS:
            if s0 <= st["step"] <= s1:
                pages.append(compose_step_page(st, pnum, total_pages, cache_dir, projections, audit))
                if ch["id"] == 5:
                    door_page_numbers.append(pnum)
                pnum += 1

    pages.append(compose_final_page(cache_dir, total_pages))
    assert len(pages) == total_pages, f"Page count mismatch: {len(pages)} != {total_pages}"

    png_paths: list[pathlib.Path] = []
    for idx, im in enumerate(pages, 1):
        p = out_dir / f"page_{idx:02d}.png"
        im.save(p, format="PNG", dpi=(200, 200))
        png_paths.append(p)
        if idx % 10 == 0 or idx == total_pages:
            print(f"[PAGE V7] Saved {p.name} ({idx}/{total_pages})", flush=True)

    pdf_path = out_dir / PDF_FILENAME
    page_w_pt, page_h_pt = landscape(A4)
    c = pdf_canvas.Canvas(str(pdf_path), pagesize=(page_w_pt, page_h_pt))
    c.setTitle("Hướng dẫn lắp mô hình nhà thông minh 3D Demo 2 (v7)")
    c.setAuthor("Smart Home Voice AI - Demo 2 Manual Generator v7")
    for p in png_paths:
        c.drawImage(str(p), 0, 0, width=page_w_pt, height=page_h_pt, preserveAspectRatio=False)
        c.showPage()
    c.save()
    pdf_mb = round(pdf_path.stat().st_size / (1024 * 1024), 2)
    print(f"[PDF V7] Saved {pdf_path.name} ({pdf_mb} MB, {total_pages} pages)", flush=True)

    # Gate G3 automated verification via PyMuPDF
    import pymupdf

    doc = pymupdf.open(str(pdf_path))
    if doc.page_count != total_pages:
        raise RuntimeError(f"PDF page count {doc.page_count} != {total_pages}")

    min_parity = 100.0
    min_std = 999.0
    for idx in range(total_pages):
        pg = doc[idx]
        rect = pg.rect
        if abs(rect.width - page_w_pt) > 1.5 or abs(rect.height - page_h_pt) > 1.5:
            raise RuntimeError(f"Page {idx + 1} size mismatch: {rect.width}x{rect.height}")
        pix = pg.get_pixmap(dpi=90)
        pdf_im = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        png_im = Image.open(png_paths[idx]).convert("RGB").resize(pdf_im.size, Image.Resampling.BILINEAR)
        arr_pdf = np.asarray(pdf_im, dtype=np.float32)
        arr_png = np.asarray(png_im, dtype=np.float32)
        mad = float(np.mean(np.abs(arr_pdf - arr_png)))
        parity_pct = max(0.0, 100.0 * (1.0 - mad / 255.0))
        std_val = float(np.std(arr_png))
        min_parity = min(min_parity, parity_pct)
        min_std = min(min_std, std_val)
    doc.close()

    print(
        f"[VERIFY G3 V7] {total_pages}/{total_pages} pages OK · min_parity={min_parity:.2f}% · min_pixel_std={min_std:.1f}",
        flush=True,
    )
    if min_parity < 98.0 or min_std < 12.0:
        raise RuntimeError(f"G3 visual check failed: min_parity={min_parity:.2f}%, min_std={min_std:.1f}")

    # Save exact chapter map metadata for web asset builder
    (cache_dir / "chapters_v7.json").write_text(
        json.dumps({"total_pages": total_pages, "chapters": audit["chapters_manifest"]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    return {
        "page_count": total_pages,
        "step_count": len(STEPS),
        "door_step_count": audit["door_step_count"],
        "door_pages": door_page_numbers,
        "pdf_path": str(pdf_path),
        "pdf_size_mb": pdf_mb,
        "png_count": len(png_paths),
        "min_parity_pct": round(min_parity, 2),
        "min_pixel_std": round(min_std, 2),
        "chapters": audit["chapters_manifest"],
    }


def run_blender(
    spec_path: pathlib.Path,
    cache_dir: pathlib.Path,
    mode: str,
    shard: str = "",
    skip_existing: bool = False,
    only_jobs: str = "",
) -> None:
    cmd = [
        str(BLENDER_EXE),
        "--background",
        "--factory-startup",
        "--python",
        str(BLENDER_SCRIPT),
        "--",
        "--spec-json",
        str(spec_path),
        "--cache-dir",
        str(cache_dir),
        "--demo2-dir",
        str(DEMO2_NUMBERED_DIR),
        "--mode",
        mode,
    ]
    if shard:
        cmd.extend(["--shard", shard])
    if skip_existing:
        cmd.append("--skip-existing")
    if only_jobs:
        cmd.extend(["--only-jobs", only_jobs])
    print(f"[BLENDER V7] Running mode={mode} shard={shard or 'all'}", flush=True)
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Blender render failed (mode={mode}, exit={res.returncode})")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit-only", action="store_true")
    ap.add_argument("--render-smoke", action="store_true")
    ap.add_argument("--render-thumbnails", action="store_true")
    ap.add_argument("--render-steps", action="store_true")
    ap.add_argument("--compose", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--shard", default="")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--only-jobs", default="")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    ap.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR))
    args = ap.parse_args()

    t0 = time.time()
    out_dir = pathlib.Path(args.out_dir)
    audit = audit_ssot(out_dir)
    if not audit["passed"]:
        print("[FAIL G0 V7] SSOT / STEP AUDIT FAILED:", flush=True)
        for err in audit["errors"]:
            print(f"  - {err}", flush=True)
        return 2

    print(
        f"[PASS G0 V7] SSOT verified: {audit['unique_types']} types / {audit['total_instances']} instances / "
        f"{audit['plate_count']} plates / {audit['step_count']} steps (Door+Servo={audit['door_step_count']}, "
        f"pages={audit['total_pages']})",
        flush=True,
    )
    if args.audit_only:
        print(json.dumps(audit["chapters_manifest"], ensure_ascii=False, indent=2))
        return 0

    cache_dir = pathlib.Path(args.cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    spec_path = cache_dir / "manual_spec_v7.json"
    spec = build_render_spec(audit)
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[SPEC V7] Wrote {len(spec['render_jobs'])} Blender render jobs to {spec_path}", flush=True)

    if args.render_smoke:
        run_blender(spec_path, cache_dir, "smoke", skip_existing=args.skip_existing)
        return 0

    if args.render_thumbnails or args.all:
        run_blender(spec_path, cache_dir, "thumbnails", skip_existing=args.skip_existing)
    if args.render_steps or args.all:
        run_blender(
            spec_path,
            cache_dir,
            "steps",
            shard=args.shard,
            skip_existing=args.skip_existing,
            only_jobs=args.only_jobs,
        )
    if args.compose or args.all:
        res = compose_all_pages_and_pdf(audit, cache_dir, out_dir)
        print(f"[ALL DONE V7] {json.dumps(res, ensure_ascii=False)} in {time.time() - t0:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
