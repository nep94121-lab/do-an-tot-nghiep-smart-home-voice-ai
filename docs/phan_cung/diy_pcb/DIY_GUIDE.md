# Hướng Dẫn Tự Làm Mạch PCB Một Lớp Tại Nhà (Toner Transfer + Khoan Tay)

**Dự án**: SmartHome Hub DIY v3.1 — Bo 1 lớp đồng mặt dưới (`B.Cu`), kích thước **100.0 × 80.0 × 1.6 mm**, 4 lỗ ốc M3 (`90 × 70 mm`), **53 footprints** (**49 linh kiện hàn** + 4 lỗ M3), chỉ 4 cỡ mũi khoan và 7 dây nhảy mặt trên.

> **PCB có đổi: CÓ, tối thiểu: +1 LED +1 điện trở, không đổi kích thước, lỗ, đường nguồn.**
> Chỉ thêm đúng **`D4` (LED đỏ 5 mm báo mất kết nối)** + **`R11` (220 Ω 1/4W)** nối chân `U1.4 (SD3/GPIO10)` xuống `GND` (chế độ nạp `board_build.flash_mode = dio`). Nếu bạn đã làm xong PCB bản cũ v3.0, **KHÔNG cần làm lại PCB** — xem ngay **Mục 8** cuối tài liệu.

---

## 1. Chuẩn bị vật tư & dụng cụ

- **Phíp đồng**: 1 tấm phíp đồng **1 mặt FR-4** dày `1.6 mm`, cắt kích thước `100 × 80 mm` (hoặc để dư 5 mm mỗi cạnh rồi cắt sau khi ăn mòn).
- **In & ủi mạch**: Máy in **laser mực đen** (tuyệt đối KHÔNG dùng máy in phun), giấy in ảnh bóng mỏng / giấy decal vàng / giấy tạp chí bóng (`120–150 gsm`), bàn ủi gia đình, giấy nhám mịn P800–P1200, cồn isopropyl hoặc acetone.
- **Ăn mòn đồng** (chọn 1 trong 2 cách ở Mục 4): Bột sắt(III) clorua **FeCl₃**, HOẶC hỗn hợp **Oxy già (H₂O₂ 3–6%) + Axit clohydric (HCl 10–30%)**, khay nhựa (không dùng kim loại), găng tay cao su, kính bảo hộ.
- **Khoan & hàn**: Khoan tay/khoan bàn mini, đúng **4 mũi khoan**: `0.9 mm`, `1.1 mm`, `1.3 mm`, `3.2 mm`; mỏ hàn, thiếc hàn có lõi nhựa thông, dây nhảy lõi đặc **22 AWG** (đỏ + cam), đồng hồ vạn năng.

---

## 2. In mạch đúng tỉ lệ 1:1 & Kiểm tra thanh chuẩn 50 mm

> **Nếu bạn dùng thư mục tổng hợp trên Desktop (`MACH_HUB_DIY_v3.1`):** Các file PDF/bản vẽ trong repo tương ứng với các file tên tiếng Việt sau:
> - `toner_B.Cu_MIRRORED_1to1.pdf` → **`01_IN_UI_NHIET\IN_UI_NHIET_B.Cu_DA_LAT_GUONG_1to1_v3.1.pdf`** (file mang đi in ủi)
> - `toner_B.Cu_check_NOT_mirrored_1to1.pdf` → **`01_IN_UI_NHIET\KIEM_TRA_B.Cu_KHONG_lat_guong_1to1_v3.1.pdf`** (chỉ để soi kiểm tra)
> - `placement_top_silk_1to1.pdf` → **`01_IN_UI_NHIET\VI_TRI_LINH_KIEN_MAT_TREN_1to1_v3.1.pdf`** (sơ đồ cắm linh kiện mặt trên)
> - `drill_map.pdf` → **`02_KICH_THUOC_VA_KHOAN\drill_map_v3.1.pdf`** (bản đồ khoan 1:1)

1. Mở file **`toner_B.Cu_MIRRORED_1to1.pdf`** (tức **`IN_UI_NHIET_B.Cu_DA_LAT_GUONG_1to1_v3.1.pdf`**) bằng Adobe Acrobat Reader hoặc trình đọc PDF chuẩn.
2. Trong hộp thoại Print:
   - Chọn **Actual Size / Scale 100%** (TẮT hoàn toàn *Fit to page* / *Shrink to printable area*).
   - Chọn giấy **A4**, chế độ mực **đậm nhất / Toner Density Max**, tắt *Toner Save / Eco Mode*.
3. **Kiểm tra chiều lật gương (Mirror Check)**:
   - Trên bản **`toner_B.Cu_MIRRORED_1to1.pdf`** (**`IN_UI_NHIET_B.Cu_DA_LAT_GUONG_1to1_v3.1.pdf`**), dòng chữ tiêu đề và dòng chữ dưới thanh đo phải **đọc ngược (như soi gương)** — khi úp mặt mực xuống tấm đồng để ủi, đường đồng trên phíp sẽ quay đúng chiều nhìn từ mặt dưới!
   - Đối chiếu với **`toner_B.Cu_check_NOT_mirrored_1to1.pdf`** (**`KIEM_TRA_B.Cu_KHONG_lat_guong_1to1_v3.1.pdf`** — bản này chữ đọc xuôi bình thường, chỉ dùng để kiểm tra, KHÔNG dùng để ủi).
4. **Kiểm tra thanh chuẩn 50 mm (BẮT BUỘC trước khi ủi)**:
   - Dùng thước kẹp hoặc thước kẻ chính xác đo thanh kẻ ngay dưới bo mạch có dòng chữ **`IN DUNG TI LE 1:1 - THANH NAY PHAI DO DUOC 50 mm`**.
   - Thanh đo phải đạt **đúng `50.0 mm` (sai số ≤ ±0.2 mm)**. Nếu lệch, kiểm tra lại cài đặt 100% Scale của máy in rồi in lại — nếu không, 2 thanh chân NodeMCU (30 chân, dài 35.56 mm) sẽ không cắm vừa!
5. In thêm 1 bản **`placement_top_silk_1to1.pdf`** (**`VI_TRI_LINH_KIEN_MAT_TREN_1to1_v3.1.pdf`**, tỉ lệ 1:1, không lật) và **`drill_map.pdf`** (**`02_KICH_THUOC_VA_KHOAN\drill_map_v3.1.pdf`**) lên giấy A4 thường để làm hướng dẫn khoan và cắm linh kiện.

---

## 3. Làm sạch phíp đồng & Ủi mạch (Toner Transfer)

1. Đánh sạch lớp oxit trên mặt đồng bằng giấy nhám mịn P800–P1200 (chà nhẹ đều tay theo vòng tròn tới khi đồng sáng hồng), rửa nước xà phòng, lau khô bằng cồn/acetone và **không chạm ngón tay** vào mặt đồng.
2. Cắt bản in **`toner_B.Cu_MIRRORED_1to1.pdf`** (hoặc **`01_IN_UI_NHIET\IN_UI_NHIET_B.Cu_DA_LAT_GUONG_1to1_v3.1.pdf`**) chừa viền 10 mm, **úp mặt có mực laser xuống mặt đồng**, cố định 2 cạnh bằng băng keo giấy chịu nhiệt.
3. Chỉnh bàn ủi ở mức nhiệt cao nhất (chế độ *Cotton/Linen*, khoảng `180–200 °C`, **TẮT chế độ phun hơi nước**).
4. Ép mạnh và di chuyển đều tay khắp mặt giấy trong **3–5 phút**, nhấn kỹ bằng đầu mũi bàn ủi vào 4 góc và các cụm chân header 2.54 mm.
5. Chờ tấm đồng nguội tự nhiên (2 phút), sau đó **ngâm vào nước ấm có pha vài giọt nước rửa chén trong 10–15 phút** cho giấy mềm hoàn toàn.
6. Bóc nhẹ giấy từ từ và dùng ngón tay chà nhẹ dưới vòi nước để trôi hết lớp bột giấy, để lại toàn bộ mực đen bám chắc trên đồng.
7. Soi kỹ mạch: nếu có vệt mực bị đứt hoặc rỗ nhỏ, dùng **bút lông dầu không trôi (Sharpie / bút vẽ mạch PCB)** tô dặm lại rồi để khô 5 phút.

---

## 4. Ăn mòn đồng (Etching) & An toàn hóa chất

> **CẢNH BÁO AN TOÀN**: Thực hiện nơi **thông thoáng / ngoài trời**. Bắt buộc đeo **găng tay cao su, kính bảo hộ, khẩu trang**. KHÔNG đổ trực tiếp dung dịch đồng đã ăn mòn xuống cống sinh hoạt — thu vào chai nhựa có nắp, trung hòa bằng baking soda (NaHCO₃) và xử lý theo quy định rác thải hóa chất.

### Cách A — Sắt(III) Clorua FeCl₃ (Khuyên dùng cho người mới — an toàn nhất)
1. Pha khoảng `100 g` bột FeCl₃ vào `250 ml` nước ấm (`40–50 °C`) trong khay nhựa (luôn đổ hóa chất vào nước).
2. Thả tấm mạch mặt đồng hướng lên trên, lắc nhẹ khay liên tục. Đồng sẽ tan hết sau **15–25 phút**.
3. Khi thấy toàn bộ vùng đồng thừa biến mất sạch (chỉ còn lại nền phíp trắng/vàng và đường mực đen), gắp mạch ra bằng kẹp nhựa, rửa sạch kỹ dưới vòi nước.

### Cách B — Oxy già H₂O₂ + Axit HCl (Nhanh, dung dịch trong suốt dễ quan sát)
1. **Quy tắc pha bắt buộc**: Luôn đổ **Oxy già (H₂O₂ 3–6%) trước**, sau đó mới rót từ từ **HCl (10–20%)** theo tỉ lệ thể tích khoảng **2 phần H₂O₂ : 1 phần HCl** (tuyệt đối không đổ nước/H₂O₂ vào axit đặc; tránh hít hơi clo).
2. Thả mạch vào khay nhựa, lắc nhẹ. Mạch ăn mòn rất nhanh trong **5–10 phút** (dung dịch chuyển dần sang màu xanh lục đồng clorua CuCl₂).
3. Lấy mạch ra ngay khi đồng thừa vừa sạch hoàn toàn (tránh ngâm quá lâu gây ăn lẹm dưới chân mực), rửa sạch nhiều lần với nước.

### Tẩy mực & Hoàn thiện mặt đồng
1. Dùng bông thấm **acetone hoặc xăng thơm** lau sạch lớp mực laser đen, lộ ra toàn bộ đường mạch đồng sáng bóng (`1.0 mm` tín hiệu, `2.0 mm` nguồn/GND).
2. Soi dưới ánh sáng mạnh hoặc dùng đồng hồ vạn năng kiểm tra xem còn mảnh đồng thừa nào nối tắt giữa 2 chân 2.54 mm không; nếu có, dùng mũi dao rọc giấy cạo nhẹ tách ra.
3. Cắt gọn bo theo đường viền `Edge.Cuts` (`100.0 × 80.0 mm`, có thể bo nhẹ 4 góc bán kính 3 mm bằng giũa).

---

## 5. Khoan lỗ từng bước (Đúng 4 cỡ mũi khoan)

Trong file toner đã có sẵn **dấu tâm lỗ khoan nhỏ** giữa mỗi pad đồng để tự định tâm mũi khoan. Ngoài ra, có thể dán tờ **`drill_map.pdf`** (**`02_KICH_THUOC_VA_KHOAN\drill_map_v3.1.pdf`**, tỉ lệ 1:1) lên mặt trên phíp (căn khít 4 góc `Edge.Cuts` và 4 tâm lỗ M3) để kiểm tra chéo cỡ mũi từng cụm lỗ theo bảng **`drill_table.md`** (**`02_KICH_THUOC_VA_KHOAN\drill_table.md`**).

**Thứ tự khoan từ nhỏ đến lớn (tổng 135 lỗ — đối chiếu trực tiếp [`drill_table.md`](drill_table.md))**:

| Bước | Cỡ mũi khoan | Số lỗ | Nhóm linh kiện cần khoan |
| :---: | :---: | :---: | :--- |
| **1** | **0.9 mm** | **61 lỗ** | Tất cả điện trở (`R1..R11`, gồm **`R11` MỚI**), transistor NPN (`Q1 S8050`), tụ điện (`C1..C9`), LED nguồn (`D3`), **LED trạng thái (`D4` MỚI)**, và 7 dây nhảy (`JP1..JP7`) |
| **2** | **1.1 mm** | **66 lỗ** | 2 đế cái NodeMCU (`U1, U2`), tất cả header cắm module (`J3..J15`), và 2 diode 1N4007 (`D1, D2`) |
| **3** | **1.3 mm** | **4 lỗ** | 2 domino bắt vít 5.08 mm (`J1` nguồn 5V vào, `J2` đầu ra bơm) |
| **4** | **3.2 mm** | **4 lỗ** | 4 lỗ bắt ốc M3 ở 4 góc bo (`H1..H4`, tâm cách mép bo đúng `5.0 mm`) |

*Mẹo khoan tay*: Đặt 1 miếng gỗ phẳng bên dưới phíp, giữ mũi khoan vuông góc 90°, tốc độ cao và lực ấn nhẹ để không làm bong vòng đồng `B.Cu`. Sau khi khoan xong, dùng giấy nhám mịn P1200 chà nhẹ mặt đồng để sạch ba-via rồi phủ một lớp mỏng nhựa thông pha cồn (flux) chống oxy hóa.

---

## 6. Thứ tự hàn linh kiện & Dây nhảy mặt trên

Đặt tờ **`placement_top_silk_1to1.pdf`** (**`01_IN_UI_NHIET\VI_TRI_LINH_KIEN_MAT_TREN_1to1_v3.1.pdf`**) ngay bên cạnh (hoặc dán nhẹ mặt giấy mỏng lên mặt trên rồi chọc chân xuyên qua) để cắm đúng vị trí và đúng cực tính. **Hàn từ linh kiện thấp nhất đến cao nhất**:

1. **7 dây nhảy mặt trên (`JP1..JP7` / `J-1..J-7`) — HÀN ĐẦU TIÊN**:
   - Dùng dây đồng lõi đặc **22 AWG** có vỏ cách điện (gợi ý: **Cam** cho `J-1, J-2, J-3` là `+3.3V`; **Đỏ** cho `J-4, J-5, J-6, J-7` là `+5V`).
   - Tra chiều dài từng dây trong **`jumper_list.md`** (**`08_HUONG_DAN_LAM_MACH\jumper_list.md`**, `7.62 mm` đến `35.56 mm`), cắt dư `+12 mm`, tuốt 2 đầu, bẻ góc 90° cắm từ mặt trên xuống mặt đồng `B.Cu` và hàn chặt.
   - Đảm bảo **`J-1`** (và `R4`) nằm sát mặt phíp để không cấn đáy NodeMCU.
2. **Điện trở 1/4W (`R1..R11`)**: `R1, R2,` **`R11 [MỚI]`** `= 220 Ω`; `R8, R10 = 1 kΩ`; `R5, R6 = 2.2 kΩ`; `R3, R4, R7, R9 = 10 kΩ`. Trong đó **`R11` (`220 Ω`)** đặt dọc ngay phía trên `D4` và cạnh bên phải `J8 SW` (tọa độ KiCad `79.5, 69.8` mm).
3. **Diode 1N4007 (`D1, D2`)**: Kiểm tra kỹ **vạch bạc cực âm (Cathode = chân 1)** hướng về phía `+PUMP_5V` (ở `D1`) và `+5V` (ở `D2`, dập xung cuộn dây còi buzzer nối giữa `+5V` và cực C của `Q1`), đúng theo vạch dày trên bản `placement_top_silk_1to1.pdf` (`VI_TRI_LINH_KIEN_MAT_TREN_1to1_v3.1.pdf`).
4. **Transistor NPN `Q1` (`S8050` hoặc `2N2222A`, vỏ TO-92, chân `E-B-C`)**: Uốn nhẹ 3 chân theo mẫu tam giác rộng (`TO-92_Wide_DIY`), đặt **mặt vát phẳng quay xuống cạnh dưới** đúng hình chữ D in trên silkscreen (`E` trái nối `GND`, `B` giữa nối `R10 1k`, `C` phải nối `J6.2` & `D2.2`).
5. **Tụ gốm (`C3, C5, C6, C7, C8`)**, **LED nguồn xanh 3 mm (`D3`)** và **LED trạng thái đỏ 5 mm (`D4` [MỚI])**:
   - Tụ gốm không phân cực: `C3, C6, C7, C8 = 100 nF (104)`, `C5 = 10 nF (103)`.
   - LED nguồn xanh `D3` (3 mm) & **LED trạng thái đỏ `D4` [MỚI] (5 mm, đặt giữa `C1/C2` 470 µF và hàng đế trái `U1`, ngay trên chữ in lụa `D4 STS`, tọa độ KiCad `80.0, 88.86` mm)**: uốn nhẹ chân ra bước `5.08 mm`; **chân DÀI hơn (Anode `+`)** cắm vào **chân 2 (pad tròn, có dấu `+`)** nối về `R8` (`D3`) / `R11` (`D4`); **chân NGẮN / cạnh vát phẳng (Cathode `-`)** cắm vào **chân 1 (pad vuông)** nối `GND`.
6. **Tất cả header 2.54 mm (`J3..J15`) & 2 thanh đế cái 1×15 (`U1, U2`)**:
   - *Mẹo căn thẳng `U1` và `U2`*: Cắm tạm 1 mạch NodeMCU (hoặc 2 header đực) vào 2 thanh cái `U1, U2` để cố định chuẩn khoảng cách `22.86 mm`, hàn trước 2 chân ngoài cùng mỗi thanh rồi kiểm tra vuông góc trước khi hàn hết 30 chân.
7. **Tụ hóa phân cực (`C1, C2 = 470 µF 16V`, `C9 = 100 µF 16V`, `C4 = 10 µF 16V`)**: Kiểm tra kỹ **chân dương `+` (chân dài)** vào lỗ pad vuông (chân 1), **vạch sọc trắng `-`** vào lỗ pad bầu dục (chân 2).
   - *Lưu ý riêng cho `C4` (`10 µF 16V`)*: `C4` nằm ngay phía trước hành lang cắm cáp Micro-USB của NodeMCU; nên dùng tụ lùn (`H ≤ 7 mm`) hoặc **bẻ gập thân tụ `C4` nằm ngang sát mặt bo về phía dưới/trái** trước khi hàn để không cấn đầu nhựa to của cáp Micro-USB.
8. **2 Domino bắt vít 5.08 mm (`J1, J2`)**: Miệng đưa dây hướng ra cạnh trái bo mạch, hàn đủ thiếc dày vì chịu dòng nguồn 5V và bơm nước.

---

## 7. Kiểm tra thông mạch bằng đồng hồ vạn năng (BẮT BUỘC trước khi cắm NodeMCU)

Chuyển đồng hồ về thang đo **thông mạch (Buzzer / Ω)**, **CHƯA cắm NodeMCU và CHƯA cấp nguồn**:

1. **Kiểm tra KHÔNG chạm chập (Short Check)**:
   - Đo giữa `+5V` (`J1.1`) và `GND` (`J1.2`): **KHÔNG kêu bíp** (điện trở tăng dần do tụ 470 µF nạp, sau vài giây > vài kΩ).
   - Đo giữa `+3.3V` (`U1.11`) và `GND` (`U1.10`): **KHÔNG kêu bíp**.
   - Đo giữa `+5V` (`J1.1`) và `+3.3V` (`U1.11`): **KHÔNG kêu bíp**.
2. **Kiểm tra thông mạch đường nguồn, 7 dây nhảy & nhánh LED trạng thái `D4/R11`**:
   - `GND` (`J1.2`) phải thông mạch tới: `U1.10`, `U1.14`, `U2.7`, `U2.14`, `D4.1 (Cathode -)`, `Q1.1 (E)`, `J2.2`, `J3.3`, `J4.2`, `J7.2`, `J9.2`, `J11.2`, `J12.2`, `J13.3`, `J14.2`, `J15.2`.
   - `+5V` (`J1.1`) phải thông mạch tới: `U1.15`, `J8.1`, `J10.1`, và qua `J-4..J-7` tới `J6.1 (+)`, `J9.1`, `J7.1`, `J3.2`.
   - `+3.3V` (`U1.11`) phải thông mạch qua `J-1, J-2, J-3` tới: `U2.6`, `U2.15`, `J14.1`, `J15.1`, `J13.1`.
   - **Nhánh LED trạng thái mới (`SD3 / GPIO10`)**: đo thông mạch `U1.4 (SD3)` ↔ `R11.1`; đo điện trở giữa `U1.4` và `D4.2 (Anode +)` đạt `~220 Ω`; đo `D4.1 (Cathode -)` ↔ `GND` thông mạch `0 Ω`.
3. **Thử cấp nguồn nguội (Smoke Test)**:
   - Cấp nguồn **5V 2A** vào `J1` (chưa cắm NodeMCU): LED nguồn xanh `D3` phải sáng ngay; dùng đồng hồ đo DC xác nhận `J1.1`, `U1.15`, `J3.2`, `J7.1`, `J9.1` đều đúng `5.0 V ± 0.2 V`.
   - Ngắt nguồn `J1`, cắm **NodeMCU v2 Amica** đúng chiều (**cổng Micro-USB quay xuống cạnh dưới**, hướng về `J12`), cấp nguồn `5V 2A` vào `J1` lại và đo `U1.11` / `J13.1` xác nhận đúng `3.3 V ± 0.1 V`. Ngay khi NodeMCU chạy firmware bản mới (Flash `DIO`), **LED đỏ `D4` sáng liên tục** trong lúc khởi động/chưa nối Server và **tự TẮT** khi cả Wi-Fi và Server đều kết nối thành công. Sau đó mới cắm lần lượt các module ngoại vi.

### 7.1. CẢNH BÁO AN TOÀN NGUỒN: Nguồn 5V 2A tại `J1` vs Sạc dự phòng / USB (TUYỆT ĐỐI KHÔNG CẮM CÙNG LÚC)

> **CẢNH BÁO CHẬP / XUNG ĐỘT NGUỒN (đã kiểm tra trực tiếp trên sơ đồ nguyên lý `smarthome_hub.kicad_sch`):**
> Chân **`J1.1`** của domino nguồn 5V nối **trực tiếp** vào thanh **`+5V`** và chân **`U1.15 (VIN)`** của NodeMCU — **trên bo PCB Hub DIY v3.1 KHÔNG có diode bảo vệ hay diode cách ly (OR-ing diode)** giữa `J1` và `VIN`.

1. **Chạy toàn bộ mô hình nhà thật BẮT BUỘC dùng Adapter ngoài 5V 2A cấp vào domino `J1` (`J1.1 = +5V`, `J1.2 = GND`)**:
   - Toàn bộ các tải công suất gồm **Servo `SG90`** (`J3`, dòng đỉnh khi xoay/kẹt ~500–650 mA), **2 module Relay 5V** (`J7, J9`), **máy bơm chìm 3–6V** (`J2`), **mạch khuếch đại `PAM8403` + loa 8 Ω** (`J11`), **còi báo động 5V** (`J6`) và **NodeMCU** đều lấy dòng trực tiếp từ `J1` qua 2 tụ lọc chính `C1, C2` (`470 µF 16V`).
2. **Không dùng sạc dự phòng (Power Bank) hay cổng USB máy tính cắm qua Micro-USB để chạy hệ thống nhà**:
   - Cổng Micro-USB trên NodeMCU v2 Amica đi qua diode chống ngược nội bộ (bị sụt áp ~0.3–0.5 V) trước khi cấp ngược yếu ra chân `VIN` (`U1.15` → thanh `+5V` trên Hub).
   - Nguồn qua Micro-USB chỉ đủ để **nạp firmware, mở Serial Monitor hoặc test riêng bo NodeMCU khi tháo tải**. Nếu dùng sạc dự phòng cấp qua Micro-USB cho cả ngôi nhà, thanh `+5V` bị sụt áp nghiêm trọng khi servo quay hoặc relay/bơm đóng → ESP8266 bị tụt áp (brownout), reset liên tục hoặc servo/bơm không chạy nổi.
3. **TUYỆT ĐỐI KHÔNG cắm đồng thời `J1 (5V 2A)` và cáp USB máy tính / sạc dự phòng vào cổng Micro-USB NodeMCU**:
   - Do không có diode cách ly trên bo Hub, cắm cả hai nguồn cùng lúc sẽ ép 2 đường 5V đấu song song trực tiếp với nhau, gây dòng ngược xông vào cổng USB máy tính hoặc làm hỏng diode nội bộ trên NodeMCU / sạc dự phòng.
   - **Quy tắc thao tác an toàn**: Trước khi cắm cáp Micro-USB để nạp code hoặc debug Serial, **bắt buộc rút nguồn `5V 2A` khỏi domino `J1`** (hoặc **nhấc thẳng bo NodeMCU ra khỏi 2 đế `U1/U2`** rồi mới cắm USB; nạp xong rút USB trước khi cắm lại NodeMCU và bật `J1`).

---

## 8. Nếu bạn đã làm xong PCB bản cũ (không in lại)

> **PCB có đổi: CÓ, tối thiểu: +1 LED +1 điện trở, không đổi kích thước, lỗ, đường nguồn.**
> Nếu bạn **đã ăn mòn và hàn xong bo PCB Hub v3.0 (bản cũ 51 footprints)**, bạn **KHÔNG cần in hay ăn mòn lại PCB**. Chỉ cần câu thêm đúng **1 LED đỏ 5 mm (`D4`) + 1 điện trở `220 Ω` 1/4W (`R11`)** bằng **2 sợi dây mảnh** trong khoảng 5 phút theo hướng dẫn sau:

### 8.1. Chuẩn bị linh kiện câu ngoài (2 linh kiện + 2 dây)
- `01` bóng **LED đỏ 5 mm** (`D4`, điện áp rơi `Vf ≈ 2.0 V`).
- `01` điện trở **`220 Ω` 1/4W** (`R11`, vòng màu: Đỏ – Đỏ – Nâu – Vàng kim; dòng `If ≈ (3.3 - 2.0) / 220 ≈ 5.9 mA`, rất an toàn cho chân GPIO10).
- `02` sợi dây mảnh bọc cách điện (`26–28 AWG` hoặc cắt 1 cặp dây Dupont, dài `10–15 cm`), 1 mẩu ống co nhiệt hoặc băng keo cách điện.

### 8.2. Sơ đồ câu 2 dây từng bước (từ chân `U1.4` và `GND`)
1. **Xác định đúng chân `U1.4 (SD3 / GPIO10)`** ở mặt đồng (`B.Cu`) phía dưới đế cắm NodeMCU bên trái **`U1`**:
   - Đặt bo mặt đồng hướng lên (hoặc đếm từ chân `U1.1` = lỗ vuông góc trên bên trái `A0`):
     - Chân 1: `A0` (nối về tụ `C7` / `J14`)
     - Chân 2: `RSV` (trống)
     - Chân 3: `RSV` (trống)
     - **Chân 4: `SD3 (GPIO10)`** ← **Hàn dây số 1 vào đúng pad này!**
2. **Hàn nối tiếp `R11 (220 Ω)` với chân dương LED `D4` (đúng cực tính)**:

   | Chân LED đỏ 5 mm (`D4`) | Cách nhận biết trên thân LED | Đấu nối chính xác |
   | :--- | :--- | :--- |
   | **Anode (`+`, cực dương)** | **Chân DÀI hơn**, bản cực kim loại bên trong **nhỏ hơn** | Hàn vào một đầu điện trở **`R11 (220 Ω)`** → đầu kia của `R11` hàn dây số 1 về pad **`U1.4 (SD3 / GPIO10)`** |
   | **Cathode (`-`, cực âm)** | **Chân NGẮN hơn**, vành nhựa đế LED có **cạnh vát phẳng**, bản cực bên trong **to hơn** | Hàn dây số 2 về bất kỳ pad **`GND`** gần nhất trên bo (gần nhất là **`U1.10 (GND)`** — chân thứ 10 cùng hàng `U1`, hoặc vòng đồng `GND` ngoài mép trái) |

3. Bọc kín mối hàn giữa `R11` và 2 chân LED bằng **ống co nhiệt** (hoặc băng keo cách điện) để tuyệt đối không chạm chập vào vỏ kim loại ESP8266 hay các chân lân cận.

### 8.3. Vị trí gắn LED `D4` trong mô hình nhà (KHÔNG sửa file in 3D)
- **Không cần sửa hay in lại bất kỳ chi tiết STL nào.** Xoắn gọn 2 dây từ mặt dưới `U1.4`/`GND` luồn ra mép bo PCB trên khay `P16_PCB_PLATE`:
  - **Cách khuyên dùng (nhìn rõ từ mặt ngoài):** Dẫn đầu bóng LED đỏ 5 mm ló nhẹ ra tại **khe thoáng kỹ thuật trên tấm mặt trước `P15_TECH_FASCIA`** (cạnh vị trí lỗ cáp nguồn/loa) và cố định bằng một mẩu băng keo 2 mặt mỏng hoặc ống co nhiệt — không cần khoan hay chỉnh file in 3D.
  - **Cách gọn trên bo:** Nếu mặt hộp kỹ thuật để thoáng/trong suốt, đặt thân LED đỏ hướng lên ngay khoảng trống bên trái đế `U1` (giữa `C1` và `U1`, chính là vị trí của `D4` trên PCB v3.1).

### 8.4. Lưu ý quan trọng về chế độ nạp Flash `DIO` vs `QIO` cho chân `SD3 (GPIO10)`
- Trên ESP8266, chân `SD3 (GPIO10)` dùng chung với đường dữ liệu Flash khi chạy chế độ 4-dây (`QIO/QOUT`), nhưng được **giải phóng hoàn toàn làm GPIO thường** khi chip chạy chế độ 2-dây (**`DIO`**).
- Dự án đã **ghim cứng `board_build.flash_mode = dio`** trong `firmware/esp8266_smarthome/platformio.ini`. Khi bạn nạp firmware bằng `hardware\flash_and_setup.ps1` hoặc `pio run -d firmware/esp8266_smarthome -t upload`, `esptool` sẽ tự ghi header chế độ `DIO` — mạch khởi động ổn định 100% và điều khiển `D4` bình thường.
- **Nếu bo NodeMCU của bạn trước đó từng nạp bằng chế độ `QIO`** (hoặc dùng Arduino IDE để mặc định `QIO`):
  1. Nếu nạp ở `QIO` trong khi đã nối `D4+R11` vào `SD3`, mạch có thể không boot hoặc bị reset lặp (Watchdog).
  2. **Cách xử lý:** Rút tạm NodeMCU khỏi đế (hoặc nhấc tạm dây `U1.4`), nạp lại firmware một lần bằng PlatformIO (`board_build.flash_mode = dio`) hoặc chọn `Tools -> Flash Mode -> DIO` trong Arduino IDE, rồi cắm lại vào bo. Sau khi đã nạp ở chế độ `DIO`, mọi lần cấp nguồn tiếp theo LED `D4` hoạt động hoàn toàn ổn định.
