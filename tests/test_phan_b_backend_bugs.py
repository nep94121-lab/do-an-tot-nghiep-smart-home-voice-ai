"""PHẦN B (backend + mobile UI + offline STT): regression tests for Bugs 1, 2, 3, 4, 5, 8."""

from __future__ import annotations

import asyncio
import base64
import pathlib
import re
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.ai_tool_registry import dispatch_tool
from backend.auth.session_store import UserSession, get_session_store
from backend.automation_repo import (
    clear_all_rules_and_commands,
    list_custom_commands,
    upsert_custom_command,
)
from backend.compound_nlu import process_compound_nlu_command
from backend.engine.constants_and_time import get_vn_now
from backend.live.gemini_bridge import LiveBridgeSession
from backend.live.prompt_builder import ALL_TOOLS
from backend.live.tts_rejection_vi import skip_live_tts_synthesis
from backend.rule_engine import SmartHomeEngine
from backend.server import _REST_ENGINE, app
from backend.voice.session_voice_command import process_session_voice_command
from backend.voice.vietnamese_stt import preload_local_stt_models

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


@pytest.fixture()
def owner_client():
    """Authenticated Tier-1 owner TestClient with clean devices & custom commands."""
    clear_all_rules_and_commands()
    for did, st in (
        ("main_door", "CLOSED"),
        ("living_room_light", "OFF"),
        ("bedroom_light", "OFF"),
        ("garden_pump", "OFF"),
        ("alarm_siren", "OFF"),
        ("speaker_amp", "OFF"),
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


def _device_state_map(state_json: dict[str, Any]) -> dict[str, str]:
    devs = state_json.get("devices")
    if isinstance(devs, list):
        return {str(d["id"]): str(d["state"]) for d in devs if isinstance(d, dict) and d.get("id")}
    if isinstance(devs, dict):
        return {str(k): str(v.get("state")) for k, v in devs.items() if isinstance(v, dict)}
    return {}


# =============================================================================
# BUG 1: "tắt tất cả thiết bị" state sync & actual result-based reply
# =============================================================================


def test_bug1_turn_off_all_devices_report_sequence(owner_client):
    client, _ = owner_client
    with skip_live_tts_synthesis():
        r1 = client.post("/api/text_command", json={"text": "tắt đèn phòng khách"})
        r2 = client.post("/api/text_command", json={"text": "mở cửa chính"})
        r3 = client.post("/api/text_command", json={"text": "bật đèn phòng ngủ"})
        assert r1.status_code == 200 and r2.status_code == 200 and r3.status_code == 200

        st_before = _device_state_map(client.get("/api/state").json())
        assert st_before["bedroom_light"] == "ON"
        assert st_before["main_door"] == "OPEN"

        r4 = client.post("/api/text_command", json={"text": "tắt tất cả thiết bị"})
        assert r4.status_code == 200
        d4 = r4.json()
        assert d4["ok"] is True
        assert d4["reply"] == "Đã tắt tất cả thiết bị."
        assert "bật đèn phòng ngủ" not in d4["reply"].lower()

        snap_map = _device_state_map(d4["snapshot"])
        api_map = _device_state_map(client.get("/api/state").json())
        for expected_map in (snap_map, api_map):
            assert expected_map["living_room_light"] == "OFF"
            assert expected_map["bedroom_light"] == "OFF"
            assert expected_map["garden_pump"] == "OFF"
            assert expected_map["alarm_siren"] == "OFF"
            assert expected_map["speaker_amp"] == "OFF"
            assert expected_map["main_door"] == "CLOSED"


def test_bug1_turn_off_all_devices_after_ui_toggle_with_client_seq(owner_client):
    client, _ = owner_client
    # Simulate UI toggle sending client_id + client_seq + client_ts_ms
    _run(
        _REST_ENGINE.execute_device_action(
            "bedroom_light",
            "turn_on",
            source="web_ui_toggle",
            bypass_rbac=True,
            client_id="web_tab_1",
            client_seq=5,
            client_ts_ms=1797330000000,
        )
    )
    _run(
        _REST_ENGINE.execute_device_action(
            "main_door",
            "open",
            source="web_ui_toggle",
            bypass_rbac=True,
            client_id="web_tab_1",
            client_seq=6,
            client_ts_ms=1797330001000,
        )
    )
    with skip_live_tts_synthesis():
        r = client.post("/api/text_command", json={"text": "tắt tất cả thiết bị"})
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["reply"] == "Đã tắt tất cả thiết bị."
    api_map = _device_state_map(client.get("/api/state").json())
    assert api_map["bedroom_light"] == "OFF"
    assert api_map["main_door"] == "CLOSED"


def test_bug1_sync_from_shared_store_does_not_clobber_active_mutation():
    eng = SmartHomeEngine()
    _run(eng.execute_device_action("bedroom_light", "turn_on", bypass_rbac=True))
    eng._mutation_depth = 1
    try:
        eng.devices["bedroom_light"]["state"] = "OFF"
        res = eng.sync_from_shared_store(force=True)
        assert res is False
        assert eng.devices["bedroom_light"]["state"] == "OFF"
    finally:
        eng._mutation_depth = 0


def test_bug1_reports_error_when_device_fails_to_change(owner_client, monkeypatch):
    client, _ = owner_client
    _run(_REST_ENGINE.execute_device_action("bedroom_light", "turn_on", bypass_rbac=True))

    orig_exec = _REST_ENGINE.execute_device_action

    async def fake_exec(device_id, action="", *args, **kwargs):
        if device_id == "all_devices":
            return {
                "ok": True,
                "results": [
                    {"ok": True, "device_id": "living_room_light", "state": "OFF", "already_in_state": True},
                    {"ok": True, "device_id": "bedroom_light", "state": "ON", "stale_ignored": True, "already_in_state": True},
                    {"ok": True, "device_id": "garden_pump", "state": "OFF", "already_in_state": True},
                    {"ok": True, "device_id": "alarm_siren", "state": "OFF", "already_in_state": True},
                    {"ok": True, "device_id": "speaker_amp", "state": "OFF", "already_in_state": True},
                    {"ok": True, "device_id": "main_door", "state": "CLOSED", "already_in_state": True},
                ],
            }
        return await orig_exec(device_id, action, *args, **kwargs)

    monkeypatch.setattr(_REST_ENGINE, "execute_device_action", fake_exec)
    with skip_live_tts_synthesis():
        r = client.post("/api/text_command", json={"text": "tắt tất cả thiết bị"})
    assert r.status_code == 409
    data = r.json()
    assert data["ok"] is False
    assert "đèn phòng ngủ" in data["reply"].lower()
    assert "đã tắt tất cả" not in data["reply"].lower()


# =============================================================================
# BUG 2: "mấy giờ rồi" VN time query (text, voice, Live tool)
# =============================================================================


@pytest.mark.parametrize(
    "utterance",
    [
        "mấy giờ rồi",
        "bây giờ là mấy giờ?",
        "hiện tại mấy giờ",
        "xem giờ",
        "giờ hiện tại",
    ],
)
def test_bug2_time_query_text_command(owner_client, utterance):
    client, _ = owner_client
    now_before = get_vn_now()
    with skip_live_tts_synthesis():
        r = client.post("/api/text_command", json={"text": utterance})
    now_after = get_vn_now()
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["kind"] == "time_query"
    assert data["timezone"] == "Asia/Ho_Chi_Minh"
    reply = data["reply"]
    assert re.fullmatch(r"Bây giờ là \d{2} giờ \d{2} phút\.", reply), reply
    assert not re.search(r"(?:^|\s)(?:ạ|nhé)(?:$|[\s.,!?])", reply.lower()), reply
    allowed_hhmm = {now_before.strftime("%H:%M"), now_after.strftime("%H:%M")}
    assert data["time_hhmm"] in allowed_hhmm


def test_bug2_time_query_voice_and_live_tool(owner_client):
    _, sess = owner_client
    with skip_live_tts_synthesis():
        out, code = _run(
            process_session_voice_command(
                engine=_REST_ENGINE,
                session=sess,
                payload={"transcript": "mấy giờ rồi", "require_wake_word": False},
            )
        )
    assert code == 200
    assert out["ok"] is True
    assert re.fullmatch(r"Bây giờ là \d{2} giờ \d{2} phút\.", out["reply"]), out["reply"]

    # Tool registry & LiveBridgeSession parity
    live_tool_names = {d.name for d in (ALL_TOOLS[0].function_declarations or [])}
    assert "get_current_time" in live_tool_names

    reg_res = _run(dispatch_tool("get_current_time", {}, engine=_REST_ENGINE, session=sess))
    assert reg_res["ok"] is True
    assert re.fullmatch(r"Bây giờ là \d{2} giờ \d{2} phút\.", reg_res["reply"])

    bridge = LiveBridgeSession(ws=None, engine=_REST_ENGINE, ws_session=sess)
    live_res = _run(bridge.handle_tool_call(SimpleNamespace(name="get_current_time", args={})))
    assert live_res["ok"] is True
    assert re.fullmatch(r"Bây giờ là \d{2} giờ \d{2} phút\.", live_res["reply"])


def test_bug2_time_query_does_not_hijack_sensor_or_schedule(owner_client):
    client, _ = owner_client
    with skip_live_tts_synthesis():
        r_temp = client.post("/api/text_command", json={"text": "nhiệt độ trong phòng bây giờ là bao nhiêu"})
    assert r_temp.status_code == 200
    assert r_temp.json().get("kind") == "sensor_query"


# =============================================================================
# BUG 3: "Dạy câu 'X' là ..." strips prefix and quotes cleanly
# =============================================================================


@pytest.mark.parametrize(
    "text,expected_phrase",
    [
        ("Dạy câu 'test_maymoi_di_ngu' là tắt đèn phòng khách và đóng cửa chính", "test_maymoi_di_ngu"),
        ("dạy lệnh 'ra ngoài rồi' là tắt đèn phòng ngủ và đóng cửa chính", "ra ngoài rồi"),
        ('Dạy câu "về nhà" là bật đèn phòng khách', "về nhà"),
    ],
)
def test_bug3_teach_custom_command_strips_day_cau_prefix(owner_client, text, expected_phrase):
    client, _ = owner_client
    with skip_live_tts_synthesis():
        r = client.post("/api/text_command", json={"text": text})
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    scene = data.get("scene") or data.get("command") or {}
    assert scene.get("phrase") == expected_phrase
    assert not scene.get("phrase", "").lower().startswith("dạy")
    assert "'" not in scene.get("phrase", "") and '"' not in scene.get("phrase", "")


# =============================================================================
# BUG 4: Duplicate custom command warns / asks confirmation before overwriting
# =============================================================================


def test_bug4_rest_api_duplicate_scene_returns_409_until_overwrite(owner_client):
    client, _ = owner_client
    # 1. Create initial 2-step scene
    r1 = client.post(
        "/api/scenes",
        json={
            "phrase": "test_maymoi_di_ngu",
            "steps": [
                {"device_id": "living_room_light", "action": "turn_off"},
                {"device_id": "main_door", "action": "close"},
            ],
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    if d1.get("requires_confirmation"):
        rc1 = client.post(
            "/api/automation/confirm",
            json={"pending_id": d1["pending_id"], "confirmed": True},
        )
        assert rc1.status_code == 200

    # 2. Attempt duplicate WITHOUT overwrite -> 409 + original 2 steps preserved
    r2 = client.post(
        "/api/scenes",
        json={
            "phrase": "test_maymoi_di_ngu",
            "steps": [{"device_id": "bedroom_light", "action": "turn_off"}],
        },
    )
    assert r2.status_code == 409
    d2 = r2.json()
    assert d2["ok"] is False
    assert d2["duplicate"] is True
    assert d2["existing_command"]["phrase"] == "test_maymoi_di_ngu"
    assert len(list_custom_commands(include_disabled=True)[0]["steps"]) == 2

    # 3. Retry WITH overwrite=True -> allowed to stage & confirm overwrite
    r3 = client.post(
        "/api/scenes",
        json={
            "phrase": "test_maymoi_di_ngu",
            "steps": [{"device_id": "bedroom_light", "action": "turn_off"}],
            "overwrite": True,
        },
    )
    assert r3.status_code == 200
    d3 = r3.json()
    if d3.get("requires_confirmation"):
        assert "ghi đè" in d3["prompt_question"].lower()
        rc3 = client.post(
            "/api/automation/confirm",
            json={"pending_id": d3["pending_id"], "confirmed": True},
        )
        assert rc3.status_code == 200
    cmds_after = list_custom_commands(include_disabled=True)
    assert len(cmds_after) == 1
    assert len(cmds_after[0]["steps"]) == 1
    assert cmds_after[0]["steps"][0]["device_id"] == "bedroom_light"


def test_bug4_nlu_and_live_tool_duplicate_asks_confirmation(owner_client):
    client, sess = owner_client
    upsert_custom_command(
        phrase="chế độ ngủ",
        steps=[
            {"device_id": "living_room_light", "action": "turn_off"},
            {"device_id": "main_door", "action": "close"},
        ],
        owner_user_id="tuan_anh",
        owner_tier=1,
    )
    with skip_live_tts_synthesis():
        r_dup = client.post(
            "/api/text_command",
            json={"text": "Tạo lệnh 'chế độ ngủ' là tắt đèn phòng ngủ"},
        )
    assert r_dup.status_code == 200
    d_dup = r_dup.json()
    assert d_dup["requires_confirmation"] is True
    assert d_dup.get("duplicate") is True
    assert "đã tồn tại" in d_dup["reply"].lower()
    assert not re.search(r"(?:^|\s)(?:ạ|nhé)(?:$|[\s.,!?])", d_dup["reply"].lower())
    # Original still has 2 steps
    assert len(list_custom_commands(include_disabled=True)[0]["steps"]) == 2

    # Cancel -> keeps 2 steps
    with skip_live_tts_synthesis():
        r_no = client.post("/api/text_command", json={"text": "không"})
    assert r_no.status_code == 200
    assert len(list_custom_commands(include_disabled=True)[0]["steps"]) == 2

    # Live tool duplicate check
    bridge = LiveBridgeSession(ws=None, engine=_REST_ENGINE, ws_session=sess)
    live_dup = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="create_custom_scene",
                args={"phrase": "chế độ ngủ", "steps_text": "tắt đèn phòng ngủ"},
            )
        )
    )
    assert live_dup["requires_confirmation"] is True
    assert live_dup.get("duplicate") is True
    assert "đã tồn tại" in live_dup["reply"].lower()
    assert not re.search(r"(?:^|\s)(?:ạ|nhé)(?:$|[\s.,!?])", live_dup["reply"].lower())


# =============================================================================
# BUG 5: Disabled custom commands stay visible, toggleable, and reply clearly
# =============================================================================


def test_bug5_disabled_scene_visible_and_clear_reply_everywhere(owner_client):
    client, sess = owner_client
    created = upsert_custom_command(
        phrase="test_maymoi_2",
        steps=[{"device_id": "bedroom_light", "action": "turn_on"}],
        owner_user_id="tuan_anh",
        owner_tier=1,
        enabled=True,
    )
    cid = created["command_id"]

    # Disable via PATCH /api/scenes/{cid} -> MUST execute immediately with NO confirmation!
    rp = client.patch(f"/api/scenes/{cid}", json={"enabled": False})
    assert rp.status_code == 200
    dp = rp.json()
    assert dp["ok"] is True
    assert dp["executed"] is True
    assert not dp.get("requires_confirmation"), dp
    assert dp["enabled"] is False
    assert dp["scene"]["enabled"] is False
    snap_scenes = (dp.get("snapshot") or {}).get("scenes") or []
    snap_hit = [s for s in snap_scenes if s["command_id"] == cid]
    assert len(snap_hit) == 1 and snap_hit[0]["enabled"] is False

    # 1. GET /api/scenes MUST still include disabled scene with enabled=False
    scenes_resp = client.get("/api/scenes").json()
    assert scenes_resp["ok"] is True
    found = [s for s in scenes_resp["scenes"] if s["command_id"] == cid]
    assert len(found) == 1
    assert found[0]["enabled"] is False

    # 2. POST /api/scenes/{cid}/run returns 409 + clear disabled reply
    run_resp = client.post(f"/api/scenes/{cid}/run")
    assert run_resp.status_code == 409
    run_data = run_resp.json()
    assert run_data["ok"] is False
    assert run_data["disabled"] is True
    assert run_data["reply"] == "Lệnh 'test_maymoi_2' hiện đang bị tắt."

    # 3. Text command reports clearly (NOT "Tôi chưa nghe rõ lệnh...") and 0 devices change
    with skip_live_tts_synthesis():
        txt_resp = client.post("/api/text_command", json={"text": "test_maymoi_2"})
    assert txt_resp.status_code == 200
    txt_data = txt_resp.json()
    assert txt_data["ok"] is False
    assert txt_data["disabled"] is True
    assert txt_data["executed"] is False
    assert txt_data["reply"] == "Lệnh 'test_maymoi_2' hiện đang bị tắt."
    assert _device_state_map(client.get("/api/state").json())["bedroom_light"] == "OFF"

    # 4. Voice command reports clearly
    with skip_live_tts_synthesis():
        vc_out, vc_code = _run(
            process_session_voice_command(
                engine=_REST_ENGINE,
                session=sess,
                payload={"transcript": "test_maymoi_2", "require_wake_word": False},
            )
        )
    assert vc_code == 200
    assert vc_out["disabled"] is True
    assert vc_out["reply"] == "Lệnh 'test_maymoi_2' hiện đang bị tắt."

    # 5. Live tool & registry report clearly
    reg_run = _run(dispatch_tool("run_custom_command", {"phrase": "test_maymoi_2"}, engine=_REST_ENGINE, session=sess))
    assert reg_run["ok"] is False and reg_run["disabled"] is True
    assert reg_run["reply"] == "Lệnh 'test_maymoi_2' hiện đang bị tắt."

    bridge = LiveBridgeSession(ws=None, engine=_REST_ENGINE, ws_session=sess)
    live_run = _run(
        bridge.handle_tool_call(
            SimpleNamespace(name="run_custom_scene", args={"phrase_or_id": "test_maymoi_2"})
        )
    )
    assert live_run["ok"] is False and live_run["disabled"] is True
    assert live_run["reply"] == "Lệnh 'test_maymoi_2' hiện đang bị tắt."

    # 6. Re-enable via PATCH /api/scenes/{cid} -> executes immediately with NO confirmation
    rp_on = client.patch(f"/api/scenes/{cid}", json={"enabled": True})
    assert rp_on.status_code == 200
    dp_on = rp_on.json()
    assert dp_on["ok"] is True and not dp_on.get("requires_confirmation")
    assert dp_on["enabled"] is True and dp_on["scene"]["enabled"] is True

    # 7. Voice/text toggle executes immediately (no confirmation) without deleting
    with skip_live_tts_synthesis():
        r_off = client.post("/api/text_command", json={"text": "tắt lệnh test_maymoi_2"})
        assert r_off.status_code == 200
        d_off = r_off.json()
        assert d_off["ok"] is True and not d_off.get("requires_confirmation")
        assert d_off["enabled"] is False
        assert len(list_custom_commands(include_disabled=True)) == 1
        assert list_custom_commands(include_disabled=True)[0]["enabled"] is False

        r_on = client.post("/api/text_command", json={"text": "bật lại lệnh test_maymoi_2"})
        assert r_on.status_code == 200
        d_on = r_on.json()
        assert d_on["ok"] is True and not d_on.get("requires_confirmation")
        assert d_on["enabled"] is True

        r_exec = client.post("/api/text_command", json={"text": "test_maymoi_2"})
        assert r_exec.status_code == 200 and r_exec.json()["ok"] is True
        assert _device_state_map(client.get("/api/state").json())["bedroom_light"] == "ON"


def test_bug4_bug5_mobile_app_ui_contracts():
    mob_js = (ROOT / "web" / "js" / "mobile_app.js").read_text(encoding="utf-8")
    # Bug 5 mobile toggle & status
    assert 'data-mob-auto="toggle-scene"' in mob_js
    assert "act === 'toggle-scene'" in mob_js
    assert "Đang bật" in mob_js and "Đang tắt" in mob_js
    assert "hiện đang bị tắt." in mob_js
    # Bug 4 mobile duplicate overwrite warning
    assert "res.status === 409 || data.duplicate === true" in mob_js
    assert "payload.overwrite = true" in mob_js
    assert "đã tồn tại. Bạn có muốn ghi đè không?" in mob_js


# =============================================================================
# BUG 8: Offline STT models warm from default HF cache + day_lenh_di_ngu.wav
# =============================================================================


def test_bug8_spoken_trigger_not_hijacked_by_compound_rule(owner_client):
    client, sess = owner_client
    utterance = "Từ giờ khi tôi nói chế độ đi ngủ thì tắt đèn phòng khách và đóng cửa chính nhé"
    comp = _run(process_compound_nlu_command(text=utterance, engine=_REST_ENGINE, session=sess))
    assert comp is None

    with skip_live_tts_synthesis():
        r = client.post("/api/text_command", json={"text": utterance})
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    scene = data.get("scene") or data.get("command") or {}
    assert scene.get("phrase") == "chế độ đi ngủ"
    assert {(s["device_id"], s["action"]) for s in scene.get("steps", [])} == {
        ("living_room_light", "turn_off"),
        ("main_door", "close"),
    }


def test_bug8_offline_stt_default_cache_and_day_lenh_wav(owner_client, monkeypatch):
    _, sess = owner_client
    monkeypatch.delenv("HF_HOME", raising=False)
    monkeypatch.delenv("HF_HUB_CACHE", raising=False)
    warm = preload_local_stt_models()
    assert warm["ready"] is True
    assert len(warm["models"]) > 0
    assert any("zipformer" in m for m in warm["models"])

    wav_candidates = [
        pathlib.Path(r"C:\Users\Dell\datn-wt\test_nguoi_thuong_maymoi_20261215\audio\day_lenh_di_ngu.wav"),
        ROOT / "test_audio" / "day_lenh_di_ngu.wav",
    ]
    wav_path = next((p for p in wav_candidates if p.exists()), None)
    assert wav_path is not None, "day_lenh_di_ngu.wav not found"
    b64 = base64.b64encode(wav_path.read_bytes()).decode("ascii")
    with skip_live_tts_synthesis():
        out, code = _run(
            process_session_voice_command(
                engine=_REST_ENGINE,
                session=sess,
                payload={
                    "audio_b64": b64,
                    "audio_format": "wav",
                    "require_wake_word": False,
                    "stt_mode": "offline",
                },
            )
        )
    assert code == 200
    assert out["ok"] is True
    assert "điều kiện cảm biến" not in str(out.get("reply") or "").lower()
    scene = out.get("scene") or out.get("command") or {}
    assert scene.get("phrase") == "chế độ đi ngủ"


# =============================================================================
# RUN-1 LIVE WS BUGS: W1 (sensor persist), W2 (bare light), W3 (voice enroll),
# W4 (silent audio tail watchdog), #20 (unknown device unified reply)
# =============================================================================


def test_w1_isolated_ws_sensor_set_persists_to_sqlite_and_api_state(owner_client):
    client, sess = owner_client
    isolated = _REST_ENGINE.create_isolated_ws_view()
    bridge = LiveBridgeSession(ws=None, engine=isolated, ws_session=sess)
    try:
        res_t = _run(
            bridge.handle_tool_call(
                SimpleNamespace(
                    name="set_or_query_sensors",
                    args={"operation": "set", "temp_c": 31.0},
                )
            )
        )
        assert res_t["ok"] is True
        st_after = client.get("/api/state").json()
        temp_val = (st_after.get("sensors") or {}).get("temperature_c")
        if temp_val is None:
            temp_val = ((st_after.get("mqtt") or {}).get("dht11_telemetry") or {}).get("temp_c")
        assert float(temp_val) == pytest.approx(31.0, abs=0.1)

        res_s = _run(
            bridge.handle_tool_call(
                SimpleNamespace(
                    name="set_or_query_sensors",
                    args={"operation": "set", "soil_moisture_pct": 55.0},
                )
            )
        )
        assert res_s["ok"] is True
        st_after2 = client.get("/api/state").json()
        soil_val = (st_after2.get("sensors") or {}).get("soil_moisture_pct")
        if soil_val is None:
            soil_val = ((st_after2.get("mqtt") or {}).get("soil_moisture_telemetry") or {}).get("soil_moisture_pct")
        assert float(soil_val) == pytest.approx(55.0, abs=0.5)
    finally:
        _run(_REST_ENGINE.update_sensor_telemetry(28.5, 65.0))
        _run(_REST_ENGINE.update_soil_moisture_telemetry(62.0))


def test_w2_ambiguous_bare_light_blocked_from_all_lights_on_ws(owner_client):
    client, sess = owner_client
    isolated = _REST_ENGINE.create_isolated_ws_view()
    bridge = LiveBridgeSession(ws=None, engine=isolated, ws_session=sess)

    # Ambiguous bare "Bật đèn." MUST NOT toggle all_lights
    bridge.turn_in_tx = ["Bật đèn."]
    res_amb = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="control_device",
                args={"device_id": "all_lights", "action": "turn_on"},
            )
        )
    )
    assert res_amb["ok"] is False
    assert res_amb["executed"] is False
    assert res_amb["needs_clarification"] is True
    assert "đèn phòng khách hay đèn phòng ngủ" in res_amb["reply"].lower()
    api_map = _device_state_map(client.get("/api/state").json())
    assert api_map["living_room_light"] == "OFF"
    assert api_map["bedroom_light"] == "OFF"

    # Explicit "Bật tất cả đèn." MUST succeed
    bridge.turn_in_tx = ["Bật tất cả đèn."]
    res_all = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="control_device",
                args={"device_id": "all_lights", "action": "turn_on"},
            )
        )
    )
    assert res_all["ok"] is True
    api_map2 = _device_state_map(client.get("/api/state").json())
    assert api_map2["living_room_light"] == "ON"
    assert api_map2["bedroom_light"] == "ON"


def test_w3_and_20_voice_enrollment_retired_and_unknown_device_prompt(owner_client):
    _, sess = owner_client
    from backend.live.prompt_builder import build_system_instruction
    from backend.ui_registry import get_ui_guidance

    # Direct registry check
    g = get_ui_guidance(topic="voice", query="Đăng ký giọng nói mới")
    assert g["topic"] == "voice_enrollment"
    assert "đã được gỡ bỏ" in g["reply"].lower()
    assert "qr" in g["reply"].lower()

    # Live tool check when Gemini passes only topic="voice" without query
    bridge = LiveBridgeSession(ws=None, engine=_REST_ENGINE, ws_session=sess)
    bridge.turn_in_tx = ["Đăng ký giọng nói mới."]
    res_g = _run(
        bridge.handle_tool_call(
            SimpleNamespace(name="get_ui_guidance", args={"topic": "voice"})
        )
    )
    assert res_g["ok"] is True
    assert res_g["topic"] == "voice_enrollment"
    assert "đã được gỡ bỏ" in res_g["reply"].lower()
    assert "nhấn nút micro" not in res_g["reply"].lower()

    # Prompt covers W2, W3, and #20 unified unknown-device refusal
    sys_prompt = build_system_instruction(_REST_ENGINE)
    assert "đăng ký giọng nói đã được gỡ bỏ" in sys_prompt.lower()
    assert "xin lỗi, thiết bị này không có trong hệ thống." in sys_prompt.lower()
    assert "bạn muốn bật đèn phòng khách hay đèn phòng ngủ?" in sys_prompt.lower()


def test_w4_silent_audio_tail_watchdog_cuts_tail_and_preserves_normal_speech(owner_client):
    import math
    import struct
    import time as _time

    _, sess = owner_client
    sent_events: list[dict[str, Any]] = []

    class _FakeWs:
        async def send_text(self, text: str) -> None:
            import json as _json

            sent_events.append(_json.loads(text))

    def _make_pcm24k_chunk(ms: int, amp: int) -> bytes:
        n = int(24000 * ms / 1000)
        return struct.pack(
            f"<{n}h",
            *[int(amp * math.sin(2.0 * math.pi * 440.0 * i / 24000.0)) for i in range(n)],
        )

    bridge = LiveBridgeSession(ws=_FakeWs(), engine=_REST_ENGINE, ws_session=sess)
    voiced_100ms = _make_pcm24k_chunk(100, amp=5000)  # RMS ~0.108
    silent_100ms = _make_pcm24k_chunk(100, amp=20)    # RMS ~0.0004

    async def _scenario_tail_cutoff() -> None:
        t0 = _time.perf_counter()
        bridge._reset_turn_metrics(anchor_ts=t0)
        bridge.turn_in_tx = ["Không."]
        bridge.turn_out_tx = ["Đã hủy."]
        bridge._turn_last_out_tx_ts = t0

        # 600ms of real speech ("Đã hủy.")
        for i in range(6):
            cut = await bridge._emit_audio_chunk_payload(voiced_100ms, t0 + 0.1 * i)
            assert cut is False
        assert not any(e.get("type") == "turn_complete" for e in sent_events)

        # 8 seconds (80 x 100ms) of silent tail with NO sc.turn_complete from Gemini
        cut_index = None
        for j in range(80):
            cut = await bridge._emit_audio_chunk_payload(silent_100ms, t0 + 0.6 + 0.1 * j)
            if cut and cut_index is None:
                cut_index = j
        assert cut_index is not None and 20 <= cut_index <= 25, f"Unexpected cutoff index: {cut_index}"
        assert bridge._stale_tail_draining is True

        tc_events = [e for e in sent_events if e.get("type") == "turn_complete"]
        assert len(tc_events) == 1
        assert tc_events[0]["said"] == "Đã hủy."
        assert tc_events[0]["heard"] == "Không."
        assert tc_events[0].get("tail_cutoff") is True

        # Trailing silent audio chunks were suppressed, NOT streamed for 8s
        audio_events = [e for e in sent_events if e.get("type") == "audio_chunk"]
        assert len(audio_events) <= 15, f"Too many audio chunks forwarded: {len(audio_events)}"

        # Echo guard must NOT be locked for 8s
        assert (bridge.echo_guard._ai_playback_end_ts - _time.perf_counter()) < 2.5

    _run(_scenario_tail_cutoff())

    # Normal 2.5s speech with a brief 300ms pause MUST NOT trigger watchdog early
    sent_events.clear()
    bridge._stale_tail_draining = False

    async def _scenario_normal_speech() -> None:
        t0 = _time.perf_counter()
        bridge._reset_turn_metrics(anchor_ts=t0)
        bridge.turn_in_tx = ["Nhiệt độ bao nhiêu?"]
        bridge.turn_out_tx = ["Nhiệt độ phòng 28.5 độ C, độ ẩm không khí 65%."]
        bridge._turn_last_out_tx_ts = t0
        for i in range(10):
            assert await bridge._emit_audio_chunk_payload(voiced_100ms, t0 + 0.1 * i) is False
        for j in range(3):
            assert await bridge._emit_audio_chunk_payload(silent_100ms, t0 + 1.0 + 0.1 * j) is False
        for k in range(15):
            assert await bridge._emit_audio_chunk_payload(voiced_100ms, t0 + 1.3 + 0.1 * k) is False
        assert not any(e.get("type") == "turn_complete" for e in sent_events)
        assert bridge._stale_tail_draining is False

    _run(_scenario_normal_speech())


def test_w5_echo_guard_allows_opposite_mode_and_post_playback_commands():
    from backend.live.echo_and_speech_guard import SERVER_PLAYBACK_TAIL_SEC, ServerEchoGuard

    guard = ServerEchoGuard()
    t0 = 500.0
    guard.record_ai_utterance("Đã chuyển sang chế độ Vắng nhà.", now=t0)
    guard.note_ai_audio_chunk(48000, sample_rate=24000, now=t0)  # 1.0s audio -> ends 501.0

    # Opposite house mode MUST NEVER be suppressed, even during active playback
    is_echo_home, _, _ = guard.check_echo_transcript("Chuyển sang chế độ ở nhà", now=t0 + 0.8)
    assert is_echo_home is False

    # Same-mode verbatim echo during active playback MUST still be suppressed
    is_echo_away, score_away, _ = guard.check_echo_transcript("Đã chuyển sang chế độ Vắng nhà.", now=t0 + 0.8)
    assert is_echo_away is True and score_away >= 0.92

    # Opposite action verbs / rooms / confirm-cancel MUST NEVER be suppressed
    guard.record_ai_utterance("Đã bật đèn phòng khách.", now=t0 + 2.0)
    assert guard.check_echo_transcript("Tắt đèn phòng khách", now=t0 + 2.5)[0] is False
    assert guard.check_echo_transcript("Bật đèn phòng ngủ", now=t0 + 2.5)[0] is False

    guard.record_ai_utterance("Bạn có muốn xác nhận không?", now=t0 + 3.0)
    assert guard.check_echo_transcript("Hủy", now=t0 + 3.5)[0] is False

    # After playback + tail has fully ended, only near-verbatim (>=0.92) echoes are suppressed
    guard2 = ServerEchoGuard()
    guard2.record_ai_utterance("Đã chuyển sang chế độ Vắng nhà rồi.", now=600.0)
    guard2.note_ai_audio_chunk(48000, sample_rate=24000, now=600.0)  # ends 601.0, tail 601.4
    t_after = 601.0 + SERVER_PLAYBACK_TAIL_SEC + 0.5
    # Partial ~0.82 string after playback ended -> NOT suppressed
    assert guard2.check_echo_transcript("chuyển sang chế độ vắng nhà", now=t_after)[0] is False
    # Exact verbatim echo within ECHO_WINDOW_SEC -> still suppressed
    assert guard2.check_echo_transcript("Đã chuyển sang chế độ Vắng nhà rồi.", now=t_after)[0] is True


def test_w6_tool_executed_silent_turn_complete_synthesizes_aoede_and_text(owner_client, monkeypatch):
    import time as _time
    import backend.live.gemini_bridge as gb_mod

    client, sess = owner_client
    isolated = _REST_ENGINE.create_isolated_ws_view()
    bridge = LiveBridgeSession(ws=None, engine=isolated, ws_session=sess)

    sent_events: list[dict] = []

    async def _capture_send(payload: dict) -> None:
        sent_events.append(payload)

    bridge.send_ws_json = _capture_send  # type: ignore[method-assign]

    synth_calls: list[str] = []
    fake_pcm = b"\x01\x02" * 2400  # 100ms @ 24kHz PCM16

    async def _fake_synth(phrase: str, **kwargs):
        synth_calls.append(phrase)
        return {"pcm24k_bytes": fake_pcm, "pcm24k_b64": "AQ=="}

    monkeypatch.setattr(gb_mod, "synthesize_aoede_phrase_audio", _fake_synth)

    class _FakeGeminiSession:
        async def send_tool_response(self, function_responses):
            self.last = function_responses

    async def _scenario() -> None:
        t0 = _time.perf_counter()
        bridge._reset_turn_metrics(anchor_ts=t0)
        bridge.turn_in_tx = ["Bật máy bơm tưới cây."]
        fc = SimpleNamespace(
            id="fc_pump_1",
            name="control_device",
            args={"device_id": "garden_pump", "action": "turn_on"},
        )
        await bridge._execute_and_respond_tool_calls(_FakeGeminiSession(), [(fc, t0 + 0.05)])
        # Gemini Live emits turn_complete immediately with NO output_transcription and NO audio
        await bridge._finalize_ai_turn(t0 + 0.5)

    _run(_scenario())

    api_map = _device_state_map(client.get("/api/state").json())
    assert api_map["garden_pump"] == "ON"
    assert len(synth_calls) == 1
    assert "máy bơm" in synth_calls[0].lower()

    out_tx_events = [e for e in sent_events if e.get("type") == "output_transcription"]
    audio_events = [e for e in sent_events if e.get("type") == "audio_chunk"]
    tc_events = [e for e in sent_events if e.get("type") == "turn_complete"]
    assert len(out_tx_events) == 1 and "máy bơm" in out_tx_events[0]["text"].lower()
    assert len(audio_events) >= 1 and audio_events[0].get("pcm24k_b64")
    assert len(tc_events) == 1
    assert "máy bơm" in tc_events[0]["said"].lower()
    assert tc_events[0]["audio_chunks"] >= 1


def test_w7_tool_executed_with_audio_but_missing_output_tx_fills_said(owner_client, monkeypatch):
    import time as _time
    import backend.live.gemini_bridge as gb_mod

    _, sess = owner_client
    isolated = _REST_ENGINE.create_isolated_ws_view()
    bridge = LiveBridgeSession(ws=None, engine=isolated, ws_session=sess)

    sent_events: list[dict] = []

    async def _capture_send(payload: dict) -> None:
        sent_events.append(payload)

    bridge.send_ws_json = _capture_send  # type: ignore[method-assign]

    synth_calls: list[str] = []

    async def _fake_synth(phrase: str, **kwargs):
        synth_calls.append(phrase)
        return {"pcm24k_bytes": b"\x01\x02" * 2400}

    monkeypatch.setattr(gb_mod, "synthesize_aoede_phrase_audio", _fake_synth)

    class _FakeGeminiSession:
        async def send_tool_response(self, function_responses):
            self.last = function_responses

    async def _scenario() -> None:
        t0 = _time.perf_counter()
        bridge._reset_turn_metrics(anchor_ts=t0)
        bridge.turn_in_tx = ["hủy"]
        fc = SimpleNamespace(
            id="fc_cancel_1",
            name="confirm_factory_reset",
            args={"confirmed": False},
        )
        await bridge._execute_and_respond_tool_calls(_FakeGeminiSession(), [(fc, t0 + 0.05)])
        # Gemini Live streamed real audio (e.g. 595ms) but omitted output_transcription
        bridge.turn_first_audio_ts = t0 + 0.3
        bridge.turn_audio_chunk_ts.append(t0 + 0.3)
        await bridge._finalize_ai_turn(t0 + 0.9)

    _run(_scenario())

    # Must NOT re-synthesize audio when audio already played
    assert synth_calls == []
    out_tx_events = [e for e in sent_events if e.get("type") == "output_transcription"]
    tc_events = [e for e in sent_events if e.get("type") == "turn_complete"]
    assert len(out_tx_events) == 1 and "đã hủy" in out_tx_events[0]["text"].lower()
    assert len(tc_events) == 1 and "đã hủy" in tc_events[0]["said"].lower()


def test_w8_foreign_language_blocked_server_side_in_live_tool_call(owner_client):
    client, sess = owner_client
    isolated = _REST_ENGINE.create_isolated_ws_view()
    bridge = LiveBridgeSession(ws=None, engine=isolated, ws_session=sess)

    # Foreign English utterance MUST be blocked at server tool layer without toggling device
    bridge.turn_in_tx = ["Turn on the bedroom light, please."]
    res_en = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="control_device",
                args={"device_id": "bedroom_light", "action": "turn_on"},
            )
        )
    )
    assert res_en["ok"] is False
    assert res_en["executed"] is False
    assert res_en["foreign_language_blocked"] is True
    assert res_en["exact_spoken_reply"] == "Tôi chỉ hỗ trợ tiếng Việt, hãy nói lệnh bằng tiếng Việt."
    assert _device_state_map(client.get("/api/state").json())["bedroom_light"] == "OFF"

    # Normal Vietnamese utterance MUST still succeed
    bridge.turn_in_tx = ["Bật đèn phòng ngủ."]
    res_vi = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="control_device",
                args={"device_id": "bedroom_light", "action": "turn_on"},
            )
        )
    )
    assert res_vi["ok"] is True
    assert _device_state_map(client.get("/api/state").json())["bedroom_light"] == "ON"


def test_w9_delete_automation_rule_matches_degree_celsius_and_token_overlap(owner_client):
    from backend.ai_tool_registry import dispatch_tool
    from backend.automation_engine import clear_compound_rules_scoped, create_compound_rule, list_compound_rules

    _, sess = owner_client
    clear_compound_rules_scoped(clear_all=True)

    # Create exact rule from scenario #42: label contains "35°C", name has "Nóng trên 35 độ..."
    created = create_compound_rule(
        name="Nóng trên 35 độ khi ở nhà thì bật đèn",
        conditions=[
            {"source": "temp_sensor", "operator": ">", "value": 35.0},
            {"source": "house_mode", "state": "HOME"},
        ],
        actions=[{"device_id": "bedroom_light", "action": "turn_on"}],
        owner_user_id=sess.user_id,
        owner_tier=1,
    )
    assert "35°C" in str(created.get("label") or "") or "35" in str(created.get("label") or "")
    assert len(list_compound_rules(include_disabled=True)) == 1

    # Wrong number MUST NOT delete the 35°C rule
    res_wrong = _run(
        dispatch_tool(
            "delete_automation_rule",
            {"keyword": "nhiệt độ trên 20 độ"},
            engine=_REST_ENGINE,
            session=sess,
            source="gemini_live",
            session_key=f"live:{sess.user_id}",
        )
    )
    assert res_wrong["ok"] is False
    assert len(list_compound_rules(include_disabled=True)) == 1

    # Exact #45 keyword "nhiệt độ trên 35 độ" MUST match & delete the "35°C" rule
    res_del = _run(
        dispatch_tool(
            "delete_automation_rule",
            {"keyword": "nhiệt độ trên 35 độ"},
            engine=_REST_ENGINE,
            session=sess,
            source="gemini_live",
            session_key=f"live:{sess.user_id}",
        )
    )
    assert res_del["ok"] is True, f"Unexpected delete_automation_rule failure: {res_del}"
    assert len(list_compound_rules(include_disabled=True)) == 0

    # Also verify token-overlap & percentage unit normalization ("độ ẩm đất dưới 30 phần trăm" vs "30%")
    create_compound_rule(
        name="Tưới cây tự động",
        conditions=[{"source": "soil_sensor", "operator": "<", "value": 30.0}],
        actions=[{"device_id": "garden_pump", "action": "turn_on"}],
        owner_user_id=sess.user_id,
        owner_tier=1,
    )
    res_del_soil = _run(
        dispatch_tool(
            "delete_automation_rule",
            {"keyword": "luật độ ẩm đất dưới 30 phần trăm"},
            engine=_REST_ENGINE,
            session=sess,
            source="gemini_live",
            session_key=f"live:{sess.user_id}",
        )
    )
    assert res_del_soil["ok"] is True, f"Unexpected soil rule delete failure: {res_del_soil}"
    assert len(list_compound_rules(include_disabled=True)) == 0


def test_w10_edit_custom_command_misrouted_to_create_updates_immediately_while_duplicate_create_still_asks(owner_client):
    from backend.automation_repo import find_custom_command_by_norm

    _, sess = owner_client
    isolated = _REST_ENGINE.create_isolated_ws_view()
    bridge = LiveBridgeSession(ws=None, engine=isolated, ws_session=sess)

    # 1. Seed initial custom command "đi ngủ" -> turn_off bedroom_light
    bridge.turn_in_tx = ["Dạy câu đi ngủ là tắt đèn phòng ngủ."]
    res_seed = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="create_alias_rule",
                args={
                    "phrase": "đi ngủ",
                    "target_devices_csv": "bedroom_light",
                    "target_actions_csv": "turn_off",
                },
            )
        )
    )
    assert res_seed["ok"] is True
    assert res_seed.get("requires_confirmation") is False

    # 2. Duplicate CREATE/TEACH ("Dạy câu đi ngủ là ...") MUST still ask overwrite confirmation (Bug #4 preserved)
    bridge.turn_in_tx = ["Dạy câu đi ngủ là tắt đèn phòng khách."]
    res_dup = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="create_alias_rule",
                args={
                    "phrase": "đi ngủ",
                    "target_devices_csv": "living_room_light",
                    "target_actions_csv": "turn_off",
                },
            )
        )
    )
    assert res_dup.get("requires_confirmation") is True
    assert res_dup.get("duplicate") is True
    assert "đã tồn tại" in str(res_dup.get("exact_spoken_reply") or res_dup.get("reply") or "").lower()

    # 3. Explicit EDIT ("Sửa lệnh đi ngủ thành bật đèn phòng khách và đóng cửa chính.")
    # misrouted by Gemini to create_alias_rule MUST update immediately without asking overwrite confirmation
    bridge.turn_in_tx = ["Sửa lệnh đi ngủ thành bật đèn phòng khách và đóng cửa chính."]
    res_edit = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="create_alias_rule",
                args={
                    "phrase": "đi ngủ",
                    "target_devices_csv": "living_room_light,main_door",
                    "target_actions_csv": "turn_on,close",
                },
            )
        )
    )
    assert res_edit["ok"] is True
    assert res_edit.get("requires_confirmation") is False
    assert "đã tồn tại" not in str(res_edit.get("exact_spoken_reply") or res_edit.get("reply") or "").lower()
    updated = find_custom_command_by_norm("đi ngủ", owner_user_id=sess.user_id, include_disabled=True)
    assert updated is not None
    step_pairs = [(s["device_id"], s["action"]) for s in updated["steps"]]
    assert step_pairs == [("living_room_light", "turn_on"), ("main_door", "close")]

    # 4. Also verify misrouting to create_custom_command updates immediately on explicit edit phrasing
    bridge.turn_in_tx = ["Cập nhật lệnh đi ngủ thành tắt đèn phòng khách."]
    res_edit2 = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="create_custom_command",
                args={
                    "phrase": "đi ngủ",
                    "steps_text": "tắt đèn phòng khách",
                },
            )
        )
    )
    assert res_edit2["ok"] is True
    assert res_edit2.get("requires_confirmation") is False
    updated2 = find_custom_command_by_norm("đi ngủ", owner_user_id=sess.user_id, include_disabled=True)
    assert updated2 is not None
    assert [(s["device_id"], s["action"]) for s in updated2["steps"]] == [("living_room_light", "turn_off")]


def test_w11_create_custom_command_misrouted_to_edit_prompts_duplicate_confirmation(owner_client):
    from backend.automation_repo import find_custom_command_by_norm

    _, sess = owner_client
    isolated = _REST_ENGINE.create_isolated_ws_view()
    bridge = LiveBridgeSession(ws=None, engine=isolated, ws_session=sess)

    # 1. Seed initial custom command "đi ngủ" -> turn_off living_room_light, bedroom_light + close main_door
    bridge.turn_in_tx = ["Tạo lệnh đi ngủ là tắt hết đèn và đóng cửa chính."]
    res_seed = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="create_custom_command",
                args={
                    "phrase": "đi ngủ",
                    "steps": [
                        {"device_id": "living_room_light", "action": "turn_off"},
                        {"device_id": "bedroom_light", "action": "turn_off"},
                        {"device_id": "main_door", "action": "close"},
                    ],
                },
            )
        )
    )
    assert res_seed["ok"] is True
    assert res_seed.get("requires_confirmation") is False

    # 2. User says "Tạo lệnh đi ngủ là bật đèn phòng khách." but Gemini misroutes to edit_custom_command ->
    # MUST NOT silently overwrite; MUST redirect to create_custom_command duplicate confirmation!
    bridge.turn_in_tx = ["Tạo lệnh đi ngủ là bật đèn phòng khách."]
    res_dup = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="edit_custom_command",
                args={
                    "phrase": "đi ngủ",
                    "steps": [{"device_id": "living_room_light", "action": "turn_on"}],
                },
            )
        )
    )
    assert res_dup.get("requires_confirmation") is True
    assert res_dup.get("duplicate") is True
    assert "đã tồn tại" in str(res_dup.get("exact_spoken_reply") or res_dup.get("reply") or "").lower()

    # Original steps MUST remain intact (not silently overwritten)
    preserved = find_custom_command_by_norm("đi ngủ", owner_user_id=sess.user_id, include_disabled=True)
    assert preserved is not None
    assert [(s["device_id"], s["action"]) for s in preserved["steps"]] == [
        ("living_room_light", "turn_off"),
        ("bedroom_light", "turn_off"),
        ("main_door", "close"),
    ]

    # 3. Genuine toggle via edit_custom_command ("Tắt lệnh đi ngủ.") MUST still work immediately
    bridge.turn_in_tx = ["Tắt lệnh đi ngủ."]
    res_toggle = _run(
        bridge.handle_tool_call(
            SimpleNamespace(
                name="edit_custom_command",
                args={"phrase": "đi ngủ", "enabled": False},
            )
        )
    )
    assert res_toggle["ok"] is True
    assert res_toggle.get("requires_confirmation") is False
    toggled = find_custom_command_by_norm("đi ngủ", owner_user_id=sess.user_id, include_disabled=True)
    assert toggled is not None and toggled["enabled"] is False
