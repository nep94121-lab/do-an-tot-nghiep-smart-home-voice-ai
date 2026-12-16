"""Kiểm thử khóa cứng duy nhất 1 giọng nói Aoede (gemini-3.8-live) trên mọi đường đi."""
from __future__ import annotations

import asyncio
import json
import pathlib
from typing import Any

import pytest
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_aoede_only_model_attempts_and_no_fallback_models() -> None:
    from backend.live import gemini_bridge, prompt_builder, tts_rejection_vi as tts
    from backend.rule_engine import SmartHomeEngine

    assert tts.AOEDE_VOICE_NAME == "Aoede"
    assert tts.AOEDE_LIVE_MODEL == "gemini-3.8-live"
    assert tts._AOEDE_FALLBACK_LIVE_MODELS == ()
    assert gemini_bridge.MODEL == "gemini-3.8-live"

    attempts = tts._build_aoede_model_attempts()
    assert attempts
    for model_id, _api_ver, _use_cc in attempts:
        assert model_id == "gemini-3.8-live"

    cfg = prompt_builder.make_live_config(SmartHomeEngine())
    assert cfg.speech_config.voice_config.prebuilt_voice_config.voice_name == "Aoede"


def test_sqlite_aoede_cache_rejects_non_aoede_and_non_38_models(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
) -> None:
    from backend.db_migrations import apply_schema_migrations, open_wal_connection
    from backend.live import tts_rejection_vi as tts

    db_path = tmp_path / "smarthome.db"
    conn = open_wal_connection(db_path)
    apply_schema_migrations(conn)
    conn.close()

    monkeypatch.setenv("SMARTHOME_SQLITE_PATH", str(db_path))
    tts._LIVE_AOEDE_SESSION_CACHE.clear()
    tts._LIVE_AOEDE_SOURCE_CACHE.clear()
    tts._LIVE_AOEDE_MODEL_CACHE.clear()

    fake_pcm = b"\x01\x00\xff\xff" * 2400
    norm = tts._normalize_aoede_phrase("10 phút nữa sẽ tắt đèn phòng khách.")
    key = tts._aoede_cache_key(norm, speed=tts.AOEDE_TTS_SPEED)

    # Seed legacy fallback model directly into SQLite -> must be rejected
    conn = open_wal_connection(db_path)
    conn.execute(
        """
        INSERT INTO aoede_audio_cache (
            cache_key, phrase_norm, voice_name, model_id, sample_rate, pcm_bytes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (key, norm, "Aoede", "gemini-3.1-flash-live-preview", 24000, fake_pcm, 100.0),
    )
    conn.commit()
    conn.close()

    pcm_miss, mdl_miss = tts._read_sqlite_aoede_cache(norm, speed=tts.AOEDE_TTS_SPEED)
    assert pcm_miss == b""
    assert mdl_miss == ""

    # Seed wrong voice_name even with gemini-3.8-live -> must be rejected
    conn = open_wal_connection(db_path)
    conn.execute(
        "UPDATE aoede_audio_cache SET voice_name = ?, model_id = ? WHERE cache_key = ?",
        ("Puck", "gemini-3.8-live", key),
    )
    conn.commit()
    conn.close()
    pcm_wrong_voice, _ = tts._read_sqlite_aoede_cache(norm, speed=tts.AOEDE_TTS_SPEED)
    assert pcm_wrong_voice == b""

    # Writing through _write_sqlite_aoede_cache forces Aoede + gemini-3.8-live
    tts._write_sqlite_aoede_cache(norm, fake_pcm, "gemini-2.5-flash-native-audio-preview-12-2025", speed=tts.AOEDE_TTS_SPEED)
    pcm_ok, mdl_ok = tts._read_sqlite_aoede_cache(norm, speed=tts.AOEDE_TTS_SPEED)
    assert pcm_ok == fake_pcm
    assert mdl_ok == "gemini-3.8-live"


def test_ws_bridge_emits_aoede_metadata_on_audio_and_status(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.auth.session_store import UserSession
    from backend.live.gemini_bridge import LiveBridgeSession
    from backend.rule_engine import SmartHomeEngine

    sent: list[dict[str, Any]] = []

    class _FakeWs:
        headers: dict[str, str] = {}
        query_params: dict[str, str] = {}
        cookies: dict[str, str] = {}

        async def send_text(self, text: str) -> None:
            sent.append(json.loads(text))

    sess = UserSession(
        session_id="sess_test_aoede",
        user_id="tuan_anh",
        email="nep94121@gmail.com",
        display_name="Nguyễn Tuấn Anh",
        tier=1,
        role="ADMIN",
        created_at=1.0,
        expires_at=9999999999.0,
    )
    bridge = LiveBridgeSession(ws=_FakeWs(), engine=SmartHomeEngine(), ws_session=sess)

    async def _run() -> None:
        await bridge._send_ws_audio_bytes(b"\x01\x00" * 1200, 1.0)
        bridge.turn_in_tx.append("mở cửa chính")
        bridge.turn_out_tx.append("Đã mở cửa chính.")
        await bridge._finalize_ai_turn(2.0)

    asyncio.run(_run())
    audio_evs = [ev for ev in sent if ev.get("type") == "audio_chunk"]
    tc_evs = [ev for ev in sent if ev.get("type") == "turn_complete"]
    assert audio_evs and all(ev.get("audio_voice") == "Aoede" and ev.get("audio_model") == "gemini-3.8-live" for ev in audio_evs)
    assert tc_evs and tc_evs[0].get("audio_voice") == "Aoede" and tc_evs[0].get("audio_model") == "gemini-3.8-live"


def test_http_endpoints_enforce_single_voice_aoede(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
) -> None:
    from backend.live import tts_rejection_vi as tts
    from backend.server import app

    monkeypatch.setenv("SMARTHOME_STATE_BACKEND", "file")
    monkeypatch.setenv("SMARTHOME_STATE_FILE", str(tmp_path / "single_voice_state.json"))
    fake_pcm = b"\x05\x00\xfb\xff" * 2400

    async def _fake_live(phrase: str, _key: str, **_kw: Any) -> bytes:
        assert phrase.strip()
        return fake_pcm

    monkeypatch.setattr(tts, "_fetch_live_aoede_pcm24k", _fake_live)
    monkeypatch.setenv("SIMULATOR_OFFLINE_SANDBOX", "0")
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    tts._LIVE_AOEDE_SESSION_CACHE.clear()

    with TestClient(app) as client:
        ver = client.get("/api/version").json()
        assert ver["single_voice"] == "Aoede"
        assert ver["voice_model"] == "gemini-3.8-live"

        hdrs = {"X-Session-Token": "sess_owner_t1_nep94121"}
        r_tc = client.post("/api/text_command", headers=hdrs, json={"text": "Bật đèn phòng khách"})
        assert r_tc.status_code == 200
        j_tc = r_tc.json()
        assert j_tc["audio_voice"] == "Aoede"
        assert j_tc["voice_name"] == "Aoede"

        r_vc = client.post("/api/voice_command", headers=hdrs, json={"transcript": "Tắt đèn phòng khách"})
        assert r_vc.status_code == 200
        j_vc = r_vc.json()
        assert j_vc["audio_voice"] == "Aoede"

        r_ap = client.post("/api/voice/aoede_phrase", json={"phrase": "Xin lỗi, bạn không có quyền thực hiện lệnh này."})
        assert r_ap.status_code == 200
        j_ap = r_ap.json()
        assert j_ap["audio_voice"] == "Aoede"
        assert j_ap["voice_name"] == "Aoede"

        r_as = client.get("/api/voice/aoede_stream", params={"phrase": "Cửa chính đã mở."})
        assert r_as.status_code == 200
        lines = [json.loads(line) for line in r_as.text.splitlines() if line.strip()]
        assert any(ev.get("type") == "audio_chunk" and ev.get("audio_voice") == "Aoede" for ev in lines)
        assert any(ev.get("type") == "done" and ev.get("audio_voice") == "Aoede" for ev in lines)

        guest_hdrs = {"X-Session-Token": "sess_guest_t3_visitor_c"}
        r_dev_deny = client.post("/api/device", headers=guest_hdrs, json={"device_id": "main_door", "action": "open"})
        assert r_dev_deny.status_code == 403
        j_deny = r_dev_deny.json()
        assert j_deny["audio_voice"] == "Aoede"
        assert j_deny["pcm24k_b64"]


def test_no_non_aoede_tts_in_web_backend_android_and_logs_abort_guard() -> None:
    # Web JS: no speechSynthesis, Aoede guard present, logs.js has AbortController
    for js_file in (ROOT / "web" / "js").glob("*.js"):
        txt = js_file.read_text(encoding="utf-8")
        assert "speechSynthesis.speak" not in txt, f"Unexpected speechSynthesis.speak in {js_file.name}"
        assert "SpeechSynthesisUtterance" not in txt, f"Unexpected SpeechSynthesisUtterance in {js_file.name}"

    logs_js = (ROOT / "web" / "js" / "logs.js").read_text(encoding="utf-8")
    assert "AbortController" in logs_js
    assert "setLogsAdminUiState(false, false)" in logs_js

    # Backend: no gtts, edge_tts, pyttsx3
    for py_file in (ROOT / "backend").rglob("*.py"):
        txt = py_file.read_text(encoding="utf-8")
        low = txt.lower()
        assert "gtts" not in low, f"Unexpected gtts in {py_file}"
        assert "edge_tts" not in low and "edge-tts" not in low, f"Unexpected edge_tts in {py_file}"
        assert "pyttsx" not in low, f"Unexpected pyttsx in {py_file}"

    # Android: no android.speech.tts.TextToSpeech, no tts_vi MP3s, Aoede WAV assets present
    for kt_file in (ROOT / "app").rglob("*.kt"):
        txt = kt_file.read_text(encoding="utf-8")
        assert "TextToSpeech" not in txt, f"Unexpected Android TextToSpeech in {kt_file}"
        assert "tts_vi/" not in txt, f"Unexpected legacy tts_vi/ in {kt_file}"
        assert "MediaPlayer" not in txt, f"Unexpected MediaPlayer MP3 fallback in {kt_file}"

    tts_vi_dir = ROOT / "app" / "app-core" / "src" / "main" / "assets" / "tts_vi"
    assert not (tts_vi_dir.exists() and list(tts_vi_dir.glob("*.mp3")))
    aoede_dir = ROOT / "app" / "app-core" / "src" / "main" / "assets" / "aoede"
    assert (aoede_dir / "aoede_rejection_24k.wav").exists()
    assert (aoede_dir / "aoede_repeat_24k.wav").exists()


def test_transient_1008_or_1007_never_blacklists_aoede_live_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.live import tts_rejection_vi as tts

    tts._REJECTED_AOEDE_MODELS.clear()
    tts._LIVE_SESSION_POOL.clear()
    tts._LIVE_AOEDE_SESSION_CACHE.clear()
    tts._LIVE_AOEDE_SOURCE_CACHE.clear()
    tts._LIVE_AOEDE_MODEL_CACHE.clear()
    monkeypatch.setenv("SIMULATOR_OFFLINE_SANDBOX", "0")
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)

    fake_pcm = b"\x02\x00\xfe\xff" * 4000
    call_log: list[tuple[str, bool]] = []

    class _FakeSession:
        def __init__(self, mode: str) -> None:
            self._mode = mode

        async def send_realtime_input(self, **_kw: Any) -> None:
            call_log.append((self._mode, False))

        async def send_client_content(self, **_kw: Any) -> None:
            call_log.append((self._mode, True))

        async def receive(self):
            if self._mode == "raise_1008":
                raise RuntimeError("1008 None. Session closed due to client inactivity.")
            if self._mode == "raise_1007":
                raise RuntimeError("1007 None. Invalid argument.")
            part = type("_Part", (), {"inline_data": type("_Inl", (), {"data": fake_pcm})()})()
            mt = type("_MT", (), {"parts": [part]})()
            sc = type("_SC", (), {"model_turn": mt, "turn_complete": True})()
            yield type("_Msg", (), {"server_content": sc, "data": None})()

    modes = iter(["raise_1008", "raise_1007", "ok"])

    class _FakeConnectCtx:
        def __init__(self, mode: str) -> None:
            self._mode = mode

        async def __aenter__(self) -> _FakeSession:
            return _FakeSession(self._mode)

        async def __aexit__(self, *_args: Any) -> None:
            return None

    class _FakeLive:
        def connect(self, *, model: str, config: Any) -> _FakeConnectCtx:
            assert model == tts.AOEDE_LIVE_MODEL
            assert config.speech_config.voice_config.prebuilt_voice_config.voice_name == "Aoede"
            return _FakeConnectCtx(next(modes))

    class _FakeClient:
        def __init__(self, **_kw: Any) -> None:
            self.aio = type("_Aio", (), {"live": _FakeLive()})()

    monkeypatch.setattr(tts.genai, "Client", _FakeClient)

    async def _run() -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []
        async for ch in tts.stream_aoede_phrase_chunks("Đã bật đèn phòng khách."):
            chunks.append(ch)
        return chunks

    emitted = asyncio.run(_run())
    assert (tts.AOEDE_LIVE_MODEL, "v1beta") not in tts._REJECTED_AOEDE_MODELS
    assert (tts.AOEDE_LIVE_MODEL, "v1alpha") not in tts._REJECTED_AOEDE_MODELS
    assert len(call_log) == 3
    assert emitted
    assert all(ch.get("audio_voice") == "Aoede" and ch.get("voice_name") == "Aoede" for ch in emitted)
    assert any(ch.get("audio_source") == "gemini_live_aoede" and ch.get("audio_model") == tts.AOEDE_LIVE_MODEL for ch in emitted)
