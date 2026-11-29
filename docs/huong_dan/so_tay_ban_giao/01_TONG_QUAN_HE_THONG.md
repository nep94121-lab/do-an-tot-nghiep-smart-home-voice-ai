# 01. Tổng Quan Hệ Thống Smart Home Voice AI "Jeb"

Tài liệu này tóm tắt kiến trúc đầu-cuối của dự án **Smart Home Voice AI "Jeb"** ở phiên bản phát hành **v3.9.0** (commit `55e2488`, Android APK **v1.1**, mạch **PCB Hub DIY v3.1**). Đọc xong tệp này trong khoảng 5 phút, bạn sẽ nắm được mọi tầng từ giao diện người dùng, máy chủ, AI giọng nói đến vi điều khiển, mạch in và vỏ nhà.

---

## 1. Bức Tranh Tổng Thể (8 Tầng Chính)

| Tầng | Thành phần thực tế | Phiên bản / Thông số chốt | Vai trò chính |
| :--- | :--- | :--- | :--- |
| **1. Ứng dụng Android** | Kotlin + Jetpack Compose (`app/`) | **v1.1** (`versionCode = 2`, `minSdk 26`, `targetSdk 34`) | Điều khiển nhà, quét mã QR khách, ra lệnh giọng nói `"Jeb"`, gửi lệnh cục bộ ngoại tuyến (`/offline/cmd`) |
| **2. Giao diện Web** | Web 3D Digital Twin + Mobile PWA (`web/`) | HTML5/JS + **Three.js r128** + Service Worker | Mô hình nhà 3D (`/`, `/app`), tự động hóa (`/automation`), sơ đồ đấu dây (`/wokwi`), phân quyền (`/auth`), nhật ký (`/logs`) |
| **3. Kênh truy cập HTTPS** | Tailscale Funnel + Vercel Redirect | Tailscale `1.104.6`, Vercel HTTP `308` | Mở truy cập Internet công khai về máy chủ laptop cổng `8088` mà không cần mở cổng router |
| **4. Máy chủ Backend** | FastAPI + Uvicorn + SQLite WAL (`backend/`) | Backend **v3.9.0** (`FastAPI 0.141.1`, `SQLite 3.53.2`, 25 bảng 3NF) | REST API, phân quyền RBAC 3 cấp, tự động hóa 2 bể, đồng bộ thời gian thực SSE (`/api/events`) và WebSocket (`/ws`) |
| **5. AI Giọng nói "Jeb"** | Google Gemini Live + Cổng từ khóa `"Jeb"` | `gemini-3.8-live`, giọng duy nhất **`Aoede`** (`24 kHz PCM`) | Thu và phát **chỉ qua micro/loa Web và App**, bắt buộc gọi `"Jeb"` khi nói (cửa sổ `12 giây`), không có ASR trên ESP8266 |
| **6. Cầu nối IoT** | MQTT (`paho-mqtt`) + HTTP Heartbeat/Resync | 7 topic `smarthome/*` + `/api/hardware/heartbeat` & `/resync` | Truyền lệnh điều khiển xuống mạch, nhận cảm biến lên máy chủ, tự đồng bộ sau khi mất mạng |
| **7. Phần cứng & Mạch in** | NodeMCU ESP8266 v2 Amica + **PCB Hub DIY v3.1** | `100 x 80 x 1.6 mm`, 1 lớp `B.Cu`, **11 chân**, **49 linh kiện hàn** (`53 footprints`), `0 ERC / 0 DRC` | Điều khiển 6 thiết bị, đọc 3 cảm biến, báo mất mạng bằng **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)**, chạy flash `DIO` |
| **8. Vỏ mô hình nhà** | Bộ in 3D FDM v2 (`hardware/in 3 d/`) hoặc tùy chọn Mica 3 mm | **16 bàn in `.3mf`**, **`660.64 g` PLA**, `51` chi tiết (`0` vít, `0` keo, `0` support); Mica 3 mm (`18` tấm) | Gá cố định PCB Hub DIY v3.1 và 14 module ngoài bo gọn gàng với `40/40` dây dài `<= 30 cm` |

---

## 2. Sơ Đồ Luồng Kiến Trúc Đầu-Cuối

```mermaid
flowchart TB
    subgraph Clients["1. Tầng Người Dùng (Tiếng Việt 100%)"]
        WEB["Web 3D Digital Twin (/) và các trang (/automation, /wokwi, /auth, /logs)"]
        PWA["Mobile Web PWA (/app)"]
        APK["Ứng dụng Android v1.1 (Kotlin + Compose)"]
    end

    subgraph Edge["2. Kênh Truy Cập Công Khai HTTPS"]
        VCL["Vercel Redirect 308 (do-an-tot-nghiep-smart-home-voice-a.vercel.app)"]
        TSF["Tailscale Funnel HTTPS (laptop-6i654f8c.tail3020d6.ts.net)"]
        VCL --> TSF
    end

    subgraph Server["3. Máy Chủ Trung Tâm FastAPI v3.9.0 (Laptop cổng 8088)"]
        API["REST API + RBAC 3 Cấp + QR Khách"]
        WAKE["Cổng Giọng Nói WebSocket (/ws) + Wake-Word Jeb (12s)"]
        ENG["SmartHomeEngine + Tự Động Hóa 2 Bể"]
        SSE["Realtime Hub (SSE /api/events)"]
        DB[("SQLite WAL (25 bảng 3NF)")]
        MQTT["Cầu Nối MQTT (7 topic) + HTTP Heartbeat/Resync"]
    end

    subgraph Cloud["4. Dịch Vụ Đám Mây"]
        GEM["Google Gemini Live (gemini-3.8-live, giọng Aoede)"]
        SMTP["Gmail SMTP OTP"]
    end

    subgraph Hardware["5. Phần Cứng IoT (NodeMCU v2 Amica + PCB Hub DIY v3.1)"]
        ESP["Firmware ESP8266 (flash DIO, LittleFS Wi-Fi, Offline FSM A1-A4)"]
        LED4["LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ohm)"]
        ACT["6 Thiết Bị (Cửa SG90, Đèn PK, Đèn PN, Bơm, Còi, Công tắc loa PAM8403)"]
        SEN["3 Cảm Biến (DHT11, Độ ẩm đất LM393/YL-69, Âm thanh KY-037)"]
        ESP --> LED4
        ESP --> ACT
        SEN --> ESP
    end

    WEB <-->|"HTTPS / WSS / SSE"| TSF
    PWA <-->|"HTTPS / WSS / SSE"| TSF
    APK <-->|"HTTPS hoặc adb reverse :8088"| TSF
    TSF <--> API
    TSF <--> WAKE
    TSF <--> SSE

    API <--> ENG
    WAKE <--> ENG
    WAKE <--> GEM
    API --> SMTP
    ENG <--> DB
    API <--> DB
    ENG --> SSE
    ENG <--> MQTT
    MQTT <-->|"Wi-Fi 2.4 GHz (MQTT + HTTP)"| ESP
    APK -.->|"Ngoại tuyến SoftAP 192.168.4.1 (POST /offline/cmd)"| ESP
```

---

## 3. Hợp Đồng Phần Cứng Khóa Cứng (11 Chân ESP8266, 6 Thiết Bị, 3 Cảm Biến, 1 LED Trạng Thái)

Hệ thống chạy hoàn toàn ở điện áp an toàn **5V DC / 3.3V DC**, **không dùng breadboard trắng**, **không hỗ trợ quạt (`fan`), điều hòa (`ac`) hay hồng ngoại (`IR`)**.

> **Lưu ý tránh nhầm tên chân D4:** Trên sơ đồ có hai tên đều chứa `D4`. Hãy luôn phân biệt:
> - **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)**: đèn báo mất Wi-Fi/Server hàn trực tiếp trên PCB Hub DIY v3.1.
> - **Chân NodeMCU D4 (GPIO2, đầu nối J5)**: chân điều khiển **đèn phòng ngủ** (`bedroom_light`, Active-LOW).

| STT | Nhóm | Mã phần mềm | Khối vật lý | Chân NodeMCU (GPIO) | Cổng PCB Hub v3.1 | Quyền tối thiểu |
| :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| 1 | Thiết bị | `main_door` | Cửa chính (Servo SG90 đồng trục) | `D1` (`GPIO5`) | `J3` | Cấp 1 (Chủ nhà) |
| 2 | Thiết bị | `alarm_siren` | Còi báo động 5V `TMB12A05` + `Q1 S8050` + `D2` | `D8` (`GPIO15`) | `J6` | Cấp 1 (Chủ nhà) |
| 3 | Thiết bị | `garden_pump` | Bơm tưới cây (Relay 1 xanh 5V + bơm chìm 3-6V + `D1`) | `D6` (`GPIO12`) | `J7`, `J8`, `J2` | Cấp 2 (Thành viên) |
| 4 | Thiết bị | `speaker_amp` | Công tắc thủ công mạch loa (Relay 2 opto + `PAM8403` + loa `28 mm`) | `D7` (`GPIO13`) | `J9`, `J10`, `J11` | Cấp 2 (Thành viên) |
| 5 | Thiết bị | `living_room_light` | Đèn phòng khách (LED 5 mm + `R1 220 Ω`) | `D0` (`GPIO16`) | `J4` | Cấp 3 (Khách) |
| 6 | Thiết bị | `bedroom_light` | Đèn phòng ngủ (LED 5 mm Active-LOW + `R2 220 Ω` + `R7 10 kΩ`) | `D4` (`GPIO2`) | `J5` | Cấp 3 (Khách) |
| 7 | Dự phòng âm thanh | *(giữ `INPUT`)* | Đường âm thanh PWM dự phòng (không tự phát chime/voice) | `D3` (`GPIO0`) | `J12` | Khóa cứng `INPUT` |
| 8 | Chỉ báo kết nối | `status_led` | **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)**, Active-HIGH | `SD3` (`GPIO10`) | Hàn trên PCB | Tự động (Firmware) |
| 9 | Cảm biến | `dht11` | Nhiệt độ (°C) và Độ ẩm không khí (%) (`DHT11`, `3.3V`) | `D2` (`GPIO4`) | `J13` | Mọi cấp đã đăng nhập |
| 10 | Cảm biến | `soil_moisture` | Độ ẩm đất (`LM393` cấp `3.3V` + đầu dò `YL-69`) | `A0` (`ADC0`) | `J14` | Mọi cấp đã đăng nhập |
| 11 | Cảm biến | `ky037` | Cảm biến tiếng vỗ tay / tiếng động lớn (`KY-037 DO`, `3.3V`) | `D5` (`GPIO14`) | `J15` | Mọi cấp đã đăng nhập |

---

## 4. Điểm Quan Trọng Về Giọng Nói "Jeb" và Chế Độ Ngoại Tuyến

### 4.1. Trợ lý giọng nói "Jeb" (Chỉ chạy trên Web và App)
- **Thu và phát âm thanh:** 100% qua micro và loa của trình duyệt Web hoặc điện thoại Android. Mạch loa `PAM8403` (`D7`) là công tắc bật/tắt thủ công, không bao giờ tự bật để phát giọng nói AI. Cảm biến `KY-037` (`D5`) chỉ phát hiện tiếng vỗ tay hoặc tiếng động lớn, không thu âm giọng nói.
- **Quy tắc gọi tên `"Jeb"`:** Mọi câu nói bắt buộc có từ khóa `"Jeb"` (ở đầu hoặc cuối câu). Sau một lượt hợp lệ, hệ thống mở **cửa sổ nối tiếp 12 giây** để nói tiếp không cần lặp lại `"Jeb"`.
- **Gõ chữ (`#txtCommand` / ô chat):** Không bắt buộc gõ `"Jeb"`.
- **Xác nhận an toàn:** Các lệnh tạo/sửa/xóa lệnh tùy chỉnh, hẹn giờ, lịch lặp, luật tự động hóa hoặc Reset sẽ hỏi xác nhận đúng 1 lần trước khi lưu.

### 4.2. Chế độ ngoại tuyến trên ESP8266 (Offline FSM A1-A4)
- **Không có nhận dạng giọng nói phần cứng (0 ESP8266 ASR).**
- Khi mất Wi-Fi hoặc mất liên lạc máy chủ cổng `8088`, firmware tự động:
  1. Bật sáng liên tục **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)**. Chỉ tắt khi cả Wi-Fi và máy chủ đều hoạt động bình thường. (Đã gỡ bỏ tiếng bíp còi `D8` và nháy đèn phòng khách `D0`).
  2. Tự đóng và khóa cứng cửa chính `main_door` ở góc `0°` (từ chối mở bằng HTTP `403`).
  3. Giữ an toàn phần cứng: tự tưới cây khi đất `< 40%`, tắt khi `>= 70%`, chạy tối đa `120 giây`; còi báo động tự tắt sau `30 giây`.
  4. Sau `15 giây` mất Wi-Fi, mở SoftAP `SmartHome-Offline-AP` (IP `192.168.4.1`) với 2 API JSON cục bộ trên cổng `80`: `POST /offline/cmd` và `GET /offline/status`.
  5. Thử kết nối lại theo chu kỳ tăng dần `1s..30s`, khi có mạng sẽ gọi `POST /api/hardware/resync` để đồng bộ trạng thái về máy chủ.

---

## 5. Vỏ Mô Hình Nhà: In 3D (Chính) và Mica 3 mm (Tùy Chọn)

- **Phương án chính (In 3D FDM v2 `agyhw14`):** Thiết kế trên FreeCAD `1.1.4`, đóng gói sẵn bằng PrusaSlicer `2.9.7` thành **16 bàn in `.3mf`** cho khổ máy in `180 x 200 x 250 mm`, tổng **`51` chi tiết (`83` bản thể)**, tiêu thụ **`660.64 g` nhựa PLA** (thời gian in ước tính `73g 23p 49s`), lắp mộng tự khóa 100% (`0` vít, `0` keo, `0%` support). Thay đổi lên **PCB Hub DIY v3.1** không làm đổi kích thước mạch (`100 x 80 mm`) hay lỗ M3, nên **không cần sửa file in 3D**.
- **Phương án thay thế (Mica 3 mm cắt laser/tay):** Lưu tại `hardware/mica/` và `docs/phan_cung/mica/ASSEMBLY_GUIDE.md`. Gồm **`18` tấm duy nhất (`19` chi tiết)** mica đúc dày `3.0 mm`, `59` mối ghép mộng-khe và `76` lỗ khoan tiêu chuẩn, kích thước đáy `406 x 390 mm`.

---

## 6. Đọc Tiếp Ở Đâu?

- Muốn xem báo cáo tốt nghiệp và cách cập nhật hình vẽ: đọc `02_BAO_CAO.md`.
- Muốn xem từng nút bấm Web, Android và giọng nói `"Jeb"`: đọc `03_WEB.md`, `04_APP_ANDROID.md`, `05_GIONG_NOI.md`.
- Muốn nạp mạch, hàn PCB Hub DIY v3.1 và bật tắt từng thiết bị: đọc `07_FIRMWARE_NAP_MACH.md`, `08_MACH_PCB_3D.md`, `09_BAT_TAT_TUNG_THIET_BI.md`.
- Muốn tra sơ đồ thư mục toàn bộ máy tính: đọc `11_CAU_TRUC_THU_MUC.md`.
