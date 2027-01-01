#!/usr/bin/env python3
"""Rerunnable Graduation Report Generator (.docx) for Smart Home Voice AI (HUST SEEE).

Produces `Bao_Cao_DATN_Smart_Home_Voice_AI.docx` conforming strictly to:
- QUY_CHUAN_FORMAT_DATN_SEEE_CHUAN_MAU.md:
  A4 (21.0 x 29.7 cm), Left 3.5 cm, Right 2.5 cm, Top 2.0 cm, Bottom 2.0 cm, Mirror Margins
  Times New Roman 13 pt, line spacing 1.2, first-line indent 1.0 cm, space after 6 pt
- Section 1 (unnumbered): Covers + 3 SEEE forms + Declaration + Thanks + Abstract + TOC
- Section 2 (Roman i..iv): Abbreviations + LOF + LOT + LOL
- Section 3 (Arabic 1..N): Chapters 1–5 + KẾT LUẬN + TÀI LIỆU THAM KHẢO + PHỤ LỤC
- Real text code listings (Consolas 10 pt, single border, #F8FAFC background, line numbers)
- Four real Word TOC fields with dot leader tabs at 15.0 cm

Usage:
    python docs/bao_cao/build_graduation_report.py
    python docs/bao_cao/build_graduation_report.py --summary-json build_summary.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from docx.enum.text import WD_ALIGN_PARAGRAPH
from report_sections.chapter_3 import build_chapter_3
from report_sections.chapter_4 import build_chapter_4
from report_sections.chapters_1_2 import build_chapter_1, build_chapter_2
from report_sections.chapters_5_6_refs import (
    build_appendix,
    build_chapter_5,
    build_conclusion,
    build_references,
)
from report_sections.docx_helpers import (
    DEFAULT_LINE_SPACING,
    ReportBuilder,
    set_footer_page_number,
    set_section_page_border,
    set_section_page_numbering,
)
from report_sections.front_matter import build_front_matter


DEFAULT_OUTPUT = SCRIPT_DIR / "Bao_Cao_DATN_Smart_Home_Voice_AI.docx"
DEFAULT_ASSETS = SCRIPT_DIR / "assets"
DEFAULT_OPTIMIZED = DEFAULT_ASSETS / "optimized"
DEFAULT_RUN_DIR = SCRIPT_DIR
DEFAULT_APK_SCREENS_DIR = DEFAULT_ASSETS / "demo"


def build_report(
    output_path: pathlib.Path,
    assets_dir: pathlib.Path,
    run_dir: pathlib.Path | None = DEFAULT_RUN_DIR,
    line_spacing: float = DEFAULT_LINE_SPACING,
    optimize_dir: pathlib.Path | None = DEFAULT_OPTIMIZED,
    apk_screens_dir: pathlib.Path | None = DEFAULT_APK_SCREENS_DIR,
    comparison_sources_path: pathlib.Path | None = None,
) -> dict:
    rb = ReportBuilder(line_spacing=line_spacing, optimize_dir=optimize_dir)

    # 1. Front Matter:
    #    Section 1 (unnumbered): Covers + 3 SEEE forms + Cam đoan + Cảm ơn + Tóm tắt + Mục lục
    #    Section 2 (Roman i..iv): Ký hiệu & viết tắt + Hình vẽ + Bảng biểu + Đoạn mã
    build_front_matter(rb, assets_dir=assets_dir)

    # 2. Body Section 3 (Arabic 1..N, right-aligned footer, mirrorMargins inherited from doc settings)
    sec_body = rb.add_new_section()
    set_section_page_border(sec_body, double=False)
    set_section_page_numbering(sec_body, fmt="decimal", start=1)
    set_footer_page_number(sec_body, align=WD_ALIGN_PARAGRAPH.RIGHT, clear=False)

    # 3. Exact SEEE ordering: Chapters 1-5 -> KẾT LUẬN -> TÀI LIỆU THAM KHẢO -> PHỤ LỤC
    resolved_run_dir = pathlib.Path(run_dir) if run_dir is not None else SCRIPT_DIR
    build_chapter_1(rb, assets_dir)
    build_chapter_2(rb, assets_dir)
    build_chapter_3(rb, assets_dir)
    build_chapter_4(rb, assets_dir)
    build_chapter_5(rb, assets_dir, resolved_run_dir, apk_screens_dir=apk_screens_dir)
    build_conclusion(rb)
    comp_path = comparison_sources_path or (resolved_run_dir / "comparison_sources.json")
    build_references(rb, comparison_sources_path=comp_path)
    build_appendix(rb)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    rb.doc.save(str(output_path))

    summary = {
        "output_docx": str(output_path),
        "size_bytes": output_path.stat().st_size,
        "line_spacing": line_spacing,
        "run_dir": str(resolved_run_dir),
        "apk_screens_dir": str(apk_screens_dir) if apk_screens_dir else None,
        "sections_count": len(rb.doc.sections),
        "paragraphs_count": len(rb.doc.paragraphs),
        "tables_total_xml": len(rb.doc.tables),
        "numbered_figures": rb.total_figures,
        "numbered_tables": rb.total_tables,
        "numbered_listings": rb.total_listings,
        "figures": rb.figure_registry,
        "tables": rb.table_registry,
        "listings": rb.listing_registry,
        "embedded_images": rb.embedded_images,
        "assets_counts": {
            "logos_png": len(list((assets_dir / "logos").glob("*.png"))) if (assets_dir / "logos").exists() else 0,
            "diagrams_png": len(list((assets_dir / "diagrams").glob("*.png"))) if (assets_dir / "diagrams").exists() else 0,
            "demo_images": (
                len(list((assets_dir / "demo").glob("*.png"))) + len(list((assets_dir / "demo").glob("*.jpg")))
                if (assets_dir / "demo").exists()
                else 0
            ),
            "software_png": len(list((assets_dir / "software").glob("*.png"))) if (assets_dir / "software").exists() else 0,
        },
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Build HUST SEEE Graduation Report .docx for Smart Home Voice AI")
    parser.add_argument("--output", type=pathlib.Path, default=DEFAULT_OUTPUT, help="Output .docx path")
    parser.add_argument("--assets-dir", type=pathlib.Path, default=DEFAULT_ASSETS, help="Assets root directory")
    parser.add_argument("--optimize-dir", type=pathlib.Path, default=DEFAULT_OPTIMIZED, help="Optimized image cache dir")
    parser.add_argument("--run-dir", type=pathlib.Path, default=DEFAULT_RUN_DIR, help="Optional session run directory")
    parser.add_argument("--apk-screens-dir", type=pathlib.Path, default=DEFAULT_APK_SCREENS_DIR, help="Android APK screenshots dir")
    parser.add_argument("--comparison-sources", type=pathlib.Path, default=None, help="Optional comparison sources JSON")
    parser.add_argument("--line-spacing", type=float, default=DEFAULT_LINE_SPACING, help="Body line spacing (default: 1.2 SEEE)")
    parser.add_argument("--summary-json", type=pathlib.Path, default=None, help="Optional JSON receipt output path")
    args = parser.parse_args()

    summary = build_report(
        output_path=args.output,
        assets_dir=args.assets_dir,
        run_dir=args.run_dir,
        line_spacing=args.line_spacing,
        optimize_dir=args.optimize_dir,
        apk_screens_dir=args.apk_screens_dir,
        comparison_sources_path=args.comparison_sources,
    )
    if args.summary_json:
        args.summary_json.parent.mkdir(parents=True, exist_ok=True)
        args.summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"BUILT SEEE OK: {summary['output_docx']} ({summary['size_bytes']:,} bytes) | "
        f"line_spacing={summary['line_spacing']} | figures={summary['numbered_figures']} | "
        f"tables={summary['numbered_tables']} | listings={summary['numbered_listings']} | "
        f"embedded_images={len(summary['embedded_images'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
