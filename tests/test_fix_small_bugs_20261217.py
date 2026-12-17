"""Targeted regression tests for the 9 small bugs fixed on fix-small-bugs-20261217."""

from __future__ import annotations

import asyncio
import json
import pathlib
import re
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from backend.auth.session_store import get_session_store
from backend.automation_repo import clear_all_rules_and_commands, list_custom_commands
from backend.engine.constants_and_time import get_vn_now
from backend.live.tts_rejection_vi import skip_live_tts_synthesis
from backend.server import _REST_ENGINE, app

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _run(coro):
    return asyncio.run(coro)


@pytest.fixture()
def owner_client():
    clear_all_rules_and_commands()
    for did in (
        "main_door",
        "living_room_light",
        "bedroom_light",
        "garden_pump",
        "alarm_siren",
        "speaker_amp",
    ):
        act = "close" if did == "main_door" else "turn_off"
        _run(_REST_ENGINE.execute_device_action(did, act, source="pytest_setup", bypass_rbac=True))

    store = get_session_store()
    sess = store.create_session(
        user_id="tuan_anh",
        display_name="Nguyễn Tuấn Anh",
        role="ADMIN",
        tier=1,
    )
    tok = getattr(sess, "session_token", None) or getattr(sess, "session_id", None)
    client = TestClient(app)
    client.headers["Authorization"] = f"Bearer {tok}"
    client.cookies.set("smarthome_session", tok)
    yield client, sess
    clear_all_rules_and_commands()


def _state_map(state_json: dict) -> dict[str, str]:
    devs = state_json.get("devices")
    if isinstance(devs, list):
        return {str(d["id"]): str(d["state"]) for d in devs if isinstance(d, dict) and d.get("id")}
    if isinstance(devs, dict):
        return {str(k): str(v.get("state")) for k, v in devs.items() if isinstance(v, dict)}
    return {}


@pytest.mark.parametrize(
    "utterance",
    [
        "tắt tất cả",
        "tắt hết",
        "tắt toàn bộ",
        "tắt tất cả đi",
        "tat tat ca",
        "tat het",
    ],
)
def test_bug1_turn_off_all_bare_phrases(owner_client, utterance):
    client, _ = owner_client
    _run(_REST_ENGINE.execute_device_action("bedroom_light", "turn_on", source="setup", bypass_rbac=True))
    _run(_REST_ENGINE.execute_device_action("main_door", "open", source="setup", bypass_rbac=True))

    with skip_live_tts_synthesis():
        resp = client.post("/api/text_command", json={"text": utterance})
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["executed"] is True
    assert data["reply"] == "Đã tắt tất cả thiết bị."
    assert not re.search(r"(?:^|\s)ạ(?:$|[\s.,!?])", data["reply"].lower())

    st = _state_map(client.get("/api/state").json())
    assert st["living_room_light"] == "OFF"
    assert st["bedroom_light"] == "OFF"
    assert st["garden_pump"] == "OFF"
    assert st["alarm_siren"] == "OFF"
    assert st["speaker_amp"] == "OFF"
    assert st["main_door"] == "CLOSED"


@pytest.mark.parametrize("utterance", ["bật tất cả", "bật tất cả thiết bị"])
def test_bug1_turn_on_all_respects_safe_device_rules(owner_client, utterance):
    client, _ = owner_client
    with skip_live_tts_synthesis():
        resp = client.post("/api/text_command", json={"text": utterance})
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["executed"] is True
    assert data["reply"] == "Đã bật tất cả thiết bị."

    st = _state_map(client.get("/api/state").json())
    assert st["living_room_light"] == "ON"
    assert st["bedroom_light"] == "ON"
    assert st["speaker_amp"] == "ON"
    assert st["main_door"] == "CLOSED"
    assert st["alarm_siren"] == "OFF"
    assert st["garden_pump"] == "OFF"


@pytest.mark.parametrize("bad_phrase", ["tắt hết nhạc", "tắt tất cả lịch", "tắt tivi"])
def test_bug1_non_device_all_phrases_do_not_execute_all_devices(owner_client, bad_phrase):
    client, _ = owner_client
    _run(_REST_ENGINE.execute_device_action("living_room_light", "turn_on", source="setup", bypass_rbac=True))
    with skip_live_tts_synthesis():
        resp = client.post("/api/text_command", json={"text": bad_phrase})
    assert resp.status_code == 200
    assert resp.json().get("executed") is False
    assert _state_map(client.get("/api/state").json())["living_room_light"] == "ON"


def test_bug2_current_time_vietnam_reply(owner_client):
    client, _ = owner_client
    now_before = get_vn_now()
    with skip_live_tts_synthesis():
        resp = client.post("/api/text_command", json={"text": "mấy giờ rồi"})
    now_after = get_vn_now()
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["kind"] == "time_query"
    assert data["timezone"] == "Asia/Ho_Chi_Minh"
    assert re.fullmatch(r"Bây giờ là \d{2} giờ \d{2} phút\.", data["reply"])
    assert not re.search(r"(?:^|\s)ạ(?:$|[\s.,!?])", data["reply"].lower())
    assert data["time_hhmm"] in {now_before.strftime("%H:%M"), now_after.strftime("%H:%M")}


@pytest.mark.parametrize(
    "utterance,expected_phrase",
    [
        ("Dạy câu 'test_s1_di_ngu' là tắt đèn phòng khách và đóng cửa chính", "test_s1_di_ngu"),
        ("Dạy câu 'test_s2_xem_phim': bật đèn phòng ngủ", "test_s2_xem_phim"),
        ("Dạy câu 'test_s3_ra_ngoai' thì tắt đèn phòng khách", "test_s3_ra_ngoai"),
        ("Dạy câu 'test_s4_ve_nha'=bật đèn phòng khách", "test_s4_ve_nha"),
    ],
)
def test_bug3_custom_create_text_strips_prefix_and_quotes(owner_client, utterance, expected_phrase):
    client, _ = owner_client
    with skip_live_tts_synthesis():
        resp = client.post("/api/text_command", json={"text": utterance})
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    scene = data.get("scene") or data.get("command") or {}
    assert scene.get("phrase") == expected_phrase
    assert "'" not in scene.get("phrase", "") and '"' not in scene.get("phrase", "")
    assert not scene.get("phrase", "").lower().startswith("dạy")


def test_bug3_does_not_hijack_conditional_rule(owner_client):
    client, _ = owner_client
    with skip_live_tts_synthesis():
        resp = client.post(
            "/api/text_command",
            json={"text": "tạo lệnh cứ nhiệt độ trên 30 thì bật máy bơm"},
        )
    assert resp.status_code == 200
    assert list_custom_commands(include_disabled=True) == []


def test_bug4_and_bug5_home_ui_contracts_and_backend(owner_client):
    client, _ = owner_client
    app_js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'data-auto-act="toggle-scene"' in app_js
    assert 'act === "toggle-scene"' in app_js
    assert "res.status === 409 || data.duplicate === true" in app_js
    assert "payload.overwrite = true" in app_js

    # Create + duplicate check
    r1 = client.post(
        "/api/scenes",
        json={"phrase": "test_home_scene", "steps": [{"device_id": "living_room_light", "action": "turn_on"}]},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    if d1.get("requires_confirmation"):
        rc = client.post("/api/automation/confirm", json={"pending_id": d1["pending_id"], "confirmed": True})
        assert rc.status_code == 200
    r_dup = client.post(
        "/api/scenes",
        json={"phrase": "test_home_scene", "steps": [{"device_id": "bedroom_light", "action": "turn_off"}]},
    )
    assert r_dup.status_code == 409 and r_dup.json()["duplicate"] is True

    cid = list_custom_commands(include_disabled=True)[0]["command_id"]
    rp = client.patch(f"/api/scenes/{cid}", json={"enabled": False})
    assert rp.status_code == 200 and rp.json()["enabled"] is False
    r_run = client.post(f"/api/scenes/{cid}/run")
    assert r_run.status_code == 409 and r_run.json()["disabled"] is True


def test_bug6_manifest_returns_200(owner_client):
    client, _ = owner_client
    for p in ("/manifest", "/manifest.json", "/manifest.webmanifest"):
        r = client.get(p)
        assert r.status_code == 200
        assert "application/manifest+json" in r.headers["content-type"]
        data = r.json()
        assert data.get("start_url") == "/app"


def test_bug8_safe_next_url_resolver():
    node_exe = shutil.which("node")
    assert node_exe is not None, "node is required to verify auth_pages.js"
    auth_js_path = (ROOT / "web" / "js" / "auth_pages.js").as_posix()
    script = f"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync({json.dumps(auth_js_path)}, 'utf8');
function runCase(searchStr) {{
  const win = {{
    location: {{ origin: 'http://127.0.0.1:18093', search: searchStr, href: '' }},
    addEventListener: () => {{}},
  }};
  const doc = {{
    addEventListener: () => {{}},
    getElementById: () => null,
  }};
  const ctx = {{ window: win, document: doc, URL, URLSearchParams, console }};
  vm.runInNewContext(code, ctx);
  return win.__resolveSafeNextUrl();
}}
const cases = [
  ['?next=/logs', '/logs'],
  ['?next=%2Flogs%3Ftab%3Dauth', '/logs?tab=auth'],
  ['?next=%2Fautomation%23rules', '/automation#rules'],
  ['?next=/app', '/app'],
  ['', '/'],
  ['?next=https://evil.com/logs', '/'],
  ['?next=//evil.com/logs', '/'],
  ['?next=/\\\\evil.com', '/'],
  ['?next=javascript:alert(1)', '/'],
  ['?next=/login', '/'],
  ['?next=/register', '/'],
  ['?next=/logs%0d%0a', '/'],
];
for (const [inp, exp] of cases) {{
  const got = runCase(inp);
  if (got !== exp) {{
    console.error('MISMATCH', inp, 'expected', exp, 'got', got);
    process.exit(1);
  }}
}}
console.log('SAFE_NEXT_OK', cases.length);
"""
    proc = subprocess.run([node_exe, "-e", script], capture_output=True, text=True, check=True)
    assert "SAFE_NEXT_OK" in proc.stdout


def test_bug9_guest_name_input_and_api(owner_client):
    client, _ = owner_client
    idx_html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app_js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    mob_html = (ROOT / "web" / "mobile" / "index.html").read_text(encoding="utf-8")
    mob_js = (ROOT / "web" / "js" / "mobile_app.js").read_text(encoding="utf-8")

    assert 'id="ownerGuestInviteName"' in idx_html
    assert 'id="ownerGuestNameRow"' in idx_html
    assert 'id="ownerGuestNameLabel"' in idx_html
    assert "guest_name" in app_js and "ownerGuestInviteName" in app_js

    assert 'id="mobileQrGuestNameInput"' in mob_html
    assert 'id="mobileQrGuestNameBadge"' in mob_html
    assert "guest_name" in mob_js and "mobileQrGuestNameInput" in mob_js

    res = client.post(
        "/api/auth3/guest_invites",
        json={"tier": 3, "duration_code": "1d", "pin": "1357", "pin_confirm": "1357", "guest_name": "Anh Minh Demo"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["guest_name"] == "Anh Minh Demo"

    listed = client.get("/api/auth3/guest_invites").json()
    assert listed["ok"] is True
    assert any(inv.get("guest_name") == "Anh Minh Demo" for inv in listed["invites"])
