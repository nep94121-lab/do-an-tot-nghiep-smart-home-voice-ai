"""Chapter 3: Công nghệ và linh kiện sử dụng (PCB Hub DIY v3.1, Electrical Design, Firmware & Core Tech)."""

from __future__ import annotations

import pathlib

from .code_excerpts import load_code_excerpt
from .docx_helpers import ReportBuilder


def build_chapter_3(rb: ReportBuilder, assets_dir: pathlib.Path) -> None:
    demo_dir = assets_dir / "demo"
    diagrams_dir = assets_dir / "diagrams"
    logos_dir = assets_dir / "logos"
    sw_dir = assets_dir / "software"

    rb.add_chapter(3, "CÔNG NGHỆ VÀ LINH KIỆN SỬ DỤNG")
    rb.add_para(
        "Trong chương này, em trình bày chi tiết thiết kế mạch điện tử làm trung tâm của hệ thống nhà thông minh, "
        "từ vi điều khiển NodeMCU ESP8266 v2 Amica, các cảm biến, thiết bị chấp hành, tính toán giá trị linh kiện bảo vệ, "
        "hướng dẫn đấu nguồn an toàn 5V 2A tại domino J1, đến thiết kế mạch in PCB Hub DIY v3.1, lưu đồ hoạt động firmware "
        "và bộ công nghệ phần mềm cốt lõi. Điểm quan trọng của phiên bản báo cáo này là phân tách minh bạch giữa bản vẽ PCB "
        "gốc (giữ đầy đủ 15 cổng J1–J15 làm dự phòng mở rộng) và nguyên mẫu vật lý đã hàn mặt đồng vận hành thực tế "
        "(5 thiết bị chấp hành, 2 cảm biến và 2 LED chỉ thị trạng thái; lược bỏ các mô-đun âm thanh DNP)."
    )

    # ===== 3.1. KIẾN TRÚC MẠCH ĐIỆN TỬ & NODEMCU ESP8266 =====
    rb.add_h2("3.1. Kiến trúc mạch điện tử và vi điều khiển NodeMCU ESP8266 v2 Amica")
    rb.add_para(
        "Để đảm bảo an toàn điện tuyệt đối trong môi trường học tập và trình diễn mô hình, em thiết kế toàn bộ hệ thống "
        "vận hành ở mức điện áp một chiều thấp 5V DC và 3,3V DC, không dùng tải xoay chiều 220V AC. "
        "Thay vì cắm dây rải rác trên bảng thử nghiệm breadboard trắng dễ lỏng tiếp xúc, em xây dựng một bo mạch tập trung "
        "PCB Hub DIY v3.1 một lớp đồng đáy (hàn trực tiếp linh kiện cắm lỗ THT), cắm gọn vi điều khiển và các đầu nối ngoại vi. "
        "Trên nguyên mẫu vật lý đã hoàn thiện, 10 cổng phục vụ nguồn, 5 thiết bị chấp hành và 2 cảm biến được lắp đầy đủ; "
        "5 cổng dự phòng (J9–J12 và J15) được để trống (DNP) để thuận tiện mở rộng về sau mà không cần thiết kế lại mạch in."
    )
    rb.add_para(
        "Vi điều khiển trung tâm em lựa chọn là NodeMCU ESP8266 v2 Amica [13] sử dụng nhân ESP8266EX [1]. "
        "Bo mạch có bộ xử lý 32-bit xung nhịp 80/160 MHz, bộ nhớ Flash 4 MB đủ lớn để chia phân vùng hệ thống tệp LittleFS "
        "lưu thông tin Wi-Fi khi chạy thực tế, tích hợp Wi-Fi 2,4 GHz chuẩn IEEE 802.11 b/g/n và chip nạp USB-UART CP2102 "
        "ổn định trên Windows. Bản v2 Amica có kích thước gọn 48,26 × 25,40 mm với khoảng cách hai hàng chân tiêu chuẩn "
        "0,9 inch (22,86 mm), cắm khớp trực tiếp vào cặp đế cái 1×15 chân U1 và U2 trên bo mạch PCB Hub."
    )

    rb.add_figure(
        diagrams_dir / "diag_hw_block.png",
        "Sơ đồ khối phần cứng thực tế trên PCB Hub DIY v3.1",
        max_width_cm=14.4,
        max_height_cm=8.2,
        kind="diagram",
    )

    rb.add_para(
        "Khi phân chân cho ESP8266, khó khăn lớn nhất là ba chân định chế độ khởi động (boot-strap) theo tài liệu kỹ thuật của Espressif [1]: "
        "D3 (GPIO0) và D4 (GPIO2) bắt buộc ở mức cao (HIGH) lúc bật nguồn để chạy chương trình bình thường, "
        "còn D8 (GPIO15) bắt buộc ở mức thấp (LOW). Ngoài ra, chân SD3 (GPIO10) chỉ dùng làm ngõ ra LED trạng thái khi chế độ nạp flash "
        "được cấu hình là DIO thay vì QIO. Nếu đấu tải trực tiếp không có điện trở kéo hoặc mạch cách ly, "
        "ESP8266 sẽ bị treo khi khởi động hoặc làm còi báo động kêu giả mỗi lần cấp điện. "
        "Bảng 3.1 khóa cứng toàn bộ ánh xạ chân trên NodeMCU và chỉ rõ trạng thái lắp đặt trên nguyên mẫu vật lý."
    )

    rb.add_table(
        "Bảng khóa cứng chân NodeMCU ESP8266 v2 Amica (thiết kế PCB v3.1 và trạng thái nguyên mẫu thật)",
        ["Chân", "GPIO", "Macro firmware", "Cổng PCB", "Thiết bị / Chức năng", "Trạng thái lắp thật", "Cực tính & An toàn khởi động"],
        [
            ("D0", "GPIO16", "PIN_LIVING_LIGHT", "J4", "Đèn LED phòng khách", "Đã lắp", "Active-HIGH qua R1 220 Ω"),
            ("D1", "GPIO5", "PIN_MAIN_DOOR_SERVO", "J3", "Servo SG90 cửa chính", "Đã lắp", "PWM 50 Hz (500–2400 µs; 0°/90°), lọc C1 470 µF"),
            ("D2", "GPIO4", "PIN_DHT11", "J13", "Cảm biến DHT11", "Đã lắp", "1-Wire 3,3V; kéo lên R3 10 kΩ"),
            ("D3", "GPIO0", "PIN_AUDIO_PWM", "J12", "Tín hiệu PAM8403", "KHÔNG LẮP — dự phòng DNP", "Boot HIGH (R4 10 kΩ); firmware giữ INPUT"),
            ("D4", "GPIO2", "PIN_BEDROOM_LIGHT", "J5", "Đèn LED phòng ngủ", "Đã lắp", "Boot HIGH; Active-LOW qua R2 220 Ω + R7 10 kΩ"),
            ("D5", "GPIO14", "PIN_KY037_DO", "J15", "Âm thanh KY-037 (DO)", "KHÔNG LẮP — dự phòng DNP", "Để trống phần cứng; thoại chạy qua Web/App"),
            ("D6", "GPIO12", "PIN_GARDEN_PUMP", "J7/J8/J2", "Relay 1 → Bơm 5V", "Đã lắp", "Active-HIGH; D1 1N4007 + C2 470 µF; tối đa 120 s"),
            ("D7", "GPIO13", "PIN_SPEAKER_AMP", "J9/J10/J11", "Relay 2 → PAM8403", "KHÔNG LẮP — dự phòng DNP", "Chân để trống trên nguyên mẫu thật"),
            ("D8", "GPIO15", "PIN_ALARM_SIREN", "J6", "Còi báo động 5V", "Đã lắp", "Boot LOW (R9 10 kΩ); R10 1 kΩ → Q1 S9013 + D2"),
            ("A0", "ADC0", "PIN_SOIL_MOISTURE", "J14", "Độ ẩm đất LM393 (AO)", "Đã lắp", "ADC 10-bit 0–3,3V lọc C7 100 nF; bắt buộc cấp 3,3V"),
            ("SD3", "GPIO10", "PIN_STATUS_LED", "U1.4/D4", "LED đỏ 5 mm báo mạng", "Đã lắp", "Active-HIGH qua R11 220 Ω, flash DIO; sáng khi mất mạng"),
        ],
        col_widths_cm=[1.0, 1.2, 3.8, 1.4, 2.1, 2.3, 3.2],
        font_pt=8.0,
        center_cols=(0, 1, 3, 5),
    )

    # ===== 3.2. CẢM BIẾN, THIẾT BỊ CHẤP HÀNH, TÍNH TOÁN ĐIỆN & KHỐI NGUỒN =====
    rb.add_h2("3.2. Cảm biến, thiết bị chấp hành, tính toán linh kiện và khối nguồn")
    rb.add_para(
        "Nguyên mẫu vật lý hoàn chỉnh gồm 2 cảm biến đầu vào, 5 thiết bị chấp hành đầu ra, 2 LED chỉ thị trạng thái "
        "(D3 xanh báo nguồn 5V, D4 STS đỏ báo mất mạng) và 1 khối nguồn ngoài 5V–2A cấp tại domino J1. "
        "Lý do lược bỏ 4 mô-đun âm thanh (PAM8403, Relay 2, loa 8 Ω và KY-037/KY-038) là để loại bỏ nhiễu công suất "
        "trên đường nguồn 5V và tránh hiện tượng dội tiếng tại chỗ; toàn bộ tương tác giọng nói được xử lý ổn định "
        "trực tiếp qua micro và loa của trình duyệt Web hoặc điện thoại Android (Gemini 3.8 Live, giọng Aoede, whisper_small). "
        "Hình 3.2 trình bày bộ linh kiện thực tế đang lắp trên nguyên mẫu (đã loại bỏ các mô-đun không lắp)."
    )

    rb.add_figure(
        demo_dir / "components_grid_actual.png",
        "Bộ linh kiện và mô-đun thực tế lắp trên nguyên mẫu PCB Hub DIY v3.1 (5 chấp hành, 2 cảm biến, 2 LED trạng thái)",
        max_width_cm=14.4,
        max_height_cm=9.0,
        kind="hardware_photo",
    )

    rb.add_para(
        "Về nhóm 2 cảm biến hoạt động (đều cấp nguồn 3,3V lấy từ ổn áp AMS1117 trên NodeMCU kèm tụ lọc C8 100 nF): "
        "Cảm biến nhiệt độ – độ ẩm DHT11 [14] nối vào cổng J13 (chân D2) có điện trở kéo lên R3 10 kΩ cho đường dữ liệu 1-Wire. "
        "Cảm biến độ ẩm đất YL-69 kèm mạch so sánh LM393 [15] nối cổng J14 (chân A0) bắt buộc cấp đúng 3,3V — tuyệt đối không cấp 5V — "
        "để điện áp ngõ ra tương tự AO luôn nằm trong dải đo an toàn 0–3,3V của bộ chia áp nội ADC0 trên NodeMCU và được lọc nhiễu "
        "bởi tụ gốm C7 100 nF."
    )
    rb.add_para(
        "Về nhóm 5 thiết bị chấp hành: Cửa chính dùng động cơ Servo SG90 9g [16] nối cổng J3 (chân D1, xung PWM 50 Hz "
        "chuẩn hiệu chuẩn 500–2400 µs tương ứng CLOSED = 0° và OPEN = 90°). Máy bơm nước chìm mini 3–6V DC được đóng cắt qua tiếp điểm "
        "thường mở (COM–NO) của Relay 1 xanh 5V điều khiển từ chân D6 (cổng J7, J8, J2). Còi báo động chủ động 5V TMB12A05 nối cổng J6 "
        "được bảo vệ dập xung bằng diode 1N4007 [17] và lái cực âm (low-side) qua transistor NPN Q1 (S9013) [18] với trở cực nền R10 1 kΩ và trở kéo xuống R9 10 kΩ trên chân D8. "
        "(Lưu ý kỹ thuật: trên lớp in lụa bo PCB gốc và một dòng chú thích cũ trong tệp esp8266_smarthome.ino:17 còn ghi S8050; "
        "linh kiện hàn thực tế trên nguyên mẫu là transistor NPN S9013 đóng gói TO-92 có sơ đồ chân E-B-C và đặc tính tương đương.) "
        "Hai đèn LED 5 mm chiếu sáng phòng khách (cổng J4, chân D0 Active-HIGH qua R1 220 Ω) và phòng ngủ (cổng J5, chân D4 Active-LOW "
        "qua R2 220 Ω từ +3,3V) hoàn thiện 5 thiết bị chấp hành."
    )
    rb.add_para(
        "Về tính toán linh kiện bảo vệ và ngân sách nguồn 5V–2A trên mạch thực tế, em thực hiện năm phép kiểm tra nhanh để bảo đảm độ tin cậy:"
    )
    rb.add_bullet(
        "Điện trở hạn dòng LED (R1, R2, R11 = 220 Ω): ",
        "Với mức logic 3,3V của ESP8266 và điện áp thuận Vf ≈ 2,0V của LED đỏ D4 STS (chân SD3/GPIO10), dòng qua LED là "
        "If = (3,3 − 2,0) / 220 ≈ 5,9 mA (dưới xa giới hạn 12 mA mỗi chân GPIO ESP8266 [1]). Với LED nguồn D3 xanh 3 mm nối từ +5V "
        "qua R8 = 1 kΩ (Vf ≈ 3,0V), dòng If ≈ (5,0 − 3,0) / 1000 = 2,0 mA, đủ sáng dịu và tiết kiệm công suất.",
    )
    rb.add_bullet(
        "Mạch lái transistor Q1 S9013 [18] cho còi 5V: ",
        "Còi chủ động TMB12A05 tiêu thụ dòng Ic ≈ 30 mA ở 5V. Với chân D8 xuất mức cao 3,3V, Vbe ≈ 0,7V và R10 = 1 kΩ, "
        "dòng nền cấp vào cực B là Ib = (3,3 − 0,7) / 1000 = 2,6 mA. Tỷ số bão hòa Ic / Ib ≈ 11,5 (nhỏ hơn rất nhiều hệ số khuếch đại "
        "hFE điển hình ≥ 100 của S9013 [18]), bảo đảm Q1 đóng bão hòa sâu, giảm tổn hao nhiệt tối đa (Vce(sat) < 0,2V).",
    )
    rb.add_bullet(
        "Diode dập xung ngược D1, D2 (1N4007) [17]: ",
        "Khi ngắt máy bơm DC (J2) hoặc cuộn còi từ (J6), sức điện động tự cảm e = −L(di/dt) có thể tạo xung áp ngược hàng chục vôn "
        "đánh thủng Q1 hoặc nhiễu ngược vào rail 5V. Hai diode 1N4007 (chịu áp ngược 1000V, dòng liên tục 1A, dòng xung đỉnh 30A) "
        "được mắc song song ngược cực ngay sát tải để xả năng lượng từ trường an toàn.",
    )
    rb.add_bullet(
        "Hiệu chuẩn xung PWM servo SG90 [16]: ",
        "Ở tần số 50 Hz (chu kỳ 20 ms), thư viện Servo mặc định của Arduino ESP8266 chỉ phát xung 544–2400 µs gây sai lệch góc "
        "trên một số lô SG90 thực tế. Hiệu chuẩn doorServo.attach(D1, 500, 2400, 500) cho dải xung 500 µs ứng với góc CLOSED = 0° "
        "và nội suy tuyến tính 90° ở xấp xỉ 1450 µs, giúp cánh cửa đóng kín khít và mở vuông góc ổn định.",
    )
    rb.add_bullet(
        "Ngân sách công suất nguồn 5V–2A (10 W): ",
        "Khi tất cả phụ tải hoạt động đồng thời: NodeMCU đỉnh phát Wi-Fi (~300 mA) + DHT11 & LM393 (~18 mA) + 2 LED phòng & 2 LED báo "
        "(~22 mA) + Relay 1 (~70 mA) + bơm 5V (~200 mA) + còi (~30 mA) + Servo SG90 chuyển động đỉnh (~600 mA) ≈ 1,24 A "
        "(khoảng 62% khả năng nguồn 2A). Hai tụ hóa C1, C2 = 470 µF 16V đặt sát nhánh servo/bơm giúp bù sụt áp tức thời ΔV = I·Δt / C "
        "khi động cơ khởi động.",
    )

    rb.add_table(
        "Thông số kỹ thuật các cảm biến, thiết bị chấp hành, LED trạng thái và cổng dự phòng",
        ["Khối / Linh kiện", "Nguồn cấp", "Dòng tiêu thụ", "Giao tiếp / Chân", "Trạng thái lắp thật", "Ghi chú bảo vệ"],
        [
            ("NodeMCU ESP8266 v2 Amica [13]", "5V (VIN) / 3,3V", "80 mA TB; đỉnh ~300 mA", "Wi-Fi 2,4 GHz, CP2102", "Đã lắp", "Flash 4 MB, DIO, LittleFS"),
            ("Cảm biến DHT11 [14]", "3,3V DC", "0,3–2,5 mA", "1-Wire (J13 · D2)", "Đã lắp", "Kéo lên R3 10 kΩ"),
            ("Độ ẩm đất YL-69 + LM393 [15]", "3,3V DC (bắt buộc)", "< 15 mA", "Tương tự AO (J14 · A0)", "Đã lắp", "Lọc C7 100 nF; ngưỡng 40/70%"),
            ("Âm thanh KY-037 / KY-038", "3,3V DC", "< 10 mA", "Số DO (J15 · D5)", "KHÔNG LẮP — DNP", "Lược bỏ; thoại qua Web/App"),
            ("Servo SG90 9g (cửa chính) [16]", "5,0V DC", "100–250 mA; đỉnh ~600 mA", "PWM 50 Hz (J3 · D1)", "Đã lắp", "500–2400 µs; lọc C1 470 µF"),
            ("Relay 1 xanh + Máy bơm 5V", "5,0V DC", "Relay ~70 mA; bơm ~200 mA", "Active-HIGH (J7/J8/J2 · D6)", "Đã lắp", "D1 1N4007 [17] + C2 470 µF"),
            ("Relay 2 đỏ opto (PC817)", "5,0V DC", "~70 mA", "J9/J10 · D7", "KHÔNG LẮP — DNP", "Dự phòng mở rộng"),
            ("PAM8403 + Loa 28 mm 8 Ω", "5,0V DC", "Class-D / 0,5 W", "J11/J12 · D3", "KHÔNG LẮP — DNP", "Dự phòng mở rộng"),
            ("Còi chủ động TMB12A05", "5,0V DC", "~30 mA (~85 dB)", "Q1 S9013 [18] (J6 · D8)", "Đã lắp", "R9 10 kΩ + R10 1 kΩ + D2 1N4007"),
            ("2× LED 5 mm (Khách / Ngủ)", "3,3V DC", "~5–6 mA / bóng", "J4 (D0) & J5 (D4 Active-LOW)", "Đã lắp", "Hạn dòng R1, R2 = 220 Ω"),
            ("2× LED báo (D3 xanh / D4 đỏ)", "5V / 3,3V", "2,0 mA / 5,9 mA", "D3 nguồn / SD3 (GPIO10)", "Đã lắp", "R8 1 kΩ / R11 220 Ω (flash DIO)"),
            ("Nguồn ngoài 5V–2A + Bảo vệ", "5V DC (±5%)", "Tối đa 2,0 A (10 W)", "DC-022 → Domino J1", "Đã lắp", "C1–C3, C7–C8, D1–D2; xem Mục 3.3.1"),
        ],
        col_widths_cm=[3.2, 2.0, 2.6, 2.8, 2.3, 2.6],
        font_pt=8.2,
        center_cols=(4,),
    )

    # ===== 3.3. THIẾT KẾ SƠ ĐỒ NGUYÊN LÝ, PCB HUB DIY v3.1 & ĐẤU NGUỒN AN TOÀN =====
    rb.add_h2("3.3. Thiết kế sơ đồ nguyên lý và bo mạch PCB Hub DIY v3.1 (KiCad)")
    rb.add_para(
        "Toàn bộ mạch điện tử tập trung được em vẽ sơ đồ nguyên lý và thiết kế mạch in trên phần mềm KiCad 10.0 [7]. "
        "Để phù hợp với phương pháp gia công mạch thủ công một mặt đồng tại xưởng thực hành nhưng vẫn đảm bảo độ tin cậy cơ – điện, "
        "em chọn kích thước bo 100 × 80 × 1,6 mm (vật liệu FR4, 1 lớp đồng đáy B.Cu), dùng hoàn toàn linh kiện cắm lỗ (THT) dễ hàn "
        "và bố trí 7 cầu nối dây mặt trên (JP1–JP7) để vượt chéo tín hiệu mà không cần bo 2 lớp."
    )
    rb.add_para(
        "Thiết kế PCB Hub DIY v3.1 gốc chứa 53 footprints (15 cổng J1–J15, 4 lỗ bắt ốc M3 H1–H4 ở bốn góc, đầy đủ vị trí "
        "cho các linh kiện lọc nguồn và bảo vệ). Kết quả kiểm tra quy tắc điện (ERC) và quy tắc thiết kế mạch in (DRC) trên KiCad "
        "đều đạt 0 lỗi (0 ERC / 0 DRC) với khoảng cách đồng tối thiểu ≥ 0,60 mm, loại bỏ hoàn toàn bảng cắm thử breadboard trắng. "
        "Trên bo mạch thực tế đã hàn mặt đồng, các chân J9–J12 và J15 cùng linh kiện phụ riêng cho mạch loa (C4–C6, C9, R4–R6) "
        "được để trống dự phòng (DNP) nhằm tối giản nguyên mẫu và chừa sẵn không gian nâng cấp phần cứng sau này."
    )

    rb.add_figure(
        sw_dir / "sw_kicad_schematic.png",
        "Sơ đồ nguyên lý bo mạch PCB Hub DIY v3.1 trên KiCad 10.0 (đánh dấu rõ các cổng dự phòng DNP và Q1 S9013)",
        max_width_cm=14.8,
        max_height_cm=10.5,
        kind="schematic",
    )
    rb.add_figure(
        demo_dir / "pcb_hub_v31_composite.png",
        "Ảnh tổ hợp 2×2 bo mạch PCB Hub DIY v3.1 (lớp đồng đen 1:1, bản đồ lỗ khoan, chồng lớp và phối cảnh 3D mặt trên)",
        max_width_cm=14.6,
        max_height_cm=13.4,
        kind="pcb_3d",
    )
    rb.add_figure(
        demo_dir / "wiring_diagram_2d.png",
        "Sơ đồ đấu nối 2D nguyên mẫu PCB Hub DIY v3.1 (không loa/mic)",
        max_width_cm=14.8,
        max_height_cm=9.5,
        kind="diagram",
    )

    rb.add_h3("3.3.1. Lưu ý an toàn cấp nguồn 5V 2A tại domino J1 và bảo vệ ngược cực")
    rb.add_para(
        "Trong thực tế vận hành bo mạch đã hàn, hai rủi ro dễ gây hư hỏng nhất cho NodeMCU ESP8266 v2 Amica [13] là cắm đồng thời "
        "cáp micro-USB máy tính với nguồn ngoài 5V 2A (gây dòng hồi ngược vào cổng USB laptop) và đấu ngược cực dương/âm tại domino J1. "
        "Hình 3.6 trình bày sơ đồ hướng dẫn đấu nguồn an toàn: bắt buộc rút cáp micro-USB trước khi cấp nguồn ngoài 5V 2A vào J1 "
        "(hoặc dùng cáp đã cắt đường +5V khi cần đọc Serial đồng thời). Khi cần tăng cường bảo vệ ngược cực ở ngõ vào chính, "
        "có thể mắc nối tiếp một diode Schottky 1N5822 (chịu dòng 3A, sụt áp thuận thấp Vf ≈ 0,35–0,45V) — tuyệt đối không thay bằng "
        "diode chỉnh lưu thường 1N4007 [17] ở nhánh nguồn tổng vì mức sụt áp cao (0,7–0,9V) sẽ làm điện áp cấp vào servo SG90 và relay 5V tụt xuống dưới 4,3V."
    )
    rb.add_figure(
        demo_dir / "power_5v_j1_diode_guide.png",
        "Hướng dẫn đấu nguồn an toàn 5V 2A vào domino J1 và khuyến nghị diode Schottky 1N5822 chống ngược cực",
        max_width_cm=14.6,
        max_height_cm=8.5,
        kind="diagram",
    )

    rb.add_para(
        "Bảng 3.3 liệt kê danh mục vật tư gốc trích từ KiCad của PCB Hub DIY v3.1 (53 footprints gồm 49 vị trí linh kiện và 4 lỗ M3), "
        "bổ sung cột Trạng thái lắp thật để đối chiếu minh bạch với nguyên mẫu đã hàn mặt đồng."
    )

    rb.add_table(
        "Danh mục linh kiện trên thiết kế PCB Hub DIY v3.1 (kèm trạng thái lắp thật trên nguyên mẫu)",
        ["Nhóm", "Ký hiệu (Refs)", "Giá trị / Tên linh kiện", "SL", "Trạng thái lắp thật", "Vai trò mạch điện tử"],
        [
            ("Tụ điện", "C1, C2", "470 µF 16V (hóa)", "2", "Đã hàn", "Lọc xung dòng đỉnh nguồn +5V cho Servo và máy bơm"),
            ("Tụ điện", "C9", "100 µF 16V (hóa)", "1", "KHÔNG LẮP — dự phòng DNP", "Lọc nguồn cạnh J11 cho PAM8403"),
            ("Tụ điện", "C4", "10 µF 16V (hóa)", "1", "KHÔNG LẮP — dự phòng DNP", "Chặn DC cô lập chân boot D3 (GPIO0)"),
            ("Tụ điện", "C3, C7, C8", "100 nF 50V (gốm 104)", "3", "Đã hàn", "Lọc cao tần +5V, ADC0 (A0) và +3,3V"),
            ("Tụ điện", "C6", "100 nF 50V (gốm 104)", "1", "KHÔNG LẮP — dự phòng DNP", "Lọc cao tần nhánh AMP_5V"),
            ("Tụ điện", "C5", "10 nF 50V (gốm 103)", "1", "KHÔNG LẮP — dự phòng DNP", "Lọc thông thấp nhánh âm thanh D3"),
            ("Điện trở", "R1, R2, R11", "220 Ω (1/4W)", "3", "Đã hàn", "Hạn dòng LED phòng (R1, R2) và LED mạng D4 STS (R11)"),
            ("Điện trở", "R8, R10", "1 kΩ (1/4W)", "2", "Đã hàn", "Hạn dòng LED nguồn D3 (R8) và cực B Q1 S9013 (R10)"),
            ("Điện trở", "R5, R6", "2,2 kΩ (1/4W)", "2", "KHÔNG LẮP — dự phòng DNP", "Cầu phân áp tín hiệu D3–J12"),
            ("Điện trở", "R3, R7, R9", "10 kΩ (1/4W)", "3", "Đã hàn", "Kéo lên DHT11/D4 và kéo xuống boot-strap D8"),
            ("Điện trở", "R4", "10 kΩ (1/4W)", "1", "KHÔNG LẮP — dự phòng DNP", "Kéo lên dự phòng D3 (GPIO0)"),
            ("Bán dẫn", "Q1", "S9013 NPN (TO-92)*", "1", "Đã hàn (S9013)", "Lái low-side còi 5V (*in lụa bo gốc ghi S8050)"),
            ("Diode / LED", "D1, D2", "1N4007 (1000V/1A)", "2", "Đã hàn", "Dập xung ngược cho bơm (J2) và còi (J6)"),
            ("Diode / LED", "D3", "LED xanh 3 mm", "1", "Đã hàn", "Chỉ thị nguồn chính +5V đang hoạt động"),
            ("Diode / LED", "D4 (STS)", "LED đỏ 5 mm", "1", "Đã hàn", "Báo mất Wi-Fi/Server gắn SD3/GPIO10 (flash DIO)"),
            ("Đế cắm", "U1, U2", "Đế cái 1×15 (P2,54)", "2", "Đã hàn", "Cắm rời NodeMCU ESP8266 v2 Amica (bước 0,9\")"),
            ("Domino", "J1, J2", "Domino 2P (P5,08)", "2", "Đã hàn", "Nguồn chính +5V 2A (J1) và ngõ ra máy bơm (J2)"),
            ("Header 2P", "J4–J6, J8", "Header đực 1×2", "4", "Đã hàn", "2 LED phòng, còi 5V và tiếp điểm Relay 1"),
            ("Header 2P", "J10–J12", "Header đực 1×2", "3", "KHÔNG LẮP — dự phòng DNP", "Tiếp điểm Relay 2, nguồn và tín hiệu PAM8403"),
            ("Header 3P", "J3, J7, J13, J14", "Header đực 1×3", "4", "Đã hàn", "Servo SG90, Relay 1, DHT11 và LM393"),
            ("Header 3P", "J9, J15", "Header đực 1×3", "2", "KHÔNG LẮP — dự phòng DNP", "Cuộn Relay 2 và cảm biến âm thanh KY-037"),
            ("Cầu & Lỗ", "JP1–JP7 / H1–H4", "Cầu nối / Lỗ M3", "7+4", "Đã thi công", "7 cầu nhảy mặt trên 1 lớp và 4 lỗ định vị M3"),
        ],
        col_widths_cm=[1.7, 2.2, 2.9, 0.8, 2.8, 5.1],
        font_pt=7.9,
        center_cols=(3, 4),
    )

    rb.add_para(
        "Bảng 3.4 ghi nhận bảng định tuyến dây nối tham chiếu đầy đủ W01–W40 theo bản thiết kế gốc PCB Hub DIY v3.1, "
        "đồng thời phân biệt rõ 26 dây thực tế đang đấu trên nguyên mẫu vật lý (gồm nguồn 5V 2A, 5 thiết bị chấp hành và 2 cảm biến) "
        "với 14 dây thuộc các khối âm thanh đã lược bỏ [KHÔNG LẮP — dự phòng DNP]."
    )

    rb.add_table(
        "Bảng đấu nối dây tham chiếu W01–W40 của PCB Hub DIY v3.1 (26 dây đang lắp / 14 dây DNP)",
        ["Mã", "Đầu nguồn / PCB", "Module đích (Chân)", "Chân MCU / Lưới", "Màu dây", "Trạng thái lắp thật"],
        [
            ("W01", "J1.1 (PWR_5V_IN)", "Nguồn 5V–2A (+5V)", "VIN (+5V)", "Đỏ", "Đã lắp"),
            ("W02", "J1.2 (PWR_5V_IN)", "Nguồn 5V–2A (GND)", "GND chung", "Đen", "Đã lắp"),
            ("W03", "J3.1 (SERVO_D1)", "Servo SG90 (PWM)", "D1 / GPIO5", "Cam", "Đã lắp"),
            ("W04", "J3.2 (SERVO_D1)", "Servo SG90 (VCC)", "VIN (+5V, C1)", "Đỏ", "Đã lắp"),
            ("W05", "J3.3 (SERVO_D1)", "Servo SG90 (GND)", "GND", "Đen", "Đã lắp"),
            ("W06", "J4.1 (LED_LR_D0)", "LED Phòng khách (+)", "D0 / GPIO16 qua R1", "Vàng", "Đã lắp"),
            ("W07", "J4.2 (LED_LR_D0)", "LED Phòng khách (−)", "GND", "Đen", "Đã lắp"),
            ("W08", "J5.1 (LED_BR_D4)", "LED Phòng ngủ (+)", "+3V3 qua R2 220 Ω", "Tím", "Đã lắp"),
            ("W09", "J5.2 (LED_BR_D4)", "LED Phòng ngủ (−)", "D4 / GPIO2 Active-LOW", "Trắng", "Đã lắp"),
            ("W10", "J7.1 (RLY1_PUMP)", "Relay 1 Bơm (VCC)", "VIN (+5V)", "Đỏ", "Đã lắp"),
            ("W11", "J7.2 (RLY1_PUMP)", "Relay 1 Bơm (GND)", "GND", "Đen", "Đã lắp"),
            ("W12", "J7.3 (RLY1_PUMP)", "Relay 1 Bơm (IN)", "D6 / GPIO12", "Xanh lá", "Đã lắp"),
            ("W13", "J8.1 (RLY1_SW)", "Relay 1 Bơm (COM)", "VIN (+5V)", "Đỏ", "Đã lắp"),
            ("W14", "J8.2 (RLY1_SW)", "Relay 1 Bơm (NO)", "PUMP_5V → J2.1 + D1", "Vàng", "Đã lắp"),
            ("W15", "J2.1 (PUMP_OUT)", "Máy bơm 5V (+)", "PUMP_5V (sau D1)", "Đỏ", "Đã lắp"),
            ("W16", "J2.2 (PUMP_OUT)", "Máy bơm 5V (−)", "GND (cực A của D1)", "Đen", "Đã lắp"),
            ("W17", "J6.1 (BUZZ_D8)", "Còi TMB12A05 (+)", "+5V (cực K của D2)", "Đỏ", "Đã lắp"),
            ("W18", "J6.2 (BUZZ_D8)", "Còi TMB12A05 (−)", "D8 / GPIO15 qua Q1 S9013", "Cam", "Đã lắp"),
            ("W19–W21", "J9.1–J9.3 (RLY2_AMP)", "Relay 2 Loa (DC+/DC−/IN)", "VIN / GND / D7", "Đỏ/Đen/X.ngọc", "KHÔNG LẮP — dự phòng DNP"),
            ("W22–W23", "J10.1–J10.2 (RLY2_SW)", "Relay 2 Loa (COM/NO)", "VIN / AMP_5V", "Đỏ/Cam", "KHÔNG LẮP — dự phòng DNP"),
            ("W24–W25", "J11.1–J11.2 (PAM_PWR)", "PAM8403 (5V+/5V−)", "AMP_5V / GND", "Đỏ/Đen", "KHÔNG LẮP — dự phòng DNP"),
            ("W26–W27", "J12.1–J12.2 (AUD_D3)", "PAM8403 (L In / GND)", "D3 (GPIO0) / GND", "Trắng/Đen", "KHÔNG LẮP — dự phòng DNP"),
            ("W28–W29", "PAM8403 L_OUT+/−", "Loa 28 mm 8 Ω (+/−)", "Cầu BTL (cấm nối GND)", "Vàng/Nâu", "KHÔNG LẮP — dự phòng DNP"),
            ("W30", "J13.1 (DHT11_D2)", "DHT11 (VCC)", "+3V3 (từ NodeMCU + C8)", "Đỏ", "Đã lắp"),
            ("W31", "J13.2 (DHT11_D2)", "DHT11 (DATA)", "D2 / GPIO4 + R3 10 kΩ", "Xanh dương", "Đã lắp"),
            ("W32", "J13.3 (DHT11_D2)", "DHT11 (GND)", "GND", "Đen", "Đã lắp"),
            ("W33", "J14.1 (SOIL_A0)", "LM393 Đất (VCC)", "+3V3 (bắt buộc 3,3V)", "Đỏ", "Đã lắp"),
            ("W34", "J14.2 (SOIL_A0)", "LM393 Đất (GND)", "GND (chân DO bỏ trống)", "Đen", "Đã lắp"),
            ("W35", "J14.3 (SOIL_A0)", "LM393 Đất (AO)", "A0 / ADC0 + C7 100 nF", "Xanh lá", "Đã lắp"),
            ("W36", "LM393 Probe+", "Đầu dò YL-69 (A)", "SOIL_PROBE_A", "Vàng", "Đã lắp"),
            ("W37", "LM393 Probe−", "Đầu dò YL-69 (B)", "SOIL_PROBE_B", "Cam", "Đã lắp"),
            ("W38–W40", "J15.1–J15.3 (KY037)", "KY-037 (+/G/DO)", "+3V3 / GND / D5", "Đỏ/Đen/Vàng", "KHÔNG LẮP — dự phòng DNP"),
        ],
        col_widths_cm=[1.4, 2.7, 3.1, 3.4, 2.0, 2.9],
        font_pt=7.9,
        center_cols=(0, 4, 5),
    )

    # ===== 3.4. LƯU ĐỒ HOẠT ĐỘNG FIRMWARE ESP8266 VÀ GIAO THỨC KẾT NỐI =====
    rb.add_h2("3.4. Lưu đồ hoạt động firmware ESP8266 và giao thức kết nối")
    rb.add_para(
        "Firmware ESP8266 (tại HEAD 0961f57) được biên dịch bằng C/C++ trên nền tảng PlatformIO [8] theo mô hình vòng lặp không chặn "
        "(non-blocking) với chế độ flash DIO để chân SD3/GPIO10 xuất LED đỏ trạng thái ổn định mà không gây treo Watchdog [1]. "
        "Ngay khi cấp điện, hàm setup() thiết lập trạng thái an toàn cho các chân boot-strap, hiệu chuẩn xung PWM 500–2400 µs cho servo SG90 [16], "
        "rồi nạp thông tin Wi-Fi và địa chỉ máy chủ từ tệp /wifi_config.json trong LittleFS (không ghi cứng mật khẩu trong mã nguồn). "
        "Ngoài ra, firmware tích hợp các lệnh chẩn đoán trực tiếp qua cổng Serial 115200 bps gồm HW_DIAG (kiểm tra ADC0/DHT11/trạng thái chân), "
        "SELF_TEST, SERVO_TEST và bộ lệnh kiểm thử đèn báo STATUS_LED_ON / STATUS_LED_OFF / STATUS_LED_AUTO. "
        "Lưu đồ hoạt động tổng thể của firmware cùng máy trạng thái ngoại tuyến A1–A4 được trình bày ở Hình 3.7."
    )

    rb.add_figure(
        diagrams_dir / "diag_fw_flow.png",
        "Lưu đồ hoạt động firmware ESP8266 và máy trạng thái ngoại tuyến (Offline FSM A1–A4)",
        max_width_cm=14.4,
        max_height_cm=8.2,
        kind="diagram",
    )

    rb.add_para(
        "Đoạn mã 3.1 trích trực tiếp phần khởi tạo chân và hiệu chuẩn xung servo SG90 trong hàm setup() của firmware tại HEAD 0961f57: "
        "LED trạng thái chuyên dụng D4 (SD3/GPIO10) sáng liên tục ngay từ khi khởi động; chân D4 (GPIO2) ghi HIGH trước khi đặt OUTPUT để "
        "đèn phòng ngủ Active-LOW luôn tắt lúc boot; chân D8 (GPIO15) ghi LOW giữ còi im lặng; và doorServo.attach(PIN_MAIN_DOOR_SERVO, 500, 2400, 500) "
        "đặt chính xác biên xung 500–2400 µs để cửa đóng ở 0°."
    )
    cap_pin, ref_pin, start_pin, lines_pin = load_code_excerpt("fw_bootstrap_pins")
    rb.add_code_listing(cap_pin, lines_pin, source_ref=ref_pin, start_line=start_pin)

    rb.add_para(
        "Khi mất Wi-Fi hoặc máy chủ không phản hồi, hàm thuần computeStatusLedOn() trong offline_fsm.h (Đoạn mã 3.2) bật sáng liên tục "
        "LED đỏ D4 trên SD3/GPIO10 và chỉ tắt khi cả Wi-Fi lẫn máy chủ đều kết nối ổn định. Đồng thời, trong bản vá tràn số 32-bit millis() "
        "và tránh kích bơm nhầm khi khởi động (commit fc51bbb và 3a23010), mọi phép so sánh thời gian đều ép kiểu signed long để miễn nhiễm "
        "hiện tượng tràn chu kỳ 49 ngày, và logic tự tưới đất khô cục bộ (soil_auto_offline, Đoạn mã 3.3) chỉ được phép kích hoạt "
        "sau khi bo mạch đã ngoại tuyến thực sự tối thiểu WIFI_AP_FALLBACK_AFTER_MS = 15000 ms (15 giây)."
    )
    cap_off, ref_off, start_off, lines_off = load_code_excerpt("fw_status_led_and_door")
    rb.add_code_listing(cap_off, lines_off, source_ref=ref_off, start_line=start_off)

    cap_soil, ref_soil, start_soil, lines_soil = load_code_excerpt("fw_soil_offline_guard")
    rb.add_code_listing(cap_soil, lines_soil, source_ref=ref_soil, start_line=start_soil)

    rb.add_para(
        "Để kết nối xuyên suốt từ lớp linh kiện phần cứng đến máy chủ, trình duyệt Web và ứng dụng Android, "
        "em phối hợp năm nhóm giao thức tiêu chuẩn trình bày trong Bảng 3.5, gồm giao thức mức vật lý (GPIO, 1-Wire, PWM, ADC), "
        "MQTT v3.1.1 [19] cho đường điều khiển nhẹ từ máy chủ tới ESP8266, HTTP REST cho quản lý phiên và đồng bộ dự phòng, "
        "WebSocket RFC 6455 [11] song công cho hội thoại âm thanh và Server-Sent Events (SSE) [20] đẩy trạng thái tức thời tới mọi màn hình."
    )

    rb.add_table(
        "Tổng hợp các giao thức tín hiệu phần cứng và truyền thông mạng trong hệ thống",
        ["Giao thức", "Chiều truyền", "Tuyến kết nối", "Vai trò trong hệ thống"],
        [
            ("GPIO / 1-Wire / PWM / ADC", "Mức vật lý cục bộ", "ESP8266 ↔ 2 Cảm biến & 5 Chấp hành", "Đọc DHT11, LM393; lái Servo 50 Hz (500–2400 µs), Relay 1 bơm, còi Q1 S9013, 2 LED phòng và 2 LED báo."),
            ("MQTT v3.1.1 (TCP 1883) [19]", "Publish / Subscribe", "Máy chủ FastAPI ↔ ESP8266", "Gửi lệnh điều khiển smarthome/cmd/+ và nhận dữ liệu cảm biến smarthome/telemetry/+ nhẹ, độ trễ thấp."),
            ("HTTP / HTTPS REST", "Yêu cầu – Phản hồi", "Web / Android / ESP8266 ↔ FastAPI", "Đăng nhập, RBAC, QR động, OTA /api/app/latest, gói rút gọn GET /api/state (X-Hardware-Key) và /api/hardware/resync."),
            ("WebSocket RFC 6455 [11]", "Song công toàn phần", "Web / Android ↔ FastAPI ↔ Gemini Live", "Truyền luồng âm thanh PCM hai chiều (16 kHz vào / 24 kHz ra) và thực thi gọi hàm điều khiển thời gian thực."),
            ("Server-Sent Events (SSE) [20]", "Một chiều (Server → Client)", "FastAPI → Web 3D & Android", "Đẩy tức thời trạng thái thiết bị, số đo cảm biến và thông báo sự kiện đến mọi ứng dụng đang mở."),
        ],
        col_widths_cm=[3.4, 2.7, 3.6, 5.8],
        font_pt=9.2,
    )

    # ===== 3.5. CÔNG NGHỆ PHẦN MỀM SỬ DỤNG =====
    rb.add_h2("3.5. Công nghệ phần mềm sử dụng")
    rb.add_para(
        "Song song với mạch điện tử và firmware nhúng, em lựa chọn các công nghệ phần mềm mã nguồn mở gọn nhẹ và phổ biến "
        "để xây dựng hoàn chỉnh bốn tầng ứng dụng. Máy chủ FastAPI v3.9.0 (HEAD 0961f57) chạy trên Python 3.14.10, "
        "FastAPI 0.168.0 [5], Uvicorn 0.56.0 và Pydantic 2.14.3 giúp xử lý bất đồng bộ nhiều luồng WebSocket/SSE cùng lúc; "
        "dữ liệu lưu bằng SQLite 3.54.1 chế độ WAL [6] (26 bảng) thông qua aiosqlite 0.22.1. "
        "Tầng trợ lý giọng nói tiếng Việt tích hợp Google Gemini 3.8 Live qua SDK google-genai 3.9.0 [2] (giọng Aoede), "
        "đồng thời sử dụng mô hình nhận dạng giọng nói whisper_small [21] để kiểm thử đối chiếu phụ đề đầu vào."
    )
    rb.add_para(
        "Giao diện Web được viết thuần bằng HTML5, CSS3 và JavaScript kết hợp thư viện Three.js [3] đóng gói cục bộ "
        "để hiển thị mô hình 3D tương tác trạng thái từng thiết bị và khung xem nhẹ /view3d cho WebView. "
        "Ứng dụng di động Android phát hành bản v1.4 (versionCode: 5, dung lượng 15.955.832 B) viết bằng Kotlin 2.3.20 "
        "trên Jetpack Compose [4] (Material 3, hỗ trợ từ Android 8.0 / minSdk 26), tích hợp quét QR động, "
        "đồng bộ bù lệch đồng hồ và cập nhật OTA trực tiếp qua /api/app/latest. "
        "Firmware ESP8266 biên dịch bằng PlatformIO [8] và mạch in thiết kế trên KiCad 10.0 [7]. "
        "Bảng 3.6 tổng hợp toàn bộ phiên bản thực tế kiểm chứng ngày 01/01/2027 cùng hai lưới biểu trưng ở Hình 3.8 và Hình 3.9."
    )

    rb.add_table(
        "Tổng hợp các công nghệ phần mềm cốt lõi và phiên bản thực tế (HEAD 0961f57)",
        ["Tầng hệ thống", "Công nghệ / Công cụ", "Phiên bản thực tế", "Vai trò cụ thể trong đồ án"],
        [
            ("Máy chủ điều phối", "Python / App Server", "Python 3.14.10 / v3.9.0", "Ngôn ngữ phát triển máy chủ điều phối bất đồng bộ và giao tiếp phần cứng."),
            ("Máy chủ điều phối", "FastAPI / Uvicorn / Pydantic", "0.168.0 / 0.56.0 / 2.14.3", "Cung cấp API REST [5], WebSocket, SSE, kiểm tra dữ liệu đầu vào và xác thực phiên."),
            ("Cơ sở dữ liệu", "SQLite / aiosqlite", "3.54.1 / 0.22.1", "Lưu 26 bảng ở chế độ WAL [6]: người dùng, phiên, RBAC, hẹn giờ, luật và nhật ký."),
            ("Trợ lý giọng nói AI", "Gemini 3.8 Live / google-genai", "SDK 3.9.0 (giọng Aoede)", "Xử lý hội thoại tiếng Việt trực tiếp hai chiều [2] và gọi hàm điều khiển thiết bị."),
            ("Nhận dạng STT", "OpenAI Whisper", "whisper_small", "Mô hình STT cục bộ [21] phục vụ khởi động ấm (2.543,2 ms) và kiểm thử WAV tiếng Việt."),
            ("Giao diện Web 3D", "HTML5 / CSS3 / JS / Three.js", "ES2022+ / Three.js nội bộ", "Hiển thị bảng điều khiển đa trang, /view3d và mô hình nhà 3D đồng bộ [3]."),
            ("Ứng dụng di động", "Kotlin / Jetpack Compose", "Kotlin 2.3.20 / APK v1.4", "Ứng dụng Android Material 3 [4] (versionCode 5, 15.955.832 B, OTA /api/app/latest)."),
            ("Firmware nhúng", "PlatformIO / Espressif8266", "nodemcuv2 (flash DIO)", "Biên dịch, quản lý thư viện (PubSubClient, ArduinoJson, DHT) và nạp ESP8266 [8]."),
            ("Thiết kế mạch", "KiCad EDA", "KiCad 10.0", "Vẽ sơ đồ nguyên lý, đi dây mạch in 1 lớp PCB Hub DIY v3.1 và đạt 0 ERC / 0 DRC [7]."),
        ],
        col_widths_cm=[2.6, 3.8, 3.3, 5.8],
        font_pt=9.1,
    )

    rb.add_logo_showcase_figure(
        [
            ("Python 3.14.10", logos_dir / "logo_python.png"),
            ("FastAPI 0.168.0", logos_dir / "logo_fastapi.png"),
            ("SQLite 3.54.1", logos_dir / "logo_sqlite.png"),
            ("Gemini 3.8 Live", logos_dir / "logo_gemini.png"),
        ],
        "Biểu trưng các công nghệ cốt lõi tầng Máy chủ, Cơ sở dữ liệu và Trợ lý giọng nói AI",
        cols=4,
        logo_max_h_cm=1.1,
    )
    rb.add_logo_showcase_figure(
        [
            ("Kotlin 2.3.20", logos_dir / "logo_kotlin.png"),
            ("Android v1.4 (minSdk 26)", logos_dir / "logo_android.png"),
            ("Espressif / ESP8266", logos_dir / "logo_espressif.png"),
            ("KiCad 10.0", logos_dir / "logo_kicad.png"),
        ],
        "Biểu trưng các nền tảng phát triển Ứng dụng Android, Vi điều khiển ESP8266 và Thiết kế mạch KiCad",
        cols=4,
        logo_max_h_cm=1.1,
    )

    # ===== 3.6. KẾT LUẬN CHƯƠNG 3 =====
    rb.add_h2("3.6. Kết luận Chương 3")
    rb.add_para(
        "Chương 3 đã trình bày đầy đủ thiết kế điện tử và nền tảng công nghệ của hệ thống: từ vi điều khiển NodeMCU ESP8266 v2 Amica, "
        "tính toán điện trở hạn dòng LED, dòng bão hòa Q1 S9013, diode dập xung 1N4007, hiệu chuẩn xung PWM 500–2400 µs cho SG90 "
        "và ngân sách nguồn 5V 2A, đến thiết kế mạch in 1 lớp PCB Hub DIY v3.1 (đánh dấu rõ 5 cổng âm thanh dự phòng DNP và 26 dây lắp thật). "
        "Đồng thời, chương đã cập nhật chính xác mã nguồn firmware tại HEAD 0961f57 và toàn bộ phiên bản phần mềm kiểm chứng thực tế "
        "(Python 3.14.10, FastAPI 0.168.0, SQLite 3.54.1, google-genai 3.9.0, whisper_small, APK v1.4). "
        "Trong Chương 4, em sẽ trình bày thiết kế chi tiết và cơ chế triển khai các phân hệ phần mềm, giao tiếp ngoại tuyến, "
        "giao diện Web 3D, ứng dụng Android và bảng đối chiếu với các sản phẩm thương mại."
    )
