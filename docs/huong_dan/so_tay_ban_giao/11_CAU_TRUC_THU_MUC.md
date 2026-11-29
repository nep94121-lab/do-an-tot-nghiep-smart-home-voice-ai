# 11. Cấu Trúc Thư Mục Toàn Dự Án

Tài liệu này là bản đồ chỉ đường cho toàn bộ các thư mục quan trọng trên máy tính liên quan đến dự án **Smart Home Voice AI "Jeb"** (v3.9.0, commit `55e2488`). Bạn có thể tra nhanh nơi chứa mã nguồn đang chạy, bộ bàn giao, bộ sổ tay hướng dẫn, tệp in 3D và khu vực làm việc git worktree.

---

## 1. Thư Mục Production (`C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`)

Đây là bản checkout nhánh `master` đang phục vụ máy chủ thật trên cổng `8088`. **Tuyệt đối không sửa mã trực tiếp tại đây**; chỉ cập nhật bằng `git pull --ff-only` sau khi đã kiểm thử xanh ở worktree.

### 1.1. Các thư mục mã nguồn chính (được quản lý bằng Git)

| Thư mục gốc | Thư mục / tệp con cấp 1 tiêu biểu | Vai trò |
| :--- | :--- | :--- |
| `backend\` | `api\`, `auth\`, `config\`, `data\`, `engine\`, `live\`, `models\`, `voice\`, `server.py`, `mqtt_bridge.py`, `database_sqlite.py`, `automation_engine.py` | Máy chủ FastAPI v3.9.0, SQLite WAL (25 bảng), RBAC 3 tầng, cổng giọng nói `"Jeb"` và Gemini Live |
| `web\` | `css\`, `data\`, `js\`, `mobile\`, `models\`, `public\`, `vendor\`, `index.html`, `app.js`, `house3d.js`, `wokwi.html`, `automation.html`, `auth.html`, `logs.html` | Giao diện Web 3D Digital Twin (Three.js r128), Mobile PWA (`/app`), sơ đồ đấu dây `/wokwi` |
| `app\` | `app\`, `app-core\`, `project.lightbuild.yaml`, `gradle.properties`, `AGENTS.md` | Mã nguồn ứng dụng Android gốc (Kotlin + Jetpack Compose, biên dịch bằng Lightbuild thành APK v1.1) |
| `firmware\` | `esp8266_smarthome\`, `wokwi\`, `README.md` | Firmware NodeMCU ESP8266 v2 Amica (`platformio.ini`, `flash_mode = dio`, Offline FSM A1-A4) |
| `hardware\` | `kicad\`, `in 3 d\`, `mica\`, `blender\`, `wiring_contract.py`, `component_dimensions_ssot.py`, `wire_lengths.json`, `flash_and_setup.ps1` | Nguồn chân lý phần cứng: PCB Hub DIY v3.1, 40 dây nối, vỏ in 3D 16 bàn, vỏ Mica, script nạp USB |
| `docs\` | `bao_cao\`, `huong_dan\`, `kien_truc\`, `phan_cung\`, `screenshots\`, `luu_tru\`, `HARDWARE_BUILD_GUIDE.md`, `TIER_PERMISSIONS.md` | Toàn bộ tài liệu kỹ thuật, sơ đồ kiến trúc, ảnh chụp kiểm chứng và bộ sinh báo cáo tốt nghiệp |
| `scripts\` | `service\`, `backup_sqlite.py`, `generate_wiring_docs.py`, `audit_component_dimensions.py`, `run_full_pytest.py` | Các kịch bản vận hành nền (`scripts\service\`), sao lưu SQLite, sinh tài liệu phần cứng |
| `tests\` | `e2e\`, `firmware\`, `voice_policy\`, `test_hw17_led_wake_bom.py`, `test_pcbdirect_agyhw12.py`, `conftest.py` | Bộ kiểm thử tự động `pytest` (118 tệp kiểm thử hồi quy backend, giọng nói, phần cứng) |
| Tệp gốc khác | `README.md`, `USER_GUIDE.md`, `CHANGELOG.md`, `KNOWN_ISSUES.md`, `requirements.txt`, `vercel.json`, `Dockerfile`, `docker-compose.yml` | Chỉ mục dự án, hướng dẫn người dùng, cấu hình phụ thuộc, Vercel redirect và Docker |

### 1.2. Các tệp và thư mục cục bộ không đưa lên Git (Untracked / Ignored)

Các mục sau chỉ tồn tại cục bộ trên máy tính (tuyệt đối **không mở hoặc in nội dung `.env`** và **không xóa dữ liệu giọng nói**):

| Tên mục cục bộ | Loại | Mục đích / Lưu ý an toàn |
| :--- | :--- | :--- |
| `.env`, `.env.local` | Tệp bí mật (ignored) | Chứa khóa API, mật khẩu ứng dụng Gmail và bí mật phiên. **KHÔNG mở, KHÔNG in, KHÔNG commit** |
| `voices\` (liên kết junction), `test_audio\giong_*\` | Dữ liệu âm thanh (untracked) | Kho mẫu giọng nói thật và WAV khách dùng kiểm thử (`17` tệp trong `voices\`, `13` tệp khách tách câu). **Không xóa** |
| `KiCad\`, `libraries\`, `packages\`, `arduino-cli.yaml` | Công cụ / Thư viện cục bộ | Thư viện KiCad 10.0 và gói biên dịch Arduino/ESP8266 cục bộ (`PubSubClient`, `ArduinoJson`, `DHT`) |
| `android_app\`, `simulator\`, `staging\`, `dist\` | Thư mục cũ / đóng gói tạm | Thư mục di sản hoặc gói nén phát hành (`dist\smarthome-voice-ai-release.zip`), không phải mã đang chạy |
| `.pytest_cache\`, `.vercel\`, `tmp\`, `docs\tai_lieu_tham_khao\` | Bộ đệm & tham khảo | Bộ đệm test, cấu hình Vercel cục bộ và kho mã nguồn tham khảo bên ngoài |

*(Ghi chú thêm: Cơ sở dữ liệu SQLite đang chạy thật của máy chủ production nằm ngoài thư mục repo, tại `C:\Users\LENOVO\.smarthome_server\data\smarthome.db`, kèm bản sao lưu tại `C:\Users\LENOVO\.smarthome_server\backups\` và nhật ký tại `C:\Users\LENOVO\.smarthome_server\logs\`.)*

---

## 2. Thư Mục Bàn Giao (`C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128`)

Thư mục này chứa trọn bộ **12 tệp** bàn giao chính thức cho bản phát hành **v3.9.0**:

| STT | Tên tệp | Dung lượng | Mô tả ngắn |
| :---: | :--- | :---: | :--- |
| 1 | `README.md` | `5,746 B` | Hướng dẫn tổng quan bộ bàn giao v3.9.0 và lệnh kiểm tra SHA-256 |
| 2 | `Bao_Cao_DATN_Smart_Home_Voice_AI.docx` | `4,766,034 B` | Báo cáo ĐATN phiên bản 2 mới nhất (64 trang, cập nhật v3.9.0) |
| 3 | `Bao_Cao_DATN_Smart_Home_Voice_AI.pdf` | `4,469,180 B` | Tệp PDF xuất từ bản báo cáo v2 mới nhất (đủ 4 mục lục tự động) |
| 4 | `Bao_Cao_DATN_Smart_Home_Voice_AI_v2.docx` | `4,678,180 B` | Bản sao lưu Word v2 trước đợt cập nhật LED D4 và `"Jeb"` |
| 5 | `Bao_Cao_DATN_Smart_Home_Voice_AI_v2.pdf` | `4,449,082 B` | Bản sao lưu PDF v2 trước đợt cập nhật LED D4 và `"Jeb"` |
| 6 | `Bao_Cao_DATN_Smart_Home_Voice_AI_v1.docx` | `18,270,948 B` | Bản sao lưu báo cáo Word v1 gốc |
| 7 | `Bao_Cao_DATN_Smart_Home_Voice_AI_v1.pdf` | `9,487,582 B` | Bản sao lưu báo cáo PDF v1 gốc |
| 8 | `SmartHomeVoiceAI-v1.1.apk` | `12,395,400 B` | Bộ cài ứng dụng Android **v1.1** mới nhất (đã kiểm thử, hỗ trợ `"Jeb"`) |
| 9 | `SmartHomeVoiceAI-v1.0_prev.apk` | `12,605,891 B` | Bản cài ứng dụng Android v1.0 cũ giữ dự phòng (không cài bản này) |
| 10 | `BOM_LINH_KIEN_HAN_PCB.md` | `9,695 B` | Danh mục mua 49 linh kiện hàn PCB Hub DIY v3.1 (gồm D4 và R11) |
| 11 | `LOGO_SOURCES.md` | `5,368 B` | Nguồn URL, giấy phép và SHA-256 của logo HUST và các công nghệ lõi |
| 12 | `SHA256SUMS.txt` | `1,071 B` | Bảng mã băm SHA-256 đối chiếu toàn vẹn cho 11 tệp bàn giao trên |

---

## 3. Thư Mục Sổ Tay Chủ Sở Hữu (`C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME`)

Đây là nơi tập trung toàn bộ sổ tay tiếng Việt dễ đọc cho Tuấn Anh và các AI tiếp quản sau này:

```text
C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\
├── 00_DOC_DAU_TIEN.md                        # Trang mở đầu: tóm tắt nhanh và mục lục đọc theo nhu cầu
├── MACH_HUB_DIY_v3.1\                        # Hồ sơ gia công PCB Hub DIY v3.1 (BOM, PDF 1:1, ảnh mạch - do phiên hw18 quản lý)
└── HUONG_DAN\
    ├── 01_TONG_QUAN_HE_THONG.md              # Kiến trúc đầu-cuối 8 tầng, sơ đồ luồng, 11 chân phần cứng
    ├── 02_BAO_CAO.md                         # Vị trí báo cáo ĐATN, bản đồ chương, kho ảnh và lưu ý cập nhật hình
    ├── 03_WEB.md                             # Mọi trang Web (/ , /app , /wokwi , /automation , /auth , /logs)
    ├── 04_APP_ANDROID.md                     # Các màn hình Android v1.1, cách build Lightbuild và cài lên Samsung S9
    ├── 05_GIONG_NOI.md                       # Từ khóa đánh thức "Jeb", cửa sổ 12s, lệnh tùy chỉnh và quy tắc âm thanh
    ├── 06_BACKEND_DU_LIEU.md                 # Backend cổng 8088, nhóm API, SQLite WAL, RBAC 3 cấp, QR và OTP
    ├── 07_FIRMWARE_NAP_MACH.md               # Nạp USB NodeMCU v2 Amica (DIO), 11 chân, LED D4 và chế độ ngoại tuyến
    ├── 08_MACH_PCB_3D.md                     # Mạch PCB Hub DIY v3.1, cấp nguồn J1 5V 2A, sơ đồ đầu nối J1-J15 và vỏ 3D
    ├── 09_BAT_TAT_TUNG_THIET_BI.md           # Bảng thao tác chi tiết từng thiết bị, cảm biến, tự động hóa và mất mạng
    ├── 10_CHAY_DEPLOY_TEST.md                # Khởi chạy/dừng prod, 3 URL chính thức, quy trình test và deploy an toàn
    ├── 11_CAU_TRUC_THU_MUC.md                # Bản đồ thư mục toàn bộ máy tính (tệp này)
    ├── 12_XU_LY_SU_CO.md                     # Bảng chẩn đoán và khắc phục 10 nhóm sự cố thực tế hay gặp
    └── 13_NEU_BAN_LA_AI.md                   # Luật bắt buộc dành cho mọi AI tiếp tục làm việc trên dự án
```

*(Đường dẫn tương đối từ thư mục `HUONG_DAN\` sang thư mục mạch in là `..\MACH_HUB_DIY_v3.1\`.)*

---

## 4. Tệp Báo Cáo và Bộ In 3D Đặt Riêng Ngoài Desktop (Chỉ Đọc)

- **`C:\Users\LENOVO\Desktop\Bao_Cao_DATN_Smart_Home_Voice_AI.docx`** (`4,766,034 B`): bản sao nhanh của báo cáo v2 mới nhất đặt trực tiếp trên Desktop để tiện gửi/in. Không dùng script chỉnh sửa trực tiếp tệp này.
- **`C:\Users\LENOVO\Desktop\in 3 d\`** *(chỉ đọc, không sửa đổi)*: chứa trọn bộ **16 bàn in 3D** (`PLATE01_base` đến `PLATE16_walls_mounts`, mỗi bàn có cả tệp `.3mf` nhúng sẵn cấu hình và `.stl`), thư mục con `IN_LAN_LUOT\` đánh số thứ tự in `01_PLATE01_base.3mf` đến `16_PLATE16_walls_mounts.3mf`, cùng tệp `README.md`.

---

## 5. Khu Vực Làm Việc Git Worktree (`C:\Users\LENOVO\datn-wt`)

Mọi phiên phát triển, sửa lỗi và kiểm tra đều tách ra thành các worktree và thư mục phiên độc lập bên trong `C:\Users\LENOVO\datn-wt\` để không làm ảnh hưởng máy chủ production:

| Nhóm trong `C:\Users\LENOVO\datn-wt\` | Tên thư mục tiêu biểu | Mục đích |
| :--- | :--- | :--- |
| **Worktree Git đợt hiện tại (`55e2488`)** | `doc18`, `hw17`, `hw18`, `viz18`, `uxtest18` | Các nhánh việc độc lập: viết sổ tay (`doc18`), hoàn thiện v3.9.0 (`hw17`), hồ sơ PCB `MACH_HUB_DIY_v3.1` (`hw18`), cập nhật hình báo cáo LED D4 (`viz18`), kiểm thử UX (`uxtest18`) |
| **Worktree Git các đợt trước** | `report16`, `cleanup15`, `audit`, `guest`, `voice`, `voice15` | Lưu nhánh báo cáo v2 (`388240b`), dọn tài liệu, kiểm toán và các đợt giọng nói/khách cũ |
| **Thư mục biên bản phiên Antigravity (`agy*`)** | `agyhw17_20261129`, `agydoc18_20261129`, `agyhw18_20261129`, `agyviz18_20261129`, `agyreport16_20261128`, `agyfix*`, `agyvoicefix*` (và các bản `*-plan`) | Chứa kế hoạch (`PLAN.md`), báo cáo tổng kết (`HW17_REPORT.md`), ảnh kiểm thử (`screens/`) và biên lai kiểm định (`build_receipts/`) |
| **Thư mục kiểm tra Codex (`codex_*`)** | `codex_review2_20261116` .. `codex_review6_20261117`, `codex_fix*` | Kết quả đánh giá độc lập chỉ đọc của các phiên Codex trước đó |
| **Dữ liệu kiểm chuẩn & âm thanh (KHÔNG XÓA)** | `benmark\`, `voices\`, `voice-bench\`, `p6otp-data-bak\`, `_hwpcb_ref_photos_backup\` | Bộ chuẩn đánh giá AI (`benmark`), kho WAV giọng nói (`17` tệp), ảnh tham chiếu PCB và bản sao lưu dữ liệu |
| **Hạ tầng điều phối & webhook** | `agy_webhook\`, `pstack_src\`, `_shared\`, `_reports_archive\`, `RULES_FIX_REVIEW.md`, `admin_relay.py`, `startrelay.ps1` | Script gọi thông báo hoàn tất/quyết định (`call_gemini.ps1`), kỹ năng pstack và quy tắc vận hành chung |
