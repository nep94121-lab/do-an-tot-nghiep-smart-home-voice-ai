# DEMO MÔ HÌNH NHÀ SMART HOME THU NHỎ KHỐI ĐẶC (`SMALL23`)

Bản sao tóm tắt tài liệu hướng dẫn trong repo (bộ file `.stl` / `.3mf` / `.step` / ảnh render đầy đủ nằm tại `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\DEMO_NHA_NHO_20261201\`; đường dẫn cũ `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\...` không còn trên máy mới).

## 1. Tóm tắt so sánh (Bản gốc LEGO21 vs DEMO SMALL23)

| Hạng mục | Bản gốc (`LEGO21`) | Bản DEMO (`SMALL23`) | Chênh lệch |
| :--- | :--- | :--- | :--- |
| Khổ bàn in | `180 x 200 mm` | `220 x 220 mm` (dùng `210 x 210 x 245`) | Giảm mối ghép |
| Đế kỹ thuật `P01A_BASE_TECH` | `406.0 x 181.9 mm` (3 mảnh) | `406.0 x 181.9 mm` (2 mảnh, giữ nguyên 100%) | `-1` mảnh |
| Đế nhà `P01B_BASE_HOUSE` | `406.0 x 215.9 mm` (6 mảnh) | `346.0 x 145.9 mm` (2 mảnh, chữ L) | `-42.4%` diện tích, `-4` mảnh |
| Khối nhà (`Rộng x Sâu x Cao`) | `386 x 190 x 147 mm` | `326 x 120 x 135 mm` (mở mái, bỏ `FUR*`) | `-46.7%` sàn, `-51.0%` thể tích |
| Lỗ tổ ong / độ dày vách | `288` lỗ, vách `2.2 mm` | `0` lỗ, **đặc `3.0 mm` toàn bộ** | Cứng vững, dễ in |
| Chi tiết duy nhất / bản thể | `51` / `83` | **`44` / `74`** | `-13.7%` / `-10.8%` |
| Số bàn in | `16` bàn | **`10` bàn (`220 x 220`)** | **`-37.5%`** |
| Nhựa PLA / Thời gian in | ~`750 g` (tổ ong) | **`907.82 g` (`304.39 m`) / `98h 31m 07s`** | `0%` support |

## 2. Tái tạo lại bộ file DEMO từ repo

```powershell
# 1. Build 44 chi tiết khối đặc 3.0 mm (FreeCAD 1.1; chưa cài sẵn trên DESKTOP-IAVBGCD)
& "<FREECAD_BIN>\freecadcmd.exe" "hardware\in 3 d\scripts\build_small_demo.py" -- --out-dir "C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\DEMO_NHA_NHO_20261201"

# 2. Kiểm tra lắp ráp 3D + quét cửa SG90 0..92 deg + Fit Table + FEA-lite
& "<FREECAD_BIN>\freecadcmd.exe" "hardware\in 3 d\scripts\verify_small_demo.py" -- --out-dir "C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\DEMO_NHA_NHO_20261201"

# 3. Xếp 10 bàn 220x220 (.3mf/.stl) + kiểm tra watertight & PrusaSlicer CLI
python "hardware\in 3 d\scripts\nest_and_verify_small_demo.py" --out-dir "C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\DEMO_NHA_NHO_20261201"

# 4. Render 8 ảnh <= 1500 px (Blender 5.3 + Python compose)
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "hardware\in 3 d\scripts\render_small_demo.py" -- --mode blender --out-dir "C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\DEMO_NHA_NHO_20261201"
python "hardware\in 3 d\scripts\render_small_demo.py" --mode compose --out-dir "C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\DEMO_NHA_NHO_20261201"
```

Xem bản đầy đủ danh sách 44 chi tiết, bố trí 16 module và bảng 10 bàn in tại `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\DEMO_NHA_NHO_20261201\README_DEMO.md`.
