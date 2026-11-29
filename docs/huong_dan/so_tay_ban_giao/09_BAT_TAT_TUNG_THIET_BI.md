# 09. Bật Tắt Từng Thiết Bị, Cảm Biến & Tính Năng

Tài liệu tra cứu nhanh mọi thao tác bật/tắt, hỏi cảm biến, đặt lịch, tạo lệnh tùy chỉnh và dùng khi mất mạng trên cả **Giọng nói**, **Gõ chữ**, **Web (`/` & `/app`)** và **App Android**.

### Tóm tắt nhanh quy tắc gọi "Jeb" & Phân quyền
- **Giọng nói (xem thêm `05_GIONG_NOI.md`):** Khi nói qua micro Web/App, phải gọi tên **"Jeb"** (chấp nhận biến thể phiên âm như *Giép, Zép, Z, Dép ơi*). Sau một lệnh có "Jeb", cửa sổ nối tiếp mở **12 giây** để nói tiếp không cần gọi lại.
- **Gõ chữ & Xác nhận:** Gõ vào ô lệnh **không cần gõ "Jeb"**. Khi trợ lý hỏi xác nhận cho lệnh tạo/sửa/xóa tự động hóa (hiệu lực **60 giây**), chỉ cần đáp *"đồng ý" / "ừ" / "có"* hoặc *"hủy" / "không"*.
- **Phân quyền 3 cấp & Mã QR (xem thêm `06_BACKEND_DU_LIEU.md`):** **Cấp 1 (Chủ nhà)** toàn quyền cả 6 thiết bị, tạo/thu hồi mã QR và quản lý PIN; **Cấp 2 (Thành viên)** điều khiển 4 thiết bị (2 đèn, máy bơm, nguồn mạch loa) và có bể tự động hóa riêng; **Cấp 3 (Khách, vào bằng QR dùng 1 lần)** chỉ bật/tắt 2 đèn và hỏi cảm biến.
- **Nếu vượt quyền:** Trợ lý trả lời cố định *"Xin lỗi, bạn không có quyền thực hiện lệnh này."* (hoặc *"Khách chỉ được bật tắt thiết bị thôi ạ."* khi Cấp 3 tạo lịch/lệnh).

---

## 1. Cửa chính (`main_door`)

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, mở cửa chính"* / *"Jeb, đóng cửa chính"* | `mở cửa chính` / `đóng cửa chính` / `khóa cửa` | `/`: thẻ **Cửa chính** (công tắc bật/tắt) hoặc bấm vào cửa trên mô hình 3D. `/app`: tab **Thiết bị** -> lọc *Lối vào* -> thẻ **Cửa chính**. | Tab **Thiết bị** -> công tắc **Cửa chính** (*Lối vào*, hiện *Đang mở* / *Đang khóa*). | Chân `D1 (GPIO5)` qua `J3`: Servo SG90 quay `90°` (mở) hoặc `0°` (đóng). | *"Đã mở cửa chính."* / *"Đã đóng cửa chính."* | **Cấp 1** |

---

## 2. Đèn phòng khách (`living_room_light`)

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, bật đèn phòng khách"* / *"Jeb, tắt đèn phòng khách"* | `bật đèn phòng khách` / `tắt đèn khách` | `/`: thẻ **Đèn phòng khách** hoặc bấm bóng đèn trên mô hình 3D. `/app`: tab **Thiết bị** -> thẻ **Đèn phòng khách**. | Tab **Thiết bị** -> công tắc **Đèn phòng khách** (*Phòng khách*). | Chân `D0 (GPIO16)` qua `R1 220 Ω` và `J4`: Active-HIGH (`HIGH` = LED 5 mm sáng, `LOW` = tắt). | *"Đã bật đèn phòng khách."* / *"Đã tắt đèn phòng khách."* | **Cấp 1, 2, 3** |

---

## 3. Đèn phòng ngủ (`bedroom_light`)

> **Nhắc phân biệt D4:** Đèn phòng ngủ nối vào **chân NodeMCU D4 (GPIO2, J5, đèn phòng ngủ)** (Active-LOW), khác hoàn toàn với **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** báo mất kết nối trên PCB.

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, bật đèn phòng ngủ"* / *"Jeb, tắt cả hai đèn"* | `bật đèn phòng ngủ` / `tắt đèn ngủ` / `tắt tất cả đèn` | `/`: thẻ **Đèn phòng ngủ** hoặc bấm phòng ngủ trên 3D. `/app`: tab **Thiết bị** -> thẻ **Đèn phòng ngủ**. | Tab **Thiết bị** -> công tắc **Đèn phòng ngủ** (*Phòng ngủ*). | **chân NodeMCU D4 (GPIO2, J5, đèn phòng ngủ)** Active-LOW (qua `R2 220 Ω` từ `+3V3`): `LOW` = LED sáng, `HIGH` = LED tắt. | *"Đã bật đèn phòng ngủ."* / *"Đã tắt tất cả đèn."* | **Cấp 1, 2, 3** |

---

## 4. Máy bơm tưới cây (`garden_pump`)

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, bật máy bơm tưới cây"* / *"Jeb, tắt máy bơm"* | `bật máy bơm` / `tưới cây` / `tắt bơm` | `/`: thẻ **Máy bơm tưới cây**. `/app`: tab **Thiết bị** -> lọc *Sân vườn* -> thẻ **Máy bơm tưới cây**. | Tab **Thiết bị** -> công tắc **Máy bơm tưới cây** (*Sân vườn*). | Chân `D6 (GPIO12)` qua `J7`: kích Relay 1 xanh dương 5V (Active-HIGH), đóng tiếp điểm `J8` cấp `+5V` ra `J2` chạy bơm (tự ngắt bảo vệ sau `120 giây`). | *"Đã bật máy bơm tưới cây."* / *"Đã tắt máy bơm tưới cây."* | **Cấp 1, 2** |

---

## 5. Còi báo động (`alarm_siren`)

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, bật còi báo động"* / *"Jeb, tắt còi báo động"* | `bật còi báo động` / `tắt còi` | `/`: thẻ **Còi báo động**. `/app`: tab **Thiết bị** -> lọc *Lối vào* -> thẻ **Còi báo động** (Cấp 1 thấy thêm trong *Trạng thái an toàn*). | Tab **Thiết bị** -> công tắc **Còi báo động** (*Lối vào*). | Chân `D8 (GPIO15)` qua `R10 1 kΩ` kích transistor `Q1 S8050` đóng mass ở `J6`: Buzzer 5V TMB12A05 hú (khi ngoại tuyến tự ngắt sau `30 giây`). | *"Đã bật còi báo động."* / *"Đã tắt còi báo động."* | **Cấp 1** |

---

## 6. Công tắc mạch loa PAM8403 (`speaker_amp`)

> **Lưu ý quan trọng:** Đây là **công tắc nguồn thủ công** cho bo khuếch đại PAM8403. Mạch **KHÔNG dùng để phát giọng nói hay TTS của "Jeb"** (giọng nói phát trực tiếp trên loa điện thoại/máy tính đang mở Web/App) và không bao giờ tự bật.

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, bật nguồn mạch loa"* / *"Jeb, tắt mạch loa PAM8403"* | `bật nguồn mạch loa` / `tắt pam8403` | `/`: thẻ **Nguồn mạch loa PAM8403**. `/app`: tab **Thiết bị** -> thẻ **Nguồn mạch loa PAM8403**. | Tab **Thiết bị** -> công tắc **Nguồn mạch loa PAM8403** (*Phòng khách*). | Chân `D7 (GPIO13)` qua `J9`: kích Relay 2 đỏ opto 5V (jumper `H`, Active-HIGH), đóng `J10` cấp `+5V` ra `J11` nuôi bo PAM8403. | *"Đã bật nguồn mạch loa."* / *"Đã tắt nguồn mạch loa."* | **Cấp 1, 2** |

---

## 7. Cảm biến nhiệt độ & độ ẩm không khí DHT11

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, nhiệt độ phòng bao nhiêu?"* / *"Jeb, kiểm tra độ ẩm không khí"* | `nhiệt độ bao nhiêu` / `đọc cảm biến DHT11` | `/`: mục **Cảm biến** -> ô **Nhiệt độ · DHT11** và **Độ ẩm · DHT11**. `/app`: tab **Nhà** -> lưới **Cảm biến**. | Tab **Nhà** -> thẻ **Cảm biến môi trường** (*Nhiệt độ · DHT11*, *Độ ẩm · DHT11*). | Chỉ đọc (không đóng cắt tải): ESP8266 đọc `D2 (GPIO4)` qua `J13` mỗi `3 giây` và đẩy telemetry lên máy chủ. | *"Nhiệt độ phòng là 28.5°C."* / *"Độ ẩm không khí 65%."* | **Cấp 1, 2, 3** |

---

## 8. Cảm biến độ ẩm đất LM393 + YL-69

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, độ ẩm đất bao nhiêu?"* / *"Jeb, kiểm tra chế độ bơm tự động"* | `độ ẩm đất` / `chế độ tưới tự động` | `/`: mục **Cảm biến** -> ô **Độ ẩm đất · A0** (ghi rõ *Bơm tự bật <40% · tắt >=70%*). `/app`: tab **Nhà** -> ô **Độ ẩm đất · A0**. | Tab **Nhà** -> thẻ **Cảm biến môi trường** (*Độ ẩm đất · A0*). | Đọc `A0 (ADC0)` qua `J14` mỗi `3 giây`. Khi `< 40%` tự bật Relay 1 bơm `D6`; khi `>= 70%` tự tắt; quá `120 giây` tự ngắt bảo vệ. | *"Độ ẩm đất 62% (Bình thường)."* hoặc báo trạng thái tự tưới `<40% / >=70%`. | **Cấp 1, 2, 3** (hỏi đọc); bơm do mạch tự chạy |

---

## 9. Cảm biến âm thanh KY-037

> **Lưu ý quan trọng:** KY-037 (`DO` chân `D5/GPIO14`) **CHỈ phát hiện tiếng vỗ tay hoặc tiếng động lớn** vượt ngưỡng chiết áp trên mạch, **KHÔNG phải micro thu giọng nói** cho trợ lý "Jeb".

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, kiểm tra cảm biến âm thanh"* / *"Jeb, trong nhà có tiếng động không?"* | `kiểm tra KY-037` / `trạng thái âm thanh` | `/`: mục **Cảm biến** -> ô **Âm thanh · KY-037** (*Yên tĩnh* / có tiếng động + số sự kiện). `/app`: tab **Nhà** -> ô **Âm thanh · KY-037**. | Tab **Nhà** -> thẻ **Cảm biến môi trường** (*Âm thanh · KY-037*, hiện số sự kiện `D5`). | Chỉ đọc ngắt cạnh lên (`RISING`, debounce `>= 400 ms`) tại `D5 (GPIO14)` qua `J15`, gửi sự kiện `smarthome/telemetry/sound` (hoặc `/api/sound_sensor`). | *"Cảm biến âm thanh KY-037 đang yên tĩnh."* (hoặc *"đang phát hiện tiếng động lớn."*). | **Cấp 1, 2, 3** |

---

## 10. Lệnh tùy chỉnh (Ngữ cảnh / Phím tắt nhiều bước)

- **Cơ chế xác nhận:** Khi **tạo, sửa hoặc xóa** lệnh tùy chỉnh bằng giọng nói/gõ chữ, trợ lý hỏi xác nhận **1 lần** (hiệu lực **60 giây**). Sau khi đã lưu, những lần gọi tên lệnh tùy chỉnh sau sẽ **chạy ngay lập tức** không hỏi lại.
- **Phạm vi bể riêng:** **Cấp 1** tạo cho cả 6 thiết bị + hỏi cảm biến; **Cấp 2** có bể lệnh riêng chỉ gồm 4 thiết bị được phép (`đèn phòng khách`, `đèn phòng ngủ`, `máy bơm`, `nguồn mạch loa`); **Cấp 3** không được tạo/chạy lệnh tùy chỉnh.

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| Tạo: *"Jeb, tạo lệnh đi ngủ là tắt tất cả đèn và đóng cửa chính"* -> đáp *"Đồng ý"*. Chạy: *"Jeb, đi ngủ"*. | `tạo lệnh đi ngủ là tắt tất cả đèn` -> `đồng ý`. Chạy: `đi ngủ`. | `/`: mục **Tự động hóa** -> **Tạo mới** -> chọn *Ngữ cảnh nhiều bước*, hoặc mở `/automation` -> tab **Lệnh tùy chỉnh**. `/app`: tab **Thiết bị** -> **Lịch & Tự động** -> *Ngữ cảnh nhiều bước*. | Tab **Thiết bị** -> phần **Ngữ cảnh nhiều bước** (tạo / bấm chạy / xóa). | Thực thi tuần tự các chân GPIO/Servo của từng thiết bị trong các bước đã lưu. | Hỏi xác nhận nội dung lệnh (60s) -> *"Đã lưu lệnh tùy chỉnh..."*; lúc chạy báo gọn kết quả các thiết bị. | **Cấp 1** (6 thiết bị), **Cấp 2** (bể riêng 4 thiết bị), **Cấp 3 bị chặn** |

---

## 11. Hẹn giờ, Lịch lặp & Luật tự động hóa

- **Hỗ trợ đầy đủ:** Hẹn giờ đếm ngược (*sau X giây/phút/giờ*), lịch theo giờ và lặp theo ngày/tuần (múi giờ `Asia/Saigon`), luật đơn (*Khi A thì B*) và luật tổ hợp nhiều điều kiện **AND / OR** (vd: nhiệt độ/độ ẩm đất/âm thanh kết hợp trạng thái thiết bị).
- **Xác nhận & Chống xung đột:** Thao tác tạo/hủy qua giọng nói/gõ chữ hỏi xác nhận **1 lần trong 60 giây**. Lịch/hẹn giờ của **Cấp 2 không được trùng trong vòng `±60 giây`** với lịch đang hoạt động của **Cấp 1** (máy chủ trả HTTP `409`: *"Trùng lịch của chủ nhà, em không đặt được ạ."*). **Cấp 3** chỉ xem ở chế độ chỉ đọc và bị chặn mọi thao tác tạo/sửa/xóa trên `/automation`.

| Câu lệnh nói (có "Jeb") | Gõ chữ (không cần "Jeb") | Nút trên Web (`/` & `/app`) | Nút trên App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| *"Jeb, hẹn 5 phút nữa tắt đèn phòng khách"* / *"Jeb, 7 giờ sáng hàng ngày bật máy bơm"* / *"Jeb, khi độ ẩm đất khô và nhiệt độ cao thì bật máy bơm"* -> đáp *"Đồng ý"*. | `hẹn 5 phút tắt đèn phòng khách` / `đặt lịch 22:00 hàng ngày tắt tất cả đèn` / `tạo luật khi ... thì ...` -> `đồng ý` | `/`: mục **Tự động hóa** (**Tạo mới** / **Tạo luật mới** / **Mở trang Tự động hóa** `/automation` với 4 tab *Hẹn giờ, Lịch trình, Lệnh tùy chỉnh, Luật tự động*). `/app`: tab **Thiết bị** -> **Lịch & Tự động** -> **Tạo lịch**. | Tab **Thiết bị** -> tạo/xóa trong 4 nhóm *Hẹn giờ đếm ngược*, *Lịch theo giờ*, *Luật liên kết*, *Ngữ cảnh*. | Máy chủ lưu SQLite, đồng bộ bản sao xuống LittleFS ESP8266; đến giờ/đủ điều kiện máy chủ phát lệnh MQTT/HTTP đổi chân thiết bị tương ứng. | Hỏi xác nhận chi tiết (60s) -> *"Đã đặt hẹn giờ / lịch / luật..."* (hoặc báo trùng lịch Cấp 1 nếu xung đột `±60s`). | **Cấp 1** (toàn nhà), **Cấp 2** (4 thiết bị, không đè Cấp 1 `±60s`), **Cấp 3** (chỉ xem, chặn sửa) |

---

## 12. Chế độ mất mạng (Ngoại tuyến trên ESP8266)

Khi mất kết nối máy chủ hoặc mất Wi-Fi quá `15 giây`, ESP8266 tự phát SoftAP `SmartHome-Offline-AP` (`192.168.4.1`, LAN mDNS `smarthome-esp8266.local`) và bật sáng **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)**.

| Câu lệnh nói (có "Jeb") | Gõ chữ / Gửi API cục bộ | Web (`/` & `/app`) | App Android | Phần cứng thay đổi gì | Câu trả lời ngắn dự kiến | Quyền |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **Không hỗ trợ** (ESP8266 không có nhận dạng giọng nói ngoại tuyến). | Gửi `POST http://192.168.4.1/offline/cmd` (hoặc `smarthome-esp8266.local/offline/cmd`) với `{"text":"bật đèn phòng khách"}` / `{"device_id":"...","action":"turn_on"}`, hoặc xem `GET /offline/status`. **Không có trang HTML tại `/`.** | Web báo mất kết nối máy chủ/mạch; khóa thao tác cửa chính và còi trên giao diện. | Tab **Giọng nói** tự chuyển sang chế độ **LAN ngoại tuyến** (gửi lệnh cơ bản tới `smarthome-esp8266.local` hoặc `192.168.4.1/offline/cmd`). | **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** sáng liên tục; cửa chính tự khóa `0°` và từ chối mở (HTTP `403`); bơm tự tưới `<40%` / `>=70%` tối đa `120s`; còi tối đa `30s`. Khi có mạng lại tự resync (A4) và tắt LED đỏ `D4`. | *"Đã bật đèn phòng khách ở chế độ ngoại tuyến."* / Nếu đòi mở cửa: *"Đang mất kết nối máy chủ, tuyệt đối không được phép mở cửa chính."* | **Không phân quyền 3 cấp** khi ngoại tuyến; từ chối mọi lệnh tùy chỉnh, hẹn giờ, đặt lịch và mở cửa chính. |
