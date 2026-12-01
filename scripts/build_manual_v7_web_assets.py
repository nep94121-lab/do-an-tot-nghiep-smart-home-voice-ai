#!/usr/bin/env python3
"""Idempotent generator for Web-optimized Smart Home Demo 2 3D Assembly Manual (v7) assets.

Reads ONLY page_01.png .. page_56.png from the read-only Desktop v7 directory and writes:
  - <out_dir>/pages/page_01.webp .. page_56.webp (1600x1131, WebP q=82)
  - <out_dir>/HUONG_DAN_LAP_MO_HINH_3D_LEGO_v7_web.pdf (< 30 MB, 56 pages A4 landscape)
  - <out_dir>/manifest.json (chapter map, sizes, SHA-256)

Default output directory is outside git: C:\\Users\\LENOVO\\.smarthome_server\\manual_v7
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import os
import pathlib
import time
from typing import Any

from PIL import Image
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as pdf_canvas

DEFAULT_SOURCE_DIR = pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v7")
DEFAULT_OUT_DIR = pathlib.Path(r"C:\Users\LENOVO\.smarthome_server\manual_v7")
PDF_OUT_FILENAME = "HUONG_DAN_LAP_MO_HINH_3D_LEGO_v7_web.pdf"
TOTAL_PAGES = 56
TARGET_WIDTH = 1600
MAX_PDF_BYTES = 30 * 1024 * 1024
SOFT_PDF_LIMIT_BYTES = 28 * 1024 * 1024

FORBIDDEN_WRITE_ROOTS = (
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v7"),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v6"),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v5"),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D"),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\DEMO_NHA_GON_2_20261201"),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\MACH_HUB_DIY_v3.1"),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN"),
    pathlib.Path(r"C:\Users\LENOVO\Desktop\in 3 d"),
    pathlib.Path(r"C:\Users\LENOVO\.smarthome_server\manual_v6"),
    pathlib.Path(r"C:\Users\LENOVO\datn-wt\nojeb30"),
    pathlib.Path(r"C:\Users\LENOVO\datn-wt\agynojeb_20261130"),
)

# Canonical 56-page v7 chapter map (verified against hardware/in 3 d/scripts/build_lego_manual_v7.py)
MANUAL_V7_CHAPTERS: list[dict[str, Any]] = [
    {
        "id": "cover",
        "code": "Bìa",
        "short": "Bìa",
        "title": "Bìa sách · Hướng dẫn lắp Demo 2 (v7)",
        "start_page": 1,
        "end_page": 1,
        "steps": "",
        "highlight": False,
    },
    {
        "id": "parts_index",
        "code": "Bảng tra mã",
        "short": "Bảng tra mã",
        "title": "Bảng tra mã chi tiết khắc chìm SSOT 01–34 (24A/24B)",
        "start_page": 2,
        "end_page": 4,
        "steps": "34 mã / 53 chi tiết",
        "highlight": False,
    },
    {
        "id": "inventory",
        "code": "Kiểm kê",
        "short": "7 bàn & 16 MĐ",
        "title": "Kiểm kê 7 bàn in 220×220 mm (~499 g PLA) & 16 mô-đun điện tử",
        "start_page": 5,
        "end_page": 5,
        "steps": "PLATE01–07",
        "highlight": False,
    },
    {
        "id": "ch1",
        "code": "Chương 1",
        "short": "Ch.1 Đế phẳng",
        "title": "Chương 1: Lắp đế phẳng không chân đế (P01A + P01B)",
        "start_page": 6,
        "end_page": 9,
        "steps": "Bước 01–03",
        "highlight": False,
    },
    {
        "id": "ch2",
        "code": "Chương 2",
        "short": "Ch.2 Tường nhà",
        "title": "Chương 2: Dựng hệ tường nhà & khóa kẹp góc",
        "start_page": 10,
        "end_page": 17,
        "steps": "Bước 04–10",
        "highlight": False,
    },
    {
        "id": "ch3",
        "code": "Chương 3",
        "short": "Ch.3 Đèn & CB",
        "title": "Chương 3: Đèn LED 5 mm, còi 5V & cảm biến tường",
        "start_page": 18,
        "end_page": 22,
        "steps": "Bước 11–14",
        "highlight": False,
    },
    {
        "id": "ch4",
        "code": "Chương 4",
        "short": "Ch.4 Khoang KT",
        "title": "Chương 4: Khoang kỹ thuật gọn trên đế P01A",
        "start_page": 23,
        "end_page": 31,
        "steps": "Bước 15–22",
        "highlight": False,
    },
    {
        "id": "ch5",
        "code": "Chương 5",
        "short": "Ch.5 Cửa + Servo",
        "title": "Chương 5 (Trọng tâm): Cửa chính & Servo SG90 đồng tâm",
        "start_page": 32,
        "end_page": 45,
        "steps": "Bước 23–35 (13 bước)",
        "highlight": True,
    },
    {
        "id": "ch6",
        "code": "Chương 6",
        "short": "Ch.6 Mặt nạ & Dây",
        "title": "Chương 6: Mặt nạ P15 liền mảnh & đi 40 dây theo nhóm",
        "start_page": 46,
        "end_page": 55,
        "steps": "Bước 36–44",
        "highlight": False,
    },
    {
        "id": "final",
        "code": "Nghiệm thu",
        "short": "Nghiệm thu",
        "title": "Hoàn thiện mô hình & kiểm tra an toàn trước cấp nguồn 5V 2A",
        "start_page": 56,
        "end_page": 56,
        "steps": "",
        "highlight": False,
    },
]


def assert_safe_output_dir(out_dir: pathlib.Path, source_dir: pathlib.Path) -> None:
    resolved_out = out_dir.resolve()
    resolved_src = source_dir.resolve()
    if resolved_out == resolved_src or resolved_src in resolved_out.parents:
        raise RuntimeError(f"Refusing to write inside read-only source directory: {resolved_out}")
    for forbidden in FORBIDDEN_WRITE_ROOTS:
        f_res = forbidden.resolve()
        if resolved_out == f_res or f_res in resolved_out.parents:
            raise RuntimeError(f"Refusing to write inside protected directory: {resolved_out}")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _atomic_write_bytes(dest: pathlib.Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def _resize_page(src_png: pathlib.Path, target_width: int) -> Image.Image:
    with Image.open(src_png) as raw_im:
        rgb = raw_im.convert("RGB")
        w, h = rgb.size
        if w <= target_width:
            return rgb.copy()
        nh = round(h * target_width / w)
        return rgb.resize((target_width, nh), Image.Resampling.LANCZOS)


def _build_compressed_pdf(
    resized_pages: list[Image.Image],
    dest_pdf: pathlib.Path,
    jpeg_quality: int,
) -> int:
    page_w_pt, page_h_pt = landscape(A4)
    tmp_pdf = dest_pdf.with_name(f".{dest_pdf.name}.{os.getpid()}.tmp")
    try:
        c = pdf_canvas.Canvas(str(tmp_pdf), pagesize=(page_w_pt, page_h_pt), pageCompression=1)
        c.setTitle("Hướng dẫn lắp mô hình nhà thông minh 3D Demo 2 (v7)")
        c.setAuthor("Smart Home Voice AI")
        for im in resized_pages:
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
            buf.seek(0)
            c.drawImage(
                ImageReader(buf),
                0,
                0,
                width=page_w_pt,
                height=page_h_pt,
                preserveAspectRatio=False,
            )
            c.showPage()
        c.save()
        size_bytes = tmp_pdf.stat().st_size
        os.replace(tmp_pdf, dest_pdf)
        return size_bytes
    finally:
        if tmp_pdf.exists():
            tmp_pdf.unlink(missing_ok=True)


def _verify_pdf(pdf_path: pathlib.Path, expected_pages: int) -> dict[str, Any]:
    import pymupdf

    size_bytes = pdf_path.stat().st_size
    if size_bytes <= 0 or size_bytes >= MAX_PDF_BYTES:
        raise RuntimeError(f"PDF size {size_bytes} bytes violates limit (< {MAX_PDF_BYTES})")

    page_w_pt, page_h_pt = landscape(A4)
    doc = pymupdf.open(str(pdf_path))
    try:
        if doc.page_count != expected_pages:
            raise RuntimeError(f"PDF page count {doc.page_count} != {expected_pages}")
        first_rect = doc[0].rect
        if abs(first_rect.width - page_w_pt) > 2.0 or abs(first_rect.height - page_h_pt) > 2.0:
            raise RuntimeError(f"Unexpected PDF page dimensions: {first_rect.width}x{first_rect.height}")
        return {
            "page_count": doc.page_count,
            "width_pt": round(float(first_rect.width), 2),
            "height_pt": round(float(first_rect.height), 2),
            "size_bytes": size_bytes,
            "size_mb": round(size_bytes / (1024 * 1024), 2),
        }
    finally:
        doc.close()


def build_assets(
    source_dir: pathlib.Path,
    out_dir: pathlib.Path,
    *,
    width: int = TARGET_WIDTH,
    webp_quality: int = 82,
    pdf_quality: int = 78,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    assert_safe_output_dir(out_dir, source_dir)

    png_paths = [source_dir / f"page_{i:02d}.png" for i in range(1, TOTAL_PAGES + 1)]
    missing = [p.name for p in png_paths if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing source PNGs in {source_dir}: {missing[:5]}")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    resized_pages: list[Image.Image] = []
    total_webp_bytes = 0
    out_w = width
    out_h = 0

    for idx, png_path in enumerate(png_paths, 1):
        im = _resize_page(png_path, width)
        out_w, out_h = im.size
        buf = io.BytesIO()
        im.save(buf, format="WEBP", quality=webp_quality, method=4)
        webp_bytes = buf.getvalue()
        _atomic_write_bytes(pages_dir / f"page_{idx:02d}.webp", webp_bytes)
        total_webp_bytes += len(webp_bytes)
        resized_pages.append(im)
        if idx % 14 == 0 or idx == TOTAL_PAGES:
            print(f"[WEBP V7] Exported page_{idx:02d}.webp ({idx}/{TOTAL_PAGES})", flush=True)

    pdf_dest = out_dir / PDF_OUT_FILENAME
    used_pdf_q = pdf_quality
    for q in (pdf_quality, 72, 65, 58):
        used_pdf_q = q
        pdf_size = _build_compressed_pdf(resized_pages, pdf_dest, jpeg_quality=q)
        print(f"[PDF V7] Built q={q}: {pdf_size / (1024 * 1024):.2f} MB", flush=True)
        if pdf_size <= SOFT_PDF_LIMIT_BYTES:
            break

    for im in resized_pages:
        im.close()

    pdf_check = _verify_pdf(pdf_dest, TOTAL_PAGES)
    pdf_sha = sha256_file(pdf_dest)

    manifest = {
        "ok": True,
        "version": "v7",
        "model_name": "Demo 2 (280x217 mm · 34 mã khắc chìm 01–34 / 53 chi tiết / 7 bàn)",
        "title": "Hướng dẫn lắp mô hình nhà thông minh 3D Demo 2 (v7)",
        "total_pages": TOTAL_PAGES,
        "image_width": out_w,
        "image_height": out_h,
        "image_format": "webp",
        "webp_quality": webp_quality,
        "total_webp_bytes": total_webp_bytes,
        "total_webp_mb": round(total_webp_bytes / (1024 * 1024), 2),
        "pdf_filename": PDF_OUT_FILENAME,
        "pdf_download_name": "HUONG_DAN_LAP_MO_HINH_3D_LEGO_v7.pdf",
        "pdf_size_bytes": pdf_check["size_bytes"],
        "pdf_size_mb": pdf_check["size_mb"],
        "pdf_jpeg_quality": used_pdf_q,
        "pdf_sha256": pdf_sha,
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "chapters": MANUAL_V7_CHAPTERS,
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _atomic_write_bytes(out_dir / "manifest.json", manifest_bytes)

    elapsed_s = round(time.perf_counter() - t0, 2)
    manifest["elapsed_sec"] = elapsed_s
    print(
        f"[DONE V7] {TOTAL_PAGES} WebP ({manifest['total_webp_mb']} MB) + PDF ({manifest['pdf_size_mb']} MB, q={used_pdf_q}) in {elapsed_s}s",
        flush=True,
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Build WebP 1600px + compressed PDF (<30 MB) for v7 Demo 2 3D assembly manual.")
    parser.add_argument("--source-dir", type=pathlib.Path, default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--out-dir", type=pathlib.Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--width", type=int, default=TARGET_WIDTH)
    parser.add_argument("--webp-quality", type=int, default=82)
    parser.add_argument("--pdf-quality", type=int, default=78)
    args = parser.parse_args()

    build_assets(
        args.source_dir,
        args.out_dir,
        width=args.width,
        webp_quality=args.webp_quality,
        pdf_quality=args.pdf_quality,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
