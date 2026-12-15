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
