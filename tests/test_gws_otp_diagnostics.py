"""Unit tests for gws CLI executable resolution, execution, and OTP error diagnostics."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from backend.auth.invite_and_gmail_mixin import (
    AuthInviteGmailMixin,
    _format_gws_exception,
    _parse_gws_json_object,
    _resolve_gws_executable,
    _run_gws_command,
    _sanitize_gws_error,
)


class _DummyGmailAuthManager(AuthInviteGmailMixin):
    """Minimal AuthInviteGmailMixin harness without disk persistence."""

    def __init__(self) -> None:
        self.invite_links = {}
        self.audit_logs: list[dict] = []

    def _log_event(self, **kwargs) -> None:
        self.audit_logs.append(kwargs)


@pytest.fixture
def gmail_mgr() -> _DummyGmailAuthManager:
    return _DummyGmailAuthManager()


def _clean_env_without_smtp() -> dict[str, str]:
    return {
        k: v
        for k, v in os.environ.items()
        if k not in ("GMAIL_APP_PASSWORD", "SMTP_PASSWORD")
    }


class TestResolveGwsExecutable:
    """Verify PATH resolution, standard Windows fallback locations, and final 'gws' fallback."""

    def test_which_gws_exe_returns_bare_gws(self) -> None:
        def fake_which(name: str) -> str | None:
            return r"C:\Program Files\WinGet\Links\gws.EXE" if name == "gws" else None

        with patch("backend.auth.invite_and_gmail_mixin.shutil.which", side_effect=fake_which):
            assert _resolve_gws_executable() == "gws"

    def test_which_gws_cmd_returns_cmd_path(self) -> None:
        cmd_path = r"C:\Users\Dell\AppData\Roaming\npm\gws.cmd"

        def fake_which(name: str) -> str | None:
            return cmd_path if name == "gws" else None

        with patch("backend.auth.invite_and_gmail_mixin.shutil.which", side_effect=fake_which):
            assert _resolve_gws_executable() == cmd_path

    def test_falls_back_to_which_gws_exe_when_bare_which_missing(self) -> None:
        def fake_which(name: str) -> str | None:
            return r"C:\tools\gws.exe" if name == "gws.exe" else None

        with patch("backend.auth.invite_and_gmail_mixin.shutil.which", side_effect=fake_which):
            assert _resolve_gws_executable() == r"C:\tools\gws.exe"

    def test_checks_program_files_winget_links(self, tmp_path: Path) -> None:
        pf = tmp_path / "ProgramFiles"
        exe = pf / "WinGet" / "Links" / "gws.exe"
        exe.parent.mkdir(parents=True)
        exe.write_text("stub", encoding="utf-8")

        env = {"ProgramFiles": str(pf), "LOCALAPPDATA": "", "APPDATA": ""}
        with (
            patch.dict(os.environ, env, clear=True),
            patch("backend.auth.invite_and_gmail_mixin.shutil.which", return_value=None),
            patch("backend.auth.invite_and_gmail_mixin.Path.home", return_value=tmp_path / "home"),
        ):
            assert _resolve_gws_executable() == str(exe)

    def test_checks_localappdata_winget_links(self, tmp_path: Path) -> None:
        local_app = tmp_path / "LocalAppData"
        exe = local_app / "Microsoft" / "WinGet" / "Links" / "gws.exe"
        exe.parent.mkdir(parents=True)
        exe.write_text("stub", encoding="utf-8")

        env = {"ProgramFiles": str(tmp_path / "pf"), "LOCALAPPDATA": str(local_app), "APPDATA": ""}
        with (
            patch.dict(os.environ, env, clear=True),
            patch("backend.auth.invite_and_gmail_mixin.shutil.which", return_value=None),
            patch("backend.auth.invite_and_gmail_mixin.Path.home", return_value=tmp_path / "home"),
        ):
            assert _resolve_gws_executable() == str(exe)

    def test_checks_appdata_npm_cmd(self, tmp_path: Path) -> None:
        app_data = tmp_path / "AppData"
        cmd_path = app_data / "npm" / "gws.cmd"
        cmd_path.parent.mkdir(parents=True)
        cmd_path.write_text("@echo off\r\n", encoding="utf-8")

        env = {"ProgramFiles": str(tmp_path / "pf"), "LOCALAPPDATA": "", "APPDATA": str(app_data)}
        with (
            patch.dict(os.environ, env, clear=True),
            patch("backend.auth.invite_and_gmail_mixin.shutil.which", return_value=None),
            patch("backend.auth.invite_and_gmail_mixin.Path.home", return_value=tmp_path / "home"),
        ):
            assert _resolve_gws_executable() == str(cmd_path)

    def test_checks_home_local_bin_and_falls_back_to_gws(self, tmp_path: Path) -> None:
        home_dir = tmp_path / "home"
        env = {"ProgramFiles": str(tmp_path / "pf"), "LOCALAPPDATA": "", "APPDATA": ""}

        with (
            patch.dict(os.environ, env, clear=True),
            patch("backend.auth.invite_and_gmail_mixin.shutil.which", return_value=None),
            patch("backend.auth.invite_and_gmail_mixin.Path.home", return_value=home_dir),
        ):
            assert _resolve_gws_executable() == "gws"

            home_exe = home_dir / ".local" / "bin" / "gws.exe"
            home_exe.parent.mkdir(parents=True)
            home_exe.write_text("stub", encoding="utf-8")
            assert _resolve_gws_executable() == str(home_exe)


class TestRunGwsCommandAndSanitization:
    """Verify shell selection in _run_gws_command and secret/whitespace sanitization."""

    def test_uses_shell_false_for_exe(self) -> None:
        expected = MagicMock(returncode=0, stdout='{"id": "1"}', stderr="")
        with (
            patch("backend.auth.invite_and_gmail_mixin._resolve_gws_executable", return_value=r"C:\WinGet\gws.exe"),
            patch("subprocess.run", return_value=expected) as mock_run,
        ):
            proc = _run_gws_command(["gmail", "users", "messages", "list"], timeout=12.0)

        assert proc is expected
        mock_run.assert_called_once()
        cmd, kwargs = mock_run.call_args.args[0], mock_run.call_args.kwargs
        assert cmd == [r"C:\WinGet\gws.exe", "gmail", "users", "messages", "list"]
        assert kwargs["shell"] is False
        assert kwargs["timeout"] == 12.0
        assert kwargs["capture_output"] is True
        assert kwargs["text"] is True
        assert kwargs["encoding"] == "utf-8"
        assert kwargs["errors"] == "replace"

    def test_uses_shell_true_for_cmd(self) -> None:
        expected = MagicMock(returncode=0, stdout='{"id": "2"}', stderr="")
        with (
            patch("backend.auth.invite_and_gmail_mixin._resolve_gws_executable", return_value=r"C:\npm\gws.CMD"),
            patch("subprocess.run", return_value=expected) as mock_run,
        ):
            _run_gws_command(["gmail", "users", "messages", "send"])

        cmd, kwargs = mock_run.call_args.args[0], mock_run.call_args.kwargs
        assert cmd == [r"C:\npm\gws.CMD", "gmail", "users", "messages", "send"]
        assert kwargs["shell"] is True

    def test_sanitize_gws_error_collapses_redacts_and_truncates(self) -> None:
        raw = "line1\n  token=super_secret_token_value\t\r\nOTP: 123456 detail " + ("x" * 200)
        cleaned = _sanitize_gws_error(raw, max_len=90)
        assert "\n" not in cleaned
        assert "\r" not in cleaned
        assert "super_secret_token_value" not in cleaned
        assert "123456" not in cleaned
        assert len(cleaned) <= 90

    def test_parse_gws_json_object_handles_leading_brace_noise_and_trailing_text(self) -> None:
        noisy = 'WARN {gws-tag}\n{"id": "msg-42", "threadId": "t-1"} trailing info {ignored}'
        assert _parse_gws_json_object(noisy) == {"id": "msg-42", "threadId": "t-1"}
        assert _parse_gws_json_object("no json {broken") == {}

    def test_format_gws_exception_hides_timeout_cmd_args(self) -> None:
        exc = subprocess.TimeoutExpired(
            cmd=["gws", "gmail", "users", "messages", "send", "--json", '{"raw": "SENSITIVE_B64_PAYLOAD"}'],
            timeout=15.0,
        )
        formatted = _format_gws_exception(exc)
        assert formatted == "TimeoutExpired: 15.0s"
        assert "SENSITIVE_B64_PAYLOAD" not in formatted
        assert "--json" not in formatted


class TestSendRealGmailOtpDiagnostics:
    """Verify gws failure diagnostics and exception reporting in send_real_gmail_otp."""

    def test_preserves_nonzero_returncode_and_stderr(self, gmail_mgr: _DummyGmailAuthManager) -> None:
        proc = MagicMock(returncode=1, stdout="", stderr="401 Unauthorized:\ninvalid_grant\n")
        with (
            patch.dict(os.environ, _clean_env_without_smtp(), clear=True),
            patch("backend.auth.invite_and_gmail_mixin._run_gws_command", return_value=proc),
        ):
            res = gmail_mgr.send_real_gmail_otp("nep94121@gmail.com", "654321", "Owner")

        assert res["sent_real_gmail"] is False
        assert res["blocked_by_allowlist"] is False
        assert res["actual_recipient"] == "nep94121@gmail.com"
        assert res["missing_secret"] == "GMAIL_APP_PASSWORD"
        assert res["method"] == "gws"
        assert res["gws_returncode"] == 1
        assert res["gws_error"] == "401 Unauthorized: invalid_grant"
        assert "401 Unauthorized: invalid_grant" in res["error"]
        assert "GMAIL_APP_PASSWORD" in res["error"]
        assert res["note"] == "gws rc=1: 401 Unauthorized: invalid_grant"

    def test_preserves_diagnostics_when_rc_zero_but_missing_id(self, gmail_mgr: _DummyGmailAuthManager) -> None:
        proc = MagicMock(returncode=0, stdout='{"status": "queued"}', stderr="")
        with (
            patch.dict(os.environ, _clean_env_without_smtp(), clear=True),
            patch("backend.auth.invite_and_gmail_mixin._run_gws_command", return_value=proc),
        ):
            res = gmail_mgr.send_real_gmail_otp("nep94121@gmail.com", "654321", "Owner")

        assert res["sent_real_gmail"] is False
        assert res["method"] == "gws"
        assert res["gws_returncode"] == 0
        assert "queued" in res["gws_error"]
        assert res["missing_secret"] == "GMAIL_APP_PASSWORD"

    def test_success_handles_malformed_json_slice_safely(self, gmail_mgr: _DummyGmailAuthManager) -> None:
        proc = MagicMock(returncode=0, stdout='notice: "id" present without valid json', stderr="")
        with (
            patch.dict(os.environ, _clean_env_without_smtp(), clear=True),
            patch("backend.auth.invite_and_gmail_mixin._run_gws_command", return_value=proc),
        ):
            res = gmail_mgr.send_real_gmail_otp("nep94121@gmail.com", "654321", "Owner")

        assert res["sent_real_gmail"] is True
        assert res["method"] == "gws"
        assert res["gmail_message_id"] == ""

    @pytest.mark.parametrize(
        "exc",
        [
            FileNotFoundError("gws binary missing"),
            subprocess.TimeoutExpired(cmd=["gws", "--json", '{"raw": "SECRET_CMD_ARG"}'], timeout=15),
        ],
    )
    def test_reports_exception_details_without_swallowing(
        self, gmail_mgr: _DummyGmailAuthManager, exc: Exception
    ) -> None:
        with (
            patch.dict(os.environ, _clean_env_without_smtp(), clear=True),
            patch("backend.auth.invite_and_gmail_mixin._run_gws_command", side_effect=exc),
        ):
            res = gmail_mgr.send_real_gmail_otp("nep94121@gmail.com", "654321", "Owner")

        assert res["sent_real_gmail"] is False
        assert res["blocked_by_allowlist"] is False
        assert res["actual_recipient"] == "nep94121@gmail.com"
        assert res["missing_secret"] == "GMAIL_APP_PASSWORD"
        assert type(exc).__name__ in res["gws_error"]
        assert "SECRET_CMD_ARG" not in res["gws_error"]
        assert "SECRET_CMD_ARG" not in res["note"]
        assert "GMAIL_APP_PASSWORD" in res["error"]
        assert "gws CLI lỗi" in res["note"]
        assert res["gws_error"] in res["note"]


class TestReadLatestOtpDiagnostics:
    """Verify read_latest_otp_from_gmail_inbox surfaces messages list failures."""

    def test_surfaces_list_failure_rc_and_stderr(self, gmail_mgr: _DummyGmailAuthManager) -> None:
        proc_list = MagicMock(returncode=2, stdout="", stderr="Token expired\nplease re-auth")
        with patch("backend.auth.invite_and_gmail_mixin._run_gws_command", return_value=proc_list):
            res = gmail_mgr.read_latest_otp_from_gmail_inbox()

        assert res["ok"] is False
        assert "gws messages list lỗi (rc=2):" in res["error"]
        assert "Token expired please re-auth" in res["error"]
        assert "Không tìm thấy message_id" not in res["error"]

    def test_surfaces_list_failure_unknown_when_no_output(self, gmail_mgr: _DummyGmailAuthManager) -> None:
        proc_list = MagicMock(returncode=127, stdout="", stderr="")
        with patch("backend.auth.invite_and_gmail_mixin._run_gws_command", return_value=proc_list):
            res = gmail_mgr.read_latest_otp_from_gmail_inbox()

        assert res["ok"] is False
        assert res["error"] == "gws messages list lỗi (rc=127): unknown"

    def test_handles_invalid_json_on_messages_get_cleanly(self, gmail_mgr: _DummyGmailAuthManager) -> None:
        proc_get = MagicMock(returncode=0, stdout="{invalid json output\nline2", stderr="")
        with patch("backend.auth.invite_and_gmail_mixin._run_gws_command", return_value=proc_get):
            res = gmail_mgr.read_latest_otp_from_gmail_inbox(message_id="msg-bad-json")

        assert res["ok"] is False
        assert res["error"] == "{invalid json output line2"

    def test_parses_messages_get_with_leading_brace_noise(self, gmail_mgr: _DummyGmailAuthManager) -> None:
        noisy_stdout = 'WARN {noisy-tag}\n{"snippet": "Mã xác thực: 492018", "payload": {"headers": []}} done'
        proc_get = MagicMock(returncode=0, stdout=noisy_stdout, stderr="")
        with patch("backend.auth.invite_and_gmail_mixin._run_gws_command", return_value=proc_get):
            res = gmail_mgr.read_latest_otp_from_gmail_inbox(message_id="msg-noisy-json")

        assert res["ok"] is True
        assert res["extracted_otp"] == "492018"
