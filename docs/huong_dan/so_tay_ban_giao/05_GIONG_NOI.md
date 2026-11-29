# 05. Trợ Lý Giọng Nói "Jeb" & Quy Tắc Điều Khiển

Trợ lý giọng nói của hệ thống có tên chuẩn là **Jeb**, vận hành trên mô hình **`gemini-3.8-live`** với một giọng đọc tiếng Việt duy nhất là **Aoede** (PCM 24 kHz Mono). Toàn bộ cổng kiểm soát từ đánh thức, cửa sổ hội thoại nối tiếp và xác nhận lệnh được thực thi xác định ở phía máy chủ (`backend/voice/wake_word_gate.py`, `backend/voice/session_voice_command.py`, `backend/api/routes_devices.py`, `backend/live/gemini_bridge.py`, `backend/automation_repo.py`, `backend/automation_nlu.py`).

---

## 1. Từ Đánh Thức "Jeb": 4 Nhóm Chấp Nhận & Từ Bị Từ Chối Tuyệt Đối

Để ưu tiên **0 kích hoạt nhầm** trước tiếng TV hoặc hội thoại tiếng Việt thông thường mà vẫn nhận tốt khi nhận dạng giọng nói (STT) phiên âm gần âm, cổng máy chủ `wake_word_gate.py:33-99` quy định đúng **4 nhóm chấp nhận** (chỉ khớp ở vị trí gọi: **đầu câu**, **cuối câu**, hoặc **đứng một mình**):

| Nhóm | Quy tắc vị trí | Danh sách biến thể hợp lệ (chính xác trong mã nguồn) | Ví dụ được nhận |
| :--- | :--- | :--- | :--- |
| **1. Biến thể trực tiếp (21 từ)** | Đầu câu, cuối câu hoặc gọi riêng (`DIRECT_WAKE_VARIANTS`, `wake_word_gate.py:33-55`) | `jeb`, `jep`, `jép`, `jếp`, `jẹb`, `jẹp`, `giép`, `giếp`, `gép`, `gếp`, `gep`, `zép`, `zếp`, `zep`, `zét`, `zet`, `jeep`, `jeff`, `jet`, `jết`, `giét` | *"Jeb, bật đèn phòng khách"*, *"Mở cửa chính nhé Zép"*, *"Ê Jeb ơi, tắt đèn ngủ"* |
| **2. Gọi một chữ cái `z`** | Đầu câu hoặc cuối câu **bắt buộc có dấu phẩy / tiểu từ gọi** (`SINGLE_LETTER_WAKE_VARIANT`, `wake_word_gate.py:59, 233-245`) | `z` *(chặn tuyệt đối các cụm thường như "từ A đến Z", "Gen Z", "chữ Z")* | *"Z, bật đèn phòng khách"*, *"Tắt đèn phòng ngủ đi Z ơi"*, *"Mở cửa, Z"* |
| **3. Chỉ nhận đầu câu** | **Chỉ ở đầu câu** (`START_ONLY_WAKE_VARIANTS`, `wake_word_gate.py:62, 208-211`) | `az` *(hiệu chuẩn từ phiên âm "Ê Jeb..." -> "AZ...")* | *"AZ mở cửa chính"*, *"AZ, bật đèn"* |
| **4. Chỉ nhận dạng xưng hô** | Chỉ khi gọi trực tiếp ở đầu hoặc cuối câu (`VOCATIVE_ONLY_VARIANTS`, `wake_word_gate.py:68, 93-97, 216-251`) | `dép` **chỉ** trong các mẫu: `dép ơi`, `này dép`, `ê dép`, `ơi dép ơi` ở đầu câu hoặc `... dép ơi` ở cuối câu | *"Dép ơi, nhiệt độ bao nhiêu?"*, *"Này Dép ơi, bật máy bơm"* |

### Các từ tiếng Việt thường bị từ chối tuyệt đối (`STRICTLY_REJECTED_VARIANTS`)

Theo `wake_word_gate.py:71-85`, hệ thống **từ chối 100%** các từ tiếng Việt phổ thông và từ gần âm sau để không kích hoạt nhầm:

- `chép`, `kép`, `tép`, `đẹp`, `xếp`, `bếp`, `em`, `ghét`, `zalo`, `dắt`, `dẹp`, `jem`.
- Từ `dép` khi dùng bình thường không phải lời gọi đích danh (ví dụ: *"đi lấy đôi dép"*, *"mua dép"*, *"đôi dép ngoài cửa"* đều bị bỏ qua hoàn toàn).

---

## 2. Lệnh Nói vs Lệnh Gõ Chữ & Khi Quên Gọi "Jeb"

| Tình huống | Cần gọi "Jeb"? | Hành vi thực tế của máy chủ |
| :--- | :---: | :--- |
| **Nói lệnh qua micro** (`is_voice=True` trên Web `/ws`, `/api/voice_command` hoặc REST `from_voice=true`) | **Có** (khi cửa sổ 12 giây đang đóng) | Tách phần `"Jeb"` ở đầu/cuối câu, thực thi lệnh còn lại và mở cửa sổ nối tiếp `12 giây` (`ACCEPTED_WAKE`). |
| **Gõ chữ vào ô lệnh** (`#txtCommand` trên Web, ô `Nhập lệnh` trên App, `is_voice=False`) | **Không** | Luôn chấp nhận (`ACCEPTED_TYPED`). Nếu người dùng vẫn gõ kèm `"Jeb"`, máy chủ tự cắt gọn từ gọi và **không** mở cửa sổ 12 giây (`wake_word_gate.py:432-446`). |
| **Nói nhưng quên gọi "Jeb"** (cửa sổ 12 giây đã đóng, không có xác nhận chờ) | Thiếu từ đánh thức | **Im lặng bỏ qua hoàn toàn**: `ignored=True`, `silent=True`, `should_reply=False`, `play_audio=False`, `decision=REJECTED_NO_WAKE`, **0 thay đổi thiết bị** (`routes_devices.py:917-934`, `session_voice_command.py:984-1000`, `gemini_bridge.py:1173-1189`). |
| **Chỉ gọi `"Jeb"` hoặc `"Jeb ơi"`** (chưa nói kèm lệnh) | Có | Đáp nguyên văn **`"Dạ, Jeb nghe đây ạ."`** (`kind="wake_ack"`) và mở cửa sổ lắng nghe `12 giây` để bạn nói tiếp lệnh ngay (`routes_devices.py:936-956`, `session_voice_command.py:1001-1016`). |

---

## 3. Cửa Sổ Hội Thoại Nối Tiếp 12 Giây & Câu Kết Thúc

Trạng thái cửa sổ được lưu theo từng phiên (dùng chung giữa WebSocket `/ws` và REST `from_voice=true`, `wake_word_gate.py:28, 157-168`):

1. **Mở và tự gia hạn (`WAKE_FOLLOWUP_WINDOW_SEC = 12.0` giây):**
   - Sau khi gọi `"Jeb"` hợp lệ, cửa sổ lắng nghe mở trong **12 giây**.
   - Trong 12 giây này, bạn nói tiếp câu lệnh kế tiếp **không cần gọi lại `"Jeb"`** (`ACCEPTED_FOLLOWUP`), và mỗi lượt nói hợp lệ sẽ **tự gia hạn thêm 12 giây** mới (`wake_word_gate.py:499-528`, `gemini_bridge.py:1201-1212`).
2. **Đóng ngay lập tức bằng câu kết thúc (`is_closing_phrase`):**
   - Khi nói một câu kết thúc đứng riêng như `"cảm ơn"`, `"cám ơn"`, `"thôi nhé"`, `"tạm biệt"`, `"bye"`, `"xong rồi"`, `"hết rồi"`, `"đủ rồi"`, `"được rồi cảm ơn"`, `"không cần nữa"`, `"ngừng lắng nghe"` (có hoặc không kèm `"Jeb"`), cửa sổ đóng ngay (`followup_sec = 0`).
   - Máy chủ đáp nguyên văn: **`"Dạ, khi nào cần bạn cứ gọi Jeb nhé."`** (`routes_devices.py:958-978`, `session_voice_command.py:1017-1032`).
3. **Miễn gọi `"Jeb"` khi đang chờ xác nhận (`has_pending_confirmation`):**
   - Khi AI vừa hỏi xác nhận (ví dụ *"Mình sẽ tạo lệnh..., bạn đồng ý không?"*), bạn chỉ cần trả lời ngắn gọn **không cần gọi `"Jeb"`** (`ACCEPTED_PENDING_CONFIRM`).
   - Cơ chế miễn này **chỉ áp dụng cho câu xác nhận/hủy ngắn tối đa 48 ký tự** khớp `is_confirmation_reply()` (`wake_word_gate.py:382-396, 485-496`), ví dụ: `"ừ"`, `"có"`, `"đồng ý"`, `"đúng rồi"`, `"ok"`, `"xác nhận"`, `"được"`, `"không"`, `"hủy"`, `"thôi"`, `"đừng"`. Tiếng nói chuyện phiếm hoặc tiếng TV dài vẫn bị chặn.

---

## 4. Lệnh Tùy Chỉnh (Custom Commands) & Quy Tắc Xác Nhận 1 Lần

Hệ thống tách bạch rõ ràng giữa **thao tác chạy ngay** và **thao tác thay đổi cấu hình cần xác nhận 1 lần**:

| Nhóm lệnh | Có hỏi xác nhận trước không? | Cơ chế thực tế trong mã nguồn |
| :--- | :---: | :--- |
| **Bật / tắt / mở / đóng trực tiếp 6 thiết bị** | **Không** (chạy ngay) | Kiểm tra quyền Cấp 1/2/3 rồi thực thi ngay, đáp 1 câu ngắn (ví dụ: *"Đã mở cửa chính."*). |
| **Hỏi cảm biến / trạng thái thiết bị / chào hỏi** | **Không** (trả lời ngay) | Đọc giá trị thật từ cảm biến/SQLite và trả lời ngắn gọn trong 1 câu. |
| **Tạo / Sửa / Xóa Lệnh tùy chỉnh (ngữ cảnh)** | **Có, xác nhận 1 lần trong 60 giây** | Lưu bản nháp chờ xác nhận với `PENDING_CONFIRM_TTL_SEC = 60.0` giây (`backend/automation_repo.py:47`, `backend/automation_nlu.py:1228`). Nói `"đồng ý"` / `"ok"` / `"ừ"` để ghi SQLite; nói `"không"` / `"hủy"` hoặc quá 60 giây sẽ tự hủy (`"Đã hủy."`). |
| **Chạy Lệnh tùy chỉnh đã lưu** *(ví dụ: "chế độ đi ngủ")* | **Không** (chạy ngay) | Khớp lệnh đã lưu trong bể của người dùng và gọi `execute_saved_custom_command()` thực thi **ngay lập tức** (`automation_nlu.py:4413-4432`, `requires_confirmation=False`). Nếu trùng mơ hồ giữa 2 lệnh đã lưu, AI hỏi lại đúng 1 câu ngắn để bạn chọn. |
| **Tạo / Sửa / Xóa Hẹn giờ, Lịch đồng hồ, Luật tự động, Reset bể lệnh/hệ thống** | **Có, xác nhận 1 lần trong 60 giây** | Đều đi qua quy trình tạo bản nháp chờ xác nhận 60 giây (`prepare_pending_mutation`), chỉ ghi/xóa SQLite sau khi người dùng xác nhận. |

> **Ghi chú kỹ thuật:** Hằng số thời hạn xác nhận thực tế chạy ở máy chủ là **60 giây** (`PENDING_CONFIRM_TTL_SEC = 60.0` tại `backend/automation_repo.py:47`). Một số chuỗi mô tả cũ trong mã nguồn (`routes_automation.py:137`, `prompt_builder.py:162`) còn ghi nhầm "20 giây", nhưng thời hạn hiệu lực thật là 60 giây.

---

## 5. Phạm Vi Trả Lời Của AI & Các Rào Chắn An Toàn

Căn cứ `backend/live/prompt_builder.py:1068-1143` và `backend/voice/vietnamese_policy.py:36-155`:

- **Ngôn ngữ & giọng nói:** 100% tiếng Việt, một giọng duy nhất **Aoede** trên mô hình **`gemini-3.8-live`**, trả lời ngắn gọn tự nhiên (ưu tiên 1 câu ngắn). Gặp câu lệnh ngoại ngữ (Anh, Pháp, Trung, Hàn, Tây Ban Nha, Đức...), hệ thống không tác động thiết bị và đáp: *"Tôi chỉ hỗ trợ tiếng Việt, bạn vui lòng nói lệnh bằng tiếng Việt nhé."*
- **Phạm vi phần cứng cố định (6 thiết bị + 3 cảm biến):**
  - **6 thiết bị:** Cửa chính (`D1`), Đèn phòng khách (`D0`), Đèn phòng ngủ (`D4`), Máy bơm tưới cây (`D6`), Còi báo động (`D8`), Nguồn mạch loa PAM8403 (`D7`).
  - **3 cảm biến:** DHT11 (`D2`, nhiệt độ & độ ẩm không khí), Độ ẩm đất (`A0`), Âm thanh KY-037 DO (`D5`).
- **Từ chối an toàn thiết bị không hỗ trợ:** Các yêu cầu liên quan tới **quạt, điều hòa / máy lạnh, TV, tủ lạnh, máy giặt, rèm cửa, bình nóng lạnh, lò vi sóng, robot hút bụi, cửa cuốn, học lệnh hồng ngoại IR / VS1838B** bị chặn an toàn, tuyệt đối không đoán bừa sang thiết bị khác (`vietnamese_policy.py:39, 138-155`, `prompt_builder.py:1105`).
- **Tuân thủ phân quyền RBAC trên máy chủ:**
  - **Cấp 1 (Chủ nhà):** Toàn quyền 6 thiết bị và mọi tự động hóa.
  - **Cấp 2 (Thành viên gia đình):** 4 thiết bị (trừ Cửa chính và Còi báo động), quản lý tự động hóa của chính mình, không đặt lịch trùng `±60 giây` với Chủ nhà.
  - **Cấp 3 (Khách):** Chỉ bật/tắt Đèn phòng khách và Đèn phòng ngủ; mọi lệnh hẹn giờ/luật/ngữ cảnh bị chặn với câu *"Khách chỉ được bật tắt thiết bị thôi ạ."*
  - Vượt quá quyền thiết bị bị từ chối bằng câu cố định: **`"Xin lỗi, bạn không có quyền thực hiện lệnh này."`** (`prompt_builder.py:970`).
- **Mạch ESP8266 mất kết nối:** Khi mạch báo offline (`board_offline=True`), AI không bao giờ báo thành công giả mà đọc nguyên văn thông báo mất kết nối từ máy chủ.

---

## 6. Âm Thanh Trực Tuyến vs Ngoại Tuyến (Không Có ASR Trên ESP8266)

Để tránh nhầm lẫn giữa phần cứng mạch **Hub DIY v3.1** và trợ lý giọng nói **Jeb**:

| Thành phần | Khi trực tuyến (Online) | Khi ngoại tuyến (Offline / mất Wi-Fi hoặc mất server) |
| :--- | :--- | :--- |
| **Thu giọng nói & phát tiếng Jeb** | Dùng **duy nhất micro và loa của trình duyệt Web hoặc App Android**. | Không có trợ lý giọng nói AI. ESP8266 **KHÔNG** có nhận dạng giọng nói phần cứng (không có ASR ngoại tuyến). |
| **Nguồn mạch loa PAM8403 (`D7 / GPIO13`)** | Chỉ là **công tắc nguồn thủ công (`speaker_amp`)** bật/tắt theo lệnh người dùng; **tuyệt đối không tự bật** cho giọng nói hay TTS (`esp8266_smarthome.ino:16, 210`). | Công tắc thủ công qua lệnh cục bộ; không phát TTS. |
| **Cảm biến âm thanh KY-037 (`D5 / GPIO14`)** | Chỉ là cảm biến ngõ ra số (`DO`) phát hiện **vỗ tay hoặc tiếng động lớn** để cập nhật trạng thái và chạy luật tự động. Không ghi âm lời nói. | Chỉ cảm nhận ngưỡng tiếng động lớn, không nhận diện câu lệnh. |
| **Điều khiển khi mất máy chủ** | *(Đang chạy online qua máy chủ `:8088`)* | ESP8266 bật LED đỏ báo mất kết nối `D4` (`SD3/GPIO10`), tự tưới cây theo độ ẩm đất `A0`, khóa cứng Cửa chính `0°` (A3), còi tự ngắt 30 giây, và nhận lệnh nút bấm/văn bản cơ bản qua HTTP cục bộ `/offline/cmd` (mạng LAN hoặc SoftAP `192.168.4.1`). |
