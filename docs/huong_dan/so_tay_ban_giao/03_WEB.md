# 03. Giao Diện Web 3D & Mobile PWA

Tài liệu này liệt kê đầy đủ các trang web thật, tuyến đường (route), nút điều khiển chính và phân quyền truy cập của hệ thống Nhà Thông Minh **Jeb** (phiên bản `v3.9.0`, phần cứng **Hub DIY v3.1**). Mọi tuyến đường và thành phần đều đối chiếu trực tiếp từ mã nguồn máy chủ (`backend/server.py`, `backend/api/routes_*.py`) và thư mục `web/`.

---

## 1. Quy Tắc Phân Quyền 3 Cấp Trên Toàn Web

Nguồn chân lý phân quyền nằm cố định phía máy chủ tại `backend/auth/tier_permissions.py` và `backend/api/routes_guest.py`. Giao diện chỉ ẩn/hiện theo phiên, còn mọi lệnh đều bị máy chủ kiểm tra lại trước khi thực thi.

| Cấp quyền | Vai trò | Thiết bị được điều khiển | Tự động hóa (`/automation`) | Tạo / thu hồi mã QR | Phần cứng (`/wokwi`) | Nhật ký (`/logs`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Ẩn danh** | Chưa đăng nhập (`tier=99`) | Không (bị khóa tại cổng đăng nhập, `/api/state` trả `401`) | Không (hiện thông báo yêu cầu đăng nhập) | Không | Chuyển hướng `/login` (`302`) | Chuyển hướng `/login` (`302`) |
| **Cấp 1** | **Chủ nhà** (`ADMIN`) | Cả **6 thiết bị** (Cửa chính, Còi báo động, Máy bơm, Nguồn mạch loa PAM8403, Đèn phòng khách, Đèn phòng ngủ) | Toàn quyền xem, tạo, sửa, xóa, đặt lại của mọi người | **Có (duy nhất Cấp 1)**, cần mã PIN 4 số | Có | **Có (duy nhất Cấp 1)** |
| **Cấp 2** | **Thành viên gia đình** (`MEMBER`) | **4 thiết bị**: Đèn phòng khách, Đèn phòng ngủ, Máy bơm tưới cây, Nguồn mạch loa PAM8403 (chặn Cửa chính và Còi) | Quản lý hẹn giờ, lịch, luật, ngữ cảnh của **chính mình**; không đặt lịch trùng `±60s` với Cấp 1 | **Không** (`401` / ẩn khung) | Có | Bị chặn (`403`) |
| **Cấp 3** | **Khách** (`CHILD_GUEST`, gồm khách tài khoản & khách QR Cấp 3) | **2 thiết bị**: Đèn phòng khách, Đèn phòng ngủ | Chỉ xem giao diện rỗng; mọi yêu cầu tạo/sửa/xóa bị chặn `403` (*"Khách chỉ được bật tắt thiết bị thôi ạ."*) | **Không** | Bị chặn (`403`) | Bị chặn (`403`) |

> **Lưu ý về khách QR:** Mã mời QR do Chủ nhà Cấp 1 tạo có thể cấp phiên **Cấp 3 (Khách)** hoặc **Cấp 2 (Gia đình)** tùy lựa chọn lúc tạo (`routes_guest.py:211-234`). Khi mở trang `/guest?token=...`, khách chỉ thấy đúng các thiết bị thuộc cấp được mời và không có thanh điều hướng sang các trang quản trị.

---

## 2. Danh Mục Tất Cả Các Trang Web & Tuyến Đường Thật

### 2.1. Các trang ứng dụng chính

| Route / URL | Tệp HTML nguồn | Chức năng chính | Ai dùng được | Kết quả mong đợi |
| :--- | :--- | :--- | :--- | :--- |
| `/` | `web/index.html` | Bảng điều khiển Tổng quan kèm Ngôi nhà 3D Digital Twin, 6 thiết bị, 3 cảm biến, Giọng nói Jeb, Tự động hóa rút gọn, tạo mã QR mời khách | Ẩn danh thấy cổng đăng nhập (`#homeLoginGateModal`); Cấp 1/2/3 thấy đúng thiết bị và công cụ theo cấp | Điều khiển tức thì theo thời gian thực (WebSocket `/ws` + SSE `/api/events`), đồng bộ mô hình 3D |
| `/app` | `web/mobile/index.html` | Giao diện Mobile PWA tối ưu cảm ứng 4 tab (`Nhà`, `Thiết bị`, `Giọng nói`, `Tài khoản`), kèm sheet giọng nói và camera quét QR | Ẩn danh thấy cổng đăng nhập di động (`#mobileLoginGate`); Cấp 1/2/3 điều khiển theo cấp | Hoạt động như ứng dụng điện thoại, hỗ trợ lưu bộ nhớ đệm offline qua `sw.js` |
| `/mobile` | *(Chuyển hướng `307`)* | Đường dẫn rút gọn cho thiết bị di động | Mọi người | Tự động chuyển hướng HTTP `307` sang `/app` (`backend/server.py:340-343`) |
| `/automation` | `web/automation.html` | Trang quản trị Tự động hóa đầy đủ: Hẹn giờ đếm ngược, Lịch trình, Lệnh tùy chỉnh, Luật tự động (đơn và phức hợp `VÀ`/`HOẶC`), chế độ `Ở nhà`/`Vắng nhà`, ô lệnh nhanh AI | Cấp 1 (toàn bộ); Cấp 2 (chỉ mục của mình); Cấp 3 (chỉ xem, tạo/sửa/xóa trả `403`); ẩn danh hiện cảnh báo đăng nhập | Tạo/sửa/bật-tắt/xóa đều qua bước xác nhận 1 lần và đồng bộ SQLite WAL ngay |
| `/wokwi` | `web/wokwi.html` | Hướng dẫn đấu dây từng bước 40 dây cho PCB Hub DIY v3.1, sơ đồ 2D, mô phỏng linh kiện Wokwi, thẻ LED báo mất kết nối D4 (`SD3/GPIO10`), giả lập 3 cảm biến và xem/sao chép firmware `.ino` | **Cấp 1 & Cấp 2** (`max_tier=2`). Ẩn danh chuyển hướng `/login`; Cấp 3 trả trang `403` | Bấm thiết bị hoặc kéo thanh trượt cảm biến đồng bộ trạng thái thật; lọc từng dây `1/40 .. 40/40` |
| `/auth` | `web/auth.html` | Xem thông tin phiên hiện tại, đăng xuất, khôi phục mật khẩu OTP; riêng Cấp 1 quản trị danh sách thành viên (Allowlist Cấp 2/3), danh sách tài khoản, nhật ký xác thực, lệnh phân quyền văn bản và lối tắt sang khung QR | Ẩn danh thấy thẻ đăng nhập + quên mật khẩu; Cấp 2/3 xem phiên cá nhân; Cấp 1 thấy đầy đủ khung quản trị | Thêm/phê duyệt email thành viên, đổi mật khẩu qua OTP, dẫn nhanh về `/#ownerGuestQrPanel` |
| `/logs` | `web/logs.html` | Nhật ký kiểm toán hệ thống, lọc sự kiện, xuất CSV, quản trị ghi sự kiện mẫu / xóa nhật ký; mục kỹ thuật (SQL chỉ đọc, Bể tri thức RAG, trạng thái phần cứng, tệp lưu trữ) | **Chỉ Cấp 1 Chủ nhà** (`max_tier=1`). Ẩn danh chuyển `/login`; Cấp 2/3 trả `403` | Hiển thị nhật ký đã che email/OTP/mật khẩu, cho phép xuất CSV và truy vấn `SELECT` chỉ đọc |

### 2.2. Các trang đăng nhập, đăng ký và luồng Khách QR

| Route / URL | Tệp HTML nguồn | Chức năng chính | Ai dùng được | Kết quả mong đợi |
| :--- | :--- | :--- | :--- | :--- |
| `/login` | `web/login.html` | Đăng nhập bằng email + mật khẩu; bước 2 nhập OTP 6 số qua Gmail cho Chủ nhà Cấp 1; tích hợp khung Quên mật khẩu 3 bước | Mọi người (ẩn danh dùng để đăng nhập) | Đặt cookie phiên (`sh_session_token`, `session_token`) và chuyển vào trang đích (`next` hoặc `/`) |
| `/register` | `web/register.html` | Đăng ký tài khoản Gmail mới (Họ tên, Email Gmail, 2 ô mật khẩu tối thiểu 6 ký tự khớp nhau) | Mọi người | Tạo tài khoản ở trạng thái chờ Chủ nhà Cấp 1 phê duyệt (trừ khi đi kèm mã mời hợp lệ) |
| `/guest?token=...` *(alias: `/guest/`, `/guest_enroll`, `/guest-qr`)* | `web/guest_control.html` | Trang điều khiển tối giản dành riêng cho khách quét mã QR (gọi `POST /api/guest/redeem` để đổi token dùng 1 lần lấy phiên) | Người cầm mã mời QR hợp lệ chưa dùng | Hiện đúng thiết bị thuộc cấp mời + nút `Nói lệnh`; thiếu/sai mã trả `403`; mã đã dùng chuyển `302` sang `/qr_expired?reason=used` |
| `/guest_guide` *(alias: `/guest_guide/`)* | `web/guest_guide.html` | Hướng dẫn 3 bước cho Khách cách nhờ Chủ nhà tạo mã QR và quét mã qua `/app` | Công khai (mọi người) | Giải thích rõ không có đường dẫn khách công khai cố định, có nút sang `/app`, `/login`, `/` |
| `/qr_expired` *(alias: `/qr-expired`, `/qr_expired.html`)* | `web/qr_expired.html` | Thông báo mã QR đã hết hạn hoặc đã được sử dụng trên thiết bị khác (`?reason=used`) | Mọi người | Đổi tiêu đề tương ứng lý do, cung cấp nút quay lại `/app` để quét hoặc nhập mã mới |

### 2.3. Các trang lỗi, ngoại tuyến và tài liệu kiến trúc tĩnh

| Route / URL | Tệp nguồn | Chức năng & điều kiện kích hoạt | Ai dùng được |
| :--- | :--- | :--- | :--- |
| `/403`, `/403.html` | `web/403.html` | Báo không đủ quyền truy cập (khi Cấp 2 vào `/logs` hoặc Cấp 3 vào `/wokwi`, `/logs`) | Tự động trả `403` |
| `/404`, `/404.html` | `web/404.html` | Báo không tìm thấy trang với đường dẫn trình duyệt sai (API `/api/*` vẫn trả JSON `404`) | Tự động trả `404` |
| `/500`, `/500.html` | `web/500.html` | Báo hệ thống đang bận khi phát sinh lỗi `500` hoặc `503` cho yêu cầu HTML | Tự động trả `500`/`503` |
| `/offline`, `/offline.html` | `web/offline.html` | Trang dự phòng do Service Worker (`/sw.js`) hiển thị khi trình duyệt mất kết nối tới máy chủ | Mọi người khi mất mạng |
| `/archify`, `/architecture`, `/archify/devops`, `/archify/erd` | `docs/kien_truc/*.html` | Các trang sơ đồ kiến trúc hệ thống, quy trình DevOps và ERD cơ sở dữ liệu tương tác | Mọi người |
| `/docs/phan_cung/...`, `/hardware/kicad/smarthome_hub/bom.csv`, `/hardware/blender/system_wired_assembly.glb` | Thư mục `docs/phan_cung/`, `hardware/` | Tài liệu đấu dây 40 dây, sơ đồ 2D (SVG/PNG/PDF), hướng dẫn nạp USB, BOM linh kiện, mô hình GLB | Mọi người (trả `404` nếu tệp chưa có) |

---

## 3. Chi Tiết Nút Điều Khiển Chính Trên Từng Trang

### 3.1. Trang Tổng quan (`/`) - Ngôi nhà 3D, Thiết bị, Cảm biến, Giọng nói & QR

1. **Thanh tiêu đề & trạng thái kết nối:**
   - Nút trạng thái `#btnToggleServer` (chấm `#connDot`, nhãn `#connText`): hiển thị tình trạng kết nối máy chủ/mạch; thanh `#wsReconnectBanner` kèm nút `Kết nối ngay` (`#btnWsReconnectNow`) hiện ra khi WebSocket mất kết nối.
   - Góc phải trên: nhãn tài khoản `#homeCurrentAccountBadge`, nhãn thời hạn phiên khách `#homeSessionDurationBadge`, nút `Đăng nhập / Đổi TK` (`#btnLogoutHome`).
   - Menu `Tùy chọn` (`#ownerOptionsMenu`, chỉ Chủ nhà Cấp 1): chọn vai trò mô phỏng (`#selActiveSpeaker`) và nút `Đặt lại mô phỏng` (`#btnReset`).
2. **Mô hình Ngôi nhà 3D Digital Twin (`#house3dViewport`):**
   - Dùng thư viện Three.js + `GLTFLoader` tải mô hình `web/models/smarthome_villa.glb` (kéo chuột để xoay, cuộn để phóng to/thu nhỏ).
   - 7 nút góc nhìn nhanh (`.btn-cam`): `Toàn cảnh`, `Phòng khách`, `Phòng ngủ`, `Cửa chính`, `Sân vườn`, `Mạch ESP`, `Tự xoay`; kèm nút bật/tắt nhãn nổi `Ẩn nhãn` (`#btnToggle3dLabels`).
   - Có thanh công cụ kiểm tra dây nối nhanh (`#dashWiringToolbar`, `#dashWireInspect`, `#dashWiringPanelMount`).
3. **Khung 6 thiết bị (`#deviceGrid`) và 3 cảm biến (`#secSensors`):**
   - **6 thẻ thiết bị** (lọc theo cấp quyền Cấp 1/2/3): `Cửa chính` (`main_door`, D1), `Đèn phòng khách` (`living_room_light`, D0), `Đèn phòng ngủ` (`bedroom_light`, D4), `Máy bơm tưới cây` (`garden_pump`, D6), `Còi báo động` (`alarm_siren`, D8), `Nguồn mạch loa PAM8403` (`speaker_amp`, D7). Bấm nút trên thẻ gọi `POST /api/device` và cập nhật trạng thái ngay.
   - **4 ô hiển thị từ 3 cảm biến thật:**
     - `Nhiệt độ · DHT11` (`#sensorTempVal`, chân D2 / GPIO4).
     - `Độ ẩm · DHT11` (`#sensorHumVal`, không khí, chân D2).
     - `Độ ẩm đất · A0` (`#sensorSoilVal`, ghi chú tự bật bơm `<40%`, tắt `>=70%`).
     - `Âm thanh · KY-037` (`#sensorSoundVal`, DO chân D5 / GPIO14, đếm số sự kiện tiếng động lớn/vỗ tay).
   - Ghi chú cố định (`#sensorMicNote`) nhắc rõ: giọng nói trực tuyến dùng micro và loa Web/App (gọi `"Jeb"`), KY-037 chỉ phát hiện vỗ tay/tiếng động lớn, PAM8403 là công tắc thủ công.
4. **Khung Giọng nói & Ô nhập lệnh (`.panel.voice`):**
   - Nhãn gợi ý `#wakeWordHint` (`Gọi 'Jeb' + lệnh`, ví dụ `"Jeb, bật đèn phòng khách"`).
   - Nút chính `#btnMicLive` (`Bắt đầu nói`): mở micro thu âm giọng nói gửi máy chủ; nút `#btnMicCommit` (`Gửi ngay`) hiện khi đang thu.
   - Hộp kiểm `#chkSpeakReply` (`Đọc phản hồi`, mặc định bật): bật/tắt phát âm thanh giọng Aoede 24 kHz.
   - Vùng kết quả `#voiceResults`: hiện 2 dòng `Bạn nói` (`#liveTranscript`) và `Phản hồi` (`#liveAiReply`).
   - Thanh xác nhận nhanh `#voiceConfirmActions` (nút `Đồng ý` `#btnVoiceConfirmYes`, `Hủy` `#btnVoiceConfirmNo`) khi AI hỏi xác nhận lệnh tự động hóa/reset.
   - Biểu mẫu văn bản `#textCmdForm`: ô nhập `#txtCommand` + nút `Gửi` (`#btnSendText`). Gõ chữ ở đây **không cần** gõ `"Jeb"`.
5. **Khung Tự động hóa rút gọn (`#secAutomation`):**
   - Lối tắt `Mở trang Tự động hóa` (`/automation`), nút `Tạo luật mới` (`#btnAutoCreateRule`), nút `Tạo mới` (`#btnToggleAutoForm`), nút chuyển chế độ nhà `Ở nhà` / `Vắng nhà` (`#dashHouseModePill`).
   - Biểu mẫu nhanh `#desktopAutoFormPanel` hỗ trợ 4 loại: Hẹn giờ đếm ngược, Lịch theo giờ (VN), Luật liên kết thiết bị, Ngữ cảnh nhiều bước.
6. **Khung Mời khách bằng mã QR (`#ownerGuestQrPanel`, chỉ Chủ nhà Cấp 1):**
   - Chọn `Đối tượng mời` (`#ownerGuestInviteTier`: Khách Cấp 3 hoặc Gia đình Cấp 2) và `Thời hạn mã mời` (`#ownerGuestInviteDuration`: `1d`, `2d`, `1w`, `1m`, `1y`, `10m`; backend hỗ trợ thêm `1h` và `3d` qua API).
   - Nhập `Mã PIN Chủ nhà (4 số)` (`#ownerGuestQrPin`; lần đầu hệ thống hiện ô xác nhận `#ownerGuestQrPinConfirmWrap` để đặt PIN 2 lần).
   - Các nút thao tác: `Tạo mã QR` (`#ownerGuestQrGenerateBtn`), `Hủy mã` (`#ownerGuestQrRevokeBtn`), `Quên PIN?` (`#ownerGuestQrForgotPinBtn` mở khung đặt lại PIN qua OTP Gmail 6 số), `Sao chép`, `Chia sẻ`, `Làm mới`.
   - Khi tạo thành công, hiển thị mã QR SVG dùng một lần, đồng hồ đếm ngược hiệu lực và liên kết `/guest?token=...`.
7. **Các hộp thoại bảo vệ đi kèm trên `/`:**
   - `#homeLoginGateModal`: Cổng đăng nhập Email/Mật khẩu + OTP lớp 2 cho Chủ nhà + chuyển nhanh sang Quên mật khẩu, Đăng ký, Hướng dẫn Khách.
   - `#securityLockdownModal`: Hộp thoại khóa an ninh (mở khóa bằng mật khẩu hoặc OTP Gmail Chủ nhà).
   - `#micPermissionModal`: Hướng dẫn bật lại quyền micro và nhắc mở qua HTTPS nếu đang ở HTTP.

### 3.2. Trang Tự động hóa (`/automation`)

- **Đầu trang:** Nhãn kết nối (`#autoConnStatus`), nhãn tài khoản (`#autoAccountBadge`), nút chuyển chế độ `Chế độ ở nhà` / `Vắng nhà` (`#btnToggleHouseMode`), nút `Đặt lại tự động hóa` (`#btnAutoResetAll`).
- **Thanh lệnh nhanh AI (`#autoAiForm`):** Ô `#autoAiInput` + nút `Gửi lệnh` (`#btnAutoAiSend`) cho phép nhập câu tiếng Việt tự nhiên (hẹn giờ, đặt lịch, tạo luật, tạo ngữ cảnh) kèm nút `Đồng ý` / `Hủy` khi cần xác nhận.
- **4 thẻ đếm KPI & 5 tab lọc (`#autoTabBar`):** `Tất cả`, `Hẹn giờ`, `Lịch trình`, `Lệnh tùy chỉnh`, `Luật tự động`.
- **Hộp thoại tạo/sửa (`#automationModal`) gồm 4 chế độ thật:**
  1. **Hẹn giờ (`timer`):** Chọn thiết bị, hành động, Giờ/Phút/Giây và chế độ lặp (`Một lần`, `Mỗi giờ`, `Hằng ngày`).
  2. **Lịch trình (`schedule`):** Chọn thiết bị, hành động, giờ `HH:MM` (múi giờ Việt Nam), chu kỳ (`Một lần`, `Hằng ngày`, `Theo thứ trong tuần` T2..CN) và nhãn gợi nhớ.
  3. **Lệnh tùy chỉnh (`command`):** Nhập câu lệnh kích hoạt (ví dụ `chế độ đi ngủ`) và thêm nhiều bước thiết bị bằng nút `+ Thêm bước`.
  4. **Luật tự động (`rule`):** Hỗ trợ cả **luật đơn** và **luật phức hợp** kết hợp nhiều điều kiện theo logic **`VÀ` (AND)** hoặc **`HOẶC` (OR)** (thiết bị, cảm biến, ngưỡng số, thời gian, chế độ nhà) kích hoạt 1 hoặc nhiều hành động.

### 3.3. Trang Phần cứng (`/wokwi`) - Cấp 1 & Cấp 2

- **Sơ đồ đấu nối PCB-Direct & chế độ từng bước (`#pcbStepBar`):** Nút `Chế độ từng bước`, `Bước trước`, `Bước tiếp`, `Xem tất cả 40 dây`; bấm vào bất kỳ dây nào trong bảng 40 dây (`#wireSsotTable`, có ô tìm kiếm `#wireSearchInput` và lọc nhóm `#wireGroupFilter`) để tô sáng đúng vị trí trên sơ đồ PCB 2D.
- **Thẻ 6 thiết bị (`#btn_*`):** Bật/tắt trực tiếp 6 thiết bị đồng bộ với máy chủ.
- **Thẻ LED báo mất kết nối D4 (`#wokwiStatusLedCard`):** Hiển thị trạng thái LED đỏ 5 mm `D4` + `R11 220 Ω` trên chân `SD3 (GPIO10)`, nạp flash `DIO`.
- **Mục Chi tiết kỹ thuật (`#techSpecsPanel`, mặc định thu gọn):**
  - Bộ lọc bước cắm dây `B0 .. B9` (Nguồn, D0, D1, D2, D7/D3, D4, D5, D6, D8, A0).
  - Giả lập 3 cảm biến: thanh trượt `Độ ẩm đất (A0)` (`#rngSoil`), thanh trượt `Nhiệt độ phòng (D2)` (`#rngTemp`), nút `Giả lập tiếng vỗ tay (D5)` và nút ghi chú `PAM8403`.
  - Hộp nhật ký tín hiệu mạch (`#serialBox`) và khung xem/sao chép mã nguồn `esp8266_smarthome.ino` + `diagram.json` (cho phép điền tạm SSID/mật khẩu Wi-Fi/IP máy chủ vào bản xem trước để sao chép nhanh).

### 3.4. Trang Xác thực (`/auth`), Đăng nhập (`/login`), Đăng ký (`/register`) & Nhật ký (`/logs`)

- **`/login`:** Đăng nhập email + mật khẩu (`#loginForm`), tự động mở khung OTP 6 số (`#loginOtpSection`) khi tài khoản Chủ nhà Cấp 1 cần xác thực lớp 2; nút `Quên mật khẩu?` mở khung đặt lại mật khẩu 3 bước qua OTP Gmail (`#forgotPasswordPanel`).
- **`/register`:** Tạo tài khoản Gmail mới (`#registerForm`), bắt buộc xác nhận 2 ô mật khẩu tối thiểu 6 ký tự; tài khoản mới ở trạng thái chờ Chủ nhà phê duyệt.
- **`/auth`:**
  - Mọi người dùng đã đăng nhập xem tóm tắt phiên hiện tại và nút `Đăng xuất`; có mục thu gọn `Quên mật khẩu · Đặt lại qua OTP Gmail`.
  - Riêng **Chủ nhà Cấp 1** thấy khung `#authOwnerAdminSection`: thêm/phê duyệt email thành viên Cấp 2 hoặc Cấp 3 (`#btnSubmitAddFamilyEmail`), thẻ lối tắt `Quản lý mã QR` dẫn tới `/#ownerGuestQrPanel`, bảng danh sách tài khoản, nhật ký xác thực và ô nhập lệnh phân quyền văn bản.
- **`/logs` (chỉ Chủ nhà Cấp 1):**
  - 4 thẻ KPI (`Tổng nhật ký`, `Thiết bị`, `Bảo mật`, `Thời gian`), nút `Xuất` CSV (`#btnExportLogs`), menu `Quản trị` (`Ghi sự kiện mẫu`, `Xóa nhật ký`).
  - Lọc theo nhóm (`Tất cả`, `Thiết bị`, `Giọng nói`, `Bảo mật`), tìm kiếm từ khóa, chọn khoảng thời gian (`Mọi thời gian`, `Hôm nay`, `7 ngày qua`) và nút `Xem thêm sự kiện`.
  - Mục thu gọn `Chi tiết kỹ thuật`: xem chỉ số âm thanh/xác thực/SQLite WAL, chạy truy vấn `SELECT` chỉ đọc trên các bảng `audit_logs`, `users`, `devices`, `knowledge_rag`, thêm mục vào Bể tri thức RAG, xem JSON trạng thái và danh sách tệp lưu trữ.

### 3.5. Mobile PWA (`/app`)

- **Cổng đăng nhập (`#mobileLoginGate`):** Đăng nhập email/mật khẩu, OTP 6 số cho Chủ nhà, Quên mật khẩu 3 bước, liên kết `/guest_guide` và `/register`.
- **4 tab thanh điều hướng dưới (`#mobileBottomNav`):**
  1. **Nhà (`#tabViewHome`):** 4 ô cảm biến (DHT11 nhiệt độ, DHT11 độ ẩm, Độ ẩm đất A0, Âm thanh KY-037 D5), thẻ `Trạng thái an toàn` (Cửa chính, Còi báo động) và nút nhanh `Nói lệnh giọng nói` mở Voice Bottom Sheet.
  2. **Thiết bị (`#tabViewDevices`):** Lọc phòng (`Tất cả`, `Toàn nhà`, `Phòng khách`, `Phòng ngủ`, `Lối vào`, `Sân vườn`), danh sách thiết bị theo quyền và khung `Lịch & Tự động` (tạo hẹn giờ, lịch, luật liên kết, ngữ cảnh).
  3. **Giọng nói (`#tabViewVoice`):** Thẻ nhắc `Gọi 'Jeb' + lệnh`, kết quả `Bạn nói` / `Phản hồi`, nút `Bắt đầu nói` mở `#mobileVoiceBottomSheet`, ô nhập lệnh `#cmdInput` + `Gửi`, công tắc `Đọc phản hồi`.
  4. **Tài khoản (`#tabViewAccount`):** Hồ sơ (Vai trò, Email, Thời hạn), mục `Quét mã QR` (mở camera `#mobileQrScannerModal` hoặc nhập mã thủ công), `Đổi mật khẩu tài khoản`, `Nhật ký` gần đây, lối tắt điều hướng 8 trang và nút `Đăng xuất`. Riêng Chủ nhà Cấp 1 có thêm `Thêm thành viên` và `Mời khách bằng mã QR` (PIN Chủ nhà -> tạo/sao chép/chia sẻ/làm mới/hủy mã QR).

---

## 4. Bảng Ánh Xạ Tệp Trong Thư Mục `web/` Sang Chức Năng

| Tệp trong `web/` | Chức năng thực tế |
| :--- | :--- |
| `web/index.html` | Trang Tổng quan (`/`) chứa mô hình 3D, thiết bị, cảm biến, giọng nói Jeb, tự động hóa rút gọn và khung tạo mã QR Chủ nhà |
| `web/js/app.js` *(và `web/app.js`)* | Logic chính của `/` (WebSocket `/ws`, SSE, điều khiển thiết bị, micro giọng nói, QR Chủ nhà, cổng đăng nhập); `web/app.js` là tệp chuyển tiếp tương thích ngược sang `/static/js/app.js` |
| `web/house3d.js`, `web/models/smarthome_villa.glb`, `web/vendor/{three.min.js,GLTFLoader.js}` | Dựng và điều khiển mô hình Ngôi nhà 3D Digital Twin (WebGL / Three.js) đồng bộ 6 thiết bị và 3 cảm biến |
| `web/mobile/index.html`, `web/js/mobile_app.js`, `web/css/mobile_app.css` | Giao diện và logic Mobile PWA (`/app`) 4 tab, Voice Bottom Sheet và trình quét mã QR |
| `web/automation.html`, `web/js/automation_panel.js`, `web/css/automation_panel.css` | Trang Tự động hóa (`/automation`): hẹn giờ, lịch trình, lệnh tùy chỉnh, luật đơn và luật phức hợp AND/OR |
| `web/wokwi.html`, `web/js/wokwi.js`, `web/css/wokwi.css`, `web/wokwi-elements.bundle.js` | Trang Phần cứng (`/wokwi`): sơ đồ 2D, mô phỏng linh kiện Wokwi, giả lập cảm biến và xem mã nguồn ESP8266 |
| `web/js/wiring_guide.js`, `web/css/wiring_guide.css`, `web/data/wiring_contract.json` | Hợp đồng và hướng dẫn nối 40 dây PCB-Direct từng bước dùng chung giữa `/` và `/wokwi` |
| `web/auth.html`, `web/js/auth.js`, `web/css/auth.css` | Trang Quản lý Phiên & Phân quyền (`/auth`) và quản trị thành viên của Chủ nhà Cấp 1 |
| `web/login.html`, `web/register.html`, `web/js/auth_pages.js` | Trang Đăng nhập (`/login`), OTP lớp 2, Quên mật khẩu 3 bước và Đăng ký tài khoản (`/register`) |
| `web/logs.html`, `web/js/logs.js`, `web/css/logs.css` | Trang Nhật ký kiểm toán, truy vấn SQLite chỉ đọc và quản trị Bể tri thức RAG (`/logs`, chỉ Cấp 1) |
| `web/guest_control.html`, `web/js/guest_control.js`, `web/guest_control.css` | Trang điều khiển tối giản cho Khách sau khi quét mã QR (`/guest?token=...`) |
| `web/guest_guide.html`, `web/qr_expired.html`, `web/js/qr_expired.js` | Trang hướng dẫn Khách (`/guest_guide`) và trang báo mã QR hết hạn/đã dùng (`/qr_expired`) |
| `web/guest_enroll.html`, `web/js/guest_enroll.js`, `web/css/guest_enroll.css` | Trang nội bộ cũ (`/_legacy_removed`, khóa Cấp 1), không còn mở công khai cho khách |
| `web/js/nav_auth_guard.js`, `web/js/spa_nav.js` | Ẩn/hiện liên kết menu theo phiên đăng nhập (`data-auth-required`, `data-max-tier`, `data-owner-only`) và chuyển trang mượt không nháy |
| `web/js/voice_echo_guard.js` | Bộ lọc chống vọng loa (echo suppression) và cắt lời (barge-in) dùng chung cho `/`, `/app`, `/guest` |
| `web/sw.js`, `web/offline.html`, `web/403.html`, `web/404.html`, `web/500.html` | Service Worker bộ nhớ đệm PWA và các trang trạng thái ngoại tuyến / lỗi HTTP |
| `web/public/index.html` | Trang tĩnh chuyển hướng dự phòng trên Vercel sang địa chỉ Tailscale Funnel chính |
| `web/style.css`, `web/css/style.css` | Bộ kiểu giao diện chung của Web Dashboard |
