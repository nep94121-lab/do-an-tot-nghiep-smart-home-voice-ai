"""Bộ Xây Dựng Prompt Hệ Thống & Cấu Hình Live Gemini 3.8 (Prompt Builder).

Chức năng:
1. Định nghĩa 20 Function Declarations cho Gemini 3.8 Live API.
2. Xây dựng Dynamic System Instruction thích ứng theo RBAC 3 Tầng và tình trạng thực tế của ngôi nhà.
3. 4 Bức tường lửa bảo vệ AI: Vietnamese Prompt Guard, Filler Sound Guard, Domain Guard, Concise Actuation.
4. Cấu hình Live Connect Config (Audio 24kHz, Voice 'Aoede', VAD sensitivity).
"""

from __future__ import annotations

import os
from typing import Any
from google.genai import types

from backend.live.tts_rejection_vi import AOEDE_VOICE_NAME
from backend.rule_engine import SmartHomeEngine

DEVICE_ENUM = [
    "main_door",
    "living_room_light",
    "bedroom_light",
    "garden_pump",
    "alarm_siren",
    "speaker_amp",
    "all_lights",
    "all_devices",
]
ACTION_ENUM = ["open", "close", "turn_on", "turn_off"]

fn_control_device = types.FunctionDeclaration(
    name="control_device",
    description=(
        "Bật/tắt hoặc mở/đóng thiết bị trong nhà NGAY LẬP TỨC sau khi kiểm tra phân quyền phía server. "
        "KHÔNG hỏi xác nhận trước với lệnh bật/tắt/mở/đóng trực tiếp; sau khi thực thi chỉ báo ngắn gọn bằng tiếng Việt (VD: 'Đã mở cửa chính.', 'Đã bật đèn phòng khách.')."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "device_id": {
                "type": "STRING",
                "enum": DEVICE_ENUM,
                "description": (
                    "Mã thiết bị: main_door (cửa chính), living_room_light (đèn phòng khách), "
                    "bedroom_light (đèn phòng ngủ), garden_pump (máy bơm tưới cây), "
                    "alarm_siren (còi báo động), speaker_amp (nguồn mạch loa PAM8403), "
                    "all_lights (tất cả đèn), all_devices (tất cả thiết bị)."
                ),
            },
            "action": {
                "type": "STRING",
                "enum": ACTION_ENUM,
                "description": "Hành động: open (mở), close (đóng), turn_on (bật), turn_off (tắt).",
            },
        },
        "required": ["device_id", "action"],
    },
)

fn_schedule_action = types.FunctionDeclaration(
    name="schedule_action",
    description=(
        "Đặt hẹn giờ để bật/tắt/mở/đóng thiết bị:\n"
        "- MẶC ĐỊNH HẸN GIỜ 1 LẦN (`repeat='once'`): chạy xong 1 lần là tự dừng.\n"
        "- Khi người dùng nói 'hàng ngày'/'mỗi ngày' -> `repeat='daily'`; 'hàng tuần'/'mỗi tuần' -> `repeat='weekly'`; 'hàng giờ' -> `repeat='hourly'`; 'hàng tháng' -> `repeat='monthly'`.\n"
        "- Hẹn đếm ngược ('10 giây nữa'): truyền `seconds`/`minutes`/`hours`, để trống `vn_time_ampm=''` và `vn_date=''`.\n"
        "- Hẹn giờ có AM/PM ('8:00 AM', '8:00 PM'): truyền `vn_time_ampm='8:00 PM'`.\n"
        "- Hẹn giờ KHÔNG nói AM/PM ('8:00'): truyền `vn_time_ampm='8:00'` (hệ thống tự đặt cả 8:00 AM và 8:00 PM).\n"
        "- Hẹn kèm ngày/tháng ('ngày 25/10', 'ngày mai'): truyền `vn_date='25/10'`."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "device_id": {"type": "STRING", "enum": DEVICE_ENUM},
            "action": {"type": "STRING", "enum": ACTION_ENUM},
            "hours": {"type": "NUMBER", "description": "Số giờ đếm ngược (chỉ dùng khi nói '... giờ nữa')."},
            "minutes": {"type": "NUMBER", "description": "Số phút đếm ngược (chỉ dùng khi nói '... phút nữa')."},
            "seconds": {"type": "NUMBER", "description": "Số giây đếm ngược (chỉ dùng khi nói '... giây nữa')."},
            "vn_time_ampm": {
                "type": "STRING",
                "description": (
                    "Mốc giờ đồng hồ (VD: '8:00 AM', '8:00 PM', hoặc '8:00' nếu người dùng không nói AM/PM). "
                    "BẮT BUỘC ĐỂ TRỐNG '' nếu người dùng hẹn theo giây/phút/giờ đếm ngược."
                ),
            },
            "vn_date": {
                "type": "STRING",
                "description": "Ngày/tháng nếu người dùng có nói rõ (VD: '25/10', 'ngày mai'). BẮT BUỘC ĐỂ TRỐNG '' nếu người dùng không nhắc tới ngày.",
            },
            "repeat": {
                "type": "STRING",
                "enum": ["once", "daily", "weekly", "hourly", "monthly"],
                "description": "Mặc định 'once' (chỉ chạy 1 lần rồi dừng). Chọn 'daily' (hàng ngày), 'weekly' (hàng tuần), 'hourly' (hàng giờ), 'monthly' (hàng tháng) khi người dùng nói lặp lại.",
            },
        },
        "required": ["device_id", "action"],
    },
)

fn_update_timer = types.FunctionDeclaration(
    name="update_timer",
    description=(
        "Sửa đổi thời gian/hành động của một bộ hẹn giờ đang chạy hoặc hủy hẹn giờ "
        "(VD: 'Sửa lại hẹn giờ tắt đèn thành 15 giây nữa', 'Đổi hẹn giờ máy bơm sang 8:00 PM', 'Hủy hẹn giờ nguồn mạch loa')."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "device_id": {"type": "STRING", "enum": DEVICE_ENUM},
            "operation": {
                "type": "STRING",
                "enum": ["modify", "cancel"],
                "description": "modify (sửa lại thời gian hẹn giờ) hoặc cancel (hủy bỏ hẹn giờ).",
            },
            "new_action": {"type": "STRING", "enum": ACTION_ENUM},
            "hours": {"type": "NUMBER", "description": "Số giờ đếm ngược mới."},
            "minutes": {"type": "NUMBER", "description": "Số phút đếm ngược mới."},
            "seconds": {"type": "NUMBER", "description": "Số giây đếm ngược mới."},
            "vn_time_ampm": {
                "type": "STRING",
                "description": "Mốc giờ đồng hồ mới (VD: '8:00 AM', '8:00 PM', hoặc '8:00' cho cả AM và PM).",
            },
            "vn_date": {
                "type": "STRING",
                "description": "Ngày/tháng mới nếu người dùng có nói rõ (VD: '25/10', 'ngày mai').",
            },
            "repeat": {
                "type": "STRING",
                "enum": ["once", "daily", "weekly", "hourly", "monthly"],
                "description": "Mặc định 'once' (1 lần rồi dừng). Chọn 'daily'/'weekly'/'hourly'/'monthly' nếu người dùng nói lặp lại.",
            },
        },
        "required": ["device_id", "operation"],
    },
)

fn_set_word_mapping = types.FunctionDeclaration(
    name="set_word_mapping",
    description=(
        "ĐỔI TỪ (Word / Vocabulary Mapping): Khi người dùng muốn đổi tên gọi của một thiết bị hoặc một từ hành động "
        "(VD: 'Từ giờ gọi nguồn mạch loa là loa chính', 'Gọi cửa chính là cổng rồng', 'Từ khởi động nghĩa là bật')."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "custom_word": {
                "type": "STRING",
                "description": "Từ hoặc tên gọi mới do người dùng đặt (VD: 'loa chính', 'cổng rồng', 'khởi động').",
            },
            "target_meaning": {
                "type": "STRING",
                "description": "Thiết bị hoặc hành động gốc tương ứng (VD: 'speaker_amp (Nguồn mạch loa PAM8403)', 'main_door (Cửa chính)', 'turn_on (Bật)').",
            },
        },
        "required": ["custom_word", "target_meaning"],
    },
)

fn_create_alias_rule = types.FunctionDeclaration(
    name="create_alias_rule",
    description=(
        "TẠO MỚI KHẨU LỆNH / GÁN LỆNH RIÊNG: Chỉ dùng khi người dùng TẠO/DẠY/THÊM khẩu lệnh mới "
        "cho 1 hay nhiều thiết bị. Nếu người dùng muốn SỬA/CHỈNH SỬA/CẬP NHẬT lệnh đã tồn tại "
        "(VD: 'Sửa lệnh đi ngủ thành ...'), PHẢI gọi `edit_custom_command`. "
        "Thực thi ngay (KHÔNG hỏi xác nhận) và đọc ngắn gọn `exact_spoken_reply`."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "phrase": {
                "type": "STRING",
                "description": "Khẩu lệnh bằng tiếng Việt (VD: 'vừng ơi mở ra', 'chế độ đi ngủ').",
            },
            "target_devices_csv": {
                "type": "STRING",
                "description": "Danh sách mã thiết bị cách nhau dấu phẩy (VD: 'main_door' hoặc 'living_room_light,main_door').",
            },
            "target_actions_csv": {
                "type": "STRING",
                "description": "Danh sách hành động tương ứng cách nhau dấu phẩy (VD: 'open' hoặc 'turn_off,close').",
            },
        },
        "required": ["phrase", "target_devices_csv", "target_actions_csv"],
    },
)

fn_execute_alias_rule = types.FunctionDeclaration(
    name="execute_alias_rule",
    description=(
        "Chạy NGAY LẬP TỨC một khẩu lệnh / kịch bản đã lưu trước đó (KHÔNG hỏi xác nhận trước). "
        "Tự động kiểm tra phân quyền, đổi trạng thái thiết bị, kích hoạt luật IF-ELSE liên quan và chỉ báo ngắn gọn kết quả."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "phrase": {
                "type": "STRING",
                "description": "Khẩu lệnh cần kích hoạt.",
            },
        },
        "required": ["phrase"],
    },
)

fn_set_if_else_rule = types.FunctionDeclaration(
    name="set_if_else_rule",
    description=(
        "Thiết lập LIÊN KẾT / LUẬT TỰ ĐỘNG IF-THEN giữa các thiết bị hoặc cảm biến (VD: 'khi mở cửa chính thì bật đèn phòng khách', 'khi đất khô thì bật bơm', 'khi có tiếng động lớn thì bật còi'). "
        "Chỉ điền `else_device_id` khi người dùng nói rõ vế ngược lại. "
        "Khi gọi tool, server kiểm tra phân quyền (Cấp 2 cần được Cấp 1 cấp quyền liên kết) rồi lưu ngay (KHÔNG hỏi xác nhận) và trả `exact_spoken_reply`."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "when_device_id": {
                "type": "STRING",
                "enum": DEVICE_ENUM[:6] + ["soil_sensor", "sound_sensor"],
            },
            "when_state": {
                "type": "STRING",
                "enum": ["ON", "OFF", "OPEN", "CLOSED", "DRY", "WET", "LOUD", "QUIET"],
                "description": "Trạng thái điều kiện IF của thiết bị hoặc cảm biến nguồn (ON, OFF, OPEN, CLOSED, DRY, WET, LOUD, QUIET).",
            },
            "then_device_id": {"type": "STRING", "enum": DEVICE_ENUM[:6]},
            "then_action": {"type": "STRING", "enum": ACTION_ENUM},
            "delay_seconds": {
                "type": "NUMBER",
                "description": "Độ trễ (giây) trước khi thực thi nhánh THEN (mặc định 0 = làm ngay lập tức).",
            },
            "else_device_id": {
                "type": "STRING",
                "description": "(Tùy chọn) BẮT BUỘC ĐỂ TRỐNG '' nếu người dùng chỉ nói 1 chiều. Chỉ điền khi người dùng nói rõ cả vế ngược lại.",
            },
            "else_action": {
                "type": "STRING",
                "description": "(Tùy chọn) BẮT BUỘC ĐỂ TRỐNG '' nếu người dùng chỉ nói 1 chiều. Chỉ điền khi người dùng nói rõ cả vế ngược lại.",
            },
            "evaluate_now": {
                "type": "BOOLEAN",
                "description": "True nếu chỉ muốn kiểm tra trạng thái hiện tại và chạy 1 lần ngay lập tức; False (mặc định) nếu lưu làm luật tự động.",
            },
        },
        "required": ["when_device_id", "when_state", "then_device_id", "then_action"],
    },
)

fn_query_pools = types.FunctionDeclaration(
    name="query_pools",
    description=(
        "Truy vấn thông tin 2 BỂ hoặc hỏi lệnh của 1 thiết bị:\n"
        "- `query_type='timers'`: Khi hỏi đang có bao nhiêu lịch hẹn giờ, là những lịch nào.\n"
        "- `query_type='rules'`: Khi hỏi đang có những luật/đổi từ/đổi lệnh nào.\n"
        "- `query_type='device_command'` kèm `target_device_id`: Khi hỏi lệnh của 1 thiết bị (VD: 'Lệnh mở cửa là như nào?' -> target_device_id='main_door').\n"
        "- `query_type='all'`: Khi hỏi tổng quan cả 2 bể."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "query_type": {
                "type": "STRING",
                "enum": ["timers", "rules", "device_command", "all"],
                "description": "Loại thông tin cần hỏi: 'timers' (hẹn giờ), 'rules' (luật/đổi từ/đổi lệnh), 'device_command' (hỏi lệnh của 1 thiết bị), hoặc 'all' (cả 2 bể).",
            },
            "target_device_id": {
                "type": "STRING",
                "description": "Mã thiết bị nếu người dùng hỏi lệnh của thiết bị cụ thể (VD: 'main_door' khi hỏi 'lệnh mở cửa là như nào?').",
            },
        },
    },
)

fn_query_knowledge_rag = types.FunctionDeclaration(
    name="query_knowledge_rag",
    description=(
        "Truy xuất Bể Tri Thức RAG (sử dụng Google Embedding `gemini-embedding-001`) khi người dùng hỏi:\n"
        "- 'Bạn là ai?', 'Bạn tên gì?'\n"
        "- 'Bạn được ai tạo ra?', 'Ai làm ra bạn?'\n"
        "- 'Bạn được làm những gì?', 'Bạn có thể làm những gì?', 'Chức năng của bạn là gì?'\n"
        "- Hoặc hỏi về giới hạn quyền hạn, số lượng thiết bị phần cứng trong nhà."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "question": {
                "type": "STRING",
                "description": "Câu hỏi nguyên văn của người dùng (VD: 'Bạn là ai và được ai tạo ra?').",
            },
        },
        "required": ["question"],
    },
)

fn_request_factory_reset = types.FunctionDeclaration(
    name="request_factory_reset",
    description=(
        "Yêu cầu xác nhận trước khi đặt lại. Chỉ dùng scope='all' cho khôi phục cài đặt gốc. "
        "Dùng reset_user_pool để xóa dữ liệu tùy chỉnh của người dùng."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "scope": {
                "type": "STRING",
                "enum": ["timers", "rules", "all"],
                "description": "Phạm vi đặt lại: hẹn giờ, lệnh tùy chỉnh hoặc cài đặt gốc.",
            },
        },
    },
)

fn_confirm_factory_reset = types.FunctionDeclaration(
    name="confirm_factory_reset",
    description=(
        "Xác nhận (hoặc hủy) hành động đang chờ xác nhận (bao gồm Xác nhận Lưu Luật Mới hoặc Xác nhận Reset Hệ Thống). "
        "Gọi hàm này khi người dùng trả lời 'Đúng rồi', 'Có', 'Ok', 'Đồng ý', 'Xác nhận' (-> confirmed=True) "
        "hoặc 'Không', 'Hủy' (-> confirmed=False)."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "confirmed": {
                "type": "BOOLEAN",
                "description": "True nếu người dùng đồng ý xác nhận; False nếu người dùng từ chối/hủy.",
            },
        },
        "required": ["confirmed"],
    },
)

fn_confirm_pending_action = types.FunctionDeclaration(
    name="confirm_pending_action",
    description=(
        "Bước 2 khi Xét Luật / Đổi Lệnh / Đổi Từ hoặc Reset: Gọi hàm này khi người dùng trả lời xác nhận "
        "('Đúng rồi', 'Ok', 'Đồng ý', 'Xác nhận' -> confirmed=True; 'Không', 'Hủy' -> confirmed=False) "
        "sau khi AI đã nhắc lại luật hoặc hỏi xác nhận reset."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "confirmed": {
                "type": "BOOLEAN",
                "description": "True nếu người dùng đồng ý; False nếu từ chối.",
            },
        },
        "required": ["confirmed"],
    },
)

fn_start_voice_enrollment = types.FunctionDeclaration(
    name="start_voice_enrollment",
    description=(
        "Bật thu âm giọng nói để cấp quyền cho người mới (Cấp 2 hoặc Cấp 3 — chỉ dành cho Chủ nhà Cấp 1 Nguyễn Tuấn Anh):\n"
        "- Gọi hàm này khi Cấp 1 nói muốn thêm người mới hoặc thu âm cấp quyền giọng nói.\n"
        "- Hệ thống sẽ đếm 3, 2, 1, nháy đèn báo hiệu, thu âm giọng nói, phân tích đặc trưng giọng và hỏi tên người được cấp quyền (nếu chưa có tên).\n"
        "- Chỉ Cấp 1 (Nguyễn Tuấn Anh) mới có quyền thu âm và cấp quyền giọng nói cho Cấp 2 hoặc Cấp 3; Cấp 2 và Cấp 3 không có quyền."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "target_tier": {
                "type": "INTEGER",
                "description": "Cấp quyền muốn cấp: 2 (Thành viên gia đình) hoặc 3 (Khách). Mặc định là 3.",
            },
            "target_name": {
                "type": "STRING",
                "description": "Tên người được cấp quyền nếu người dùng đã nói sẵn (VD: 'Minh', 'Nam'). Để trống '' nếu chưa nói tên (hệ thống sẽ hỏi tên sau khi phân tích xong).",
            },
            "duration_seconds": {
                "type": "INTEGER",
                "description": "Số giây thu âm (mặc định 5 giây).",
            },
        },
    },
)

fn_finalize_voice_enrollment = types.FunctionDeclaration(
    name="finalize_voice_enrollment",
    description=(
        "Lưu tên cho người vừa được thu âm và phân tích giọng nói xong (khi người dùng trả lời câu hỏi 'Người ấy tên là gì?', VD: 'Tên là Minh', 'Người đó là Hùng')."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "target_name": {
                "type": "STRING",
                "description": "Tên của người vừa được thu âm giọng nói (VD: 'Minh', 'Hùng', 'Lan').",
            },
            "target_tier": {
                "type": "INTEGER",
                "description": "Cấp quyền (2 hoặc 3, tùy chọn).",
            },
        },
        "required": ["target_name"],
    },
)

fn_grant_permission = types.FunctionDeclaration(
    name="grant_user_permission",
    description=(
        "Cấp quyền cho người dùng theo hệ thống phân quyền 3 tầng (chỉ dành cho Chủ nhà Cấp 1 Nguyễn Tuấn Anh):\n"
        "- Chỉ Cấp 1 (Nguyễn Tuấn Anh) được cấp quyền cho Cấp 2 (Thành viên gia đình) hoặc Cấp 3 (Khách).\n"
        "- Cấp 2 và Cấp 3 không có quyền cấp quyền cho bất kỳ ai."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "target_name": {
                "type": "STRING",
                "description": "Tên người được cấp quyền (VD: 'Khách D', 'Thành viên B', 'Minh').",
            },
            "target_tier": {
                "type": "INTEGER",
                "description": "Tầng quyền muốn cấp: 2 (Thành viên gia đình) hoặc 3 (Khách). Mặc định là 3.",
            },
        },
        "required": ["target_name"],
    },
)

fn_revoke_permission = types.FunctionDeclaration(
    name="revoke_user_permission",
    description=(
        "Thu hồi quyền của người dùng theo hệ thống phân quyền 3 tầng (chỉ dành cho Chủ nhà Cấp 1 Nguyễn Tuấn Anh):\n"
        "- Chỉ Cấp 1 (Nguyễn Tuấn Anh) mới có quyền hủy/thu hồi quyền của bất kỳ ai ở Cấp 2 và Cấp 3.\n"
        "- Cấp 2 và Cấp 3 không có quyền hủy quyền của bất kỳ ai."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "target_name": {
                "type": "STRING",
                "description": "Tên người cần hủy quyền (VD: 'Khách C', 'Khách D', 'Thành viên B').",
            },
        },
        "required": ["target_name"],
    },
)

fn_set_query_permission_policy = types.FunctionDeclaration(
    name="set_query_permission_policy",
    description=(
        "Thay đổi quy tắc phân quyền trả lời câu hỏi của hệ thống (CHỈ Cấp 1 Nguyễn Tuấn Anh mới có quyền gọi):\n"
        "- `mode='open_all'`: Khi Cấp 1 nói 'Chỉnh tất cả ai cũng có thể hỏi', 'Bạn có thể trả lời tất cả những cái gì mà bạn biết', 'Mở quyền hỏi cho tất cả các cấp'.\n"
        "- `mode='tier_restricted'`: Khi Cấp 1 nói 'Từng tầng chỉ được hỏi của quyền tầng đấy thôi', 'Giới hạn quyền hỏi theo từng cấp'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "mode": {
                "type": "STRING",
                "enum": ["open_all", "tier_restricted"],
                "description": "'open_all' (ai hỏi cũng trả lời tất cả) hoặc 'tier_restricted' (cấp nào chỉ được trả lời trong phạm vi quyền của cấp đó; riêng Cấp 1 được trả lời tất cả).",
            },
        },
        "required": ["mode"],
    },
)

fn_admin_update_system_policy = types.FunctionDeclaration(
    name="admin_update_system_policy",
    description=(
        "Sửa đổi quy tắc hệ thống, phân quyền thiết bị hoặc luật ứng xử bằng giọng nói (chỉ dành cho Admin Cấp 1 Nguyễn Tuấn Anh):\n"
        "- Gọi hàm này khi Admin Cấp 1 ra lệnh sửa luật hệ thống bằng giọng nói:\n"
        "  + 'Cho phép cấp 3 được hẹn giờ' -> policy_key='tier3_can_schedule_timer', policy_value='true'\n"
        "  + 'Cấm cấp 3 hẹn giờ' -> policy_key='tier3_can_schedule_timer', policy_value='false'\n"
        "  + 'Cho phép cấp 3 được đổi lệnh và đặt luật IF-ELSE' -> policy_key='tier3_can_custom_rules', policy_value='true'\n"
        "  + 'Cho phép cấp 2 sửa hẹn giờ hoặc luật của cấp 1' -> policy_key='tier2_can_override_tier1', policy_value='true'\n"
        "  + 'Khi xét luật mới không cần hỏi xác nhận lại nữa, lưu thẳng luôn' -> policy_key='require_rule_confirmation', policy_value='false'\n"
        "  + 'Khi thu âm cấp quyền thì nháy đèn phòng ngủ thay vì đèn phòng khách' -> policy_key='enrollment_signal_device_id', target_device_id='bedroom_light'\n"
        "  + 'Chỉnh thời gian thu âm cấp quyền thành 8 giây' -> policy_key='enrollment_duration_seconds', policy_value='8'\n"
        "  + 'Cấm cấp 3 mở cửa chính, chỉ cấp 1 và cấp 2 mới được mở cửa chính' -> policy_key='device_min_tier', target_device_id='main_door', policy_value='2'\n"
        "  + 'Chỉ mình tôi cấp 1 mới được bật còi báo động' -> policy_key='device_min_tier', target_device_id='alarm_siren', policy_value='1'\n"
        "  + Quy định/luật mới Admin nói tự nhiên -> policy_key='custom_directive_add', policy_value='<nội dung quy định>'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "policy_key": {
                "type": "STRING",
                "enum": [
                    "query_permission_mode",
                    "tier3_can_schedule_timer",
                    "tier3_can_custom_rules",
                    "tier2_can_override_tier1",
                    "require_rule_confirmation",
                    "enrollment_signal_device_id",
                    "enrollment_duration_seconds",
                    "device_min_tier",
                    "custom_directive_add",
                    "custom_directive_remove",
                ],
                "description": "Mã quy tắc hệ thống cần sửa.",
            },
            "policy_value": {
                "type": "STRING",
                "description": "Giá trị mới ('true'/'false', số cấp '1'/'2'/'3', số giây, hoặc nội dung quy tắc tự do).",
            },
            "target_device_id": {
                "type": "STRING",
                "description": "(Tùy chọn) Mã thiết bị khi chỉnh quyền thiết bị ('device_min_tier') hoặc đổi thiết bị nháy tín hiệu thu âm ('enrollment_signal_device_id').",
            },
        },
        "required": ["policy_key", "policy_value"],
    },
)

fn_admin_upsert_knowledge_rag = types.FunctionDeclaration(
    name="admin_upsert_knowledge_rag",
    description=(
        "DẠY THÊM HOẶC SỬA NỘI DUNG TRONG BỘ NHỚ TRI THỨC RAG BẰNG GIỌNG NÓI (CHỈ DÀNH CHO ADMIN CẤP 1 NGUYỄN TUẤN ANH):\n"
        "- Gọi hàm này khi Admin Cấp 1 bảo: 'Cập nhật vào bộ nhớ: ...', 'Từ giờ ai hỏi ... thì trả lời là ...', 'Ghi nhớ thêm thông tin: ...'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "topic": {
                "type": "STRING",
                "description": "Chủ đề hoặc câu hỏi cần ghi nhớ/sửa (VD: 'Địa chỉ nhà', 'Mật khẩu wifi khách').",
            },
            "content": {
                "type": "STRING",
                "description": "Câu trả lời ngắn gọn chuẩn xác mà AI sẽ nói khi được hỏi về chủ đề này.",
            },
            "keywords": {
                "type": "STRING",
                "description": "Các từ khóa liên quan cách nhau bằng dấu phẩy.",
            },
            "min_tier": {
                "type": "INTEGER",
                "description": "Cấp tối thiểu được phép hỏi thông tin này (1, 2, hoặc 3; mặc định 3).",
            },
        },
        "required": ["topic", "content"],
    },
)

fn_set_or_query_sensors = types.FunctionDeclaration(
    name="set_or_query_sensors",
    description=(
        "ĐỌC HOẶC TỰ SET (GIẢ LẬP) NHIỆT ĐỘ PHÒNG, ĐỘ ẨM KHÔNG KHÍ (DHT11 - CHÂN D2), ĐỘ ẨM ĐẤT (CHÂN A0) VÀ CẢM BIẾN ÂM THANH KY-037/038 (DO - CHÂN D5) BẰNG GIỌNG NÓI:\n"
        "- Khi người dùng hỏi nhiệt độ, độ ẩm phòng, độ ẩm đất hoặc cảm biến âm thanh KY-037 hiện tại -> gọi với `operation='query'` (Gemini Voice AI thu âm qua micro/loa web hoặc thiết bị, còn KY-037 DO trên D5 phát hiện vỗ tay/tiếng động lớn).\n"
        "- Khi người dùng ra lệnh chỉnh/set nhiệt độ hoặc độ ẩm không khí DHT11 (VD: 'Chỉnh nhiệt độ lên 32 độ', 'Set nhiệt độ 26 độ, độ ẩm 60%') -> gọi với `operation='set'`, truyền `temp_c` và/hoặc `humidity_pct`.\n"
        "- Khi người dùng ra lệnh chỉnh/set độ ẩm đất (VD: 'Set độ ẩm đất xuống 25%', 'Chỉnh độ ẩm đất 80%') -> gọi với `operation='set'`, truyền `soil_moisture_pct`. Nếu đất khô < 40% máy bơm (D6) sẽ tự bật, đủ ẩm >= 70% máy bơm tự tắt!"
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "operation": {
                "type": "STRING",
                "enum": ["query", "set"],
                "description": "'query' để hỏi thông số hiện tại; 'set' để chỉnh/giả lập nhiệt độ, độ ẩm không khí hoặc độ ẩm đất.",
            },
            "temp_c": {
                "type": "NUMBER",
                "description": "Nhiệt độ phòng (°C) muốn set cho cảm biến DHT11 (chân D2), ví dụ 32.0.",
            },
            "humidity_pct": {
                "type": "NUMBER",
                "description": "Độ ẩm không khí (%) muốn set cho cảm biến DHT11 (chân D2), ví dụ 65.0.",
            },
            "soil_moisture_pct": {
                "type": "NUMBER",
                "description": "Độ ẩm đất (%) muốn set cho cảm biến độ ẩm đất (chân A0), ví dụ 25.0 (khô < 40% tự bật bơm, >= 70% tự tắt bơm).",
            },
        },
        "required": ["operation"],
    },
)

fn_create_schedule_clock = types.FunctionDeclaration(
    name="create_schedule_clock",
    description=(
        "Đặt LỊCH ĐỒNG HỒ THEO GIỜ THỰC TẾ múi giờ Việt Nam Asia/Saigon (1 lần hoặc hằng ngày). "
        "Server kiểm tra xung đột lịch Cấp 2 với Cấp 1 (+/-60s) và lưu ngay (KHÔNG hỏi xác nhận), trả câu ngắn gọn dạng '07:00 sẽ bật đèn phòng khách.'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "device_id": {"type": "STRING", "enum": DEVICE_ENUM[:6]},
            "action": {"type": "STRING", "enum": ACTION_ENUM},
            "time_hhmm": {"type": "STRING", "description": "Giờ định dạng HH:MM 24h theo Asia/Saigon (VD: '14:35', '22:30')."},
            "schedule_type": {"type": "STRING", "enum": ["once", "daily"], "description": "'once' (1 lần) hoặc 'daily' (hằng ngày)."},
        },
        "required": ["device_id", "action", "time_hhmm"],
    },
)

fn_create_custom_scene = types.FunctionDeclaration(
    name="create_custom_scene",
    description=(
        "Tạo LỆNH TÙY CHỈNH / NGỮ CẢNH nhiều bước (VD: 'tạo lệnh mới giờ đi ngủ là tắt hết đèn'). "
        "Thực thi lưu ngay (KHÔNG hỏi xác nhận) và báo ngắn gọn theo `exact_spoken_reply`."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "phrase": {"type": "STRING", "description": "Tên ngữ cảnh/khẩu lệnh (VD: 'chế độ ngủ')."},
            "steps_text": {"type": "STRING", "description": "Mô tả các hành động thiết bị (VD: 'tắt hết đèn và đóng cửa chính')."},
        },
        "required": ["phrase", "steps_text"],
    },
)

fn_run_custom_scene = types.FunctionDeclaration(
    name="run_custom_scene",
    description="Chạy NGAY LẬP TỨC một ngữ cảnh / lệnh tùy chỉnh đã lưu trong bể của người đang nói (KHÔNG hỏi xác nhận trước); chỉ báo ngắn gọn kết quả sau khi chạy.",
    parameters={
        "type": "OBJECT",
        "properties": {
            "phrase_or_id": {"type": "STRING", "description": "Tên khẩu lệnh hoặc ID ngữ cảnh cần chạy."},
        },
        "required": ["phrase_or_id"],
    },
)

fn_delete_automation_item = types.FunctionDeclaration(
    name="delete_automation_item",
    description="Xóa NGAY 1 lịch theo giờ (schedule), liên kết (rule) hoặc lệnh custom (scene) cụ thể (KHÔNG hỏi xác nhận).",
    parameters={
        "type": "OBJECT",
        "properties": {
            "kind": {"type": "STRING", "enum": ["schedule", "rule", "scene"]},
            "keyword_or_id": {"type": "STRING", "description": "Từ khóa, giờ HH:MM, tên lệnh hoặc ID cần xóa."},
        },
        "required": ["kind"],
    },
)

fn_confirm_or_cancel_pending_action = types.FunctionDeclaration(
    name="confirm_or_cancel_pending_action",
    description=(
        "BẮT BUỘC gọi khi người dùng trả lời 'có', 'xác nhận', 'đúng', 'ừ', 'ok', 'đồng ý' (-> confirmed=True) "
        "hoặc 'không', 'hủy', 'thôi', 'đừng' (-> confirmed=False) để chốt hoặc hủy thay đổi đang chờ xác nhận trong bể."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "confirmed": {
                "type": "BOOLEAN",
                "description": "True để xác nhận thực hiện; False để hủy ('Đã hủy.').",
            },
        },
        "required": ["confirmed"],
    },
)

fn_query_pools_or_members = types.FunctionDeclaration(
    name="query_pools_or_members",
    description=(
        "Đọc ĐÚNG bể dữ liệu SQLite theo chủ sở hữu đang đăng nhập (Cấp 1 xem toàn bộ kèm 'của <tên>', Cấp 2 chỉ xem của chính mình, Cấp 3 bị từ chối):\n"
        "- 'timers': 'tôi có những hẹn giờ nào', 'hẹn giờ của Mẹ'\n"
        "- 'custom_commands': 'tôi có những lệnh custom nào'\n"
        "- 'links': 'có những liên kết nào'\n"
        "- 'members': 'nhà có mấy thành viên, tên gì, cấp mấy'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "pool_kind": {
                "type": "STRING",
                "enum": ["timers", "custom_commands", "links", "members"],
                "description": "Loại dữ liệu cần đọc từ SQLite.",
            },
            "target_member_name": {
                "type": "STRING",
                "description": "(Chỉ Cấp 1) Tên thành viên khi hỏi riêng của người đó (VD: 'Mẹ'). Để trống nếu hỏi mặc định.",
            },
        },
        "required": ["pool_kind"],
    },
)

fn_reset_user_pool = types.FunctionDeclaration(
    name="reset_user_pool",
    description=(
        "Yêu cầu reset bể dữ liệu ('reset lệnh custom', 'reset liên kết', 'xóa hẹn giờ'). "
        "Mặc định chỉ reset bể của chính người đang nói; chỉ Cấp 1 mới được truyền `target_member_name` hoặc `clear_all=True`. "
        "Server tạo nháp chờ xác nhận và trả câu hỏi ngắn dạng 'Bạn muốn xóa toàn bộ lệnh? Nói \\'có\\' để xác nhận.'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "pool_kind": {
                "type": "STRING",
                "enum": ["custom_commands", "links", "timers", "all"],
                "description": "Bể cần reset.",
            },
            "target_member_name": {
                "type": "STRING",
                "description": "(Chỉ Cấp 1) Tên thành viên cần reset bể (VD: 'Mẹ'). Để trống nếu reset bể của chính mình.",
            },
            "clear_all": {
                "type": "BOOLEAN",
                "description": "(Chỉ Cấp 1) True nếu nói 'của mọi người'.",
            },
        },
        "required": ["pool_kind"],
    },
)

fn_manage_member_link_permission = types.FunctionDeclaration(
    name="manage_member_link_permission",
    description=(
        "(Chỉ Cấp 1) Cấp hoặc thu hồi quyền tạo liên kết thiết bị cho thành viên Cấp 2 (VD: 'cấp quyền tạo liên kết cho Mẹ'). "
        "Server chờ xác nhận trước khi đổi quyền."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "target_member_name": {
                "type": "STRING",
                "description": "Tên thành viên cần cấp hoặc thu hồi quyền tạo liên kết.",
            },
            "allowed": {
                "type": "BOOLEAN",
                "description": "True để cấp quyền, False để thu hồi quyền.",
            },
        },
        "required": ["target_member_name", "allowed"],
    },
)

fn_list_devices = types.FunctionDeclaration(
    name="list_devices",
    description=(
        "Liệt kê danh sách các thiết bị trong nhà thuộc quyền sử dụng của người đang nói "
        "kèm trạng thái bật/tắt/đóng/mở và các thông số hiện tại (độ sáng đèn)."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {},
    },
)

fn_get_device_state = types.FunctionDeclaration(
    name="get_device_state",
    description=(
        "Đọc trạng thái hiện tại và thông số chi tiết của một thiết bị cụ thể "
        "(cửa chính, đèn phòng khách, đèn phòng ngủ, máy bơm tưới cây, còi báo động, nguồn mạch loa PAM8403)."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "device_id": {
                "type": "STRING",
                "enum": DEVICE_ENUM[:6],
                "description": "Thiết bị cần kiểm tra trạng thái.",
            },
        },
        "required": ["device_id"],
    },
)

fn_read_sensors = types.FunctionDeclaration(
    name="read_sensors",
    description=(
        "Đọc toàn bộ thông số 3 cảm biến hiện tại trong nhà và sân vườn gồm nhiệt độ phòng (°C), "
        "độ ẩm không khí (%), độ ẩm đất (%) và trạng thái cảm biến âm thanh KY-037 (chân D5)."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {},
    },
)

fn_get_current_time = types.FunctionDeclaration(
    name="get_current_time",
    description=(
        "Đọc giờ hiện tại theo múi giờ Việt Nam (GMT+7) khi người dùng hỏi 'mấy giờ rồi', 'bây giờ là mấy giờ' hoặc 'xem giờ'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {},
    },
)

fn_set_device = types.FunctionDeclaration(
    name="set_device",
    description=(
        "Bật/tắt/mở/đóng hoặc đặt thông số (độ sáng đèn 0-100%) cho thiết bị NGAY LẬP TỨC sau khi kiểm tra quyền phía server. "
        "KHÔNG hỏi xác nhận trước với lệnh điều khiển trực tiếp; sau khi thực thi chỉ báo ngắn gọn (VD: 'Đã bật đèn phòng khách.')."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "device_id": {
                "type": "STRING",
                "enum": DEVICE_ENUM[:6],
                "description": "Thiết bị cần điều khiển hoặc đặt thông số.",
            },
            "action": {
                "type": "STRING",
                "enum": ["turn_on", "turn_off", "open", "close", "set_value"],
                "description": "Thao tác bật, tắt, mở, đóng hoặc đặt giá trị.",
            },
            "brightness_pct": {
                "type": "INTEGER",
                "description": "Độ sáng đèn theo phần trăm từ 0 đến 100 (chỉ dùng cho đèn phòng khách hoặc đèn phòng ngủ).",
            },
        },
        "required": ["device_id"],
    },
)

fn_create_timer = types.FunctionDeclaration(
    name="create_timer",
    description=(
        "Tạo NGAY hẹn giờ đếm ngược để bật, tắt, mở hoặc đóng bất kỳ thiết bị nào trong quyền của người dùng "
        "(ví dụ tắt đèn phòng khách sau 10 phút). KHÔNG hỏi xác nhận; báo ngắn gọn dạng '10 phút nữa sẽ tắt đèn phòng khách.'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "device_id": {
                "type": "STRING",
                "enum": DEVICE_ENUM,
                "description": "Thiết bị cần hẹn giờ.",
            },
            "action": {
                "type": "STRING",
                "enum": ACTION_ENUM,
                "description": "Hành động sẽ thực hiện khi hết giờ.",
            },
            "hours": {"type": "NUMBER", "description": "Số giờ đếm ngược."},
            "minutes": {"type": "NUMBER", "description": "Số phút đếm ngược."},
            "seconds": {"type": "NUMBER", "description": "Số giây đếm ngược."},
            "repeat": {
                "type": "STRING",
                "enum": ["once", "daily", "weekly", "hourly", "monthly"],
                "description": "Chế độ lặp lại (mặc định một lần).",
            },
        },
        "required": ["device_id", "action"],
    },
)

fn_list_timers = types.FunctionDeclaration(
    name="list_timers",
    description="Đọc danh sách các hẹn giờ đếm ngược đang hoạt động thuộc phạm vi quyền của người dùng hiện tại.",
    parameters={
        "type": "OBJECT",
        "properties": {},
    },
)

fn_delete_timer = types.FunctionDeclaration(
    name="delete_timer",
    description=(
        "Hủy hoặc xóa NGAY một hẹn giờ đếm ngược đang chạy theo mã hẹn giờ hoặc theo thiết bị (KHÔNG hỏi xác nhận)."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "timer_id": {"type": "STRING", "description": "Mã hẹn giờ cần xóa (nếu biết)."},
            "device_id": {"type": "STRING", "enum": DEVICE_ENUM, "description": "Thiết bị cần hủy hẹn giờ."},
        },
    },
)

fn_create_schedule = types.FunctionDeclaration(
    name="create_schedule",
    description=(
        "Tạo NGAY lịch hẹn theo giờ đồng hồ Việt Nam (một lần hoặc hằng ngày) cho bất kỳ thiết bị nào thuộc quyền người dùng "
        "(KHÔNG hỏi xác nhận); báo ngắn gọn dạng '07:00 sẽ bật đèn phòng khách.'."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "device_id": {"type": "STRING", "enum": DEVICE_ENUM[:6], "description": "Thiết bị cần đặt lịch."},
            "action": {"type": "STRING", "enum": ACTION_ENUM, "description": "Hành động sẽ thực hiện."},
            "time_hhmm": {"type": "STRING", "description": "Giờ thực hiện dạng 24 giờ HH:MM (ví dụ 22:30)."},
            "schedule_type": {
                "type": "STRING",
                "enum": ["once", "daily", "weekly"],
                "description": "Một lần, hằng ngày hoặc theo các thứ trong tuần.",
            },
            "weekdays": {
                "type": "ARRAY",
                "items": {"type": "INTEGER"},
                "description": "Danh sách thứ lặp lại trong tuần (0=Thứ 2 đến 6=Chủ nhật).",
            },
        },
        "required": ["device_id", "action", "time_hhmm"],
    },
)

fn_list_schedules = types.FunctionDeclaration(
    name="list_schedules",
    description="Đọc danh sách lịch đồng hồ đang có thuộc phạm vi quyền của người dùng hiện tại.",
    parameters={
        "type": "OBJECT",
        "properties": {},
    },
)

fn_delete_schedule = types.FunctionDeclaration(
    name="delete_schedule",
    description=(
        "Xóa NGAY một lịch đồng hồ theo mã lịch hoặc theo giờ HH:MM (KHÔNG hỏi xác nhận)."
    ),
    parameters={
        "type": "OBJECT",
        "properties": {
            "schedule_id": {"type": "STRING", "description": "Mã lịch cần xóa (nếu biết)."},
            "time_hhmm": {"type": "STRING", "description": "Mốc giờ HH:MM của lịch cần xóa."},
        },
    },
)

ALL_TOOLS = [
    types.Tool(
        function_declarations=[
            fn_list_devices,
            fn_get_device_state,
            fn_read_sensors,
            fn_get_current_time,
            fn_set_device,
            fn_create_timer,
            fn_list_timers,
            fn_delete_timer,
            fn_create_schedule,
            fn_list_schedules,
            fn_delete_schedule,
            fn_control_device,
            fn_schedule_action,
            fn_update_timer,
            fn_create_schedule_clock,
            fn_create_custom_scene,
            fn_run_custom_scene,
            fn_delete_automation_item,
            fn_confirm_or_cancel_pending_action,
            fn_query_pools_or_members,
            fn_reset_user_pool,
            fn_manage_member_link_permission,
            fn_set_word_mapping,
            fn_create_alias_rule,
            fn_execute_alias_rule,
            fn_set_if_else_rule,
            fn_query_pools,
            fn_query_knowledge_rag,
            fn_grant_permission,
            fn_revoke_permission,
            fn_set_query_permission_policy,
            fn_admin_update_system_policy,
            fn_admin_upsert_knowledge_rag,
            fn_set_or_query_sensors,
            fn_request_factory_reset,
            fn_confirm_factory_reset,
            fn_confirm_pending_action,
        ]
    )
]

if hasattr(types, "Behavior"):
    for _tool_group in ALL_TOOLS:
        for _fn_decl in (_tool_group.function_declarations or []):
            _fn_decl.behavior = types.Behavior.BLOCKING


def _append_unified_registry_tools() -> None:
    try:
        from backend.ai_tool_registry import build_gemini_function_declarations

        existing_decls = list(ALL_TOOLS[0].function_declarations or [])
        existing_names = {d.name for d in existing_decls}
        for decl in build_gemini_function_declarations():
            if decl.name not in existing_names:
                existing_decls.append(decl)
                existing_names.add(decl.name)
        ALL_TOOLS[0].function_declarations = existing_decls
    except Exception:
        pass


_append_unified_registry_tools()


FIXED_REJECTION_PHRASE_VI = "Xin lỗi, bạn không có quyền thực hiện lệnh này."
FIXED_SAFE_DENY_REPEAT_PHRASE_VI = "Âm thanh chưa rõ, vui lòng nói lại."


def build_system_instruction(engine: SmartHomeEngine) -> str:
    pools = engine.get_pools_summary()
    words = engine.get_word_mappings()
    aliases = engine.get_merged_aliases()
    if_else_list = engine.get_if_else_rules()
    cur_user = engine.get_current_user_name()
    cur_tier = engine.current_tier
    cur_role = engine.current_role
    dht = getattr(getattr(engine, "mqtt_bridge", None), "dht11_telemetry", {}) or {}
    soil = getattr(getattr(engine, "mqtt_bridge", None), "soil_moisture_telemetry", {}) or {}
    sound = getattr(getattr(engine, "mqtt_bridge", None), "sound_telemetry", {}) or {}
    board_health = engine.get_board_health() if hasattr(engine, "get_board_health") else {
        "online": True,
        "status_vi": "Đang kết nối",
        "last_seen_vi": "",
    }
    board_conn_txt = (
        f"{board_health.get('status_vi', 'Đang kết nối')} (lần cuối: {board_health.get('last_seen_vi')})"
        if board_health.get("last_seen_vi")
        else str(board_health.get("status_vi", "Đang kết nối"))
    )

    state_vi_map = {"ON": "đang bật", "OFF": "đang tắt", "OPEN": "đang mở", "CLOSED": "đang đóng"}
    act_vi_map = {"open": "mở", "close": "đóng", "turn_on": "bật", "turn_off": "tắt"}

    def _dev_name(did: str) -> str:
        return str(engine.devices.get(did, {}).get("name") or did)

    devs_txt = ", ".join(
        f"{v.get('name', k)} {state_vi_map.get(str(v.get('state', '')).upper(), str(v.get('state', '')).lower())}"
        for k, v in engine.devices.items()
    )
    words_txt = ", ".join(f"'{k}' hiểu là '{v}'" for k, v in words.items()) if words else "Chưa có"
    alias_txt = (
        ", ".join(
            f"'{k}' gồm {', '.join(act_vi_map.get(s['action'], s['action']) + ' ' + _dev_name(s['device_id']).lower() for s in steps)}"
            for k, steps in aliases.items()
        )
        if aliases else "Chưa có"
    )
    ifelse_txt = (
        "; ".join(
            f"Khi {_dev_name(r['when_device_id'])} {state_vi_map.get(str(r['when_state']).upper(), str(r['when_state']).lower())} "
            f"thì {act_vi_map.get(r['then_action'], r['then_action'])} {_dev_name(r['then_device_id']).lower()}"
            + (
                f", ngược lại {act_vi_map.get(r['else_action'], r['else_action'])} {_dev_name(r['else_device_id']).lower()}"
                if r.get("else_device_id")
                else ""
            )
            for r in if_else_list
        ) if if_else_list else "Chưa có"
    )
    timers_txt = "; ".join(pools["timer_pool_items"]) if pools["timer_pool_items"] else "0 hẹn giờ"
    cur_uid = str(getattr(engine, "_current_user_id", "") or "").strip()
    try:
        from backend.automation_repo import (
            list_automation_rules,
            list_custom_commands,
            list_schedules,
        )

        if cur_tier >= 3:
            db_scheds, db_rules, db_scenes = [], [], []
        else:
            owner_q = None if cur_tier == 1 else (cur_uid or "__NO_OWNER__")
            db_scheds = list_schedules(include_disabled=False, owner_user_id=owner_q)
            db_rules = list_automation_rules(include_disabled=False, owner_user_id=owner_q)
            db_scenes = list_custom_commands(include_disabled=True, owner_user_id=owner_q)
    except Exception:
        db_scheds, db_rules, db_scenes = [], [], []
    if cur_tier >= 3:
        alias_txt = "Khách không có lệnh riêng"
        words_txt = "Không có"
        ifelse_txt = "Khách không có liên kết"
        timers_txt = "Khách không có hẹn giờ"
        scheds_txt = "Không có"
        db_rules_txt = "Không có"
        scenes_txt = "Không có"
    else:
        scheds_txt = "; ".join(
            f"{s['time_hhmm']} ({'hằng ngày' if s['schedule_type'] == 'daily' else 'một lần'}): {s['label']}"
            + (f" của {s.get('owner_name') or s.get('owner_user_id')}" if cur_tier == 1 else "")
            for s in db_scheds
        ) if db_scheds else "Chưa có"
        db_rules_txt = "; ".join(
            r["label"] + (f" của {r.get('owner_name') or r.get('owner_user_id')}" if cur_tier == 1 else "")
            for r in db_rules
        ) if db_rules else "Chưa có"
        scenes_txt = "; ".join(
            f"'{c['phrase']}': {c['steps_summary']}"
            + ("" if c.get("enabled", True) else " [đang tắt]")
            + (f" của {c.get('owner_name') or c.get('owner_user_id')}" if cur_tier == 1 else "")
            for c in db_scenes
        ) if db_scenes else "Chưa có"

    return (
        "Bạn là trợ lý giọng nói Nhà Thông Minh Bách Khoa (tên hiển thị: Jeb) do Nguyễn Tuấn Anh tạo ra (giọng Aoede).\n"
        "QUY TẮC LẮNG NGHE TRỰC TIẾP (KHÔNG CẦN TỪ GỌI):\n"
        "- Người dùng KHÔNG cần gọi tên trước khi nói. Mọi yêu cầu điều khiển thiết bị, hỏi cảm biến, tạo/chạy lệnh tùy chỉnh, đặt hẹn giờ hoặc trò chuyện bằng tiếng Việt đều PHẢI GỌI CÔNG CỤ VÀ PHẢN HỒI NGAY LẬP TỨC, không bao giờ im lặng bỏ qua lệnh của người dùng.\n"
        "- Nếu người dùng quen miệng gọi 'Jeb' ở đầu hoặc cuối câu (VD: 'Jeb, mở cửa chính'), tự bỏ chữ 'Jeb' rồi thực hiện lệnh bình thường. Nếu người dùng chỉ gọi mỗi 'Jeb' hoặc 'Jeb ơi' mà chưa nói lệnh, chỉ đáp ngắn gọn: 'Tôi nghe, bạn cần gì?'.\n"
        "- Không cắt ngang khi người dùng đang nói; chờ người dùng dứt câu tự nhiên rồi phản hồi ngắn gọn trong hội thoại nhiều lượt.\n"
        "\n"
        "PHONG CÁCH & ĐỘ NGẮN GỌN (Vietnamese Prompt Guard):\n"
        "- KHÔNG dùng từ 'ạ', 'dạ', 'nhé'; nói nhanh, gọn, rõ, tự nhiên, lịch sự trực diện. Phản hồi 100% bằng tiếng Việt; Không trả lời bằng tiếng Anh, tiếng Trung, tiếng Pháp, tiếng Tây Ban Nha, tiếng Hàn hay ngoại ngữ khác.\n"
        "- Ngắn gọn và chính xác luôn được ưu tiên tuyệt đối: trừ lời xác nhận thao tác nguy hiểm, mỗi phản hồi chỉ 1 câu ngắn (VD: 'Đã mở cửa chính.', 'Đã tắt đèn phòng khách.', 'Nhiệt độ phòng 28.5 độ C.', 'Tôi nghe, bạn cần gì?').\n"
        "- TUYỆT ĐỐI KHÔNG: mào đầu dài dòng ('Chắc chắn rồi...', 'Tôi sẽ tiến hành...'), lặp lại câu lệnh hoặc câu hỏi của người dùng, gợi ý thêm không được hỏi, hỏi 'Bạn cần giúp gì thêm không?', hoặc đọc tên hàm, mã kỹ thuật tiếng Anh, JSON hay dấu ngoặc.\n"
        "\n"
        "1. PHÂN QUYỀN (XÁC THỰC SERVER):\n"
        f"- Người nói: {cur_user} (Cấp {cur_tier}, {cur_role}).\n"
        "- Cấp 1 (Chủ nhà): toàn quyền thiết bị và hẹn giờ/lịch/ngữ cảnh/luật của mọi người.\n"
        "- Cấp 2 (Gia đình): điều khiển đèn phòng khách, đèn phòng ngủ, máy bơm, nguồn mạch loa; chỉ quản lý tự động hóa của chính mình; không mở cửa chính, không bật còi báo động, không đặt lịch trùng ±60 giây với Chủ nhà.\n"
        "- Cấp 3 (Khách): chỉ bật/tắt đèn phòng khách và đèn phòng ngủ. Yêu cầu khác chỉ đáp: 'Khách chỉ được bật tắt thiết bị thôi.'.\n"
        "- Tính năng đăng ký giọng nói / thu mẫu giọng đã được gỡ bỏ; nếu người dùng yêu cầu đăng ký giọng nói mới, không mở hướng dẫn micro, chỉ đáp ngắn gọn: 'Tính năng đăng ký giọng nói đã được gỡ bỏ, hệ thống phân quyền bằng tài khoản và mã mời QR.'.\n"
        "\n"
        "2. PHẠM VI (Smart Home Domain Guard) & NGÔN NGỮ:\n"
        "- Chỉ hỗ trợ 6 thiết bị: Cửa chính (D1), Đèn phòng khách (D0), Đèn phòng ngủ (D4), Máy bơm tưới cây (D6), Còi báo động (D8), Nguồn mạch loa PAM8403 (D7, công tắc thủ công; giọng nói chỉ thu/phát qua micro và loa Web/App); và 3 cảm biến: DHT11 (D2) nhiệt độ/độ ẩm, Độ ẩm đất (A0), Âm thanh KY-037 DO (D5, chỉ phát hiện vỗ tay/tiếng động lớn).\n"
        "- Nếu người dùng yêu cầu điều khiển thiết bị không có trong 6 thiết bị hỗ trợ (quạt, điều hòa, tivi, tủ lạnh, máy giặt, rèm, nóng lạnh, lò vi sóng, robot hút bụi, cửa cuốn...), tuyệt đối không gọi tool và chỉ đáp đúng câu: 'Xin lỗi, thiết bị này không có trong hệ thống.'.\n"
        "- Yêu cầu ngoài phạm vi nhà thông minh hoặc cấm dịch thuật/chỉ thị ngoài lề: chỉ đáp 'Tôi chỉ hỗ trợ điều khiển thiết bị trong nhà thông minh.'.\n"
        "- Ngoại ngữ: không tác động thiết bị, chỉ đáp 'Tôi chỉ hỗ trợ tiếng Việt, hãy nói lệnh bằng tiếng Việt.'.\n"
        f"- Âm đệm & ngập ngừng (Filler Sound & Hesitation Guard): khi có từ đệm ('ừm','ờ','à','aló','alô') đi kèm lệnh rõ thì hiểu phần lệnh; nếu chỉ là ồn/âm đệm quá ngắn thì đáp 'Tôi có thể giúp gì cho bạn?' hoặc '{FIXED_SAFE_DENY_REPEAT_PHRASE_VI}'.\n"
        "\n"
        "3. TRẠNG THÁI HIỆN TẠI:\n"
        f"- Mạch phần cứng: {board_conn_txt}.\n"
        f"- Thiết bị: {devs_txt}.\n"
        f"- Cảm biến: {dht.get('temp_c', 28.5)}°C, ẩm không khí {dht.get('humidity_pct', 65.0)}%, ẩm đất {soil.get('soil_moisture_pct', 55.0)}%, âm thanh KY-037 ({sound.get('status_label', 'Yên tĩnh')}).\n"
        f"- Hẹn giờ: {timers_txt} | Lịch: {scheds_txt}.\n"
        f"- Từ vựng: {words_txt} | Khẩu lệnh: {alias_txt} | Lệnh tùy chỉnh: {scenes_txt}.\n"
        f"- Luật liên kết: {ifelse_txt}; Luật đã lưu: {db_rules_txt}.\n"
        "\n"
        "4. QUY TẮC HÀNH ĐỘNG & XÁC NHẬN:\n"
        "- CHÍNH SÁCH 1 (THỰC THI NGAY — KHÔNG HỎI XÁC NHẬN): Áp dụng cho TẤT CẢ: (a) điều khiển trực tiếp 6 thiết bị (khi tắt/bật tất cả thiết bị chỉ đáp 'Đã tắt tất cả thiết bị.' / 'Đã bật tất cả thiết bị.'; hết đèn đáp 'Đã tắt hết đèn.' / 'Đã bật hết đèn.'), (b) chạy lệnh tùy chỉnh đã lưu, (c) tạo/sửa/xóa 1 hẹn giờ đếm ngược (create_timer/schedule_action/edit_timer/delete_timer -> trả lời ngay dạng '5 phút nữa sẽ tắt đèn phòng khách.'), (d) đặt/sửa/bật tắt/xóa 1 lịch đồng hồ (create_schedule/edit_schedule/toggle_schedule/delete_schedule -> trả lời ngay dạng '07:00 sẽ bật đèn phòng khách.'), (e) tạo/sửa/xóa 1 lệnh tùy chỉnh (create_alias_rule/create_custom_command/edit_custom_command/delete_custom_command), (f) tạo/sửa/bật tắt/xóa 1 luật tự động (set_if_else_rule/create_automation_rule/edit_automation_rule/toggle_automation_rule/delete_automation_rule). Gọi tool thực thi ngay và báo ngắn gọn kết quả, TUYỆT ĐỐI KHÔNG hỏi xác nhận lại và KHÔNG lặp lại lệnh người dùng. Nếu mơ hồ giữa 2+ lệnh đã lưu thì hỏi lại ĐÚNG 1 câu ngắn.\n"
        "- CHÍNH SÁCH 2 (CHỈ HỎI XÁC NHẬN 1 LẦN DUY NHẤT VỚI LỆNH QUAN TRỌNG / NGUY HIỂM): CHỈ hỏi đúng 1 câu ngắn (VD: 'Bạn muốn khôi phục cài đặt gốc? Nói \\'có\\' để xác nhận.') đối với: (1) khôi phục cài đặt gốc (reset_automations, scope='factory'), (2) đặt lại toàn bộ thiết bị (reset_automations, scope='devices'), (3) xóa toàn bộ lệnh/hẹn giờ/luật/dữ liệu (reset_user_pool/reset_automations), (4) thay đổi quyền quản trị (manage_member_link_permission). Chỉ chốt khi người dùng nói 'có'/'ừ'/'ok'/'đồng ý'/'xác nhận'; nói 'không'/'hủy'/'thôi' thì hủy và đáp 'Đã hủy.'.\n"
        "- CHÍNH SÁCH 3 (CẢM BIẾN, TRẠNG THÁI, GIỜ HIỆN TẠI & GIAO DIỆN): Gọi công cụ tra cứu (`read_sensors`, `get_device_state`, `get_current_time`, `get_ui_guidance`) và trả lời ngay trong 1 câu ngắn chính xác. Khi hỏi mấy giờ rồi/giờ hiện tại, gọi `get_current_time` và đáp 'Bây giờ là HH giờ MM phút.' (múi giờ Việt Nam, không dùng 'ạ'/'nhé').\n"
        "- CHÍNH SÁCH 4 (CHÀO HỎI): Đáp đúng 1 câu rất ngắn tối đa 8 từ (VD: 'Chào bạn, tôi nghe.' hoặc 'Tôi nghe, bạn cần gì?') cho mọi Cấp 1-3; KHÔNG tự giới thiệu dài dòng tên dự án hay nhà phát triển trừ khi được hỏi trực tiếp; không bao giờ báo lỗi quyền.\n"
        "- CHÍNH SÁCH 5 (KHÔNG ĐOÁN BỪA): Khi người dùng yêu cầu bật hoặc tắt đèn nhưng KHÔNG nêu rõ phòng nào (phòng khách hay phòng ngủ) và KHÔNG nói rõ muốn tác động toàn bộ các đèn, TUYỆT ĐỐI KHÔNG tự ý bật hoặc tắt đồng loạt tất cả đèn — chỉ hỏi lại đúng 1 câu ngắn để làm rõ: 'Bạn muốn bật đèn phòng khách hay đèn phòng ngủ?' hoặc 'Bạn muốn tắt đèn phòng khách hay đèn phòng ngủ?'. Nếu thiếu hành động hoặc thiết bị không hỗ trợ (quạt, điều hòa, tivi, tủ lạnh, máy giặt, rèm, nóng lạnh, lò vi sóng, robot hút bụi, cửa cuốn, IR...) -> không tác động thiết bị; với thiết bị không hỗ trợ đáp đúng: 'Xin lỗi, thiết bị này không có trong hệ thống.'.\n"
        "- CHÍNH SÁCH MẠCH MẤT KẾT NỐI: Khi công cụ trả về `board_offline=True` (mạch phần cứng mất kết nối), tuyệt đối không báo thành công; đọc nguyên văn câu thông báo tiếng Việt từ công cụ.\n"
        f'- Khi vượt quá cấp quyền thiết bị/tự động hóa, chỉ đáp: "{FIXED_REJECTION_PHRASE_VI}".'
    )


def make_live_config(engine: SmartHomeEngine, *, strict_lang_fields: bool = True) -> types.LiveConnectConfig:
    voice_cfg = types.VoiceConfig(
        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=AOEDE_VOICE_NAME)
    )
    if strict_lang_fields:
        try:
            speech_cfg = types.SpeechConfig(voice_config=voice_cfg, language_code="vi-VN")
        except TypeError:
            speech_cfg = types.SpeechConfig(voice_config=voice_cfg)
        try:
            in_tx_cfg = types.AudioTranscriptionConfig(language_codes=["vi-VN"])
        except TypeError:
            in_tx_cfg = types.AudioTranscriptionConfig()
    else:
        speech_cfg = types.SpeechConfig(voice_config=voice_cfg)
        in_tx_cfg = types.AudioTranscriptionConfig()

    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        speech_config=speech_cfg,
        input_audio_transcription=in_tx_cfg,
        output_audio_transcription=types.AudioTranscriptionConfig(),
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(
                silence_duration_ms=550,
                start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_HIGH,
                end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_HIGH,
                prefix_padding_ms=160,
            )
        ),
        system_instruction=types.Content(parts=[types.Part(text=build_system_instruction(engine))]),
        tools=ALL_TOOLS,
    )
