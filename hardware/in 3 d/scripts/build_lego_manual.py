"""LEGO19 — Canonical Generator for Vietnamese Lego-Style 3D Assembly Manual (v4).

Performs strict SSOT inventory auditing against `C:\\Users\\LENOVO\\Desktop\\in 3 d\\README.md`
(51 unique part types / 83 physical instances / 16 print plates), drives Blender 5.2 headless
(`blender_lego_render.py`) to render real STL geometry + KiCad PCB/electronic modules,
composes A4 landscape pages (2339x1654 px @ 200 DPI) in official LEGO instruction style,
exports identical PDF + per-page PNGs, and verifies PDF-vs-PNG pixel parity.

Usage:
    python "hardware/in 3 d/scripts/build_lego_manual.py" --audit-only
    python "hardware/in 3 d/scripts/build_lego_manual.py" --render-smoke
    python "hardware/in 3 d/scripts/build_lego_manual.py" --render-thumbnails
    python "hardware/in 3 d/scripts/build_lego_manual.py" --render-steps
    python "hardware/in 3 d/scripts/build_lego_manual.py" --compose
    python "hardware/in 3 d/scripts/build_lego_manual.py" --all
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys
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

DEFAULT_OUT_DIR = pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D")
DEFAULT_CACHE_DIR = pathlib.Path(r"C:\Users\LENOVO\datn-wt\agylego19_20261130\_render_cache")
PDF_FILENAME = "HUONG_DAN_LAP_MO_HINH_3D_LEGO_v4.pdf"

# A4 Landscape @ 200 DPI (297 x 210 mm)
PAGE_W = 2339
PAGE_H = 1654

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_SEMI = r"C:\Windows\Fonts\seguisb.ttf"

# Official LEGO-inspired clean studio palette
C_BG = (247, 249, 252)
C_WHITE = (255, 255, 255)
C_NAVY = (15, 36, 72)
C_BLUE = (37, 99, 235)
C_BLUE_LIGHT = (232, 241, 254)
C_BLUE_BORDER = (147, 197, 253)
C_ORANGE = (234, 88, 12)
C_ORANGE_BG = (255, 247, 237)
C_RED = (220, 38, 38)
C_EMERALD = (5, 150, 105)
C_EMERALD_BG = (236, 253, 245)
C_EMERALD_BORDER = (110, 231, 183)
C_SLATE = (51, 65, 85)
C_MUTED = (100, 116, 139)
C_BORDER = (203, 213, 225)
C_GREY_PART = (188, 196, 208)

# Consistent isometric cameras (house spans X=0..406, Y=0..390, Z=-14..150 mm)
CAM_ISO_MAIN = {
    "eye_mm": [585.0, -395.0, 445.0],
    "target_mm": [203.0, 195.0, 62.0],
    "ortho": True,
    "ortho_scale_mm": 645.0,
}
CAM_ISO_BASE = {
    "eye_mm": [560.0, -375.0, 465.0],
    "target_mm": [203.0, 185.0, 4.0],
    "ortho": True,
    "ortho_scale_mm": 595.0,
}
CAM_ISO_UNDERSIDE = {
    "eye_mm": [500.0, -355.0, -375.0],
    "target_mm": [203.0, 190.0, -6.0],
    "ortho": True,
    "ortho_scale_mm": 585.0,
}
CAM_ISO_FRONT_LEFT = {
    "eye_mm": [-185.0, -395.0, 440.0],
    "target_mm": [203.0, 195.0, 62.0],
    "ortho": True,
    "ortho_scale_mm": 645.0,
}
CAM_CLOSE_TECH = {
    "eye_mm": [300.0, -145.0, 220.0],
    "target_mm": [145.0, 98.0, 22.0],
    "ortho": True,
    "ortho_scale_mm": 270.0,
}
CAM_CLOSE_RELAYS = {
    "eye_mm": [375.0, -125.0, 215.0],
    "target_mm": [205.0, 96.0, 18.0],
    "ortho": True,
    "ortho_scale_mm": 265.0,
}
CAM_CLOSE_WALL_SENSORS = {
    "eye_mm": [355.0, 15.0, 225.0],
    "target_mm": [190.0, 225.0, 92.0],
    "ortho": True,
    "ortho_scale_mm": 255.0,
}
CAM_CLOSE_GARDEN = {
    "eye_mm": [520.0, -135.0, 235.0],
    "target_mm": [332.0, 95.0, 32.0],
    "ortho": True,
    "ortho_scale_mm": 275.0,
}
CAM_CLOSE_GARDEN_BACK = {
    "eye_mm": [460.0, 320.0, 195.0],
    "target_mm": [328.0, 118.0, 34.0],
    "ortho": True,
    "ortho_scale_mm": 235.0,
}
CAM_CLOSE_DOOR = {
    "eye_mm": [220.0, 18.0, 190.0],
    "target_mm": [95.0, 198.0, 62.0],
    "ortho": True,
    "ortho_scale_mm": 185.0,
}
CAM_CLOSE_SERVO_TOP = {
    "eye_mm": [190.0, 55.0, 195.0],
    "target_mm": [78.0, 198.0, 102.0],
    "ortho": True,
    "ortho_scale_mm": 125.0,
}
CAM_CLOSE_FASCIA = {
    "eye_mm": [295.0, -210.0, 165.0],
    "target_mm": [132.0, 32.0, 25.0],
    "ortho": True,
    "ortho_scale_mm": 325.0,
}
CAM_INSET_OVERVIEW = {
    "eye_mm": [560.0, -370.0, 420.0],
    "target_mm": [203.0, 195.0, 45.0],
    "ortho": True,
    "ortho_scale_mm": 590.0,
}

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
    "P07_SERVO_SHELF": ("P07", "Kệ Servo SG90 (cữ -2°/+92°)"),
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
    "SUP01B_T_CLIP_WALL": ("SUP01B", "Kẹp chữ T vách P06–P02"),
    "SUP02_CORNER_CLIP_LOW": ("SUP02", "Kẹp góc 90° thấp & vườn"),
    "SUP03_SEAM_U_CLIP": ("SUP03", "Kẹp chữ U khóa mối nối"),
    "SUP04_BASE_FOOT_CLIP": ("SUP04", "Chân đế góc nâng 11 mm"),
    "SUP05_P16_TENON_RISER": ("SUP05", "Trụ mộng nâng tấm P16"),
    "SUP05B_CARRIER_TENON_PEG": ("SUP05B", "Chốt mộng khóa khay mạch"),
    "SUP06_HUB_PCB_SNAP_CARRIER": ("SUP06", "Khay đàn hồi Hub PCB"),
    "SUP07_RELAY_SNAP_CADDY": ("SUP07", "Khay đàn hồi Relay 1 kênh"),
    "SUP08_PAM8403_SNAP_TRAY": ("SUP08", "Khay kẹp mạch PAM8403"),
    "SUP09_SPEAKER_SNAP_RETAINER": ("SUP09", "Ngàm ép giữ loa 28 mm"),
    "SUP10_DOOR_MORTISE_HINGE": ("SUP10", "Bản lề mộng 2 lá cửa chính"),
    "SUP10B_DOOR_HORN_COUPLER": ("SUP10B", "Ngàm chữ U kéo cửa SG90"),
    "SUP11_SG90_SNAP_SADDLE": ("SUP11", "Ngàm kẹp tai Servo SG90"),
    "SUP12_DHT11_SNAP_CRADLE": ("SUP12", "Giá cài cảm biến DHT11"),
    "SUP13_KY037_SNAP_CRADLE": ("SUP13", "Giá cài cảm biến KY-037"),
    "SUP14_LM393_SNAP_CRADLE": ("SUP14", "Giá cài mạch LM393"),
    "SUP15_WATER_TANK_LINER": ("SUP15", "Lòng bể nước chống thấm"),
    "SUP16_DC022_STRAIN_RELIEF": ("SUP16", "Vòng chống tuột giắc DC-022"),
    "SUP17_LED5MM_RETAINING_COLLAR": ("SUP17", "Vòng khóa LED 5 mm"),
    "SUP18_BUZZER_SNAP_COLLAR": ("SUP18", "Chụp giữ còi 5V TMB12A05"),
}

PHASE_NAMES = [
    "1. Nền",
    "2. Tường",
    "3. Khoang KT",
    "4. Vườn",
    "5. Cửa SG90",
    "6. Mặt nạ & Dây",
]

# 20 Numbered Lego Assembly Steps (exact sum of printed instances = 83, covering all 51 types)
STEPS: list[dict[str, Any]] = [
    {
        "step": 1,
        "phase": 0,
        "title": "Ghép 3 mảnh nền khoang kỹ thuật P01A",
        "caption": "Trượt khớp đuôi én trên mặt phẳng: ghép P01A (1/3) + (2/3) + (3/3) khít phẳng.",
        "new_keys": [
            "P01A_BASE_TECH_piece1of3#0",
            "P01A_BASE_TECH_piece2of3#0",
            "P01A_BASE_TECH_piece3of3#0",
        ],
        "new_modules": [],
        "camera": CAM_ISO_BASE,
        "arrows_3d": [
            {"start_mm": [110.0, 90.0, 22.0], "end_mm": [147.0, 90.0, 2.0]},
            {"start_mm": [290.0, 90.0, 22.0], "end_mm": [252.5, 90.0, 2.0]},
        ],
    },
    {
        "step": 2,
        "phase": 0,
        "title": "Ghép 6 mảnh nền nhà P01B",
        "caption": "Ghép mộng đuôi én hàng trước (1/6–3/6) và hàng sau (4/6–6/6), rồi khóa hai hàng vào nhau.",
        "new_keys": [
            "P01B_BASE_HOUSE_piece1of6#0",
            "P01B_BASE_HOUSE_piece2of6#0",
            "P01B_BASE_HOUSE_piece3of6#0",
            "P01B_BASE_HOUSE_piece4of6#0",
            "P01B_BASE_HOUSE_piece5of6#0",
            "P01B_BASE_HOUSE_piece6of6#0",
        ],
        "new_modules": [],
        "camera": CAM_ISO_BASE,
        "arrows_3d": [
            {"start_mm": [128.0, 215.0, 35.0], "end_mm": [128.0, 215.0, 2.0]},
            {"start_mm": [272.5, 215.0, 35.0], "end_mm": [272.5, 215.0, 2.0]},
            {"start_mm": [203.0, 305.0, 25.0], "end_mm": [203.0, 262.0, 2.0]},
        ],
    },
    {
        "step": 3,
        "phase": 0,
        "title": "Khóa nền bằng 2× P17 mặt dưới & 4× chân đế SUP04",
        "caption": "Lồng P01A + P01B, ép 2 thanh nối P17 từ mặt dưới và lồng 4 chân đế SUP04 vào 4 góc ngoài.",
        "new_keys": [
            "P17_BASE_JOINER#0",
            "P17_BASE_JOINER#1",
            "SUP04_BASE_FOOT_CLIP#0",
            "SUP04_BASE_FOOT_CLIP#1",
            "SUP04_BASE_FOOT_CLIP#2",
            "SUP04_BASE_FOOT_CLIP#3",
        ],
        "new_modules": [],
        "camera": CAM_ISO_UNDERSIDE,
        "inset_camera": CAM_ISO_BASE,
        "inset_label": "Mặt trên sau khi gắn chân đế",
        "arrows_3d": [
            {"start_mm": [100.0, 174.0, -52.0], "end_mm": [100.0, 174.0, -10.0]},
            {"start_mm": [306.0, 174.0, -52.0], "end_mm": [306.0, 174.0, -10.0]},
            {"start_mm": [-22.0, -22.0, -42.0], "end_mm": [5.0, 5.0, -12.0]},
            {"start_mm": [428.0, -22.0, -42.0], "end_mm": [400.0, 5.0, -12.0]},
        ],
    },
    {
        "step": 4,
        "phase": 0,
        "title": "Kẹp 3× SUP03 gia cố mép nối nền",
        "caption": "Trượt 3 kẹp chữ U SUP03 vào 3 đầu mối nối đuôi én dọc mép ngoài nền P01A và P01B (5 kẹp còn lại khóa tường ở Bước 5, 7, 19).",
        "new_keys": [
            "SUP03_SEAM_U_CLIP#5",
            "SUP03_SEAM_U_CLIP#6",
            "SUP03_SEAM_U_CLIP#7",
        ],
        "new_modules": [],
        "camera": CAM_ISO_BASE,
        "arrows_3d": [
            {"start_mm": [147.0, -42.0, 0.0], "end_mm": [147.0, -4.0, 0.0]},
            {"start_mm": [252.5, -42.0, 0.0], "end_mm": [252.5, -4.0, 0.0]},
            {"start_mm": [-42.0, 261.6, 0.0], "end_mm": [-4.0, 261.6, 0.0]},
        ],
    },
    {
        "step": 5,
        "phase": 1,
        "title": "Ghép tường sau P02 (3 mảnh), khóa 2× SUP03 & cắm nền",
        "caption": "Ghép đuôi én P02 (1/3–3/3), trượt 2 kẹp SUP03 khóa đỉnh mối nối, rồi cắm thẳng xuống rãnh sau P01B.",
        "new_keys": [
            "P02_WALL_BACK_piece1of3#0",
            "P02_WALL_BACK_piece2of3#0",
            "P02_WALL_BACK_piece3of3#0",
            "SUP03_SEAM_U_CLIP#0",
            "SUP03_SEAM_U_CLIP#1",
        ],
        "new_modules": [],
        "camera": CAM_ISO_MAIN,
        "arrows_3d": [
            {"start_mm": [132.0, 380.0, 195.0], "end_mm": [132.0, 380.0, 152.0]},
            {"start_mm": [227.5, 380.0, 195.0], "end_mm": [227.5, 380.0, 152.0]},
            {"start_mm": [320.0, 380.0, 190.0], "end_mm": [320.0, 380.0, 152.0]},
        ],
    },
    {
        "step": 6,
        "phase": 1,
        "title": "Dựng vách giữa P06, tường trái P03 & tường phải P04",
        "caption": "Cắm thẳng mộng răng lược của P06, P03 và P04 xuống rãnh nền P01B, khớp ngàm với tường sau P02.",
        "new_keys": [
            "P06_WALL_MID#0",
            "P03_WALL_LEFT#0",
            "P04_WALL_RIGHT#0",
        ],
        "new_modules": [],
        "camera": CAM_ISO_MAIN,
        "arrows_3d": [
            {"start_mm": [12.0, 285.0, 195.0], "end_mm": [12.0, 285.0, 152.0]},
            {"start_mm": [200.0, 285.0, 195.0], "end_mm": [200.0, 285.0, 152.0]},
            {"start_mm": [395.0, 285.0, 195.0], "end_mm": [395.0, 285.0, 152.0]},
        ],
    },
    {
        "step": 7,
        "phase": 1,
        "title": "Ghép tường trước P05 (3 mảnh), khóa 2× SUP03 & cắm nền",
        "caption": "Ghép đuôi én P05 (1/3–3/3), trượt 2 kẹp SUP03 khóa đỉnh mối nối, rồi cắm xuống rãnh trước P01B.",
        "new_keys": [
            "P05_WALL_FRONT_piece1of3#0",
            "P05_WALL_FRONT_piece2of3#0",
            "P05_WALL_FRONT_piece3of3#0",
            "SUP03_SEAM_U_CLIP#2",
            "SUP03_SEAM_U_CLIP#3",
        ],
        "new_modules": [],
        "camera": CAM_ISO_MAIN,
        "arrows_3d": [
            {"start_mm": [65.0, 193.5, 165.0], "end_mm": [65.0, 193.5, 125.0]},
            {"start_mm": [195.0, 193.5, 190.0], "end_mm": [195.0, 193.5, 152.0]},
            {"start_mm": [283.0, 193.5, 78.0], "end_mm": [283.0, 193.5, 38.0]},
        ],
    },
    {
        "step": 8,
        "phase": 1,
        "title": "Khóa khung tường: 2× SUP01, 1× SUP01B & 2× SUP02",
        "caption": "Trượt từ trên xuống 2 kẹp góc cao SUP01, 1 kẹp chữ T SUP01B (P02–P06) và 2 kẹp góc thấp SUP02 ở mặt tiền.",
        "new_keys": [
            "SUP01_CORNER_CLIP_WALL#0",
            "SUP01_CORNER_CLIP_WALL#1",
            "SUP01B_T_CLIP_WALL#0",
            "SUP02_CORNER_CLIP_LOW#0",
            "SUP02_CORNER_CLIP_LOW#1",
        ],
        "new_modules": [],
        "camera": CAM_ISO_MAIN,
        "arrows_3d": [
            {"start_mm": [12.0, 380.0, 188.0], "end_mm": [12.0, 380.0, 152.0]},
            {"start_mm": [200.0, 380.0, 188.0], "end_mm": [200.0, 380.0, 152.0]},
            {"start_mm": [395.0, 380.0, 188.0], "end_mm": [395.0, 380.0, 152.0]},
            {"start_mm": [12.0, 193.0, 72.0], "end_mm": [12.0, 193.0, 38.0]},
            {"start_mm": [395.0, 193.0, 72.0], "end_mm": [395.0, 193.0, 38.0]},
        ],
    },
    {
        "step": 9,
        "phase": 2,
        "title": "Lắp cụm nâng PCB Hub: 4× SUP05, P16, 4× SUP05B & SUP06",
        "caption": "Cắm 4 trụ SUP05 xuống P01A, đặt tấm đế P16, cài 4 chốt vuông SUP05B rồi ấn khay đàn hồi SUP06 lên trên.",
        "new_keys": [
            "SUP05_P16_TENON_RISER#0",
            "SUP05_P16_TENON_RISER#1",
            "SUP05_P16_TENON_RISER#2",
            "SUP05_P16_TENON_RISER#3",
            "P16_PCB_PLATE#0",
            "SUP05B_CARRIER_TENON_PEG#0",
            "SUP05B_CARRIER_TENON_PEG#1",
            "SUP05B_CARRIER_TENON_PEG#2",
            "SUP05B_CARRIER_TENON_PEG#3",
            "SUP06_HUB_PCB_SNAP_CARRIER#0",
        ],
        "new_modules": [],
        "camera": CAM_CLOSE_TECH,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [52.0, 44.0, -3.0], "max": [192.0, 164.0, 30.0]},
        "arrows_3d": [
            {"start_mm": [122.0, 104.0, 62.0], "end_mm": [122.0, 104.0, 24.0]},
            {"start_mm": [64.0, 56.0, 36.0], "end_mm": [64.0, 56.0, 10.0]},
            {"start_mm": [180.0, 152.0, 36.0], "end_mm": [180.0, 152.0, 10.0]},
        ],
    },
    {
        "step": 10,
        "phase": 2,
        "title": "Lắp mô-đun: PCB Hub DIY v3.1 & NodeMCU ESP8266 v2",
        "caption": "Ấn bo PCB Hub v3.1 (100×80 mm) khớp 4 chốt đàn hồi SUP06; cắm NodeMCU v2 vào U1/U2 sao cho cổng Micro-USB hướng ra trước.",
        "new_keys": [],
        "new_modules": ["HW_PCB", "HW_NODEMCU"],
        "module_labels": ["PCB Hub DIY v3.1 (100×80)", "NodeMCU ESP8266 v2"],
        "camera": CAM_CLOSE_TECH,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [55.0, 48.0, 6.0], "max": [185.0, 158.0, 42.0]},
        "arrows_3d": [
            {"start_mm": [122.0, 104.0, 74.0], "end_mm": [122.0, 104.0, 36.0]},
            {"start_mm": [122.0, 78.0, 32.0], "end_mm": [122.0, 42.0, 32.0]},
        ],
    },
    {
        "step": 11,
        "phase": 2,
        "title": "Lắp 2× Relay (SUP07), PAM8403 (SUP08) & 6× chốt SUP05B",
        "caption": "Cắm 6 chốt SUP05B xuống P01A, cài 2× SUP07 và SUP08; ấn Relay 1 (Bơm D6), Relay 2 (Nguồn loa D7) và PAM8403 vào ngàm.",
        "new_keys": [
            "SUP05B_CARRIER_TENON_PEG#4",
            "SUP05B_CARRIER_TENON_PEG#5",
            "SUP05B_CARRIER_TENON_PEG#6",
            "SUP05B_CARRIER_TENON_PEG#7",
            "SUP05B_CARRIER_TENON_PEG#8",
            "SUP05B_CARRIER_TENON_PEG#9",
            "SUP07_RELAY_SNAP_CADDY#0",
            "SUP07_RELAY_SNAP_CADDY#1",
            "SUP08_PAM8403_SNAP_TRAY#0",
        ],
        "new_modules": ["HW_RELAY1", "HW_RELAY2", "HW_PAM8403"],
        "module_labels": ["Relay 1 xanh (Bơm D6)", "Relay 2 đỏ (Nguồn loa D7)", "Mạch khuếch đại PAM8403"],
        "camera": CAM_CLOSE_RELAYS,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [195.0, 36.0, -3.0], "max": [258.0, 158.0, 32.0]},
        "arrows_3d": [
            {"start_mm": [226.0, 136.0, 56.0], "end_mm": [226.0, 136.0, 27.0]},
            {"start_mm": [226.0, 92.0, 56.0], "end_mm": [226.0, 92.0, 27.0]},
            {"start_mm": [224.0, 52.0, 38.0], "end_mm": [224.0, 52.0, 10.0]},
        ],
    },
    {
        "step": 12,
        "phase": 2,
        "title": "Lắp LED 5 mm, Còi 5V & cảm biến tường (P05, P06)",
        "caption": "Gắn 2× LED 5 mm (SUP17) và DHT11 (SUP12) lên vách P06; gắn Còi 5V (SUP18) và cảm biến âm thanh KY-037 (SUP13) lên P05.",
        "new_keys": [
            "SUP17_LED5MM_RETAINING_COLLAR#0",
            "SUP17_LED5MM_RETAINING_COLLAR#1",
            "SUP12_DHT11_SNAP_CRADLE#0",
            "SUP18_BUZZER_SNAP_COLLAR#0",
            "SUP13_KY037_SNAP_CRADLE#0",
        ],
        "new_modules": ["HW_LED_LR", "HW_LED_BR", "HW_DHT11", "HW_BUZZER", "HW_KY037"],
        "module_labels": ["2× LED 5 mm (D0/D4)", "DHT11 (D2)", "Còi 5V (D8)", "KY-037 (D5)"],
        "camera": CAM_CLOSE_WALL_SENSORS,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [145.0, 188.0, 12.0], "max": [225.0, 305.0, 145.0]},
        "arrows_3d": [
            {"start_mm": [200.0, 162.0, 126.0], "end_mm": [200.0, 190.0, 126.0]},
            {"start_mm": [168.0, 162.0, 26.0], "end_mm": [168.0, 192.0, 26.0]},
            {"start_mm": [232.0, 258.0, 126.0], "end_mm": [205.0, 258.0, 126.0]},
            {"start_mm": [162.0, 286.0, 92.0], "end_mm": [191.0, 286.0, 92.0]},
        ],
    },
    {
        "step": 13,
        "phase": 3,
        "title": "Dựng hộp vườn P09–P13 & khóa 4× kẹp góc SUP02",
        "caption": "Cắm 5 vách vườn P09, P10, P11, P12, P13 xuống rãnh nền P01A; trượt 4 kẹp góc SUP02 khóa đỉnh 4 góc.",
        "new_keys": [
            "P09_GARDEN_LEFT#0",
            "P10_WATER_DIVIDER#0",
            "P11_GARDEN_RIGHT#0",
            "P12_GARDEN_FRONT#0",
            "P13_GARDEN_BACK#0",
            "SUP02_CORNER_CLIP_LOW#2",
            "SUP02_CORNER_CLIP_LOW#3",
            "SUP02_CORNER_CLIP_LOW#4",
            "SUP02_CORNER_CLIP_LOW#5",
        ],
        "new_modules": [],
        "camera": CAM_CLOSE_GARDEN,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [260.0, 20.0, -3.0], "max": [402.0, 160.0, 62.0]},
        "arrows_3d": [
            {"start_mm": [266.0, 26.0, 95.0], "end_mm": [266.0, 26.0, 58.0]},
            {"start_mm": [395.0, 26.0, 92.0], "end_mm": [395.0, 26.0, 52.0]},
            {"start_mm": [395.0, 152.0, 92.0], "end_mm": [395.0, 152.0, 52.0]},
            {"start_mm": [318.0, 89.0, 95.0], "end_mm": [318.0, 89.0, 58.0]},
        ],
    },
    {
        "step": 14,
        "phase": 3,
        "title": "Lắp mạch LM393 (SUP14) & cầu đầu dò ẩm đất P14 + YL-69",
        "caption": "Cài giá SUP14 + mạch LM393 ở mặt sau khô của P13; đặt cầu P14 lên miệng khoang đất và thả đầu dò YL-69 qua rãnh.",
        "new_keys": [
            "SUP14_LM393_SNAP_CRADLE#0",
            "P14_SOIL_BRIDGE#0",
        ],
        "new_modules": ["HW_LM393", "HW_SOIL_PROBE"],
        "module_labels": ["Mạch so sánh LM393 (A0)", "Đầu dò ẩm đất YL-69"],
        "camera": CAM_CLOSE_GARDEN_BACK,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [265.0, 22.0, 0.0], "max": [400.0, 170.0, 68.0]},
        "arrows_3d": [
            {"start_mm": [292.0, 192.0, 24.0], "end_mm": [292.0, 163.0, 24.0]},
            {"start_mm": [358.0, 89.0, 96.0], "end_mm": [358.0, 89.0, 62.0]},
        ],
    },
    {
        "step": 15,
        "phase": 3,
        "title": "Thả bể chống thấm SUP15 & đặt Bơm chìm 5V",
        "caption": "Đặt lòng bể liền khối SUP15 (4 lớp đáy kín nước, không cần keo) vào khoang trái vườn và đặt bơm chìm 5V bên trong.",
        "new_keys": [
            "SUP15_WATER_TANK_LINER#0",
        ],
        "new_modules": ["HW_PUMP"],
        "module_labels": ["Bơm chìm mini 5V (J2)"],
        "camera": CAM_CLOSE_GARDEN,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [264.0, 24.0, 0.0], "max": [322.0, 154.0, 58.0]},
        "arrows_3d": [
            {"start_mm": [292.0, 89.0, 96.0], "end_mm": [292.0, 89.0, 48.0]},
        ],
    },
    {
        "step": 16,
        "phase": 4,
        "title": "Lắp bản lề 2× SUP10, ngàm SUP10B & cánh cửa P08",
        "caption": "Cắm 2 bản lề SUP10 vào khung cửa P05 (Z=18, Z=78 mm) và cánh cửa P08; gắn ngàm chữ U SUP10B lên đỉnh cửa P08.",
        "new_keys": [
            "SUP10_DOOR_MORTISE_HINGE#0",
            "SUP10_DOOR_MORTISE_HINGE#1",
            "SUP10B_DOOR_HORN_COUPLER#0",
            "P08_DOOR_LEAF#0",
        ],
        "new_modules": [],
        "camera": CAM_CLOSE_DOOR,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [50.0, 185.0, 0.0], "max": [145.0, 215.0, 118.0]},
        "arrows_3d": [
            {"start_mm": [77.0, 162.0, 18.0], "end_mm": [77.0, 192.0, 18.0]},
            {"start_mm": [77.0, 162.0, 78.0], "end_mm": [77.0, 192.0, 78.0]},
            {"start_mm": [88.0, 195.0, 128.0], "end_mm": [88.0, 195.0, 106.0]},
        ],
    },
    {
        "step": 17,
        "phase": 4,
        "title": "Lắp kệ Servo P07, Servo SG90 lật ngược & ngàm SUP11",
        "caption": "Cắm kệ P07 lên đỉnh khung cửa P05 (2 cữ chặn -2°/+92° đúc liền mặt dưới), đặt SG90 đồng trục và khóa bằng SUP11.",
        "new_keys": [
            "P07_SERVO_SHELF#0",
            "SUP11_SG90_SNAP_SADDLE#0",
        ],
        "new_modules": ["HW_SG90"],
        "module_labels": ["Servo SG90 9g (D1 · J3)"],
        "camera": CAM_CLOSE_SERVO_TOP,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [45.0, 185.0, 90.0], "max": [125.0, 222.0, 136.0]},
        "arrows_3d": [
            {"start_mm": [71.5, 201.5, 148.0], "end_mm": [71.5, 201.5, 129.0]},
            {"start_mm": [71.5, 166.0, 110.0], "end_mm": [71.5, 194.0, 110.0]},
        ],
    },
    {
        "step": 18,
        "phase": 4,
        "title": "Khớp tay đòn SG90 về 0° vào ngàm SUP10B & luồn dây",
        "caption": "Đưa SG90 về 0° (cửa đóng), cài tay đòn trắng lọt rãnh chữ U SUP10B, thử mở 0°→90° không cấn và luồn dây qua Cable_Servo_D1.",
        "new_keys": [],
        "new_modules": ["HW_SG90_HORN"],
        "module_labels": ["Tay đòn trắng SG90 (kèm servo)"],
        "camera": CAM_CLOSE_SERVO_TOP,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [60.0, 186.0, 88.0], "max": [112.0, 214.0, 122.0]},
        "arrows_3d": [
            {"start_mm": [85.0, 174.0, 100.0], "end_mm": [85.0, 196.0, 100.0]},
            {"start_mm": [108.0, 186.0, 102.0], "end_mm": [108.0, 160.0, 88.0]},
        ],
    },
    {
        "step": 19,
        "phase": 5,
        "title": "Ghép mặt nạ P15, Loa Ø28 mm (SUP09) & Giắc DC-022 (SUP16)",
        "caption": "Ghép P15 (1/2 + 2/2) khóa bằng 1× SUP03, lắp Loa sau lưới (SUP09), luồn DC-022 khóa sau bằng SUP16, rồi cắm vào rãnh trước P01A.",
        "new_keys": [
            "P15_TECH_FASCIA_piece1of2#0",
            "P15_TECH_FASCIA_piece2of2#0",
            "SUP03_SEAM_U_CLIP#4",
            "SUP09_SPEAKER_SNAP_RETAINER#0",
            "SUP16_DC022_STRAIN_RELIEF#0",
        ],
        "new_modules": ["HW_SPEAKER", "HW_DC_JACK"],
        "module_labels": ["Loa mini Ø28 mm", "Giắc nguồn DC-022 (5V 2A)"],
        "camera": CAM_CLOSE_FASCIA,
        "inset_camera": CAM_INSET_OVERVIEW,
        "locator_box_mm": {"min": [4.0, 4.0, -3.0], "max": [262.0, 35.0, 58.0]},
        "arrows_3d": [
            {"start_mm": [30.0, -25.0, 22.0], "end_mm": [30.0, 8.0, 22.0]},
            {"start_mm": [138.0, 11.5, 76.0], "end_mm": [138.0, 11.5, 48.0]},
            {"start_mm": [223.0, 42.0, 26.0], "end_mm": [223.0, 20.0, 26.0]},
        ],
    },
    {
        "step": 20,
        "phase": 5,
        "title": "Định tuyến 40 dây nối (≤ 30 cm) & tham chiếu sơ đồ mạch",
        "caption": "Luồn bó dây theo các lỗ chờ trên P05/P15 về cổng J1–J15 trên PCB Hub. Xem chi tiết từng dây tại docs/HARDWARE_BUILD_GUIDE.md, WIRING_TABLE.md và /wokwi.",
        "new_keys": [],
        "new_modules": [],
        "show_wires": True,
        "camera": CAM_ISO_MAIN,
        "pins_3d": [
            {"text": "DC-022 qua P15 → J1 (5V 2A)", "color": "power", "xyz_mm": [30.0, 18.0, 24.0]},
            {"text": "Cable_Servo_D1 (P05) → J3", "color": "servo", "xyz_mm": [77.0, 195.0, 108.0]},
            {"text": "LED D0/D4 & Còi D8 → J4–J6", "color": "lights", "xyz_mm": [200.0, 228.0, 126.0]},
            {"text": "Relay 1 & Bơm → J2, J7–J8", "color": "pump", "xyz_mm": [265.0, 120.0, 32.0]},
            {"text": "Relay 2, PAM8403, Loa → J9–J12", "color": "audio", "xyz_mm": [224.0, 62.0, 22.0]},
            {"text": "DHT11, LM393, KY-037 → J13–J15", "color": "sensors", "xyz_mm": [288.0, 158.0, 28.0]},
        ],
        "arrows_3d": [],
    },
]


def load_font(size: int, bold: bool = False, semi: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else (FONT_SEMI if semi else FONT_REG)
    if pathlib.Path(path).exists():
        return ImageFont.truetype(path, size)
    return ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", size)


def audit_ssot() -> dict[str, Any]:
    """Gate G0: Strictly verify 51 unique types, 83 instances, 16 plates against Desktop README.md."""
    errors: list[str] = []

    if not DESKTOP_README.exists():
        errors.append(f"Missing Desktop README SSOT: {DESKTOP_README}")
        return {"passed": False, "errors": errors}

    readme_txt = DESKTOP_README.read_text(encoding="utf-8")
    # Parse table rows from Desktop README section 3: | `01` | `01_PLATE01_base.3mf` | ... | `1` |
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

    # Verify build_meta/*.json and parts/*.stl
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

    # Verify step plan accounts for EVERY SINGLE ONE of the 83 printed instances exactly once
    expected_keys: set[str] = set()
    for pid, qty in plate_part_qty.items():
        for i in range(qty):
            expected_keys.add(f"{pid}#{i}")

    seen_keys: list[str] = []
    for st in STEPS:
        seen_keys.extend(st["new_keys"])
    seen_set = set(seen_keys)
    if len(seen_keys) != 83 or len(seen_set) != 83:
        errors.append(f"Step breakdown total keys={len(seen_keys)}, unique={len(seen_set)} (expected 83)")
    missing_in_steps = sorted(expected_keys - seen_set)
    extra_in_steps = sorted(seen_set - expected_keys)
    if missing_in_steps:
        errors.append(f"Missing instances in steps: {missing_in_steps}")
    if extra_in_steps:
        errors.append(f"Unknown instances in steps: {extra_in_steps}")

    # Verify Desktop vs repo plate MD5 integrity (read-only)
    md5_mismatches = []
    for f in sorted(DESKTOP_KIT_DIR.glob("PLATE*.3mf")):
        rf = PLATES_DIR / f.name
        if not rf.exists() or hashlib.md5(f.read_bytes()).hexdigest() != hashlib.md5(rf.read_bytes()).hexdigest():
            md5_mismatches.append(f.name)
    if md5_mismatches:
        errors.append(f"Desktop vs repo .3mf MD5 mismatch: {md5_mismatches}")

    # Build ordered inventory list (P01A..P17 then SUP01..SUP18)
    def sort_key(pid: str) -> tuple[int, str]:
        return (0 if pid.startswith("P") else 1, pid)

    inventory: list[dict[str, Any]] = []
    for pid in sorted(plate_part_qty.keys(), key=sort_key):
        pl_counts: dict[int, int] = {}
        for pl_num, _pl_id in part_plate_map[pid]:
            pl_counts[pl_num] = pl_counts.get(pl_num, 0) + 1
        plate_tags = [f"{n:02d}(×{c})" if c > 1 else f"{n:02d}" for n, c in sorted(pl_counts.items())]
        short_id, vi_short = PART_SHORT_VI[pid]
        inventory.append({
            "part_id": pid,
            "short_id": short_id,
            "vi_short": vi_short,
            "kind": metas[pid]["kind"],
            "qty": plate_part_qty[pid],
            "plates_str": "Bàn " + ", ".join(plate_tags),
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
        "inventory": inventory,
    }


def build_render_spec(audit: dict[str, Any]) -> dict[str, Any]:
    """Generate the exact render job list for blender_lego_render.py."""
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
            "width": 1750,
            "height": 1120,
            "samples": 24,
            "line_px": 1.0,
            "prev_keys": all_83_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_MAIN,
            "arrows_3d": [],
        },
        {
            "job_id": "final_front_right",
            "style": "hero",
            "width": 1080,
            "height": 900,
            "samples": 24,
            "line_px": 1.0,
            "prev_keys": all_83_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_MAIN,
            "arrows_3d": [],
        },
        {
            "job_id": "final_front_left",
            "style": "hero",
            "width": 1080,
            "height": 900,
            "samples": 24,
            "line_px": 1.0,
            "prev_keys": all_83_keys,
            "new_keys": [],
            "prev_modules": all_modules,
            "new_modules": [],
            "camera": CAM_ISO_FRONT_LEFT,
            "arrows_3d": [],
        },
    ]

    cum_keys: list[str] = []
    cum_mods: list[str] = []
    for st in STEPS:
        sn = st["step"]
        nk = st["new_keys"]
        nm = st["new_modules"]
        jobs.append({
            "job_id": f"step_{sn:02d}",
            "style": "step",
            "width": 1680,
            "height": 1180,
            "samples": 20,
            "line_px": 1.05,
            "prev_keys": list(cum_keys),
            "new_keys": list(nk),
            "prev_modules": list(cum_mods),
            "new_modules": list(nm),
            "show_wires": bool(st.get("show_wires", False)),
            "camera": st["camera"],
            "arrows_3d": st.get("arrows_3d", []),
            "pins_3d": st.get("pins_3d", []),
        })
        if "inset_camera" in st:
            inset_job: dict[str, Any] = {
                "job_id": f"step_{sn:02d}_inset",
                "style": "step",
                "width": 520,
                "height": 370,
                "samples": 16,
                "line_px": 0.85,
                "prev_keys": list(cum_keys),
                "new_keys": list(nk),
                "prev_modules": list(cum_mods),
                "new_modules": list(nm),
                "camera": st["inset_camera"],
                "arrows_3d": [],
            }
            if "locator_box_mm" in st:
                inset_job["locator_box_mm"] = st["locator_box_mm"]
            jobs.append(inset_job)

        cum_keys.extend(nk)
        cum_mods.extend(nm)

    return {"render_jobs": jobs}


def run_blender(spec_path: pathlib.Path, cache_dir: pathlib.Path, mode: str) -> None:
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
    print(f"[BLENDER] Running mode={mode} ...", flush=True)
    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Blender mode={mode} failed with exit code {proc.returncode}")


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    color: tuple[int, int, int] = C_RED,
    width: int = 8,
    head_len: int = 28,
    head_w: int = 20,
) -> None:
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 12.0:
        return
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux

    # Shorten shaft so arrowhead tip lands cleanly at (x1, y1)
    sx1 = x1 - ux * (head_len * 0.72)
    sy1 = y1 - uy * (head_len * 0.72)
    tri = [
        (x1, y1),
        (x1 - ux * head_len + px * (head_w / 2.0), y1 - uy * head_len + py * (head_w / 2.0)),
        (x1 - ux * head_len - px * (head_w / 2.0), y1 - uy * head_len - py * (head_w / 2.0)),
    ]
    # Crisp white halo for high contrast over any 3D surface
    draw.line([(x0, y0), (sx1, sy1)], fill=C_WHITE, width=width + 6)
    tri_halo = [
        (x1 + ux * 3, y1 + uy * 3),
        (x1 - ux * (head_len + 3) + px * (head_w / 2.0 + 4), y1 - uy * (head_len + 3) + py * (head_w / 2.0 + 4)),
        (x1 - ux * (head_len + 3) - px * (head_w / 2.0 + 4), y1 - uy * (head_len + 3) - py * (head_w / 2.0 + 4)),
    ]
    draw.polygon(tri_halo, fill=C_WHITE)
    draw.line([(x0, y0), (sx1, sy1)], fill=color, width=width)
    draw.polygon(tri, fill=color)


def paste_fit(canvas_img: Image.Image, src_path: pathlib.Path, box: tuple[int, int, int, int], pad: int = 0) -> tuple[int, int, float, int, int]:
    """Paste RGBA image centered inside box (x0,y0,x1,y1); returns (ox, oy, scale, nw, nh)."""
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


def draw_footer(draw: ImageDraw.ImageDraw, page_num: int, total_pages: int, left_text: str) -> None:
    f_foot = load_font(22, semi=True)
    f_pg = load_font(26, bold=True)
    draw.line([(54, PAGE_H - 66), (PAGE_W - 54, PAGE_H - 66)], fill=C_BORDER, width=2)
    draw.text((58, PAGE_H - 50), left_text, fill=C_MUTED, font=f_foot)
    pg_str = f"Trang {page_num:02d} / {total_pages:02d}"
    bb = draw.textbbox((0, 0), pg_str, font=f_pg)
    draw.text((PAGE_W - 58 - (bb[2] - bb[0]), PAGE_H - 53), pg_str, fill=C_NAVY, font=f_pg)


def compose_cover_page(cache_dir: pathlib.Path, total_pages: int) -> Image.Image:
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    # Top LEGO-style navy header banner
    draw.rounded_rectangle([42, 38, PAGE_W - 42, 275], radius=26, fill=C_NAVY)
    # Accent yellow-orange LEGO stripe at bottom of header
    draw.rectangle([42, 258, PAGE_W - 42, 275], fill=C_ORANGE)

    f_kicker = load_font(26, bold=True)
    f_title = load_font(56, bold=True)
    f_sub = load_font(28, semi=True)
    draw.text((84, 62), "SMART HOME VOICE AI · BỘ IN 3D KHỚP MỘNG TỰ KHÓA (v4)", fill=(147, 197, 253), font=f_kicker)
    draw.text((84, 108), "HƯỚNG DẪN LẮP MÔ HÌNH NHÀ THÔNG MINH KHỚP MỘNG", fill=C_WHITE, font=f_title)
    draw.text((84, 192), "Sách hướng dẫn lắp ghép từng bước kiểu LEGO · 100% khớp mộng tự khóa, không ốc vít, không keo dán", fill=(226, 232, 240), font=f_sub)

    # Version pill on top-right
    draw.rounded_rectangle([PAGE_W - 245, 76, PAGE_W - 84, 178], radius=20, fill=C_ORANGE)
    f_v = load_font(52, bold=True)
    bb = draw.textbbox((0, 0), "v4", font=f_v)
    draw.text((PAGE_W - 245 + (161 - (bb[2] - bb[0])) // 2, 92), "v4", fill=C_WHITE, font=f_v)

    # White showcase stage for hero isometric render
    draw.rounded_rectangle([42, 304, PAGE_W - 42, 1375], radius=28, fill=C_WHITE, outline=C_BORDER, width=3)
    hero_png = cache_dir / "renders" / "cover_hero.png"
    paste_fit(img, hero_png, (70, 320, PAGE_W - 70, 1360), pad=10)

    # 4 crisp spec badges along bottom
    specs = [
        ("16 BÀN IN", "PLATE01–PLATE16 (IN_LAN_LUOT)", C_BLUE),
        ("51 LOẠI / 83 CHI TIẾT", "30 tấm vỏ + 21 kẹp & ngàm đỡ", C_NAVY),
        ("0 ỐC VÍT · 0 KEO", "100% mộng đuôi én, răng lược, snap-fit", C_ORANGE),
        ("14 MÔ-ĐUN + PCB HUB", "40 dây nối ≤ 30 cm · 0% support", C_EMERALD),
    ]
    card_w = (PAGE_W - 84 - 3 * 24) // 4
    y0, y1 = 1404, 1560
    f_big = load_font(32, bold=True)
    f_sm = load_font(22, semi=True)
    for idx, (head, desc, col) in enumerate(specs):
        x0 = 42 + idx * (card_w + 24)
        x1 = x0 + card_w
        draw.rounded_rectangle([x0, y0, x1, y1], radius=18, fill=C_WHITE, outline=col, width=3)
        draw.rectangle([x0, y0 + 18, x0 + 12, y1 - 18], fill=col)
        draw.text((x0 + 28, y0 + 24), head, fill=col, font=f_big)
        draw.text((x0 + 28, y0 + 82), desc, fill=C_SLATE, font=f_sm)

    draw_footer(draw, 1, total_pages, "Nguồn hình học thực: hardware/in 3 d/parts (51 STL) · SSOT: Desktop\\in 3 d\\README.md")
    return img


def compose_inventory_pages(audit: dict[str, Any], cache_dir: pathlib.Path, total_pages: int) -> list[Image.Image]:
    """3 pages (Pages 2..4), 6x3 = 18 slots/page -> covers all 51 printed part types + electronics box."""
    inv = audit["inventory"]
    pages: list[Image.Image] = []
    cols, rows = 6, 3
    per_page = cols * rows
    thumb_dir = cache_dir / "thumbs"

    f_hdr = load_font(40, bold=True)
    f_sub = load_font(24, semi=True)
    f_code = load_font(24, bold=True)
    f_name = load_font(18, semi=True)
    f_qty = load_font(26, bold=True)
    f_plate = load_font(18, bold=True)

    for p_idx in range(3):
        chunk = inv[p_idx * per_page : (p_idx + 1) * per_page]
        img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
        draw = ImageDraw.Draw(img)

        # Header bar
        draw.rounded_rectangle([42, 34, PAGE_W - 42, 134], radius=18, fill=C_NAVY)
        draw.text((74, 52), f"DANH MỤC KIỂM KÊ 83 CHI TIẾT IN 3D (PHẦN {p_idx + 1}/3)", fill=C_WHITE, font=f_hdr)
        badge_txt = "SSOT: 51 loại · 83 bản thể · 16 bàn in"
        bb = draw.textbbox((0, 0), badge_txt, font=f_sub)
        bx0 = PAGE_W - 76 - (bb[2] - bb[0]) - 36
        draw.rounded_rectangle([bx0, 56, PAGE_W - 70, 110], radius=14, fill=C_ORANGE)
        draw.text((bx0 + 18, 66), badge_txt, fill=C_WHITE, font=f_sub)

        # Grid geometry
        gx0, gy0 = 42, 158
        gap_x, gap_y = 18, 18
        cw = (PAGE_W - 84 - (cols - 1) * gap_x) // cols
        ch = (PAGE_H - 92 - gy0 - (rows - 1) * gap_y) // rows

        for i, item in enumerate(chunk):
            r = i // cols
            c = i % cols
            x0 = gx0 + c * (cw + gap_x)
            y0 = gy0 + r * (ch + gap_y)
            x1, y1 = x0 + cw, y0 + ch

            is_panel = item["kind"] == "panel"
            accent = C_BLUE if is_panel else C_ORANGE
            draw.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=C_WHITE, outline=C_BORDER, width=2)
            # Top accent bar
            draw.rounded_rectangle([x0 + 1, y0 + 1, x1 - 1, y0 + 44], radius=14, fill=C_BLUE_LIGHT if is_panel else C_ORANGE_BG)
            draw.text((x0 + 14, y0 + 8), item["short_id"], fill=C_NAVY, font=f_code)

            # Quantity pill (xN)
            q_txt = f"×{item['qty']}"
            qbb = draw.textbbox((0, 0), q_txt, font=f_qty)
            qw = (qbb[2] - qbb[0]) + 22
            draw.rounded_rectangle([x1 - qw - 10, y0 + 6, x1 - 10, y0 + 40], radius=10, fill=accent)
            draw.text((x1 - qw + 1, y0 + 5), q_txt, fill=C_WHITE, font=f_qty)

            # Real STL thumbnail
            tpath = thumb_dir / f"{item['part_id']}.png"
            if tpath.exists():
                paste_fit(img, tpath, (x0 + 10, y0 + 48, x1 - 10, y1 - 88), pad=4)

            # Name & plate assignment
            draw.line([(x0 + 12, y1 - 84), (x1 - 12, y1 - 84)], fill=(226, 232, 240), width=1)
            draw.text((x0 + 12, y1 - 76), item["vi_short"], fill=C_SLATE, font=f_name)
            draw.rounded_rectangle([x0 + 12, y1 - 44, x1 - 12, y1 - 12], radius=8, fill=(241, 245, 249))
            draw.text((x0 + 20, y1 - 40), item["plates_str"], fill=C_NAVY, font=f_plate)

        # On Page 4 (last inventory page), use the remaining 3 empty bottom-right slots for the non-printed Electronics Modules box
        if p_idx == 2:
            ex0 = gx0 + 3 * (cw + gap_x)
            ey0 = gy0 + 2 * (ch + gap_y)
            ex1 = gx0 + 6 * cw + 5 * gap_x
            ey1 = ey0 + ch
            draw.rounded_rectangle([ex0, ey0, ex1, ey1], radius=18, fill=C_EMERALD_BG, outline=C_EMERALD, width=3)
            f_eh = load_font(26, bold=True)
            f_eb = load_font(20, semi=True)
            draw.text((ex0 + 22, ey0 + 16), "MÔ-ĐUN ĐIỆN TỬ RỜI (KHÔNG TÍNH VÀO 83 CHI TIẾT IN 3D)", fill=C_EMERALD, font=f_eh)
            lines = [
                "• Bo mạch trung tâm: PCB Hub DIY v3.1 (100×80 mm) + NodeMCU ESP8266 v2 Amica",
                "• Khoang kỹ thuật: Relay 1 xanh (Bơm D6), Relay 2 đỏ (Nguồn loa D7), PAM8403, Loa Ø28 mm, Giắc DC-022",
                "• Tường & cửa: 2× LED 5 mm (D0/D4), Còi 5V TMB12A05 (D8), DHT11 (D2), KY-037 (D5), Servo SG90 (D1)",
                "• Khu vườn: Mạch LM393 (A0), Đầu dò ẩm đất YL-69, Bơm chìm mini 5V (J2) + ống dẫn silicon",
                "• Kiểm toán SSOT: Đủ 51/51 loại chi tiết in 3D (83 bản thể) khớp 100% với Desktop\\in 3 d\\README.md.",
            ]
            ly = ey0 + 64
            for ln in lines:
                draw.text((ex0 + 24, ly), ln, fill=C_SLATE, font=f_eb)
                ly += 44

        draw_footer(
            draw,
            2 + p_idx,
            total_pages,
            "Kiểm kê chi tiết in 3D · Số bàn khớp với cả PLATE01–PLATE16 và thư mục IN_LAN_LUOT\\01–16",
        )
        pages.append(img)

    return pages


def compose_step_page(
    step: dict[str, Any],
    page_num: int,
    total_pages: int,
    cache_dir: pathlib.Path,
    projections: dict[str, Any],
) -> Image.Image:
    sn = step["step"]
    jid = f"step_{sn:02d}"
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    # Top progress bar
    draw.rounded_rectangle([42, 28, PAGE_W - 42, 118], radius=18, fill=C_WHITE, outline=C_BORDER, width=2)
    f_step_lbl = load_font(22, bold=True)
    f_step_num = load_font(54, bold=True)
    f_title = load_font(34, bold=True)

    # Classic LEGO step badge on top-left
    draw.rounded_rectangle([54, 38, 224, 108], radius=14, fill=C_NAVY)
    draw.text((70, 58), "BƯỚC", fill=(147, 197, 253), font=f_step_lbl)
    draw.text((146, 36), f"{sn:02d}", fill=C_WHITE, font=f_step_num)
    draw.text((246, 50), step["title"], fill=C_NAVY, font=f_title)

    # Phase pills on top-right
    f_ph = load_font(18, bold=True)
    px = PAGE_W - 58
    for p_i in range(len(PHASE_NAMES) - 1, -1, -1):
        txt = PHASE_NAMES[p_i]
        bb = draw.textbbox((0, 0), txt, font=f_ph)
        pw = (bb[2] - bb[0]) + 22
        px0 = px - pw
        active = p_i == step["phase"]
        done = p_i < step["phase"]
        fill = C_BLUE if active else ((226, 232, 240) if done else C_BG)
        tcol = C_WHITE if active else (C_NAVY if done else C_MUTED)
        draw.rounded_rectangle([px0, 52, px, 94], radius=11, fill=fill)
        draw.text((px0 + 11, 61), txt, fill=tcol, font=f_ph)
        px = px0 - 8

    # Main 3D render white card
    render_box = (552, 138, PAGE_W - 42, PAGE_H - 178)
    draw.rounded_rectangle(list(render_box), radius=24, fill=C_WHITE, outline=C_BORDER, width=2)
    rpath = cache_dir / "renders" / f"{jid}.png"
    ox, oy, scale, nw, nh = paste_fit(img, rpath, render_box, pad=12)

    # Draw 3D-projected red insertion arrows directly onto the 3D render
    proj = projections.get(jid, {})
    for arr in proj.get("arrows", []):
        ax0 = ox + arr["x0"] * scale
        ay0 = oy + arr["y0"] * scale
        ax1 = ox + arr["x1"] * scale
        ay1 = oy + arr["y1"] * scale
        draw_arrow(draw, ax0, ay0, ax1, ay1, color=C_RED, width=8, head_len=28, head_w=20)

    # Wire callout pins for Step 20 (arranged cleanly on right/top rails without overlapping)
    pins = proj.get("pins", [])
    if pins:
        pin_colors = {
            "power": (220, 38, 38),
            "servo": (37, 99, 235),
            "lights": (217, 119, 6),
            "pump": (13, 148, 136),
            "audio": (147, 51, 234),
            "sensors": (219, 39, 119),
        }
        f_pin = load_font(20, bold=True)
        py_cur = render_box[1] + 24
        for p in pins:
            col = pin_colors.get(p["color"], C_NAVY)
            tx = ox + p["x"] * scale
            ty = oy + p["y"] * scale
            bb = draw.textbbox((0, 0), p["text"], font=f_pin)
            bw = (bb[2] - bb[0]) + 34
            bx1 = render_box[2] - 24
            bx0 = bx1 - bw
            by0 = py_cur
            by1 = by0 + 44
            # Leader line with white halo
            draw.line([(tx, ty), (bx0, (by0 + by1) // 2)], fill=C_WHITE, width=7)
            draw.line([(tx, ty), (bx0, (by0 + by1) // 2)], fill=col, width=3)
            draw.ellipse([tx - 8, ty - 8, tx + 8, ty + 8], fill=col, outline=C_WHITE, width=3)
            draw.rounded_rectangle([bx0, by0, bx1, by1], radius=10, fill=C_WHITE, outline=col, width=3)
            draw.rectangle([bx0, by0 + 6, bx0 + 10, by1 - 6], fill=col)
            draw.text((bx0 + 18, by0 + 9), p["text"], fill=C_NAVY, font=f_pin)
            py_cur = by1 + 12

    # Optional Inset Overview Card (bottom-right of render card)
    inset_path = cache_dir / "renders" / f"{jid}_inset.png"
    if inset_path.exists():
        ib = (render_box[2] - 430, render_box[3] - 318, render_box[2] - 18, render_box[3] - 18)
        draw.rounded_rectangle(list(ib), radius=16, fill=(248, 250, 252), outline=C_NAVY, width=3)
        f_in = load_font(18, bold=True)
        lbl = step.get("inset_label", "Vị trí trên toàn mô hình")
        draw.rounded_rectangle([ib[0] + 2, ib[1] + 2, ib[2] - 2, ib[1] + 34], radius=12, fill=C_NAVY)
        draw.text((ib[0] + 14, ib[1] + 6), lbl, fill=C_WHITE, font=f_in)
        iox, ioy, isc, _, _ = paste_fit(img, inset_path, (ib[0] + 6, ib[1] + 36, ib[2] - 6, ib[3] - 6), pad=2)
        iproj = projections.get(f"{jid}_inset", {})
        loc = iproj.get("locator")
        if loc:
            lx0 = iox + loc[0] * isc - 6
            ly0 = ioy + loc[1] * isc - 6
            lx1 = iox + loc[2] * isc + 6
            ly1 = ioy + loc[3] * isc + 6
            draw.rounded_rectangle([lx0, ly0, lx1, ly1], radius=8, outline=C_RED, width=4)

    # Left-side Classic LEGO Parts Callout Box
    cbox = (42, 138, 532, PAGE_H - 178)
    draw.rounded_rectangle(list(cbox), radius=24, fill=C_BLUE_LIGHT, outline=C_BLUE_BORDER, width=3)
    f_ch = load_font(24, bold=True)
    draw.rounded_rectangle([cbox[0] + 2, cbox[1] + 2, cbox[2] - 2, cbox[1] + 54], radius=20, fill=C_BLUE)
    draw.text((cbox[0] + 22, cbox[1] + 13), "CHI TIẾT DÙNG TRONG BƯỚC NÀY", fill=C_WHITE, font=f_ch)

    # Group new_keys by part_id
    grouped: list[tuple[str, int]] = []
    counts: dict[str, int] = {}
    order: list[str] = []
    for k in step["new_keys"]:
        pid = k.split("#")[0]
        if pid not in counts:
            order.append(pid)
            counts[pid] = 0
        counts[pid] += 1
    for pid in order:
        grouped.append((pid, counts[pid]))

    thumb_dir = cache_dir / "thumbs"
    cur_y = cbox[1] + 68
    f_pid = load_font(22, bold=True)
    f_pvi = load_font(17, semi=True)
    f_pq = load_font(24, bold=True)

    if grouped:
        n_items = len(grouped)
        avail_h = (cbox[3] - cur_y - (210 if step.get("module_labels") else 24))
        # Use 2 columns if > 4 part types, else 1 rich row per part type
        if n_items <= 4:
            row_h = min(175, max(108, avail_h // max(1, n_items) - 10))
            for pid, qty in grouped:
                short_id, vi_short = PART_SHORT_VI[pid]
                ry0, ry1 = cur_y, cur_y + row_h
                draw.rounded_rectangle([cbox[0] + 16, ry0, cbox[2] - 16, ry1], radius=14, fill=C_WHITE, outline=C_BORDER, width=2)
                tpath = thumb_dir / f"{pid}.png"
                if tpath.exists():
                    paste_fit(img, tpath, (cbox[0] + 22, ry0 + 6, cbox[0] + 168, ry1 - 6), pad=2)
                draw.text((cbox[0] + 178, ry0 + 18), short_id, fill=C_NAVY, font=f_pid)
                draw.text((cbox[0] + 178, ry0 + 52), vi_short, fill=C_SLATE, font=f_pvi)
                # xN badge
                qtxt = f"×{qty}"
                qbb = draw.textbbox((0, 0), qtxt, font=f_pq)
                qw = (qbb[2] - qbb[0]) + 24
                col = C_BLUE if pid.startswith("P") else C_ORANGE
                draw.rounded_rectangle([cbox[2] - qw - 26, ry0 + 14, cbox[2] - 26, ry0 + 52], radius=10, fill=col)
                draw.text((cbox[2] - qw - 14, ry0 + 15), qtxt, fill=C_WHITE, font=f_pq)
                cur_y = ry1 + 12
        else:
            # 2-column compact cards inside callout box
            sub_cols = 2
            sub_rows = math.ceil(n_items / sub_cols)
            sub_w = (cbox[2] - cbox[0] - 44) // 2
            sub_h = min(195, max(125, avail_h // sub_rows - 10))
            for idx_g, (pid, qty) in enumerate(grouped):
                sr, sc = idx_g // 2, idx_g % 2
                sx0 = cbox[0] + 16 + sc * (sub_w + 12)
                sy0 = cur_y + sr * (sub_h + 10)
                sx1, sy1 = sx0 + sub_w, sy0 + sub_h
                short_id, vi_short = PART_SHORT_VI[pid]
                draw.rounded_rectangle([sx0, sy0, sx1, sy1], radius=12, fill=C_WHITE, outline=C_BORDER, width=2)
                tpath = thumb_dir / f"{pid}.png"
                if tpath.exists():
                    paste_fit(img, tpath, (sx0 + 8, sy0 + 6, sx1 - 8, sy1 - 56), pad=2)
                draw.text((sx0 + 10, sy1 - 50), short_id, fill=C_NAVY, font=load_font(19, bold=True))
                qtxt = f"×{qty}"
                col = C_BLUE if pid.startswith("P") else C_ORANGE
                draw.rounded_rectangle([sx1 - 56, sy1 - 52, sx1 - 8, sy1 - 24], radius=8, fill=col)
                draw.text((sx1 - 48, sy1 - 50), qtxt, fill=C_WHITE, font=load_font(19, bold=True))
                max_lbl_w = (sx1 - sx0) - 20
                f_vi_c = load_font(14, semi=True)
                if draw.textbbox((0, 0), vi_short, font=f_vi_c)[2] > max_lbl_w:
                    f_vi_c = load_font(13, semi=True)
                draw.text((sx0 + 10, sy1 - 24), vi_short, fill=C_SLATE, font=f_vi_c)
            cur_y += sub_rows * (sub_h + 10) + 6

    # Separate Emerald Card for Electronic Modules (or Wiring Doc References on Step 20)
    mod_labels = step.get("module_labels", [])
    if mod_labels:
        if not grouped:
            # Module-only step: place clean note + emerald card right at top of callout panel
            ny0, ny1 = cbox[1] + 74, cbox[1] + 178
            draw.rounded_rectangle([cbox[0] + 16, ny0, cbox[2] - 16, ny1], radius=14, fill=C_WHITE, outline=C_BLUE_BORDER, width=2)
            draw.text((cbox[0] + 30, ny0 + 16), "Bước lắp mô-đun điện tử", fill=C_NAVY, font=load_font(22, bold=True))
            draw.text((cbox[0] + 30, ny0 + 54), "Không thêm chi tiết in 3D ở bước này.", fill=C_SLATE, font=load_font(19, semi=True))
            my0 = ny1 + 16
            my1 = my0 + 68 + len(mod_labels) * 44
        else:
            my0 = max(cur_y + 8, cbox[3] - (64 + len(mod_labels) * 40))
            my1 = cbox[3] - 16
        draw.rounded_rectangle([cbox[0] + 16, my0, cbox[2] - 16, my1], radius=14, fill=C_EMERALD_BG, outline=C_EMERALD, width=3)
        draw.text((cbox[0] + 30, my0 + 14), "MÔ-ĐUN ĐIỆN TỬ (ngoài 83 chi tiết in):", fill=C_EMERALD, font=load_font(19, bold=True))
        ly = my0 + 52
        for ml in mod_labels:
            draw.text((cbox[0] + 32, ly), f"• {ml}", fill=C_NAVY, font=load_font(20, semi=True))
            ly += 38
    elif step.get("show_wires"):
        # Step 20: wiring reference card inside left panel
        wy0, wy1 = cbox[1] + 74, cbox[3] - 16
        draw.rounded_rectangle([cbox[0] + 16, wy0, cbox[2] - 16, wy1], radius=16, fill=C_WHITE, outline=C_EMERALD, width=3)
        draw.text((cbox[0] + 32, wy0 + 18), "THAM CHIẾU ĐẤU 40 DÂY (≤ 30 cm)", fill=C_EMERALD, font=load_font(22, bold=True))
        refs = [
            ("Tài liệu chuẩn (không viết lại):", C_NAVY, True),
            ("• docs/HARDWARE_BUILD_GUIDE.md", C_BLUE, False),
            ("• docs/phan_cung/WIRING_TABLE.md", C_BLUE, False),
            ("• Trang Web 3D & bảng dây /wokwi", C_BLUE, False),
            ("", C_SLATE, False),
            ("6 tuyến dây chính trên mô hình:", C_NAVY, True),
            ("1. Đỏ: DC-022 qua P15 → J1 (5V 2A)", (220, 38, 38), False),
            ("2. Xanh lam: SG90 qua Cable_Servo_D1 → J3", (37, 99, 235), False),
            ("3. Vàng: LED D0/D4 & Còi D8 → J4, J5, J6", (180, 83, 9), False),
            ("4. Ngọc: Relay 1 (D6) & Bơm → J2, J7, J8", (13, 148, 136), False),
            ("5. Tím: Relay 2 (D7), PAM8403, Loa → J9–J12", (126, 34, 206), False),
            ("6. Hồng: DHT11, LM393, KY-037 → J13–J15", (190, 24, 93), False),
            ("", C_SLATE, False),
            ("Lưu ý an toàn nguồn:", C_RED, True),
            ("• Kiểm tra cực +5V/GND trước khi cắm nguồn.", C_SLATE, False),
            ("• DHT11, KY-037, LM393 chỉ cấp +3.3V.", C_SLATE, False),
        ]
        ly = wy0 + 62
        for txt, col, is_b in refs:
            if txt:
                draw.text((cbox[0] + 32, ly), txt, fill=col, font=load_font(19, bold=is_b, semi=not is_b))
            ly += 42 if txt else 18

    # Bottom action bar with minimal Vietnamese instruction + dynamically spaced color legend
    by0, by1 = PAGE_H - 160, PAGE_H - 80
    draw.rounded_rectangle([42, by0, PAGE_W - 42, by1], radius=16, fill=C_WHITE, outline=C_BORDER, width=2)

    f_tag = load_font(18, bold=True)
    tag_txt = "THAO TÁC"
    tag_w = draw.textbbox((0, 0), tag_txt, font=f_tag)[2] + 30
    draw.rounded_rectangle([54, by0 + 14, 54 + tag_w, by1 - 14], radius=10, fill=C_ORANGE)
    draw.text((54 + 15, by0 + 25), tag_txt, fill=C_WHITE, font=f_tag)

    # Right-aligned legend measured dynamically so labels never collide
    f_leg = load_font(18, semi=True)
    legend_items = (
        [("6 nhóm dây (≤ 30 cm)", C_EMERALD)]
        if step.get("show_wires")
        else [("Đã lắp", C_GREY_PART), ("Tấm mới", C_BLUE), ("Kẹp/chốt mới", C_ORANGE), ("Hướng lắp", C_RED)]
    )
    leg_cursor = PAGE_W - 60
    for lbl, col in reversed(legend_items):
        tw = draw.textbbox((0, 0), lbl, font=f_leg)[2]
        item_w = 24 + 8 + tw
        ix0 = leg_cursor - item_w
        draw.rounded_rectangle([ix0, by0 + 28, ix0 + 24, by0 + 52], radius=6, fill=col)
        draw.text((ix0 + 32, by0 + 27), lbl, fill=C_SLATE, font=f_leg)
        leg_cursor = ix0 - 20

    # Auto-fit caption cleanly to the left of legend_left_x with 24px buffer
    cap_x = 54 + tag_w + 18
    max_cap_w = max(400, leg_cursor - cap_x - 16)
    cap_font = load_font(23, semi=True)
    for sz in (23, 21, 19, 18):
        cand = load_font(sz, semi=True)
        if draw.textbbox((0, 0), step["caption"], font=cand)[2] <= max_cap_w:
            cap_font = cand
            break
    cap_h = draw.textbbox((0, 0), step["caption"], font=cap_font)[3]
    draw.text((cap_x, by0 + (80 - cap_h) // 2 - 2), step["caption"], fill=C_NAVY, font=cap_font)

    draw_footer(draw, page_num, total_pages, f"Hướng dẫn lắp mô hình nhà thông minh khớp mộng (v4) · Bước {sn:02d}/{len(STEPS)}")
    return img


def compose_final_page(cache_dir: pathlib.Path, total_pages: int) -> Image.Image:
    img = Image.new("RGB", (PAGE_W, PAGE_H), C_BG)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([42, 34, PAGE_W - 42, 134], radius=18, fill=C_NAVY)
    draw.text((74, 52), "HOÀN THIỆN MÔ HÌNH NHÀ THÔNG MINH KHỚP MỘNG (v4)", fill=C_WHITE, font=load_font(40, bold=True))
    f_fb = load_font(22, bold=True)
    fb_txt = "ĐỦ 83 CHI TIẾT · 0 ỐC · 0 KEO"
    fb_w = draw.textbbox((0, 0), fb_txt, font=f_fb)[2] + 44
    draw.rounded_rectangle([PAGE_W - 68 - fb_w, 54, PAGE_W - 68, 112], radius=14, fill=C_EMERALD)
    draw.text((PAGE_W - 68 - fb_w + 22, 67), fb_txt, fill=C_WHITE, font=f_fb)

    # Two angled assembled views side by side
    box_l = (42, 158, PAGE_W // 2 - 14, 1295)
    box_r = (PAGE_W // 2 + 14, 158, PAGE_W - 42, 1295)
    for box, png_name, cap in [
        (box_l, "final_front_right.png", "Góc nhìn trước–phải (Khoang kỹ thuật, Cửa chính & Khu vườn)"),
        (box_r, "final_front_left.png", "Góc nhìn trước–trái (Cổng Micro-USB NodeMCU, Giắc DC-022 & Cụm Servo SG90)"),
    ]:
        draw.rounded_rectangle(list(box), radius=22, fill=C_WHITE, outline=C_BORDER, width=2)
        paste_fit(img, cache_dir / "renders" / png_name, (box[0] + 16, box[1] + 16, box[2] - 16, box[3] - 70), pad=6)
        draw.rounded_rectangle([box[0] + 18, box[3] - 60, box[2] - 18, box[3] - 14], radius=10, fill=C_BLUE_LIGHT)
        draw.text((box[0] + 34, box[3] - 50), cap, fill=C_NAVY, font=load_font(21, bold=True))

    # 4-point pre-power-on checklist
    draw.rounded_rectangle([42, 1320, PAGE_W - 42, 1565], radius=20, fill=C_WHITE, outline=C_EMERALD, width=3)
    draw.text((70, 1338), "KIỂM TRA NGHIỆM THU NHANH TRƯỚC KHI CẤP NGUỒN 5V 2A:", fill=C_EMERALD, font=load_font(26, bold=True))
    checks = [
        ("1. Khung mộng chắc chắn", "Đủ 2× P17 dưới đáy, 4× SUP04, 8× SUP03, 2× SUP01, 1× SUP01B, 6× SUP02."),
        ("2. Cửa Servo xoay nhẹ 0°–90°", "Tay đòn SG90 nằm gọn trong ngàm SUP10B, dừng đúng cữ -2°/+92° trên P07."),
        ("3. Bể nước SUP15 & cảm biến", "SUP15 kín đáy không rò; LM393 nằm mặt khô sau P13; YL-69 thả qua cầu P14."),
        ("4. Đấu 40 dây đúng bảng", "Đối chiếu docs/HARDWARE_BUILD_GUIDE.md, WIRING_TABLE.md và /wokwi trước khi bật nguồn."),
    ]
    cw = (PAGE_W - 140) // 2
    for idx, (h_txt, b_txt) in enumerate(checks):
        col_i = idx % 2
        row_i = idx // 2
        cx = 70 + col_i * (cw + 28)
        cy = 1388 + row_i * 82
        draw.text((cx, cy), h_txt, fill=C_NAVY, font=load_font(22, bold=True))
        draw.text((cx, cy + 32), b_txt, fill=C_SLATE, font=load_font(19, semi=True))

    draw_footer(draw, total_pages, total_pages, "Hoàn thành lắp ghép mô hình nhà thông minh Smart Home Voice AI (v4)")
    return img


def compose_all_pages_and_pdf(audit: dict[str, Any], cache_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    proj_path = cache_dir / "step_projections.json"
    projections = json.loads(proj_path.read_text(encoding="utf-8")) if proj_path.exists() else {}

    total_pages = 1 + 3 + len(STEPS) + 1  # 25 pages
    pages: list[Image.Image] = []
    pages.append(compose_cover_page(cache_dir, total_pages))
    pages.extend(compose_inventory_pages(audit, cache_dir, total_pages))
    for st in STEPS:
        pnum = 4 + st["step"]
        pages.append(compose_step_page(st, pnum, total_pages, cache_dir, projections))
    pages.append(compose_final_page(cache_dir, total_pages))

    assert len(pages) == total_pages, f"Page count mismatch: {len(pages)} != {total_pages}"

    png_paths: list[pathlib.Path] = []
    for idx, im in enumerate(pages, 1):
        p = out_dir / f"page_{idx:02d}.png"
        im.save(p, format="PNG", dpi=(200, 200))
        png_paths.append(p)
        print(f"[PAGE] Saved {p.name} ({im.size[0]}x{im.size[1]})", flush=True)

    # Build A4 Landscape PDF with exact 1:1 visual parity from the saved PNGs
    pdf_path = out_dir / PDF_FILENAME
    page_w_pt, page_h_pt = landscape(A4)  # 841.89 x 595.28 pt
    c = pdf_canvas.Canvas(str(pdf_path), pagesize=(page_w_pt, page_h_pt))
    c.setTitle("Hướng dẫn lắp mô hình nhà thông minh khớp mộng (v4)")
    c.setAuthor("Smart Home Voice AI — LEGO19 Manual Generator")
    for p in png_paths:
        c.drawImage(str(p), 0, 0, width=page_w_pt, height=page_h_pt, preserveAspectRatio=False)
        c.showPage()
    c.save()
    print(f"[PDF] Saved {pdf_path.name} ({pdf_path.stat().st_size / 1024 / 1024:.2f} MB, {total_pages} pages)", flush=True)

    # Gate G3 automated verification: PyMuPDF page count, page size, non-blank check, PDF-vs-PNG parity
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
        pix = pg.get_pixmap(dpi=100)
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

    # Copy reference generator script into output folder (canonical copy remains in git worktree)
    shutil.copy2(pathlib.Path(__file__), out_dir / "build_lego_manual.py")

    print(
        f"[VERIFY G3] {total_pages}/{total_pages} pages OK · min_parity={min_parity:.2f}% · min_pixel_std={min_std:.1f}",
        flush=True,
    )
    if min_parity < 98.0 or min_std < 12.0:
        raise RuntimeError(f"G3 visual check failed: min_parity={min_parity:.2f}%, min_std={min_std:.1f}")

    return {
        "page_count": total_pages,
        "step_count": len(STEPS),
        "pdf_path": str(pdf_path),
        "png_paths": [str(p) for p in png_paths],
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
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    ap.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR))
    args = ap.parse_args()

    t0 = time.time()
    audit = audit_ssot()
    if not audit["passed"]:
        print("[FAIL G0] SSOT INVENTORY MISMATCH:", flush=True)
        for err in audit["errors"]:
            print(f"  - {err}", flush=True)
        return 2

    print(
        f"[PASS G0] SSOT verified: {audit['unique_types']} types / {audit['total_instances']} instances / "
        f"{audit['plate_count']} plates / {audit['step_count']} steps (100% match Desktop README.md)",
        flush=True,
    )
    if args.audit_only:
        return 0

    cache_dir = pathlib.Path(args.cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    spec_path = cache_dir / "manual_spec.json"
    spec = build_render_spec(audit)
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.render_smoke:
        run_blender(spec_path, cache_dir, "smoke")
        return 0

    if args.render_thumbnails or args.all:
        run_blender(spec_path, cache_dir, "thumbnails")
    if args.render_steps or args.all:
        run_blender(spec_path, cache_dir, "steps")
    if args.compose or args.all:
        res = compose_all_pages_and_pdf(audit, cache_dir, pathlib.Path(args.out_dir))
        print(f"[ALL DONE] {json.dumps(res, ensure_ascii=False)} in {time.time() - t0:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
