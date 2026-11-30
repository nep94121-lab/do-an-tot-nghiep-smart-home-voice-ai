# Firmware Vi Điều Khiển NodeMCU ESP8266 v2 Amica (ESP-12E/F)

> **Hướng dẫn nạp USB & cài đặt Wi-Fi Runtime (1 lệnh PowerShell, không lưu mật khẩu vào mã nguồn):**
> Xem tài liệu thống nhất tại **[`docs/huong_dan/CAI_DAT_WIFI_VA_NAP_USB.md`](../docs/huong_dan/CAI_DAT_WIFI_VA_NAP_USB.md)** và script thực thi [`hardware/flash_and_setup.ps1`](../hardware/flash_and_setup.ps1).

Thư mục này chứa mã nguồn C++ (`.ino` + các tệp header thuần C++ `.h`) nạp xuống bo mạch **NodeMCU ESP8266 v2 Amica (`ESP-12E/F`, chip USB `CP2102`, `48.26 × 25.40 mm`, chế độ flash `DIO`)** cho Đồ án Tốt nghiệp Điện tử – Viễn thông, đồng bộ 100% theo hợp đồng **6 thiết bị chấp hành + 3 cảm biến + 1 LED trạng thái chuyên dụng (`D4` đỏ 5 mm + `R11 220 Ω` trên `SD3/GPIO10`)** trên mạch **PCB Hub DIY v3.1** (không dùng breadboard trắng).

> **PCB có đổi: CÓ, tối thiểu: +1 LED +1 điện trở, không đổi kích thước, lỗ, đường nguồn** (giữ nguyên 100% bo 1 lớp `100 × 80 × 1.6 mm`, 4 lỗ M3, 7 dây nhảy, không sửa file in 3D). Xem thêm mục *"Nếu bạn đã làm xong PCB bản cũ (không in lại)"* trong [`docs/phan_cung/diy_pcb/DIY_GUIDE.md`](../docs/phan_cung/diy_pcb/DIY_GUIDE.md).

---

## 1. Nạp Firmware (Flash DIO) & Cài Đặt Wi-Fi Runtime Qua USB (LittleFS)

- **Chế độ Flash bắt buộc (`board_build.flash_mode = dio`):** Đã ghim cứng trong [`esp8266_smarthome/platformio.ini`](esp8266_smarthome/platformio.ini) để giải phóng chân `SD3 (GPIO10)` làm ngõ ra điều khiển đèn LED trạng thái `D4` mà không xung đột bus SPI Flash. Nếu module ESP-12E/F cũ từng nạp ở chế độ `QIO`, chỉ cần nạp lại bằng PlatformIO (`platformio.ini` đã cấu hình `dio`, esptool sẽ tự ghi header chế độ `DIO`); tuyệt đối không đổi `flash_mode` sang `qio` hay `qout` khi có gắn `D4/R11` vào `SD3`.
- Tuyệt đối **không** ghi mật khẩu Wi-Fi hay `HARDWARE_API_KEY` vào mã nguồn `esp8266_smarthome.ino`. Thông số mạng được gửi qua Serial (`115200 baud`) bằng lệnh `WIFI_CONFIG` và lưu cục bộ trong Flash **LittleFS** tại `/wifi_config.json`:

```powershell
# Kiểm tra toolchain PlatformIO, driver CP210x/CH340, cổng COM và biên dịch khô (không nạp)
powershell -NoProfile -ExecutionPolicy Bypass -File hardware\flash_and_setup.ps1 -DryRun

# Nạp firmware qua USB + nhập Wi-Fi runtime an toàn (ẩn mật khẩu) + chạy SELF_TEST & WIFI_STATUS
powershell -NoProfile -ExecutionPolicy Bypass -File hardware\flash_and_setup.ps1
```

---

## 2. Sơ Đồ 11 Chân Chuẩn Không Xung Đột Boot (`D0..D8`, `A0`, `SD3`)

| Thiết bị / Cảm biến | Chân NodeMCU | GPIO | Vai trò & Quy tắc an toàn Boot |
| :--- | :---: | :---: | :--- |
| **1. Đèn phòng khách (`living_room_light`)** | **`D0`** | `GPIO 16` | LED 5mm + trở hạn dòng `R1 220Ω` (Active-HIGH). Không còn nháy kép hay `enroll_blink`; chỉ điều khiển đèn phòng khách thuần túy. |
| **2. Cửa chính (`main_door` — Servo SG90)** | **`D1`** | `GPIO 5` | Xung PWM `0°` (đóng) / `90°` (mở). Nguồn `5V` + tụ `C1 470µF 16V`. **Khóa cứng không cho mở khi ngoại tuyến (A3).** |
| **3. Cảm biến Nhiệt độ & Độ ẩm (`DHT11`)** | **`D2`** | `GPIO 4` | Giao tiếp 1-Wire đọc `°C` & `%RH` (module 3 chân cấp `3.3V`, kéo lên `R3 10kΩ` trên PCB). |
| **4. Ngõ ra âm thanh dự phòng (`PAM8403` + Loa 28mm)** | **`D3`** | `GPIO 0` | Mạch phần cứng giữ nguyên (`R4 10kΩ` kéo lên `+3.3V`, `C4 10µF 16V`, `R5/R6 2.2kΩ`, `C5 10nF`). **Chân strapping (phải HIGH khi boot):** firmware luôn giữ `INPUT` (high-Z), **không tự phát chuông/chime**. |
| **5. Đèn phòng ngủ (`bedroom_light`)** | **`D4`** | `GPIO 2` | LED 5mm nối **Active-LOW (`+3.3V -> R2 220Ω -> LED -> D4`, kèm `R7 10kΩ` pull-up)** (`BEDROOM_LED_ACTIVE_LOW = true`). **Chân strapping (phải HIGH khi boot):** ghi `HIGH` trước khi `pinMode(..., OUTPUT)`. |
| **6. Cảm biến âm thanh (`KY-037/038 DO`)** | **`D5`** | `GPIO 14` | Cấp nguồn **`3.3V`**, đọc sườn xung `DO` bằng ngắt + chống dội `>= 400ms` $\rightarrow$ MQTT `smarthome/telemetry/sound` / `POST /api/sound_sensor`. **Chỉ là cảm biến vỗ tay / tiếng động lớn** (không thu âm hay truyền giọng nói). |
| **7. Máy bơm tưới cây (`garden_pump` — Relay 1 xanh)** | **`D6`** | `GPIO 12` | Kích Relay 1 xanh 5V đóng/ngắt bơm `3–6V` + Diode `D1 1N4007` + tụ `C2 470µF 16V`. Tự động bật khi đất `< 40%`, tắt khi `>= 70%`, **tự ngắt an toàn sau tối đa `120 giây` chạy liên tục**. |
| **8. Công tắc nguồn mạch loa (`speaker_amp` — Relay 2 đỏ opto)** | **`D7`** | `GPIO 13` | Kích Relay 2 đỏ opto (đặt jumper **`H`**, `COM/NO -> +5V`) cấp nguồn `5V` (lọc bởi `C6 100nF + C9 100µF 16V` trên PCB) cho `PAM8403`. **Chỉ là công tắc thủ công**, không bao giờ tự bật cho voice/TTS/chime. |
| **9. Còi báo động (`alarm_siren` — Buzzer 5V)** | **`D8`** | `GPIO 15` | Lái low-side qua **`R10 1kΩ` $\rightarrow$ `Q1 S8050` (NPN)** (`E -> GND`, `Buzzer(+) -> +5V`, `Buzzer(-) -> Q1.C`), kèm diode **`D2 1N4007`** và trở kéo xuống **`R9 10kΩ`** giữ `GPIO15` ở mức `LOW` khi boot. **Tự tắt sau `30 giây` khi ngoại tuyến** (đã gỡ 2 tiếng bíp mất kết nối). |
| **10. Cảm biến độ ẩm đất (`soil_moisture` — LM393)** | **`A0`** | `ADC0` | Cấp **`3.3V`** cho module `LM393` (lọc `C7/C8 100nF` trên PCB), đọc chân `AO` (`0–100%`). |
| **11. LED trạng thái chuyên dụng (`D4` đỏ 5mm + `R11 220Ω`)** | **`SD3`** | `GPIO 10` | **MỚI (`U1.4`, Active-HIGH, `If ≈ 5.9 mA @ 3.3V`, Flash `DIO`).** Sáng liên tục ngay từ khi khởi động (`setup()`), khi mất Wi-Fi, đang phát SoftAP hoặc có Wi-Fi nhưng mất liên lạc máy chủ; **chỉ TẮT khi Wi-Fi VÀ máy chủ đều ổn**. |

## 3. Phân Biệt Micro Voice AI, Công Tắc Loa và Cảm Biến Âm Thanh KY-037
- **Giọng nói thông minh Gemini Voice AI (lắng nghe trực tiếp, không cần từ gọi):** Thu âm và phát phản hồi trực tiếp bằng **micro và loa của trình duyệt Web / ứng dụng Android**, không dùng micro hay loa trên ESP8266.
- **Cảm biến KY-037/038 (`D5/GPIO14`):** Chỉ dùng chân `DO` để phát hiện **tiếng vỗ tay / tiếng động lớn** cục bộ trên phần cứng.
- **Công tắc nguồn loa `speaker_amp` (`D7/GPIO13`) & chân `D3` (`GPIO0`):** `D7` chỉ bật/tắt thủ công trong hợp đồng 6 thiết bị, không bao giờ tự cấp nguồn cho voice/TTS/chuông; `D3` giữ `INPUT` an toàn boot.
- **Cổng `RX/TX` (`GPIO3/1`):** Dành riêng cho Serial Debug & cấu hình Wi-Fi runtime `115200 baud` qua CP2102.

---

## 4. Cơ Chế Hoạt Động Ngoại Tuyến & Mất Kết Nối (Offline Fail-Safe — Addendum A1–A4)

> **Lưu ý trung thực về chế độ ngoại tuyến:** Ở chế độ ngoại tuyến, phần cứng ESP8266 **KHÔNG** có nhận dạng giọng nói; hệ thống duy trì đúng **5 năng lực cục bộ đáng tin cậy**:
> 1. Điểm phát dự phòng SoftAP `SmartHome-Offline-AP` + HTTP cục bộ `/offline/cmd`, `/offline/status` (nhãn nguồn `"offline_local"`).
> 2. Tự động tưới cây theo độ ẩm đất (`<40%` bật, `>=70%` tắt, tự ngắt tối đa `120 giây`).
> 3. Khóa cứng cửa chính Servo SG90 ở góc `0°` (tuyệt đối cấm mở `90°`).
> 4. Còi báo động `D8` tự ngắt sau tối đa `30 giây` nếu bật khi ngoại tuyến.
> 5. Đèn LED đỏ chuyên dụng `D4` trên `SD3/GPIO10` sáng liên tục cho tới khi cả Wi-Fi và máy chủ phục hồi.

Toàn bộ cấu hình an toàn, bộ phân tích lệnh và máy trạng thái ngoại tuyến được tách ra 3 tệp header thuần C++ (không phụ thuộc Arduino để kiểm thử đơn vị độc lập trên máy tính):
- `esp8266_smarthome/offline_safety_config.h`: Nguồn cấu hình đơn nhất (SSOT) cho 6 thiết bị, `PIN_STATUS_LED_GPIO = 10`, thời gian backoff, ngưỡng an toàn bơm/còi, nhãn `"offline_local"` và câu trả lời tiếng Việt.
- `esp8266_smarthome/offline_command_grammar.h`: Bộ chuẩn hóa tiếng Việt UTF-8 không dấu và phân tích cú pháp lệnh cố định (0 cấp phát heap).
- `esp8266_smarthome/offline_fsm.h`: Máy trạng thái `OfflineFsm`, `ExponentialBackoff`, hàm thuần `computeStatusLedOn(wifi_connected, server_reachable)` và hàng đợi vòng `OfflineEventRing`.

### 4.1. Kết nối lại theo hàm mũ không chặn (An toàn Watchdog)
- **Wi-Fi STA, MQTT & HTTP Server:** Thử kết nối lại theo lịch `millis()` tăng dần `1s -> 2s -> 4s -> 8s -> 16s -> 30s` (tối đa `30.000 ms`), lập tức đặt lại về `1.000 ms` ngay khi kết nối thành công.
- **Không treo Watchdog:** Loại bỏ vòng lặp `while` chặn và `delay()` kéo dài trong `loop()`, gọi `yield()` đều đặn.
- **Heartbeat định kỳ:** Gửi `POST /api/hardware/heartbeat` mỗi **`3 giây`** kèm MQTT birth/LWT (`smarthome/status/esp8266`).

### 4.2. Trạng thái mặc định an toàn & bộ hẹn giờ bảo vệ cục bộ
| Thiết bị | Hành vi khi mất kết nối / chạy ngoại tuyến | Tham số trong `offline_safety_config.h` |
| :--- | :--- | :--- |
| **LED trạng thái (`D4`, SD3/GPIO10)** | **Sáng liên tục** khi boot, mất Wi-Fi, phát SoftAP hoặc có Wi-Fi nhưng mất server; **chỉ TẮT** khi Wi-Fi và server đều ổn. | `PIN_STATUS_LED_GPIO = 10`, `STATUS_LED_ACTIVE_HIGH = true` |
| **Cửa chính (`main_door`, D1)** | Tự động **đóng khóa về `0°`** ngay khi chuyển `ONLINE -> OFFLINE` và **cấm mở tuyệt đối** suốt thời gian ngoại tuyến. | `OFFLINE_MAIN_DOOR_OPEN_ALLOWED = false` |
| **Máy bơm (`garden_pump`, D6)** | Giữ logic độ ẩm đất `<40%` bật / `>=70%` tắt, nhưng **tự ngắt bắt buộc sau `120 giây`** chạy liên tục. | `PUMP_MAX_CONTINUOUS_RUN_MS = 120000UL` |
| **Còi báo động (`alarm_siren`, D8)** | Cho phép bật/tắt cơ bản ngoại tuyến nhưng **tự tắt sau `30 giây`** để tránh kêu kẹt vô hạn (không phát 2 tiếng bíp khi mất mạng). | `SIREN_MAX_OFFLINE_RUN_MS = 30000UL` |
| **Công tắc loa (`speaker_amp`, D7)** | Chỉ bật/tắt thủ công theo lệnh người dùng; không tự bật cho voice/TTS/chime. | Điều khiển qua `speakerAmpManualOn` |

### 4.3. Chỉ báo ngoại tuyến chuyên dụng (`D4` đỏ 5 mm trên `SD3/GPIO10`)
- Hàm thuần `computeStatusLedOn(bool wifi_connected, bool server_reachable)` trả về `!(wifi_connected && server_reachable)`:
  - Đang khởi động (`setup()`): **SÁNG liên tục** (bật ngay dòng đầu tiên của `setup()`).
  - Mất Wi-Fi / đang nối lại / đang phát SoftAP: **SÁNG liên tục**.
  - Có Wi-Fi nhưng mất liên lạc máy chủ (MQTT + HTTP): **SÁNG liên tục**.
  - Có Wi-Fi **VÀ** liên lạc được máy chủ: **TẮT**.
- Không còn dùng đèn phòng khách `D0` nháy kép và không còn phát 2 tiếng bíp trên còi `D8` khi mất kết nối.

### 4.4. Điều khiển LAN khẩn cấp & Tự đồng bộ lại (Addendum A1–A4)
- **Addendum A1 (HTTP LAN `:80` & SoftAP dự phòng):** Chạy `ESP8266WebServer` cổng `80` (`POST /offline/cmd`, `GET /offline/status`) qua mDNS `http://smarthome-esp8266.local/offline/cmd`. Nếu mất Wi-Fi STA quá `15 giây`, mạch phát SoftAP dự phòng `SmartHome-Offline-AP` (`192.168.4.1`) đồng thời vẫn thử nối lại Wi-Fi chính ở nền.
- **Addendum A2 (Tập lệnh cố định):** Chỉ hỗ trợ bật/tắt 5 thiết bị cơ bản, đóng `main_door` và hỏi trạng thái; từ chối lệnh tùy chỉnh/lịch/luật với mã `CUSTOM_OR_ADVANCED_FORBIDDEN_OFFLINE` (HTTP `400`).
- **Addendum A3 (Cấm mở cửa chính):** Chặn cứng ở cả `OfflineFsm` và `setMainDoorState`, trả HTTP `403` (`DOOR_OPEN_FORBIDDEN_OFFLINE`).
- **Addendum A4 (Auto-Resync):** Khi khôi phục kết nối, mạch ưu tiên gửi `POST /api/hardware/resync` (kèm `X-Hardware-Key`) và MQTT `smarthome/state/report` trước khi kéo trạng thái từ máy chủ.

---

## 5. Biên Dịch Trực Tiếp Với PlatformIO

```powershell
pio run -d firmware/esp8266_smarthome
```

Các macro biên dịch tùy chọn trong [`esp8266_smarthome/platformio.ini`](esp8266_smarthome/platformio.ini):
- `SMARTHOME_SERVER_PORT` (mặc định `8088`)
- `SMARTHOME_HARDWARE_API_KEY` (khóa gửi qua header `X-Hardware-Key`, không hardcode giá trị thật vào Git)
- `SMARTHOME_OFFLINE_AP_PASSWORD` (mật khẩu SoftAP dự phòng, có thể cấu hình `>= 8` ký tự khi biên dịch)
