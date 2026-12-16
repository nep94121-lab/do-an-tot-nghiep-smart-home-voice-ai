# Hướng Dẫn Vận Hành, Kiểm Thử & Triển Khai (`VAN_HANH_VA_TRIEN_KHAI.md`)

Tài liệu này hướng dẫn đầy đủ quy trình vận hành máy chủ cục bộ cổng `8088` trên máy **`DESKTOP-IAVBGCD`** (user **`Dell`**), mở truy cập HTTPS công khai duy nhất qua **Tailscale Funnel**, sao lưu/phục hồi cơ sở dữ liệu SQLite WAL, khóa triển khai an toàn (`DEPLOY.lock`), và chạy kiểm thử tự động (`pytest`, Playwright headless, Android APK).

> **Nguyên tắc bảo mật:** Không bao giờ đưa tệp `.env`, `.env.production`, mật khẩu Wi-Fi, `GEMINI_API_KEY`, `GMAIL_APP_PASSWORD`, `SMARTHOME_SESSION_SECRET`, hay bất kỳ khóa bí mật nào vào Git hoặc tài liệu. Các mục dưới đây **chỉ liệt kê tên biến môi trường**.

> **Kênh công khai duy nhất:** `https://desktop-iavbgcd.tail3020d6.ts.net`. Chuyển hướng qua **Vercel KHÔNG còn được sử dụng nữa** (tệp [`vercel.json`](../../vercel.json) được giữ nguyên trong repo để không phá vỡ bài kiểm thử hồi quy, không chạy bất kỳ lệnh `vercel` nào).

---

## 1. Cấu Hình Biến Môi Trường (`.env`)

Tạo tệp `.env` tại thư mục gốc dự án (hoặc sử dụng tệp runtime `C:\Users\Dell\.smarthome_server\.env.production` ngoài Git). Chỉ điền các biến phù hợp với môi trường vận hành:

| Tên biến môi trường | Bắt buộc | Vai trò |
| :--- | :---: | :--- |
| `GEMINI_API_KEY` | Có *(cho Voice AI)* | Khóa API gọi Gemini Live (`gemini-3.8-live`) và STT dự phòng |
| `SMARTHOME_SESSION_SECRET` | Khuyên dùng | Khóa bí mật ký phiên đăng nhập cookie/token trên môi trường thật |
| `SMTP_USER`, `GMAIL_APP_PASSWORD` | Tùy chọn | Gửi mã OTP 6 chữ số đăng nhập 2 lớp và khôi phục mật khẩu qua Gmail |
| `SMTP_HOST`, `SMTP_PORT` | Tùy chọn | Máy chủ SMTP gửi thư (mặc định Gmail TLS) |
| `MQTT_BROKER_HOST`, `MQTT_BROKER_PORT` | Tùy chọn | Địa chỉ broker MQTT kết nối ESP8266 (mặc định cổng `1883`) |
| `SMARTHOME_HARDWARE_API_KEY` | Tùy chọn | Khóa xác thực header `X-Hardware-Key` cho endpoint phần cứng ESP8266 |
| `SMARTHOME_DATA_DIR`, `SMARTHOME_SQLITE_PATH` | Tùy chọn | Chỉ định thư mục dữ liệu / đường dẫn tệp SQLite (dùng cho cả production `C:\Users\Dell\.smarthome_server\data\smarthome.db` và cổng test `8097` cô lập) |
| `SMARTHOME_BOARD_HEARTBEAT_TIMEOUT_SEC` | Tùy chọn | Ngưỡng thời gian (giây) coi mạch ESP8266 là mất kết nối (mặc định `30`) |
| `VOICE_AUTH_OWNER_EMAIL` | Tùy chọn | Email tài khoản Chủ nhà Cấp 1 mặc định |

---

## 2. Khởi Động Máy Chủ Cục Bộ & Truy Cập Mạng

### 2.1. Chạy máy chủ Production cổng `8088` (`DESKTOP-IAVBGCD`)
Trên máy chủ `DESKTOP-IAVBGCD`, dịch vụ production chạy tự động ở chế độ ẩn qua Windows Scheduled Task **`SmartHomeServer_Permanent`** (gọi `scripts/service/run_server_headless.ps1 -RepoRoot "C:\Users\Dell\datn-ws" -Port 8088`), kèm **`SmartHomeServer_Watchdog`** và **`SmartHomeServer_DailyBackup`**.

Nếu cần chạy thủ công trong môi trường dev/test cô lập:
- **Chỉ trên máy cục bộ (`localhost`):**
  ```powershell
  C:\ProgramData\miniconda3\python.exe -X utf8 -m uvicorn backend.server:app --host 127.0.0.1 --port 8088
  ```
- **Cho phép mạch ESP8266 và điện thoại trong cùng mạng LAN kết nối trực tiếp:**
  ```powershell
  C:\ProgramData\miniconda3\python.exe -X utf8 -m uvicorn backend.server:app --host 0.0.0.0 --port 8088
  ```
- **Kiểm tra sức khỏe sau khi khởi động:**
  - `GET http://127.0.0.1:8088/api/health` $\rightarrow$ HTTP `200`
  - `GET http://127.0.0.1:8088/api/version` $\rightarrow$ trả về JSON `version: "3.9.0"`, `single_voice: "Aoede"`

### 2.2. Chạy bằng Docker Compose (Tùy chọn)
```powershell
docker compose up --build -d
docker compose logs -f smarthome-voice-ai
```
Container dùng ảnh nền `python:3.11-slim`, tự gắn volume `./backend/data:/app/backend/data` và chạy `HEALTHCHECK` mỗi 30 giây tới `/api/state`. (Trên `DESKTOP-IAVBGCD` đã cài `Docker 29.10.1`.)

### 2.3. Công khai HTTPS DUY NHẤT bằng Tailscale Funnel
Hệ thống vận hành theo mô hình **Máy chủ tại chỗ (`DESKTOP-IAVBGCD` :8088) + Kênh HTTPS công khai duy nhất qua Tailscale Funnel**:
1. **Tailscale Funnel (`1.106.4`):** Chuyển tiếp HTTPS từ `https://desktop-iavbgcd.tail3020d6.ts.net` về `http://127.0.0.1:8088`, phục vụ đầy đủ WebSocket `/ws`, `SSE` `/api/events` và SQLite WAL cục bộ (`C:\Users\Dell\.smarthome_server\data\smarthome.db`):
   ```powershell
   tailscale funnel --bg 8088
   tailscale funnel status
   ```
2. **Không còn sử dụng Vercel Redirect:** Link public duy nhất hiện nay là **`https://desktop-iavbgcd.tail3020d6.ts.net`**. Chuyển hướng qua Vercel (`vercel.json` / `*.vercel.app`) **không còn được sử dụng nữa** (giữ nguyên `vercel.json` trong repo, không chạy `vercel --prod`).
3. **Xác minh 2 lớp sau triển khai:**
   - Local: `http://127.0.0.1:8088/api/version` và `/api/health`
   - Public Tailscale Funnel (duy nhất): `https://desktop-iavbgcd.tail3020d6.ts.net/api/version` và `/api/health`

---

## 3. Sao Lưu & Phục Hồi Cơ Sở Dữ Liệu SQLite WAL

Do cơ sở dữ liệu chạy ở chế độ `WAL` (`smarthome.db`, `smarthome.db-wal`, `smarthome.db-shm` tại `C:\Users\Dell\.smarthome_server\data\`), **không nên** chỉ sao chép thô một tệp `.db` khi có giao dịch đang ghi mà hãy dùng API `sqlite3.Connection.backup()` (đảm bảo toàn vẹn giao dịch ngay cả khi server đang chạy):

### Sao lưu an toàn (Online Backup)
```powershell
C:\ProgramData\miniconda3\python.exe "C:\Users\Dell\datn-ws\scripts\backup_sqlite.py"
```
Hoặc tạo bản sao lưu nhanh trong worktree test:
```powershell
C:\ProgramData\miniconda3\python.exe -X utf8 -c "import sqlite3; src=sqlite3.connect(r'backend/data/smarthome.db'); dst=sqlite3.connect(r'backend/data/smarthome_backup.db'); src.backup(dst); dst.close(); src.close(); print('BACKUP_OK')"
```

### Phục hồi từ bản sao lưu
1. Tạm dừng Scheduled Task `SmartHomeServer_Watchdog` và dừng máy chủ `uvicorn` đang chạy trên cổng `8088`.
2. Đổi tên (lưu dự phòng) bộ tệp hiện tại `smarthome.db`, `smarthome.db-wal`, `smarthome.db-shm` trong `C:\Users\Dell\.smarthome_server\data\`.
3. Chép bản sao lưu sạch về `C:\Users\Dell\.smarthome_server\data\smarthome.db`.
4. Khởi động lại `SmartHomeServer_Permanent` + `SmartHomeServer_Watchdog` và kiểm tra `/api/health` + `/api/version`.

---

## 4. Quy Trình Triển Khai An Toàn Với Khóa `DEPLOY.lock`

Khi hợp nhất nhánh vào `master` và cập nhật máy chủ production `C:\Users\Dell\datn-ws`, bắt buộc tuân thủ trình tự sau để tránh xung đột giữa các phiên làm việc song song:

1. **Tạo khóa triển khai:** Kiểm tra và tạo tệp `C:\Users\Dell\datn-wt\DEPLOY.lock` (nếu khóa đang tồn tại thì chờ tiến trình khác hoàn tất, không ghi đè).
2. **Sao lưu DB Production:** Chạy `C:\ProgramData\miniconda3\python.exe "C:\Users\Dell\datn-ws\scripts\backup_sqlite.py"` và xác minh `PRAGMA integrity_check == ok`.
3. **Hợp nhất & Push bằng `gh` (Fast-Forward Only):**
   - Trong worktree (`C:\Users\Dell\datn-wt\<ten_nhanh>`), chạy `git fetch origin`, đảm bảo đã vượt qua `pytest -n auto` và `scripts/check_secrets.py`.
   - Chuyển sang `master`, chạy `git merge --ff-only <branch>` và đẩy lên GitHub qua phiên đã xác thực `gh` (`nep94121-lab`) bằng `git push origin master` (tuyệt đối không `--force`).
4. **Cập nhật thư mục Production (`C:\Users\Dell\datn-ws`):** Chạy `git -C C:\Users\Dell\datn-ws pull --ff-only`. *(Không sửa file trực tiếp và không chạy `pytest` trong `C:\Users\Dell\datn-ws`.)*
5. **Khởi động lại có điều kiện:**
   - Nếu có thay đổi mã `backend/` hoặc `web/`: khởi động lại `SmartHomeServer_Permanent` cổng `8088` (lưu ý tạm tắt `SmartHomeServer_Watchdog` trong lúc restart). *(Không triển khai Vercel.)*
   - Nếu chỉ cập nhật tài liệu (`docs/`, `README.md`) hoặc biên dịch `app/` (APK): không cần restart cổng `8088`, vẫn gọi kiểm tra `/api/version` và `/api/health`.
6. **Gỡ khóa:** Xóa `C:\Users\Dell\datn-wt\DEPLOY.lock` ngay sau khi xác minh xanh trên cả `http://127.0.0.1:8088` và `https://desktop-iavbgcd.tail3020d6.ts.net`.

---

## 5. Quy Trình Kiểm Thử Tự Động Toàn Diện

> **Quy tắc cô lập:** Luôn chạy `pytest` trong thư mục **worktree** (`C:\Users\Dell\datn-wt\<ten_worktree>`), **tuyệt đối không chạy `pytest` trong checkout production `C:\Users\Dell\datn-ws`** (vì `pytest` ghi dữ liệu test vào `backend/data/`). Mọi kiểm thử trình duyệt/APK nhắm môi trường riêng dùng cổng `8097` và DB tạm.

### 5.1. Kiểm thử Backend, Voice & Phần cứng (`pytest` + `pytest-xdist`)
Dùng `C:\ProgramData\miniconda3\python.exe`, gắn `-n auto` (tận dụng đa luồng CPU) và `--timeout` (`pytest-timeout 2.4.0`):

```powershell
# Kiểm thử nhanh nhóm hợp đồng phần cứng PCB-Direct, Servo & In 3D (trong worktree)
C:\ProgramData\miniconda3\python.exe -m pytest -n auto -q --timeout=120 `
  tests/test_hw_contract_6devices_20261120.py `
  tests/test_pcbdirect_agyhw12.py `
  tests/test_servodoor_agyhw13.py `
  tests/test_lessplastic_agyhw14.py

# Kiểm thử đầy đủ toàn bộ bộ test (trong worktree, chỉ định thư mục tạm ngoài repo)
C:\ProgramData\miniconda3\python.exe -m pytest -n auto -q --timeout=180 --basetemp="C:\Temp\pytest_sh"
```

### 5.2. Kiểm thử Giao diện Web Headless (`Playwright 1.66.0`)
- Chạy Chromium ở chế độ ẩn (`headless=True`), tối đa 2 trình duyệt đồng thời, giữ RAM hệ thống dưới `85%`.
- Kiểm tra đủ 2 kích thước màn hình (`1366×768` desktop và `390×844` / `412×915` mobile cảm ứng), 2 chế độ Sáng/Tối trên các tuyến `/`, `/automation`, `/auth`, `/logs`, `/wokwi`, `/app`, `/huong-dan-lap`.
- Tiêu chí đạt: `0` lỗi console, `0` lỗi HTTP `>= 400`, `0` tràn ngang, 100% nhãn tiếng Việt.

### 5.3. Biên dịch & Kiểm thử Ứng dụng Android APK (`lightbuild` + `adb`)
- Trên `DESKTOP-IAVBGCD`, **ADB (`1.0.41`, Platform-Tools `37.0.4-17106620`)** nằm tại:
  `C:\Program Files\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe` (có sẵn trong `PATH`).
  *(Đường dẫn cũ `C:\Users\LENOVO\AppData\Local\Android\Sdk\platform-tools\adb.exe` không còn tồn tại; công cụ `lightbuild` hiện chưa cài đặt trên `DESKTOP-IAVBGCD`, các file APK đã build sẵn nằm tại `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\07_APK\`.)*
```powershell
# 1. Biên dịch APK từ thư mục app/ (khi đã cài lightbuild CLI)
Set-Location app
lightbuild --plain build app

# 2. Kiểm tra thiết bị Android (yêu cầu Android 8.0+ / minSdk 26)
adb devices -l

# 3. Chuyển tiếp cổng test 8097 từ máy chủ cục bộ vào điện thoại/emulator
adb reverse tcp:8097 tcp:8097

# 4. Cài đặt APK và theo dõi logcat đảm bảo 0 crash / 0 ANR
adb install -r <duong_dan_apk>
```

> **Lưu ý về tệp APK:** Tệp `.apk` biên dịch ra **không commit lên Git** mà được lưu trữ/bàn giao ngoài kho mã nguồn (`C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\07_APK\`), giữ cho kho Git luôn gọn nhẹ.

---

## 6. Tài Liệu Liên Quan

- [Hướng dẫn nạp firmware USB & cài đặt Wi-Fi runtime (`CAI_DAT_WIFI_VA_NAP_USB.md`)](CAI_DAT_WIFI_VA_NAP_USB.md)
- [Kiến trúc hệ thống chi tiết (`KIEN_TRUC_HE_THONG.md`)](../kien_truc/KIEN_TRUC_HE_THONG.md)
- [Công nghệ & phiên bản phần mềm (`CONG_NGHE_VA_PHIEN_BAN.md`)](../kien_truc/CONG_NGHE_VA_PHIEN_BAN.md)
- [Bản đồ thư mục toàn máy & repo (`README_BAN_DO_THU_MUC.md`)](../../README_BAN_DO_THU_MUC.md)
- [Hướng dẫn sử dụng cuối (`USER_GUIDE.md`)](../../USER_GUIDE.md)
