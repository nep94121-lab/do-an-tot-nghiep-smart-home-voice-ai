# Sổ tay dự án Smart Home Voice AI "Jeb" (Đọc đầu tiên)

## 1. Dự án này là gì?
**Smart Home Voice AI "Jeb"** (phiên bản phần mềm **`3.9.0`**, commit **`55e2488`**, Android APK **`v1.1`**, mạch **`Hub DIY v3.1`**) là hệ thống nhà thông minh điều khiển bằng giọng nói tiếng Việt (giọng đọc duy nhất `Aoede` trên `gemini-3.8-live`), Web 3D Digital Twin (`/`), Mobile Web (`/app`) và ứng dụng Android gốc.
Toàn bộ phần cứng chạy trên **NodeMCU ESP8266 v2 Amica** cắm trực tiếp lên bo mạch 1 lớp **PCB Hub DIY v3.1** (`100 x 80 mm`, 53 footprints = 49 linh kiện hàn + 4 lỗ M3, không dùng breadboard), điều khiển đúng **6 thiết bị chấp hành** (cửa chính SG90, đèn phòng khách, đèn phòng ngủ, bơm tưới cây, còi báo động, công tắc nguồn loa PAM8403), đọc **3 cảm biến** (DHT11, độ ẩm đất LM393+YL-69, âm thanh KY-037) và có **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** báo mất kết nối.
Không có quạt, điều hòa hay hồng ngoại IR; giọng nói trực tuyến chỉ thu/phát qua micro và loa của Web/App (không có nhận diện giọng nói trên ESP8266).
Sổ tay này dành cho chủ dự án (Tuấn Anh) hoặc bất kỳ AI nào đọc thư mục này đều nắm đủ mọi phần của hệ thống.

## 2. Thư mục `DO_AN_SMART_HOME` chứa gì?

| Mục trong `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\` | Nội dung |
| :--- | :--- |
| [`00_DOC_DAU_TIEN.md`](00_DOC_DAU_TIEN.md) | Trang mở đầu và chỉ mục toàn dự án (tệp bạn đang đọc). |
| `HUONG_DAN\` | 13 sổ tay chi tiết từ `01` đến `13`, bao phủ toàn bộ kiến trúc, báo cáo, web, app, giọng nói, backend, firmware, PCB/3D, thiết bị, triển khai, thư mục, sự cố và quy tắc cho AI. |
| `MACH_HUB_DIY_v3.1\` | Hồ sơ mạch phần cứng hoàn chỉnh (BOM, ảnh, tệp in ủi mạch 1:1) do phiên phần cứng quản lý riêng. Chỉ mở để tra cứu, không tự tạo hay sửa từ phiên tài liệu. |

## 3. Câu hỏi → mở file nào?

| STT | Bạn đang cần làm gì / hỏi gì? | Mở tệp này |
| :-: | :--- | :--- |
| 1 | Xem toàn cảnh hệ thống (App, Web, Backend, MQTT, ESP8266, PCB, nhà 3D, giọng nói Jeb) | [`01_TONG_QUAN_HE_THONG.md`](01_TONG_QUAN_HE_THONG.md) |
| 2 | Tìm tệp Báo cáo tốt nghiệp, bản đồ chương/hình, cách dựng lại và cập nhật ảnh | [`02_BAO_CAO.md`](02_BAO_CAO.md) |
| 3 | Xem mọi trang Web (`/`, `/app`, `/wokwi`, `/automation`, `/auth`, `/logs`, `/guest`) và từng nút bấm | [`03_WEB.md`](03_WEB.md) |
| 4 | Dùng App Android (`v1.1`), từng màn hình/tab, cách build Lightbuild và cài lên Samsung S9 | [`04_APP_ANDROID.md`](04_APP_ANDROID.md) |
| 5 | Gọi từ đánh thức `"Jeb"`, biến thể được nhận, gõ chữ so với nói, cửa sổ `12 giây`, lệnh tùy chỉnh | [`05_GIONG_NOI.md`](05_GIONG_NOI.md) |
| 6 | Bật/tắt Backend cổng `8088`, xem `/api/version`, vị trí SQLite WAL, danh sách dữ liệu cấm xóa | [`06_BACKEND_DU_LIEU.md`](06_BACKEND_DU_LIEU.md) |
| 7 | Phân quyền Cấp 1/2/3 (RBAC), luồng tạo và thu hồi mã QR mời khách, đăng nhập OTP Gmail | [`06_BACKEND_DU_LIEU.md`](06_BACKEND_DU_LIEU.md) |
| 8 | Nạp firmware ESP8266 (`flash_and_setup.ps1`), nhập Wi-Fi 2.4 GHz lúc chạy, chế độ mất mạng SoftAP | [`07_FIRMWARE_NAP_MACH.md`](07_FIRMWARE_NAP_MACH.md) |
| 9 | Phân biệt **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** với **chân NodeMCU D4 (GPIO2, J5, đèn phòng ngủ)** | [`07_FIRMWARE_NAP_MACH.md`](07_FIRMWARE_NAP_MACH.md) |
| 10 | Xem mạch PCB **Hub DIY v3.1**, bảng 11 chân, 15 đầu cắm `J1..J15`, màu dây, hồ sơ in 3D / Mica | [`08_MACH_PCB_3D.md`](08_MACH_PCB_3D.md) |
| 11 | Giải đáp: cắm sạc dự phòng vào cổng Micro-USB của ESP8266 có chạy được cả nhà không? | [`08_MACH_PCB_3D.md`](08_MACH_PCB_3D.md) |
| 12 | Tra nhanh cách bật/tắt từng thiết bị, hỏi cảm biến, hẹn giờ/lịch/luật và thao tác khi mất mạng | [`09_BAT_TAT_TUNG_THIET_BI.md`](09_BAT_TAT_TUNG_THIET_BI.md) |
| 13 | Xem 3 URL truy cập (Local `127.0.0.1:8088`, Tailscale, Vercel), cách kiểm thử và quy trình triển khai | [`10_CHAY_DEPLOY_TEST.md`](10_CHAY_DEPLOY_TEST.md) |
| 14 | Tra bản đồ thư mục trên máy (`đồ án tốt nghiệp`, `BAN_GIAO_DATN_20261128`, `in 3 d`, `datn-wt`) | [`11_CAU_TRUC_THU_MUC.md`](11_CAU_TRUC_THU_MUC.md) |
| 15 | Xử lý sự cố (LED D4 đỏ sáng, hub ngoại tuyến, quên `"Jeb"`, servo giật, app lỗi, OTP không tới) | [`12_XU_LY_SU_CO.md`](12_XU_LY_SU_CO.md) |
| 16 | Quy tắc bắt buộc cho AI mới tiếp quản mã nguồn và vận hành dự án | [`13_NEU_BAN_LA_AI.md`](13_NEU_BAN_LA_AI.md) |

## 4. Nguồn sự thật gốc (Source of Truth)
- **Kho mã nguồn bản prod (chỉ đọc, không sửa thẳng):** `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp` (nhánh `master`, commit `55e2488`, bản `3.9.0`).
- **Tệp chuẩn lõi trong kho mã nguồn:** `hardware\wiring_contract.py` (11 chân, 15 đầu nối, 40 dây), `firmware\esp8266_smarthome\` (`esp8266_smarthome.ino`, `offline_fsm.h`, `offline_safety_config.h`, `platformio.ini`), `backend\voice\wake_word_gate.py` (từ khóa `"Jeb"` và cửa sổ `12 giây`), `backend\auth\tier_permissions.py` và `backend\api\routes_guest.py` (phân quyền & QR), `app\app\lightbuild.yaml` (`v1.1`), `docs\bao_cao\build_graduation_report.py`.
- **Gói bàn giao và APK hiện hành (chỉ đọc):** `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\` (chứa `SmartHomeVoiceAI-v1.1.apk`, Báo cáo DOCX/PDF, `BOM_LINH_KIEN_HAN_PCB.md`, `SHA256SUMS.txt`).

## 5. Nếu bạn là AI đọc thư mục này (Quy tắc an toàn bắt buộc)
1. **Không sửa trực tiếp bản prod** `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`; luôn tạo một git worktree mới từ `origin/master` trong `C:\Users\LENOVO\datn-wt\`.
2. **Không bao giờ** chạy `git push --force`, không xóa cơ sở dữ liệu SQLite prod (`C:\Users\LENOVO\.smarthome_server\data\smarthome.db`), tệp WAV khách (`voices`) hay `benmark`.
3. **Không bao giờ** mở hay in nội dung `.env*`, mật khẩu, mã PIN, token, khóa API hay `webhook.json`.
4. **Chuẩn mạch hiện hành** luôn là **PCB Hub DIY v3.1** có **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** (tuyệt đối không nhầm với **chân NodeMCU D4 (GPIO2, J5, đèn phòng ngủ)** và không dùng bản cũ `v3.0`).
5. Đọc đầy đủ quy trình làm việc, kiểm thử như người dùng thật và trích dẫn `file:line` tại [`13_NEU_BAN_LA_AI.md`](13_NEU_BAN_LA_AI.md).
