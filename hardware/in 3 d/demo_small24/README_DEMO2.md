# DEMO 2 MÔ HÌNH NHÀ SMART HOME SIÊU GỌN (`SMALL24`)

Thư mục này chứa trọn bộ file in 3D (`.stl`, `.step`, `.3mf`), báo cáo kiểm tra kỹ thuật và 8 ảnh render cho bản **DEMO 2 siêu gọn (`SMALL24`)** của hệ thống Smart Home Voice AI. Toàn bộ file được xuất riêng tại `DEMO_NHA_GON_2_20261201`, không ghi đè Demo 1 (`DEMO_NHA_NHO_20261201`) hay bất kỳ thư mục cũ nào.

## 1. Tóm tắt thay đổi (Demo 1 `SMALL23` vs Demo 2 `SMALL24`)

| Hạng mục | Demo 1 (`SMALL23`) | Demo 2 (`SMALL24`) | Chênh lệch |
| :--- | :--- | :--- | :--- |
| Khổ bàn in mục tiêu | `220 x 220 mm` (dùng `210 x 210 x 245`) | `220 x 220 mm` (dùng `210 x 210 x 245`) | Giữ nguyên bàn in |
| Đế kỹ thuật `P01A_BASE_TECH` | `406.0 x 181.9 mm` (`73,851 mm²`, 2 mảnh) | **`280.0 x 102.9 mm`** (`28,840 mm²`, 2 mảnh) | **`-60.9%` diện tích** |
| Đế nhà `P01B_BASE_HOUSE` | `346.0 x 145.9 mm` (chữ L bậc thang, 2 mảnh) | **`280.0 x 117.9 mm`** (chữ nhật thẳng, 2 mảnh) | **`-35.3%` diện tích** |
| Tổng bao đế (`P01A + P01B`) | `121,100 mm²` (chữ L `406 x 320`) | **`60,760 mm²`** (chữ nhật `280.0 x 217.0`) | **`-49.8%` mặt sàn** |
| Khối nhà (`Rộng x Sâu x Cao`) | `326 x 120 x 135 mm` | **`268 x 100 x 135 mm`** (mở mái quan sát) | **`-31.5%` diện tích & thể tích** |
| Mặt nạ kỹ thuật `P15` | `246 mm` (2 mảnh ghép) | **`206.0 x 47.0 mm`** (**liền 1 mảnh**) | `-1` mảnh ghép, `-1` `SUP03` |
| Tấm nâng PCB `P16` + `4x SUP05` | Có (`P16` `130 x 110` + `4x SUP05`) | **Đã bỏ**, cắm thẳng `SUP06` xuống `P01A` (`4x SUP05B`) | `-5` chi tiết |
| Bố trí 2 module Relay 5V | `2x SUP07` tách rời (cách `18.0 mm`) | **`1x SUP07_DUAL_RELAY_CADDY` xếp sát cạnh nhau** (vách cách `2.0 mm`, khe PCB `2.4 mm`) | Gom gọn thành 1 khay đôi |
| Khu vực vườn & tưới cây | Đủ hộp vườn + bể nước (`P09..P14`, `SUP15`) | **Chỉ giữ giá bơm mini `SUP15B_PUMP_CRADLE`** + khay sàn `LM393` (`SUP14B`) + kẹp đứng `YL-69` (`SUP19`) | Bỏ hẳn bể nước & chậu cây (`-7` chi tiết) |
| Chân đế gầm (`SUP04`) & thanh nối gầm (`P17`) | `5x SUP04` + `2x P17` (đáy nhô `Z = -14 mm`) | **`0` chân đế, `0` `P17`** (đáy phẳng `100%` tại `Z = -3.0 mm`, khóa 3 mộng đuôi én đồng phẳng tại `Y = 103.0`) | Đặt phẳng tuyệt đối trên mặt bàn |
| Lỗ tổ ong / lục giác | `0` lỗ tổ ong, vách đặc `3.0 mm` | **`0` lỗ tổ ong, vách đặc `3.0 mm` toàn bộ** | Cứng vững, không rỗng |
| Tổng chi tiết duy nhất / bản thể | `44` loại / `74` bản thể | **`34` loại / `53` bản thể** (`14` tấm + `39` ngàm) | **`-22.7%` loại / `-28.4%` bản thể** |
| Tổng số bàn in (`220 x 220`) | `10` bàn | **`7` bàn** (`0%` support) | **`-3` bàn (`-30.0%`)** |
| Tổng nhựa PLA / thời gian in | `907.82 g` (`304.39 m`) / `98h 31m 07s` | **`501.19 g` (`168.05 m`) / `55h 05m 36s`** | **`-44.8%` nhựa / `-44.1%` thời gian** |

## 2. Đế kỹ thuật xếp sát (`280.0 x 103.0 mm`) & Bố trí 16 module phần cứng

Toàn bộ `16` module trong danh sách phần cứng (cộng LED nguồn `3 mm`) đều lắp đủ, đạt **`16/16` Fit Table PASS** và **`8/8` kiểm tra khe hở R3 PASS**. Khoảng cách tối thiểu giữa các cụm module độc lập đạt **`5.1 mm`** (`>= 5.0 mm`), cặp 2 Relay xếp sát cách nhau **`2.4 mm`** qua vách cách điện đặc `2.0 mm`.

| Module | Chân / Mã | Kích thước thật (`mm`) | Vị trí lắp trên DEMO 2 (`mm`) | Ngàm giữ | Khe hở lắp & đi dây |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Hub PCB DIY v3 | `HW_PCB` | `100.0 x 80.0 x 1.6` | Sàn `P01A`, tâm `(83.0, 51.0)` | `SUP06` + `4x SUP05B` (trực tiếp `P01A`, bỏ `P16`) | Chốt `0.20 mm`; cách `P15` `6.5 mm`, `SUP07` `6.0 mm`, `P05` `14.5 mm`, gầm chân `10.0 mm` |
| NodeMCU v2 Amica | `HW_NODEMCU` | `48.3 x 25.4 x 7.1` | Cắm socket `U1/U2` trên Hub PCB, USB hướng `-Y` | Socket PCB + cửa USB `P15` (`H = 14 mm`) | Hành lang cáp USB rộng `116 mm`, cao thoáng `9.0 mm` trên mép `P15` |
| Jack nguồn 5V 2A (`DC-022`) | `HW_DC_JACK` | `Ø12.0 x 21.0` (vành `Ø14`) | Mặt nạ `P15`, tâm `(14.0, 3.0, 23.0)` | `P15` + `SUP16` | Xuyên tâm `0.20 mm`; cách `SUP06` `4.0 mm`; hành lang dây vào `J1/J2` thông `36 mm` |
| LED nguồn `3 mm` | `HW_LED_PWR` | `Ø3.0` | Mặt nạ `P15`, tâm `(14.0, 3.0, 36.0)` | Lỗ `Ø3.2` trên `P15` | Cách `DC-022` `5.1 mm` |
| Relay 2 (Loa, Red Opto) | `D7 / HW_RELAY2` | `50.0 x 26.0 x 18.5` | Ngăn trước `SUP07_DUAL`, tâm `(168.2, 41.9)` | `SUP07_DUAL_RELAY_CADDY` (khoang trước) | Khe viền `0.20 mm`; xếp sát Relay 1 qua vách `2.0 mm` (`2.4 mm` PCB-PCB) |
| Relay 1 (Bơm, Blue 5V) | `D6 / HW_RELAY1` | `50.0 x 26.0 x 18.5` | Ngăn sau `SUP07_DUAL`, tâm `(168.2, 70.3)` | `SUP07_DUAL_RELAY_CADDY` (khoang sau) | Khe viền `0.20 mm`; cách `SUP06` `6.0 mm`, cách cột 3 `6.0 mm` |
| Bơm chìm mini `5V` | `J2 / HW_PUMP` | `45.0 x 24.0 x 33.0` (ống `Ø8`) | Góc sau-phải `P01A`, tâm `(226.9, 76.0)` | `SUP15B_PUMP_CRADLE` (chỉ giá bơm, không bể/chậu) | Khe trượt thân `0.30 mm/bên`; rãnh ống `+X` `10.4 mm`; khe dây `-X` `6.0 mm` |
| So sánh độ ẩm `LM393` | `A0 / HW_LM393` | `32.0 x 14.0 x 12.0` | Sàn `P01A`, tâm `(219.6, 46.8)` | `SUP14B_LM393_BASE_TRAY` (`2x SUP05B`) | Khe viền `0.20 mm`; cách `SUP15B` `6.0 mm`, `SUP08` `5.0 mm`, `SUP19` `6.6 mm` |
| Đầu đo độ ẩm đất `YL-69` | `HW_SOIL_PROBE` | `60.0 x 20.0 x 1.6` | Cắm đứng mép phải `P01A`, tâm `(250.4, 46.8)` | `SUP19_SOIL_PROBE_CLIP` (`1x SUP05B`) | Khe đứng `22.0 x 3.5 mm`, nhấc rút nhanh để cắm ra chậu cây ngoài |
| Khuếch đại `PAM8403` | `J11/J12 / HW_PAM8403` | `21.0 x 18.0 x 3.4` | Sàn `P01A`, tâm `(219.4, 21.1)` | `SUP08_PAM8403_SNAP_TRAY` (`2x SUP05B`) | Khe viền `0.20 mm`; cách `SUP09` loa `6.4 mm`, cách `LM393` `5.0 mm` |
| Loa mini `28 mm` | `HW_SPEAKER` | `Ø28.0 x 5.2` | Mặt nạ `P15` liền 1 mảnh, tâm `(175.0, 3.0, 23.0)` | `P15` + `SUP09_SPEAKER_SNAP_RETAINER` | Khe xuyên tâm & trục `0.20 mm`; lưới âm 18 lỗ trên `P15` |
| Servo cửa `SG90` (1:1) | `D1 / HW_SG90` | `22.8 x 12.2 x 22.5` | Đỉnh cổng cửa `P05`, tâm trục `(73.0, 120.5)` | `P07` + `SUP11` + `2x SUP10` + `SUP10B` | Hốc `0.25 mm`, tai `0.10 mm`, nĩa cò `0.20 mm`, bản lề `0.30 mm` |
| Cảm biến âm thanh `KY-037` | `D5 / HW_KY037` | `35.0 x 15.0 x 13.1` | Mặt tiền `P05` mảnh 1, tâm `X = 152.0, Z = 36.0` | `SUP13_KY037_SNAP_CRADLE` | Khe `0.20 mm/bên`, lỗ mic `Ø10.5 mm`, không bị vết ghép cắt ngang |
| Còi báo động `TMB12A05` | `D8 / HW_BUZZER` | `Ø12.0 x 9.5` | Trụ giữa `P05`, tâm `X = 195.0, Z = 118.0` | `SUP18_BUZZER_SNAP_COLLAR` | Khe xuyên tâm `0.20 mm`, nằm gọn trong vùng hở `Z > 102` của `P06` |
| Cảm biến nhiệt ẩm `DHT11` | `D2 / HW_DHT11` | `28.0 x 14.0 x 7.1` | Tường ngăn `P06`, `u = 77, Y = 188.0, Z = 76.0` | `SUP12_DHT11_SNAP_CRADLE` | Khe `0.20 mm/bên`, ô thoáng `12.5 x 16.0 mm` lưu thông 2 phòng |
| 2 đèn `LED 5 mm` (PK/PN) | `D0, D4` | `Ø5.0` vòm, `Ø5.8` gờ | Tường ngăn `P06` (`u = 30` & `u = 54`, `Z = 116`) | `2x SUP17_LED5MM_RETAINING_COLLAR` | Vòm `0.05 mm/bên`, gắn chốt mộng xuyên `P06` |

## 3. Cơ cấu cửa SG90 giữ nguyên 1:1 & Kiểm tra hành trình `0° -> 92°`

- **Bảo toàn hình học 1:1:** Toàn bộ cụm cửa (`P05` ô cửa `60 x 104 mm`, kệ `P07`, cánh cửa đặc `P08` `56 x 100 x 3.0 mm`, `2x SUP10`, `SUP10B`, `SUP11`, cữ chặn `-2° / +92°` và rãnh dây `Cable_Servo_D1`) chỉ được tịnh tiến cứng `(-4.0, -81.0, 0.0) mm` về tâm trục đồng tâm **`(X = 73.0, Y = 120.5 mm)`**, tuyệt đối không scale.
- **Kiểm quét BRep 3D (`48` góc `0° -> 92°` + cữ đóng `-2°`):** **`0` va chạm ngoài ý muốn** (`max_unintended_intersection = 0.0000 mm³`), cò trắng SG90 chỉ chạm cữ chặn có chủ đích trên `P07` tại `91°–92°`.
- **Khoảng hở sau cánh cửa ở `92°`:** Mép cửa đạt `Y_max = 177.8 mm`, cách mặt trong tường sau `P02` (`Y = 208.0 mm`) **`30.2 mm`** (`>= 20.0 mm`).
- **Biên độ mô-men kéo:** Cánh cửa đặc `3.0 mm` nặng `17.55 g`; mô-men kéo xấu nhất `0.1271 kg·cm` so với lực giữ SG90 `1.8 kg·cm` -> **hệ số an toàn `14.16x`** (yêu cầu `>= 5x`; danh định `139x`).

## 4. Danh sách đầy đủ 34 chi tiết (`53` bản thể) & Phân bổ bàn in

| Mã chi tiết | Kích thước in (`mm`) | SL | Infill | Bàn in (`220 x 220`) |
| :--- | :--- | :---: | :---: | :--- |
| `P01A_BASE_TECH_piece1of2` | `148.9 x 102.9 x 3.0` | 1 | 20% | `PLATE01` |
| `P01A_BASE_TECH_piece2of2` | `135.0 x 102.9 x 3.0` | 1 | 20% | `PLATE01` |
| `P01B_BASE_HOUSE_piece1of2` | `141.9 x 118.0 x 3.0` | 1 | 20% | `PLATE02` |
| `P01B_BASE_HOUSE_piece2of2` | `144.0 x 118.0 x 3.0` | 1 | 20% | `PLATE03` |
| `P02_WALL_BACK_piece1of2` | `133.9 x 138.0 x 3.0` | 1 | 20% | `PLATE06` |
| `P02_WALL_BACK_piece2of2` | `140.0 x 138.0 x 3.0` | 1 | 20% | `PLATE05` |
| `P03_WALL_LEFT` | `100.0 x 138.0 x 3.0` | 1 | 20% | `PLATE05` |
| `P04_WALL_RIGHT` | `100.0 x 138.0 x 3.0` | 1 | 20% | `PLATE06` |
| `P05_WALL_FRONT_piece1of2` | `206.9 x 138.0 x 3.0` | 1 | 20% | `PLATE04` |
| `P05_WALL_FRONT_piece2of2` | `65.0 x 37.0 x 3.0` | 1 | 20% | `PLATE04` |
| `P06_WALL_MID` | `100.0 x 138.0 x 3.0` | 1 | 20% | `PLATE07` |
| `P07_SERVO_SHELF` | `49.0 x 29.1 x 13.0` | 1 | 100% | `PLATE04` |
| `P08_DOOR_LEAF` | `56.0 x 100.0 x 3.0` | 1 | 100% | `PLATE04` |
| `P15_TECH_FASCIA` | `206.0 x 47.0 x 3.0` | 1 | 20% | `PLATE02` |
| `SUP01B_T_CLIP_WALL` | `28.0 x 22.0 x 12.0` | 1 | 100% | `PLATE04` |
| `SUP01_CORNER_CLIP_WALL` | `24.0 x 24.0 x 12.0` | 2 | 100% | `PLATE04 x2` |
| `SUP02_CORNER_CLIP_LOW` | `18.0 x 18.0 x 8.5` | 2 | 100% | `PLATE04 x2` |
| `SUP03_SEAM_U_CLIP` | `26.0 x 7.6 x 8.2` | 2 | 100% | `PLATE04, PLATE05` |
| `SUP05B_CARRIER_TENON_PEG` | `6.0 x 6.0 x 3.0` | 15 | 100% | `PLATE04, PLATE05 x8, PLATE07 x6` |
| `SUP06_HUB_PCB_SNAP_CARRIER` | `104.0 x 84.0 x 13.6` | 1 | 100% | `PLATE03` |
| `SUP07_DUAL_RELAY_CADDY` | `54.4 x 58.8 x 11.4` | 1 | 100% | `PLATE04` |
| `SUP08_PAM8403_SNAP_TRAY` | `36.0 x 23.0 x 8.8` | 1 | 100% | `PLATE04` |
| `SUP09_SPEAKER_SNAP_RETAINER` | `44.0 x 14.0 x 12.0` | 1 | 100% | `PLATE04` |
| `SUP10B_DOOR_HORN_COUPLER` | `9.0 x 13.6 x 11.5` | 1 | 100% | `PLATE04` |
| `SUP10_DOOR_MORTISE_HINGE` | `27.2 x 12.7 x 6.2` | 2 | 100% | `PLATE04, PLATE05` |
| `SUP11_SG90_SNAP_SADDLE` | `45.0 x 16.6 x 8.6` | 1 | 100% | `PLATE05` |
| `SUP12_DHT11_SNAP_CRADLE` | `28.0 x 32.4 x 11.0` | 1 | 100% | `PLATE04` |
| `SUP13_KY037_SNAP_CRADLE` | `46.0 x 19.4 x 11.0` | 1 | 100% | `PLATE04` |
| `SUP14B_LM393_BASE_TRAY` | `36.4 x 18.4 x 10.0` | 1 | 100% | `PLATE05` |
| `SUP15B_PUMP_CRADLE` | `51.0 x 30.0 x 22.0` | 1 | 100% | `PLATE04` |
| `SUP16_DC022_STRAIN_RELIEF` | `32.0 x 16.4 x 16.5` | 1 | 100% | `PLATE05` |
| `SUP17_LED5MM_RETAINING_COLLAR` | `22.0 x 11.0 x 8.0` | 2 | 100% | `PLATE04, PLATE05` |
| `SUP18_BUZZER_SNAP_COLLAR` | `17.0 x 26.0 x 12.5` | 1 | 100% | `PLATE04` |
| `SUP19_SOIL_PROBE_CLIP` | `12.0 x 26.0 x 18.0` | 1 | 100% | `PLATE04` |

## 5. Kế hoạch 7 bàn in (`220 x 220 mm`) & Thông số Slicer khuyến nghị

Mọi file `.3mf` trong `plates/` đã nhúng sẵn cấu hình PrusaSlicer (mở trực tiếp bằng PrusaSlicer / OrcaSlicer / Bambu Studio và bấm Slice):
- **Vật liệu & đầu phun:** PLA `1.75 mm`, nozzle `0.4 mm`, layer height `0.20 mm` (lớp đầu `0.20 mm`).
- **Thành vỏ (Perimeters):** `3` vòng (`1.2 mm`), `4` lớp đáy / `4` lớp đỉnh (`>= 0.8 mm` mỗi mặt).
- **Ruột (Infill):** `20%` `rectilinear` (hoặc `gyroid`/`grid` `15–20%` nếu tùy chỉnh lại trên slicer để in nhanh hơn) cho các tấm đặc `3.0 mm`; **`100%` `rectilinear`** (đã gắn override riêng từng chi tiết trong `.3mf`) cho toàn bộ `SUP*`, `P07`, `P08`.
- **Support:** `0%` (tắt hoàn toàn). Bù chân voi (`elefant_foot_compensation`): `0.15 mm`.
- **Mẹo bám bàn (Brim):** Trên `PLATE04`, `PLATE05` và `PLATE07` có các chốt nhỏ `SUP05B` (`6 x 6 mm`) và `SUP10B`; nếu mặt bàn PEI độ bám trung bình, nên bật `outer brim 3–4 mm` cho nhóm chốt nhỏ để không bong giữa chừng.

| Bàn in (`.3mf` / `.stl`) | Số chi tiết | Cao max (`Z`) | Nhựa PLA (`g`) | Chiều dài dây (`m`) | Thời gian ước tính | Support |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `PLATE01_base` | 2 | `3.0 mm` | `72.21 g` | `24.21 m` | `8h 08m 47s` | 0% |
| `PLATE02_base_tech` | 2 | `3.0 mm` | `55.32 g` | `18.55 m` | `6h 15m 10s` | 0% |
| `PLATE03_base_mounts` | 2 | `13.6 mm` | `60.56 g` | `20.31 m` | `6h 36m 32s` | 0% |
| `PLATE04_walls_mounts` | 22 | `22.0 mm` | `138.84 g` | `46.55 m` | `14h 44m 23s` | 0% |
| `PLATE05_walls_mounts` | 16 | `16.5 mm` | `81.88 g` | `27.45 m` | `9h 02m 46s` | 0% |
| `PLATE06_walls` | 2 | `3.0 mm` | `68.29 g` | `22.90 m` | `7h 31m 42s` | 0% |
| `PLATE07_walls_mounts` | 7 | `3.0 mm` | `24.09 g` | `8.08 m` | `2h 46m 16s` | 0% |
| **Tổng cộng (7 bàn)** | **53** | **`22.0 mm`** | **`501.19 g`** | **`168.05 m`** | **`55h 05m 36s`** | **0%** |

## 6. Kết quả kiểm tra tự động (Gates G0 – G4)

- **G0 Spec Self-Check:** `0` lỗi; kiểm tra tọa độ xếp sát, khe cụm tối thiểu `5.1 mm`, khe 2 Relay `2.4 mm`.
- **G1 Solid CAD Build (FreeCAD 1.1):** `34/34` file `.stl` + `.step` khối đặc `3.0 mm`, `0` lỗi, `0` lỗ tổ ong.
- **G2 Assembly, SG90 1:1, Fit & FEA-lite (FreeCAD 1.1):** `10/10` tấm tái tạo khớp mộng sai số `0.000 mm`; `0` va chạm (tấm/ngàm/module/vùng cấm `C8/C9`); cửa SG90 quét `0°–92°` + `-2°` `0` va chạm (`30.2 mm` hở tới `P02`, mô-men `14.16x`); `8/8` R3 PASS (gồm `flat_bottom_no_feet` `Z_min = -3.0 mm`, `0` `SUP04`, `0` `P17`); `16/16` Fit Table PASS; `5/5` FEA-lite PASS (độ võng sàn phẳng `0.0388 mm <= 0.5 mm`, mộng `Y_SEAM` `FoS = 49.5x`, chốt trực tiếp `SUP06` `FoS = 114.0x`).
- **G3 Nesting & PrusaSlicer CLI (`--dont-arrange`):** `34/34` STL đạt `watertight = True`, `manifold = True`, `Z_min = 0.0 mm`, lọt vùng in `210 x 210 mm`; `7/7` file `.3mf` cắt lớp thành công, `0` lỗi cấu hình, `0` cảnh báo vượt biên bàn, `0%` support.
- **G4 Visual Audit (Blender 5.2 + PIL/Matplotlib):** `8/8` ảnh PNG `<= 1500 px`, đã kiểm tra trực quan toàn bộ 8 ảnh, nhãn sắc nét không đè cắt.

## 7. Cấu trúc thư mục

- `parts/`: `34` file `.stl` + `34` file `.step` khối đặc `3.0 mm`.
- `plates/`: `7` file `.3mf` (nhúng sẵn cấu hình slicer) + `7` file `.stl` tổng hợp cho bàn `220 x 220 mm`.
- `renders/`: `8` ảnh minh họa độ phân giải `<= 1500 px` (`01_iso_overall.png` đến `08_parts_grid_overview.png`).
- `reports/`: `assembly_report.json`, `fit_table.json`, `strength_report.json`, `plates_manifest.json`, `slice_report.json`.
- `build_meta/`: siêu dữ liệu 34 chi tiết xuất trực tiếp từ FreeCAD 1.1.
