# Bản đồ Thư mục Đồ án Tốt nghiệp Smart Home Voice AI

Tài liệu này là bản đồ chỉ đường chính thức trên máy mới **`DESKTOP-IAVBGCD`** (user **`Dell`**) và repo GitHub cho dự án **Smart Home Voice AI** (bản `3.9.0`, mô hình chính thức **Demo 2**, mạch **PCB Hub DIY v3.1**, APK `v1.1`).
Checkout production đặt tại `C:\Users\Dell\datn-ws` (nhánh `master`); toàn bộ tài sản bàn giao phần cứng/báo cáo/APK từ máy cũ đã được gom trong `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\`.

> **Kênh công khai duy nhất:** `https://desktop-iavbgcd.tail3020d6.ts.net` (HTTPS qua Tailscale Funnel trỏ về `http://127.0.0.1:8088`). Chuyển hướng qua **Vercel KHÔNG còn được sử dụng nữa** (giữ nguyên tệp `vercel.json` trong repo, không sửa/xóa và không chạy lệnh `vercel`).

---

## 1. Tra nhanh các tệp và đường dẫn quan trọng nhất (`DESKTOP-IAVBGCD`, user `Dell`)

| Bạn cần tìm gì | Đường dẫn chính xác trên máy / URL | Ghi chú |
| :--- | :--- | :--- |
| **File in 3D Demo 2 (7 bàn + ảnh 7 bàn)** | `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\FILE_IN_3D_DEMO2\` (`7` tệp `.3mf`, `HUONG_DAN_IN_3D.docx`, `ANH_7_BAN_IN\`) | Đế phẳng `280 x 217 mm`, `499.15 g` PLA, `0%` support |
| **Bộ kit lắp đặt Demo 2 trọn bộ** | `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\03_PHAN_CUNG_PCB\BO_LAP_DAT_DEMO2_20261201\` | `105` tệp: BOM, STL/STEP + 7 `.3mf`, mạch in nhiệt v3.1, sách v7 |
| **Báo cáo ĐATN bản mới nhất (khớp Demo 2)** | `C:\Users\Dell\datn-ws\docs\bao_cao\Bao_Cao_DATN_Smart_Home_Voice_AI.{docx,pdf}` | Bản sao lưu trữ trong `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\02_BAO_CAO\docs_bao_cao\` *(thư mục cũ `Desktop\BAN_GIAO_DATN_20261128` không còn trên máy mới)* |
| **App Android APK** | `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\07_APK\` (`SmartHomeVoiceAI-app-sync-20261209-debug.apk`, `SmartHomeVoiceAI-debug-20261104.apk`) | Mã nguồn Android chuẩn nằm ở `app/` trong repo |
| **Mạch phần cứng PCB Hub DIY v3.1** | `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\03_PHAN_CUNG_PCB\MACH_HUB_DIY_v3.1\` | `100 x 80 x 1.6 mm`, 1 lớp `B.Cu`, `53` footprints (`49` linh kiện hàn + LED trạng thái `D4/R11` trên `SD3/GPIO10`), `0 ERC / 0 DRC` |
| **Sách hướng dẫn lắp mô hình 3D v7** | `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\05_HUONG_DAN_LAP_3D\HUONG_DAN_LAP_MO_HINH_3D_v7\` | `56` trang A4 ngang (`44` bước LEGO, Bảng tra mã `01..34`) |
| **Tài liệu hướng dẫn web tĩnh cũ (bản sao)** | `C:\Users\Dell\huong-dan-lap-public\` *(và bản sao `06_WEB_HUONG_DAN_VERCEL\huong-dan-lap-public\`)* | Hiện phục vụ chính thức trên server cổng `8088` và Tailscale Funnel tại `/huong-dan-lap` |
| **Web Production cục bộ** | `http://127.0.0.1:8088/` (`/app`, `/wokwi`, `/automation`, `/auth`, `/logs`, `/huong-dan-lap`, `/api/version`) | Chạy nền qua Scheduled Task `SmartHomeServer_Permanent` |
| **Web Công khai DUY NHẤT (Tailscale Funnel)** | `https://desktop-iavbgcd.tail3020d6.ts.net/` (`/app`, `/huong-dan-lap`, `/api/version`, `/ws`) | HTTPS công khai trỏ cổng `8088`; **không còn dùng redirect qua Vercel** |
| **Repo GitHub** | `https://github.com/nep94121-lab/do-an-tot-nghiep-smart-home-voice-ai` | Nhánh chính `master`; push bằng `gh` (`nep94121-lab`) |
| **Checkout Prod (chỉ đọc, không sửa tay)** | `C:\Users\Dell\datn-ws` | Nhánh `master`; chỉ nhận `git pull --ff-only` khi deploy; **không chạy `pytest` ở đây** |
| **Khu làm việc Worktree & Test** | `C:\Users\Dell\datn-wt\` | Tạo worktree mới từ `origin/master`; chạy `C:\ProgramData\miniconda3\python.exe -m pytest -n auto` |
| **Dữ liệu & Asset ngoài Git (KHÔNG DI CHUYỂN)** | `C:\Users\Dell\.smarthome_server\` (`data\smarthome.db`, `backups\`, `logs\`, `manual_v6\`, `manual_v7\`, `.env.production`) | `server.py` và các scheduled task đọc trực tiếp đường dẫn này |

---

## 2. Cấu trúc thư mục trên máy `DESKTOP-IAVBGCD` (`C:\Users\Dell\`)

### 2.1. Gói bàn giao trên Desktop (`C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\`)

| Thư mục / Tệp trong `GOI_BAN_GIAO_DO_AN_20261214\` | Chứa gì |
| :--- | :--- |
| `BAN_GIAO_DO_AN_20261214.md` | Tài liệu tổng hợp bàn giao từ đợt chuyển máy `2026-12-14` |
| `01_TAI_LIEU_GOC\` | Bản sao tài liệu gốc khi đóng gói (`REPO_GOC\`, `DO_AN_SMART_HOME\`) |
| `02_BAO_CAO\` | Bản sao `docs_bao_cao\` (DOCX/PDF, script sinh báo cáo, ảnh `assets\`) |
| `03_PHAN_CUNG_PCB\` | `MACH_HUB_DIY_v3.1\`, `BO_LAP_DAT_DEMO2_20261201\`, `repo_docs_phan_cung\`, `repo_hardware_kicad\` |
| `04_IN_3D\` | `FILE_IN_3D_DEMO2\`, `DEMO_NHA_GON_2_20261201\`, `DEMO_NHA_NHO_20261201\`, `in 3 d\` |
| `05_HUONG_DAN_LAP_3D\` | Sách hướng dẫn lắp mô hình 3D (`HUONG_DAN_LAP_MO_HINH_3D`, `_v5`, `_v6`, `_v7`) |
| `06_WEB_HUONG_DAN_VERCEL\` | Bản sao tĩnh `huong-dan-lap-public\` (lưu trữ tham khảo) |
| `07_APK\` | `SmartHomeVoiceAI-app-sync-20261209-debug.apk`, `SmartHomeVoiceAI-debug-20261104.apk` |
| `08_MAU_GIONG_CHUA_COMMIT\` | Bản sao lưu mẫu âm thanh chưa commit tại thời điểm bàn giao |
| `09_GIT_BUNDLE\` | `do-an-tot-nghiep-smart-home-voice-ai_all.bundle` |

**Các thư mục ĐATN & hạ tầng hiện có ngoài gói trên máy mới:**
- `C:\Users\Dell\datn-ws` (checkout prod nhánh `master` — chỉ đọc)
- `C:\Users\Dell\datn-wt\` (khu làm việc git worktree, chứa `voices\`, `benmark\`, `agy_webhook\`, `_shared\`)
- `C:\Users\Dell\.smarthome_server\` (runtime DB, backups, logs, `manual_v6`, `manual_v7`, `.env.production`)
- `C:\Users\Dell\Desktop\CHUYEN_NHA_20261214\` (hồ sơ chuyển máy ngày `2026-12-14`)
- `C:\Users\Dell\huong-dan-lap-public\` (bản web hướng dẫn lắp tĩnh cục bộ)
- `C:\ProgramData\miniconda3\python.exe` (Python `3.14.10` dùng cho server và kiểm thử)

**Các đường dẫn từ máy `LENOVO` cũ KHÔNG còn tồn tại trên `DESKTOP-IAVBGCD`:**
- `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp` *(nay là `C:\Users\Dell\datn-ws`)*
- `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME`, `C:\Users\LENOVO\Desktop\FILE_IN_3D_DEMO2`, `C:\Users\LENOVO\Desktop\in 3 d`, `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128`, `C:\Users\LENOVO\Desktop\datn-backup-20261104`, `C:\Users\LENOVO\Desktop\voices`, `C:\Users\LENOVO\datn-wt\_LUU_TRU`, `C:\Users\LENOVO\bots`, `C:\Users\LENOVO\Desktop\BA- svđ- trống đồng`, `C:\Users\LENOVO\Desktop\test 4 agron`, và `docs\tai_lieu_tham_khao\` *(không còn tồn tại trên máy mới; các tài sản phần cứng/3D/báo cáo/APK nằm trong `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\`)*.

---

## 3. Cấu trúc thư mục Repo GitHub (`do-an-tot-nghiep-smart-home-voice-ai`)

| Thư mục / Tệp ở gốc repo | Vai trò |
| :--- | :--- |
| `backend/` | Máy chủ FastAPI `v3.9.0` (`server.py`), SQLite WAL, MQTT, SSE/WS, RBAC 3 tầng, Gemini Live Voice AI (`Aoede`) |
| `web/` | Giao diện Web 3D Digital Twin Demo 2 (`index.html`, `house3d.js`), Mobile PWA (`/app`), `/wokwi`, `/automation`, `/auth`, `/logs`, `/huong-dan-lap` v7 |
| `app/` | Ứng dụng Android gốc Kotlin + Jetpack Compose (`v1.1`, cấu hình Lightbuild) |
| `firmware/` | Firmware NodeMCU ESP8266 v2 Amica (`esp8266_smarthome/`, `platformio.ini`, `flash_mode = dio`, SoftAP ngoại tuyến) |
| `hardware/` | Nguồn chân lý phần cứng: `wiring_contract.py` (40 dây Demo 2 `4.00..25.26 cm`), `component_dimensions_ssot.py`, `kicad/` (PCB v3.1), `in 3 d/` (CAD/scripts), `mica/`, `blender/`, `flash_and_setup.ps1` |
| `docs/` | Tài liệu kỹ thuật: `bao_cao/`, `huong_dan/`, `kien_truc/`, `phan_cung/`, `screenshots/`, `luu_tru/`, `HARDWARE_BUILD_GUIDE.md`, `TIER_PERMISSIONS.md` |
| `scripts/` | Script vận hành nền (`service/`), sao lưu SQLite (`backup_sqlite.py`), sinh tài nguyên web manual v6/v7, kiểm tra bí mật (`check_secrets.py`) |
| `tests/` | Bộ kiểm thử tự động `pytest` (hồi quy Backend, RBAC, Voice, PCB/In 3D, Web manual v6/v7) |
| `test_audio/` | Bộ mẫu âm thanh tiếng Việt kiểm thử giọng nói (`giong_tuan_anh_tach_cau/`, `giong_khach_nguoi_la_tach_cau/`, `role_commands/`) |
| `README.md`, `README_BAN_DO_THU_MUC.md`, `GEMINI.md`, `AGENTS.md`, `USER_GUIDE.md`, `CHANGELOG.md`, `KNOWN_ISSUES.md` | Chỉ mục dự án, bản đồ toàn máy, chỉ dẫn AI và tài liệu người dùng |

---

## 4. Nhánh Git và Khu vực `C:\Users\Dell\datn-wt\`

| Mục | Đường dẫn / Ref | Trạng thái & ghi chú |
| :--- | :--- | :--- |
| Worktree đang có trên máy mới | `C:\Users\Dell\datn-wt\wt-test-bugs` (`fix-test-bugs-20261215`), `C:\Users\Dell\datn-wt\wt-voice-reply` (`voice-reply-fast`) | Giữ nguyên theo trạng thái công việc |
| Hạ tầng & bảo vệ (KHÔNG DỜI) | `C:\Users\Dell\datn-wt\voices\`, `C:\Users\Dell\datn-wt\benmark\`, `C:\Users\Dell\datn-wt\agy_webhook\`, `C:\Users\Dell\datn-wt\_shared\` | Giữ nguyên vị trí |
| Thư mục chạy test / vận hành | `C:\Users\Dell\datn-wt\<ten_run_dir>` | Lưu log, ảnh chụp và báo cáo kiểm thử |
| Nhánh remote giữ nguyên | `origin/qrfix-20261110`, `origin/feat-doc-guide-20261129`, `origin/feat-hw-folder-20261129`, `origin/fix7-20261119`, `origin/p8-audit`, `origin/p8-ui-fix` | Không merge/xóa khi chưa có chỉ định |

---

## 5. Quy trình Push, Deploy Production `8088` và Quy tắc Bảo vệ

### 5.1. Push GitHub (tuyệt đối không force-push)
1. Luôn làm việc trên git worktree mới tạo từ `origin/master` trong `C:\Users\Dell\datn-wt\`.
2. Chạy `C:\ProgramData\miniconda3\python.exe -m pytest -n auto --timeout=180` trong worktree (tuyệt đối không chạy trong `C:\Users\Dell\datn-ws`) và `C:\ProgramData\miniconda3\python.exe scripts/check_secrets.py` đạt 0 bí mật.
3. Gộp `git merge --ff-only` vào `master` và đẩy lên `origin` bằng `gh` (đã đăng nhập tài khoản `nep94121-lab`) + `git push origin master` (không dùng `--force`).

### 5.2. Deploy lên Production `127.0.0.1:8088`
1. Tạo khóa `C:\Users\Dell\datn-wt\DEPLOY.lock`.
2. Sao lưu SQLite prod: `C:\ProgramData\miniconda3\python.exe "C:\Users\Dell\datn-ws\scripts\backup_sqlite.py"` và xác minh `PRAGMA integrity_check == ok`.
3. Tại `C:\Users\Dell\datn-ws`: chạy `git pull --ff-only`.
4. Khởi động lại dịch vụ `SmartHomeServer_Permanent` (`uvicorn backend.server:app` cổng `8088` qua `scripts\service\run_server_headless.ps1`).
5. Gỡ `DEPLOY.lock` và kiểm tra HTTP 200 trên cả `http://127.0.0.1:8088` lẫn link public duy nhất `https://desktop-iavbgcd.tail3020d6.ts.net`: `/api/version` (khớp commit mới), `/api/health`, `/`, `/app`, `/huong-dan-lap`. *(Không deploy Vercel.)*

### 5.3. Quy tắc bảo vệ bắt buộc
- Không sửa tay checkout prod `C:\Users\Dell\datn-ws`; không chạy `pytest` trong `C:\Users\Dell\datn-ws`; không `git push --force`.
- Không sửa hoặc xóa dữ liệu DB prod (`C:\Users\Dell\.smarthome_server\data\smarthome.db`), không bấm `"Xóa nhật ký"`.
- Không mở, in hay commit `.env*`, `.vercel`, `webhook.json`, mật khẩu, API key, mã PIN hay token.
- Không sửa hoặc xóa WAV khách (`C:\Users\Dell\datn-wt\voices`, `C:\Users\Dell\datn-ws\voices`, `test_audio\giong_*`), `C:\Users\Dell\datn-wt\benmark`, `C:\Users\Dell\.gemini`.
- Không merge hoặc xóa nhánh `qrfix-20261110` và mọi nhánh chưa merge (`feat-doc-guide-20261129`, `feat-hw-folder-20261129`, `fix7-20261119`, `p8-audit`, `p8-ui-fix`).
