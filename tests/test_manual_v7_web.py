"""Verification suite for Demo 2 v7 3D Assembly Manual web assets, viewer UI, and v6 non-regression."""

from __future__ import annotations

import hashlib
import json
import pathlib
import re

import pytest
from bs4 import BeautifulSoup
from PIL import Image

from scripts import build_manual_v7_web_assets as v7_builder

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
EXTERNAL_V7_DIR = pathlib.Path.home() / ".smarthome_server" / "manual_v7"
EXTERNAL_V6_DIR = pathlib.Path.home() / ".smarthome_server" / "manual_v6"
DESKTOP_V7_DIR = pathlib.Path.home() / "Desktop" / "DO_AN_SMART_HOME" / "HUONG_DAN_LAP_MO_HINH_3D_v7"
DESKTOP_V6_DIR = pathlib.Path.home() / "Desktop" / "DO_AN_SMART_HOME" / "HUONG_DAN_LAP_MO_HINH_3D_v6"

EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")


class TestManualV7FrontendPurity:
    """Verify v7 HTML/CSS/JS viewer has 0 inline style/script, 0 CRLF, 0 BOM, 0 emojis, and exact v7 wiring."""

    @pytest.mark.parametrize(
        "rel",
        [
            "web/huong_dan_lap.html",
            "web/css/huong_dan_lap.css",
            "web/js/huong_dan_lap.js",
            "scripts/build_manual_v7_web_assets.py",
        ],
    )
    def test_files_are_lf_only_no_bom_no_emoji(self, rel: str) -> None:
        p = ROOT / rel
        assert p.is_file(), f"Missing {rel}"
        raw = p.read_bytes()
        assert b"\r\n" not in raw, f"CRLF found in {rel}"
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM found in {rel}"
        text = raw.decode("utf-8")
        assert EMOJI_RE.search(text) is None, f"Decorative emoji found in {rel}"

    def test_html_purity_and_v7_endpoints(self) -> None:
        html = (WEB_DIR / "huong_dan_lap.html").read_text(encoding="utf-8")
        assert len(re.findall(r"<style\b", html, re.IGNORECASE)) == 0
        scripts = re.findall(r"<script\b([^>]*)>", html, re.IGNORECASE)
        assert len(scripts) == 1 and "src=" in scripts[0].lower()

        soup = BeautifulSoup(html, "html.parser")
        img = soup.find("img", id="manualPageImg")
        assert img is not None
        assert img.get("src") == "/manual-v7/pages/page_01.webp"

        dl = soup.find("a", id="btnDownloadPdf")
        assert dl is not None
        assert dl.get("href") == "/huong-dan-lap/download.pdf"
        assert dl.get("download") == "HUONG_DAN_LAP_MO_HINH_3D_LEGO_v7.pdf"

        inp = soup.find("input", id="pageInput")
        assert inp is not None and inp.get("max") == str(v7_builder.TOTAL_PAGES)

        close_btn = soup.find("button", id="btnCloseChapters")
        assert close_btn is not None and close_btn.get_text(strip=True) == "Đóng"

    def test_js_viewer_uses_v7_manifest_pages_and_chapters(self) -> None:
        js = (WEB_DIR / "js" / "huong_dan_lap.js").read_text(encoding="utf-8")
        assert "/api/manual-v7/manifest" in js
        assert "/manual-v7/pages/page_" in js
        assert f"DEFAULT_TOTAL_PAGES = {v7_builder.TOTAL_PAGES}" in js
        assert '"parts_index"' in js and "Bảng tra mã" in js
        assert '"ch5"' in js and "Cửa + Servo" in js and "start_page: 32" in js


class TestManualV7BuilderGuardsAndSchema:
    """Verify chapter contiguity and FORBIDDEN_WRITE_ROOTS guard in build_manual_v7_web_assets.py."""

    def test_chapter_map_is_contiguous_1_to_56_with_required_chips(self) -> None:
        chapters = v7_builder.MANUAL_V7_CHAPTERS
        assert chapters[0]["start_page"] == 1
        assert chapters[-1]["end_page"] == v7_builder.TOTAL_PAGES
        expected_next = 1
        for ch in chapters:
            assert ch["start_page"] == expected_next
            assert ch["end_page"] >= ch["start_page"]
            expected_next = ch["end_page"] + 1
        assert expected_next == v7_builder.TOTAL_PAGES + 1

        by_id = {ch["id"]: ch for ch in chapters}
        assert "parts_index" in by_id and by_id["parts_index"]["short"] == "Bảng tra mã"
        assert "ch5" in by_id and by_id["ch5"]["highlight"] is True
        assert "Cửa + Servo" in by_id["ch5"]["short"]

    @pytest.mark.parametrize(
        "forbidden_path",
        [
            pathlib.Path.home() / "Desktop" / "DO_AN_SMART_HOME" / "HUONG_DAN_LAP_MO_HINH_3D_v7",
            pathlib.Path.home() / "Desktop" / "DO_AN_SMART_HOME" / "HUONG_DAN_LAP_MO_HINH_3D_v6",
            pathlib.Path.home() / "Desktop" / "DO_AN_SMART_HOME" / "HUONG_DAN_LAP_MO_HINH_3D_v5",
            pathlib.Path.home() / "Desktop" / "DO_AN_SMART_HOME" / "HUONG_DAN_LAP_MO_HINH_3D",
            pathlib.Path.home() / "Desktop" / "DO_AN_SMART_HOME" / "DEMO_NHA_GON_2_20261201",
            pathlib.Path.home() / "Desktop" / "DO_AN_SMART_HOME" / "MACH_HUB_DIY_v3.1",
            pathlib.Path.home() / ".smarthome_server" / "manual_v6",
        ],
    )
    def test_forbidden_write_roots_raise_runtime_error(self, forbidden_path: pathlib.Path) -> None:
        with pytest.raises(RuntimeError):
            v7_builder.assert_safe_output_dir(
                pathlib.Path(forbidden_path),
                v7_builder.DEFAULT_SOURCE_DIR,
            )


@pytest.mark.skipif(not EXTERNAL_V7_DIR.is_dir(), reason="manual_v7 web assets not generated on this machine")
class TestLiveGeneratedV7Assets:
    """Verify the real generated 56 WebP files, compressed PDF (< 30 MB), manifest, and v6 non-regression."""

    def test_all_56_webp_manifest_and_compressed_pdf(self) -> None:
        pages_dir = EXTERNAL_V7_DIR / "pages"
        webps = sorted(pages_dir.glob("page_*.webp"))
        assert len(webps) == v7_builder.TOTAL_PAGES

        for idx in (1, 2, 4, 5, 32, 43, 56):
            p = pages_dir / f"page_{idx:02d}.webp"
            assert p.is_file() and p.stat().st_size > 8_000
            with Image.open(p) as im:
                assert im.size == (1600, 1131)

        pdf_path = EXTERNAL_V7_DIR / v7_builder.PDF_OUT_FILENAME
        assert pdf_path.is_file()
        size_bytes = pdf_path.stat().st_size
        assert 500_000 < size_bytes < 30 * 1024 * 1024, f"Web PDF size out of range: {size_bytes}"

        import pymupdf

        doc = pymupdf.open(str(pdf_path))
        try:
            assert doc.page_count == v7_builder.TOTAL_PAGES
        finally:
            doc.close()

        manifest = json.loads((EXTERNAL_V7_DIR / "manifest.json").read_text(encoding="utf-8"))
        assert manifest["ok"] is True
        assert manifest["version"] == "v7"
        assert manifest["total_pages"] == v7_builder.TOTAL_PAGES
        assert manifest["pdf_size_bytes"] == size_bytes
        assert manifest["pdf_sha256"] == hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        assert manifest["chapters"] == v7_builder.MANUAL_V7_CHAPTERS

    def test_desktop_v7_official_exports_complete(self) -> None:
        if not DESKTOP_V7_DIR.is_dir():
            pytest.skip("Desktop v7 export directory not present")
        pngs = sorted(DESKTOP_V7_DIR.glob("page_*.png"))
        assert len(pngs) == v7_builder.TOTAL_PAGES
        with Image.open(DESKTOP_V7_DIR / "page_01.png") as im:
            assert im.size == (2339, 1654)
        pdf_path = DESKTOP_V7_DIR / "HUONG_DAN_LAP_MO_HINH_3D_LEGO_v7.pdf"
        assert pdf_path.is_file() and pdf_path.stat().st_size > 1_000_000

    def test_manual_v6_non_regression(self) -> None:
        if EXTERNAL_V6_DIR.is_dir():
            assert len(list((EXTERNAL_V6_DIR / "pages").glob("page_*.webp"))) == 76
            v6_man = json.loads((EXTERNAL_V6_DIR / "manifest.json").read_text(encoding="utf-8"))
            assert v6_man["version"] == "v6" and v6_man["total_pages"] == 76
        if DESKTOP_V6_DIR.is_dir():
            assert len(list(DESKTOP_V6_DIR.glob("page_*.png"))) == 76


class TestBackendV7RoutesWhenWired:
    """Automatically verifies backend /api/manual-v7/manifest and /manual-v7/pages/* once wired by Coordinator."""

    def test_backend_v7_routes_if_registered(self) -> None:
        from fastapi.testclient import TestClient
        from backend.server import app

        route_paths = {getattr(r, "path", "") for r in app.routes}
        if "/api/manual-v7/manifest" not in route_paths:
            pytest.skip("Backend v7 routes not yet wired (Wave 2 Coordinator task)")
        if not EXTERNAL_V7_DIR.is_dir():
            pytest.skip("External manual_v7 assets not present")

        client = TestClient(app)
        r_man = client.get("/api/manual-v7/manifest")
        assert r_man.status_code == 200
        data = r_man.json()
        assert data["ok"] is True and data["version"] == "v7" and data["total_pages"] == 56

        r_ok = client.get("/manual-v7/pages/page_02.webp")
        assert r_ok.status_code == 200 and r_ok.content.startswith(b"RIFF")

        for bad in ("page_00.webp", "page_57.webp", "page_99.webp", "secret.env"):
            assert client.get(f"/manual-v7/pages/{bad}").status_code == 404
