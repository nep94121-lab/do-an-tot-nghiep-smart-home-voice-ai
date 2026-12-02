# Bản đồ Thư mục Đồ án Tốt nghiệp Smart Home Voice AI

Tài liệu này là bản đồ chỉ đường chính thức trên máy LENOVO và repo GitHub cho dự án **Smart Home Voice AI** (bản `3.9.0`, mô hình chính thức **Demo 2**, mạch **PCB Hub DIY v3.1**, APK `v1.1`).
Đường dẫn project `'đồ án tốt nghiệp'` trong Antigravity trỏ trực tiếp tới checkout prod `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp` (tệp cấu hình `C:\Users\LENOVO\.gemini\config\projects\dd87b36b-0827-44f5-88a7-0cfccf292a75.json`). Bộ 3 tệp `README_BAN_DO_THU_MUC.md`, `GEMINI.md`, `AGENTS.md` được đặt đồng bộ ở cả gốc repo này và tại `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\`.

---

## 1. Tra nhanh các tệp và đường dẫn quan trọng nhất

| Bạn cần tìm gì | Đường dẫn chính xác trên máy / URL | Ghi chú |
| :--- | :--- | :--- |
| **File in 3D Demo 2 (7 bàn + ảnh 7 bàn)** | `C:\Users\LENOVO\Desktop\FILE_IN_3D_DEMO2\` (`7` tệp `.3mf`, `HUONG_DAN_IN_3D.docx`, `ANH_7_BAN_IN\`) | Đế phẳng `280 x 217 mm`, `499.15 g` PLA, `0%` support |
| **Bộ kit lắp đặt Demo 2 trọn bộ** | `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\BO_LAP_DAT_DEMO2_20261201\` | `105` tệp (`84.57 MB`): BOM, 34 STL/STEP + 7 `.3mf`, mạch in nhiệt v3.1, sách v7 |
| **Báo cáo ĐATN bản mới nhất (v7)** | `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\Bao_Cao_DATN_Smart_Home_Voice_AI_v7.{docx,pdf}` | `65` trang chuẩn HUST, khớp số liệu Demo 2 (`SHA256SUMS_v7.txt`) |
| **App Android APK mới nhất (`v1.1`)** | `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\SmartHomeVoiceAI-v1.1.apk` | Đã kiểm chứng trên Samsung Galaxy S9 |
| **Mạch phần cứng PCB Hub DIY v3.1** | `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\MACH_HUB_DIY_v3.1\` | `100 x 80 x 1.6 mm`, 1 lớp `B.Cu`, `53` footprints (`49` linh kiện hàn + LED trạng thái `D4/R11` trên `SD3/GPIO10`), `0 ERC / 0 DRC` |
| **Sách hướng dẫn lắp mô hình 3D v7** | `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v7\` | `56` trang A4 ngang (`44` bước LEGO, Bảng tra mã `01..34`) |
| **13 sổ tay hệ thống chi tiết** | `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN\` và `00_DOC_DAU_TIEN.md` | Toàn cảnh Web, App, Backend, Firmware, PCB, sự cố |
| **Web Production cục bộ** | `http://127.0.0.1:8088/` (`/app`, `/wokwi`, `/automation`, `/auth`, `/logs`, `/huong-dan-lap`, `/api/version`) | Chạy nền qua Scheduled Task `SmartHomeServer_Permanent` |
| **Web Công khai Tailscale Funnel** | `https://laptop-6i654f8c.tail3020d6.ts.net/` (`/app`, `/huong-dan-lap`, `/api/version`) | HTTPS công khai trỏ cổng `8088` |
| **Repo GitHub** | `https://github.com/nep94121-lab/do-an-tot-nghiep-smart-home-voice-ai` | Nhánh chính `master` |
| **Checkout Prod (không sửa tay)** | `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp` | Nhánh `master`; chỉ nhận `git pull --ff-only` khi deploy |
| **Khu làm việc Worktree & Kho rundir** | `C:\Users\LENOVO\datn-wt\` và `C:\Users\LENOVO\datn-wt\_LUU_TRU\` | Worktree đang giữ, kho nén `rundirs_zip\`, bản đọc nhanh `rundirs_reports\` |
| **Dữ liệu & Asset ngoài Git (KHÔNG DI CHUYỂN)** | `C:\Users\LENOVO\.smarthome_server\` (`data\smarthome.db`, `backups\`, `logs\`, `manual_v6\`, `manual_v7\`, `.env.production`) | `server.py` và các tác vụ nền đọc trực tiếp đường dẫn này |

---

## 2. Cấu trúc thư mục trên máy LENOVO (`C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\`)

Các thư mục bảo vệ và đang bị mã nguồn/kiểm thử tham chiếu được giữ nguyên vị trí vật lý; các thư mục đánh số `01..07` chứa lối tắt `.lnk`/`.url` trỏ thẳng tới đúng nơi, còn `99_LUU_TRU` chứa tệp lẻ và tệp trùng lặp MD5 đã gom an toàn.

| Thư mục trong `DO_AN_SMART_HOME\` | Chứa gì |
| :--- | :--- |
| `01_CODE_REPO\` | Lối tắt tới checkout prod `Desktop\đồ án tốt nghiệp`, `C:\Users\LENOVO\datn-wt`, `C:\Users\LENOVO\.smarthome_server` và repo GitHub |
| `02_PHAN_CUNG_PCB\` | Lối tắt tới `MACH_HUB_DIY_v3.1\` và `BOM_LINH_KIEN_HAN_PCB_v7.md` |
| `03_IN_3D\` | Lối tắt tới `Desktop\FILE_IN_3D_DEMO2`, `BO_LAP_DAT_DEMO2_20261201`, `DEMO_NHA_GON_2_20261201`, `DEMO_NHA_NHO_20261201`, `Desktop\in 3 d` |
| `04_BAO_CAO_BAN_GIAO\` | Lối tắt tới `Desktop\BAN_GIAO_DATN_20261128`, Báo cáo v7 DOCX/PDF, APK `v1.1` và `viet-bao-cao-theo-bai-mau.md` |
| `05_HUONG_DAN\` | Lối tắt tới `HUONG_DAN_LAP_MO_HINH_3D_v7`, `HUONG_DAN\` (13 sổ tay) và `00_DOC_DAU_TIEN.md` |
| `06_DEMO\` | Lối tắt mở nhanh Web `127.0.0.1:8088`, `/app`, `/huong-dan-lap`, Funnel HTTPS và các tệp `.bat` Demo trên Desktop |
| `07_ANH_KIEM_THU\` | Lối tắt tới `ANH_7_BAN_IN`, `agyclean26_20261202` và kho báo cáo các vòng cũ `datn-wt\_LUU_TRU\rundirs_reports` |
| `99_LUU_TRU\` | `trung_lap\` (tệp trùng MD5 kèm `MD5_DUPLICATES.csv`) và `desktop_cu\` (tệp tham khảo lẻ từ Desktop như `House_Plan_Real.{dwg,jpg}`) |
| Các thư mục gốc giữ nguyên chỗ | `00_DOC_DAU_TIEN.md`, `BO_LAP_DAT_DEMO2_20261201\`, `DEMO_NHA_GON_2_20261201\`, `DEMO_NHA_NHO_20261201\`, `HUONG_DAN\`, `HUONG_DAN_LAP_MO_HINH_3D` (`v4`, `_v5`, `_v6`, `_v7`), `MACH_HUB_DIY_v3.1\` |

**Các thư mục ĐATN giữ nguyên vị trí ngoài `DO_AN_SMART_HOME\`:**
- `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp` (checkout prod + gốc project Antigravity)
- `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128` (21 tệp bàn giao chốt SHA-256)
- `C:\Users\LENOVO\Desktop\FILE_IN_3D_DEMO2` (7 tệp `.3mf` Demo 2 + `ANH_7_BAN_IN` + `HUONG_DAN_IN_3D.docx`)
- `C:\Users\LENOVO\Desktop\in 3 d` (bộ in 3D cũ 16 bàn, chỉ đọc)
- `C:\Users\LENOVO\Desktop\datn-backup-20261104` (bản backup repo 04/11 giữ nguyên tại chỗ vì chứa `.env` và `.vercel` cục bộ)
- `C:\Users\LENOVO\Desktop\voices` (NTFS junction trỏ về `C:\Users\LENOVO\datn-wt\voices`)
- `C:\Users\LENOVO\.smarthome_server` (runtime DB, backups, logs, `manual_v6`, `manual_v7`, `.env.production`)

---

## 3. Cấu trúc thư mục Repo GitHub (`do-an-tot-nghiep-smart-home-voice-ai`)

| Thư mục / Tệp ở gốc repo | Vai trò |
| :--- | :--- |
| `backend/` | Máy chủ FastAPI `v3.9.0` (`server.py`), SQLite WAL 25 bảng, MQTT, SSE/WS, RBAC 3 tầng, Gemini Live Voice AI (`Aoede`) |
| `web/` | Giao diện Web 3D Digital Twin Demo 2 (`index.html`, `house3d.js`), Mobile PWA (`/app`), `/wokwi`, `/automation`, `/auth`, `/logs`, `/huong-dan-lap` v7 |
| `app/` | Ứng dụng Android gốc Kotlin + Jetpack Compose (`v1.1`, biên dịch bằng Lightbuild) |
| `firmware/` | Firmware NodeMCU ESP8266 v2 Amica (`esp8266_smarthome/`, `platformio.ini`, `flash_mode = dio`, SoftAP ngoại tuyến) |
| `hardware/` | Nguồn chân lý phần cứng: `wiring_contract.py` (40 dây Demo 2 `4.00..25.26 cm`), `component_dimensions_ssot.py`, `kicad/` (PCB v3.1), `in 3 d/` (CAD/scripts), `mica/`, `blender/`, `flash_and_setup.ps1` |
| `docs/` | Tài liệu kỹ thuật: `bao_cao/`, `huong_dan/`, `kien_truc/`, `phan_cung/`, `screenshots/`, `luu_tru/`, `HARDWARE_BUILD_GUIDE.md`, `TIER_PERMISSIONS.md` |
| `scripts/` | Script vận hành nền (`service/`), sao lưu SQLite (`backup_sqlite.py`), sinh tài nguyên web manual v6/v7, kiểm tra bí mật (`check_secrets.py`) |
| `tests/` | Bộ kiểm thử tự động `pytest` (hồi quy Backend, RBAC, Voice, PCB/In 3D, Web manual v6/v7) |
| `test_audio/` | Bộ mẫu âm thanh tiếng Việt kiểm thử giọng nói |
| `README.md`, `README_BAN_DO_THU_MUC.md`, `GEMINI.md`, `AGENTS.md`, `USER_GUIDE.md`, `CHANGELOG.md`, `KNOWN_ISSUES.md` | Chỉ mục dự án, bản đồ toàn máy, chỉ dẫn AI và tài liệu người dùng |

---

## 4. Worktree còn lại và Khu vực `C:\Users\LENOVO\datn-wt\`

| Nhóm trong `datn-wt\` | Đường dẫn | Trạng thái |
| :--- | :--- | :--- |
| Worktree chưa merge (giữ) | `doc18` (`d96a47b`), `hw18` (`7e7145e`), `audit` (`99f1884`, dirty) | Giữ nguyên |
| Worktree giữ theo danh sách khóa | `viz18` (`408858a`), `viz19` (`96b4681`) | Giữ nguyên (đã nằm trong `master` qua `5d9b93f`) |
| Worktree có thay đổi chưa commit (giữ) | `guest` (`p7-guest`), `voice` (`p7-voice`, nguồn remote `voicewt`), `manualweb30`, `codex_review2_20261116\src` | Giữ nguyên (không dùng `--force`) |
| Worktree vòng CLEAN26 | `clean26` (`feat-clean-structure-20261202`) | Vòng dọn dẹp 2026-12-02 |
| Kho lưu trữ rundir cũ | `_LUU_TRU\rundirs_reports\` (đọc nhanh `REPORT*.md`/`PLAN.md`/`lead_view*.zip`), `_LUU_TRU\rundirs_zip\` (nén lossless `testzip=OK`), `_LUU_TRU\empty_dirs\` | Hoàn tác bằng `UNDO_MOVES.ps1` |
| Hạ tầng & bảo vệ (KHÔNG DỜI) | `agy_webhook\` (`call_gemini.ps1`, `agy_watchdog.ps1`), `agy_login\`, `notify_agy_done.ps1`, `benmark\`, `voices\` (đích junction + hardcode `stt_pipeline.py`), `voice-bench\`, `p6otp-data-bak\`, `_hwpcb_ref_photos_backup\`, `pstack_src\`, `_reports_archive\` | Giữ nguyên chỗ |

---

## 5. Quy trình Push, Deploy Production `8088` và Quy tắc Bảo vệ

### 5.1. Push GitHub (tuyệt đối không force-push)
1. Luôn làm việc trên git worktree mới tạo từ `origin/master` trong `C:\Users\LENOVO\datn-wt\`.
2. Chạy `pytest` có `--timeout` và `python scripts/check_secrets.py` đạt 0 bí mật.
3. Gộp `git merge --ff-only` vào `master` và đẩy lên `origin` bằng tác vụ tương tác `schtasks /IT` (không dùng `--force`).

### 5.2. Deploy lên Production `127.0.0.1:8088`
1. Tạo khóa `C:\Users\LENOVO\datn-wt\DEPLOY.lock`.
2. Sao lưu SQLite prod: `python "C:\Users\LENOVO\Desktop\đồ án tốt nghiệp\scripts\backup_sqlite.py"` và xác minh `PRAGMA integrity_check == ok`.
3. Tại `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`: chạy `git pull --ff-only`.
4. Khởi động lại dịch vụ `SmartHomeServer_Permanent` (`uvicorn backend.server:app` cổng `8088`).
5. Gỡ `DEPLOY.lock` và kiểm tra HTTP 200 trên cả `http://127.0.0.1:8088` lẫn `https://laptop-6i654f8c.tail3020d6.ts.net`: `/api/version` (khớp commit mới), `/api/health`, `/`, `/app`, `/huong-dan-lap`.

### 5.3. Quy tắc bảo vệ bắt buộc
- Không sửa tay checkout prod `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`; không `git push --force`.
- Không sửa hoặc xóa dữ liệu DB prod (`C:\Users\LENOVO\.smarthome_server\data\smarthome.db`), không bấm `"Xóa nhật ký"`.
- Không mở, in hay commit `.env*`, `.vercel`, `webhook.json`, mật khẩu, API key, mã PIN hay token.
- Không sửa hoặc xóa WAV khách (`datn-wt\voices`, `Desktop\voices`, `prod\voices`, `test_audio\giong_*`), `datn-wt\benmark`, `Desktop\in 3 d`, `C:\Users\LENOVO\bots`, `Desktop\BA- svđ- trống đồng`, `Desktop\test 4 agron`, Windows Credential Manager, `C:\Users\LENOVO\.gemini`, các thư mục `agyhome*`.
- Không merge hoặc xóa nhánh `qrfix-20261110` và mọi nhánh chưa merge (`hw18`, `doc18`, `fix7-20261119`, `p8-audit`, `p8-ui-fix`).
