"""Bộ Kiểm Thử Milestone M8: 5 Màn Hình Mobile PWA & DOM Integrity.

Người thực hiện: worker_m8 (Role: implementer, qa, specialist)
Mục tiêu kiểm định:
1. M1: Trang Chủ (Nhà & Cảm biến): Toàn cảnh 16:9, Cảm biến 4 ô Grid (Nhiệt độ D2, Độ ẩm D2, Độ ẩm đất A0, Âm thanh KY-037 D5), Trạng thái an toàn, Nút hành động nhanh.
2. M2: Chuyển đổi 4 Tab độc lập & Màn Tài khoản: 4 tabs, Hồ sơ phân cấp, Menu quản lý, Đăng xuất, scrollToSection mapping.
3. M3: Quên mật khẩu & OTP Gmail: Form 3 bước (Email -> OTP numeric 6 số -> Reset 2 ô), tích hợp API backend.
4. M4: Bottom Sheet Giọng nói: Scrim, handle, wavecircle, 12 thanh volume bar, bộ đếm thời gian, câu mẫu, kết quả.
5. M5: Camera Quét QR & Handshake: Modal camera, khung 4 góc line, tích hợp /api/auth3/guest_handshake.
6. Bảo toàn 100% 67 DOM IDs kế thừa + 8 M3 sensor DOM IDs (đã gỡ btnLearnIr) và 25 window.* hooks hiện có.
7. Đảm bảo chính sách Android Scope frozen theo Requirement R3.
"""

from __future__ import annotations

import pathlib
import re
import subprocess
from bs4 import BeautifulSoup
import pytest
from starlette.testclient import TestClient
from backend.server import app

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOBILE_HTML_PATH = ROOT / "web" / "mobile" / "index.html"
MOBILE_JS_PATH = ROOT / "web" / "js" / "mobile_app.js"
MOBILE_CSS_PATH = ROOT / "web" / "css" / "mobile_app.css"

REQUIRED_DOM_IDS = [
    "aiReply", "btnMobileMicLabel", "btnMobileTabLogin",
    "btnMobileTabRegister", "btnTestDrySoil", "btnToggleShowAllDevices", "cmdForm",
    "cmdInput", "devGrid", "espBadge", "humVal",
    "mobileActorBadge", "mobileActorSelect", "mobileAddEmailForm", "mobileAllowlistMsg",
    "mobileBottomNav", "mobileChangeConfirmPassword", "mobileChangeEmail", "mobileChangeNewPassword",
    "mobileChangePasswordBtn", "mobileChangePasswordMsg", "mobileGuestDurSelect", "mobileLoginBtn",
    "mobileLoginEmail", "mobileLoginForm", "mobileLoginGate", "mobileLoginMsg",
    "mobileLoginPassword", "mobileMainContent", "mobileQrCountdown", "mobileQrDots",
    "mobileQrInviteTierSelect", "mobileQrOpenLink", "mobileQrSvgContainer", "mobileQrTokenText",
    "mobileQrUrlText", "mobileRegConfirmPassword", "mobileRegEmail", "mobileRegMsg",
    "mobileRegName", "mobileRegPassword", "mobileRegTier", "mobileRegisterBtn",
    "mobileRegisterForm", "mobileStrikeBadge", "mobileTargetEmail", "mobileTargetTierSelect",
    "mobileVoiceF0", "mobileVoiceMetrics", "mobileVoiceRegName", "mobileVoiceRes",
    "mobileVoiceRetryBtn", "mobileVoiceSNR", "mobileVoiceStepLabel", "mobileVoiceTierInfo",
    "mqttLog", "pwaSchedAction", "pwaSchedDevice", "pwaSchedTime",
    "pwaScheduleForm", "pwaVoiceEmpty", "pwaVoiceResults", "soilVal",
    "tempVal", "upcomingScheduleInline", "userSaidText", "voiceStateBadge"
]

M3_SENSOR_DOM_IDS = [
    "mobileDisplayTemp",
    "mobileDisplayHum",
    "mobileDisplaySoil",
    "mobileDisplaySoilHint",
    "mobileSensorSoundCard",
    "mobileDisplaySound",
    "mobileDisplaySoundMeta",
    "mobileSensorMicNote",
]

REQUIRED_25_WINDOW_HOOKS = [
    "window.addLog", "window.copyMobileGuestLink", "window.executeMobileCommand",
    "window.fetchInitial", "window.filterDevicesByRoom", "window.filterMobileHistory",
    "window.onMobileActorChange", "window.onMobileQrInviteTierChange", "window.onMobileRegTierChange",
    "window.pollMobileSecurityAndTimers", "window.refreshMobileQr10s", "window.renderMobileHistory",
    "window.renderState", "window.scrollToSection", "window.showPwaVoiceResults",
    "window.submitMobileAddEmail", "window.submitMobileChangePassword", "window.submitMobileLogin",
    "window.submitMobileRegister", "window.submitMobileVoiceSample", "window.submitPwaSchedule",
    "window.switchMobileLoginTab", "window.toggleMobileVoiceListen", "window.togglePasswordVisibility",
    "window.toggleShowAllDevices"
]


@pytest.fixture(scope="module")
def html_soup() -> BeautifulSoup:
    html_content = MOBILE_HTML_PATH.read_text(encoding="utf-8")
    return BeautifulSoup(html_content, "html.parser")


@pytest.fixture(scope="module")
def js_content() -> str:
    return MOBILE_JS_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def css_content() -> str:
    return MOBILE_CSS_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


# =============================================================================
# 1. KIỂM THỬ TÍNH TOÀN VẸN 67 DOM IDS KẾ THỪA, 8 M3 SENSOR IDS & 25 WINDOW HOOKS
# =============================================================================
class TestDomAndHookIntegrity:
    """Kiểm tra sự tồn tại đầy đủ của 67 DOM IDs kế thừa, 8 M3 sensor DOM IDs, gỡ btnLearnIr, và 25 window.* hooks bắt buộc."""

    def test_all_required_dom_ids_exist(self, html_soup: BeautifulSoup):
        missing_ids = []
        for dom_id in REQUIRED_DOM_IDS + M3_SENSOR_DOM_IDS:
            if not html_soup.find(id=dom_id):
                missing_ids.append(dom_id)
        assert not missing_ids, f"Bị thiếu {len(missing_ids)} DOM IDs trong web/mobile/index.html: {missing_ids}"
        assert html_soup.find(id="btnLearnIr") is None, "btnLearnIr phải được gỡ theo hợp đồng phần cứng 6 thiết bị"

    def test_all_25_window_hooks_exported(self, js_content: str):
        missing_hooks = []
        for hook in REQUIRED_25_WINDOW_HOOKS:
            if hook not in js_content:
                missing_hooks.append(hook)
        assert not missing_hooks, f"Bị thiếu {len(missing_hooks)} window.* exports trong mobile_app.js: {missing_hooks}"


# =============================================================================
# 2. KIỂM THỬ M1: TRANG CHỦ (NHÀ & CẢM BIẾN)
# =============================================================================
class TestM1HomeScreen:
    """Kiểm thử màn hình M1: Thẻ Toàn cảnh 16:9, Cảm biến 4 ô Grid (Nhiệt độ D2, Độ ẩm D2, Độ ẩm đất A0, Âm thanh KY-037 D5), Trạng thái an toàn, Nút hành động."""

    def test_m1_overview_card_16_9(self, html_soup: BeautifulSoup, css_content: str):
        # U3a: Gỡ thẻ placeholder Toàn cảnh 3D trống khỏi /app
        assert html_soup.find(id="mobileOverviewBox") is None, "U3a phải gỡ #mobileOverviewBox khỏi /app"

    def test_m1_sensor_grid_four_cells(self, html_soup: BeautifulSoup):
        card = html_soup.find(id="home-sensors-title").find_parent("section")
        assert card is not None, "Không tìm thấy thẻ Cảm biến trong M1"
        sensorgrid = card.find(class_="sensorgrid")
        assert sensorgrid is not None, "Thẻ Cảm biến phải có container class 'sensorgrid'"
        sensors = sensorgrid.find_all(class_="sensor")
        assert len(sensors) == 4, (
            f"Màn Home M1 phải có đúng 4 ô cảm biến (Nhiệt độ DHT11, Độ ẩm DHT11, Độ ẩm đất A0, Âm thanh KY-037 D5), tìm thấy: {len(sensors)}"
        )
        assert html_soup.find(id="mobileDisplayTemp") is not None, "Thiếu #mobileDisplayTemp trong ô Nhiệt độ"
        assert html_soup.find(id="mobileDisplayHum") is not None, "Thiếu #mobileDisplayHum trong ô Độ ẩm không khí"
        assert html_soup.find(id="mobileDisplaySoil") is not None, "Thiếu #mobileDisplaySoil trong ô Độ ẩm đất"
        assert html_soup.find(id="mobileSensorSoundCard") is not None, "Thiếu #mobileSensorSoundCard trong ô Âm thanh KY-037"
        assert html_soup.find(id="mobileDisplaySound") is not None, "Thiếu #mobileDisplaySound trong ô Âm thanh KY-037"
        assert html_soup.find(id="mobileDisplaySoundMeta") is not None, "Thiếu #mobileDisplaySoundMeta trong ô Âm thanh KY-037"
        note = html_soup.find(id="mobileSensorMicNote")
        assert note is not None and "KY-037" in note.get_text() and "D5" in note.get_text(), (
            "Thiếu ghi chú KY-037 chân D5 trong #mobileSensorMicNote"
        )

    def test_m1_safety_status_card(self, html_soup: BeautifulSoup):
        door_status = html_soup.find(id="mobileMainDoorStatus")
        assert door_status is not None, "Thiếu #mobileMainDoorStatus trong thẻ Trạng thái an toàn"
        siren_status = html_soup.find(id="mobileAlarmSirenStatus")
        assert siren_status is not None, "Thiếu #mobileAlarmSirenStatus trong thẻ Trạng thái an toàn"

    def test_m1_quick_action_buttons(self, html_soup: BeautifulSoup):
        btn_voice = html_soup.find(id="mobileBtnVoiceSheet")
        assert btn_voice is not None, "Thiếu nút Nói lệnh #mobileBtnVoiceSheet"
        assert "openVoiceBottomSheet()" in btn_voice.get("onclick", ""), "#mobileBtnVoiceSheet phải gọi openVoiceBottomSheet()"
        # U3b: Đã gỡ nút trùng #mobileBtnViewDevices vì đã có tab Thiết bị ở bottom nav
        assert html_soup.find(id="mobileBtnViewDevices") is None, "U3b phải gỡ #mobileBtnViewDevices khỏi /app"


# =============================================================================
# 3. KIỂM THỬ M2: 4 TAB ĐỘC LẬP & MÀN TÀI KHOẢN
# =============================================================================
class TestM2TabsAndAccount:
    """Kiểm thử M2: 4 Tab độc lập, Hồ sơ tài khoản, Menu quản lý, Nút đăng xuất, tương thích scrollToSection."""

    def test_m2_four_tab_views_exist(self, html_soup: BeautifulSoup):
        tabs = ["tabViewHome", "tabViewDevices", "tabViewVoice", "tabViewAccount"]
        for tab_id in tabs:
            tab_div = html_soup.find(id=tab_id)
            assert tab_div is not None, f"Không tìm thấy tab view #{tab_id}"
            assert "tab-view" in tab_div.get("class", []), f"#{tab_id} phải có class 'tab-view'"

    def test_m2_bottom_navigation_four_tabs(self, html_soup: BeautifulSoup):
        nav_tabs = ["mobileNavTabHome", "mobileNavTabDevices", "mobileNavTabVoice", "mobileNavTabAccount"]
        for nav_id in nav_tabs:
            tab_btn = html_soup.find(id=nav_id)
            assert tab_btn is not None, f"Không tìm thấy nút điều hướng #{nav_id} trong bottom nav"

    def test_m2_account_profile_and_management(self, html_soup: BeautifulSoup):
        assert html_soup.find(id="mobileProfileRole") is not None, "Thiếu #mobileProfileRole trong hồ sơ tài khoản"
        assert html_soup.find(id="mobileProfileEmail") is not None, "Thiếu #mobileProfileEmail trong hồ sơ tài khoản"
        assert html_soup.find(id="mobileProfileDuration") is not None, "Thiếu #mobileProfileDuration trong hồ sơ tài khoản"
        btn_logout = html_soup.find(id="mobileBtnLogout")
        assert btn_logout is not None, "Thiếu nút Đăng xuất #mobileBtnLogout"
        assert "submitMobileLogout()" in btn_logout.get("onclick", ""), "#mobileBtnLogout phải gọi submitMobileLogout()"

    def test_m2_scroll_to_section_compatibility(self, js_content: str):
        assert "function switchMobileTab" in js_content, "mobile_app.js phải chứa hàm switchMobileTab"
        assert "switchMobileTab('home'" in js_content, "scrollToSection phải ánh xạ secHome sang tab home"
        assert "switchMobileTab('devices'" in js_content, "scrollToSection phải ánh xạ secDevices sang tab devices"
        assert "switchMobileTab('voice'" in js_content, "scrollToSection phải ánh xạ secVoice sang tab voice"
        assert "switchMobileTab('account'" in js_content, "scrollToSection phải ánh xạ secAuth sang tab account"

    def test_m2_schedule_device_options_six_real_devices(self, html_soup: BeautifulSoup):
        select = html_soup.find(id="pwaSchedDevice")
        assert select is not None, "Thiếu #pwaSchedDevice trong form lịch"
        options = [opt.get_text(strip=True) for opt in select.find_all("option")]
        assert len(options) == 6, f"#pwaSchedDevice phải có đúng 6 thiết bị thực tế, tìm thấy: {options}"
        assert "Nguồn mạch loa PAM8403" in options, "#pwaSchedDevice thiếu 'Nguồn mạch loa PAM8403'"
        assert "Quạt trần" not in options, "#pwaSchedDevice không được chứa thiết bị đã gỡ 'Quạt trần'"
        assert "Điều hòa" not in options, "#pwaSchedDevice không được chứa thiết bị đã gỡ 'Điều hòa'"


# =============================================================================
# 4. KIỂM THỬ M3: QUÊN MẬT KHẨU & GMAIL OTP
# =============================================================================
class TestM3ForgotPassword:
    """Kiểm thử M3: Giao diện 3 bước, thuộc tính input OTP và tích hợp API."""

    def test_m3_forgot_panel_and_trigger_button(self, html_soup: BeautifulSoup):
        btn_forgot = html_soup.find(id="btnMobileForgotPassword")
        assert btn_forgot is not None, "Thiếu nút #btnMobileForgotPassword trên màn đăng nhập"
        assert "openForgotPassword()" in btn_forgot.get("onclick", "")
        panel = html_soup.find(id="mobileForgotPasswordPanel")
        assert panel is not None, "Thiếu panel #mobileForgotPasswordPanel"

    def test_m3_otp_field_attributes(self, html_soup: BeautifulSoup):
        otp_input = html_soup.find(id="mobileForgotOtp")
        assert otp_input is not None, "Thiếu ô nhập OTP #mobileForgotOtp"
        assert otp_input.get("inputmode") == "numeric", "#mobileForgotOtp phải có inputmode='numeric'"
        assert otp_input.get("autocomplete") == "one-time-code", "#mobileForgotOtp phải có autocomplete='one-time-code'"
        assert otp_input.get("maxlength") == "6", "#mobileForgotOtp phải có maxlength='6'"

    def test_m3_reset_passwords_have_toggle_buttons(self, html_soup: BeautifulSoup):
        form_reset = html_soup.find(id="mobileForgotStepReset")
        assert form_reset is not None, "Thiếu form bước 3 #mobileForgotStepReset"
        assert html_soup.find(id="mobileForgotNewPassword") is not None
        assert html_soup.find(id="mobileForgotConfirmPassword") is not None
        btn_submit = html_soup.find(id="mobileBtnForgotSubmitReset")
        assert btn_submit is not None
        assert btn_submit.get("type") == "submit"

    def test_m3_backend_api_endpoints_exist(self, client: TestClient):
        # 1. Gửi OTP
        res_send = client.post("/api/auth3/forgot_password_send_otp", json={"email": "nep94121@gmail.com", "send_gmail": False})
        assert res_send.status_code in [200, 400], f"Endpoint /api/auth3/forgot_password_send_otp phản hồi bất thường: {res_send.status_code}"
        # 2. Reset mật khẩu
        res_reset = client.post("/api/auth3/forgot_password_reset", json={
            "email": "nep94121@gmail.com", "otp": "999999", "new_password": "new_password_123", "confirm_password": "new_password_123"
        })
        assert res_reset.status_code in [200, 400], f"Endpoint /api/auth3/forgot_password_reset phản hồi bất thường: {res_reset.status_code}"


# =============================================================================
# 5. KIỂM THỬ M4: BOTTOM SHEET GIỌNG NÓI
# =============================================================================
class TestM4VoiceBottomSheet:
    """Kiểm thử M4: Scrim, Bottom sheet, wavecircle, 12 thanh bars, timer, câu mẫu, kết quả."""

    def test_m4_bottom_sheet_structure(self, html_soup: BeautifulSoup, css_content: str):
        scrim = html_soup.find(id="mobileVoiceSheetScrim")
        assert scrim is not None, "Thiếu lớp nền mờ #mobileVoiceSheetScrim"
        sheet = html_soup.find(id="mobileVoiceBottomSheet")
        assert sheet is not None, "Thiếu bottom sheet #mobileVoiceBottomSheet"
        assert sheet.find(class_="handle") is not None, "Bottom sheet phải có thanh kéo .handle"
        assert sheet.find(class_="wavecircle") is not None, "Bottom sheet phải có vòng tròn sóng .wavecircle"

    def test_m4_volume_bars_exactly_twelve(self, html_soup: BeautifulSoup):
        bars_container = html_soup.find(id="mobileVoiceVolumeBars")
        assert bars_container is not None, "Thiếu #mobileVoiceVolumeBars trong bottom sheet"
        bars = bars_container.find_all("i")
        assert len(bars) == 12, f"Thanh sóng âm phải gồm đúng 12 vạch <i>, tìm thấy: {len(bars)}"

    def test_m4_timer_and_phrase(self, html_soup: BeautifulSoup):
        assert html_soup.find(id="mobileVoiceTimerCur") is not None, "Thiếu bộ đếm thời gian hiện tại #mobileVoiceTimerCur"
        assert html_soup.find(id="mobileVoiceTimerTotal") is not None, "Thiếu mốc thời gian tổng #mobileVoiceTimerTotal"
        phrase = html_soup.find(id="mobileVoicePhrase")
        assert phrase is not None, "Thiếu khung câu mẫu #mobileVoicePhrase"
        assert "jeb" not in phrase.text.lower() and ("đèn" in phrase.text.lower() or "cửa" in phrase.text.lower()), (
            f"Câu mẫu không được yêu cầu từ gọi 'Jeb' và phải có lệnh điều khiển nhà: {phrase.text!r}"
        )

    def test_m4_sheet_actions_and_result(self, html_soup: BeautifulSoup):
        assert html_soup.find(id="mobileBtnVoiceSheetStop") is not None
        assert html_soup.find(id="mobileBtnVoiceSheetCancel") is not None
        assert html_soup.find(id="mobileVoiceSheetResult") is not None


# =============================================================================
# 6. KIỂM THỬ M5: CAMERA QUÉT QR & BẮT TAY KHÁCH
# =============================================================================
class TestM5QrScanner:
    """Kiểm thử M5: Modal quét camera, khung ngắm 4 góc viền và API handshake."""

    def test_m5_scanner_modal_and_scanframe(self, html_soup: BeautifulSoup, css_content: str):
        modal = html_soup.find(id="mobileQrScannerModal")
        assert modal is not None, "Thiếu modal quét mã QR #mobileQrScannerModal"
        scanframe = modal.find(id="mobileScanFrame")
        assert scanframe is not None, "Thiếu khung ngắm #mobileScanFrame"
        for corner in ["tl", "tr", "bl", "br"]:
            assert scanframe.find("i", class_=corner) is not None, f"Khung ngắm thiếu góc .{corner}"

    def test_m5_camera_elements_and_buttons(self, html_soup: BeautifulSoup):
        video = html_soup.find(id="mobileQrVideo")
        assert video is not None, "Thiếu thẻ video #mobileQrVideo cho camera stream"
        assert video.has_attr("playsinline"), "#mobileQrVideo phải có playsinline"
        assert html_soup.find(id="mobileBtnStartCamera") is not None, "Thiếu nút #mobileBtnStartCamera"
        assert html_soup.find(id="mobileBtnManualCodeInput") is not None, "Thiếu nút #mobileBtnManualCodeInput"

    def test_m5_backend_handshake_endpoint(self, client: TestClient):
        # Legacy /api/auth3/guest_handshake and /api/auth3/guest_qr_current are 410 Gone after P0/P1 single-use invite hardening.
        res_invalid = client.post("/api/auth3/guest_handshake", json={"token": "test_invalid_token", "duration": "1d"})
        assert res_invalid.status_code == 410, f"Expected 410 Gone on legacy /api/auth3/guest_handshake, got: {res_invalid.status_code}"
        assert res_invalid.json().get("gone") is True

        res_legacy_qr = client.get("/api/auth3/guest_qr_current?duration=1d&host=localhost:8088&tier=3")
        assert res_legacy_qr.status_code in (405, 410)

        # Verify modern single-use invite creation (Owner cookie + PIN) and /guest redemption.
        from backend.auth import owner_pin

        owner_pin.setup_or_replace_pin("1234", "1234", allow_replace=True)
        owner_cookies = {"sh_session_token": "sess_owner_t1_nep94121", "session_token": "sess_owner_t1_nep94121"}
        res_create = client.post(
            "/api/auth3/guest_invites",
            json={"tier": 3, "ttl_sec": 600, "pin": "1234", "pin_confirm": "1234"},
            cookies=owner_cookies,
        )
        assert res_create.status_code == 200, f"Create single-use invite failed: {res_create.text}"
        created = res_create.json()
        assert created.get("ok") is True
        invite_path = str(created.get("path") or "")
        assert "/guest?token=" in invite_path
        res_redeem = client.get(invite_path, follow_redirects=False)
        assert res_redeem.status_code in (200, 302, 303, 307)
        if res_redeem.status_code in (302, 303, 307):
            assert res_redeem.cookies.get("sh_session_token") or "Set-Cookie" in str(res_redeem.headers)


# =============================================================================
# 7. KIỂM THỬ CHÍNH SÁCH ANDROID SCOPE FROZEN (REQUIREMENT R3)
# =============================================================================
class TestAndroidScopePolicy:
    """Kiểm tra chính sách Requirement R3: Mã nguồn Android Compose được giữ nguyên trạng."""

    def test_android_main_screen_frozen_and_valid(self):
        main_screen_path = ROOT / "app" / "app-core" / "src" / "main" / "kotlin" / "vn" / "edu" / "hust" / "seee" / "smarthome" / "ui" / "main" / "MainScreen.kt"
        assert main_screen_path.exists(), f"Không tìm thấy file {main_screen_path}"
        content = main_screen_path.read_text(encoding="utf-8")
        assert "package vn.edu.hust.seee.smarthome.ui.main" in content
        assert "@Composable" in content
        assert "fun MainScreen" in content
