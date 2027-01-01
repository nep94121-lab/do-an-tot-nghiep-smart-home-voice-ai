"""Chapter 4: Thiết kế và triển khai (Quy trình vận hành, chức năng chi tiết, ngoại tuyến, giao diện & so sánh)."""

from __future__ import annotations

import pathlib

from .code_excerpts import load_code_excerpt
from .docx_helpers import ReportBuilder


def _embed_listing(rb: ReportBuilder, excerpt_key: str) -> None:
    caption, source_ref, start_line, lines = load_code_excerpt(excerpt_key)
    rb.add_code_listing(
        caption=caption,
        code_lines=lines,
        source_ref=source_ref,
        start_line=start_line,
        font_pt=9.6,
    )


def build_chapter_4(rb: ReportBuilder, assets_dir: pathlib.Path) -> None:
    diag_dir = assets_dir / "diagrams"
    sw_dir = assets_dir / "software"

    rb.add_chapter(4, "THIẾT KẾ VÀ TRIỂN KHAI")
    rb.add_para(
        "Trong Chương 4, em trình bày thiết kế chi tiết và cách thức triển khai thực tế của hệ thống nhà thông minh "
        "tại phiên bản máy chủ v3.9.0 (HEAD 0961f57) và ứng dụng Android v1.4. Nội dung chương đi từ quy trình vận hành "
        "tổng thể và luồng xử lý đầu–cuối của một câu lệnh giọng nói tiếng Việt, tiếp đến phân tích từng phân hệ chức năng "
        "(giọng nói tự nhiên, điều khiển thiết bị và gói JSON rút gọn cho ESP8266, tự động hóa hai bể và lệnh tùy chỉnh, "
        "phân quyền ba tầng RBAC kèm mã QR động TOTP và xác thực OTP qua Gmail thật, chế độ ngoại tuyến an toàn), "
        "sau đó mô tả giao diện Web 3D, ứng dụng Android v1.4, thiết kế cơ khí vỏ mô hình 3D tham chiếu, "
        "và cuối cùng đối chiếu khách quan hệ thống với sáu sản phẩm nhà thông minh thương mại phổ biến (cập nhật 01/2027)."
    )

    # ===== 4.1 QUY TRÌNH VẬN HÀNH TỔNG THỂ & LUỒNG XỬ LÝ LỆNH GIỌNG NÓI =====
    rb.add_h2("4.1. Quy trình vận hành tổng thể và luồng xử lý lệnh giọng nói")

    rb.add_h3("4.1.1. Quy trình vận hành tổng thể của hệ thống")
    rb.add_para(
        "Toàn bộ hệ thống được tổ chức theo mô hình bốn tầng phối hợp chặt chẽ nhằm bảo đảm tính phản hồi tức thì "
        "trong mạng gia đình và giữ an toàn phần cứng khi mất kết nối mạng. Ở tầng trung tâm, máy chủ điều phối v3.9.0 "
        "viết bằng FastAPI kết hợp cơ sở dữ liệu quan hệ SQLite (chế độ WAL) được vận hành trên laptop đặt trong mạng nội bộ "
        "(cổng :8088, tự động nạp biến môi trường từ tệp .env.production mỗi khi khởi động lại qua kịch bản run_server_headless.ps1). "
        "Người dùng tương tác với ngôi nhà thông qua giao diện Web 3D trên trình duyệt hoặc ứng dụng Android v1.4 cài trên điện thoại; "
        "các thiết bị đầu cuối này có thể truy cập máy chủ qua mạng LAN nội bộ hoặc qua Internet."
    )
    rb.add_para(
        "Ở nhánh xử lý hội thoại, máy chủ duy trì kết nối WebSocket RFC 6455 [11] song công tới dịch vụ nhận dạng và hội thoại "
        "giọng nói Gemini 3.8 Live [2] để hiểu tiếng Việt tự nhiên và gọi các hàm công cụ tương ứng. Ở nhánh phần cứng, máy "
        "chủ trao đổi lệnh điều khiển và dữ liệu cảm biến với vi điều khiển NodeMCU ESP8266 gắn trên bo mạch PCB Hub DIY v3.1 "
        "qua giao thức MQTT v3.1.1 [19] và HTTP trong mạng LAN. Trên nguyên mẫu vật lý đã hàn lắp, bo mạch điều phối trực tiếp "
        "5 thiết bị chấp hành (cửa chính servo SG90, đèn phòng khách D0 Active-HIGH, đèn phòng ngủ D4 Active-LOW, máy bơm tưới cây D6, "
        "còi báo động 5V lái bởi transistor NPN S9013 tại D8), thu nhận dữ liệu từ 2 cảm biến (DHT11, LM393/YL-69) và hiển thị "
        "trạng thái qua 2 LED (D3 xanh nguồn 5V, D4 STS đỏ báo mất kết nối trên SD3/GPIO10). Khi máy chủ hoặc đường truyền mạng "
        "gián đoạn, thiết bị đầu cuối trong cùng mạng LAN vẫn có thể gửi lệnh bật/tắt cơ bản trực tiếp tới máy chủ HTTP cục bộ "
        "cổng 80 của ESP8266 theo chế độ dự phòng ngoại tuyến. Hình 4.1 thể hiện sơ đồ khối vận hành tổng thể của hệ thống."
    )
    rb.add_figure(
        diag_dir / "diag_system_block.png",
        "Sơ đồ khối tổng thể hệ thống nhà thông minh AI",
        max_width_cm=14.4,
        max_height_cm=8.2,
        kind="diagram",
    )

    rb.add_h3("4.1.2. Luồng xử lý đầu–cuối của một câu lệnh giọng nói")
    rb.add_para(
        "Để người dùng có thể ra lệnh bằng tiếng Việt tự nhiên mà vẫn bảo đảm tuyệt đối kỷ luật phân quyền và đồng "
        "bộ trạng thái vật lý, mỗi câu lệnh giọng nói đi qua bảy bước xử lý liên hoàn trên Hình 4.2. Trước hết, "
        "micro trên giao diện Web hoặc ứng dụng Android thu âm tín hiệu tiếng nói chuẩn PCM 16 kHz, 16-bit đơn kênh, "
        "chia đều từng khung 20 ms và truyền qua WebSocket [11] lên máy chủ. Toàn bộ thu – phát giọng nói đều thực hiện trên "
        "Web/App (không dùng micro hay loa vật lý trên bo ESP8266). Tại máy chủ, bộ lọc chống dội âm ServerEchoGuard "
        "kết hợp phát hiện hoạt động tiếng nói (VAD) loại bỏ tiếng vọng phát ra từ loa để tránh trợ lý tự nghe nhầm giọng mình."
    )
    rb.add_para(
        "Tiếp theo, luồng âm thanh sạch được chuyển tiếp thẳng tới dịch vụ Gemini 3.8 Live [2] mà không bắt buộc từ khóa đánh thức; "
        "người dùng có thể nói trực tiếp mọi câu lệnh tiếng Việt nhiều lượt liên tục. Bộ tiền xử lý trên máy chủ "
        "(backend/voice/wake_word_gate.py) chỉ tự động tước tiền tố tên trợ lý nếu người dùng quen miệng gọi \"Jeb\" "
        "và kết hợp bộ lọc VAD phía máy khách (ngừng gửi khi im lặng, chốt câu tự nhiên sau khoảng lặng 1,0–1,5 giây) để không cắt ngang người nói."
    )
    rb.add_para(
        "Trước khi bất kỳ tín hiệu điều khiển nào được phép rời khỏi máy chủ, bước kiểm tra phân quyền RBAC ba tầng "
        "(1/2/3) luôn được thực thi bắt buộc dựa trên phiên đăng nhập thực tế của người dùng, hoàn toàn không phụ "
        "thuộc vào suy luận của mô hình AI. Nếu phiên không đủ quyền (ví dụ Khách Cấp 3 yêu cầu mở cửa chính hoặc "
        "bật còi báo động), máy chủ lập tức chặn yêu cầu với mã HTTP 403, ghi nhận sự kiện từ chối vào nhật ký kiểm "
        "toán và trả câu từ chối tiếng Việt cố định để trợ lý đọc lại. Ngược lại, khi yêu cầu hợp lệ, máy chủ áp "
        "dụng nguyên tắc Actuate-First: gửi ngay lệnh điều khiển xuống ESP8266 qua MQTT hoặc HTTP LAN trước, cập nhật "
        "trạng thái vào SQLite WAL và phát sự kiện SSE làm mới tức thì giao diện Web 3D cùng ứng dụng Android, "
        "sau cùng mới để trợ lý phát câu phản hồi tiếng Việt giọng Aoede ngắn gọn khớp đúng kết quả vừa thực thi."
    )
    rb.add_figure(
        diag_dir / "diag_voice_e2e.png",
        "Luồng xử lý đầu–cuối của câu lệnh giọng nói tiếng Việt kèm nhánh lệnh tùy chỉnh và phân quyền RBAC",
        max_width_cm=14.4,
        max_height_cm=8.2,
        kind="diagram",
    )

    # ===== 4.2 THIẾT KẾ VÀ CƠ CHẾ HOẠT ĐỘNG TỪNG CHỨC NĂNG CHÍNH =====
    rb.add_h2("4.2. Thiết kế và cơ chế hoạt động từng chức năng chính")

    # --- 4.2.1 ---
    rb.add_h3("4.2.1. Điều khiển giọng nói tiếng Việt tự nhiên")
    rb.add_para(
        "Phân hệ trợ lý giọng nói kết hợp cụm backend/live/ (gemini_bridge.py, tool_dispatcher_mixin.py, prompt_builder.py, "
        "echo_and_speech_guard.py) với bộ chuẩn hóa câu nói backend/voice/wake_word_gate.py (Đoạn mã 4.1). Khi trực tuyến, "
        "toàn bộ thu âm (PCM 16 kHz) và phát phản hồi tiếng Việt Aoede (PCM 24 kHz) qua WebSocket [11] tới Gemini 3.8 Live [2] "
        "chỉ thực hiện trên micro/loa của Web hoặc điện thoại Android theo cơ chế nghe trực tiếp nhiều lượt không bắt buộc từ gọi. "
        "Bên cạnh đó, máy chủ duy trì mô hình nhận dạng giọng nói cục bộ whisper_small [21] ở trạng thái ấm (stt_warm: true) "
        "phục vụ đối chiếu phụ đề đầu vào và bộ kiểm thử tệp WAV tiếng Việt tự động."
    )
    _embed_listing(rb, "be_wake_word_gate")
    rb.add_para(
        "Trong thử nghiệm hội thoại thực tế trên loa điện thoại và laptop, hiện tượng loa phát câu trả lời rồi lọt "
        "ngược vào micro rất dễ làm mô hình hiểu nhầm thành lệnh mới hoặc lặp vô hạn. Em giải quyết bài toán này "
        "bằng lớp bảo vệ ServerEchoGuard đặt ngay trên máy chủ: trong suốt thời gian trợ lý đang phát âm thanh cộng "
        "thêm khoảng đuôi 400 ms và cửa sổ đối chiếu bản ghi 8 giây, hệ thống theo dõi mức năng lượng RMS cùng hệ "
        "số tương quan đường bao tín hiệu để triệt tiêu tiếng vọng, nhưng vẫn nhận biết khi người dùng chủ động nói "
        "đè vào (barge-in) với biên độ vượt trội để dừng câu trả lời hiện tại và nghe lệnh mới. Song song đó, cơ chế "
        "tái kết nối không rơi khung âm thanh (Zero-Drop Reconnect) đệm các khung PCM đang nói vào hàng đợi bộ nhớ "
        "khi kết nối thượng nguồn gặp gián đoạn ngắn, giúp câu lệnh không bị đứt giữa chừng."
    )
    rb.add_para(
        "Về phong cách phản hồi và kỷ luật thực thi, hệ thống kết hợp mô hình Actuate-First với bộ lọc văn bản "
        "sanitize_spoken_vietnamese_text nhằm loại bỏ hoàn toàn tên hàm, chuỗi JSON hay ký hiệu định dạng kỹ thuật "
        "trước khi hiển thị phụ đề và phát âm. Bảng 4.1 tóm tắt các nhóm hàm công cụ chính được cấp cho trợ lý giọng nói, "
        "và Đoạn mã 4.2 trích trực tiếp đoạn kiểm tra phân quyền RBAC trên từng thiết bị đích trong bộ điều phối công cụ control_device."
    )
    rb.add_table(
        "Danh mục các nhóm hàm công cụ (Function Declarations) cấp cho dịch vụ Gemini 3.8 Live",
        ["Tên hàm công cụ", "Tham số cốt lõi", "Hành vi thực thi & Kiểm tra RBAC"],
        [
            (
                "control_device",
                "device_id, action",
                "Bật/tắt/mở/đóng ngay thiết bị đích (5 chấp hành đang lắp thật; kênh dự phòng vẫn giữ khóa schema) hoặc nhóm all_lights/all_devices sau khi kiểm tra RBAC Cấp 1/2/3.",
            ),
            (
                "schedule_action",
                "device_id, action, thời gian trễ / giờ đồng hồ, repeat",
                "Đặt bộ hẹn giờ đếm ngược hoặc lịch lặp theo chu kỳ (once/hourly/daily/weekly/monthly) vào bể TimersPool.",
            ),
            (
                "update_timer",
                "device_id, thao tác sửa/hủy, mốc thời gian mới",
                "Điều chỉnh giờ kích hoạt hoặc hủy bỏ hẹn giờ đang chờ mà không cần xóa tạo lại thủ công.",
            ),
            (
                "set_if_else_rule",
                "điều kiện cảm biến / thiết bị, chuỗi hành động, cooldown",
                "Tạo luật tự động hóa phản ứng cảm biến hoặc trạng thái liên động lưu vào bể RulesPool.",
            ),
            (
                "create_alias_rule & confirm_pending_action",
                "phrase, steps / quyết định xác nhận",
                "Dạy lệnh tùy chỉnh mới (xác nhận 1 lần khi ghi đè hoặc sửa lệnh trùng tên), lưu vào custom_commands.",
            ),
            (
                "execute_alias_rule",
                "phrase",
                "Đối khớp cụm từ lệnh tùy chỉnh đã lưu và thực thi ngay chuỗi thiết bị mà không hỏi xác nhận lại (chặn đối với Cấp 3).",
            ),
            (
                "read_sensors / query_knowledge_rag",
                "phạm vi thiết bị / câu hỏi tiếng Việt",
                "Đọc số liệu DHT11, độ ẩm đất, trạng thái lịch hẹn và tra cứu nhật ký tri thức.",
            ),
        ],
        col_widths_cm=[3.9, 4.4, 7.2],
        font_pt=9.4,
    )
    _embed_listing(rb, "be_voice_control")

    # --- 4.2.2 ---
    rb.add_h3("4.2.2. Điều khiển thiết bị, giám sát cảm biến và gói JSON rút gọn cho ESP8266")
    rb.add_para(
        "Máy chủ trung tâm v3.9.0 khởi chạy bằng Uvicorn ASGI trên cổng cục bộ 8088 tại điểm vào backend/server.py [5] và "
        "được phân tách rõ ràng thành các router FastAPI theo từng miền nghiệp vụ: routes_devices.py đảm nhiệm điều "
        "khiển thiết bị, tiếp nhận dữ liệu cảm biến và đồng bộ phần cứng ESP8266; routes_auth.py xử lý đăng nhập, "
        "mã OTP qua Gmail thật, quản lý tài khoản và mã PIN Chủ nhà; routes_qr.py và routes_guest.py phụ trách vòng đời "
        "mã QR động mời khách; routes_automation.py quản lý hai bể tự động hóa cùng lệnh tùy chỉnh; và routes_logs.py "
        "phục vụ truy vấn nhật ký kiểm toán cùng cơ sở tri thức RAG. Bảng 4.2 tổng hợp các nhóm giao diện lập trình chính."
    )
    rb.add_table(
        "Danh mục các nhóm giao diện lập trình API REST, WebSocket và SSE của máy chủ FastAPI v3.9.0",
        ["Nhóm API", "Đường dẫn tiêu biểu", "Tầng quyền", "Chức năng nghiệp vụ chính"],
        [
            (
                "Hệ thống & OTA APK",
                "GET /api/version, /api/health, /api/app/latest",
                "Công khai",
                "Trả phiên bản v3.9.0, tình trạng SQLite/STT/ESP8266 và metadata cập nhật OTA cho Android APK v1.4.",
            ),
            (
                "Thiết bị & Cảm biến",
                "GET /api/state, POST /api/device",
                "Cấp 1/2/3 hoặc X-Hardware-Key",
                "Trả snapshot lọc theo phiên (hoặc gói rút gọn 852–1.539 B cho ESP8266); điều khiển sau kiểm tra RBAC.",
            ),
            (
                "Đồng bộ Phần cứng",
                "POST /api/hardware/resync, /api/sound_sensor",
                "Khóa phần cứng / LAN",
                "Nhận telemetry DHT11, độ ẩm đất A0 và đồng bộ ngược sự kiện ngoại tuyến sau khi mất mạng.",
            ),
            (
                "Xác thực & Gmail OTP",
                "POST /api/auth/login, /otp, /forgot-password",
                "Công khai / Cấp 1",
                "Đăng nhập mật khẩu/OTP qua gws CLI (allowlist); quản lý tài khoản và mã PIN Chủ nhà.",
            ),
            (
                "Mã QR động Khách",
                "POST /api/qr/generate, /api/qr/claim",
                "Cấp 1 / Khách",
                "Sinh mã QR đổi chữ ký mỗi 10 giây, xác thực bắt tay 180 giây và thu hồi phiên khách tức thì.",
            ),
            (
                "Tự động hóa & Lệnh",
                "GET/POST /api/automation/*, /schedules",
                "Cấp 1 / Cấp 2",
                "Quản lý TimersPool, RulesPool, compound_rules và danh sách lệnh tùy chỉnh custom_commands.",
            ),
            (
                "Nhật ký & Thời gian thực",
                "GET /api/logs, WS /ws/live, GET /api/events",
                "Cấp 1 / Phiên hợp lệ",
                "Truy vấn audit_logs, kênh thoại Gemini 3.8 Live và luồng đồng bộ SSE [20].",
            ),
        ],
        col_widths_cm=[2.8, 4.4, 2.7, 5.6],
        font_pt=9.2,
    )
    rb.add_para(
        "Toàn bộ dữ liệu bền vững được lưu trữ trong cơ sở dữ liệu SQLite 3.54.1 chuẩn hóa dạng chuẩn 3 (3NF) gồm 26 bảng "
        "do mô-đun backend/db_migrations.py tự động khởi tạo và nâng cấp lược đồ. Em bật đồng thời PRAGMA journal_mode = WAL "
        "(Write-Ahead Logging) [6] để nhiều yêu cầu đọc trạng thái và kênh SSE diễn ra song song với giao dịch ghi nhật ký "
        "mà không phát sinh lỗi khóa tệp, cùng PRAGMA foreign_keys = ON để bảo đảm toàn vẹn khóa ngoại. "
        "Các bảng dữ liệu chia thành bốn cụm nghiệp vụ như minh họa ở Hình 4.3, gồm danh tính và bảo mật, thiết bị và cảm biến, "
        "tự động hóa và lệnh tùy chỉnh, và nhật ký kiểm toán cùng tri thức."
    )
    rb.add_figure(
        sw_dir / "sw_arch_db_erd.png",
        "Sơ đồ thực thể liên kết (ERD) cơ sở dữ liệu SQLite chuẩn hóa 3NF ở chế độ WAL",
        max_width_cm=14.4,
        max_height_cm=7.2,
        kind="diagram",
    )
    rb.add_para(
        "Một cải tiến kỹ thuật quan trọng trong quá trình tích hợp phần cứng thật (commit fc51bbb) là tối ưu kích thước "
        "phản hồi GET /api/state dành riêng cho ESP8266. Trước đây, việc trả về toàn bộ bản đồ client_seqs và metadata "
        "phiên khiến gói JSON phình lớn, gây thiếu bộ nhớ Heap và làm bộ giải mã ArduinoJson trên ESP8266 thất bại. "
        "Trong Đoạn mã 4.3, khi nhận tiêu đề X-Hardware-Key hợp lệ từ vi điều khiển, máy chủ lọc bỏ hoàn toàn các trường "
        "không cần thiết và chỉ trả gói rút gọn 852–1.539 B chứa revision_seq, server_connected, danh sách khóa ngoại tuyến "
        "và mảng {id, state}. Mọi thay đổi từ người dùng sau khi đi qua API điều khiển (Đoạn mã 4.4, luôn ép bypass_rbac=False) "
        "được phát sóng tức thời qua backend/realtime_hub.py bằng Server-Sent Events (SSE) [20] tới Web 3D và ứng dụng Android."
    )
    _embed_listing(rb, "be_hw_compact_state")
    _embed_listing(rb, "be_fastapi_device")

    # --- 4.2.3 ---
    rb.add_h3("4.2.3. Tự động hóa, hẹn giờ, lịch lặp và lệnh tùy chỉnh")
    rb.add_para(
        "Trong thực tế vận hành nhà thông minh, các tác vụ theo thời gian (ví dụ \"5 phút nữa tắt đèn phòng khách\" "
        "hoặc \"6 giờ sáng mỗi ngày bật máy bơm\") và các quy tắc phản ứng theo cảm biến (ví dụ \"nếu độ ẩm đất "
        "dưới 40% thì bật máy bơm tưới cây\") có vòng đời và cơ chế kích hoạt rất khác nhau. Nếu gộp chung vào một "
        "bảng duy nhất sẽ dễ phát sinh xung đột khi người dùng yêu cầu hủy lịch hẹn hoặc chỉnh sửa luật cảm biến. "
        "Vì vậy, bộ máy tự động hóa (backend/rule_engine.py) được thiết kế tách biệt thành hai bể độc lập: "
        "TimersPool (backend/engine/timers_pool.py) chuyên quản lý hẹn giờ đếm ngược một lần và lịch đồng hồ lặp "
        "(một lần, theo giờ, hàng ngày, hàng tuần, hàng tháng) với khả năng cập nhật hoặc hủy tức thì; còn RulesPool "
        "(backend/engine/rules_pool.py kết hợp compound_automation_rules) chuyên đánh giá điều kiện cảm biến hoặc "
        "tổ hợp đa điều kiện có kèm thời gian nghỉ chống bật/tắt liên tục (cooldown)."
    )
    rb.add_para(
        "Bên cạnh hẹn giờ và luật cảm biến, tính năng lệnh tùy chỉnh cho phép Chủ nhà và Thành viên tự định nghĩa "
        "khẩu lệnh ngữ cảnh theo thói quen riêng, chẳng hạn \"Chế độ đi ngủ\" hay \"Đọc sách\". Để vừa tránh ghi đè nhầm "
        "lệnh đã có do nghe sai, vừa không gây phiền hà khi sử dụng hằng ngày, khi phát hiện trùng tên chưa gắn cờ "
        "overwrite, hàm prepare_pending_mutation lưu bản nháp vào bảng pending_confirmations và hỏi người dùng xác nhận "
        "một lần duy nhất (Đoạn mã 4.5). Khi đã lưu trong custom_commands, mọi lần gọi sau đi thẳng qua execute_alias_rule "
        "(Đoạn mã 4.6) và thực thi ngay toàn bộ chuỗi thiết bị mà không hỏi xác nhận lại. Đối với Khách Cấp 3, cả quyền tạo "
        "lẫn quyền chạy lệnh tùy chỉnh đều bị chặn ở tầng máy chủ."
    )
    _embed_listing(rb, "be_custom_cmd_noreconfirm")
    _embed_listing(rb, "be_custom_cmd_run")

    # --- 4.2.4 ---
    rb.add_h3("4.2.4. Phân quyền 3 tầng (1/2/3), mã QR động và OTP Gmail thật")
    rb.add_para(
        "An ninh truy cập là một yêu cầu trọng tâm khi nhiều đối tượng cùng sử dụng chung ngôi nhà. Hệ thống áp "
        "dụng mô hình kiểm soát truy cập theo vai trò (RBAC) [9] ba tầng tuân theo nguyên tắc xác minh máy chủ của "
        "OWASP ASVS [12], được khóa cứng tại mô-đun backend/auth/tier_permissions.py (chỉ số tầng càng nhỏ thẩm quyền càng cao):"
    )
    rb.add_bullet(
        "Tầng 1 — Chủ nhà (ADMIN): ",
        "Toàn quyền điều khiển đủ 5 thiết bị chấp hành đang lắp thật (bao gồm hai thiết bị an ninh là cửa chính D1 và còi báo động D8), "
        "quản trị tài khoản thành viên, thiết lập mã PIN Chủ nhà, phát hành và thu hồi mã QR mời khách, "
        "tạo/sửa mọi lịch tự động hóa và xem toàn bộ nhật ký kiểm toán audit_logs.",
    )
    rb.add_bullet(
        "Tầng 2 — Thành viên gia đình (MEMBER): ",
        "Được phép điều khiển các thiết bị sinh hoạt đang lắp (đèn phòng khách D0, đèn phòng ngủ D4, máy bơm tưới cây D6; "
        "kênh dự phòng D7 giữ sẵn trong bảng quyền cho kịch bản mở rộng), đặt hẹn giờ và quản lý lệnh tùy chỉnh cá nhân, "
        "nhưng bị chặn thao tác đối với cửa chính, còi báo động, quản trị người dùng và nhật ký hệ thống.",
    )
    rb.add_bullet(
        "Tầng 3 — Khách (CHILD_GUEST): ",
        "Chỉ được phép bật/tắt đúng 2 thiết bị chiếu sáng (đèn phòng khách và đèn phòng ngủ) qua giao diện hoặc "
        "giọng nói cơ bản; mọi yêu cầu mở cửa, bật bơm, bật còi, tạo tự động hóa hay chạy lệnh tùy chỉnh đều bị "
        "máy chủ từ chối với mã HTTP 403 và ẩn hoàn toàn các thẻ thiết bị ngoài quyền hạn trên giao diện.",
    )
    rb.add_para(
        "Đoạn mã 4.7 thể hiện hàm kiểm tra quyền điều khiển can_control_device và hàm lọc danh sách thiết bị hiển "
        "thị devices_visible_for_tier. Việc dùng chung một nguồn quy định duy nhất trên máy chủ giúp ngăn chặn triệt "
        "để trường hợp người dùng gọi thẳng API hoặc dùng câu nói đánh lừa trợ lý để vượt quyền."
    )
    _embed_listing(rb, "be_rbac_check_fn")
    rb.add_para(
        "Đối với xác thực lớp hai và đặt lại mật khẩu, hệ thống tích hợp gửi mã OTP 6 số tới địa chỉ Gmail thật thông qua "
        "công cụ gws CLI được giới hạn nghiêm ngặt bởi danh sách cho phép REAL_EMAIL_ALLOWLIST cấu hình trong tệp .env.production "
        "(tự động nạp lại mỗi lần khởi động lại dịch vụ headless trong commit fc51bbb). Cơ chế này bảo đảm không lộ mật khẩu SMTP "
        "trong mã nguồn, đồng thời hiển thị rõ thông báo lỗi phía giao diện nếu quá trình gửi OTP gặp sự cố."
    )
    rb.add_para(
        "Để giải quyết tình huống có người thân hoặc bạn bè ghé thăm nhà trong thời gian ngắn mà không cần tạo tài "
        "khoản lâu dài hay chia sẻ mật khẩu tài khoản chính, em thiết kế luồng mời Khách Cấp 3 bằng mã QR "
        "động trong backend/auth/qr_totp_mixin.py. Chỉ Chủ nhà Cấp 1 mới có quyền bấm sinh mã QR kèm thời hạn sử "
        "dụng tùy chọn (1 ngày, 2 ngày, 1 tuần, 1 tháng hoặc 1 năm). Mã QR trên màn hình Chủ nhà tự động xoay vòng "
        "chữ ký HMAC-SHA256 theo chuẩn TOTP RFC 6238 [10] chu kỳ đúng 10 giây (Đoạn mã 4.8). Khi khách quét mã, máy chủ "
        "kiểm tra token trong cửa sổ bắt tay tối đa 180 giây (18 chu kỳ 10 giây) và đánh dấu ngay vào tập used_qr_tokens "
        "theo cơ chế dùng một lần (Single-Use Token) để chống chụp màn hình phát lại. Chủ nhà có thể bấm thu hồi phiên khách "
        "bất kỳ lúc nào để vô hiệu hóa token và ngắt tức thì kết nối WebSocket đang mở."
    )
    _embed_listing(rb, "be_qr_totp")

    # --- 4.2.5 ---
    rb.add_h3("4.2.5. Chế độ hoạt động ngoại tuyến (Offline Mode)")
    rb.add_para(
        "Để hệ thống không rơi vào trạng thái nguy hiểm khi đứt cáp Internet hoặc máy chủ laptop tắt nguồn, "
        "em xây dựng hợp đồng hành vi ngoại tuyến thống nhất giữa máy chủ (backend/engine/offline_contract.py) "
        "và firmware vi điều khiển (firmware/esp8266_smarthome/offline_fsm.h và offline_safety_config.h). "
        "Khi ESP8266 phát hiện mất kết nối Wi-Fi hoặc mất nhịp tim (heartbeat chu kỳ 3 giây) với máy chủ, "
        "máy trạng thái ngoại tuyến (OfflineFsm) chuyển sang thử kết nối lại không chặn theo hàm mũ "
        "(1 s → 2 s → 4 s → 8 s → 16 s → tối đa 30 s) nhằm tránh treo bộ đếm Watchdog. Trong suốt thời gian khởi động, "
        "mất Wi-Fi hoặc mất máy chủ, LED đỏ D4 STS (SD3/GPIO10 + R11 220 Ω) sáng liên tục và chỉ tắt khi cả Wi-Fi "
        "lẫn máy chủ đều ổn định."
    )
    rb.add_para(
        "Chỉ sau khi mất kết nối thực sự đủ WIFI_AP_FALLBACK_AFTER_MS = 15000 ms (15 giây — tránh kích nhầm trong lúc mạch mới khởi động "
        "3–7 giây đầu), ESP8266 mới kích hoạt SoftAP dự phòng SmartHome-Offline-AP, mở máy chủ HTTP cục bộ cổng 80 (/offline/cmd, /offline/status) "
        "và cho phép chế độ tự tưới theo cảm biến độ ẩm đất (soil_auto_offline: bật < 40%, tắt ≥ 70%). "
        "Bộ hẹn giờ an toàn tickSafetyTimers() đã vá lỗi tràn số 32-bit millis() (commit fc51bbb) bảo đảm ngắt cứng bơm sau tối đa 120 giây "
        "và còi báo động sau tối đa 30 giây. Đặc biệt, ngay tầng firmware áp đặt quy tắc khóa cứng an ninh (Addendum A3): "
        "khi chuyển sang ngoại tuyến, cửa chính tự động đóng về 0° (xung 500 µs) và mọi yêu cầu mở cửa chính đều bị hàm canSetMainDoor() "
        "từ chối tuyệt đối (HTTP 403). Mọi thay đổi vật lý ngoại tuyến được lưu vào vòng đệm OfflineEventRing (16 phần tử) "
        "và tự đồng bộ ngược qua POST /api/hardware/resync khi mạng phục hồi."
    )
    rb.add_para(
        "Bảng 4.3 tóm tắt đầy đủ ranh giới chức năng ngoại tuyến (không hỗ trợ giọng nói, RBAC 3 tầng hay tạo lịch mới khi ngoại tuyến) "
        "và Hình 4.4 minh họa máy trạng thái Offline FSM."
    )
    rb.add_table(
        "Tổng hợp phạm vi hoạt động và giới hạn an toàn ở chế độ ngoại tuyến (Offline Mode)",
        ["Nhóm chức năng / Cơ chế", "Trạng thái khi ngoại tuyến", "Chi tiết thực thi tại HEAD 0961f57"],
        [
            (
                "Điều khiển cục bộ đèn, bơm, còi & đóng cửa",
                "Hoạt động (HTTP LAN :80)",
                "SoftAP SmartHome-Offline-AP sau 15 s mất Wi-Fi + ESP8266WebServer (/offline/cmd, /offline/status).",
            ),
            (
                "Tự bảo vệ bơm tưới & còi báo động",
                "Hoạt động độc lập trên MCU",
                "soil_auto_offline chỉ bật sau ≥ 15 s ngoại tuyến (<40% bật, ≥70% tắt); cắt cứng bơm ≤ 120 s, còi ≤ 30 s (đã vá tràn millis).",
            ),
            (
                "LED trạng thái D4 STS, kết nối lại & resync",
                "Hoạt động tự động",
                "LED đỏ SD3/GPIO10 sáng khi mất Wi-Fi/Server (kiểm tra bằng STATUS_LED_ON/OFF/AUTO); backoff 1..30 s; POST /api/hardware/resync.",
            ),
            (
                "Mở cửa chính (main_door → OPEN)",
                "Bị khóa cứng (HTTP 403)",
                "Cấm tuyệt đối tại canSetMainDoor() (Addendum A3); tự đóng cửa về 0° (500 µs) khi mất kết nối.",
            ),
            (
                "Nhận dạng giọng nói (Web/App)",
                "Không hoạt động",
                "ESP8266 không có xử lý tiếng nói cục bộ; trợ lý Gemini 3.8 Live yêu cầu kết nối Internet.",
            ),
            (
                "Lệnh tùy chỉnh, hẹn giờ mới & RBAC 3 tầng",
                "Vô hiệu hóa ngoại tuyến",
                "Các cờ chính sách đặt false trên ESP8266; trả thông báo từ chối tiếng Việt chuẩn khi ngoại tuyến.",
            ),
        ],
        col_widths_cm=[3.8, 3.3, 8.4],
        font_pt=9.2,
    )
    rb.add_figure(
        sw_dir / "sw_arch_offline_fsm.png",
        "Quy trình nạp cấu hình Wi-Fi LittleFS và Máy trạng thái ngoại tuyến (Offline FSM A1–A4)",
        max_width_cm=14.4,
        max_height_cm=7.0,
        kind="diagram",
    )

    # ===== 4.3 GIAO DIỆN WEB 3D, ỨNG DỤNG ANDROID v1.4 VÀ THIẾT KẾ VỎ 3D THAM CHIẾU =====
    rb.add_h2("4.3. Giao diện Web 3D, ứng dụng Android v1.4 và thiết kế vỏ 3D tham chiếu")

    rb.add_h3("4.3.1. Giao diện Web 3D, /view3d và ứng dụng Android v1.4")
    rb.add_para(
        "Giao diện Web đặt trong thư mục web/ sử dụng hoàn toàn tiếng Việt, hỗ trợ chế độ Sáng/Tối và bố cục đáp ứng "
        "từ máy tính tới điện thoại. Hệ thống gồm các trang: Tổng quan 3D (/), khung xem 3D nhẹ /view3d tối ưu cho WebView "
        "(thêm tại commit 1a5eca9), Tự động hóa (/automation), Xác thực và Phân quyền (/auth), tra cứu đấu nối (/wokwi), "
        "Nhật ký kiểm toán (/logs, chỉ Chủ nhà Cấp 1) và Cổng cài đặt ứng dụng (/app). Điểm nhấn trực quan là mô hình song sinh số 3D "
        "dựng bằng Three.js [3] đồng bộ trạng thái đèn, cánh cửa xoay 0°–90° khớp servo SG90, bơm nước và thông số cảm biến theo thời gian thực."
    )
    rb.add_para(
        "Song song với bản Web, ứng dụng di động Android thuần trong thư mục app/ (mã gói vn.edu.hust.seee.smarthome, "
        "phát hành bản v1.4, versionCode: 5, dung lượng 15.955.832 B, hỗ trợ từ Android 8.0 / minSdk 26) được phát triển bằng Kotlin "
        "và Jetpack Compose Material 3 [4]. Từ bản v1.2 đến v1.4, ứng dụng đã được bổ sung ba cải tiến thực tiễn quan trọng: "
        "(1) bộ cập nhật OTA ngay trong ứng dụng kết nối GET /api/app/latest (kiểm tra mã băm SHA-256 trước khi cài); "
        "(2) nút Xem 3D mở trực tiếp trang nhẹ /view3d trong WebView; và (3) sửa triệt để lỗi tự bật/tắt hoàn tác công tắc (stale_ignored) "
        "trên bản v1.4 (commit 57d49fe) bằng cách sinh client_id mới mỗi lần mở ứng dụng và bù lệch đồng hồ client_ts_ms "
        "giữa điện thoại với máy chủ trong DeviceSyncReconciler.kt và SnapshotParser.kt. Giao diện chính giữ bốn thẻ dưới đáy: "
        "Trang chủ, Thiết bị, Giọng nói (PCM 16 kHz / Aoede 24 kHz) và Tài khoản (máy quét mã QR động 10 giây)."
    )

    rb.add_h3("4.3.2. Thiết kế cơ khí vỏ mô hình 3D tham chiếu")
    rb.add_para(
        "Nhằm chuẩn bị phương án bảo vệ cơ khí và định vị cố định các cụm linh kiện khi vận chuyển trình diễn, "
        "em thiết kế bộ vỏ mô hình ngôi nhà vật liệu nhựa PLA (đế phẳng 280 × 217 mm, lắp mộng tự khóa không dùng ốc kim loại, "
        "xuất G-code tối ưu qua PrusaSlicer [22] cho bàn in 220 × 220 mm). Bo mạch trung tâm PCB Hub DIY v3.1 (100 × 80 mm) "
        "và các thiết bị hiện có được bố trí gọn trong đế kỹ thuật, cửa chính dẫn động trực tiếp bởi servo SG90 trên khung cửa, "
        "đầu dò độ ẩm đất YL-69 và bơm 5V đưa ra ngoài chậu cây thực nghiệm. Thiết kế vỏ giữ sẵn khoảng trống dự phòng "
        "để có thể lắp bổ sung các mô-đun mở rộng (như cụm âm thanh trên các cổng J9–J12, J15) nếu cần nâng cấp về sau. "
        "Hình 4.5 thể hiện thiết kế cơ khí vỏ mô hình 3D tham chiếu."
    )
    rb.add_figure(
        diag_dir / "house_3d_assembled_clean.png",
        "Thiết kế vỏ mô hình 3D tham chiếu (dự phòng mở rộng)",
        max_width_cm=13.2,
        max_height_cm=7.8,
        kind="3d_model",
    )

    # ===== 4.4 SO SÁNH VỚI CÁC SẢN PHẨM NHÀ THÔNG MINH HIỆN CÓ =====
    rb.add_h2("4.4. So sánh với các sản phẩm nhà thông minh hiện có")
    rb.add_para(
        "Để đánh giá khách quan vị trí kỹ thuật, điểm mạnh cũng như các giới hạn còn tồn tại của đề tài, em tiến "
        "hành đối chiếu hệ thống đồ án với sáu nền tảng nhà thông minh thương mại phổ biến gồm Google Home [23], "
        "Amazon Alexa [24], Xiaomi Mi Home [25], Tuya / Smart Life [26], Lumi SmartHome [27] và Bkav SmartHome [28]. "
        "Toàn bộ đặc tính trong Bảng 4.4 được tổng hợp theo tài liệu chính thức của các nhà sản xuất và kiểm chứng lại "
        "đến tháng 01/2027."
    )
    rb.add_table(
        "So sánh hệ thống đồ án với các sản phẩm nhà thông minh thương mại hiện có (cập nhật 01/2027)",
        [
            "Sản phẩm",
            "Tiếng Việt tự nhiên",
            "Chi phí",
            "Điều khiển cục bộ",
            "Lệnh tùy chỉnh",
            "Phân quyền / vai trò",
            "Ghi chú",
        ],
        [
            (
                "Google Home [23]",
                "Tiếng Việt hỗ trợ trên ứng dụng di động; loa Nest/Gemini for Home chưa hỗ trợ chính thức tiếng Việt bản địa trên phần cứng.",
                "Miễn phí ứng dụng; chi phí mua loa thông minh và thiết bị tương thích theo hãng.",
                "Có (qua Matter/Thread cho một số thiết bị); suy luận giọng nói phụ thuộc đám mây.",
                "Có (Household Automations và Personal Routines cấu hình trên ứng dụng).",
                "2 nhóm chính: Admin và Member; hỗ trợ trẻ em qua Family Link.",
                "Hệ sinh thái quốc tế rộng, hỗ trợ chuẩn Matter mạnh.",
            ),
            (
                "Amazon Alexa [24]",
                "Chưa hỗ trợ tiếng Việt bản địa (ưu tiên Anh, Tây Ban Nha, Pháp, Đức, Nhật...).",
                "Miễn phí ứng dụng; cần mua loa Echo và thiết bị tương thích.",
                "Có mức cục bộ cho thiết bị Matter/Thread qua Echo hỗ trợ; giọng nói qua đám mây.",
                "Có (Alexa Routines theo câu nói ngôn ngữ hỗ trợ, lịch hoặc cảm biến).",
                "Chia sẻ hộ gia đình qua Amazon Household.",
                "Thư viện kỹ năng (Skills) lớn ở thị trường quốc tế.",
            ),
            (
                "Xiaomi Mi Home [25]",
                "Ứng dụng có tiếng Việt; giọng nói tiếng Việt cần liên kết trợ lý ngoài (XiaoAI nội địa dùng tiếng Trung).",
                "Phân khúc phổ thông; chi phí tùy cảm biến, công tắc và Hub.",
                "Có (tự động hóa cục bộ khi trang bị Xiaomi Smart Home Hub 2).",
                "Có (Smart Scenes theo lịch, cảm biến hoặc chạm trên ứng dụng).",
                "Chia sẻ nhà (Home Sharing) và chia sẻ từng thiết bị theo tài khoản Xiaomi.",
                "Danh mục phần cứng đa dạng, dễ mở rộng.",
            ),
            (
                "Tuya / Smart Life [26]",
                "Giao diện tiếng Việt; điều khiển giọng nói chủ yếu qua liên kết Google Assistant hoặc Alexa.",
                "Phân khúc phổ thông rộng; nhiều hãng giá thấp dùng chung nền tảng.",
                "Có liên kết cục bộ (Local Linkage) với cổng Zigbee / Multi-Mode Gateway.",
                "Có (kịch bản Tap-to-Run và tự động hóa điều kiện trên Smart Life).",
                "Phân vai: Home Owner, Administrator, Common Member và chia sẻ thiết bị.",
                "Nền tảng mở phổ biến nhất ở phân khúc Wi-Fi/Zigbee giá rẻ.",
            ),
            (
                "Lumi SmartHome [27]",
                "Có hỗ trợ tiếng Việt qua loa OLLI MAIKA và liên kết Google Assistant, Siri, Alexa.",
                "Giải pháp thương mại trung–cao cấp; báo giá theo cấu hình công trình.",
                "Vận hành theo hạ tầng thiết bị chuyên dụng và ứng dụng Lumi Life+.",
                "Có (kịch bản Đi ngủ, Về nhà, Tiếp khách... trên ứng dụng).",
                "Có quản lý phân quyền người dùng và mã PIN trên Lumi Life+.",
                "Thương hiệu Việt Nam có mạng lưới lắp đặt, tải 220V chuẩn.",
            ),
            (
                "Bkav SmartHome [28]",
                "Có hỗ trợ giọng nói tiếng Việt 3 miền và tích hợp MAIKA, Google Assistant, Alexa.",
                "Giải pháp thương mại cao cấp; báo giá trọn gói theo công trình.",
                "Bộ điều khiển trung tâm chuyên dụng đồng bộ với bảng điều khiển và ứng dụng.",
                "Có (kịch bản ngữ cảnh và gợi ý thói quen).",
                "Hỗ trợ cá nhân hóa và phân quyền quản trị theo thành viên.",
                "Tối ưu cho biệt thự, nhà ở cao cấp thương mại.",
            ),
            (
                "Hệ thống đồ án (nguyên mẫu thật)",
                "Hội thoại tiếng Việt tự nhiên nhiều lượt qua Gemini 3.8 Live (Aoede) trên Web/App, chống vọng loa AI.",
                "Nguyên mẫu tự lắp linh kiện ESP8266 chi phí thấp; phí API giọng nói tính theo lưu lượng.",
                "SoftAP + LAN HTTP :80 sau 15 s mất mạng; tự tưới ≤120 s, còi ≤30 s, khóa cửa 0°, LED D4 STS.",
                "Dạy lệnh tùy chỉnh bằng lời nói (hỏi xác nhận khi trùng/ghi đè, chạy ngay không hỏi lại).",
                "RBAC 3 tầng khóa cứng phía server + QR động TOTP 10 s, thu hồi tức thì + OTP Gmail thật.",
                "Nguyên mẫu 5V DC đã hàn chạy thật (5 chấp hành, 2 cảm biến); chưa chứng nhận 220V AC.",
            ),
        ],
        col_widths_cm=[2.0, 2.5, 2.1, 2.3, 2.2, 2.3, 2.1],
        font_pt=8.2,
    )
    rb.add_para(
        "Từ Bảng 4.4 có thể thấy các nền tảng thương mại quốc tế và Việt Nam vượt trội về quy mô hệ sinh thái thiết bị, "
        "tải công suất 220V AC và dịch vụ bảo hành. Ở góc độ một đề tài tốt nghiệp kỹ thuật, hệ thống của em giải quyết tập trung "
        "ba bài toán thực tiễn: (1) hội thoại tiếng Việt tự nhiên nhiều lượt kèm dạy lệnh tùy chỉnh trực tiếp bằng lời nói; "
        "(2) phân quyền RBAC ba tầng khóa cứng phía máy chủ kết hợp mời khách tạm thời bằng mã QR động TOTP 10 giây dùng một lần "
        "và OTP Gmail thật; và (3) kiến trúc mở, tự chủ dữ liệu cục bộ kèm bảo vệ phần cứng ngoại tuyến khóa cứng cửa chính "
        "tại tầng vi điều khiển. Giới hạn rõ ràng là nguyên mẫu đang chạy ở mức 5V DC, giọng nói tự nhiên vẫn cần kết nối Internet "
        "và chưa có chứng nhận an toàn điện công nghiệp 220V AC."
    )

    # ===== 4.5 KẾT LUẬN CHƯƠNG 4 =====
    rb.add_h2("4.5. Kết luận Chương 4")
    rb.add_para(
        "Chương 4 đã trình bày hoàn chỉnh kiến trúc vận hành và cách thức triển khai từng phân hệ của hệ thống nhà thông minh "
        "tại HEAD 0961f57 / APK v1.4: luồng xử lý giọng nói Gemini 3.8 Live và whisper_small, API FastAPI v3.9.0 kèm gói "
        "GET /api/state rút gọn cho ESP8266, SQLite 3.54.1 WAL (26 bảng), hai bể tự động hóa và lệnh tùy chỉnh, RBAC ba tầng "
        "với QR động TOTP 10 giây và Gmail OTP thật, chế độ ngoại tuyến an toàn đã vá lỗi tràn millis() và trễ 15 s cho máy bơm, "
        "giao diện Web 3D (/view3d), ứng dụng Android v1.4 bù lệch đồng hồ và cập nhật OTA, cùng bảng so sánh sáu nền tảng thương mại. "
        "Trong Chương 5, em sẽ trình bày kết quả thực nghiệm trên mạch phần cứng đã hàn, kết quả kiểm thử tự động và đánh giá tổng thể hệ thống."
    )
