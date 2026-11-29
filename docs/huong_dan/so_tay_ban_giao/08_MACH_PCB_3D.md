# 08. Mạch PCB Hub DIY v3.1, Nguồn Điện & Vỏ In 3D

Tài liệu này tóm tắt kiến trúc mạch in **Hub DIY v3.1**, sơ đồ 15 đầu cắm (`J1..J15`) với 40 dây đấu nối, quy tắc cấp nguồn an toàn và tổng quan các thư mục cơ khí / in 3D của ngôi nhà.

---

## 1. Thông Số Kỹ Thuật PCB Hub DIY v3.1

- **Phiên bản hiện hành:** **Hub DIY v3.1** (1 lớp đồng mặt dưới `B.Cu`, 0 via, 0 đồng mặt trên `F.Cu`, phù hợp tự ủi mạch và khoan tay tại nhà).
- **Kích thước:** `100.0 x 80.0 x 1.6 mm` (phíp FR-4 1 mặt), bo 4 góc `R3.0 mm`, 4 lỗ ốc M3 (`Ø3.2 mm`, tâm bước `90.0 x 70.0 mm`).
- **Quy mô linh kiện:** **53 footprints** = **49 linh kiện hàn** + **4 lỗ M3** (`H1..H4`), gồm:
  - `11` điện trở 1/4W (`R1..R11`, trong đó `R11 220 Ω` mới cho LED trạng thái)
  - `9` tụ lọc/chặn DC (`C1..C9`, bao gồm `C8 100 nF` lọc `+3V3` và `C9 100 µF` cho `PAM8403`)
  - `4` diode/LED (`D1, D2` 1N4007 dập xung; `D3` LED nguồn xanh 3 mm; **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** 5 mm)
  - `1` transistor NPN `Q1` (`S8050`, vỏ TO-92)
  - `2` đế cái 1x15 cắm NodeMCU v2 Amica (`U1, U2`, cách nhau `22.86 mm`)
  - `15` đầu nối (`J1, J2` domino bắt vít 5.08 mm; `J3..J15` header 2.54 mm)
  - `7` dây nhảy mặt trên (`JP1..JP7`, dây lõi đặc 22 AWG)
- **Kiểm định KiCad 10:** **0 lỗi ERC / 0 lỗi DRC** (0 cảnh báo, 0 chân chưa nối), khe hở đồng `>= 0.60 mm`, đường tín hiệu `>= 1.0 mm`, đường nguồn/GND `>= 2.0 mm`, đúng 4 cỡ mũi khoan (`0.9 / 1.1 / 1.3 / 3.2 mm`, tổng `135` lỗ).
- **Không dùng breadboard:** Toàn bộ linh kiện bảo vệ và lọc nguồn hàn trực tiếp trên PCB. Hệ thống dùng đúng **40 dây vật lý** (36 dây từ `J1..J15` + 4 dây nối giữa module ngoài), **40/40 dây dài `<= 30 cm`** (ngắn nhất `3.84 cm`, dài nhất `27.48 cm`, tổng `654.99 cm`).

> **CẢNH BÁO TRÙNG TÊN "D4" (BẮT BUỘC PHÂN BIỆT):**
> - **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω):** Linh kiện LED đỏ 5 mm hàn cạnh đế `U1`, nối từ `U1.4 (SD3/GPIO10)` qua `R11 (220 Ω)` xuống `GND`. Sáng khi mất Wi-Fi/máy chủ, tắt khi ổn định.
> - **chân NodeMCU D4 (GPIO2, J5, đèn phòng ngủ):** Chân tín hiệu tại pad `U2.5` của NodeMCU, nối ra header `J5.2` để bật/tắt bóng LED phòng ngủ (Active-LOW, có `R2 220 Ω` và `R7 10 kΩ` kéo lên `+3V3`).
> Hai mạch này nằm ở hai phía khác nhau trên bo và không liên quan nhau.

### 1.1. Bảng 11 chân NodeMCU trên PCB Hub DIY v3.1

| Chân NodeMCU | Pad đế | GPIO | Header / Ký hiệu PCB | Module / Chức năng | Ghi chú mạch bảo vệ |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **D0** | `U2.1` | `GPIO16` | `J4` (`LED_LR_D0`) | Đèn phòng khách | Active-HIGH qua `R1 220 Ω` |
| **D1** | `U2.2` | `GPIO5` | `J3` (`SERVO_D1`) | Cửa chính Servo SG90 | PWM 50 Hz, nguồn `+5V` lọc `C1 470 µF` |
| **D2** | `U2.3` | `GPIO4` | `J13` (`DHT11_D2`) | Cảm biến DHT11 | Kéo lên `+3V3` qua `R3 10 kΩ` |
| **D3** | `U2.4` | `GPIO0` | `J12` (`AUDIO_D3`) | Dự phòng Audio PWM | `R4 10 kΩ` pull-up, `C4 10 µF`, `R5/R6 2.2 kΩ`, `C5 10 nF` (giữ `INPUT`) |
| **chân NodeMCU D4 (GPIO2, J5, đèn phòng ngủ)** | `U2.5` | `GPIO2` | `J5` (`LED_BR_D4`) | Đèn phòng ngủ | Active-LOW, `R2 220 Ω` + `R7 10 kΩ` pull-up an toàn boot |
| **D5** | `U2.8` | `GPIO14` | `J15` (`KY037_D5`) | Cảm biến âm thanh KY-037 | Nguồn `+3V3`, chỉ nhận xung `DO` vỗ tay / tiếng động lớn |
| **D6** | `U2.9` | `GPIO12` | `J7` (`RLY1_PUMP_D6`) | Relay 1 xanh dương -> Máy bơm | Active-HIGH, motor ở `J2` có `D1 1N4007` + `C2 470 µF` |
| **D7** | `U2.10` | `GPIO13` | `J9` (`RLY2_AMP_D7`) | Relay 2 đỏ opto -> PAM8403 | Active-HIGH (jumper `H`), công tắc thủ công |
| **D8** | `U2.11` | `GPIO15` | `J6` (`BUZZ_D8`) | Còi báo động 5V TMB12A05 | `R9 10 kΩ` pull-down, `R10 1 kΩ -> Q1 S8050`, `D2 1N4007` |
| **A0** | `U1.1` | `ADC0` | `J14` (`SOIL_A0`) | Cảm biến độ ẩm đất LM393 | Lọc `C7 100 nF`, nguồn LM393 **chỉ dùng `+3V3`** |
| **SD3** | `U1.4` | `GPIO10` | Trên bo (`D4+R11`) | **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** | Active-HIGH, cần nạp firmware chế độ `DIO` |

### 1.2. Bảng 15 đầu cắm `J1..J15` & Màu dây chuẩn (40 dây)

Nguồn chuẩn từ `hardware/wiring_contract.py` (`HUB_CONNECTORS` và `WIRING_TABLE`):

| Đầu cắm | Ký hiệu PCB | Loại / Vị trí cạnh | Chi tiết từng chân (Màu dây -> Đích nối) |
| :---: | :--- | :--- | :--- |
| **J1** | `PWR_5V_IN` | Domino 5.08 (Trái) | `1`: **Đỏ** (`+5V` từ nguồn ngoài 5V 2A); `2`: **Đen** (`GND`) |
| **J2** | `PUMP_OUT` | Domino 5.08 (Trái) | `1`: **Đỏ** (`PUMP_5V` -> Bơm `+`); `2`: **Đen** (`GND` -> Bơm `-`) |
| **J3** | `SERVO_D1` | Header 1x3 (Trên) | `1`: **Cam** (`D1` -> SG90 PWM); `2`: **Đỏ** (`+5V` -> VCC); `3`: **Đen** (`GND` -> Nâu) |
| **J4** | `LED_LR_D0` | Header 1x2 (Trên) | `1`: **Vàng** (`D0` qua `R1` -> LED khách `+`); `2`: **Đen** (`GND` -> LED `-`) |
| **J5** | `LED_BR_D4` | Header 1x2 (Phải) | `1`: **Tím** (`+3V3` qua `R2` -> LED ngủ `+`); `2`: **Trắng** (chân NodeMCU D4/GPIO2 -> LED `-`) |
| **J6** | `BUZZ_D8` | Header 1x2 (Dưới) | `1`: **Đỏ** (`+5V` -> Buzzer `+`); `2`: **Cam** (`Q1.C` / `D8` -> Buzzer `-`) |
| **J7** | `RLY1_PUMP_D6` | Header 1x3 (Phải) | `1`: **Đỏ** (`+5V` -> Relay 1 `VCC`); `2`: **Đen** (`GND`); `3`: **Xanh lá** (`D6` -> `IN`) |
| **J8** | `RLY1_SW` | Header 1x2 (Trái trong) | `1`: **Đỏ** (`+5V` -> Relay 1 `COM`); `2`: **Vàng** (`PUMP_5V` <- Relay 1 `NO`) |
| **J9** | `RLY2_AMP_D7` | Header 1x3 (Phải) | `1`: **Đỏ** (`+5V` -> Relay 2 `DC+`); `2`: **Đen** (`DC-`); `3`: **Xanh lơ/Cyan** (`D7` -> `IN`) |
| **J10** | `RLY2_SW` | Header 1x2 (Dưới) | `1`: **Đỏ** (`+5V` -> Relay 2 `COM`); `2`: **Cam** (`AMP_5V` <- Relay 2 `NO`) |
| **J11** | `PAM8403_PWR` | Header 1x2 (Dưới) | `1`: **Đỏ** (`AMP_5V` -> PAM8403 `5V+`); `2`: **Đen** (`GND` -> `5V-`) |
| **J12** | `AUDIO_D3` | Header 1x2 (Dưới) | `1`: **Trắng** (`AUD_OUT` -> PAM8403 `L`); `2`: **Đen** (`GND` -> Audio GND) |
| **J13** | `DHT11_D2` | Header 1x3 (Trên) | `1`: **Đỏ** (`+3V3` -> `VCC`); `2`: **Xanh dương** (`D2` -> `DATA`); `3`: **Đen** (`GND`) |
| **J14** | `SOIL_A0` | Header 1x3 (Trên) | `1`: **Đỏ** (`+3V3` -> LM393 `VCC`); `2`: **Đen** (`GND`); `3`: **Xanh lá** (`A0` -> `AO`) |
| **J15** | `KY037_D5` | Header 1x3 (Phải) | `1`: **Đỏ** (`+3V3` -> `+`); `2`: **Đen** (`G`); `3`: **Vàng** (`D5` -> `DO`) |

4 dây nối ngoài bo giữa các module (đủ tổng 40 dây):
- `PAM8403 L_OUT+` -> **Vàng** -> `Loa mini 28 mm SPK+`; `PAM8403 L_OUT-` -> **Nâu** -> `SPK-` (ngõ ra cầu BTL, **tuyệt đối không nối vào `GND`**).
- `LM393 Probe +` -> **Vàng** -> `Đầu dò YL-69 nhánh A`; `LM393 Probe -` -> **Cam** -> `Đầu dò YL-69 nhánh B`.

### 1.3. Nâng cấp nhanh nếu đã lỡ làm xong bo cũ v3.0
Nếu bạn đã ăn mòn và hàn hoàn chỉnh bo cũ `v3.0` (51 footprints), **không cần in hay làm lại PCB**. Theo `docs/phan_cung/diy_pcb/DIY_GUIDE.md:126-162`, chỉ cần câu thêm 2 sợi dây mảnh (`26-28 AWG`) cho **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)**:
1. Hàn một đầu điện trở `R11 (220 Ω)` vào dây 1 nối tới pad `U1.4 (SD3/GPIO10)` ở mặt đồng dưới đế NodeMCU trái.
2. Hàn đầu còn lại của `R11` vào chân dài Anode (`+`) của LED đỏ 5 mm `D4`.
3. Hàn dây 2 từ chân ngắn Cathode (`-`, cạnh vát) của `D4` về pad `GND` gần nhất (`U1.10`), bọc kín bằng ống co nhiệt và nạp firmware ở chế độ `DIO`.

---

## 2. Sơ Đồ Khối Đường Nguồn Trên PCB Hub DIY v3.1

```text
[Adapter 5V 2A] ---> J1 (PWR_5V_IN)
                        |
                        +---> +5V Rail (C1 470uF, C2 470uF, C3 100nF, D3+R8 LED nguon)
                        |       |
                        |       +---> NodeMCU VIN (U1.15)
                        |       +---> J3 (Servo SG90, D1/GPIO5)
                        |       +---> J7 (Relay 1 cuon, D6/GPIO12) & J8 (COM/NO) ---> D1 (1N4007) ---> J2 (May bom)
                        |       +---> J9 (Relay 2 cuon, D7/GPIO13) & J10 (COM/NO) ---> C6 (100nF) + C9 (100uF) ---> J11 (PAM8403)
                        |       +---> J6 (Buzzer 5V + D2 1N4007) ---> Q1 (S8050) <--- R10 (1k) <--- D8 (GPIO15)
                        |
                        +---> [NodeMCU AMS1117-3.3] ---> +3V3 Rail (C8 100nF)
                                                            |
                                                            +---> J13 (DHT11, R3 10k, D2/GPIO4)
                                                            +---> J14 (LM393, C7 100nF, A0/ADC0)
                                                            +---> J15 (KY-037, D5/GPIO14)
                                                            +---> J5 (LED phong ngu qua R2 220R -> chan NodeMCU D4/GPIO2, R7 10k)
                                                            +---> R4 (10k) pull-up cho D3 (GPIO0)

Nhanh LED bao trang thai rieng:
  U1.4 (SD3/GPIO10, flash_mode=dio) ---> R11 (220 Ohm) ---> LED trang thai D4 (do 5mm) ---> GND
```

---

## 3. Nguồn Điện: Cắm Sạc Dự Phòng Vào Micro-USB Của ESP Có Được Không?

**Trả lời thẳng: KHÔNG dùng để vận hành cả ngôi nhà.**

- **Bắt buộc cấp nguồn `5V 2A` vào `J1` khi chạy hệ thống thật:** Servo SG90 khi quay/kẹt có thể rút xung `500-650 mA`, máy bơm mini và 2 cuộn Relay 5V cùng mạch loa PAM8403 cần nguồn `5V 2A` ổn định đi qua tụ lọc `C1/C2 470 µF` trên nhánh `+5V` từ `J1`.
- **Cổng Micro-USB của NodeMCU chỉ dùng để nạp code và xem Serial debug:** Nếu cắm sạc dự phòng vào cổng Micro-USB của NodeMCU, dòng điện phải đi qua diode chống ngược cỡ nhỏ trên bo NodeMCU (~500 mA), chỉ đủ chạy ESP8266, Wi-Fi, 2 bóng LED 5 mm và 3 cảm biến. Khi mở cửa Servo SG90, bật bơm hoặc bật Relay/PAM8403 sẽ gây sụt áp, servo giật, ESP8266 tự reset liên tục hoặc làm nóng hỏng diode trên NodeMCU.
- **Khuyến nghị an toàn:** Luôn áp dụng quy tắc **chỉ dùng một nguồn duy nhất: `J1` (`5V 2A`)** trong suốt quá trình chạy nhà mô hình.
- **Nếu cần nguồn di động (khi mang đi bảo vệ đồ án):** Dùng **sạc dự phòng có cổng ra `5V >= 2A`** kết hợp **cáp chuyển USB-A sang giắc tròn DC-022 (`5.5 x 2.1 mm`)** để cấp vào giắc nguồn nối tới **`J1`**. Khi cần cắm cáp Micro-USB vào máy tính để nạp lại firmware, **rút nguồn ở `J1` trước**.
- **Lưu ý tài liệu cũ:** Tài liệu lưu trữ `docs/luu_tru/de_tai_do_an_cu_nhan_1_nguoi_bach_khoa.md:275` có mô tả khối UPS `TP4056` + pin `18650`, nhưng đó là đề xuất cho một đề tài tham khảo khác (hộp vắc-xin ESP32-S3), **không áp dụng cho mạch Hub DIY v3.1** của đồ án này.

---

## 4. Thư Mục Xuất Bản Mạch In (`MACH_HUB_DIY_v3.1`)

Toàn bộ bộ tệp chế tạo mạch sẵn sàng đi in và mua linh kiện được gom tại thư mục anh em:
- `..\MACH_HUB_DIY_v3.1\` (đường dẫn đầy đủ: `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\MACH_HUB_DIY_v3.1\`, do nhóm phần cứng bàn giao riêng).
- Bên trong gồm: danh sách mua linh kiện (BOM), ảnh sơ đồ 2D/3D, bảng lỗ khoan, danh sách 7 dây nhảy và các tệp PDF in ủi tỉ lệ 1:1 (`toner_B.Cu_MIRRORED_1to1.pdf`, `placement_top_silk_1to1.pdf`, `drill_map.pdf`).
- Trong kho mã nguồn, bản gốc tương ứng nằm tại `docs/phan_cung/diy_pcb/` và `hardware/kicad/smarthome_hub/`.

---

## 5. Tổng Quan Các Thư Mục 3D, Cơ Khí & Vỏ Nhà

| Thư mục | Vai trò & Nội dung chính | Ghi chú sử dụng |
| :--- | :--- | :--- |
| `hardware\in 3 d\` | Bộ tệp in 3D vỏ nhà lắp mộng v2 (100% khớp mộng, không ốc vít, không keo dán): **16 bàn in** (`PLATE01..PLATE16`, `.3mf` nhúng sẵn cấu hình PrusaSlicer + `.stl`), **51 chi tiết duy nhất / 83 bản thể**, **`660.64 g` PLA** (`221.50 m`), **`0% support`**, thời gian in `73g 23p 49s`, khổ bàn `180 x 200 x 250 mm`, đã bỏ nội thất trang trí. | Mở thẳng `.3mf` trong `plates/` bằng PrusaSlicer 2.9.7+ rồi bấm Slice. Chi tiết xem `hardware\in 3 d\README.md`. |
| `hardware\blender\` | Mô hình 3D tổng thể ngôi nhà và bộ dây đấu nối (`smarthome_open_house.blend`, `system_wired_assembly.blend`, `system_wired_assembly.glb`, cấu hình chiếu render). | Phục vụ xem trực quan 3D, xuất ảnh báo cáo và giao diện Web 3D. |
| `hardware\kicad\` | Hồ sơ thiết kế điện tử KiCad 10 cho **Hub DIY v3.1** (`smarthome_hub/`: sơ đồ nguyên lý, file `.kicad_pcb`, thư viện `DIY_Hub.pretty`, `gerbers/`, `bom.csv`, `reports/` đạt 0 ERC / 0 DRC). | Nguồn sự thật mạch in PCB. |
| `hardware\mica\` | Phương án vỏ mica cắt laser dự phòng (`smarthome_mica_house.FCStd`, `mica_design.py`, `build_mica.py`, script kiểm tra va chạm khớp). | Chỉ dùng nếu muốn chuyển sang cắt mica thay vì in 3D. |
| `C:\Users\LENOVO\Desktop\in 3 d` | Bản sao sẵn mang đi in gồm 16 tệp `.3mf` / `.stl` và thư mục `IN_LAN_LUOT\` (`01_PLATE01` đến `16_PLATE16`). | **Chỉ đọc**, không chỉnh sửa trực tiếp tại Desktop. |
