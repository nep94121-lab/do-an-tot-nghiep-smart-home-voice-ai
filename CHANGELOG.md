# Nhật Ký Phát Hành (`CHANGELOG.md`)

Tài liệu ghi nhận toàn bộ các mốc tích hợp, bản sửa lỗi và tái cấu trúc của **Smart Home Voice AI**.

---

## `v3.9.1` (`nojeb`) — 2026-11-30

Gỡ bỏ hoàn toàn yêu cầu gọi từ khóa đánh thức `"Jeb"` ở mọi tầng (Web desktop/mobile/guest, Android, Backend, Gemini Live, prompt, tài liệu và kiểm thử), sửa triệt để nguyên nhân AI không nghe/không trả lời (cổng chặn wake word im lặng, race condition bộ đệm Live, giới hạn cắt cứng 2 giây trên Mobile Web, timeout 0,65s khi tổng hợp Aoede HTTP và stream im lặng nền), chuyển sang hội thoại giọng nói nhiều lượt trực tiếp kèm chống dội âm.

---

## `v3.9.0` (`agyhw17`) — 2026-11-29

Bổ sung đèn LED trạng thái kết nối chuyên biệt (`D4` đỏ 5 mm + `R11 220 Ω` trên `SD3/GPIO10`), gỡ bỏ bíp ngắt kết nối `D8` và nháy kép `D0`, chuẩn hóa danh sách linh kiện hàn PCB (`49` linh kiện hàn / `53` footprints), chuẩn hóa kiến trúc giọng nói chỉ chạy trên Web/App khi trực tuyến, làm rõ giới hạn ngoại tuyến không có nhận dạng giọng nói phần cứng và phát hành ứng dụng Android `v1.1`.

### 1. Phần Cứng PCB Hub DIY v3.1, LED Trạng Thái & BOM Linh Kiện Hàn
- **LED trạng thái kết nối (`D4` + `R11 220 Ω` trên `U1.4 SD3/GPIO10`, Active-HIGH, flash `DIO`):** Sáng liên tục khi khởi động, mất Wi-Fi, chạy SoftAP hoặc mất kết nối máy chủ; tắt chỉ khi Wi-Fi và máy chủ đều kết nối ổn định (`computeStatusLedOn()` trong `offline_fsm.h`).
- **Thay đổi PCB tối thiểu:** **PCB có đổi: CÓ, tối thiểu: +1 LED +1 điện trở, không đổi kích thước (`100 × 80 × 1.6 mm`), lỗ M3 (`90 × 70 mm`), đường nguồn hay bộ in 3D** (`49` linh kiện hàn + `4` lỗ M3 = `53` footprints, `0 ERC / 0 DRC`, bổ sung mục hướng dẫn câu 2 dây cho mạch bản cũ trong `DIY_GUIDE.md`).
- **BOM & Danh sách mua linh kiện hàn (`bom.csv`, `BOM_DIY_SHOPPING.md`):** Đánh dấu `[MỚI]` cho `D4` và `R11`, chỉ liệt kê linh kiện hàn lên PCB (kèm số lượng/PCB, số lượng khuyên mua + dự phòng và bảng tổng hợp), tách riêng phụ lục 14 module cắm ngoài.
- **Gỡ tín hiệu làm phiền & âm thanh phần cứng tự động:** Gỡ bỏ hoàn toàn 2 tiếng bíp ngắt kết nối trên `D8`, nháy kép & `enroll_blink` trên `D0`, `smarthome/cmd/chime` và `playSpeakerFeedbackTone()`. `speaker_amp (D7)` chỉ là công tắc thủ công (không bao giờ tự bật cho voice/TTS); `KY-037 (D5)` chỉ là cảm biến vỗ tay/tiếng động lớn.

### 2. Giọng Nói Web/App Trực Tiếp & Trung Thực Ngoại Tuyến
- **Giọng nói Web/App không cần từ gọi (cập nhật ở `v3.9.1`):** Đã gỡ bỏ hoàn toàn cổng chặn bắt buộc gọi từ khóa đánh thức; micro Web/App nghe trực tiếp mọi câu nói tiếng Việt (tự lược bỏ tiền tố `"Jeb"` nếu người dùng quen miệng gọi), không gửi khi im lặng và giữ nguyên chống vọng tiếng loa AI.
- **Giao diện Web & Android `v1.1` (`versionCode=2`):** Chuyển sang gợi ý nói trực tiếp không cần từ gọi trên desktop, mobile và app Android; cập nhật sơ đồ `/wokwi` bổ sung chân `SD3/GPIO10`.
- **Ngoại tuyến trung thực (R4):** Gỡ mọi tuyên bố nhận dạng giọng nói ngoại tuyến trên ESP8266; đổi nhãn `"offline_voice"` $\rightarrow$ `"offline_local"`, giữ nguyên 5 năng lực ngoại tuyến an toàn.

---

## `v3.8.0` (`agyhw12`–`agyhw14` · `agyclean15`) — 2026-11-28

Hoàn thiện đồng bộ phần cứng PCB-Direct (không breadboard), cơ cấu cửa Servo SG90 đồng trục, bộ vỏ in 3D nhẹ hóa 16 bàn (`660.64 g` PLA) và tái cấu trúc toàn diện bộ tài liệu tiếng Việt + hướng dẫn nạp USB & cài Wi-Fi runtime thống nhất.

### 1. Phần Cứng PCB-Direct, Cơ Cấu Servo SG90 & In 3D Giảm Nhựa (`agyhw12`–`agyhw14`)
- **PCB Hub DIY v3 (`agyhw12`):** Tích hợp trực tiếp tụ `C8 (100 nF)` và `C9 (100 µF 16V)` cùng toàn bộ `C1–C7`, `D1–D2 (1N4007)` lên mạch 1 lớp `100 × 80 × 1.6 mm` (`51 footprints`, `0 ERC / 0 DRC`), loại bỏ hoàn toàn breadboard trắng; tối ưu 40/40 dây nối `<= 30 cm` (`3.84 – 27.48 cm`); chuẩn hóa SSOT kích thước **NodeMCU ESP8266 v2 Amica** (`48.26 × 25.40 mm`).
- **Cửa Servo SG90 đồng trục & Gắn kết 14 Module (`agyhw13`):** Bổ sung cơ cấu truyền động trực tiếp đồng tâm không vít/keo (`P07`, `SUP11`, `SUP10`, `SUP10B`, cữ chặn `-2°/+92°`, hệ số dự trữ mô-men `14.56×`), gắn đủ 14 module vật lý + 2 bo lõi lên Web 3D Digital Twin & `/wokwi`.
- **Bộ In 3D v2 nhẹ hóa (`agyhw14`):** Nhúng sẵn cấu hình cắt lớp PrusaSlicer `2.9.7` vào mọi `.3mf` (`9% Gyroid`, `2/3` thành, `0% support`), bỏ đồ trang trí, làm mỏng vùng lòng `2.2 mm` kèm `288` ô tổ ong an toàn — giảm từ `1044.86 g` (`17` bàn) xuống **`660.64 g` PLA (`16` bàn, `-36.77%`)**, `0` va chạm BRep.

### 2. Tái Cấu Trúc Tài Liệu Tiếng Việt & Hướng Dẫn USB/Wi-Fi Thống Nhất (`agyclean15`)
- Thống nhất hướng dẫn nạp firmware USB + cấu hình Wi-Fi runtime (LittleFS `/wifi_config.json`, không lưu mật khẩu vào mã nguồn) tại [`docs/huong_dan/CAI_DAT_WIFI_VA_NAP_USB.md`](docs/huong_dan/CAI_DAT_WIFI_VA_NAP_USB.md) và đồng bộ với [`firmware/README.md`](firmware/README.md) cùng [`docs/phan_cung/HUONG_DAN_NAP_FIRMWARE_USB.md`](docs/phan_cung/HUONG_DAN_NAP_FIRMWARE_USB.md).
- Bổ sung bộ tài liệu chuyên sâu tiếng Việt: [`docs/kien_truc/KIEN_TRUC_HE_THONG.md`](docs/kien_truc/KIEN_TRUC_HE_THONG.md) (kèm sơ đồ Mermaid), [`docs/kien_truc/CONG_NGHE_VA_PHIEN_BAN.md`](docs/kien_truc/CONG_NGHE_VA_PHIEN_BAN.md) (phiên bản đo thực tế), [`docs/huong_dan/VAN_HANH_VA_TRIEN_KHAI.md`](docs/huong_dan/VAN_HANH_VA_TRIEN_KHAI.md) và [`docs/phan_cung/TONG_QUAN_PHAN_CUNG_VA_IN_3D.md`](docs/phan_cung/TONG_QUAN_PHAN_CUNG_VA_IN_3D.md) (ánh xạ 14 module $\rightarrow$ 6 thiết bị + 3 cảm biến).
- Gỡ bỏ `PROJECT.md` lỗi thời giai đoạn Phase 7; chuyển các tài liệu khảo sát giai đoạn đầu (`docs/tai_lieu_tham_khao/*`, `SESSION_RBAC_20261112.md`, tài liệu `simulator/` cũ) vào [`docs/luu_tru/`](docs/luu_tru/README.md); cập nhật [`docs/TIER_PERMISSIONS.md`](docs/TIER_PERMISSIONS.md), [`docs/kien_truc/REPO_MAP.md`](docs/kien_truc/REPO_MAP.md), [`README.md`](README.md), [`USER_GUIDE.md`](USER_GUIDE.md), [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md) và [`KE_HOACH_DO_AN_TOT_NGHIEP.md`](KE_HOACH_DO_AN_TOT_NGHIEP.md).

---

## `v1.0` — 2026-11-23

Phiên bản phát hành hoàn chỉnh đầu tiên của trợ lý nhà thông minh giọng nói tiếng Việt theo hợp đồng phần cứng khóa cứng **6 thiết bị + 3 cảm biến**.

### 1. Các Nhánh & Mốc Phát Triển Đã Tích Hợp
- **`master` (`d46c1dd`):** Nền tảng máy chủ thường trú FastAPI + SQLite 3NF WAL, đồng bộ `SSE`/`WebSocket` `< 1s`, phân quyền phiên 3 tầng, Web 3D Digital Twin, ứng dụng Android Compose và bộ thiết kế PCB/Mica.
- **`wokwifix-20261122` (`27b3383`):** Đồng bộ tuyệt đối trình mô phỏng `/wokwi`, `firmware/wokwi/diagram.json` và `docs/phan_cung/WIRING_TABLE.md` với mạch PCB Hub DIY `100 × 80 mm` (10 chân NodeMCU ESP8266, 40 dây nối).
- **`autotool-20261122` (`7247444`):** Chuẩn hóa bộ đăng ký công cụ AI thống nhất (`backend/ai_tool_registry.py`), bộ máy luật tổ hợp `AND`/`OR` đa cảm biến (`backend/automation_engine.py`, `backend/compound_nlu.py`), lịch lặp theo thứ trong tuần và giao diện Tự động hóa trực tiếp (`/automation`).
- **`voicefix8-20261122` (`2604041`):** Gỡ bỏ hardcode benchmark, tái thiết kế bộ NLU/ASR tiếng Việt tổng quát (bảo toàn 0 hành động giả trên tập đối kháng) và củng cố phân quyền giọng nói Cấp 1 (tích hợp cùng `autotool-20261122` tại `07b6e94`, hợp nhất nhánh phát hành tại `565ad1d`).

### 2. Hợp Đồng Phần Cứng Khóa Cứng (`6 Thiết bị + 3 Cảm biến`)
- Khóa cứng 6 thiết bị chấp hành: `main_door` (`D1`), `living_room_light` (`D0`), `bedroom_light` (`D4` Active-LOW), `garden_pump` (`D6`), `alarm_siren` (`D8` qua NPN `Q1 S8050`), `speaker_amp` (`D7` + PWM `D3`).
- Khóa cứng 3 cảm biến: `DHT11` (`D2`), độ ẩm đất `LM393/YL-69` (`A0`), cảm biến âm thanh `KY-037/038` (`D5`).
- Loại bỏ hoàn toàn thiết bị cũ không còn trong phạm vi phần cứng (`fan`, `ac`, `IR` / `VS1838B`) trên Backend, Web, Android, Firmware và Tài liệu; lưu trữ an toàn `ir_devices_db.json` và 4 tệp TTS cũ của Android sang kho lưu trữ ngoài repo.

### 3. Bản Vá Lỗi Nghiêm Trọng & Hoàn Thiện (`Phase 3` — `5e74f0d`, `7efb4d5`)
- **Backend, Voice & Web (`5e74f0d`):**
  - `CRIT-01`: Giải quyết triệt để deadlock trên `/api/health` khi khởi động lạnh (~89s) do khóa `_WARM_LOCK` lúc nạp trước mô hình STT cục bộ (`backend/voice/vietnamese_stt.py`).
  - `CRIT-02`: Sửa lỗi tài khoản Cấp 2 đăng ký qua link mời mất `user_id` và `link_permission` (HTTP 403) sau khi hết TTL bộ đệm phiên (`backend/api/routes_auth.py`, `backend/auth/session_store.py`).
  - `CRIT-03`: Xử lý tổng quát cụm động từ dừng/nghỉ (`nghỉ|ngừng|dừng|thôi` + động từ hoạt động, ví dụ *"cho cái bơm vườn nghỉ chạy đi em"*) ưu tiên sang `turn_off` trước khi khớp động từ bật (`backend/voice/vietnamese_policy.py`).
  - `CRIT-04`: Chặn lỗi nhận diện nhầm `echo_suppressed` ngay sau phản hồi từ chối `"Xin lỗi..."` (`backend/live/echo_and_speech_guard.py`).
  - `TRIV-01`..`TRIV-06`: Bổ sung endpoint `GET /api/timers`, chuẩn hóa lỗi HTTP 404/405 100% tiếng Việt, dọn trạng thái luật giữa các kịch bản kiểm thử giọng nói, bảo vệ truy vấn trạng thái thiết bị và hoàn thiện ẩn/hiện RBAC trên giao diện Web (`/logs`, `/automation`, `/wokwi`, khung mã mời QR).
- **Ứng dụng Android gốc (`7efb4d5`):**
  - `CRIT-05`: Đồng bộ chuẩn 6 thiết bị (gỡ bỏ điều hòa/quạt trần, bổ sung `speaker_amp`, lưu trữ 4 tệp mp3 TTS cũ).
  - `CRIT-06`: Bắt buộc cổng đăng nhập khi khởi động lạnh (không hiển thị sẵn trạng thái Chủ nhà giả định) và lọc thiết bị theo đúng phân quyền Cấp 1/2/3.
  - `CRIT-07`: Kết nối máy quét mã QR thực tế với `POST /api/guest/redeem`.
  - `CRIT-08`: Gỡ bỏ giao diện đăng ký giọng nói 3 bước cũ vốn gọi endpoint đã bị loại bỏ (`HTTP 410`).
  - `CRIT-09` & `TRIV-07`: Chuyển sang xử lý lỗi mạng fail-closed (không báo thành công giả khi phản hồi `null`), loại bỏ hardcode `actor_id`, gọi `POST /api/auth/logout` khi đăng xuất, hỗ trợ dự phòng `127.0.0.1:8088` và bổ sung thẻ cảm biến độ ẩm DHT11 + âm thanh KY-037.

### 4. Dọn Dẹp, Lưu Trữ & Tái Cấu Trúc Kho Mã Nguồn (`Phase 4` — `1dc8a3b`)
- Di chuyển toàn bộ 126 tệp báo cáo lịch sử, ảnh chụp cũ, mockup và dữ liệu IR không còn dùng ra kho lưu trữ ngoài repo (kèm bản kê SHA-256 đầy đủ).
- Tái cấu trúc thư mục gốc gọn gàng, rõ tầng:
  - `simulator/` -> `backend/` (gộp proxy Vercel từ `api/index.py` -> `backend/vercel_proxy.py`)
  - `simulator/static/` + `mobile_app/` + `public/` -> `web/` (`web/mobile/`, `web/public/`, bảo toàn nguyên vẹn `web/models/smarthome_villa.glb` 4,060,888 bytes)
  - `android_app/` -> `app/` (gỡ bỏ nhánh dư thừa `"đèn và quạt"` trong `MainScreen.kt`)
  - `firmware_esp8266/` -> `firmware/`
  - `hardware/freecad/mica/` -> `hardware/mica/`
  - Khởi tạo thư mục sạch `docs/screenshots/` và bổ sung `data-max-tier="2"` cho liên kết `/wokwi` trên `web/auth.html`.
- Bảo toàn 100% mã băm SHA-256 cho toàn bộ `48/48` tệp âm thanh `.wav` chuẩn.

### 5. Bộ Tài Liệu Phát Hành `v1.0` (`Phase 5`)
- Hoàn thiện và kiểm chứng liên kết 5 tài liệu phát hành: [`README.md`](README.md), [`USER_GUIDE.md`](USER_GUIDE.md), [`docs/HARDWARE_BUILD_GUIDE.md`](docs/HARDWARE_BUILD_GUIDE.md), [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md) và [`CHANGELOG.md`](CHANGELOG.md).
