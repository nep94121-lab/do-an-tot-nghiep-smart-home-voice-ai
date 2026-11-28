# Danh Sách Linh Kiện Hàn Trên PCB Hub DIY 1 Lớp (BOM Đi Mua & Hàn — v3.1)

> **PCB có đổi: CÓ, tối thiểu: +1 LED +1 điện trở, không đổi kích thước, lỗ, đường nguồn.**
> - Giữ nguyên tuyệt đối kích thước bo **`100.0 × 80.0 × 1.6 mm`**, 1 lớp đồng mặt dưới (`B.Cu`), **0 via**, giữ nguyên 4 lỗ M3 (`H1–H4`, `90 × 70 mm`), giữ nguyên 7 dây nhảy (`JP1–JP7`), **0 thay đổi file in 3D**.
> - Chỉ bổ sung đúng **2 linh kiện hàn mới**: **`D4`** (LED đỏ 5 mm) và **`R11`** (điện trở 220 Ω 1/4W) nối từ chân `U1.4 (SD3 / GPIO10)` xuống `GND` để báo mất kết nối Wi-Fi/Server (yêu cầu nạp firmware chế độ `board_build.flash_mode = dio`).

## Bảng Tổng Hợp Số Lượng Linh Kiện PCB (Trước / Sau)

| Hạng mục | Bản cũ (v3.0) | Thay đổi | Bản mới (v3.1) | Ghi chú |
| :--- | :---: | :---: | :---: | :--- |
| **Tổng linh kiện hàn trực tiếp lên PCB** | **47** | **+2 (`D4`, `R11`)** | **49** | Toàn bộ các dòng trong Bảng 1 bên dưới |
| Lỗ khoan bắt ốc M3 (`H1–H4`, NPTH, không hàn) | 4 | 0 | 4 | Giữ nguyên tọa độ `(5,5), (95,5), (5,75), (95,75)` mm |
| **Tổng Footprints trong KiCad (`bom.csv`)** | **51** | **+2** | **53** | Khớp 100% `smarthome_hub.kicad_pcb` & `bom.csv` |

### Vật tư gia công phíp đồng & cơ khí (mua kèm)
- **Phíp đồng**: 1 tấm phíp đồng **1 mặt FR-4** dày `1.6 mm`, kích thước tối thiểu `110 × 90 mm` (cắt hoàn thiện đúng `100.0 × 80.0 mm`, đồng 1 oz / 35 µm).
- **Mũi khoan PCB hợp kim/HSS**: đúng 4 cỡ `0.9 mm`, `1.1 mm`, `1.3 mm`, và `3.2 mm`.
- **Ốc & trụ đồng/nylon M3**: 4 bộ M3 × 10 mm (pattern lỗ `90.0 × 70.0 mm`).

## Bảng 1. CHỈ Linh Kiện Hàn Trực Tiếp Lên PCB (Tổng = 49 linh kiện, KHÔNG bao gồm module cắm ngoài)

| STT | Ký hiệu (Refs) | Giá trị / Quy cách / Kiểu chân | SL / PCB | SL khuyên mua (+dự phòng) | Mũi khoan | Mục đích | Ghi chú |
| ---: | :--- | :--- | :---: | :--- | :---: | :--- | :--- |
| 1 | `D4` | LED đỏ 5 mm (chân uốn P=5.08 mm, `LED_D5.0mm_P5.08mm_DIY`) | **1** | 3 bóng (dư dự phòng) | 0.9 mm | Đèn báo mất kết nối Wi-Fi/Server trên chân `SD3/GPIO10` (Active-HIGH, Flash DIO) | **MỚI (đèn báo)** |
| 2 | `R11` | Điện trở 220 Ω 1/4W 5% chân cắm (`R_Axial_P10.16mm_DIY`) | **1** | 5 chiếc (dư dự phòng) | 0.9 mm | Hạn dòng LED trạng thái `D4` (`If ≈ 5.9 mA @ 3.3V`) | **MỚI (đèn báo)** |
| 3 | `C1`, `C2` | Tụ hóa 470 µF 16V chân cắm D8.0×P3.5 mm (`CP_Radial_D8.0mm_P3.50mm_DIY`) | **2** | 4 chiếc | 0.9 mm | Lọc nguồn chính `+5V`, chống sụt áp cho Servo SG90 (`C1`) và Máy bơm (`C2`) | Giữ nguyên (có cực +/-) |
| 4 | `C3`, `C6`, `C7`, `C8` | Tụ gốm 100 nF (mã 104) 50V P5.0 mm (`C_Disc_D5.0mm_P5.00mm_DIY`) | **4** | 6 chiếc | 0.9 mm | Lọc nhiễu cao tần trên `+5V` (`C3`), `AMP_5V` (`C6`), `A0` (`C7`), `+3.3V` (`C8`) | Giữ nguyên (không cực) |
| 5 | `C4` | Tụ hóa 10 µF 16V lùn H≤7 mm D5.0×P3.5 mm (`CP_Radial_D5.0mm_P3.50mm_DIY`) | **1** | 3 chiếc | 0.9 mm | Tụ chặn DC cô lập chân boot-strap `D3/GPIO0` (`C4`, bẻ nằm ngang tránh cáp USB) | Giữ nguyên (có cực +/-) |
| 6 | `C5` | Tụ gốm 10 nF (mã 103) 50V P5.0 mm (`C_Disc_D5.0mm_P5.00mm_DIY`) | **1** | 3 chiếc | 0.9 mm | Tụ lọc thông thấp RC trên đường âm thanh dự phòng `J12` (`C5`) | Giữ nguyên (không cực) |
| 7 | `C9` | Tụ hóa 100 µF 16V chân cắm D6.3×P3.5 mm (`CP_Radial_D6.3mm_P3.50mm_DIY`) | **1** | 3 chiếc | 0.9 mm | Tụ dự trữ năng lượng trên bo cho nhánh nguồn loa `AMP_5V` (`C9`) | Giữ nguyên (có cực +/-) |
| 8 | `D1`, `D2` | Diode chỉnh lưu 1N4007 1000V 1A vỏ DO-41 (`D_DO41_P10.16mm_DIY`) | **2** | 4 chiếc | 1.1 mm | Diode dập xung ngược (flyback) bảo vệ máy bơm (`D1`) và còi 5V (`D2`) | Giữ nguyên (vạch bạc K) |
| 9 | `D3` | LED xanh lá 3 mm (chân uốn P=5.08 mm, `LED_D3.0mm_P5.08mm_DIY`) | **1** | 3 bóng (dư dự phòng) | 0.9 mm | Đèn báo có nguồn chính `+5V` trên bo (`D3` nối tiếp `R8 1kΩ`) | Giữ nguyên (chân dài +) |
| 10 | `J1`, `J2` | Domino bắt vít KF301 / MKDS 2 chân P=5.08 mm (`TerminalBlock_MKDS_1x02_P5.08mm_DIY`) | **2** | 3 cái | 1.3 mm | Cầu đấu dây chịu dòng cao: nguồn chính 5V (`J1`) và ngõ ra máy bơm (`J2`) | Giữ nguyên |
| 11 | `J3`, `J7`, `J9`, `J13`, `J14`, `J15` | Header đực 1×3 chân thẳng P=2.54 mm (`PinHeader_1x03_P2.54mm_DIY`) | **6** | 6 cụm (mua 1 thanh đực 1×40 bẻ đủ) | 1.1 mm | Cổng cắm dây Dupont 3 chân cho Servo, Relay 1/2, DHT11, LM393, KY-037 (`J3, J7, J9, J13..J15`) | Giữ nguyên |
| 12 | `J4`, `J5`, `J6`, `J8`, `J10`, `J11`, `J12` | Header đực 1×2 chân thẳng P=2.54 mm (`PinHeader_1x02_P2.54mm_DIY`) | **7** | 7 cụm (mua 1 thanh đực 1×40 bẻ đủ) | 1.1 mm | Cổng cắm dây Dupont 2 chân cho LED, còi, tiếp điểm relay, PAM8403 (`J4..J6, J8, J10..J12`) | Giữ nguyên |
| 13 | `Q1` | Transistor NPN S8050 (hoặc 2N2222A, TO-92 E-B-C, `TO-92_Wide_DIY`) | **1** | 3 con | 0.9 mm | Lái cực âm low-side cho còi báo động 5V (`Q1`, bảo vệ chân boot `D8/GPIO15`) | Giữ nguyên (mặt vát xuống) |
| 14 | `R1`, `R2` | Điện trở 220 Ω 1/4W 5% chân cắm (`R_Axial_P10.16mm_DIY`) | **2** | 5 chiếc (dư dự phòng) | 0.9 mm | Hạn dòng LED Phòng khách (`R1`→J4) và Phòng ngủ (`R2`→J5) | Giữ nguyên |
| 15 | `R3`, `R4`, `R7`, `R9` | Điện trở 10 kΩ 1/4W 5% chân cắm (`R_Axial_P10.16mm_DIY`) | **4** | 7 chiếc (dư dự phòng) | 0.9 mm | Kéo lên/kéo xuống an toàn boot & cảm biến: `R3`(DHT11), `R4`(D3), `R7`(D4), `R9`(D8) | Giữ nguyên |
| 16 | `R5`, `R6` | Điện trở 2.2 kΩ 1/4W 5% chân cắm (`R_Axial_P10.16mm_DIY`) | **2** | 5 chiếc (dư dự phòng) | 0.9 mm | Cầu phân áp RC tín hiệu âm thanh PWM `D3` vào PAM8403 (`R5`, `R6`) | Giữ nguyên |
| 17 | `R8`, `R10` | Điện trở 1 kΩ 1/4W 5% chân cắm (`R_Axial_P10.16mm_DIY`) | **2** | 5 chiếc (dư dự phòng) | 0.9 mm | Hạn dòng LED nguồn `D3` (`R8`) và cực Base transistor `Q1` (`R10`) | Giữ nguyên |
| 18 | `U1`, `U2` | Đế cái (Female Pin Socket) 1×15 chân P=2.54 mm (`PinSocket_1x15_P2.54mm_DIY`) | **2** | 2 thanh (hoặc 1 thanh 1×40 cắt đôi) | 1.1 mm | Đế cắm mạch NodeMCU ESP8266 v2 Amica (`U1` trái, `U2` phải, cách nhau 22.86 mm) | Giữ nguyên |
| 19 | `JP1`, `JP2`, `JP3`, `JP4`, `JP5`, `JP6`, `JP7` | Dây nhảy mặt trên đồng lõi đặc 22 AWG (`JP1..JP7`, 7.62–35.56 mm) | **7** | 1 cuộn nhỏ / 0.5 m dây đồng 22 AWG (đỏ + cam) | 0.9 mm | 7 cầu nối mặt trên cho đường nguồn `+3.3V` (`JP1–JP3`) và `+5V` (`JP4–JP7`) | Giữ nguyên (hàn đầu tiên) |
| — | **TỔNG CỘNG** | **Tất cả linh kiện hàn trên PCB (`47` cũ + `2` mới)** | **49** | — | **4 cỡ** | **Khớp 100% `bom.csv` & KiCad PCB** | **`D4`, `R11` MỚI** |

---

## Phụ lục: Module cắm vào PCB (không phải linh kiện hàn)

Các mô-đun dưới đây **đã có sẵn / cắm ngoài vào đế hoặc header** trên PCB bằng dây Dupont / domino vít, **KHÔNG tính vào số lượng 49 linh kiện hàn ở Bảng 1**:

| STT | Module / Ngoại vi cắm ngoài | Cổng trên PCB | Chân NodeMCU | Ghi chú kết nối |
| ---: | :--- | :---: | :---: | :--- |
| 1 | NodeMCU ESP8266 v2 Amica (`CP2102`, `48.26 × 25.40 mm`) | `U1`, `U2` | 2×15 pin (`22.86 mm`) | Cắm vào 2 đế cái 1×15 (`USB` hướng xuống cạnh dưới) |
| 2 | Nguồn DC 5V 2A + giắc `DC-022` | `J1` (`PWR_5V_IN`) | `+5V`, `GND` | Vặn vít domino 5.08 mm (`+` chân 1, `-` chân 2) |
| 3 | Động cơ Servo `SG90` (cửa chính) | `J3` (`SERVO_D1`) | `D1 / GPIO5` | 3 dây Dupont: SIG / +5V / GND |
| 4 | Đèn LED 5 mm Phòng khách (ngoài bo) | `J4` (`LED_LR_D0`) | `D0 / GPIO16` | Qua `R1 220 Ω` trên PCB (Active-HIGH) |
| 5 | Đèn LED 5 mm Phòng ngủ (ngoài bo) | `J5` (`LED_BR_D4`) | `D4 / GPIO2` | Active-LOW an toàn boot qua `R2 220 Ω` + `R7 10 kΩ` |
| 6 | Còi báo động Buzzer chủ động 5V (`TMB12A05`) | `J6` (`BUZZ_D8`) | `D8 / GPIO15` | Lái low-side qua `Q1 S8050` + `R10 1 kΩ` + `D2 1N4007` |
| 7 | Module Relay 1 (Xanh 5V `SRD-05VDC` — Bơm) | `J7`, `J8` | `D6 / GPIO12` | `J7`: 5V/GND/D6; `J8`: COM=`+5V`, NO=`PUMP_5V` |
| 8 | Máy bơm chìm mini DC `3–6V` | `J2` (`PUMP_OUT`) | Qua Relay 1 | Vặn vít domino 5.08 mm, có `D1 1N4007` dập xung |
| 9 | Module Relay 2 (Đỏ Opto 5V, jumper `H` — Công tắc loa thủ công) | `J9`, `J10` | `D7 / GPIO13` | `J9`: 5V/GND/D7; `J10`: COM=`+5V`, NO=`AMP_5V` |
| 10 | Mạch khuếch đại âm thanh `PAM8403` | `J11`, `J12` | `D3 / GPIO0` (dự phòng) | `J11`: `AMP_5V`/GND; `J12`: `AUD_OUT`/GND |
| 11 | Loa tròn mini `28 mm 8 Ω 0.5 W` | `PAM8403 L_OUT+/-` | Cầu BTL | Đấu vi sai vào `PAM8403`, không nối GND |
| 12 | Cảm biến Nhiệt độ & Độ ẩm `DHT11` (3 chân) | `J13` (`DHT11_D2`) | `D2 / GPIO4` | `3.3V` / `D2` (có `R3 10 kΩ` trên PCB) / `GND` |
| 13 | Cảm biến Độ ẩm Đất `LM393` + đầu dò `YL-69` | `J14` (`SOIL_A0`) | `A0 / ADC0` | Bắt buộc `3.3V` / `GND` / `AO→A0` (lọc `C7, C8`) |
| 14 | Cảm biến Âm thanh `KY-037 / KY-038` (vỗ tay / tiếng động lớn) | `J15` (`KY037_D5`) | `D5 / GPIO14` | Bắt buộc `3.3V` / `GND` / `DO→D5` (không ghi âm giọng nói) |
