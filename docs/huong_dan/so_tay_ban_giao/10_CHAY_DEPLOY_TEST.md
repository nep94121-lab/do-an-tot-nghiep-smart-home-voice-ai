# 10. Khởi Chạy, Kiểm Thử & Triển Khai An Toàn

Tài liệu này hướng dẫn cách vận hành máy chủ Smart Home Voice AI (`v3.9.0`, commit `55e2488`) trên laptop, cách dùng 3 đường dẫn truy cập chính thức, quy trình kiểm thử tự động trước khi cập nhật và quy trình triển khai an toàn không làm mất dữ liệu.

---

## 1. Vận Hành Máy Chủ Production Trên Laptop (`scripts\service\`)

Thư mục `scripts\service\` chứa đúng **4 script PowerShell** chạy hoàn toàn ẩn (headless, không bật cửa sổ terminal) phục vụ vận hành thường trú:

| Tệp script | Nhiệm vụ chính | Ghi chú kỹ thuật đã xác minh |
| :--- | :--- | :--- |
| `scripts\service\run_server_headless.ps1` | Chạy vòng lặp giữ máy chủ `uvicorn` cổng `8088` luôn sống. | Nạp `C:\Users\LENOVO\.smarthome_server\.env.production`, trỏ SQLite về `C:\Users\LENOVO\.smarthome_server\data\smarthome.db`, dùng Mutex `Local\SmartHomeServerRunner_8088` chống chạy trùng, lưu PID vào `logs\runner.pid`, xoay log khi `>= 10 MB` (giữ 5 bản), tự khởi động lại `uvicorn` sau `2 giây` nếu thoát. Tham số `-ListenHost` mặc định `127.0.0.1`; truyền `-ListenHost 0.0.0.0` khi cần cho ESP8266 trong mạng LAN kết nối. |
| `scripts\service\watchdog_headless.ps1` | Giám sát sức khỏe cổng `8088` và giữ Tailscale Funnel hoạt động. | Gọi `http://127.0.0.1:8088/api/health` (timeout `5s`), dọn runner trùng lặp, chờ tối đa `30s` nếu `python.exe` vừa mới khởi chạy `< 40s`, tự kích hoạt lại tác vụ `SmartHomeServer_Permanent` nếu lỗi, đồng thời kiểm tra `tailscale funnel status` và chạy lại `tailscale funnel --bg 8088` nếu bị mất cổng. Ghi log vào `logs\watchdog.log` (xoay khi `> 5 MB`). |
| `scripts\service\backup_daily_headless.ps1` | Sao lưu SQLite tự động hằng ngày. | Nạp `.env.production` và gọi `scripts\backup_sqlite.py` (sao lưu online bằng `sqlite3.Connection.backup()`, chạy `PRAGMA integrity_check`, giữ bản sao lưu `14 ngày`). Ghi kết quả vào `logs\backup.log`. |
| `scripts\service\install_headless_tasks.ps1` | Cài đặt 3 lịch chạy ngầm Windows Scheduled Tasks (chạy qua `conhost.exe --headless`). | Đăng ký `SmartHomeServer_Permanent` (chạy khi khởi động/đăng nhập + thêm mục dự phòng ở `HKCU\...\Run`), `SmartHomeServer_Watchdog` (lặp mỗi `2 phút`), `SmartHomeServer_DailyBackup` (chạy hằng ngày lúc `03:15`). Dùng cờ `-StartNow` để chạy ngay sau khi cài. |

### Lệnh thao tác nhanh (Khởi động, Dừng, Khởi động lại sạch)

- **Cài lịch tự chạy nền một lần duy nhất (và khởi động ngay):**
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\service\install_headless_tasks.ps1 -RepoRoot "C:\Users\LENOVO\Desktop\đồ án tốt nghiệp" -Port 8088 -StartNow
  ```
- **Chạy thủ công ở chế độ LAN cho mạch ESP8266 & điện thoại trong cùng Wi-Fi:**
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\service\run_server_headless.ps1 -RepoRoot "C:\Users\LENOVO\Desktop\đồ án tốt nghiệp" -ListenHost 0.0.0.0 -Port 8088
  ```
- **Kiểm tra trạng thái tác vụ và sức khỏe máy chủ:**
  ```powershell
  Get-ScheduledTask -TaskName "SmartHomeServer_*" | Select-Object TaskName, State
  Invoke-RestMethod http://127.0.0.1:8088/api/health
  Invoke-RestMethod http://127.0.0.1:8088/api/version
  ```
- **Dừng máy chủ production sạch sẽ (không bị tự bật lại):**
  1. Tạm vô hiệu hóa watchdog để không tự hồi sinh sau 2 phút:
     ```powershell
     Disable-ScheduledTask -TaskName "SmartHomeServer_Watchdog" -ErrorAction SilentlyContinue
     ```
  2. Dừng tiến trình runner theo `runner.pid` trước, rồi dừng tiến trình `python.exe` giữ cổng `8088`:
     ```powershell
     $pidFile = "C:\Users\LENOVO\.smarthome_server\logs\runner.pid"
     if (Test-Path $pidFile) { Stop-Process -Id (Get-Content $pidFile).Trim() -Force -ErrorAction SilentlyContinue }
     Get-NetTCPConnection -LocalPort 8088 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
     ```
- **Khởi động lại sạch sau khi cập nhật mã nguồn:**
  1. Thực hiện bước dừng ở trên.
  2. Bật lại tác vụ và khởi động `SmartHomeServer_Permanent` (hoặc chạy `run_server_headless.ps1 -ListenHost 0.0.0.0 -Port 8088` nếu đang dùng với mạch thật):
     ```powershell
     Enable-ScheduledTask -TaskName "SmartHomeServer_Watchdog" -ErrorAction SilentlyContinue
     Start-ScheduledTask -TaskName "SmartHomeServer_Permanent"
     ```
  3. Đợi vài giây và kiểm tra `GET http://127.0.0.1:8088/api/health` trả HTTP `200`.

---

## 2. Ba Đường Dẫn Truy Cập Chính Thức

Hệ thống chạy theo mô hình **Máy chủ đặt tại laptop (`:8088`) + Kênh HTTPS công khai qua Tailscale Funnel + Tên miền chuyển hướng Vercel**:

| Lớp truy cập | Đường dẫn chính thức | Cách hoạt động & lệnh kiểm tra |
| :--- | :--- | :--- |
| **1. Cục bộ (Local)** | `http://127.0.0.1:8088` | Truy cập trực tiếp trên laptop (không cần Internet). Trong mạng LAN nội bộ, mạch ESP8266 và điện thoại dùng `http://<IPv4_laptop>:8088` khi máy chủ lắng nghe `0.0.0.0`. |
| **2. Tailscale Funnel (HTTPS)** | `https://laptop-6i654f8c.tail3020d6.ts.net` | Phơi cổng `8088` ra Internet bằng HTTPS có chứng chỉ TLS hợp lệ để dùng WebSocket `/ws`, SSE `/api/events`, Micro trình duyệt và App Android từ xa. Bật nền bằng `tailscale funnel --bg 8088`, kiểm tra bằng `tailscale funnel status`. |
| **3. Vercel (Tên miền rút gọn)** | `https://do-an-tot-nghiep-smart-home-voice-a.vercel.app` | Tệp `vercel.json` cấu hình chuyển hướng vĩnh viễn (**HTTP `308 Permanent Redirect`**) toàn bộ `/` và `/:path*` sang `https://laptop-6i654f8c.tail3020d6.ts.net/`. Khi cập nhật `vercel.json` hoặc `web/public/`, chạy `vercel --prod`. |

> **Điều kiện bắt buộc:** Vì toàn bộ máy chủ FastAPI và cơ sở dữ liệu SQLite nằm trên laptop, **laptop phải đang bật, không rơi vào chế độ Sleep, có kết nối Internet và đang chạy cả cổng `8088` lẫn Tailscale Funnel** thì 2 đường dẫn từ xa mới truy cập được.

---

## 3. Quy Trình Kiểm Thử Trước Khi Hợp Nhất

> **Nguyên tắc cô lập tuyệt đối:** Không bao giờ chạy kiểm thử trình duyệt hoặc kiểm thử APK trực tiếp vào cổng production `8088` hay DB production. Mọi bài kiểm thử tích hợp phải chạy trên **cổng riêng `8097`** với **bản sao SQLite tạm** (`SMARTHOME_DATA_DIR` / `SMARTHOME_SQLITE_PATH`) và xóa sạch thư mục tạm sau khi kết thúc.

### 3.1. Kiểm thử Backend, Giọng nói & Hợp đồng phần cứng (`pytest`)

Luôn truyền `--timeout` (chống treo test) và `--basetemp` nằm ngoài kho Git:

```powershell
# Kiểm thử nhanh nhóm hợp đồng phần cứng 6 thiết bị, PCB Hub DIY v3.1, Servo, In 3D & LED/Jeb/BOM
python -m pytest -q --timeout=120 `
  tests/test_hw_contract_6devices_20261120.py `
  tests/test_pcbdirect_agyhw12.py `
  tests/test_servodoor_agyhw13.py `
  tests/test_lessplastic_agyhw14.py `
  tests/test_hw17_led_wake_bom.py

# Kiểm thử toàn bộ bộ test
python -m pytest -q --timeout=180 --basetemp="C:\Temp\pytest_sh"
```

Mốc kiểm chứng gần nhất trên commit `55e2488` (`HW17_REPORT.md`): toàn bộ 118 tệp test đạt **`2154 passed`** (`0` lỗi mới so với baseline), riêng bộ test mới `tests/test_hw17_led_wake_bom.py` đạt **`232/232 passed`**.

### 3.2. Kiểm thử Firmware & Trình mô phỏng `/wokwi`

- Kiểm tra khô toolchain, driver `CP2102`/`CH340` và biên dịch firmware (đã ghim `board_build.flash_mode = dio` cho LED trạng thái `D4` trên `SD3/GPIO10`):
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File hardware\flash_and_setup.ps1 -DryRun
  ```
- Mở `/wokwi` (tài khoản Cấp 1 hoặc Cấp 2) trên cổng test `8097` để xác minh sơ đồ 11 chân, LED trạng thái `D4` và phản hồi bật/tắt 6 thiết bị + 3 cảm biến khớp với mã nguồn `esp8266_smarthome.ino`.

### 3.3. Kiểm thử Trình duyệt như người dùng thật (Playwright Headless)

- Chạy Chromium ẩn (`headless=True`), tối đa 2 trình duyệt song song để giữ RAM `< 85%`.
- Kiểm tra đầy đủ 2 kích thước màn hình: **Desktop `1366x768`** và **Mobile `412x915`**, ở cả **chế độ Sáng (Light)** và **chế độ Tối (Dark)** trên các trang `/`, `/app`, `/automation`, `/auth`, `/logs`, `/wokwi`.
- Kiểm thử đủ luồng thật: đăng nhập, bật/tắt thiết bị, giọng nói bắt buộc từ khóa `"Jeb"` (kèm cửa sổ nối tiếp `12 giây`), gõ văn bản không cần `"Jeb"`, tạo và xác nhận lệnh tùy chỉnh.
- Tiêu chí đạt: **`0` lỗi JavaScript (`pageerror`/console)**, **`0` lỗi HTTP `>= 400`**, **`0` tràn ngang (`overflowX == 0`)**, 100% nhãn tiếng Việt.

### 3.4. Biên dịch & Kiểm thử Ứng dụng Android APK (`lightbuild` + `adb`)

```powershell
# 1. Biên dịch APK từ thư mục app/
Set-Location app
lightbuild --plain build app

# 2. Kiểm tra Emulator API 34 hoặc điện thoại Samsung S9 (Android 8.0+ / minSdk 26)
& "C:\Users\LENOVO\AppData\Local\Android\Sdk\platform-tools\adb.exe" devices -l

# 3. Chuyển tiếp cổng test cô lập 8097 (hoặc 8088 khi nối máy chủ thật qua cáp USB)
& "C:\Users\LENOVO\AppData\Local\Android\Sdk\platform-tools\adb.exe" reverse tcp:8097 tcp:8097

# 4. Cài đặt APK và theo dõi logcat đảm bảo 0 FATAL EXCEPTION / 0 ANR
& "C:\Users\LENOVO\AppData\Local\Android\Sdk\platform-tools\adb.exe" install -r <duong_dan_apk>
```

> **Lưu ý:** Tệp `.apk` biên dịch xong không commit vào Git mà lưu tại thư mục bàn giao bên ngoài (bản hiện hành là `SmartHomeVoiceAI-v1.1.apk`).

---

## 4. Quy Trình Triển Khai An Toàn (Git Worktree + `DEPLOY.lock`)

Mọi thay đổi trước khi đưa lên máy chủ production phải đi qua đúng trình tự 9 bước sau để không xung đột giữa các phiên làm việc và luôn có điểm lùi an toàn:

```mermaid
flowchart LR
    A["1. Worktree mới từ origin/master"] --> B["2. Test xanh (8097 + pytest)"]
    B --> C["3. Tạo DEPLOY.lock"]
    C --> D["4. Online backup SQLite"]
    D --> E["5. Merge --ff-only & push master"]
    E --> F["6. Prod git pull --ff-only"]
    F --> G["7. Restart :8088 (có điều kiện)"]
    G --> H["8. Verify 3 URL /api/version & /api/health"]
    H --> I["9. Xóa DEPLOY.lock"]
```

### Chi tiết từng bước

1. **Tạo Git Worktree mới:** Tách nhánh từ `origin/master` trong `C:\Users\LENOVO\datn-wt\<ten_nhanh>`. Tuyệt đối không sửa trực tiếp trong thư mục production `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`.
2. **Kiểm thử xanh hoàn toàn:** Chạy `pytest`, kiểm thử Playwright (Desktop + Mobile) và APK (nếu sửa `app/`) trên cổng cô lập `8097`. Tắt cổng `8097` và xóa thư mục tạm sau khi xong.
3. **Đặt khóa `DEPLOY.lock`:** Kiểm tra xem tệp `C:\Users\LENOVO\datn-wt\DEPLOY.lock` có đang tồn tại không. Nếu đang tồn tại thì chờ phiên triển khai khác kết thúc; nếu chưa có thì tạo tệp khóa này.
4. **Sao lưu trực tuyến SQLite Production:** Chạy `python scripts\backup_sqlite.py` để tạo bản sao lưu có dấu thời gian trong `C:\Users\LENOVO\.smarthome_server\backups\` và xác nhận `integrity_check: "ok"`.
5. **Hợp nhất Fast-Forward Only & đẩy lên remote:**
   ```powershell
   git fetch origin
   git checkout master
   git merge --ff-only <ten_nhanh>
   git push origin master
   ```
   Tuyệt đối không dùng `--force`.
6. **Cập nhật mã nguồn tại thư mục Production:** Tại `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`, chạy `git pull --ff-only`.
7. **Khởi động lại có điều kiện:**
   - Có sửa `backend/` hoặc `web/`: dừng sạch và khởi động lại máy chủ ẩn cổng `8088`.
   - Có sửa `vercel.json` hoặc `web/public/`: chạy thêm `vercel --prod`.
   - Chỉ sửa tài liệu (`docs/`, `README.md`) hoặc biên dịch `app/` (APK): **không cần** khởi động lại cổng `8088`.
8. **Xác minh cả 3 đường dẫn chính thức:** Kiểm tra `GET /api/version` và `GET /api/health` trả về HTTP `200`, đúng `version: "3.9.0"` và đúng `commit_sha` mới trên cả 3 URL:
   - `http://127.0.0.1:8088/api/version` và `/api/health`
   - `https://laptop-6i654f8c.tail3020d6.ts.net/api/version` và `/api/health`
   - `https://do-an-tot-nghiep-smart-home-voice-a.vercel.app/api/version` và `/api/health`
9. **Gỡ khóa triển khai:** Xóa tệp `C:\Users\LENOVO\datn-wt\DEPLOY.lock` ngay sau khi cả 3 URL đều xanh.
