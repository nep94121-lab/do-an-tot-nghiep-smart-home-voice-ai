# 04. Ứng Dụng Android (Smart Home Voice AI v1.1)

Ứng dụng Android gốc viết bằng **Kotlin + Jetpack Compose**, đóng gói bằng **Lightbuild**, tên hiển thị **Smart Home Voice AI**, mã gói `vn.edu.hust.seee.smarthome`. Phiên bản mới nhất bàn giao là **v1.1 (`versionCode 2`)**, tương thích hoàn toàn với máy chủ `v3.9.0` và cổng từ đánh thức **"Jeb"**.

---

## 1. Kiến Trúc Mã Nguồn & Các Màn Hình Thật

Toàn bộ mã nguồn màn hình nằm trong `app/app-core/src/main/kotlin/vn/edu/hust/seee/smarthome/`.

### 1.1. Tệp khung ứng dụng và dữ liệu

| Tệp Kotlin | Vai trò thực tế trong ứng dụng |
| :--- | :--- |
| `MainActivity.kt` | Điểm khởi chạy `ComponentActivity`, bật `enableEdgeToEdge()`, nạp giao diện `SmartHomeVoiceAITheme` và gọi `MainNavigation()`. |
| `Navigation.kt` & `NavigationKeys.kt` | Cấu hình điều hướng `NavDisplay` với điểm vào `Main` trỏ tới `MainScreen`. |
| `ui/main/MainScreen.kt` | Vỏ ứng dụng chính: thanh điều hướng dưới 4 tab (`Nhà`, `Thiết bị`, `Giọng nói`, `Tài khoản`), toàn bộ logic gọi REST/SSE tới máy chủ, kết nối ngoại tuyến LAN tới ESP8266, thu âm PCM 16 kHz (có AEC/NS), phát âm thanh giọng Aoede 24 kHz và gửi thông báo Android (`smarthome_high_alerts`). |
| `data/DataRepository.kt` | Lưu trạng thái tự động hóa cục bộ qua `StateFlow<AutomationSnapshotState>` (`DefaultDataRepository`). Lưu ý: logic gọi mạng HTTP/SSE/LAN hiện nằm trực tiếp trong `MainScreen.kt`, không nằm trong `DataRepository.kt`. |
| `ui/main/MainScreenViewModel.kt` | Kết hợp `dataRepository.data` và `dataRepository.automationSnapshot` thành `StateFlow<MainScreenUiState>` (`Loading`, `Error`, `Success`). |

### 1.2. 4 Tab chính và các màn hình con

| Tab / Màn hình | Tệp Kotlin | Các nút và thành phần chính |
| :--- | :--- | :--- |
| **Tab 1: Nhà** | `ui/main/tabs/HomeScreenTab.kt` | **Khi chưa đăng nhập:** thẻ yêu cầu đăng nhập với 2 nút `Đăng nhập` và `Quét mã QR`.<br>**Khi đã đăng nhập:**<br>- Thẻ **Ngôi nhà**: đếm thiết bị đang bật (`X/Y đang bật` hoặc `Mất kết nối`), chip phòng theo quyền (`Phòng khách`, `Phòng ngủ`, thêm `Lối vào` với Cấp 1, thêm `Sân vườn` với Cấp 1-2).<br>- Thẻ **Cảm biến môi trường** (lưới 2x2): `Nhiệt độ · DHT11`, `Độ ẩm · DHT11`, `Độ ẩm đất · A0`, `Âm thanh · KY-037` (D5).<br>- Thẻ **Trạng thái an toàn** (chỉ Cấp 1): `Cửa chính` (`Đang mở`/`Đang khóa`), `Còi báo động`.<br>- Thẻ **Ngữ cảnh nhanh**: danh sách tối đa 4 ngữ cảnh bật kèm nút `Chạy` và lối tắt `Quản lý`.<br>- Thẻ **Lịch & Tự động hóa**: hẹn giờ đang đếm ngược, lịch đồng hồ sắp tới, số luật liên kết.<br>- 2 nút hành động dưới cùng: `Nói lệnh` (mở `VoiceBottomSheet`) và `Xem thiết bị`. |
| **Tab 2: Thiết bị** | `ui/main/tabs/DevicesScreenTab.kt` | **Khi chưa đăng nhập:** 2 nút `Đăng nhập` và `Quét mã QR`.<br>**Khi đã đăng nhập:**<br>- Thanh chip lọc phòng (`Tất cả` và các khu vực theo thiết bị được phép).<br>- Danh sách thiết bị (`DeviceRowCard`) lọc nghiêm ngặt theo Cấp 1 (6 thiết bị), Cấp 2 (4 thiết bị), Cấp 3 (2 đèn); có biểu ngữ cảnh báo khi mạch ESP8266 mất kết nối.<br>- **Riêng Cấp 1 và Cấp 2** có 3 thẻ tự động hóa đầy đủ nút thao tác:<br>  1. `Hẹn giờ & Lịch giờ (VN)`: nút `+ Đếm ngược`, `+ Đặt lịch`, nút `Xóa` từng mục.<br>  2. `Luật liên kết`: nút `+ Tạo luật`, nút `Xóa`.<br>  3. `Ngữ cảnh nhiều bước`: nút `+ Tạo ngữ cảnh`, nút `Chạy` và `Xóa`. |
| **Tab 3: Giọng nói** | `ui/main/tabs/VoiceScreenTab.kt` | - Khi trực tuyến: thẻ nhắc `Gọi 'Jeb' + lệnh`, tự chuyển xanh `Jeb đang lắng nghe (Xs)` trong cửa sổ nối tiếp 12 giây.<br>- Khi ngoại tuyến LAN: hiện cảnh báo chỉ dùng lệnh cơ bản (không mở cửa chính) và ô nhập `Địa chỉ LAN mạch ESP8266` (mặc định `smarthome-esp8266.local`).<br>- Vùng kết quả `Bạn nói` / `Phản hồi` và lịch sử hội thoại gần nhất.<br>- Nút micro chính: `Bắt đầu nói` (đổi thành `Dừng và gửi` khi đang nghe, `Thử lại` khi lỗi).<br>- Ô `Nhập lệnh` + nút `Gửi` (gõ chữ không cần `"Jeb"`).<br>- Công tắc `Đọc phản hồi` (bật/tắt phát giọng nói phản hồi). |
| **Tab 4: Tài khoản** | `ui/main/tabs/AccountScreenTab.kt` | - **Màn hình `menu`:** thẻ `Hồ sơ` (Vai trò, Email, Thời hạn); thẻ `Quản lý` gồm `Đăng nhập / Xác thực`, `Quét mã QR mời khách`, `Quên mật khẩu`, và riêng Chủ nhà Cấp 1 có thêm `Lời mời` và `Nhật ký`; nút `Đăng xuất` (hoặc `Đăng nhập tài khoản`).<br>- **Màn hình con `auth`:** nhập Email + Mật khẩu, nút `Đăng ký`, nút `Đăng nhập`, khung `Mã OTP 6 số` + nút `Xác nhận`, nút `Quét mã QR mời khách`; riêng Cấp 1 có thêm ô `Thêm email gia đình`.<br>- **Màn hình con `guest` (chỉ Cấp 1):** nhập tên khách, chọn thời hạn (`24 giờ`, `2 ngày`, `7 ngày`), nhập `Mã PIN Chủ nhà (4 số)` (lần đầu hiện ô xác nhận PIN), nút `Tạo lời mời`, hiển thị mã mời đã che một phần + nút `Sao chép mã mời`.<br>- **Màn hình con `logs` (chỉ Cấp 1):** danh sách sự kiện gần đây và mục mở rộng `Chi tiết kỹ thuật`. |
| **Sheet Giọng nói** | `ui/main/VoiceBottomSheet.kt` | Hộp thoại nổi bật từ nút `Nói lệnh` ở Tab Nhà: bộ đếm thu âm `00:01 / 00:05`, sóng âm 12 cột, nhãn `Gọi 'Jeb' + lệnh`, ô chỉnh sửa nhanh câu lệnh mẫu (`"Jeb, bật đèn phòng khách."`), nút `Dừng thu` và `Hủy`. |
| **Quét mã QR** | `ui/main/QrScannerScreen.kt` | Khung ngắm `215x215 dp` có 4 góc và vạch quét laser, nút `Bật camera` / `Tắt camera` và nút `Nhập mã` (nhập thủ công mã mời / liên kết rồi bấm `Xác nhận mã`). Mã hợp lệ được gửi tới `POST /api/guest/redeem`. |
| **Quên mật khẩu** | `ui/main/ForgotPasswordScreen.kt` | Quy trình 3 bước khôi phục qua Gmail OTP: **Bước 1** nhập email + `Gửi mã OTP` (`/api/auth3/forgot_password_send_otp`); **Bước 2** nhập OTP 6 số + đếm ngược gửi lại 60 giây (`/api/auth3/layer2_verify_otp`); **Bước 3** nhập 2 ô mật khẩu mới (`/api/auth3/forgot_password_reset`). |

---

## 2. Cấu Hình Biên Dịch APK (Lightbuild) & Tệp Bàn Giao Hiện Tại

### 2.1. Thông số đóng gói thực tế

Đối chiếu từ `app/app/lightbuild.yaml` và `app/project.lightbuild.yaml`:

| Thuộc tính | Giá trị thật | Tệp nguồn |
| :--- | :--- | :--- |
| Công cụ build | Lightbuild `0.0.30` (Kotlin `2.3.20`, Java `17`) | `app/project.lightbuild.yaml:12-18` |
| `applicationId` | `vn.edu.hust.seee.smarthome` | `app/app/lightbuild.yaml:18` |
| `versionCode` / `versionName` | `2` / `"1.1"` | `app/app/lightbuild.yaml:22-23` |
| `minSdk` / `targetSdk` / `compileSdk` | `26` (Android 8.0+) / `34` / `36` | `app/app/lightbuild.yaml:6-17` |
| Quyền Android khai báo | `INTERNET`, `RECORD_AUDIO`, `POST_NOTIFICATIONS`, `VIBRATE` | `app/app-core/src/main/AndroidManifest.xml:4-7` |
| Lệnh biên dịch lại (khi cần) | `Set-Location app` rồi chạy `lightbuild --plain build app` | `docs/huong_dan/VAN_HANH_VA_TRIEN_KHAI.md:128-129` |

### 2.2. Tệp APK bàn giao sẵn (KHÔNG cần tự build lại để cài dùng)

- **Bản chính thức cần cài:**
  `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\SmartHomeVoiceAI-v1.1.apk` (12,395,400 byte, `versionCode 2`, `versionName "1.1"`).
- **CẢNH BÁO QUAN TRỌNG:** **KHÔNG cài tệp `SmartHomeVoiceAI-v1.0_prev.apk`** trong cùng thư mục bàn giao. Đó là bản sao lưu cũ (`v1.0`) trước đợt cập nhật `v3.9.0`, thiếu đồng bộ cổng từ đánh thức `"Jeb"` và các bản vá mới nhất.

---

## 3. Cách Ứng Dụng Android Giao Tiếp Với Máy Chủ & Mạch ESP8266

Toàn bộ logic mạng được cài đặt trong `MainScreen.kt`:

1. **Thứ tự địa chỉ gọi API REST (`callServerHttp`, `MainScreen.kt:539-636`):**
   Do `allowLocalDebugFallback = true`, mỗi yêu cầu HTTP sẽ thử lần lượt theo thứ tự sau:
   - `http://127.0.0.1:8088` (timeout kết nối `900 ms`, ưu tiên khi điện thoại cắm cáp USB và bật `adb reverse tcp:8088 tcp:8088`).
   - `https://laptop-6i654f8c.tail3020d6.ts.net` (kênh **Tailscale Funnel HTTPS** chính khi dùng qua Wi-Fi/4G, timeout `8000 ms`).
   - `https://do-an-tot-nghiep-smart-home-voice-a.vercel.app` (kênh dự phòng chuyển hướng sang Tailscale Funnel).
   - `http://10.0.2.2:8088` (dành cho Android Emulator gọi ngược về laptop).
2. **Xác thực phiên trên mọi yêu cầu (`MainScreen.kt:600-607, 1222-1227`):**
   Khi đã đăng nhập hoặc đổi mã QR thành công, app tự gắn đồng thời:
   - Header `X-Session-Token: <token>`
   - Header `Authorization: Bearer <token>`
   - Header `Cookie` chứa `sh_session_token` và `session_token` (tự động lưu lại từ `Set-Cookie` của máy chủ).
3. **Đồng bộ thời gian thực bằng SSE (`GET /api/events`, `MainScreen.kt:1192-1254`):**
   App duy trì luồng **Server-Sent Events (`text/event-stream`)** tới `/api/events` để nhận snapshot cập nhật ngay khi Web 3D, giọng nói hoặc mạch ESP8266 thay đổi trạng thái. Nếu luồng SSE ngắt, app tự đồng bộ lại qua `GET /api/state` và kết nối lại sau `3 giây`.
   *(Lưu ý: App Android gửi lệnh giọng nói/văn bản qua REST `POST /api/text_command` với trường `from_voice` và nhận lại âm thanh giọng Aoede `pcm24k_b64`, không mở WebSocket `/ws` như Web 3D.)*
4. **Chế độ ngoại tuyến cục bộ trực tiếp tới ESP8266 (`sendDirectBoardOfflineCommand`, `MainScreen.kt:1644-1761`):**
   - Kích hoạt khi tắt chế độ online, mạch ESP8266 báo mất kết nối máy chủ, hoặc điện thoại không gọi được máy chủ (`!isOnlineMode || !boardOnline || (isAuthenticated && !serverSynced)`).
   - App gửi `POST` JSON `{"text": "<lệnh>"}` thẳng tới `http://<boardLanHost>/offline/cmd` (mặc định `smarthome-esp8266.local`, người dùng đổi được trong Tab Giọng nói và lưu vào `SharedPreferences "smarthome_prefs"`), nếu không tới được sẽ thử tiếp `http://192.168.4.1/offline/cmd` (chế độ SoftAP của ESP8266).
   - **Khóa an toàn Cửa chính (Addendum A3):** Mọi yêu cầu mở cửa chính ở chế độ ngoại tuyến bị chặn cứng ngay cả phía app (`isOfflineDoorOpenAttempt()`) lẫn phía firmware ESP8266.

---

## 4. Hướng Dẫn Cài Đặt Lên Samsung Galaxy S9

Samsung Galaxy S9 (chạy Android 8.0 đến Android 10) hoàn toàn đáp ứng yêu cầu `minSdk 26` (Android 8.0+). Có 2 cách cài đặt:

### Cách 1: Chép trực tiếp tệp APK vào điện thoại (nhanh, không cần ADB)

1. Nối Samsung S9 vào laptop bằng cáp USB (chế độ **Truyền tệp / MTP**), hoặc gửi tệp qua Google Drive / Zalo / Telegram cá nhân.
2. Chép đúng tệp **`SmartHomeVoiceAI-v1.1.apk`** từ `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\` vào thư mục `Download` trên điện thoại. *(Không chọn bản `v1.0_prev`.)*
3. Trên S9, mở ứng dụng **File của bạn (My Files)** -> **Tải về (Download)** -> chạm vào `SmartHomeVoiceAI-v1.1.apk`.
4. Nếu hệ thống hỏi quyền bảo mật, chọn **Cài đặt** -> bật **Cho phép từ nguồn này**, quay lại và bấm **Cài đặt (Install)**.
5. Mở ứng dụng **Smart Home Voice AI**, cấp quyền **Micro** (`RECORD_AUDIO`) và **Thông báo** (`POST_NOTIFICATIONS`) khi được hỏi, sau đó vào tab **Tài khoản** để đăng nhập hoặc quét mã QR.

### Cách 2: Cài đặt qua cáp USB bằng `adb` (khuyên dùng khi kiểm thử hoặc chạy cục bộ)

1. Trên Samsung S9, bật **Tùy chọn nhà phát triển** (**Cài đặt** -> **Thông tin điện thoại** -> **Thông tin phần mềm** -> chạm 7 lần vào **Số hiệu bản tạo**), sau đó bật **Gỡ lỗi USB (USB Debugging)**.
2. Cắm cáp USB dữ liệu nối S9 với laptop và bấm **Cho phép** trên hộp thoại xác nhận khóa RSA trên màn hình S9.
3. Mở PowerShell trên laptop và chạy lần lượt các lệnh sau:

```powershell
# 1. Kiểm tra Samsung S9 đã nhận trạng thái "device"
& "C:\Users\LENOVO\AppData\Local\Android\Sdk\platform-tools\adb.exe" devices -l

# 2. Cài đặt (hoặc nâng cấp giữ dữ liệu) đúng bản v1.1
& "C:\Users\LENOVO\AppData\Local\Android\Sdk\platform-tools\adb.exe" install -r `
  "C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\SmartHomeVoiceAI-v1.1.apk"

# 3. (Tùy chọn) Chuyển tiếp cổng 8088 nếu muốn S9 gọi thẳng máy chủ cục bộ trên laptop qua USB
& "C:\Users\LENOVO\AppData\Local\Android\Sdk\platform-tools\adb.exe" reverse tcp:8088 tcp:8088
```

4. Khi dòng lệnh báo `Success`, mở **Smart Home Voice AI** trên S9 và kiểm tra đồng bộ dữ liệu cảm biến trên tab **Nhà**. Nếu không cắm USB, điện thoại vẫn tự động kết nối qua HTTPS Tailscale Funnel (`https://laptop-6i654f8c.tail3020d6.ts.net`) miễn là laptop đang chạy máy chủ cổng `8088`.
