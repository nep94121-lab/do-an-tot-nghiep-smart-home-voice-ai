# 06. Backend, Dữ Liệu SQLite, Phân Quyền & Mã Mời QR

Tài liệu này giúp bạn nắm rõ cách máy chủ FastAPI (`v3.9.0`, commit `55e2488`) vận hành trên cổng `8088`, nơi lưu cơ sở dữ liệu SQLite WAL, danh sách nhóm API chính, phân quyền 3 cấp (RBAC), luồng mã QR mời khách và luồng đăng nhập OTP Gmail.

---

## 1. Khởi Động, Dừng & Kiểm Tra Sức Khỏe Máy Chủ (`:8088`)

Máy chủ chạy bằng FastAPI + Uvicorn trên laptop Windows. Các giá trị cấu hình bí mật nằm trong tệp `C:\Users\LENOVO\.smarthome_server\.env.production` (khi chạy nền production) hoặc tệp `.env` ở thư mục gốc dự án (khi chạy thủ công). Không mở công khai hay đưa các tệp này lên Git.

### Hai cách khởi chạy máy chủ

| Cách chạy | Khi nào dùng | Lệnh PowerShell |
| :--- | :--- | :--- |
| **Qua script chạy nền production** (`scripts\service\run_server_headless.ps1`) | Chạy thường trú, tự nạp `.env.production`, tự ghi log và tự hồi sinh sau 2 giây nếu `uvicorn` thoát. **Truyền `-ListenHost 0.0.0.0` để mạch ESP8266 và điện thoại trong LAN nối trực tiếp.** | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\service\run_server_headless.ps1 -ListenHost 0.0.0.0 -Port 8088` |
| **Chạy trực tiếp bằng Uvicorn** | Khi cần xem log trực tiếp trên terminal hoặc chạy nhanh trong mạng LAN. | `python -X utf8 -m uvicorn backend.server:app --host 0.0.0.0 --port 8088` |

> **Lưu ý về địa chỉ lắng nghe:** Nếu dùng mặc định `-ListenHost 127.0.0.1`, chỉ trình duyệt trên chính laptop (và Tailscale Funnel) truy cập được; mạch ESP8266 trong mạng LAN sẽ không gọi được về máy chủ. Muốn ESP8266 kết nối trực tiếp, luôn dùng `0.0.0.0`.

### Cách dừng máy chủ gọn gàng

1. Nếu máy chủ đang chạy qua `run_server_headless.ps1`, đọc PID vòng lặp quản lý trong `C:\Users\LENOVO\.smarthome_server\logs\runner.pid` và dừng PID đó trước (tránh vòng lặp tự khởi động lại `uvicorn`). Nếu đã bật lịch tự giám sát `SmartHomeServer_Watchdog`, tạm tắt lịch đó trước khi dừng bảo trì (xem chi tiết ở tệp `10_CHAY_DEPLOY_TEST.md`).
2. Dừng tiến trình `python.exe` đang giữ cổng `8088`:
   ```powershell
   Get-NetTCPConnection -LocalPort 8088 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
   ```

### Kiểm tra sức khỏe sau khi khởi động

| Endpoint | Phương thức | Kết quả kỳ vọng |
| :--- | :---: | :--- |
| `http://127.0.0.1:8088/api/health` | `GET` | HTTP `200`, JSON chứa `ok: true`, `status: "healthy"`, `sqlite_ok: true`, `journal_mode: "wal"`, `table_count: 25`, kèm trạng thái `board_health`, `realtime_subscribers`, `active_ws_bridges`. |
| `http://127.0.0.1:8088/api/version` *(alias `/api/health/version`)* | `GET` | HTTP `200`, JSON chứa `version: "3.9.0"`, `single_voice: "Aoede"`, `voice_model: "gemini-3.8-live"`, `commit_sha`, `short_sha`, `branch`. |

---

## 2. Các Nhóm API & Kênh Thời Gian Thực Chính

Toàn bộ API được tách gọn theo từng module trong `backend/server.py` và `backend/api/routes_*.py`:

| Nhóm chức năng | Tệp nguồn | Các tuyến đường (route) chính |
| :--- | :--- | :--- |
| **Trạng thái, điều khiển 6 thiết bị & lệnh giọng nói/chữ** | `backend/api/routes_devices.py` | `GET /api/state`, `POST /api/device` *(aliases `/api/device_control`, `/api/device/{device_id}`, `/api/devices/{device_id}/control`)*, `POST /api/text_command`, `POST /api/voice_command` *(`/api/voice/command`)*, `POST /api/voice/aoede_phrase`, `GET /api/wokwi_files`, `GET/POST /api/session/role` |
| **Nhịp tim, đồng bộ & cảm biến phần cứng ESP8266** | `backend/api/routes_devices.py` | `POST /api/hardware/heartbeat`, `POST /api/hardware/lwt`, `POST /api/hardware/resync`, `POST /api/hardware/detach`, `POST /api/server_mode`, `POST /api/dht11`, `POST /api/soil_moisture`, `POST /api/sound_sensor` *(`/api/ky037`)* |
| **Tự động hóa: hẹn giờ, lịch, luật, lệnh tùy chỉnh & xác nhận** | `backend/api/routes_automation.py` | `GET /api/automation`, `POST /api/automation/confirm`, `POST /api/confirmations/{pending_id}`, `POST /api/automation/reset`, `GET/POST/PATCH/PUT/DELETE /api/timers` *(và `/{timer_id}`)*, `GET/POST/PATCH/PUT/DELETE /api/schedules` *(và `/{schedule_id}`)*, `GET/POST/PATCH/PUT/DELETE /api/rules` & `/api/compound_rules`, `GET/POST/PUT/PATCH/DELETE /api/scenes` *(quản lý bảng `custom_commands`)* & `POST /api/scenes/{command_id}/run`, `GET/POST /api/house_mode`, `GET /api/tools`, `GET /api/ui_registry` |
| **Đăng nhập, OTP Gmail, đăng xuất, phân quyền & PIN Chủ nhà** | `backend/api/routes_auth.py` | `POST /api/auth3/layer1_login`, `POST /api/auth3/layer2_send_otp`, `POST /api/auth3/layer2_verify_otp`, `POST /api/auth/logout` *(`/api/auth3/logout`)*, `POST /api/auth3/register_or_set_password`, `POST /api/auth3/forgot_password_send_otp`, `POST /api/auth3/forgot_password_reset`, `GET /api/auth3/permissions`, `GET /api/auth3/overview`, `GET /api/auth3/family_emails`, `POST /api/auth3/add_family_email` *(`/api/auth3/family_allowlist/add`)*, `POST /api/voice/grant` *(`/api/users/grant`)*, `POST /api/voice/revoke` *(`/api/users/revoke`)*, `GET /api/auth3/owner_pin/status`, `POST /api/auth3/owner_pin/forgot`, `POST /api/auth3/owner_pin/reset` |
| **Mã mời QR khách (tạo, đổi phiên, thu hồi)** | `backend/api/routes_guest.py`, `backend/api/routes_qr.py` | `GET /guest` *(`/guest/`, `/guest_enroll`, `/guest-qr`)*, `GET /api/guest/invite/validate`, `POST /api/guest/redeem`, `GET/POST /api/guest/invites` *(`/api/auth3/guest_invites`)*, `POST /api/guest/invites/{invite_id}/revoke` *(`/api/auth3/guest_invites/{invite_id}/revoke`)*, `POST /api/auth3/guest_qr_current` |
| **Nhật ký kiểm toán, SQLite chỉ đọc & RAG** | `backend/api/routes_logs.py` | `GET /api/logs/dashboard` *(`/api/server_logs_and_db`)*, `POST /api/logs/sql_query` *(`/api/sqlite/query`, chỉ cho phép `SELECT`/`PRAGMA`/`EXPLAIN`)*, `GET /api/sqlite/overview`, `POST /api/logs/knowledge/add` *(`/api/kb_upsert`)*, `POST /api/logs/append`, `POST /api/logs/clear` *(`/api/clear_audit_logs`)*, `GET /api/devops/status` |
| **Kênh thời gian thực & các trang Web** | `backend/server.py`, `backend/api/routes_devices.py` | `WS /ws` (cầu nối WebSocket Gemini Live giọng nói + phát sự kiện lọc theo cấp phiên), `GET /api/events` (SSE đẩy trạng thái thiết bị/cảm biến), các trang `/`, `/login`, `/register`, `/app` (`/mobile` chuyển hướng `307` sang `/app`), `/automation`, `/auth`, `/wokwi`, `/logs`, `/qr_expired`, `/guest_guide` |

---

## 3. Cơ Sở Dữ Liệu SQLite WAL & Danh Sách Cấm Xóa

### Vị trí lưu tệp cơ sở dữ liệu

| Môi trường | Đường dẫn tệp SQLite | Biến cấu hình ưu tiên |
| :--- | :--- | :--- |
| **Production (laptop `:8088`)** | `C:\Users\LENOVO\.smarthome_server\data\smarthome.db` | Đặt mặc định trong `scripts\service\run_server_headless.ps1` qua `SMARTHOME_SQLITE_PATH`. |
| **Mặc định khi chạy dev/repo** | `backend/data/smarthome.db` | Dùng khi không thiết lập `SMARTHOME_SQLITE_PATH` hoặc `SMARTHOME_DATA_DIR` (`backend/db_migrations.py`). |
| **Kiểm thử cô lập (`:8097`)** | Thư mục tạm ngoài repo (bản sao tạm, xóa sau khi test) | Trỏ bằng `SMARTHOME_DATA_DIR` hoặc `SMARTHOME_SQLITE_PATH`. |

### Chế độ WAL, 25 bảng 3NF & sao lưu an toàn

- **Cấu hình PRAGMA nhất quán** (`backend/db_migrations.py`): `journal_mode = WAL`, `foreign_keys = ON`, `synchronous = NORMAL`, `busy_timeout = 10000` (10 giây). Khi đang hoạt động, thư mục dữ liệu sẽ có bộ 3 tệp `smarthome.db`, `smarthome.db-wal` và `smarthome.db-shm`.
- **25 bảng chuẩn hóa 3NF** theo đúng thứ tự `NORMALIZED_TABLE_ORDER` (`backend/db_migrations.py`):
  - **Hạ tầng & tài khoản (3 bảng):** `schema_migrations`, `roles`, `users`.
  - **Thiết bị & trạng thái hệ thống (4 bảng):** `devices`, `device_state`, `system_state_meta`, `system_kv_meta`.
  - **Bảo mật, phiên, mã mời & OTP (7 bảng):** `invites`, `sessions`, `user_sessions`, `otp_challenges`, `trusted_devices`, `owner_pin_security`, `login_rate_limits`.
  - **Tự động hóa & xác nhận (6 bảng):** `timers_pool`, `schedules`, `automation_rules`, `custom_commands`, `pending_confirmations`, `rules_pool`.
  - **Giọng nói, tri thức & nhật ký (5 bảng):** `voiceprints`, `aoede_audio_cache`, `knowledge_rag`, `audit_logs`, `ir_remote_codes` *(bảng di sản luôn giữ trống theo hợp đồng 6 thiết bị)*.
- **Sao lưu trực tuyến (Online Backup):** Vì chạy chế độ WAL, **không sao chép thô** tệp `.db` khi máy chủ đang ghi. Luôn sao lưu bằng `sqlite3.Connection.backup()` thông qua script có sẵn:
  ```powershell
  python scripts\backup_sqlite.py
  ```
  Script tự sao lưu `C:\Users\LENOVO\.smarthome_server\data\smarthome.db` sang `C:\Users\LENOVO\.smarthome_server\backups\smarthome_YYYYMMDD_HHMMSS.db`, chạy `PRAGMA integrity_check` để xác nhận `ok` và tự giữ bản sao lưu trong 14 ngày.

### Danh sách TUYỆT ĐỐI KHÔNG ĐƯỢC XÓA

| Hạng mục cần bảo vệ | Vị trí | Lý do không được xóa |
| :--- | :--- | :--- |
| **Cơ sở dữ liệu SQLite production** | `C:\Users\LENOVO\.smarthome_server\data\smarthome.db` *(cùng `-wal`, `-shm`)* | Chứa toàn bộ tài khoản thật, PIN Chủ nhà, lịch/luật, thiết bị tin cậy và nhật ký. |
| **Thư mục sao lưu SQLite** | `C:\Users\LENOVO\.smarthome_server\backups\` | Là điểm phục hồi khi có sự cố triển khai hoặc hỏng đĩa. |
| **Tệp biến môi trường bí mật** | `C:\Users\LENOVO\.smarthome_server\.env.production` và `.env` trong thư mục production | Không lưu trên Git; mất là phải tạo lại khóa API và mật khẩu ứng dụng Gmail. |
| **Mẫu âm thanh giọng khách & `voices`** | Thư mục `voices` (local) và `test_audio/` (32 tệp WAV khách) | Dữ liệu thu âm thật dùng kiểm định giọng nói, phải giữ nguyên SHA-256. |
| **Dữ liệu đo kiểm `benmark`** | Thư mục `benmark` cục bộ | Tập dữ liệu chuẩn đối chiếu chất lượng mô hình và độ trễ của đồ án. |

---

## 4. Phân Quyền 3 Cấp (RBAC)

Bảng quyền nằm cố định phía máy chủ tại `backend/auth/tier_permissions.py` (client không thể tự sửa). Người dùng cấp `T` chỉ được điều khiển thiết bị khi `T <= min_tier` (`1` cao nhất, `3` thấp nhất).

| Cấp quyền | Vai trò | Số thiết bị điều khiển | Trang giao diện & quy tắc đặc biệt |
| :--- | :--- | :--- | :--- |
| **Cấp 1** | **Chủ nhà** (`ADMIN`) | **6/6 thiết bị:** Cửa chính (`main_door`), Còi báo động (`alarm_siren`), Bơm tưới cây (`garden_pump`), Nguồn mạch loa (`speaker_amp`), Đèn phòng khách (`living_room_light`), Đèn phòng ngủ (`bedroom_light`) | Toàn quyền trên `/`, `/app`, `/automation`, `/auth`, `/wokwi`, `/logs`. **Duy nhất Cấp 1** được tạo/thu hồi mã QR mời khách, quản lý PIN Chủ nhà, duyệt email allowlist và Reset toàn hệ thống. |
| **Cấp 2** | **Thành viên gia đình** (`MEMBER`) | **4/6 thiết bị:** Bơm tưới cây, Nguồn mạch loa, Đèn phòng khách, Đèn phòng ngủ *(cấm Cửa chính và Còi báo động)* | Truy cập `/`, `/app`, `/automation`, `/wokwi`, `/auth` (xem phiên cá nhân). **Bị chặn HTTP `403`** khi vào `/logs`. Có **bể tự động hóa riêng** (chỉ thấy và thao tác lịch/hẹn giờ/luật/lệnh tùy chỉnh của chính mình trên 4 thiết bị được phép). Khi đặt lịch hoặc hẹn giờ, backend tự kiểm tra **chống trùng trong khoảng ±60 giây với lịch/hẹn giờ đang hoạt động của Cấp 1** trên mọi thiết bị; nếu trùng sẽ chặn với HTTP `409` (*"Trùng lịch của chủ nhà, em không đặt được ạ."*). Không tạo được mã QR mời. |
| **Cấp 3** | **Khách** (`CHILD_GUEST`) | **2/6 thiết bị:** Đèn phòng khách, Đèn phòng ngủ | Truy cập `/` và `/app` (chỉ thấy 2 đèn và 3 cảm biến). Trên `/automation` chỉ ở chế độ **chỉ xem** (ẩn nút tạo/sửa/xóa; backend khóa cứng `tier3_can_schedule_timer = False`, `tier3_can_custom_rules = False` và trả danh sách tự động hóa rỗng trong snapshot). **Bị chặn HTTP `403`** trên `/wokwi` và `/logs`. |

---

## 5. Luồng Mời Khách & Gia Đình Bằng Mã QR Dùng Một Lần

Luồng mã mời được cài đặt trong `backend/api/routes_guest.py`, `backend/auth/guest_invites.py` và `backend/auth/owner_pin.py`:

1. **Xác thực quyền Chủ nhà & mã PIN 4 số:**
   - Chỉ tài khoản **Cấp 1 (Chủ nhà)** mới gọi được `POST /api/guest/invites` (hoặc `/api/auth3/guest_invites`).
   - Lần đầu tạo mã, hệ thống yêu cầu thiết lập **PIN 4 chữ số** (nhập 2 lần `pin` và `pin_confirm`). Mã PIN được băm bằng `PBKDF2-HMAC-SHA256` (120.000 vòng + muối ngẫu nhiên), không lưu dạng rõ.
   - Nhập sai PIN **5 lần liên tiếp** sẽ khóa tạm (`HTTP 423`). Chủ nhà mở khóa bằng mục **Quên PIN** (`POST /api/auth3/owner_pin/forgot` -> `POST /api/auth3/owner_pin/reset`) để nhận mã OTP 6 số (hiệu lực 5 phút, chờ 60 giây giữa các lần gửi) qua email Gmail của Chủ nhà.
2. **Chọn đối tượng & thời hạn hiệu lực:**
   - Chọn cấp quyền: **Cấp 2 (`MEMBER`)** hoặc **Cấp 3 (`CHILD_GUEST`)**.
   - Các mốc thời hạn hỗ trợ: `10m` (10 phút, mặc định), `1h` (1 giờ), `1d` (1 ngày), `2d` (2 ngày), `3d` (3 ngày), `1w` / `7d` (1 tuần), `1m` / `30d` (1 tháng), `1y` / `365d` (1 năm).
3. **Sinh token HMAC dùng một lần:**
   - Máy chủ tạo token ký **HMAC-SHA256** (dạng `inv_<payload>.<chữ_ký>`) gắn vào đường dẫn `/guest?token=...` và xuất mã QR SVG. Cơ sở dữ liệu chỉ lưu giá trị băm SHA-256 (`token_hash`), không lưu token rõ.
4. **Đổi mã lấy phiên (`POST /api/guest/redeem`):**
   - Người nhận quét mã QR trên trình duyệt hoặc App Android. Hệ thống gọi `POST /api/guest/redeem`, tăng `redeem_count = 1` trong giao dịch nguyên tử và cấp cookie phiên `HttpOnly` + `session_token` có thời hạn khớp chính xác thời hạn mã mời.
5. **Chặn dùng lại & thu hồi tức thì:**
   - Nếu một thiết bị khác mở lại cùng liên kết/QR sau khi đã có người kích hoạt, trang `/guest` tự chuyển hướng về `/qr_expired?reason=used` (API trả HTTP `403`, `reason: "used"`). Riêng trình duyệt đã gắn đúng phiên của mã mời đó vẫn tiếp tục sử dụng cho tới khi hết hạn.
   - Khi Chủ nhà bấm **Thu hồi** (`POST /api/guest/invites/{invite_id}/revoke`), máy chủ đánh dấu `revoked = true` và hủy ngay lập tức mọi phiên đang gắn với mã mời đó.

> **Quy tắc bảo mật:** Không bao giờ ghi, chụp ảnh công khai hay chia sẻ giá trị mã PIN 4 số hoặc chuỗi `token` thật trong tài liệu và nhật ký.

---

## 6. Đăng Nhập 2 Lớp, OTP Gmail & Danh Sách Biến Môi Trường

### Quy trình đăng nhập & khôi phục mật khẩu

1. **Bước 1 (`POST /api/auth3/layer1_login`):** Người dùng nhập email và mật khẩu trên `/login` hoặc App Android. Tài khoản **Cấp 2** và **Cấp 3** nhận phiên ngay sau bước này.
2. **Bước 2 OTP Gmail cho Chủ nhà Cấp 1 (`POST /api/auth3/layer2_send_otp` -> `POST /api/auth3/layer2_verify_otp`):**
   - Máy chủ gửi mã **OTP 6 chữ số** về Gmail của Chủ nhà qua SMTP TLS (`smtp.gmail.com:587` hoặc SSL `465`). Giữa 2 lần gửi mã có khoảng chờ **60 giây** chống gửi lặp.
   - Sau khi xác thực OTP thành công, máy chủ cấp phiên đăng nhập (cookie `HttpOnly` hạn 24 giờ) và tự gắn cookie **thiết bị tin cậy (`trusted_device`) hiệu lực 30 ngày** để Chủ nhà không phải nhập lại OTP trên cùng trình duyệt đó trong 30 ngày.
3. **Quên mật khẩu:** Gửi OTP đặt lại qua `POST /api/auth3/forgot_password_send_otp` và đổi mật khẩu tại `POST /api/auth3/forgot_password_reset` (cùng có cooldown 60 giây).
4. **Đăng xuất (`POST /api/auth/logout`):** Thu hồi phiên ngay trên máy chủ và xóa cookie; có thể gửi `revoke_trusted_device: true` nếu muốn hủy luôn thiết bị tin cậy.

### Các biến môi trường cần biết (chỉ liệt kê tên biến)

Giá trị thật của mọi biến dưới đây chỉ nằm trong tệp `.env` cục bộ hoặc `C:\Users\LENOVO\.smarthome_server\.env.production` và **không chia sẻ cho người khác**:

| Tên biến môi trường | Mức độ | Vai trò |
| :--- | :---: | :--- |
| `GEMINI_API_KEY` | Bắt buộc *(cho Voice AI)* | Gọi Gemini Live (`gemini-3.8-live`), giọng đọc `Aoede` và nhúng tri thức RAG. |
| `SMARTHOME_SESSION_SECRET` | Khuyên dùng | Khóa bí mật ký HMAC cho phiên đăng nhập và mã mời QR khách. |
| `SMTP_USER` | Bắt buộc *(cho OTP Gmail)* | Địa chỉ tài khoản Gmail dùng để gửi thư OTP. |
| `GMAIL_APP_PASSWORD` *(hoặc `SMTP_PASSWORD`)* | Bắt buộc *(cho OTP Gmail)* | Mật khẩu ứng dụng 16 ký tự của Gmail để gửi mã OTP 6 số. |
| `SMTP_HOST`, `SMTP_PORT` | Tùy chọn | Máy chủ SMTP gửi thư (mặc định `smtp.gmail.com`, cổng `587` TLS hoặc `465` SSL). |
| `MQTT_BROKER_HOST`, `MQTT_BROKER_PORT` | Tùy chọn | Địa chỉ broker MQTT giao tiếp ESP8266 (mặc định cổng `1883`). |
| `SMARTHOME_HARDWARE_API_KEY` | Tùy chọn | Khóa xác thực header `X-Hardware-Key` cho các endpoint phần cứng ESP8266. |
| `SMARTHOME_DATA_DIR`, `SMARTHOME_SQLITE_PATH` | Tùy chọn | Chỉ định thư mục dữ liệu hoặc tệp SQLite cụ thể (dùng cho production và cổng test `8097`). |
| `SMARTHOME_LOG_DIR`, `SMARTHOME_BACKUP_DIR` | Tùy chọn | Thư mục chứa log xoay vòng và bản sao lưu SQLite. |
| `SMARTHOME_BOARD_HEARTBEAT_TIMEOUT_SEC` | Tùy chọn | Ngưỡng giây coi mạch ESP8266 mất kết nối (mặc định `30` giây). |
| `VOICE_AUTH_OWNER_EMAIL` | Tùy chọn | Email tài khoản Chủ nhà Cấp 1 mặc định. |
