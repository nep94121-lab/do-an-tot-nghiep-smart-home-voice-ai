"""Module backend.live.tool_dispatcher_mixin: Điều phối Tool Calls và Thu âm Cấp quyền Giọng nói cho Gemini Live."""

from __future__ import annotations

import asyncio
import copy
import re
import time
from types import SimpleNamespace
from typing import Any

from google.genai import types

from backend.api.deps import (
    _REST_ENGINE,
    broadcast_rest_state_to_bridges as _broadcast_rest_state_to_bridges,
)
from backend.automation_nlu import (
    _deny_mutation_error,
    _parse_clock_hhmm_vi,
    execute_immediate_mutation,
    execute_saved_custom_command,
    format_pool_items_summary,
    handle_confirmation_reply,
    handle_pending_interruption_if_any,
    parse_multi_steps_from_text,
    prepare_pending_mutation,
    reset_summary_vi,
)
from backend.automation_repo import (
    GUEST_ONLY_TOGGLE_MSG_VI,
    can_user_create_links,
    check_steps_rbac,
    check_tier1_schedule_conflict,
    find_custom_command_by_norm,
    find_custom_command_by_text,
    format_device_action_vi,
    list_custom_commands,
    match_custom_command_with_ambiguity,
    resolve_target_user_by_query,
)
from backend.live.prompt_builder import FIXED_REJECTION_PHRASE_VI
from backend.voice.enrollment_quality import check_enrollment_quality_gate



def _is_explicit_edit_custom_command_utterance(heard_text: str) -> bool:
    """True when the spoken turn explicitly asks to edit/update an existing custom command (not create/teach/add)."""
    raw = str(heard_text or "").strip()
    if not raw:
        return False
    from backend.voice.vietnamese_policy import strip_vi_accents

    norm = re.sub(r"[^a-z0-9]+", " ", strip_vi_accents(raw.lower())).strip()
    if not norm:
        return False
    if re.search(r"^(?:hay |vui long |giup toi |giup minh )?(?:tao|day|them|luu|dat)\b", norm):
        return False
    return bool(
        re.search(
            r"(?:^|\s)(?:sua|chinh sua|doi|thay doi|cap nhat)\s+(?:lai\s+)?(?:lenh|khau lenh|cau|ngu canh|kich ban)\b",
            norm,
        )
    )


def _is_explicit_create_custom_command_utterance(heard_text: str) -> bool:
    """True when the spoken turn explicitly asks to create/teach/add a custom command (not edit/toggle)."""
    raw = str(heard_text or "").strip()
    if not raw:
        return False
    from backend.voice.vietnamese_policy import strip_vi_accents

    norm = re.sub(r"[^a-z0-9]+", " ", strip_vi_accents(raw.lower())).strip()
    if not norm:
        return False
    if re.search(
        r"^(?:hay |vui long |giup toi |giup minh )?(?:sua|chinh sua|doi|thay doi|cap nhat|tat|bat|vo hieu|kich hoat)\b",
        norm,
    ):
        return False
    if re.search(
        r"(?:^|\s)(?:sua|chinh sua|doi|thay doi|cap nhat)\s+(?:lai\s+)?(?:lenh|khau lenh|cau|ngu canh|kich ban)\b",
        norm,
    ):
        return False
    return bool(
        re.search(
            r"(?:^|\s)(?:tao|day|them|dat|luu|gan|cai)\s+(?:moi\s+)?(?:lenh|khau lenh|cau|ngu canh|kich ban)\b"
            r"|(?:^|\s)tu gio\s+(?:neu|khi)\s+(?:toi|minh|em|anh|chi)?\s*noi\b",
            norm,
        )
    )


class LiveToolDispatcherMixin:
    """Mixin xử lý luồng thu âm cấp quyền giọng nói và thực thi các Function Calls từ Gemini Live."""

    engine: Any
    voice_auth: Any
    knowledge_rag: Any
    gemini_session: Any
    last_mic_turn_blocked: bool
    last_mic_auth_result: dict[str, Any] | None

    async def _run_voice_enrollment_sequence(
        self, duration_seconds: int, target_tier: int, target_name: str
    ) -> None:
        try:
            sig_dev = str(
                (self.engine.pending_voice_enrollment or {}).get("signal_device_id")
                or self.engine.system_policies.get("enrollment_signal_device_id", "living_room_light")
            )
            await asyncio.sleep(1.2)
            await self.engine.blink_signal_light(sig_dev, pulse_sec=0.35)
            await self.send_ws_json({
                "type": "start_voice_capture",
                "duration_seconds": duration_seconds,
                "target_tier": target_tier,
                "target_name": target_name,
                "message": f"💡 Đèn đã nháy! Hãy nói trong {duration_seconds} giây để thu âm cấp quyền Cấp {target_tier}...",
            })
            await asyncio.sleep(float(duration_seconds) + 2.2)
            if (
                self.engine.pending_voice_enrollment
                and self.engine.pending_voice_enrollment.get("step") == "RECORDING"
            ):
                await self._process_completed_voice_enrollment(b"")
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

    async def _process_completed_voice_enrollment(
        self,
        pcm_bytes: bytes,
        self_check_pcm_bytes: bytes | None = None,
    ) -> dict[str, Any]:
        if not self.engine.pending_voice_enrollment:
            return {"ok": False, "status": "NO_PENDING_ENROLLMENT"}
        if self.engine.pending_voice_enrollment.get("step") != "RECORDING":
            return {"ok": False, "status": "INVALID_ENROLLMENT_STEP"}

        self.engine.pending_voice_enrollment["step"] = "ANALYZING"
        sig_dev = str(
            self.engine.pending_voice_enrollment.get("signal_device_id")
            or self.engine.system_policies.get("enrollment_signal_device_id", "living_room_light")
        )

        await self.engine.blink_signal_light(sig_dev, pulse_sec=0.25)
        await self.send_ws_json({
            "type": "voice_enrollment_captured",
            "message": "✅ Đã thu âm! Đang kiểm định chất lượng mẫu đăng ký (11s + câu kiểm tra 3s)...",
        })

        # Bắt buộc 100% kiểm định chất lượng nghiêm ngặt phía server (11s + self-check 3s)
        gate_res = check_enrollment_quality_gate(
            enroll_pcm=pcm_bytes,
            self_check_pcm=self_check_pcm_bytes,
            sr=16000,
            require_self_check=True,
        )
        if not gate_res.get("ok"):
            self.engine.pending_voice_enrollment = None
            rej_spoken = str(gate_res.get("message") or "Mẫu giọng đăng ký không đạt chuẩn chất lượng, vui lòng thu âm lại.")
            await self.send_ws_json({
                "type": "voice_enrollment_rejected_quality",
                "reason": gate_res.get("reason"),
                "message": rej_spoken,
                "result": gate_res,
            })
            if self.gemini_session is not None:
                try:
                    await self.gemini_session.send_client_content(
                        turns=[types.Content(role="user", parts=[types.Part(text=f"BẮT BUỘC nói đúng câu: '{rej_spoken}'")])],
                        turn_complete=True,
                    )
                except Exception:
                    pass
            return gate_res

        target_tier_req = int(self.engine.pending_voice_enrollment.get("target_tier", 3))
        if pcm_bytes and len(pcm_bytes) >= 3200:
            dup_res = self.voice_auth.check_duplicate_voice_gate(
                pcm_bytes,
                target_tier=target_tier_req,
            )
            if dup_res.is_duplicate:
                self.engine.pending_voice_enrollment = None
                rej_spoken = (
                    f"Từ chối lưu! Giọng vừa thu trùng với {dup_res.matched_name} đã có trong nhà. "
                    f"Hệ thống bảo vệ nguyên vẹn quyền Cấp {dup_res.matched_tier} của bạn và không lưu thành Cấp {target_tier_req}."
                )
                await self.send_ws_json({
                    "type": "voice_enrollment_rejected_duplicate",
                    "reason": dup_res.reason,
                    "matched_name": dup_res.matched_name,
                    "matched_tier": dup_res.matched_tier,
                    "message": rej_spoken,
                })
                if self.gemini_session is not None:
                    try:
                        await self.gemini_session.send_client_content(
                            turns=[types.Content(role="user", parts=[types.Part(text=f"BẮT BUỘC nói đúng câu: '{rej_spoken}'")])],
                            turn_complete=True,
                        )
                    except Exception:
                        pass
                return {"ok": False, "status": "DUPLICATE_VOICE", "reason": dup_res.reason, "message": rej_spoken}

        analysis = self.voice_auth.analyze_voice_pcm16k(pcm_bytes)
        res = await self.engine.stage_voice_enrollment_analysis(
            f0_hz=analysis["f0_hz"],
            centroid_hz=analysis["centroid_hz"],
            embedding=analysis["embedding"],
            duration_sec=analysis.get("duration_sec", 12.0),
        )
        if self.engine.pending_voice_enrollment is not None:
            self.engine.pending_voice_enrollment["quality_gate_passed"] = True
            self.engine.pending_voice_enrollment["verified_pcm_bytes"] = pcm_bytes
            self.engine.pending_voice_enrollment["verified_self_check_bytes"] = self_check_pcm_bytes

        if res.get("status") == "VOICE_ENROLLMENT_COMPLETED" and res.get("target_user"):
            u = res["target_user"]
            enroll_res = self.voice_auth.enroll_tier_voice_from_pcm16k(
                pcm_bytes=pcm_bytes,
                self_check_pcm_bytes=self_check_pcm_bytes,
                user_id=u["id"],
                user_name=u["name"],
                tier=u["tier"],
                role=u["role"],
            )
            if not enroll_res.get("ok"):
                return enroll_res

        spoken_msg = res.get("exact_spoken_reply", "Đã thu âm đủ và phân tích xong. Người ấy tên là gì?")
        await self._sync_rules_context_to_gemini(spoken_msg)

        if self.gemini_session is not None:
            try:
                self._reset_turn_metrics(anchor_ts=time.perf_counter())
                await self.gemini_session.send_client_content(
                    turns=[
                        types.Content(
                            role="user",
                            parts=[
                                types.Part(
                                    text=(
                                        f"[HỆ THỐNG ĐÃ THU ÂM ĐỦ VÀ PHÂN TÍCH XONG GIỌNG NÓI]: "
                                        f"KHÔNG gọi thêm tool nào lúc này. "
                                        f"BẮT BUỘC nói to, rõ ràng, ngắn gọn đúng câu này: '{spoken_msg}'"
                                    )
                                )
                            ],
                        )
                    ],
                    turn_complete=True,
                )
            except Exception:
                pass
        return res

    def _actor_session(self) -> Any:
        if hasattr(self, "_resolve_ws_session"):
            try:
                sess = self._resolve_ws_session()
                if sess is not None and getattr(sess, "is_authenticated", False):
                    return sess
            except Exception:
                pass
        return SimpleNamespace(
            user_id=str(getattr(self.engine, "_current_user_id", "") or "tuan_anh"),
            tier=int(getattr(self.engine, "current_tier", 3) or 3),
            display_name=str(self.engine.get_current_user_name() or "User"),
            role=str(getattr(self.engine, "current_role", "GUEST") or "GUEST"),
            session_id=f"live:{id(self)}",
            token_hash="",
        )

    @staticmethod
    def _wrap_nlu_tool_result(nlu_res: dict[str, Any]) -> dict[str, Any]:
        payload = dict((nlu_res or {}).get("payload") or {})
        spoken = str(
            payload.get("exact_spoken_reply")
            or payload.get("reply")
            or payload.get("error")
            or ""
        ).strip()
        if spoken and "instruction_for_ai" not in payload:
            payload["instruction_for_ai"] = (
                f"BẮT BUỘC nói ngắn gọn, đúng nguyên văn câu sau: '{spoken}'"
            )
        if "message" not in payload and spoken:
            payload["message"] = spoken
        return payload

    async def _exec_immediate_live_nlu(
        self,
        *,
        actor_sess: Any,
        live_session_key: str,
        action_kind: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        nlu_res = await execute_immediate_mutation(
            engine=self.engine,
            session=actor_sess,
            source="gemini_live",
            session_key=live_session_key,
            action_kind=action_kind,
            payload=payload,
        )
        wrapped = self._wrap_nlu_tool_result(nlu_res)
        if wrapped.get("ok"):
            try:
                await _broadcast_rest_state_to_bridges()
            except Exception:
                pass
        return wrapped

    async def handle_tool_call(self, fc: Any) -> dict[str, Any]:
        name = fc.name
        args = dict(fc.args or {})

        if hasattr(self, "_bind_actor_to_engine"):
            actor = self._bind_actor_to_engine()
            if not actor.is_authenticated or actor.is_expired():
                rej_msg = FIXED_REJECTION_PHRASE_VI
                await self.send_ws_json({
                    "type": "rbac_blocked",
                    "action": name,
                    "role": "UNKNOWN",
                    "reason": rej_msg,
                })
                return {
                    "ok": False,
                    "rbac_blocked": True,
                    "error": rej_msg,
                    "message": rej_msg,
                    "rejection_speech": rej_msg,
                    "exact_spoken_reply": rej_msg,
                    "instruction_for_ai": f"TUYỆT ĐỐI KHÔNG thực hiện lệnh. Chỉ nói ngắn gọn đúng câu: '{rej_msg}'",
                }

        actor_sess = self._actor_session()
        actor_uid = str(getattr(actor_sess, "user_id", "") or "tuan_anh").strip()
        actor_tier = int(getattr(actor_sess, "tier", 3) or 3)
        live_session_key = f"live:{actor_uid}"

        _admin_tools = (
            "grant_user_permission",
            "revoke_user_permission",
            "manage_member_link_permission",
            "set_query_permission_policy",
            "admin_update_system_policy",
            "admin_upsert_knowledge_rag",
            "factory_reset",
        )
        if name in _admin_tools:
            ok_cap1_sess = True
            if hasattr(self, "_is_ws_cap1_authorized"):
                ok_cap1_sess, _ = self._is_ws_cap1_authorized()
            if not ok_cap1_sess or self.engine.current_tier != 1 or str(self.engine.current_role).upper() not in ("ADMIN", "OWNER"):
                err_nlu = _deny_mutation_error(
                    session=actor_sess,
                    source="gemini_live",
                    category=f"rbac_deny_{name}",
                    msg=GUEST_ONLY_TOGGLE_MSG_VI if actor_tier >= 3 else "Chỉ chủ nhà cấp 1 mới có quyền thực hiện lệnh này.",
                    status_code=403,
                    target=name,
                )
                return self._wrap_nlu_tool_result(err_nlu)

        if self.last_mic_turn_blocked or self.engine.current_role == "UNKNOWN" or self.engine.current_tier >= 4:
            rej_msg = FIXED_REJECTION_PHRASE_VI
            await self.send_ws_json({
                "type": "rbac_blocked",
                "action": name,
                "role": "UNKNOWN",
                "reason": rej_msg,
            })
            return {
                "ok": False,
                "rbac_blocked": True,
                "error": rej_msg,
                "exact_spoken_reply": rej_msg,
                "instruction_for_ai": f"TUYỆT ĐỐI KHÔNG thực hiện lệnh. Chỉ nói ngắn gọn đúng câu: '{rej_msg}'",
            }

        if name in ("start_voice_enrollment", "finalize_voice_enrollment"):
            msg_ret = "Tính năng nhận diện giọng nói đã được gỡ bỏ; phân quyền dùng tài khoản và lời mời."
            return {"ok": False, "status": "RETIRED_ENDPOINT", "error": msg_ret, "exact_spoken_reply": msg_ret}

        heard_turn_raw = "".join(getattr(self, "turn_in_tx", []) or []).strip()
        if heard_turn_raw:
            from backend.voice.vietnamese_policy import (
                FOREIGN_INPUT_REPLY_VI,
                is_foreign_or_nonsense_input,
            )

            is_bad_lang, bad_kind = is_foreign_or_nonsense_input(heard_turn_raw)
            if is_bad_lang and bad_kind == "foreign":
                return {
                    "ok": False,
                    "executed": False,
                    "foreign_language_blocked": True,
                    "error": FOREIGN_INPUT_REPLY_VI,
                    "reply": FOREIGN_INPUT_REPLY_VI,
                    "exact_spoken_reply": FOREIGN_INPUT_REPLY_VI,
                    "instruction_for_ai": (
                        f"TUYỆT ĐỐI KHÔNG thực hiện lệnh. Chỉ đáp đúng nguyên văn: '{FOREIGN_INPUT_REPLY_VI}'"
                    ),
                }

        _unified_registry_tools = (
            "edit_timer",
            "edit_schedule",
            "toggle_schedule",
            "create_custom_command",
            "list_custom_commands",
            "edit_custom_command",
            "delete_custom_command",
            "run_custom_command",
            "create_automation_rule",
            "list_automation_rules",
            "edit_automation_rule",
            "toggle_automation_rule",
            "delete_automation_rule",
            "reset_automations",
            "set_house_mode",
            "configure_away_mode",
            "get_ui_guidance",
        )
        if name in {"control_device", "set_device", "run_custom_scene", "execute_alias_rule"}:
            await handle_pending_interruption_if_any(
                raw_text=name,
                engine=self.engine,
                session=actor_sess,
                source="gemini_live",
                session_key=live_session_key,
                is_new_valid_intent=True,
            )
        if name in _unified_registry_tools or (
            name == "create_schedule" and (args.get("weekdays") or str(args.get("schedule_type") or "").lower() == "weekly")
        ):
            from backend.ai_tool_registry import dispatch_tool as _dispatch_unified_tool

            call_args = dict(args)
            dispatch_name = name
            if name == "create_custom_command" and _is_explicit_edit_custom_command_utterance(heard_turn_raw):
                edit_phrase = str(call_args.get("phrase") or "").strip()
                owner_lookup = None if actor_tier == 1 else actor_uid
                existing_edit = (
                    find_custom_command_by_norm(edit_phrase, owner_user_id=owner_lookup, include_disabled=True)
                    if edit_phrase
                    else None
                )
                if existing_edit is not None:
                    dispatch_name = "edit_custom_command"
                    call_args["command_id"] = existing_edit["command_id"]
            elif (
                name == "edit_custom_command"
                and not (
                    "enabled" in call_args
                    and call_args.get("enabled") is not None
                    and not call_args.get("steps")
                    and not call_args.get("steps_text")
                )
                and _is_explicit_create_custom_command_utterance(heard_turn_raw)
            ):
                create_phrase = str(call_args.get("phrase") or call_args.get("new_phrase") or "").strip()
                owner_lookup = None if actor_tier == 1 else actor_uid
                if not create_phrase and call_args.get("command_id"):
                    cid_lookup = str(call_args.get("command_id") or "").strip()
                    hit_cmd = next(
                        (
                            c
                            for c in list_custom_commands(include_disabled=True, owner_user_id=owner_lookup)
                            if c["command_id"] == cid_lookup
                        ),
                        None,
                    )
                    if hit_cmd is not None:
                        create_phrase = str(hit_cmd.get("phrase") or "").strip()
                existing_create_dup = (
                    find_custom_command_by_norm(create_phrase, owner_user_id=owner_lookup, include_disabled=True)
                    if create_phrase
                    else None
                )
                if existing_create_dup is not None and (call_args.get("steps") or call_args.get("steps_text")):
                    dispatch_name = "create_custom_command"
                    call_args["phrase"] = create_phrase
                    call_args.pop("overwrite", None)
            if name == "get_ui_guidance" and not str(call_args.get("query") or "").strip():
                heard_for_guide = "".join(getattr(self, "turn_in_tx", []) or []).strip()
                if heard_for_guide:
                    call_args["query"] = heard_for_guide
            res_u = await _dispatch_unified_tool(
                dispatch_name,
                call_args,
                engine=self.engine,
                session=actor_sess,
                source="gemini_live",
                session_key=live_session_key,
            )
            if res_u.get("ok") and not res_u.get("requires_confirmation"):
                await _broadcast_rest_state_to_bridges()
            return res_u

        if name == "list_devices":
            devices = self.engine.list_accessible_devices(actor_tier=actor_tier)
            summary = ", ".join(f"{d['name']} {d['state_vi']}" for d in devices)
            bh = self.engine.get_board_health() if hasattr(self.engine, "get_board_health") else None
            if isinstance(bh, dict) and not bh.get("online", True):
                ls_vi = str(bh.get("last_seen_vi") or "").strip()
                st_vi = str(bh.get("status_vi") or "Mất kết nối").lower()
                summary = (
                    (summary + ". " if summary else "")
                    + f"Mạch hiện đang {st_vi}"
                    + (f" (lần cuối: {ls_vi})" if ls_vi else "")
                )
            return {
                "ok": True,
                "count": len(devices),
                "devices": devices,
                **({"board_health": bh} if isinstance(bh, dict) else {}),
                "summary_vi": summary,
            }

        if name == "get_device_state":
            dev_id = str(args.get("device_id") or "").strip()
            rec = self.engine.get_device_state_record(dev_id, actor_tier=actor_tier)
            if not rec.get("ok"):
                if rec.get("rbac_blocked"):
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category="rbac_deny_get_device_state",
                            msg=FIXED_REJECTION_PHRASE_VI,
                            status_code=403,
                            target=dev_id or "device",
                        )
                    )
                return rec
            bh = self.engine.get_board_health() if hasattr(self.engine, "get_board_health") else None
            return {
                "ok": True,
                "device": rec,
                **({"board_health": bh} if isinstance(bh, dict) else {}),
            }

        if name == "read_sensors":
            if hasattr(self.engine, "sync_from_shared_store"):
                try:
                    self.engine.sync_from_shared_store(force=False)
                except Exception:
                    pass
            sensors = self.engine.read_all_sensors()
            return {
                "ok": True,
                "sensors": {
                    "temperature_c": sensors["temperature_c"],
                    "humidity_pct": sensors["humidity_pct"],
                    "heat_index_c": sensors["heat_index_c"],
                    "soil_moisture_pct": sensors["soil_moisture_pct"],
                    "soil_status": sensors["soil_status"],
                    "sound_detected": bool(sensors.get("sound_detected", False)),
                    "sound_status": str(sensors.get("sound_status", "Yên tĩnh")),
                    "sound_event_count": int(sensors.get("sound_event_count", 0) or 0),
                    "sound_last_event_at": float(sensors.get("sound_last_event_at", 0.0) or 0.0),
                    "sound_pin": str(sensors.get("sound_pin", "D5 (GPIO 14)")),
                    "sound": dict(sensors.get("sound") or {}),
                },
            }

        if name == "get_current_time":
            from backend.engine.constants_and_time import get_vn_now

            now_vn = get_vn_now()
            reply_time = f"Bây giờ là {now_vn.hour:02d} giờ {now_vn.minute:02d} phút."
            return {
                "ok": True,
                "kind": "time_query",
                "time_hhmm": now_vn.strftime("%H:%M"),
                "timezone": "Asia/Ho_Chi_Minh",
                "reply": reply_time,
                "exact_spoken_reply": reply_time,
            }

        if name == "set_device":
            dev_id = str(args.get("device_id") or "").strip()
            act = args.get("action")
            b_pct = args.get("brightness_pct")
            ok_v, v_info = self.engine.validate_device_set_request(
                dev_id,
                action=act,
                brightness_pct=b_pct,
                actor_tier=actor_tier,
            )
            if not ok_v:
                if v_info.get("rbac_blocked"):
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category="rbac_deny_set_device",
                            msg=FIXED_REJECTION_PHRASE_VI,
                            status_code=403,
                            target=dev_id or "device",
                        )
                    )
                return v_info
            cid = v_info["device_id"]
            norm_act = v_info["action"]
            params = v_info["params"]
            res_set = await self.engine.set_device_parameters(
                device_id=cid,
                action=norm_act,
                brightness_pct=params.get("brightness_pct"),
                source="gemini_live",
                request_tier=actor_tier,
                request_role=str(getattr(actor_sess, "role", self.engine.current_role)),
                request_user_name=str(getattr(actor_sess, "display_name", self.engine.get_current_user_name())),
                request_user_id=actor_uid,
            )
            if not res_set.get("ok"):
                if res_set.get("rbac_blocked"):
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category="rbac_deny_set_device",
                            msg=FIXED_REJECTION_PHRASE_VI,
                            status_code=403,
                            target=cid,
                        )
                    )
                if res_set.get("board_offline"):
                    from backend.voice.vietnamese_policy import ensure_vietnamese_reply

                    spoken_off = ensure_vietnamese_reply(
                        str(res_set.get("exact_spoken_reply") or res_set.get("error") or "")
                    )
                    return {
                        **res_set,
                        "ok": False,
                        "executed": False,
                        "board_offline": True,
                        "delivery_status": "BOARD_OFFLINE",
                        "status_code": 503,
                        "reply": spoken_off,
                        "exact_spoken_reply": spoken_off,
                        "instruction_for_ai": (
                            f"Mạch đang mất kết nối. TUYỆT ĐỐI KHÔNG nói đã thực hiện. "
                            f"BẮT BUỘC nói ngắn gọn đúng nguyên văn câu sau: '{spoken_off}'"
                        ),
                    }
                return res_set
            from backend.voice.vietnamese_policy import ensure_vietnamese_reply

            spoken_set = ensure_vietnamese_reply(str(res_set.get("exact_spoken_reply") or "Đã thực hiện."))
            return {
                **res_set,
                "ok": True,
                "executed": True,
                "confirmed": True,
                "requires_confirmation": False,
                "reply": spoken_set,
                "exact_spoken_reply": spoken_set,
                "instruction_for_ai": f"BẮT BUỘC nói ngắn gọn, đúng nguyên văn câu sau: '{spoken_set}'",
            }

        if name == "list_timers":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_list_timers",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="timers",
                    )
                )
            from backend.automation_repo import list_pending_timers

            owner_q = None if actor_tier == 1 else actor_uid
            db_timers = list_pending_timers(owner_user_id=owner_q)
            seen_ids: set[str] = set()
            items: list[dict[str, Any]] = []
            now_ep = time.time()
            for t in db_timers:
                tid = str(t.get("timer_id") or "")
                seen_ids.add(tid)
                fire_ep = float(t.get("fire_at") or t.get("fire_at_epoch") or 0.0)
                rem = max(0, int(round(fire_ep - now_ep)))
                items.append({
                    "timer_id": tid,
                    "device_id": t.get("device_id"),
                    "action": t.get("action"),
                    "label": t.get("label") or format_device_action_vi(str(t.get("device_id") or ""), str(t.get("action") or "")),
                    "remaining_seconds": rem,
                    "repeat": t.get("repeat") or t.get("repeat_rule") or "once",
                    "owner_user_id": t.get("owner_user_id"),
                })
            for tid, tinfo in list(getattr(self.engine, "active_timers", {}).items()):
                if tid in seen_ids:
                    continue
                t_owner = str(tinfo.get("owner_id") or tinfo.get("owner_user_id") or "")
                if actor_tier > 1 and t_owner != actor_uid:
                    continue
                rem = max(0, int(round(float(tinfo.get("fire_at") or 0.0) - now_ep)))
                items.append({
                    "timer_id": tid,
                    "device_id": tinfo.get("raw_target") or tinfo.get("device_id"),
                    "action": tinfo.get("action"),
                    "label": tinfo.get("label") or "",
                    "remaining_seconds": rem,
                    "repeat": tinfo.get("repeat") or "once",
                    "owner_user_id": t_owner,
                })
            return {"ok": True, "count": len(items), "timers": items}

        if name == "create_timer":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_create_timer",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="timers",
                    )
                )
            dev_id = self.engine.resolve_canonical_device_id(str(args.get("device_id") or ""))
            act = str(args.get("action") or "").strip().lower()
            if dev_id not in self.engine.devices and dev_id not in ("all_lights", "all_devices"):
                return {"ok": False, "status_code": 404, "error": "Thiết bị không tồn tại trong hệ thống."}
            if act not in ("open", "close", "turn_on", "turn_off"):
                return {"ok": False, "status_code": 400, "error": "Hành động hẹn giờ không hợp lệ."}
            if dev_id == "main_door" and act in ("turn_on", "turn_off"):
                act = "open" if act == "turn_on" else "close"
            try:
                hrs = float(args.get("hours") or 0)
                mins = float(args.get("minutes") or 0)
                secs = float(args.get("seconds") or 0)
            except (TypeError, ValueError):
                return {"ok": False, "status_code": 400, "error": "Thời gian hẹn giờ không hợp lệ."}
            total_sec = hrs * 3600.0 + mins * 60.0 + secs
            if total_sec <= 0 or total_sec > 365.0 * 86400.0:
                return {"ok": False, "status_code": 400, "error": "Thời gian hẹn giờ phải lớn hơn 0 giây."}
            repeat = str(args.get("repeat") or "once").strip().lower()
            if repeat not in ("once", "daily", "weekly", "hourly", "monthly"):
                return {"ok": False, "status_code": 400, "error": "Chế độ lặp lại không hợp lệ."}
            expand_devs = (
                ["living_room_light", "bedroom_light"]
                if dev_id == "all_lights"
                else (list(self.engine.devices.keys()) if dev_id == "all_devices" else [dev_id])
            )
            for td in expand_devs:
                allowed_td, _ = self.engine.check_device_permission(td, actor_tier=actor_tier)
                if not allowed_td:
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category="rbac_deny_create_timer_device",
                            msg=FIXED_REJECTION_PHRASE_VI,
                            status_code=403,
                            target=td,
                        )
                    )
            conflict_msg = check_tier1_schedule_conflict(
                actor_tier=actor_tier,
                fire_epoch=time.time() + total_sec,
                schedule_type=repeat,
                engine=self.engine,
            )
            if conflict_msg:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="tier1_timer_conflict",
                        msg=conflict_msg,
                        status_code=409,
                        target="timers",
                    )
                )
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="create_timer",
                payload={
                    "device_id": dev_id,
                    "action": act,
                    "hours": hrs,
                    "minutes": mins,
                    "seconds": secs,
                    "repeat": repeat,
                },
            )

        if name == "delete_timer":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_delete_timer",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="timers",
                    )
                )
            from backend.automation_repo import list_pending_timers

            tid = str(args.get("timer_id") or "").strip()
            dev_id = str(args.get("device_id") or "").strip()
            if not tid and not dev_id:
                return {"ok": False, "status_code": 400, "error": "Cần chọn mã hẹn giờ hoặc thiết bị cần hủy."}
            if tid:
                existing_t = self.engine.active_timers.get(tid) or next(
                    (r for r in list_pending_timers() if str(r.get("timer_id") or "") == tid),
                    None,
                )
                if existing_t is None:
                    return {"ok": False, "status_code": 404, "error": "Không tìm thấy hẹn giờ cần xóa."}
                t_owner = str(existing_t.get("owner_user_id") or existing_t.get("owner_id") or "")
                t_owner_tier = int(existing_t.get("owner_tier") or 1)
                if actor_tier > 1 and (t_owner_tier == 1 or t_owner != actor_uid):
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category="rbac_deny_delete_timer_cross_owner",
                            msg=FIXED_REJECTION_PHRASE_VI,
                            status_code=403,
                            target=tid,
                        )
                    )
            else:
                dev_id = self.engine.resolve_canonical_device_id(dev_id)
                if dev_id not in self.engine.devices and dev_id not in ("all_lights", "all_devices"):
                    return {"ok": False, "status_code": 404, "error": "Thiết bị không tồn tại."}
                if dev_id in self.engine.devices:
                    allowed_td, _ = self.engine.check_device_permission(dev_id, actor_tier=actor_tier)
                    if not allowed_td:
                        return self._wrap_nlu_tool_result(
                            _deny_mutation_error(
                                session=actor_sess,
                                source="gemini_live",
                                category="rbac_deny_delete_timer_device",
                                msg=FIXED_REJECTION_PHRASE_VI,
                                status_code=403,
                                target=dev_id,
                            )
                        )
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="delete_timer",
                payload={"timer_id": tid, "device_id": dev_id},
            )

        if name == "list_schedules":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_list_schedules",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="schedules",
                    )
                )
            from backend.automation_repo import list_schedules as _list_schedules

            owner_q = None if actor_tier == 1 else actor_uid
            scheds = _list_schedules(include_disabled=False, owner_user_id=owner_q)
            return {
                "ok": True,
                "count": len(scheds),
                "schedules": [
                    {
                        "schedule_id": s.get("schedule_id"),
                        "device_id": s.get("device_id"),
                        "action": s.get("action"),
                        "time_hhmm": s.get("time_hhmm"),
                        "schedule_type": s.get("schedule_type"),
                        "label": s.get("label"),
                        "owner_user_id": s.get("owner_user_id"),
                    }
                    for s in scheds
                ],
            }

        if name == "create_schedule":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_create_schedule",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="schedules",
                    )
                )
            dev_id = self.engine.resolve_canonical_device_id(str(args.get("device_id") or ""))
            act = str(args.get("action") or "").strip().lower()
            hhmm = str(args.get("time_hhmm") or "").strip()
            sc_type = str(args.get("schedule_type") or "once").strip().lower()
            if dev_id not in self.engine.devices:
                return {"ok": False, "status_code": 404, "error": "Thiết bị không tồn tại."}
            if act not in ("open", "close", "turn_on", "turn_off"):
                return {"ok": False, "status_code": 400, "error": "Hành động đặt lịch không hợp lệ."}
            if dev_id == "main_door" and act in ("turn_on", "turn_off"):
                act = "open" if act == "turn_on" else "close"
            if sc_type not in ("once", "daily"):
                return {"ok": False, "status_code": 400, "error": "Loại lịch chỉ hỗ trợ một lần hoặc hằng ngày."}
            try:
                from backend.automation_repo import _parse_hhmm_parts

                _, _, hhmm_norm = _parse_hhmm_parts(hhmm)
            except Exception:
                return {"ok": False, "status_code": 400, "error": "Định dạng giờ không hợp lệ, hãy dùng dạng HH:MM."}
            allowed_td, _ = self.engine.check_device_permission(dev_id, actor_tier=actor_tier)
            if not allowed_td:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_create_schedule_device",
                        msg=FIXED_REJECTION_PHRASE_VI,
                        status_code=403,
                        target=dev_id,
                    )
                )
            conflict_msg = check_tier1_schedule_conflict(
                actor_tier=actor_tier,
                time_hhmm=hhmm_norm,
                schedule_type=sc_type,
                engine=self.engine,
            )
            if conflict_msg:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="tier1_schedule_conflict",
                        msg=conflict_msg,
                        status_code=409,
                        target="schedules",
                    )
                )
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="create_schedule",
                payload={
                    "target_devs": [dev_id],
                    "action": act,
                    "time_hhmm": hhmm_norm,
                    "schedule_type": sc_type,
                },
            )

        if name == "delete_schedule":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_delete_schedule",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="schedules",
                    )
                )
            from backend.automation_repo import list_schedules as _list_schedules

            sid = str(args.get("schedule_id") or "").strip()
            hhmm = str(args.get("time_hhmm") or "").strip()
            if not sid and not hhmm:
                return {"ok": False, "status_code": 400, "error": "Cần chọn mã lịch hoặc giờ HH:MM cần xóa."}
            all_scheds = _list_schedules(include_disabled=True)
            target_s = None
            if sid:
                target_s = next((s for s in all_scheds if s.get("schedule_id") == sid), None)
            elif hhmm:
                cand = [s for s in all_scheds if s.get("time_hhmm") == hhmm]
                if actor_tier > 1:
                    own_cand = [s for s in cand if s.get("owner_user_id") == actor_uid]
                    target_s = own_cand[0] if own_cand else (cand[0] if cand else None)
                else:
                    target_s = cand[0] if cand else None
            if target_s is None:
                return {"ok": False, "status_code": 404, "error": "Không tìm thấy lịch cần xóa."}
            if actor_tier > 1 and str(target_s.get("owner_user_id") or "") != actor_uid:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_delete_schedule_cross_owner",
                        msg=FIXED_REJECTION_PHRASE_VI,
                        status_code=403,
                        target=str(target_s.get("schedule_id") or sid or hhmm),
                    )
                )
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="delete_schedule",
                payload={
                    "schedule_id": target_s.get("schedule_id"),
                    "time_hhmm": target_s.get("time_hhmm"),
                },
            )

        if name == "control_device":
            from backend.automation_nlu import _expand_targets
            from backend.voice.vietnamese_policy import (
                ensure_vietnamese_reply,
                format_short_action_reply_vi,
            )

            raw_dev = str(args.get("device_id") or "").strip()
            raw_act = str(args.get("action") or "").strip()
            cid_ctrl = (
                self.engine.resolve_canonical_device_id(raw_dev)
                if hasattr(self.engine, "resolve_canonical_device_id")
                else raw_dev
            )
            if cid_ctrl not in self.engine.devices and cid_ctrl not in ("all_lights", "all_devices"):
                unsupported_msg = "Xin lỗi, thiết bị này không có trong hệ thống."
                return {
                    "ok": False,
                    "status_code": 404,
                    "error": unsupported_msg,
                    "reply": unsupported_msg,
                    "exact_spoken_reply": unsupported_msg,
                    "instruction_for_ai": f"BẮT BUỘC nói ngắn gọn, đúng nguyên văn câu sau: '{unsupported_msg}'",
                }

            if cid_ctrl == "all_lights":
                heard_turn = "".join(getattr(self, "turn_in_tx", []) or []).strip()
                if heard_turn:
                    from backend.voice.vietnamese_policy import strip_vi_accents

                    heard_norm = re.sub(r"[^a-z0-9]+", " ", strip_vi_accents(heard_turn.lower())).strip()
                    heard_pad = f" {heard_norm} "
                    has_plural_light_cue = any(
                        k in heard_pad
                        for k in (
                            " tat ca ",
                            " het ",
                            " toan bo ",
                            " moi ",
                            " ca hai ",
                            " hai den ",
                            " 2 den ",
                            " hai phong ",
                            " 2 phong ",
                            " cac den ",
                            " toan nha ",
                            " ca nha ",
                        )
                    )
                    has_room_cue = any(k in heard_pad for k in (" khach ", " ngu ", " buong "))
                    if " den " in heard_pad and not has_plural_light_cue and not has_room_cue:
                        act_vi = "tắt" if raw_act.lower() in ("turn_off", "off", "close") else "bật"
                        clar_q = f"Bạn muốn {act_vi} đèn phòng khách hay đèn phòng ngủ?"
                        return {
                            "ok": False,
                            "executed": False,
                            "needs_clarification": True,
                            "reply": clar_q,
                            "exact_spoken_reply": clar_q,
                            "instruction_for_ai": f"TUYỆT ĐỐI KHÔNG đổi thiết bị. Chỉ hỏi đúng 1 câu ngắn: '{clar_q}'",
                        }

            targets = _expand_targets(cid_ctrl)
            for td in targets:
                allowed_td, _ = self.engine.check_device_permission(td, actor_tier=actor_tier)
                if not allowed_td:
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category="rbac_deny_control_device",
                            msg=FIXED_REJECTION_PHRASE_VI,
                            status_code=403,
                            target=td,
                        )
                    )

            exec_items: list[dict[str, Any]] = []
            exec_results: list[dict[str, Any]] = []
            for td in targets:
                act_td = raw_act
                if td == "main_door" and act_td in ("turn_on", "turn_off"):
                    act_td = "open" if act_td == "turn_on" else "close"
                elif td != "main_door" and act_td in ("open", "close"):
                    act_td = "turn_on" if act_td == "open" else "turn_off"
                prev_st = str((self.engine.devices.get(td) or {}).get("state") or "")
                r_dev = await self.engine.execute_device_action(
                    td,
                    act_td,
                    source="gemini_live",
                    bypass_rbac=False,
                    request_tier=actor_tier,
                    request_role=str(getattr(actor_sess, "role", self.engine.current_role)),
                    request_user_name=str(getattr(actor_sess, "display_name", self.engine.get_current_user_name())),
                    request_user_id=actor_uid,
                )
                if not r_dev.get("ok"):
                    if r_dev.get("rbac_blocked"):
                        return self._wrap_nlu_tool_result(
                            _deny_mutation_error(
                                session=actor_sess,
                                source="gemini_live",
                                category="rbac_deny_control_device",
                                msg=FIXED_REJECTION_PHRASE_VI,
                                status_code=403,
                                target=td,
                            )
                        )
                    if r_dev.get("board_offline"):
                        spoken_off = ensure_vietnamese_reply(
                            str(r_dev.get("exact_spoken_reply") or r_dev.get("error") or "")
                        )
                        return {
                            **r_dev,
                            "ok": False,
                            "executed": False,
                            "board_offline": True,
                            "delivery_status": "BOARD_OFFLINE",
                            "status_code": 503,
                            "reply": spoken_off,
                            "exact_spoken_reply": spoken_off,
                            "instruction_for_ai": (
                                f"Mạch đang mất kết nối. TUYỆT ĐỐI KHÔNG nói đã thực hiện. "
                                f"BẮT BUỘC nói ngắn gọn đúng nguyên văn câu sau: '{spoken_off}'"
                            ),
                        }
                    return r_dev
                exec_results.append(r_dev)
                new_st = str((self.engine.devices.get(td) or {}).get("state") or "")
                exec_items.append({
                    "device_id": td,
                    "action": act_td,
                    "previous_state": prev_st,
                    "state": new_st,
                    "already_in_state": bool(prev_st and new_st and prev_st == new_st),
                })

            spoken_ctrl = ensure_vietnamese_reply(
                format_short_action_reply_vi(exec_items, self.engine.devices, intent_target=cid_ctrl)
            )
            last_it = exec_items[-1] if exec_items else {"device_id": cid_ctrl, "state": ""}
            return {
                "ok": True,
                "executed": True,
                "confirmed": True,
                "requires_confirmation": False,
                "device_id": last_it["device_id"],
                "state": last_it["state"],
                "results": exec_results,
                "reply": spoken_ctrl,
                "exact_spoken_reply": spoken_ctrl,
                "instruction_for_ai": f"BẮT BUỘC nói ngắn gọn, đúng nguyên văn câu sau: '{spoken_ctrl}'",
            }

        if name in ("confirm_or_cancel_pending_action", "confirm_pending_action", "confirm_factory_reset"):
            raw_confirmed = args.get("confirmed") if isinstance(args, dict) and "confirmed" in args else None
            confirmed = raw_confirmed is True
            conf_res = await handle_confirmation_reply(
                raw_text=("xác nhận" if confirmed else "hủy"),
                engine=self.engine,
                session=actor_sess,
                source="gemini_live",
                session_key=live_session_key,
            )
            if conf_res is not None:
                out = self._wrap_nlu_tool_result(conf_res)
                if out.get("ok"):
                    await self._sync_rules_context_to_gemini(out.get("exact_spoken_reply", "Đã thực hiện."))
                    try:
                        await _broadcast_rest_state_to_bridges()
                    except Exception:
                        pass
                return out
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category=f"rbac_deny_{name}",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="pending_confirmation",
                    )
                )
            if getattr(self.engine, "pending_reset_confirmation", False) or getattr(self.engine, "pending_action_confirmation", None):
                res_legacy = await self.engine.confirm_pending_action(confirmed=confirmed)
                if res_legacy.get("ok"):
                    await self._sync_rules_context_to_gemini(res_legacy.get("message", "Đã xử lý xác nhận."))
                return res_legacy
            return {
                "ok": False,
                "silent_cancel": True,
                "reply": "Đã hủy.",
                "exact_spoken_reply": "Đã hủy.",
                "instruction_for_ai": "BẮT BUỘC nói ngắn gọn đúng câu: 'Đã hủy.'",
            }

        if name == "query_pools_or_members":
            p_kind = str(args.get("pool_kind", "timers") or "timers").strip().lower()
            t_name = str(args.get("target_member_name", "") or "").strip() or None
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category=f"rbac_deny_query_{p_kind}",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target=p_kind,
                    )
                )
            ok_q, code_q, spoken_q, data_q = format_pool_items_summary(
                pool_kind=p_kind,
                engine=self.engine,
                session=actor_sess,
                target_query=t_name,
            )
            return self._wrap_nlu_tool_result({
                "handled": True,
                "status_code": code_q,
                "payload": {
                    "ok": ok_q,
                    "kind": f"query_{p_kind}",
                    **data_q,
                    "reply": spoken_q,
                    "exact_spoken_reply": spoken_q,
                },
            })

        if name == "request_factory_reset" and args.get("scope", "all") == "all":
            from backend.ai_tool_registry import dispatch_tool

            return await dispatch_tool(
                "reset_automations",
                {"scope": "factory"},
                engine=self.engine,
                session=actor_sess,
                source="gemini_live",
                session_key=live_session_key,
            )

        if name in ("reset_user_pool", "request_factory_reset"):
            raw_pool = str(args.get("pool_kind") or args.get("scope") or "custom_commands").strip().lower()
            pool_map = {
                "rules": "custom_commands",
                "custom_commands": "custom_commands",
                "commands": "custom_commands",
                "links": "links",
                "if_else": "links",
                "timers": "timers",
                "schedules": "timers",
                "all": "all",
            }
            if raw_pool == "voice" or raw_pool not in pool_map:
                msg = "Phạm vi đặt lại không được hỗ trợ."
                return {"ok": False, "executed": False, "error": msg, "exact_spoken_reply": msg}
            pool_kind = pool_map[raw_pool]
            t_name = str(args.get("target_member_name", "") or "").strip()
            clear_all = bool(args.get("clear_all", False))
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category=f"rbac_deny_reset_{pool_kind}",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target=pool_kind,
                    )
                )
            target_uid = actor_uid
            target_label = "của bạn"
            if clear_all:
                if actor_tier != 1:
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category=f"rbac_deny_reset_all_{pool_kind}",
                            msg="Chỉ chủ nhà cấp 1 mới được reset dữ liệu của mọi người.",
                            status_code=403,
                            target=pool_kind,
                        )
                    )
                target_label = "của mọi người"
            elif t_name:
                resolved = resolve_target_user_by_query(t_name)
                if resolved is None:
                    msg_nf = f"Không tìm thấy thành viên '{t_name}'."
                    return {"ok": False, "error": msg_nf, "exact_spoken_reply": msg_nf}
                if actor_tier != 1 and str(resolved["user_id"]) != actor_uid:
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category=f"rbac_deny_cross_reset_{pool_kind}",
                            msg="Chỉ chủ nhà cấp 1 mới được reset dữ liệu của người khác.",
                            status_code=403,
                            target=str(resolved["user_id"]),
                        )
                    )
                target_uid = str(resolved["user_id"])
                target_label = f"của {resolved['display_name']}"
            owner_suffix = "" if target_label == "của bạn" else f" {target_label}"
            nlu_res = await prepare_pending_mutation(
                engine=self.engine,
                session=actor_sess,
                source="gemini_live",
                session_key=live_session_key,
                action_kind="reset_pool",
                payload={
                    "pool_kind": pool_kind,
                    "target_owner_id": target_uid,
                    "clear_all": clear_all,
                    "target_display_name": target_label,
                },
                prompt_summary=f"{reset_summary_vi(pool_kind)}{owner_suffix}",
            )
            return self._wrap_nlu_tool_result(nlu_res)

        if name == "manage_member_link_permission":
            t_name = str(args.get("target_member_name", "") or "").strip()
            allowed_flag = bool(args.get("allowed", True))
            resolved = resolve_target_user_by_query(t_name)
            if resolved is None:
                msg_nf = f"Không tìm thấy thành viên '{t_name}'."
                return {"ok": False, "error": msg_nf, "exact_spoken_reply": msg_nf}
            verb_txt = "cấp quyền tạo liên kết cho" if allowed_flag else "thu hồi quyền tạo liên kết của"
            nlu_res = await prepare_pending_mutation(
                engine=self.engine,
                session=actor_sess,
                source="gemini_live",
                session_key=live_session_key,
                action_kind="set_member_link_permission",
                payload={
                    "target_user_id": resolved["user_id"],
                    "target_name": resolved["display_name"],
                    "target_tier": resolved["tier"],
                    "allowed": allowed_flag,
                },
                prompt_summary=f"{verb_txt} {resolved['display_name']}",
            )
            return self._wrap_nlu_tool_result(nlu_res)

        if name == "schedule_action":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_timer",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="timers",
                    )
                )
            dev_id = str(args.get("device_id", "") or "").strip()
            act = str(args.get("action", "") or "").strip()
            if not dev_id or not act:
                ask_msg = "Bạn muốn hẹn giờ cho thiết bị nào và bật hay tắt?"
                return {
                    "ok": True,
                    "executed": False,
                    "requires_confirmation": False,
                    "needs_clarification": True,
                    "reply": ask_msg,
                    "exact_spoken_reply": ask_msg,
                }
            sec = float(args.get("seconds", args.get("delay_seconds", 0)) or 0)
            hrs = float(args.get("hours", 0) or 0)
            mins = float(args.get("minutes", 0) or 0)
            vn_ampm = str(args.get("vn_time_ampm", "") or "").strip()
            repeat = str(args.get("repeat", "once") or "once").strip().lower()
            total_sec = hrs * 3600.0 + mins * 60.0 + sec

            if total_sec <= 0 and vn_ampm:
                hhmm, parsed_daily, _ = _parse_clock_hhmm_vi(f"lúc {vn_ampm}")
                if hhmm:
                    sc_type = "daily" if (repeat == "daily" or parsed_daily) else "once"
                    allowed_td, reason_td = self.engine.check_device_permission(dev_id, actor_tier=actor_tier)
                    if not allowed_td:
                        return self._wrap_nlu_tool_result(
                            _deny_mutation_error(
                                session=actor_sess,
                                source="gemini_live",
                                category="rbac_deny_schedule_device",
                                msg=reason_td,
                                status_code=403,
                                target=dev_id,
                            )
                        )
                    conflict_msg = check_tier1_schedule_conflict(
                        actor_tier=actor_tier,
                        time_hhmm=hhmm,
                        schedule_type=sc_type,
                        engine=self.engine,
                    )
                    if conflict_msg:
                        return self._wrap_nlu_tool_result(
                            _deny_mutation_error(
                                session=actor_sess,
                                source="gemini_live",
                                category="tier1_schedule_conflict",
                                msg=conflict_msg,
                                status_code=409,
                                target="schedules",
                            )
                        )
                    return await self._exec_immediate_live_nlu(
                        actor_sess=actor_sess,
                        live_session_key=live_session_key,
                        action_kind="create_schedule",
                        payload={
                            "target_devs": [dev_id],
                            "action": act,
                            "time_hhmm": hhmm,
                            "schedule_type": sc_type,
                        },
                    )

            if total_sec <= 0:
                total_sec = 10.0
            allowed_td, reason_td = self.engine.check_device_permission(dev_id, actor_tier=actor_tier)
            if not allowed_td:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_timer_device",
                        msg=reason_td,
                        status_code=403,
                        target=dev_id,
                    )
                )
            conflict_msg = check_tier1_schedule_conflict(
                actor_tier=actor_tier,
                fire_epoch=time.time() + total_sec,
                engine=self.engine,
            )
            if conflict_msg:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="tier1_timer_conflict",
                        msg=conflict_msg,
                        status_code=409,
                        target="timers",
                    )
                )
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="create_timer",
                payload={"device_id": dev_id, "action": act, "seconds": total_sec, "repeat": repeat},
            )

        if name == "update_timer":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_update_timer",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="timers",
                    )
                )
            op = str(args.get("operation", "modify") or "modify").strip().lower()
            dev_id = str(args.get("device_id", "all_devices") or "all_devices").strip()
            if op == "cancel":
                return await self._exec_immediate_live_nlu(
                    actor_sess=actor_sess,
                    live_session_key=live_session_key,
                    action_kind="delete_timer",
                    payload={"device_id": dev_id},
                )
            sec = float(args.get("seconds", 0) or 0)
            hrs = float(args.get("hours", 0) or 0)
            mins = float(args.get("minutes", 0) or 0)
            vn_ampm = str(args.get("vn_time_ampm", "") or "")
            vn_date = str(args.get("vn_date", "") or "")
            repeat = str(args.get("repeat", "once") or "once")
            if (sec > 0 or mins > 0 or hrs > 0) and not vn_date:
                vn_ampm = ""
            total_sec = hrs * 3600.0 + mins * 60.0 + sec
            new_act = str(args.get("new_action", "") or "")
            if total_sec > 0:
                conflict_msg = check_tier1_schedule_conflict(
                    actor_tier=actor_tier,
                    fire_epoch=time.time() + total_sec,
                    schedule_type=repeat,
                    engine=self.engine,
                )
                if conflict_msg:
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category="tier1_timer_conflict",
                            msg=conflict_msg,
                            status_code=409,
                            target="timers",
                        )
                    )
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="modify_timer",
                payload={
                    "device_id": dev_id,
                    "new_action": new_act,
                    "hours": hrs,
                    "minutes": mins,
                    "seconds": sec,
                    "vn_time_ampm": vn_ampm,
                    "vn_date": vn_date,
                    "repeat": repeat,
                },
            )

        if name == "set_word_mapping":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_word_mapping",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="word_mappings",
                    )
                )
            res = await self.engine.set_word_mapping(
                custom_word=str(args.get("custom_word", "")),
                target_meaning=str(args.get("target_meaning", "")),
                require_confirmation=False,
            )
            if res.get("ok"):
                await self._sync_rules_context_to_gemini(res.get("message", "Đã lưu đổi từ."))
            return res

        if name == "create_alias_rule":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_create_alias",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="custom_commands",
                    )
                )
            phrase_str = str(args.get("phrase", "")).strip()
            devs_csv = str(args.get("target_devices_csv", "")).strip()
            acts_csv = str(args.get("target_actions_csv", "")).strip()
            dev_list = [d.strip() for d in devs_csv.split(",") if d.strip()]
            act_list = [a.strip() for a in acts_csv.split(",") if a.strip()]
            steps = [
                {
                    "device_id": d,
                    "action": act_list[idx] if idx < len(act_list) else (act_list[-1] if act_list else "turn_on"),
                }
                for idx, d in enumerate(dev_list)
            ]
            ok_steps, err_steps = check_steps_rbac(steps, actor_tier)
            if not ok_steps:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_alias_device",
                        msg=err_steps,
                        status_code=403,
                        target="custom_commands",
                    )
                )
            existing_dup = find_custom_command_by_norm(
                phrase_str,
                owner_user_id=(None if actor_tier == 1 else actor_uid),
                include_disabled=True,
            )
            if existing_dup is not None and _is_explicit_edit_custom_command_utterance(heard_turn_raw):
                return await self._exec_immediate_live_nlu(
                    actor_sess=actor_sess,
                    live_session_key=live_session_key,
                    action_kind="update_custom_command",
                    payload={
                        "command_id": existing_dup["command_id"],
                        "phrase": existing_dup["phrase"],
                        "steps": steps,
                        "enabled": bool(existing_dup.get("enabled", True)),
                        "only_toggle": False,
                    },
                )
            if existing_dup is not None and not bool(args.get("overwrite")):
                staged_dup = await prepare_pending_mutation(
                    engine=self.engine,
                    session=actor_sess,
                    source="gemini_live",
                    session_key=live_session_key,
                    action_kind="create_custom_command",
                    payload={"phrase": phrase_str, "steps": steps, "overwrite": True},
                    prompt_summary=f"Lệnh '{existing_dup['phrase']}' đã tồn tại, bạn muốn ghi đè không",
                )
                staged_dup["payload"]["duplicate"] = True
                staged_dup["payload"]["existing_command"] = existing_dup
                return self._wrap_nlu_tool_result(staged_dup)
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="create_custom_command",
                payload={"phrase": phrase_str, "steps": steps},
            )

        if name == "execute_alias_rule":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_run_alias",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="custom_commands",
                    )
                )
            phrase_q = str(args.get("phrase", "")).strip()
            owner_q = None if actor_tier == 1 else actor_uid
            match_res = match_custom_command_with_ambiguity(phrase_q, owner_user_id=owner_q)
            if match_res.get("status") == "disabled":
                cmd_dis = match_res.get("command") or {}
                dis_msg = str(match_res.get("reply") or f"Lệnh '{cmd_dis.get('phrase', phrase_q)}' hiện đang bị tắt.")
                return self._wrap_nlu_tool_result(
                    {
                        "handled": True,
                        "status_code": 200,
                        "payload": {
                            "ok": False,
                            "disabled": True,
                            "executed": False,
                            "requires_confirmation": False,
                            "kind": "custom_command_disabled",
                            "command": cmd_dis,
                            "error": dis_msg,
                            "reply": dis_msg,
                            "exact_spoken_reply": dis_msg,
                        },
                    }
                )
            if match_res.get("status") == "ambiguous":
                clar_q = str(match_res.get("clarification_question") or "Bạn muốn chạy lệnh tùy chỉnh nào?")
                return self._wrap_nlu_tool_result(
                    {
                        "handled": True,
                        "status_code": 200,
                        "payload": {
                            "ok": True,
                            "executed": False,
                            "requires_confirmation": False,
                            "needs_clarification": True,
                            "kind": "clarify_ambiguous_custom_command",
                            "candidates": match_res.get("candidates") or [],
                            "reply": clar_q,
                            "exact_spoken_reply": clar_q,
                        },
                    }
                )
            cmd_hit = match_res.get("command")
            if cmd_hit is not None:
                nlu_res = await execute_saved_custom_command(
                    matched_cmd=cmd_hit,
                    engine=self.engine,
                    session=actor_sess,
                    source="gemini_live",
                    confirmed=False,
                )
                wrapped = self._wrap_nlu_tool_result(nlu_res)
                if wrapped.get("ok") and wrapped.get("executed"):
                    await _broadcast_rest_state_to_bridges()
                return wrapped
            return await self.engine.execute_alias_rule(phrase=phrase_q)

        if name in ("set_if_else_rule", "create_chain_rule"):
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_create_link",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="automation_rules",
                    )
                )
            if not can_user_create_links(actor_uid, actor_tier, engine=self.engine):
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_create_link_permission",
                        msg="Bạn chưa được chủ nhà cấp quyền tạo liên kết thiết bị.",
                        status_code=403,
                        target="automation_rules",
                    )
                )
            wdev = str(args.get("when_device_id", "")).strip()
            wstate = str(args.get("when_state", "ON") or "ON").strip()
            tdev = str(args.get("then_device_id", "")).strip()
            tact = str(args.get("then_action", "") or "").strip()
            edev = str(args.get("else_device_id", "") or "").strip()
            eact = str(args.get("else_action", "") or "").strip()
            if not tdev or not tact:
                ask_rule_msg = "Bạn muốn tạo liên kết cho thiết bị đích nào và hành động bật hay tắt?"
                return {
                    "ok": True,
                    "executed": False,
                    "requires_confirmation": False,
                    "needs_clarification": True,
                    "reply": ask_rule_msg,
                    "exact_spoken_reply": ask_rule_msg,
                }
            allowed_then, reason_then = self.engine.check_device_permission(tdev, actor_tier=actor_tier)
            if not allowed_then:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_link_device",
                        msg=reason_then,
                        status_code=403,
                        target=tdev,
                    )
                )
            if edev:
                allowed_else, reason_else = self.engine.check_device_permission(edev, actor_tier=actor_tier)
                if not allowed_else:
                    return self._wrap_nlu_tool_result(
                        _deny_mutation_error(
                            session=actor_sess,
                            source="gemini_live",
                            category="rbac_deny_link_else_device",
                            msg=reason_else,
                            status_code=403,
                            target=edev,
                        )
                    )
            if wdev and wdev == tdev:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="invalid_automation_rule_cycle",
                        msg="Không thể tạo liên kết tự kích hoạt chính thiết bị nguồn.",
                        status_code=400,
                        target=wdev,
                    )
                )
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="create_automation_rule",
                payload={
                    "when_device_id": wdev,
                    "when_state": wstate,
                    "then_device_id": tdev,
                    "then_action": tact,
                    "else_device_id": edev,
                    "else_action": eact,
                },
            )

        if name == "create_schedule_clock":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_schedule",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="schedules",
                    )
                )
            dev_id = str(args.get("device_id", "living_room_light")).strip()
            act = str(args.get("action", "turn_on")).strip()
            hhmm = str(args.get("time_hhmm", "")).strip()
            sc_type = str(args.get("schedule_type", "once") or "once").strip().lower()
            allowed_td, reason_td = self.engine.check_device_permission(dev_id, actor_tier=actor_tier)
            if not allowed_td:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_schedule_device",
                        msg=reason_td,
                        status_code=403,
                        target=dev_id,
                    )
                )
            conflict_msg = check_tier1_schedule_conflict(
                actor_tier=actor_tier,
                time_hhmm=hhmm,
                schedule_type=sc_type,
                engine=self.engine,
            )
            if conflict_msg:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="tier1_schedule_conflict",
                        msg=conflict_msg,
                        status_code=409,
                        target="schedules",
                    )
                )
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="create_schedule",
                payload={
                    "target_devs": [dev_id],
                    "action": act,
                    "time_hhmm": hhmm,
                    "schedule_type": sc_type,
                },
            )

        if name == "create_custom_scene":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_create_custom_command",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="custom_commands",
                    )
                )
            phrase = str(args.get("phrase", "")).strip()
            steps_text = str(args.get("steps_text", "")).strip()
            steps = parse_multi_steps_from_text(steps_text)
            if not steps:
                msg_empty = "Không nhận diện được các bước thiết bị cho lệnh tùy chỉnh."
                return {"ok": False, "error": msg_empty, "exact_spoken_reply": msg_empty}
            ok_steps, err_steps = check_steps_rbac(steps, actor_tier)
            if not ok_steps:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_custom_command_device",
                        msg=err_steps,
                        status_code=403,
                        target="custom_commands",
                    )
                )
            existing_dup = find_custom_command_by_norm(
                phrase,
                owner_user_id=(None if actor_tier == 1 else actor_uid),
                include_disabled=True,
            )
            if existing_dup is not None and _is_explicit_edit_custom_command_utterance(heard_turn_raw):
                return await self._exec_immediate_live_nlu(
                    actor_sess=actor_sess,
                    live_session_key=live_session_key,
                    action_kind="update_custom_command",
                    payload={
                        "command_id": existing_dup["command_id"],
                        "phrase": existing_dup["phrase"],
                        "steps": steps,
                        "enabled": bool(existing_dup.get("enabled", True)),
                        "only_toggle": False,
                    },
                )
            if existing_dup is not None and not bool(args.get("overwrite")):
                staged_dup = await prepare_pending_mutation(
                    engine=self.engine,
                    session=actor_sess,
                    source="gemini_live",
                    session_key=live_session_key,
                    action_kind="create_custom_command",
                    payload={"phrase": phrase, "steps": steps, "overwrite": True},
                    prompt_summary=f"Lệnh '{existing_dup['phrase']}' đã tồn tại, bạn muốn ghi đè không",
                )
                staged_dup["payload"]["duplicate"] = True
                staged_dup["payload"]["existing_command"] = existing_dup
                return self._wrap_nlu_tool_result(staged_dup)
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind="create_custom_command",
                payload={"phrase": phrase, "steps": steps},
            )

        if name == "run_custom_scene":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_run_custom_command",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="custom_commands",
                    )
                )
            phrase_or_id = str(args.get("phrase_or_id", "")).strip()
            owner_q = None if actor_tier == 1 else actor_uid
            all_cmds_all = list_custom_commands(include_disabled=True, owner_user_id=owner_q)
            cmd_hit = next((c for c in all_cmds_all if c["command_id"] == phrase_or_id), None) if phrase_or_id else None
            if cmd_hit is not None and not bool(cmd_hit.get("enabled", True)):
                dis_msg = f"Lệnh '{cmd_hit['phrase']}' hiện đang bị tắt."
                return self._wrap_nlu_tool_result(
                    {
                        "handled": True,
                        "status_code": 200,
                        "payload": {
                            "ok": False,
                            "disabled": True,
                            "executed": False,
                            "requires_confirmation": False,
                            "kind": "custom_command_disabled",
                            "command": cmd_hit,
                            "error": dis_msg,
                            "reply": dis_msg,
                            "exact_spoken_reply": dis_msg,
                        },
                    }
                )
            if cmd_hit is None:
                match_res = match_custom_command_with_ambiguity(phrase_or_id, owner_user_id=owner_q)
                if match_res.get("status") == "disabled":
                    cmd_dis = match_res.get("command") or {}
                    dis_msg = str(match_res.get("reply") or f"Lệnh '{cmd_dis.get('phrase', phrase_or_id)}' hiện đang bị tắt.")
                    return self._wrap_nlu_tool_result(
                        {
                            "handled": True,
                            "status_code": 200,
                            "payload": {
                                "ok": False,
                                "disabled": True,
                                "executed": False,
                                "requires_confirmation": False,
                                "kind": "custom_command_disabled",
                                "command": cmd_dis,
                                "error": dis_msg,
                                "reply": dis_msg,
                                "exact_spoken_reply": dis_msg,
                            },
                        }
                    )
                if match_res.get("status") == "ambiguous":
                    clar_q = str(match_res.get("clarification_question") or "Bạn muốn chạy lệnh tùy chỉnh nào?")
                    return self._wrap_nlu_tool_result(
                        {
                            "handled": True,
                            "status_code": 200,
                            "payload": {
                                "ok": True,
                                "executed": False,
                                "requires_confirmation": False,
                                "needs_clarification": True,
                                "kind": "clarify_ambiguous_custom_command",
                                "candidates": match_res.get("candidates") or [],
                                "reply": clar_q,
                                "exact_spoken_reply": clar_q,
                            },
                        }
                    )
                cmd_hit = match_res.get("command")
            if cmd_hit is None:
                return {"ok": False, "status_code": 404, "error": f"Không tìm thấy lệnh '{phrase_or_id}'."}
            nlu_res = await execute_saved_custom_command(
                matched_cmd=cmd_hit,
                engine=self.engine,
                session=actor_sess,
                source="gemini_live",
                confirmed=False,
            )
            wrapped = self._wrap_nlu_tool_result(nlu_res)
            if wrapped.get("ok") and wrapped.get("executed"):
                await _broadcast_rest_state_to_bridges()
            return wrapped

        if name == "delete_automation_item":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_delete_automation",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="automation",
                    )
                )
            kind = str(args.get("kind", "schedule") or "schedule").strip().lower()
            kw = str(args.get("keyword_or_id", "")).strip()
            kind_map = {
                "schedule": ("delete_schedule", {"time_hhmm": kw if ":" in kw else None, "schedule_id": kw if kw.startswith(("sc_", "sched_")) else ""}),
                "rule": ("delete_compound_rule" if kw.startswith("crule_") else "delete_automation_rule", {"rule_id": kw if kw.startswith(("rule_", "crule_")) else ""}),
                "scene": ("delete_custom_command", {"phrase": kw, "command_id": kw if kw.startswith(("cmd_", "scene_")) else ""}),
            }
            act_k, pl = kind_map.get(kind, ("delete_schedule", {}))
            return await self._exec_immediate_live_nlu(
                actor_sess=actor_sess,
                live_session_key=live_session_key,
                action_kind=act_k,
                payload=pl,
            )

        if name == "query_pools":
            if actor_tier >= 3:
                return self._wrap_nlu_tool_result(
                    _deny_mutation_error(
                        session=actor_sess,
                        source="gemini_live",
                        category="rbac_deny_query_pools",
                        msg=GUEST_ONLY_TOGGLE_MSG_VI,
                        status_code=403,
                        target="pools",
                    )
                )
            q_type = str(args.get("query_type", "all") or "all")
            if q_type == "timers":
                _, _, sp_t, d_t = format_pool_items_summary(pool_kind="timers", engine=self.engine, session=actor_sess)
                return self._wrap_nlu_tool_result({"handled": True, "status_code": 200, "payload": {"ok": True, **d_t, "reply": sp_t, "exact_spoken_reply": sp_t}})
            t_dev = str(args.get("target_device_id", "") or "")
            return self.engine.get_pools_summary(query_type=q_type, target_device_id=t_dev)

        if name == "query_knowledge_rag":
            q = str(args.get("question", "") or "")
            return self.knowledge_rag.retrieve(
                q,
                current_tier=self.engine.current_tier,
                query_permission_mode=self.engine.query_permission_mode,
            )

        if name == "start_voice_enrollment":
            target_tier = int(args.get("target_tier", 3) or 3)
            target_name = str(args.get("target_name", "") or "")
            dur = int(args.get("duration_seconds", 5) or 5)
            res = await self.engine.start_voice_enrollment(
                target_tier=target_tier,
                target_name=target_name,
                duration_seconds=dur,
            )
            if res.get("ok"):
                asyncio.create_task(
                    self._run_voice_enrollment_sequence(
                        duration_seconds=res.get("duration_seconds", 5),
                        target_tier=res.get("target_tier", 3),
                        target_name=res.get("target_name", ""),
                    )
                )
            return res

        if name == "finalize_voice_enrollment":
            target_name = str(args.get("target_name", "") or "")
            target_tier = int(args.get("target_tier", 0) or 0)
            p_info = dict(self.engine.pending_voice_enrollment or {})
            v_pcm = p_info.get("verified_pcm_bytes") or b""
            v_sc = p_info.get("verified_self_check_bytes")
            gate_res = check_enrollment_quality_gate(
                enroll_pcm=v_pcm,
                self_check_pcm=v_sc,
                sr=16000,
                require_self_check=True,
            )
            if not gate_res.get("ok"):
                return gate_res
            res = await self.engine.finalize_voice_enrollment(
                target_name=target_name,
                target_tier=target_tier,
            )
            if res.get("ok") and res.get("target_user"):
                u = res["target_user"]
                enroll_res = self.voice_auth.enroll_tier_voice_from_pcm16k(
                    pcm_bytes=v_pcm,
                    self_check_pcm_bytes=v_sc,
                    user_id=u["id"],
                    user_name=u["name"],
                    tier=u["tier"],
                    role=u["role"],
                )
                if not enroll_res.get("ok"):
                    return enroll_res
                await self._sync_rules_context_to_gemini(res.get("message", "Đã lưu giọng nói và cấp quyền."))
            return res

        if name == "grant_user_permission":
            target_name = str(args.get("target_name", "") or "")
            target_tier = int(args.get("target_tier", 3) or 3)
            if (
                self.engine.pending_voice_enrollment
                and self.engine.pending_voice_enrollment.get("step") == "AWAITING_NAME"
            ):
                p_info = dict(self.engine.pending_voice_enrollment or {})
                v_pcm = p_info.get("verified_pcm_bytes") or b""
                v_sc = p_info.get("verified_self_check_bytes")
                gate_res = check_enrollment_quality_gate(
                    enroll_pcm=v_pcm,
                    self_check_pcm=v_sc,
                    sr=16000,
                    require_self_check=True,
                )
                if not gate_res.get("ok"):
                    return gate_res
                res = await self.engine.finalize_voice_enrollment(
                    target_name=target_name,
                    target_tier=target_tier,
                )
                if res.get("ok") and res.get("target_user"):
                    u = res["target_user"]
                    enroll_res = self.voice_auth.enroll_tier_voice_from_pcm16k(
                        pcm_bytes=v_pcm,
                        self_check_pcm_bytes=v_sc,
                        user_id=u["id"],
                        user_name=u["name"],
                        tier=u["tier"],
                        role=u["role"],
                    )
                    if not enroll_res.get("ok"):
                        return enroll_res
                    await self._sync_rules_context_to_gemini(res.get("message", "Đã lưu giọng nói và cấp quyền."))
                return res

            res = await self.engine.grant_user_permission(target_name=target_name, target_tier=target_tier)
            if res.get("ok"):
                from backend.auth_3layer import get_auth_3layer_manager
                get_auth_3layer_manager().set_account_permission_by_voice_or_admin(
                    target_identifier=target_name,
                    enable_permission=True,
                    actor_tier=self.engine.current_tier,
                    spoken_command=f"Cấp/Bật lại quyền cho {target_name}",
                    source_device="Gemini Live Voice",
                )
                await self._sync_rules_context_to_gemini(res.get("message", "Đã cấp quyền."))
            return res

        if name == "revoke_user_permission":
            target_name = str(args.get("target_name", "") or "")
            res = await self.engine.revoke_user_permission(target_name=target_name)
            if res.get("ok"):
                from backend.auth_3layer import get_auth_3layer_manager
                get_auth_3layer_manager().set_account_permission_by_voice_or_admin(
                    target_identifier=target_name,
                    enable_permission=False,
                    actor_tier=self.engine.current_tier,
                    spoken_command=f"Xóa cấp quyền của {target_name}",
                    source_device="Gemini Live Voice",
                )
                await self._sync_rules_context_to_gemini(res.get("message", "Đã hủy quyền."))
            return res

        if name == "set_query_permission_policy":
            mode = str(args.get("mode", "tier_restricted") or "tier_restricted")
            res = await self.engine.set_query_permission_policy(mode=mode)
            if res.get("ok"):
                await self._sync_rules_context_to_gemini(res.get("message", "Đã cập nhật quy tắc phân quyền hỏi."))
            return res

        if name == "admin_update_system_policy":
            policy_key = str(args.get("policy_key", "") or "")
            policy_value = str(args.get("policy_value", "") or "")
            target_device_id = str(args.get("target_device_id", "") or "")
            res = await self.engine.admin_update_system_policy(
                policy_key=policy_key,
                policy_value=policy_value,
                target_device_id=target_device_id,
            )
            if res.get("ok"):
                await self._sync_rules_context_to_gemini(res.get("message", "Đã cập nhật quy tắc hệ thống."))
            return res

        if name == "admin_upsert_knowledge_rag":
            topic = str(args.get("topic", "") or "")
            content = str(args.get("content", "") or "")
            keywords = str(args.get("keywords", "") or "")
            min_tier = int(args.get("min_tier", 3) or 3)
            res = self.knowledge_rag.upsert_knowledge_item(
                topic=topic,
                content=content,
                keywords=keywords,
                min_tier=min_tier,
                current_tier=self.engine.current_tier,
            )
            if res.get("ok"):
                await self.send_ws_json({
                    "type": "system_policy_updated",
                    "policy_key": "knowledge_rag",
                    "message": res.get("message", "Đã cập nhật tri thức RAG."),
                })
                await self._sync_rules_context_to_gemini(res.get("message", "Đã cập nhật tri thức RAG."))
            return res

        if name == "set_or_query_sensors":
            op = str(args.get("operation", "query") or "query").lower()
            temp_c = args.get("temp_c")
            humidity_pct = args.get("humidity_pct")
            soil_pct = args.get("soil_moisture_pct")
            replies: list[str] = []
            if op == "set" or temp_c is not None or humidity_pct is not None or soil_pct is not None:
                if temp_c is not None or humidity_pct is not None:
                    cur_dht = self.engine.mqtt_bridge.dht11_telemetry
                    t_val = float(temp_c) if temp_c is not None else float(cur_dht.get("temp_c", 28.5))
                    h_val = float(humidity_pct) if humidity_pct is not None else float(cur_dht.get("humidity_pct", 65.0))
                    r_dht = await self.engine.update_sensor_telemetry(temp_c=t_val, humidity_pct=h_val)
                    _REST_ENGINE.mqtt_bridge.dht11_telemetry = copy.deepcopy(self.engine.mqtt_bridge.dht11_telemetry)
                    replies.append(str(r_dht.get("exact_spoken_reply", "")))
                if soil_pct is not None:
                    r_soil = await self.engine.update_soil_moisture_telemetry(soil_moisture_pct=float(soil_pct))
                    _REST_ENGINE.mqtt_bridge.soil_moisture_telemetry = copy.deepcopy(self.engine.mqtt_bridge.soil_moisture_telemetry)
                    replies.append(str(r_soil.get("exact_spoken_reply", "")))
                await _broadcast_rest_state_to_bridges()
                spoken = " ".join(r for r in replies if r).strip() or "Đã cập nhật thông số cảm biến."
                return {
                    "ok": True,
                    "exact_spoken_reply": spoken,
                    "instruction_for_ai": f"BẮT BUỘC trả lời ngắn gọn đúng câu: '{spoken}'",
                    "message": spoken,
                }
            cur_dht = self.engine.mqtt_bridge.dht11_telemetry
            cur_soil = self.engine.mqtt_bridge.soil_moisture_telemetry
            cur_sound = dict(getattr(self.engine.mqtt_bridge, "sound_telemetry", None) or {})
            sound_lbl = "phát hiện tiếng động lớn" if cur_sound.get("sound_detected") else "yên tĩnh"
            spoken = (
                f"Nhiệt độ phòng {float(cur_dht.get('temp_c', 28.5)):.1f} độ C, "
                f"độ ẩm không khí {float(cur_dht.get('humidity_pct', 65.0)):.0f}%, "
                f"độ ẩm đất {float(cur_soil.get('soil_moisture_pct', 55.0)):.0f}%, "
                f"cảm biến âm thanh KY-037 đang {sound_lbl}."
            )
            return {
                "ok": True,
                "dht11": cur_dht,
                "soil": cur_soil,
                "sound": cur_sound,
                "exact_spoken_reply": spoken,
                "instruction_for_ai": (
                    "Chỉ trả lời ngắn gọn đúng thông số cảm biến người dùng vừa hỏi bằng tiếng Việt "
                    "(không liệt kê thêm các cảm biến không được hỏi trừ khi người dùng hỏi tất cả)."
                ),
                "message": spoken,
            }

        return {"ok": False, "error": f"Hàm '{name}' không được hỗ trợ."}
