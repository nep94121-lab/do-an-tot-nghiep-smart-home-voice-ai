"""Single Source of Truth (SSOT) Part Code Registry for Demo 2 (SMALL24 / FINAL25).

All 34 unique 3D-printed parts (53 physical instances, 7 plates 220x220 mm) share one
short, black-and-white readable numeric code `01`..`34` (`24A`/`24B` for the two
separate leaves of hinge SUP10) used uniformly across:
  - FreeCAD 1.1 debossed STL/STEP geometry
  - Assembly Manual v7 (parts index, per-step badges, callouts)
  - Desktop Kit folder BO_LAP_DAT_DEMO2_20261201
  - Graduation Report v7 and Web 3D / Manual viewer
"""

from __future__ import annotations

import json
import pathlib
from dataclasses import asdict, dataclass
from typing import Any

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PRINT3D_ROOT = SCRIPT_DIR.parent
DEFAULT_SSOT_JSON = PRINT3D_ROOT / "demo_small24" / "part_codes_ssot.json"


@dataclass(frozen=True)
class PartCodeEntry:
    code: str                     # Short engraved SSOT code: "01".."34" (or "24A/24B" display)
    engrave_text: str             # Text cut into main solid (for SUP10, sub_engrave overrides per leaf)
    part_id: str                  # Canonical CAD / STL stem
    kind: str                     # "panel" or "support"
    vi_name: str                  # Concise Vietnamese name for manual v7 & kit BOM
    qty: int                      # Physical instance count in Demo 2 (sums to 53)
    plates: tuple[str, ...]       # Plate assignments in 7-plate 220x220 set
    engrave_face: str             # "+Z", "-Y", "+Y", "-X", "+X", or "auto_panel_top"
    engrave_uv: tuple[float, float] | None  # Center (u, v) on target face in print bbox frame (None = panel auto)
    cap_h_mm: float               # Actual physical letter cap height in mm (~5.0, min 3.0)
    depth_mm: float               # Deboss depth in mm (0.6-0.8, or 0.4-0.5 on thin walls)
    wall_t_mm: float              # Local wall thickness at engraving location (remaining = wall_t - depth >= 1.2)
    stroke_offset_mm: float       # Optional 2D stroke thickening offset in mm for >= 0.8 mm stroke
    engrave_note: str             # Human-readable placement note
    sub_engraves: tuple[dict[str, Any], ...] = ()  # Multi-solid parts (e.g., SUP10 leaves 24A / 24B)

    @property
    def remaining_wall_mm(self) -> float:
        return round(self.wall_t_mm - self.depth_mm, 3)


DEMO2_PART_CODES: tuple[PartCodeEntry, ...] = (
    # ---------------- 14 PANELS (01..14) ----------------
    PartCodeEntry("01", "01", "P01A_BASE_TECH_piece1of2", "panel", "Đế kỹ thuật mảnh 1/2 (trái)", 1, ("PLATE01",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, vùng trống không đè mộng"),
    PartCodeEntry("02", "02", "P01A_BASE_TECH_piece2of2", "panel", "Đế kỹ thuật mảnh 2/2 (phải)", 1, ("PLATE01",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, vùng trống không đè mộng"),
    PartCodeEntry("03", "03", "P01B_BASE_HOUSE_piece1of2", "panel", "Đế sàn nhà mảnh 1/2 (phòng khách)", 1, ("PLATE02",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, góc sàn thoáng"),
    PartCodeEntry("04", "04", "P01B_BASE_HOUSE_piece2of2", "panel", "Đế sàn nhà mảnh 2/2 (phòng ngủ)", 1, ("PLATE03",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, góc sàn phòng ngủ"),
    PartCodeEntry("05", "05", "P02_WALL_BACK_piece1of2", "panel", "Tường sau mảnh 1/2 (trái)", 1, ("PLATE06",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0 (mặt trong tường)"),
    PartCodeEntry("06", "06", "P02_WALL_BACK_piece2of2", "panel", "Tường sau mảnh 2/2 (phải)", 1, ("PLATE05",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0 (mặt trong tường)"),
    PartCodeEntry("07", "07", "P03_WALL_LEFT", "panel", "Tường hồi trái", 1, ("PLATE05",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, xa mộng góc"),
    PartCodeEntry("08", "08", "P04_WALL_RIGHT", "panel", "Tường hồi phải", 1, ("PLATE06",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, xa mộng góc"),
    PartCodeEntry("09", "09", "P05_WALL_FRONT_piece1of2", "panel", "Tường mặt tiền mảnh 1/2 (cửa chính)", 1, ("PLATE04",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, xa khung cửa & lỗ cảm biến"),
    PartCodeEntry("10", "10", "P05_WALL_FRONT_piece2of2", "panel", "Tường mặt tiền mảnh 2/2 (góc phải)", 1, ("PLATE04",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, tâm mảng đặc"),
    PartCodeEntry("11", "11", "P06_WALL_MID", "panel", "Tường ngăn phòng khách / phòng ngủ", 1, ("PLATE07",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, xa ô DHT11 & lỗ LED"),
    PartCodeEntry("12", "12", "P07_SERVO_SHELF", "panel", "Kệ giữ Servo SG90 đồng tâm", 1, ("PLATE04",), "+Z", (12.0, 6.5), 4.8, 0.7, 3.0, 0.0, "Mặt phẳng đế kệ Z=3.0 (in ngửa, xa hốc SG90)"),
    PartCodeEntry("13", "13", "P08_DOOR_LEAF", "panel", "Cánh cửa chính đặc 3 mm", 1, ("PLATE04",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0 (mặt trong cửa, xa rãnh bản lề)"),
    PartCodeEntry("14", "14", "P15_TECH_FASCIA", "panel", "Mặt nạ kỹ thuật liền mảnh (DC-022, loa)", 1, ("PLATE02",), "auto_panel_top", None, 5.5, 0.7, 3.0, 0.0, "Mặt trên tấm Z=3.0, dải đặc giữa USB & loa"),

    # ---------------- 20 MOUNTS / SUPPORTS (15..34) ----------------
    PartCodeEntry("15", "15", "SUP01_CORNER_CLIP_WALL", "support", "Kẹp góc tường cao 90°", 2, ("PLATE04",), "-Y", (12.0, 6.0), 5.0, 0.6, 2.0, 0.0, "Mặt ngoài thẳng đứng Y=0 (24x12 mm, nhìn thấy khi lắp)"),
    PartCodeEntry("16", "16", "SUP01B_T_CLIP_WALL", "support", "Kẹp chữ T đỉnh vách ngăn P06", 1, ("PLATE04",), "-Y", (14.0, 6.0), 5.0, 0.6, 2.0, 0.0, "Mặt ngoài thẳng đứng Y=0 (28x12 mm, nhìn thấy khi lắp)"),
    PartCodeEntry("17", "17", "SUP02_CORNER_CLIP_LOW", "support", "Kẹp góc tường thấp", 2, ("PLATE04",), "-Y", (9.0, 4.3), 4.2, 0.5, 1.9, 0.08, "Mặt ngoài thẳng đứng Y=0 (18x8.5 mm, còn 1.4 mm)"),
    PartCodeEntry("18", "18", "SUP03_SEAM_U_CLIP", "support", "Kẹp chữ U khóa mối ghép tường", 2, ("PLATE04", "PLATE05"), "-Y", (13.0, 4.2), 4.2, 0.6, 2.2, 0.08, "Mặt ngoài thẳng đứng Y=0 (26x8.2 mm, còn 1.6 mm)"),
    PartCodeEntry("19", "19", "SUP05B_CARRIER_TENON_PEG", "support", "Chốt mộng rời nối khay xuống P01A", 15, ("PLATE04", "PLATE05", "PLATE07"), "+Z", (3.0, 3.0), 3.0, 0.4, 3.0, 0.08, "Mặt phẳng đỉnh chốt Z=3.0 (6x6x3 mm, còn 2.6 mm; ngoại lệ nổi nếu cần)"),
    PartCodeEntry("20", "20", "SUP06_HUB_PCB_SNAP_CARRIER", "support", "Khay gài bo mạch PCB Hub DIY v3.1", 1, ("PLATE03",), "+Z", (52.0, 9.5), 5.5, 0.7, 3.0, 0.0, "Dải sàn trước phẳng Z=3.0 (còn 2.3 mm)"),
    PartCodeEntry("21", "21", "SUP07_DUAL_RELAY_CADDY", "support", "Khay đôi 2 module Relay 5V xếp sát", 1, ("PLATE04",), "-Y", (27.2, 5.0), 5.0, 0.6, 2.0, 0.0, "Mặt hông ngoài trước Y=0 (54.4x9.8 mm, còn 1.4 mm)"),
    PartCodeEntry("22", "22", "SUP08_PAM8403_SNAP_TRAY", "support", "Khay gài mạch loa PAM8403", 1, ("PLATE04",), "-Y", (18.0, 3.1), 3.8, 0.6, 2.3, 0.08, "Mặt hông ngoài trước Y=0 (36x6.0 mm, còn 1.7 mm)"),
    PartCodeEntry("23", "23", "SUP09_SPEAKER_SNAP_RETAINER", "support", "Ngàm ép giữ loa mini 28 mm", 1, ("PLATE04",), "-Y", (3.9, 4.5), 4.0, 0.6, 14.0, 0.08, "Mặt hông ngoài chân trái Y=0 (7.8x9.0 mm, đặc 14 mm)"),
    PartCodeEntry(
        "24", "24A | 24B", "SUP10_DOOR_MORTISE_HINGE", "support",
        "Bộ bản lề mộng cửa (2 lá: 24A khung P05, 24B cánh P08)", 2, ("PLATE04", "PLATE05"),
        "+Z", None, 3.0, 0.5, 6.0, 0.06,
        "Khắc 24A trên lá khung và 24B trên lá cánh tại mặt ngoài +Z/hông (còn >= 2.5 mm)",
        sub_engraves=(
            {"solid_index": 0, "text": "24A", "face": "+Z", "uv": (3.5, 4.5), "cap_h_mm": 2.4, "depth_mm": 0.5, "wall_t_mm": 6.0, "stroke_offset_mm": 0.08},
            {"solid_index": 1, "text": "24B", "face": "+Z", "uv": (18.0, 4.5), "cap_h_mm": 2.4, "depth_mm": 0.5, "wall_t_mm": 6.0, "stroke_offset_mm": 0.08},
        ),
    ),
    PartCodeEntry("25", "25", "SUP10B_DOOR_HORN_COUPLER", "support", "Ngàm chữ U truyền động tay đòn SG90", 1, ("PLATE04",), "-X", (9.28, 2.25), 3.1, 0.6, 5.0, 0.08, "Mặt ngoài hông trái X=0 (8.55x4.5 mm đặc, còn 4.4 mm)"),
    PartCodeEntry("26", "26", "SUP11_SG90_SNAP_SADDLE", "support", "Ngàm chụp khóa 2 tai Servo SG90", 1, ("PLATE05",), "+Z", (22.5, 2.0), 3.0, 0.6, 3.0, 0.08, "Sống lưng phẳng phía sau Z=3.0 (dải rộng 4.0 mm, còn 2.4 mm)"),
    PartCodeEntry("27", "27", "SUP12_DHT11_SNAP_CRADLE", "support", "Giá gài cảm biến nhiệt ẩm DHT11", 1, ("PLATE04",), "-Y", (14.0, 4.0), 4.5, 0.6, 2.0, 0.08, "Mặt hông đáy ngoài Y=0 (28x8.0 mm, còn 1.4 mm)"),
    PartCodeEntry("28", "28", "SUP13_KY037_SNAP_CRADLE", "support", "Giá gài cảm biến âm thanh KY-037", 1, ("PLATE04",), "-Y", (23.0, 4.0), 4.5, 0.6, 2.0, 0.08, "Mặt hông đáy ngoài Y=0 (46x8.0 mm, còn 1.4 mm)"),
    PartCodeEntry("29", "29", "SUP14B_LM393_BASE_TRAY", "support", "Khay sàn mạch so sánh ẩm LM393", 1, ("PLATE05",), "-Y", (18.2, 5.0), 5.0, 0.6, 2.0, 0.0, "Mặt hông ngoài trước Y=0 (36.4x10.0 mm, còn 1.4 mm)"),
    PartCodeEntry("30", "30", "SUP15B_PUMP_CRADLE", "support", "Giá kẹp ngang máy bơm chìm 5V", 1, ("PLATE04",), "-Y", (25.5, 11.0), 5.5, 0.7, 2.7, 0.0, "Mặt hông ngoài trước Y=0 (51x22 mm, còn 2.0 mm)"),
    PartCodeEntry("31", "31", "SUP16_DC022_STRAIN_RELIEF", "support", "Vòng đỡ giắc nguồn DC-022", 1, ("PLATE05",), "-X", (8.2, 6.75), 5.0, 0.7, 7.4, 0.0, "Mặt hông ngoài chân trái X=0 (16.4x13.5 mm, đặc 7.4 mm)"),
    PartCodeEntry("32", "32", "SUP17_LED5MM_RETAINING_COLLAR", "support", "Vòng giữ LED 5 mm trên tường P06", 2, ("PLATE04", "PLATE05"), "-Y", (11.0, 2.5), 3.2, 0.6, 2.5, 0.08, "Mặt hông ngoài Y=0 (22x5.0 mm, còn 1.9 mm)"),
    PartCodeEntry("33", "33", "SUP18_BUZZER_SNAP_COLLAR", "support", "Vòng chụp còi báo động TMB12A05", 1, ("PLATE04",), "-Y", (8.5, 4.75), 4.0, 0.6, 4.0, 0.08, "Mặt ngoài tai giữ Y=0 (10x9.5 mm, đặc 4.0 mm)"),
    PartCodeEntry("34", "34", "SUP19_SOIL_PROBE_CLIP", "support", "Kẹp đứng cắm đầu dò đất YL-69", 1, ("PLATE04",), "-X", (13.0, 9.0), 5.5, 0.7, 4.25, 0.0, "Mặt hông ngoài phẳng X=0 (26x18 mm, đặc 4.25 mm)"),
)

PART_CODE_BY_ID: dict[str, PartCodeEntry] = {e.part_id: e for e in DEMO2_PART_CODES}
PART_CODE_BY_CODE: dict[str, PartCodeEntry] = {e.code: e for e in DEMO2_PART_CODES}


def validate_ssot() -> None:
    assert len(DEMO2_PART_CODES) == 34, f"Expected 34 unique parts, got {len(DEMO2_PART_CODES)}"
    assert len(PART_CODE_BY_ID) == 34, "Duplicate part_id in SSOT"
    assert len(PART_CODE_BY_CODE) == 34, "Duplicate code in SSOT"
    total_qty = sum(e.qty for e in DEMO2_PART_CODES)
    assert total_qty == 53, f"Expected 53 total instances, got {total_qty}"
    for e in DEMO2_PART_CODES:
        assert e.remaining_wall_mm >= 1.2, f"{e.part_id} remaining wall {e.remaining_wall_mm} < 1.2 mm"


def export_ssot_json(out_path: pathlib.Path = DEFAULT_SSOT_JSON) -> pathlib.Path:
    validate_ssot()
    payload = {
        "schema_version": "demo2_ssot_v1",
        "model_name": "Demo 2 (SMALL24 / FINAL25)",
        "total_unique_parts": len(DEMO2_PART_CODES),
        "total_instances": sum(e.qty for e in DEMO2_PART_CODES),
        "plate_count": 7,
        "bed_mm": [220.0, 220.0, 250.0],
        "parts": [
            {
                **asdict(e),
                "remaining_wall_mm": e.remaining_wall_mm,
            }
            for e in DEMO2_PART_CODES
        ],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = export_ssot_json()
    print(f"SSOT OK: 34 parts / 53 instances -> {p}")
