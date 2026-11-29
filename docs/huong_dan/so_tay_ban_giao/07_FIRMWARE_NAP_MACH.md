# 07. Firmware & Nạp Mạch NodeMCU ESP8266

Tài liệu này hướng dẫn cách nạp firmware cho bo mạch **NodeMCU ESP8266 v2 Amica** trên **PCB Hub DIY v3.1**, cấu hình Wi-Fi lúc chạy (runtime), hiểu rõ hợp đồng 11 chân, hành vi đèn báo kết nối và chế độ ngoại tuyến an toàn.

---

## 1. Chuẩn bị & Nạp Firmware (1 lệnh PowerShell)

### 1.1. Phần cứng và công cụ bắt buộc
- **Bo điều khiển:** NodeMCU ESP8266 v2 Amica (chip ESP-12E/F, cầu USB-UART **CP2102**, 4 MB Flash, bước hai hàng chân `22.86 mm`).
- **Cáp USB:** Bắt buộc dùng **cáp Micro-USB truyền dữ liệu 4 lõi**. Cáp sạc 2 lõi sẽ không nhận cổng `COM`.
- **Driver Windows:** Cài *Silicon Labs CP210x Universal Windows Driver* nếu Device Manager chưa hiện cổng `COM` cho CP2102 (nếu dùng bo tương thích chip CH340/CH341 thì cài *WCH CH341SER*).
- **Trình biên dịch:** **PlatformIO Core** (`pio`), không cần cài Arduino IDE. Tệp `firmware/esp8266_smarthome/platformio.ini` tự quản lý 4 thư viện (`PubSubClient`, `ArduinoJson`, `DHT sensor library`, `Adafruit Unified Sensor`).
- **Chế độ Flash bắt buộc (`DIO`):** Trong `firmware/esp8266_smarthome/platformio.ini` đã ghim cứng:
  ```ini
  board = nodemcuv2
  board_build.flash_mode = dio
  monitor_speed = 115200
  ```
  Chế độ `dio` giải phóng chân `SD3/GPIO10` khỏi bus Flash 4 dây để lái **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)**. Nếu nạp nhầm `qio` khi đã nối LED vào `SD3`, mạch sẽ không khởi động hoặc reset lặp.

### 1.2. Nạp mạch bằng kịch bản tự động `hardware\flash_and_setup.ps1`

> **Lưu ý an toàn nguồn:** Rút nguồn ngoài `5V 2A` ở domino `J1` (hoặc tháo NodeMCU ra khỏi đế `U1/U2`) trước khi cắm cáp Micro-USB vào máy tính.

Mở PowerShell tại thư mục gốc dự án và chạy lần lượt 2 lệnh:

```powershell
# Bước 1: Kiểm tra khô (toolchain, driver, cổng COM, biên dịch thử - KHÔNG nạp xuống mạch)
powershell -NoProfile -ExecutionPolicy Bypass -File hardware\flash_and_setup.ps1 -DryRun

# Bước 2: Cắm cáp Micro-USB -> biên dịch, nạp firmware, nhập Wi-Fi runtime và tự kiểm tra
powershell -NoProfile -ExecutionPolicy Bypass -File hardware\flash_and_setup.ps1
```

Các tùy chọn hữu ích khi cần:
- `-Port COM3`: chỉ định rõ cổng `COM` nếu máy đang cắm nhiều thiết bị USB-Serial.
- `-SkipWifiSetup`: chỉ nạp lại firmware và chạy kiểm tra, giữ nguyên cấu hình Wi-Fi đã lưu trong Flash.
- `-ConfigFile hardware\wifi_local.json`: đọc cấu hình từ tệp JSON cục bộ (tệp này bị Git bỏ qua, không bao giờ commit).

### 1.3. Cấu hình Wi-Fi 2.4 GHz lúc chạy (Runtime LittleFS)
- **Băng tần:** ESP8266 **chỉ kết nối được Wi-Fi 2.4 GHz** (không thấy mạng 5 GHz). Điện thoại/Laptop chạy máy chủ và mạch ESP8266 cần chung mạng LAN 2.4 GHz.
- **Bảo mật cấu hình:** Mật khẩu Wi-Fi và khóa phần cứng **không bao giờ lưu trong mã nguồn hay Git**. Khi chạy `flash_and_setup.ps1`, bạn nhập SSID 2.4 GHz, mật khẩu (nhập ẩn bằng `Read-Host -AsSecureString`, không in ra màn hình), IP máy chủ Laptop và cổng (mặc định `8088`).
- **Lưu trong Flash:** Script gửi lệnh Serial `115200 baud` dạng `WIFI_CONFIG {...}` để firmware lưu vào hệ thống tệp **LittleFS** tại đường dẫn `/wifi_config.json`.
- **Xác nhận sau nạp:** Script tự gửi 2 lệnh kiểm tra qua Serial:
  - `SELF_TEST` -> mạch trả `SELF_TEST_PASS node=esp8266_node_01 fw_pins=11 status_led_gpio=10 offline_http=80 ...`
  - `WIFI_STATUS` -> mạch trả `WIFI_STATUS_OK connected=1 ip=<IP> ...`
  - Dòng kết thúc `RESULT: PASS` nghĩa là nạp và kết nối thành công.

---

## 2. Hợp Đồng 11 Chân Khóa Cứng

> **CẢNH BÁO TRÙNG TÊN "D4" (BẮT BUỘC PHÂN BIỆT):**
> Trong dự án có hai thực thể đều mang ký hiệu `D4` nhưng **hoàn toàn khác nhau** và không nối chung với nhau:
> 1. **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω):** Là ký hiệu linh kiện diode thứ 4 hàn trực tiếp trên PCB Hub DIY v3.1 (`D1`, `D2` là diode 1N4007; `D3` là LED nguồn xanh; `D4` là LED đỏ báo mất kết nối), nối vào chân `SD3 (GPIO10)` tại pad `U1.4`.
> 2. **chân NodeMCU D4 (GPIO2, J5, đèn phòng ngủ):** Là tên chân tín hiệu trên bo NodeMCU v2 Amica tại pad `U2.5`, dẫn ra header `J5` để bật/tắt bóng LED 5 mm phòng ngủ (Active-LOW, có trở kéo lên `R7 10 kΩ`).
> Khi đo đạc, hàn mạch hoặc đọc code, luôn gọi đầy đủ tên như trên để tránh đấu nhầm.

Bảng 11 chân khóa cứng đồng bộ giữa `hardware/wiring_contract.py` (`FIRMWARE_PIN_CONTRACT`) và `firmware/esp8266_smarthome/esp8266_smarthome.ino:89-109`:

| Chân NodeMCU | GPIO | Header PCB | Thiết bị / Module | Mức kích hoạt | Điện trở & An toàn khởi động (Boot) |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **D0** (`U2.1`) | `GPIO16` | `J4` | Đèn phòng khách (`living_room_light`) | Active-HIGH | Qua `R1 220 Ω`; chỉ điều khiển đèn phòng khách (đã bỏ nhấp nháy báo trạng thái). |
| **D1** (`U2.2`) | `GPIO5` | `J3` | Cửa chính Servo SG90 (`main_door`) | PWM 50 Hz (`0°` đóng / `90°` mở) | An toàn boot; mất máy chủ tự khóa về `0°`. |
| **D2** (`U2.3`) | `GPIO4` | `J13` | Cảm biến nhiệt ẩm DHT11 | 1-Wire 3.3 V | Có trở kéo lên `R3 10 kΩ` lên `+3V3`. |
| **D3** (`U2.4`) | `GPIO0` | `J12` | Ngõ âm thanh PWM dự phòng (PAM8403) | Luôn giữ `INPUT` | **Boot-strap HIGH:** có `R4 10 kΩ` kéo lên `+3V3`, tụ chặn DC `C4 10 µF` + cầu phân áp `R5/R6 2.2 kΩ` + `C5 10 nF`. Không phát chuông tự động. |
| **chân NodeMCU D4 (GPIO2, J5, đèn phòng ngủ)** (`U2.5`) | `GPIO2` | `J5` | Đèn phòng ngủ (`bedroom_light`) | **Active-LOW** (`LOW` = sáng) | **Boot-strap HIGH:** `R2 220 Ω` nối `+3V3`, `R7 10 kΩ` kéo lên `+3V3`; `setup()` ghi `HIGH` trước khi đặt `OUTPUT`. |
| **D5** (`U2.8`) | `GPIO14` | `J15` | Cảm biến âm thanh KY-037 / KY-038 (`DO`) | Ngắt cạnh lên (`RISING`), `3.3 V` | Chống dội `>= 400 ms`; chỉ phát hiện vỗ tay / tiếng động lớn, không thu giọng nói. |
| **D6** (`U2.9`) | `GPIO12` | `J7` | Relay 1 xanh dương 5V -> Máy bơm (`garden_pump`) | Active-HIGH (`PUMP_RELAY_ACTIVE_LOW = false`) | Bảo vệ motor bằng `D1 1N4007` + `C2 470 µF`; tự ngắt sau `120 giây`. |
| **D7** (`U2.10`) | `GPIO13` | `J9` | Relay 2 đỏ opto 5V (jumper `H`) -> Nguồn PAM8403 (`speaker_amp`) | Active-HIGH (`SPEAKER_RELAY_ACTIVE_LOW = false`) | Công tắc nguồn thủ công; không bao giờ tự bật cho giọng nói hay TTS. |
| **D8** (`U2.11`) | `GPIO15` | `J6` | Còi báo động Buzzer 5V (`alarm_siren`) | Active-HIGH qua `Q1 S8050` | **Boot-strap LOW:** `R9 10 kΩ` kéo xuống `GND`, `R10 1 kΩ` vào cực B của `Q1`, `D2 1N4007` dập xung. Im lặng tuyệt đối khi boot; không bíp báo mất mạng. |
| **A0** (`U1.1`) | `ADC0` | `J14` | Cảm biến độ ẩm đất LM393 + YL-69 (`AO`) | Analog 10-bit (`0-3.3 V`) | Lọc nhiễu bằng `C7 100 nF`; cấp nguồn LM393 **tuyệt đối 3.3 V**. |
| **SD3** (`U1.4`) | `GPIO10` | Trên bo (`D4+R11`) | **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** | Active-HIGH (`If ~ 5.9 mA`) | Yêu cầu `board_build.flash_mode = dio`; sáng khi mất kết nối, tắt khi ổn định. |

---

## 3. Hành Vi LED Trạng Thái D4 (SD3 / GPIO10)

Logic điều khiển nằm tại hàm `computeStatusLedOn(wifi_connected, server_reachable)` trong `firmware/esp8266_smarthome/offline_fsm.h:79-81`:

```cpp
inline bool computeStatusLedOn(bool wifi_connected, bool server_reachable) {
  return !(wifi_connected && server_reachable);
}
```

| Tình trạng hệ thống | Wi-Fi STA | Máy chủ (`:8088` / MQTT) | LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω) |
| :--- | :---: | :---: | :--- |
| Đang khởi động (`setup()`) | Chưa | Chưa | **SÁNG liên tục** |
| Mất Wi-Fi / Đang phát SoftAP | Mất | Mất | **SÁNG liên tục** |
| Có Wi-Fi nhưng máy chủ Laptop tắt / sai IP | Có | Mất | **SÁNG liên tục** |
| Hoạt động bình thường | Có | Có | **TẮT** |

**Thay đổi so với bản cũ (đã loại bỏ):**
- **Bỏ tiếng bíp mất kết nối trên còi `D8`:** Còi báo động chỉ kêu khi người dùng hoặc luật an ninh bật `alarm_siren`.
- **Bỏ nhấp nháy báo trạng thái trên đèn phòng khách `D0`:** Đèn `D0` chỉ dùng chiếu sáng phòng khách.

---

## 4. Chế Độ Ngoại Tuyến & Điểm Phát SoftAP (Addendum A1 - A4)

Khi mất kết nối tới máy chủ Laptop hoặc mất Wi-Fi, mạch ESP8266 tự chuyển sang chế độ ngoại tuyến cục bộ mà không bị treo hay khởi động lại vòng lặp.

### 4.1. Điểm phát dự phòng SoftAP và API cục bộ (Addendum A1)
- **Kích hoạt tự động:** Nếu mất Wi-Fi quá **15 giây** (`WIFI_AP_FALLBACK_AFTER_MS = 15000`), ESP8266 bật chế độ `WIFI_AP_STA` và phát mạng Wi-Fi cục bộ:
  - Tên mạng (SSID): `SmartHome-Offline-AP`
  - Địa chỉ IP SoftAP: `192.168.4.1`
  - Tên miền mDNS trong mạng LAN (khi vẫn còn Wi-Fi router): `smarthome-esp8266.local`
  - Mật khẩu SoftAP: cấu hình lúc biên dịch qua macro `SMARTHOME_OFFLINE_AP_PASSWORD` trong `offline_safety_config.h` hoặc `platformio.ini` (mặc định để trống nếu không cấu hình cờ biên dịch).
- **2 điểm cuối HTTP JSON trên cổng `80`:**
  - `GET /offline/status`: trả JSON trạng thái 6 thiết bị, 3 cảm biến, cờ `offline_mode`, `status_led_on`, `ap_active`, số sự kiện chờ đồng bộ.
  - `POST /offline/cmd`: nhận lệnh JSON dạng `{"device_id":"living_room_light","action":"turn_on"}` hoặc `{"text":"bật đèn phòng khách"}` (cũng nhận chuỗi văn bản thô).
- **Lưu ý quan trọng:** ESP8266 **KHÔNG có trang web HTML tại địa chỉ gốc `/`** (`http://192.168.4.1/` sẽ trả mã `404`). Chỉ gọi trực tiếp `/offline/cmd` và `/offline/status` (App Android tab *Giọng nói* ở chế độ LAN ngoại tuyến gọi thẳng 2 API này).

### 4.2. Luật an toàn và giới hạn ngoại tuyến (Addendum A2 & A3)
- **Không có nhận dạng giọng nói ngoại tuyến trên ESP8266:** Mạch không chạy ASR/micro giọng nói; mọi lệnh giọng nói "Jeb" chỉ hoạt động khi có máy chủ qua Web/App. Cảm biến `KY-037` trên `D5` chỉ nhận xung vỗ tay/tiếng động lớn.
- **Khóa cứng cửa chính (A3):** Ngay khi mất kết nối máy chủ, firmware tự kéo Servo `main_door` về **`0°` (đóng)**. Mọi yêu cầu mở cửa (`90°`) qua `/offline/cmd` hoặc Serial đều bị từ chối ở cả `OfflineFsm` và `setMainDoorState()` với mã **HTTP 403** (`DOOR_OPEN_FORBIDDEN_OFFLINE`). Lệnh đóng cửa (`0°`) vẫn được phép.
- **Tự tưới cây & bảo vệ bơm:** Đọc độ ẩm đất `A0` mỗi `3 giây`. Khi độ ẩm `< 40%` tự bật máy bơm `D6`; khi đạt `>= 70%` tự tắt. Bộ hẹn giờ an toàn luôn tự ngắt bơm sau tối đa **120 giây** chạy liên tục và khóa tự tưới cho đến khi độ ẩm đạt `>= 70%` hoặc có lệnh thủ công mới.
- **Tự ngắt còi báo động:** Khi đang ngoại tuyến, nếu còi `D8` bật, firmware tự tắt sau tối đa **30 giây**.
- **Giới hạn tính năng (A2):** Ngoại tuyến chỉ cho bật/tắt cơ bản 5 thiết bị (`living_room_light`, `bedroom_light`, `garden_pump`, `alarm_siren`, `speaker_amp`), đóng `main_door` và hỏi trạng thái. Không áp dụng phân quyền Cấp 1/2/3 và từ chối toàn bộ lệnh tùy chỉnh, hẹn giờ, đặt lịch hay luật tự động.

### 4.3. Kết nối lại & Đồng bộ trạng thái sau mất mạng (Addendum A4)
- **Exponential Backoff không chặn:** Wi-Fi, MQTT và HTTP tự thử kết nối lại theo chu kỳ `1s -> 2s -> 4s -> 8s -> 16s -> 30s` (tối đa `30 giây`, luôn gọi `yield()` an toàn Watchdog).
- **Hàng đợi đồng bộ A4:** Mọi thay đổi thiết bị trong lúc mất mạng được ghi vào bộ đệm vòng `OfflineEventRing` (tối đa `16` sự kiện).
- **Thứ tự đồng bộ bắt buộc:** Ngay khi Wi-Fi và máy chủ hồi phục, ESP8266 đẩy `POST /api/hardware/resync` (kèm bản tin MQTT `smarthome/state/report`) **TRƯỚC** khi gọi `GET /api/state`. Nhờ vậy trạng thái vật lý thực tế vừa đổi lúc mất mạng không bị máy chủ ghi đè ngược, và **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** tự tắt.
