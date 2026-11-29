# 13. Nếu Bạn Là AI Tiếp Quản Dự Án Này

Tài liệu này là bộ **luật vận hành bắt buộc** dành cho bất kỳ AI nào tiếp tục bảo trì, sửa lỗi, nâng cấp phần cứng hoặc viết tài liệu cho dự án **Smart Home Voice AI "Jeb"** (v3.9.0, commit `55e2488`). Đọc kỹ và tuân thủ 100% trước khi chạy bất kỳ lệnh nào.

---

## 1. Công Cụ Làm Việc và Quy Tắc Git Worktree

- **Công cụ sửa mã:** Dùng **Antigravity CLI** để lập kế hoạch, viết mã, chạy kiểm thử và triển khai (không dùng Cursor). Mỗi việc sửa hoặc mỗi vòng nâng cấp chạy trong một phiên Antigravity riêng; các phiên đánh giá độc lập (Codex) chỉ đọc, không sửa mã, không commit, không deploy.
- **Luôn làm việc trong Git Worktree mới:** Tạo worktree mới nhánh từ `origin/master` bên trong `C:\Users\LENOVO\datn-wt\`.
- **TUYỆT ĐỐI KHÔNG sửa trực tiếp bản Production:** Không bao giờ chỉnh sửa mã nguồn trong `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`. Thư mục này chỉ nhận cập nhật bằng `git pull --ff-only` sau khi nhánh của bạn đã vượt qua toàn bộ kiểm thử và được hợp nhất vào `origin/master`.
- **TUYỆT ĐỐI KHÔNG force-push:** Mọi thao tác đẩy lên `master` phải dùng `git merge --ff-only` và `git push origin master`. Khi triển khai lên production, bắt buộc giữ khóa `C:\Users\LENOVO\datn-wt\DEPLOY.lock` và sao lưu SQLite bằng `sqlite3.Connection.backup()` trước khi khởi động lại.

---

## 2. Danh Sách Cấm Xóa và Cấm Đọc Bí Mật

### 2.1. Dữ liệu tuyệt đối không được xóa hoặc ghi đè
| Đường dẫn / Nhóm tệp | Lý do bảo vệ |
| :--- | :--- |
| `C:\Users\LENOVO\.smarthome_server\data\smarthome.db` (và `-wal`, `-shm`, thư mục `backups\`) | Cơ sở dữ liệu SQLite WAL đang chạy thật trên cổng `8088`. Mọi bài kiểm thử phải dùng bản sao tạm trên cổng cô lập `8097` |
| `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp\voices\`, `C:\Users\LENOVO\datn-wt\voices\`, `test_audio\giong_*` | Các tệp WAV mẫu giọng nói thật và WAV khách dùng để hiệu chuẩn và kiểm thử hồi quy giọng nói |
| `C:\Users\LENOVO\datn-wt\benmark\` | Bộ dữ liệu và kịch bản kiểm chuẩn hệ thống |
| `C:\Users\LENOVO\Desktop\in 3 d\` và `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\` | Hồ sơ in 3D và bộ bàn giao đã chốt SHA-256 (chỉ cập nhật khi có yêu cầu bàn giao mới chính thức) |

### 2.2. Tệp bí mật tuyệt đối không mở, không in, không commit
- **KHÔNG mở hoặc in nội dung** của `.env`, `.env.local`, `.env.production` và `C:\Users\LENOVO\datn-wt\agy_webhook\webhook.json`.
- **KHÔNG in ra màn hình, nhật ký hay tài liệu** bất kỳ khóa API (`GEMINI_API_KEY`), mật khẩu Gmail (`GMAIL_APP_PASSWORD`), bí mật phiên (`SMARTHOME_SESSION_SECRET`), mật khẩu Wi-Fi, mật khẩu SoftAP, mã PIN 4 chữ số của Chủ nhà, mã token QR hay thậm chí mật khẩu mẫu (placeholder) trong mã nguồn.
- Khi cần nhắc đến cấu hình, **chỉ ghi tên biến môi trường** và ghi chú giá trị nằm trong `.env`.

---

## 3. Chân Lý Phần Cứng Bắt Buộc Ghi Nhớ

1. **Tên bo mạch hiện tại là `PCB Hub DIY v3.1`:**
   - Kích thước `100 x 80 x 1.6 mm`, 1 lớp mặt đáy `B.Cu`, **`49` linh kiện hàn + `4` lỗ M3 = `53 footprints`**, đạt `0 ERC / 0 DRC`, không dùng breadboard trắng.
   - **KHÔNG bao giờ viết `v3.0` hoặc `Hub DIY v3` (thiếu `.1`) là bo mạch hiện hành.** Chỉ được nhắc bản cũ trong ngữ cảnh hướng dẫn nâng cấp nối 2 dây (`U1.4 SD3/GPIO10 -> R11 220 Ω -> D4 -> GND`).
2. **Phân biệt rõ hai tên gọi chứa `D4`:**
   - **LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω):** linh kiện mới trên PCB Hub DIY v3.1, Active-HIGH, sáng liên tục khi mất Wi-Fi hoặc mất máy chủ, tắt khi cả hai đều kết nối bình thường. Yêu cầu nạp firmware với **`board_build.flash_mode = dio`**.
   - **Chân NodeMCU D4 (GPIO2, đầu nối J5):** chân điều khiển **đèn phòng ngủ** (`bedroom_light`, Active-LOW, có `R2 220 Ω` và `R7 10 kΩ`).
3. **Phạm vi khóa cứng:** Đúng **6 thiết bị chấp hành** (`main_door`, `alarm_siren`, `garden_pump`, `speaker_amp`, `living_room_light`, `bedroom_light`), **3 cảm biến** (`dht11`, `soil_moisture`, `ky037`) và **1 LED trạng thái** (`status_led` trên `SD3/GPIO10`). Không có quạt (`fan`), không có điều hòa (`ac`), không có hồng ngoại (`IR`).
4. **Cấp nguồn:** Phải dùng nguồn ngoài `5V 2A` cắm vào domino `J1`. Cổng Micro-USB của NodeMCU chỉ để nạp firmware và xem Serial.

---

## 4. Chân Lý Giọng Nói "Jeb" và Chế Độ Ngoại Tuyến

- **Nói (Voice) bắt buộc có `"Jeb"`:** Áp dụng đồng nhất trên WebSocket `/ws`, `POST /api/voice_command` và `POST /api/text_command` (`from_voice=true`) qua cổng xác định `backend/voice/wake_word_gate.py`. Nếu người dùng nói quên gọi `"Jeb"`, hệ thống bỏ qua trong im lặng (`0` hành động, `0` âm thanh rò rỉ).
- **Gõ chữ (Typed) không cần `"Jeb"`:** Nếu người dùng gõ kèm `"Jeb"`, hệ thống tự tước ra và không mở cửa sổ giọng nói.
- **Cửa sổ nối tiếp `12 giây`:** Tự gia hạn sau mỗi lượt giọng nói hợp lệ và đóng ngay khi nói câu kết thúc (`Cảm ơn Jeb`, `Thôi nhé`, `Tạm biệt`, ...). Trong lúc đang chờ xác nhận lệnh tùy chỉnh (`pending_confirmation`, TTL `60 giây`), chỉ miễn `"Jeb"` cho các câu xác nhận hoặc hủy ngắn (`có`, `đồng ý`, `không`, `hủy`).
- **Âm thanh trực tuyến chỉ đi qua Web và App:** `gemini-3.8-live` dùng duy nhất giọng tiếng Việt `Aoede`. `PAM8403` (`D7`) là công tắc thủ công; `D3` giữ cứng `INPUT`; `KY-037` (`D5`) chỉ cảm biến tiếng vỗ tay/tiếng động lớn.
- **KHÔNG có nhận dạng giọng nói trên ESP8266 (0 offline ASR):** Khi mất mạng, ESP8266 chỉ cung cấp SoftAP `SmartHome-Offline-AP` (`192.168.4.1`) với 2 API JSON `/offline/cmd` và `/offline/status`, tự tưới cây (`<40%` bật / `>=70%` tắt / tối đa `120s`), khóa cửa chính `0°` (trả `403`), còi tự tắt `30s` và bật sáng LED trạng thái D4.

---

## 5. Quy Trình Kiểm Thử Như Người Dùng Thật Trước Khi Báo Xong

Trước khi gửi đường link hoặc báo hoàn tất cho Tuấn Anh, AI bắt buộc phải tự kiểm thử đầy đủ trên môi trường cô lập (cổng **`8097`** + bản sao DB tạm, không đụng cổng `8088`):

1. **Chạy `pytest` có chống treo:** Luôn truyền `--timeout` và `--basetemp` ngoài repo; xác nhận `0` lỗi hồi quy mới so với `origin/master`.
2. **Kiểm thử giao diện như người dùng thật (Playwright headless):**
   - Kiểm tra cả **Desktop (`1366x768`)** và **Mobile (`412x915`)**, cả chế độ **Sáng và Tối**.
   - Xác minh `0` lỗi JavaScript (`pageerror`/console error), `0` tràn ngang (`overflowX = 0`), `0` lỗi HTTP `>= 400`, 100% nhãn tiếng Việt.
   - Bấm thử thật các luồng người dùng thay đổi (đăng nhập, bật/tắt thiết bị, giọng nói/gõ chữ, phân quyền, `/wokwi`).
3. **Kiểm thử Android APK (nếu sửa `app/`):** Biên dịch bằng `lightbuild --plain build app`, chạy trên Emulator API 34 hoặc Samsung S9 qua `adb reverse`, kiểm tra `logcat` đạt `0 FATAL EXCEPTION` và `0 ANR`.
4. **Kiểm tra sau triển khai (nếu deploy):** Đối chiếu `/api/version` và `/api/health` trên cả 3 địa chỉ (Local `127.0.0.1:8088`, Tailscale Funnel và Vercel) và xác nhận `DEPLOY.lock` đã được gỡ.

---

## 6. Chuẩn Viết Báo Cáo và Trích Dẫn Bằng Chứng

- **Mọi nhận định kỹ thuật phải kèm dẫn chứng `file:line`** đọc trực tiếp từ mã nguồn hoặc biên lai kiểm thử thực tế (ví dụ `backend/voice/wake_word_gate.py:27-28`, `firmware/esp8266_smarthome/offline_fsm.h:79-81`).
- **Không đoán, không bịa đường dẫn hay số liệu:** Bất kỳ mục nào chưa kiểm chứng được trực tiếp trong mã nguồn phải đánh dấu rõ `(chưa xác minh)`.
- **Không bỏ qua cảnh báo cũ còn sót trong tài liệu:** Nếu gặp dòng cũ ghi nhầm `Hub DIY v3`, `v3.8.0`, `10 chân` hoặc `51 footprints` trong tài liệu repo, hãy ghi rõ vị trí `path:line` vào báo cáo để xử lý đồng bộ, tuyệt đối không sao chép lại thông tin cũ đó như trạng thái hiện hành.
