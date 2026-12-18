"""Module Hằng Số Câu Thoại Từ Chối Tiếng Việt Chuẩn Cho Giọng Aoede (Gemini Live).

Mọi câu từ chối (Người lạ & Vượt quyền) và yêu cầu nói lại (Safe-Deny) chỉ được phát
thông qua duy nhất giọng đọc tích hợp `Aoede` của Gemini Live (tuyệt đối không dùng
TTS riêng bên ngoài hay Web Speech API).
"""

from __future__ import annotations

import asyncio
import base64
import collections
import contextlib
import contextvars
import hashlib
import inspect
import io
import logging
import os
import pathlib
import time
import wave
from typing import Any, AsyncIterator

import numpy as np

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]

_LOGGER = logging.getLogger(__name__)

SAMPLE_RATE = 24000
AOEDE_VOICE_NAME = "Aoede"
AOEDE_LIVE_MODEL = "gemini-3.8-live"
_AOEDE_FALLBACK_LIVE_MODELS: tuple[str, ...] = ()


def _parse_tts_speed(raw_val: Any = None) -> float:
    """Đọc và giới hạn hệ số tốc độ TTS an toàn trong khoảng [1.0, 1.6]."""
    raw = raw_val if raw_val is not None else (os.environ.get("SMARTHOME_TTS_SPEED", "1.25") or "1.25")
    try:
        val = float(raw)
    except (TypeError, ValueError):
        val = 1.25
    if val != val:  # NaN guard
        val = 1.25
    return max(1.0, min(1.6, val))


AOEDE_TTS_SPEED: float = _parse_tts_speed()
_AOEDE_RAM_CACHE_MAX = 256
_WSOLA_WIN_SAMPLES = 480  # 20ms @ 24kHz
_WSOLA_HOP_SYNTH = 240    # 10ms @ 24kHz (50% COLA overlap)
_WSOLA_SEARCH_RADIUS = 64
_WSOLA_HANN_WIN = (
    0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(_WSOLA_WIN_SAMPLES, dtype=np.float32) / _WSOLA_WIN_SAMPLES)
).astype(np.float32)

_WORKING_AOEDE_LIVE_MODEL: str = ""
_WORKING_AOEDE_API_VERSION: str = ""
_WORKING_AOEDE_USE_CLIENT_CONTENT: bool = False
_WARMING_PHRASES: set[str] = set()
_REJECTED_AOEDE_MODELS: set[tuple[str, str]] = set()
_SKIP_LIVE_TTS_CTX: contextvars.ContextVar[bool] = contextvars.ContextVar("_SKIP_LIVE_TTS_CTX", default=False)

FIXED_REJECTION_PHRASE_VI = "Xin lỗi, bạn không có quyền thực hiện lệnh này."
FIXED_SAFE_DENY_REPEAT_PHRASE_VI = "Âm thanh chưa rõ, vui lòng nói lại."
UNIFIED_REJECTION_PHRASE_VI = FIXED_REJECTION_PHRASE_VI
SAFE_DENY_REPEAT_PHRASE_VI = FIXED_SAFE_DENY_REPEAT_PHRASE_VI

_REPO_DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
try:
    from backend.engine.constants_and_time import resolve_data_dir

    _DATA_DIR = resolve_data_dir()
except Exception:
    _DATA_DIR = _REPO_DATA_DIR
_AOEDE_REJECTION_WAV_FILE = _DATA_DIR / "aoede_rejection_24k.wav"
_AOEDE_REPEAT_WAV_FILE = _DATA_DIR / "aoede_repeat_24k.wav"
_LIVE_AOEDE_SESSION_CACHE: collections.OrderedDict[str, bytes] = collections.OrderedDict()
_AOEDE_RAM_CACHE = _LIVE_AOEDE_SESSION_CACHE
_LIVE_AOEDE_SOURCE_CACHE: dict[str, str] = {}
_LIVE_AOEDE_MODEL_CACHE: dict[str, str] = {}
_LIVE_SESSION_POOL: dict[str, Any] = {}

REJECTION_SCRIPTS: dict[str, str] = {
    "STRANGER_BLOCKED": FIXED_REJECTION_PHRASE_VI,
    "STRANGER_BLOCKED_2": FIXED_REJECTION_PHRASE_VI,
    "DUPLICATE_VOICE": "Trùng giọng người đã có trong nhà - Từ chối lưu.",
    "VOICE_EXPIRED": FIXED_REJECTION_PHRASE_VI,
    "RATE_LIMITED": "Thao tác quá nhanh, vui lòng thử lại sau.",
    "TIER3_PERMISSION_DENIED": FIXED_REJECTION_PHRASE_VI,
    "TIER2_PERMISSION_DENIED": FIXED_REJECTION_PHRASE_VI,
    "OVER_PERMISSION_DENIED": FIXED_REJECTION_PHRASE_VI,
    "SAFE_DENY_REPEAT": FIXED_SAFE_DENY_REPEAT_PHRASE_VI,
    "VAD_BLOCKED": FIXED_SAFE_DENY_REPEAT_PHRASE_VI,
}

EXTENDED_TTS_SCRIPTS: dict[str, str] = {
    **REJECTION_SCRIPTS,
    "REST_STRANGER_BLOCKED": FIXED_REJECTION_PHRASE_VI,
    "VAD_NOISE_BLOCKED": FIXED_SAFE_DENY_REPEAT_PHRASE_VI,
    "ASK_REPEAT_AUDIO_QUALITY": FIXED_SAFE_DENY_REPEAT_PHRASE_VI,
    "OPEN_MAIN_DOOR": "Cửa chính đã mở.",
    "CLOSE_MAIN_DOOR": "Cửa chính đã đóng.",
    "TURN_ON_LIVING_ROOM_LIGHT": "Đèn phòng khách đã bật.",
    "TURN_OFF_LIVING_ROOM_LIGHT": "Đèn phòng khách đã tắt.",
    "TURN_ON_BEDROOM_LIGHT": "Đèn phòng ngủ đã bật.",
    "TURN_OFF_BEDROOM_LIGHT": "Đèn phòng ngủ đã tắt.",
    "TURN_ON_GARDEN_PUMP": "Máy bơm tưới cây đã bật.",
    "TURN_OFF_GARDEN_PUMP": "Máy bơm tưới cây đã tắt.",
    "TURN_ON_ALARM_SIREN": "Còi báo động đã bật.",
    "TURN_OFF_ALARM_SIREN": "Còi báo động đã tắt.",
    "TURN_ON_SPEAKER_AMP": "Nguồn mạch loa PAM8403 đã bật.",
    "TURN_OFF_SPEAKER_AMP": "Nguồn mạch loa PAM8403 đã tắt.",
}


def get_rejection_speech_text(reason_code: str) -> str:
    """Trả về nội dung văn bản tiếng Việt của câu từ chối cố định dành cho giọng Aoede."""
    code = (reason_code or "").strip()
    if code in EXTENDED_TTS_SCRIPTS:
        return EXTENDED_TTS_SCRIPTS[code]
    if code in REJECTION_SCRIPTS:
        return REJECTION_SCRIPTS[code]
    low = code.lower()
    if any(
        k in low
        for k in (
            "safe_deny",
            "ask_repeat",
            "vad",
            "noise",
            "chưa rõ",
            "nói lại",
            "quá ngắn",
            "nói đè",
        )
    ):
        return FIXED_SAFE_DENY_REPEAT_PHRASE_VI
    return FIXED_REJECTION_PHRASE_VI


def _wrap_pcm24k_to_wav(pcm24k: bytes) -> bytes:
    """Đóng gói luồng PCM 24kHz 16-bit mono thành định dạng RIFF WAVE chuẩn."""
    aligned = pcm24k if len(pcm24k) % 2 == 0 else pcm24k[:-1]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(aligned)
    return buf.getvalue()


def _load_bundled_aoede_pcm24k(phrase: str) -> bytes:
    """Đọc bản thu âm chuẩn 24kHz của giọng Aoede (gemini-3.8-live) lưu trong backend/data/."""
    if phrase == FIXED_SAFE_DENY_REPEAT_PHRASE_VI:
        fname = "aoede_repeat_24k.wav"
        primary = _AOEDE_REPEAT_WAV_FILE
    elif phrase == FIXED_REJECTION_PHRASE_VI:
        fname = "aoede_rejection_24k.wav"
        primary = _AOEDE_REJECTION_WAV_FILE
    else:
        return b""
    wav_file = primary if primary.exists() else (_REPO_DATA_DIR / fname)
    if wav_file.exists():
        raw = wav_file.read_bytes()
        with wave.open(io.BytesIO(raw), "rb") as wf:
            return wf.readframes(wf.getnframes())
    return b""


@contextlib.contextmanager
def skip_live_tts_synthesis() -> Any:
    """Context manager yêu cầu synthesize_aoede_phrase_audio chỉ đọc cache RAM/SQLite, bỏ qua gọi Live khi miss."""
    tok = _SKIP_LIVE_TTS_CTX.set(True)
    try:
        yield
    finally:
        _SKIP_LIVE_TTS_CTX.reset(tok)


def _wsola_best_offset(
    seg_buf: np.ndarray,
    ref: np.ndarray,
    s0: int,
    s1: int,
    hs: int,
    sq_cs: np.ndarray | None = None,
) -> int:
    """Tìm vị trí ghép pha tối ưu theo tương quan chéo cục bộ trong khoảng tìm kiếm."""
    if s1 <= s0 or float(np.max(np.abs(ref))) < 1e-4:
        return (s0 + s1) // 2 if s1 >= s0 else s0
    search_slice = seg_buf[s0 : s1 + hs]
    if search_slice.size < hs:
        return s0
    views = np.lib.stride_tricks.sliding_window_view(search_slice, hs)
    dots = views @ ref
    if sq_cs is not None:
        energies = sq_cs[s0 + hs : s1 + hs + 1] - sq_cs[s0 : s1 + 1]
    else:
        energies = np.sum(views.astype(np.float64) ** 2, axis=1)
    scores = dots / np.sqrt(np.maximum(energies, 1e-9))
    return s0 + int(np.argmax(scores))


def trim_pcm24k_edge_silence(
    pcm_bytes: bytes,
    *,
    sample_rate: int = SAMPLE_RATE,
    keep_pad_ms: int = 20,
    trim_trailing: bool = True,
) -> bytes:
    """Cắt khoảng lặng thừa ở đầu/cuối luồng PCM16 24kHz, giữ lại đệm biên ngắn để không cụt âm."""
    aligned_len = len(pcm_bytes) & ~1
    if aligned_len < 2400:
        return pcm_bytes[:aligned_len]
    aligned = pcm_bytes[:aligned_len]
    samples = np.frombuffer(aligned, dtype=np.int16)
    peak = int(np.max(np.abs(samples.astype(np.int32))))
    if peak == 0:
        return aligned
    frame_len = max(1, sample_rate // 100)  # 10ms @ 24kHz = 240 samples
    n_frames = samples.size // frame_len
    if n_frames < 4:
        return aligned
    frames = samples[: n_frames * frame_len].reshape(n_frames, frame_len).astype(np.int32)
    frame_max = np.max(np.abs(frames), axis=1)
    abs_thr = min(140, max(12, int(peak * 0.025)))
    active = np.where(frame_max > abs_thr)[0]
    if active.size == 0:
        return aligned
    pad_frames = max(0, int(keep_pad_ms) // 10)
    start_idx = max(0, int(active[0]) - pad_frames) * frame_len
    end_idx = (
        min(samples.size, (int(active[-1]) + 1 + pad_frames) * frame_len)
        if trim_trailing
        else samples.size
    )
    if (end_idx - start_idx) * 2 < 2400:
        return aligned
    return samples[start_idx:end_idx].tobytes()


def accelerate_pcm24k_wsola(
    pcm_bytes: bytes,
    speed: float = AOEDE_TTS_SPEED,
    trim_silence: bool = True,
) -> bytes:
    """Tăng tốc luồng PCM16 24kHz bằng thuật toán WSOLA thuần NumPy (giữ nguyên cao độ & RMS)."""
    aligned_len = len(pcm_bytes) & ~1
    if aligned_len <= 0:
        return b""
    pcm_clean = pcm_bytes[:aligned_len]
    if trim_silence:
        pcm_clean = trim_pcm24k_edge_silence(pcm_clean, sample_rate=SAMPLE_RATE)
    spd = _parse_tts_speed(speed)
    if spd <= 1.001 or len(pcm_clean) < 2400:
        return pcm_clean

    x = (np.frombuffer(pcm_clean, dtype=np.int16).astype(np.float32)) / 32768.0
    n = x.size
    w = _WSOLA_WIN_SAMPLES
    hs = _WSOLA_HOP_SYNTH
    r = _WSOLA_SEARCH_RADIUS
    if n < w + r + hs:
        return pcm_clean

    ha = float(hs) * spd
    sq_cs = np.empty(n + 1, dtype=np.float64)
    sq_cs[0] = 0.0
    np.cumsum(x.astype(np.float64) ** 2, out=sq_cs[1:])

    out_chunks: list[np.ndarray] = [x[:hs]]
    prev_tail = x[hs:w]
    ola_tail = prev_tail * _WSOLA_HANN_WIN[hs:]
    in_pos = ha

    while int(round(in_pos)) + w <= n:
        nom = int(round(in_pos))
        s0 = max(0, nom - r)
        s1 = min(n - w, nom + r)
        if float(np.max(np.abs(prev_tail))) < 1e-4:
            chosen = max(s0, min(s1, nom))
        else:
            chosen = _wsola_best_offset(x, prev_tail, s0, s1, hs, sq_cs=sq_cs)
        blk = x[chosen : chosen + w]
        out_chunks.append(ola_tail + blk[:hs] * _WSOLA_HANN_WIN[:hs])
        prev_tail = blk[hs:w]
        ola_tail = prev_tail * _WSOLA_HANN_WIN[hs:]
        in_pos += ha

    rem_start = min(n, int(round(in_pos)))
    rem = x[rem_start:]
    if rem.size >= hs:
        out_chunks.append(ola_tail + rem[:hs] * _WSOLA_HANN_WIN[:hs])
        out_chunks.append(rem[hs:])
    elif rem.size > 0:
        tail = ola_tail.copy()
        tail[: rem.size] += rem * _WSOLA_HANN_WIN[: rem.size]
        out_chunks.append(tail)
    else:
        out_chunks.append(ola_tail)

    out_f32 = np.concatenate(out_chunks)
    pcm16 = np.clip(np.round(out_f32 * 32767.0), -32768, 32767).astype(np.int16)
    return pcm16.tobytes()


class StreamingPcmSpeedUp:
    """Bộ tăng tốc WSOLA theo từng chunk thời gian thực cho PCM16 24kHz (có flush sạch đuôi)."""

    def __init__(self, speed: float = AOEDE_TTS_SPEED, sample_rate: int = SAMPLE_RATE) -> None:
        self.speed = _parse_tts_speed(speed)
        self.sample_rate = int(sample_rate)
        self._bypass = self.speed <= 1.001
        self._byte_rem: bytes = b""
        self._buf: np.ndarray = np.empty(0, dtype=np.float32)
        self._started: bool = False
        self._in_pos: float = 0.0
        self._prev_tail: np.ndarray = np.empty(0, dtype=np.float32)
        self._ola_tail: np.ndarray = np.empty(0, dtype=np.float32)

    def reset(self) -> None:
        """Xóa toàn bộ trạng thái đệm khi kết thúc turn hoặc bị ngắt (barge-in/interrupted)."""
        self._byte_rem = b""
        self._buf = np.empty(0, dtype=np.float32)
        self._started = False
        self._in_pos = 0.0
        self._prev_tail = np.empty(0, dtype=np.float32)
        self._ola_tail = np.empty(0, dtype=np.float32)

    def has_pending(self) -> bool:
        """Trả về True nếu vẫn còn mẫu PCM đang đệm chờ phát hoặc flush."""
        return bool(self._byte_rem) or self._buf.size > 0 or self._ola_tail.size > 0

    def _run_hops(self, *, final_drain: bool) -> list[np.ndarray]:
        w = _WSOLA_WIN_SAMPLES
        hs = _WSOLA_HOP_SYNTH
        r = _WSOLA_SEARCH_RADIUS
        ha = float(hs) * self.speed
        out_chunks: list[np.ndarray] = []

        if not self._started:
            if self._buf.size < w:
                return out_chunks
            out_chunks.append(self._buf[:hs].copy())
            self._prev_tail = self._buf[hs:w].copy()
            self._ola_tail = self._prev_tail * _WSOLA_HANN_WIN[hs:]
            self._in_pos = ha
            self._started = True

        while self._started:
            nom = int(round(self._in_pos))
            needed = (nom + w) if final_drain else (nom + r + w)
            if self._buf.size < needed:
                break
            s0 = max(0, nom - r)
            s1 = min(self._buf.size - w, nom + r)
            if float(np.max(np.abs(self._prev_tail))) < 1e-4:
                chosen = max(s0, min(s1, nom))
            else:
                chosen = _wsola_best_offset(self._buf, self._prev_tail, s0, s1, hs)
            blk = self._buf[chosen : chosen + w]
            out_chunks.append(self._ola_tail + blk[:hs] * _WSOLA_HANN_WIN[:hs])
            self._prev_tail = blk[hs:w].copy()
            self._ola_tail = self._prev_tail * _WSOLA_HANN_WIN[hs:]
            self._in_pos += ha

            drop = max(0, int(round(self._in_pos)) - r)
            if drop > 0 and drop <= self._buf.size:
                self._buf = self._buf[drop:].copy()
                self._in_pos -= float(drop)

        return out_chunks

    def feed(self, pcm_bytes: bytes) -> bytes:
        """Nạp một chunk PCM16 24kHz và trả về ngay các khung đã tăng tốc."""
        if not pcm_bytes:
            return b""
        combined = self._byte_rem + pcm_bytes
        aligned_len = len(combined) & ~1
        self._byte_rem = combined[aligned_len:]
        if aligned_len <= 0:
            return b""
        aligned = combined[:aligned_len]
        if self._bypass:
            return aligned

        chunk_f32 = (np.frombuffer(aligned, dtype=np.int16).astype(np.float32)) / 32768.0
        self._buf = chunk_f32 if self._buf.size == 0 else np.concatenate((self._buf, chunk_f32))
        out_chunks = self._run_hops(final_drain=False)
        if not out_chunks:
            return b""
        out_f32 = np.concatenate(out_chunks)
        return np.clip(np.round(out_f32 * 32767.0), -32768, 32767).astype(np.int16).tobytes()

    def flush(self) -> bytes:
        """Xả toàn bộ mẫu còn lại trong bộ đệm khi turn_complete để không rơi rớt âm cuối."""
        if self._bypass:
            self._byte_rem = b""
            return b""
        out_chunks = self._run_hops(final_drain=True)
        hs = _WSOLA_HOP_SYNTH
        if not self._started:
            if self._buf.size > 0:
                out_chunks.append(self._buf)
        else:
            rem_start = max(0, min(self._buf.size, int(round(self._in_pos))))
            rem = self._buf[rem_start:]
            if rem.size >= hs:
                out_chunks.append(self._ola_tail + rem[:hs] * _WSOLA_HANN_WIN[:hs])
                if rem.size > hs:
                    out_chunks.append(rem[hs:])
            elif rem.size > 0:
                tail = self._ola_tail.copy()
                tail[: rem.size] += rem * _WSOLA_HANN_WIN[: rem.size]
                out_chunks.append(tail)
            elif self._ola_tail.size > 0:
                out_chunks.append(self._ola_tail)

        self.reset()
        if not out_chunks:
            return b""
        out_f32 = np.concatenate(out_chunks)
        return np.clip(np.round(out_f32 * 32767.0), -32768, 32767).astype(np.int16).tobytes()


def _create_live_client(clean_key: str, api_version: str = "v1beta") -> Any:
    """Khởi tạo GenAI Client với api_version='v1beta'/'v1alpha' (google-genai>=3.0 mặc định 'v1' gây 404 Live WS)."""
    try:
        return genai.Client(
            api_key=clean_key,
            http_options=types.HttpOptions(api_version=api_version),
        )
    except TypeError:
        return genai.Client(api_key=clean_key)


def _normalize_aoede_phrase(phrase: str) -> str:
    return " ".join((phrase or "").strip().split())


def _ram_cache_key(phrase_norm: str, speed: float = AOEDE_TTS_SPEED) -> str:
    spd = _parse_tts_speed(speed)
    if abs(spd - 1.0) <= 0.005:
        return phrase_norm
    return f"{phrase_norm}|spd={spd:.2f}"


def _ram_cache_get(
    target_phrase: str,
    norm_phrase: str,
    *,
    speed: float = AOEDE_TTS_SPEED,
) -> tuple[bytes, str, str]:
    spd = _parse_tts_speed(speed)
    keys = [_ram_cache_key(norm_phrase, spd)]
    if abs(spd - 1.0) <= 0.005 and target_phrase != norm_phrase:
        keys.append(target_phrase)
    for k in keys:
        pcm = _LIVE_AOEDE_SESSION_CACHE.get(k)
        if pcm:
            with contextlib.suppress(Exception):
                _LIVE_AOEDE_SESSION_CACHE.move_to_end(k)
            return pcm, _LIVE_AOEDE_SOURCE_CACHE.get(k, ""), _LIVE_AOEDE_MODEL_CACHE.get(k, "")
    return b"", "", ""


def _ram_cache_put(
    norm_phrase: str,
    pcm_bytes: bytes,
    source: str,
    model_id: str,
    *,
    speed: float = AOEDE_TTS_SPEED,
) -> None:
    if not norm_phrase or not pcm_bytes:
        return
    k = _ram_cache_key(norm_phrase, speed)
    _LIVE_AOEDE_SESSION_CACHE[k] = pcm_bytes
    _LIVE_AOEDE_SOURCE_CACHE[k] = source
    _LIVE_AOEDE_MODEL_CACHE[k] = model_id
    with contextlib.suppress(Exception):
        _LIVE_AOEDE_SESSION_CACHE.move_to_end(k)
    while len(_LIVE_AOEDE_SESSION_CACHE) > _AOEDE_RAM_CACHE_MAX:
        old_k, _ = _LIVE_AOEDE_SESSION_CACHE.popitem(last=False)
        _LIVE_AOEDE_SOURCE_CACHE.pop(old_k, None)
        _LIVE_AOEDE_MODEL_CACHE.pop(old_k, None)


def _aoede_cache_key(phrase_norm: str, speed: float = AOEDE_TTS_SPEED) -> str:
    spd = _parse_tts_speed(speed)
    if abs(spd - 1.0) <= 0.005:
        return hashlib.sha256(f"{AOEDE_VOICE_NAME}:{phrase_norm}".encode("utf-8")).hexdigest()
    return hashlib.sha256(f"{AOEDE_VOICE_NAME}:{phrase_norm}|v2_spd={spd:.2f}".encode("utf-8")).hexdigest()


def _resolve_aoede_db_path() -> pathlib.Path | None:
    if os.environ.get("SMARTHOME_DISABLE_SQLITE", "").strip() == "1":
        return None
    if os.environ.get("VERCEL", "").strip() == "1":
        return None
    if (
        os.environ.get("SMARTHOME_STATE_BACKEND", "").strip().lower() == "file"
        and not os.environ.get("SMARTHOME_SQLITE_PATH", "").strip()
    ):
        return None
    try:
        from backend.db_migrations import resolve_sqlite_db_path

        return resolve_sqlite_db_path()
    except Exception:
        return None


def _read_sqlite_aoede_cache(
    phrase: str,
    *,
    speed: float = AOEDE_TTS_SPEED,
) -> tuple[bytes, str]:
    db_path = _resolve_aoede_db_path()
    if db_path is None or not db_path.exists():
        return b"", ""
    norm = _normalize_aoede_phrase(phrase)
    if not norm:
        return b"", ""
    spd = _parse_tts_speed(speed)
    key = _aoede_cache_key(norm, speed=spd)
    conn = None
    try:
        from backend.db_migrations import open_wal_connection

        conn = open_wal_connection(db_path, readonly=True)
        if abs(spd - 1.0) <= 0.005:
            row = conn.execute(
                """
                SELECT pcm_bytes, model_id FROM aoede_audio_cache
                WHERE (cache_key = ? OR phrase_norm = ?)
                  AND voice_name = ?
                  AND (model_id = ? OR model_id = '' OR model_id = 'bundled_aoede')
                ORDER BY created_at DESC LIMIT 1
                """,
                (key, norm, AOEDE_VOICE_NAME, AOEDE_LIVE_MODEL),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT pcm_bytes, model_id FROM aoede_audio_cache
                WHERE cache_key = ?
                  AND voice_name = ?
                  AND (model_id = ? OR model_id = '' OR model_id = 'bundled_aoede')
                ORDER BY created_at DESC LIMIT 1
                """,
                (key, AOEDE_VOICE_NAME, AOEDE_LIVE_MODEL),
            ).fetchone()
            if row is not None and row["pcm_bytes"]:
                raw = bytes(row["pcm_bytes"])
                if len(raw) >= 1500:
                    return raw, str(row["model_id"] or "")
            base_key = _aoede_cache_key(norm, speed=1.0)
            base_row = conn.execute(
                """
                SELECT pcm_bytes, model_id FROM aoede_audio_cache
                WHERE cache_key = ?
                  AND voice_name = ?
                  AND (model_id = ? OR model_id = '' OR model_id = 'bundled_aoede')
                ORDER BY created_at DESC LIMIT 1
                """,
                (base_key, AOEDE_VOICE_NAME, AOEDE_LIVE_MODEL),
            ).fetchone()
            if base_row is not None and base_row["pcm_bytes"]:
                raw_base = bytes(base_row["pcm_bytes"])
                if len(raw_base) >= 1500:
                    fast_pcm = accelerate_pcm24k_wsola(raw_base, speed=spd, trim_silence=True)
                    if len(fast_pcm) >= 1500:
                        return fast_pcm, str(base_row["model_id"] or "")
            return b"", ""
        if row is not None and row["pcm_bytes"]:
            raw = bytes(row["pcm_bytes"])
            if len(raw) >= 1500:
                return raw, str(row["model_id"] or "")
    except Exception:
        pass
    finally:
        if conn is not None:
            with contextlib.suppress(Exception):
                conn.close()
    return b"", ""


def _write_sqlite_aoede_cache(
    phrase: str,
    pcm_bytes: bytes,
    model_id: str,
    *,
    speed: float = AOEDE_TTS_SPEED,
) -> None:
    if len(pcm_bytes) < 1500:
        return
    db_path = _resolve_aoede_db_path()
    if db_path is None or not db_path.exists():
        return
    norm = _normalize_aoede_phrase(phrase)
    if not norm:
        return
    key = _aoede_cache_key(norm, speed=speed)
    raw_model = str(model_id or "").strip()
    effective_model = "bundled_aoede" if raw_model == "bundled_aoede" else AOEDE_LIVE_MODEL
    conn = None
    try:
        from backend.db_migrations import (
            apply_schema_migrations,
            open_wal_connection,
            run_write_transaction,
        )

        conn = open_wal_connection(db_path, readonly=False)

        def _upsert(c: Any) -> None:
            c.execute(
                """
                INSERT INTO aoede_audio_cache (
                    cache_key, phrase_norm, voice_name, model_id, sample_rate, pcm_bytes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    phrase_norm = excluded.phrase_norm,
                    voice_name = excluded.voice_name,
                    model_id = excluded.model_id,
                    sample_rate = excluded.sample_rate,
                    pcm_bytes = excluded.pcm_bytes,
                    created_at = excluded.created_at
                """,
                (key, norm, AOEDE_VOICE_NAME, effective_model, SAMPLE_RATE, pcm_bytes, time.time()),
            )

        try:
            run_write_transaction(conn, _upsert)
        except Exception:
            apply_schema_migrations(conn)
            run_write_transaction(conn, _upsert)
    except Exception as exc:
        _LOGGER.debug("Skipping SQLite aoede_audio_cache write: %s", exc)
    finally:
        if conn is not None:
            with contextlib.suppress(Exception):
                conn.close()


def _load_last_working_aoede_model() -> str:
    db_path = _resolve_aoede_db_path()
    if db_path is None or not db_path.exists():
        return ""
    conn = None
    try:
        from backend.db_migrations import open_wal_connection

        conn = open_wal_connection(db_path, readonly=True)
        row = conn.execute(
            "SELECT model_id FROM aoede_audio_cache WHERE voice_name = ? AND model_id = ? ORDER BY created_at DESC LIMIT 1",
            (AOEDE_VOICE_NAME, AOEDE_LIVE_MODEL),
        ).fetchone()
        if row and row["model_id"]:
            return AOEDE_LIVE_MODEL
    except Exception:
        pass
    finally:
        if conn is not None:
            with contextlib.suppress(Exception):
                conn.close()
    return ""


def _build_aoede_live_config() -> Any:
    """Tạo cấu hình Gemini Live cho giọng Aoede đọc nhanh, rõ, đúng nguyên văn."""
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=AOEDE_VOICE_NAME)
            ),
        ),
        system_instruction=types.Content(
            parts=[
                types.Part(
                    text=(
                        "Bạn là giọng đọc Aoede của hệ thống Nhà thông minh. "
                        "Chỉ đọc nhanh vừa phải, rõ ràng, tự nhiên ĐÚNG NGUYÊN VĂN câu tiếng Việt, "
                        "không thêm từ."
                    )
                )
            ]
        ),
    )


def _prune_live_session_pool(current_loop: asyncio.AbstractEventLoop | None = None) -> None:
    """Dọn các slot session từ event loop đã đóng hoặc Client class đã bị monkeypatch."""
    client_cls = getattr(genai, "Client", None) if genai is not None else None
    stale_keys = [
        k
        for k, slot in list(_LIVE_SESSION_POOL.items())
        if slot.get("loop") is None
        or slot["loop"].is_closed()
        or (current_loop is not None and slot["loop"] is current_loop and slot.get("client_cls") is not client_cls)
    ]
    for k in stale_keys:
        _LIVE_SESSION_POOL.pop(k, None)


async def _discard_live_pool_slot(slot_key: str) -> None:
    slot = _LIVE_SESSION_POOL.pop(slot_key, None)
    if not slot:
        return
    ctx = slot.get("ctx")
    if ctx is not None:
        with contextlib.suppress(Exception):
            await asyncio.wait_for(ctx.__aexit__(None, None, None), timeout=1.0)


async def close_aoede_live_session_pool() -> None:
    """Đóng sạch toàn bộ phiên Gemini Live đang giữ trong pool (gọi khi tắt server)."""
    loop = None
    with contextlib.suppress(RuntimeError):
        loop = asyncio.get_running_loop()
    for k in list(_LIVE_SESSION_POOL.keys()):
        slot = _LIVE_SESSION_POOL.get(k)
        if slot is None:
            continue
        if loop is not None and slot.get("loop") is loop:
            await _discard_live_pool_slot(k)
        else:
            _LIVE_SESSION_POOL.pop(k, None)


def _build_aoede_model_attempts() -> list[tuple[str, str, bool]]:
    """Chỉ cho phép duy nhất model Aoede chuẩn (gemini-3.8-live), không fallback sang model/giọng khác."""
    api_ver = _WORKING_AOEDE_API_VERSION or "v1beta"
    use_cc = _WORKING_AOEDE_USE_CLIENT_CONTENT if _WORKING_AOEDE_LIVE_MODEL == AOEDE_LIVE_MODEL else False
    attempts: list[tuple[str, str, bool]] = [(AOEDE_LIVE_MODEL, api_ver, use_cc)]
    if (AOEDE_LIVE_MODEL, "v1beta", False) not in attempts:
        attempts.append((AOEDE_LIVE_MODEL, "v1beta", False))
    return attempts


async def _send_aoede_turn_prompt(
    session: Any,
    prompt_text: str,
    *,
    use_client_content: bool,
) -> None:
    if use_client_content:
        try:
            await session.send_client_content(
                turns=[
                    types.Content(
                        role="user",
                        parts=[types.Part(text=prompt_text)],
                    )
                ],
                turn_complete=True,
            )
        except (TypeError, AttributeError):
            await session.send_realtime_input(text=prompt_text)
    else:
        try:
            await session.send_realtime_input(text=prompt_text)
        except (TypeError, AttributeError):
            await session.send_client_content(
                turns=[
                    types.Content(
                        role="user",
                        parts=[types.Part(text=prompt_text)],
                    )
                ],
                turn_complete=True,
            )


async def _iter_aoede_raw_turn_chunks(
    *,
    phrase: str,
    api_key: str,
    per_attempt_timeout: float = 4.5,
) -> AsyncIterator[tuple[bytes, str]]:
    """Stream từng chunk PCM24k thô từ phiên Gemini Live Aoede có tái sử dụng kết nối (pool)."""
    global _WORKING_AOEDE_LIVE_MODEL, _WORKING_AOEDE_API_VERSION, _WORKING_AOEDE_USE_CLIENT_CONTENT
    if genai is None or types is None:
        raise RuntimeError("google-genai SDK is not installed")

    clean_key = (api_key or "").strip().strip('"').strip("'").strip()
    if not clean_key:
        raise RuntimeError("GEMINI_API_KEY is empty")

    loop = asyncio.get_running_loop()
    _prune_live_session_pool(loop)

    cfg = _build_aoede_live_config()
    prompt_text = f'Chỉ đọc đúng nguyên văn, không thêm từ: "{phrase}"'
    key_hash = hashlib.sha256(clean_key.encode("utf-8")).hexdigest()[:16]
    attempts = _build_aoede_model_attempts()
    tried: set[tuple[str, str, bool]] = set()
    last_exc: Exception | None = None
    idx = 0

    while idx < len(attempts):
        cand_model, api_ver, use_cc = attempts[idx]
        idx += 1
        if (cand_model, api_ver, use_cc) in tried or (cand_model, api_ver) in _REJECTED_AOEDE_MODELS:
            continue
        tried.add((cand_model, api_ver, use_cc))

        slot_key = f"{id(loop)}:{id(genai.Client)}:{api_ver}:{cand_model}:{key_hash}"
        attempt_timeout = max(0.5, float(per_attempt_timeout))

        # Tối đa 2 lần thử trên 1 candidate: lần 1 thử session đang ấm trong pool (nếu có),
        # nếu session cũ rớt/hết hạn thì mở kết nối mới ngay.
        for conn_try in range(2):
            slot = _LIVE_SESSION_POOL.get(slot_key)
            used_pooled = False
            if slot is not None:
                idle_sec = time.monotonic() - float(slot.get("last_used", 0.0))
                if idle_sec > 45.0 or int(slot.get("turns", 0)) >= 12:
                    await _discard_live_pool_slot(slot_key)
                    slot = None
            if slot is None:
                client = _create_live_client(clean_key, api_version=api_ver)
                slot = {
                    "loop": loop,
                    "client_cls": genai.Client,
                    "client": client,
                    "ctx": None,
                    "session": None,
                    "lock": asyncio.Lock(),
                    "turns": 0,
                    "last_used": time.monotonic(),
                }
                _LIVE_SESSION_POOL[slot_key] = slot
            else:
                used_pooled = True

            emitted_bytes = 0
            turn_completed = False
            try:
                async with slot["lock"]:
                    if slot["session"] is None:
                        ctx = slot["client"].aio.live.connect(model=cand_model, config=cfg)
                        session = await asyncio.wait_for(ctx.__aenter__(), timeout=attempt_timeout)
                        slot["ctx"] = ctx
                        slot["session"] = session
                        slot["turns"] = 0
                    else:
                        session = slot["session"]

                    await asyncio.wait_for(
                        _send_aoede_turn_prompt(session, prompt_text, use_client_content=use_cc),
                        timeout=attempt_timeout,
                    )

                    turn_start_t = loop.time()
                    first_byte_deadline = turn_start_t + attempt_timeout
                    max_turn_deadline = turn_start_t + max(14.0, attempt_timeout * 3.0)
                    chunk_idle_timeout = 2.5
                    stream_idle_stopped = False
                    while True:
                        saw_msg = False
                        turn_done = False
                        turn_iter = session.receive()

                        async def _next_msg(it: Any) -> Any:
                            return await it.__anext__()

                        while True:
                            now_t = loop.time()
                            if emitted_bytes == 0:
                                rem_t = first_byte_deadline - now_t
                                if rem_t <= 0.0:
                                    raise asyncio.TimeoutError(f"Aoede live timeout on {cand_model}")
                            else:
                                rem_turn = max_turn_deadline - now_t
                                if rem_turn <= 0.0:
                                    stream_idle_stopped = True
                                    break
                                rem_t = min(chunk_idle_timeout, rem_turn)
                            try:
                                msg = await asyncio.wait_for(_next_msg(turn_iter), timeout=rem_t)
                            except StopAsyncIteration:
                                break
                            except asyncio.TimeoutError:
                                if emitted_bytes >= 2400:
                                    stream_idle_stopped = True
                                    break
                                raise
                            saw_msg = True
                            got_inline_audio = False
                            sc = getattr(msg, "server_content", None)
                            if sc is not None:
                                mt = getattr(sc, "model_turn", None)
                                if mt and getattr(mt, "parts", None):
                                    for part in mt.parts:
                                        inl = getattr(part, "inline_data", None)
                                        if inl and getattr(inl, "data", None):
                                            chunk_b = bytes(inl.data)
                                            if chunk_b:
                                                emitted_bytes += len(chunk_b)
                                                yield chunk_b, cand_model
                                            got_inline_audio = True
                                if getattr(sc, "turn_complete", False):
                                    turn_done = True
                                    break
                            msg_data = getattr(msg, "data", None)
                            if msg_data and not got_inline_audio:
                                chunk_b = bytes(msg_data)
                                if chunk_b:
                                    emitted_bytes += len(chunk_b)
                                    yield chunk_b, cand_model
                        if turn_done or not saw_msg or stream_idle_stopped:
                            turn_completed = turn_done or emitted_bytes >= 2400
                            break

                    if emitted_bytes < 2400:
                        raise RuntimeError(
                            f"Live model {cand_model} ({api_ver}) returned insufficient audio ({emitted_bytes} bytes)"
                        )
                    slot["turns"] = int(slot.get("turns", 0)) + 1
                    slot["last_used"] = time.monotonic()
                    _WORKING_AOEDE_LIVE_MODEL = cand_model
                    _WORKING_AOEDE_API_VERSION = api_ver
                    _WORKING_AOEDE_USE_CLIENT_CONTENT = use_cc
                    return
            except Exception as exc:
                await _discard_live_pool_slot(slot_key)
                if emitted_bytes >= 2400:
                    _WORKING_AOEDE_LIVE_MODEL = cand_model
                    _WORKING_AOEDE_API_VERSION = api_ver
                    _WORKING_AOEDE_USE_CLIENT_CONTENT = use_cc
                    _LOGGER.info(
                        "Aoede live stream completed with %d bytes before tail exception on %s (%s): %s",
                        emitted_bytes,
                        cand_model,
                        type(exc).__name__,
                        str(exc).replace(clean_key, "***")[:120],
                    )
                    return
                err_msg = str(exc).replace(clean_key, "***")
                err_low = err_msg.lower()
                is_transient = (
                    isinstance(exc, (TimeoutError, asyncio.TimeoutError))
                    or "1000" in err_msg
                    or "1001" in err_msg
                    or ("1008" in err_msg and "404" not in err_low and "not found" not in err_low)
                )
                if emitted_bytes == 0 and conn_try == 0 and (used_pooled or is_transient):
                    continue
                last_exc = exc
                _LOGGER.warning(
                    "Aoede live attempt failed on %s (%s, cc=%s, %s): %s",
                    cand_model,
                    api_ver,
                    use_cc,
                    type(exc).__name__,
                    err_msg[:180],
                )
                is_model_rejected = any(
                    tok in err_low
                    for tok in ("404", "1007", "1008", "not found", "not_found", "unsupported", "invalid argument")
                )
                if is_model_rejected and cand_model != AOEDE_LIVE_MODEL:
                    _REJECTED_AOEDE_MODELS.add((cand_model, api_ver))
                is_timeout_or_short = (
                    isinstance(exc, (TimeoutError, asyncio.TimeoutError))
                    or "insufficient audio" in err_msg.lower()
                )
                if (
                    cand_model.startswith("gemini-3.")
                    and not use_cc
                    and (is_timeout_or_short or "1007" in err_msg.lower() or "invalid argument" in err_msg.lower())
                    and "404" not in err_msg.lower()
                    and "1008" not in err_msg.lower()
                    and (cand_model, api_ver, True) not in tried
                ):
                    attempts.insert(idx, (cand_model, api_ver, True))
                if api_ver == "v1beta" and is_model_rejected and (cand_model, "v1alpha", use_cc) not in tried:
                    attempts.append((cand_model, "v1alpha", use_cc))
                break
            finally:
                if not turn_completed and emitted_bytes > 0:
                    await _discard_live_pool_slot(slot_key)

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("No Aoede live model candidates configured")


async def _fetch_live_aoede_pcm24k(
    phrase: str,
    api_key: str,
    *,
    per_attempt_timeout: float = 4.5,
    speed: float = AOEDE_TTS_SPEED,
) -> bytes:
    """Gọi trực tiếp Gemini Live (gemini-3.8-live duy nhất giọng 'Aoede') tạo PCM 24kHz đã tăng tốc."""
    chunks: list[bytes] = []
    async for chunk_b, _model in _iter_aoede_raw_turn_chunks(
        phrase=phrase,
        api_key=api_key,
        per_attempt_timeout=per_attempt_timeout,
    ):
        chunks.append(chunk_b)
    pcm = b"".join(chunks)
    if len(pcm) % 2 != 0:
        pcm = pcm[:-1]
    if len(pcm) < 2400:
        raise RuntimeError(f"Live model returned insufficient audio ({len(pcm)} bytes)")
    return accelerate_pcm24k_wsola(pcm, speed=speed, trim_silence=True)


async def _invoke_live_aoede_fetch(
    phrase: str,
    api_key: str,
    *,
    per_attempt_timeout: float,
    speed: float = AOEDE_TTS_SPEED,
) -> bytes:
    """Invoke _fetch_live_aoede_pcm24k while preserving compatibility with 2-arg monkeypatch fakes."""
    fn = _fetch_live_aoede_pcm24k
    try:
        params = inspect.signature(fn).parameters
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        accepts_timeout = "per_attempt_timeout" in params or has_varkw
        accepts_speed = "speed" in params or has_varkw
    except (TypeError, ValueError):
        accepts_timeout = False
        accepts_speed = False
    kwargs: dict[str, Any] = {}
    if accepts_timeout:
        kwargs["per_attempt_timeout"] = per_attempt_timeout
    if accepts_speed:
        kwargs["speed"] = speed
    if kwargs:
        return await fn(phrase, api_key, **kwargs)
    return await fn(phrase, api_key)


def _resolve_live_api_key() -> tuple[str, bool]:
    is_offline = (
        os.environ.get("SIMULATOR_OFFLINE_SANDBOX", "").strip() == "1"
        or bool(os.environ.get("PYTEST_CURRENT_TEST"))
    )
    raw_api_key = (
        os.environ.get("GEMINI_API_KEY", "")
        or os.environ.get("GOOGLE_API_KEY", "")
    )
    if not raw_api_key and not is_offline:
        with contextlib.suppress(Exception):
            from backend.api.deps import load_key

            raw_api_key = load_key()
    return raw_api_key.strip().strip('"').strip("'").strip(), is_offline


async def _background_warm_phrase(phrase: str, api_key: str) -> None:
    norm = _normalize_aoede_phrase(phrase)
    if not norm or norm in _WARMING_PHRASES:
        return
    _WARMING_PHRASES.add(norm)
    try:
        live_pcm = await asyncio.wait_for(
            _invoke_live_aoede_fetch(norm, api_key, per_attempt_timeout=8.0, speed=AOEDE_TTS_SPEED),
            timeout=10.0,
        )
        if len(live_pcm) >= 1500:
            model_id = _WORKING_AOEDE_LIVE_MODEL or AOEDE_LIVE_MODEL
            _ram_cache_put(norm, live_pcm, "gemini_live_aoede", model_id, speed=AOEDE_TTS_SPEED)
            _write_sqlite_aoede_cache(norm, live_pcm, model_id, speed=AOEDE_TTS_SPEED)
    except Exception:
        pass
    finally:
        _WARMING_PHRASES.discard(norm)


def schedule_aoede_background_warm(phrase: str) -> None:
    """Lên lịch tổng hợp trước câu thoại Aoede chạy nền nếu đang online và chưa có trong cache."""
    norm = _normalize_aoede_phrase(phrase)
    if not norm or norm in _WARMING_PHRASES:
        return
    ram_pcm, _src, _mdl = _ram_cache_get(phrase, norm, speed=AOEDE_TTS_SPEED)
    if ram_pcm:
        return
    if (
        os.environ.get("SIMULATOR_OFFLINE_SANDBOX", "").strip() == "1"
        or bool(os.environ.get("PYTEST_CURRENT_TEST"))
        or os.environ.get("SMARTHOME_SKIP_PREWARM", "").strip() == "1"
    ):
        return
    existing, db_model = _read_sqlite_aoede_cache(norm, speed=AOEDE_TTS_SPEED)
    if len(existing) >= 1500:
        src = "gemini_live_aoede" if db_model != "bundled_aoede" else "bundled_aoede_wav"
        _ram_cache_put(norm, existing, src, db_model or AOEDE_LIVE_MODEL, speed=AOEDE_TTS_SPEED)
        return
    api_key, is_offline = _resolve_live_api_key()
    if is_offline or not api_key:
        return
    with contextlib.suppress(RuntimeError):
        loop = asyncio.get_running_loop()
        loop.create_task(_background_warm_phrase(norm, api_key))


async def stream_aoede_phrase_chunks(
    phrase: str,
    *,
    speed: float = AOEDE_TTS_SPEED,
    interactive_budget_sec: float = 6.0,
) -> AsyncIterator[dict[str, Any]]:
    """Stream từng chunk PCM16 24kHz giọng Aoede (đã WSOLA tăng tốc) ngay khi có âm thanh."""
    clean_phrase = (phrase or "").strip()
    target_phrase = clean_phrase or FIXED_REJECTION_PHRASE_VI
    norm_phrase = _normalize_aoede_phrase(target_phrase)
    spd = _parse_tts_speed(speed)

    pcm24k, audio_source, audio_model = _ram_cache_get(target_phrase, norm_phrase, speed=spd)
    if not pcm24k:
        db_pcm, db_model = _read_sqlite_aoede_cache(norm_phrase, speed=spd)
        if len(db_pcm) >= 1500:
            pcm24k = db_pcm
            audio_model = db_model or _WORKING_AOEDE_LIVE_MODEL or "gemini-3.8-live"
            audio_source = "gemini_live_aoede" if audio_model != "bundled_aoede" else "bundled_aoede_wav"
            _ram_cache_put(norm_phrase, pcm24k, audio_source, audio_model, speed=spd)

    if pcm24k:
        _LOGGER.info(
            "Aoede stream cache hit (voice=%s, model=%s, source=%s, bytes=%d)",
            AOEDE_VOICE_NAME,
            audio_model or AOEDE_LIVE_MODEL,
            audio_source or "gemini_live_aoede",
            len(pcm24k),
        )
        yield {
            "pcm24k_bytes": pcm24k,
            "pcm24k_b64": base64.b64encode(pcm24k).decode("ascii"),
            "audio_sample_rate": SAMPLE_RATE,
            "audio_voice": AOEDE_VOICE_NAME,
            "voice_name": AOEDE_VOICE_NAME,
            "audio_source": audio_source or "gemini_live_aoede",
            "audio_model": audio_model or AOEDE_LIVE_MODEL,
            "is_final": True,
        }
        return

    api_key, is_offline = _resolve_live_api_key()
    if api_key and not is_offline:
        speeder = StreamingPcmSpeedUp(speed=spd, sample_rate=SAMPLE_RATE)
        out_buf = bytearray()
        all_emitted: list[bytes] = []
        used_model = ""
        first_chunk_trimmed = False
        min_emit_bytes = 5760  # ~120ms @ 24kHz PCM16 mono
        try:
            async for raw_chunk, cand_model in _iter_aoede_raw_turn_chunks(
                phrase=target_phrase,
                api_key=api_key,
                per_attempt_timeout=min(5.0, max(1.0, float(interactive_budget_sec))),
            ):
                used_model = cand_model
                fast_chunk = speeder.feed(raw_chunk)
                if not fast_chunk:
                    continue
                out_buf.extend(fast_chunk)
                if len(out_buf) >= min_emit_bytes:
                    piece = bytes(out_buf)
                    out_buf.clear()
                    if not first_chunk_trimmed:
                        piece = trim_pcm24k_edge_silence(piece, sample_rate=SAMPLE_RATE, trim_trailing=False)
                        first_chunk_trimmed = True
                    if piece:
                        all_emitted.append(piece)
                        yield {
                            "pcm24k_bytes": piece,
                            "pcm24k_b64": base64.b64encode(piece).decode("ascii"),
                            "audio_sample_rate": SAMPLE_RATE,
                            "audio_voice": AOEDE_VOICE_NAME,
                            "voice_name": AOEDE_VOICE_NAME,
                            "audio_source": "gemini_live_aoede",
                            "audio_model": used_model or AOEDE_LIVE_MODEL,
                            "is_final": False,
                        }

            tail_fast = speeder.flush()
            if tail_fast:
                out_buf.extend(tail_fast)
            final_piece = bytes(out_buf)
            out_buf.clear()
            if final_piece:
                final_piece = trim_pcm24k_edge_silence(
                    final_piece,
                    sample_rate=SAMPLE_RATE,
                    trim_trailing=True,
                )
            if final_piece:
                all_emitted.append(final_piece)
            full_pcm = b"".join(all_emitted)
            if len(full_pcm) >= 1500:
                model_id = used_model or _WORKING_AOEDE_LIVE_MODEL or AOEDE_LIVE_MODEL
                _ram_cache_put(norm_phrase, full_pcm, "gemini_live_aoede", model_id, speed=spd)
                _write_sqlite_aoede_cache(norm_phrase, full_pcm, model_id, speed=spd)
                yield {
                    "pcm24k_bytes": final_piece,
                    "pcm24k_b64": base64.b64encode(final_piece).decode("ascii") if final_piece else "",
                    "audio_sample_rate": SAMPLE_RATE,
                    "audio_voice": AOEDE_VOICE_NAME,
                    "voice_name": AOEDE_VOICE_NAME,
                    "audio_source": "gemini_live_aoede",
                    "audio_model": model_id,
                    "is_final": True,
                }
                return
        except Exception as exc:
            err_msg = str(exc).replace(api_key, "***")
            _LOGGER.warning("Aoede streaming audio synthesis failed (%s): %s", type(exc).__name__, err_msg[:180])

    raw_bundled = _load_bundled_aoede_pcm24k(target_phrase)
    if raw_bundled:
        bundled_fast = accelerate_pcm24k_wsola(raw_bundled, speed=spd, trim_silence=True)
        if bundled_fast:
            if target_phrase in (FIXED_REJECTION_PHRASE_VI, FIXED_SAFE_DENY_REPEAT_PHRASE_VI):
                _ram_cache_put(norm_phrase, bundled_fast, "bundled_aoede_wav", "bundled_aoede", speed=spd)
            _LOGGER.info(
                "Aoede stream bundled WAV (voice=%s, model=bundled_aoede, source=bundled_aoede_wav, bytes=%d)",
                AOEDE_VOICE_NAME,
                len(bundled_fast),
            )
            yield {
                "pcm24k_bytes": bundled_fast,
                "pcm24k_b64": base64.b64encode(bundled_fast).decode("ascii"),
                "audio_sample_rate": SAMPLE_RATE,
                "audio_voice": AOEDE_VOICE_NAME,
                "voice_name": AOEDE_VOICE_NAME,
                "audio_source": "bundled_aoede_wav",
                "audio_model": "bundled_aoede",
                "is_final": True,
            }
            return

    yield {
        "pcm24k_bytes": b"",
        "pcm24k_b64": "",
        "audio_sample_rate": SAMPLE_RATE,
        "audio_voice": AOEDE_VOICE_NAME,
        "voice_name": AOEDE_VOICE_NAME,
        "audio_source": "none",
        "audio_model": None,
        "is_final": True,
    }


async def synthesize_aoede_phrase_audio(
    phrase: str,
    *,
    allow_live_refresh: bool = True,
    interactive_budget_sec: float = 5.5,
    speed: float = AOEDE_TTS_SPEED,
) -> dict[str, Any]:
    """Trả về gói âm thanh PCM16 24kHz & WAV chuẩn của duy nhất giọng Aoede (Gemini Live) kèm RAM/SQLite cache."""
    clean_phrase = (phrase or "").strip()
    target_phrase = clean_phrase or FIXED_REJECTION_PHRASE_VI
    norm_phrase = _normalize_aoede_phrase(target_phrase)
    spd = _parse_tts_speed(speed)

    pcm24k, audio_source, audio_model = _ram_cache_get(target_phrase, norm_phrase, speed=spd)

    if not pcm24k:
        db_pcm, db_model = _read_sqlite_aoede_cache(norm_phrase, speed=spd)
        if len(db_pcm) >= 1500:
            pcm24k = db_pcm
            audio_model = db_model or _WORKING_AOEDE_LIVE_MODEL or "gemini-3.8-live"
            audio_source = "gemini_live_aoede" if audio_model != "bundled_aoede" else "bundled_aoede_wav"
            _ram_cache_put(norm_phrase, pcm24k, audio_source, audio_model, speed=spd)

    api_key, is_offline = _resolve_live_api_key()
    skip_live = bool(_SKIP_LIVE_TTS_CTX.get())
    if not pcm24k and allow_live_refresh and not skip_live and api_key and not is_offline:
        try:
            budget = max(0.8, float(interactive_budget_sec))
            live_pcm = await asyncio.wait_for(
                _invoke_live_aoede_fetch(
                    target_phrase,
                    api_key,
                    per_attempt_timeout=min(4.5, budget),
                    speed=spd,
                ),
                timeout=budget,
            )
            if len(live_pcm) >= 1500:
                pcm24k = live_pcm
                audio_source = "gemini_live_aoede"
                audio_model = _WORKING_AOEDE_LIVE_MODEL or AOEDE_LIVE_MODEL
                _ram_cache_put(norm_phrase, pcm24k, audio_source, audio_model, speed=spd)
                _write_sqlite_aoede_cache(norm_phrase, pcm24k, audio_model, speed=spd)
        except Exception as exc:
            err_msg = str(exc)
            if api_key:
                err_msg = err_msg.replace(api_key, "***")
            _LOGGER.warning("Aoede live audio synthesis failed (%s): %s", type(exc).__name__, err_msg[:180])
            if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
                with contextlib.suppress(RuntimeError):
                    asyncio.create_task(_background_warm_phrase(target_phrase, api_key))
            pcm24k = b""

    if not pcm24k and not skip_live:
        raw_bundled = _load_bundled_aoede_pcm24k(target_phrase)
        if raw_bundled:
            pcm24k = accelerate_pcm24k_wsola(raw_bundled, speed=spd, trim_silence=True)
            audio_source = "bundled_aoede_wav"
            audio_model = "bundled_aoede"
            if target_phrase in (
                FIXED_REJECTION_PHRASE_VI,
                FIXED_SAFE_DENY_REPEAT_PHRASE_VI,
            ):
                _ram_cache_put(norm_phrase, pcm24k, audio_source, "bundled_aoede", speed=spd)
        else:
            audio_source = "none"
            audio_model = ""
    elif not pcm24k:
        audio_source = "deferred_stream"
        audio_model = ""

    if pcm24k:
        _LOGGER.info(
            "Aoede phrase ready (voice=%s, model=%s, source=%s, bytes=%d)",
            AOEDE_VOICE_NAME,
            audio_model or AOEDE_LIVE_MODEL,
            audio_source or "gemini_live_aoede",
            len(pcm24k),
        )

    wav24k = _wrap_pcm24k_to_wav(pcm24k) if pcm24k else b""
    pcm_b64 = base64.b64encode(pcm24k).decode("ascii") if pcm24k else ""
    wav_b64 = base64.b64encode(wav24k).decode("ascii") if wav24k else ""
    return {
        "pcm24k_bytes": pcm24k,
        "wav24k_bytes": wav24k,
        "pcm24k_b64": pcm_b64,
        "pcm_b64": pcm_b64,
        "audio_wav_b64": wav_b64,
        "audio_b64": wav_b64,
        "audio_sample_rate": SAMPLE_RATE,
        "audio_voice": AOEDE_VOICE_NAME,
        "voice_name": AOEDE_VOICE_NAME,
        "audio_source": audio_source or "none",
        "audio_model": (audio_model or AOEDE_LIVE_MODEL) if pcm24k else None,
        "play_audio": bool(pcm_b64),
        "audio_mime_type": "audio/wav",
    }


def build_aoede_http_audio_fields(bundle: dict[str, Any]) -> dict[str, Any]:
    """Trích xuất các trường JSON an toàn từ kết quả synthesize_aoede_phrase_audio cho phản hồi HTTP."""
    pcm_b64 = str(bundle.get("pcm_b64") or "")
    fields: dict[str, Any] = {
        "pcm24k_b64": str(bundle.get("pcm24k_b64") or ""),
        "pcm_b64": pcm_b64,
        "audio_wav_b64": str(bundle.get("audio_wav_b64") or ""),
        "audio_b64": str(bundle.get("audio_b64") or ""),
        "audio_sample_rate": int(bundle.get("audio_sample_rate") or SAMPLE_RATE),
        "audio_voice": str(bundle.get("audio_voice") or AOEDE_VOICE_NAME),
        "voice_name": str(bundle.get("voice_name") or AOEDE_VOICE_NAME),
        "audio_source": str(bundle.get("audio_source") or ("gemini_live_aoede" if pcm_b64 else "none")),
        "play_audio": bool(bundle.get("play_audio", bool(pcm_b64))),
        "audio_mime_type": str(bundle.get("audio_mime_type") or "audio/wav"),
    }
    if bundle.get("audio_model"):
        fields["audio_model"] = str(bundle["audio_model"])
    return fields


async def prewarm_aoede_common_phrases() -> int:
    """Làm ấm trước bộ câu thoại Aoede phổ biến vào RAM & SQLite WAL cache khi server khởi động."""
    if (
        os.environ.get("PYTEST_CURRENT_TEST")
        or os.environ.get("SIMULATOR_OFFLINE_SANDBOX", "").strip() == "1"
        or os.environ.get("SMARTHOME_SKIP_PREWARM", "").strip() == "1"
    ):
        return 0
    phrases: list[str] = [
        FIXED_REJECTION_PHRASE_VI,
        FIXED_SAFE_DENY_REPEAT_PHRASE_VI,
        "Chào bạn, tôi nghe.",
        "Bạn cần điều khiển gì?",
        "Xin chào, tôi có thể giúp gì cho bạn?",
        "Đã xác nhận. Xong rồi.",
        "Đã hủy.",
        "Tôi chưa nghe rõ lệnh, bạn nói lại rõ hơn.",
        "Bạn muốn bật hoặc tắt thiết bị nào?",
        "Xin lỗi, thiết bị này không có trong hệ thống.",
        "Khách chỉ được bật tắt thiết bị thôi.",
        "Chỉ chủ nhà cấp 1 mới có quyền thực hiện lệnh này.",
        "Bạn muốn khôi phục cài đặt gốc? Nói 'có' để xác nhận.",
        "Đã khôi phục cài đặt gốc.",
        "Bạn muốn xóa toàn bộ lệnh? Nói 'có' để xác nhận.",
        "Đã xóa toàn bộ lệnh.",
        "Đã mở cửa chính.",
        "Cửa chính đang mở rồi.",
        "Đã đóng cửa chính.",
        "Cửa chính đang đóng rồi.",
        "Đã khóa cửa chính.",
        "Đã bật đèn phòng khách.",
        "Đèn phòng khách đang bật rồi.",
        "Đã tắt đèn phòng khách.",
        "Đèn phòng khách đang tắt rồi.",
        "Đã bật đèn phòng ngủ.",
        "Đèn phòng ngủ đang bật rồi.",
        "Đã tắt đèn phòng ngủ.",
        "Đèn phòng ngủ đang tắt rồi.",
        "Đã bật máy bơm tưới cây.",
        "Máy bơm tưới cây đang bật rồi.",
        "Đã tắt máy bơm tưới cây.",
        "Máy bơm tưới cây đang tắt rồi.",
        "Đã bật còi báo động.",
        "Còi báo động đang bật rồi.",
        "Đã tắt còi báo động.",
        "Còi báo động đang tắt rồi.",
        "Đã bật nguồn mạch loa.",
        "Nguồn mạch loa đang bật rồi.",
        "Đã tắt nguồn mạch loa.",
        "Nguồn mạch loa đang tắt rồi.",
        "Đã bật tất cả thiết bị.",
        "Đã tắt tất cả thiết bị.",
        "Đã bật hết đèn.",
        "Đã tắt hết đèn.",
        "Đã bật tất cả đèn.",
        "Đã tắt tất cả đèn.",
        "5 giây nữa sẽ tắt đèn phòng khách.",
        "5 phút nữa sẽ tắt đèn phòng khách.",
        "5 phút nữa sẽ tắt đèn phòng ngủ.",
        "10 phút nữa sẽ tắt đèn phòng khách.",
    ]
    for p in EXTENDED_TTS_SCRIPTS.values():
        if p not in phrases:
            phrases.append(p)

    sem = asyncio.Semaphore(1)

    async def _warm_one(phrase: str) -> int:
        norm = _normalize_aoede_phrase(phrase)
        if not norm:
            return 0
        ram_hit, _src, _mdl = _ram_cache_get(phrase, norm, speed=AOEDE_TTS_SPEED)
        if ram_hit:
            return 0
        existing, db_model = _read_sqlite_aoede_cache(norm, speed=AOEDE_TTS_SPEED)
        if len(existing) >= 1500:
            src = "gemini_live_aoede" if db_model != "bundled_aoede" else "bundled_aoede_wav"
            _ram_cache_put(norm, existing, src, db_model or AOEDE_LIVE_MODEL, speed=AOEDE_TTS_SPEED)
            return 0
        async with sem:
            for _ in range(30):
                active_mic = False
                with contextlib.suppress(Exception):
                    from backend.api.deps import _ACTIVE_BRIDGES

                    active_mic = any(
                        getattr(br, "mic_utterance_active", False)
                        for br in list(_ACTIVE_BRIDGES)
                        if not getattr(br, "_closed", False)
                    )
                if not active_mic:
                    break
                await asyncio.sleep(1.0)
            try:
                res = await synthesize_aoede_phrase_audio(
                    norm,
                    allow_live_refresh=True,
                    interactive_budget_sec=9.0,
                    speed=AOEDE_TTS_SPEED,
                )
                if res.get("pcm24k_b64") and res.get("audio_source") == "gemini_live_aoede":
                    return 1
            except Exception:
                pass
        return 0

    results = await asyncio.gather(*(_warm_one(p) for p in phrases), return_exceptions=True)
    return sum(r for r in results if isinstance(r, int))
