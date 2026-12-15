"""Comprehensive regression tests for the locked 6-device / 3-sensor / 10-pin ESP8266 contract."""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import sqlite3
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parent.parent
INO_PATH = ROOT / "firmware" / "esp8266_smarthome" / "esp8266_smarthome.ino"
WOKWI_DIAGRAM_PATH = ROOT / "firmware" / "wokwi" / "diagram.json"
KB_PATH = ROOT / "backend" / "data" / "knowledge_base.json"
HOUSE3D_PATH = ROOT / "web" / "house3d.js"

CANONICAL_6_DEVICES = (
    "main_door",
    "living_room_light",
    "bedroom_light",
    "garden_pump",
    "alarm_siren",
    "speaker_amp",
)

REMOVED_TOKENS = ("fan", "ac", "ir_learn", "vs1838b")


def test_constants_and_time_6_devices_3_sensors_contract() -> None:
    from backend.engine.constants_and_time import (
        DEFAULT_DEVICES,
        DEVICE_CAPABILITIES,
        DEVICE_DEFAULT_SETTINGS,
        DEVICE_ID_ALIASES,
        HARDWARE_AUDIO_PINS,
    )

    assert tuple(DEFAULT_DEVICES.keys()) == CANONICAL_6_DEVICES
    assert tuple(DEVICE_CAPABILITIES.keys()) == CANONICAL_6_DEVICES
    assert "fan" not in DEFAULT_DEVICES and "ac" not in DEFAULT_DEVICES
    assert "fan" not in DEVICE_CAPABILITIES and "ac" not in DEVICE_CAPABILITIES
    assert set(DEVICE_DEFAULT_SETTINGS.keys()) == {"living_room_light", "bedroom_light"}
    assert "D7 / GPIO13" in HARDWARE_AUDIO_PINS["speaker_amp_relay"]
    assert "D3 / GPIO0" in HARDWARE_AUDIO_PINS["speaker_pwm_audio"]
    assert "D5 / GPIO14" in HARDWARE_AUDIO_PINS["sound_sensor_do"]

    assert "fan" not in DEVICE_ID_ALIASES.values()
    assert "ac" not in DEVICE_ID_ALIASES.values()
    for alias in ("speaker_relay", "pam8403", "speaker_power", "audio_amp"):
        assert DEVICE_ID_ALIASES[alias] == "speaker_amp"

    assert "D1 / GPIO5" in DEFAULT_DEVICES["main_door"]["gpio"]
    assert "D0 / GPIO16" in DEFAULT_DEVICES["living_room_light"]["gpio"]
    assert "D4 / GPIO2" in DEFAULT_DEVICES["bedroom_light"]["gpio"]
    assert "D6 / GPIO12" in DEFAULT_DEVICES["garden_pump"]["gpio"]
    assert "D8 / GPIO15" in DEFAULT_DEVICES["alarm_siren"]["gpio"]
    assert "D7 / GPIO13" in DEFAULT_DEVICES["speaker_amp"]["gpio"]


def test_tier_permissions_exact_6_devices_and_tiers() -> None:
    from backend.auth.tier_permissions import (
        DEVICE_LABELS_VI,
        DEVICE_MIN_TIER,
        devices_visible_for_tier,
    )

    expected_tiers = {
        "main_door": 1,
        "alarm_siren": 1,
        "garden_pump": 2,
        "speaker_amp": 2,
        "living_room_light": 3,
        "bedroom_light": 3,
    }
    assert DEVICE_MIN_TIER == expected_tiers
    assert set(DEVICE_LABELS_VI.keys()) == set(CANONICAL_6_DEVICES)
    assert "PAM8403" in DEVICE_LABELS_VI["speaker_amp"]
    assert set(devices_visible_for_tier(1)) == set(CANONICAL_6_DEVICES)
    assert set(devices_visible_for_tier(2)) == {
        "living_room_light",
        "bedroom_light",
        "garden_pump",
        "speaker_amp",
    }
    assert set(devices_visible_for_tier(3)) == {"living_room_light", "bedroom_light"}


def test_mqtt_bridge_10_pin_contract_and_packet_generation(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SMARTHOME_DATA_DIR", str(tmp_path))
    import backend.mqtt_bridge as mb

    monkeypatch.setattr(mb, "EDGE_REPLICA_FILE", tmp_path / "esp8266_flash_replica.json")
    from backend.mqtt_bridge import ESP8266_PIN_MAP, ESP8266_SENSOR_PIN_MAP, SmartHomeMQTTBridge

    assert ESP8266_PIN_MAP == {
        "main_door": {"pin": "D1", "gpio": 5, "mode": "PWM_SERVO"},
        "living_room_light": {"pin": "D0", "gpio": 16, "mode": "DIGITAL_OUT"},
        "bedroom_light": {"pin": "D4", "gpio": 2, "mode": "DIGITAL_OUT_SAFE_BOOT"},
        "garden_pump": {"pin": "D6", "gpio": 12, "mode": "RELAY_PUMP_5V_DIODE_1N4007"},
        "alarm_siren": {"pin": "D8", "gpio": 15, "mode": "DIGITAL_OUT_ACTIVE_HIGH"},
        "speaker_amp": {"pin": "D7", "gpio": 13, "mode": "RELAY_PAM8403_POWER_PWM_D3"},
    }
    assert ESP8266_SENSOR_PIN_MAP == {
        "dht11": {"pin": "D2", "gpio": 4, "mode": "ONE_WIRE_DHT11"},
        "soil_moisture": {"pin": "A0", "gpio": 0, "mode": "ADC0_SOIL_LM393"},
        "sound": {"pin": "D5", "gpio": 14, "mode": "DIGITAL_IN_KY037_DO"},
        "speaker_audio_pwm": {"pin": "D3", "gpio": 0, "mode": "AUDIO_PWM_OUT_RC"},
    }

    bridge = SmartHomeMQTTBridge()
    assert not any("ir" in k for k in bridge.retained_topics)

    async def _exercise() -> None:
        cmd_pkt = await bridge.publish_actuate_command(
            "speaker_amp", "ON", "turn_on", "test", "Nguyễn Tuấn Anh", 1
        )
        assert cmd_pkt["topic"] == "smarthome/cmd/actuate"
        assert cmd_pkt["payload"]["targets"][0]["pin"] == "D7"
        assert cmd_pkt["payload"]["targets"][0]["gpio"] == 13
        assert bridge.retained_topics["smarthome/state/report"]["payload"]["device_id"] == "speaker_amp"

        snd_pkt = await bridge.update_sound_telemetry(sound_detected=True, do_state=1, note="clap")
        assert snd_pkt["topic"] == "smarthome/telemetry/sound"
        assert snd_pkt["payload"]["sensor_pin"] == "D5"
        assert snd_pkt["payload"]["sound_detected"] is True
        assert snd_pkt["payload"]["event_count"] == 1

        soil_pkt = await bridge.update_soil_moisture_telemetry(28.0)
        assert soil_pkt["topic"] == "smarthome/telemetry/soil_moisture"
        assert soil_pkt["payload"]["sensor_pin"] == "A0"

    asyncio.run(_exercise())


def test_prompt_builder_and_knowledge_base_contract() -> None:
    from backend.live.prompt_builder import ACTION_ENUM, DEVICE_ENUM, build_system_instruction, fn_set_device, make_live_config
    from backend.rule_engine import SmartHomeEngine

    assert tuple(DEVICE_ENUM[:6]) == CANONICAL_6_DEVICES
    assert "fan" not in DEVICE_ENUM and "ac" not in DEVICE_ENUM
    assert ACTION_ENUM == ["open", "close", "turn_on", "turn_off"]

    dev_prop = fn_set_device.parameters.properties["device_id"]
    assert tuple(dev_prop.enum) == CANONICAL_6_DEVICES
    assert "temperature_c" not in fn_set_device.parameters.properties
    assert "fan_speed" not in fn_set_device.parameters.properties

    engine = SmartHomeEngine(on_event=None)
    prompt = build_system_instruction(engine)
    for expected_fragment in (
        "6 thiết bị",
        "Cửa chính (D1)",
        "Đèn phòng khách (D0)",
        "Đèn phòng ngủ (D4)",
        "Máy bơm tưới cây (D6)",
        "Còi báo động (D8)",
        "Nguồn mạch loa PAM8403 (D7, công tắc thủ công",
        "DHT11 (D2)",
        "Độ ẩm đất (A0)",
        "KY-037 DO (D5",
        "Jeb",
    ):
        assert expected_fragment in prompt

    for word in ("ok", "đồng ý", "được", "xác nhận"):
        assert word in prompt.lower()

    cfg = make_live_config(engine)
    assert cfg.speech_config.voice_config.prebuilt_voice_config.voice_name == "Aoede"

    kb = json.loads(KB_PATH.read_text(encoding="utf-8"))
    assert kb["version"] == "4.0-CONCISE-QA-6-DEVICES-3-SENSORS"
    kb_str = json.dumps(kb, ensure_ascii=False).lower()
    assert "quạt trần" not in kb_str
    assert "điều hòa" not in kb_str
    assert "vs1838b" not in kb_str


def test_firmware_ino_10pin_boot_safety_and_speaker_tail() -> None:
    ino = INO_PATH.read_text(encoding="utf-8")

    expected_defines = [
        "#define PIN_LIVING_LIGHT     16",
        "#define PIN_MAIN_DOOR_SERVO  5",
        "#define PIN_DHT11            4",
        "#define PIN_AUDIO_PWM        0",
        "#define PIN_BEDROOM_LIGHT    2",
        "#define PIN_KY037_DO         14",
        "#define PIN_GARDEN_PUMP      12",
        "#define PIN_SPEAKER_AMP      13",
        "#define PIN_ALARM_SIREN      15",
        "#define PIN_SOIL_MOISTURE    A0",
        "#define PIN_STATUS_LED       10",
    ]
    for line in expected_defines:
        assert line in ino, f"Missing pin definition: {line}"

    # Boot-safety invariants:
    # 0. Dedicated status LED D4 (SD3/GPIO10) written HIGH before pinMode OUTPUT (lit during boot until Wi-Fi + Server OK)
    led_write = ino.index("digitalWrite(PIN_STATUS_LED, HIGH);")
    led_mode = ino.index("pinMode(PIN_STATUS_LED, OUTPUT);")
    assert led_write < led_mode
    assert "computeStatusLedOn(wifiConnected, serverReachable)" in ino

    # 1. D4 (GPIO2) active-LOW & written HIGH before pinMode OUTPUT
    assert "#define BEDROOM_LED_ACTIVE_LOW    true" in ino
    d4_write = ino.index("digitalWrite(PIN_BEDROOM_LIGHT, BEDROOM_LED_ACTIVE_LOW ? HIGH : LOW);")
    d4_mode = ino.index("pinMode(PIN_BEDROOM_LIGHT, OUTPUT);")
    assert d4_write < d4_mode

    # 2. D3 (GPIO0) strictly INPUT at setup with zero tone()/noTone()/auto-chime calls
    assert "pinMode(PIN_AUDIO_PWM, INPUT);" in ino
    for removed_audio_sym in ("noTone(", "tone(", "playSpeakerFeedbackTone", "speakerAmpChimeActive", "smarthome/cmd/chime", "enroll_blink"):
        assert removed_audio_sym not in ino, f"Removed hardware voice/chime/enroll symbol still in .ino: {removed_audio_sym}"

    # 3. D8 (GPIO15) written LOW before pinMode OUTPUT
    d8_write = ino.index("digitalWrite(PIN_ALARM_SIREN, LOW);")
    d8_mode = ino.index("pinMode(PIN_ALARM_SIREN, OUTPUT);")
    assert d8_write < d8_mode

    # 4. speaker_amp manual-only switch + KY-037 + soil hysteresis + zero fan/ac/IR
    assert "speakerAmpManualOn" in ino
    assert "soilPct < 40.0f && !pumpAutoTriggered" in ino
    assert "soilPct >= 70.0f && pumpAutoTriggered" in ino
    assert "attachInterrupt(digitalPinToInterrupt(PIN_KY037_DO), onKy037Interrupt, KY037_TRIGGER_EDGE);" in ino
    assert "smarthome/telemetry/sound" in ino
    assert "VS1838B" not in ino and "IRrecv" not in ino and "ir_learn" not in ino
    assert '"fan"' not in ino and '"ac"' not in ino


def test_wokwi_diagram_10pin_wiring_and_no_fan_ac_ir() -> None:
    diagram = json.loads(WOKWI_DIAGRAM_PATH.read_text(encoding="utf-8"))
    parts = {p["id"]: p for p in diagram["parts"]}
    expected_part_ids = {
        "bb1",
        "mcu",
        "servo_door",
        "led_living",
        "r1",
        "dht11_sensor",
        "r3",
        "led_bedroom",
        "r2",
        "r7",
        "r4",
        "r5",
        "r6",
        "r8",
        "r9",
        "r10",
        "q1",
        "c1",
        "c2",
        "c3",
        "c4",
        "c5",
        "c6",
        "c7",
        "d1",
        "d2",
        "d3",
        "relay_pump",
        "r_pump_220",
        "motor_pump_indicator",
        "relay_speaker",
        "r_spk_220",
        "speaker_amp_indicator",
        "pam8403_speaker",
        "soil_yl69",
        "ky037_sound",
        "buzzer_alarm",
    }
    assert expected_part_ids.issubset(parts.keys())

    # (3) Must use ESP8266 NodeMCU (not ESP32) and valid Wokwi part names
    assert parts["mcu"]["type"] == "board-esp8266-nodemcu"
    assert "esp32" not in parts["mcu"]["type"].lower()
    valid_prefixes = ("wokwi-", "board-")
    for p in diagram["parts"]:
        assert p["type"].startswith(valid_prefixes), f"Invalid Wokwi part type: {p['type']}"
        attrs = p.get("attrs") or {}
        if p["id"] != "note_pcb":
            assert attrs.get("label"), f"Missing label on part {p['id']}"

    # Every PCB passive/active ref (R1..R10, C1..C7, D1..D3, Q1) has ref + value label
    expected_labels = {
        "r1": ("R1", "220"),
        "r2": ("R2", "220"),
        "r3": ("R3", "10k"),
        "r4": ("R4", "10k"),
        "r5": ("R5", "2.2k"),
        "r6": ("R6", "2.2k"),
        "r7": ("R7", "10k"),
        "r8": ("R8", "1k"),
        "r9": ("R9", "10k"),
        "r10": ("R10", "1k"),
        "c1": ("C1", "470uF"),
        "c2": ("C2", "470uF"),
        "c3": ("C3", "100nF"),
        "c4": ("C4", "10uF"),
        "c5": ("C5", "10nF"),
        "c6": ("C6", "100nF"),
        "c7": ("C7", "100nF"),
        "d1": ("D1", "1N4007"),
        "d2": ("D2", "1N4007"),
        "d3": ("D3", "LED_PWR_GRN"),
        "q1": ("Q1", "S8050"),
    }
    for pid, (ref_tok, val_tok) in expected_labels.items():
        lbl = parts[pid]["attrs"]["label"]
        assert ref_tok in lbl and val_tok in lbl, f"Part {pid} label {lbl!r} missing {ref_tok}/{val_tok}"

    raw_lower = json.dumps(diagram).lower()
    for retired in ("fan", "vs1838", "ir_rx", "ir_tx", "vc02"):
        assert retired not in raw_lower

    conn_pairs = {(c[0], c[1]) for c in diagram["connections"]} | {(c[1], c[0]) for c in diagram["connections"]}
    # Living LED D0 via R1 220R
    assert ("mcu:D0", "r1:1") in conn_pairs
    assert ("r1:2", "led_living:A") in conn_pairs
    # Servo D1
    assert ("mcu:D1", "servo_door:PWM") in conn_pairs
    # DHT11 D2 + R3 10k pull-up
    assert ("dht11_sensor:SDA", "mcu:D2") in conn_pairs
    assert ("r3:2", "dht11_sensor:SDA") in conn_pairs
    # D3 audio path: R4 10k pull-up, C4 10uF 16V, R5/R6 2.2k, C5 10nF
    assert ("r4:2", "mcu:D3") in conn_pairs
    assert ("mcu:D3", "c4:1") in conn_pairs
    assert ("c4:2", "r5:1") in conn_pairs
    assert ("r5:2", "r6:1") in conn_pairs
    assert ("r5:2", "c5:1") in conn_pairs
    assert ("r5:2", "pam8403_speaker:2") in conn_pairs
    # Bedroom LED D4 active-LOW: 3.3V -> R2 220R -> LED A, LED C -> D4 + R7 10k pull-up
    assert ("bb1:tp.24", "r2:1") in conn_pairs
    assert ("r2:2", "led_bedroom:A") in conn_pairs
    assert ("led_bedroom:C", "mcu:D4") in conn_pairs
    assert ("r7:2", "mcu:D4") in conn_pairs
    # KY-037 D5
    assert ("ky037_sound:DOUT", "mcu:D5") in conn_pairs
    # Relay 1 pump D6 + D1 1N4007 flyback
    assert ("mcu:D6", "relay_pump:IN") in conn_pairs
    assert ("bb1:bp.10", "relay_pump:COM") in conn_pairs
    assert ("relay_pump:NO", "d1:C") in conn_pairs
    # Relay 2 speaker D7: COM -> +5V (not GND), NO -> C6 + AMP_5V
    assert ("mcu:D7", "relay_speaker:IN") in conn_pairs
    assert ("bb1:bp.15", "relay_speaker:COM") in conn_pairs
    assert ("bb1:bn.15", "relay_speaker:COM") not in conn_pairs
    assert ("relay_speaker:NO", "c6:1") in conn_pairs
    # Buzzer D8 via NPN low-side driver Q1 S8050 + R10 1k + R9 10k pull-down + D2 1N4007 (NO direct D8->buzzer)
    assert ("mcu:D8", "r9:1") in conn_pairs
    assert ("mcu:D8", "r10:1") in conn_pairs
    assert ("r10:2", "q1:B") in conn_pairs
    assert ("q1:E", "bb1:bn.23") in conn_pairs
    assert ("bb1:bp.24", "buzzer_alarm:2") in conn_pairs
    assert ("buzzer_alarm:1", "q1:C") in conn_pairs
    assert ("bb1:bp.24", "d2:C") in conn_pairs
    assert ("d2:A", "q1:C") in conn_pairs
    assert ("mcu:D8", "buzzer_alarm:2") not in conn_pairs
    assert ("mcu:D8", "buzzer_alarm:1") not in conn_pairs
    # Soil sensor on A0 (not GPIO34) + C7 100nF
    assert ("soil_yl69:SIG", "mcu:A0") in conn_pairs
    assert ("soil_yl69:SIG", "c7:1") in conn_pairs
    assert ("soil_yl69:SIG", "mcu:34") not in conn_pairs

    wokwi_sketch = (ROOT / "firmware" / "wokwi" / "sketch.ino").read_text(encoding="utf-8")
    assert "#define BEDROOM_LED_ACTIVE_LOW true" in wokwi_sketch
    assert "#define PIN_SOIL_MOISTURE    A0" in wokwi_sketch
    assert "digitalWrite(PIN_BEDROOM_LIGHT, BEDROOM_LED_ACTIVE_LOW ? HIGH : LOW);" in wokwi_sketch


def test_wokwi_page_and_wiring_table_match_100x80_diy_pcb() -> None:
    """Verify /wokwi UI, wokwi.js, and WIRING_TABLE.md match the 100x80mm KiCad Hub PCB."""
    wokwi_html = (ROOT / "web" / "wokwi.html").read_text(encoding="utf-8")
    wokwi_js = (ROOT / "web" / "js" / "wokwi.js").read_text(encoding="utf-8")
    wiring_md = (ROOT / "docs" / "phan_cung" / "WIRING_TABLE.md").read_text(encoding="utf-8")

    # (1) Buzzer NPN path on /wokwi, no direct D8->buzzer
    assert "box_buzzer_npn" in wokwi_html
    assert "Q1 S8050" in wokwi_html and "R10 1k" in wokwi_html and "R9 10k" in wokwi_html and "D2" in wokwi_html
    assert "1N4007" in wokwi_html
    assert "H('j25')" not in wokwi_js

    # (2) D3 audio coupling capacitor = C4 10uF 16V, zero stale 100nF-1uF captions on D3
    assert "C4 10µF" in wokwi_html
    assert "R4" in wokwi_html and "R5 2.2k" in wokwi_html and "R6 2.2k" in wokwi_html and "C5" in wokwi_html
    assert "100nF–1µF" not in wokwi_html and "100nF-1uF" not in wokwi_html and "100nF+RC" not in wokwi_html
    assert "100nF–1µF" not in wokwi_js and "100nF-1uF" not in wokwi_js
    assert "C4 10µF 16V" in wokwi_js

    # (4) WIRING_TABLE.md section 3: 100x80 mm, R1-R11/Q1, C1-C9 (incl. onboard C8/C9), D1-D4 (incl. D4 status LED), 25 active/passive/indicator parts, 53 BOM footprints
    assert "80.0 × 65.0" not in wiring_md
    assert "100.0 × 80.0 × 1.6 mm" in wiring_md
    assert "`R1`–`R11`, `Q1`, `C1`–`C9`, `D1`–`D4`" in wiring_md
    assert "All 25 on-board active/passive/indicator components" in wiring_md
    assert "53 total BOM footprints" in wiring_md

    # (5) Vietnamese PCB & D8 pull-down note on /wokwi
    assert 'id="pcbWiringNote"' in wokwi_html
    assert "R9 10kΩ" in wokwi_html and "Q1 S8050" in wokwi_html and "D2 1N4007" in wokwi_html


def test_sqlite_7_to_6_migration_preserves_states_and_prunes_fan_ac(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from backend.db_migrations import apply_schema_migrations, open_wal_connection

    db_path = tmp_path / "smarthome.db"
    monkeypatch.setenv("SMARTHOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SMARTHOME_SQLITE_PATH", str(db_path))
    conn = open_wal_connection(db_path)
    try:
        # Seed a legacy v4 schema DB with 7 devices (incl. fan & ac, missing speaker_amp)
        apply_schema_migrations(conn)
        conn.execute("DELETE FROM schema_migrations WHERE version >= 5")
        conn.execute("DELETE FROM devices")
        conn.execute("DELETE FROM device_state")
        legacy_rows = [
            ("main_door", "Cửa chính", "D1", "OPEN", 1, 0, "ADMIN", "entry", "door"),
            ("living_room_light", "Đèn phòng khách", "D0", "ON", 3, 1, "CHILD_GUEST", "living", "light"),
            ("bedroom_light", "Đèn phòng ngủ", "D4", "OFF", 3, 1, "CHILD_GUEST", "bedroom", "light"),
            ("garden_pump", "Máy bơm tưới cây", "D6", "ON", 2, 1, "MEMBER", "garden", "pump"),
            ("alarm_siren", "Còi báo động", "D8", "OFF", 1, 0, "ADMIN", "entry", "siren"),
            ("fan", "Quạt trần", "D4", "ON", 3, 1, "CHILD_GUEST", "living", "fan"),
            ("ac", "Điều hòa", "D7", "ON", 2, 1, "MEMBER", "living", "ac"),
        ]
        for did, name, pin, st, tier, off_ok, role, room, dtype in legacy_rows:
            conn.execute(
                """
                INSERT INTO devices (
                    device_id, device_name, gpio_pin, state, min_tier_required,
                    offline_controllable, updated_at, min_role, room, device_type
                ) VALUES (?, ?, ?, ?, ?, ?, '2026-11-19T00:00:00+07:00', ?, ?, ?)
                """,
                (did, name, pin, st, tier, off_ok, role, room, dtype),
            )
            conn.execute(
                "INSERT INTO device_state (device_id, state, version, updated_at) VALUES (?, ?, 3, 100.0)",
                (did, st),
            )
        conn.execute(
            """
            INSERT INTO ir_remote_codes (
                ir_code_id, device_id, appliance_name, command_action, protocol, hex_code, freq_khz, learned_at
            ) VALUES ('ir1', 'ac', 'AC', 'PWR', 'NEC', '0x1', 38, '2026-11-19')
            """
        )
        conn.commit()

        # Run v5 migration
        ver = apply_schema_migrations(conn)
        assert ver == 5
        mig_row = conn.execute("SELECT name FROM schema_migrations WHERE version = 5").fetchone()
        assert mig_row is not None and mig_row["name"] == "hardware_contract_6_devices_20261120"

        dev_rows = {
            r["device_id"]: r["state"]
            for r in conn.execute("SELECT device_id, state FROM devices ORDER BY device_id").fetchall()
        }
        assert set(dev_rows.keys()) == set(CANONICAL_6_DEVICES)
        assert "fan" not in dev_rows and "ac" not in dev_rows
        assert dev_rows["main_door"] == "OPEN"
        assert dev_rows["living_room_light"] == "ON"
        assert dev_rows["garden_pump"] == "ON"
        assert dev_rows["speaker_amp"] == "OFF"

        # sync_engine_state_to_sqlite also cleans ir_remote_codes and keeps 6 devices
        import backend.database_sqlite as db_mod
        from backend.database_sqlite import sync_engine_state_to_sqlite
        from backend.engine import InMemoryStateBackend
        from backend.rule_engine import SmartHomeEngine

        db_mod._INITIALIZED_DB_PATHS.clear()
        eng = SmartHomeEngine(on_event=None, state_backend=InMemoryStateBackend())
        sync_engine_state_to_sqlite(eng)
        ir_count = conn.execute("SELECT COUNT(*) FROM ir_remote_codes").fetchone()[0]
        assert ir_count == 0
        post_sync_ids = {
            r[0] for r in conn.execute("SELECT device_id FROM devices").fetchall()
        }
        assert post_sync_ids == set(CANONICAL_6_DEVICES)
    finally:
        conn.close()


def test_soil_hysteresis_speaker_toggle_and_ky037_engine(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SMARTHOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SMARTHOME_SQLITE_PATH", str(tmp_path / "smarthome.db"))
    import backend.database_sqlite as db_mod
    from backend.engine import InMemoryStateBackend
    from backend.rule_engine import SmartHomeEngine

    db_mod._INITIALIZED_DB_PATHS.clear()
    engine = SmartHomeEngine(on_event=None, state_backend=InMemoryStateBackend())
    engine.set_active_user("tuan_anh")

    async def _run() -> None:
        # Soil hysteresis: <40% ON, 55% stays ON, >=70% OFF
        r_dry = await engine.update_soil_moisture_telemetry(24.0)
        assert r_dry["auto_action"] == "AUTO_PUMP_ON"
        assert engine.devices["garden_pump"]["state"] == "ON"

        r_mid = await engine.update_soil_moisture_telemetry(55.0)
        assert r_mid["auto_action"] == "NONE"
        assert engine.devices["garden_pump"]["state"] == "ON"

        r_wet = await engine.update_soil_moisture_telemetry(75.0)
        assert r_wet["auto_action"] == "AUTO_PUMP_OFF"
        assert engine.devices["garden_pump"]["state"] == "OFF"

        # speaker_amp toggle
        r_on = await engine.execute_device_action("speaker_amp", "turn_on")
        assert r_on["ok"] is True and engine.devices["speaker_amp"]["state"] == "ON"
        r_off = await engine.execute_device_action("speaker_amp", "turn_off")
        assert r_off["ok"] is True and engine.devices["speaker_amp"]["state"] == "OFF"

        # KY-037 telemetry
        r_snd = await engine.update_sound_telemetry(sound_detected=True, do_state=1, note="test_clap")
        assert r_snd["ok"] is True
        assert r_snd["telemetry"]["sensor_pin"] == "D5 (GPIO 14)"
        assert r_snd["telemetry"]["event_count"] == 1

    asyncio.run(_run())


def test_voice_ok_confirmation_gate_for_both_set_device_and_control_device(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SMARTHOME_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SMARTHOME_SQLITE_PATH", str(tmp_path / "smarthome.db"))
    import backend.database_sqlite as db_mod
    from backend.engine import InMemoryStateBackend
    from backend.live.tool_dispatcher_mixin import LiveToolDispatcherMixin
    from backend.rule_engine import SmartHomeEngine

    db_mod._INITIALIZED_DB_PATHS.clear()

    class _FakeVoiceAuth:
        pass

    class _Harness(LiveToolDispatcherMixin):
        def __init__(self, eng: SmartHomeEngine) -> None:
            self.engine = eng
            self.voice_auth = _FakeVoiceAuth()
            self.knowledge_rag = None
            self.gemini_session = None
            self.last_mic_turn_blocked = False
            self.last_mic_auth_result = None
            self.ws_events: list[dict[str, Any]] = []

        async def send_ws_json(self, payload: dict[str, Any]) -> None:
            self.ws_events.append(payload)

        async def _sync_rules_context_to_gemini(self, spoken: str) -> None:
            return None

    engine = SmartHomeEngine(on_event=None, state_backend=InMemoryStateBackend())
    engine.set_active_user("tuan_anh")
    dispatcher = _Harness(engine)

    async def _verify_both_tools() -> None:
        # 1. set_device executes IMMEDIATELY (act-first policy for direct simple device commands)
        assert engine.devices["speaker_amp"]["state"] == "OFF"
        res_set = await dispatcher.handle_tool_call(
            SimpleNamespace(name="set_device", args={"device_id": "speaker_amp", "action": "turn_on"})
        )
        assert res_set.get("ok") is True
        assert res_set.get("executed") is True
        assert not res_set.get("requires_confirmation")
        assert engine.devices["speaker_amp"]["state"] == "ON"

        # 2. control_device executes IMMEDIATELY (act-first policy for direct simple device commands)
        assert engine.devices["main_door"]["state"] == "CLOSED"
        res_ctrl = await dispatcher.handle_tool_call(
            SimpleNamespace(name="control_device", args={"device_id": "main_door", "action": "open"})
        )
        assert res_ctrl.get("ok") is True
        assert res_ctrl.get("executed") is True
        assert not res_ctrl.get("requires_confirmation")
        assert engine.devices["main_door"]["state"] == "OPEN"

        # 3. Normal automation mutations (e.g. create_timer) execute IMMEDIATELY (Policy 1),
        # while destructive operations (e.g. request_factory_reset) still require confirmation (Policy 2)
        res_tm = await dispatcher.handle_tool_call(
            SimpleNamespace(name="create_timer", args={"device_id": "living_room_light", "action": "turn_off", "minutes": 5})
        )
        assert res_tm.get("ok") is True
        assert res_tm.get("executed") is True
        assert not res_tm.get("requires_confirmation")

        res_rst = await dispatcher.handle_tool_call(
            SimpleNamespace(name="request_factory_reset", args={"scope": "all"})
        )
        assert res_rst.get("ok") is True
        assert res_rst.get("requires_confirmation") is True
        conf_rst = await dispatcher.handle_tool_call(
            SimpleNamespace(name="confirm_or_cancel_pending_action", args={"confirmed": True})
        )
        assert conf_rst.get("ok") is True

    asyncio.run(_verify_both_tools())


def test_house3d_16_glb_nodes_scene_spec_fallback_and_board_preset() -> None:
    js = HOUSE3D_PATH.read_text(encoding="utf-8")

    expected_16_glb_nodes = (
        "door_pivot",
        "main_door_leaf",
        "led_living_room",
        "led_bedroom",
        "pump_unit",
        "water_tube",
        "relay1_pump",
        "buzzer_alarm",
        "relay2_speaker",
        "pam8403_module",
        "speaker_mini",
        "sensor_dht11",
        "sensor_soil",
        "sensor_mic_ky037",
        "kicad_pcb_hub",
        "nodemcu_esp8266",
    )
    fn_match = re.search(r"function bindGlbLockedNodes\(villaRoot\)\s*\{(.*?)\n  \}", js, flags=re.S)
    assert fn_match is not None
    fn_body = fn_match.group(1)
    for node_name in expected_16_glb_nodes:
        assert f'"{node_name}"' in fn_body, f"Missing GLB node binding: {node_name}"

    assert 'fetch("/hardware/blender/SCENE_SPEC.json"' in js
    assert "if (!res || !res.ok) return null;" in js
    assert 'else if (preset === "board")' in js
    assert "sceneSpecPresets[preset]" in js


def test_http_ir_learn_410_and_scene_spec_route() -> None:
    from backend.auth.session_store import get_session_store
    from backend.server import app

    store = get_session_store()
    owner_sess = store.create_session(
        user_id="tuan_anh",
        tier=1,
        role="ADMIN",
        display_name="Nguyễn Tuấn Anh",
        email="nep94121@gmail.com",
        source="test",
    )
    member_sess = store.create_session(
        user_id="thanh_vien_a",
        tier=2,
        role="MEMBER",
        display_name="Thành viên A",
        source="test",
    )

    with TestClient(app) as client:
        # Unauth -> 401
        r_unauth = client.post("/api/ir_learn", json={"command_name": "ac_on"})
        assert r_unauth.status_code == 401

        # Non-owner Tier 2 -> 403
        r_mem = client.post(
            "/api/ir_learn",
            json={"command_name": "ac_on"},
            headers={"X-Session-Token": member_sess.session_id},
        )
        assert r_mem.status_code == 403

        # Owner Tier 1 -> 410 Gone
        r_own = client.post(
            "/api/ir_learn",
            json={"command_name": "ac_on"},
            headers={"X-Session-Token": owner_sess.session_id},
        )
        assert r_own.status_code == 410
        assert r_own.json().get("gone") is True

        # SCENE_SPEC.json route
        r_spec = client.get("/hardware/blender/SCENE_SPEC.json")
        if (ROOT / "hardware" / "blender" / "SCENE_SPEC.json").exists():
            assert r_spec.status_code == 200
            assert isinstance(r_spec.json(), dict)
        else:
            assert r_spec.status_code == 404


def test_archify_and_erd_locked_contract_and_hardware_doc_routes() -> None:
    """P1-1: /archify and /archify/erd match the locked 10-pin contract with 0 legacy IR/fan/MAX9814 claims."""
    from backend.server import app

    with TestClient(app) as client:
        r_arch = client.get("/archify")
        assert r_arch.status_code == 200
        arch_html = r_arch.text

        for forbidden in ("VS1838B", "IR 38kHz", "MAX9814", "Quạt Trần", "Khử Ồn Quạt", "ir_remote_codes"):
            assert forbidden not in arch_html, f"/archify still contains forbidden legacy token: {forbidden}"

        for expected_pin in (
            "D0 (GPIO16): Đèn phòng khách",
            "D1 (GPIO5): Cửa chính (Servo SG90)",
            "D2 (GPIO4): Cảm biến nhiệt/ẩm DHT11",
            "D3 (GPIO0): Audio PWM ra PAM8403",
            "D4 (GPIO2): Đèn phòng ngủ",
            "D5 (GPIO14): Âm thanh KY-037 DO",
            "D6 (GPIO12): Máy bơm tưới cây (Relay 1 + 1N4007",
            "D7 (GPIO13): Nguồn mạch loa PAM8403 (Relay 2",
            "D8 (GPIO15): Còi báo động (Buzzer 5V)",
            "A0 (ADC0): Độ ẩm đất YL-69/LM393",
        ):
            assert expected_pin in arch_html, f"/archify missing locked pin mapping: {expected_pin}"

        # Hardware doc links from /archify must resolve HTTP 200
        for hw_route in (
            "/hardware/blender/SCENE_SPEC.json",
            "/hardware/kicad/smarthome_hub/bom.csv",
            "/docs/phan_cung/mica/MICA_PANELS.md",
            "/docs/phan_cung/DIMENSIONS_AUDIT.md",
        ):
            assert hw_route in arch_html, f"/archify missing link to {hw_route}"
            r_doc = client.get(hw_route)
            assert r_doc.status_code == 200, f"Hardware doc route {hw_route} returned {r_doc.status_code}"

        for wire_route in (
            "/docs/phan_cung/WIRING_TABLE.md",
            "/docs/phan_cung/wiring_diagram_2d.svg",
            "/docs/phan_cung/wiring_diagram_2d.png",
            "/docs/phan_cung/wiring_diagram_2d.pdf",
            "/hardware/blender/system_wired_assembly.glb",
        ):
            r_wire = client.get(wire_route)
            assert r_wire.status_code == 200, f"Wiring route {wire_route} returned {r_wire.status_code}"

        r_erd = client.get("/archify/erd")
        assert r_erd.status_code == 200
        erd_html = r_erd.text

        for forbidden in ("VS1838B", "IR 38kHz", "mã IR 38kHz", "MAX9814", "Quạt Trần", "Hardware &amp; IR"):
            assert forbidden not in erd_html, f"/archify/erd still contains forbidden legacy token: {forbidden}"

        # ir_remote_codes may only appear with explicit legacy/removed label (preserving production DB compatibility)
        assert "ir_remote_codes (legacy" in erd_html
        assert "TEXT (D0..D8)" in erd_html
        for expected_pin in (
            "main_door (D1)",
            "living_room_light (D0)",
            "bedroom_light (D4)",
            "garden_pump (D6)",
            "alarm_siren (D8)",
            "speaker_amp (D7/D3)",
            "DHT11 (D2)",
            "(A0)",
            "KY-037 DO (D5)",
        ):
            assert expected_pin in erd_html, f"/archify/erd missing locked contract note: {expected_pin}"


def test_house3d_labels_toggle_and_preserve_drawing_buffer_and_wokwi_scale() -> None:
    """P2-1, P2-2, P2-3 static/runtime invariants for 3D labels toggle, WebGL preserveDrawingBuffer, and /wokwi fit."""
    house3d_js = HOUSE3D_PATH.read_text(encoding="utf-8")
    assert "preserveDrawingBuffer: true" in house3d_js
    assert "toggleLabelsVisible" in house3d_js
    assert 'currentCameraPreset === "board"' in house3d_js

    index_html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'id="btnToggle3dLabels"' in index_html

    wokwi_html = (ROOT / "web" / "wokwi.html").read_text(encoding="utf-8")
    wokwi_js = (ROOT / "web" / "js" / "wokwi.js").read_text(encoding="utf-8")
    assert 'id="circuitStageWrap"' in wokwi_html
    assert "fitCircuitStageToWorkbench" in wokwi_js


def test_house3d_board_preset_frames_pcb_box3_desktop_and_mobile() -> None:
    """P2-4: 'board' preset dynamically frames kicad_pcb_hub + nodemcu_esp8266 Box3 on desktop & mobile."""
    runner_script = r"""
    const fs = require('fs');
    const vm = require('vm');

    class MockElement {
      constructor(tag, id = '') {
        this.tagName = (tag || 'DIV').toUpperCase();
        this.id = id;
        this.className = '';
        this.children = [];
        this.parentNode = null;
        this.style = {};
        this.dataset = {};
        this.attributes = {};
        this.listeners = {};
        this.clientWidth = 613;
        this.clientHeight = 300;
        this.classList = { toggle: () => {}, add: () => {}, remove: () => {} };
      }
      get firstChild() { return this.children[0] || null; }
      setAttribute(k, v) { this.attributes[k] = String(v); }
      getAttribute(k) { return this.attributes[k] || null; }
      appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
      insertBefore(n, ref) {
        n.parentNode = this;
        const i = this.children.indexOf(ref);
        if (i === -1) this.children.push(n);
        else this.children.splice(i, 0, n);
        return n;
      }
      remove() {
        if (!this.parentNode) return;
        const i = this.parentNode.children.indexOf(this);
        if (i !== -1) this.parentNode.children.splice(i, 1);
      }
      querySelector(sel) {
        if (sel === 'canvas') return this.children.find((c) => c.tagName === 'CANVAS') || null;
        return null;
      }
      querySelectorAll() { return []; }
      addEventListener(e, fn) { (this.listeners[e] = this.listeners[e] || []).push(fn); }
    }

    const viewport = new MockElement('div', 'house3dViewport');
    const labels = new MockElement('div', 'house3dLabels');
    viewport.appendChild(labels);

    const nodeBoundsMap = {
      kicad_pcb_hub: { min: [-3.95, 0.15, 1.6625], max: [-1.95, 0.6849, 3.2875] },
      nodemcu_esp8266: { min: [-3.2675, 0.5525, 1.8717], max: [-2.6325, 0.7310, 3.1075] },
    };

    const makeMockGlbNode = (name) => ({
      name,
      isMesh: true,
      visible: true,
      userData: {},
      scale: { x: 1, y: 1, z: 1, set(x, y, z) { this.x = x; this.y = y; this.z = z; } },
      _bounds: nodeBoundsMap[name] || null,
      traverse(fn) { fn(this); },
    });

    const mockVillaNodes = {
      kicad_pcb_hub: makeMockGlbNode('kicad_pcb_hub'),
      nodemcu_esp8266: makeMockGlbNode('nodemcu_esp8266'),
    };
    const mockVillaRoot = {
      scale: { x: 1, y: 1, z: 1, set(x, y, z) { this.x = x; this.y = y; this.z = z; } },
      updateMatrixWorld() {},
      traverse(fn) {
        Object.values(mockVillaNodes).forEach((n) => fn(n));
      },
      getObjectByName(name) {
        return mockVillaNodes[name] || null;
      },
    };

    const makeStub = () => new Proxy(function () {}, {
      get(target, prop) {
        if (prop === Symbol.toPrimitive || prop === 'valueOf') return () => 0;
        if (prop === 'children') return [];
        if (prop === 'position' || prop === 'rotation' || prop === 'scale') {
          return { x: 0, y: 0, z: 0, set() {}, copy() {} };
        }
        if (prop === 'color' || prop === 'emissive') return { setHex() {} };
        if (prop === 'shadowMap') return { enabled: false };
        if (prop === 'shadow') return { mapSize: {}, camera: {} };
        return makeStub();
      },
      construct() { return makeStub(); },
      apply() { return makeStub(); },
    });

    class MockVector3 {
      constructor(x = 0, y = 0, z = 0) {
        this.x = x;
        this.y = y;
        this.z = z;
      }
      clone() { return new MockVector3(this.x, this.y, this.z); }
      project(cam) {
        const tx = cam._target.x;
        const ty = cam._target.y;
        const tz = cam._target.z;
        const ex = cam.position.x;
        const ey = cam.position.y;
        const ez = cam.position.z;

        let fx = tx - ex;
        let fy = ty - ey;
        let fz = tz - ez;
        const flen = Math.hypot(fx, fy, fz) || 1;
        fx /= flen; fy /= flen; fz /= flen;

        // right = normalize(forward x (0, 1, 0))
        let rx = -fz;
        let ry = 0;
        let rz = fx;
        const rlen = Math.hypot(rx, ry, rz) || 1;
        rx /= rlen; ry /= rlen; rz /= rlen;

        // up = right x forward
        const ux = ry * fz - rz * fy;
        const uy = rz * fx - rx * fz;
        const uz = rx * fy - ry * fx;

        const px = this.x - ex;
        const py = this.y - ey;
        const pz = this.z - ez;

        const camX = px * rx + py * ry + pz * rz;
        const camY = px * ux + py * uy + pz * uz;
        const depth = px * fx + py * fy + pz * fz;

        const tanHalfY = Math.tan((cam.fov * Math.PI) / 360);
        const tanHalfX = tanHalfY * cam.aspect;
        this.x = camX / (depth * tanHalfX);
        this.y = camY / (depth * tanHalfY);
        this.z = depth > 0 ? 0.5 : 2.0;
        return this;
      }
    }

    class MockBox3 {
      constructor() {
        this.min = new MockVector3(Infinity, Infinity, Infinity);
        this.max = new MockVector3(-Infinity, -Infinity, -Infinity);
      }
      isEmpty() {
        return this.max.x < this.min.x || this.max.y < this.min.y || this.max.z < this.min.z;
      }
      setFromObject(obj) {
        if (obj && obj._bounds) {
          this.min = new MockVector3(...obj._bounds.min);
          this.max = new MockVector3(...obj._bounds.max);
        }
        return this;
      }
      copy(other) {
        this.min = other.min.clone();
        this.max = other.max.clone();
        return this;
      }
      union(other) {
        this.min.x = Math.min(this.min.x, other.min.x);
        this.min.y = Math.min(this.min.y, other.min.y);
        this.min.z = Math.min(this.min.z, other.min.z);
        this.max.x = Math.max(this.max.x, other.max.x);
        this.max.y = Math.max(this.max.y, other.max.y);
        this.max.z = Math.max(this.max.z, other.max.z);
        return this;
      }
      getCenter(target) {
        target.x = (this.min.x + this.max.x) * 0.5;
        target.y = (this.min.y + this.max.y) * 0.5;
        target.z = (this.min.z + this.max.z) * 0.5;
        return target;
      }
    }

    class MockPerspectiveCamera {
      constructor(fov, aspect, near, far) {
        this.fov = fov;
        this.aspect = aspect;
        this.near = near;
        this.far = far;
        this.position = new MockVector3(0, 0, 10);
        this._target = new MockVector3(0, 0, 0);
      }
      lookAt(x, y, z) {
        this._target = new MockVector3(x, y, z);
      }
      updateProjectionMatrix() {}
      updateMatrixWorld() {}
    }

    const baseThree = {
      PCFSoftShadowMap: 1,
      ACESFilmicToneMapping: 1,
      sRGBEncoding: 3001,
      Vector3: MockVector3,
      Box3: MockBox3,
      PerspectiveCamera: MockPerspectiveCamera,
      WebGLRenderer: class {
        constructor() {
          this.domElement = new MockElement('canvas');
          this.shadowMap = {};
        }
        setSize() {}
        setPixelRatio() {}
        render() {}
      },
      GLTFLoader: class {
        load(url, onLoad) {
          onLoad({ scene: mockVillaRoot });
        }
      },
    };

    const mockThree = new Proxy(baseThree, {
      get(target, prop) { return prop in target ? target[prop] : makeStub(); },
    });

    let rafCb = null;
    const mockWindow = {
      THREE: mockThree,
      devicePixelRatio: 1,
      navigator: { webdriver: true, userAgent: 'HeadlessChrome/120.0' },
      requestAnimationFrame: (cb) => { rafCb = cb; },
      addEventListener: () => {},
      removeEventListener: () => {},
      fetch: () => Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          ok: true,
          camera_presets: {
            board: { theta: -0.45, phi: 0.98, radius: 4.9323, targetX: -1.85, targetY: 0.4, targetZ: 2.45 },
            overview: { theta: 0.44, phi: 0.94, radius: 14.8, targetX: 0.1, targetY: 1.0, targetZ: 0.6 },
          },
        }),
      }),
      document: {
        hidden: false,
        getElementById: (id) => {
          if (id === 'house3dViewport') return viewport;
          if (id === 'house3dLabels') return labels;
          return null;
        },
        querySelector: () => null,
        querySelectorAll: () => [],
        createElement: (tag) => new MockElement(tag),
      },
    };
    mockWindow.window = mockWindow;
    mockWindow.globalThis = mockWindow;

    const ctx = vm.createContext(mockWindow);
    const code = fs.readFileSync(process.argv[1], 'utf8');
    vm.runInContext(code, ctx);

    (async () => {
      ctx.window.SmartHome3D.init('house3dViewport', 'house3dLabels');
      await ctx.window.SmartHome3D.loadSceneSpec();

      let t = 100;
      const stepThrottledFrames = (count) => {
        for (let i = 0; i < count; i++) {
          t += 420;
          if (typeof rafCb === 'function') rafCb(t);
        }
      };

      // Warm up past initial 3 frames so automated throttling (400ms) is active
      stepThrottledFrames(4);

      // Desktop 613x300
      ctx.window.SmartHome3D.setCameraView('board');
      stepThrottledFrames(4);
      const desktop = ctx.window.SmartHome3D.getBoardFrameMetrics();
      const desktopLabelsVisible = ctx.window.SmartHome3D.areLabelsVisible();

      // Mobile 322x218 via onResize
      viewport.clientWidth = 322;
      viewport.clientHeight = 218;
      ctx.window.SmartHome3D.onResize();
      stepThrottledFrames(4);
      const mobile = ctx.window.SmartHome3D.getBoardFrameMetrics();
      const mobileLabelsVisible = ctx.window.SmartHome3D.areLabelsVisible();

      // Switch back to desktop & test other presets
      viewport.clientWidth = 613;
      viewport.clientHeight = 300;
      ctx.window.SmartHome3D.onResize();
      const presetGoals = {};
      for (const p of ['overview', 'living', 'bedroom', 'door', 'garden', 'rotate']) {
        ctx.window.SmartHome3D.setCameraView(p);
        presetGoals[p] = ctx.window.SmartHome3D.getBoardFrameMetrics().camGoal;
      }
      ctx.window.SmartHome3D.setCameraView('overview');
      const overviewLabelsVisible = ctx.window.SmartHome3D.areLabelsVisible();

      process.stdout.write(JSON.stringify({
        desktop,
        desktopLabelsVisible,
        mobile,
        mobileLabelsVisible,
        presetGoals,
        overviewLabelsVisible,
      }));
    })().catch((err) => {
      console.error(err);
      process.exit(1);
    });
    """

    proc = subprocess.run(
        ["node", "-e", runner_script, str(HOUSE3D_PATH)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"Node VM runner failed:\nSTDOUT={proc.stdout}\nSTDERR={proc.stderr}"
    out = json.loads(proc.stdout)

    for label in ("desktop", "mobile"):
        m = out[label]
        goal = m["camGoal"]
        state = m["camState"]
        proj = m["projected"]
        assert proj is not None, f"{label}: missing projected PCB metrics"

        # Targets real combined PCB Box3 center [-2.95, 0.4405, 2.475], NOT old SCENE_SPEC -1.85 / r=4.9323
        assert abs(goal["targetX"] - (-2.95)) < 0.01, f"{label}: unexpected targetX={goal['targetX']}"
        assert abs(goal["targetY"] - 0.4405) < 0.02, f"{label}: unexpected targetY={goal['targetY']}"
        assert abs(goal["targetZ"] - 2.475) < 0.01, f"{label}: unexpected targetZ={goal['targetZ']}"
        assert goal["radius"] < 4.2, f"{label}: radius too wide ({goal['radius']}), likely fell back to SCENE_SPEC"

        # Camera converges cleanly even under throttled headless 400ms frames
        assert abs(state["radius"] - goal["radius"]) < 0.05, f"{label}: camera did not converge ({state['radius']} vs {goal['radius']})"
        assert abs(state["targetX"] - goal["targetX"]) < 0.05, f"{label}: targetX did not converge"

        # Projected PCB fills 55-80% canvas width and <=90% height with zero clipping
        assert 0.55 <= proj["widthRatio"] <= 0.80, f"{label}: widthRatio={proj['widthRatio']} out of [0.55, 0.80]"
        assert proj["heightRatio"] <= 0.90, f"{label}: heightRatio={proj['heightRatio']} > 0.90"
        assert proj["minX"] >= -1.0 and proj["maxX"] <= 1.0, f"{label}: horizontal clipping {proj}"
        assert proj["minY"] >= -1.0 and proj["maxY"] <= 1.0, f"{label}: vertical clipping {proj}"

    assert out["desktopLabelsVisible"] is False
    assert out["mobileLabelsVisible"] is False
    assert out["overviewLabelsVisible"] is True

    # Verify other presets still update camGoal properly
    assert abs(out["presetGoals"]["overview"]["radius"] - 14.8) < 0.01
    assert abs(out["presetGoals"]["living"]["targetX"] - (-2.3)) < 0.01
    assert abs(out["presetGoals"]["bedroom"]["targetX"] - 2.8) < 0.01
    assert abs(out["presetGoals"]["door"]["targetZ"] - 3.4) < 0.01
    assert abs(out["presetGoals"]["garden"]["targetZ"] - 4.35) < 0.01
    assert out["presetGoals"]["rotate"]["autoRotate"] is True

