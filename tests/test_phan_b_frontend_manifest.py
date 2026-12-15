"""PHẦN B (giao diện & PWA): manifest, link manifest, nút Tắt/Bật lệnh, ghi đè lệnh trùng, xoá lỗi đăng nhập cũ."""

import json
import pathlib
import re

import pytest
from starlette.testclient import TestClient

from backend.server import app

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
MANIFEST_RE = re.compile(r"<link\s+[^>]*rel=[\"']manifest[\"'][^>]*>", re.IGNORECASE)


def _read(rel: str) -> str:
    return (WEB / rel).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.mark.parametrize("path", ["/manifest", "/manifest.json", "/manifest.webmanifest"])
def test_manifest_routes_return_valid_json(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert "application/manifest+json" in resp.headers["content-type"]
    data = resp.json()
    for key in ("name", "short_name", "start_url", "display", "icons", "scope", "background_color", "theme_color"):
        assert key in data, key
    assert data["start_url"] == "/app"
    assert data["scope"] == "/"
    assert data["display"] == "standalone"
    assert data["icons"]
    for icon in data["icons"]:
        assert icon["src"] and icon["sizes"] and icon["type"]


def test_manifest_icons_are_served(client):
    data = client.get("/manifest").json()
    sizes = set()
    for icon in data["icons"]:
        resp = client.get(icon["src"])
        assert resp.status_code == 200, icon["src"]
        assert resp.headers["content-type"].startswith("image/png")
        assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"
        sizes.add(icon["sizes"])
    assert {"192x192", "512x512"} <= sizes


def test_manifest_file_is_valid_utf8_json():
    raw = (WEB / "manifest.webmanifest").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" not in raw
    json.loads(raw.decode("utf-8"))


@pytest.mark.parametrize("path", ["/", "/app"])
def test_pages_link_manifest(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    match = MANIFEST_RE.search(resp.text)
    assert match, f"{path} thiếu <link rel=manifest>"
    assert "/manifest.webmanifest" in match.group(0)


def test_automation_panel_toggle_command_ui():
    js = _read("js/automation_panel.js")
    assert 'data-ap-action="toggle-command"' in js
    assert 'act === "toggle-command"' in js
    assert "cmd.enabled === undefined ? true : Boolean(cmd.enabled)" in js
    assert 'enabled ? "" : "is-disabled"' in js
    assert "Đang bật" in js and "Đang tắt" in js
    assert "`/api/scenes/${encodeURIComponent(id)}`" in js
    assert "đang bị tắt." in js


def test_automation_panel_duplicate_command_overwrite_flow():
    js = _read("js/automation_panel.js")
    assert "res.status === 409" in js
    assert "data.duplicate === true" in js
    assert "overwrite = true" in js
    assert "đã tồn tại. Bạn có muốn ghi đè không?" in js
    assert "window.confirm" in js
    assert "không ghi đè" in js


def test_forgot_password_clears_stale_login_error():
    app_js = _read("js/app.js")
    m = re.search(r"function switchLoginGateTab\(.*?\n  }\n", app_js, re.S)
    assert m
    body = m.group(0)
    assert "clearGateStatusBox()" in body
    assert "gateStatusBox.textContent = \"\"" in app_js

    auth_js = _read("js/auth_pages.js")
    m2 = re.search(r"forgotLink\.addEventListener\('click'.*?\n      \}\);", auth_js, re.S)
    assert m2
    assert "clearStatus(statusBox)" in m2.group(0)

    mob = _read("js/mobile_app.js")
    for fn in ("openForgotPassword", "closeForgotPassword"):
        m3 = re.search(r"function " + fn + r"\(\) \{\n(.*?)\n    \}\n", mob, re.S)
        assert m3, fn
        assert "clearMobileLoginErrors()" in m3.group(1), fn
    assert "'mobileLoginMsg'" in mob and "showMobileActionError('')" in mob