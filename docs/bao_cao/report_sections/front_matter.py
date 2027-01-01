"""Front matter builder conforming strictly to HUST SEEE GraduationThesisTemplate.

Order & numbering:
- Section 1 (Unnumbered, NO footer, NO double page border):
  1. Bìa chính
  2. Bìa phụ (identical to Bìa chính)
  3. NHIỆM VỤ ĐỒ ÁN TỐT NGHIỆP
  4. PHIẾU ĐÁNH GIÁ ĐỒ ÁN TỐT NGHIỆP (Cán bộ hướng dẫn)
  5. PHIẾU ĐÁNH GIÁ ĐỒ ÁN TỐT NGHIỆP (Cán bộ phản biện)
  6. LỜI CAM ĐOAN
  7. LỜI CẢM ƠN (100–150 words)
  8. TÓM TẮT NỘI DUNG ĐỒ ÁN (<= 300 words, 7 required points)
  9. MỤC LỤC (real Word TOC field, dot leader tab at 15.0 cm)
- Section 2 (Lowercase Roman numerals starting at i, right-aligned footer):
  10. DANH MỤC KÝ HIỆU VÀ CHỮ VIẾT TẮT (i)
  11. DANH MỤC HÌNH VẼ (ii)
  12. DANH MỤC BẢNG BIỂU (iii)
  13. DANH MỤC ĐOẠN MÃ (iv)
"""

from __future__ import annotations

import pathlib

from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.shared import Cm, Pt, RGBColor

from .docx_helpers import (
    LISTING_SEQ_ID,
    SANS_FONT_NAME,
    TEXT_WIDTH_CM,
    ReportBuilder,
    set_cell_borders,
    set_cell_margins,
    set_cell_shading,
    set_fixed_table_widths,
    set_footer_page_number,
    set_row_cant_split,
    set_row_header,
    set_run_font,
    set_section_page_border,
    set_section_page_numbering,
    set_table_borders,
)

THESIS_TITLE_LINES = (
    "THIẾT KẾ VÀ XÂY DỰNG",
    "HỆ THỐNG NHÀ THÔNG MINH",
    "ĐIỀU KHIỂN BẰNG GIỌNG NÓI AI TÍCH HỢP",
    "MÔ HÌNH 3D VÀ ỨNG DỤNG DI ĐỘNG",
)
THESIS_TITLE = " ".join(THESIS_TITLE_LINES)
COVER_DATE = "01/2027"

DEFAULT_ASSETS_DIR = pathlib.Path(__file__).resolve().parent.parent / "assets"


def _add_centered_rule(doc, width_cm: float = 3.79, sz: str = "10", color: str = "000000") -> None:
    """Exact-width centered horizontal rule (works identically in Word & LibreOffice)."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, val="none", sz="0", color="FFFFFF")
    set_fixed_table_widths(tbl, [width_cm])
    cell = tbl.cell(0, 0)
    set_cell_margins(cell, top=0, bottom=0, left=0, right=0)
    set_cell_borders(cell, bottom=("single", sz, color))
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = Pt(2)
    set_run_font(p.add_run(""), size_pt=1)


def _add_cover_page(rb: ReportBuilder, logo_path: pathlib.Path) -> None:
    """Render SEEE-style minimalist cover page (used identically for Bìa chính and Bìa phụ)."""
    doc = rb.doc

    # 1. ĐẠI HỌC BÁCH KHOA HÀ NỘI + 3.79 cm centered horizontal rule
    p_school = doc.add_paragraph()
    p_school.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_school.paragraph_format.first_line_indent = Cm(0)
    p_school.paragraph_format.space_before = Pt(8)
    p_school.paragraph_format.space_after = Pt(4)
    p_school.paragraph_format.line_spacing = 1.15
    set_run_font(p_school.add_run("ĐẠI HỌC BÁCH KHOA HÀ NỘI"), size_pt=15, bold=True)

    _add_centered_rule(doc, width_cm=3.79, sz="8", color="000000")

    p_gap1 = doc.add_paragraph()
    p_gap1.paragraph_format.first_line_indent = Cm(0)
    p_gap1.paragraph_format.space_before = Pt(0)
    p_gap1.paragraph_format.space_after = Pt(10)
    p_gap1.paragraph_format.line_spacing = 1.0

    # 2. Official HUST Logo (bounded within 2.43 x 3.94 cm, preserving portrait aspect ratio)
    if logo_path.exists():
        rb.add_cover_logo(
            logo_path,
            max_height_cm=3.94,
            max_width_cm=2.43,
            label="Logo Đại học Bách khoa Hà Nội (HUST)",
        )
    else:
        raise FileNotFoundError(f"Không tìm thấy tệp biểu trưng HUST tại: {logo_path}")

    # 3. ĐỒ ÁN TỐT NGHIỆP (Arial Bold 21 pt)
    p_ban = doc.add_paragraph()
    p_ban.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ban.paragraph_format.first_line_indent = Cm(0)
    p_ban.paragraph_format.space_before = Pt(22)
    p_ban.paragraph_format.space_after = Pt(14)
    p_ban.paragraph_format.line_spacing = 1.15
    set_run_font(p_ban.add_run("ĐỒ ÁN TỐT NGHIỆP"), size_pt=21, bold=True, font_name=SANS_FONT_NAME)

    # 4. Thesis Title (Arial Bold 17 pt, UPPERCASE, balanced lines — no orphan word)
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.first_line_indent = Cm(0)
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(20)
    p_title.paragraph_format.line_spacing = 1.2
    for idx, line in enumerate(THESIS_TITLE_LINES):
        r_t = p_title.add_run(line)
        set_run_font(r_t, size_pt=17, bold=True, font_name=SANS_FONT_NAME)
        if idx < len(THESIS_TITLE_LINES) - 1:
            r_t.add_break()

    # 5. Student Name & Email/MSSV
    p_sv = doc.add_paragraph()
    p_sv.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sv.paragraph_format.first_line_indent = Cm(0)
    p_sv.paragraph_format.space_before = Pt(4)
    p_sv.paragraph_format.space_after = Pt(4)
    p_sv.paragraph_format.line_spacing = 1.15
    set_run_font(p_sv.add_run("NGUYỄN TUẤN ANH"), size_pt=14, bold=True)

    p_mail = doc.add_paragraph()
    p_mail.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_mail.paragraph_format.first_line_indent = Cm(0)
    p_mail.paragraph_format.space_before = Pt(0)
    p_mail.paragraph_format.space_after = Pt(14)
    p_mail.paragraph_format.line_spacing = 1.15
    set_run_font(
        p_mail.add_run("[ĐIỀN: MSSV — Email @sis.hust.edu.vn]"),
        size_pt=13,
        bold=False,
        highlight=WD_COLOR_INDEX.YELLOW,
    )

    # 6. Major & Specialization/Class
    p_major = doc.add_paragraph()
    p_major.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_major.paragraph_format.first_line_indent = Cm(0)
    p_major.paragraph_format.space_before = Pt(0)
    p_major.paragraph_format.space_after = Pt(3)
    p_major.paragraph_format.line_spacing = 1.15
    set_run_font(p_major.add_run("Ngành Điện tử - Viễn thông"), size_pt=14, bold=True)

    p_spec = doc.add_paragraph()
    p_spec.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_spec.paragraph_format.first_line_indent = Cm(0)
    p_spec.paragraph_format.space_before = Pt(0)
    p_spec.paragraph_format.space_after = Pt(28)
    p_spec.paragraph_format.line_spacing = 1.15
    set_run_font(
        p_spec.add_run("[ĐIỀN: Chuyên ngành / Lớp]"),
        size_pt=14,
        bold=True,
        highlight=WD_COLOR_INDEX.YELLOW,
    )

    # 7. Borderless 3-column info table (GVHD + signature line, Bộ môn, Trường)
    col_widths = [5.1, 5.9, 4.0]
    tbl = doc.add_table(rows=3, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, val="none", sz="0", color="FFFFFF")
    set_fixed_table_widths(tbl, col_widths)
    for r_idx in range(3):
        set_row_cant_split(tbl.rows[r_idx])
        for c_idx in range(3):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_margins(cell, top=55, bottom=55, left=30, right=30)

    # Row 0: Giảng viên hướng dẫn
    p00 = tbl.cell(0, 0).paragraphs[0]
    p00.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p00.paragraph_format.first_line_indent = Cm(0)
    p00.paragraph_format.space_after = Pt(10)
    set_run_font(p00.add_run("Giảng viên hướng dẫn:"), size_pt=13, bold=True)

    p01 = tbl.cell(0, 1).paragraphs[0]
    p01.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p01.paragraph_format.first_line_indent = Cm(0)
    p01.paragraph_format.space_after = Pt(10)
    set_run_font(
        p01.add_run("[ĐIỀN: Học hàm, học vị & Họ tên GVHD]"),
        size_pt=12.5,
        bold=False,
        highlight=WD_COLOR_INDEX.YELLOW,
    )

    c02 = tbl.cell(0, 2)
    set_cell_borders(c02, top=("single", "6", "000000"))
    p02 = c02.paragraphs[0]
    p02.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p02.paragraph_format.first_line_indent = Cm(0)
    p02.paragraph_format.space_before = Pt(2)
    p02.paragraph_format.space_after = Pt(0)
    set_run_font(p02.add_run("Chữ ký của GVHD"), size_pt=10, italic=True)

    # Row 1: Bộ môn
    p10 = tbl.cell(1, 0).paragraphs[0]
    p10.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p10.paragraph_format.first_line_indent = Cm(0)
    p10.paragraph_format.space_after = Pt(4)
    set_run_font(p10.add_run("Bộ môn:"), size_pt=13, bold=True)

    p11 = tbl.cell(1, 1).paragraphs[0]
    p11.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p11.paragraph_format.first_line_indent = Cm(0)
    p11.paragraph_format.space_after = Pt(4)
    set_run_font(
        p11.add_run("[ĐIỀN: Tên Bộ môn]"),
        size_pt=13,
        bold=False,
        highlight=WD_COLOR_INDEX.YELLOW,
    )

    # Row 2: Trường
    p20 = tbl.cell(2, 0).paragraphs[0]
    p20.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p20.paragraph_format.first_line_indent = Cm(0)
    p20.paragraph_format.space_after = Pt(0)
    set_run_font(p20.add_run("Trường:"), size_pt=13, bold=True)

    p21 = tbl.cell(2, 1).paragraphs[0]
    p21.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p21.paragraph_format.first_line_indent = Cm(0)
    p21.paragraph_format.space_after = Pt(0)
    set_run_font(p21.add_run("Điện - Điện tử"), size_pt=13, bold=False)

    # 8. Bottom city & month/year
    p_bot = doc.add_paragraph()
    p_bot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_bot.paragraph_format.first_line_indent = Cm(0)
    p_bot.paragraph_format.space_before = Pt(38)
    p_bot.paragraph_format.space_after = Pt(0)
    p_bot.paragraph_format.line_spacing = 1.15
    set_run_font(p_bot.add_run(f"HÀ NỘI  {COVER_DATE}"), size_pt=13, bold=True)


def _add_task_sheet_page(rb: ReportBuilder) -> None:
    """NHIỆM VỤ ĐỒ ÁN TỐT NGHIỆP (matches SEEE main.pdf page 3, fits 1 A4 page)."""
    doc = rb.doc

    # Top national/university header
    tbl_hdr = doc.add_table(rows=1, cols=2)
    tbl_hdr.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_hdr.autofit = False
    set_table_borders(tbl_hdr, val="none", sz="0", color="FFFFFF")
    set_fixed_table_widths(tbl_hdr, [6.6, 8.4])
    set_row_cant_split(tbl_hdr.rows[0])

    c_l = tbl_hdr.cell(0, 0)
    set_cell_margins(c_l, top=0, bottom=0, left=0, right=40)
    pl = c_l.paragraphs[0]
    pl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pl.paragraph_format.first_line_indent = Cm(0)
    pl.paragraph_format.line_spacing = 1.15
    set_run_font(pl.add_run("BỘ GIÁO DỤC & ĐÀO TẠO"), size_pt=11, bold=False)
    pl2 = c_l.add_paragraph()
    pl2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pl2.paragraph_format.first_line_indent = Cm(0)
    pl2.paragraph_format.line_spacing = 1.15
    set_run_font(pl2.add_run("ĐẠI HỌC BÁCH KHOA HÀ NỘI"), size_pt=11, bold=True)

    c_r = tbl_hdr.cell(0, 1)
    set_cell_margins(c_r, top=0, bottom=0, left=40, right=0)
    pr = c_r.paragraphs[0]
    pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr.paragraph_format.first_line_indent = Cm(0)
    pr.paragraph_format.line_spacing = 1.15
    set_run_font(pr.add_run("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"), size_pt=11, bold=True)
    pr2 = c_r.add_paragraph()
    pr2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr2.paragraph_format.first_line_indent = Cm(0)
    pr2.paragraph_format.line_spacing = 1.15
    set_run_font(pr2.add_run("Độc lập - Tự do - Hạnh phúc"), size_pt=11, bold=True)

    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t.paragraph_format.first_line_indent = Cm(0)
    p_t.paragraph_format.space_before = Pt(8)
    p_t.paragraph_format.space_after = Pt(6)
    p_t.paragraph_format.line_spacing = 1.12
    r1 = p_t.add_run("NHIỆM VỤ")
    set_run_font(r1, size_pt=14, bold=True)
    r1.add_break()
    r2 = p_t.add_run("ĐỒ ÁN TỐT NGHIỆP")
    set_run_font(r2, size_pt=14, bold=True)

    def _kv_line(segments, space_after=3.5):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.15
        for txt, bld, itl, hl in segments:
            set_run_font(p.add_run(txt), size_pt=11.5, bold=bld, italic=itl, highlight=hl)

    _kv_line([
        ("Họ và tên sinh viên: ", False, False, None),
        ("Nguyễn Tuấn Anh", True, False, None),
        ("          MSSV: ", False, False, None),
        ("[ĐIỀN: MSSV]", False, False, WD_COLOR_INDEX.YELLOW),
    ])
    _kv_line([
        ("Trường: ", False, False, None),
        ("Điện - Điện tử", False, False, None),
        ("     Ngành: ", False, False, None),
        ("Điện tử - Viễn thông", False, False, None),
    ])
    _kv_line([
        ("Bộ môn: ", False, False, None),
        ("[ĐIỀN: Tên Bộ môn]", False, False, WD_COLOR_INDEX.YELLOW),
        ("     Lớp / Khóa: ", False, False, None),
        ("[ĐIỀN: Lớp / Khóa]", False, False, WD_COLOR_INDEX.YELLOW),
    ], space_after=6)

    _kv_line([("1. Tên đề tài:", True, True, None)], space_after=2)
    p_dt = doc.add_paragraph()
    p_dt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_dt.paragraph_format.first_line_indent = Cm(0.6)
    p_dt.paragraph_format.space_after = Pt(6)
    p_dt.paragraph_format.line_spacing = 1.15
    set_run_font(p_dt.add_run(THESIS_TITLE), size_pt=11.5, bold=True)

    _kv_line([("2. Nội dung chính của đề tài:", True, True, None)], space_after=2)
    for item in (
        "• Khảo sát kiến trúc nhà thông minh, phân tích yêu cầu chức năng, phi chức năng và phân quyền 3 tầng (Chủ nhà, Thành viên, Khách QR động).",
        "• Thiết kế, hàn lắp và kiểm thử phần cứng Hub DIY v3.1 (NodeMCU ESP8266 v2 Amica, nguồn 5V 2A tại J1), điều khiển 5 cơ cấu chấp hành (SG90 D1 hiệu chuẩn 500–2400 µs, Đèn PK D0 Active-HIGH, Đèn PN D4 Active-LOW, Relay 1 bơm D6, còi 5V S9013 D8), đọc 2 cảm biến (DHT11 D2, LM393/YL-69 A0) cùng 2 LED trạng thái (D3 xanh, D4 STS đỏ trên SD3/GPIO10).",
        "• Xây dựng firmware ESP8266 lưu Wi-Fi LittleFS, bảo vệ an toàn ngoại tuyến (khóa mở cửa chính, giới hạn chạy bơm/còi, trễ 15 s mới kích hoạt soil_auto_offline) và chẩn đoán Serial.",
        "• Phát triển máy chủ FastAPI v3.9.0, SQLite WAL, tích hợp trợ lý giọng nói tiếng Việt Gemini 3.8 Live (Aoede) + whisper_small, xác thực Gmail OTP, giao diện Web 3D (Three.js) và ứng dụng Android v1.4.",
        "• Đo kiểm thực nghiệm tích hợp, đánh giá độ trễ, kiểm thử RBAC/QR/offline/STT và viết báo cáo.",
    ):
        p_it = doc.add_paragraph()
        p_it.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_it.paragraph_format.left_indent = Cm(0.6)
        p_it.paragraph_format.first_line_indent = Cm(-0.3)
        p_it.paragraph_format.space_before = Pt(0)
        p_it.paragraph_format.space_after = Pt(2)
        p_it.paragraph_format.line_spacing = 1.12
        set_run_font(p_it.add_run(item), size_pt=11)

    p_dot = doc.add_paragraph()
    p_dot.paragraph_format.first_line_indent = Cm(0.3)
    p_dot.paragraph_format.space_after = Pt(2)
    p_dot.paragraph_format.line_spacing = 1.0
    set_run_font(p_dot.add_run("." * 92), size_pt=9.5, color=RGBColor(0x64, 0x74, 0x8B))

    _kv_line([("3. Cán bộ hướng dẫn:", True, True, None)], space_after=2)
    tbl_cb = doc.add_table(rows=2, cols=2)
    tbl_cb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_cb.autofit = False
    set_table_borders(tbl_cb, val="none", sz="0", color="FFFFFF")
    set_fixed_table_widths(tbl_cb, [6.5, 8.5])
    for ri in range(2):
        set_row_cant_split(tbl_cb.rows[ri])
        for ci in range(2):
            set_cell_margins(tbl_cb.cell(ri, ci), top=18, bottom=18, left=40, right=40)
    ph0 = tbl_cb.cell(0, 0).paragraphs[0]
    ph0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ph0.paragraph_format.first_line_indent = Cm(0)
    set_run_font(ph0.add_run("Phần"), size_pt=11.5, italic=True)
    ph1 = tbl_cb.cell(0, 1).paragraphs[0]
    ph1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ph1.paragraph_format.first_line_indent = Cm(0)
    set_run_font(ph1.add_run("Họ tên cán bộ"), size_pt=11.5, italic=True)

    pv0 = tbl_cb.cell(1, 0).paragraphs[0]
    pv0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pv0.paragraph_format.first_line_indent = Cm(0)
    set_run_font(pv0.add_run("Toàn bộ đề tài"), size_pt=11.5)
    pv1 = tbl_cb.cell(1, 1).paragraphs[0]
    pv1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pv1.paragraph_format.first_line_indent = Cm(0)
    set_run_font(
        pv1.add_run("[ĐIỀN: Học hàm, học vị & Họ tên GVHD]"),
        size_pt=11.5,
        highlight=WD_COLOR_INDEX.YELLOW,
    )

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(4)
    p_sp.paragraph_format.space_after = Pt(0)
    p_sp.paragraph_format.line_spacing = 1.0

    _kv_line([
        ("4. Thời gian giao đề tài: ", True, True, None),
        ("[ĐIỀN: ngày / tháng / năm]", False, False, WD_COLOR_INDEX.YELLOW),
    ], space_after=4)
    _kv_line([
        ("5. Thời gian hoàn thành đề tài: ", True, True, None),
        ("[ĐIỀN: ngày / tháng / năm]", False, False, WD_COLOR_INDEX.YELLOW),
    ], space_after=5)

    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_date.paragraph_format.first_line_indent = Cm(0)
    p_date.paragraph_format.space_after = Pt(5)
    set_run_font(p_date.add_run("Ngày ...... tháng ...... năm 2027"), size_pt=11.5, italic=True)

    # Signature rows matching main.pdf p. 3
    tbl_sig = doc.add_table(rows=1, cols=2)
    tbl_sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_sig.autofit = False
    set_table_borders(tbl_sig, val="none", sz="0", color="FFFFFF")
    set_fixed_table_widths(tbl_sig, [7.5, 7.5])
    set_row_cant_split(tbl_sig.rows[0])
    for ci, role in enumerate(("LÃNH ĐẠO BỘ MÔN", "CÁN BỘ HƯỚNG DẪN")):
        cell = tbl_sig.cell(0, ci)
        set_cell_margins(cell, top=6, bottom=6, left=20, right=20)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(1)
        set_run_font(p.add_run(role), size_pt=11.5, bold=True)
        ps = cell.add_paragraph()
        ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ps.paragraph_format.first_line_indent = Cm(0)
        ps.paragraph_format.space_after = Pt(22)
        set_run_font(ps.add_run("(Ký và ghi rõ họ tên)"), size_pt=10, italic=True)

    p_sv_sig = doc.add_paragraph()
    p_sv_sig.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sv_sig.paragraph_format.first_line_indent = Cm(0)
    p_sv_sig.paragraph_format.space_before = Pt(2)
    p_sv_sig.paragraph_format.space_after = Pt(1)
    set_run_font(p_sv_sig.add_run("SINH VIÊN THỰC HIỆN"), size_pt=11.5, bold=True)

    p_sv_sub = doc.add_paragraph()
    p_sv_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sv_sub.paragraph_format.first_line_indent = Cm(0)
    p_sv_sub.paragraph_format.space_after = Pt(20)
    set_run_font(p_sv_sub.add_run("(Ký và ghi rõ họ tên)"), size_pt=10, italic=True)

    p_sv_name = doc.add_paragraph()
    p_sv_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sv_name.paragraph_format.first_line_indent = Cm(0)
    p_sv_name.paragraph_format.space_after = Pt(0)
    set_run_font(p_sv_name.add_run("Nguyễn Tuấn Anh"), size_pt=12, bold=True)


def _add_eval_header_and_info(doc, role_subtitle: str, include_reviewer: bool = False) -> None:
    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_hdr.paragraph_format.first_line_indent = Cm(0)
    p_hdr.paragraph_format.space_before = Pt(0)
    p_hdr.paragraph_format.space_after = Pt(1)
    p_hdr.paragraph_format.line_spacing = 1.15
    set_run_font(p_hdr.add_run("ĐẠI HỌC BÁCH KHOA HÀ NỘI"), size_pt=12, bold=True)

    p_sch = doc.add_paragraph()
    p_sch.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sch.paragraph_format.first_line_indent = Cm(0)
    p_sch.paragraph_format.space_before = Pt(0)
    p_sch.paragraph_format.space_after = Pt(8)
    p_sch.paragraph_format.line_spacing = 1.15
    set_run_font(p_sch.add_run("TRƯỜNG ĐIỆN – ĐIỆN TỬ"), size_pt=12, bold=True)

    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t.paragraph_format.first_line_indent = Cm(0)
    p_t.paragraph_format.space_before = Pt(2)
    p_t.paragraph_format.space_after = Pt(2)
    p_t.paragraph_format.line_spacing = 1.15
    set_run_font(p_t.add_run("PHIẾU ĐÁNH GIÁ ĐỒ ÁN TỐT NGHIỆP"), size_pt=14, bold=True)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.first_line_indent = Cm(0)
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(10)
    p_sub.paragraph_format.line_spacing = 1.15
    set_run_font(p_sub.add_run(role_subtitle), size_pt=12, bold=True)

    def _info(segments, sa=3.5):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(sa)
        p.paragraph_format.line_spacing = 1.15
        for txt, bld, hl in segments:
            set_run_font(p.add_run(txt), size_pt=10.5, bold=bld, highlight=hl)

    _info([("Tên đề tài: ", True, None), (THESIS_TITLE, False, None)])
    _info([
        ("Sinh viên thực hiện: ", True, None),
        ("Nguyễn Tuấn Anh", False, None),
        ("          MSSV: ", True, None),
        ("[ĐIỀN: MSSV]", False, WD_COLOR_INDEX.YELLOW),
    ])
    _info([
        ("Cán bộ hướng dẫn: ", True, None),
        ("[ĐIỀN: Học hàm, học vị & Họ tên GVHD]", False, WD_COLOR_INDEX.YELLOW),
    ], sa=3.5 if include_reviewer else 7)
    if include_reviewer:
        _info([
            ("Cán bộ phản biện: ", True, None),
            ("[ĐIỀN: Học hàm, học vị & Họ tên CBPB]", False, WD_COLOR_INDEX.YELLOW),
        ], sa=7)


def _add_rubric_table(
    doc,
    groups: list[tuple[str, str, list[str]]],
    total_label: str,
    final_label: str,
    font_pt: float = 9.5,
) -> None:
    """Build exact SEEE merged-cell rubric table (main.pdf pages 4 & 5)."""
    col_widths = [0.95, 2.95, 9.6, 1.5]
    total_data_rows = sum(len(items) for _, _, items in groups)
    tbl = doc.add_table(rows=1 + total_data_rows + 2, cols=4)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, val="single", sz="4", color="000000")
    set_fixed_table_widths(tbl, col_widths)

    # Header
    hdr = tbl.rows[0]
    set_row_header(hdr)
    set_row_cant_split(hdr)
    for ci, htext in enumerate(("STT", "Tiêu chí\n(Điểm tối đa)", "Hướng dẫn đánh giá tiêu chí", "Điểm\ntiêu\nchí")):
        c = hdr.cells[ci]
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(c, "EEF2F6")
        set_cell_margins(c, top=45, bottom=45, left=50, right=50)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.08
        set_run_font(p.add_run(htext), size_pt=font_pt, bold=True)

    cur_r = 1
    for stt, title_pts, items in groups:
        start_r = cur_r
        for desc in items:
            row = tbl.rows[cur_r]
            set_row_cant_split(row)
            c_desc = row.cells[2]
            c_desc.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(c_desc, top=38, bottom=38, left=60, right=60)
            p = c_desc.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            set_run_font(p.add_run(desc), size_pt=font_pt)
            cur_r += 1
        end_r = cur_r - 1
        if end_r > start_r:
            c_stt = tbl.cell(start_r, 0).merge(tbl.cell(end_r, 0))
            c_tit = tbl.cell(start_r, 1).merge(tbl.cell(end_r, 1))
            c_pts = tbl.cell(start_r, 3).merge(tbl.cell(end_r, 3))
        else:
            c_stt, c_tit, c_pts = tbl.cell(start_r, 0), tbl.cell(start_r, 1), tbl.cell(start_r, 3)

        for cell, txt, bld in ((c_stt, stt, False), (c_tit, title_pts, True), (c_pts, "", False)):
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cell, top=38, bottom=38, left=45, right=45)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            set_run_font(p.add_run(txt), size_pt=font_pt, bold=bld)

    # Summary rows
    for offset, lbl in ((0, total_label), (1, final_label)):
        row = tbl.rows[cur_r + offset]
        set_row_cant_split(row)
        c_lbl = row.cells[0].merge(row.cells[2])
        c_lbl.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c_lbl, top=42, bottom=42, left=60, right=65)
        pl = c_lbl.paragraphs[0]
        pl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        pl.paragraph_format.first_line_indent = Cm(0)
        pl.paragraph_format.space_before = Pt(0)
        pl.paragraph_format.space_after = Pt(0)
        set_run_font(pl.add_run(lbl), size_pt=font_pt, bold=True)

        c_val = row.cells[3]
        c_val.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c_val, top=42, bottom=42, left=45, right=45)
        pv = c_val.paragraphs[0]
        pv.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pv.paragraph_format.first_line_indent = Cm(0)
        pv.paragraph_format.space_before = Pt(0)
        pv.paragraph_format.space_after = Pt(0)
        set_run_font(pv.add_run(""), size_pt=font_pt, bold=True)


def _add_eval_footer(doc, comment_heading: str, num_blank_lines: int, role_title: str, footnote: str) -> None:
    p_ch = doc.add_paragraph()
    p_ch.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_ch.paragraph_format.first_line_indent = Cm(0)
    p_ch.paragraph_format.space_before = Pt(9)
    p_ch.paragraph_format.space_after = Pt(4)
    p_ch.paragraph_format.line_spacing = 1.15
    set_run_font(p_ch.add_run(comment_heading), size_pt=10.5, bold=True)

    for _ in range(num_blank_lines):
        pd = doc.add_paragraph()
        pd.paragraph_format.first_line_indent = Cm(0)
        pd.paragraph_format.space_before = Pt(0)
        pd.paragraph_format.space_after = Pt(5)
        pd.paragraph_format.line_spacing = 1.0
        set_run_font(pd.add_run("." * 102), size_pt=10, color=RGBColor(0x64, 0x74, 0x8B))

    tbl_sig = doc.add_table(rows=1, cols=2)
    tbl_sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_sig.autofit = False
    set_table_borders(tbl_sig, val="none", sz="0", color="FFFFFF")
    set_fixed_table_widths(tbl_sig, [8.5, 6.5])
    set_row_cant_split(tbl_sig.rows[0])
    c = tbl_sig.cell(0, 1)
    set_cell_margins(c, top=22, bottom=14, left=20, right=20)
    p1 = c.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.first_line_indent = Cm(0)
    p1.paragraph_format.space_after = Pt(1)
    set_run_font(p1.add_run(role_title), size_pt=11, bold=True)
    p2 = c.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.first_line_indent = Cm(0)
    p2.paragraph_format.space_after = Pt(32)
    set_run_font(p2.add_run("(Ký và ghi rõ họ tên)"), size_pt=10, italic=True)

    p_fn = doc.add_paragraph()
    p_fn.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_fn.paragraph_format.first_line_indent = Cm(0)
    p_fn.paragraph_format.space_before = Pt(6)
    p_fn.paragraph_format.space_after = Pt(0)
    p_fn.paragraph_format.line_spacing = 1.1
    set_run_font(p_fn.add_run(footnote), size_pt=9.5, italic=True)


def _add_advisor_eval_page(rb: ReportBuilder) -> None:
    """PHIẾU ĐÁNH GIÁ ĐỒ ÁN TỐT NGHIỆP — Cán bộ hướng dẫn (matches SEEE main.pdf page 4)."""
    doc = rb.doc
    _add_eval_header_and_info(doc, "(DÀNH CHO CÁN BỘ HƯỚNG DẪN)", include_reviewer=False)
    groups = [
        (
            "1",
            "Thái độ làm việc\n(2,5 điểm)",
            [
                "Nghiêm túc, tích cực và chủ động trong quá trình làm ĐATN.",
                "Hoàn thành đầy đủ và đúng tiến độ các nội dung được GVHD giao.",
            ],
        ),
        (
            "2",
            "Kỹ năng viết quyển\n(2 điểm)",
            [
                "Trình bày đúng mẫu quy định, bố cục các chương logic và hợp lý: Bảng biểu, hình ảnh rõ ràng, có tiêu đề, được đánh số thứ tự và được giải thích hay đề cập đến trong đồ án; căn lề, dấu cách, mở đầu chương và kết luận chương, danh mục tài liệu tham khảo và trích dẫn đầy đủ.",
                "Kỹ năng diễn đạt, phân tích, giải thích, lập luận: Cấu trúc câu rõ ràng, văn phong khoa học, lập luận logic và có cơ sở, thuật ngữ chuyên ngành phù hợp.",
            ],
        ),
        (
            "3",
            "Nội dung và kết quả\n(5 điểm)",
            [
                "Nêu rõ tính cấp thiết, ý nghĩa khoa học và thực tiễn của đề tài, các vấn đề và phạm vi ứng dụng. Thực hiện đầy đủ quy trình: Đặt vấn đề, mục tiêu, phương pháp giải quyết, kết quả, đánh giá và kết luận.",
                "Nội dung và kết quả được trình bày logic, phân tích và đánh giá thỏa đáng; biện luận kết quả mô phỏng/phần mềm/thực nghiệm và so sánh với giải pháp liên quan.",
                "Chỉ rõ mức độ phù hợp giữa kết quả đạt được với mục tiêu ban đầu, đề xuất hướng mở rộng khả thi. Hàm lượng kỹ thuật, tính hoàn thiện và sáng tạo trong đồ án.",
            ],
        ),
        (
            "4",
            "Thành tích\n(1 điểm)",
            [
                "Bài báo KH/ Giải SV NCKH giải 3 cấp Trường trở lên/ Giải thưởng KH/ Bằng phát minh sáng chế (1,0 điểm).",
                "Báo cáo hội nghị SV NCKH/ Giải KK/ Sản phẩm ứng dụng có tính hoàn thiện cao, khối lượng thực hiện lớn (0,5 điểm).",
            ],
        ),
    ]
    _add_rubric_table(doc, groups, "Điểm tổng các tiêu chí:", "Điểm hướng dẫn:", font_pt=9.3)
    _add_eval_footer(
        doc,
        "Nhận xét của Cán bộ hướng dẫn:",
        num_blank_lines=3,
        role_title="Cán bộ hướng dẫn",
        footnote="Điểm từng tiêu chí cho lẻ đến 0,5. Nếu Điểm tổng các tiêu chí > 10 thì Điểm hướng dẫn làm tròn thành 10.",
    )


def _add_reviewer_eval_page(rb: ReportBuilder) -> None:
    """PHIẾU ĐÁNH GIÁ ĐỒ ÁN TỐT NGHIỆP — Cán bộ phản biện (matches SEEE main.pdf page 5)."""
    doc = rb.doc
    _add_eval_header_and_info(doc, "(DÀNH CHO CÁN BỘ PHẢN BIỆN)", include_reviewer=True)
    groups = [
        (
            "1",
            "Trình bày quyển ĐATN\n(4 điểm)",
            [
                "Đồ án trình bày đúng mẫu quy định, bố cục các chương logic và hợp lý: Bảng biểu, hình ảnh rõ ràng, có tiêu đề, được đánh số thứ tự và được giải thích hay đề cập đến trong đồ án; căn lề, dấu cách, mở đầu chương và kết luận chương, danh mục tài liệu tham khảo và trích dẫn đầy đủ.",
                "Kỹ năng diễn đạt, phân tích, giải thích, lập luận: cấu trúc câu rõ ràng, văn phong khoa học, lập luận logic và có cơ sở, thuật ngữ chuyên ngành phù hợp.",
            ],
        ),
        (
            "2",
            "Nội dung và kết quả\nđạt được (5,5 điểm)",
            [
                "Nêu rõ tính cấp thiết, ý nghĩa khoa học và thực tiễn của đề tài, các vấn đề và phạm vi ứng dụng. Thực hiện đầy đủ quy trình: Đặt vấn đề, mục tiêu, phương pháp giải quyết, kết quả, đánh giá và kết luận.",
                "Nội dung và kết quả được trình bày logic, phân tích và đánh giá thỏa đáng; biện luận kết quả mô phỏng/phần mềm/thực nghiệm và so sánh với giải pháp liên quan.",
                "Chỉ rõ mức độ phù hợp giữa kết quả đạt được với mục tiêu ban đầu, đề xuất hướng mở rộng khả thi. Hàm lượng kỹ thuật, tính hoàn thiện và sáng tạo trong đồ án.",
            ],
        ),
        (
            "3",
            "Điểm thành tích\n(1 điểm)",
            [
                "Có bài báo KH được đăng hoặc chấp nhận đăng/ đạt giải SV NCKH giải 3 cấp Trường trở lên/ giải thưởng KH quốc tế, trong nước từ giải 3 trở lên/ có đăng ký sáng chế (1,0 điểm).",
                "Được báo cáo tại hội đồng cấp Trường hội nghị SV NCKH nhưng chưa đạt từ giải 3 trở lên/ đạt giải khuyến khích các kỳ thi chuyên ngành quốc gia hoặc quốc tế (0,5 điểm).",
            ],
        ),
    ]
    _add_rubric_table(doc, groups, "Điểm tổng các tiêu chí:", "Điểm phản biện:", font_pt=9.3)
    _add_eval_footer(
        doc,
        "Nhận xét và đề xuất câu hỏi bảo vệ:",
        num_blank_lines=3,
        role_title="Cán bộ phản biện",
        footnote="Điểm từng tiêu chí cho lẻ đến 0,5. Điểm phản biện tối đa là 10.",
    )


def _add_signature_block(
    rb: ReportBuilder,
    role_title: str,
    signer_name: str,
    highlight_name: bool = False,
) -> None:
    tbl = rb.doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, val="none", sz="0", color="FFFFFF")
    set_fixed_table_widths(tbl, [7.8, 7.2])
    set_row_cant_split(tbl.rows[0])

    c = tbl.cell(0, 1)
    set_cell_margins(c, top=40, bottom=20, left=20, right=20)
    p1 = c.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.first_line_indent = Cm(0)
    p1.paragraph_format.space_before = Pt(12)
    p1.paragraph_format.space_after = Pt(2)
    set_run_font(p1.add_run("Hà Nội, ngày "), size_pt=12, italic=True)
    set_run_font(p1.add_run("[ĐIỀN: .../../2027]"), size_pt=12, italic=True, highlight=WD_COLOR_INDEX.YELLOW)

    p2 = c.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.first_line_indent = Cm(0)
    p2.paragraph_format.space_after = Pt(2)
    set_run_font(p2.add_run(role_title), size_pt=12.5, bold=True)

    p3 = c.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p3.paragraph_format.first_line_indent = Cm(0)
    p3.paragraph_format.space_after = Pt(42)
    set_run_font(p3.add_run("(Ký và ghi rõ họ tên)"), size_pt=11, italic=True)

    p4 = c.add_paragraph()
    p4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p4.paragraph_format.first_line_indent = Cm(0)
    set_run_font(
        p4.add_run(signer_name),
        size_pt=13,
        bold=True,
        highlight=WD_COLOR_INDEX.YELLOW if highlight_name else None,
    )


def build_front_matter(rb: ReportBuilder, assets_dir: pathlib.Path | None = None) -> None:
    resolved_assets = pathlib.Path(assets_dir) if assets_dir is not None else DEFAULT_ASSETS_DIR
    logo_path = resolved_assets / "logos" / "logo_hust.png"

    # ===== SECTION 1: Unnumbered, NO footer, NO double page border =====
    sec1 = rb.doc.sections[0]
    set_section_page_border(sec1, double=False)
    set_footer_page_number(sec1, align=WD_ALIGN_PARAGRAPH.CENTER, clear=True)

    # 1. Bìa chính
    _add_cover_page(rb, logo_path=logo_path)

    # 2. Bìa phụ (identical to Bìa chính)
    rb.add_page_break()
    _add_cover_page(rb, logo_path=logo_path)

    # 3. NHIỆM VỤ ĐỒ ÁN TỐT NGHIỆP
    rb.add_page_break()
    _add_task_sheet_page(rb)

    # 4. PHIẾU ĐÁNH GIÁ ĐATN (CBHD)
    rb.add_page_break()
    _add_advisor_eval_page(rb)

    # 5. PHIẾU ĐÁNH GIÁ ĐATN (CBPB)
    rb.add_page_break()
    _add_reviewer_eval_page(rb)

    # 6. LỜI CAM ĐOAN
    rb.add_page_break()
    rb.add_front_title("LỜI CAM ĐOAN", space_after=18)
    rb.add_para(
        "Em xin cam đoan báo cáo Đồ án Tốt nghiệp với đề tài “Thiết kế và xây dựng hệ thống nhà thông minh "
        "điều khiển bằng giọng nói AI tích hợp mô hình 3D và ứng dụng di động” là kết quả quá trình tự nghiên "
        "cứu, thiết kế mạch điện tử, hàn lắp nguyên mẫu, lập trình và thực nghiệm của bản thân em dưới sự hướng "
        "dẫn của Giảng viên hướng dẫn."
    )
    rb.add_para(
        "Các sơ đồ nguyên lý, bản vẽ mạch in PCB, mã nguồn máy chủ, firmware vi điều khiển, giao diện Web 3D, "
        "ứng dụng Android v1.4 và toàn bộ số liệu đo kiểm trình bày trong báo cáo đều trung thực, phản ánh đúng "
        "trạng thái hoạt động thực tế của hệ thống. Những tài liệu kỹ thuật, datasheet linh kiện, tiêu chuẩn giao "
        "thức và thư viện mã nguồn mở sử dụng trong đồ án đều được trích dẫn theo chuẩn IEEE ở phần Tài liệu tham khảo."
    )
    rb.add_para(
        "Em xin chịu hoàn toàn trách nhiệm trước Nhà trường và Hội đồng chấm Đồ án Tốt nghiệp về tính trung "
        "thực của các nội dung đã trình bày."
    )
    _add_signature_block(rb, "SINH VIÊN THỰC HIỆN", "Nguyễn Tuấn Anh", highlight_name=False)

    # 7. LỜI CẢM ƠN (concise: 100–150 words, no fabricated advisor name)
    rb.add_page_break()
    rb.add_front_title("LỜI CẢM ƠN", space_after=18)
    rb.add_rich_para([
        ("Lời đầu tiên, em xin cảm ơn ", False, False, None),
        ("[ĐIỀN: Học hàm, học vị & Họ tên GVHD]", True, False, WD_COLOR_INDEX.YELLOW),
        (" đã tận tình hướng dẫn, góp ý kỹ thuật giúp em hoàn thiện đồ án.", False, False, None),
    ])
    rb.add_para(
        "Em trân trọng cảm ơn quý thầy cô Trường Điện - Điện tử, Đại học Bách khoa Hà Nội đã truyền đạt nền tảng "
        "kiến thức về điện tử, vi điều khiển, truyền thông và lập trình trong suốt khóa học."
    )
    rb.add_para(
        "Em cũng cảm ơn gia đình và bạn bè đã động viên, hỗ trợ thử nghiệm thực tế để kịp thời phát hiện, sửa lỗi. "
        "Do thời gian có hạn, báo cáo khó tránh khỏi thiếu sót; em rất mong nhận được ý kiến đóng góp từ Hội đồng."
    )
    rb.add_para("Em xin chân thành cảm ơn!", align=WD_ALIGN_PARAGRAPH.RIGHT, indent_cm=0)

    # 8. TÓM TẮT NỘI DUNG ĐỒ ÁN (<= 300 words, covering all 7 SEEE points)
    rb.add_page_break()
    rb.add_front_title("TÓM TẮT NỘI DUNG ĐỒ ÁN", space_after=14)
    rb.add_para(
        "Đề tài giải quyết bài toán điều khiển nhà thông minh bằng tiếng Việt tự nhiên, bảo đảm an toàn cục bộ "
        "khi mất mạng và dễ dàng mở rộng phân quyền. Phương pháp thực hiện kết hợp thiết kế phần cứng theo quy "
        "trình KiCad, phát triển firmware máy trạng thái hữu hạn và tích hợp máy chủ dịch vụ theo kiến trúc lớp."
    )
    rb.add_para(
        "Nguyên mẫu vật lý sử dụng NodeMCU ESP8266 v2 hàn trên bo mạch PCB Hub DIY v3.1 (nguồn 5V 2A tại J1), "
        "điều khiển 5 thiết bị chấp hành gồm cửa chính servo SG90 (hiệu chuẩn 500–2400 µs), đèn phòng khách D0 "
        "(Active-HIGH), đèn phòng ngủ D4 (Active-LOW), bơm tưới qua Relay 1 (D6) và còi 5V lái qua transistor S9013 "
        "(D8), đọc 2 cảm biến DHT11 (D2) và LM393/YL-69 (A0) cùng 2 LED trạng thái D3, D4 STS (SD3/GPIO10). Phần "
        "mềm gồm máy chủ FastAPI v3.9.0, SQLite chế độ WAL, Gemini 3.8 Live (giọng Aoede), mô hình whisper_small, "
        "giao diện Web 3D (Three.js) và ứng dụng Android v1.4."
    )
    rb.add_para(
        "Kết quả thực nghiệm đáp ứng mục tiêu đề ra: mạch vận hành trực tuyến ổn định, giữ an toàn ngoại tuyến "
        "(khóa mở cửa chính, trễ 15 s mới tự tưới), phân quyền 3 tầng kèm mã QR động TOTP và xác thực OTP qua Gmail "
        "thật. Hệ thống có tính thực tế cao ở quy mô mô hình giáo dục và nhà trọ nhỏ, dễ mở rộng các khe dự phòng "
        "hoặc nâng cấp ESP32-S3, tải cách ly 220V AC. Qua đồ án, em củng cố kỹ năng thiết kế mạch in, lập trình "
        "nhúng, tích hợp AI giọng nói và kiểm thử hệ thống đầu–cuối."
    )
    _add_signature_block(rb, "SINH VIÊN THỰC HIỆN", "Nguyễn Tuấn Anh", highlight_name=False)

    # 9. MỤC LỤC (Unnumbered, real Word TOC field, dot leader at 15.0 cm)
    rb.add_page_break()
    rb.add_front_title("MỤC LỤC", space_after=14)
    rb.add_toc_field(
        'TOC \\o "1-3" \\h \\z \\u',
        "[Mục lục tự động — nhấn Update Field / mở qua LibreOffice UNO để cập nhật]",
    )

    # ===== SECTION 2: Lowercase Roman numerals starting at i, right-aligned footer =====
    sec2 = rb.add_new_section()
    set_section_page_border(sec2, double=False)
    set_section_page_numbering(sec2, fmt="lowerRoman", start=1)
    set_footer_page_number(sec2, align=WD_ALIGN_PARAGRAPH.RIGHT, clear=False)

    # Page i: DANH MỤC KÝ HIỆU VÀ CHỮ VIẾT TẮT (clean 2-column table matching SEEE spec)
    rb.add_front_title("DANH MỤC KÝ HIỆU VÀ CHỮ VIẾT TẮT", space_after=12)
    abbr_rows = [
        ("3NF", "Third Normal Form — Dạng chuẩn thứ ba trong cơ sở dữ liệu quan hệ"),
        ("ADC", "Analog-to-Digital Converter — Bộ chuyển đổi tương tự sang số"),
        ("API", "Application Programming Interface — Giao diện lập trình ứng dụng"),
        ("APK", "Android Package Kit — Gói cài đặt ứng dụng di động Android"),
        ("BJT", "Bipolar Junction Transistor — Transistor lưỡng cực (Q1 S9013 NPN)"),
        ("BOM", "Bill of Materials — Bảng định mức linh kiện vật tư"),
        ("D0 / D4", "Chân LED phòng khách (D0 Active-HIGH) và phòng ngủ (D4 Active-LOW)"),
        ("D4 STS", "LED đỏ chỉ thị mất kết nối máy chủ trên chân SD3/GPIO10 (flash_mode=dio)"),
        ("DHT11", "Cảm biến số đo nhiệt độ và độ ẩm không khí (chân D2/GPIO4)"),
        ("DNP", "Do Not Populate — Vị trí dự phòng trên PCB chưa hàn linh kiện"),
        ("DRC / ERC", "Design / Electrical Rules Check — Kiểm tra quy tắc mạch in và nguyên lý"),
        ("ERD", "Entity-Relationship Diagram — Sơ đồ thực thể liên kết cơ sở dữ liệu"),
        ("FSM", "Finite State Machine — Máy trạng thái hữu hạn xử lý ngoại tuyến"),
        ("GPIO", "General-Purpose Input/Output — Chân vào/ra số của vi điều khiển"),
        ("IoT", "Internet of Things — Internet vạn vật"),
        ("LM393 / YL-69", "Cảm biến độ ẩm đất điện trở kèm mạch so sánh (ngõ ra analog A0)"),
        ("OTA", "Over-The-Air — Cập nhật ứng dụng Android từ xa qua máy chủ"),
        ("OTP", "One-Time Password — Mã xác thực dùng một lần đặt lại mật khẩu qua Gmail"),
        ("PCB", "Printed Circuit Board — Bo mạch in điện tử (Hub DIY v3.1)"),
        ("PWM", "Pulse-Width Modulation — Điều chế độ rộng xung (SG90 500–2400 µs)"),
        ("QR / TOTP", "Mã QR động dùng thuật toán mật khẩu một lần theo thời gian (RFC 6238)"),
        ("RBAC", "Role-Based Access Control — Kiểm soát truy cập theo 3 tầng vai trò"),
        ("REST", "Representational State Transfer — Kiến trúc giao diện dịch vụ Web"),
        ("SSE", "Server-Sent Events — Kênh đẩy sự kiện dự phòng từ máy chủ"),
        ("STT / TTS", "Speech-to-Text (whisper_small) / Text-to-Speech (Aoede 24 kHz)"),
        ("WAL", "Write-Ahead Logging — Chế độ ghi nhật ký trước tăng hiệu năng SQLite"),
        ("WSS", "WebSocket Secure — Kết nối song công bảo mật thời gian thực"),
    ]
    rb.add_table(
        caption=None,
        headers=["Ký hiệu / Viết tắt", "Giải nghĩa"],
        rows=abbr_rows,
        col_widths_cm=[3.2, TEXT_WIDTH_CM - 3.2],
        font_pt=9.5,
        center_cols=(0,),
    )

    # Page ii: DANH MỤC HÌNH VẼ
    rb.add_page_break()
    rb.add_front_title("DANH MỤC HÌNH VẼ", space_after=14)
    rb.add_toc_field(
        'TOC \\h \\z \\c "Hình"',
        "[Danh mục hình vẽ tự động]",
    )

    # Page iii: DANH MỤC BẢNG BIỂU
    rb.add_page_break()
    rb.add_front_title("DANH MỤC BẢNG BIỂU", space_after=14)
    rb.add_toc_field(
        'TOC \\h \\z \\c "Bảng"',
        "[Danh mục bảng biểu tự động]",
    )

    # Page iv: DANH MỤC ĐOẠN MÃ
    rb.add_page_break()
    rb.add_front_title("DANH MỤC ĐOẠN MÃ", space_after=14)
    rb.add_toc_field(
        f'TOC \\h \\z \\c "{LISTING_SEQ_ID}"',
        "[Danh mục đoạn mã tự động]",
    )
