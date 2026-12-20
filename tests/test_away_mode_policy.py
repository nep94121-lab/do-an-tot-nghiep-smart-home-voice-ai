"""Tests for configurable AWAY mode policy (SQLite persistence, RBAC, REST API, Vietnamese NLU)."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend import database_sqlite
from backend.api import deps
from backend.auth.session_store import UserSession, get_session_store
from backend.compound_nlu import process_compound_nlu_command
from backend.engine.state_store import SqliteStateBackend
from backend.rule_engine import (
    DEFAULT_AWAY_POLICY,
    SmartHomeEngine,
    normalize_away_policy,
)
from backend.server import app

OWNER_HEADERS = {"Authorization": "Bearer sess_owner_t1_nep94121"}
FAMILY_HEADERS = {"Authorization": "Bearer sess_family_t2_member_a"}
GUEST_HEADERS = {"Authorization": "Bearer sess_guest_t3_visitor_c"}


def _owner_session() -> UserSession:
    return UserSession(
        session_id="sess_owner_t1_nep94121",
        user_id="tuan_anh",
        email="nep94121@gmail.com",
        display_name="Nguyễn Tuấn Anh (Chủ nhà)",
        tier=1,
        role="ADMIN",
        created_at=1.0,
        expires_at=9999999999.0,
        source="seed",
        is_authenticated=True,
    )


def _guest_session() -> UserSession:
    return UserSession(
        session_id="sess_guest_t3_visitor_c",
        user_id="khach_c",
        email="khach.c@gmail.com",
        display_name="Khách C (Khách viếng thăm)",
        tier=3,
        role="CHILD_GUEST",
        created_at=1.0,
        expires_at=9999999999.0,
        source="seed",
        is_authenticated=True,
    )


@pytest.fixture()
def isolated_away_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Isolate REST engine, SQLite DB, and session store strictly inside tmp_path."""
    db_path = tmp_path / "smarthome.db"
    monkeypatch.setenv("SMARTHOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SMARTHOME_SQLITE_PATH", str(db_path))
    monkeypatch.setenv("SMARTHOME_STATE_BACKEND", "sqlite")

    old_initialized = set(database_sqlite._INITIALIZED_DB_PATHS)
    old_schema_init = database_sqlite._SCHEMA_INITIALIZED
    database_sqlite._INITIALIZED_DB_PATHS.clear()
    database_sqlite._SCHEMA_INITIALIZED = False
    database_sqlite.init_sqlite_database(db_path)

    store = get_session_store()
    old_store_db_path = getattr(store, "db_path", None)
    if old_store_db_path is not None:
        store.db_path = db_path
    store._seed_deterministic_test_sessions()

    engine = deps._REST_ENGINE
    old_backend = engine._state_backend
    old_house_mode = getattr(engine, "house_mode", "HOME")
    old_away_policy = normalize_away_policy(getattr(engine, "away_policy", None))
    old_seq = engine._last_synced_seq
    old_ts = engine._last_synced_ts_ns
    old_server_conn = engine.server_connected
    old_devices = {k: dict(v) for k, v in engine.devices.items()}

    backend = SqliteStateBackend(db_path)
    engine._state_backend = backend
    engine.server_connected = True
    engine.house_mode = "HOME"
    engine.away_policy = normalize_away_policy(None)
    engine._last_synced_seq = 0
    engine._last_synced_ts_ns = 0
    engine.board_health.detach()
    engine.mqtt_bridge.sync_from_board_health(engine.board_health.evaluate_board_health())
    engine.persist_to_shared_store()

    try:
        with TestClient(app) as client:
            yield {
                "client": client,
                "engine": engine,
                "db_path": db_path,
                "backend": backend,
            }
    finally:
        engine._state_backend = old_backend
        engine.server_connected = old_server_conn
        engine.house_mode = old_house_mode
        engine.away_policy = old_away_policy
        engine._last_synced_seq = old_seq
        engine._last_synced_ts_ns = old_ts
        for k, v in old_devices.items():
            if k in engine.devices:
                engine._applying_shared_state = True
                try:
                    engine.devices[k].clear()
                    engine.devices[k].update(v)
                finally:
                    engine._applying_shared_state = False
        if old_store_db_path is not None:
            store.db_path = old_store_db_path
        database_sqlite._INITIALIZED_DB_PATHS.clear()
        database_sqlite._INITIALIZED_DB_PATHS.update(old_initialized)
        database_sqlite._SCHEMA_INITIALIZED = old_schema_init


def _turn_all_devices_on(engine: SmartHomeEngine) -> None:
    async def _run() -> None:
        for dev_id in (
            "main_door",
            "living_room_light",
            "bedroom_light",
            "speaker_amp",
            "garden_pump",
            "alarm_siren",
        ):
            act = "open" if dev_id == "main_door" else "turn_on"
            res = await engine.execute_device_action(
                dev_id,
                act,
                source="test_setup",
                bypass_rbac=True,
                trigger_chains=False,
                request_tier=1,
                request_role="ADMIN",
            )
            assert res.get("ok"), f"Failed to turn on {dev_id}: {res}"

    asyncio.run(_run())


def test_default_away_closes_expected_devices_only(isolated_away_env: dict[str, Any]) -> None:
    engine: SmartHomeEngine = isolated_away_env["engine"]
    _turn_all_devices_on(engine)

    res = asyncio.run(
        engine.set_house_mode("AWAY", source="test", actor_name="Chủ nhà", actor_tier=1)
    )
    assert res["ok"] is True
    assert res["house_mode"] == "AWAY"
    assert res["away_policy"] == DEFAULT_AWAY_POLICY
    assert set(res["closed_devices"]) == {
        "main_door",
        "living_room_light",
        "bedroom_light",
        "speaker_amp",
    }

    assert engine.devices["main_door"]["state"] == "CLOSED"
    assert engine.devices["living_room_light"]["state"] == "OFF"
    assert engine.devices["bedroom_light"]["state"] == "OFF"
    assert engine.devices["speaker_amp"]["state"] == "OFF"
    # Kept unchanged by default
    assert engine.devices["garden_pump"]["state"] == "ON"
    assert engine.devices["alarm_siren"]["state"] == "ON"
    assert "khóa quyền điều khiển Khách" in res["reply"]


def test_away_locks_guest_tier3_rest_and_permission_check(isolated_away_env: dict[str, Any]) -> None:
    client: TestClient = isolated_away_env["client"]
    engine: SmartHomeEngine = isolated_away_env["engine"]

    res_away = client.post("/api/house_mode", json={"mode": "AWAY"}, headers=OWNER_HEADERS)
    assert res_away.status_code == 200
    assert res_away.json()["house_mode"] == "AWAY"

    perm = engine.check_device_permission("living_room_light", actor_tier=3, actor_user_id="khach_c")
    assert perm["allowed"] is False
    assert "Vắng nhà" in perm["reason"]

    rest_guest = client.post(
        "/api/device",
        json={"device_id": "living_room_light", "action": "turn_on"},
        headers=GUEST_HEADERS,
    )
    assert rest_guest.status_code == 403
    body = rest_guest.json()
    assert body["ok"] is False
    assert body["rbac_blocked"] is True
    assert engine.devices["living_room_light"]["state"] == "OFF"


def test_switching_back_to_home_restores_guest_tier3_access(isolated_away_env: dict[str, Any]) -> None:
    client: TestClient = isolated_away_env["client"]
    engine: SmartHomeEngine = isolated_away_env["engine"]

    assert client.post("/api/house_mode", json={"mode": "AWAY"}, headers=OWNER_HEADERS).status_code == 200
    assert client.post(
        "/api/device",
        json={"device_id": "living_room_light", "action": "turn_on"},
        headers=GUEST_HEADERS,
    ).status_code == 403

    res_home = client.post("/api/house_mode", json={"mode": "HOME"}, headers=OWNER_HEADERS)
    assert res_home.status_code == 200
    assert res_home.json()["house_mode"] == "HOME"
    assert "mở lại quyền điều khiển Khách" in res_home.json()["reply"]

    perm_after = engine.check_device_permission("living_room_light", actor_tier=3, actor_user_id="khach_c")
    assert perm_after["allowed"] is True

    rest_guest_ok = client.post(
        "/api/device",
        json={"device_id": "living_room_light", "action": "turn_on"},
        headers=GUEST_HEADERS,
    )
    assert rest_guest_ok.status_code == 200
    assert rest_guest_ok.json()["ok"] is True
    assert engine.devices["living_room_light"]["state"] == "ON"


def test_policy_update_persists_in_sqlite_across_reload(isolated_away_env: dict[str, Any]) -> None:
    client: TestClient = isolated_away_env["client"]
    db_path: Path = isolated_away_env["db_path"]

    res_update = client.post(
        "/api/house_mode/policy",
        json={"lock_guest_tier3": False, "add_devices": ["garden_pump"]},
        headers=OWNER_HEADERS,
    )
    assert res_update.status_code == 200
    data = res_update.json()
    assert data["ok"] is True
    assert data["away_policy"]["lock_guest_tier3"] is False
    assert "garden_pump" in data["away_policy"]["auto_close_devices"]

    # Check raw SQLite column persistence
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute("SELECT house_mode, away_policy_json FROM system_state_meta WHERE id = 1").fetchone()
    finally:
        conn.close()
    assert row is not None
    stored_policy = json.loads(row[1])
    assert stored_policy["lock_guest_tier3"] is False
    assert "garden_pump" in stored_policy["auto_close_devices"]

    # Check GET /api/house_mode returns updated policy
    res_get = client.get("/api/house_mode", headers=OWNER_HEADERS)
    assert res_get.status_code == 200
    assert res_get.json()["away_policy"]["lock_guest_tier3"] is False
    assert "garden_pump" in res_get.json()["away_policy"]["auto_close_devices"]

    # Check fresh engine reload from SQLite
    reloaded = SmartHomeEngine(state_backend=SqliteStateBackend(db_path))
    assert reloaded.away_policy["lock_guest_tier3"] is False
    assert "garden_pump" in reloaded.away_policy["auto_close_devices"]

    # Explicit empty list is respected by normalize_away_policy
    empty_norm = normalize_away_policy({"lock_guest_tier3": False, "auto_close_devices": []})
    assert empty_norm == {"lock_guest_tier3": False, "auto_close_devices": []}

    # With lock_guest_tier3=False, AWAY allows Guest Tier 3 control
    assert client.post("/api/house_mode", json={"mode": "AWAY"}, headers=OWNER_HEADERS).status_code == 200
    assert client.post(
        "/api/device",
        json={"device_id": "living_room_light", "action": "turn_on"},
        headers=GUEST_HEADERS,
    ).status_code == 200


def test_policy_endpoint_rbac_blocks_tier2_and_tier3(isolated_away_env: dict[str, Any]) -> None:
    client: TestClient = isolated_away_env["client"]

    for headers in (FAMILY_HEADERS, GUEST_HEADERS):
        res_post = client.post(
            "/api/house_mode/policy",
            json={"lock_guest_tier3": False},
            headers=headers,
        )
        assert res_post.status_code == 403
        body = res_post.json()
        assert body["ok"] is False
        assert body["rbac_blocked"] is True

        res_put = client.put(
            "/api/house_mode/policy",
            json={"add_devices": ["garden_pump"]},
            headers=headers,
        )
        assert res_put.status_code == 403
        assert res_put.json()["rbac_blocked"] is True


def test_vietnamese_nlu_configures_away_policy(isolated_away_env: dict[str, Any]) -> None:
    engine: SmartHomeEngine = isolated_away_env["engine"]
    owner = _owner_session()
    guest = _guest_session()

    async def _run() -> None:
        r1 = await process_compound_nlu_command(
            text="khi vắng nhà tắt thêm máy bơm",
            engine=engine,
            session=owner,
            source="test_nlu",
        )
        assert r1 is not None and r1["handled"] is True
        assert r1["status_code"] == 200
        assert "garden_pump" in engine.away_policy["auto_close_devices"]

        r2 = await process_compound_nlu_command(
            text="khi vắng nhà không tắt máy bơm",
            engine=engine,
            session=owner,
            source="test_nlu",
        )
        assert r2 is not None and r2["handled"] is True
        assert r2["status_code"] == 200
        assert "garden_pump" not in engine.away_policy["auto_close_devices"]

        r3 = await process_compound_nlu_command(
            text="khi vắng nhà mở khóa khách",
            engine=engine,
            session=owner,
            source="test_nlu",
        )
        assert r3 is not None and r3["handled"] is True
        assert r3["status_code"] == 200
        assert engine.away_policy["lock_guest_tier3"] is False

        r4 = await process_compound_nlu_command(
            text="khi vắng nhà khóa cấp 3",
            engine=engine,
            session=owner,
            source="test_nlu",
        )
        assert r4 is not None and r4["handled"] is True
        assert r4["status_code"] == 200
        assert engine.away_policy["lock_guest_tier3"] is True

        # Guest must be blocked from NLU policy configuration
        r_guest = await process_compound_nlu_command(
            text="khi vắng nhà mở khóa khách",
            engine=engine,
            session=guest,
            source="test_nlu",
        )
        assert r_guest is not None and r_guest["handled"] is True
        assert r_guest["status_code"] == 403
        assert engine.away_policy["lock_guest_tier3"] is True

    asyncio.run(_run())


def test_tier2_reset_all_isolated_to_own_automations_and_blocks_clear_all_users(
    isolated_away_env: dict[str, Any],
) -> None:
    client: TestClient = isolated_away_env["client"]

    def _create_confirmed_timer(headers: dict[str, str], device_id: str, seconds: int) -> str:
        stage = client.post(
            "/api/timers",
            json={"device_id": device_id, "action": "turn_on", "seconds": seconds},
            headers=headers,
        )
        assert stage.status_code == 200, stage.text
        st_js = stage.json()
        tok = st_js.get("confirm_token") or ""
        assert tok, f"Missing confirm_token on timer stage: {st_js}"
        done = client.post(
            "/api/timers",
            json={"device_id": device_id, "action": "turn_on", "seconds": seconds, "confirm_token": tok},
            headers=headers,
        )
        assert done.status_code == 200, done.text
        d_js = done.json()
        assert d_js.get("executed") is True, d_js
        tid = d_js.get("timer_id") or (d_js.get("timer") or {}).get("id") or (d_js.get("timer") or {}).get("timer_id")
        if not tid:
            rows = client.get("/api/timers", headers=headers).json().get("timers", [])
            matched = [r for r in rows if r.get("device_id") == device_id]
            assert matched, f"Timer for {device_id} not found in {rows}"
            tid = matched[-1].get("timer_id") or matched[-1].get("id")
        assert tid
        return str(tid)

    # Tier 1 creates a timer at +600s; Tier 2 creates a timer at +1800s (avoids Tier 1 time conflict)
    t1_id = _create_confirmed_timer(OWNER_HEADERS, "living_room_light", 600)
    t2_id = _create_confirmed_timer(FAMILY_HEADERS, "bedroom_light", 1800)

    # Tier 2 is strictly blocked on clear_all_users=True, scope=factory, and scope=devices
    for payload in (
        {"scope": "all", "clear_all_users": True},
        {"scope": "factory"},
        {"scope": "devices"},
    ):
        r_deny = client.post("/api/automation/reset", json=payload, headers=FAMILY_HEADERS)
        assert r_deny.status_code == 403, f"Expected 403 for {payload}: {r_deny.status_code} {r_deny.text}"
        assert r_deny.json().get("rbac_blocked") is True

    # Tier 2 scope=all requires 2-step confirmation first (nothing executed yet)
    r_stage = client.post("/api/automation/reset", json={"scope": "all"}, headers=FAMILY_HEADERS)
    assert r_stage.status_code == 200, r_stage.text
    stage_js = r_stage.json()
    assert stage_js["requires_confirmation"] is True
    assert stage_js["executed"] is False
    confirm_token = stage_js.get("confirm_token") or ""
    assert confirm_token

    timers_before = client.get("/api/timers", headers=OWNER_HEADERS).json()["timers"]
    ids_before = {str(t.get("timer_id") or t.get("id")) for t in timers_before}
    assert t1_id in ids_before and t2_id in ids_before

    # Confirm step 2 as Tier 2 -> ONLY Tier 2's timer is deleted; Tier 1's timer stays intact
    r_confirm = client.post(
        "/api/automation/reset",
        json={"scope": "all", "confirmed": True, "confirm_token": confirm_token},
        headers=FAMILY_HEADERS,
    )
    assert r_confirm.status_code == 200, r_confirm.text
    assert r_confirm.json()["executed"] is True

    timers_after = client.get("/api/timers", headers=OWNER_HEADERS).json()["timers"]
    ids_after = {str(t.get("timer_id") or t.get("id")) for t in timers_after}
    assert t1_id in ids_after, f"Owner timer {t1_id} was wrongly deleted by Tier 2 reset! Remaining={ids_after}"
    assert t2_id not in ids_after, f"Tier 2 timer {t2_id} should have been deleted by its own reset! Remaining={ids_after}"


def test_web_mobile_and_desktop_expose_away_policy_ui(isolated_away_env: dict[str, Any]) -> None:
    """Verify /app, /, /automation and JS bundles expose away_policy UI controls and wiring."""
    client: TestClient = isolated_away_env["client"]

    r_app = client.get("/app")
    assert r_app.status_code == 200
    assert "mobileBtnAwayConfig" in r_app.text
    assert "mobileAwayPolicyModal" in r_app.text
    assert "mobileAwayGuestLockBanner" in r_app.text

    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "dashBtnAwayConfig" in r_home.text

    r_auto = client.get("/automation")
    assert r_auto.status_code == 200
    assert "btnAutoAwayConfig" in r_auto.text

    r_mob_js = client.get("/static/js/mobile_app.js")
    if r_mob_js.status_code == 404:
        r_mob_js = client.get("/js/mobile_app.js")
    assert r_mob_js.status_code == 200
    assert "/api/house_mode/policy" in r_mob_js.text
    assert "away_policy_updated" in r_mob_js.text

    r_auto_js = client.get("/static/js/automation_panel.js")
    if r_auto_js.status_code == 404:
        r_auto_js = client.get("/js/automation_panel.js")
    assert r_auto_js.status_code == 200
    assert "/api/house_mode/policy" in r_auto_js.text
    assert "away_policy_updated" in r_auto_js.text


def test_app_latest_update_metadata_and_favicon_endpoint(isolated_away_env: dict[str, Any]) -> None:
    """Verify public /api/app/latest metadata endpoint and /favicon.ico binary response."""
    client: TestClient = isolated_away_env["client"]

    r = client.get("/api/app/latest")
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert int(data["version_code"]) >= 3
    assert data["version_name"]
    assert data["apk_url"].endswith("/static/downloads/SmartHomeVoiceAI-latest.apk")

    r_fav = client.get("/favicon.ico")
    assert r_fav.status_code == 200
    assert r_fav.content[:4] == b"\x00\x00\x01\x00"


def test_view3d_standalone_page_serves_model_viewer(isolated_away_env: dict[str, Any]) -> None:
    """Verify /view3d serves lightweight WebView-ready 3D house viewer."""
    client: TestClient = isolated_away_env["client"]
    r = client.get("/view3d")
    assert r.status_code == 200
    assert "house3dViewport" in r.text
    assert "/static/house3d.js" in r.text
    assert "/static/vendor/three.min.js" in r.text
    assert "/static/vendor/GLTFLoader.js" in r.text




