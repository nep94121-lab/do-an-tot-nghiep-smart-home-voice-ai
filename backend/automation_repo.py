"""SQLite repository for timers, Asia/Saigon schedules, linked automation rules, and custom scenes."""

from __future__ import annotations

import datetime
import json
import pathlib
import re
import sqlite3
import time
import unicodedata
import uuid
from typing import Any
from zoneinfo import ZoneInfo

from backend.auth.tier_permissions import DEVICE_LABELS_VI, can_control_device
from backend.database_sqlite import (
    _DB_LOCK,
    _active_db_path,
    get_connection,
    init_sqlite_database,
)
from backend.db_migrations import role_for_tier, run_write_transaction
from backend.engine.constants_and_time import (
    ACTION_TO_STATE,
    ACTION_VI_LABEL,
    DEFAULT_DEVICES,
    STATE_TO_OPPOSITE,
)

try:
    SAIGON_TZ = ZoneInfo("Asia/Saigon")
except Exception:  # pragma: no cover - Windows tzdata fallback
    SAIGON_TZ = datetime.timezone(datetime.timedelta(hours=7), name="Asia/Saigon")


def now_saigon() -> datetime.datetime:
    return datetime.datetime.now(SAIGON_TZ)


def now_saigon_iso() -> str:
    return now_saigon().isoformat()


TIER1_SCHEDULE_CONFLICT_MSG_VI = "Trùng lịch của chủ nhà, không đặt được."
GUEST_ONLY_TOGGLE_MSG_VI = "Khách chỉ được bật tắt thiết bị thôi."
PENDING_CONFIRM_TTL_SEC = 60.0

SENSOR_TRIGGER_DEVICES: dict[str, dict[str, Any]] = {
    "soil_sensor": {
        "name": "Cảm biến độ ẩm đất",
        "states": ("DRY", "WET"),
    },
    "sound_sensor": {
        "name": "Cảm biến âm thanh KY-037",
        "states": ("LOUD", "QUIET"),
    },
    "temp_sensor": {
        "name": "Cảm biến nhiệt độ DHT11",
        "states": ("HIGH", "LOW"),
    },
    "humidity_sensor": {
        "name": "Cảm biến độ ẩm không khí DHT11",
        "states": ("HIGH", "LOW"),
    },
}

SENSOR_QUERY_TARGETS: dict[str, dict[str, str]] = {
    "sensor_temperature": {
        "name": "nhiệt độ DHT11",
        "label_vi": "Đọc nhiệt độ DHT11",
    },
    "sensor_humidity": {
        "name": "độ ẩm không khí DHT11",
        "label_vi": "Đọc độ ẩm không khí DHT11",
    },
    "sensor_soil": {
        "name": "độ ẩm đất",
        "label_vi": "Đọc độ ẩm đất",
    },
    "sensor_sound": {
        "name": "cảm biến âm thanh KY-037",
        "label_vi": "Đọc cảm biến âm thanh KY-037",
    },
    "sensor_all": {
        "name": "tất cả cảm biến",
        "label_vi": "Đọc tất cả cảm biến",
    },
}


def is_custom_query_step(device_id: str, action: str) -> bool:
    did = str(device_id or "").strip()
    act = str(action or "").strip().lower()
    if did in SENSOR_QUERY_TARGETS and act in ("read", "read_state", "query", ""):
        return True
    if act == "read_state" and (did in DEFAULT_DEVICES or did in ("all_lights", "all_devices")):
        return True
    return False

SENSOR_STATE_OPPOSITE: dict[str, str] = {
    "DRY": "WET",
    "WET": "DRY",
    "LOUD": "QUIET",
    "QUIET": "LOUD",
    "HIGH": "LOW",
    "LOW": "HIGH",
}


def format_sensor_trigger_vi(
    when_device_id: str,
    when_state: str,
    *,
    threshold_op: str = "",
    threshold_value: float | None = None,
) -> str:
    st = str(when_state or "").upper()
    op = str(threshold_op or "").strip()
    if op and threshold_value is not None:
        op_vi = {
            ">": "trên",
            ">=": "từ",
            "<": "dưới",
            "<=": "tối đa",
            "==": "bằng",
            "!=": "khác",
        }.get(op, op)
        val_f = float(threshold_value)
        val_str = f"{int(val_f)}" if val_f.is_integer() else f"{val_f:.1f}"
        if when_device_id == "temp_sensor":
            return f"nhiệt độ {op_vi} {val_str}°C"
        if when_device_id == "humidity_sensor":
            return f"độ ẩm không khí {op_vi} {val_str}%"
        if when_device_id == "soil_sensor":
            return f"độ ẩm đất {op_vi} {val_str}%"
    if when_device_id == "soil_sensor":
        return "đất khô" if st == "DRY" else "đất ẩm"
    if when_device_id == "sound_sensor":
        return "có tiếng động lớn" if st == "LOUD" else "yên tĩnh"
    if when_device_id == "temp_sensor":
        return "nhiệt độ cao" if st == "HIGH" else "nhiệt độ thấp"
    if when_device_id == "humidity_sensor":
        return "độ ẩm không khí cao" if st == "HIGH" else "độ ẩm không khí thấp"
    return f"{when_device_id}={st}"


class ScheduleConflictError(ValueError):
    """Raised when a Tier 2 schedule collides within +-60s of an active Tier 1 timer or schedule."""


def _parse_hhmm_parts(raw_hhmm: str) -> tuple[int, int, str]:
    hh, mm = [int(p) for p in str(raw_hhmm).strip().split(":", 1)]
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError("Giờ phải nằm trong 00:00 đến 23:59.")
    return hh, mm, f"{hh:02d}:{mm:02d}"


def compute_candidate_schedule_state(
    existing: dict[str, Any] | Any,
    *,
    time_hhmm: str | None = None,
    schedule_type: str | None = None,
    run_date_vn: str | None = None,
    enabled: bool | None = None,
    now_vn: datetime.datetime | None = None,
) -> tuple[str, str, str, bool]:
    """Compute final normalized (time_hhmm, schedule_type, run_date_vn, enabled) before conflict check and SQLite UPDATE."""
    if isinstance(existing, dict):
        ex_hhmm = str(existing.get("time_hhmm") or "07:00")
        ex_type = str(existing.get("schedule_type") or "once")
        ex_date = str(existing.get("run_date_vn") or "")
        ex_enabled = bool(existing.get("enabled", True))
    else:
        ex_hhmm = str(existing["time_hhmm"] or "07:00")
        ex_type = str(existing["schedule_type"] or "once")
        ex_date = str(existing["run_date_vn"] or "")
        ex_enabled = bool(existing["enabled"])

    cand_hhmm = ex_hhmm
    if time_hhmm is not None:
        hh, mm, cand_hhmm = _parse_hhmm_parts(time_hhmm)
    else:
        hh, mm, cand_hhmm = _parse_hhmm_parts(ex_hhmm)

    cand_type = ex_type
    if schedule_type is not None:
        cand_type = "daily" if str(schedule_type).strip().lower() == "daily" else "once"
    else:
        cand_type = "daily" if ex_type.strip().lower() == "daily" else "once"

    cand_enabled = ex_enabled if enabled is None else bool(enabled)

    if cand_type == "daily":
        cand_date = ""
    else:
        explicit_date = str(run_date_vn).strip() if run_date_vn is not None else ""
        if explicit_date:
            datetime.date.fromisoformat(explicit_date)
            cand_date = explicit_date
        elif time_hhmm is not None or not ex_date.strip() or ex_type.strip().lower() == "daily":
            ref_now = now_vn or now_saigon()
            cand_dt = ref_now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if cand_dt <= ref_now:
                cand_dt = cand_dt + datetime.timedelta(days=1)
            cand_date = cand_dt.strftime("%Y-%m-%d")
        else:
            cand_date = ex_date.strip()

    return cand_hhmm, cand_type, cand_date, cand_enabled


def strip_accents(text: str) -> str:
    if not text:
        return ""
    s = str(text).replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in nfkd if unicodedata.category(ch) != "Mn")


def normalize_phrase(phrase: str) -> str:
    cleaned = strip_accents(str(phrase or "").strip().lower())
    out = []
    for ch in cleaned:
        if ch.isalnum() or ch.isspace():
            out.append(ch)
        else:
            out.append(" ")
    return " ".join("".join(out).split())


def format_duration_vi(total_sec: float) -> str:
    """Humanize a duration in seconds to natural Vietnamese (e.g., 600 -> '10 phút', 90 -> '1 phút 30 giây')."""
    try:
        s = int(round(max(0.0, float(total_sec))))
    except (TypeError, ValueError):
        s = 0
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    parts: list[str] = []
    if h > 0:
        parts.append(f"{h} giờ")
    if m > 0:
        parts.append(f"{m} phút")
    if sec > 0 or not parts:
        parts.append(f"{sec} giây")
    return " ".join(parts)


def format_device_action_vi(device_id: str, action: str) -> str:
    did = str(device_id or "").strip()
    act = str(action or "").strip().lower()
    if did in SENSOR_QUERY_TARGETS:
        return SENSOR_QUERY_TARGETS[did]["label_vi"]
    extra_labels = {"all_lights": "tất cả đèn", "all_devices": "tất cả thiết bị"}
    dname = extra_labels.get(did) or DEVICE_LABELS_VI.get(did) or DEFAULT_DEVICES.get(did, {}).get("name") or did
    if act == "read_state":
        return f"Xem trạng thái {dname.lower()}"
    if did == "main_door":
        verb = "Mở" if act in ("open", "turn_on") else "Đóng"
    else:
        verb = ACTION_VI_LABEL.get(act, "Bật" if act in ("open", "turn_on") else "Tắt")
    return f"{verb} {dname.lower()}"


def _ensure_fk_parents(
    conn: sqlite3.Connection,
    *,
    owner_user_id: str,
    owner_tier: int,
    owner_name: str = "",
) -> str:
    """Ensure users and default devices rows exist before FK-constrained writes."""
    from backend.auth.tier_permissions import min_tier_for_device

    now_iso = now_saigon_iso()
    for did, dinfo in DEFAULT_DEVICES.items():
        min_t = min_tier_for_device(did)
        conn.execute(
            """
            INSERT OR IGNORE INTO devices (
                device_id, device_name, gpio_pin, state, min_tier_required,
                offline_controllable, updated_at, min_role, room, device_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                did,
                str(dinfo.get("name") or did),
                str(dinfo.get("gpio") or "GPIO").split(" ", 1)[0],
                str(dinfo.get("state") or "OFF"),
                min_t,
                0 if did in ("main_door", "alarm_siren") else 1,
                now_iso,
                role_for_tier(min_t),
                str(dinfo.get("room") or "home"),
                str(dinfo.get("type") or "switch"),
            ),
        )

    uid = str(owner_user_id or "").strip() or "tuan_anh"
    existing = conn.execute("SELECT user_id FROM users WHERE user_id = ?", (uid,)).fetchone()
    if existing is None:
        safe_tier = int(owner_tier) if int(owner_tier or 1) in (1, 2, 3) else 1
        role_code = role_for_tier(safe_tier)
        if uid == "tuan_anh":
            conn.execute(
                """
                INSERT OR IGNORE INTO users (
                    user_id, full_name, role, tier, offline_allowed, created_by, updated_at, role_code
                ) VALUES ('tuan_anh', 'Nguyễn Tuấn Anh', 'ADMIN', 1, 1, 'SYSTEM', ?, 'ADMIN')
                """,
                (now_iso,),
            )
        else:
            conn.execute(
                """
                INSERT OR IGNORE INTO users (
                    user_id, full_name, role, tier, offline_allowed, created_by, updated_at, role_code
                ) VALUES (?, ?, ?, ?, ?, 'SYSTEM', ?, ?)
                """,
                (
                    uid,
                    owner_name or uid,
                    role_code,
                    safe_tier,
                    1 if safe_tier in (1, 2) else 0,
                    now_iso,
                    role_code,
                ),
            )
    return uid


def _resolve_db(db_path: pathlib.Path | None = None) -> pathlib.Path:
    target = pathlib.Path(db_path) if db_path is not None else _active_db_path()
    init_sqlite_database(target)
    return target


_AUTOMATION_CACHE_EPOCH = 0
_AUTOMATION_SNAPSHOT_CACHE: dict[
    str, tuple[int, float, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]
] = {}
_AUTOMATION_CACHE_TTL_SEC = 10.0


def invalidate_automation_cache(db_path: pathlib.Path | None = None) -> None:
    """Invalidate in-RAM automation snapshot bundle cache after writes/deletes."""
    global _AUTOMATION_CACHE_EPOCH
    with _DB_LOCK:
        _AUTOMATION_CACHE_EPOCH += 1
        _AUTOMATION_SNAPSHOT_CACHE.clear()


# =============================================================================
# TIMERS POOL (SQLite persistence for timers_pool)
# =============================================================================

def upsert_timer_row(
    *,
    timer_id: str,
    owner_user_id: str,
    owner_tier: int,
    device_id: str,
    action: str,
    fire_at_epoch: float,
    delay_seconds: float,
    repeat_rule: str = "once",
    schedule_mode: str = "countdown",
    target_time_vn: str = "",
    label: str = "",
    status: str = "pending",
    owner_name: str = "",
    db_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    now_ts = time.time()
    now_iso = now_saigon_iso()
    dev_fk = device_id if device_id in DEFAULT_DEVICES else "living_room_light"
    mode_val = schedule_mode if device_id == dev_fk else f"{schedule_mode}:{device_id}"
    clean_label = str(label or format_device_action_vi(dev_fk, action)).strip()

    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> None:
                uid = _ensure_fk_parents(
                    c, owner_user_id=owner_user_id, owner_tier=owner_tier, owner_name=owner_name
                )
                c.execute(
                    """
                    INSERT INTO timers_pool (
                        timer_id, owner_user_id, device_id, action, schedule_mode,
                        target_time_vn, repeat_rule, label_summary, updated_at,
                        fire_at_epoch, delay_seconds, status, owner_tier, label, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(timer_id) DO UPDATE SET
                        owner_user_id = excluded.owner_user_id,
                        device_id = excluded.device_id,
                        action = excluded.action,
                        schedule_mode = excluded.schedule_mode,
                        target_time_vn = excluded.target_time_vn,
                        repeat_rule = excluded.repeat_rule,
                        label_summary = excluded.label_summary,
                        updated_at = excluded.updated_at,
                        fire_at_epoch = excluded.fire_at_epoch,
                        delay_seconds = excluded.delay_seconds,
                        status = excluded.status,
                        owner_tier = excluded.owner_tier,
                        label = excluded.label
                    """,
                    (
                        str(timer_id),
                        uid,
                        dev_fk,
                        str(action),
                        mode_val,
                        str(target_time_vn or ""),
                        str(repeat_rule or "once"),
                        clean_label,
                        now_iso,
                        float(fire_at_epoch),
                        float(delay_seconds),
                        str(status or "pending"),
                        int(owner_tier if owner_tier in (1, 2, 3) else 1),
                        clean_label,
                        now_ts,
                    ),
                )

            run_write_transaction(conn, _tx)
        finally:
            conn.close()
    invalidate_automation_cache(db_path)
    return {
        "timer_id": timer_id,
        "device_id": dev_fk,
        "action": action,
        "fire_at_epoch": float(fire_at_epoch),
        "status": status,
        "label": clean_label,
    }


def update_timer_status(
    timer_id: str,
    status: str,
    *,
    fire_at_epoch: float | None = None,
    db_path: pathlib.Path | None = None,
) -> bool:
    now_iso = now_saigon_iso()
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> int:
                if fire_at_epoch is not None:
                    cur = c.execute(
                        "UPDATE timers_pool SET status = ?, fire_at_epoch = ?, updated_at = ? WHERE timer_id = ?",
                        (str(status), float(fire_at_epoch), now_iso, str(timer_id)),
                    )
                else:
                    cur = c.execute(
                        "UPDATE timers_pool SET status = ?, updated_at = ? WHERE timer_id = ?",
                        (str(status), now_iso, str(timer_id)),
                    )
                return int(cur.rowcount or 0)

            return run_write_transaction(conn, _tx) > 0
        finally:
            conn.close()


def delete_timer_row(timer_id: str, *, db_path: pathlib.Path | None = None) -> bool:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> int:
                cur = c.execute("DELETE FROM timers_pool WHERE timer_id = ?", (str(timer_id),))
                return int(cur.rowcount or 0)

            return run_write_transaction(conn, _tx) > 0
        finally:
            conn.close()


def clear_all_timers_rows(*, db_path: pathlib.Path | None = None) -> None:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            run_write_transaction(conn, lambda c: c.execute("DELETE FROM timers_pool"))
        finally:
            conn.close()


def list_pending_timers(
    *,
    owner_user_id: str | None = None,
    db_path: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            sql = """
                SELECT tp.timer_id, tp.owner_user_id, COALESCE(u.full_name, tp.owner_user_id) AS owner_name,
                       tp.owner_tier, tp.device_id, tp.action, tp.schedule_mode,
                       tp.target_time_vn, tp.repeat_rule, tp.label_summary, tp.label,
                       tp.fire_at_epoch, tp.delay_seconds, tp.status, tp.created_at
                FROM timers_pool tp
                LEFT JOIN users u ON u.user_id = tp.owner_user_id
                WHERE LOWER(COALESCE(tp.status, 'pending')) = 'pending'
            """
            params: tuple[Any, ...] = ()
            if owner_user_id is not None and str(owner_user_id).strip():
                sql += " AND tp.owner_user_id = ? "
                params = (str(owner_user_id).strip(),)
            sql += " ORDER BY tp.fire_at_epoch ASC, tp.created_at ASC"
            rows = conn.execute(sql, params).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                smode = str(r["schedule_mode"] or "countdown")
                raw_target = smode.split(":", 1)[1] if ":" in smode else str(r["device_id"])
                out.append({
                    "id": str(r["timer_id"]),
                    "timer_id": str(r["timer_id"]),
                    "owner_id": str(r["owner_user_id"]),
                    "owner_user_id": str(r["owner_user_id"]),
                    "owner_name": str(r["owner_name"]),
                    "owner_tier": int(r["owner_tier"] or 1),
                    "device_id": str(r["device_id"]),
                    "raw_target": raw_target,
                    "action": str(r["action"]),
                    "target_vn_time": str(r["target_time_vn"] or ""),
                    "repeat": str(r["repeat_rule"] or "once"),
                    "label": str(r["label"] or r["label_summary"] or ""),
                    "fire_at": float(r["fire_at_epoch"] or 0.0),
                    "delay_seconds": float(r["delay_seconds"] or 0.0),
                    "status": str(r["status"] or "pending"),
                    "created_at": float(r["created_at"] or 0.0),
                })
            return out
        finally:
            conn.close()


# =============================================================================
# CLOCK SCHEDULES (Asia/Saigon, once / daily)
# =============================================================================

def _parse_weekdays_csv(raw: Any) -> tuple[list[int], str]:
    if raw is None or raw == "":
        return [], ""
    if isinstance(raw, (list, tuple, set)):
        days = sorted({int(x) for x in raw if not isinstance(x, bool) and str(x).strip().isdigit() and 0 <= int(x) <= 6})
        return days, ",".join(str(d) for d in days)
    s = str(raw).strip()
    if not s:
        return [], ""
    days = sorted({int(p.strip()) for p in s.split(",") if p.strip().isdigit() and 0 <= int(p.strip()) <= 6})
    return days, ",".join(str(d) for d in days)


def _list_schedules_in_conn(conn: sqlite3.Connection, *, include_disabled: bool = True) -> list[dict[str, Any]]:
    cols = {str(r["name"]) for r in conn.execute("PRAGMA table_info(schedules)").fetchall()}
    has_wd = "weekdays" in cols
    wd_col = "COALESCE(s.weekdays, '') AS weekdays," if has_wd else "'' AS weekdays,"
    sql = f"""
        SELECT s.schedule_id, s.owner_user_id, COALESCE(u.full_name, s.owner_user_id) AS owner_name,
               s.owner_tier, s.device_id, s.action, s.time_hhmm, s.schedule_type,
               {wd_col}
               s.run_date_vn, s.timezone, s.enabled, s.last_fired_date_vn,
               s.label, s.created_at, s.updated_at
        FROM schedules s
        LEFT JOIN users u ON u.user_id = s.owner_user_id
    """
    if not include_disabled:
        sql += " WHERE s.enabled = 1 "
    sql += " ORDER BY s.enabled DESC, s.time_hhmm ASC, s.created_at DESC"
    rows = conn.execute(sql).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        did = str(r["device_id"])
        dname = DEVICE_LABELS_VI.get(did) or DEFAULT_DEVICES.get(did, {}).get("name") or did
        act = str(r["action"])
        wd_list, wd_csv = _parse_weekdays_csv(r["weekdays"])
        st_type = str(r["schedule_type"] or "once")
        out.append({
            "id": str(r["schedule_id"]),
            "schedule_id": str(r["schedule_id"]),
            "owner_user_id": str(r["owner_user_id"]),
            "owner_name": str(r["owner_name"]),
            "owner_tier": int(r["owner_tier"] or 1),
            "device_id": did,
            "device_name": dname,
            "action": act,
            "action_vi": ACTION_VI_LABEL.get(act, act),
            "time_hhmm": str(r["time_hhmm"]),
            "schedule_type": st_type,
            "repeat": "weekly" if wd_list else st_type,
            "weekdays": wd_list,
            "weekdays_csv": wd_csv,
            "run_date_vn": str(r["run_date_vn"] or ""),
            "timezone": str(r["timezone"] or "Asia/Saigon"),
            "enabled": bool(int(r["enabled"] or 0)),
            "last_fired_date_vn": str(r["last_fired_date_vn"] or ""),
            "label": str(r["label"] or f"{format_device_action_vi(did, act)} lúc {r['time_hhmm']}"),
            "created_at": float(r["created_at"] or 0.0),
            "updated_at": float(r["updated_at"] or 0.0),
        })
    return out


def list_schedules(
    *,
    include_disabled: bool = True,
    owner_user_id: str | None = None,
    db_path: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    scheds, _, _ = get_automation_snapshot_bundle(db_path=db_path)
    out = scheds if include_disabled else [s for s in scheds if s.get("enabled")]
    if owner_user_id is not None and str(owner_user_id).strip():
        uid = str(owner_user_id).strip()
        out = [s for s in out if str(s.get("owner_user_id") or "") == uid]
    return out


def create_schedule(
    *,
    owner_user_id: str,
    owner_tier: int,
    device_id: str,
    action: str,
    time_hhmm: str,
    schedule_type: str = "once",
    weekdays: Any = None,
    run_date_vn: str = "",
    label: str = "",
    enabled: bool = True,
    owner_name: str = "",
    schedule_id: str | None = None,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    if device_id not in DEFAULT_DEVICES:
        raise ValueError(f"Thiết bị '{device_id}' không hợp lệ.")
    if action not in ACTION_TO_STATE:
        raise ValueError(f"Hành động '{action}' không hợp lệ.")
    wd_list, wd_csv = _parse_weekdays_csv(weekdays)
    raw_type = str(schedule_type).strip().lower()
    st_type = "daily" if (raw_type in ("daily", "weekly") or bool(wd_list)) else "once"
    hh, mm = [int(p) for p in str(time_hhmm).strip().split(":", 1)]
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError("Giờ phải nằm trong 00:00 đến 23:59.")
    hhmm_norm = f"{hh:02d}:{mm:02d}"

    now_vn = now_saigon()
    date_vn = str(run_date_vn or "").strip()
    if st_type == "once" and not date_vn:
        target_today = now_vn.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target_today <= now_vn:
            target_today = target_today + datetime.timedelta(days=1)
        date_vn = target_today.strftime("%Y-%m-%d")

    sid = schedule_id or f"sched_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
    now_ts = time.time()
    clean_label = str(label or f"{format_device_action_vi(device_id, action)} lúc {hhmm_norm}").strip()

    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> None:
                if bool(enabled) and int(owner_tier if owner_tier in (1, 2, 3) else 1) > 1:
                    c_msg = _check_tier1_conflict_in_conn(
                        c,
                        actor_tier=int(owner_tier if owner_tier in (1, 2, 3) else 1),
                        time_hhmm=hhmm_norm,
                        schedule_type=st_type,
                        run_date_vn=date_vn,
                        now_vn=now_vn,
                    )
                    if c_msg:
                        raise ScheduleConflictError(c_msg)
                uid = _ensure_fk_parents(
                    c, owner_user_id=owner_user_id, owner_tier=owner_tier, owner_name=owner_name
                )
                c.execute(
                    """
                    INSERT INTO schedules (
                        schedule_id, owner_user_id, owner_tier, device_id, action,
                        time_hhmm, schedule_type, weekdays, run_date_vn, timezone, enabled,
                        last_fired_date_vn, label, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Asia/Saigon', ?, '', ?, ?, ?)
                    """,
                    (
                        sid,
                        uid,
                        int(owner_tier if owner_tier in (1, 2, 3) else 1),
                        device_id,
                        action,
                        hhmm_norm,
                        st_type,
                        wd_csv,
                        date_vn,
                        1 if enabled else 0,
                        clean_label,
                        now_ts,
                        now_ts,
                    ),
                )

            run_write_transaction(conn, _tx)
        finally:
            conn.close()
    invalidate_automation_cache(db_path)

    return {
        "id": sid,
        "schedule_id": sid,
        "owner_user_id": owner_user_id,
        "owner_tier": int(owner_tier if owner_tier in (1, 2, 3) else 1),
        "device_id": device_id,
        "device_name": DEVICE_LABELS_VI.get(device_id, device_id),
        "action": action,
        "action_vi": ACTION_VI_LABEL.get(action, action),
        "time_hhmm": hhmm_norm,
        "schedule_type": st_type,
        "repeat": "weekly" if wd_list else st_type,
        "weekdays": wd_list,
        "weekdays_csv": wd_csv,
        "run_date_vn": date_vn,
        "timezone": "Asia/Saigon",
        "enabled": bool(enabled),
        "last_fired_date_vn": "",
        "label": clean_label,
    }


def update_schedule(
    schedule_id: str,
    *,
    time_hhmm: str | None = None,
    schedule_type: str | None = None,
    weekdays: Any = None,
    run_date_vn: str | None = None,
    device_id: str | None = None,
    action: str | None = None,
    enabled: bool | None = None,
    label: str | None = None,
    actor_tier: int | None = None,
    engine: Any = None,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any] | None:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            now_vn = now_saigon()
            now_ts = time.time()
            updated_found = True

            def _tx(c: sqlite3.Connection) -> None:
                nonlocal updated_found
                row = c.execute("SELECT * FROM schedules WHERE schedule_id = ?", (str(schedule_id),)).fetchone()
                if row is None:
                    updated_found = False
                    return
                new_dev = str(device_id or row["device_id"])
                if new_dev not in DEFAULT_DEVICES:
                    raise ValueError(f"Thiết bị '{new_dev}' không hợp lệ.")
                new_act = str(action or row["action"])
                if new_act not in ACTION_TO_STATE:
                    raise ValueError(f"Hành động '{new_act}' không hợp lệ.")

                row_keys = set(row.keys())
                ex_wd_csv = str(row["weekdays"] or "") if "weekdays" in row_keys else ""
                if weekdays is not None:
                    wd_list, new_wd_csv = _parse_weekdays_csv(weekdays)
                else:
                    wd_list, new_wd_csv = _parse_weekdays_csv(ex_wd_csv)

                eff_sched_type = schedule_type
                if eff_sched_type is not None and str(eff_sched_type).strip().lower() == "weekly":
                    eff_sched_type = "daily"
                elif wd_list and eff_sched_type is None:
                    eff_sched_type = "daily"

                new_hhmm, new_type, run_date, new_enabled_bool = compute_candidate_schedule_state(
                    row,
                    time_hhmm=time_hhmm,
                    schedule_type=eff_sched_type,
                    run_date_vn=run_date_vn,
                    enabled=enabled,
                    now_vn=now_vn,
                )
                if new_type == "once" and weekdays is None and schedule_type == "once":
                    new_wd_csv = ""
                eff_tier = int(actor_tier if actor_tier is not None else (row["owner_tier"] or 1))
                if new_enabled_bool and eff_tier > 1:
                    c_msg = _check_tier1_conflict_in_conn(
                        c,
                        actor_tier=eff_tier,
                        time_hhmm=new_hhmm,
                        schedule_type=new_type,
                        run_date_vn=run_date,
                        exclude_schedule_id=str(schedule_id),
                        now_vn=now_vn,
                        engine=engine,
                    )
                    if c_msg:
                        raise ScheduleConflictError(c_msg)

                new_label = str(label) if label is not None else f"{format_device_action_vi(new_dev, new_act)} lúc {new_hhmm}"
                reset_fired = (
                    time_hhmm is not None
                    or run_date != str(row["run_date_vn"] or "")
                    or new_type != str(row["schedule_type"] or "once")
                    or new_wd_csv != ex_wd_csv
                )
                c.execute(
                    """
                    UPDATE schedules
                    SET device_id = ?, action = ?, time_hhmm = ?, schedule_type = ?,
                        weekdays = ?, run_date_vn = ?, enabled = ?, label = ?, updated_at = ?,
                        last_fired_date_vn = ?
                    WHERE schedule_id = ?
                    """,
                    (
                        new_dev,
                        new_act,
                        new_hhmm,
                        new_type,
                        new_wd_csv,
                        run_date,
                        1 if new_enabled_bool else 0,
                        new_label,
                        now_ts,
                        "" if reset_fired else str(row["last_fired_date_vn"] or ""),
                        str(schedule_id),
                    ),
                )

            run_write_transaction(conn, _tx)
            if not updated_found:
                return None
        finally:
            conn.close()
    invalidate_automation_cache(db_path)
    items = [s for s in list_schedules(include_disabled=True, db_path=db_path) if s["schedule_id"] == schedule_id]
    return items[0] if items else None


def mark_schedule_fired(
    schedule_id: str,
    *,
    fired_date_vn: str,
    disable_after_once: bool,
    db_path: pathlib.Path | None = None,
) -> None:
    now_ts = time.time()
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> None:
                if disable_after_once:
                    c.execute(
                        "UPDATE schedules SET last_fired_date_vn = ?, enabled = 0, updated_at = ? WHERE schedule_id = ?",
                        (str(fired_date_vn), now_ts, str(schedule_id)),
                    )
                else:
                    c.execute(
                        "UPDATE schedules SET last_fired_date_vn = ?, updated_at = ? WHERE schedule_id = ?",
                        (str(fired_date_vn), now_ts, str(schedule_id)),
                    )

            run_write_transaction(conn, _tx)
        finally:
            conn.close()
    invalidate_automation_cache(db_path)


def delete_schedule(schedule_id: str, *, db_path: pathlib.Path | None = None) -> bool:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> int:
                cur = c.execute("DELETE FROM schedules WHERE schedule_id = ?", (str(schedule_id),))
                return int(cur.rowcount or 0)

            deleted = run_write_transaction(conn, _tx) > 0
        finally:
            conn.close()
    if deleted:
        invalidate_automation_cache(db_path)
    return deleted


# =============================================================================
# LINKED AUTOMATION RULES (when devA=state -> then devB=action)
# =============================================================================

def _rules_have_cycle(edges: list[tuple[str, str]]) -> bool:
    adj: dict[str, set[str]] = {}
    for src, dst in edges:
        if src and dst:
            adj.setdefault(src, set()).add(dst)
    visited: set[str] = set()
    in_stack: set[str] = set()

    def _dfs(node: str) -> bool:
        visited.add(node)
        in_stack.add(node)
        for nxt in adj.get(node, ()):
            if nxt not in visited:
                if _dfs(nxt):
                    return True
            elif nxt in in_stack:
                return True
        in_stack.remove(node)
        return False

    return any(n not in visited and _dfs(n) for n in list(adj.keys()))


def _list_automation_rules_in_conn(conn: sqlite3.Connection, *, include_disabled: bool = False) -> list[dict[str, Any]]:
    sql = """
        SELECT r.rule_id, r.owner_user_id, COALESCE(u.full_name, r.owner_user_id) AS owner_name,
               r.owner_tier, r.when_device_id, r.when_state, r.then_device_id, r.then_action,
               r.else_device_id, r.else_action, r.delay_seconds, r.enabled, r.label,
               r.created_at, r.updated_at
        FROM automation_rules r
        LEFT JOIN users u ON u.user_id = r.owner_user_id
    """
    if not include_disabled:
        sql += " WHERE r.enabled = 1 "
    sql += " ORDER BY r.created_at DESC"
    rows = conn.execute(sql).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        wdev = str(r["when_device_id"])
        tdev = str(r["then_device_id"])
        edev = str(r["else_device_id"] or "")
        wname = DEVICE_LABELS_VI.get(wdev) or DEFAULT_DEVICES.get(wdev, {}).get("name") or wdev
        tname = DEVICE_LABELS_VI.get(tdev) or DEFAULT_DEVICES.get(tdev, {}).get("name") or tdev
        ename = DEVICE_LABELS_VI.get(edev) or DEFAULT_DEVICES.get(edev, {}).get("name") or edev if edev else ""
        out.append({
            "id": str(r["rule_id"]),
            "rule_id": str(r["rule_id"]),
            "owner_id": str(r["owner_user_id"]),
            "owner_user_id": str(r["owner_user_id"]),
            "owner_name": str(r["owner_name"]),
            "owner_tier": int(r["owner_tier"] or 1),
            "when_device_id": wdev,
            "when_device_name": wname,
            "when_state": str(r["when_state"]),
            "then_device_id": tdev,
            "then_device_name": tname,
            "then_action": str(r["then_action"]),
            "else_device_id": edev,
            "else_device_name": ename,
            "else_action": str(r["else_action"] or ""),
            "delay_seconds": float(r["delay_seconds"] or 0.0),
            "enabled": bool(int(r["enabled"] or 0)),
            "label": str(r["label"] or f"Khi {wname}={r['when_state']} thì {format_device_action_vi(tdev, str(r['then_action']))}"),
            "created_at": float(r["created_at"] or 0.0),
            "updated_at": float(r["updated_at"] or 0.0),
        })

    # Merge sensor-trigger cross-connected rules stored in rules_pool (preserves 6-device FK contract)
    sensor_rows = conn.execute(
        """
        SELECT rp.rule_id, rp.owner_user_id, COALESCE(u.full_name, rp.owner_user_id) AS owner_name,
               rp.trigger_expr, rp.target_device_id, rp.target_action, rp.else_action, rp.updated_at
        FROM rules_pool rp
        LEFT JOIN users u ON u.user_id = rp.owner_user_id
        WHERE rp.rule_category = 'sensor_link'
        """
    ).fetchall()
    for sr in sensor_rows:
        trig = str(sr["trigger_expr"] or "")
        if ":" not in trig:
            continue
        trig_parts = trig.split(":")
        wdev = trig_parts[0].strip()
        wstate = trig_parts[1].strip().upper() if len(trig_parts) >= 2 else ""
        if wdev not in SENSOR_TRIGGER_DEVICES:
            continue
        tdev = str(sr["target_device_id"] or "").strip()
        tact = str(sr["target_action"] or "").strip()
        if not tdev or not tact:
            continue
        meta: dict[str, Any] = {}
        try:
            parsed_meta = json.loads(str(sr["else_action"] or "{}"))
            if isinstance(parsed_meta, dict):
                meta = parsed_meta
        except Exception:
            meta = {}
        enabled_flag = bool(meta.get("enabled", True))
        if not include_disabled and not enabled_flag:
            continue
        edev = str(meta.get("else_device_id") or "").strip()
        eact = str(meta.get("else_action") or "").strip()
        th_op = str(meta.get("threshold_op") or "").strip()
        th_val_raw = meta.get("threshold_value")
        th_val: float | None = float(th_val_raw) if th_val_raw is not None else None
        wname = str(SENSOR_TRIGGER_DEVICES[wdev]["name"])
        tname = DEVICE_LABELS_VI.get(tdev) or DEFAULT_DEVICES.get(tdev, {}).get("name") or tdev
        ename = DEVICE_LABELS_VI.get(edev) or DEFAULT_DEVICES.get(edev, {}).get("name") or edev if edev else ""
        created_ts = float(meta.get("created_at") or 0.0)
        lbl = str(
            meta.get("label")
            or f"Khi {format_sensor_trigger_vi(wdev, wstate, threshold_op=th_op, threshold_value=th_val)} thì {format_device_action_vi(tdev, tact).lower()}"
        )
        out.append({
            "id": str(sr["rule_id"]),
            "rule_id": str(sr["rule_id"]),
            "owner_id": str(sr["owner_user_id"]),
            "owner_user_id": str(sr["owner_user_id"]),
            "owner_name": str(sr["owner_name"]),
            "owner_tier": int(meta.get("owner_tier") or 1),
            "when_device_id": wdev,
            "when_device_name": wname,
            "when_state": wstate,
            "threshold_op": th_op,
            "threshold_value": th_val,
            "then_device_id": tdev,
            "then_device_name": tname,
            "then_action": tact,
            "else_device_id": edev,
            "else_device_name": ename,
            "else_action": eact,
            "delay_seconds": float(meta.get("delay_seconds") or 0.0),
            "enabled": enabled_flag,
            "label": lbl,
            "created_at": created_ts,
            "updated_at": float(meta.get("updated_at") or created_ts),
        })

    out.sort(key=lambda item: float(item.get("created_at") or 0.0), reverse=True)
    return out


def list_automation_rules(
    *,
    include_disabled: bool = False,
    owner_user_id: str | None = None,
    db_path: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    if not include_disabled:
        _, rules, _ = get_automation_snapshot_bundle(db_path=db_path)
        if owner_user_id is not None and str(owner_user_id).strip():
            uid = str(owner_user_id).strip()
            return [r for r in rules if str(r.get("owner_user_id") or "") == uid]
        return rules
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target, readonly=True)
        try:
            rules = _list_automation_rules_in_conn(conn, include_disabled=include_disabled)
            if owner_user_id is not None and str(owner_user_id).strip():
                uid = str(owner_user_id).strip()
                return [r for r in rules if str(r.get("owner_user_id") or "") == uid]
            return rules
        finally:
            conn.close()


def validate_automation_rule_input(
    *,
    when_device_id: str,
    when_state: str,
    then_device_id: str,
    then_action: str,
    else_device_id: str = "",
    else_action: str = "",
    db_path: pathlib.Path | None = None,
) -> tuple[str, str, str, str, str, str]:
    """Validate linked rule endpoints (6 devices or sensor triggers), actions, and acyclicity before staging or saving."""
    is_sensor_trigger = when_device_id in SENSOR_TRIGGER_DEVICES
    if (not is_sensor_trigger and when_device_id not in DEFAULT_DEVICES) or then_device_id not in DEFAULT_DEVICES:
        raise ValueError("Thiết bị điều kiện hoặc thiết bị đích không tồn tại.")
    if when_device_id == then_device_id:
        raise ValueError("Không thể liên kết thiết bị với chính nó (tránh vòng lặp).")
    if is_sensor_trigger:
        norm_when_state = str(when_state or "").strip().upper()
        allowed_sensor_states = SENSOR_TRIGGER_DEVICES[when_device_id]["states"]
        if norm_when_state not in allowed_sensor_states:
            raise ValueError(f"Trạng thái cảm biến '{when_state}' không hợp lệ.")
    else:
        norm_when_state = ACTION_TO_STATE.get(str(when_state).lower(), str(when_state).upper())
        if norm_when_state not in ("ON", "OFF", "OPEN", "CLOSED"):
            raise ValueError(f"Trạng thái điều kiện '{when_state}' không hợp lệ.")
    if then_action not in ACTION_TO_STATE:
        raise ValueError(f"Hành động đích '{then_action}' không hợp lệ.")
    valid_else_dev = else_device_id if else_device_id in DEFAULT_DEVICES else ""
    valid_else_act = else_action if (valid_else_dev and else_action in ACTION_TO_STATE) else ""
    if not valid_else_act:
        valid_else_dev = ""

    existing = list_automation_rules(include_disabled=False, db_path=db_path)
    edges = [
        (r["when_device_id"], r["then_device_id"])
        for r in existing
        if not (
            r["when_device_id"] == when_device_id
            and r["when_state"] == norm_when_state
            and r["then_device_id"] == then_device_id
        )
    ]
    edges.append((when_device_id, then_device_id))
    if valid_else_dev:
        edges.append((when_device_id, valid_else_dev))
    if _rules_have_cycle(edges):
        raise ValueError("Từ chối tạo luật liên kết vì gây vòng lặp giữa các thiết bị.")
    return when_device_id, norm_when_state, then_device_id, then_action, valid_else_dev, valid_else_act


def create_automation_rule(
    *,
    owner_user_id: str,
    owner_tier: int,
    when_device_id: str,
    when_state: str,
    then_device_id: str,
    then_action: str,
    else_device_id: str = "",
    else_action: str = "",
    delay_seconds: float = 0.0,
    label: str = "",
    owner_name: str = "",
    rule_id: str | None = None,
    threshold_op: str = "",
    threshold_value: float | None = None,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    (
        when_device_id,
        norm_when_state,
        then_device_id,
        then_action,
        valid_else_dev_str,
        valid_else_act,
    ) = validate_automation_rule_input(
        when_device_id=when_device_id,
        when_state=when_state,
        then_device_id=then_device_id,
        then_action=then_action,
        else_device_id=else_device_id,
        else_action=else_action,
        db_path=db_path,
    )
    valid_else_dev: str | None = valid_else_dev_str or None

    rid = rule_id or f"rule_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
    now_ts = time.time()
    is_sensor_trigger = when_device_id in SENSOR_TRIGGER_DEVICES
    safe_tier = int(owner_tier if owner_tier in (1, 2, 3) else 1)
    safe_delay = max(0.0, float(delay_seconds or 0.0))

    if is_sensor_trigger:
        when_display_name = str(SENSOR_TRIGGER_DEVICES[when_device_id]["name"])
        clean_th_op = str(threshold_op or "").strip()
        if clean_th_op not in (">", ">=", "<", "<=", "==", "!="):
            clean_th_op = ""
        clean_th_val: float | None = float(threshold_value) if (clean_th_op and threshold_value is not None) else None
        clean_label = str(
            label
            or f"Khi {format_sensor_trigger_vi(when_device_id, norm_when_state, threshold_op=clean_th_op, threshold_value=clean_th_val)} thì {format_device_action_vi(then_device_id, then_action).lower()}"
        ).strip()
        trig_expr = (
            f"{when_device_id}:{norm_when_state}:{clean_th_op}{clean_th_val:g}"
            if (clean_th_op and clean_th_val is not None)
            else f"{when_device_id}:{norm_when_state}"
        )
        meta_json = json.dumps(
            {
                "label": clean_label,
                "owner_tier": safe_tier,
                "else_device_id": valid_else_dev or "",
                "else_action": valid_else_act,
                "delay_seconds": safe_delay,
                "threshold_op": clean_th_op,
                "threshold_value": clean_th_val,
                "enabled": True,
                "created_at": now_ts,
                "updated_at": now_ts,
            },
            ensure_ascii=False,
        )
        now_iso = now_saigon_iso()
        with _DB_LOCK:
            target = _resolve_db(db_path)
            conn = get_connection(target)
            try:
                def _tx_sensor(c: sqlite3.Connection) -> None:
                    uid = _ensure_fk_parents(
                        c, owner_user_id=owner_user_id, owner_tier=safe_tier, owner_name=owner_name
                    )
                    c.execute(
                        """
                        DELETE FROM rules_pool
                        WHERE rule_category = 'sensor_link' AND trigger_expr = ? AND target_device_id = ?
                        """,
                        (trig_expr, then_device_id),
                    )
                    c.execute(
                        """
                        INSERT INTO rules_pool (
                            rule_id, owner_user_id, rule_category, trigger_expr,
                            target_device_id, target_action, bidirectional, else_action, updated_at
                        ) VALUES (?, ?, 'sensor_link', ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            rid,
                            uid,
                            trig_expr,
                            then_device_id,
                            then_action,
                            1 if valid_else_dev else 0,
                            meta_json,
                            now_iso,
                        ),
                    )

                run_write_transaction(conn, _tx_sensor)
            finally:
                conn.close()
        invalidate_automation_cache(db_path)
        return {
            "id": rid,
            "rule_id": rid,
            "owner_user_id": owner_user_id,
            "owner_tier": safe_tier,
            "when_device_id": when_device_id,
            "when_device_name": when_display_name,
            "when_state": norm_when_state,
            "threshold_op": clean_th_op,
            "threshold_value": clean_th_val,
            "then_device_id": then_device_id,
            "then_device_name": DEVICE_LABELS_VI.get(then_device_id, then_device_id),
            "then_action": then_action,
            "else_device_id": valid_else_dev or "",
            "else_action": valid_else_act,
            "delay_seconds": safe_delay,
            "enabled": True,
            "label": clean_label,
        }

    when_name = DEVICE_LABELS_VI.get(when_device_id, when_device_id).lower()
    when_verb = "mở" if norm_when_state in ("OPEN", "ON") else ("đóng" if norm_when_state == "CLOSED" else "tắt")
    clean_label = str(
        label or f"Khi {when_verb} {when_name} thì {format_device_action_vi(then_device_id, then_action)}"
    ).strip()

    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> None:
                uid = _ensure_fk_parents(
                    c, owner_user_id=owner_user_id, owner_tier=safe_tier, owner_name=owner_name
                )
                c.execute(
                    """
                    DELETE FROM automation_rules
                    WHERE when_device_id = ? AND when_state = ? AND then_device_id = ?
                    """,
                    (when_device_id, norm_when_state, then_device_id),
                )
                c.execute(
                    """
                    INSERT INTO automation_rules (
                        rule_id, owner_user_id, owner_tier, when_device_id, when_state,
                        then_device_id, then_action, else_device_id, else_action,
                        delay_seconds, enabled, label, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                    """,
                    (
                        rid,
                        uid,
                        safe_tier,
                        when_device_id,
                        norm_when_state,
                        then_device_id,
                        then_action,
                        valid_else_dev,
                        valid_else_act,
                        safe_delay,
                        clean_label,
                        now_ts,
                        now_ts,
                    ),
                )

            run_write_transaction(conn, _tx)
        finally:
            conn.close()
    invalidate_automation_cache(db_path)

    return {
        "id": rid,
        "rule_id": rid,
        "owner_user_id": owner_user_id,
        "owner_tier": safe_tier,
        "when_device_id": when_device_id,
        "when_device_name": DEVICE_LABELS_VI.get(when_device_id, when_device_id),
        "when_state": norm_when_state,
        "then_device_id": then_device_id,
        "then_device_name": DEVICE_LABELS_VI.get(then_device_id, then_device_id),
        "then_action": then_action,
        "else_device_id": valid_else_dev or "",
        "else_action": valid_else_act,
        "delay_seconds": safe_delay,
        "enabled": True,
        "label": clean_label,
    }


def delete_automation_rule(rule_id: str, *, db_path: pathlib.Path | None = None) -> bool:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> int:
                cur1 = c.execute("DELETE FROM automation_rules WHERE rule_id = ?", (str(rule_id),))
                cur2 = c.execute(
                    "DELETE FROM rules_pool WHERE rule_id = ? AND rule_category = 'sensor_link'",
                    (str(rule_id),),
                )
                return int(cur1.rowcount or 0) + int(cur2.rowcount or 0)

            deleted = run_write_transaction(conn, _tx) > 0
        finally:
            conn.close()
    if deleted:
        invalidate_automation_cache(db_path)
    return deleted


# =============================================================================
# CUSTOM COMMANDS / MULTI-STEP SCENES
# =============================================================================

def _normalize_steps(steps: list[dict[str, Any]]) -> list[dict[str, str]]:
    clean: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for step in steps or []:
        if not isinstance(step, dict):
            continue
        did = str(step.get("device_id") or "").strip()
        act = str(step.get("action") or "").strip().lower()
        if did in SENSOR_QUERY_TARGETS:
            if act not in ("read", "read_state", "query", ""):
                continue
            pairs = [(did, "read")]
        elif act == "read_state":
            if did == "all_lights":
                pairs = [("living_room_light", "read_state"), ("bedroom_light", "read_state")]
            elif did == "all_devices":
                pairs = [(d, "read_state") for d in DEFAULT_DEVICES.keys()]
            elif did in DEFAULT_DEVICES:
                pairs = [(did, "read_state")]
            else:
                continue
        elif act in ACTION_TO_STATE:
            if did == "all_lights":
                expanded_act = "turn_on" if act in ("open", "turn_on") else "turn_off"
                pairs = [("living_room_light", expanded_act), ("bedroom_light", expanded_act)]
            elif did == "all_devices":
                if act in ("close", "turn_off"):
                    pairs = [
                        ("living_room_light", "turn_off"),
                        ("bedroom_light", "turn_off"),
                        ("garden_pump", "turn_off"),
                        ("speaker_amp", "turn_off"),
                        ("alarm_siren", "turn_off"),
                        ("main_door", "close"),
                    ]
                else:
                    pairs = [
                        ("living_room_light", "turn_on"),
                        ("bedroom_light", "turn_on"),
                        ("speaker_amp", "turn_on"),
                    ]
            elif did in DEFAULT_DEVICES:
                fixed_act = (
                    ("open" if act in ("open", "turn_on") else "close")
                    if did == "main_door"
                    else ("turn_on" if act in ("open", "turn_on") else "turn_off")
                )
                pairs = [(did, fixed_act)]
            else:
                continue
        else:
            continue
        for pd, pa in pairs:
            if (pd, pa) not in seen:
                seen.add((pd, pa))
                clean.append({"device_id": pd, "action": pa})
    return clean


def _list_custom_commands_in_conn(conn: sqlite3.Connection, *, include_disabled: bool = False) -> list[dict[str, Any]]:
    sql = """
        SELECT c.command_id, c.phrase, c.phrase_norm, c.owner_user_id,
               COALESCE(u.full_name, c.owner_user_id) AS owner_name,
               c.owner_tier, c.steps_json, c.enabled, c.created_at, c.updated_at
        FROM custom_commands c
        LEFT JOIN users u ON u.user_id = c.owner_user_id
    """
    if not include_disabled:
        sql += " WHERE c.enabled = 1 "
    sql += " ORDER BY c.updated_at DESC, c.created_at DESC"
    rows = conn.execute(sql).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        try:
            steps = json.loads(str(r["steps_json"] or "[]"))
        except Exception:
            steps = []
        if not isinstance(steps, list):
            steps = []
        summary = ", ".join(format_device_action_vi(s.get("device_id", ""), s.get("action", "")) for s in steps)
        out.append({
            "id": str(r["command_id"]),
            "command_id": str(r["command_id"]),
            "phrase": str(r["phrase"]),
            "phrase_norm": str(r["phrase_norm"]),
            "owner_user_id": str(r["owner_user_id"]),
            "owner_name": str(r["owner_name"]),
            "owner_tier": int(r["owner_tier"] or 1),
            "steps": steps,
            "steps_summary": summary,
            "enabled": bool(int(r["enabled"] or 0)),
            "created_at": float(r["created_at"] or 0.0),
            "updated_at": float(r["updated_at"] or 0.0),
        })
    return out


def list_custom_commands(
    *,
    include_disabled: bool = False,
    owner_user_id: str | None = None,
    db_path: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    if not include_disabled:
        _, _, cmds = get_automation_snapshot_bundle(db_path=db_path)
        cmds = [c for c in cmds if bool(c.get("enabled", True))]
        if owner_user_id is not None and str(owner_user_id).strip():
            uid = str(owner_user_id).strip()
            return [c for c in cmds if str(c.get("owner_user_id") or "") == uid]
        return cmds
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target, readonly=True)
        try:
            cmds = _list_custom_commands_in_conn(conn, include_disabled=include_disabled)
            if owner_user_id is not None and str(owner_user_id).strip():
                uid = str(owner_user_id).strip()
                return [c for c in cmds if str(c.get("owner_user_id") or "") == uid]
            return cmds
        finally:
            conn.close()


def get_automation_snapshot_bundle(
    *, db_path: pathlib.Path | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Read schedules, active rules, and custom commands via short-lived RAM cache or single read-only SQLite connection."""
    now_mono = time.monotonic()
    raw_target = pathlib.Path(db_path) if db_path is not None else _active_db_path()
    fast_key = str(raw_target.resolve())
    cached = _AUTOMATION_SNAPSHOT_CACHE.get(fast_key)
    if cached is not None:
        ep, ts_mono, c_sched, c_rules, c_cmds = cached
        if ep == _AUTOMATION_CACHE_EPOCH and (now_mono - ts_mono) < _AUTOMATION_CACHE_TTL_SEC:
            return list(c_sched), list(c_rules), list(c_cmds)
    target = _resolve_db(db_path)
    key = str(target.resolve())
    ep_before = _AUTOMATION_CACHE_EPOCH
    conn = get_connection(target, readonly=True)
    try:
        scheds = _list_schedules_in_conn(conn, include_disabled=True)
        rules = _list_automation_rules_in_conn(conn, include_disabled=False)
        cmds = _list_custom_commands_in_conn(conn, include_disabled=True)
    finally:
        conn.close()
    with _DB_LOCK:
        if ep_before == _AUTOMATION_CACHE_EPOCH:
            _AUTOMATION_SNAPSHOT_CACHE[key] = (_AUTOMATION_CACHE_EPOCH, time.monotonic(), scheds, rules, cmds)
    return list(scheds), list(rules), list(cmds)


def upsert_custom_command(
    *,
    phrase: str,
    steps: list[dict[str, Any]],
    owner_user_id: str,
    owner_tier: int,
    enabled: bool = True,
    owner_name: str = "",
    command_id: str | None = None,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    clean_phrase = " ".join(str(phrase or "").strip().split())
    norm = normalize_phrase(clean_phrase)
    if not norm:
        raise ValueError("Tên lệnh tùy chỉnh không được để trống.")
    clean_steps = _normalize_steps(steps)
    if not clean_steps:
        raise ValueError("Lệnh tùy chỉnh phải có ít nhất 1 bước thiết bị hợp lệ.")

    cid = command_id or f"scene_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
    now_ts = time.time()
    steps_json = json.dumps(clean_steps, ensure_ascii=False)

    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> str:
                uid = _ensure_fk_parents(
                    c, owner_user_id=owner_user_id, owner_tier=owner_tier, owner_name=owner_name
                )
                existing_by_id = c.execute(
                    "SELECT command_id FROM custom_commands WHERE command_id = ?", (cid,)
                ).fetchone()
                existing_by_norm = c.execute(
                    "SELECT command_id FROM custom_commands WHERE owner_user_id = ? AND phrase_norm = ?",
                    (uid, norm),
                ).fetchone()
                if existing_by_id is not None:
                    if existing_by_norm is not None and str(existing_by_norm["command_id"]) != cid:
                        c.execute("DELETE FROM custom_commands WHERE command_id = ?", (str(existing_by_norm["command_id"]),))
                    c.execute(
                        """
                        UPDATE custom_commands
                        SET phrase = ?, phrase_norm = ?, owner_user_id = ?, owner_tier = ?,
                            steps_json = ?, enabled = ?, updated_at = ?
                        WHERE command_id = ?
                        """,
                        (
                            clean_phrase,
                            norm,
                            uid,
                            int(owner_tier if owner_tier in (1, 2, 3) else 1),
                            steps_json,
                            1 if enabled else 0,
                            now_ts,
                            cid,
                        ),
                    )
                    return cid

                target_cid = str(existing_by_norm["command_id"]) if existing_by_norm is not None else cid
                if existing_by_norm is not None:
                    c.execute(
                        """
                        UPDATE custom_commands
                        SET phrase = ?, owner_user_id = ?, owner_tier = ?,
                            steps_json = ?, enabled = ?, updated_at = ?
                        WHERE command_id = ?
                        """,
                        (
                            clean_phrase,
                            uid,
                            int(owner_tier if owner_tier in (1, 2, 3) else 1),
                            steps_json,
                            1 if enabled else 0,
                            now_ts,
                            target_cid,
                        ),
                    )
                else:
                    c.execute(
                        """
                        INSERT INTO custom_commands (
                            command_id, phrase, phrase_norm, owner_user_id, owner_tier,
                            steps_json, enabled, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            target_cid,
                            clean_phrase,
                            norm,
                            uid,
                            int(owner_tier if owner_tier in (1, 2, 3) else 1),
                            steps_json,
                            1 if enabled else 0,
                            now_ts,
                            now_ts,
                        ),
                    )
                return target_cid

            final_cid = run_write_transaction(conn, _tx)
        finally:
            conn.close()
    invalidate_automation_cache(db_path)

    items = [c for c in list_custom_commands(include_disabled=True, owner_user_id=owner_user_id, db_path=db_path) if c["command_id"] == final_cid]
    if not items:
        items = [c for c in list_custom_commands(include_disabled=True, db_path=db_path) if c["command_id"] == final_cid]
    return items[0]


def delete_custom_command(command_id: str, *, db_path: pathlib.Path | None = None) -> bool:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> int:
                cur = c.execute("DELETE FROM custom_commands WHERE command_id = ?", (str(command_id),))
                return int(cur.rowcount or 0)

            deleted = run_write_transaction(conn, _tx) > 0
        finally:
            conn.close()
    if deleted:
        invalidate_automation_cache(db_path)
    return deleted


_CUSTOM_CMD_INVOCATION_PREFIXES: tuple[str, ...] = (
    "kich hoat khau lenh ",
    "kich hoat cau lenh ",
    "kich hoat phim tat ",
    "kich hoat kich ban ",
    "kich hoat lenh ",
    "thuc hien khau lenh ",
    "thuc hien cau lenh ",
    "thuc hien phim tat ",
    "thuc hien kich ban ",
    "thuc hien lenh ",
    "chay khau lenh ",
    "chay cau lenh ",
    "chay phim tat ",
    "chay kich ban ",
    "chay lenh ",
    "goi lenh ",
    "kich hoat ",
    "chay ",
    "bat ",
    "mo ",
    "thuc hien ",
    "dung ",
)

_CUSTOM_CMD_FILLER_PHRASES: tuple[str, ...] = (
    "cho toi",
    "cho minh",
    "cho anh",
    "cho chi",
    "cho em",
    "giup toi",
    "giup minh",
    "giup anh",
    "giup chi",
    "giup em",
    "ho toi",
    "ho minh",
    "ho anh",
    "ho chi",
    "ho em",
    "gium toi",
    "gium minh",
    "gium anh",
    "gium chi",
    "gium em",
    "dum toi",
    "dum minh",
    "dum anh",
    "dum chi",
    "dum em",
    "lam on",
    "vui long",
    "xin chao",
    "tro ly oi",
)

_CUSTOM_CMD_FILLER_TOKENS: frozenset[str] = frozenset({
    "oi", "nhe", "nha", "di", "giup", "ho", "gium", "dum", "a",
    "um", "uh", "uhm", "o", "voi", "nao", "luon", "ngay", "ne",
    "da", "vang", "nay", "e", "alo", "hay", "cai", "thu", "xem", "nua",
})

_CUSTOM_CMD_MANAGEMENT_GUARD_RE = re.compile(
    r"^(?:(?:hay|vui\s+long|lam\s+on|toi\s+muon|minh\s+muon|anh\s+muon|chi\s+muon|em\s+muon|"
    r"cho\s+(?:toi|minh|anh|chi|em)|giup\s+(?:toi|minh|anh|chi|em)|muon)\s+){0,2}(?:"
    r"(?:tao|luu|them|dat|gan|sua|chinh\s+sua|doi|xoa|huy|bo|liet\s+ke|reset)\s+"
    r"(?:lenh|cau\s+lenh|khau\s+lenh|ngu\s+canh|kich\s+ban|phim\s+tat|lich|hen\s+gio|luat|lien\s+ket)\b|"
    r"(?:hen\s+gio|dat\s+lich|len\s+lich|tao\s+lich|tao\s+luat|tao\s+lien\s+ket|xem\s+danh\s+sach)\b"
    r")"
)

_STANDARD_DEVICE_VOCAB: frozenset[str] = frozenset({
    "bat", "tat", "mo", "dong", "khoa", "chot", "khep", "gai", "ngat", "dung", "ngung", "chay",
    "cua", "chinh", "chanh", "cong", "den", "bong", "phong", "khach", "ngu", "buong",
    "may", "bom", "tuoi", "cay", "vuon", "nuoc", "coi", "bao", "dong", "hu",
    "nguon", "mach", "loa", "pam8403", "tat", "ca", "hai", "2", "het", "toan", "bo", "thiet", "bi",
    "nha", "trong", "ngoai", "len", "xuong", "lai", "ra", "kin",
})


def _custom_cmd_char_sim(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    try:
        from rapidfuzz import fuzz as _rf_fuzz

        return float(_rf_fuzz.ratio(a, b)) / 100.0
    except Exception:
        from difflib import SequenceMatcher

        return float(SequenceMatcher(None, a, b).ratio())


def _semantic_tokens_for_custom_command(norm_text: str) -> list[str]:
    s = f" {norm_text} "
    for phrase in _CUSTOM_CMD_FILLER_PHRASES:
        s = s.replace(f" {phrase} ", " ")
    toks = [t for t in s.split() if t and t not in _CUSTOM_CMD_FILLER_TOKENS]
    if not toks:
        return [t for t in norm_text.split() if t]
    return toks


def _format_ambiguous_custom_command_question_vi(candidates: list[dict[str, Any]]) -> str:
    phrases = [str(c.get("phrase") or "").strip() for c in candidates if str(c.get("phrase") or "").strip()]
    if len(phrases) >= 2:
        if len(phrases) == 2:
            return f"Bạn muốn chạy lệnh '{phrases[0]}' hay '{phrases[1]}'?"
        head = ", ".join(f"'{p}'" for p in phrases[:-1])
        return f"Bạn muốn chạy lệnh {head} hay '{phrases[-1]}'?"
    return "Bạn muốn chạy lệnh tùy chỉnh nào?"


def find_custom_command_by_norm(
    phrase: str,
    *,
    owner_user_id: str | None = None,
    include_disabled: bool = True,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any] | None:
    """Find an existing custom command matching normalized phrase (exact duplicate check)."""
    norm = normalize_phrase(str(phrase or "").strip())
    if not norm:
        return None
    cmds = list_custom_commands(
        include_disabled=include_disabled,
        owner_user_id=owner_user_id,
        db_path=db_path,
    )
    for cmd in cmds:
        c_norm = str(cmd.get("phrase_norm") or normalize_phrase(str(cmd.get("phrase") or ""))).strip()
        if c_norm == norm:
            return cmd
    return None


def _match_disabled_custom_command(
    norm_text: str,
    *,
    owner_user_id: str | None = None,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any] | None:
    """Check if norm_text explicitly targets a disabled custom command."""
    if not norm_text or _CUSTOM_CMD_MANAGEMENT_GUARD_RE.match(norm_text):
        return None
    all_cmds = list_custom_commands(include_disabled=True, owner_user_id=owner_user_id, db_path=db_path)
    disabled_cmds = [c for c in all_cmds if not bool(c.get("enabled", True))]
    if not disabled_cmds:
        return None
    for cmd in disabled_cmds:
        if cmd["phrase_norm"] == norm_text:
            return {
                "status": "disabled",
                "command": cmd,
                "score": 1.0,
                "match_type": "disabled_exact",
                "candidates": [cmd],
                "reply": f"Lệnh '{cmd['phrase']}' hiện đang bị tắt.",
            }
    for prefix in _CUSTOM_CMD_INVOCATION_PREFIXES:
        if norm_text.startswith(prefix):
            cand = norm_text[len(prefix):].strip()
            cand_no_polite = re.sub(
                r"\s+(?:(?:giup|ho|gium|dum|cho)\s+(?:toi|minh|anh|chi|em)|di|nhe|nha|a|luon|ngay|voi|nao)+$",
                "",
                cand,
            ).strip()
            for cmd in disabled_cmds:
                if cmd["phrase_norm"] == cand or (cand_no_polite and cmd["phrase_norm"] == cand_no_polite):
                    return {
                        "status": "disabled",
                        "command": cmd,
                        "score": 0.99,
                        "match_type": "disabled_prefix_exact",
                        "candidates": [cmd],
                        "reply": f"Lệnh '{cmd['phrase']}' hiện đang bị tắt.",
                    }
    return None


def match_custom_command_with_ambiguity(
    text: str,
    *,
    owner_user_id: str | None = None,
    db_path: pathlib.Path | None = None,
    ambiguity_margin: float = 0.06,
) -> dict[str, Any]:
    """State-based semantic matcher over the user's saved SQLite custom commands.

    Returns one of:
      - {"status": "match", "command": cmd, "score": float, "match_type": str, "candidates": [cmd]}
      - {"status": "ambiguous", "command": None, "candidates": [...], "clarification_question": str}
      - {"status": "none", "command": None, "candidates": []}
    """
    raw_text = str(text or "").strip()
    norm_text = normalize_phrase(raw_text)
    if not norm_text:
        return {"status": "none", "command": None, "candidates": []}
    try:
        from backend.voice.vietnamese_policy import is_no_action_safety_blocked_vi

        if is_no_action_safety_blocked_vi(raw_text):
            return {"status": "none", "command": None, "candidates": []}
    except Exception:
        pass
    commands = list_custom_commands(include_disabled=False, owner_user_id=owner_user_id, db_path=db_path)
    if not commands:
        dis_hit = _match_disabled_custom_command(norm_text, owner_user_id=owner_user_id, db_path=db_path)
        if dis_hit is not None:
            return dis_hit
        return {"status": "none", "command": None, "candidates": []}

    # 1. Exact normalized match
    for cmd in commands:
        if cmd["phrase_norm"] == norm_text:
            return {
                "status": "match",
                "command": cmd,
                "score": 1.0,
                "match_type": "exact",
                "candidates": [cmd],
            }

    # 2. Invocation prefix stripped exact match
    for prefix in _CUSTOM_CMD_INVOCATION_PREFIXES:
        if norm_text.startswith(prefix):
            cand = norm_text[len(prefix):].strip()
            cand_no_polite = re.sub(
                r"\s+(?:(?:giup|ho|gium|dum|cho)\s+(?:toi|minh|anh|chi|em)|di|nhe|nha|a|luon|ngay|voi|nao)+$",
                "",
                cand,
            ).strip()
            for cmd in commands:
                if cmd["phrase_norm"] == cand or (cand_no_polite and cmd["phrase_norm"] == cand_no_polite):
                    return {
                        "status": "match",
                        "command": cmd,
                        "score": 0.99,
                        "match_type": "prefix_exact",
                        "candidates": [cmd],
                    }

    # Do not fuzzy/containment-hijack automation management commands (create/edit/delete/schedule/reset)
    if _CUSTOM_CMD_MANAGEMENT_GUARD_RE.match(norm_text):
        return {"status": "none", "command": None, "candidates": []}

    # Strip invocation prefix if present for semantic scoring while keeping full norm_text too
    stripped_query = norm_text
    for prefix in _CUSTOM_CMD_INVOCATION_PREFIXES:
        if norm_text.startswith(prefix):
            tail = norm_text[len(prefix):].strip()
            if tail:
                stripped_query = tail
                break

    q_sem = _semantic_tokens_for_custom_command(stripped_query)
    q_sem_full = _semantic_tokens_for_custom_command(norm_text)
    if not q_sem:
        return {"status": "none", "command": None, "candidates": []}

    # Guard against matching foreign/nonsense/unsupported device queries via fuzzy scoring
    is_bad_q = False
    has_unsupported_dev = False
    is_pure_standard_device_cmd = False
    try:
        from backend.voice.vietnamese_policy import (
            _UNSUPPORTED_DEVICE_RE,
            is_foreign_or_nonsense_input,
            parse_direct_device_intents_vi,
        )

        is_bad_q, _ = is_foreign_or_nonsense_input(raw_text)
        has_unsupported_dev = bool(_UNSUPPORTED_DEVICE_RE.search(f" {norm_text} "))
        if not is_bad_q and not has_unsupported_dev and all(t in _STANDARD_DEVICE_VOCAB for t in q_sem_full):
            is_pure_standard_device_cmd = bool(parse_direct_device_intents_vi(raw_text))
    except Exception:
        pass

    if is_bad_q or has_unsupported_dev:
        return {"status": "none", "command": None, "candidates": []}

    q_sem_str = " ".join(q_sem)
    q_sem_sorted_str = " ".join(sorted(q_sem))
    q_full_str = " ".join(q_sem_full)
    q_full_sorted_str = " ".join(sorted(q_sem_full))
    padded_norm = f" {norm_text} "
    padded_q_sem = f" {q_sem_str} "
    padded_q_full = f" {q_full_str} "

    scored: list[tuple[float, int, dict[str, Any], str]] = []

    for cmd in commands:
        pn = str(cmd.get("phrase_norm") or normalize_phrase(str(cmd.get("phrase") or ""))).strip()
        if not pn:
            continue
        c_sem = _semantic_tokens_for_custom_command(pn)
        if not c_sem:
            continue
        c_sem_str = " ".join(c_sem)
        c_sem_sorted_str = " ".join(sorted(c_sem))

        best_cmd_score = 0.0
        best_cmd_kind = ""

        # 3a. Exact filler-stripped semantic match
        if c_sem_str == q_sem_str or c_sem_str == q_full_str:
            best_cmd_score = 0.98
            best_cmd_kind = "semantic_exact"
        # 3b. Order-insensitive exact semantic token-set match (e.g. reordered natural phrasing)
        elif (
            len(c_sem) >= 2
            and (
                (len(c_sem) == len(q_sem) and sorted(c_sem) == sorted(q_sem))
                or (len(c_sem) == len(q_sem_full) and sorted(c_sem) == sorted(q_sem_full))
            )
        ):
            best_cmd_score = 0.95
            best_cmd_kind = "semantic_reordered"
        else:
            # Skip fuzzy/partial matches if the user clearly issued a pure standard device command
            if is_pure_standard_device_cmd:
                continue

            # 3c. Whole-word phrase containment
            if len(pn) >= 3 and f" {pn} " in padded_norm:
                cov = len(c_sem) / max(len(q_sem_full), len(c_sem))
                sc_cont = 0.88 + 0.06 * cov
                if sc_cont > best_cmd_score:
                    best_cmd_score = sc_cont
                    best_cmd_kind = "contained_exact"
            elif len(c_sem) >= 2 and (f" {c_sem_str} " in padded_q_sem or f" {c_sem_str} " in padded_q_full):
                cov = len(c_sem) / max(len(q_sem_full), len(c_sem))
                if cov >= 0.5:
                    sc_cont = 0.86 + 0.06 * cov
                    if sc_cont > best_cmd_score:
                        best_cmd_score = sc_cont
                        best_cmd_kind = "contained_semantic"

            # 3d. Token-order-insensitive soft overlap + Jaccard + fuzzy character similarity
            for q_toks, q_s, q_sorted_s in (
                (q_sem, q_sem_str, q_sem_sorted_str),
                (q_sem_full, q_full_str, q_full_sorted_str),
            ):
                if not q_toks:
                    continue
                char_sim = _custom_cmd_char_sim(q_s, c_sem_str)
                sorted_char_sim = _custom_cmd_char_sim(q_sorted_s, c_sem_sorted_str)
                best_char = max(char_sim, sorted_char_sim)

                if len(c_sem) == 1:
                    if len(q_toks) == 1 and best_char >= 0.88:
                        if best_char * 0.92 > best_cmd_score:
                            best_cmd_score = best_char * 0.92
                            best_cmd_kind = "fuzzy_single"
                    continue

                # Soft recall & precision across semantic tokens
                c_best_sims = [max(_custom_cmd_char_sim(ct, qt) for qt in q_toks) for ct in c_sem]
                q_best_sims = [max(_custom_cmd_char_sim(qt, ct) for ct in c_sem) for qt in q_toks]
                recall = sum(c_best_sims) / len(c_sem)
                precision = sum(q_best_sims) / len(q_toks)
                matched_c = sum(1 for s in c_best_sims if s >= 0.80)
                union_size = len(set(q_toks) | set(c_sem))
                soft_jaccard = (
                    min(len(c_sem), sum(1 for s in c_best_sims if s >= 0.80))
                    / max(1, union_size)
                )
                combined = 0.40 * recall + 0.25 * precision + 0.15 * soft_jaccard + 0.20 * best_char

                min_needed_tokens = 2 if len(c_sem) >= 2 else 1
                is_strong_overlap = (
                    matched_c >= min_needed_tokens
                    and recall >= 0.72
                    and precision >= 0.55
                    and combined >= 0.74
                )
                is_strong_fuzzy_same_len = (
                    len(q_toks) == len(c_sem)
                    and best_char >= 0.86
                )
                is_clean_suffix = (
                    len(q_toks) >= 2
                    and len(q_s) >= 5
                    and len(c_sem) == len(q_toks) + 1
                    and c_sem_str.endswith(f" {q_s}")
                )

                if is_strong_overlap or is_strong_fuzzy_same_len:
                    sc_val = min(0.94, max(combined, best_char * 0.94 if is_strong_fuzzy_same_len else combined))
                    if sc_val > best_cmd_score:
                        best_cmd_score = sc_val
                        best_cmd_kind = "semantic_fuzzy"
                elif is_clean_suffix:
                    if 0.80 > best_cmd_score:
                        best_cmd_score = 0.80
                        best_cmd_kind = "suffix"

        if best_cmd_score > 0.0:
            scored.append((best_cmd_score, len(pn), cmd, best_cmd_kind))

    if not scored:
        dis_hit = _match_disabled_custom_command(norm_text, owner_user_id=owner_user_id, db_path=db_path)
        if dis_hit is not None:
            return dis_hit
        return {"status": "none", "command": None, "candidates": []}

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    best_score, _, best_cmd, best_kind = scored[0]

    if len(scored) > 1 and best_score < 1.0:
        second_score = scored[1][0]
        if (best_score - second_score) < float(ambiguity_margin):
            tied_cmds = [item[2] for item in scored if (best_score - item[0]) < float(ambiguity_margin)][:3]
            return {
                "status": "ambiguous",
                "command": None,
                "score": round(best_score, 4),
                "candidates": tied_cmds,
                "clarification_question": _format_ambiguous_custom_command_question_vi(tied_cmds),
            }

    return {
        "status": "match",
        "command": best_cmd,
        "score": round(best_score, 4),
        "match_type": best_kind,
        "candidates": [best_cmd],
    }


def find_custom_command_by_text(
    text: str,
    *,
    owner_user_id: str | None = None,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any] | None:
    res = match_custom_command_with_ambiguity(
        text,
        owner_user_id=owner_user_id,
        db_path=db_path,
    )
    if res.get("status") == "match":
        return res.get("command")
    return None


def clear_all_rules_and_commands(*, db_path: pathlib.Path | None = None) -> None:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> None:
                c.execute("DELETE FROM schedules")
                c.execute("DELETE FROM automation_rules")
                c.execute("DELETE FROM custom_commands")
                c.execute("DELETE FROM rules_pool WHERE rule_category = 'sensor_link'")
                has_comp = c.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='compound_automation_rules'"
                ).fetchone()
                if has_comp:
                    c.execute("DELETE FROM compound_automation_rules")

            run_write_transaction(conn, _tx)
        finally:
            conn.close()
    invalidate_automation_cache(db_path)


def check_steps_rbac(steps: list[dict[str, Any]], actor_tier: int) -> tuple[bool, str]:
    if int(actor_tier) >= 3:
        return False, GUEST_ONLY_TOGGLE_MSG_VI
    for step in steps or []:
        did = str(step.get("device_id") or "")
        act = str(step.get("action") or "turn_on").lower()
        if not did:
            continue
        if did in SENSOR_QUERY_TARGETS:
            continue
        if did == "all_lights":
            expanded = ["living_room_light", "bedroom_light"]
        elif did == "all_devices":
            if act == "read_state":
                expanded = list(DEFAULT_DEVICES.keys())
            else:
                expanded = list(DEFAULT_DEVICES.keys()) if act in ("close", "turn_off") else [
                    "living_room_light", "bedroom_light", "speaker_amp"
                ]
        else:
            expanded = [did]
        for target_dev in expanded:
            if not can_control_device(actor_tier, target_dev):
                dname = DEVICE_LABELS_VI.get(target_dev, target_dev)
                verb_vi = "xem trạng thái" if act == "read_state" else "điều khiển"
                return False, f"Từ chối: Cấp {actor_tier} không có quyền {verb_vi} {dname} trong ngữ cảnh này."
    return True, ""


# =============================================================================
# HOUSEHOLD MEMBERS, PERMISSIONS, ±60s CONFLICT, SCOPED RESETS & 4-STEP CONFIRM
# =============================================================================

def list_household_members(
    *,
    include_inactive: bool = False,
    db_path: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target, readonly=True)
        try:
            sql = """
                SELECT user_id, full_name, role, tier, role_code, email,
                       permission_active, permission_status, is_active,
                       COALESCE(can_create_links, 0) AS can_create_links, updated_at
                FROM users
                WHERE tier IN (1, 2, 3)
            """
            if not include_inactive:
                sql += " AND COALESCE(is_active, 1) = 1 AND COALESCE(permission_active, 1) = 1 "
            sql += " ORDER BY tier ASC, full_name ASC, user_id ASC"
            rows = conn.execute(sql).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                uid = str(r["user_id"] or "")
                if uid in ("anonymous", "expired_or_invalid", "ws_unauthenticated"):
                    continue
                t_val = int(r["tier"] or 3)
                full_name_s = str(r["full_name"] or uid)
                out.append({
                    "user_id": uid,
                    "full_name": full_name_s,
                    "display_name": full_name_s,
                    "role": str(r["role"] or role_for_tier(t_val)),
                    "role_code": str(r["role_code"] or role_for_tier(t_val)),
                    "tier": t_val,
                    "email": str(r["email"] or ""),
                    "permission_active": bool(int(r["permission_active"] or 0)),
                    "permission_status": str(r["permission_status"] or "ACTIVE"),
                    "is_active": bool(int(r["is_active"] or 0)),
                    "can_create_links": True if t_val <= 1 else (bool(int(r["can_create_links"] or 0)) if t_val == 2 else False),
                    "updated_at": str(r["updated_at"] or ""),
                })
            return out
        finally:
            conn.close()


def resolve_target_user_by_query(
    query: str,
    *,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any] | None:
    norm_q = normalize_phrase(query)
    if not norm_q:
        return None
    members = list_household_members(include_inactive=True, db_path=db_path)
    for m in members:
        if norm_q in (
            normalize_phrase(m.get("full_name") or ""),
            normalize_phrase(m.get("user_id") or ""),
            normalize_phrase((m.get("email") or "").split("@")[0]),
        ):
            return m
    matches = []
    for m in members:
        hay = " ".join([
            normalize_phrase(m.get("full_name") or ""),
            normalize_phrase(m.get("user_id") or ""),
            normalize_phrase((m.get("email") or "").split("@")[0]),
        ])
        if norm_q in hay or hay in norm_q:
            matches.append(m)
    if len(matches) == 1:
        return matches[0]
    if matches:
        # Prefer token match on name words
        toks = set(norm_q.split())
        best = max(matches, key=lambda item: len(toks & set(normalize_phrase(item.get("full_name") or "").split())))
        return best
    return None


def can_user_create_links(
    user_id: str,
    tier: int,
    *,
    engine: Any = None,
    db_path: pathlib.Path | None = None,
) -> bool:
    t_val = int(tier or 3)
    if t_val <= 1:
        return True
    if t_val >= 3:
        return False
    uid = str(user_id or "").strip()
    if not uid:
        return False
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target, readonly=True)
        try:
            row = conn.execute(
                "SELECT COALESCE(can_create_links, 0) AS allowed FROM users WHERE user_id = ?",
                (uid,),
            ).fetchone()
            if row is not None:
                return bool(int(row["allowed"] or 0))
        finally:
            conn.close()
    return False


def set_user_can_create_links(
    user_id: str,
    allowed: bool,
    *,
    owner_tier: int = 2,
    display_name: str = "",
    db_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    now_iso = now_saigon_iso()
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> str:
                uid = _ensure_fk_parents(
                    c, owner_user_id=user_id, owner_tier=owner_tier, owner_name=display_name
                )
                c.execute(
                    "UPDATE users SET can_create_links = ?, updated_at = ? WHERE user_id = ?",
                    (1 if allowed else 0, now_iso, uid),
                )
                return uid

            uid = run_write_transaction(conn, _tx)
        finally:
            conn.close()
    return {"user_id": uid, "can_create_links": bool(allowed)}


def _tod_diff_sec(sec_a: float, sec_b: float) -> float:
    d = abs(float(sec_a) - float(sec_b)) % 86400.0
    return min(d, 86400.0 - d)


def _schedule_epoch_and_tod(
    *,
    time_hhmm: str,
    run_date_vn: str = "",
    now_vn: datetime.datetime | None = None,
) -> tuple[float, float]:
    hh, mm = [int(p) for p in str(time_hhmm).strip().split(":", 1)]
    tod = float(hh * 3600 + mm * 60)
    ref_now = now_vn or now_saigon()
    date_str = str(run_date_vn or "").strip()
    if date_str:
        try:
            dt_d = datetime.date.fromisoformat(date_str)
            dt = datetime.datetime(dt_d.year, dt_d.month, dt_d.day, hh, mm, 0, tzinfo=SAIGON_TZ)
            return dt.timestamp(), tod
        except Exception:
            pass
    target_dt = ref_now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target_dt <= ref_now:
        target_dt = target_dt + datetime.timedelta(days=1)
    return target_dt.timestamp(), tod


def _check_tier1_conflict_sources(
    *,
    actor_tier: int,
    t1_timers: dict[str, dict[str, Any]],
    t1_schedules: list[dict[str, Any]],
    fire_epoch: float | None = None,
    time_hhmm: str | None = None,
    schedule_type: str = "once",
    run_date_vn: str = "",
    exclude_timer_id: str | None = None,
    exclude_schedule_id: str | None = None,
    now_vn: datetime.datetime | None = None,
    engine: Any = None,
) -> str | None:
    if int(actor_tier or 3) <= 1:
        return None
    if engine is not None and (getattr(engine, "system_policies", {}) or {}).get("tier2_can_override_tier1", False):
        return None

    ref_now_vn = now_vn or now_saigon()
    now_ts = time.time()
    cand_epoch: float | None = None
    cand_tod: float | None = None
    cand_is_daily = str(schedule_type or "once").strip().lower() == "daily"

    if fire_epoch is not None:
        cand_epoch = float(fire_epoch)
        cand_dt = datetime.datetime.fromtimestamp(cand_epoch, tz=SAIGON_TZ)
        cand_tod = float(cand_dt.hour * 3600 + cand_dt.minute * 60 + cand_dt.second)
    elif time_hhmm:
        cand_epoch, cand_tod = _schedule_epoch_and_tod(
            time_hhmm=time_hhmm,
            run_date_vn=run_date_vn,
            now_vn=ref_now_vn,
        )
    if cand_tod is None and cand_epoch is None:
        return None

    for tid, tinfo in t1_timers.items():
        if exclude_timer_id and tid == str(exclude_timer_id):
            continue
        if int(tinfo.get("owner_tier") or 1) != 1:
            continue
        t1_epoch = float(tinfo.get("fire_at") or tinfo.get("fire_at_epoch") or 0.0)
        if t1_epoch <= now_ts - 2.0:
            continue
        t1_dt = datetime.datetime.fromtimestamp(t1_epoch, tz=SAIGON_TZ)
        t1_tod = float(t1_dt.hour * 3600 + t1_dt.minute * 60 + t1_dt.second)
        if cand_is_daily and cand_tod is not None:
            if _tod_diff_sec(cand_tod, t1_tod) <= 60.0:
                return TIER1_SCHEDULE_CONFLICT_MSG_VI
        elif cand_epoch is not None and abs(cand_epoch - t1_epoch) <= 60.0:
            return TIER1_SCHEDULE_CONFLICT_MSG_VI

    for sc in t1_schedules:
        sid = str(sc.get("schedule_id") or sc.get("id") or "")
        if exclude_schedule_id and sid == str(exclude_schedule_id):
            continue
        if int(sc.get("owner_tier") or 1) != 1 or not sc.get("enabled", True):
            continue
        sc_hhmm = str(sc.get("time_hhmm") or "").strip()
        if ":" not in sc_hhmm:
            continue
        sc_epoch, sc_tod = _schedule_epoch_and_tod(
            time_hhmm=sc_hhmm,
            run_date_vn=str(sc.get("run_date_vn") or ""),
            now_vn=ref_now_vn,
        )
        sc_is_daily = str(sc.get("schedule_type") or "once").strip().lower() == "daily"
        if cand_is_daily or sc_is_daily:
            if cand_tod is not None and _tod_diff_sec(cand_tod, sc_tod) <= 60.0:
                return TIER1_SCHEDULE_CONFLICT_MSG_VI
        elif cand_epoch is not None and abs(cand_epoch - sc_epoch) <= 60.0:
            return TIER1_SCHEDULE_CONFLICT_MSG_VI

    return None


def _check_tier1_conflict_in_conn(
    conn: sqlite3.Connection,
    *,
    actor_tier: int,
    fire_epoch: float | None = None,
    time_hhmm: str | None = None,
    schedule_type: str = "once",
    run_date_vn: str = "",
    exclude_timer_id: str | None = None,
    exclude_schedule_id: str | None = None,
    now_vn: datetime.datetime | None = None,
    engine: Any = None,
) -> str | None:
    if int(actor_tier or 3) <= 1:
        return None
    t1_timers: dict[str, dict[str, Any]] = {}
    timer_rows = conn.execute(
        "SELECT timer_id, owner_tier, fire_at_epoch FROM timers_pool WHERE status = 'pending' AND owner_tier = 1"
    ).fetchall()
    for r in timer_rows:
        tid = str(r["timer_id"])
        t1_timers[tid] = {"timer_id": tid, "owner_tier": int(r["owner_tier"] or 1), "fire_at": float(r["fire_at_epoch"] or 0.0)}
    if engine is not None:
        for tid, info in (getattr(engine, "active_timers", {}) or {}).items():
            t1_timers.setdefault(str(tid), info)
    sched_rows = [
        dict(r)
        for r in conn.execute(
            "SELECT schedule_id, owner_tier, time_hhmm, schedule_type, run_date_vn, enabled FROM schedules WHERE enabled = 1 AND owner_tier = 1"
        ).fetchall()
    ]
    return _check_tier1_conflict_sources(
        actor_tier=actor_tier,
        t1_timers=t1_timers,
        t1_schedules=sched_rows,
        fire_epoch=fire_epoch,
        time_hhmm=time_hhmm,
        schedule_type=schedule_type,
        run_date_vn=run_date_vn,
        exclude_timer_id=exclude_timer_id,
        exclude_schedule_id=exclude_schedule_id,
        now_vn=now_vn,
        engine=engine,
    )


def check_tier1_schedule_conflict(
    *,
    actor_tier: int,
    fire_epoch: float | None = None,
    time_hhmm: str | None = None,
    schedule_type: str = "once",
    run_date_vn: str = "",
    exclude_timer_id: str | None = None,
    exclude_schedule_id: str | None = None,
    engine: Any = None,
    db_path: pathlib.Path | None = None,
) -> str | None:
    """ADDENDUM D: Cấp 2 không được đặt hẹn giờ/lịch trùng khung giờ (±60s, mọi thiết bị) với Cấp 1."""
    if int(actor_tier or 3) <= 1:
        return None
    if engine is not None and (getattr(engine, "system_policies", {}) or {}).get("tier2_can_override_tier1", False):
        return None

    t1_timers: dict[str, dict[str, Any]] = {}
    for row in list_pending_timers(db_path=db_path):
        tid = str(row.get("timer_id") or row.get("id") or "")
        if tid:
            t1_timers[tid] = row
    if engine is not None:
        for tid, info in (getattr(engine, "active_timers", {}) or {}).items():
            t1_timers.setdefault(str(tid), info)

    t1_schedules = list_schedules(include_disabled=False, db_path=db_path)
    return _check_tier1_conflict_sources(
        actor_tier=actor_tier,
        t1_timers=t1_timers,
        t1_schedules=t1_schedules,
        fire_epoch=fire_epoch,
        time_hhmm=time_hhmm,
        schedule_type=schedule_type,
        run_date_vn=run_date_vn,
        exclude_timer_id=exclude_timer_id,
        exclude_schedule_id=exclude_schedule_id,
        now_vn=now_saigon(),
        engine=engine,
    )


def reset_custom_commands_scoped(
    *,
    target_owner_id: str | None = None,
    clear_all: bool = False,
    engine: Any = None,
    db_path: pathlib.Path | None = None,
) -> int:
    uid = str(target_owner_id or "").strip()
    if not clear_all and not uid:
        return 0
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> int:
                if clear_all:
                    cur1 = c.execute("DELETE FROM custom_commands")
                    c.execute("DELETE FROM rules_pool WHERE rule_category IN ('custom', 'alias', 'word_mapping', 'scene')")
                    return int(cur1.rowcount or 0)
                cur1 = c.execute("DELETE FROM custom_commands WHERE owner_user_id = ?", (uid,))
                c.execute(
                    "DELETE FROM rules_pool WHERE owner_user_id = ? AND rule_category IN ('custom', 'alias', 'word_mapping', 'scene')",
                    (uid,),
                )
                return int(cur1.rowcount or 0)

            removed = run_write_transaction(conn, _tx)
        finally:
            conn.close()

    invalidate_automation_cache(db_path)
    if engine is not None:
        try:
            ov = getattr(engine, "overlay_rules", None)
            if isinstance(ov, dict):
                if clear_all:
                    ov["user_pools"] = {}
                    ov["aliases"] = {}
                    ov["word_mappings"] = {}
                else:
                    up = ov.setdefault("user_pools", {}).setdefault(uid, {})
                    up["aliases"] = {}
                    up["word_mappings"] = {}
                if hasattr(engine, "_save_overlay"):
                    engine._save_overlay()
        except Exception:
            pass
    return removed


def reset_links_scoped(
    *,
    target_owner_id: str | None = None,
    clear_all: bool = False,
    engine: Any = None,
    db_path: pathlib.Path | None = None,
) -> int:
    uid = str(target_owner_id or "").strip()
    if not clear_all and not uid:
        return 0
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> int:
                has_comp = c.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='compound_automation_rules'"
                ).fetchone()
                if clear_all:
                    cur1 = c.execute("DELETE FROM automation_rules")
                    cur2 = c.execute("DELETE FROM rules_pool WHERE rule_category IN ('if_else', 'link', 'sensor_link')")
                    cur3 = c.execute("DELETE FROM compound_automation_rules") if has_comp else None
                    return int(cur1.rowcount or 0) + int(cur2.rowcount or 0) + int(cur3.rowcount or 0 if cur3 else 0)
                cur1 = c.execute("DELETE FROM automation_rules WHERE owner_user_id = ?", (uid,))
                cur2 = c.execute(
                    "DELETE FROM rules_pool WHERE owner_user_id = ? AND rule_category IN ('if_else', 'link', 'sensor_link')",
                    (uid,),
                )
                cur3 = (
                    c.execute("DELETE FROM compound_automation_rules WHERE owner_user_id = ?", (uid,))
                    if has_comp
                    else None
                )
                return int(cur1.rowcount or 0) + int(cur2.rowcount or 0) + int(cur3.rowcount or 0 if cur3 else 0)

            removed = run_write_transaction(conn, _tx)
        finally:
            conn.close()

    invalidate_automation_cache(db_path)
    if engine is not None:
        try:
            ov = getattr(engine, "overlay_rules", None)
            if isinstance(ov, dict):
                if clear_all:
                    ov["if_else_rules"] = []
                    for u_data in (ov.get("user_pools") or {}).values():
                        if isinstance(u_data, dict):
                            u_data["if_else_rules"] = []
                else:
                    up = ov.setdefault("user_pools", {}).setdefault(uid, {})
                    up["if_else_rules"] = []
                if hasattr(engine, "_save_overlay"):
                    engine._save_overlay()
        except Exception:
            pass
    return removed


def reset_timers_and_schedules_scoped(
    *,
    target_owner_id: str | None = None,
    clear_all: bool = False,
    engine: Any = None,
    db_path: pathlib.Path | None = None,
) -> int:
    uid = str(target_owner_id or "").strip()
    if not clear_all and not uid:
        return 0
    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> int:
                if clear_all:
                    c1 = c.execute("DELETE FROM timers_pool")
                    c2 = c.execute("DELETE FROM schedules")
                    return int(c1.rowcount or 0) + int(c2.rowcount or 0)
                c1 = c.execute("DELETE FROM timers_pool WHERE owner_user_id = ?", (uid,))
                c2 = c.execute("DELETE FROM schedules WHERE owner_user_id = ?", (uid,))
                return int(c1.rowcount or 0) + int(c2.rowcount or 0)

            removed = run_write_transaction(conn, _tx)
        finally:
            conn.close()

    invalidate_automation_cache(db_path)
    if engine is not None:
        try:
            tasks = getattr(engine, "_timer_tasks", {}) or {}
            active = getattr(engine, "active_timers", {}) or {}
            target_tids = [
                tid for tid, info in list(active.items())
                if clear_all or str(info.get("owner_id") or info.get("owner_user_id") or "") == uid
            ]
            for tid in target_tids:
                t = tasks.pop(tid, None)
                if t is not None and not t.done():
                    t.cancel()
                active.pop(tid, None)
                removed = max(removed, 1)
        except Exception:
            pass
    return removed


def create_pending_confirmation(
    *,
    owner_user_id: str,
    owner_tier: int,
    session_key: str,
    action_kind: str,
    payload: dict[str, Any],
    prompt_question: str,
    owner_name: str = "",
    ttl_sec: float = PENDING_CONFIRM_TTL_SEC,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    now_ts = time.time()
    exp_ts = now_ts + max(1.0, float(ttl_sec or PENDING_CONFIRM_TTL_SEC))
    pid = f"pconf_{int(now_ts * 1000)}_{uuid.uuid4().hex[:6]}"
    skey = str(session_key or owner_user_id).strip() or str(owner_user_id)
    payload_str = json.dumps(payload or {}, ensure_ascii=False)

    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> str:
                uid = _ensure_fk_parents(
                    c, owner_user_id=owner_user_id, owner_tier=owner_tier, owner_name=owner_name
                )
                c.execute(
                    """
                    UPDATE pending_confirmations
                    SET status = 'expired'
                    WHERE status = 'pending' AND expires_at <= ?
                    """,
                    (now_ts,),
                )
                c.execute(
                    """
                    UPDATE pending_confirmations
                    SET status = 'superseded'
                    WHERE owner_user_id = ? AND session_key = ? AND status = 'pending'
                    """,
                    (uid, skey),
                )
                c.execute(
                    """
                    INSERT INTO pending_confirmations (
                        pending_id, session_key, owner_user_id, owner_tier,
                        action_kind, payload_json, prompt_question,
                        created_at, expires_at, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                    """,
                    (
                        pid,
                        skey,
                        uid,
                        int(owner_tier if owner_tier in (1, 2, 3) else 1),
                        str(action_kind),
                        payload_str,
                        str(prompt_question or ""),
                        now_ts,
                        exp_ts,
                    ),
                )
                return uid

            resolved_uid = run_write_transaction(conn, _tx)
        finally:
            conn.close()

    return {
        "pending_id": pid,
        "session_key": skey,
        "owner_user_id": resolved_uid,
        "owner_tier": int(owner_tier if owner_tier in (1, 2, 3) else 1),
        "action_kind": str(action_kind),
        "payload": payload or {},
        "prompt_question": str(prompt_question or ""),
        "created_at": now_ts,
        "expires_at": exp_ts,
        "status": "pending",
    }


def _row_to_pending_dict(r: sqlite3.Row) -> dict[str, Any]:
    try:
        payload_obj = json.loads(str(r["payload_json"] or "{}"))
    except Exception:
        payload_obj = {}
    return {
        "pending_id": str(r["pending_id"]),
        "session_key": str(r["session_key"]),
        "owner_user_id": str(r["owner_user_id"]),
        "owner_tier": int(r["owner_tier"] or 1),
        "action_kind": str(r["action_kind"]),
        "payload": payload_obj if isinstance(payload_obj, dict) else {},
        "prompt_question": str(r["prompt_question"] or ""),
        "created_at": float(r["created_at"] or 0.0),
        "expires_at": float(r["expires_at"] or 0.0),
        "status": str(r["status"] or "pending"),
    }


def get_pending_confirmation(
    *,
    owner_user_id: str,
    session_key: str = "",
    db_path: pathlib.Path | None = None,
) -> tuple[dict[str, Any] | None, bool]:
    """Return (active_pending_or_None, was_expired_recently_for_user)."""
    uid = str(owner_user_id or "").strip()
    if not uid:
        return None, False
    skey = str(session_key or "").strip()
    now_ts = time.time()

    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> tuple[dict[str, Any] | None, bool]:
                if skey:
                    cur_exp = c.execute(
                        """
                        UPDATE pending_confirmations
                        SET status = 'expired'
                        WHERE owner_user_id = ? AND session_key = ? AND status = 'pending' AND expires_at <= ?
                        """,
                        (uid, skey, now_ts),
                    )
                    was_exp = int(cur_exp.rowcount or 0) > 0
                    row = c.execute(
                        """
                        SELECT * FROM pending_confirmations
                        WHERE owner_user_id = ? AND session_key = ? AND status = 'pending' AND expires_at > ?
                        ORDER BY created_at DESC LIMIT 1
                        """,
                        (uid, skey, now_ts),
                    ).fetchone()
                else:
                    cur_exp = c.execute(
                        """
                        UPDATE pending_confirmations
                        SET status = 'expired'
                        WHERE owner_user_id = ? AND status = 'pending' AND expires_at <= ?
                        """,
                        (uid, now_ts),
                    )
                    was_exp = int(cur_exp.rowcount or 0) > 0
                    row = c.execute(
                        """
                        SELECT * FROM pending_confirmations
                        WHERE owner_user_id = ? AND status = 'pending' AND expires_at > ?
                        ORDER BY created_at DESC LIMIT 1
                        """,
                        (uid, now_ts),
                    ).fetchone()
                if row is not None:
                    return _row_to_pending_dict(row), False
                return None, was_exp

            return run_write_transaction(conn, _tx)
        finally:
            conn.close()


def inspect_and_consume_pending_confirmation(
    pending_id: str,
    *,
    owner_user_id: str,
    new_status: str = "confirmed",
    expected_action_kind: str | None = None,
    expected_payload_match: dict[str, Any] | None = None,
    db_path: pathlib.Path | None = None,
) -> tuple[str, dict[str, Any] | None]:
    """Atomically inspect and consume/cancel a pending confirmation bound to owner_user_id."""
    pid = str(pending_id or "").strip()
    uid = str(owner_user_id or "").strip()
    if not pid or not uid:
        return "not_found", None
    status_val = "cancelled" if str(new_status).lower() == "cancelled" else "confirmed"
    now_ts = time.time()

    with _DB_LOCK:
        target = _resolve_db(db_path)
        conn = get_connection(target)
        try:
            def _tx(c: sqlite3.Connection) -> tuple[str, dict[str, Any] | None]:
                c.execute(
                    "UPDATE pending_confirmations SET status = 'expired' WHERE status = 'pending' AND expires_at <= ?",
                    (now_ts,),
                )
                row = c.execute(
                    "SELECT * FROM pending_confirmations WHERE pending_id = ?",
                    (pid,),
                ).fetchone()
                if row is None:
                    return "not_found", None
                row_dict = _row_to_pending_dict(row)
                if str(row["owner_user_id"]) != uid:
                    return "wrong_owner", row_dict
                if str(row["status"]) == "expired" or float(row["expires_at"] or 0.0) <= now_ts:
                    if str(row["status"]) == "pending":
                        c.execute(
                            "UPDATE pending_confirmations SET status = 'expired' WHERE pending_id = ?",
                            (pid,),
                        )
                    row_dict["status"] = "expired"
                    return "expired", row_dict
                if str(row["status"]) != "pending":
                    return "already_used", row_dict
                if expected_action_kind is not None and str(row["action_kind"]) != str(expected_action_kind):
                    return "wrong_action", row_dict
                if expected_payload_match:
                    row_payload = row_dict.get("payload") or {}
                    for k, expected_v in expected_payload_match.items():
                        if str(row_payload.get(k) or "") != str(expected_v or ""):
                            return "wrong_action", row_dict
                cur = c.execute(
                    """
                    UPDATE pending_confirmations
                    SET status = ?
                    WHERE pending_id = ? AND owner_user_id = ? AND status = 'pending' AND expires_at > ?
                    """,
                    (status_val, pid, uid, now_ts),
                )
                if int(cur.rowcount or 0) != 1:
                    return "already_used", row_dict
                row_dict["status"] = status_val
                return "ok", row_dict

            return run_write_transaction(conn, _tx)
        finally:
            conn.close()


def consume_or_cancel_pending_confirmation(
    pending_id: str,
    *,
    owner_user_id: str,
    new_status: str = "confirmed",
    expected_action_kind: str | None = None,
    expected_payload_match: dict[str, Any] | None = None,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any] | None:
    reason, row_dict = inspect_and_consume_pending_confirmation(
        pending_id,
        owner_user_id=owner_user_id,
        new_status=new_status,
        expected_action_kind=expected_action_kind,
        expected_payload_match=expected_payload_match,
        db_path=db_path,
    )
    return row_dict if reason == "ok" else None
