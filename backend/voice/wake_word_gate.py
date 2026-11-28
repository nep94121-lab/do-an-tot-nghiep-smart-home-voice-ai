"""Deterministic server-side wake-word gate for assistant name 'Jeb'.

Grounded in real Gemini Live Vietnamese STT calibration (`jeb_stt_calibration.json`)
and GRILL_ANSWERS Q4/Q5/Q6/Q7:
- Prioritizes 0 false actions on ordinary Vietnamese/TV speech while keeping
  missed triggers low.
- Shared thread-safe per-session follow-up state (`WAKE_FOLLOWUP_WINDOW_SEC = 12.0`)
  used identically by `/ws` (`gemini_bridge.py`) and `POST /api/text_command`
  (`from_voice=true` in `routes_devices.py`).
- Typed text (`is_voice=False`) is always allowed without requiring 'Jeb', while
  cleanly stripping an optional leading/trailing 'Jeb' call.
- Active pending confirmation exempts 'Jeb' so short replies ('ừ', 'có', 'đồng ý',
  'không', 'hủy') always work.
- Closing phrases inside an open follow-up window close the window immediately.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
import threading
import time
from typing import Any
import unicodedata

WAKE_WORD_CANONICAL: str = "Jeb"
WAKE_FOLLOWUP_WINDOW_SEC: float = 12.0

# Direct wake variants calibrated from real Gemini Live Vietnamese STT.
# NOTE: Every token here is non-Vietnamese or an explicit calibrated phonetic
# form of "Jeb" so ordinary Vietnamese/TV conversation produces 0 false triggers.
DIRECT_WAKE_VARIANTS: tuple[str, ...] = (
    "jeb",
    "jep",
    "jép",
    "jếp",
    "jẹb",
    "jẹp",
    "giép",
    "giếp",
    "gép",
    "gếp",
    "gep",
    "zép",
    "zếp",
    "zep",
    "zét",
    "zet",
    "jeep",
    "jeff",
    "jet",
    "jết",
    "giét",
)

# Standalone single-letter call token calibrated from Gemini Live STT
# ("Jeb, bật đèn..." -> "Z, bật đèn...", "Tắt đèn đi Jeb ơi" -> "Tắt đèn đi Z ơi").
SINGLE_LETTER_WAKE_VARIANT: str = "z"

# Start-of-utterance-only calibrated token ("Ê Jeb, mở cửa chính" -> "AZ mở cửa chính.").
START_ONLY_WAKE_VARIANTS: tuple[str, ...] = ("az",)

# Narrow vocative-only exception calibrated from Gemini Live STT
# ("Jeb ơi, nhiệt độ..." -> "Dép ơi, nhiệt độ...",
#  "Này Jeb ơi, bật máy bơm" -> "Này Dép ơi, bật máy bơm").
# Strictly REJECTS all non-vocative uses ("đi lấy đôi dép", "mua dép", "đôi dép ngoài cửa").
VOCATIVE_ONLY_VARIANTS: tuple[str, ...] = ("dép",)

# Strictly rejected ordinary Vietnamese / lookalike words (0 false-trigger guard).
STRICTLY_REJECTED_VARIANTS: tuple[str, ...] = (
    "chép",
    "kép",
    "tép",
    "đẹp",
    "xếp",
    "bếp",
    "em",
    "ghét",
    "zalo",
    "dắt",
    "dẹp",
    "dép",  # non-vocative use is strictly rejected
    "jem",
)

WAKE_VARIANT_POLICY: dict[str, Any] = {
    "canonical": WAKE_WORD_CANONICAL,
    "followup_window_sec": WAKE_FOLLOWUP_WINDOW_SEC,
    "accepted_direct": list(DIRECT_WAKE_VARIANTS),
    "accepted_single_letter_call": [SINGLE_LETTER_WAKE_VARIANT],
    "accepted_start_only": list(START_ONLY_WAKE_VARIANTS),
    "accepted_vocative_only": [
        "^(?:này|ê|ơi)?\\s*dép\\s+ơi\\b",
        "^(?:này|ê)\\s+dép\\b",
        "\\bdép\\s+ơi\\s*[.!?]*$",
    ],
    "strictly_rejected": list(STRICTLY_REJECTED_VARIANTS),
}


class WakeDecision(str, Enum):
    ACCEPTED_WAKE = "ACCEPTED_WAKE"
    ACCEPTED_FOLLOWUP = "ACCEPTED_FOLLOWUP"
    ACCEPTED_PENDING_CONFIRM = "ACCEPTED_PENDING_CONFIRM"
    ACCEPTED_TYPED = "ACCEPTED_TYPED"
    REJECTED_NO_WAKE = "REJECTED_NO_WAKE"


@dataclass
class WakeSessionState:
    followup_until_ts: float = 0.0
    last_wake_variant: str = ""
    last_decision: str = ""

    def is_followup_open(self, now: float | None = None) -> bool:
        t_now = time.monotonic() if now is None else float(now)
        return self.followup_until_ts > t_now

    def followup_remaining_sec(self, now: float | None = None) -> float:
        t_now = time.monotonic() if now is None else float(now)
        rem = self.followup_until_ts - t_now
        return round(rem, 3) if rem > 0.0 else 0.0

    def open_followup(
        self,
        now: float | None = None,
        window_sec: float = WAKE_FOLLOWUP_WINDOW_SEC,
        variant: str = "",
    ) -> float:
        t_now = time.monotonic() if now is None else float(now)
        win = max(0.0, float(window_sec))
        self.followup_until_ts = t_now + win
        if variant:
            self.last_wake_variant = variant
        return round(win, 3)

    def close_followup(self) -> None:
        self.followup_until_ts = 0.0


@dataclass
class WakeGateResult:
    allowed: bool
    decision: WakeDecision
    cleaned_text: str
    matched_variant: str = ""
    followup_remaining_sec: float = 0.0
    closed_window: bool = False


_WAKE_SESSIONS_LOCK = threading.RLock()
_WAKE_SESSIONS: dict[str, WakeSessionState] = {}
_MAX_WAKE_SESSIONS = 512


def get_wake_session_state(session_key: str) -> WakeSessionState:
    """Return thread-safe per-session WakeSessionState shared across WS and REST."""
    key = str(session_key or "").strip() or "default"
    with _WAKE_SESSIONS_LOCK:
        st = _WAKE_SESSIONS.get(key)
        if st is None:
            if len(_WAKE_SESSIONS) >= _MAX_WAKE_SESSIONS:
                oldest_key = next(iter(_WAKE_SESSIONS))
                _WAKE_SESSIONS.pop(oldest_key, None)
            st = WakeSessionState()
            _WAKE_SESSIONS[key] = st
        return st


def reset_wake_session_state(session_key: str | None = None) -> None:
    """Reset one session's wake state (or all sessions if session_key is None)."""
    with _WAKE_SESSIONS_LOCK:
        if session_key is None:
            _WAKE_SESSIONS.clear()
            return
        key = str(session_key or "").strip() or "default"
        _WAKE_SESSIONS.pop(key, None)


# ---------------------------------------------------------------------------
# Compiled Unicode-safe regexes for wake-word detection & stripping
# ---------------------------------------------------------------------------
_DIRECT_ALT = "|".join(
    re.escape(v) for v in sorted(set(DIRECT_WAKE_VARIANTS), key=len, reverse=True)
)
_ALL_CALL_ALT = f"(?:{_DIRECT_ALT}|{re.escape(SINGLE_LETTER_WAKE_VARIANT)})"

# Optional vocative prefixes before a wake word at the start of an utterance.
_VOC_PREFIX_ATOM = r"(?:xin\s+chào|chào|này|nè|ê|ơi|alo|alô|hey|ờ|ừm|à|ừ)"
_VOC_PREFIX_OPT = rf"(?:{_VOC_PREFIX_ATOM}(?:[\s,.:;!?]+)){'{0,2}'}"
# Optional vocative suffixes after a wake word.
_VOC_SUFFIX_ATOM = r"(?:nhé\s+bạn|ơi|nhé|nha|đi|à|vậy|ạ)"
_VOC_SUFFIX_OPT = rf"(?:[\s,]+{_VOC_SUFFIX_ATOM}){'{0,2}'}"
# Optional particles right before a trailing wake word ("... nhé Jeb", "... vậy Zép", "... đi Z ơi").
_TRAIL_PRE_PARTICLE_OPT = r"(?:(?:nhé\s+bạn|nhé|nha|đi|vậy|à|ạ|ơi)[\s,]+){0,2}"
_END_PUNCT = r"[\s,.:;!?…\"'”’)}\]]*$"
_START_PUNCT = r"^[\s\"'“‘(\[{¡¿…\-–—,:]*"

# 1. Start-of-utterance direct / single-letter wake word:
#    e.g. "Jeb, bật đèn phòng khách", "Ê Jeb ơi, mở cửa", "Z mở đèn phòng ngủ"
_RE_START_DIRECT = re.compile(
    rf"{_START_PUNCT}{_VOC_PREFIX_OPT}(?P<variant>{_ALL_CALL_ALT})(?!\w){_VOC_SUFFIX_OPT}(?:[\s,.:;!?…\-–—]+|$)",
    re.IGNORECASE | re.UNICODE,
)

# 2. Start-of-utterance-only "az" ("AZ mở cửa chính.", "AZ, bật đèn"):
_RE_START_AZ = re.compile(
    rf"{_START_PUNCT}(?:(?:ờ|ừm|à|ừ)[\s,]+)?(?P<variant>az)(?!\w){_VOC_SUFFIX_OPT}(?:[\s,.:;!?…\-–—]+|$)",
    re.IGNORECASE | re.UNICODE,
)

# 3. Narrow vocative-only start forms for "dép":
#    - ^(?:này|ê|ơi)?\s*dép\s+ơi\b
#    - ^(?:này|ê)\s+dép\b
_RE_START_DEP_VOCATIVE = re.compile(
    rf"{_START_PUNCT}(?:"
    rf"(?:(?:này|ê|ơi)[\s,]+)?(?P<v1>dép\s+ơi)(?!\w)(?:[\s,]+(?:nhé|nha|à|ạ|đi))?"
    rf"|(?:này|ê)[\s,]+(?P<v2>dép)(?!\w){_VOC_SUFFIX_OPT}"
    rf")(?:[\s,.:;!?…\-–—]+|$)",
    re.IGNORECASE | re.UNICODE,
)

# 4. End-of-utterance direct wake word ("mở đèn phòng khách nhé Jeb", "Độ ẩm đất bao nhiêu vậy Zép?"):
_RE_END_DIRECT = re.compile(
    rf"(?:^|[\s,.;:!?]+){_TRAIL_PRE_PARTICLE_OPT}(?<!\w)(?P<variant>{_DIRECT_ALT})(?!\w){_VOC_SUFFIX_OPT}{_END_PUNCT}",
    re.IGNORECASE | re.UNICODE,
)

# 5. End-of-utterance single-letter "z" call — requires a vocative/comma cue
#    (e.g. "Tắt đèn đi Z ơi", "Bật đèn nhé Z", "Mở cửa, Z") and NEVER matches
#    ordinary idioms like "từ A đến Z", "Gen Z", "chữ Z".
_RE_END_Z_CALL = re.compile(
    rf"(?:"
    rf"(?:[\s,]+(?:nhé\s+bạn|nhé|nha|đi|vậy|à|ạ|ơi))[\s,]*(?<!\w)(?P<v1>z)(?!\w){_VOC_SUFFIX_OPT}"
    rf"|(?:,\s*)(?<!\w)(?P<v2>z)(?!\w){_VOC_SUFFIX_OPT}"
    rf"|[\s]+(?<!\w)(?P<v3>z)(?!\w)[\s,]+(?:nhé\s+bạn|ơi|nhé|nha|à|ạ)"
    rf"){_END_PUNCT}",
    re.IGNORECASE | re.UNICODE,
)

_RE_NON_CALL_Z_GUARD = re.compile(
    r"(?:đến|tới|den|toi|gen|chữ|chu|từ\s+a|tu\s+a|a\s*[-–—]\s*)\s*z\b",
    re.IGNORECASE | re.UNICODE,
)

# 6. Narrow vocative-only end form for "dép": \bdép\s+ơi\s*[.!?]*$
_RE_END_DEP_OI = re.compile(
    rf"(?:^|[\s,.;:!?]+){_TRAIL_PRE_PARTICLE_OPT}(?<!\w)(?P<variant>dép\s+ơi)(?!\w){_END_PUNCT}",
    re.IGNORECASE | re.UNICODE,
)

# 7. Closing phrases that close an open follow-up window immediately after the turn.
_CLOSING_CORE_PATTERNS: tuple[str, ...] = (
    r"(?:xin\s+)?cảm\s+ơn(?:\s+(?:bạn|nhiều|rất\s+nhiều|em|nhé|nha|ạ))*",
    r"(?:xin\s+)?cám\s+ơn(?:\s+(?:bạn|nhiều|rất\s+nhiều|em|nhé|nha|ạ))*",
    r"thôi(?:\s+(?:nhé|nha|ạ|đi|được\s+rồi|đủ\s+rồi|xong\s+rồi|không\s+cần(?:\s+gì)?\s+nữa|cảm\s+ơn))*",
    r"tạm\s+biệt(?:\s+(?:bạn|nhé|nha|ạ))*",
    r"bye(?:\s+bye)?(?:\s+(?:bạn|nhé|nha|ạ))*",
    r"hết\s+rồi(?:\s+(?:nhé|nha|ạ|cảm\s+ơn))*",
    r"xong\s+rồi(?:\s+(?:nhé|nha|ạ|cảm\s+ơn))*",
    r"đủ\s+rồi(?:\s+(?:nhé|nha|ạ|cảm\s+ơn))*",
    r"được\s+rồi(?:\s+(?:cảm\s+ơn|nhé|nha|ạ))+",
    r"không\s+cần(?:\s+gì)?\s+(?:nữa|đâu)(?:\s+(?:nhé|nha|ạ|cảm\s+ơn))*",
    r"không\s+có\s+gì\s+nữa(?:\s+(?:nhé|nha|ạ|cảm\s+ơn))*",
    r"(?:ngừng|tắt)\s+lắng\s+nghe(?:\s+(?:nhé|nha|ạ|đi))*",
)
_RE_CLOSING_PHRASE = re.compile(
    r"^(?:(?:ờ|ừ|ừm|à|dạ|vâng|ok|okay)[\s,]+)*"
    + "(?:" + "|".join(_CLOSING_CORE_PATTERNS) + ")"
    + r"(?:[\s,]+(?:cảm\s+ơn|cám\s+ơn|nhé|nha|ạ|bạn|đi))*$",
    re.IGNORECASE | re.UNICODE,
)


def _normalize_nfc(text: str) -> str:
    return unicodedata.normalize("NFC", str(text or "")).strip()


def _clean_stripped_text(text: str, *, preserve_question_mark: bool = False) -> str:
    cleaned = str(text or "").strip()
    cleaned = re.sub(r"^[\s,.:;!?…\-–—]+", "", cleaned)
    cleaned = re.sub(r"[\s,;:…\-–—]+$", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if preserve_question_mark and cleaned and not cleaned.endswith(("?", ".", "!")):
        cleaned = f"{cleaned}?"
    return cleaned


def is_closing_phrase(
    text: str,
    *,
    original_text: str = "",
    had_wake: bool = False,
) -> bool:
    """Return True if the utterance is a standalone closing phrase (e.g. 'cảm ơn', 'thôi', 'tạm biệt')."""
    candidate = _normalize_nfc(text)
    if not candidate and had_wake and original_text:
        candidate = _normalize_nfc(original_text)
    if not candidate:
        return False
    # Strip surrounding punctuation & optional wake word from candidate for check
    stripped = re.sub(r"[.!?…,;:]+", " ", candidate)
    stripped = re.sub(r"\s+", " ", stripped).strip().lower()
    if not stripped:
        return False
    if _RE_CLOSING_PHRASE.fullmatch(stripped):
        return True
    # Also check after removing a trailing/leading wake token (e.g. "cảm ơn jeb", "thôi nhé jeb")
    matched, _var, without_wake = match_and_strip_wake_word(candidate)
    if matched and without_wake:
        w2 = re.sub(r"[.!?…,;:]+", " ", without_wake)
        w2 = re.sub(r"\s+", " ", w2).strip().lower()
        if w2 and _RE_CLOSING_PHRASE.fullmatch(w2):
            return True
    return False


def match_and_strip_wake_word(text: str) -> tuple[bool, str, str]:
    """Detect wake word in call position and return (matched, matched_variant, cleaned_text).

    Only matches wake variants in call positions (start of utterance, end of utterance,
    or standalone) so incidental occurrences inside unrelated prose cannot trigger.
    """
    raw = _normalize_nfc(text)
    if not raw:
        return False, "", ""

    had_qmark = raw.rstrip().endswith("?")

    # 1. Start-of-utterance direct or single-letter 'z' call
    m = _RE_START_DIRECT.match(raw)
    if m is not None:
        variant = m.group("variant").lower()
        # Guard against "chữ z ..." / "a-z ..." false match at start
        if variant == "z" and _RE_NON_CALL_Z_GUARD.search(raw[: m.end() + 4]):
            pass
        else:
            rest = _clean_stripped_text(raw[m.end() :])
            return True, variant, rest

    # 2. Start-of-utterance-only 'az' ("AZ mở cửa chính.")
    m_az = _RE_START_AZ.match(raw)
    if m_az is not None:
        variant = m_az.group("variant").lower()
        rest = _clean_stripped_text(raw[m_az.end() :])
        return True, variant, rest

    # 3. Narrow vocative-only start forms for 'dép' ("Dép ơi, ...", "Này Dép ơi, ...", "Ê Dép, ...")
    m_dep_start = _RE_START_DEP_VOCATIVE.match(raw)
    if m_dep_start is not None:
        variant = (m_dep_start.group("v1") or m_dep_start.group("v2") or "dép").lower()
        variant = re.sub(r"\s+", " ", variant)
        rest = _clean_stripped_text(raw[m_dep_start.end() :])
        return True, variant, rest

    # 4. End-of-utterance direct wake word ("mở đèn phòng khách nhé Jeb", "Độ ẩm đất bao nhiêu vậy Zép?")
    m_end = _RE_END_DIRECT.search(raw)
    if m_end is not None:
        variant = m_end.group("variant").lower()
        rest = _clean_stripped_text(raw[: m_end.start()], preserve_question_mark=had_qmark)
        return True, variant, rest

    # 5. End-of-utterance single-letter 'z' call ("Tắt đèn phòng ngủ đi Z ơi.")
    if not _RE_NON_CALL_Z_GUARD.search(raw):
        m_end_z = _RE_END_Z_CALL.search(raw)
        if m_end_z is not None:
            variant = (m_end_z.group("v1") or m_end_z.group("v2") or m_end_z.group("v3") or "z").lower()
            rest = _clean_stripped_text(raw[: m_end_z.start()], preserve_question_mark=had_qmark)
            return True, variant, rest

    # 6. Narrow vocative-only end form for 'dép' ("\bdép\s+ơi\s*[.!?]*$")
    m_dep_end = _RE_END_DEP_OI.search(raw)
    if m_dep_end is not None:
        variant = re.sub(r"\s+", " ", m_dep_end.group("variant").lower())
        rest = _clean_stripped_text(raw[: m_dep_end.start()], preserve_question_mark=had_qmark)
        return True, variant, rest

    return False, "", raw


_CONFIRMATION_REPLY_RE = re.compile(
    r"^(?:dạ\s+|vâng\s+|à\s+|ờ\s+|ừm\s+)?"
    r"(?:ừ|ừm|có|đồng\s+ý|đúng|đúng\s+rồi|ok|okay|ô\s*kê|xác\s+nhận|được|được\s+rồi|rồi|chuẩn|vâng|dạ|"
    r"không|không\s+đồng\s+ý|hủy|hủy\s+bỏ|hủy\s+đi|thôi|thôi\s+bỏ|thôi\s+không|đừng|bỏ\s+qua|bỏ\s+đi)"
    r"(?:\s+(?:nhé|nha|ạ|đi|nhé\s+jeb|jeb|nhé\s+bạn|bạn|rồi))?[\s,.!?]*$",
    re.IGNORECASE,
)


def is_confirmation_reply(text: str) -> bool:
    """Return True only for short Vietnamese confirmation/cancellation utterances."""
    norm = _normalize_nfc(text).strip()
    if not norm or len(norm) > 48:
        return False
    return bool(_CONFIRMATION_REPLY_RE.match(norm))


def evaluate_wake_gate(
    text: str,
    *,
    is_voice: bool = True,
    session_state: WakeSessionState | None = None,
    session_key: str | None = None,
    has_pending_confirmation: bool = False,
    now_ts: float | None = None,
    followup_window_sec: float = WAKE_FOLLOWUP_WINDOW_SEC,
    mutate_state: bool = True,
) -> WakeGateResult:
    """Evaluate the deterministic server-side 'Jeb' wake-word gate.

    Rules:
    1. Typed input (`is_voice=False`): always `ACCEPTED_TYPED`; strips optional
       leading/trailing 'Jeb' call cleanly without mutating the voice follow-up timer.
    2. Voice input (`is_voice=True`):
       - Explicit wake call -> `ACCEPTED_WAKE`; opens/refreshes 12s follow-up window
         unless utterance is a closing phrase (which closes the window immediately).
       - Active pending confirmation -> `ACCEPTED_PENDING_CONFIRM` (exempts 'Jeb').
       - Open 12s follow-up window -> `ACCEPTED_FOLLOWUP`; closes window immediately
         on closing phrases, otherwise refreshes the 12s window.
       - Otherwise -> `REJECTED_NO_WAKE` (`allowed=False`, `cleaned_text=""`).
    """
    now = time.monotonic() if now_ts is None else float(now_ts)
    state = session_state
    if state is None and session_key:
        state = get_wake_session_state(session_key)

    raw = _normalize_nfc(text)
    matched, matched_variant, stripped_text = match_and_strip_wake_word(raw)

    # 1. Typed input (non-voice) is always accepted; strip optional 'Jeb' cleanly.
    if not is_voice:
        cleaned = stripped_text if matched else raw
        rem_now = state.followup_remaining_sec(now) if state is not None else 0.0
        if state is not None and mutate_state:
            state.last_decision = WakeDecision.ACCEPTED_TYPED.value
            if matched:
                state.last_wake_variant = matched_variant
        return WakeGateResult(
            allowed=True,
            decision=WakeDecision.ACCEPTED_TYPED,
            cleaned_text=cleaned,
            matched_variant=matched_variant,
            followup_remaining_sec=rem_now,
            closed_window=False,
        )

    # 2. Voice input with explicit wake word call
    if matched:
        closing = bool(stripped_text) and is_closing_phrase(
            stripped_text, original_text=raw, had_wake=True
        )
        if closing:
            if state is not None and mutate_state:
                state.close_followup()
                state.last_wake_variant = matched_variant
                state.last_decision = WakeDecision.ACCEPTED_WAKE.value
            return WakeGateResult(
                allowed=True,
                decision=WakeDecision.ACCEPTED_WAKE,
                cleaned_text=stripped_text,
                matched_variant=matched_variant,
                followup_remaining_sec=0.0,
                closed_window=True,
            )
        rem = float(followup_window_sec)
        if state is not None and mutate_state:
            rem = state.open_followup(
                now=now,
                window_sec=followup_window_sec,
                variant=matched_variant,
            )
            state.last_decision = WakeDecision.ACCEPTED_WAKE.value
        return WakeGateResult(
            allowed=True,
            decision=WakeDecision.ACCEPTED_WAKE,
            cleaned_text=stripped_text,
            matched_variant=matched_variant,
            followup_remaining_sec=round(rem, 3),
            closed_window=False,
        )

    # 3. Active pending confirmation exempts 'Jeb' ONLY for confirmation/cancellation replies
    #    (e.g. "ừ", "có", "đồng ý", "ok", "không", "hủy") — never for unrelated TV/background speech!
    if has_pending_confirmation and raw and is_confirmation_reply(raw):
        rem_now = state.followup_remaining_sec(now) if state is not None else 0.0
        if state is not None and mutate_state:
            state.last_decision = WakeDecision.ACCEPTED_PENDING_CONFIRM.value
        return WakeGateResult(
            allowed=True,
            decision=WakeDecision.ACCEPTED_PENDING_CONFIRM,
            cleaned_text=raw,
            matched_variant="",
            followup_remaining_sec=rem_now,
            closed_window=False,
        )

    # 4. Open 12-second follow-up window
    if state is not None and state.is_followup_open(now) and raw:
        closing = is_closing_phrase(raw, original_text=raw, had_wake=False)
        if closing:
            if mutate_state:
                state.close_followup()
                state.last_decision = WakeDecision.ACCEPTED_FOLLOWUP.value
            return WakeGateResult(
                allowed=True,
                decision=WakeDecision.ACCEPTED_FOLLOWUP,
                cleaned_text=raw,
                matched_variant="",
                followup_remaining_sec=0.0,
                closed_window=True,
            )
        rem = float(followup_window_sec)
        if mutate_state:
            rem = state.open_followup(
                now=now,
                window_sec=followup_window_sec,
                variant=state.last_wake_variant,
            )
            state.last_decision = WakeDecision.ACCEPTED_FOLLOWUP.value
        return WakeGateResult(
            allowed=True,
            decision=WakeDecision.ACCEPTED_FOLLOWUP,
            cleaned_text=raw,
            matched_variant="",
            followup_remaining_sec=round(rem, 3),
            closed_window=False,
        )

    # 5. Rejected: no wake word, no pending confirmation, follow-up window closed
    if state is not None and mutate_state:
        state.last_decision = WakeDecision.REJECTED_NO_WAKE.value
    return WakeGateResult(
        allowed=False,
        decision=WakeDecision.REJECTED_NO_WAKE,
        cleaned_text="",
        matched_variant="",
        followup_remaining_sec=0.0,
        closed_window=False,
    )


__all__ = [
    "WAKE_WORD_CANONICAL",
    "WAKE_FOLLOWUP_WINDOW_SEC",
    "DIRECT_WAKE_VARIANTS",
    "SINGLE_LETTER_WAKE_VARIANT",
    "START_ONLY_WAKE_VARIANTS",
    "VOCATIVE_ONLY_VARIANTS",
    "STRICTLY_REJECTED_VARIANTS",
    "WAKE_VARIANT_POLICY",
    "WakeDecision",
    "WakeSessionState",
    "WakeGateResult",
    "get_wake_session_state",
    "reset_wake_session_state",
    "is_closing_phrase",
    "match_and_strip_wake_word",
    "evaluate_wake_gate",
]
