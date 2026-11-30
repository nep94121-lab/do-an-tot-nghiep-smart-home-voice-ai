"""LEGO21 — Canonical Generator for Vietnamese Lego-Style 3D Assembly Manual (v6).

Extends the v5 generator (commit 104d10a) to fix all Door + Servo SG90 defects and full-book framing:
  - 64 numbered one-action steps (max 3 printed parts/step, 45-70 target)
  - 76 A4 landscape pages (1 cover + 3 inventory + 7 chapter dividers + 64 steps + 1 final)
  - Dedicated 13-step Door + Servo SG90 chapter (14 pages incl. divider) with workbench P08 sub-assembly
  - Real planar cross-section at (X=77.0, Y=201.5) with Boolean 45-deg hatching, P05+P08 visible, and -2/+92 stop close-up
  - Every step shows: 2x-3x close-up circle callout + overview thumbnail with red locator
    + orientation note + matching tab/slot labels (A-A, B-B...) + LEGO turn-model icon when rotated
  - Exploded before -> after joint pairs on every tenon / dovetail / snap / hinge joint
  - Strict SSOT Gate G0: 51 types / 83 instances / 16 plates matching Desktop\\in 3 d\\README.md
    + zero invisible-target references
  - Hard guard blocking writes to v4, v5 output folders or protected paths.

Usage:
    python "hardware/in 3 d/scripts/build_lego_manual.py" --audit-only
    python "hardware/in 3 d/scripts/build_lego_manual.py" --render-smoke
    python "hardware/in 3 d/scripts/build_lego_manual.py" --render-thumbnails
    python "hardware/in 3 d/scripts/build_lego_manual.py" --render-steps --shard 1/4 --skip-existing
    python "hardware/in 3 d/scripts/build_lego_manual.py" --compose
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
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
PARTS_DIR = PRINT3D_ROOT / "parts"
PLATES_DIR = PRINT3D_ROOT / "plates"
META_DIR = PRINT3D_ROOT / "build_meta"

DESKTOP_KIT_DIR = pathlib.Path(r"C:\Users\LENOVO\Desktop\in 3 d")
DESKTOP_README = DESKTOP_KIT_DIR / "README.md"
BLENDER_EXE = pathlib.Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")
BLENDER_SCRIPT = SCRIPT_DIR / "blender_lego_render.py"

DEFAULT_OUT_DIR = pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v6")
DEFAULT_CACHE_DIR = pathlib.Path(r"C:\Users\LENOVO\datn-wt\agylego21_20261130\_render_cache")
PDF_FILENAME = "HUONG_DAN_LAP_MO_HINH_3D_LEGO_v6.pdf"

FORBIDDEN_OUT_DIRS = {
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v5").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\in 3 d").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\MACH_HUB_DIY_v3.1").resolve(),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN").resolve(),
}

# A4 Landscape @ 200 DPI (297 x 210 mm)
PAGE_W = 2339
PAGE_H = 1654

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_SEMI = r"C:\Windows\Fonts\seguisb.ttf"

# Clean LEGO-inspired studio palette
C_BG = (247, 249, 252)
C_WHITE = (255, 255, 255)
C_NAVY = (15, 36, 72)
C_BLUE = (37, 99, 235)
C_BLUE_LIGHT = (232, 241, 254)
C_BLUE_BORDER = (147, 197, 253)
C_ORANGE = (234, 88, 12)
C_ORANGE_BG = (255, 247, 237)
C_ORANGE_BORDER = (253, 186, 116)
C_RED = (220, 38, 38)
C_RED_BG = (254, 242, 242)
C_RED_BORDER = (252, 165, 165)
C_EMERALD = (5, 150, 105)
C_EMERALD_BG = (236, 253, 245)
C_EMERALD_BORDER = (110, 231, 183)
C_AMBER = (180, 83, 9)
C_AMBER_BG = (255, 251, 235)
C_AMBER_BORDER = (252, 211, 77)
C_SLATE = (51, 65, 85)
C_MUTED = (100, 116, 139)
C_BORDER = (203, 213, 225)
C_GREY_PART = (188, 196, 208)

# Camera helper
def cam(eye: list[float], target: list[float], scale: float, up_axis: str = "Y") -> dict[str, Any]:
    return {
        "eye_mm": eye,
        "target_mm": target,
        "ortho": True,
        "ortho_scale_mm": scale,
        "up_axis": up_axis,
    }


# Consistent base cameras (house spans X=0..406, Y=0..390, Z=-14..150 mm)
CAM_ISO_MAIN = cam([585.0, -395.0, 445.0], [203.0, 195.0, 62.0], 640.0)
CAM_ISO_FRONT_LEFT = cam([-185.0, -395.0, 440.0], [203.0, 195.0, 62.0], 640.0)
CAM_ISO_BASE = cam([560.0, -375.0, 465.0], [203.0, 185.0, 4.0], 590.0)
CAM_ISO_UNDERSIDE = cam([510.0, -360.0, -385.0], [203.0, 190.0, -6.0], 630.0)
CAM_OVERVIEW = cam([565.0, -370.0, 425.0], [203.0, 195.0, 48.0], 595.0)
CAM_OVERVIEW_UNDER = cam([520.0, -355.0, -365.0], [203.0, 190.0, -6.0], 590.0)

CAM_TECH_BAY = cam([305.0, -155.0, 230.0], [148.0, 102.0, 22.0], 265.0)
CAM_RELAYS = cam([375.0, -125.0, 215.0], [225.0, 96.0, 18.0], 225.0)
CAM_WALL_MID = cam([370.0, 15.0, 235.0], [198.0, 260.0, 102.0], 245.0)
CAM_WALL_FRONT_IN = cam([290.0, 390.0, 220.0], [182.0, 195.0, 78.0], 220.0)
CAM_GARDEN = cam([525.0, -140.0, 240.0], [332.0, 90.0, 32.0], 265.0)
CAM_GARDEN_BACK = cam([455.0, 325.0, 195.0], [328.0, 118.0, 32.0], 225.0)
CAM_FASCIA = cam([285.0, -210.0, 160.0], [132.0, 18.0, 25.0], 315.0)
CAM_FASCIA_BACK = cam([280.0, 240.0, 155.0], [130.0, 15.0, 25.0], 300.0)

# Dedicated Door + Servo SG90 cameras (coaxial axis X=77.0, Y=201.5)
CAM_DOOR_TOP_ISO = cam([180.0, 62.0, 215.0], [76.0, 200.0, 106.0], 130.0)
CAM_DOOR_FRONT_ISO = cam([245.0, -25.0, 205.0], [88.0, 196.0, 68.0], 235.0)
CAM_DOOR_INTERIOR_ISO = cam([230.0, 370.0, 190.0], [92.0, 200.0, 68.0], 205.0)
CAM_DOOR_INTERIOR_TOP = cam([185.0, 345.0, 185.0], [82.0, 200.0, 100.0], 115.0)
CAM_DOOR_CABLE = cam([225.0, -75.0, 205.0], [92.0, 155.0, 74.0], 275.0)
CAM_DOOR_SECTION_FRONT = cam([90.0, 340.0, 64.0], [90.0, 195.0, 64.0], 148.0)
CAM_DOOR_SIDE_STOPS = cam([165.0, 212.0, 102.0], [82.0, 204.5, 103.5], 42.0)
CAM_DOOR_TOP_PLAN = cam([102.0, 224.0, 360.0], [102.0, 224.0, 60.0], 150.0)

# Flat workbench transform for Door P08 sub-assembly (rot +90 deg X around bottom-front edge (78, 192, 2))
# Maps door back face (+Y) straight UP (+Z), front face flat on table Z=2, X=78..134, Y=92..192
DOOR_WORKBENCH_TRANSFORM: dict[str, Any] = {
    "pivot_mm": [78.0, 192.0, 2.0],
    "rot_x_deg": 90.0,
    "rot_y_deg": 0.0,
    "rot_z_deg": 0.0,
    "translate_mm": [0.0, 0.0, 0.0],
}
DOOR_WORKBENCH_PLANE: dict[str, Any] = {
    "center_xy_mm": [106.0, 142.0],
    "size_xy_mm": [112.0, 148.0],
    "z_top_mm": 2.0,
}
CAM_DOOR_WORKBENCH_HINGE = cam([10.0, 46.0, 118.0], [103.0, 142.0, 8.0], 138.0)
CAM_DOOR_WORKBENCH_COUPLER = cam([24.0, 30.0, 112.0], [100.0, 136.0, 9.0], 132.0)

# Clean short Vietnamese labels & display codes for all 51 printed parts
PART_SHORT_VI: dict[str, tuple[str, str]] = {
    "P01A_BASE_TECH_piece1of3": ("P01A (1/3)", "Nền khoang KT trái"),
    "P01A_BASE_TECH_piece2of3": ("P01A (2/3)", "Nền khoang KT giữa"),
    "P01A_BASE_TECH_piece3of3": ("P01A (3/3)", "Nền khu vườn phải"),
    "P01B_BASE_HOUSE_piece1of6": ("P01B (1/6)", "Nền nhà trước trái"),
    "P01B_BASE_HOUSE_piece2of6": ("P01B (2/6)", "Nền nhà trước giữa"),
    "P01B_BASE_HOUSE_piece3of6": ("P01B (3/6)", "Nền nhà trước phải"),
    "P01B_BASE_HOUSE_piece4of6": ("P01B (4/6)", "Nền nhà sau trái"),
    "P01B_BASE_HOUSE_piece5of6": ("P01B (5/6)", "Nền nhà sau giữa"),
    "P01B_BASE_HOUSE_piece6of6": ("P01B (6/6)", "Nền nhà sau phải"),
    "P02_WALL_BACK_piece1of3": ("P02 (1/3)", "Tường sau trái"),
    "P02_WALL_BACK_piece2of3": ("P02 (2/3)", "Tường sau giữa"),
    "P02_WALL_BACK_piece3of3": ("P02 (3/3)", "Tường sau phải"),
    "P03_WALL_LEFT": ("P03", "Tường hông trái"),
    "P04_WALL_RIGHT": ("P04", "Tường hông phải"),
    "P05_WALL_FRONT_piece1of3": ("P05 (1/3)", "Tường trước & khung cửa"),
    "P05_WALL_FRONT_piece2of3": ("P05 (2/3)", "Tường trước trụ giữa"),
    "P05_WALL_FRONT_piece3of3": ("P05 (3/3)", "Tường trước phải"),
    "P06_WALL_MID": ("P06", "Vách ngăn giữa (LED/DHT)"),
    "P07_SERVO_SHELF": ("P07", "Kệ Servo SG90 (-2°/+92°)"),
    "P08_DOOR_LEAF": ("P08", "Cánh cửa chính"),
    "P09_GARDEN_LEFT": ("P09", "Vách trái hộp vườn"),
    "P10_WATER_DIVIDER": ("P10", "Vách ngăn bể nước"),
    "P11_GARDEN_RIGHT": ("P11", "Vách phải hộp vườn"),
    "P12_GARDEN_FRONT": ("P12", "Vách trước hộp vườn"),
    "P13_GARDEN_BACK": ("P13", "Vách sau hộp vườn"),
    "P14_SOIL_BRIDGE": ("P14", "Cầu giữ đầu dò ẩm đất"),
    "P15_TECH_FASCIA_piece1of2": ("P15 (1/2)", "Mặt nạ KT trái (USB/DC)"),
    "P15_TECH_FASCIA_piece2of2": ("P15 (2/2)", "Mặt nạ KT phải (lưới loa)"),
    "P16_PCB_PLATE": ("P16", "Tấm đế nâng Hub PCB"),
    "P17_BASE_JOINER": ("P17", "Thanh nối nền mặt dưới"),
    "SUP01_CORNER_CLIP_WALL": ("SUP01", "Kẹp góc 90° tường cao"),
    "SUP01B_T_CLIP_WALL": ("SUP01B", "Kẹp chữ T vách P06-P02"),
    "SUP02_CORNER_CLIP_LOW": ("SUP02", "Kẹp góc 90° thấp & vườn"),
    "SUP03_SEAM_U_CLIP": ("SUP03", "Kẹp chữ U khóa mối nối"),
    "SUP04_BASE_FOOT_CLIP": ("SUP04", "Chân đế góc nâng 11 mm"),
    "SUP05_P16_TENON_RISER": ("SUP05", "Trụ mộng nâng tấm P16"),
    "SUP05B_CARRIER_TENON_PEG": ("SUP05B", "Chốt mộng khóa khay mạch"),
    "SUP06_HUB_PCB_SNAP_CARRIER": ("SUP06", "Khay đàn hồi Hub PCB"),
    "SUP07_RELAY_SNAP_CADDY": ("SUP07", "Khay đàn hồi Relay 1 kênh"),
    "SUP08_PAM8403_SNAP_TRAY": ("SUP08", "Khay kẹp mạch PAM8403"),
    "SUP09_SPEAKER_SNAP_RETAINER": ("SUP09", "Ngàm ép giữ loa 28 mm"),
    "SUP10_DOOR_MORTISE_HINGE": ("SUP10", "Bản lề mộng 2 lá (10A/10B)"),
    "SUP10B_DOOR_HORN_COUPLER": ("SUP10B", "Ngàm chữ U kéo cửa SG90"),
    "SUP11_SG90_SNAP_SADDLE": ("SUP11", "Ngàm kẹp tai Servo SG90"),
    "SUP12_DHT11_SNAP_CRADLE": ("SUP12", "Giá cài cảm biến DHT11"),
    "SUP13_KY037_SNAP_CRADLE": ("SUP13", "Giá cài cảm biến KY-037"),
    "SUP14_LM393_SNAP_CRADLE": ("SUP14", "Giá cài mạch LM393"),
    "SUP15_WATER_TANK_LINER": ("SUP15", "Lòng bể nước chống thấm"),
    "SUP16_DC022_STRAIN_RELIEF": ("SUP16", "Vòng chống tuột DC-022"),
    "SUP17_LED5MM_RETAINING_COLLAR": ("SUP17", "Vòng khóa LED 5 mm"),
    "SUP18_BUZZER_SNAP_COLLAR": ("SUP18", "Chụp giữ còi 5V TMB12A05"),
}

CHAPTERS: list[dict[str, Any]] = [
    {
        "id": 1,
        "short": "1. Nền",
        "title": "CHƯƠNG 1: LẮP KHUNG NỀN & CHÂN ĐẾ",
        "subtitle": "Ghép mộng đuôi én 9 mảnh sàn (P01A, P01B), khóa 2 thanh P17 dưới đáy, 4 chân đế SUP04 và 3 kẹp mép SUP03.",
        "steps_range": (1, 9),
        "color": C_BLUE,
        "bullets": [
            "18 bản thể in 3D · 9 bước chi tiết (tối đa 3 chi tiết/bước).",
            "Luôn đặt các mảnh nền trên mặt bàn phẳng trước khi trượt khớp đuôi én (khe hở 0.20 mm).",
            "Chỉ lật mặt đáy sau khi 2 nửa P01A và P01B đã khớp thẳng hàng để ép 2 thanh P17.",
        ],
    },
    {
        "id": 2,
        "short": "2. Tường",
        "title": "CHƯƠNG 2: DỰNG HỆ TƯỜNG NHÀ & KHÓA GÓC",
        "subtitle": "Ghép tường sau P02, vách giữa P06, tường hông P03/P04, tường trước P05 và khóa chặt các góc bằng SUP01, SUP01B, SUP02, SUP03.",
        "steps_range": (10, 19),
        "color": C_BLUE,
        "bullets": [
            "18 bản thể in 3D · 10 bước chi tiết.",
            "Ghép đuôi én P02 và P05 trên mặt phẳng trước khi dựng đứng cắm mộng răng lược xuống rãnh nền.",
            "Trượt kẹp góc SUP01, SUP01B, SUP02 từ trên xuống sau khi tường đã khít hoàn toàn.",
        ],
    },
    {
        "id": 3,
        "short": "3. Khoang KT",
        "title": "CHƯƠNG 3: KHOANG KỸ THUẬT & MẠCH TRUNG TÂM",
        "subtitle": "Lắp cụm nâng PCB Hub (4x SUP05, P16, 4x SUP05B, SUP06), gắn PCB Hub DIY v3.1 + NodeMCU v2, 2 Relay (SUP07) và PAM8403 (SUP08).",
        "steps_range": (20, 29),
        "color": C_EMERALD,
        "bullets": [
            "19 bản thể in 3D + 5 mô-đun điện tử (ngoài 83 chi tiết in) · 10 bước chi tiết.",
            "Đặt NodeMCU ESP8266 v2 Amica đúng chiều cổng Micro-USB hướng thẳng ra phía trước (-Y).",
            "Kiểm tra jumper Relay 2 (đỏ opto) đặt đúng vị trí H trước khi ấn vào khay SUP07.",
        ],
    },
    {
        "id": 4,
        "short": "4. Đèn & CB",
        "title": "CHƯƠNG 4: ĐÈN LED 5 MM, CÒI 5V & CẢM BIẾN TƯỜNG",
        "subtitle": "Lắp 2 đèn LED 5 mm (SUP17), cảm biến nhiệt ẩm DHT11 (SUP12) trên vách P06; lắp Còi 5V (SUP18) và cảm biến âm thanh KY-037 (SUP13) trên P05.",
        "steps_range": (30, 33),
        "color": C_EMERALD,
        "bullets": [
            "5 bản thể in 3D + 5 mô-đun điện tử · 4 bước chi tiết.",
            "Đèn phòng khách (D0) chiếu sang phòng khách (-X), đèn phòng ngủ (D4) chiếu sang phòng ngủ (+X).",
            "Cảm biến KY-037 hướng đầu micro electret tròn qua lỗ 10.5 mm trên mặt tiền P05.",
        ],
    },
    {
        "id": 5,
        "short": "5. Vườn",
        "title": "CHƯƠNG 5: KHU VƯỜN THÔNG MINH & BỂ NƯỚC",
        "subtitle": "Dựng 5 vách hộp vườn P09-P13, khóa 4 kẹp góc SUP02, lắp mạch LM393 (SUP14) mặt sau khô, cầu YL-69 (P14) và bể chống thấm SUP15 + Bơm 5V.",
        "steps_range": (34, 41),
        "color": C_EMERALD,
        "bullets": [
            "12 bản thể in 3D + 3 mô-đun điện tử · 8 bước chi tiết.",
            "Lòng bể SUP15 đã đúc 4 lớp đáy đặc 0.8 mm + 3 thành chống thấm, không cần keo hay silicon.",
            "Mạch LM393 luôn đặt ở mặt sau khô của P13, tuyệt đối cách ly khỏi khoang đất và nước.",
        ],
    },
    {
        "id": 6,
        "short": "6. Cửa SG90",
        "title": "CHƯƠNG 6 (TRỌNG TÂM): CỬA CHÍNH & SERVO SG90 ĐỒNG TÂM",
        "subtitle": "13 bước chuyên sâu: Kệ P07, Servo SG90 lật ngược, kẹp SUP11, dây Cable_Servo_D1 -> J3, đưa về 0°, tay đòn, 2 lá bản lề 10A, cụm phụ cánh cửa P08 nằm ngang trên bàn (2x 10B + SUP10B), lắp lên trục 10A, mặt cắt gạch chéo, đóng/mở 0°-90° và hộp lỗi thường gặp.",
        "steps_range": (42, 54),
        "color": C_ORANGE,
        "bullets": [
            "6 bản thể in 3D (P07, SUP11, 2x SUP10, SUP10B, P08) + SG90 + tay đòn trắng · 13 bước chi tiết.",
            "Mọi chi tiết quay quanh 1 trục đồng tâm duy nhất tại (X=77.0, Y=201.5 mm), cữ chặn đúc liền -2° / +92° trên P07.",
            "BẮT BUỘC đưa Servo SG90 về góc 0° bằng firmware/Web UI TRƯỚC KHI gắn tay đòn trắng; lắp cụm phụ P08 nằm ngang trên bàn trước khi treo vào khung.",
        ],
    },
    {
        "id": 7,
        "short": "7. Mặt nạ & Dây",
        "title": "CHƯƠNG 7: MẶT NẠ KỸ THUẬT P15 & ĐI DÂY THEO NHÓM MÔ-ĐUN",
        "subtitle": "Ghép mặt nạ P15 (1/2+2/2), lắp Loa 28 mm (SUP09) và giắc DC-022 (SUP16), sau đó đi 7 tuyến dây tách biệt theo nhóm mô-đun (40/40 dây <= 30 cm).",
        "steps_range": (55, 64),
        "color": C_NAVY,
        "bullets": [
            "5 bản thể in 3D + 2 mô-đun (Loa 28 mm, DC-022) + 7 bước đi dây ngắn gọn.",
            "Đối chiếu màu dây và chân cắm chi tiết tại docs/HARDWARE_BUILD_GUIDE.md, WIRING_TABLE.md và /wokwi.",
            "An toàn nguồn: DHT11, KY-037, LM393 chỉ cấp +3.3V; ngõ loa BTL PAM8403 tuyệt đối không nối GND.",
        ],
    },
]


def closeup_cam(center: list[float], offset: list[float], scale: float) -> dict[str, Any]:
    return cam([center[0] + offset[0], center[1] + offset[1], center[2] + offset[2]], center, scale)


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


# 64 Numbered LEGO Assembly Steps (verified 83/83 printed instances, max 3 printed parts/step)
STEPS: list[dict[str, Any]] = [
    # ================= CHAPTER 1: BASE (Steps 1-9) =================
    step_def(
        1, 1,
        "Ghép mộng đuôi én P01A (1/3) và P01A (2/3)",
        "Đặt phẳng P01A (1/3) và (2/3) trên bàn; trượt khớp đuôi én D1-D1 từ trên xuống cho phẳng mặt.",
        "Mặt khắc mã chữ P01A quay lên trên; mép có rãnh mộng hình chữ nhật quay vào giữa.",
        ["P01A_BASE_TECH_piece1of3#0", "P01A_BASE_TECH_piece2of3#0"],
        cam([330.0, -240.0, 290.0], [130.0, 92.0, 0.0], 340.0),
        closeup_cam([147.0, 92.0, 0.0], [75.0, -75.0, 95.0], 92.0),
        [147.0, 92.0, 0.0],
        {"min": [0.0, 0.0, -3.0], "max": [255.0, 182.0, 2.0]},
        arrows_3d=[{"start_mm": [185.0, 92.0, 20.0], "end_mm": [150.0, 92.0, 1.0]}],
        closeup_arrows_3d=[{"start_mm": [172.0, 92.0, 14.0], "end_mm": [149.0, 92.0, 1.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [134.0, 74.0, 2.0], "text": "D1", "color": "blue"},
            {"xyz_mm": [160.0, 74.0, 2.0], "text": "D1", "color": "orange"},
        ],
        before_offsets_mm={"P01A_BASE_TECH_piece2of3#0": [22.0, 0.0, 0.0]},
        before_arrows_3d=[{"start_mm": [178.0, 92.0, 4.0], "end_mm": [152.0, 92.0, 1.0]}],
        before_labels_3d=[
            {"xyz_mm": [136.0, 74.0, 2.0], "text": "D1", "color": "blue"},
            {"xyz_mm": [178.0, 74.0, 2.0], "text": "D1", "color": "orange"},
        ],
    ),
    step_def(
        2, 1,
        "Ghép mộng đuôi én P01A (3/3) hoàn thiện sàn kỹ thuật",
        "Trượt mảnh P01A (3/3) vào rãnh đuôi én D2-D2 bên phải P01A (2/3) cho khít phẳng toàn bộ sàn kỹ thuật.",
        "Mặt khắc P01A (3/3) hướng lên trên; các rãnh cắm hộp vườn nằm phía bên phải (+X).",
        ["P01A_BASE_TECH_piece3of3#0"],
        cam([445.0, -280.0, 340.0], [205.0, 92.0, 0.0], 455.0),
        closeup_cam([252.5, 92.0, 0.0], [75.0, -75.0, 95.0], 92.0),
        [252.5, 92.0, 0.0],
        {"min": [248.0, 0.0, -3.0], "max": [406.0, 182.0, 2.0]},
        arrows_3d=[{"start_mm": [305.0, 92.0, 24.0], "end_mm": [258.0, 92.0, 1.0]}],
        closeup_arrows_3d=[{"start_mm": [278.0, 92.0, 14.0], "end_mm": [254.0, 92.0, 1.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [240.0, 74.0, 2.0], "text": "D2", "color": "blue"},
            {"xyz_mm": [266.0, 74.0, 2.0], "text": "D2", "color": "orange"},
        ],
        before_offsets_mm={"P01A_BASE_TECH_piece3of3#0": [22.0, 0.0, 0.0]},
        before_arrows_3d=[{"start_mm": [284.0, 92.0, 4.0], "end_mm": [256.0, 92.0, 1.0]}],
        before_labels_3d=[
            {"xyz_mm": [240.0, 74.0, 2.0], "text": "D2", "color": "blue"},
            {"xyz_mm": [284.0, 74.0, 2.0], "text": "D2", "color": "orange"},
        ],
    ),
    step_def(
        3, 1,
        "Ghép 3 mảnh hàng trước nền nhà P01B (1/6, 2/6, 3/6)",
        "Ghép phẳng 3 mảnh hàng trước P01B theo hai mối đuôi én D3-D3 (trái) và D4-D4 (phải).",
        "Mặt khắc P01B quay lên trên; hàng ô lục giác giảm nhựa hướng đều nhau, cạnh có mộng răng hướng về phía P01A.",
        ["P01B_BASE_HOUSE_piece1of6#0", "P01B_BASE_HOUSE_piece2of6#0", "P01B_BASE_HOUSE_piece3of6#0"],
        CAM_ISO_BASE,
        closeup_cam([128.0, 218.0, 0.0], [75.0, -75.0, 95.0], 95.0),
        [128.0, 218.0, 0.0],
        {"min": [0.0, 174.0, -3.0], "max": [406.0, 265.0, 2.0]},
        arrows_3d=[
            {"start_mm": [95.0, 218.0, 25.0], "end_mm": [125.0, 218.0, 1.0]},
            {"start_mm": [305.0, 218.0, 25.0], "end_mm": [275.0, 218.0, 1.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [104.0, 218.0, 14.0], "end_mm": [127.0, 218.0, 1.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [114.0, 204.0, 2.0], "text": "D3", "color": "blue"},
            {"xyz_mm": [140.0, 204.0, 2.0], "text": "D3", "color": "orange"},
        ],
        before_offsets_mm={
            "P01B_BASE_HOUSE_piece1of6#0": [-20.0, 0.0, 0.0],
            "P01B_BASE_HOUSE_piece3of6#0": [20.0, 0.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [104.0, 218.0, 4.0], "end_mm": [126.0, 218.0, 1.0]}],
        before_labels_3d=[
            {"xyz_mm": [100.0, 204.0, 2.0], "text": "D3", "color": "blue"},
            {"xyz_mm": [140.0, 204.0, 2.0], "text": "D3", "color": "orange"},
        ],
    ),
    step_def(
        4, 1,
        "Ghép 3 mảnh hàng sau nền nhà P01B (4/6, 5/6, 6/6)",
        "Ghép phẳng 3 mảnh hàng sau P01B theo hai mối đuôi én D5-D5 và D6-D6 trước khi ghép vào hàng trước.",
        "Mặt khắc P01B hướng lên trên; các rãnh tường sau P02 nằm sát mép ngoài phía sau (+Y).",
        ["P01B_BASE_HOUSE_piece4of6#0", "P01B_BASE_HOUSE_piece5of6#0", "P01B_BASE_HOUSE_piece6of6#0"],
        CAM_ISO_BASE,
        closeup_cam([272.5, 325.0, 0.0], [75.0, -75.0, 95.0], 98.0),
        [272.5, 325.0, 0.0],
        {"min": [0.0, 260.0, -3.0], "max": [406.0, 390.0, 2.0]},
        arrows_3d=[
            {"start_mm": [95.0, 325.0, 25.0], "end_mm": [126.0, 325.0, 1.0]},
            {"start_mm": [305.0, 325.0, 25.0], "end_mm": [274.0, 325.0, 1.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [298.0, 325.0, 14.0], "end_mm": [274.0, 325.0, 1.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [260.0, 310.0, 2.0], "text": "D6", "color": "blue"},
            {"xyz_mm": [286.0, 310.0, 2.0], "text": "D6", "color": "orange"},
        ],
        before_offsets_mm={
            "P01B_BASE_HOUSE_piece4of6#0": [-20.0, 16.0, 0.0],
            "P01B_BASE_HOUSE_piece5of6#0": [0.0, 16.0, 0.0],
            "P01B_BASE_HOUSE_piece6of6#0": [20.0, 16.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [298.0, 340.0, 4.0], "end_mm": [274.0, 340.0, 1.0]}],
        before_labels_3d=[
            {"xyz_mm": [258.0, 325.0, 2.0], "text": "D6", "color": "blue"},
            {"xyz_mm": [298.0, 325.0, 2.0], "text": "D6", "color": "orange"},
        ],
    ),
    step_def(
        5, 1,
        "Khóa 2 hàng P01B và lồng khớp mộng sàn P01A với P01B",
        "Đẩy thẳng hàng sau P01B vào hàng trước, rồi lồng 4 mộng khóa B1-B1 giữa sàn P01A và sàn P01B trên mặt bàn phẳng.",
        "Giữ cả hai cụm nằm sát mặt bàn phẳng để không gãy đầu mộng đuôi én khi ép khớp.",
        [],
        CAM_ISO_BASE,
        closeup_cam([203.0, 174.0, 0.0], [75.0, -75.0, 95.0], 115.0),
        [203.0, 174.0, 0.0],
        {"min": [0.0, 155.0, -3.0], "max": [406.0, 275.0, 2.0]},
        arrows_3d=[
            {"start_mm": [100.0, 145.0, 16.0], "end_mm": [100.0, 173.0, 1.0]},
            {"start_mm": [306.0, 145.0, 16.0], "end_mm": [306.0, 173.0, 1.0]},
            {"start_mm": [203.0, 298.0, 16.0], "end_mm": [203.0, 265.0, 1.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [203.0, 145.0, 14.0], "end_mm": [203.0, 173.0, 1.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [188.0, 162.0, 2.0], "text": "B1", "color": "blue"},
            {"xyz_mm": [188.0, 186.0, 2.0], "text": "B1", "color": "orange"},
        ],
        before_offsets_mm={
            "P01A_BASE_TECH_piece1of3#0": [0.0, -18.0, 0.0],
            "P01A_BASE_TECH_piece2of3#0": [0.0, -18.0, 0.0],
            "P01A_BASE_TECH_piece3of3#0": [0.0, -18.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [203.0, 148.0, 4.0], "end_mm": [203.0, 172.0, 1.0]}],
        before_labels_3d=[
            {"xyz_mm": [188.0, 145.0, 2.0], "text": "B1", "color": "blue"},
            {"xyz_mm": [188.0, 184.0, 2.0], "text": "B1", "color": "orange"},
        ],
    ),
    step_def(
        6, 1,
        "Lật mặt đáy: ép 2x thanh nối P17 khóa cứng P01A + P01B",
        "Lật úp toàn bộ sàn xuống bàn; ép 2 thanh nối P17 từ mặt dưới xuyên 4 chốt vuông mỗi thanh vào rãnh J1-J1.",
        "4 chốt nhô trên thanh P17 hướng lên trên cắm xuyên qua rãnh P01A và P01B; mặt phẳng khắc P17 quay ra ngoài đáy.",
        ["P17_BASE_JOINER#0", "P17_BASE_JOINER#1"],
        CAM_ISO_UNDERSIDE,
        closeup_cam([100.0, 174.0, -5.0], [75.0, -75.0, -90.0], 105.0),
        [100.0, 174.0, -5.0],
        {"min": [62.0, 155.0, -8.0], "max": [345.0, 194.0, 1.0]},
        overview_camera=CAM_OVERVIEW_UNDER,
        turn_model="LẬT ÚP MẶT ĐÁY 180°",
        arrows_3d=[
            {"start_mm": [100.0, 174.0, -48.0], "end_mm": [100.0, 174.0, -8.0]},
            {"start_mm": [306.0, 174.0, -48.0], "end_mm": [306.0, 174.0, -8.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [100.0, 174.0, -34.0], "end_mm": [100.0, 174.0, -8.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [80.0, 166.0, -8.0], "text": "J1", "color": "orange"},
            {"xyz_mm": [80.0, 166.0, -1.0], "text": "J1", "color": "blue"},
        ],
        before_offsets_mm={
            "P17_BASE_JOINER#0": [0.0, 0.0, -18.0],
            "P17_BASE_JOINER#1": [0.0, 0.0, -18.0],
        },
        before_arrows_3d=[{"start_mm": [100.0, 174.0, -28.0], "end_mm": [100.0, 174.0, -5.0]}],
        before_labels_3d=[
            {"xyz_mm": [80.0, 166.0, -24.0], "text": "J1", "color": "orange"},
            {"xyz_mm": [80.0, 166.0, -2.0], "text": "J1", "color": "blue"},
        ],
    ),
    step_def(
        7, 1,
        "Lồng 2x chân đế SUP04 vào 2 góc trước tấm sàn",
        "Đẩy trượt 2 chân đế SUP04 ôm sát 2 góc ngoài phía trước của P01A theo hướng chéo góc F1-F1, F2-F2.",
        "Rãnh kẹp góc 90° của SUP04 ôm trọn mép dày 3.0 mm; mặt đáy trụ nâng 11 mm hướng xuống đất.",
        ["SUP04_BASE_FOOT_CLIP#0", "SUP04_BASE_FOOT_CLIP#1"],
        CAM_ISO_UNDERSIDE,
        closeup_cam([8.0, 8.0, -8.0], [72.0, -78.0, -85.0], 88.0),
        [8.0, 8.0, -8.0],
        {"min": [-6.0, -6.0, -16.0], "max": [412.0, 35.0, 2.0]},
        overview_camera=CAM_OVERVIEW_UNDER,
        arrows_3d=[
            {"start_mm": [-26.0, -26.0, -32.0], "end_mm": [4.0, 4.0, -10.0]},
            {"start_mm": [432.0, -26.0, -32.0], "end_mm": [402.0, 4.0, -10.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [-20.0, -20.0, -12.0], "end_mm": [3.0, 3.0, -8.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [-4.0, 16.0, -12.0], "text": "F1", "color": "orange"},
            {"xyz_mm": [16.0, 16.0, -2.0], "text": "F1", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP04_BASE_FOOT_CLIP#0": [-14.0, -14.0, 0.0],
            "SUP04_BASE_FOOT_CLIP#1": [14.0, -14.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [-16.0, -16.0, -10.0], "end_mm": [2.0, 2.0, -6.0]}],
        before_labels_3d=[
            {"xyz_mm": [-16.0, 4.0, -12.0], "text": "F1", "color": "orange"},
            {"xyz_mm": [14.0, 14.0, -2.0], "text": "F1", "color": "blue"},
        ],
    ),
    step_def(
        8, 1,
        "Lồng 2x chân đế SUP04 vào 2 góc sau tấm sàn",
        "Đẩy trượt 2 chân đế SUP04 còn lại vào 2 góc ngoài phía sau của P01B để cả 4 góc sàn nâng đều 11 mm.",
        "Trượt sát vào tận đáy rãnh chữ L để 4 chân đế đứng phẳng không bị kênh trên mặt bàn.",
        ["SUP04_BASE_FOOT_CLIP#2", "SUP04_BASE_FOOT_CLIP#3"],
        CAM_ISO_UNDERSIDE,
        closeup_cam([398.0, 382.0, -8.0], [78.0, -72.0, -85.0], 88.0),
        [398.0, 382.0, -8.0],
        {"min": [-6.0, 355.0, -16.0], "max": [412.0, 396.0, 2.0]},
        overview_camera=CAM_OVERVIEW_UNDER,
        arrows_3d=[
            {"start_mm": [432.0, 416.0, -32.0], "end_mm": [402.0, 386.0, -10.0]},
            {"start_mm": [-26.0, 416.0, -32.0], "end_mm": [4.0, 386.0, -10.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [420.0, 404.0, -12.0], "end_mm": [399.0, 383.0, -8.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [408.0, 372.0, -12.0], "text": "F3", "color": "orange"},
            {"xyz_mm": [384.0, 372.0, -2.0], "text": "F3", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP04_BASE_FOOT_CLIP#2": [14.0, 14.0, 0.0],
            "SUP04_BASE_FOOT_CLIP#3": [-14.0, 14.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [418.0, 402.0, -10.0], "end_mm": [400.0, 384.0, -6.0]}],
        before_labels_3d=[
            {"xyz_mm": [416.0, 382.0, -12.0], "text": "F3", "color": "orange"},
            {"xyz_mm": [384.0, 374.0, -2.0], "text": "F3", "color": "blue"},
        ],
    ),
    step_def(
        9, 1,
        "Lật ngửa lại: kẹp 3x SUP03 gia cố 3 đầu mối nối mép nền",
        "Lật ngửa khung nền đứng trên 4 chân SUP04; đẩy ngang 3 kẹp chữ U SUP03 khóa 2 đường nối mép trước P01A và 1 đường nối mép trái P01B.",
        "Miệng rãnh chữ U rộng 3.20 mm quay ngang ôm lấy mép tấm sàn dày 3.0 mm (khe hở 0.20 mm).",
        ["SUP03_SEAM_U_CLIP#5", "SUP03_SEAM_U_CLIP#6", "SUP03_SEAM_U_CLIP#7"],
        CAM_ISO_BASE,
        closeup_cam([147.0, 4.0, -1.5], [65.0, -85.0, 72.0], 78.0),
        [147.0, 4.0, -1.5],
        {"min": [-10.0, -10.0, -8.0], "max": [275.0, 280.0, 4.0]},
        turn_model="LẬT NGỬA MẶT TRÊN 180°",
        arrows_3d=[
            {"start_mm": [147.0, -40.0, 0.0], "end_mm": [147.0, -4.0, 0.0]},
            {"start_mm": [252.5, -40.0, 0.0], "end_mm": [252.5, -4.0, 0.0]},
            {"start_mm": [-40.0, 261.6, 0.0], "end_mm": [-4.0, 261.6, 0.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [147.0, -26.0, -1.5], "end_mm": [147.0, -4.0, -1.5]}],
        closeup_labels_3d=[
            {"xyz_mm": [147.0, -10.0, -1.5], "text": "C1", "color": "orange"},
            {"xyz_mm": [147.0, 12.0, 1.0], "text": "C1", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP03_SEAM_U_CLIP#5": [0.0, -16.0, 0.0],
            "SUP03_SEAM_U_CLIP#6": [0.0, -16.0, 0.0],
            "SUP03_SEAM_U_CLIP#7": [-16.0, 0.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [147.0, -24.0, -1.5], "end_mm": [147.0, -4.0, -1.5]}],
        before_labels_3d=[
            {"xyz_mm": [147.0, -18.0, -1.5], "text": "C1", "color": "orange"},
            {"xyz_mm": [147.0, 12.0, 1.0], "text": "C1", "color": "blue"},
        ],
    ),
    # ================= CHAPTER 2: HOUSE WALLS (Steps 10-19) =================
    step_def(
        10, 2,
        "Ghép mộng đuôi én 3 mảnh tường sau P02 (1/3, 2/3, 3/3)",
        "Ghép phẳng 3 mảnh tường sau P02 theo các mối đuôi én W1-W1 và W2-W2 thành một tấm liền thẳng.",
        "Hàng răng mộng dài ở cạnh đáy hướng xuống dưới; các ô lục giác đều nhau và mép trên thẳng hàng.",
        ["P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0"],
        cam([560.0, -340.0, 415.0], [203.0, 355.0, 75.0], 540.0),
        closeup_cam([132.0, 380.0, 75.0], [70.0, -90.0, 55.0], 98.0),
        [132.0, 380.0, 75.0],
        {"min": [10.0, 372.0, 0.0], "max": [396.0, 388.0, 152.0]},
        arrows_3d=[
            {"start_mm": [80.0, 380.0, 95.0], "end_mm": [126.0, 380.0, 95.0]},
            {"start_mm": [280.0, 380.0, 95.0], "end_mm": [232.0, 380.0, 95.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [106.0, 380.0, 75.0], "end_mm": [130.0, 380.0, 75.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [118.0, 378.0, 92.0], "text": "W1", "color": "blue"},
            {"xyz_mm": [146.0, 378.0, 92.0], "text": "W1", "color": "orange"},
        ],
        before_offsets_mm={
            "P02_WALL_BACK_piece1of3#0": [-18.0, 0.0, 18.0],
            "P02_WALL_BACK_piece2of3#0": [0.0, 0.0, 18.0],
            "P02_WALL_BACK_piece3of3#0": [18.0, 0.0, 18.0],
        },
        before_arrows_3d=[{"start_mm": [106.0, 380.0, 92.0], "end_mm": [130.0, 380.0, 92.0]}],
        before_labels_3d=[
            {"xyz_mm": [102.0, 378.0, 110.0], "text": "W1", "color": "blue"},
            {"xyz_mm": [146.0, 378.0, 110.0], "text": "W1", "color": "orange"},
        ],
    ),
    step_def(
        11, 2,
        "Khóa 2x kẹp SUP03 trên đỉnh P02 và cắm xuống rãnh nền",
        "Trượt 2 kẹp chữ U SUP03 (#0, #1) khóa chặt đỉnh 2 mối nối P02, rồi cắm thẳng hàng răng lược T1-T1 xuống rãnh sau P01B.",
        "Kẹp SUP03 úp từ trên xuống ôm mép đỉnh P02; ấn đều hai tay dọc chân tường tới khi chạm khít mặt sàn.",
        ["SUP03_SEAM_U_CLIP#0", "SUP03_SEAM_U_CLIP#1"],
        CAM_ISO_MAIN,
        closeup_cam([132.0, 380.0, 144.0], [65.0, -85.0, 62.0], 78.0),
        [132.0, 380.0, 144.0],
        {"min": [100.0, 370.0, 125.0], "max": [248.0, 390.0, 156.0]},
        arrows_3d=[
            {"start_mm": [132.0, 380.0, 188.0], "end_mm": [132.0, 380.0, 152.0]},
            {"start_mm": [227.5, 380.0, 188.0], "end_mm": [227.5, 380.0, 152.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [132.0, 380.0, 174.0], "end_mm": [132.0, 380.0, 150.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [132.0, 376.0, 155.0], "text": "T1", "color": "orange"},
            {"xyz_mm": [132.0, 376.0, 134.0], "text": "T1", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP03_SEAM_U_CLIP#0": [0.0, 0.0, 18.0],
            "SUP03_SEAM_U_CLIP#1": [0.0, 0.0, 18.0],
        },
        before_arrows_3d=[{"start_mm": [132.0, 380.0, 174.0], "end_mm": [132.0, 380.0, 149.0]}],
        before_labels_3d=[
            {"xyz_mm": [132.0, 376.0, 168.0], "text": "T1", "color": "orange"},
            {"xyz_mm": [132.0, 376.0, 135.0], "text": "T1", "color": "blue"},
        ],
    ),
    step_def(
        12, 2,
        "Dựng vách ngăn giữa P06_WALL_MID (chia phòng khách & phòng ngủ)",
        "Hạ thẳng P06 từ trên xuống: khớp hàng mộng đáy vào rãnh giữa P01B và mộng sau vào rãnh đứng trên P02 (T2-T2).",
        "Gờ bậc hở tránh còi (u < 22, Z > 112) và 2 lỗ LED 5 mm hướng ra phía trước (-Y); ô cửa thông phòng nằm phía dưới.",
        ["P06_WALL_MID#0"],
        CAM_ISO_MAIN,
        closeup_cam([200.0, 378.0, 82.0], [85.0, -90.0, 58.0], 110.0),
        [200.0, 378.0, 82.0],
        {"min": [190.0, 192.0, 0.0], "max": [210.0, 384.0, 152.0]},
        arrows_3d=[{"start_mm": [200.0, 285.0, 195.0], "end_mm": [200.0, 285.0, 152.0]}],
        closeup_arrows_3d=[{"start_mm": [200.0, 345.0, 118.0], "end_mm": [200.0, 376.0, 86.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [196.0, 355.0, 96.0], "text": "T2", "color": "blue"},
            {"xyz_mm": [206.0, 380.0, 96.0], "text": "T2", "color": "orange"},
        ],
        before_offsets_mm={"P06_WALL_MID#0": [0.0, -16.0, 22.0]},
        before_arrows_3d=[{"start_mm": [200.0, 345.0, 118.0], "end_mm": [200.0, 376.0, 86.0]}],
        before_labels_3d=[
            {"xyz_mm": [196.0, 338.0, 116.0], "text": "T2", "color": "blue"},
            {"xyz_mm": [206.0, 380.0, 88.0], "text": "T2", "color": "orange"},
        ],
    ),
    step_def(
        13, 2,
        "Dựng tường hông trái P03_WALL_LEFT",
        "Hạ thẳng tường trái P03 xuống rãnh mép trái P01B và lồng khớp răng lược góc sau trái với P02 (T3-T3).",
        "Cạnh cao 150 mm ở phía sau (+Y) ghép với P02; cạnh vát mở thấp hơn quay ra mặt tiền (-Y).",
        ["P03_WALL_LEFT#0"],
        CAM_ISO_MAIN,
        closeup_cam([12.0, 379.0, 75.0], [95.0, -85.0, 62.0], 112.0),
        [12.0, 379.0, 75.0],
        {"min": [5.0, 192.0, 0.0], "max": [22.0, 384.0, 152.0]},
        arrows_3d=[{"start_mm": [12.0, 285.0, 195.0], "end_mm": [12.0, 285.0, 152.0]}],
        closeup_arrows_3d=[{"start_mm": [12.0, 348.0, 108.0], "end_mm": [12.0, 378.0, 78.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [12.0, 355.0, 86.0], "text": "T3", "color": "blue"},
            {"xyz_mm": [26.0, 380.0, 86.0], "text": "T3", "color": "orange"},
        ],
        before_offsets_mm={"P03_WALL_LEFT#0": [-14.0, 0.0, 22.0]},
        before_arrows_3d=[{"start_mm": [-4.0, 358.0, 108.0], "end_mm": [12.0, 378.0, 82.0]}],
        before_labels_3d=[
            {"xyz_mm": [-6.0, 355.0, 104.0], "text": "T3", "color": "blue"},
            {"xyz_mm": [26.0, 380.0, 82.0], "text": "T3", "color": "orange"},
        ],
    ),
    step_def(
        14, 2,
        "Dựng tường hông phải P04_WALL_RIGHT",
        "Hạ thẳng tường phải P04 xuống rãnh mép phải P01B và lồng khớp răng lược góc sau phải với P02 (T4-T4).",
        "Cạnh cao 150 mm ở phía sau (+Y) khớp vuông góc với P02; mép vát thấp quay ra phía trước (-Y).",
        ["P04_WALL_RIGHT#0"],
        CAM_ISO_MAIN,
        closeup_cam([394.0, 379.0, 75.0], [85.0, -90.0, 62.0], 112.0),
        [394.0, 379.0, 75.0],
        {"min": [384.0, 192.0, 0.0], "max": [402.0, 384.0, 152.0]},
        arrows_3d=[{"start_mm": [394.0, 285.0, 195.0], "end_mm": [394.0, 285.0, 152.0]}],
        closeup_arrows_3d=[{"start_mm": [410.0, 355.0, 108.0], "end_mm": [394.0, 378.0, 78.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [394.0, 355.0, 86.0], "text": "T4", "color": "blue"},
            {"xyz_mm": [378.0, 380.0, 86.0], "text": "T4", "color": "orange"},
        ],
        before_offsets_mm={"P04_WALL_RIGHT#0": [14.0, 0.0, 22.0]},
        before_arrows_3d=[{"start_mm": [412.0, 360.0, 108.0], "end_mm": [394.0, 378.0, 82.0]}],
        before_labels_3d=[
            {"xyz_mm": [412.0, 355.0, 104.0], "text": "T4", "color": "blue"},
            {"xyz_mm": [378.0, 380.0, 82.0], "text": "T4", "color": "orange"},
        ],
    ),
    step_def(
        15, 2,
        "Ghép mộng đuôi én 3 mảnh tường trước P05 (1/3, 2/3, 3/3)",
        "Đặt phẳng 3 mảnh tường trước P05 trên bàn và trượt khít hai mối đuôi én W3-W3 (cạnh cửa) và W4-W4 (cạnh phải).",
        "P05 (1/3) có khung cửa chính bên trái (-X); P05 (2/3) có trụ giữa mang lỗ còi và micro KY-037; P05 (3/3) thấp ở bên phải.",
        ["P05_WALL_FRONT_piece1of3#0", "P05_WALL_FRONT_piece2of3#0", "P05_WALL_FRONT_piece3of3#0"],
        CAM_ISO_MAIN,
        closeup_cam([119.0, 193.5, 65.0], [65.0, -90.0, 55.0], 98.0),
        [119.0, 193.5, 65.0],
        {"min": [10.0, 186.0, 0.0], "max": [396.0, 200.0, 152.0]},
        arrows_3d=[
            {"start_mm": [75.0, 193.5, 85.0], "end_mm": [114.0, 193.5, 85.0]},
            {"start_mm": [320.0, 193.5, 25.0], "end_mm": [286.0, 193.5, 25.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [95.0, 193.5, 65.0], "end_mm": [118.0, 193.5, 65.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [106.0, 191.0, 82.0], "text": "W3", "color": "blue"},
            {"xyz_mm": [132.0, 191.0, 82.0], "text": "W3", "color": "orange"},
        ],
        before_offsets_mm={
            "P05_WALL_FRONT_piece1of3#0": [-16.0, -16.0, 0.0],
            "P05_WALL_FRONT_piece2of3#0": [0.0, -16.0, 0.0],
            "P05_WALL_FRONT_piece3of3#0": [16.0, -16.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [92.0, 177.5, 65.0], "end_mm": [116.0, 177.5, 65.0]}],
        before_labels_3d=[
            {"xyz_mm": [88.0, 175.0, 82.0], "text": "W3", "color": "blue"},
            {"xyz_mm": [132.0, 175.0, 82.0], "text": "W3", "color": "orange"},
        ],
    ),
    step_def(
        16, 2,
        "Khóa 2x kẹp SUP03 trên P05 và cắm xuống rãnh mặt tiền P01B",
        "Trượt 2 kẹp SUP03 (#2, #3) khóa đỉnh mối nối P05 (T5-T5), rồi hạ thẳng P05 khớp rãnh P01B cùng 2 tường hông P03/P04 và vách P06.",
        "Kẹp SUP03#2 khóa phía trên khung cửa (Z=114 mm); SUP03#3 khóa mép thấp bên phải (Z=28 mm).",
        ["SUP03_SEAM_U_CLIP#2", "SUP03_SEAM_U_CLIP#3"],
        CAM_ISO_MAIN,
        closeup_cam([119.5, 193.5, 118.0], [65.0, -85.0, 58.0], 78.0),
        [119.5, 193.5, 118.0],
        {"min": [95.0, 185.0, 22.0], "max": [295.0, 202.0, 130.0]},
        arrows_3d=[
            {"start_mm": [119.5, 193.5, 158.0], "end_mm": [119.5, 193.5, 122.0]},
            {"start_mm": [283.0, 193.5, 68.0], "end_mm": [283.0, 193.5, 36.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [119.5, 193.5, 146.0], "end_mm": [119.5, 193.5, 121.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [119.5, 190.0, 127.0], "text": "T5", "color": "orange"},
            {"xyz_mm": [119.5, 190.0, 108.0], "text": "T5", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP03_SEAM_U_CLIP#2": [0.0, 0.0, 16.0],
            "SUP03_SEAM_U_CLIP#3": [0.0, 0.0, 16.0],
        },
        before_arrows_3d=[{"start_mm": [119.5, 193.5, 144.0], "end_mm": [119.5, 193.5, 120.0]}],
        before_labels_3d=[
            {"xyz_mm": [119.5, 190.0, 140.0], "text": "T5", "color": "orange"},
            {"xyz_mm": [119.5, 190.0, 108.0], "text": "T5", "color": "blue"},
        ],
    ),
    step_def(
        17, 2,
        "Khóa 2 góc tường cao phía sau bằng 2x kẹp góc SUP01",
        "Trượt từ trên xuống 2 kẹp góc 90° tường cao SUP01 vào góc P03-P02 (K1-K1) và góc P04-P02 (K2-K2).",
        "Nắp kín đỉnh của SUP01 quay lên trên; hai khe chữ L ôm vuông góc đúng 2 thành tường 3.0 mm.",
        ["SUP01_CORNER_CLIP_WALL#0", "SUP01_CORNER_CLIP_WALL#1"],
        CAM_ISO_MAIN,
        closeup_cam([12.0, 380.0, 145.0], [65.0, -80.0, 58.0], 78.0),
        [12.0, 380.0, 145.0],
        {"min": [2.0, 368.0, 132.0], "max": [404.0, 390.0, 158.0]},
        arrows_3d=[
            {"start_mm": [12.0, 380.0, 188.0], "end_mm": [12.0, 380.0, 153.0]},
            {"start_mm": [394.0, 380.0, 188.0], "end_mm": [394.0, 380.0, 153.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [12.0, 380.0, 174.0], "end_mm": [12.0, 380.0, 151.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [12.0, 376.0, 156.0], "text": "K1", "color": "orange"},
            {"xyz_mm": [18.0, 374.0, 134.0], "text": "K1", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP01_CORNER_CLIP_WALL#0": [0.0, 0.0, 18.0],
            "SUP01_CORNER_CLIP_WALL#1": [0.0, 0.0, 18.0],
        },
        before_arrows_3d=[{"start_mm": [12.0, 380.0, 174.0], "end_mm": [12.0, 380.0, 150.0]}],
        before_labels_3d=[
            {"xyz_mm": [12.0, 376.0, 170.0], "text": "K1", "color": "orange"},
            {"xyz_mm": [18.0, 374.0, 134.0], "text": "K1", "color": "blue"},
        ],
    ),
    step_def(
        18, 2,
        "Khóa ngã ba chữ T giữa P02 và vách giữa P06 bằng SUP01B",
        "Trượt thẳng từ trên xuống kẹp chữ T SUP01B khóa điểm giao giữa tường sau P02 và vách giữa P06 (K3-K3).",
        "Nhánh chữ T chỉa về phía trước (-Y) ôm đúng đỉnh vách giữa P06; thanh ngang ôm đỉnh tường sau P02.",
        ["SUP01B_T_CLIP_WALL#0"],
        CAM_ISO_MAIN,
        closeup_cam([200.0, 379.0, 145.0], [65.0, -82.0, 58.0], 78.0),
        [200.0, 379.0, 145.0],
        {"min": [185.0, 365.0, 132.0], "max": [215.0, 390.0, 158.0]},
        arrows_3d=[{"start_mm": [200.0, 380.0, 188.0], "end_mm": [200.0, 380.0, 153.0]}],
        closeup_arrows_3d=[{"start_mm": [200.0, 379.0, 174.0], "end_mm": [200.0, 379.0, 151.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [200.0, 372.0, 156.0], "text": "K3", "color": "orange"},
            {"xyz_mm": [200.0, 366.0, 134.0], "text": "K3", "color": "blue"},
        ],
        before_offsets_mm={"SUP01B_T_CLIP_WALL#0": [0.0, 0.0, 18.0]},
        before_arrows_3d=[{"start_mm": [200.0, 379.0, 174.0], "end_mm": [200.0, 379.0, 150.0]}],
        before_labels_3d=[
            {"xyz_mm": [200.0, 372.0, 170.0], "text": "K3", "color": "orange"},
            {"xyz_mm": [200.0, 366.0, 134.0], "text": "K3", "color": "blue"},
        ],
    ),
    step_def(
        19, 2,
        "Khóa 2 góc thấp mặt tiền bằng 2x kẹp góc SUP02",
        "Trượt từ trên xuống 2 kẹp góc thấp SUP02 (#0, #1) khóa hai góc mặt tiền P03-P05 (K4-K4) và P04-P05 (K5-K5).",
        "Nắp kín quay lên trên; trượt sát xuống vai góc thấp tại Z=37 mm để giữ vuông khung mặt tiền.",
        ["SUP02_CORNER_CLIP_LOW#0", "SUP02_CORNER_CLIP_LOW#1"],
        CAM_ISO_MAIN,
        closeup_cam([12.0, 193.0, 35.0], [65.0, -82.0, 58.0], 78.0),
        [12.0, 193.0, 35.0],
        {"min": [2.0, 185.0, 22.0], "max": [404.0, 205.0, 48.0]},
        arrows_3d=[
            {"start_mm": [12.0, 193.0, 74.0], "end_mm": [12.0, 193.0, 40.0]},
            {"start_mm": [394.0, 193.0, 74.0], "end_mm": [394.0, 193.0, 40.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [12.0, 193.0, 62.0], "end_mm": [12.0, 193.0, 39.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [12.0, 188.0, 44.0], "text": "K4", "color": "orange"},
            {"xyz_mm": [18.0, 192.0, 24.0], "text": "K4", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP02_CORNER_CLIP_LOW#0": [0.0, 0.0, 16.0],
            "SUP02_CORNER_CLIP_LOW#1": [0.0, 0.0, 16.0],
        },
        before_arrows_3d=[{"start_mm": [12.0, 193.0, 62.0], "end_mm": [12.0, 193.0, 38.0]}],
        before_labels_3d=[
            {"xyz_mm": [12.0, 188.0, 56.0], "text": "K4", "color": "orange"},
            {"xyz_mm": [18.0, 192.0, 24.0], "text": "K4", "color": "blue"},
        ],
    ),
    # ================= CHAPTER 3: TECH BAY (Steps 20-29) =================
    step_def(
        20, 3,
        "Cắm 2 trụ nâng trái SUP05 (#0, #2) xuống sàn khoang KT",
        "Ấn thẳng 2 trụ mộng SUP05 bên trái (X=64 mm) vào 2 lỗ chữ nhật MORT_P16_R1 và R3 trên P01A (R1-R1, R2-R2).",
        "Chốt mộng 8x3 mm hướng thẳng đứng xuyên rãnh P01A; vai trụ kê phẳng sát mặt sàn Z=0.",
        ["SUP05_P16_TENON_RISER#0", "SUP05_P16_TENON_RISER#2"],
        CAM_TECH_BAY,
        closeup_cam([64.0, 56.0, 4.0], [58.0, -72.0, 64.0], 68.0),
        [64.0, 56.0, 4.0],
        {"min": [52.0, 44.0, -3.0], "max": [80.0, 164.0, 14.0]},
        arrows_3d=[
            {"start_mm": [64.0, 56.0, 34.0], "end_mm": [64.0, 56.0, 10.0]},
            {"start_mm": [64.0, 152.0, 34.0], "end_mm": [64.0, 152.0, 10.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [64.0, 56.0, 26.0], "end_mm": [64.0, 56.0, 9.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [64.0, 52.0, 11.0], "text": "R1", "color": "orange"},
            {"xyz_mm": [64.0, 52.0, -1.0], "text": "R1", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP05_P16_TENON_RISER#0": [0.0, 0.0, 14.0],
            "SUP05_P16_TENON_RISER#2": [0.0, 0.0, 14.0],
        },
        before_arrows_3d=[{"start_mm": [64.0, 56.0, 28.0], "end_mm": [64.0, 56.0, 6.0]}],
        before_labels_3d=[
            {"xyz_mm": [64.0, 52.0, 20.0], "text": "R1", "color": "orange"},
            {"xyz_mm": [64.0, 52.0, -1.0], "text": "R1", "color": "blue"},
        ],
    ),
    step_def(
        21, 3,
        "Cắm 2 trụ nâng phải SUP05 (#1, #3) xuống sàn khoang KT",
        "Ấn thẳng 2 trụ mộng SUP05 bên phải (X=180 mm) vào 2 lỗ MORT_P16_R2 và R4 trên P01A (R3-R3, R4-R4).",
        "Kiểm tra 4 đầu mộng trên của 4 trụ SUP05 tạo đúng hình chữ nhật 116x96 mm cao bằng nhau.",
        ["SUP05_P16_TENON_RISER#1", "SUP05_P16_TENON_RISER#3"],
        CAM_TECH_BAY,
        closeup_cam([180.0, 56.0, 4.0], [58.0, -72.0, 64.0], 68.0),
        [180.0, 56.0, 4.0],
        {"min": [168.0, 44.0, -3.0], "max": [194.0, 164.0, 14.0]},
        arrows_3d=[
            {"start_mm": [180.0, 56.0, 34.0], "end_mm": [180.0, 56.0, 10.0]},
            {"start_mm": [180.0, 152.0, 34.0], "end_mm": [180.0, 152.0, 10.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [180.0, 56.0, 26.0], "end_mm": [180.0, 56.0, 9.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [180.0, 52.0, 11.0], "text": "R3", "color": "orange"},
            {"xyz_mm": [180.0, 52.0, -1.0], "text": "R3", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP05_P16_TENON_RISER#1": [0.0, 0.0, 14.0],
            "SUP05_P16_TENON_RISER#3": [0.0, 0.0, 14.0],
        },
        before_arrows_3d=[{"start_mm": [180.0, 56.0, 28.0], "end_mm": [180.0, 56.0, 6.0]}],
        before_labels_3d=[
            {"xyz_mm": [180.0, 52.0, 20.0], "text": "R3", "color": "orange"},
            {"xyz_mm": [180.0, 52.0, -1.0], "text": "R3", "color": "blue"},
        ],
    ),
    step_def(
        22, 3,
        "Đặt tấm đế nâng P16_PCB_PLATE lên 4 trụ SUP05",
        "Hạ phẳng tấm đế P16 khớp 4 lỗ góc vào 4 đầu mộng trên của SUP05 (P1-P1), tạo khoang thoáng 6 mm bảo vệ chân hàn PCB.",
        "4 lỗ góc 8x3 mm nằm sát mép ngoài trùng 4 trụ SUP05; 4 lỗ 6x3 mm bên trong (90x70 mm) để cắm chốt SUP05B ở bước sau.",
        ["P16_PCB_PLATE#0"],
        CAM_TECH_BAY,
        closeup_cam([64.0, 56.0, 8.0], [60.0, -72.0, 64.0], 72.0),
        [64.0, 56.0, 8.0],
        {"min": [55.0, 47.0, 4.0], "max": [189.0, 161.0, 12.0]},
        arrows_3d=[{"start_mm": [122.0, 104.0, 44.0], "end_mm": [122.0, 104.0, 11.0]}],
        closeup_arrows_3d=[{"start_mm": [64.0, 56.0, 28.0], "end_mm": [64.0, 56.0, 10.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [64.0, 50.0, 11.0], "text": "P1", "color": "blue"},
            {"xyz_mm": [64.0, 50.0, 3.0], "text": "P1", "color": "orange"},
        ],
        before_offsets_mm={"P16_PCB_PLATE#0": [0.0, 0.0, 16.0]},
        before_arrows_3d=[{"start_mm": [64.0, 56.0, 28.0], "end_mm": [64.0, 56.0, 8.0]}],
        before_labels_3d=[
            {"xyz_mm": [64.0, 50.0, 24.0], "text": "P1", "color": "blue"},
            {"xyz_mm": [64.0, 50.0, 4.0], "text": "P1", "color": "orange"},
        ],
    ),
    step_def(
        23, 3,
        "Cắm 2 chốt vuông trái SUP05B (#0, #2) vào tấm đế P16",
        "Ấn thẳng 2 chốt mộng rời SUP05B bên trái vào 2 lỗ MORT_PCB_C1 và C3 trên tấm P16 (M1-M1).",
        "Phần chốt 6x3 mm cắm xuyên P16, đầu chốt nhô cao hơn mặt P16 đúng 3 mm để định vị khay SUP06.",
        ["SUP05B_CARRIER_TENON_PEG#0", "SUP05B_CARRIER_TENON_PEG#2"],
        CAM_TECH_BAY,
        closeup_cam([77.0, 69.0, 9.0], [52.0, -68.0, 58.0], 62.0),
        [77.0, 69.0, 9.0],
        {"min": [68.0, 60.0, 5.0], "max": [86.0, 148.0, 16.0]},
        arrows_3d=[
            {"start_mm": [77.0, 69.0, 36.0], "end_mm": [77.0, 69.0, 13.0]},
            {"start_mm": [77.0, 139.0, 36.0], "end_mm": [77.0, 139.0, 13.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [77.0, 69.0, 28.0], "end_mm": [77.0, 69.0, 13.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [77.0, 65.0, 15.0], "text": "M1", "color": "orange"},
            {"xyz_mm": [77.0, 65.0, 7.0], "text": "M1", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP05B_CARRIER_TENON_PEG#0": [0.0, 0.0, 14.0],
            "SUP05B_CARRIER_TENON_PEG#2": [0.0, 0.0, 14.0],
        },
        before_arrows_3d=[{"start_mm": [77.0, 69.0, 28.0], "end_mm": [77.0, 69.0, 10.0]}],
        before_labels_3d=[
            {"xyz_mm": [77.0, 65.0, 24.0], "text": "M1", "color": "orange"},
            {"xyz_mm": [77.0, 65.0, 7.0], "text": "M1", "color": "blue"},
        ],
    ),
    step_def(
        24, 3,
        "Cắm 2 chốt vuông phải SUP05B (#1, #3) vào tấm đế P16",
        "Ấn thẳng 2 chốt mộng SUP05B bên phải vào 2 lỗ MORT_PCB_C2 và C4 trên P16 (M2-M2).",
        "Đảm bảo đủ 4 chốt nhô đều tạo khung định vị 90x70 mm cho khay đàn hồi SUP06.",
        ["SUP05B_CARRIER_TENON_PEG#1", "SUP05B_CARRIER_TENON_PEG#3"],
        CAM_TECH_BAY,
        closeup_cam([167.0, 69.0, 9.0], [52.0, -68.0, 58.0], 62.0),
        [167.0, 69.0, 9.0],
        {"min": [158.0, 60.0, 5.0], "max": [176.0, 148.0, 16.0]},
        arrows_3d=[
            {"start_mm": [167.0, 69.0, 36.0], "end_mm": [167.0, 69.0, 13.0]},
            {"start_mm": [167.0, 139.0, 36.0], "end_mm": [167.0, 139.0, 13.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [167.0, 69.0, 28.0], "end_mm": [167.0, 69.0, 13.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [167.0, 65.0, 15.0], "text": "M2", "color": "orange"},
            {"xyz_mm": [167.0, 65.0, 7.0], "text": "M2", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP05B_CARRIER_TENON_PEG#1": [0.0, 0.0, 14.0],
            "SUP05B_CARRIER_TENON_PEG#3": [0.0, 0.0, 14.0],
        },
        before_arrows_3d=[{"start_mm": [167.0, 69.0, 28.0], "end_mm": [167.0, 69.0, 10.0]}],
        before_labels_3d=[
            {"xyz_mm": [167.0, 65.0, 24.0], "text": "M2", "color": "orange"},
            {"xyz_mm": [167.0, 65.0, 7.0], "text": "M2", "color": "blue"},
        ],
    ),
    step_def(
        25, 3,
        "Cài khay đàn hồi SUP06_HUB_PCB_SNAP_CARRIER lên P16",
        "Hạ khay SUP06 sao cho 4 lỗ đáy lồng đúng 4 đầu chốt SUP05B trên P16 (M3-M3) và ấn sát mặt đế.",
        "4 chốt đàn hồi xẻ rãnh (OD 3.0 mm) hướng thẳng lên trên (+Z) để giữ bo PCB Hub không cần ốc vít.",
        ["SUP06_HUB_PCB_SNAP_CARRIER#0"],
        CAM_TECH_BAY,
        closeup_cam([77.0, 69.0, 14.0], [58.0, -72.0, 62.0], 72.0),
        [77.0, 69.0, 14.0],
        {"min": [68.0, 60.0, 8.0], "max": [178.0, 148.0, 24.0]},
        arrows_3d=[{"start_mm": [122.0, 104.0, 52.0], "end_mm": [122.0, 104.0, 22.0]}],
        closeup_arrows_3d=[{"start_mm": [77.0, 69.0, 34.0], "end_mm": [77.0, 69.0, 16.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [77.0, 62.0, 19.0], "text": "M3", "color": "orange"},
            {"xyz_mm": [77.0, 62.0, 10.0], "text": "M3", "color": "blue"},
        ],
        before_offsets_mm={"SUP06_HUB_PCB_SNAP_CARRIER#0": [0.0, 0.0, 16.0]},
        before_arrows_3d=[{"start_mm": [77.0, 69.0, 34.0], "end_mm": [77.0, 69.0, 12.0]}],
        before_labels_3d=[
            {"xyz_mm": [77.0, 62.0, 30.0], "text": "M3", "color": "orange"},
            {"xyz_mm": [77.0, 62.0, 10.0], "text": "M3", "color": "blue"},
        ],
    ),
    step_def(
        26, 3,
        "Lắp bo PCB Hub DIY v3.1 và cắm NodeMCU ESP8266 v2",
        "Ấn bo PCB Hub v3.1 (100x80 mm) khớp 4 chốt đàn hồi SUP06 tới khi nghe tách; cắm NodeMCU v2 vào U1/U2 hướng cổng Micro-USB ra trước.",
        "Cổng Micro-USB của NodeMCU hướng thẳng về mặt trước (-Y) để sau này luồn cáp nạp qua cửa sổ trên mặt nạ P15.",
        [],
        CAM_TECH_BAY,
        closeup_cam([122.0, 82.0, 30.0], [60.0, -78.0, 56.0], 78.0),
        [122.0, 82.0, 30.0],
        {"min": [70.0, 62.0, 16.0], "max": [174.0, 146.0, 42.0]},
        new_modules=["HW_PCB", "HW_NODEMCU"],
        module_labels=["PCB Hub DIY v3.1 (100x80 mm)", "NodeMCU ESP8266 v2 Amica (USB ra trước)"],
        arrows_3d=[
            {"start_mm": [122.0, 104.0, 72.0], "end_mm": [122.0, 104.0, 36.0]},
            {"start_mm": [122.0, 78.0, 32.0], "end_mm": [122.0, 50.0, 32.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [122.0, 78.0, 32.0], "end_mm": [122.0, 58.0, 32.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [122.0, 78.0, 36.0], "text": "USB", "color": "emerald"},
            {"xyz_mm": [77.0, 69.0, 21.0], "text": "H1", "color": "orange"},
        ],
        before_offsets_mm={"HW_PCB": [0.0, 0.0, 14.0], "HW_NODEMCU": [0.0, 0.0, 26.0]},
        before_arrows_3d=[{"start_mm": [122.0, 96.0, 64.0], "end_mm": [122.0, 96.0, 32.0]}],
    ),
    step_def(
        27, 3,
        "Lắp khay SUP07 #1 (2x SUP05B) và gắn Relay 1 Bơm (Xanh D6)",
        "Cắm 2 chốt SUP05B (#4, #5) xuống P01A (L1-L1), ấn khay SUP07#0 rồi ấn mô-đun Relay 1 xanh (Bơm D6) khớp 4 chốt đàn hồi.",
        "Đầu cầu đấu vít COM/NO của Relay 1 hướng sang phải (+X) gần khoang bơm; hàng chân VCC/GND/IN hướng về Hub PCB (-X).",
        ["SUP05B_CARRIER_TENON_PEG#4", "SUP05B_CARRIER_TENON_PEG#5", "SUP07_RELAY_SNAP_CADDY#0"],
        CAM_RELAYS,
        closeup_cam([226.0, 136.0, 14.0], [58.0, -76.0, 58.0], 82.0),
        [226.0, 136.0, 14.0],
        {"min": [196.0, 118.0, -3.0], "max": [256.0, 154.0, 30.0]},
        new_modules=["HW_RELAY1"],
        module_labels=["Relay 1 xanh dương 5V (Bơm D6)"],
        arrows_3d=[{"start_mm": [226.0, 136.0, 54.0], "end_mm": [226.0, 136.0, 26.0]}],
        closeup_arrows_3d=[{"start_mm": [226.0, 136.0, 42.0], "end_mm": [226.0, 136.0, 24.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [210.0, 136.0, 4.0], "text": "L1", "color": "orange"},
            {"xyz_mm": [242.0, 136.0, 4.0], "text": "L1", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP07_RELAY_SNAP_CADDY#0": [0.0, 0.0, 12.0],
            "HW_RELAY1": [0.0, 0.0, 24.0],
        },
        before_arrows_3d=[{"start_mm": [226.0, 136.0, 46.0], "end_mm": [226.0, 136.0, 16.0]}],
        before_labels_3d=[
            {"xyz_mm": [210.0, 136.0, 14.0], "text": "L1", "color": "orange"},
            {"xyz_mm": [210.0, 136.0, 1.0], "text": "L1", "color": "blue"},
        ],
    ),
    step_def(
        28, 3,
        "Lắp khay SUP07 #2 (2x SUP05B) và gắn Relay 2 Loa (Đỏ D7)",
        "Cắm 2 chốt SUP05B (#6, #7) xuống P01A (L2-L2), ấn khay SUP07#1 rồi ấn Relay 2 đỏ opto (đặt sẵn jumper ở mức H).",
        "Kiểm tra jumper chọn mức kích trên Relay 2 đặt đúng vị trí H (Active-HIGH); hàng chân điều khiển quay về Hub PCB.",
        ["SUP05B_CARRIER_TENON_PEG#6", "SUP05B_CARRIER_TENON_PEG#7", "SUP07_RELAY_SNAP_CADDY#1"],
        CAM_RELAYS,
        closeup_cam([226.0, 92.0, 14.0], [58.0, -76.0, 58.0], 82.0),
        [226.0, 92.0, 14.0],
        {"min": [196.0, 74.0, -3.0], "max": [256.0, 110.0, 30.0]},
        new_modules=["HW_RELAY2"],
        module_labels=["Relay 2 đỏ opto 5V (Nguồn loa D7, jumper H)"],
        arrows_3d=[{"start_mm": [226.0, 92.0, 54.0], "end_mm": [226.0, 92.0, 26.0]}],
        closeup_arrows_3d=[{"start_mm": [226.0, 92.0, 42.0], "end_mm": [226.0, 92.0, 24.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [210.0, 92.0, 4.0], "text": "L2", "color": "orange"},
            {"xyz_mm": [242.0, 92.0, 4.0], "text": "L2", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP07_RELAY_SNAP_CADDY#1": [0.0, 0.0, 12.0],
            "HW_RELAY2": [0.0, 0.0, 24.0],
        },
        before_arrows_3d=[{"start_mm": [226.0, 92.0, 46.0], "end_mm": [226.0, 92.0, 16.0]}],
        before_labels_3d=[
            {"xyz_mm": [210.0, 92.0, 14.0], "text": "L2", "color": "orange"},
            {"xyz_mm": [210.0, 92.0, 1.0], "text": "L2", "color": "blue"},
        ],
    ),
    step_def(
        29, 3,
        "Lắp khay SUP08 (2x SUP05B) và kẹp mạch khuếch đại PAM8403",
        "Cắm 2 chốt SUP05B (#8, #9) vào P01A (L3-L3), cài khay SUP08 rồi ấn nhẹ mạch PAM8403 qua 2 gờ đàn hồi giữ mép.",
        "Đầu ra loa L_OUT+/L_OUT- của PAM8403 quay về phía trước (-Y) gần vị trí loa 28 mm trên mặt nạ P15.",
        ["SUP05B_CARRIER_TENON_PEG#8", "SUP05B_CARRIER_TENON_PEG#9", "SUP08_PAM8403_SNAP_TRAY#0"],
        CAM_RELAYS,
        closeup_cam([224.0, 52.0, 6.0], [52.0, -68.0, 54.0], 66.0),
        [224.0, 52.0, 6.0],
        {"min": [204.0, 36.0, -3.0], "max": [246.0, 68.0, 18.0]},
        new_modules=["HW_PAM8403"],
        module_labels=["Mạch khuếch đại âm thanh PAM8403 (21x18 mm)"],
        arrows_3d=[{"start_mm": [224.0, 52.0, 36.0], "end_mm": [224.0, 52.0, 11.0]}],
        closeup_arrows_3d=[{"start_mm": [224.0, 52.0, 26.0], "end_mm": [224.0, 52.0, 10.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [211.0, 52.0, 3.0], "text": "L3", "color": "orange"},
            {"xyz_mm": [237.0, 52.0, 3.0], "text": "L3", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP08_PAM8403_SNAP_TRAY#0": [0.0, 0.0, 10.0],
            "HW_PAM8403": [0.0, 0.0, 20.0],
        },
        before_arrows_3d=[{"start_mm": [224.0, 52.0, 32.0], "end_mm": [224.0, 52.0, 9.0]}],
        before_labels_3d=[
            {"xyz_mm": [211.0, 52.0, 12.0], "text": "L3", "color": "orange"},
            {"xyz_mm": [211.0, 52.0, 1.0], "text": "L3", "color": "blue"},
        ],
    ),
    # ================= CHAPTER 4: WALL LEDS, BUZZER & SENSORS (Steps 30-33) =================
    step_def(
        30, 4,
        "Lắp 2x đèn LED 5 mm trên vách giữa P06 và khóa bằng 2x SUP17",
        "Đặt LED phòng khách (Y=232, hướng -X) và LED phòng ngủ (Y=258, hướng +X) qua lỗ 5.5 mm trên P06, ép 2 vòng khóa SUP17 (E1-E1).",
        "Đầu cầu tròn LED nhô vào trong phòng; 2 chốt mộng 3x6x3 mm của vòng SUP17 cắm thẳng xuyên vách P06.",
        ["SUP17_LED5MM_RETAINING_COLLAR#0", "SUP17_LED5MM_RETAINING_COLLAR#1"],
        CAM_WALL_MID,
        closeup_cam([200.0, 245.0, 126.0], [72.0, -78.0, 44.0], 78.0),
        [200.0, 245.0, 126.0],
        {"min": [186.0, 220.0, 114.0], "max": [216.0, 272.0, 138.0]},
        new_modules=["HW_LED_LR", "HW_LED_BR"],
        module_labels=["LED 5 mm phòng khách (D0 · J4)", "LED 5 mm phòng ngủ (D4 · J5)"],
        arrows_3d=[
            {"start_mm": [230.0, 258.0, 126.0], "end_mm": [206.0, 258.0, 126.0]},
            {"start_mm": [168.0, 232.0, 126.0], "end_mm": [194.0, 232.0, 126.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [224.0, 258.0, 126.0], "end_mm": [204.0, 258.0, 126.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [206.0, 258.0, 133.0], "text": "E1", "color": "orange"},
            {"xyz_mm": [194.0, 232.0, 133.0], "text": "E1", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP17_LED5MM_RETAINING_COLLAR#0": [-12.0, 0.0, 0.0],
            "SUP17_LED5MM_RETAINING_COLLAR#1": [12.0, 0.0, 0.0],
            "HW_LED_LR": [-12.0, 0.0, 0.0],
            "HW_LED_BR": [12.0, 0.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [222.0, 258.0, 126.0], "end_mm": [203.0, 258.0, 126.0]}],
        before_labels_3d=[
            {"xyz_mm": [216.0, 258.0, 133.0], "text": "E1", "color": "orange"},
            {"xyz_mm": [200.0, 258.0, 118.0], "text": "E1", "color": "blue"},
        ],
    ),
    step_def(
        31, 4,
        "Lắp cảm biến nhiệt ẩm DHT11 vào giá SUP12 trên vách P06",
        "Trượt bo cảm biến DHT11 vào rãnh kẹp của giá SUP12, rồi ấn 2 chốt mộng 3x6x3 mm của SUP12 vào vách P06 (E2-E2).",
        "Mặt lưới xanh của DHT11 quay đúng cửa thoáng hình chữ nhật; 3 chân cắm hướng xuống dưới để đi dây gọn về J13.",
        ["SUP12_DHT11_SNAP_CRADLE#0"],
        CAM_WALL_MID,
        closeup_cam([196.0, 286.0, 92.0], [72.0, -75.0, 44.0], 74.0),
        [196.0, 286.0, 92.0],
        {"min": [186.0, 268.0, 72.0], "max": [210.0, 304.0, 112.0]},
        new_modules=["HW_DHT11"],
        module_labels=["Cảm biến nhiệt ẩm DHT11 (D2 · J13)"],
        arrows_3d=[{"start_mm": [162.0, 286.0, 92.0], "end_mm": [191.0, 286.0, 92.0]}],
        closeup_arrows_3d=[{"start_mm": [172.0, 286.0, 92.0], "end_mm": [192.0, 286.0, 92.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [190.0, 276.0, 102.0], "text": "E2", "color": "orange"},
            {"xyz_mm": [201.0, 276.0, 102.0], "text": "E2", "color": "blue"},
        ],
        before_offsets_mm={"SUP12_DHT11_SNAP_CRADLE#0": [-14.0, 0.0, 0.0], "HW_DHT11": [-14.0, 0.0, 0.0]},
        before_arrows_3d=[{"start_mm": [170.0, 286.0, 92.0], "end_mm": [195.0, 286.0, 92.0]}],
        before_labels_3d=[
            {"xyz_mm": [180.0, 276.0, 102.0], "text": "E2", "color": "orange"},
            {"xyz_mm": [201.0, 276.0, 102.0], "text": "E2", "color": "blue"},
        ],
    ),
    step_def(
        32, 4,
        "Lắp Còi báo động 5V TMB12A05 sau trụ P05 và khóa bằng SUP18",
        "Xoay nhìn mặt trong tường P05; đặt còi 5V vào lỗ Ø12.5 mm ở trụ giữa (Z=126 mm) rồi ép chụp SUP18 vào 2 rãnh trên/dưới (E3-E3).",
        "Mặt phát âm của còi quay ra mặt tiền (-Y); lỗ hở Ø9.2 mm sau chụp SUP18 quay vào trong (+Y) để lộ 2 chân còi.",
        ["SUP18_BUZZER_SNAP_COLLAR#0"],
        CAM_WALL_FRONT_IN,
        closeup_cam([200.0, 198.0, 126.0], [52.0, 76.0, 42.0], 66.0),
        [200.0, 198.0, 126.0],
        {"min": [188.0, 188.0, 112.0], "max": [214.0, 212.0, 142.0]},
        new_modules=["HW_BUZZER"],
        module_labels=["Còi chủ động 5V TMB12A05 (D8 · J6)"],
        hide_keys=["P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0"],
        turn_model="XOAY NHÌN MẶT TRONG P05",
        arrows_3d=[{"start_mm": [200.0, 232.0, 126.0], "end_mm": [200.0, 204.0, 126.0]}],
        closeup_arrows_3d=[{"start_mm": [200.0, 222.0, 126.0], "end_mm": [200.0, 203.0, 126.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [200.0, 205.0, 136.0], "text": "E3", "color": "orange"},
            {"xyz_mm": [200.0, 193.0, 136.0], "text": "E3", "color": "blue"},
        ],
        before_offsets_mm={"SUP18_BUZZER_SNAP_COLLAR#0": [0.0, 14.0, 0.0], "HW_BUZZER": [0.0, 8.0, 0.0]},
        before_arrows_3d=[{"start_mm": [200.0, 222.0, 126.0], "end_mm": [200.0, 198.0, 126.0]}],
        before_labels_3d=[
            {"xyz_mm": [200.0, 216.0, 136.0], "text": "E3", "color": "orange"},
            {"xyz_mm": [200.0, 193.0, 136.0], "text": "E3", "color": "blue"},
        ],
    ),
    step_def(
        33, 4,
        "Lắp cảm biến âm thanh KY-037 vào giá SUP13 trên tường P05",
        "Trượt mạch KY-037 vào rãnh giá SUP13, rồi ép 2 chốt mộng của SUP13 vào mặt trong tường P05 tại Z=26 mm (E4-E4).",
        "Đầu micro electret tròn hướng về phía trước (-Y) lọt vào lỗ Ø10.5 mm trên P05; biến trở xanh quay vào trong dễ chỉnh ngưỡng.",
        ["SUP13_KY037_SNAP_CRADLE#0"],
        CAM_WALL_FRONT_IN,
        closeup_cam([168.0, 200.0, 26.0], [56.0, 78.0, 44.0], 78.0),
        [168.0, 200.0, 26.0],
        {"min": [144.0, 188.0, 10.0], "max": [192.0, 214.0, 44.0]},
        new_modules=["HW_KY037"],
        module_labels=["Cảm biến âm thanh KY-037 (D5 · J15, 3.3V)"],
        hide_keys=["P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0"],
        arrows_3d=[{"start_mm": [168.0, 232.0, 26.0], "end_mm": [168.0, 206.0, 26.0]}],
        closeup_arrows_3d=[{"start_mm": [168.0, 224.0, 26.0], "end_mm": [168.0, 205.0, 26.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [148.0, 204.0, 34.0], "text": "E4", "color": "orange"},
            {"xyz_mm": [148.0, 193.0, 34.0], "text": "E4", "color": "blue"},
        ],
        before_offsets_mm={"SUP13_KY037_SNAP_CRADLE#0": [0.0, 14.0, 0.0], "HW_KY037": [0.0, 14.0, 0.0]},
        before_arrows_3d=[{"start_mm": [168.0, 224.0, 26.0], "end_mm": [168.0, 198.0, 26.0]}],
        before_labels_3d=[
            {"xyz_mm": [148.0, 216.0, 34.0], "text": "E4", "color": "orange"},
            {"xyz_mm": [148.0, 193.0, 34.0], "text": "E4", "color": "blue"},
        ],
    ),
    # ================= CHAPTER 5: GARDEN & WATER TANK (Steps 34-41) =================
    step_def(
        34, 5,
        "Dựng vách trái bể P09 và vách ngăn nước P10 xuống sàn P01A",
        "Cắm thẳng vách trái P09 (X=266 mm) và vách ngăn bể/đất P10 (X=316.5 mm) vào các rãnh dọc trên sàn P01A (G1-G1, G2-G2).",
        "Lỗ luồn ống silicon Ø10 mm trên vách ngăn P10 nằm ở nửa trên để ống dẫn nước vắt sang khoang đất.",
        ["P09_GARDEN_LEFT#0", "P10_WATER_DIVIDER#0"],
        CAM_GARDEN,
        closeup_cam([292.0, 89.0, 28.0], [72.0, -78.0, 66.0], 98.0),
        [292.0, 89.0, 28.0],
        {"min": [260.0, 20.0, -3.0], "max": [326.0, 158.0, 60.0]},
        arrows_3d=[
            {"start_mm": [267.5, 89.0, 92.0], "end_mm": [267.5, 89.0, 58.0]},
            {"start_mm": [318.0, 89.0, 92.0], "end_mm": [318.0, 89.0, 58.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [318.0, 89.0, 74.0], "end_mm": [318.0, 89.0, 55.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [267.5, 60.0, 24.0], "text": "G1", "color": "blue"},
            {"xyz_mm": [318.0, 60.0, 24.0], "text": "G2", "color": "orange"},
        ],
        before_offsets_mm={"P09_GARDEN_LEFT#0": [0.0, 0.0, 16.0], "P10_WATER_DIVIDER#0": [0.0, 0.0, 16.0]},
        before_arrows_3d=[{"start_mm": [318.0, 89.0, 78.0], "end_mm": [318.0, 89.0, 48.0]}],
        before_labels_3d=[
            {"xyz_mm": [318.0, 60.0, 32.0], "text": "G2", "color": "blue"},
            {"xyz_mm": [318.0, 60.0, 2.0], "text": "G2", "color": "orange"},
        ],
    ),
    step_def(
        35, 5,
        "Dựng vách phải hộp vườn P11_GARDEN_RIGHT",
        "Cắm thẳng vách phải P11 xuống rãnh mép phải sàn P01A tại X=393 mm (G3-G3).",
        "Hàng răng mộng đáy cắm kín xuống rãnh nền; cạnh cao 51 mm tạo độ dốc mở thoáng cho khoang đất.",
        ["P11_GARDEN_RIGHT#0"],
        CAM_GARDEN,
        closeup_cam([394.0, 89.0, 26.0], [72.0, -78.0, 64.0], 92.0),
        [394.0, 89.0, 26.0],
        {"min": [384.0, 20.0, -3.0], "max": [404.0, 158.0, 56.0]},
        arrows_3d=[{"start_mm": [394.5, 89.0, 88.0], "end_mm": [394.5, 89.0, 52.0]}],
        closeup_arrows_3d=[{"start_mm": [394.5, 89.0, 70.0], "end_mm": [394.5, 89.0, 48.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [394.5, 72.0, 16.0], "text": "G3", "color": "blue"},
            {"xyz_mm": [394.5, 72.0, 0.0], "text": "G3", "color": "orange"},
        ],
        before_offsets_mm={"P11_GARDEN_RIGHT#0": [0.0, 0.0, 16.0]},
        before_arrows_3d=[{"start_mm": [394.5, 89.0, 72.0], "end_mm": [394.5, 89.0, 46.0]}],
        before_labels_3d=[
            {"xyz_mm": [394.5, 72.0, 24.0], "text": "G3", "color": "blue"},
            {"xyz_mm": [394.5, 72.0, 0.0], "text": "G3", "color": "orange"},
        ],
    ),
    step_def(
        36, 5,
        "Dựng vách trước P12 và vách sau P13 khóa kín hộp vườn",
        "Cắm vách trước P12 (Y=26 mm) và vách sau P13 (Y=149 mm) xuống sàn P01A, đồng thời lồng khớp răng lược vào P09, P10, P11 (G4-G4, G5-G5).",
        "Vách sau P13 có 2 lỗ mộng MORT_LM393 (Z=24 mm) dùng để cài giá mạch LM393 ở mặt sau khô.",
        ["P12_GARDEN_FRONT#0", "P13_GARDEN_BACK#0"],
        CAM_GARDEN,
        closeup_cam([328.0, 28.0, 28.0], [72.0, -78.0, 64.0], 98.0),
        [328.0, 28.0, 28.0],
        {"min": [262.0, 20.0, -3.0], "max": [400.0, 156.0, 60.0]},
        arrows_3d=[
            {"start_mm": [330.0, 27.5, 92.0], "end_mm": [330.0, 27.5, 58.0]},
            {"start_mm": [330.0, 150.5, 92.0], "end_mm": [330.0, 150.5, 58.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [330.0, 27.5, 74.0], "end_mm": [330.0, 27.5, 55.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [318.0, 26.0, 32.0], "text": "G4", "color": "blue"},
            {"xyz_mm": [318.0, 34.0, 32.0], "text": "G4", "color": "orange"},
        ],
        before_offsets_mm={"P12_GARDEN_FRONT#0": [0.0, -14.0, 14.0], "P13_GARDEN_BACK#0": [0.0, 14.0, 14.0]},
        before_arrows_3d=[{"start_mm": [330.0, 14.0, 68.0], "end_mm": [330.0, 27.5, 48.0]}],
        before_labels_3d=[
            {"xyz_mm": [318.0, 14.0, 44.0], "text": "G4", "color": "blue"},
            {"xyz_mm": [318.0, 34.0, 32.0], "text": "G4", "color": "orange"},
        ],
    ),
    step_def(
        37, 5,
        "Khóa 2 góc trước hộp vườn bằng 2x kẹp góc SUP02 (#2, #4)",
        "Trượt từ trên xuống 2 kẹp góc SUP02 vào góc trước-trái (P09-P12) và góc trước-phải (P11-P12) của hộp vườn (G6-G6).",
        "Nắp kín quay lên trên; góc trái cao 57 mm và góc phải cao 51 mm đều khớp chặt bằng SUP02.",
        ["SUP02_CORNER_CLIP_LOW#2", "SUP02_CORNER_CLIP_LOW#4"],
        CAM_GARDEN,
        closeup_cam([267.0, 27.0, 52.0], [56.0, -68.0, 54.0], 68.0),
        [267.0, 27.0, 52.0],
        {"min": [258.0, 18.0, 38.0], "max": [404.0, 40.0, 64.0]},
        arrows_3d=[
            {"start_mm": [267.0, 27.0, 88.0], "end_mm": [267.0, 27.0, 59.0]},
            {"start_mm": [394.0, 27.0, 82.0], "end_mm": [394.0, 27.0, 53.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [267.0, 27.0, 76.0], "end_mm": [267.0, 27.0, 58.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [267.0, 22.0, 62.0], "text": "G6", "color": "orange"},
            {"xyz_mm": [274.0, 27.0, 44.0], "text": "G6", "color": "blue"},
        ],
        before_offsets_mm={"SUP02_CORNER_CLIP_LOW#2": [0.0, 0.0, 14.0], "SUP02_CORNER_CLIP_LOW#4": [0.0, 0.0, 14.0]},
        before_arrows_3d=[{"start_mm": [267.0, 27.0, 78.0], "end_mm": [267.0, 27.0, 56.0]}],
        before_labels_3d=[
            {"xyz_mm": [267.0, 22.0, 74.0], "text": "G6", "color": "orange"},
            {"xyz_mm": [274.0, 27.0, 44.0], "text": "G6", "color": "blue"},
        ],
    ),
    step_def(
        38, 5,
        "Khóa 2 góc sau hộp vườn bằng 2x kẹp góc SUP02 (#3, #5)",
        "Trượt từ trên xuống 2 kẹp góc SUP02 vào góc sau-trái (P09-P13) và góc sau-phải (P11-P13) để hoàn tất khung vườn (G7-G7).",
        "Kiểm tra 4 góc hộp vườn vuông vức và khít sát xuống nền trước khi đặt bể nước và cảm biến.",
        ["SUP02_CORNER_CLIP_LOW#3", "SUP02_CORNER_CLIP_LOW#5"],
        CAM_GARDEN,
        closeup_cam([394.0, 150.0, 46.0], [56.0, -68.0, 54.0], 68.0),
        [394.0, 150.0, 46.0],
        {"min": [258.0, 140.0, 38.0], "max": [404.0, 162.0, 64.0]},
        arrows_3d=[
            {"start_mm": [267.0, 150.0, 88.0], "end_mm": [267.0, 150.0, 59.0]},
            {"start_mm": [394.0, 150.0, 82.0], "end_mm": [394.0, 150.0, 53.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [394.0, 150.0, 70.0], "end_mm": [394.0, 150.0, 52.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [394.0, 146.0, 56.0], "text": "G7", "color": "orange"},
            {"xyz_mm": [386.0, 150.0, 38.0], "text": "G7", "color": "blue"},
        ],
        before_offsets_mm={"SUP02_CORNER_CLIP_LOW#3": [0.0, 0.0, 14.0], "SUP02_CORNER_CLIP_LOW#5": [0.0, 0.0, 14.0]},
        before_arrows_3d=[{"start_mm": [394.0, 150.0, 72.0], "end_mm": [394.0, 150.0, 50.0]}],
        before_labels_3d=[
            {"xyz_mm": [394.0, 146.0, 68.0], "text": "G7", "color": "orange"},
            {"xyz_mm": [386.0, 150.0, 38.0], "text": "G7", "color": "blue"},
        ],
    ),
    step_def(
        39, 5,
        "Xoay mặt sau khô P13: lắp mạch LM393 vào giá SUP14",
        "Xoay mô hình nhìn mặt sau khô của vách P13; trượt mạch so sánh LM393 vào giá SUP14 rồi ấn 2 chốt mộng vào P13 (G8-G8).",
        "Biến trở xanh trên LM393 quay ra ngoài (+Y) dễ vặn chỉnh; giữ hoàn toàn khô ráo ngoài bể nước.",
        ["SUP14_LM393_SNAP_CRADLE#0"],
        CAM_GARDEN_BACK,
        closeup_cam([292.0, 156.0, 24.0], [52.0, 76.0, 42.0], 72.0),
        [292.0, 156.0, 24.0],
        {"min": [268.0, 146.0, 8.0], "max": [318.0, 170.0, 42.0]},
        new_modules=["HW_LM393"],
        module_labels=["Mạch so sánh ẩm đất LM393 (A0 · J14, 3.3V)"],
        turn_model="XOAY NHÌN MẶT SAU P13",
        arrows_3d=[{"start_mm": [292.0, 192.0, 24.0], "end_mm": [292.0, 163.0, 24.0]}],
        closeup_arrows_3d=[{"start_mm": [292.0, 182.0, 24.0], "end_mm": [292.0, 162.0, 24.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [273.0, 160.0, 32.0], "text": "G8", "color": "orange"},
            {"xyz_mm": [273.0, 150.0, 32.0], "text": "G8", "color": "blue"},
        ],
        before_offsets_mm={"SUP14_LM393_SNAP_CRADLE#0": [0.0, 14.0, 0.0], "HW_LM393": [0.0, 14.0, 0.0]},
        before_arrows_3d=[{"start_mm": [292.0, 184.0, 24.0], "end_mm": [292.0, 156.0, 24.0]}],
        before_labels_3d=[
            {"xyz_mm": [273.0, 170.0, 32.0], "text": "G8", "color": "orange"},
            {"xyz_mm": [273.0, 150.0, 32.0], "text": "G8", "color": "blue"},
        ],
    ),
    step_def(
        40, 5,
        "Đặt cầu giữ P14_SOIL_BRIDGE và thả đầu dò ẩm đất YL-69",
        "Gác cầu P14 lên rãnh miệng khoang đất (giữa P12 và P13, Z=45 mm, G9-G9) rồi thả thẳng 2 nhánh đầu dò YL-69 qua khe cầu.",
        "Hai chân cắm dây của YL-69 nằm phía trên cầu P14 để tránh ẩm ướt khi tưới đất.",
        ["P14_SOIL_BRIDGE#0"],
        CAM_GARDEN,
        closeup_cam([358.0, 89.0, 48.0], [64.0, -76.0, 56.0], 84.0),
        [358.0, 89.0, 48.0],
        {"min": [336.0, 24.0, 12.0], "max": [380.0, 156.0, 68.0]},
        new_modules=["HW_SOIL_PROBE"],
        module_labels=["Đầu dò ẩm đất 2 nhánh YL-69"],
        arrows_3d=[{"start_mm": [358.0, 89.0, 96.0], "end_mm": [358.0, 89.0, 62.0]}],
        closeup_arrows_3d=[{"start_mm": [358.0, 89.0, 78.0], "end_mm": [358.0, 89.0, 58.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [358.0, 32.0, 50.0], "text": "G9", "color": "blue"},
            {"xyz_mm": [358.0, 26.0, 42.0], "text": "G9", "color": "orange"},
        ],
        before_offsets_mm={"P14_SOIL_BRIDGE#0": [0.0, 0.0, 14.0], "HW_SOIL_PROBE": [0.0, 0.0, 24.0]},
        before_arrows_3d=[{"start_mm": [358.0, 89.0, 86.0], "end_mm": [358.0, 89.0, 52.0]}],
    ),
    step_def(
        41, 5,
        "Thả lòng bể chống thấm SUP15 và đặt Bơm chìm mini 5V",
        "Hạ thẳng lòng bể liền khối SUP15 (4 lớp đáy 0.8 mm kín nước) vào khoang trái hộp vườn, rồi đặt bơm chìm 5V vào đáy bể.",
        "Khe khuyết ống 11 mm trên miệng SUP15 hướng sang phải (+X) trùng lỗ ống vách ngăn P10 để luồn ống tưới sang chậu cây.",
        ["SUP15_WATER_TANK_LINER#0"],
        CAM_GARDEN,
        closeup_cam([292.0, 89.0, 32.0], [66.0, -76.0, 62.0], 98.0),
        [292.0, 89.0, 32.0],
        {"min": [266.0, 26.0, 0.0], "max": [320.0, 152.0, 56.0]},
        new_modules=["HW_PUMP"],
        module_labels=["Bơm chìm mini 5V (J2 · D6) + ống silicon"],
        arrows_3d=[{"start_mm": [292.0, 89.0, 96.0], "end_mm": [292.0, 89.0, 48.0]}],
        closeup_arrows_3d=[{"start_mm": [292.0, 89.0, 74.0], "end_mm": [292.0, 89.0, 44.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [314.0, 89.0, 42.0], "text": "Ống", "color": "emerald"},
            {"xyz_mm": [292.0, 54.0, 46.0], "text": "SUP15", "color": "orange"},
        ],
        before_offsets_mm={"SUP15_WATER_TANK_LINER#0": [0.0, 0.0, 22.0], "HW_PUMP": [0.0, 0.0, 42.0]},
        before_arrows_3d=[{"start_mm": [292.0, 89.0, 82.0], "end_mm": [292.0, 89.0, 42.0]}],
    ),
    # ================= CHAPTER 6: DOOR + SERVO SG90 (13 DEDICATED STEPS: 42-54) =================
    step_def(
        42, 6,
        "Lắp kệ Servo P07 lên khe đỉnh khung cửa P05 (Z=108.5..111.5 mm)",
        "Trượt ngàm rộng 30 mm của kệ P07 từ mặt trong (+Y -> -Y) vào khe đỉnh khung cửa P05 (S1-S1). Lưu ý cụm P07 tháo trượt nhanh.",
        "QUAN TRỌNG: Mặt khắc chữ P07 và 2 vấu cữ chặn đúc liền (-2° hộp, +92° trụ Ø3 mm) PHẢI QUAY XUỐNG DƯỚI (-Z).",
        ["P07_SERVO_SHELF#0"],
        CAM_DOOR_TOP_ISO,
        closeup_cam([72.0, 200.0, 108.0], [58.0, -72.0, -34.0], 72.0),
        [72.0, 200.0, 110.0],
        {"min": [44.0, 188.0, 96.0], "max": [100.0, 224.0, 120.0]},
        arrows_3d=[{"start_mm": [72.0, 232.0, 110.0], "end_mm": [72.0, 204.0, 110.0]}],
        closeup_arrows_3d=[{"start_mm": [72.0, 222.0, 110.0], "end_mm": [72.0, 198.0, 110.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [72.0, 196.0, 112.0], "text": "S1", "color": "blue"},
            {"xyz_mm": [72.0, 191.0, 112.0], "text": "S1", "color": "orange"},
            {"xyz_mm": [91.0, 196.5, 103.0], "text": "Cữ -2°", "color": "red"},
            {"xyz_mm": [72.3, 214.0, 99.0], "text": "Cữ +92°", "color": "red"},
        ],
        before_offsets_mm={"P07_SERVO_SHELF#0": [0.0, 18.0, 0.0]},
        before_arrows_3d=[{"start_mm": [72.0, 225.0, 110.0], "end_mm": [72.0, 196.0, 110.0]}],
        before_labels_3d=[
            {"xyz_mm": [72.0, 212.0, 112.0], "text": "S1", "color": "blue"},
            {"xyz_mm": [72.0, 192.0, 112.0], "text": "S1", "color": "orange"},
        ],
    ),
    step_def(
        43, 6,
        "Đặt thân Servo SG90 lật ngược vào hốc kệ P07",
        "Hạ thân Servo SG90 lật ngược vào lỗ khoét 23.3x12.7 mm trên P07: 2 tai tựa phẳng mặt trên P07 (Z=111.5 mm).",
        "Trục răng cưa Ø4.8 mm quay XUỐNG DƯỚI lệch về bên phải (+X, tâm X=77.0, Y=201.5); bó dây 3 màu đi ra bên TRÁI (-X).",
        [],
        CAM_DOOR_TOP_ISO,
        closeup_cam([71.5, 201.5, 115.0], [56.0, -72.0, 44.0], 68.0),
        [71.5, 201.5, 116.0],
        {"min": [45.0, 188.0, 98.0], "max": [100.0, 222.0, 134.0]},
        new_modules=["HW_SG90"],
        module_labels=["Servo SG90 9g (ngoài 83 chi tiết in · D1 · J3)"],
        arrows_3d=[
            {"start_mm": [71.5, 201.5, 148.0], "end_mm": [71.5, 201.5, 130.0]},
            {"start_mm": [58.0, 201.5, 124.0], "end_mm": [46.0, 201.5, 124.0], "color": "blue"},
        ],
        closeup_arrows_3d=[
            {"start_mm": [77.0, 201.5, 108.0], "end_mm": [77.0, 201.5, 98.0]},
            {"start_mm": [58.0, 201.5, 124.2], "end_mm": [47.0, 201.5, 124.2], "color": "blue"},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [77.0, 201.5, 100.0], "text": "Trục (77, 201.5)", "color": "red"},
            {"xyz_mm": [50.0, 201.5, 127.0], "text": "Dây ra -X", "color": "blue"},
        ],
        before_offsets_mm={"HW_SG90": [0.0, 0.0, 16.0]},
        before_arrows_3d=[{"start_mm": [71.5, 201.5, 148.0], "end_mm": [71.5, 201.5, 122.0]}],
    ),
    step_def(
        44, 6,
        "Khóa 2 tai Servo SG90 bằng ngàm chụp SUP11_SG90_SNAP_SADDLE",
        "Úp ngàm SUP11 thẳng từ trên xuống ôm thân xanh SG90, ép 2 chốt mộng 3x6x3 mm vào 2 rãnh MORT_SG90_L và R trên P07 (S2-S2, S3-S3).",
        "Cửa sổ chữ U hở quay ra phía trước (-Y) tránh chạm P05; thanh sống khắc chữ SUP11 quay ra phía sau (+Y).",
        ["SUP11_SG90_SNAP_SADDLE#0"],
        CAM_DOOR_TOP_ISO,
        closeup_cam([71.5, 201.5, 114.0], [54.0, -70.0, 44.0], 68.0),
        [71.5, 201.5, 114.0],
        {"min": [45.0, 190.0, 104.0], "max": [98.0, 220.0, 134.0]},
        arrows_3d=[{"start_mm": [71.5, 201.5, 146.0], "end_mm": [71.5, 201.5, 118.0]}],
        closeup_arrows_3d=[
            {"start_mm": [50.5, 201.5, 132.0], "end_mm": [50.5, 201.5, 115.0]},
            {"start_mm": [90.5, 201.5, 132.0], "end_mm": [90.5, 201.5, 115.0]},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [50.5, 199.0, 116.0], "text": "S2", "color": "orange"},
            {"xyz_mm": [50.5, 199.0, 108.0], "text": "S2", "color": "blue"},
            {"xyz_mm": [90.5, 199.0, 116.0], "text": "S3", "color": "orange"},
            {"xyz_mm": [90.5, 199.0, 108.0], "text": "S3", "color": "blue"},
        ],
        before_offsets_mm={"SUP11_SG90_SNAP_SADDLE#0": [0.0, 0.0, 16.0]},
        before_arrows_3d=[{"start_mm": [50.5, 201.5, 134.0], "end_mm": [50.5, 201.5, 111.5]}],
        before_labels_3d=[
            {"xyz_mm": [50.5, 199.0, 130.0], "text": "S2", "color": "orange"},
            {"xyz_mm": [50.5, 199.0, 108.0], "text": "S2", "color": "blue"},
        ],
    ),
    step_def(
        45, 6,
        "Luồn bó dây Servo SG90 qua lỗ Cable_Servo_D1 về cổng J3",
        "Luồn bó 3 dây từ đầu trái SG90 qua lỗ tròn Ø10 mm Cable_Servo_D1 trên P05 (X=48, Z=110 mm) xuống cắm vào cổng J3 trên PCB Hub.",
        "Thứ tự 3 chân J3 (W03-W05, dài 18.3 cm): J3.1 Cam (PWM D1/GPIO5), J3.2 Đỏ (+5V lọc C1 470 uF), J3.3 Nâu/Đen (GND).",
        [],
        CAM_DOOR_CABLE,
        closeup_cam([48.0, 192.0, 110.0], [48.0, -76.0, 40.0], 68.0),
        [48.0, 192.0, 110.0],
        {"min": [38.0, 125.0, 22.0], "max": [145.0, 210.0, 128.0]},
        wire_groups=["servo"],
        main_size=(1120, 1100),
        wiring_card={
            "group_title": "DÂY SERVO SG90 (D1 · J3)",
            "color": (37, 99, 235),
            "wires": [
                "W03 (Cam · 18.2 cm): J3.1 (D1/GPIO5) -> SG90 PWM",
                "W04 (Đỏ · 18.3 cm): J3.2 (+5V lọc C1) -> SG90 VCC",
                "W05 (Nâu/Đen · 18.4 cm): J3.3 (GND) -> SG90 GND",
            ],
            "note": "Luồn gọn qua lỗ Ø10 mm Cable_Servo_D1 (X=48, Z=110) sát bên trái để tránh cung quét cửa.",
        },
        arrows_3d=[
            {"start_mm": [58.0, 201.5, 124.0], "end_mm": [48.0, 191.0, 111.0], "color": "blue"},
            {"start_mm": [90.0, 168.0, 60.0], "end_mm": [130.0, 135.0, 36.0], "color": "blue"},
        ],
        closeup_arrows_3d=[{"start_mm": [58.0, 201.5, 122.0], "end_mm": [47.0, 189.0, 111.0], "color": "blue"}],
        closeup_labels_3d=[
            {"xyz_mm": [48.0, 191.0, 116.0], "text": "Cable_Servo_D1", "color": "blue"},
            {"xyz_mm": [62.0, 201.5, 126.0], "text": "W03-W05", "color": "orange"},
        ],
    ),
    step_def(
        46, 6,
        "Đưa Servo SG90 về góc 0° TRƯỚC KHI gắn tay đòn trắng",
        "KHÔNG gắn tay đòn vội. Cấp nguồn chạy firmware esp8266_smarthome.ino (tự gọi doorServo.write(0) lúc khởi động) hoặc bấm Đóng cửa trên Web UI.",
        "Chỉ dùng đúng góc trong repo: 0° (Đóng) và 90° (Mở). Khi khởi động hoặc ngoại tuyến (Addendum A3), firmware luôn tự khóa về 0°.",
        [],
        cam([170.0, 315.0, 92.0], [78.0, 201.5, 108.0], 112.0),
        cam([116.0, 250.0, 88.0], [78.0, 201.5, 102.0], 46.0),
        [77.0, 201.5, 101.0],
        {"min": [55.0, 188.0, 94.0], "max": [100.0, 218.0, 132.0]},
        main_size=(840, 1240),
        hide_keys=[
            "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
            "P06_WALL_MID#0", "SUP01_CORNER_CLIP_WALL#0", "SUP01_CORNER_CLIP_WALL#1",
            "SUP01B_T_CLIP_WALL#0", "SUP03_SEAM_U_CLIP#0", "SUP03_SEAM_U_CLIP#1",
            "SUP17_LED5MM_RETAINING_COLLAR#0", "SUP17_LED5MM_RETAINING_COLLAR#1",
            "SUP12_DHT11_SNAP_CRADLE#0", "HW_LED_LR", "HW_LED_BR", "HW_DHT11",
        ],
        arrows_3d=[{"start_mm": [77.0, 224.0, 94.0], "end_mm": [77.0, 203.0, 101.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [77.0, 201.5, 98.5], "text": "TRỤC 0° (CHƯA GẮN TAY ĐÒN)", "color": "red"},
        ],
        special_layout="servo_zero_center",
    ),
    step_def(
        47, 6,
        "Chọn tay đòn trắng 1 nhánh và lắp lên trục răng ở góc 0°",
        "Chọn tay đòn trắng 1 nhánh (dài tâm-đầu 17.5 mm, rộng 4.5 mm, dày 1.6 mm). Khi trục đang ở 0°, ấn tay đòn hướng ngang sang phải (+X).",
        "Tay đòn nằm ngang song song mặt tường P05 tại Z=99.3..100.9 mm, hướng thẳng về phía bản lề cánh cửa (+X).",
        [],
        cam([180.0, 318.0, 90.0], [82.0, 201.5, 104.0], 112.0),
        cam([120.0, 252.0, 88.0], [84.0, 201.5, 100.5], 48.0),
        [84.0, 201.5, 100.5],
        {"min": [66.0, 192.0, 94.0], "max": [104.0, 214.0, 114.0]},
        new_modules=["HW_SG90_HORN"],
        module_labels=["Tay đòn trắng 1 nhánh SG90 (17.5 x 4.5 x 1.6 mm)"],
        hide_keys=[
            "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
            "P06_WALL_MID#0", "SUP01B_T_CLIP_WALL#0", "SUP17_LED5MM_RETAINING_COLLAR#0",
            "SUP17_LED5MM_RETAINING_COLLAR#1", "SUP12_DHT11_SNAP_CRADLE#0",
            "HW_LED_LR", "HW_LED_BR", "HW_DHT11",
        ],
        arrows_3d=[{"start_mm": [84.0, 201.5, 80.0], "end_mm": [84.0, 201.5, 98.0]}],
        closeup_arrows_3d=[
            {"start_mm": [77.0, 201.5, 86.0], "end_mm": [77.0, 201.5, 98.5]},
            {"start_mm": [81.0, 201.5, 97.5], "end_mm": [95.0, 201.5, 97.5], "color": "emerald"},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [74.0, 201.5, 103.0], "text": "Tâm 0°", "color": "blue"},
            {"xyz_mm": [92.0, 201.5, 96.0], "text": "Hướng +X", "color": "emerald"},
        ],
        before_offsets_mm={"HW_SG90_HORN": [0.0, 0.0, -10.0]},
        before_arrows_3d=[{"start_mm": [77.0, 201.5, 84.0], "end_mm": [77.0, 201.5, 99.0]}],
    ),
    step_def(
        48, 6,
        "Xoay mặt trong: nhận diện 10A/10B và cắm 2x lá 10A vào khung P05",
        "Mỗi bộ SUP10 gồm 2 lá rời: 10A (chốt trục Ø2.7 mm) và 10B (lỗ Ø3.0 mm). Cắm 2 lá 10A vào rãnh P05 tại Z=18 & Z=78 mm (H1/H2); giữ 2 lá 10B cho Bước 49.",
        "Cắm từ mặt trong phòng khách (+Y -> -Y); đầu chốt trục Ø2.7 mm của cả 2 lá 10A đều hướng THẲNG LÊN TRÊN (+Z).",
        ["SUP10_DOOR_MORTISE_HINGE#0", "SUP10_DOOR_MORTISE_HINGE#1"],
        CAM_DOOR_INTERIOR_ISO,
        closeup_cam([75.0, 198.0, 78.0], [48.0, 62.0, 34.0], 52.0),
        [75.0, 198.0, 78.0],
        {"min": [64.0, 188.0, 10.0], "max": [88.0, 212.0, 88.0]},
        subpart_notes=["Lắp 2 lá 10A vào khung P05 ở bước này; giữ lại 2 lá 10B để lắp lên cánh cửa P08 ở Bước 49."],
        hide_keys=[
            "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
            "P06_WALL_MID#0", "SUP01_CORNER_CLIP_WALL#0", "SUP01_CORNER_CLIP_WALL#1",
            "SUP01B_T_CLIP_WALL#0", "SUP03_SEAM_U_CLIP#0", "SUP03_SEAM_U_CLIP#1",
            "SUP17_LED5MM_RETAINING_COLLAR#0", "SUP17_LED5MM_RETAINING_COLLAR#1",
            "SUP12_DHT11_SNAP_CRADLE#0", "HW_LED_LR", "HW_LED_BR", "HW_DHT11",
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB", "SUP10_DOOR_MORTISE_HINGE#1:LeafB",
        ],
        render_new_keys_override=["SUP10_DOOR_MORTISE_HINGE#0:LeafA", "SUP10_DOOR_MORTISE_HINGE#1:LeafA"],
        turn_model="XOAY NHÌN MẶT TRONG KHUNG CỬA",
        arrows_3d=[
            {"start_mm": [74.0, 228.0, 18.0], "end_mm": [74.0, 202.0, 18.0]},
            {"start_mm": [74.0, 228.0, 78.0], "end_mm": [74.0, 202.0, 78.0]},
        ],
        closeup_arrows_3d=[
            {"start_mm": [74.0, 218.0, 78.0], "end_mm": [74.0, 202.0, 78.0]},
            {"start_mm": [77.0, 201.5, 78.0], "end_mm": [77.0, 201.5, 88.0], "color": "emerald"},
        ],
        closeup_labels_3d=[
            {"xyz_mm": [73.0, 201.0, 83.0], "text": "H2 (10A)", "color": "orange"},
            {"xyz_mm": [73.0, 193.0, 83.0], "text": "H2", "color": "blue"},
            {"xyz_mm": [81.0, 203.0, 84.0], "text": "Chốt +Z", "color": "emerald"},
        ],
        before_offsets_mm={
            "SUP10_DOOR_MORTISE_HINGE#0:LeafA": [0.0, 12.0, 0.0],
            "SUP10_DOOR_MORTISE_HINGE#1:LeafA": [0.0, 12.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [74.0, 220.0, 78.0], "end_mm": [74.0, 196.0, 78.0]}],
        before_labels_3d=[
            {"xyz_mm": [73.0, 212.0, 83.0], "text": "H2 (10A)", "color": "orange"},
            {"xyz_mm": [73.0, 193.0, 83.0], "text": "H2", "color": "blue"},
        ],
    ),
    step_def(
        49, 6,
        "Cụm phụ trên bàn (1/2): đặt cánh cửa P08 nằm ngang & gắn 2x lá 10B",
        "Đặt cánh cửa P08 nằm ngang trên bàn (mặt sau hướng lên trên), lật ngược 180° hai lá bản lề 10B rồi ép thẳng xuống 2 rãnh H3/H4 trên P08.",
        "Mặt trước P08 úp xuống mặt bàn; 2 lá 10B xoay 180° so với lúc in để ống lỗ Ø3.0 mm hướng về đáy cửa, đồng trục tại (77.0, 201.5).",
        ["P08_DOOR_LEAF#0"],
        CAM_DOOR_WORKBENCH_HINGE,
        cam([32.0, 68.0, 62.0], [82.0, 116.0, 8.0], 44.0),
        [82.0, 199.0, 78.0],
        {"min": [72.0, 188.0, 2.0], "max": [138.0, 214.0, 102.0]},
        subassembly_only=True,
        subassembly_prev_keys=[],
        group_transform=DOOR_WORKBENCH_TRANSFORM,
        workbench_plane=DOOR_WORKBENCH_PLANE,
        subpart_notes=["Kèm 2x lá bản lề 10B (đã tách từ bộ SUP10 Bàn 11 ở Bước 48 — không tính trùng vào 83)."],
        render_new_keys_override=[
            "P08_DOOR_LEAF#0",
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB",
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB",
        ],
        turn_model="CỤM PHỤ TRÊN BÀN · MẶT SAU P08 NGỬA LÊN",
        arrows_3d=[
            {"start_mm": [83.5, 224.0, 18.0], "end_mm": [83.5, 202.0, 18.0]},
            {"start_mm": [83.5, 224.0, 78.0], "end_mm": [83.5, 202.0, 78.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [83.5, 218.0, 78.0], "end_mm": [83.5, 201.0, 78.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [83.5, 203.0, 84.0], "text": "H4 (10B lật 180°)", "color": "orange"},
            {"xyz_mm": [83.5, 194.0, 72.0], "text": "H4 trên P08", "color": "blue"},
        ],
        before_offsets_mm={
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB": [0.0, 14.0, 0.0],
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB": [0.0, 14.0, 0.0],
        },
        before_arrows_3d=[{"start_mm": [83.5, 219.0, 78.0], "end_mm": [83.5, 196.0, 78.0]}],
        before_labels_3d=[
            {"xyz_mm": [83.5, 215.0, 84.0], "text": "H4 (10B)", "color": "orange"},
            {"xyz_mm": [83.5, 194.0, 72.0], "text": "H4", "color": "blue"},
        ],
    ),
    step_def(
        50, 6,
        "Cụm phụ trên bàn (2/2): gắn ngàm chữ U SUP10B lên đỉnh cánh cửa P08",
        "Giữ nguyên cánh cửa P08 nằm ngang trên bàn (đã có 2x 10B); ép chốt mộng 4x6x3 mm của ngàm chữ U SUP10B xuống rãnh đỉnh MORT_DOOR_LINK (U1-U1).",
        "Rãnh chữ U rộng 4.9 mm (khắc 10B) mở về phía đỉnh cửa (+Z khi dựng đứng); trụ chặn -2° cao 11.5 mm nằm phía bên phải (+X).",
        ["SUP10B_DOOR_HORN_COUPLER#0"],
        CAM_DOOR_WORKBENCH_COUPLER,
        cam([44.0, 48.0, 62.0], [87.0, 96.0, 14.0], 48.0),
        [87.5, 200.0, 97.5],
        {"min": [76.0, 188.0, 88.0], "max": [104.0, 214.0, 108.0]},
        subassembly_only=True,
        subassembly_prev_keys=[
            "P08_DOOR_LEAF#0",
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB",
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB",
        ],
        group_transform=DOOR_WORKBENCH_TRANSFORM,
        workbench_plane=DOOR_WORKBENCH_PLANE,
        turn_model="TIẾP TỤC CỤM PHỤ TRÊN BÀN",
        arrows_3d=[{"start_mm": [88.0, 224.0, 97.5], "end_mm": [88.0, 204.0, 97.5]}],
        closeup_arrows_3d=[{"start_mm": [88.0, 218.0, 97.5], "end_mm": [88.0, 204.0, 97.5]}],
        closeup_labels_3d=[
            {"xyz_mm": [84.5, 201.5, 102.0], "text": "Rãnh U 4.9 mm", "color": "emerald"},
            {"xyz_mm": [91.5, 198.5, 105.0], "text": "Trụ -2°", "color": "red"},
            {"xyz_mm": [88.0, 194.0, 94.0], "text": "U1 trên P08", "color": "blue"},
        ],
        before_offsets_mm={"SUP10B_DOOR_HORN_COUPLER#0": [0.0, 14.0, 0.0]},
        before_arrows_3d=[{"start_mm": [88.0, 219.0, 97.5], "end_mm": [88.0, 196.0, 97.5]}],
        before_labels_3d=[
            {"xyz_mm": [88.0, 215.0, 101.0], "text": "U1 (SUP10B)", "color": "orange"},
            {"xyz_mm": [88.0, 194.0, 94.0], "text": "U1", "color": "blue"},
        ],
    ),
    step_def(
        51, 6,
        "Lắp cụm phụ cánh cửa P08 (đã có 10B & SUP10B) lên chốt 10A và tay đòn SG90",
        "Nhấc nguyên cụm phụ cánh cửa P08 đã lắp sẵn 2x 10B và SUP10B hạ thẳng lên 2 chốt 10A (77.0, 201.5), đưa tay đòn trắng lọt giữa rãnh chữ U SUP10B.",
        "Mẹo thao tác thực tế: rút trượt nhẹ cụm P07 ra sau (hoặc nghiêng mở P08 ~45°) để đủ 3.5 mm hạ 10B lên chốt 10A rồi đẩy P07 khớp rãnh SUP10B ở 0°.",
        [],
        CAM_DOOR_INTERIOR_ISO,
        closeup_cam([82.0, 201.5, 100.0], [46.0, 62.0, 28.0], 54.0),
        [82.0, 201.5, 100.0],
        {"min": [68.0, 188.0, 2.0], "max": [140.0, 216.0, 116.0]},
        render_prev_keys_drop=["P08_DOOR_LEAF#0", "SUP10B_DOOR_HORN_COUPLER#0"],
        render_new_keys_override=[
            "P08_DOOR_LEAF#0",
            "SUP10_DOOR_MORTISE_HINGE#0:LeafB",
            "SUP10_DOOR_MORTISE_HINGE#1:LeafB",
            "SUP10B_DOOR_HORN_COUPLER#0",
        ],
        subassembly_card={
            "title": "CỤM PHỤ ĐÃ HOÀN THIỆN (BƯỚC 49–50)",
            "items": [
                "1x Cánh cửa chính P08 (Bàn 16)",
                "2x Lá bản lề 10B đã lắp ở rãnh H3/H4",
                "1x Ngàm chữ U SUP10B đã lắp ở đỉnh U1",
            ],
            "note": "Toàn bộ chi tiết đã kiểm kê ở Bước 48–50 (không tính trùng vào 83).",
        },
        turn_model="QUAY LẠI KHUNG NHÀ · LẮP CỤM PHỤ",
        hide_keys=[
            "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
            "P06_WALL_MID#0", "SUP01_CORNER_CLIP_WALL#0", "SUP01_CORNER_CLIP_WALL#1",
            "SUP01B_T_CLIP_WALL#0", "SUP03_SEAM_U_CLIP#0", "SUP03_SEAM_U_CLIP#1",
            "SUP17_LED5MM_RETAINING_COLLAR#0", "SUP17_LED5MM_RETAINING_COLLAR#1",
            "SUP12_DHT11_SNAP_CRADLE#0", "HW_LED_LR", "HW_LED_BR", "HW_DHT11",
        ],
        arrows_3d=[
            {"start_mm": [77.0, 201.5, 92.0], "end_mm": [77.0, 201.5, 81.0]},
            {"start_mm": [77.0, 201.5, 32.0], "end_mm": [77.0, 201.5, 21.0]},
            {"start_mm": [105.0, 201.5, 116.0], "end_mm": [87.0, 201.5, 101.0], "color": "emerald"},
        ],
        closeup_arrows_3d=[{"start_mm": [85.0, 201.5, 114.0], "end_mm": [85.0, 201.5, 101.0], "color": "emerald"}],
        closeup_labels_3d=[
            {"xyz_mm": [85.0, 201.5, 101.0], "text": "Tay đòn trong rãnh U", "color": "emerald"},
            {"xyz_mm": [77.0, 201.5, 82.0], "text": "Trục đồng tâm", "color": "blue"},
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
            {"start_mm": [88.0, 201.5, 116.0], "end_mm": [88.0, 201.5, 104.0]},
            {"start_mm": [77.0, 222.0, 110.0], "end_mm": [77.0, 202.0, 110.0], "color": "blue"},
        ],
    ),
    step_def(
        52, 6,
        "Mặt cắt đứng (X=77, Y=201.5) & chiếu cạnh cữ chặn -2° / +92°",
        "Đối chiếu mặt cắt thật (có gạch chéo) qua trục đồng tâm (X=77.0, Y=201.5 mm) thấy rõ khung P05, cánh cửa P08 và 2 vấu cữ chặn -2°/+92° dưới kệ P07.",
        "Hành trình chuẩn: 0° (Đóng) đến 90° (Mở); vấu đúc sẵn dưới P07 chặn cơ khí ở -2° (trụ SUP10B) và +92° (trụ Ø3 mm chặn tay đòn trắng).",
        [],
        CAM_DOOR_SECTION_FRONT,
        CAM_DOOR_SIDE_STOPS,
        [77.0, 201.5, 102.0],
        {"min": [48.0, 188.0, 2.0], "max": [138.0, 222.0, 134.0]},
        special_layout="door_section_views",
    ),
    step_def(
        53, 6,
        "So sánh trạng thái Cửa Đóng 0° và Cửa Mở 90° vào phòng khách",
        "Quan sát cánh cửa P08 xoay êm quanh trục (77.0, 201.5 mm) từ 0° (phẳng khít khung P05) vào trong phòng khách tới 90° (quét R=58 mm, 0 va chạm).",
        "Cửa chỉ mở vào trong phòng khách (+Y). Kiểm tra dây Cable_Servo_D1 đi sát bên trái (-X), tuyệt đối không võng vào cung quét R=58 mm.",
        [],
        CAM_DOOR_INTERIOR_ISO,
        cam([118.0, 258.0, 126.0], [78.0, 208.0, 100.0], 54.0),
        [95.0, 215.0, 62.0],
        {"min": [62.0, 188.0, 2.0], "max": [140.0, 265.0, 126.0]},
        door_angle_deg=90.0,
        hide_keys=[
            "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
            "P06_WALL_MID#0", "SUP01B_T_CLIP_WALL#0", "SUP17_LED5MM_RETAINING_COLLAR#0",
            "SUP17_LED5MM_RETAINING_COLLAR#1", "SUP12_DHT11_SNAP_CRADLE#0",
            "HW_LED_LR", "HW_LED_BR", "HW_DHT11",
        ],
        special_layout="door_open_closed",
    ),
    step_def(
        54, 6,
        "Kiểm tra hoạt động Cửa + Servo SG90 & Hộp 6 lỗi thường gặp",
        "Thử xoay nhẹ cánh cửa bằng tay khi tắt nguồn (0°-90°), rồi cấp nguồn kiểm tra mở/đóng trực tuyến trên Web UI (/ hoặc /wokwi).",
        "Lưu ý bảo mật Addendum A3: khi mất mạng hoặc ngoại tuyến, firmware khóa cứng cửa ở 0° (HTTP 403 DOOR_OPEN_FORBIDDEN_OFFLINE).",
        [],
        CAM_DOOR_FRONT_ISO,
        cam([126.0, 266.0, 114.0], [84.0, 201.5, 100.0], 52.0),
        [80.0, 201.5, 102.0],
        {"min": [48.0, 188.0, 2.0], "max": [140.0, 222.0, 134.0]},
        main_size=(800, 820),
        hide_keys=[
            "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
            "P06_WALL_MID#0", "SUP01B_T_CLIP_WALL#0", "SUP17_LED5MM_RETAINING_COLLAR#0",
            "SUP17_LED5MM_RETAINING_COLLAR#1", "SUP12_DHT11_SNAP_CRADLE#0",
            "HW_LED_LR", "HW_LED_BR", "HW_DHT11",
        ],
        special_layout="door_check_mistakes",
    ),
    # ================= CHAPTER 7: FASCIA & WIRING BY MODULE GROUP (Steps 55-64) =================
    step_def(
        55, 7,
        "Ghép mặt nạ kỹ thuật P15 (1/2 + 2/2) và khóa bằng SUP03#4",
        "Đặt phẳng 2 mảnh mặt nạ P15 ghép mộng đuôi én F5-F5 rồi trượt kẹp chữ U SUP03#4 khóa chặt mép trên mối nối.",
        "P15 (1/2) bên trái có lỗ tròn Ø12.5 mm cho giắc DC-022 và cửa sổ USB NodeMCU; P15 (2/2) bên phải có 19 lỗ lưới loa.",
        ["P15_TECH_FASCIA_piece1of2#0", "P15_TECH_FASCIA_piece2of2#0", "SUP03_SEAM_U_CLIP#4"],
        CAM_FASCIA,
        closeup_cam([150.0, 12.0, 22.0], [55.0, -78.0, 48.0], 78.0),
        [150.0, 12.0, 22.0],
        {"min": [8.0, 6.0, 0.0], "max": [260.0, 20.0, 52.0]},
        arrows_3d=[
            {"start_mm": [105.0, 12.0, 24.0], "end_mm": [144.0, 12.0, 24.0]},
            {"start_mm": [150.0, 12.0, 68.0], "end_mm": [150.0, 12.0, 46.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [150.0, 12.0, 56.0], "end_mm": [150.0, 12.0, 38.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [138.0, 9.0, 22.0], "text": "F5", "color": "blue"},
            {"xyz_mm": [162.0, 9.0, 22.0], "text": "F5", "color": "orange"},
        ],
        before_offsets_mm={
            "P15_TECH_FASCIA_piece1of2#0": [-14.0, -14.0, 0.0],
            "P15_TECH_FASCIA_piece2of2#0": [14.0, -14.0, 0.0],
            "SUP03_SEAM_U_CLIP#4": [0.0, -14.0, 16.0],
        },
        before_arrows_3d=[{"start_mm": [150.0, -2.0, 58.0], "end_mm": [150.0, -2.0, 36.0]}],
        before_labels_3d=[
            {"xyz_mm": [126.0, -4.0, 22.0], "text": "F5", "color": "blue"},
            {"xyz_mm": [174.0, -4.0, 22.0], "text": "F5", "color": "orange"},
        ],
    ),
    step_def(
        56, 7,
        "Xoay sau P15: đặt Loa Ø28 mm sau lưới âm và khóa ngàm SUP09",
        "Áp màng loa Ø28 mm vào mặt sau lưới 19 lỗ trên P15 (2/2), rồi ép thanh giữ SUP09 vào 2 lỗ mộng MORT_SPK_L/R (F6-F6).",
        "Màng loa hướng ra mặt trước (-Y) sát lưới âm thanh; 2 dây loa đi sang bên trong khoang KT hướng về mạch PAM8403.",
        ["SUP09_SPEAKER_SNAP_RETAINER#0"],
        CAM_FASCIA_BACK,
        closeup_cam([223.0, 16.0, 26.0], [50.0, 74.0, 36.0], 72.0),
        [223.0, 16.0, 26.0],
        {"min": [196.0, 8.0, 6.0], "max": [250.0, 28.0, 48.0]},
        new_modules=["HW_SPEAKER"],
        module_labels=["Loa mini Ø28 mm 8 Ohm 0.5W"],
        turn_model="XOAY NHÌN MẶT SAU P15",
        arrows_3d=[{"start_mm": [223.0, 46.0, 26.0], "end_mm": [223.0, 22.0, 26.0]}],
        closeup_arrows_3d=[{"start_mm": [223.0, 40.0, 26.0], "end_mm": [223.0, 21.0, 26.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [205.0, 20.0, 32.0], "text": "F6", "color": "orange"},
            {"xyz_mm": [205.0, 12.0, 32.0], "text": "F6", "color": "blue"},
        ],
        before_offsets_mm={"SUP09_SPEAKER_SNAP_RETAINER#0": [0.0, 14.0, 0.0], "HW_SPEAKER": [0.0, 8.0, 0.0]},
        before_arrows_3d=[{"start_mm": [223.0, 40.0, 26.0], "end_mm": [223.0, 16.0, 26.0]}],
        before_labels_3d=[
            {"xyz_mm": [205.0, 32.0, 32.0], "text": "F6", "color": "orange"},
            {"xyz_mm": [205.0, 12.0, 32.0], "text": "F6", "color": "blue"},
        ],
    ),
    step_def(
        57, 7,
        "Lắp giắc nguồn DC-022 (SUP16) và cắm cụm mặt nạ P15 xuống P01A",
        "Luồn giắc DC-022 từ mặt trước qua lỗ Ø12.5 mm trên P15, khóa vòng chống kéo SUP16 phía sau (F7-F7) và cắm cụm P15 xuống rãnh trước P01A.",
        "Đầu giắc nguồn quay ra ngoài (-Y); cửa sổ chữ nhật trên P15 đối diện thẳng cổng Micro-USB của NodeMCU.",
        ["SUP16_DC022_STRAIN_RELIEF#0"],
        CAM_FASCIA,
        closeup_cam([30.0, 14.0, 22.0], [50.0, -72.0, 44.0], 68.0),
        [30.0, 14.0, 22.0],
        {"min": [8.0, 4.0, -2.0], "max": [258.0, 32.0, 52.0]},
        new_modules=["HW_DC_JACK"],
        module_labels=["Giắc nguồn tròn DC-022 5.5x2.1 mm (5V 2A)"],
        turn_model="XOAY LẠI MẶT TRƯỚC",
        arrows_3d=[
            {"start_mm": [30.0, -24.0, 22.0], "end_mm": [30.0, 8.0, 22.0]},
            {"start_mm": [132.0, 12.0, 72.0], "end_mm": [132.0, 12.0, 46.0]},
        ],
        closeup_arrows_3d=[{"start_mm": [30.0, -18.0, 22.0], "end_mm": [30.0, 8.0, 22.0]}],
        closeup_labels_3d=[
            {"xyz_mm": [18.0, 18.0, 28.0], "text": "F7", "color": "orange"},
            {"xyz_mm": [18.0, 10.0, 28.0], "text": "F7", "color": "blue"},
        ],
        before_offsets_mm={"SUP16_DC022_STRAIN_RELIEF#0": [0.0, 12.0, 0.0], "HW_DC_JACK": [0.0, -12.0, 0.0]},
        before_arrows_3d=[{"start_mm": [30.0, -22.0, 22.0], "end_mm": [30.0, 10.0, 22.0]}],
    ),
    step_def(
        58, 7,
        "Đi dây Nhóm 1: Nguồn 5V 2A (DC-022 -> J1) & kiểm tra cửa USB",
        "Đấu 2 dây nguồn W01 (Đỏ +5V) và W02 (Đen GND, dài ~9.5 cm) từ giắc DC-022 vào cầu đấu J1 trên PCB Hub; thử cắm cáp Micro-USB qua cửa P15.",
        "Kiểm tra đúng cực +5V vào J1.1 và GND vào J1.2 trước khi cấp điện. Không cấp nguồn cùng lúc khi đang thao tác nối dây.",
        [],
        cam([305.0, -185.0, 235.0], [112.0, 76.0, 22.0], 315.0),
        closeup_cam([65.0, 52.0, 22.0], [56.0, -74.0, 58.0], 98.0),
        [65.0, 52.0, 22.0],
        {"min": [20.0, 8.0, 0.0], "max": [145.0, 115.0, 38.0]},
        wire_groups=["power"],
        wiring_card={
            "group_title": "NHÓM 1: NGUỒN DC-022 & HUB USB",
            "color": (220, 38, 38),
            "wires": [
                "W01 (Đỏ · 9.6 cm): DC-022 (+5V) -> J1.1 (PWR_5V_IN)",
                "W02 (Đen · 9.1 cm): DC-022 (GND) -> J1.2 (GND chung)",
                "Cửa P15: Chừa thoáng cắm cáp Micro-USB nạp NodeMCU v2",
            ],
            "note": "Bảo vệ nguồn: C1/C2 470 uF + C3 100 nF + LED D3 đã hàn sẵn trên PCB Hub.",
        },
    ),
    step_def(
        59, 7,
        "Đi dây Nhóm 2: Relay 1 (D6) & Bơm chìm 5V (J7, J8, J2)",
        "Cắm 3 dây điều khiển Relay 1 (W10-W12 -> J7), 2 dây đóng cắt COM/NO (W13-W14 -> J8) và 2 dây nguồn Bơm chìm (W15-W16 -> J2).",
        "Đi dây bơm men theo mép P01A vòng vào bể SUP15. Diode chống dội D1 (1N4007) và tụ C2 (470 uF) đã tích hợp sẵn trên PCB Hub.",
        [],
        CAM_ISO_MAIN,
        closeup_cam([238.0, 128.0, 22.0], [64.0, -82.0, 68.0], 112.0),
        [238.0, 128.0, 22.0],
        {"min": [130.0, 65.0, 0.0], "max": [315.0, 152.0, 48.0]},
        wire_groups=["pump"],
        wiring_card={
            "group_title": "NHÓM 2: RELAY 1 & BƠM CHÌM 5V",
            "color": (13, 148, 136),
            "wires": [
                "W10-W12 (7.9 cm): J7 (VCC/GND/IN D6) -> Relay 1 xanh",
                "W13-W14 (17.9 cm): J8 (+5V / PUMP_5V) -> Relay 1 COM / NO",
                "W15-W16 (26.4 cm): J2 (PUMP_OUT +/-) -> Bơm chìm 5V",
            ],
            "note": "Firmware tự ngắt bơm tối đa 120s và tự tưới theo độ ẩm đất (<40% bật, >=70% tắt).",
        },
    ),
    step_def(
        60, 7,
        "Đi dây Nhóm 3: Relay 2 (D7), PAM8403 & Loa 28 mm (J9..J12)",
        "Cắm bó dây Relay 2 (J9, J10), nguồn +5V đóng cắt sang PAM8403 (J11), ngõ vào âm thanh (J12) và 2 dây loa BTL từ PAM8403 ra Loa 28 mm.",
        "CẢNH BÁO: Ngõ loa L_OUT+/L_OUT- (W28-W29) là mạch cầu BTL, TUYỆT ĐỐI không nối mass GND; jumper Relay 2 đặt vị trí H.",
        [],
        cam([385.0, -145.0, 225.0], [185.0, 82.0, 18.0], 275.0),
        closeup_cam([224.0, 56.0, 18.0], [58.0, -76.0, 58.0], 98.0),
        [224.0, 56.0, 18.0],
        {"min": [130.0, 12.0, 0.0], "max": [256.0, 118.0, 38.0]},
        wire_groups=["audio"],
        wiring_card={
            "group_title": "NHÓM 3: RELAY 2, PAM8403 & LOA",
            "color": (126, 34, 206),
            "wires": [
                "W19-W21 (6.3 cm): J9 (DC+/DC-/IN D7) -> Relay 2 đỏ",
                "W22-W23 (18.7 cm): J10 (+5V / AMP_5V) -> Relay 2 COM / NO",
                "W24-W27 (13-16 cm): J11 (5V) & J12 (Audio D3) -> PAM8403",
                "W28-W29 (4.0 cm): PAM8403 L_OUT+/- -> Loa 28 mm (BTL)",
            ],
            "note": "Tụ C6 100 nF + C9 100 uF (J11) và mạch lọc RC C4/R5/R6/C5 (J12) đã hàn trên PCB.",
        },
    ),
    step_def(
        61, 7,
        "Đi dây Nhóm 4: 2x Đèn LED 5 mm Phòng khách (J4) & Phòng ngủ (J5)",
        "Luồn 2 cặp dây LED (W06-W07 dài ~21 cm về J4; W08-W09 dài ~27.5 cm về J5) qua lỗ đi dây trên P05/P06 xuống PCB Hub.",
        "Chú ý đúng chân dài Anode (+) và chân ngắn Cathode (-): LED phòng ngủ đấu Active-LOW an toàn boot qua R2 220 Ohm trên PCB.",
        [],
        CAM_ISO_MAIN,
        closeup_cam([200.0, 245.0, 126.0], [70.0, -82.0, 52.0], 102.0),
        [200.0, 245.0, 126.0],
        {"min": [120.0, 115.0, 18.0], "max": [220.0, 272.0, 140.0]},
        wire_groups=["lights_led"],
        wiring_card={
            "group_title": "NHÓM 4: 2x ĐÈN LED 5 MM (D0 & D4)",
            "color": (180, 83, 9),
            "wires": [
                "W06-W07 (21.2 cm): J4 (LED_LR_D0) -> LED Phòng khách (+/-)",
                "W08-W09 (27.5 cm): J5 (LED_BR_D4) -> LED Phòng ngủ (+/-)",
            ],
            "note": "Điện trở R1/R2 220 Ohm và R7 10k kéo lên GPIO2 (D4) đã hàn sẵn trên PCB Hub.",
        },
    ),
    step_def(
        62, 7,
        "Đi dây Nhóm 5: Còi báo động 5V TMB12A05 (J6 · D8)",
        "Luồn cặp dây còi W17 (Đỏ +5V) và W18 (Cam chân âm Q1 S8050, dài ~25.8 cm) từ sau trụ P05 xuống cổng J6 trên PCB Hub.",
        "Còi có dấu (+) ở mặt trên nối về J6.1 (+5V); chân (-) nối J6.2 lái qua transistor Q1 S8050 + diode D2 1N4007 trên PCB.",
        [],
        CAM_ISO_MAIN,
        closeup_cam([200.0, 195.0, 126.0], [66.0, -82.0, 48.0], 92.0),
        [200.0, 195.0, 126.0],
        {"min": [125.0, 115.0, 18.0], "max": [218.0, 212.0, 140.0]},
        wire_groups=["lights_buzzer"],
        wiring_card={
            "group_title": "NHÓM 5: CÒI BÁO ĐỘNG 5V (D8)",
            "color": (234, 88, 12),
            "wires": [
                "W17 (Đỏ · 25.4 cm): J6.1 (+5V) -> Còi TMB12A05 (+)",
                "W18 (Cam · 25.8 cm): J6.2 (Q1 Collector) -> Còi (-)",
            ],
            "note": "R9 10k pull-down giữ GPIO15 (D8) yên lặng khi khởi động; tự tắt sau 30s ngoại tuyến.",
        },
    ),
    step_def(
        63, 7,
        "Đi dây Nhóm 6: Cảm biến tường DHT11 (J13) & KY-037 (J15)",
        "Cắm bó 3 dây DHT11 (W30-W32 ~20 cm về J13) và bó 3 dây KY-037 (W38-W40 ~11.8 cm về J15, bỏ trống chân AO).",
        "AN TOÀN 3.3V: Cả DHT11 và KY-037 đều lấy nguồn +3.3V trực tiếp từ J13/J15 (tuyệt đối không nối 5V để bảo vệ GPIO14).",
        [],
        CAM_ISO_MAIN,
        closeup_cam([182.0, 215.0, 62.0], [68.0, -86.0, 60.0], 118.0),
        [182.0, 215.0, 62.0],
        {"min": [125.0, 115.0, 16.0], "max": [216.0, 304.0, 115.0]},
        wire_groups=["sensors_wall"],
        wiring_card={
            "group_title": "NHÓM 6: DHT11 (D2) & KY-037 (D5)",
            "color": (190, 24, 93),
            "wires": [
                "W30-W32 (19-20 cm): J13 (+3.3V/DATA/GND) -> DHT11",
                "W38-W40 (11-12 cm): J15 (+3.3V/GND/DO) -> KY-037",
            ],
            "note": "KY-037 chỉ dùng chân DO phát hiện tiếng vỗ tay/tiếng động lớn (debounce >= 400 ms).",
        },
    ),
    step_def(
        64, 7,
        "Đi dây Nhóm 7: Độ ẩm đất LM393 + YL-69 (J14) & tổng kiểm 40 dây",
        "Cắm 3 dây LM393 (W33-W35 ~26.4 cm về J14, lấy chân AO) và 2 dây đầu dò YL-69 (W36-W37 ~13.8 cm). Đối chiếu toàn bộ 40/40 dây <= 30 cm.",
        "AN TOÀN ADC0: LM393 bắt buộc cấp +3.3V từ J14.1, bỏ trống DO; toàn bộ bảng 40 dây xem tại docs/HARDWARE_BUILD_GUIDE.md và /wokwi.",
        [],
        CAM_ISO_MAIN,
        closeup_cam([315.0, 130.0, 32.0], [76.0, -86.0, 64.0], 122.0),
        [315.0, 130.0, 32.0],
        {"min": [130.0, 75.0, 10.0], "max": [375.0, 170.0, 68.0]},
        wire_groups=["sensors_soil"],
        wiring_card={
            "group_title": "NHÓM 7: LM393 + YL-69 (A0) & TỔNG 40 DÂY",
            "color": (5, 150, 105),
            "wires": [
                "W33-W35 (26.4 cm): J14 (+3.3V/GND/AO) -> LM393",
                "W36-W37 (13.8 cm): LM393 (2-pin) -> Đầu dò YL-69",
                "Kiểm tra cuối: 40/40 dây <= 30 cm (3.84 - 27.48 cm)",
            ],
            "note": "Tài liệu chuẩn: docs/HARDWARE_BUILD_GUIDE.md · docs/phan_cung/WIRING_TABLE.md · /wokwi.",
        },
    ),
]


def load_font(size: int, bold: bool = False, semi: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else (FONT_SEMI if semi else FONT_REG)
    if pathlib.Path(path).exists():
        return ImageFont.truetype(path, size)
    return ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", size)


def assert_safe_out_dir(out_dir: pathlib.Path) -> None:
    resolved = out_dir.resolve()
    for bad in FORBIDDEN_OUT_DIRS:
        if resolved == bad or bad in resolved.parents:
            raise RuntimeError(f"BLOCKED: Refusing to write into protected path: {resolved}")
    if resolved.name in ("HUONG_DAN_LAP_MO_HINH_3D", "HUONG_DAN_LAP_MO_HINH_3D_v5"):
        raise RuntimeError(f"BLOCKED: Refusing to touch v4/v5 output folder: {resolved}")


def audit_ssot(out_dir: pathlib.Path) -> dict[str, Any]:
    """Gate G0: Verify 51 types / 83 instances / 16 plates, step density, Door+Servo count, and safe path."""
    errors: list[str] = []

    try:
        assert_safe_out_dir(out_dir)
    except RuntimeError as exc:
        errors.append(str(exc))

    if not DESKTOP_README.exists():
        errors.append(f"Missing Desktop README SSOT: {DESKTOP_README}")
        return {"passed": False, "errors": errors}

    readme_txt = DESKTOP_README.read_text(encoding="utf-8")
    plate_rows = re.findall(
        r"^\|\s*`(\d{2})`\s*\|\s*`(\d{2}_PLATE\d{2}_[^`]+\.3mf)`\s*\|\s*`[\d.]+`\s*\|\s*`[^`]+`\s*\|\s*`(\d+)`\s*\|",
        readme_txt,
        flags=re.MULTILINE,
    )
    if len(plate_rows) != 16:
        errors.append(f"Desktop README plate rows expected 16, parsed {len(plate_rows)}")

    readme_total = sum(int(r[2]) for r in plate_rows)
    if readme_total != 83:
        errors.append(f"Desktop README sum(SL) expected 83, got {readme_total}")

    plates_manifest = json.loads((META_DIR / "plates_manifest.json").read_text(encoding="utf-8"))
    plates = plates_manifest["plates"]
    if len(plates) != 16:
        errors.append(f"plates_manifest plate count expected 16, got {len(plates)}")

    part_plate_map: dict[str, list[tuple[int, str]]] = {}
    plate_part_qty: dict[str, int] = {}
    for idx, pl in enumerate(plates, 1):
        pc = int(pl["part_count"])
        if idx <= len(plate_rows) and pc != int(plate_rows[idx - 1][2]):
            errors.append(f"PLATE{idx:02d} count mismatch: manifest={pc} vs Desktop README={plate_rows[idx - 1][2]}")
        for it in pl["items"]:
            pid = it["part_id"]
            plate_part_qty[pid] = plate_part_qty.get(pid, 0) + 1
            part_plate_map.setdefault(pid, []).append((idx, pl["plate_id"]))

    if len(plate_part_qty) != 51 or sum(plate_part_qty.values()) != 83:
        errors.append(f"plates_manifest totals mismatch: {len(plate_part_qty)} types / {sum(plate_part_qty.values())} instances")

    skip = {"fit_table", "assembly_report", "plates_manifest", "slice_report", "user_like_test_report", "strength_report"}
    metas: dict[str, dict[str, Any]] = {}
    for p in sorted(META_DIR.glob("*.json")):
        if p.stem in skip:
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if "part_id" in d and "kind" in d:
            metas[d["part_id"]] = d

    stl_ids = sorted(p.stem for p in PARTS_DIR.glob("*.stl"))
    if len(metas) != 51 or len(stl_ids) != 51:
        errors.append(f"meta/stl count mismatch: metas={len(metas)}, stls={len(stl_ids)}")

    for pid, pq in plate_part_qty.items():
        if pid not in metas:
            errors.append(f"Missing build_meta for {pid}")
        elif int(metas[pid]["qty"]) != pq:
            errors.append(f"Qty mismatch for {pid}: meta={metas[pid]['qty']} vs plates={pq}")
        if pid not in stl_ids:
            errors.append(f"Missing STL file for {pid}")
        if pid not in PART_SHORT_VI:
            errors.append(f"Missing Vietnamese short label for {pid}")

    # v5 density & step coverage rules
    if not (45 <= len(STEPS) <= 70):
        errors.append(f"v5 step count {len(STEPS)} outside required 45-70 range")

    door_steps = [st for st in STEPS if st["chapter"] == 6]
    if not (10 <= len(door_steps) <= 15):
        errors.append(f"Door+Servo chapter step count {len(door_steps)} outside required 10-15 range")

    expected_keys: set[str] = {f"{pid}#{i}" for pid, qty in plate_part_qty.items() for i in range(qty)}
    seen_keys: list[str] = []
    introduced_keys: set[str] = set()
    introduced_mods: set[str] = set()
    max_parts_step = 0
    for idx_s, st in enumerate(STEPS, 1):
        if st["step"] != idx_s:
            errors.append(f"Step numbering discontinuity at index {idx_s}: got {st['step']}")
        nk = st["new_keys"]
        nm = st["new_modules"]
        max_parts_step = max(max_parts_step, len(nk))
        if len(nk) > 3:
            errors.append(f"Step {st['step']} exceeds 3 printed parts ({len(nk)})")
        if "closeup_camera" not in st or "locator_box_mm" not in st:
            errors.append(f"Step {st['step']} missing mandatory closeup_camera or locator_box_mm")
        avail_keys = introduced_keys | set(nk)
        avail_mods = introduced_mods | set(nm)
        for evk in st["extra_visible_keys"]:
            base_k = evk.split(":")[0]
            if base_k not in avail_keys:
                errors.append(f"Step {st['step']} references unintroduced extra_visible_key: {evk}")
        for spk in st["subassembly_prev_keys"]:
            base_k = spk.split(":")[0]
            if base_k not in avail_keys:
                errors.append(f"Step {st['step']} references unintroduced subassembly_prev_key: {spk}")
        for ovk in st["render_new_keys_override"] or []:
            base_k = ovk.split(":")[0]
            if base_k not in avail_keys:
                errors.append(f"Step {st['step']} references unintroduced render_new_keys_override: {ovk}")
        for bk in st["before_offsets_mm"]:
            base_k = bk.split(":")[0]
            if base_k not in avail_keys and bk not in avail_mods:
                errors.append(f"Step {st['step']} before_offsets_mm references unintroduced part/module: {bk}")
        seen_keys.extend(nk)
        introduced_keys.update(nk)
        introduced_mods.update(nm)

    seen_set = set(seen_keys)
    if len(seen_keys) != 83 or len(seen_set) != 83:
        errors.append(f"Step breakdown total keys={len(seen_keys)}, unique={len(seen_set)} (expected 83)")
    missing_in_steps = sorted(expected_keys - seen_set)
    extra_in_steps = sorted(seen_set - expected_keys)
    if missing_in_steps:
        errors.append(f"Missing instances in steps: {missing_in_steps}")
    if extra_in_steps:
        errors.append(f"Unknown instances in steps: {extra_in_steps}")

    # Verify Desktop vs repo .3mf MD5 integrity (read-only)
    md5_mismatches = []
    for f in sorted(DESKTOP_KIT_DIR.glob("PLATE*.3mf")):
        rf = PLATES_DIR / f.name
        if not rf.exists() or hashlib.md5(f.read_bytes()).hexdigest() != hashlib.md5(rf.read_bytes()).hexdigest():
            md5_mismatches.append(f.name)
    if md5_mismatches:
        errors.append(f"Desktop vs repo .3mf MD5 mismatch: {md5_mismatches}")

    def sort_key(pid: str) -> tuple[int, str]:
        return (0 if pid.startswith("P") else 1, pid)

    inventory: list[dict[str, Any]] = []
    part_plate_lookup: dict[str, str] = {}
    for pid in sorted(plate_part_qty.keys(), key=sort_key):
        pl_counts: dict[int, int] = {}
        for pl_num, _pl_id in part_plate_map[pid]:
            pl_counts[pl_num] = pl_counts.get(pl_num, 0) + 1
        plate_tags = [f"{n:02d}(x{c})" if c > 1 else f"{n:02d}" for n, c in sorted(pl_counts.items())]
        short_id, vi_short = PART_SHORT_VI[pid]
        p_str = "Bàn " + ", ".join(plate_tags)
        part_plate_lookup[pid] = p_str
        inventory.append({
            "part_id": pid,
            "short_id": short_id,
            "vi_short": vi_short,
            "kind": metas[pid]["kind"],
            "qty": plate_part_qty[pid],
            "plates_str": p_str,
            "plate_nums": sorted(pl_counts.keys()),
        })

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "unique_types": len(plate_part_qty),
        "total_instances": sum(plate_part_qty.values()),
        "plate_count": len(plates),
        "readme_total": readme_total,
        "step_count": len(STEPS),
        "door_step_count": len(door_steps),
        "max_parts_per_step": max_parts_step,
        "total_pages": 1 + 3 + len(CHAPTERS) + len(STEPS) + 1,
        "inventory": inventory,
        "part_plate_lookup": part_plate_lookup,
    }


def build_render_spec(audit: dict[str, Any]) -> dict[str, Any]:
    """Generate the exact Blender 5.2 render job list for all 76 v5 pages."""
    all_83_keys = [f"{it['part_id']}#{i}" for it in audit["inventory"] for i in range(it["qty"])]
    all_modules = [
        "HW_PCB", "HW_NODEMCU", "HW_RELAY1", "HW_RELAY2", "HW_PAM8403",
        "HW_SPEAKER", "HW_DC_JACK", "HW_SG90", "HW_SG90_HORN", "HW_BUZZER",
        "HW_LED_LR", "HW_LED_BR", "HW_DHT11", "HW_KY037", "HW_LM393",
        "HW_SOIL_PROBE", "HW_PUMP",
    ]

    jobs: list[dict[str, Any]] = [
        {
            "job_id": "cover_hero",
            "style": "hero",
            "width": 1680,
            "height": 1080,
            "samples": 20,
            "prev_keys": all_83_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_MAIN,
        },
        {
            "job_id": "final_front_right",
            "style": "hero",
            "width": 1060,
            "height": 880,
            "samples": 18,
            "prev_keys": all_83_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_MAIN,
        },
        {
            "job_id": "final_front_left",
            "style": "hero",
            "width": 1060,
            "height": 880,
            "samples": 18,
            "prev_keys": all_83_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_FRONT_LEFT,
        },
    ]

    # Precompute cumulative state at end of each chapter for chapter divider hero visuals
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
        3: CAM_TECH_BAY,
        4: CAM_WALL_MID,
        5: CAM_GARDEN,
        6: CAM_DOOR_FRONT_ISO,
        7: CAM_ISO_MAIN,
    }
    for ch in CHAPTERS:
        cid = ch["id"]
        jobs.append({
            "job_id": f"ch_{cid:02d}_hero",
            "style": "step",
            "width": 1180,
            "height": 880,
            "samples": 16,
            "prev_keys": ch_end_keys[cid],
            "new_keys": ch_new_keys[cid],
            "prev_modules": ch_end_mods[cid],
            "new_modules": ch_new_mods[cid],
            "show_wires": cid == 7,
            "camera": ch_cams[cid],
        })

    # Per-step render jobs
    cum_keys: list[str] = []
    cum_mods: list[str] = []
    for st in STEPS:
        sn = st["step"]
        nk = list(st["new_keys"])
        nm = list(st["new_modules"])

        # Allow precise LeafA/LeafB & workbench sub-assembly rendering while preserving exact 83/83 accounting
        r_prev_full = [k for k in cum_keys if k not in st["render_prev_keys_drop"]] + list(st["extra_visible_keys"])
        r_new = list(st["render_new_keys_override"]) if st["render_new_keys_override"] is not None else list(nk)
        if st["subassembly_only"]:
            r_prev_view = list(st["subassembly_prev_keys"])
            r_mods_prev: list[str] = []
        else:
            r_prev_view = r_prev_full
            r_mods_prev = list(cum_mods)

        mw, mh = st["main_size"] if st["main_size"] else (1240, 940)

        # 1) Main step render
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
            "callout_anchor_mm": st["callout_anchor_mm"],
        }
        if st["group_transform"]:
            main_job["group_transform"] = st["group_transform"]
        if st["workbench_plane"]:
            main_job["workbench_plane"] = st["workbench_plane"]
        jobs.append(main_job)

        # 2) Mandatory 2x-3x close-up inset render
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

        # 3) Mandatory overview thumbnail render with red locator box (always full house context)
        overview_job: dict[str, Any] = {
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
        }
        jobs.append(overview_job)

        # 4) Exploded BEFORE render for every tenon / dovetail / snap / hinge joint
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

        # 5) Special multi-view renders for Door+Servo Chapter Steps 52 & 53
        if st["special_layout"] == "door_section_views":
            # Real vertical planar cross-section cut at Y = 201.5 keeping Y <= 201.5 (viewed from interior +Y -> -Y)
            # Keeps P05 frame and P08 door (Y=192..195) solidly visible behind the 45-deg hatched section plane!
            jobs.append({
                "job_id": "step_52_section",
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
                "hide_keys": [
                    "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
                    "P06_WALL_MID#0", "SUP01_CORNER_CLIP_WALL#0", "SUP01B_T_CLIP_WALL#0",
                    "SUP17_LED5MM_RETAINING_COLLAR#0", "SUP17_LED5MM_RETAINING_COLLAR#1",
                    "SUP12_DHT11_SNAP_CRADLE#0", "HW_LED_LR", "HW_LED_BR", "HW_DHT11",
                ],
                "section_clip": {
                    "axis": "Y",
                    "coord_mm": 201.5,
                    "keep": "neg",
                    "exclude_objs": ["HW_SG90_Spline", "HW_SG90_Horn"],
                },
                "camera": CAM_DOOR_SECTION_FRONT,
                "centerlines_3d": [
                    {
                        "start_mm": [77.0, 201.5, -5.0],
                        "end_mm": [77.0, 201.5, 134.0],
                        "color": "red",
                        "label": "Trục đồng tâm X=77.0, Y=201.5",
                    }
                ],
                "labels_3d": [
                    {"xyz_mm": [71.5, 201.5, 124.0], "text": "SG90 (thân lật ngược)", "color": "blue"},
                    {"xyz_mm": [89.0, 201.5, 114.5], "text": "SUP11 khóa tai", "color": "orange"},
                    {"xyz_mm": [56.0, 201.5, 110.0], "text": "Kệ P07 (Z=108.5..111.5)", "color": "blue"},
                    {"xyz_mm": [88.0, 201.5, 100.1], "text": "Tay đòn + SUP10B", "color": "emerald"},
                    {"xyz_mm": [77.0, 201.5, 78.0], "text": "SUP10 trên (Z=78)", "color": "orange"},
                    {"xyz_mm": [112.0, 195.0, 54.0], "text": "Cánh cửa P08", "color": "blue"},
                    {"xyz_mm": [56.0, 195.0, 48.0], "text": "Khung cửa P05", "color": "navy"},
                    {"xyz_mm": [77.0, 201.5, 18.0], "text": "SUP10 dưới (Z=18)", "color": "orange"},
                ],
            })
            # Underside isometric view showing both integral travel-stop lugs (-2 deg and +92 deg) on P07
            jobs.append({
                "job_id": "step_52_stops",
                "style": "step",
                "width": 860,
                "height": 580,
                "samples": 16,
                "prev_keys": r_prev_full,
                "new_keys": ["P07_SERVO_SHELF#0", "SUP10B_DOOR_HORN_COUPLER#0"],
                "prev_modules": list(cum_mods),
                "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                "hide_keys": ["P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0"],
                "camera": cam([135.0, 255.0, 74.0], [80.0, 203.5, 102.5], 62.0),
                "labels_3d": [
                    {"xyz_mm": [91.0, 196.5, 104.5], "text": "Cữ đóng -2° (P07)", "color": "red"},
                    {"xyz_mm": [72.3, 214.0, 101.0], "text": "Cữ mở +92° (Ø3 mm)", "color": "red"},
                    {"xyz_mm": [85.0, 201.5, 99.5], "text": "Rãnh U SUP10B (4.9 mm)", "color": "emerald"},
                ],
            })
            # Dedicated side close-up profile along X clearly showing -2 deg stop lug & +92 deg stop pin under P07
            jobs.append({
                "job_id": "step_52_side_stops",
                "style": "step",
                "width": 480,
                "height": 380,
                "samples": 16,
                "prev_keys": r_prev_full,
                "new_keys": ["P07_SERVO_SHELF#0", "SUP10B_DOOR_HORN_COUPLER#0", "P08_DOOR_LEAF#0"],
                "prev_modules": list(cum_mods),
                "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                "hide_keys": [
                    "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
                    "P04_WALL_RIGHT#0", "P06_WALL_MID#0",
                    "P05_WALL_FRONT_piece2of3#0", "P05_WALL_FRONT_piece3of3#0",
                    "SUP01_CORNER_CLIP_WALL#1", "SUP01B_T_CLIP_WALL#0",
                    "SUP03_SEAM_U_CLIP#2", "SUP03_SEAM_U_CLIP#3",
                    "SUP17_LED5MM_RETAINING_COLLAR#0", "SUP17_LED5MM_RETAINING_COLLAR#1",
                    "SUP12_DHT11_SNAP_CRADLE#0", "SUP13_KY037_SNAP_CRADLE#0", "SUP18_BUZZER_SNAP_COLLAR#0",
                    "HW_LED_LR", "HW_LED_BR", "HW_DHT11", "HW_KY037", "HW_BUZZER",
                ],
                "camera": CAM_DOOR_SIDE_STOPS,
                "labels_3d": [
                    {"xyz_mm": [91.0, 196.5, 105.5], "text": "Cữ đóng -2°", "color": "red"},
                    {"xyz_mm": [90.5, 198.3, 102.0], "text": "Trụ SUP10B", "color": "orange"},
                    {"xyz_mm": [72.3, 214.0, 102.0], "text": "Cữ mở +92°", "color": "red"},
                    {"xyz_mm": [82.0, 201.5, 99.5], "text": "Tay đòn 0°", "color": "emerald"},
                ],
            })

        if st["special_layout"] == "door_open_closed":
            door_hi = ["P08_DOOR_LEAF#0", "SUP10B_DOOR_HORN_COUPLER#0"]
            hide_back = [
                "P02_WALL_BACK_piece1of3#0", "P02_WALL_BACK_piece2of3#0", "P02_WALL_BACK_piece3of3#0",
                "P06_WALL_MID#0", "SUP01_CORNER_CLIP_WALL#0", "SUP01_CORNER_CLIP_WALL#1",
                "SUP01B_T_CLIP_WALL#0", "SUP03_SEAM_U_CLIP#0", "SUP03_SEAM_U_CLIP#1",
                "SUP17_LED5MM_RETAINING_COLLAR#0", "SUP17_LED5MM_RETAINING_COLLAR#1",
                "SUP12_DHT11_SNAP_CRADLE#0", "HW_LED_LR", "HW_LED_BR", "HW_DHT11",
            ]
            for tag, ang in [("closed0", 0.0), ("open90", 90.0)]:
                jobs.append({
                    "job_id": f"step_53_{tag}",
                    "style": "step",
                    "width": 840,
                    "height": 640,
                    "samples": 16,
                    "prev_keys": r_prev_full,
                    "new_keys": door_hi,
                    "prev_modules": list(cum_mods),
                    "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                    "hide_keys": hide_back,
                    "door_angle_deg": ang,
                    "camera": cam([230.0, 375.0, 195.0], [96.0, 215.0, 66.0], 210.0),
                })
                jobs.append({
                    "job_id": f"step_53_top_{tag}",
                    "style": "step",
                    "width": 540,
                    "height": 420,
                    "samples": 14,
                    "prev_keys": r_prev_full,
                    "new_keys": door_hi,
                    "prev_modules": list(cum_mods),
                    "new_modules": ["HW_SG90", "HW_SG90_HORN"],
                    "door_angle_deg": ang,
                    "camera": cam([104.0, 224.0, 340.0], [104.0, 224.0, 60.0], 135.0),
                })

        cum_keys.extend(nk)
        cum_mods.extend(nm)

    return {"render_jobs": jobs}


def run_blender(
    spec_path: pathlib.Path,
    cache_dir: pathlib.Path,
    mode: str,
    shard: str = "",
    skip_existing: bool = False,
    only_jobs: str = "",
) -> None:
    if not BLENDER_EXE.exists():
        raise FileNotFoundError(f"Blender 5.2 not found: {BLENDER_EXE}")
    cmd = [
        str(BLENDER_EXE),
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(BLENDER_SCRIPT),
        "--",
        "--spec-json",
        str(spec_path),
        "--cache-dir",
        str(cache_dir),
        "--mode",
        mode,
    ]
    if shard:
        cmd.extend(["--shard", shard])
    if skip_existing:
        cmd.append("--skip-existing")
    if only_jobs:
        cmd.extend(["--only-jobs", only_jobs])
    print(f"[BLENDER] Running mode={mode} shard={shard or 'all'} skip={skip_existing} ...", flush=True)
    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Blender mode={mode} shard={shard} failed with exit code {proc.returncode}")


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    color: tuple[int, int, int] = C_RED,
    width: int = 7,
    head_len: int = 24,
    head_w: int = 18,
) -> None:
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 10.0:
        return
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux

    sx1 = x1 - ux * (head_len * 0.72)
    sy1 = y1 - uy * (head_len * 0.72)
    tri = [
        (x1, y1),
        (x1 - ux * head_len + px * (head_w / 2.0), y1 - uy * head_len + py * (head_w / 2.0)),
        (x1 - ux * head_len - px * (head_w / 2.0), y1 - uy * head_len - py * (head_w / 2.0)),
    ]
    draw.line([(x0, y0), (sx1, sy1)], fill=C_WHITE, width=width + 5)
    tri_halo = [
        (x1 + ux * 2.5, y1 + uy * 2.5),
        (x1 - ux * (head_len + 2.5) + px * (head_w / 2.0 + 3.5), y1 - uy * (head_len + 2.5) + py * (head_w / 2.0 + 3.5)),
        (x1 - ux * (head_len + 2.5) - px * (head_w / 2.0 + 3.5), y1 - uy * (head_len + 2.5) - py * (head_w / 2.0 + 3.5)),
    ]
    draw.polygon(tri_halo, fill=C_WHITE)
    draw.line([(x0, y0), (sx1, sy1)], fill=color, width=width)
    draw.polygon(tri, fill=color)


def draw_label_pill(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    color_key: str = "blue",
    font_size: int = 17,
    bounds: tuple[int, int, int, int] | None = None,
) -> None:
    cmap = {
        "blue": (C_BLUE, C_WHITE),
        "orange": (C_ORANGE, C_WHITE),
        "red": (C_RED, C_WHITE),
        "emerald": (C_EMERALD, C_WHITE),
        "navy": (C_NAVY, C_WHITE),
    }
    fill, fg = cmap.get(color_key, (C_NAVY, C_WHITE))
    f = load_font(font_size, bold=True)
    bb = draw.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pw, ph = tw + 16, th + 10
    x0 = cx - pw / 2.0
    y0 = cy - ph / 2.0
    if bounds is not None:
        bx0, by0, bx1, by1 = bounds
        x0 = max(bx0 + 4, min(bx1 - pw - 4, x0))
        y0 = max(by0 + 4, min(by1 - ph - 4, y0))
    draw.rounded_rectangle([x0 - 2, y0 - 2, x0 + pw + 2, y0 + ph + 2], radius=10, fill=C_WHITE)
    draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=8, fill=fill)
    draw.text((x0 + 8, y0 + 3), text, fill=fg, font=f)


def draw_turn_model_icon(draw: ImageDraw.ImageDraw, x0: int, y0: int, label: str) -> None:
    """Draw a crisp LEGO-style rotate/turn-model badge with double curved arrows."""
    f = load_font(17, bold=True)
    tw = draw.textbbox((0, 0), label, font=f)[2]
    bw = max(210, 68 + tw + 18)
    bh = 58
    draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=14, fill=C_AMBER_BG, outline=C_ORANGE, width=3)
    cx, cy, r = x0 + 30, y0 + bh // 2, 17
    # Top and bottom semicircular arcs
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=205, end=345, fill=C_ORANGE, width=4)
    draw.arc([cx - r, cy - r, cx + r, cy + r], start=25, end=165, fill=C_ORANGE, width=4)
    # Arrowheads on arcs
    draw.polygon([(cx + r + 1, cy - 3), (cx + r - 9, cy - 11), (cx + r - 3, cy - 15)], fill=C_ORANGE)
    draw.polygon([(cx - r - 1, cy + 3), (cx - r + 9, cy + 11), (cx - r + 3, cy + 15)], fill=C_ORANGE)
    draw.text((x0 + 58, y0 + 17), label, fill=C_NAVY, font=f)


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textbbox((0, 0), cand, font=font)[2] <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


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


def draw_label_pills_non_overlapping(
    draw: ImageDraw.ImageDraw,
    items: list[dict[str, Any]],
    font_size: int = 16,
    bounds: tuple[int, int, int, int] | None = None,
    with_leader: bool = False,
) -> None:
    """Draw multiple label pills with automatic vertical collision avoidance and optional leader lines."""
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
        fill, fg = cmap.get(it.get("color", "blue"), (C_NAVY, C_WHITE))
        ax, ay = float(it["ax"]), float(it["ay"])
        tx = float(it.get("tx", ax))
        ty = float(it.get("ty", ay))
        bb = draw.textbbox((0, 0), text, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pw, ph = tw + 14, th + 8
        x0 = tx - pw / 2.0
        y0 = ty - ph / 2.0
        if bounds is not None:
            bx0, by0, bx1, by1 = bounds
            x0 = max(bx0 + 4, min(bx1 - pw - 4, x0))
            y0 = max(by0 + 4, min(by1 - ph - 4, y0))

        # Nudge vertically if overlapping an already-placed pill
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
        draw.rounded_rectangle([x0, y0, x1, y1], radius=7, fill=fill)
        draw.text((x0 + 7, y0 + 2), text, fill=fg, font=f)


def paste_circle_closeup(
    canvas_img: Image.Image,
    src_path: pathlib.Path,
    cx: int,
    cy: int,
    radius: int,
    proj: dict[str, Any],
    border_col: tuple[int, int, int] = C_BLUE,
) -> None:
    """Paste a zoomed 2x-3x close-up render clipped inside a crisp LEGO circle callout."""
    diam = radius * 2
    im = Image.open(src_path).convert("RGBA")
    scale = max(diam / im.width, diam / im.height)
    nw = int(round(im.width * scale))
    nh = int(round(im.height * scale))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)

    # Center-crop to square
    left = (nw - diam) // 2
    top = (nh - diam) // 2
    cropped = resized.crop((left, top, left + diam, top + diam))

    # Composite onto clean white circle background
    disc = Image.new("RGBA", (diam, diam), (255, 255, 255, 255))
    disc.alpha_composite(cropped)

    # Draw projected 2D arrows & matching labels onto disc
    dd = ImageDraw.Draw(disc)
    arr_cmap = {"red": C_RED, "blue": C_BLUE, "emerald": C_EMERALD, "orange": C_ORANGE}
    for arr in proj.get("arrows", []):
        ax0 = arr["x0"] * scale - left
        ay0 = arr["y0"] * scale - top
        ax1 = arr["x1"] * scale - left
        ay1 = arr["y1"] * scale - top
        draw_arrow(dd, ax0, ay0, ax1, ay1, color=arr_cmap.get(arr.get("color", "red"), C_RED), width=6, head_len=20, head_w=15)

    lbl_items = [
        {
            "ax": lb["x"] * scale - left,
            "ay": lb["y"] * scale - top,
            "tx": lb["x"] * scale - left + lb.get("dx", 0.0),
            "ty": lb["y"] * scale - top + lb.get("dy", 0.0),
            "text": lb["text"],
            "color": lb.get("color", "blue"),
        }
        for lb in proj.get("labels", [])
    ]
    draw_label_pills_non_overlapping(dd, lbl_items, font_size=15, bounds=(22, 22, diam - 22, diam - 22), with_leader=False)

    mask = Image.new("L", (diam, diam), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([0, 0, diam - 1, diam - 1], fill=255)

    canvas_img.paste(disc, (cx - radius, cy - radius), mask)
    cd = ImageDraw.Draw(canvas_img)
    cd.ellipse([cx - radius - 4, cy - radius - 4, cx + radius + 4, cy + radius + 4], outline=C_WHITE, width=6)
    cd.ellipse([cx - radius - 1, cy - radius - 1, cx + radius + 1, cy + radius + 1], outline=border_col, width=5)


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


def draw_footer(draw: ImageDraw.ImageDraw, page_num: int, total_pages: int, left_text: str) -> None:
    f_foot = load_font(21, semi=True)
    f_pg = load_font(25, bold=True)
    draw.line([(42, PAGE_H - 64), (PAGE_W - 42, PAGE_H - 64)], fill=C_BORDER, width=2)
    draw.text((48, PAGE_H - 49), left_text, fill=C_MUTED, font=f_foot)
    pg_str = f"Trang {page_num:02d} / {total_pages:02d}"
    bb = draw.textbbox((0, 0), pg_str, font=f_pg)
    draw.text((PAGE_W - 48 - (bb[2] - bb[0]), PAGE_H - 52), pg_str, fill=C_NAVY, font=f_pg)


def compose_cover_page(cache_dir: pathlib.Path, total_pages: int) -> Image.Image:
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([42, 36, PAGE_W - 42, 275], radius=26, fill=C_NAVY)
    draw.rectangle([42, 258, PAGE_W - 42, 275], fill=C_ORANGE)

    draw.text((84, 58), "SMART HOME VOICE AI · BỘ IN 3D KHỚP MỘNG TỰ KHÓA (v6 CHI TIẾT KIỂU LEGO)", fill=(147, 197, 253), font=load_font(25, bold=True))
    draw.text((84, 106), "HƯỚNG DẪN LẮP MÔ HÌNH NHÀ THÔNG MINH KHỚP MỘNG (v6)", fill=C_WHITE, font=load_font(52, bold=True))
    draw.text((84, 190), "64 bước thao tác đơn · Phóng cận cảnh 2.5x từng mối ghép · 13 bước chuyên sâu Cửa chính & Servo SG90", fill=(226, 232, 240), font=load_font(26, semi=True))

    draw.rounded_rectangle([PAGE_W - 245, 74, PAGE_W - 84, 178], radius=20, fill=C_ORANGE)
    f_v = load_font(52, bold=True)
    bb = draw.textbbox((0, 0), "v6", font=f_v)
    draw.text((PAGE_W - 245 + (161 - (bb[2] - bb[0])) // 2, 92), "v6", fill=C_WHITE, font=f_v)

    draw.rounded_rectangle([42, 302, PAGE_W - 42, 1372], radius=28, fill=C_WHITE, outline=C_BORDER, width=3)
    hero_png = cache_dir / "renders" / "cover_hero.png"
    paste_fit(img, hero_png, (70, 318, PAGE_W - 70, 1358), pad=10)

    specs = [
        ("16 BÀN IN · 0% SUPPORT", "PLATE01-PLATE16 (IN_LAN_LUOT)", C_BLUE),
        ("51 LOẠI / 83 CHI TIẾT", "Đủ 30 mảnh vỏ + 21 kẹp & ngàm đỡ", C_NAVY),
        ("64 BƯỚC · CHƯƠNG SG90", "Tối đa 3 chi tiết/bước · 13 bước Cửa", C_ORANGE),
        ("14 MÔ-ĐUN + 40 DÂY", "Tách dây theo mô-đun · <= 30 cm", C_EMERALD),
    ]
    card_w = (PAGE_W - 84 - 3 * 24) // 4
    y0, y1 = 1400, 1560
    for idx, (head, desc, col) in enumerate(specs):
        x0 = 42 + idx * (card_w + 24)
        x1 = x0 + card_w
        draw.rounded_rectangle([x0, y0, x1, y1], radius=18, fill=C_WHITE, outline=col, width=3)
        draw.rectangle([x0, y0 + 18, x0 + 12, y1 - 18], fill=col)
        draw.text((x0 + 26, y0 + 24), head, fill=col, font=load_font(28, bold=True))
        draw.text((x0 + 26, y0 + 82), desc, fill=C_SLATE, font=load_font(21, semi=True))

    draw_footer(draw, 1, total_pages, "Nguồn hình học thực: hardware/in 3 d/parts (51 STL) · SSOT: Desktop\\in 3 d\\README.md")
    return img


def compose_inventory_pages(audit: dict[str, Any], cache_dir: pathlib.Path, total_pages: int) -> list[Image.Image]:
    inv = audit["inventory"]
    pages: list[Image.Image] = []
    cols, rows = 6, 3
    per_page = cols * rows
    thumb_dir = cache_dir / "thumbs"

    for p_idx in range(3):
        chunk = inv[p_idx * per_page : (p_idx + 1) * per_page]
        img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle([42, 34, PAGE_W - 42, 132], radius=18, fill=C_NAVY)
        draw.text((74, 52), f"DANH MỤC KIỂM KÊ 83 CHI TIẾT IN 3D (PHẦN {p_idx + 1}/3)", fill=C_WHITE, font=load_font(38, bold=True))
        badge_txt = "SSOT: 51 loại · 83 bản thể · 16 bàn in"
        f_sub = load_font(23, semi=True)
        bb = draw.textbbox((0, 0), badge_txt, font=f_sub)
        bx0 = PAGE_W - 74 - (bb[2] - bb[0]) - 36
        draw.rounded_rectangle([bx0, 56, PAGE_W - 68, 108], radius=14, fill=C_ORANGE)
        draw.text((bx0 + 18, 65), badge_txt, fill=C_WHITE, font=f_sub)

        gx0, gy0 = 42, 154
        gap_x, gap_y = 18, 18
        cw = (PAGE_W - 84 - (cols - 1) * gap_x) // cols
        ch = (PAGE_H - 88 - gy0 - (rows - 1) * gap_y) // rows

        for i, item in enumerate(chunk):
            r, c = i // cols, i % cols
            x0 = gx0 + c * (cw + gap_x)
            y0 = gy0 + r * (ch + gap_y)
            x1, y1 = x0 + cw, y0 + ch
            is_panel = item["kind"] == "panel"
            accent = C_BLUE if is_panel else C_ORANGE
            draw.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=C_WHITE, outline=C_BORDER, width=2)
            draw.rounded_rectangle([x0 + 1, y0 + 1, x1 - 1, y0 + 44], radius=14, fill=C_BLUE_LIGHT if is_panel else C_ORANGE_BG)
            draw.text((x0 + 14, y0 + 8), item["short_id"], fill=C_NAVY, font=load_font(23, bold=True))

            q_txt = f"x{item['qty']}"
            f_qty = load_font(24, bold=True)
            qw = draw.textbbox((0, 0), q_txt, font=f_qty)[2] + 22
            draw.rounded_rectangle([x1 - qw - 10, y0 + 6, x1 - 10, y0 + 40], radius=10, fill=accent)
            draw.text((x1 - qw + 1, y0 + 6), q_txt, fill=C_WHITE, font=f_qty)

            tpath = thumb_dir / f"{item['part_id']}.png"
            if tpath.exists():
                paste_fit(img, tpath, (x0 + 10, y0 + 48, x1 - 10, y1 - 88), pad=4)

            draw.line([(x0 + 12, y1 - 84), (x1 - 12, y1 - 84)], fill=(226, 232, 240), width=1)
            draw.text((x0 + 12, y1 - 76), item["vi_short"], fill=C_SLATE, font=load_font(17, semi=True))
            draw.rounded_rectangle([x0 + 12, y1 - 44, x1 - 12, y1 - 12], radius=8, fill=(241, 245, 249))
            draw.text((x0 + 18, y1 - 40), item["plates_str"], fill=C_NAVY, font=load_font(17, bold=True))

        if p_idx == 2:
            ex0 = gx0 + 3 * (cw + gap_x)
            ey0 = gy0 + 2 * (ch + gap_y)
            ex1 = gx0 + 6 * cw + 5 * gap_x
            ey1 = ey0 + ch
            draw.rounded_rectangle([ex0, ey0, ex1, ey1], radius=18, fill=C_EMERALD_BG, outline=C_EMERALD, width=3)
            draw.text((ex0 + 22, ey0 + 16), "MÔ-ĐUN ĐIỆN TỬ RỜI (KHÔNG TÍNH VÀO 83 CHI TIẾT IN 3D)", fill=C_EMERALD, font=load_font(25, bold=True))
            lines = [
                "• Bo trung tâm: PCB Hub DIY v3.1 (100x80 mm) + NodeMCU ESP8266 v2 Amica",
                "• Khoang KT: Relay 1 xanh (Bơm D6), Relay 2 đỏ (Loa D7), PAM8403, Loa Ø28 mm, DC-022",
                "• Tường & Cửa: 2x LED 5 mm (D0/D4), Còi 5V (D8), DHT11 (D2), KY-037 (D5), Servo SG90 (D1)",
                "• Khu vườn: LM393 (A0), Đầu dò ẩm đất YL-69, Bơm chìm mini 5V (J2) + ống silicon",
                "• Kiểm toán SSOT: Đủ 51/51 loại chi tiết in 3D (83 bản thể) khớp 100% Desktop\\in 3 d\\README.md.",
            ]
            ly = ey0 + 64
            for ln in lines:
                draw.text((ex0 + 22, ly), ln, fill=C_SLATE, font=load_font(19, semi=True))
                ly += 44

        draw_footer(draw, 2 + p_idx, total_pages, "Kiểm kê 83 chi tiết in 3D (v6) · Số bàn khớp PLATE01-PLATE16 và IN_LAN_LUOT\\01-16")
        pages.append(img)
    return pages


def compose_chapter_divider(
    ch: dict[str, Any],
    page_num: int,
    total_pages: int,
    cache_dir: pathlib.Path,
) -> Image.Image:
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)
    col = ch["color"]
    s0, s1 = ch["steps_range"]

    # Left rich info card
    draw.rounded_rectangle([42, 42, 1020, PAGE_H - 86], radius=26, fill=C_WHITE, outline=col, width=4)
    draw.rounded_rectangle([42, 42, 1020, 178], radius=24, fill=col)
    draw.text((80, 74), f"PHẦN {ch['id']} / {len(CHAPTERS)} · BƯỚC {s0:02d} ĐẾN {s1:02d}", fill=C_WHITE, font=load_font(36, bold=True))

    title_lines = wrap_text(draw, ch["title"], load_font(44, bold=True), 880)
    ty = 215
    for ln in title_lines:
        draw.text((80, ty), ln, fill=C_NAVY, font=load_font(44, bold=True))
        ty += 58

    sub_lines = wrap_text(draw, ch["subtitle"], load_font(25, semi=True), 880)
    ty += 18
    for ln in sub_lines:
        draw.text((80, ty), ln, fill=C_SLATE, font=load_font(25, semi=True))
        ty += 38

    # Bullet box
    ty += 28
    draw.rounded_rectangle([72, ty, 988, PAGE_H - 126], radius=18, fill=C_BG, outline=C_BORDER, width=2)
    draw.text((100, ty + 24), "LƯU Ý TRỌNG TÂM TRONG CHƯƠNG NÀY:", fill=col, font=load_font(24, bold=True))
    by = ty + 76
    for b in ch["bullets"]:
        blines = wrap_text(draw, f"• {b}", load_font(23, semi=True), 840)
        for bl in blines:
            draw.text((100, by), bl, fill=C_NAVY, font=load_font(23, semi=True))
            by += 36
        by += 18

    # Right hero preview card
    draw.rounded_rectangle([1048, 42, PAGE_W - 42, PAGE_H - 86], radius=26, fill=C_WHITE, outline=C_BORDER, width=3)
    draw.rounded_rectangle([1072, 66, 1520, 118], radius=12, fill=C_BLUE_LIGHT)
    draw.text((1092, 78), "MỤC TIÊU HOÀN THÀNH CHƯƠNG", fill=C_NAVY, font=load_font(22, bold=True))
    hpath = cache_dir / "renders" / f"ch_{ch['id']:02d}_hero.png"
    if hpath.exists():
        paste_fit(img, hpath, (1068, 134, PAGE_W - 62, PAGE_H - 110), pad=10)

    draw_footer(draw, page_num, total_pages, f"Hướng dẫn lắp mô hình nhà thông minh khớp mộng (v6) · {ch['title']}")
    return img


def draw_step_header(draw: ImageDraw.ImageDraw, step: dict[str, Any]) -> None:
    sn = step["step"]
    ch_id = step["chapter"]
    draw.rounded_rectangle([42, 24, PAGE_W - 42, 114], radius=18, fill=C_WHITE, outline=C_BORDER, width=2)

    badge_col = C_ORANGE if ch_id == 6 else C_NAVY
    draw.rounded_rectangle([54, 34, 224, 104], radius=14, fill=badge_col)
    draw.text((68, 54), "BƯỚC", fill=(226, 232, 240), font=load_font(21, bold=True))
    draw.text((144, 32), f"{sn:02d}", fill=C_WHITE, font=load_font(52, bold=True))

    # Chapter pills on right
    f_ph = load_font(16, bold=True)
    px = PAGE_W - 56
    for ch in reversed(CHAPTERS):
        txt = ch["short"]
        pw = draw.textbbox((0, 0), txt, font=f_ph)[2] + 18
        px0 = px - pw
        active = ch["id"] == ch_id
        done = ch["id"] < ch_id
        fill = (C_ORANGE if ch_id == 6 else C_BLUE) if active else ((226, 232, 240) if done else C_BG)
        tcol = C_WHITE if active else (C_NAVY if done else C_MUTED)
        draw.rounded_rectangle([px0, 50, px, 88], radius=10, fill=fill)
        draw.text((px0 + 9, 58), txt, fill=tcol, font=f_ph)
        px = px0 - 6

    # Fit title cleanly to left of chapter pills
    max_tw = max(400, px - 246 - 14)
    title_font = load_font(31, bold=True)
    for sz in (31, 28, 25, 23):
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
    plate_lookup: dict[str, str],
) -> None:
    cbox = (42, 130, 506, PAGE_H - 172)
    is_door = step["chapter"] == 6
    draw.rounded_rectangle(list(cbox), radius=22, fill=C_ORANGE_BG if is_door else C_BLUE_LIGHT, outline=C_ORANGE_BORDER if is_door else C_BLUE_BORDER, width=3)
    draw.rounded_rectangle([cbox[0] + 2, cbox[1] + 2, cbox[2] - 2, cbox[1] + 50], radius=18, fill=C_ORANGE if is_door else C_BLUE)
    draw.text((cbox[0] + 20, cbox[1] + 12), "CHI TIẾT DÙNG TRONG BƯỚC NÀY", fill=C_WHITE, font=load_font(22, bold=True))

    # Orientation box anchored at bottom of left panel
    orient_lines = wrap_text(draw, step["orient"], load_font(17, semi=True), (cbox[2] - cbox[0]) - 56)
    oh = 46 + len(orient_lines) * 24 + 14
    oy1 = cbox[3] - 14
    oy0 = oy1 - oh
    draw.rounded_rectangle([cbox[0] + 14, oy0, cbox[2] - 14, oy1], radius=14, fill=C_AMBER_BG, outline=C_AMBER_BORDER, width=2)
    draw.text((cbox[0] + 28, oy0 + 10), "CHIỀU ĐẶT & ĐỊNH HƯỚNG:", fill=C_AMBER, font=load_font(17, bold=True))
    ly = oy0 + 38
    for ln in orient_lines:
        draw.text((cbox[0] + 28, ly), ln, fill=C_NAVY, font=load_font(17, semi=True))
        ly += 24

    # Group new_keys by part_id (max 3 instances -> max 3 part types!)
    counts: dict[str, int] = {}
    order: list[str] = []
    for k in step["new_keys"]:
        pid = k.split("#")[0]
        if pid not in counts:
            order.append(pid)
            counts[pid] = 0
        counts[pid] += 1
    grouped = [(pid, counts[pid]) for pid in order]

    thumb_dir = cache_dir / "thumbs"
    cur_y = cbox[1] + 62
    max_y = oy0 - 12

    if grouped:
        mod_reserve = (68 + len(step["module_labels"]) * 34) if step["module_labels"] else 0
        avail = max(120, max_y - cur_y - mod_reserve)
        row_h = min(195, max(126, avail // len(grouped) - 10))
        for pid, qty in grouped:
            short_id, vi_short = PART_SHORT_VI[pid]
            pstr = plate_lookup.get(pid, "")
            ry0, ry1 = cur_y, cur_y + row_h
            draw.rounded_rectangle([cbox[0] + 14, ry0, cbox[2] - 14, ry1], radius=14, fill=C_WHITE, outline=C_BORDER, width=2)
            tpath = thumb_dir / f"{pid}.png"
            if tpath.exists():
                paste_fit(img, tpath, (cbox[0] + 20, ry0 + 6, cbox[0] + 162, ry1 - 6), pad=2)
            draw.text((cbox[0] + 172, ry0 + 14), short_id, fill=C_NAVY, font=load_font(22, bold=True))
            # Plate pill
            draw.rounded_rectangle([cbox[0] + 172, ry1 - 38, cbox[2] - 24, ry1 - 10], radius=7, fill=(241, 245, 249))
            draw.text((cbox[0] + 180, ry1 - 34), pstr, fill=C_SLATE, font=load_font(15, bold=True))
            # Short Vietnamese name wrapped
            vlines = wrap_text(draw, vi_short, load_font(16, semi=True), (cbox[2] - 24) - (cbox[0] + 172))
            vy = ry0 + 46
            for vl in vlines[:2]:
                draw.text((cbox[0] + 172, vy), vl, fill=C_SLATE, font=load_font(16, semi=True))
                vy += 22
            # Qty badge
            qtxt = f"x{qty}"
            fq = load_font(22, bold=True)
            qw = draw.textbbox((0, 0), qtxt, font=fq)[2] + 20
            col = C_BLUE if pid.startswith("P") else C_ORANGE
            draw.rounded_rectangle([cbox[2] - qw - 22, ry0 + 10, cbox[2] - 22, ry0 + 44], radius=9, fill=col)
            draw.text((cbox[2] - qw - 12, ry0 + 12), qtxt, fill=C_WHITE, font=fq)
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
        wy += 12
        draw.line([(cbox[0] + 26, wy), (cbox[2] - 26, wy)], fill=C_BORDER, width=2)
        wy += 14
        for ln in wrap_text(draw, wc["note"], load_font(16, semi=True), (cbox[2] - cbox[0]) - 56):
            draw.text((cbox[0] + 26, wy), ln, fill=C_SLATE, font=load_font(16, semi=True))
            wy += 24
        wy += 16
        draw.rounded_rectangle([cbox[0] + 24, wy, cbox[2] - 24, min(max_y - 12, wy + 110)], radius=12, fill=C_EMERALD_BG, outline=C_EMERALD, width=2)
        draw.text((cbox[0] + 36, wy + 10), "THAM CHIẾU BẢNG 40 DÂY:", fill=C_EMERALD, font=load_font(16, bold=True))
        draw.text((cbox[0] + 36, wy + 36), "• docs/HARDWARE_BUILD_GUIDE.md", fill=C_NAVY, font=load_font(15, semi=True))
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
        # Action / check / module-only step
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
        ny1 = min(max_y, ny0 + 46 + len(s_lines) * 24 + 10)
        draw.rounded_rectangle([cbox[0] + 14, ny0, cbox[2] - 14, ny1], radius=14, fill=C_WHITE, outline=C_ORANGE, width=2)
        draw.text((cbox[0] + 26, ny0 + 10), "LƯU Ý BỘ PHẬN CỤM PHỤ:", fill=C_ORANGE, font=load_font(16, bold=True))
        ly = ny0 + 38
        for ln in s_lines:
            draw.text((cbox[0] + 26, ly), ln, fill=C_NAVY, font=load_font(16, semi=True))
            ly += 24
        cur_y = ny1 + 10

    if step["module_labels"]:
        my0 = cur_y + 4
        my1 = min(max_y, my0 + 56 + len(step["module_labels"]) * 34)
        draw.rounded_rectangle([cbox[0] + 14, my0, cbox[2] - 14, my1], radius=14, fill=C_EMERALD_BG, outline=C_EMERALD, width=3)
        draw.text((cbox[0] + 26, my0 + 12), "MÔ-ĐUN ĐIỆN TỬ (ngoài 83 chi tiết in):", fill=C_EMERALD, font=load_font(16, bold=True))
        ly = my0 + 42
        for ml in step["module_labels"]:
            draw.text((cbox[0] + 26, ly), f"• {ml}", fill=C_NAVY, font=load_font(17, semi=True))
            ly += 30


def draw_bottom_action_bar(draw: ImageDraw.ImageDraw, step: dict[str, Any]) -> None:
    by0, by1 = PAGE_H - 156, PAGE_H - 78
    draw.rounded_rectangle([42, by0, PAGE_W - 42, by1], radius=16, fill=C_WHITE, outline=C_BORDER, width=2)

    f_tag = load_font(18, bold=True)
    tag_txt = "THAO TÁC"
    tag_w = draw.textbbox((0, 0), tag_txt, font=f_tag)[2] + 28
    draw.rounded_rectangle([54, by0 + 14, 54 + tag_w, by1 - 14], radius=10, fill=C_ORANGE)
    draw.text((54 + 14, by0 + 25), tag_txt, fill=C_WHITE, font=f_tag)

    f_leg = load_font(17, semi=True)
    legend_items = (
        [("Tuyến dây nhóm", C_EMERALD), ("Đã lắp", C_GREY_PART)]
        if step["wire_groups"]
        else [("Đã lắp", C_GREY_PART), ("Tấm mới", C_BLUE), ("Kẹp/ngàm mới", C_ORANGE), ("Hướng lắp", C_RED)]
    )
    leg_cursor = PAGE_W - 58
    for lbl, col in reversed(legend_items):
        tw = draw.textbbox((0, 0), lbl, font=f_leg)[2]
        ix0 = leg_cursor - (22 + 8 + tw)
        draw.rounded_rectangle([ix0, by0 + 28, ix0 + 22, by0 + 50], radius=6, fill=col)
        draw.text((ix0 + 30, by0 + 27), lbl, fill=C_SLATE, font=f_leg)
        leg_cursor = ix0 - 18

    cap_x = 54 + tag_w + 18
    max_cap_w = max(400, leg_cursor - cap_x - 16)
    cap_font = load_font(22, semi=True)
    for sz in (22, 20, 18, 17, 16):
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
    plate_lookup: dict[str, str],
) -> Image.Image:
    sn = step["step"]
    jid_pre = f"step_{sn:02d}"
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    draw_step_header(draw, step)
    draw_left_parts_panel(img, draw, step, cache_dir, plate_lookup)

    stage = (524, 130, PAGE_W - 42, PAGE_H - 172)
    draw.rounded_rectangle(list(stage), radius=24, fill=C_WHITE, outline=C_BORDER, width=2)

    special = step["special_layout"]
    arr_cmap = {"red": C_RED, "blue": C_BLUE, "emerald": C_EMERALD, "orange": C_ORANGE}

    if special == "servo_zero_center":
        # Step 46: Left half main SG90 bare spline view + Right half firmware/web 0-degree centering guide + closeup + overview
        main_box = (stage[0] + 18, stage[1] + 20, stage[0] + 860, stage[3] - 20)
        mpath = cache_dir / "renders" / f"{jid_pre}_main.png"
        ox, oy, sc, _, _ = paste_fit(img, mpath, main_box, pad=8)
        for arr in projections.get(f"{jid_pre}_main", {}).get("arrows", []):
            draw_arrow(draw, ox + arr["x0"] * sc, oy + arr["y0"] * sc, ox + arr["x1"] * sc, oy + arr["y1"] * sc, color=C_RED)

        # Warning & Firmware/Web 0 deg instruction card
        gx0, gy0, gx1, gy1 = stage[0] + 875, stage[1] + 22, stage[2] - 20, stage[1] + 680
        draw.rounded_rectangle([gx0, gy0, gx1, gy1], radius=18, fill=C_RED_BG, outline=C_RED, width=3)
        draw.rounded_rectangle([gx0 + 2, gy0 + 2, gx1 - 2, gy0 + 56], radius=15, fill=C_RED)
        draw.text((gx0 + 22, gy0 + 14), "BẮT BUỘC: ĐƯA SERVO VỀ 0° TRƯỚC KHI GẮN TAY ĐÒN", fill=C_WHITE, font=load_font(23, bold=True))

        steps_txt = [
            ("Cách 1: Tự động bằng Firmware ESP8266 (Khuyên dùng):", C_NAVY, True),
            ("1. Rút tay đòn trắng ra khỏi trục răng SG90 (trục để trần).", C_SLATE, False),
            ("2. Cấp nguồn 5V 2A qua DC-022 hoặc cắm cáp USB đã nạp firmware:", C_SLATE, False),
            ("   firmware/esp8266_smarthome/esp8266_smarthome.ino", C_BLUE, True),
            ("3. Ngay trong setup(), firmware gọi doorServo.attach(D1) và", C_SLATE, False),
            ("   setMainDoorState(false) -> ghi doorServo.write(0) (0° Đóng).", C_NAVY, True),
            ("4. Chờ 2 giây để bánh răng SG90 dừng hẳn ở 0° rồi ngắt nguồn.", C_SLATE, False),
            ("", C_SLATE, False),
            ("Cách 2: Xác nhận qua giao diện Web UI (/ hoặc /wokwi):", C_NAVY, True),
            ("1. Khi ESP8266 kết nối trực tuyến tới Backend (cổng 8088), mở /", C_SLATE, False),
            ("   hoặc /wokwi, kiểm tra thẻ Cửa chính (main_door) đang ở ĐÓNG (0°).", C_SLATE, False),
            ("2. Lưu ý: Mất mạng/ngoại tuyến, Addendum A3 tự khóa cửa về 0°.", C_SLATE, False),
            ("", C_SLATE, False),
            ("Góc khóa cứng theo repo: 0° (Đóng) / 90° (Mở) · Cữ P07: -2° / +92°.", C_RED, True),
        ]
        ty = gy0 + 74
        for txt, col, is_b in steps_txt:
            if txt:
                draw.text((gx0 + 24, ty), txt, fill=col, font=load_font(20, bold=is_b, semi=not is_b))
            ty += 38 if txt else 16

        # Close-up circle + overview at bottom-right
        cp = cache_dir / "renders" / f"{jid_pre}_closeup.png"
        if cp.exists():
            paste_circle_closeup(img, cp, gx0 + 210, stage[3] - 210, 175, projections.get(f"{jid_pre}_closeup", {}), border_col=C_RED)
            draw_label_pill(draw, gx0 + 210, stage[3] - 392, "CẬN CẢNH TRỤC 0° (2.5x)", "red", 16)
        draw_overview_card(img, draw, jid_pre, (stage[2] - 380, stage[3] - 265, stage[2] - 20, stage[3] - 18), cache_dir, projections)

    elif special == "door_section_views":
        # Step 52: Left = real hatched coaxial section at (X=77, Y=201.5) with P05 & P08 visible;
        # Right-top = underside -2/+92 stops; Right-bot-left = side close-up of -2/+92 stops; Right-bot-right = overview
        sec_box = (stage[0] + 18, stage[1] + 56, stage[0] + 872, stage[3] - 18)
        draw.rounded_rectangle([stage[0] + 18, stage[1] + 14, stage[0] + 872, stage[3] - 16], radius=18, fill=(248, 250, 252), outline=C_BLUE, width=2)
        draw.rounded_rectangle([stage[0] + 20, stage[1] + 16, stage[0] + 870, stage[1] + 54], radius=14, fill=C_BLUE)
        draw.text((stage[0] + 34, stage[1] + 24), "MẶT CẮT THẬT CÓ GẠCH CHÉO (X=77.0, Y=201.5 · NHÌN +Y -> -Y)", fill=C_WHITE, font=load_font(19, bold=True))
        sec_p = cache_dir / "renders" / "step_52_section.png"
        if sec_p.exists():
            ox, oy, sc, _, _ = paste_fit(img, sec_p, sec_box, pad=6)
            sec_proj = projections.get("step_52_section", {})
            for cl in sec_proj.get("centerlines", []):
                cx0 = ox + cl["x0"] * sc
                cy0 = oy + cl["y0"] * sc
                cx1 = ox + cl["x1"] * sc
                cy1 = oy + cl["y1"] * sc
                draw_dashed_line(draw, cx0, cy0, cx1, cy1, color=C_RED, width=3, dash_len=14.0, gap_len=8.0)
                if cl.get("label"):
                    draw_label_pill(draw, cx0, sec_box[3] - 24, cl["label"], "red", 14, bounds=sec_box)
            sec_labels = sec_proj.get("labels", [])
            mid_sec_x = (sec_box[0] + sec_box[2]) / 2.0
            left_rail_texts = {"SUP11 khóa tai", "Tay đòn + SUP10B", "SUP10 trên (Z=78)", "Cánh cửa P08"}
            sec_items = []
            for idx_l, lb in enumerate(sec_labels):
                px = ox + lb["x"] * sc
                py = oy + lb["y"] * sc
                # Route callout pills on the matching X side in (+Y -> -Y) view so zero leaders cross the coaxial axis
                side = -1 if lb["text"] in left_rail_texts else 1
                tx = (sec_box[0] + 132) if side < 0 else (sec_box[2] - 142)
                sec_items.append({"ax": px, "ay": py, "tx": tx, "ty": py, "text": lb["text"], "color": lb.get("color", "blue")})
            draw_label_pills_non_overlapping(draw, sec_items, font_size=15, bounds=(sec_box[0], sec_box[1], sec_box[2], sec_box[3] - 44), with_leader=True)

        # Right-top: underside view of -2 deg and +92 deg integral stops
        st_box = (stage[0] + 890, stage[1] + 14, stage[2] - 18, stage[1] + 640)
        draw.rounded_rectangle(list(st_box), radius=18, fill=(248, 250, 252), outline=C_ORANGE, width=2)
        draw.rounded_rectangle([st_box[0] + 2, st_box[1] + 2, st_box[2] - 2, st_box[1] + 40], radius=14, fill=C_ORANGE)
        draw.text((st_box[0] + 18, st_box[1] + 10), "HÌNH CHIẾU MẶT DƯỚI P07: 2 VẤU CỮ CHẶN -2° / +92°", fill=C_WHITE, font=load_font(19, bold=True))
        stp_p = cache_dir / "renders" / "step_52_stops.png"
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
                for i, lb in enumerate(projections.get("step_52_stops", {}).get("labels", []))
            ]
            draw_label_pills_non_overlapping(draw, stp_items, font_size=16, bounds=st_box, with_leader=True)

        # Right-bottom-left: dedicated side profile close-up of -2 deg and +92 deg stops
        side_box = (stage[0] + 890, stage[1] + 658, stage[2] - 398, stage[3] - 16)
        draw.rounded_rectangle(list(side_box), radius=18, fill=(248, 250, 252), outline=C_RED, width=2)
        draw.rounded_rectangle([side_box[0] + 2, side_box[1] + 2, side_box[2] - 2, side_box[1] + 38], radius=14, fill=C_RED)
        draw.text((side_box[0] + 14, side_box[1] + 9), "CHIẾU CẠNH CỮ CHẶN -2° / +92°", fill=C_WHITE, font=load_font(16, bold=True))
        sd_p = cache_dir / "renders" / "step_52_side_stops.png"
        if sd_p.exists():
            ox3, oy3, sc3, _, _ = paste_fit(img, sd_p, (side_box[0] + 6, side_box[1] + 42, side_box[2] - 6, side_box[3] - 6), pad=4)
            sd_labels = projections.get("step_52_side_stops", {}).get("labels", [])
            sd_items = []
            for i, lb in enumerate(sd_labels):
                ax3 = ox3 + lb["x"] * sc3
                ay3 = oy3 + lb["y"] * sc3
                tx3 = (side_box[0] + 95) if i in (0, 1) else (side_box[2] - 95)
                ty3 = (side_box[1] + 82) if i in (0, 2) else (side_box[3] - 46)
                sd_items.append({"ax": ax3, "ay": ay3, "tx": tx3, "ty": ty3, "text": lb["text"], "color": lb.get("color", "red")})
            draw_label_pills_non_overlapping(draw, sd_items, font_size=14, bounds=(side_box[0] + 4, side_box[1] + 42, side_box[2] - 4, side_box[3] - 4), with_leader=True)

        draw_overview_card(img, draw, jid_pre, (stage[2] - 380, stage[3] - 285, stage[2] - 18, stage[3] - 16), cache_dir, projections)

    elif special == "door_open_closed":
        # Step 53: Side-by-side 0 deg Closed vs 90 deg Open (3/4 interior + top-down swing arc) + overview
        col_w = (stage[2] - stage[0] - 54) // 2
        for idx_c, (tag, hdr, col, desc) in enumerate([
            ("closed0", "TRẠNG THÁI 1: CỬA ĐÓNG 0° (MẶC ĐỊNH AN TOÀN)", C_BLUE, "Cánh cửa P08 phẳng khít khung P05 · Trụ SUP10B dừng trước cữ -2°"),
            ("open90", "TRẠNG THÁI 2: CỬA MỞ 90° VÀO PHÒNG KHÁCH", C_EMERALD, "Quay 90° quanh (77.0, 201.5) · Cung quét R=58 mm · 0 va chạm · Cữ +92°"),
        ]):
            bx0 = stage[0] + 18 + idx_c * (col_w + 18)
            bx1 = bx0 + col_w
            draw.rounded_rectangle([bx0, stage[1] + 14, bx1, stage[3] - 16], radius=18, fill=(248, 250, 252), outline=col, width=3)
            draw.rounded_rectangle([bx0 + 2, stage[1] + 16, bx1 - 2, stage[1] + 58], radius=15, fill=col)
            draw.text((bx0 + 18, stage[1] + 26), hdr, fill=C_WHITE, font=load_font(19, bold=True))

            p_iso = cache_dir / "renders" / f"step_53_{tag}.png"
            if p_iso.exists():
                paste_fit(img, p_iso, (bx0 + 10, stage[1] + 64, bx1 - 10, stage[1] + 740), pad=6)

            # Bottom row inside each half: top-down plan view (left) + note/overview (right)
            p_top = cache_dir / "renders" / f"step_53_top_{tag}.png"
            tbox = (bx0 + 14, stage[1] + 754, bx0 + 465, stage[3] - 62)
            draw.rounded_rectangle(list(tbox), radius=14, fill=C_WHITE, outline=C_BORDER, width=2)
            draw.text((tbox[0] + 12, tbox[1] + 6), "CHIẾU BẰNG TỪ TRÊN XUỐNG", fill=C_NAVY, font=load_font(15, bold=True))
            if p_top.exists():
                paste_fit(img, p_top, (tbox[0] + 6, tbox[1] + 28, tbox[2] - 6, tbox[3] - 6), pad=2)

            if idx_c == 0:
                cp = cache_dir / "renders" / f"{jid_pre}_closeup.png"
                if cp.exists():
                    paste_circle_closeup(img, cp, bx1 - 185, stage[3] - 220, 145, projections.get(f"{jid_pre}_closeup", {}), border_col=C_BLUE)
                    draw_label_pill(draw, bx1 - 185, stage[3] - 372, "CẬN CẢNH TRỤC 0°-90°", "blue", 14)
            else:
                draw_overview_card(img, draw, jid_pre, (bx1 - 370, stage[3] - 310, bx1 - 14, stage[3] - 62), cache_dir, projections)

            draw.rounded_rectangle([bx0 + 14, stage[3] - 54, bx1 - 14, stage[3] - 22], radius=8, fill=C_WHITE)
            draw.text((bx0 + 24, stage[3] - 48), desc, fill=C_NAVY, font=load_font(16, semi=True))

    elif special == "door_check_mistakes":
        # Step 54: Top-left 3D view + close-up + overview; Right = Check procedure + prominent 6 Common Mistakes box
        main_box = (stage[0] + 18, stage[1] + 18, stage[0] + 720, stage[1] + 740)
        mpath = cache_dir / "renders" / f"{jid_pre}_main.png"
        if mpath.exists():
            paste_fit(img, mpath, main_box, pad=8)

        cp = cache_dir / "renders" / f"{jid_pre}_closeup.png"
        if cp.exists():
            paste_circle_closeup(img, cp, stage[0] + 200, stage[3] - 205, 165, projections.get(f"{jid_pre}_closeup", {}), border_col=C_ORANGE)
            draw_label_pill(draw, stage[0] + 200, stage[3] - 378, "KIỂM TRA KHỚP RÃNH U", "orange", 15)
        draw_overview_card(img, draw, jid_pre, (stage[0] + 382, stage[3] - 265, stage[0] + 725, stage[3] - 18), cache_dir, projections)

        # Right side top: Hand & Web UI check box
        rx0, rx1 = stage[0] + 745, stage[2] - 20
        ck_box = (rx0, stage[1] + 18, rx1, stage[1] + 440)
        draw.rounded_rectangle(list(ck_box), radius=18, fill=C_EMERALD_BG, outline=C_EMERALD, width=3)
        draw.rounded_rectangle([rx0 + 2, ck_box[1] + 2, rx1 - 2, ck_box[1] + 52], radius=15, fill=C_EMERALD)
        draw.text((rx0 + 22, ck_box[1] + 14), "BƯỚC KIỂM TRA VẬN HÀNH (THỦ CÔNG & WEB UI)", fill=C_WHITE, font=load_font(22, bold=True))
        checks = [
            "1. Kiểm tra nguội (tắt nguồn): Nhẹ tay xoay cửa P08 từ 0° đến 90°.",
            "   Cửa quay trơn trên 2 bản lề SUP10 (khe 0.30 mm), không cấn sàn, không chạm dây.",
            "2. Kiểm tra điện khởi động: Cấp nguồn 5V 2A vào J1. Cửa tự giữ yên ở 0° (Đóng),",
            "   không rung giật hay phát tiếng rít kẹt bánh răng.",
            "3. Kiểm tra Web UI trực tuyến: Mở / hoặc /wokwi khi ESP8266 đã kết nối Backend,",
            "   bấm Mở/Đóng Cửa chính (main_door) -> cửa mở mượt 90° và đóng phẳng 0°.",
            "4. Kiểm tra an toàn ngoại tuyến: Khi ngắt Backend, nút mở cửa bị khóa (HTTP 403).",
        ]
        cy = ck_box[1] + 68
        for ln in checks:
            draw.text((rx0 + 22, cy), ln, fill=C_NAVY, font=load_font(19, semi=True))
            cy += 46

        # Right side bottom: Common Mistakes Box
        mk_box = (rx0, stage[1] + 462, rx1, stage[3] - 18)
        draw.rounded_rectangle(list(mk_box), radius=18, fill=C_RED_BG, outline=C_RED, width=3)
        draw.rounded_rectangle([rx0 + 2, mk_box[1] + 2, rx1 - 2, mk_box[1] + 52], radius=15, fill=C_RED)
        draw.text((rx0 + 22, mk_box[1] + 14), "HỘP CẢNH BÁO: 6 LỖI THƯỜNG GẶP & CÁCH KHẮC PHỤC", fill=C_WHITE, font=load_font(22, bold=True))
        mistakes = [
            ("1. Đặt ngược chiều thân SG90:", "Trục lệch khỏi (77.0, 201.5) hoặc dây ép vào cửa -> Xoay trục về bên phải (+X), dây ra bên trái (-X)."),
            ("2. Gắn tay đòn trước khi về 0°:", "Servo xoay quá hành trình đập cữ -2°/+92° gây nóng/gãy răng -> Tháo tay đòn, cấp nguồn về 0° rồi mới gắn."),
            ("3. Kẹp dây Cable_Servo_D1:", "Dây bị ép giữa P07 và P05 hoặc võng vào cung quét cửa -> Luồn gọn qua lỗ Ø10 mm (X=48, Z=110) sang J3."),
            ("4. Tay đòn trượt khỏi rãnh SUP10B:", "Cửa không chạy theo servo -> Kiểm tra tay đòn 4.5 mm nằm trọn giữa lòng rãnh chữ U 4.9 mm (Z=99.3..100.9)."),
            ("5. Quên lật 180° lá bản lề 10B:", "Lỗ Ø3.0 mm không úp được xuống chốt 10A -> Tháo 10B xoay 180° quanh trục đứng để đồng trục."),
            ("6. Lắp ngược kệ P07:", "2 vấu cữ chặn -2°/+92° quay lên trên thay vì xuống dưới -> Lật mặt khắc chữ P07 quay xuống dưới (-Z)."),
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
        # Standard v5 LEGO Step Layout:
        # - Main 3D render on left-center of stage (clear of right overlays!)
        # - Optional LEGO turn-model icon at top-left
        # - Mandatory 2x-3x Zoom Circle Callout at top-right with leader line to callout_anchor
        # - Mandatory Overview Thumbnail with red locator box at bottom-right
        # - Exploded BEFORE -> AFTER pair strip at bottom-left whenever step has a joint!
        has_before = bool(step["before_offsets_mm"]) and (cache_dir / "renders" / f"{jid_pre}_before.png").exists()
        main_y1 = (stage[3] - 260) if has_before else (stage[3] - 18)
        main_box = (stage[0] + 16, stage[1] + 16, stage[2] - 430, main_y1)
        mpath = cache_dir / "renders" / f"{jid_pre}_main.png"
        ox, oy, sc, _, _ = paste_fit(img, mpath, main_box, pad=8)

        mproj = projections.get(f"{jid_pre}_main", {})
        for arr in mproj.get("arrows", []):
            draw_arrow(
                draw,
                ox + arr["x0"] * sc,
                oy + arr["y0"] * sc,
                ox + arr["x1"] * sc,
                oy + arr["y1"] * sc,
                color=arr_cmap.get(arr.get("color", "red"), C_RED),
                width=7,
                head_len=24,
                head_w=18,
            )

        # LEGO turn-model icon if view rotated
        if step["turn_model"]:
            draw_turn_model_icon(draw, stage[0] + 18, stage[1] + 18, step["turn_model"])

        # Mandatory 2x-3x Close-Up Circle Callout (top-right of stage)
        ccx = stage[2] - 216
        ccy = stage[1] + 242
        crad = 186
        anchor = mproj.get("callout_anchor")
        if anchor:
            ax = ox + anchor[0] * sc
            ay = oy + anchor[1] * sc
            # Crisp dashed/solid leader line from anchor to circle rim
            draw.line([(ax, ay), (ccx, ccy)], fill=C_WHITE, width=7)
            draw.line([(ax, ay), (ccx, ccy)], fill=C_ORANGE if step["chapter"] == 6 else C_BLUE, width=3)
            draw.ellipse([ax - 10, ay - 10, ax + 10, ay + 10], fill=C_WHITE, outline=C_RED, width=4)

        cp = cache_dir / "renders" / f"{jid_pre}_closeup.png"
        if cp.exists():
            paste_circle_closeup(
                img,
                cp,
                ccx,
                ccy,
                crad,
                projections.get(f"{jid_pre}_closeup", {}),
                border_col=C_ORANGE if step["chapter"] == 6 else C_BLUE,
            )
            draw_label_pill(
                draw,
                ccx,
                ccy - crad - 16,
                "PHÓNG CẬN CẢNH MỐI GHÉP (2.5x)",
                "orange" if step["chapter"] == 6 else "blue",
                15,
            )

        # Mandatory Overview Thumbnail (bottom-right of stage)
        ov_box = (stage[2] - 398, stage[3] - 266, stage[2] - 18, stage[3] - 18)
        draw_overview_card(img, draw, jid_pre, ov_box, cache_dir, projections)

        # Exploded BEFORE -> AFTER pair strip (bottom-left of stage)
        if has_before:
            strip = (stage[0] + 18, stage[3] - 252, stage[2] - 420, stage[3] - 18)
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
            aproj = projections.get(f"{jid_pre}_closeup", {})
            a_items = [
                {"ax": ax0 + lb["x"] * asc, "ay": ay0 + lb["y"] * asc, "text": lb["text"], "color": lb.get("color", "blue")}
                for lb in aproj.get("labels", [])
            ]
            draw_label_pills_non_overlapping(draw, a_items, font_size=12, bounds=a_box, with_leader=False)

            draw_label_pill(draw, b_box[0] + 54, b_box[1] + 18, "TRƯỚC", "orange", 13)
            draw_label_pill(draw, a_box[0] + 46, a_box[1] + 18, "SAU", "emerald", 13)
            draw_arrow(draw, mid_x - 28, (b_box[1] + b_box[3]) // 2, mid_x + 28, (b_box[1] + b_box[3]) // 2, color=C_BLUE, width=8, head_len=20, head_w=18)

    draw_bottom_action_bar(draw, step)
    draw_footer(draw, page_num, total_pages, f"Hướng dẫn lắp mô hình nhà thông minh khớp mộng (v6) · Bước {sn:02d}/{len(STEPS)}")
    return img


def compose_final_page(cache_dir: pathlib.Path, total_pages: int) -> Image.Image:
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([42, 34, PAGE_W - 42, 132], radius=18, fill=C_NAVY)
    draw.text((74, 52), "HOÀN THIỆN MÔ HÌNH NHÀ THÔNG MINH KHỚP MỘNG (v6)", fill=C_WHITE, font=load_font(38, bold=True))
    f_fb = load_font(22, bold=True)
    fb_txt = "ĐỦ 83/83 CHI TIẾT · 64 BƯỚC · 0 ỐC · 0 KEO"
    fb_w = draw.textbbox((0, 0), fb_txt, font=f_fb)[2] + 40
    draw.rounded_rectangle([PAGE_W - 64 - fb_w, 54, PAGE_W - 64, 110], radius=14, fill=C_EMERALD)
    draw.text((PAGE_W - 64 - fb_w + 20, 66), fb_txt, fill=C_WHITE, font=f_fb)

    box_l = (42, 156, PAGE_W // 2 - 14, 1292)
    box_r = (PAGE_W // 2 + 14, 156, PAGE_W - 42, 1292)
    for box, png_name, cap in [
        (box_l, "final_front_right.png", "Góc nhìn trước-phải (Khoang KT, Cửa chính SG90 & Khu vườn)"),
        (box_r, "final_front_left.png", "Góc nhìn trước-trái (Cửa USB NodeMCU, Giắc DC-022 & Cụm SG90)"),
    ]:
        draw.rounded_rectangle(list(box), radius=22, fill=C_WHITE, outline=C_BORDER, width=2)
        paste_fit(img, cache_dir / "renders" / png_name, (box[0] + 16, box[1] + 16, box[2] - 16, box[3] - 68), pad=6)
        draw.rounded_rectangle([box[0] + 18, box[3] - 58, box[2] - 18, box[3] - 14], radius=10, fill=C_BLUE_LIGHT)
        draw.text((box[0] + 32, box[3] - 48), cap, fill=C_NAVY, font=load_font(20, bold=True))

    draw.rounded_rectangle([42, 1316, PAGE_W - 42, 1565], radius=20, fill=C_WHITE, outline=C_EMERALD, width=3)
    draw.text((70, 1334), "KIỂM TRA NGHIỆM THU TRƯỚC KHI CẤP NGUỒN 5V 2A:", fill=C_EMERALD, font=load_font(25, bold=True))
    checks = [
        ("1. Đủ 83/83 chi tiết khớp mộng", "Đủ 2x P17 đáy, 4x SUP04, 8x SUP03, 2x SUP01, 1x SUP01B, 6x SUP02, 10x SUP05B."),
        ("2. Cửa Servo SG90 (0°-90°)", "Đã về 0° trước khi gắn tay đòn; tay đòn gọn trong rãnh SUP10B; dừng trước cữ -2°/+92°."),
        ("3. Bể SUP15 & cảm biến 3.3V", "SUP15 kín nước không keo; LM393 ở mặt khô sau P13; DHT11, KY-037, LM393 chỉ cấp +3.3V."),
        ("4. Đấu đủ 40/40 dây <= 30 cm", "Đối chiếu docs/HARDWARE_BUILD_GUIDE.md, WIRING_TABLE.md và /wokwi; loa BTL không nối GND."),
    ]
    cw = (PAGE_W - 140) // 2
    for idx, (h_txt, b_txt) in enumerate(checks):
        cx = 70 + (idx % 2) * (cw + 28)
        cy = 1384 + (idx // 2) * 82
        draw.text((cx, cy), h_txt, fill=C_NAVY, font=load_font(21, bold=True))
        draw.text((cx, cy + 32), b_txt, fill=C_SLATE, font=load_font(18, semi=True))

    draw_footer(draw, total_pages, total_pages, "Hoàn thành lắp ghép mô hình nhà thông minh Smart Home Voice AI (v6)")
    return img


def compose_all_pages_and_pdf(audit: dict[str, Any], cache_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    assert_safe_out_dir(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    proj_path = cache_dir / "step_projections.json"
    projections = json.loads(proj_path.read_text(encoding="utf-8")) if proj_path.exists() else {}
    plate_lookup = audit["part_plate_lookup"]

    total_pages = audit["total_pages"]
    pages: list[Image.Image] = []
    pages.append(compose_cover_page(cache_dir, total_pages))
    pages.extend(compose_inventory_pages(audit, cache_dir, total_pages))

    door_page_numbers: list[int] = []
    pnum = 5
    for ch in CHAPTERS:
        pages.append(compose_chapter_divider(ch, pnum, total_pages, cache_dir))
        if ch["id"] == 6:
            door_page_numbers.append(pnum)
        pnum += 1
        s0, s1 = ch["steps_range"]
        for st in STEPS:
            if s0 <= st["step"] <= s1:
                pages.append(compose_step_page(st, pnum, total_pages, cache_dir, projections, plate_lookup))
                if ch["id"] == 6:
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
            print(f"[PAGE] Saved {p.name} ({idx}/{total_pages})", flush=True)

    pdf_path = out_dir / PDF_FILENAME
    page_w_pt, page_h_pt = landscape(A4)
    c = pdf_canvas.Canvas(str(pdf_path), pagesize=(page_w_pt, page_h_pt))
    c.setTitle("Hướng dẫn lắp mô hình nhà thông minh khớp mộng (v6)")
    c.setAuthor("Smart Home Voice AI - LEGO21 Manual Generator v6")
    for p in png_paths:
        c.drawImage(str(p), 0, 0, width=page_w_pt, height=page_h_pt, preserveAspectRatio=False)
        c.showPage()
    c.save()
    print(f"[PDF] Saved {pdf_path.name} ({pdf_path.stat().st_size / 1024 / 1024:.2f} MB, {total_pages} pages)", flush=True)

    # Gate G3 automated verification: PyMuPDF page count, A4 landscape size, non-blank, PDF-vs-PNG parity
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
        f"[VERIFY G3] {total_pages}/{total_pages} pages OK · min_parity={min_parity:.2f}% · min_pixel_std={min_std:.1f}",
        flush=True,
    )
    if min_parity < 98.0 or min_std < 12.0:
        raise RuntimeError(f"G3 visual check failed: min_parity={min_parity:.2f}%, min_std={min_std:.1f}")

    return {
        "page_count": total_pages,
        "step_count": len(STEPS),
        "door_step_count": audit["door_step_count"],
        "door_pages": door_page_numbers,
        "pdf_path": str(pdf_path),
        "png_count": len(png_paths),
        "min_parity_pct": round(min_parity, 2),
        "min_pixel_std": round(min_std, 2),
    }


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
        print("[FAIL G0] SSOT / DENSITY AUDIT FAILED:", flush=True)
        for err in audit["errors"]:
            print(f"  - {err}", flush=True)
        return 2

    print(
        f"[PASS G0] SSOT verified: {audit['unique_types']} types / {audit['total_instances']} instances / "
        f"{audit['plate_count']} plates / {audit['step_count']} steps (Door+Servo={audit['door_step_count']}, "
        f"max_parts/step={audit['max_parts_per_step']}, pages={audit['total_pages']})",
        flush=True,
    )
    if args.audit_only:
        return 0

    cache_dir = pathlib.Path(args.cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    spec_path = cache_dir / "manual_spec.json"
    spec = build_render_spec(audit)
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[SPEC] Wrote {len(spec['render_jobs'])} Blender render jobs to {spec_path}", flush=True)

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
        print(f"[ALL DONE] {json.dumps(res, ensure_ascii=False)} in {time.time() - t0:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
