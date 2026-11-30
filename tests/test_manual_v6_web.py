"""Verification suite for public v6 3D Assembly Manual web viewer (/huong-dan-lap & /huong_dan_lap)."""

from __future__ import annotations

import json
import pathlib
import re

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient
from PIL import Image

from backend.server import MANUAL_V6_PDF_FILENAME, app

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
EXTERNAL_ASSETS_DIR = pathlib.Path(r"C:\Users\LENOVO\.smarthome_server\manual_v6")


@pytest.fixture()
def temp_manual_assets(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    for num in (1, 51, 76):
        im = Image.new("RGB", (320, 226), (15, 36, 72))
        im.save(pages_dir / f"page_{num:02d}.webp", format="WEBP", quality=80)
    pdf_path = tmp_path / MANUAL_V6_PDF_FILENAME
    pdf_path.write_bytes(b"%PDF-1.4\n%test-manual-v6\n%%EOF\n")
    manifest = {
        "ok": True,
        "version": "v6",
        "total_pages": 76,
        "pdf_size_mb": 14.84,
        "chapters": [
            {"id": "cover", "code": "Bìa", "short": "Bìa", "title": "Bìa", "start_page": 1, "end_page": 1, "steps": "", "highlight": False},
            {"id": "ch6", "code": "Chương 6", "short": "Ch.6 Cửa + Servo", "title": "Chương 6: Cửa chính & Servo SG90", "start_page": 51, "end_page": 64, "steps": "Bước 42–54", "highlight": True},
        ],
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("SMARTHOME_MANUAL_V6_DIR", str(tmp_path))
    return tmp_path


class TestPublicManualRoutes:
    """Both /huong-dan-lap and /huong_dan_lap are public, pure HTML, and serve assets safely."""

    @pytest.mark.parametrize("route", ["/huong-dan-lap", "/huong-dan-lap/", "/huong_dan_lap", "/huong_dan_lap/"])
    def test_public_viewer_routes_return_200_without_login(self, route: str) -> None:
        client = TestClient(app)
        resp = client.get(route, follow_redirects=False)
        assert resp.status_code == 200
        assert "text/html" in resp.headers.get("content-type", "")
        assert "Hướng dẫn lắp mô hình 3D" in resp.text
        assert "/static/js/huong_dan_lap.js" in resp.text
        assert "/huong-dan-lap/download.pdf" in resp.text

    def test_manual_page_html_purity_and_lf_only(self) -> None:
        for rel in (
            "web/huong_dan_lap.html",
            "web/css/huong_dan_lap.css",
            "web/js/huong_dan_lap.js",
            "scripts/build_manual_v6_web_assets.py",
        ):
            p = ROOT / rel
            assert p.is_file(), f"Missing {rel}"
            raw = p.read_bytes()
            assert b"\r\n" not in raw, f"CRLF found in {rel}"
            assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM found in {rel}"
        html = (WEB_DIR / "huong_dan_lap.html").read_text(encoding="utf-8")
        assert len(re.findall(r"<style\b", html, re.IGNORECASE)) == 0
        scripts = re.findall(r"<script\b([^>]*)>", html, re.IGNORECASE)
        assert all("src=" in s.lower() for s in scripts)

    def test_pages_endpoint_serves_valid_webp_and_blocks_invalid_names(self, temp_manual_assets: pathlib.Path) -> None:
        client = TestClient(app)
        r_ok = client.get("/manual-v6/pages/page_51.webp")
        assert r_ok.status_code == 200
        assert r_ok.headers.get("content-type", "").startswith("image/webp")
        assert r_ok.content.startswith(b"RIFF")
        assert "max-age=86400" in r_ok.headers.get("cache-control", "")

        etag = r_ok.headers.get("etag")
        assert etag
        r_304 = client.get("/manual-v6/pages/page_51.webp", headers={"If-None-Match": etag})
        assert r_304.status_code == 304

        for bad in ("page_00.webp", "page_77.webp", "page_99.webp", "secret.env", "page_01.png"):
            r_bad = client.get(f"/manual-v6/pages/{bad}")
            assert r_bad.status_code == 404

    def test_pdf_download_and_manifest_endpoints(self, temp_manual_assets: pathlib.Path) -> None:
        client = TestClient(app)
        for route in ("/huong-dan-lap/download.pdf", f"/manual-v6/{MANUAL_V6_PDF_FILENAME}"):
            r = client.get(route)
            assert r.status_code == 200
            assert r.headers.get("content-type", "").startswith("application/pdf")
            assert r.content.startswith(b"%PDF-")

        r_man = client.get("/api/manual-v6/manifest")
        assert r_man.status_code == 200
        data = r_man.json()
        assert data["ok"] is True
        assert data["total_pages"] == 76
        assert any(ch["id"] == "ch6" and ch["start_page"] == 51 for ch in data["chapters"])


class TestNavigationAndHardwareLinks:
    """Verify public navigation & hardware links point to /huong-dan-lap without breaking existing pages."""

    @pytest.mark.parametrize(
        "rel_path",
        [
            "web/index.html",
            "web/wokwi.html",
            "web/automation.html",
            "web/auth.html",
            "web/logs.html",
            "web/login.html",
            "web/register.html",
            "web/guest_guide.html",
            "web/mobile/index.html",
        ],
    )
    def test_pages_link_to_huong_dan_lap_and_stay_lf_clean(self, rel_path: str) -> None:
        p = ROOT / rel_path
        raw = p.read_bytes()
        assert b"\r\n" not in raw, f"CRLF in {rel_path}"
        soup = BeautifulSoup(raw.decode("utf-8"), "html.parser")
        links = soup.find_all("a", href="/huong-dan-lap")
        assert len(links) >= 1, f"{rel_path} missing link to /huong-dan-lap"

    def test_wokwi_hardware_section_has_manual_link(self) -> None:
        soup = BeautifulSoup((WEB_DIR / "wokwi.html").read_text(encoding="utf-8"), "html.parser")
        hw_link = soup.find("a", id="lnkWokwiAssemblyManual")
        assert hw_link is not None
        assert hw_link.get("href") == "/huong-dan-lap"

    def test_service_worker_bypasses_manual_v6_assets(self) -> None:
        sw_text = (WEB_DIR / "sw.js").read_text(encoding="utf-8")
        assert "/manual-v6/" in sw_text
        assert "/huong-dan-lap/download.pdf" in sw_text


@pytest.mark.skipif(not EXTERNAL_ASSETS_DIR.is_dir(), reason="External prod manual_v6 assets not generated on this machine")
class TestLiveGeneratedV6Assets:
    """Verify the real generated 76 WebP files and compressed PDF (< 30 MB) in .smarthome_server/manual_v6."""

    def test_all_76_webp_and_compressed_pdf_exist_and_valid(self) -> None:
        pages_dir = EXTERNAL_ASSETS_DIR / "pages"
        webps = sorted(pages_dir.glob("page_*.webp"))
        assert len(webps) == 76
        for idx in (1, 2, 51, 64, 76):
            p = pages_dir / f"page_{idx:02d}.webp"
            assert p.is_file() and p.stat().st_size > 10_000
            with Image.open(p) as im:
                assert im.size == (1600, 1131)

        pdf_path = EXTERNAL_ASSETS_DIR / MANUAL_V6_PDF_FILENAME
        assert pdf_path.is_file()
        size_bytes = pdf_path.stat().st_size
        assert 1_000_000 < size_bytes < 30 * 1024 * 1024, f"PDF size out of range: {size_bytes}"

        import pymupdf

        doc = pymupdf.open(str(pdf_path))
        try:
            assert doc.page_count == 76
        finally:
            doc.close()
