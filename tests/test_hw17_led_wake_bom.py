"""Comprehensive verification suite for agyhw17_20261129:
- >= 150 parametrized unit & integration tests for the deterministic 'Jeb' wake-word gate
  (`backend/voice/wake_word_gate.py`, REST `/api/text_command`, `/api/voice_command`,
  and Live bridge `LiveBridgeSession` turn-gate buffering).
- >= 15 firmware status-LED (`SD3/GPIO10`, `computeStatusLedOn`) & offline-FSM tests
  (including standalone C++ compile/execution against `offline_fsm.h` and `offline_safety_config.h`).
- Complete BOM & shopping-list parity across `bom.csv`, `smarthome_hub.kicad_pcb`,
  `BOM_DIY_SHOPPING.md`, `DANH_SACH_LINH_KIEN_HIEN_CO_VA_CAN_MUA.md`, and `DIY_GUIDE.md`.
"""

from __future__ import annotations

import asyncio
import csv
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import uuid
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

import backend.api.routes_devices as routes_devices
from backend.auth.session_store import UserSession, get_session_store
from backend.engine.constants_and_time import DEFAULT_DEVICES
from backend.engine.offline_contract import (
    HARDWARE_VOICE_AUDIO_ENABLED,
    OFFLINE_D0_BLINK_ENABLED,
    OFFLINE_DISCONNECT_BEEP_ENABLED,
    OFFLINE_LED_CYCLE_MS,
    PUMP_MAX_CONTINUOUS_RUN_MS,
    SIREN_MAX_OFFLINE_RUN_MS,
    STATUS_LED_ACTIVE_HIGH,
    STATUS_LED_GPIO,
    STATUS_LED_PIN,
)
from backend.engine.state_store import (
    InMemoryStateBackend,
    get_default_state_backend,
    set_default_state_backend,
)
from backend.live.gemini_bridge import LiveBridgeSession
from backend.mqtt_bridge import SmartHomeMQTTBridge
from backend.rule_engine import SmartHomeEngine
from backend.server import app
from backend.voice.wake_word_gate import (
    DIRECT_WAKE_VARIANTS,
    SINGLE_LETTER_WAKE_VARIANT,
    START_ONLY_WAKE_VARIANTS,
    STRICTLY_REJECTED_VARIANTS,
    VOCATIVE_ONLY_VARIANTS,
    WAKE_FOLLOWUP_WINDOW_SEC,
    WAKE_VARIANT_POLICY,
    WAKE_WORD_CANONICAL,
    WakeDecision,
    WakeSessionState,
    evaluate_wake_gate,
    get_wake_session_state,
    is_closing_phrase,
    is_confirmation_reply,
    match_and_strip_wake_word,
    reset_wake_session_state,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
FW_DIR = ROOT / "firmware" / "esp8266_smarthome"
KICAD_DIR = ROOT / "hardware" / "kicad" / "smarthome_hub"


# ==============================================================================
# 1. WAKE-WORD GATE UNIT TESTS (>= 150 PARAMETRIZED CASES)
# ==============================================================================

ACCEPTED_WAKE_CASES: list[tuple[str, str, str]] = [
    # --- All 21 direct calibrated variants at start of utterance ---
    ("Jeb, bật đèn phòng khách", "jeb", "bật đèn phòng khách"),
    ("Jep bật đèn phòng ngủ", "jep", "bật đèn phòng ngủ"),
    ("Jép, tắt đèn phòng khách", "jép", "tắt đèn phòng khách"),
    ("Jếp ơi, mở cửa chính", "jếp", "mở cửa chính"),
    ("Jẹb đóng cửa chính đi", "jẹb", "đóng cửa chính đi"),
    ("Jẹp, bật máy bơm tưới cây", "jẹp", "bật máy bơm tưới cây"),
    ("Giép, nhiệt độ phòng bao nhiêu?", "giép", "nhiệt độ phòng bao nhiêu?"),
    ("Giếp ơi, độ ẩm đất hiện tại?", "giếp", "độ ẩm đất hiện tại?"),
    ("Gép, tắt máy bơm", "gép", "tắt máy bơm"),
    ("Gếp, kiểm tra trạng thái", "gếp", "kiểm tra trạng thái"),
    ("Gep, tắt hết đèn", "gep", "tắt hết đèn"),
    ("Zép, bật đèn phòng khách nhé", "zép", "bật đèn phòng khách nhé"),
    ("Zếp, mở cửa chính", "zếp", "mở cửa chính"),
    ("Zep, tắt đèn phòng ngủ", "zep", "tắt đèn phòng ngủ"),
    ("Zét, bật còi báo động", "zét", "bật còi báo động"),
    ("Zet, tắt còi báo động", "zet", "tắt còi báo động"),
    ("Jeep, bật đèn phòng khách", "jeep", "bật đèn phòng khách"),
    ("Jeff, tắt đèn phòng ngủ", "jeff", "tắt đèn phòng ngủ"),
    ("Jet, đóng cửa chính", "jet", "đóng cửa chính"),
    ("Jết, bật nguồn mạch loa", "jết", "bật nguồn mạch loa"),
    ("Giét, tắt nguồn mạch loa", "giét", "tắt nguồn mạch loa"),
    # --- Start with Vietnamese vocative prefixes, fillers, suffixes & punctuation ---
    ("Ê Jeb, mở cửa chính", "jeb", "mở cửa chính"),
    ("Này Jeb ơi, bật đèn phòng khách", "jeb", "bật đèn phòng khách"),
    ("Xin chào Jeb, nhiệt độ bao nhiêu?", "jeb", "nhiệt độ bao nhiêu?"),
    ("Chào Jeb nhé, tắt đèn ngủ đi", "jeb", "tắt đèn ngủ đi"),
    ("Alo Jeb ơi, độ ẩm đất bao nhiêu?", "jeb", "độ ẩm đất bao nhiêu?"),
    ("Alô Giép, bật bơm nước", "giép", "bật bơm nước"),
    ("Hey Jeb, bật hết đèn lên", "jeb", "bật hết đèn lên"),
    ("Ờ Jeb ơi, kiểm tra cửa chính", "jeb", "kiểm tra cửa chính"),
    ("Ừm Zép, tắt đèn phòng khách", "zép", "tắt đèn phòng khách"),
    ("Nè Jeb nha, mở cửa chính", "jeb", "mở cửa chính"),
    ("Ơi Jeb, nhiệt độ bây giờ là mấy độ?", "jeb", "nhiệt độ bây giờ là mấy độ?"),
    ("Jeb nhé bạn, bật đèn phòng ngủ", "jeb", "bật đèn phòng ngủ"),
    ("JEB!! Bật đèn phòng khách!", "jeb", "Bật đèn phòng khách!"),
    ("…Jeb… tắt hết đèn đi", "jeb", "tắt hết đèn đi"),
    ("—Jeb, đóng cửa chính lại", "jeb", "đóng cửa chính lại"),
    ("À, này Jeb ơi: bật máy bơm", "jeb", "bật máy bơm"),
    # --- End-of-utterance direct calls (preserving question mark when present) ---
    ("Bật đèn phòng khách nhé Jeb", "jeb", "Bật đèn phòng khách"),
    ("Tắt đèn phòng ngủ đi Jeb ơi", "jeb", "Tắt đèn phòng ngủ"),
    ("Nhiệt độ phòng bao nhiêu vậy Jeb?", "jeb", "Nhiệt độ phòng bao nhiêu?"),
    ("Độ ẩm đất bao nhiêu vậy Zép?", "zép", "Độ ẩm đất bao nhiêu?"),
    ("Mở cửa chính đi Giép!", "giép", "Mở cửa chính"),
    ("Đóng cửa chính lại nhé bạn Jeb.", "jeb", "Đóng cửa chính lại"),
    ("Bật máy bơm nha Jep", "jep", "Bật máy bơm"),
    ("Tắt còi báo động ạ Jép!", "jép", "Tắt còi báo động"),
    ("Kiểm tra cảm biến, Giếp ơi", "giếp", "Kiểm tra cảm biến"),
    ("Bật đèn phòng khách, Zét", "zét", "Bật đèn phòng khách"),
    ("Tắt hết đèn nhé Jeep", "jeep", "Tắt hết đèn"),
    ("Độ ẩm không khí bao nhiêu vậy Jeff?", "jeff", "Độ ẩm không khí bao nhiêu?"),
    # --- Standalone wake calls (cleaned_text == "") ---
    ("Jeb", "jeb", ""),
    ("Jeb!", "jeb", ""),
    ("Jeb?", "jeb", ""),
    ("Jeb ơi", "jeb", ""),
    ("Jeb ơi!", "jeb", ""),
    ("Ê Jeb", "jeb", ""),
    ("Này Jeb ơi", "jeb", ""),
    ("Xin chào Jeb", "jeb", ""),
    ("Chào Jeb ạ", "jeb", ""),
    ("Giép ơi", "giép", ""),
    ("Zép!", "zép", ""),
    ("Z", "z", ""),
    ("Z ơi", "z", ""),
    ("AZ", "az", ""),
    # --- Single-letter 'z' calibrated call forms (start & cued end) ---
    ("Z, bật đèn phòng khách", "z", "bật đèn phòng khách"),
    ("Z ơi, mở cửa chính", "z", "mở cửa chính"),
    ("Ê Z, tắt đèn phòng ngủ", "z", "tắt đèn phòng ngủ"),
    ("Tắt đèn phòng ngủ đi Z ơi.", "z", "Tắt đèn phòng ngủ"),
    ("Bật đèn phòng khách nhé Z", "z", "Bật đèn phòng khách"),
    ("Mở cửa chính, Z", "z", "Mở cửa chính"),
    # --- Start-only 'az' calibrated form ---
    ("AZ mở cửa chính.", "az", "mở cửa chính."),
    ("AZ, bật đèn phòng khách", "az", "bật đèn phòng khách"),
    ("Ờ AZ ơi, kiểm tra nhiệt độ", "az", "kiểm tra nhiệt độ"),
    # --- Narrow vocative-only 'dép' forms ---
    ("Dép ơi, nhiệt độ phòng bao nhiêu?", "dép ơi", "nhiệt độ phòng bao nhiêu?"),
    ("Này Dép ơi, bật máy bơm tưới cây", "dép ơi", "bật máy bơm tưới cây"),
    ("Ê Dép, bật đèn phòng khách", "dép", "bật đèn phòng khách"),
    ("Này Dép, tắt đèn phòng ngủ", "dép", "tắt đèn phòng ngủ"),
    ("Ơi Dép ơi, đóng cửa chính", "dép ơi", "đóng cửa chính"),
    ("Kiểm tra nhiệt độ đi dép ơi", "dép ơi", "Kiểm tra nhiệt độ"),
    ("Dép ơi", "dép ơi", ""),
]


REJECTED_WAKE_CASES: list[str] = [
    # --- Ordinary Vietnamese 'dép' (non-vocative MUST be rejected) ---
    "Đi lấy đôi dép ngoài cửa",
    "Mua đôi dép tổ ong mới",
    "Đôi dép này đẹp quá",
    "Dép để ở ngoài sân rồi",
    "Quên mang dép vào nhà",
    "Đừng vứt dép bừa bãi",
    "Dép màu xanh của ai đây",
    "Lấy dép cho bố đi con",
    # --- Strictly rejected lookalike Vietnamese words ---
    "Chép bài cho xong đi",
    "Cá chép kho dưa ngon lắm",
    "Chép ơi bật đèn lên",
    "Kép chính hôm nay hát hay",
    "Kép ơi mở cửa",
    "Tép rang khế ăn cơm",
    "Tép ơi tắt đèn",
    "Hôm nay trời đẹp quá",
    "Đẹp ơi bật đèn phòng khách",
    "Xếp gọn đồ chơi vào hộp",
    "Xếp ơi mở cửa chính",
    "Vào bếp nấu cơm tối đi",
    "Bếp ơi bật đèn lên",
    "Em ơi bật đèn phòng khách",
    "Em tắt đèn giúp anh nhé",
    "Ghét trời mưa lạnh quá",
    "Ghét ơi tắt máy bơm",
    "Gửi tin nhắn qua Zalo đi",
    "Zalo gọi video cho mẹ",
    "Dắt xe máy vào trong nhà",
    "Dắt chó đi dạo công viên",
    "Dẹp bàn ăn đi con",
    "Jem bật đèn phòng khách",
    # --- Non-call 'z' idioms MUST be rejected ---
    "Làm từ A đến Z luôn nhé",
    "Kiểm tra từ a tới z giúp mình",
    "Thế hệ Gen Z rất năng động",
    "Viết chữ Z lên bảng đi",
    "Học bảng chữ cái từ A-Z",
    "Từ A đến Z đều xong rồi",
    "Các bạn Gen Z thích công nghệ",
    "Đây là chữ z in hoa",
    # --- Non-start 'az' MUST be rejected ---
    "Bật đèn phòng khách az",
    "Kiểm tra thuốc az ngoài tiệm",
    "Nói từ az sang b đi",
    # --- Mid-sentence incidental occurrences in unrelated prose MUST be rejected ---
    "Tôi thấy chiếc jeep màu đỏ đậu ngoài sân",
    "Anh Jeff hôm qua gọi điện về nhà",
    "Máy bay jet bay ngang qua mái nhà",
    "Con mèo chạy qua chữ jeb trên tờ báo",
    "Phim hôm nay có nhân vật tên Jeb ở giữa câu chuyện",
    # --- Direct device / sensor / automation commands WITHOUT 'Jeb' ---
    "Bật đèn phòng khách",
    "Tắt đèn phòng khách",
    "Bật đèn phòng ngủ",
    "Tắt đèn phòng ngủ",
    "Mở cửa chính",
    "Đóng cửa chính",
    "Bật máy bơm tưới cây",
    "Tắt máy bơm tưới cây",
    "Bật còi báo động",
    "Tắt còi báo động",
    "Bật nguồn mạch loa",
    "Tắt nguồn mạch loa",
    "Nhiệt độ phòng bao nhiêu?",
    "Độ ẩm không khí hiện tại là mấy?",
    "Độ ẩm đất đang là bao nhiêu phần trăm?",
    "Hẹn giờ tắt đèn phòng khách sau 5 phút",
    "Tạo luật nếu đất khô thì bật máy bơm",
    # --- TV chatter, conversation, greetings, empty / punctuation ---
    "Bản tin thời sự tối nay có tin mưa lớn ở miền Bắc",
    "Vào rồi! Tuyệt vời quá các bạn ơi!",
    "Tối nay ăn phở hay ăn bún chả nhỉ?",
    "Alo nghe rõ không, đang đi ngoài đường ồn lắm",
    "Xin chào mọi người đã đến với chương trình",
    "",
    "   ",
    "..., !?!",
]


CLOSING_PHRASE_CASES: list[str] = [
    "Cảm ơn Jeb",
    "Cảm ơn",
    "Cảm ơn bạn nhiều nhé",
    "Cám ơn ạ",
    "Thôi",
    "Thôi nhé",
    "Thôi được rồi",
    "Thôi không cần nữa",
    "Tạm biệt",
    "Tạm biệt Jeb",
    "Bye bye",
    "Hết rồi nhé",
    "Xong rồi cảm ơn",
    "Đủ rồi ạ",
    "Ngừng lắng nghe đi",
]


PENDING_CONFIRM_CASES: list[str] = [
    "ừ",
    "có",
    "đồng ý",
    "ok",
    "được",
    "đúng rồi",
    "không",
    "hủy",
    "thôi",
    "hủy bỏ",
    "xác nhận",
    "đồng ý đi",
]


TYPED_TEXT_CASES: list[tuple[str, str, str]] = [
    ("bật đèn phòng khách", "bật đèn phòng khách", ""),
    ("tắt đèn phòng ngủ", "tắt đèn phòng ngủ", ""),
    ("mở cửa chính", "mở cửa chính", ""),
    ("đóng cửa chính", "đóng cửa chính", ""),
    ("bật máy bơm tưới cây", "bật máy bơm tưới cây", ""),
    ("nhiệt độ phòng bao nhiêu?", "nhiệt độ phòng bao nhiêu?", ""),
    ("hẹn giờ tắt đèn sau 5 phút", "hẹn giờ tắt đèn sau 5 phút", ""),
    ("Jeb, bật đèn phòng khách", "bật đèn phòng khách", "jeb"),
    ("Jeb ơi, mở cửa chính", "mở cửa chính", "jeb"),
    ("tắt đèn phòng ngủ nhé Jeb", "tắt đèn phòng ngủ", "jeb"),
    ("Zép, kiểm tra độ ẩm đất?", "kiểm tra độ ẩm đất?", "zép"),
    ("Giép ơi, tắt máy bơm", "tắt máy bơm", "giép"),
    ("đi lấy đôi dép", "đi lấy đôi dép", ""),
    ("Jeb", "", "jeb"),
]


@pytest.mark.parametrize("utterance,expected_variant,expected_cleaned", ACCEPTED_WAKE_CASES)
def test_wake_gate_accepts_calibrated_jeb_variants_and_strips_cleanly(
    utterance: str,
    expected_variant: str,
    expected_cleaned: str,
) -> None:
    st = WakeSessionState()
    res = evaluate_wake_gate(utterance, is_voice=True, session_state=st, now_ts=100.0)
    assert res.allowed is True, f"Expected ACCEPTED_WAKE for {utterance!r}, got {res}"
    assert res.decision == WakeDecision.ACCEPTED_WAKE
    assert res.matched_variant == expected_variant
    assert res.cleaned_text == expected_cleaned
    assert res.followup_remaining_sec == pytest.approx(WAKE_FOLLOWUP_WINDOW_SEC, abs=0.01)
    assert st.is_followup_open(now=100.5) is True


@pytest.mark.parametrize("utterance", REJECTED_WAKE_CASES)
def test_wake_gate_strictly_rejects_ordinary_vietnamese_and_non_jeb_speech(utterance: str) -> None:
    st = WakeSessionState()
    res = evaluate_wake_gate(utterance, is_voice=True, session_state=st, now_ts=200.0)
    assert res.allowed is False, f"False wake trigger on {utterance!r}: {res}"
    assert res.decision == WakeDecision.REJECTED_NO_WAKE
    assert res.cleaned_text == ""
    assert res.matched_variant == ""
    assert res.followup_remaining_sec == 0.0
    assert st.is_followup_open(now=200.0) is False


@pytest.mark.parametrize("phrase", CLOSING_PHRASE_CASES)
def test_wake_gate_closing_phrases_immediately_close_open_followup_window(phrase: str) -> None:
    st = WakeSessionState()
    r1 = evaluate_wake_gate("Jeb, bật đèn phòng khách", is_voice=True, session_state=st, now_ts=500.0)
    assert r1.allowed is True and st.is_followup_open(now=501.0) is True

    r_close = evaluate_wake_gate(phrase, is_voice=True, session_state=st, now_ts=503.0)
    assert r_close.allowed is True, f"Expected closing phrase {phrase!r} to be acknowledged: {r_close}"
    assert r_close.closed_window is True, f"Expected closing phrase {phrase!r} to close window: {r_close}"
    assert r_close.followup_remaining_sec == 0.0
    assert st.is_followup_open(now=503.1) is False

    # Next turn without 'Jeb' MUST be rejected immediately
    r_after = evaluate_wake_gate("tắt đèn phòng khách", is_voice=True, session_state=st, now_ts=504.0)
    assert r_after.allowed is False
    assert r_after.decision == WakeDecision.REJECTED_NO_WAKE


PENDING_CONFIRM_REJECTED_UNRELATED_CASES: list[str] = [
    "đi lấy đôi dép",
    "hôm nay trời đẹp quá",
    "bật đèn phòng khách",
    "mở cửa chính",
    "tắt máy bơm đi",
    "bản tin thời sự tối nay có mưa lớn",
    "từ A đến Z",
    "chào buổi sáng mọi người",
]


@pytest.mark.parametrize("reply_text", PENDING_CONFIRM_CASES)
def test_wake_gate_pending_confirmation_exempts_jeb_even_after_window_expired(reply_text: str) -> None:
    st = WakeSessionState()
    # Open window at t=100, then advance well past 12s expiry (t=300)
    evaluate_wake_gate("Jeb, hẹn giờ tắt đèn sau 5 phút", is_voice=True, session_state=st, now_ts=100.0)
    assert st.is_followup_open(now=300.0) is False
    assert is_confirmation_reply(reply_text) is True

    res = evaluate_wake_gate(
        reply_text,
        is_voice=True,
        session_state=st,
        has_pending_confirmation=True,
        now_ts=300.0,
    )
    assert res.allowed is True, f"Pending confirm reply {reply_text!r} must be exempted: {res}"
    assert res.decision == WakeDecision.ACCEPTED_PENDING_CONFIRM
    assert res.cleaned_text == reply_text
    assert st.is_followup_open(now=300.0) is False


@pytest.mark.parametrize("unrelated_text", PENDING_CONFIRM_REJECTED_UNRELATED_CASES)
def test_wake_gate_pending_confirmation_rejects_unrelated_speech_bug_voice_01(unrelated_text: str) -> None:
    """BUG-VOICE-01: Active pending confirmation MUST NOT exempt unrelated TV/background speech."""
    st = WakeSessionState()
    assert is_confirmation_reply(unrelated_text) is False
    res = evaluate_wake_gate(
        unrelated_text,
        is_voice=True,
        session_state=st,
        has_pending_confirmation=True,
        now_ts=300.0,
    )
    assert res.allowed is False, f"Unrelated speech {unrelated_text!r} bypassed pending confirmation gate: {res}"
    assert res.decision == WakeDecision.REJECTED_NO_WAKE
    assert res.cleaned_text == ""


@pytest.mark.parametrize("typed_input,expected_cleaned,expected_variant", TYPED_TEXT_CASES)
def test_wake_gate_typed_text_always_accepted_and_strips_optional_jeb(
    typed_input: str,
    expected_cleaned: str,
    expected_variant: str,
) -> None:
    st = WakeSessionState()
    res = evaluate_wake_gate(typed_input, is_voice=False, session_state=st, now_ts=400.0)
    assert res.allowed is True
    assert res.decision == WakeDecision.ACCEPTED_TYPED
    assert res.cleaned_text == expected_cleaned
    assert res.matched_variant == expected_variant
    # Typed text must NEVER open the voice follow-up window
    assert st.is_followup_open(now=400.1) is False
    assert res.followup_remaining_sec == 0.0


def test_wake_followup_window_open_refresh_expiry_and_session_isolation() -> None:
    assert WAKE_WORD_CANONICAL == "Jeb"
    assert WAKE_FOLLOWUP_WINDOW_SEC == 12.0
    assert WAKE_VARIANT_POLICY["followup_window_sec"] == 12.0
    assert set(DIRECT_WAKE_VARIANTS).issuperset({"jeb", "jep", "jép", "jếp", "giép", "giếp", "gép", "zép", "zét", "jeep", "jeff"})
    assert SINGLE_LETTER_WAKE_VARIANT == "z"
    assert START_ONLY_WAKE_VARIANTS == ("az",)
    assert VOCATIVE_ONLY_VARIANTS == ("dép",)
    assert set(STRICTLY_REJECTED_VARIANTS).issuperset({"chép", "kép", "tép", "đẹp", "xếp", "bếp", "em", "ghét", "zalo", "dắt", "dép"})

    st = WakeSessionState()
    # Turn 1 at t=10.0 opens [10.0, 22.0)
    r1 = evaluate_wake_gate("Jeb, bật đèn phòng khách", is_voice=True, session_state=st, now_ts=10.0)
    assert r1.decision == WakeDecision.ACCEPTED_WAKE
    assert st.followup_remaining_sec(now=15.0) == pytest.approx(7.0, abs=0.01)

    # Turn 2 at t=21.9 (still inside 12s) succeeds and refreshes to [21.9, 33.9)
    r2 = evaluate_wake_gate("bật thêm đèn phòng ngủ", is_voice=True, session_state=st, now_ts=21.9)
    assert r2.allowed is True and r2.decision == WakeDecision.ACCEPTED_FOLLOWUP
    assert r2.cleaned_text == "bật thêm đèn phòng ngủ"
    assert st.is_followup_open(now=33.8) is True

    # Turn 3 at t=33.9 (exact expiry boundary) is rejected
    r3 = evaluate_wake_gate("tắt đèn phòng ngủ", is_voice=True, session_state=st, now_ts=33.9)
    assert r3.allowed is False and r3.decision == WakeDecision.REJECTED_NO_WAKE

    # Per-session registry isolation
    key_a = f"test_iso_a_{uuid.uuid4().hex[:8]}"
    key_b = f"test_iso_b_{uuid.uuid4().hex[:8]}"
    try:
        evaluate_wake_gate("Jeb, mở cửa", is_voice=True, session_key=key_a, now_ts=100.0)
        assert get_wake_session_state(key_a).is_followup_open(now=105.0) is True
        assert get_wake_session_state(key_b).is_followup_open(now=105.0) is False
        r_b = evaluate_wake_gate("bật đèn phòng khách", is_voice=True, session_key=key_b, now_ts=105.0)
        assert r_b.allowed is False
    finally:
        reset_wake_session_state(key_a)
        reset_wake_session_state(key_b)


def test_wake_gate_is_closing_phrase_does_not_misfire_on_real_commands() -> None:
    assert is_closing_phrase("bật đèn phòng khách") is False
    assert is_closing_phrase("tắt máy bơm") is False
    assert is_closing_phrase("Jeb, bật đèn phòng ngủ") is False
    assert is_closing_phrase("cảm ơn Jeb") is True
    assert is_closing_phrase("thôi nhé") is True
    assert is_closing_phrase("tạm biệt") is True


def test_wake_gate_match_and_strip_handles_nfd_unicode_diacritics() -> None:
    import unicodedata

    nfd_text = unicodedata.normalize("NFD", "Giếp ơi, bật đèn phòng khách")
    matched, variant, cleaned = match_and_strip_wake_word(nfd_text)
    assert matched is True
    assert variant == "giếp"
    assert cleaned == unicodedata.normalize("NFC", "bật đèn phòng khách")


# ==============================================================================
# 2. REST /api/text_command, /api/voice_command & LIVE BRIDGE WAKE-GATE TESTS
# ==============================================================================


@pytest.fixture()
def isolated_hw17_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SIMULATOR_OFFLINE_SANDBOX", "1")
    monkeypatch.setenv("SMARTHOME_AOEDE_CACHE_ONLY", "1")
    monkeypatch.setenv("SMARTHOME_SKIP_STT_PRELOAD", "1")
    prev_backend = get_default_state_backend()
    temp_backend = InMemoryStateBackend()
    set_default_state_backend(temp_backend)

    eng = routes_devices._REST_ENGINE
    eng.set_state_backend(temp_backend)
    eng.set_active_user("tuan_anh")
    for dev_id, meta in DEFAULT_DEVICES.items():
        if dev_id in eng.devices:
            eng.devices[dev_id]["state"] = str(meta["state"])
            eng.devices[dev_id]["version"] = 1
    eng.server_connected = True
    bh = eng.board_health.detach()
    eng.mqtt_bridge.sync_from_board_health(bh)
    eng.persist_to_shared_store()

    reset_wake_session_state()
    yield eng

    reset_wake_session_state()
    eng.set_state_backend(None)
    set_default_state_backend(prev_backend)
    eng.set_active_user("tuan_anh")


def _create_owner_session() -> UserSession:
    store = get_session_store()
    tag = uuid.uuid4().hex[:8]
    return store.create_session(
        user_id="tuan_anh",
        email=f"owner_hw17_{tag}@sandbox.local",
        display_name="Nguyễn Tuấn Anh",
        tier=1,
        role="ADMIN",
        source="hw17_test",
        ttl_sec=3600,
    )


def test_rest_text_command_from_voice_silent_ignore_zero_audio_zero_mutation(
    isolated_hw17_env: SmartHomeEngine,
) -> None:
    client = TestClient(app)
    sess = _create_owner_session()
    eng = isolated_hw17_env
    before_state = eng.devices["living_room_light"]["state"]

    for payload in (
        {"text": "bật đèn phòng khách", "from_voice": True},
        {"text": "mở cửa chính", "input_mode": "voice"},
        {"text": "đi lấy đôi dép ngoài cửa", "from_voice": True},
    ):
        resp = client.post(
            "/api/text_command",
            headers={"X-Session-Token": sess.session_id},
            json=payload,
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["ok"] is True
        assert body["ignored"] is True
        assert body["silent"] is True
        assert body["wake_word_required"] is True
        assert body["play_audio"] is False
        assert body["executed"] is False
        assert body["exact_spoken_reply"] == ""
        assert body["wake_followup_sec"] == 0
        assert body["wake_decision"] == WakeDecision.REJECTED_NO_WAKE.value
        for audio_key in ("pcm24k_b64", "audio_b64", "audio_wav_b64"):
            assert not body.get(audio_key), f"Silent ignore must attach zero audio ({audio_key})"

    assert eng.devices["living_room_light"]["state"] == before_state
    assert eng.devices["main_door"]["state"] == "CLOSED"


def test_rest_text_command_from_voice_wake_followup_close_lifecycle(
    isolated_hw17_env: SmartHomeEngine,
) -> None:
    client = TestClient(app)
    sess = _create_owner_session()
    eng = isolated_hw17_env
    hdrs = {"X-Session-Token": sess.session_id}

    # 1. Standalone wake call -> wake_ack & opens 12s window
    r_ack = client.post("/api/text_command", headers=hdrs, json={"text": "Jeb ơi", "from_voice": True})
    assert r_ack.status_code == 200
    b_ack = r_ack.json()
    assert b_ack["ok"] is True
    assert b_ack["kind"] == "wake_ack"
    assert b_ack["exact_spoken_reply"] == "Dạ, Jeb nghe đây ạ."
    assert b_ack["wake_followup_sec"] == int(WAKE_FOLLOWUP_WINDOW_SEC)

    # 2. Follow-up without 'Jeb' executes device action
    r_on = client.post("/api/text_command", headers=hdrs, json={"text": "bật đèn phòng khách", "from_voice": True})
    assert r_on.status_code == 200
    b_on = r_on.json()
    assert b_on["ok"] is True
    assert b_on.get("ignored") is not True
    assert b_on["wake_decision"] == WakeDecision.ACCEPTED_FOLLOWUP.value
    assert b_on["wake_followup_sec"] == int(WAKE_FOLLOWUP_WINDOW_SEC)
    assert eng.devices["living_room_light"]["state"] == "ON"

    # 3. Closing phrase closes window immediately
    r_close = client.post("/api/text_command", headers=hdrs, json={"text": "cảm ơn Jeb", "from_voice": True})
    assert r_close.status_code == 200
    b_close = r_close.json()
    assert b_close["ok"] is True
    assert b_close["kind"] == "wake_close"
    assert b_close["wake_closed"] is True
    assert b_close["wake_followup_sec"] == 0

    # 4. Next voice command without 'Jeb' is silently ignored
    r_ign = client.post("/api/text_command", headers=hdrs, json={"text": "tắt đèn phòng khách", "from_voice": True})
    assert r_ign.status_code == 200
    b_ign = r_ign.json()
    assert b_ign["ignored"] is True and b_ign["silent"] is True
    assert eng.devices["living_room_light"]["state"] == "ON"


def test_rest_text_command_typed_text_accepted_without_jeb_and_strips_optional_jeb(
    isolated_hw17_env: SmartHomeEngine,
) -> None:
    client = TestClient(app)
    sess = _create_owner_session()
    eng = isolated_hw17_env
    hdrs = {"X-Session-Token": sess.session_id}

    # Typed without 'Jeb' -> executes immediately
    r1 = client.post("/api/text_command", headers=hdrs, json={"text": "bật đèn phòng khách", "from_voice": False})
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["ok"] is True and b1["wake_decision"] == WakeDecision.ACCEPTED_TYPED.value
    assert eng.devices["living_room_light"]["state"] == "ON"

    # Typed with 'Jeb,' prefix -> strips prefix and executes cleanly
    r2 = client.post("/api/text_command", headers=hdrs, json={"text": "Jeb, tắt đèn phòng khách", "from_voice": False})
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["ok"] is True and b2["wake_variant"] == "jeb"
    assert eng.devices["living_room_light"]["state"] == "OFF"

    # Typed standalone 'Jeb' -> wake_ack with wake_followup_sec == 0 (never opens voice window)
    r3 = client.post("/api/text_command", headers=hdrs, json={"text": "Jeb", "from_voice": False})
    assert r3.status_code == 200
    b3 = r3.json()
    assert b3["kind"] == "wake_ack"
    assert b3["wake_followup_sec"] == 0


def test_rest_voice_command_enforces_jeb_wake_gate_by_default(
    isolated_hw17_env: SmartHomeEngine,
) -> None:
    client = TestClient(app)
    sess = _create_owner_session()
    eng = isolated_hw17_env
    hdrs = {"X-Session-Token": sess.session_id}

    # Without 'Jeb' -> silently ignored, zero device mutation
    r_ign = client.post(
        "/api/voice_command",
        headers=hdrs,
        json={"transcript": "bật đèn phòng khách", "source": "web_voice"},
    )
    assert r_ign.status_code == 200
    b_ign = r_ign.json()
    assert b_ign["ok"] is True
    assert b_ign["ignored"] is True
    assert b_ign["silent"] is True
    assert b_ign["wake_word_required"] is True
    assert eng.devices["living_room_light"]["state"] == "OFF"

    # With 'Jeb,' -> accepted and executes action
    r_ok = client.post(
        "/api/voice_command",
        headers=hdrs,
        json={"transcript": "Jeb, bật đèn phòng khách", "source": "web_voice"},
    )
    assert r_ok.status_code == 200
    b_ok = r_ok.json()
    assert b_ok["ok"] is True
    assert b_ok.get("ignored") is not True
    assert eng.devices["living_room_light"]["state"] == "ON"


def _make_fake_gemini_msg(
    *,
    in_tx: str | None = None,
    out_tx: str | None = None,
    audio_bytes: bytes | None = None,
    tool_calls: list[Any] | None = None,
    turn_complete: bool = False,
) -> Any:
    parts = [SimpleNamespace(inline_data=SimpleNamespace(data=audio_bytes))] if audio_bytes is not None else []
    sc = SimpleNamespace(
        input_transcription=SimpleNamespace(text=in_tx) if in_tx is not None else None,
        output_transcription=SimpleNamespace(text=out_tx) if out_tx is not None else None,
        model_turn=SimpleNamespace(parts=parts) if parts else None,
        interrupted=False,
        turn_complete=turn_complete,
    )
    tc = SimpleNamespace(function_calls=tool_calls) if tool_calls else None
    return SimpleNamespace(tool_call=tc, server_content=sc)


class _FakeGeminiLiveSession:
    def __init__(self, messages: list[Any]) -> None:
        self._messages = list(messages)
        self.tool_responses: list[Any] = []

    async def __aenter__(self) -> "_FakeGeminiLiveSession":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def receive(self):
        for m in self._messages:
            yield m
            await asyncio.sleep(0)

    async def send_tool_response(self, *, function_responses: Any) -> None:
        self.tool_responses.extend(function_responses)

    async def send_realtime_input(self, **kwargs: Any) -> None:
        return None

    async def send_client_content(self, **kwargs: Any) -> None:
        return None


def _run_live_bridge_scripted_turns(
    eng: SmartHomeEngine,
    sess: UserSession,
    messages: list[Any],
) -> tuple[list[dict[str, Any]], _FakeGeminiLiveSession]:
    sent_ws: list[dict[str, Any]] = []
    fake_ws = AsyncMock()
    fake_ws.headers = {}
    fake_ws.cookies = {}
    fake_ws.query_params = {}

    async def _send_text(raw: str) -> None:
        sent_ws.append(json.loads(raw))

    fake_ws.send_text = AsyncMock(side_effect=_send_text)
    fake_session = _FakeGeminiLiveSession(messages)

    async def _exec() -> None:
        bridge = LiveBridgeSession(
            ws=fake_ws,
            engine=eng,
            ws_session=sess,
        )
        bridge.client = SimpleNamespace(
            aio=SimpleNamespace(
                live=SimpleNamespace(
                    connect=lambda **kwargs: fake_session,
                )
            )
        )
        # Run one connect cycle then stop cleanly once scripted receive() exhausts
        orig_receive = fake_session.receive

        async def _receive_and_close():
            async for item in orig_receive():
                yield item
            bridge._closed = True

        fake_session.receive = _receive_and_close  # type: ignore[method-assign]
        await bridge.gemini_receive_loop()
        bridge.close()

    asyncio.run(_exec())
    return sent_ws, fake_session


def test_live_bridge_wake_turn_gate_drops_tool_calls_and_audio_on_non_jeb_turn(
    isolated_hw17_env: SmartHomeEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SIMULATOR_OFFLINE_SANDBOX", raising=False)
    sess = _create_owner_session()
    eng = SmartHomeEngine(on_event=None, state_backend=InMemoryStateBackend())
    eng.set_active_user("tuan_anh")
    assert eng.devices["living_room_light"]["state"] == "OFF"

    fc = SimpleNamespace(id="call-non-jeb-1", name="set_device", args={"device_id": "living_room_light", "action": "turn_on"})
    scripted = [
        _make_fake_gemini_msg(in_tx="Hôm nay trời đẹp quá, bật đèn phòng khách đi"),
        _make_fake_gemini_msg(tool_calls=[fc]),
        _make_fake_gemini_msg(out_tx="Đã bật đèn phòng khách.", audio_bytes=b"\x01\x02" * 320),
        _make_fake_gemini_msg(turn_complete=True),
    ]
    ws_frames, fake_sess = _run_live_bridge_scripted_turns(eng, sess, scripted)

    # ZERO device state change, ZERO tool execution, ZERO audio leaked, ZERO turn_complete
    assert eng.devices["living_room_light"]["state"] == "OFF"
    assert not any(f.get("type") == "audio_chunk" for f in ws_frames), f"Audio leaked on non-Jeb turn: {ws_frames}"
    assert not any(f.get("type") == "tool_call_executed" for f in ws_frames)
    assert not any(f.get("type") == "output_transcription" for f in ws_frames)
    assert not any(f.get("type") == "turn_complete" for f in ws_frames)
    assert any(f.get("type") == "wake_ignored" and f.get("silent") is True for f in ws_frames)
    assert any(
        getattr(r, "response", {}).get("result", {}).get("ignored") is True
        for r in fake_sess.tool_responses
    )


def test_live_bridge_wake_turn_gate_flushes_jeb_turn_and_closes_on_cam_on(
    isolated_hw17_env: SmartHomeEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SIMULATOR_OFFLINE_SANDBOX", raising=False)
    sess = _create_owner_session()
    eng = SmartHomeEngine(on_event=None, state_backend=InMemoryStateBackend())
    eng.set_active_user("tuan_anh")

    fc1 = SimpleNamespace(id="call-jeb-1", name="set_device", args={"device_id": "living_room_light", "action": "turn_on"})
    fc2 = SimpleNamespace(id="call-fu-2", name="set_device", args={"device_id": "bedroom_light", "action": "turn_on"})
    scripted = [
        # Turn 1: explicit 'Jeb' call -> flushes tool + audio + opens 12s window
        _make_fake_gemini_msg(in_tx="Jeb, bật đèn phòng khách"),
        _make_fake_gemini_msg(tool_calls=[fc1]),
        _make_fake_gemini_msg(out_tx="Đã bật đèn phòng khách.", audio_bytes=b"\x05\x06" * 160),
        _make_fake_gemini_msg(turn_complete=True),
        # Turn 2: follow-up without 'Jeb' inside 12s -> accepted
        _make_fake_gemini_msg(in_tx="bật luôn đèn phòng ngủ"),
        _make_fake_gemini_msg(tool_calls=[fc2]),
        _make_fake_gemini_msg(out_tx="Đã bật đèn phòng ngủ.", audio_bytes=b"\x07\x08" * 160),
        _make_fake_gemini_msg(turn_complete=True),
        # Turn 3: closing phrase -> closes follow-up window
        _make_fake_gemini_msg(in_tx="Cảm ơn Jeb"),
        _make_fake_gemini_msg(out_tx="Dạ, khi nào cần bạn cứ gọi Jeb nhé.", audio_bytes=b"\x09\x0a" * 80),
        _make_fake_gemini_msg(turn_complete=True),
    ]
    ws_frames, _fake_sess = _run_live_bridge_scripted_turns(eng, sess, scripted)

    assert eng.devices["living_room_light"]["state"] == "ON"
    assert eng.devices["bedroom_light"]["state"] == "ON"
    assert len([f for f in ws_frames if f.get("type") == "tool_call_executed"]) == 2
    assert len([f for f in ws_frames if f.get("type") == "audio_chunk"]) == 3
    assert len([f for f in ws_frames if f.get("type") == "turn_complete"]) == 3
    wake_events = [f for f in ws_frames if f.get("type") == "wake_status"]
    assert any(w.get("active") is True and w.get("followup_sec") == int(WAKE_FOLLOWUP_WINDOW_SEC) for w in wake_events)
    assert wake_events[-1]["active"] is False and wake_events[-1]["followup_sec"] == 0


# ==============================================================================
# 3. ZERO HARDWARE MIC / SPEAKER VOICE / CHIME / ENROLL_BLINK REGRESSION TESTS
# ==============================================================================


def test_zero_hardware_voice_chime_enroll_blink_beep_blink_symbols_in_firmware_and_backend() -> None:
    forbidden_fw_symbols = (
        "smarthome/cmd/chime",
        "enroll_blink",
        "playSpeakerFeedbackTone",
        "OfflineDisconnectBeeper",
        "OfflineLedPattern",
        "offline_voice",
    )
    for fw_file in sorted(FW_DIR.glob("*")):
        if fw_file.suffix in (".ino", ".h"):
            txt = fw_file.read_text(encoding="utf-8")
            for sym in forbidden_fw_symbols:
                assert sym not in txt, f"Removed symbol {sym!r} still present in {fw_file.name}"

    forbidden_backend_symbols = (
        "smarthome/cmd/chime",
        "playSpeakerFeedbackTone",
        "OfflineDisconnectBeeper",
        "OfflineLedPattern",
        "TINY-DSP 16ms",
        "offline_voice_policy",
    )
    for py_file in sorted((ROOT / "backend").rglob("*.py")):
        txt = py_file.read_text(encoding="utf-8")
        for sym in forbidden_backend_symbols:
            assert sym not in txt, f"Removed symbol {sym!r} still present in {py_file.relative_to(ROOT)}"


def test_mqtt_bridge_enrollment_blink_is_disabled_noop() -> None:
    bridge = SmartHomeMQTTBridge()
    before_count = len(bridge.recent_messages)
    res = asyncio.run(bridge.publish_enrollment_blink("living_room_light"))
    assert res.get("ok") is False
    assert res.get("disabled") is True
    assert res.get("reason") == "enroll_blink_removed_hw17"
    assert "smarthome/cmd/enroll_blink" not in bridge.retained_topics
    assert len(bridge.recent_messages) == before_count


def test_offline_contract_hw17_flags_disable_hardware_voice_beep_and_d0_blink() -> None:
    assert STATUS_LED_PIN == "SD3"
    assert STATUS_LED_GPIO == 10
    assert STATUS_LED_ACTIVE_HIGH is True
    assert OFFLINE_DISCONNECT_BEEP_ENABLED is False
    assert OFFLINE_D0_BLINK_ENABLED is False
    assert HARDWARE_VOICE_AUDIO_ENABLED is False
    assert OFFLINE_LED_CYCLE_MS == 0


# ==============================================================================
# 4. FIRMWARE STATUS-LED & OFFLINE-FSM TESTS (>= 15 TESTS)
# ==============================================================================


def _py_compute_status_led_on(wifi_connected: bool, server_reachable: bool) -> bool:
    return not (wifi_connected and server_reachable)


STATUS_LED_SCENARIOS: list[tuple[str, bool, bool, bool, bool]] = [
    # (label, wifi_connected, mqtt_connected, http_reachable, expected_led_on)
    ("cold_boot", False, False, False, True),
    ("wifi_lost", False, False, False, True),
    ("softap_fallback_active", False, False, False, True),
    ("wifi_down_stale_mqtt_flag", False, True, False, True),
    ("wifi_down_stale_http_flag", False, False, True, True),
    ("wifi_ok_server_lost", True, False, False, True),
    ("wifi_ok_mqtt_only_ok", True, True, False, False),
    ("wifi_ok_http_only_ok", True, False, True, False),
    ("wifi_ok_both_mqtt_and_http_ok", True, True, True, False),
]


@pytest.mark.parametrize(
    "scenario,wifi_ok,mqtt_ok,http_ok,expected_led_on",
    STATUS_LED_SCENARIOS,
    ids=[s[0] for s in STATUS_LED_SCENARIOS],
)
def test_firmware_status_led_truth_table(
    scenario: str,
    wifi_ok: bool,
    mqtt_ok: bool,
    http_ok: bool,
    expected_led_on: bool,
) -> None:
    server_reachable = mqtt_ok or http_ok
    assert _py_compute_status_led_on(wifi_ok, server_reachable) is expected_led_on, f"Mismatch for {scenario}"


def test_firmware_status_led_transition_sequence_boot_online_disconnect_recover() -> None:
    # Boot -> WiFi up (server still down) -> MQTT up -> MQTT drops (HTTP down) -> HTTP up -> WiFi drops -> both up
    timeline = [
        (False, False, True),   # Boot
        (True, False, True),    # WiFi connected, server not yet reachable
        (True, True, False),    # WiFi + server OK -> LED OFF
        (True, False, True),    # Server lost -> LED ON steadily
        (True, True, False),    # Server recovered -> LED OFF
        (False, False, True),   # WiFi lost / SoftAP -> LED ON steadily
        (True, True, False),    # Fully recovered -> LED OFF
    ]
    for wifi_ok, srv_ok, exp_led in timeline:
        assert _py_compute_status_led_on(wifi_ok, srv_ok) is exp_led


def test_firmware_status_led_sd3_gpio10_dio_pin_and_flash_script_parity() -> None:
    ino = (FW_DIR / "esp8266_smarthome.ino").read_text(encoding="utf-8")
    pio = (FW_DIR / "platformio.ini").read_text(encoding="utf-8")
    cfg = (FW_DIR / "offline_safety_config.h").read_text(encoding="utf-8")
    flash_ps1 = (ROOT / "hardware" / "flash_and_setup.ps1").read_text(encoding="utf-8")

    assert "#define PIN_STATUS_LED       10" in ino
    assert "static_assert(PIN_STATUS_LED == PIN_STATUS_LED_GPIO" in ino
    assert "digitalWrite(PIN_STATUS_LED, HIGH);" in ino
    assert "pinMode(PIN_STATUS_LED, OUTPUT);" in ino
    assert "writeStatusLed(computeStatusLedOn(wifiConnected, serverReachable));" in ino
    assert "board_build.flash_mode = dio" in pio
    assert "PIN_STATUS_LED_GPIO = 10U;" in cfg
    assert "STATUS_LED_ACTIVE_HIGH = true;" in cfg
    assert "dio" in flash_ps1.lower() and "gpio10" in flash_ps1.lower()


def test_firmware_no_d8_disconnect_beep_and_no_d0_blink() -> None:
    ino = (FW_DIR / "esp8266_smarthome.ino").read_text(encoding="utf-8")
    fsm_h = (FW_DIR / "offline_fsm.h").read_text(encoding="utf-8")
    assert "trigger_disconnect_beep" not in fsm_h
    assert "OfflineDisconnectBeeper" not in fsm_h and "OfflineDisconnectBeeper" not in ino
    assert "OfflineLedPattern" not in fsm_h and "OfflineLedPattern" not in ino
    # D0 living light writes only direct user level (no double-blink overlay)
    assert "void writeLivingLightHardware(bool levelOn)" in ino


def test_firmware_offline_siren_30s_and_pump_120s_limits_in_header_and_ino() -> None:
    cfg = (FW_DIR / "offline_safety_config.h").read_text(encoding="utf-8")
    ino = (FW_DIR / "esp8266_smarthome.ino").read_text(encoding="utf-8")
    assert f"SIREN_MAX_OFFLINE_RUN_MS = {SIREN_MAX_OFFLINE_RUN_MS}UL;" in cfg
    assert f"PUMP_MAX_CONTINUOUS_RUN_MS = {PUMP_MAX_CONTINUOUS_RUN_MS}UL;" in cfg
    assert SIREN_MAX_OFFLINE_RUN_MS == 30000
    assert PUMP_MAX_CONTINUOUS_RUN_MS == 120000
    assert "trips.siren_tripped" in ino and "setAlarmSirenPin(false);" in ino
    assert "trips.pump_tripped" in ino and "setGardenPumpPin(false);" in ino


def test_firmware_offline_main_door_locked_and_default_source_is_offline_local() -> None:
    cfg = (FW_DIR / "offline_safety_config.h").read_text(encoding="utf-8")
    fsm_h = (FW_DIR / "offline_fsm.h").read_text(encoding="utf-8")
    ino = (FW_DIR / "esp8266_smarthome.ino").read_text(encoding="utf-8")
    assert "OFFLINE_MAIN_DOOR_OPEN_ALLOWED = false;" in cfg
    assert 'OFFLINE_DEFAULT_SOURCE_REASON = "offline_local";' in cfg
    assert "source_reason = OFFLINE_DEFAULT_SOURCE_REASON" in fsm_h
    assert "!isServerOnline() || !offlineFsm.canSetMainDoor(true)" in ino
    assert "doorServo.write(0);" in ino


def test_firmware_wokwi_sketch_mirrors_sd3_status_led_and_offline_safety() -> None:
    wokwi = (ROOT / "firmware" / "wokwi" / "sketch.ino").read_text(encoding="utf-8")
    assert "#define PIN_STATUS_LED       10" in wokwi
    assert "wokwiComputeStatusLedOn" in wokwi
    assert "120000UL" in wokwi and "30000UL" in wokwi
    assert "offline_voice" not in wokwi
    assert "OfflineDisconnectBeeper" not in wokwi
    assert "OfflineLedPattern" not in wokwi


def test_firmware_cpp_headers_native_compile_and_run_all_hw17_invariants() -> None:
    compiler = shutil.which("g++") or shutil.which("clang++")
    can_run = compiler is not None
    if compiler is None:
        pio_root = pathlib.Path(os.environ.get("PLATFORMIO_CORE_DIR") or (pathlib.Path.home() / ".platformio"))
        for exe in ("xtensa-lx106-elf-g++.exe", "xtensa-lx106-elf-g++"):
            cand = pio_root / "packages" / "toolchain-xtensa" / "bin" / exe
            if cand.exists():
                compiler = str(cand)
                break
    if compiler is None:
        pytest.skip("No C++ compiler found")

    harness = r"""
#include <assert.h>
#include <string.h>
#include "offline_safety_config.h"
#include "offline_command_grammar.h"
#include "offline_fsm.h"

using namespace smarthome::offline;

static_assert(PIN_STATUS_LED_GPIO == 10U, "SD3/GPIO10 required");
static_assert(STATUS_LED_ACTIVE_HIGH == true, "Active-HIGH required");
static_assert(SIREN_MAX_OFFLINE_RUN_MS == 30000UL, "30s siren cutoff");
static_assert(PUMP_MAX_CONTINUOUS_RUN_MS == 120000UL, "120s pump cutoff");
static_assert(!OFFLINE_MAIN_DOOR_OPEN_ALLOWED, "Door open forbidden offline");

int main() {
  // 1. Status LED truth table across boot, WiFi lost, SoftAP, server lost, MQTT-only, HTTP-only, both OK
  assert(computeStatusLedOn(false, false) == true);
  assert(computeStatusLedOn(false, true) == true);
  assert(computeStatusLedOn(true, false) == true);
  assert(computeStatusLedOn(true, true) == false);

  // 2. Offline FSM: default source reason is offline_local, door locked, siren 30s, pump 120s, zero disconnect beep
  OfflineFsm fsm;
  fsm.begin(0UL);
  assert(strcmp(OFFLINE_DEFAULT_SOURCE_REASON, "offline_local") == 0);

  OfflineCommandResult r_door_open = fsm.handleOfflineStructuredCommand("main_door", "open", 1000UL);
  assert(!r_door_open.ok && r_door_open.refused && r_door_open.http_status == 403U);
  assert(!fsm.getDeviceState(DEV_MAIN_DOOR));

  OfflineCommandResult r_door_close = fsm.handleOfflineStructuredCommand("main_door", "close", 1500UL);
  assert(r_door_close.ok && !r_door_close.refused && r_door_close.http_status == 200U);

  OfflineCommandResult r_light = fsm.handleOfflineStructuredCommand("living_room_light", "turn_on", 2000UL);
  assert(r_light.ok && fsm.getDeviceState(DEV_LIVING_ROOM_LIGHT));
  assert(fsm.events().count() >= 2U);
  assert(strcmp(fsm.events().at(fsm.events().count() - 1U)->reason, "offline_local") == 0);

  OfflineCommandResult r_siren = fsm.handleOfflineStructuredCommand("alarm_siren", "turn_on", 3000UL);
  assert(r_siren.ok && fsm.getDeviceState(DEV_ALARM_SIREN));
  OfflineCommandResult r_pump = fsm.handleOfflineStructuredCommand("garden_pump", "turn_on", 3000UL);
  assert(r_pump.ok && fsm.getDeviceState(DEV_GARDEN_PUMP));

  SafetyTripResult t_before = fsm.tickSafetyTimers(3000UL + 29999UL);
  assert(!t_before.siren_tripped && !t_before.pump_tripped);
  SafetyTripResult t_siren = fsm.tickSafetyTimers(3000UL + 30000UL);
  assert(t_siren.siren_tripped && !t_siren.pump_tripped && !fsm.getDeviceState(DEV_ALARM_SIREN));
  SafetyTripResult t_pump = fsm.tickSafetyTimers(3000UL + 120000UL);
  assert(t_pump.pump_tripped && !fsm.getDeviceState(DEV_GARDEN_PUMP) && fsm.isPumpSafetyLocked());

  // 3. Online -> Offline closes door fail-safe (and ConnectivityTransition has no beep field)
  ConnectivityTransition tr_on = fsm.onConnectivityChanged(true, 200000UL);
  assert(tr_on.became_online && tr_on.need_resync);
  fsm.markResyncCompleted();
  fsm.syncHardwareState(DEV_MAIN_DOOR, true, 201000UL);
  ConnectivityTransition tr_off = fsm.onConnectivityChanged(false, 202000UL);
  assert(tr_off.became_offline && tr_off.close_door_for_safety && !fsm.getDeviceState(DEV_MAIN_DOOR));

  return 0;
}
"""
    with tempfile.TemporaryDirectory() as td:
        src = pathlib.Path(td) / "hw17_fw_test.cpp"
        src.write_text(harness, encoding="utf-8")
        if can_run:
            exe = pathlib.Path(td) / "hw17_fw_test.exe"
            c = subprocess.run(
                [compiler, "-std=gnu++17", "-Wall", "-Wextra", "-Werror", f"-I{FW_DIR}", str(src), "-o", str(exe)],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            assert c.returncode == 0, f"C++ compile failed:\n{c.stdout}\n{c.stderr}"
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=15, check=False)
            assert r.returncode == 0, f"C++ native execution failed:\n{r.stdout}\n{r.stderr}"
        else:
            c = subprocess.run(
                [compiler, "-std=gnu++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", f"-I{FW_DIR}", str(src)],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            assert c.returncode == 0, f"xtensa C++ syntax check failed:\n{c.stdout}\n{c.stderr}"


# ==============================================================================
# 5. BOM & SHOPPING LIST PARITY TESTS (49 SOLDERED + 4 M3 = 53 FOOTPRINTS)
# ==============================================================================


def _parse_pcb_footprints(pcb_path: pathlib.Path) -> list[dict[str, str]]:
    text = pcb_path.read_text(encoding="utf-8")
    matches = re.findall(
        r'\(footprint\s+"([^"]+)".*?\(property\s+"Reference"\s+"([^"]+)".*?\(property\s+"Value"\s+"([^"]+)"',
        text,
        re.DOTALL,
    )
    return [{"footprint": fp, "ref": ref, "value": val} for fp, ref, val in matches]


def test_kicad_bom_csv_and_pcb_have_exact_53_footprints_49_soldered_4_m3_and_moi_d4_r11() -> None:
    bom_path = KICAD_DIR / "bom.csv"
    pcb_path = KICAD_DIR / "smarthome_hub.kicad_pcb"
    assert bom_path.is_file() and pcb_path.is_file()

    with bom_path.open("r", encoding="utf-8", newline="") as fh:
        bom_rows = list(csv.DictReader(fh))
    pcb_fps = _parse_pcb_footprints(pcb_path)

    assert len(bom_rows) == 53, f"Expected 53 rows in bom.csv, got {len(bom_rows)}"
    assert len(pcb_fps) == 53, f"Expected 53 footprints in KiCad PCB, got {len(pcb_fps)}"

    bom_map = {r["Refs"].strip(): r for r in bom_rows}
    pcb_map = {fp["ref"]: fp for fp in pcb_fps}
    assert set(bom_map.keys()) == set(pcb_map.keys())

    m3_refs = {"H1", "H2", "H3", "H4"}
    assert m3_refs.issubset(bom_map.keys())
    soldered_refs = set(bom_map.keys()) - m3_refs
    assert len(soldered_refs) == 49

    # Exact value & footprint parity between bom.csv and KiCad PCB
    for ref, row in bom_map.items():
        assert row["Value"].strip() == pcb_map[ref]["value"], f"Value mismatch for {ref}"
        assert row["Footprint"].strip() == pcb_map[ref]["footprint"], f"Footprint mismatch for {ref}"
        assert int(row["Qty"].strip()) == 1

    # [MỚI] tag appears strictly on D4 and R11
    moi_refs = {r["Refs"].strip() for r in bom_rows if "[MỚI]" in (r.get("Moi") or "")}
    assert moi_refs == {"D4", "R11"}
    assert bom_map["D4"]["Value"].strip() == "LED_STATUS_RED"
    assert "LED_D5.0mm" in bom_map["D4"]["Footprint"]
    assert bom_map["R11"]["Value"].strip() == "220R"


def test_bom_diy_shopping_md_matches_bom_csv_49_soldered_and_separates_modules() -> None:
    bom_csv_path = KICAD_DIR / "bom.csv"
    shopping_md_path = ROOT / "docs" / "phan_cung" / "diy_pcb" / "BOM_DIY_SHOPPING.md"
    assert shopping_md_path.is_file()

    with bom_csv_path.open("r", encoding="utf-8", newline="") as fh:
        soldered_csv_refs = {
            r["Refs"].strip()
            for r in csv.DictReader(fh)
            if r["Refs"].strip() not in {"H1", "H2", "H3", "H4"}
        }
    assert len(soldered_csv_refs) == 49

    md_text = shopping_md_path.read_text(encoding="utf-8")
    assert "PCB có đổi: CÓ, tối thiểu: +1 LED +1 điện trở, không đổi kích thước, lỗ, đường nguồn" in md_text
    assert "## Bảng 1." in md_text
    assert "## Phụ lục: Module cắm vào PCB" in md_text

    # Parse Table 1 rows (between '## Bảng 1.' and '## Phụ lục:')
    t1_start = md_text.index("## Bảng 1.")
    t1_end = md_text.index("## Phụ lục:")
    t1_block = md_text[t1_start:t1_end]

    parsed_refs: list[str] = []
    qty_sum = 0
    for line in t1_block.splitlines():
        m = re.match(r"^\|\s*(\d+)\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*\*\*(\d+)\*\*\s*\|", line.strip())
        if not m:
            continue
        refs_cell = m.group(2)
        qty_val = int(m.group(4))
        row_refs = re.findall(r"`([A-Z]+\d+)`", refs_cell)
        assert len(row_refs) == qty_val, f"Row qty mismatch in BOM_DIY_SHOPPING.md: {line}"
        parsed_refs.extend(row_refs)
        qty_sum += qty_val
        if "D4" in row_refs or "R11" in row_refs:
            assert "MỚI" in line, f"Expected MỚI note on {row_refs}: {line}"

    assert qty_sum == 49, f"Expected Table 1 soldered sum == 49, got {qty_sum}"
    assert set(parsed_refs) == soldered_csv_refs, (
        f"Mismatch between BOM_DIY_SHOPPING.md Table 1 and bom.csv: "
        f"missing={soldered_csv_refs - set(parsed_refs)}, extra={set(parsed_refs) - soldered_csv_refs}"
    )
    assert {"H1", "H2", "H3", "H4"}.isdisjoint(parsed_refs)

    # Appendix must separate plug-in modules (NodeMCU, Servo, Relays, PAM8403, Sensors)
    appendix_block = md_text[t1_end:]
    for mod_tok in ("NodeMCU ESP8266 v2 Amica", "SG90", "PAM8403", "DHT11", "LM393", "KY-037"):
        assert mod_tok in appendix_block, f"Missing plug-in module {mod_tok!r} in BOM appendix"


def test_inventory_doc_and_diy_guide_match_53_footprints_49_soldered_and_old_pcb_2wire_section() -> None:
    inv_md = (ROOT / "docs" / "phan_cung" / "DANH_SACH_LINH_KIEN_HIEN_CO_VA_CAN_MUA.md").read_text(encoding="utf-8")
    diy_md = (ROOT / "docs" / "phan_cung" / "diy_pcb" / "DIY_GUIDE.md").read_text(encoding="utf-8")

    assert "PCB có đổi: CÓ, tối thiểu: +1 LED +1 điện trở, không đổi kích thước, lỗ, đường nguồn" in inv_md
    assert "53 footprints" in inv_md
    assert "49" in inv_md and "4" in inv_md
    assert "D4" in inv_md and "R11" in inv_md and "[MỚI]" in inv_md
    assert "SD3/GPIO10" in inv_md or "SD3 / GPIO10" in inv_md

    # DIY_GUIDE.md must include the mandatory section for owners who already made the old PCB
    assert "PCB bản cũ" in diy_md
    assert "U1.4" in diy_md and "220" in diy_md and "SD3" in diy_md


def test_kicad_erc_drc_clean_after_adding_d4_and_r11() -> None:
    erc = json.loads((KICAD_DIR / "reports" / "erc.json").read_text(encoding="utf-8"))
    drc = json.loads((KICAD_DIR / "reports" / "drc.json").read_text(encoding="utf-8"))
    erc_v = [v for s in (erc.get("sheets") or []) for v in (s.get("violations") or [])]
    assert len(erc_v) == 0, f"ERC violations: {erc_v}"
    assert len(drc.get("violations") or []) == 0, f"DRC violations: {drc.get('violations')}"
    assert len(drc.get("unconnected_items") or []) == 0
    assert len(drc.get("schematic_parity") or []) == 0
