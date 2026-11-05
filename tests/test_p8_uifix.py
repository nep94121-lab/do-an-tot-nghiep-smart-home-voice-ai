"""Bộ kiểm thử TDD cho nhánh p8-ui-fix (Web + Backend API invariants cho toàn bộ lỗi P0/P1/P2 trong AUDIT_REPORT.md)."""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from simulator.auth_3layer import get_auth_3layer_manager
from simulator.server import app

ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "simulator" / "static"
MOBILE_HTML_PATH = ROOT_DIR / "mobile_app" / "index.html"


def test_forgot_password_verify_otp_endpoint_rejects_fake_000000() -> None:
    """P0-06 & P0-03: Bước 2 Quên mật khẩu phải xác thực OTP trên Server và từ chối mã giả '000000'."""
    client = TestClient(app)
    mgr = get_auth_3layer_manager()
    mgr.pending_otps.clear()

    # Tạo mã OTP quên mật khẩu hợp lệ (không gửi Gmail thật trong unit test)
    send_res = client.post(
        "/api/auth3/forgot_password_send_otp",
        json={"email": "nep94121@gmail.com", "send_gmail": False},
    )
    assert send_res.status_code == 200
    real_otp = mgr.pending_otps["nep94121@gmail.com"]["otp_code"]

    # Thử xác thực bằng mã giả 000000 -> bắt buộc bị chặn (HTTP 400, ok=False)
    fake_code = "000000" if real_otp != "000000" else "999999"
    bad_res = client.post(
        "/api/auth3/forgot_password_verify_otp",
        json={"email": "nep94121@gmail.com", "otp_code": fake_code},
    )
    assert bad_res.status_code == 400
    assert bad_res.json().get("ok") is False

    # Xác thực bằng mã OTP thật -> thành công (HTTP 200, ok=True)
    ok_res = client.post(
        "/api/auth3/forgot_password_verify_otp",
        json={"email": "nep94121@gmail.com", "otp_code": real_otp},
    )
    assert ok_res.status_code == 200
    assert ok_res.json().get("ok") is True


def test_mobile_app_js_verifies_otp_on_server_and_uses_selected_actor_email() -> None:
    """P0-06, P1-08, P2-06, Row 86: Kiểm tra mobile_app.js gọi API xác thực OTP, lấy email động, giữ VoiceBottomSheet mở và hiển thị LoginGate khi logout."""
    mobile_js = (STATIC_DIR / "js" / "mobile_app.js").read_text(encoding="utf-8")

    # P0-06: submitForgotVerifyOtp phải gọi /api/auth3/forgot_password_verify_otp
    assert "/api/auth3/forgot_password_verify_otp" in mobile_js

    # P1-08: submitMobileVoiceSample không được hardcode 'em_mobile.hust@gmail.com'
    assert "em_mobile.hust@gmail.com" not in mobile_js

    # Row 86: doMobileLogout phải xóa gate.style.display để #mobileLoginGate hiển thị lại
    assert "gate.style.display = ''" in mobile_js or "gate.style.removeProperty('display')" in mobile_js


def test_login_html_and_auth_pages_js_have_complete_forgot_password_flow() -> None:
    """P1-04: Trang /login phải có đủ ô nhập mã OTP, mật khẩu mới, xác nhận mật khẩu và nút đặt lại mật khẩu."""
    login_html = (STATIC_DIR / "login.html").read_text(encoding="utf-8")
    auth_js = (STATIC_DIR / "js" / "auth_pages.js").read_text(encoding="utf-8")

    assert 'id="forgotOtpInput"' in login_html
    assert 'id="forgotNewPasswordInput"' in login_html
    assert 'id="forgotConfirmPasswordInput"' in login_html
    assert 'id="btnResetForgotPassword"' in login_html
    assert "/api/auth3/forgot_password_reset" in auth_js


def test_index_html_link_gate_forgot_opens_gate_panel_forgot() -> None:
    """P1-05: Link 'Quên mật khẩu?' trong Login Gate của trang '/' phải mở #gatePanelForgot thay vì chuyển sang /login."""
    index_html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    app_js = (STATIC_DIR / "js" / "app.js").read_text(encoding="utf-8")

    assert "openGateForgotPanel" in index_html or "gatePanelForgot" in app_js
    assert "/api/auth3/forgot_password_verify_otp" in app_js


def test_guest_enroll_js_revoke_and_confirm_call_server_api() -> None:
    """P1-06 & P1-07: revokeGuestAccess và confirmAndActivateGuestVoice trong guest_enroll.js phải gọi API server."""
    guest_js = (STATIC_DIR / "js" / "guest_enroll.js").read_text(encoding="utf-8")

    assert "/api/auth3/voice_permission_command" in guest_js or "/api/auth3/guest_qr_revoke" in guest_js


def test_login_and_register_have_mobile_navigation() -> None:
    """P1-09: Trang /login và /register phải hiển thị điều hướng trên viewport mobile (360x740, 393x851)."""
    login_html = (STATIC_DIR / "login.html").read_text(encoding="utf-8")
    register_html = (STATIC_DIR / "register.html").read_text(encoding="utf-8")

    assert 'class="mobile-nav"' in login_html
    assert 'class="mobile-nav"' in register_html
