"""OOXML & python-docx formatting helpers for HUST SEEE Graduation Report.

Implements exact specifications from QUY_CHUAN_FORMAT_DATN_SEEE_CHUAN_MAU.md:
- A4 paper (21.0 x 29.7 cm), Left 3.5 cm, Right 2.5 cm, Top 2.0 cm, Bottom 2.0 cm
- Mirror Margins (<w:mirrorMargins/>) enabled for 2-sided printing
- TEXT_WIDTH_CM = 15.0 cm (21.0 - 3.5 - 2.5)
- Times New Roman across ASCII/HAnsi/EastAsia/CS runs (Normal 13 pt, line_spacing 1.2, space_after 6 pt, first_line_indent 1.0 cm)
- Heading 1: 16 pt Bold UPPERCASE Centered (space_before 0 pt, space_after 30 pt, page_break_before True)
- Heading 2: 14 pt Bold Left (space_before 10 pt, space_after 0 pt)
- Heading 3: 13 pt Bold Italic Left (space_before 10 pt, space_after 0 pt)
- Heading 4: 13 pt Italic Left (space_before 10 pt, space_after 0 pt)
- Captions: 12 pt Italic, line height 14 pt, space separator ("Hình x.y Tên hình", "Bảng x.y Tên bảng", "Đoạn mã x.y Tên đoạn mã")
- Code listings: Consolas 10 pt (line_spacing 12 pt), single thin border frame, #F8FAFC background, line numbers
- TOC / LOF / LOT / LOL styles configured with right-aligned dot-leader tab stop at 15.0 cm (8504 dxa)
- Fixed table column grids (<w:tblLayout w:type="fixed"/> + <w:tblGrid> + <w:tcW>) for consistent Word/LibreOffice rendering
- Real Word fields: TOC (1-3), TOC \\c "Hình", TOC \\c "Bảng", TOC \\c "Đoạn_mã", SEQ Hình, SEQ Bảng, SEQ Đoạn_mã, PAGE
"""

from __future__ import annotations

import hashlib
import pathlib
from typing import Iterable, Sequence

from PIL import Image
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor


FONT_NAME = "Times New Roman"
SANS_FONT_NAME = "Arial"
CODE_FONT_NAME = "Consolas"
BODY_PT = 13
CAPTION_PT = 12
TABLE_PT = 10.5
CODE_PT = 10.0
FOOTER_PT = 12
TEXT_WIDTH_CM = 15.0  # 21.0 - 3.5 - 2.5
TEXT_WIDTH_DXA = int(round(TEXT_WIDTH_CM * 1440 / 2.54))  # 8504 dxa
DEFAULT_LINE_SPACING = 1.2

# Verified in LibreOffice UNO & Microsoft Word compatibility test
LISTING_SEQ_ID = "Đoạn_mã"


def cm_to_dxa(val_cm: float) -> int:
    return int(round(val_cm * 1440.0 / 2.54))


def set_run_font(
    run,
    size_pt: float = BODY_PT,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor | None = None,
    highlight: WD_COLOR_INDEX | None = None,
    font_name: str = FONT_NAME,
) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    if highlight is not None:
        run.font.highlight_color = highlight
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(attr), font_name)


def _set_style_fonts(style, font_name: str = FONT_NAME) -> None:
    style.font.name = font_name
    rPr = style.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(attr), font_name)


def _set_right_dot_leader_tab(p_or_style_el, pos_cm: float = TEXT_WIDTH_CM) -> None:
    """Replace any existing tab stops with a single right-aligned dot-leader tab stop."""
    pos_dxa = cm_to_dxa(pos_cm)
    pPr = p_or_style_el.get_or_add_pPr()
    existing = pPr.find(qn("w:tabs"))
    if existing is not None:
        pPr.remove(existing)
    tabs = parse_xml(
        f'<w:tabs {nsdecls("w")}>'
        f'  <w:tab w:val="right" w:leader="dot" w:pos="{pos_dxa}"/>'
        f'</w:tabs>'
    )
    pPr.append(tabs)


def set_paragraph_bottom_border(paragraph, sz: str = "8", color: str = "000000", space: str = "2") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    existing = pPr.find(qn("w:pBdr"))
    if existing is not None:
        pPr.remove(existing)
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="{space}" w:color="{color}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def configure_section_a4(section) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.5)
    section.right_margin = Cm(2.5)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.header_distance = Cm(1.2)
    section.footer_distance = Cm(1.2)
    section.gutter = Cm(0)


def set_section_page_border(section, double: bool = True, color: str = "000000") -> None:
    sectPr = section._sectPr
    existing = sectPr.find(qn("w:pgBorders"))
    if existing is not None:
        sectPr.remove(existing)
    if not double:
        return
    pgBorders = parse_xml(
        f'<w:pgBorders {nsdecls("w")} w:offsetFrom="page">'
        f'  <w:top w:val="double" w:sz="12" w:space="24" w:color="{color}"/>'
        f'  <w:left w:val="double" w:sz="12" w:space="24" w:color="{color}"/>'
        f'  <w:bottom w:val="double" w:sz="12" w:space="24" w:color="{color}"/>'
        f'  <w:right w:val="double" w:sz="12" w:space="24" w:color="{color}"/>'
        f'</w:pgBorders>'
    )
    sectPr.append(pgBorders)


def set_section_page_numbering(section, fmt: str = "decimal", start: int | None = 1) -> None:
    """fmt: 'lowerRoman' or 'decimal'."""
    sectPr = section._sectPr
    existing = sectPr.find(qn("w:pgNumType"))
    if existing is not None:
        sectPr.remove(existing)
    pgNum = OxmlElement("w:pgNumType")
    pgNum.set(qn("w:fmt"), fmt)
    if start is not None:
        pgNum.set(qn("w:start"), str(start))
    sectPr.append(pgNum)


def enable_update_fields_on_open(doc: Document) -> None:
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        settings.append(el)


def enable_mirror_margins(doc: Document) -> None:
    settings = doc.settings.element
    if settings.find(qn("w:mirrorMargins")) is None:
        settings.append(OxmlElement("w:mirrorMargins"))


def add_field(
    paragraph,
    instruction: str,
    display_text: str = "",
    size_pt: float = BODY_PT,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor | None = None,
) -> None:
    r_begin = paragraph.add_run()
    set_run_font(r_begin, size_pt=size_pt, bold=bold, italic=italic, color=color)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    fld_begin.set(qn("w:dirty"), "true")
    r_begin._r.append(fld_begin)

    r_instr = paragraph.add_run()
    set_run_font(r_instr, size_pt=size_pt, bold=bold, italic=italic, color=color)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    r_instr._r.append(instr)

    r_sep = paragraph.add_run()
    set_run_font(r_sep, size_pt=size_pt, bold=bold, italic=italic, color=color)
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld_sep)

    r_val = paragraph.add_run(display_text)
    set_run_font(r_val, size_pt=size_pt, bold=bold, italic=italic, color=color)

    r_end = paragraph.add_run()
    set_run_font(r_end, size_pt=size_pt, bold=bold, italic=italic, color=color)
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld_end)


def set_footer_page_number(section, align=WD_ALIGN_PARAGRAPH.RIGHT, clear: bool = False) -> None:
    section.footer.is_linked_to_previous = False
    section.header.is_linked_to_previous = False
    for p in list(section.header.paragraphs):
        p.text = ""
    footer = section.footer
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.text = ""
    p.alignment = align
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    if not clear:
        add_field(p, "PAGE", display_text="", size_pt=FOOTER_PT, bold=False, italic=False)


def _ensure_paragraph_style(doc: Document, name: str):
    """Get existing paragraph style by name, or create it cleanly."""
    from docx.enum.style import WD_STYLE_TYPE

    try:
        return doc.styles[name]
    except KeyError:
        return doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)


def _configure_toc_styles(doc: Document) -> None:
    """Configure TOC 1-3 and Table of Figures styles with right dot-leader tab at 15.0 cm."""
    toc_specs = [
        ("TOC 1", 11.5, True, False, 0.0, 2.0, 1.0),
        ("TOC 2", 11.0, False, False, 0.55, 0.0, 0.5),
        ("TOC 3", 10.5, False, True, 1.1, 0.0, 0.5),
        ("Table of Figures", 11.0, False, False, 0.0, 0.0, 1.0),
        ("table of figures", 11.0, False, False, 0.0, 0.0, 1.0),
    ]
    for name, sz, bld, itl, left_cm, sb, sa in toc_specs:
        try:
            st = doc.styles[name]
        except KeyError:
            if name == "table of figures":
                continue
            st = _ensure_paragraph_style(doc, name)
        _set_style_fonts(st, FONT_NAME)
        st.font.size = Pt(sz)
        st.font.bold = bld
        st.font.italic = itl
        st.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        pf = st.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.left_indent = Cm(left_cm)
        pf.right_indent = Cm(0.0)
        pf.first_line_indent = Cm(0.0)
        pf.space_before = Pt(sb)
        pf.space_after = Pt(sa)
        pf.line_spacing = 1.06
        _set_right_dot_leader_tab(st.element, TEXT_WIDTH_CM)


def configure_document_styles(doc: Document, line_spacing: float = DEFAULT_LINE_SPACING) -> None:
    enable_update_fields_on_open(doc)
    enable_mirror_margins(doc)

    normal = doc.styles["Normal"]
    _set_style_fonts(normal, FONT_NAME)
    normal.font.size = Pt(BODY_PT)
    normal.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    pf = normal.paragraph_format
    pf.line_spacing = line_spacing
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.first_line_indent = Cm(1.0)

    heading_specs = [
        ("Heading 1", 16, True, False, WD_ALIGN_PARAGRAPH.CENTER, 0.0, 0, 30, True),
        ("Heading 2", 14, True, False, WD_ALIGN_PARAGRAPH.LEFT, 0.0, 10, 0, False),
        ("Heading 3", 13, True, True, WD_ALIGN_PARAGRAPH.LEFT, 0.0, 10, 0, False),
        ("Heading 4", 13, False, True, WD_ALIGN_PARAGRAPH.LEFT, 0.0, 10, 0, False),
    ]
    for name, sz, bld, itl, aln, left_cm, sb, sa, pb in heading_specs:
        st = doc.styles[name]
        _set_style_fonts(st, FONT_NAME)
        st.font.size = Pt(sz)
        st.font.bold = bld
        st.font.italic = itl
        st.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        hpf = st.paragraph_format
        hpf.alignment = aln
        hpf.left_indent = Cm(left_cm)
        hpf.right_indent = Cm(0.0)
        hpf.first_line_indent = Cm(0.0)
        hpf.line_spacing = line_spacing
        hpf.space_before = Pt(sb)
        hpf.space_after = Pt(sa)
        hpf.keep_with_next = True
        hpf.page_break_before = pb

    _configure_toc_styles(doc)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:shd"))
    if existing is not None:
        tcPr.remove(existing)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=65, bottom=65, left=90, right=90) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:tcMar"))
    if existing is not None:
        tcPr.remove(existing)
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def set_cell_borders(
    cell,
    top: tuple[str, str, str] | None = None,
    bottom: tuple[str, str, str] | None = None,
    left: tuple[str, str, str] | None = None,
    right: tuple[str, str, str] | None = None,
) -> None:
    """Each side is (val, sz, color), e.g. ('single', '8', '000000')."""
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:tcBorders"))
    if existing is not None:
        tcPr.remove(existing)
    parts = []
    for side, spec in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        if spec is None:
            parts.append(f'<w:{side} w:val="none" w:sz="0" w:space="0" w:color="auto"/>')
        else:
            val, sz, color = spec
            parts.append(f'<w:{side} w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>')
    tcBorders = parse_xml(f'<w:tcBorders {nsdecls("w")}>{"".join(parts)}</w:tcBorders>')
    tcPr.append(tcBorders)


def set_table_borders(table, val: str = "single", sz: str = "4", color: str = "334155") -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_fixed_table_widths(table, col_widths_cm: Sequence[float]) -> None:
    """Enforce exact column widths in both Microsoft Word and LibreOffice Writer."""
    total_dxa = sum(cm_to_dxa(w) for w in col_widths_cm)
    tbl = table._tbl
    tblPr = tbl.tblPr

    old_w = tblPr.find(qn("w:tblW"))
    if old_w is not None:
        tblPr.remove(old_w)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>'))

    old_layout = tblPr.find(qn("w:tblLayout"))
    if old_layout is not None:
        tblPr.remove(old_layout)
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))

    old_grid = tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        tbl.remove(old_grid)
    grid_cols = "".join(f'<w:gridCol w:w="{cm_to_dxa(w)}"/>' for w in col_widths_cm)
    new_grid = parse_xml(f'<w:tblGrid {nsdecls("w")}>{grid_cols}</w:tblGrid>')
    tblPr.addnext(new_grid)

    for row in table.rows:
        for ci, w in enumerate(col_widths_cm):
            if ci >= len(row.cells):
                break
            cell = row.cells[ci]
            dxa = cm_to_dxa(w)
            tcPr = cell._tc.get_or_add_tcPr()
            old_tcW = tcPr.find(qn("w:tcW"))
            if old_tcW is not None:
                tcPr.remove(old_tcW)
            tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{dxa}" w:type="dxa"/>'))


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


def optimize_image_for_docx(
    src_path: pathlib.Path,
    optimize_dir: pathlib.Path | None,
    kind: str = "figure",
) -> tuple[pathlib.Path, int, int, int]:
    """Compress & resize raster images deterministically so final .docx stays well under 10 MB.

    Returns (path_to_embed, width_px, height_px, file_size_bytes).
    """
    with Image.open(src_path) as im_orig:
        w0, h0 = im_orig.size
        if optimize_dir is None:
            return src_path, w0, h0, src_path.stat().st_size

        optimize_dir.mkdir(parents=True, exist_ok=True)
        h_key = hashlib.sha1(
            f"{src_path.resolve()}:{src_path.stat().st_mtime_ns}:{kind}".encode("utf-8")
        ).hexdigest()[:10]

        use_jpeg = kind in ("photo", "3d_model", "web_ui", "app_ui", "pcb_3d", "hardware_photo")
        if kind == "logo":
            max_w = 600
            use_jpeg = False
        elif kind in ("diagram", "schematic", "pcb_2d"):
            max_w = 2200
            use_jpeg = False
        elif kind == "app_ui":
            max_w = 1080
            use_jpeg = True
        else:
            max_w = 1600

        ext = ".jpg" if use_jpeg else ".png"
        out_path = optimize_dir / f"{src_path.stem}_{h_key}{ext}"

        if out_path.exists():
            with Image.open(out_path) as im_cached:
                wc, hc = im_cached.size
            return out_path, wc, hc, out_path.stat().st_size

        im = im_orig.copy()
        if w0 > max_w:
            new_h = max(1, int(round(h0 * (max_w / float(w0)))))
            im = im.resize((max_w, new_h), Image.Resampling.LANCZOS)

        if use_jpeg:
            if im.mode in ("RGBA", "LA", "P"):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                im_rgb = bg
            else:
                im_rgb = im.convert("RGB")
            im_rgb.save(str(out_path), format="JPEG", quality=86, optimize=True, progressive=True)
            w_out, h_out = im_rgb.size
        else:
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA" if "transparency" in im.info else "RGB")
            im.save(str(out_path), format="PNG", optimize=True, compress_level=9)
            w_out, h_out = im.size

        if out_path.stat().st_size >= src_path.stat().st_size and w0 <= max_w:
            out_path.unlink(missing_ok=True)
            return src_path, w0, h0, src_path.stat().st_size

        return out_path, w_out, h_out, out_path.stat().st_size


class ReportBuilder:
    """Stateful HUST SEEE graduation report writer with chapter/figure/table/listing counters."""

    def __init__(self, line_spacing: float = DEFAULT_LINE_SPACING, optimize_dir: pathlib.Path | None = None):
        self.doc = Document()
        self.line_spacing = line_spacing
        self.optimize_dir = optimize_dir
        configure_document_styles(self.doc, line_spacing=line_spacing)
        configure_section_a4(self.doc.sections[0])
        self.current_chapter = 0
        self.fig_in_chapter = 0
        self.tbl_in_chapter = 0
        self.listing_in_chapter = 0
        self.total_figures = 0
        self.total_tables = 0
        self.total_listings = 0
        self.figure_registry: list[str] = []
        self.table_registry: list[str] = []
        self.listing_registry: list[str] = []
        self.embedded_images: list[dict[str, object]] = []

    def add_new_section(self, start_type=WD_SECTION.NEW_PAGE):
        sec = self.doc.add_section(start_type)
        configure_section_a4(sec)
        return sec

    def add_page_break(self) -> None:
        self.doc.add_page_break()

    def add_front_title(self, title: str, space_after: float = 16, size_pt: float = 16) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = self.line_spacing
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        set_run_font(r, size_pt=size_pt, bold=True)

    def add_chapter(self, num: int, title: str, first_chapter: bool = False) -> None:
        self.current_chapter = num
        self.fig_in_chapter = 0
        self.tbl_in_chapter = 0
        self.listing_in_chapter = 0
        p = self.doc.add_paragraph(style="Heading 1")
        p.paragraph_format.page_break_before = not first_chapter
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(30)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        r = p.add_run(f"CHƯƠNG {num}. {title.upper()}")
        set_run_font(r, size_pt=16, bold=True)

    def add_unnumbered_h1(self, title: str, page_break: bool = True) -> None:
        """Unnumbered Heading 1 (KẾT LUẬN, TÀI LIỆU THAM KHẢO, PHỤ LỤC) included in TOC."""
        p = self.doc.add_paragraph(style="Heading 1")
        p.paragraph_format.page_break_before = page_break
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(30)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title.upper())
        set_run_font(r, size_pt=16, bold=True)

    def add_unnumbered_chapter(self, title: str) -> None:
        """Backwards-compatible alias for add_unnumbered_h1."""
        self.add_unnumbered_h1(title, page_break=True)

    def add_h2(self, text: str) -> None:
        p = self.doc.add_paragraph(style="Heading 2")
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        set_run_font(r, size_pt=14, bold=True)

    def add_h3(self, text: str) -> None:
        p = self.doc.add_paragraph(style="Heading 3")
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        set_run_font(r, size_pt=13, bold=True, italic=True)

    def add_h4(self, text: str) -> None:
        p = self.doc.add_paragraph(style="Heading 4")
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        set_run_font(r, size_pt=13, bold=False, italic=True)

    def add_para(
        self,
        text: str,
        bold: bool = False,
        italic: bool = False,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        indent_cm: float = 1.0,
        space_after: float = 6,
    ):
        p = self.doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Cm(indent_cm)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = self.line_spacing
        r = p.add_run(text)
        set_run_font(r, size_pt=BODY_PT, bold=bold, italic=italic)
        return p

    def add_body(
        self,
        text: str,
        bold: bool = False,
        italic: bool = False,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        indent_cm: float = 1.0,
        space_after: float = 6,
    ):
        """Alias for add_para matching SEEE Normal body defaults."""
        return self.add_para(
            text=text,
            bold=bold,
            italic=italic,
            align=align,
            indent_cm=indent_cm,
            space_after=space_after,
        )

    def add_rich_para(
        self,
        segments: Sequence[tuple[str, bool, bool, WD_COLOR_INDEX | None]],
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        indent_cm: float = 1.0,
        space_after: float = 6,
    ):
        p = self.doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Cm(indent_cm)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = self.line_spacing
        for txt, bld, itl, hl in segments:
            r = p.add_run(txt)
            set_run_font(r, size_pt=BODY_PT, bold=bld, italic=itl, highlight=hl)
        return p

    def add_bullet(self, lead_bold: str, body: str, level: int = 1) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if level == 1:
            marker, left_cm = "•  ", 1.25
        elif level == 2:
            marker, left_cm = "◦  ", 1.9
        else:
            marker, left_cm = "∗  ", 2.5
        p.paragraph_format.left_indent = Cm(left_cm)
        p.paragraph_format.first_line_indent = Cm(-0.42)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = self.line_spacing
        r0 = p.add_run(marker)
        set_run_font(r0, size_pt=BODY_PT)
        if lead_bold:
            r1 = p.add_run(lead_bold)
            set_run_font(r1, size_pt=BODY_PT, bold=True)
        r2 = p.add_run(body)
        set_run_font(r2, size_pt=BODY_PT)

    def add_toc_field(self, field_code: str, placeholder_note: str) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(0)
        p.paragraph_format.right_indent = Cm(0)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.tab_stops.add_tab_stop(
            Cm(TEXT_WIDTH_CM),
            alignment=WD_TAB_ALIGNMENT.RIGHT,
            leader=WD_TAB_LEADER.DOTS,
        )
        add_field(
            p,
            field_code,
            display_text=placeholder_note,
            size_pt=12,
            italic=True,
            color=RGBColor(0x47, 0x55, 0x69),
        )

    def add_cover_logo(
        self,
        image_path: pathlib.Path,
        max_height_cm: float = 3.94,
        max_width_cm: float = 2.43,
        label: str = "Logo ĐHBK Hà Nội (HUST)",
    ) -> None:
        embed_path, w_px, h_px, sz = optimize_image_for_docx(image_path, self.optimize_dir, kind="logo")
        aspect = w_px / max(h_px, 1)
        h_cm = max_height_cm
        w_cm = h_cm * aspect
        if w_cm > max_width_cm:
            w_cm = max_width_cm
            h_cm = w_cm / max(aspect, 0.1)

        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run()
        run.add_picture(str(embed_path), width=Cm(w_cm))
        self.embedded_images.append(
            {
                "source_file": image_path.name,
                "embedded_file": embed_path.name,
                "kind": "university_logo",
                "caption": label,
                "chapter": 0,
                "width_px": w_px,
                "height_px": h_px,
                "size_bytes": sz,
            }
        )

    def add_dashed_box(
        self,
        label: str,
        sublabel: str = "",
        height_cm: float = 4.6,
        width_cm: float = TEXT_WIDTH_CM,
    ) -> None:
        width_cm = min(width_cm, TEXT_WIDTH_CM)
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl, val="dashed", sz="10", color="64748B")
        set_fixed_table_widths(tbl, [width_cm])
        cell = tbl.cell(0, 0)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "F8FAFC")
        set_cell_margins(cell, top=140, bottom=140, left=180, right=180)
        trPr = tbl.rows[0]._tr.get_or_add_trPr()
        trHeight = parse_xml(f'<w:trHeight {nsdecls("w")} w:val="{int(height_cm * 567)}" w:hRule="atLeast"/>')
        trPr.append(trHeight)
        set_row_cant_split(tbl.rows[0])

        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        r = p.add_run(label)
        set_run_font(r, size_pt=11.5, bold=True, color=RGBColor(0x33, 0x41, 0x55))
        if sublabel:
            p2 = cell.add_paragraph()
            p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p2.paragraph_format.first_line_indent = Cm(0)
            p2.paragraph_format.space_before = Pt(2)
            p2.paragraph_format.space_after = Pt(2)
            p2.paragraph_format.line_spacing = 1.15
            p2.paragraph_format.keep_with_next = True
            r2 = p2.add_run(sublabel)
            set_run_font(r2, size_pt=10.5, italic=True, color=RGBColor(0x64, 0x74, 0x8B))

    def _add_seq_caption(
        self,
        kind: str,
        caption_text: str,
        keep_with_next: bool = False,
        num_override: str | None = None,
    ) -> str:
        """kind: 'Hình', 'Bảng', or 'Đoạn mã' — SEEE 12 pt Italic, space separator (no colon)."""
        ch = self.current_chapter
        clean_text = caption_text.lstrip(": ").strip()
        if num_override is not None:
            label_full = f"{kind} {num_override} {clean_text}"
            if kind == "Hình":
                self.figure_registry.append(label_full)
                sb, sa = 4, 8
            elif kind == "Bảng":
                self.table_registry.append(label_full)
                sb, sa = 8, 3
            else:
                self.listing_registry.append(label_full)
                sb, sa = 8, 3

            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(sb)
            p.paragraph_format.space_after = Pt(sa)
            p.paragraph_format.line_spacing = Pt(14)
            p.paragraph_format.keep_with_next = keep_with_next
            r_pre = p.add_run(f"{kind} {num_override}")
            set_run_font(r_pre, size_pt=CAPTION_PT, bold=True, italic=True)
            r_post = p.add_run(f" {clean_text}")
            set_run_font(r_post, size_pt=CAPTION_PT, bold=False, italic=True)
            return label_full

        if kind == "Hình":
            self.fig_in_chapter += 1
            self.total_figures += 1
            idx = self.fig_in_chapter
            seq_cmd = 'SEQ Hình \\* ARABIC \\r 1' if idx == 1 else 'SEQ Hình \\* ARABIC'
            label_full = f"Hình {ch}.{idx} {clean_text}"
            self.figure_registry.append(label_full)
            sb, sa = 4, 8
        elif kind == "Bảng":
            self.tbl_in_chapter += 1
            self.total_tables += 1
            idx = self.tbl_in_chapter
            seq_cmd = 'SEQ Bảng \\* ARABIC \\r 1' if idx == 1 else 'SEQ Bảng \\* ARABIC'
            label_full = f"Bảng {ch}.{idx} {clean_text}"
            self.table_registry.append(label_full)
            sb, sa = 8, 3
        else:
            self.listing_in_chapter += 1
            self.total_listings += 1
            idx = self.listing_in_chapter
            seq_cmd = f'SEQ {LISTING_SEQ_ID} \\* ARABIC \\r 1' if idx == 1 else f'SEQ {LISTING_SEQ_ID} \\* ARABIC'
            label_full = f"Đoạn mã {ch}.{idx} {clean_text}"
            self.listing_registry.append(label_full)
            sb, sa = 8, 3

        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(sb)
        p.paragraph_format.space_after = Pt(sa)
        p.paragraph_format.line_spacing = Pt(14)
        p.paragraph_format.keep_with_next = keep_with_next

        r_pre = p.add_run(f"{kind} {ch}.")
        set_run_font(r_pre, size_pt=CAPTION_PT, bold=True, italic=True)
        add_field(p, seq_cmd, display_text=str(idx), size_pt=CAPTION_PT, bold=True, italic=True)
        r_post = p.add_run(f" {clean_text}")
        set_run_font(r_post, size_pt=CAPTION_PT, bold=False, italic=True)
        return label_full

    def add_figure(
        self,
        image_path: pathlib.Path | None,
        caption: str,
        max_width_cm: float = TEXT_WIDTH_CM,
        max_height_cm: float = 9.5,
        placeholder_label: str = "",
        placeholder_sublabel: str = "",
        kind: str = "diagram",
    ) -> str:
        max_width_cm = min(max_width_cm, TEXT_WIDTH_CM)
        if image_path is not None and image_path.exists():
            embed_path, w_px, h_px, sz = optimize_image_for_docx(image_path, self.optimize_dir, kind=kind)
            aspect = h_px / max(w_px, 1)
            w_cm = max_width_cm
            h_cm = w_cm * aspect
            if h_cm > max_height_cm:
                h_cm = max_height_cm
                w_cm = h_cm / max(aspect, 0.05)
            p_img = self.doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.first_line_indent = Cm(0)
            p_img.paragraph_format.space_before = Pt(6)
            p_img.paragraph_format.space_after = Pt(2)
            p_img.paragraph_format.keep_with_next = True
            run = p_img.add_run()
            run.add_picture(str(embed_path), width=Cm(w_cm))
            cap_full = self._add_seq_caption("Hình", caption, keep_with_next=False)
            self.embedded_images.append(
                {
                    "source_file": image_path.name,
                    "embedded_file": embed_path.name,
                    "kind": kind,
                    "caption": cap_full,
                    "chapter": self.current_chapter,
                    "width_px": w_px,
                    "height_px": h_px,
                    "size_bytes": sz,
                }
            )
            return cap_full
        else:
            lbl = placeholder_label or f"[ẢNH THỰC TẾ — {caption}]"
            self.add_dashed_box(lbl, placeholder_sublabel, height_cm=4.5, width_cm=max_width_cm)
            return self._add_seq_caption("Hình", caption, keep_with_next=False)

    def add_image_row(
        self,
        items: Sequence[tuple[pathlib.Path | None, str] | tuple[pathlib.Path | None, str, str]],
        caption: str,
        max_height_cm: float = 9.5,
        kind: str = "app_ui",
        fig_num_override: str | None = None,
    ) -> str:
        """Render 2–4 images side-by-side in a borderless row (e.g. 3 Android APK screenshots ~4.7 cm each)."""
        n = max(1, len(items))
        gap_cm = 0.25 if n >= 3 else 0.35
        total_gaps = gap_cm * (n - 1)
        col_w = (TEXT_WIDTH_CM - total_gaps) / n
        img_w_max = col_w - 0.16

        # Interleave spacer columns only when n > 1 so images stay evenly separated
        col_widths: list[float] = []
        for idx in range(n):
            col_widths.append(col_w)
            if idx < n - 1:
                col_widths.append(gap_cm)

        tbl = self.doc.add_table(rows=1, cols=len(col_widths))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl, val="none", sz="0", color="FFFFFF")
        set_fixed_table_widths(tbl, col_widths)
        row = tbl.rows[0]
        set_row_cant_split(row)

        for idx, item in enumerate(items):
            cell = row.cells[idx * 2]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_margins(cell, top=30, bottom=30, left=20, right=20)
            path = item[0]
            subcap = item[1]
            placeholder = item[2] if len(item) >= 3 else f"[ẢNH: {subcap}]"

            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.keep_with_next = True

            if path is not None and pathlib.Path(path).exists():
                p_obj = pathlib.Path(path)
                embed_path, w_px, h_px, sz = optimize_image_for_docx(p_obj, self.optimize_dir, kind=kind)
                aspect = h_px / max(w_px, 1)
                w_cm = img_w_max
                h_cm = w_cm * aspect
                if h_cm > max_height_cm:
                    h_cm = max_height_cm
                    w_cm = h_cm / max(aspect, 0.05)
                run = p.add_run()
                run.add_picture(str(embed_path), width=Cm(w_cm))
                self.embedded_images.append(
                    {
                        "source_file": p_obj.name,
                        "embedded_file": embed_path.name,
                        "kind": kind,
                        "caption": f"{caption} — {subcap}",
                        "chapter": self.current_chapter,
                        "width_px": w_px,
                        "height_px": h_px,
                        "size_bytes": sz,
                    }
                )
            else:
                set_cell_shading(cell, "F8FAFC")
                set_cell_borders(
                    cell,
                    top=("dashed", "6", "94A3B8"),
                    bottom=("dashed", "6", "94A3B8"),
                    left=("dashed", "6", "94A3B8"),
                    right=("dashed", "6", "94A3B8"),
                )
                r_ph = p.add_run(placeholder)
                set_run_font(r_ph, size_pt=9.5, italic=True, color=RGBColor(0x64, 0x74, 0x8B))

            p_sub = cell.add_paragraph()
            p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_sub.paragraph_format.first_line_indent = Cm(0)
            p_sub.paragraph_format.space_before = Pt(3)
            p_sub.paragraph_format.space_after = Pt(2)
            p_sub.paragraph_format.line_spacing = 1.08
            p_sub.paragraph_format.keep_with_next = True
            r_sub = p_sub.add_run(subcap)
            set_run_font(r_sub, size_pt=10.0, italic=True, color=RGBColor(0x33, 0x41, 0x55))

            if idx < n - 1:
                spacer = row.cells[idx * 2 + 1]
                set_cell_margins(spacer, top=0, bottom=0, left=0, right=0)

        return self._add_seq_caption("Hình", caption, keep_with_next=False, num_override=fig_num_override)

    def add_code_listing(
        self,
        caption: str,
        code_lines: Sequence[str],
        source_ref: str = "",
        start_line: int = 1,
        font_pt: float = CODE_PT,
    ) -> str:
        """Render a text code listing: Consolas 10 pt (12 pt line height), single thin border, #F8FAFC shade."""
        full_caption = f"{caption} ({source_ref})" if source_ref and source_ref not in caption else caption
        cap_full = self._add_seq_caption("Đoạn mã", full_caption, keep_with_next=True)

        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl, val="single", sz="6", color="CBD5E1")
        set_fixed_table_widths(tbl, [TEXT_WIDTH_CM])
        cell = tbl.cell(0, 0)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        set_cell_shading(cell, "F8FAFC")
        set_cell_margins(cell, top=65, bottom=65, left=105, right=95)
        if len(code_lines) <= 32:
            set_row_cant_split(tbl.rows[0])

        max_ln = start_line + max(len(code_lines) - 1, 0)
        num_w = max(2, len(str(max_ln)))

        for idx, raw_line in enumerate(code_lines):
            p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.left_indent = Cm(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = Pt(12)

            ln_no = start_line + idx
            r_num = p.add_run(f"{ln_no:>{num_w}d} | ")
            set_run_font(r_num, size_pt=font_pt, bold=False, color=RGBColor(0x64, 0x74, 0x8B), font_name=CODE_FONT_NAME)

            clean_line = raw_line.rstrip("\r\n").replace("\t", "  ")
            r_code = p.add_run(clean_line)
            set_run_font(r_code, size_pt=font_pt, bold=False, color=RGBColor(0x0F, 0x17, 0x2A), font_name=CODE_FONT_NAME)

        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(4)
        sp.paragraph_format.line_spacing = 1.0
        return cap_full

    def add_logo_showcase_figure(
        self,
        items: Sequence[tuple[str, pathlib.Path]],
        caption: str,
        cols: int = 4,
        logo_max_h_cm: float = 1.4,
    ) -> str:
        """Render a compact border-subtle logo grid for core thesis technologies only."""
        n = len(items)
        cols = min(cols, max(n, 1))
        rows = (n + cols - 1) // cols
        col_w = TEXT_WIDTH_CM / cols
        tbl = self.doc.add_table(rows=rows, cols=cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl, val="single", sz="4", color="E2E8F0")
        set_fixed_table_widths(tbl, [col_w] * cols)
        for r_idx in range(rows):
            set_row_cant_split(tbl.rows[r_idx])
            for c_idx in range(cols):
                idx = r_idx * cols + c_idx
                cell = tbl.cell(r_idx, c_idx)
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                set_cell_margins(cell, top=75, bottom=60, left=65, right=65)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.08
                if idx < n:
                    label, path = items[idx]
                    if path.exists():
                        embed_path, w_px, h_px, sz = optimize_image_for_docx(path, self.optimize_dir, kind="logo")
                        aspect = w_px / max(h_px, 1)
                        h_cm = logo_max_h_cm
                        w_cm = h_cm * aspect
                        max_cell_w = col_w - 0.65
                        if w_cm > max_cell_w:
                            w_cm = max_cell_w
                            h_cm = w_cm / max(aspect, 0.1)
                        run = p.add_run()
                        run.add_picture(str(embed_path), width=Cm(w_cm))
                        self.embedded_images.append(
                            {
                                "source_file": path.name,
                                "embedded_file": embed_path.name,
                                "kind": "tech_logo",
                                "caption": f"{caption} ({label})",
                                "chapter": self.current_chapter,
                                "width_px": w_px,
                                "height_px": h_px,
                                "size_bytes": sz,
                            }
                        )
                    p_lbl = cell.add_paragraph()
                    p_lbl.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p_lbl.paragraph_format.first_line_indent = Cm(0)
                    p_lbl.paragraph_format.space_before = Pt(2)
                    p_lbl.paragraph_format.space_after = Pt(0)
                    p_lbl.paragraph_format.line_spacing = 1.05
                    rl = p_lbl.add_run(label)
                    set_run_font(rl, size_pt=9.5, bold=True)
        return self._add_seq_caption("Hình", caption, keep_with_next=False)

    def add_table(
        self,
        caption: str | None,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        col_widths_cm: Sequence[float] | None = None,
        font_pt: float = TABLE_PT,
        center_cols: Iterable[int] = (),
        header_bg_hex: str = "EEF2F6",
    ) -> str | None:
        cap_full = None
        if caption is not None:
            cap_full = self._add_seq_caption("Bảng", caption, keep_with_next=True)

        ncols = len(headers)
        if col_widths_cm is None:
            col_widths_cm = [TEXT_WIDTH_CM / ncols] * ncols
        else:
            total = sum(col_widths_cm)
            if abs(total - TEXT_WIDTH_CM) > 0.05:
                scale = TEXT_WIDTH_CM / total
                col_widths_cm = [w * scale for w in col_widths_cm]

        tbl = self.doc.add_table(rows=1 + len(rows), cols=ncols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl, val="single", sz="4", color="94A3B8")
        set_fixed_table_widths(tbl, col_widths_cm)

        hdr_row = tbl.rows[0]
        set_row_header(hdr_row)
        set_row_cant_split(hdr_row)
        for ci, htext in enumerate(headers):
            cell = hdr_row.cells[ci]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, header_bg_hex)
            set_cell_margins(cell, top=60, bottom=60, left=70, right=70)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.1
            r = p.add_run(str(htext))
            set_run_font(r, size_pt=font_pt, bold=True, color=RGBColor(0x0F, 0x17, 0x2A))

        center_set = set(center_cols)
        for ri, row_vals in enumerate(rows):
            row = tbl.rows[ri + 1]
            set_row_cant_split(row)
            bg_hex = "F8FAFC" if ri % 2 == 1 else None
            for ci, val in enumerate(row_vals):
                cell = row.cells[ci]
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                if bg_hex:
                    set_cell_shading(cell, bg_hex)
                set_cell_margins(cell, top=46, bottom=46, left=70, right=70)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in center_set else WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.12
                r = p.add_run(str(val))
                set_run_font(r, size_pt=font_pt, bold=False, color=RGBColor(0x0F, 0x17, 0x2A))

        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(4)
        sp.paragraph_format.line_spacing = 1.0
        return cap_full
