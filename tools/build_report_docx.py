# -*- coding: utf-8 -*-
"""Збірка фінального звіту РГР (docs/Звіт.docx) за вимогами ДСТУ 3008:2015 та методички курсу.

Зберігає титульний аркуш користувача (сторінка 1), додає автоматичний ЗМІСТ,
ВСТУП, Розділи 1–5, ВИСНОВКИ, ПЕРЕЛІК ПОСИЛАНЬ та ДОДАТКИ А–В.
"""

import io
import os
import docx
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Mm, Pt, RGBColor
from PIL import Image


ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP_DOCX = r"C:\Users\nnhf2\.gemini\antigravity\brain\a3628bfe-6e7f-46c2-84e8-7ad3ca1492b5\scratch\Звіт_user_backup.docx"
OUT_DOCX = os.path.join(ROOT_DIR, "docs", "Звіт.docx")
SCREENSHOTS_DIR = os.path.join(ROOT_DIR, "docs", "stage3_manual_verification", "screenshots")
DFD_PNG = os.path.join(ROOT_DIR, "docs", "stage1_threat_model", "dfd.png")

# Image height/width parameters (tuned so main body is strictly 20-25 pages)
IMG_WIDTH_SCREENSHOT_MM = 95
IMG_WIDTH_DFD_MM = 142


def set_font_tnr(style_or_run, size_pt=14, bold=False, italic=False, font_name="Times New Roman"):
    font = style_or_run.font
    font.name = font_name
    font.size = Pt(size_pt)
    font.bold = bold
    font.italic = italic
    font.color.rgb = RGBColor(0, 0, 0)
    rPr = style_or_run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), font_name)


def _get_or_add_style(doc, name, outline_lvl=None):
    if name in doc.styles:
        st = doc.styles[name]
    else:
        st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    if outline_lvl is not None:
        pPr = st._element.get_or_add_pPr()
        ol = pPr.find(qn("w:outlineLvl"))
        if ol is None:
            ol = OxmlElement("w:outlineLvl")
            pPr.append(ol)
        ol.set(qn("w:val"), str(outline_lvl))
    return st


def configure_styles(doc):
    # Heading 1 (Major sections included in TOC level 1, outlineLvl=0)
    h1 = _get_or_add_style(doc, "Heading 1", outline_lvl=0)
    set_font_tnr(h1, size_pt=14, bold=True)
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1.paragraph_format.first_line_indent = Cm(0)
    h1.paragraph_format.space_before = Pt(0)
    h1.paragraph_format.space_after = Pt(8)
    h1.paragraph_format.line_spacing = 1.5
    h1.paragraph_format.keep_with_next = True

    # Heading 2 (Subsections included in TOC level 2, outlineLvl=1)
    h2 = _get_or_add_style(doc, "Heading 2", outline_lvl=1)
    set_font_tnr(h2, size_pt=14, bold=True)
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h2.paragraph_format.first_line_indent = Cm(1.25)
    h2.paragraph_format.space_before = Pt(8)
    h2.paragraph_format.space_after = Pt(4)
    h2.paragraph_format.line_spacing = 1.5
    h2.paragraph_format.keep_with_next = True

    # Heading 3 (Sub-subsections, not in 2-level TOC to keep TOC concise)
    h3 = _get_or_add_style(doc, "Heading 3", outline_lvl=None)
    set_font_tnr(h3, size_pt=14, bold=True)
    h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h3.paragraph_format.first_line_indent = Cm(1.25)
    h3.paragraph_format.space_before = Pt(6)
    h3.paragraph_format.space_after = Pt(2)
    h3.paragraph_format.line_spacing = 1.5
    h3.paragraph_format.keep_with_next = True

    # Custom Body style (so Normal on Page 1 Title Page stays 100% untouched)
    body = doc.styles.add_style("RGR_Body", WD_STYLE_TYPE.PARAGRAPH)
    set_font_tnr(body, size_pt=14, bold=False)
    body.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    body.paragraph_format.first_line_indent = Cm(1.25)
    body.paragraph_format.space_before = Pt(0)
    body.paragraph_format.space_after = Pt(0)
    body.paragraph_format.line_spacing = 1.5

    # List / bullet paragraph style
    lst = doc.styles.add_style("RGR_List", WD_STYLE_TYPE.PARAGRAPH)
    set_font_tnr(lst, size_pt=14, bold=False)
    lst.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    lst.paragraph_format.left_indent = Cm(1.25)
    lst.paragraph_format.first_line_indent = Cm(0)
    lst.paragraph_format.space_before = Pt(0)
    lst.paragraph_format.space_after = Pt(0)
    lst.paragraph_format.line_spacing = 1.5

    # Non-TOC heading for ЗМІСТ
    toc_h = doc.styles.add_style("RGR_TOCHeading", WD_STYLE_TYPE.PARAGRAPH)
    set_font_tnr(toc_h, size_pt=14, bold=True)
    toc_h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_h.paragraph_format.first_line_indent = Cm(0)
    toc_h.paragraph_format.space_before = Pt(0)
    toc_h.paragraph_format.space_after = Pt(8)
    toc_h.paragraph_format.line_spacing = 1.5
    toc_h.paragraph_format.keep_with_next = True

    # Table caption style (above table, left-aligned per DSTU 3008:2015)
    tcap = doc.styles.add_style("RGR_TableCaption", WD_STYLE_TYPE.PARAGRAPH)
    set_font_tnr(tcap, size_pt=12, bold=False, italic=True)
    tcap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    tcap.paragraph_format.first_line_indent = Cm(0)
    tcap.paragraph_format.space_before = Pt(6)
    tcap.paragraph_format.space_after = Pt(2)
    tcap.paragraph_format.line_spacing = 1.15
    tcap.paragraph_format.keep_with_next = True

    # Figure caption style (below image, centered per DSTU 3008:2015)
    fcap = doc.styles.add_style("RGR_FigCaption", WD_STYLE_TYPE.PARAGRAPH)
    set_font_tnr(fcap, size_pt=12, bold=False, italic=True)
    fcap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fcap.paragraph_format.first_line_indent = Cm(0)
    fcap.paragraph_format.space_before = Pt(2)
    fcap.paragraph_format.space_after = Pt(6)
    fcap.paragraph_format.line_spacing = 1.15

    # Monospace code block style
    code = doc.styles.add_style("RGR_Code", WD_STYLE_TYPE.PARAGRAPH)
    set_font_tnr(code, size_pt=9.5, bold=False, font_name="Consolas")
    code.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    code.paragraph_format.first_line_indent = Cm(0)
    code.paragraph_format.left_indent = Cm(0.3)
    code.paragraph_format.right_indent = Cm(0.2)
    code.paragraph_format.space_before = Pt(3)
    code.paragraph_format.space_after = Pt(4)
    code.paragraph_format.line_spacing = 1.05

    # Configure TOC 1 and TOC 2 appearance if present or create them
    for lvl, indent_cm, bold_flag in (("TOC 1", 0.0, True), ("TOC 2", 0.6, False)):
        if lvl in doc.styles:
            st = doc.styles[lvl]
        else:
            st = doc.styles.add_style(lvl, WD_STYLE_TYPE.PARAGRAPH)
        set_font_tnr(st, size_pt=13, bold=bold_flag)
        st.paragraph_format.left_indent = Cm(indent_cm)
        st.paragraph_format.first_line_indent = Cm(0)
        st.paragraph_format.space_before = Pt(1)
        st.paragraph_format.space_after = Pt(1)
        st.paragraph_format.line_spacing = 1.25


def configure_page_and_header(doc):
    sec = doc.sections[0]
    sec.page_width = Mm(210)
    sec.page_height = Mm(297)
    sec.left_margin = Mm(25)
    sec.right_margin = Mm(10)
    sec.top_margin = Mm(20)
    sec.bottom_margin = Mm(20)
    sec.different_first_page_header_footer = True

    hdr = sec.header
    hdr.is_linked_to_previous = False
    p = hdr.paragraphs[0] if hdr.paragraphs else hdr.add_paragraph()
    p.text = ""
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)

    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rFonts.set(qn(attr), "Times New Roman")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "24")  # 12 pt
    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), "24")
    rPr.append(rFonts)
    rPr.append(sz)
    rPr.append(szCs)
    t = OxmlElement("w:t")
    t.text = "2"
    r.append(rPr)
    r.append(t)
    fld.append(r)
    p._p.append(fld)


def trim_after_title_page(doc):
    """Зберігає елементи титульної сторінки (00..32 включно з розривом сторінки) і видаляє чернетку стор. 2."""
    body = doc.element.body
    children = list(body)
    break_idx = None
    for idx, el in enumerate(children):
        if el.tag.endswith("}p") and ("w:br" in el.xml and "page" in el.xml):
            break_idx = idx
            break
    if break_idx is None:
        raise RuntimeError("Не знайдено розрив сторінки після титульного аркуша!")
    for el in children[break_idx + 1 :]:
        if el.tag.endswith("}sectPr"):
            continue
        body.remove(el)


def add_bookmark(paragraph, name, bm_id="101"):
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bm_id))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bm_id))
    paragraph._p.insert(0, start)
    paragraph._p.append(end)


def add_h1(doc, text, page_break=True, bookmark=None):
    if page_break:
        pb = doc.add_paragraph()
        pb.paragraph_format.space_before = Pt(0)
        pb.paragraph_format.space_after = Pt(0)
        pb.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
    p = doc.add_paragraph(style="Heading 1")
    r = p.add_run(text)
    set_font_tnr(r, size_pt=14, bold=True)
    if bookmark:
        add_bookmark(p, bookmark)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    r = p.add_run(text)
    set_font_tnr(r, size_pt=14, bold=True)
    return p


def add_h3(doc, text):
    p = doc.add_paragraph(style="Heading 3")
    r = p.add_run(text)
    set_font_tnr(r, size_pt=14, bold=True)
    return p


def add_p(doc, text, bold_prefix=None):
    """Додає абзац основного тексту з підтримкою вбудованих `моноширинних` фрагментів."""
    p = doc.add_paragraph(style="RGR_Body")
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        set_font_tnr(rb, size_pt=14, bold=True)
    _append_formatted_runs(p, text, size_pt=14)
    return p


def add_item(doc, prefix, text, bold_title=None):
    p = doc.add_paragraph(style="RGR_List")
    rp = p.add_run(prefix)
    set_font_tnr(rp, size_pt=14, bold=False)
    if bold_title:
        rt = p.add_run(bold_title)
        set_font_tnr(rt, size_pt=14, bold=True)
    _append_formatted_runs(p, text, size_pt=14)
    return p


def _append_formatted_runs(p, text, size_pt=14):
    parts = text.split("`")
    mono_pt = 11.5 if size_pt >= 13 else max(size_pt - 0.5, 8.0)
    for idx, chunk in enumerate(parts):
        if not chunk:
            continue
        r = p.add_run(chunk)
        if idx % 2 == 1:
            set_font_tnr(r, size_pt=mono_pt, bold=False, font_name="Consolas")
        else:
            set_font_tnr(r, size_pt=size_pt, bold=False, font_name="Times New Roman")


def add_code_block(doc, code_text, keep_together=True):
    p = doc.add_paragraph(style="RGR_Code")
    p.paragraph_format.keep_together = keep_together
    pPr = p._p.get_or_add_pPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="F5F7FA"/>')
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="4" w:space="3" w:color="CFD8DC"/>'
        '<w:left w:val="single" w:sz="12" w:space="6" w:color="455A64"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="3" w:color="CFD8DC"/>'
        '<w:right w:val="single" w:sz="4" w:space="3" w:color="CFD8DC"/>'
        "</w:pBdr>"
    )
    pPr.append(pBdr)
    pPr.append(shd)

    lines = code_text.strip("\n").splitlines()
    for i, line in enumerate(lines):
        r = p.add_run(line)
        set_font_tnr(r, size_pt=9.5, bold=False, font_name="Consolas")
        if i < len(lines) - 1:
            r.add_break()
    return p


def add_table(doc, caption, headers, rows, col_widths_mm=None, font_pt=10.0):
    cap_p = doc.add_paragraph(style="RGR_TableCaption")
    rc = cap_p.add_run(caption)
    set_font_tnr(rc, size_pt=12, italic=True)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # Borders & compact cell margins
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="37474F"/>'
        '<w:left w:val="single" w:sz="6" w:space="0" w:color="37474F"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="37474F"/>'
        '<w:right w:val="single" w:sz="6" w:space="0" w:color="37474F"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="90A4AE"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="90A4AE"/>'
        "</w:tblBorders>"
    )
    cellMar = parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        '<w:top w:w="32" w:type="dxa"/>'
        '<w:left w:w="75" w:type="dxa"/>'
        '<w:bottom w:w="32" w:type="dxa"/>'
        '<w:right w:w="75" w:type="dxa"/>'
        "</w:tblCellMar>"
    )
    tblPr.append(borders)
    tblPr.append(cellMar)

    if col_widths_mm is None:
        total_mm = 175.0
        col_widths_mm = [total_mm / len(headers)] * len(headers)

    # Header row
    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))
    for ci, h_text in enumerate(headers):
        cell = hdr_row.cells[ci]
        cell.width = Mm(col_widths_mm[ci])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        tcPr = cell._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="E8EEF5"/>'))
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(h_text)
        set_font_tnr(r, size_pt=font_pt, bold=True)

    # Data rows
    for ri, row_data in enumerate(rows):
        row = tbl.rows[ri + 1]
        r_trPr = row._tr.get_or_add_trPr()
        r_trPr.append(OxmlElement("w:cantSplit"))
        for ci, val in enumerate(row_data):
            cell = row.cells[ci]
            cell.width = Mm(col_widths_mm[ci])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.05
            _append_formatted_runs(p, str(val), size_pt=font_pt)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)
    sp.paragraph_format.line_spacing = 1.0
    return tbl


def add_side_by_side_figures(doc, img_path_left, img_path_right, caption, each_width_mm=83):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    for ci, path in enumerate((img_path_left, img_path_right)):
        with Image.open(path) as im:
            rgb = im.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="PNG", dpi=(150, 150))
            buf.seek(0)
        cell = tbl.rows[0].cells[ci]
        cell.width = Mm(each_width_mm + 4)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(buf, width=Mm(each_width_mm))

    p_cap = doc.add_paragraph(style="RGR_FigCaption")
    rc = p_cap.add_run(caption)
    set_font_tnr(rc, size_pt=12, italic=True)


def add_figure(doc, img_path, caption, width_mm=IMG_WIDTH_SCREENSHOT_MM):
    with Image.open(img_path) as im:
        rgb = im.convert("RGB")
        buf = io.BytesIO()
        rgb.save(buf, format="PNG", dpi=(150, 150))
        buf.seek(0)

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.first_line_indent = Cm(0)
    p_img.paragraph_format.space_before = Pt(2)
    p_img.paragraph_format.space_after = Pt(1)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(buf, width=Mm(width_mm))

    p_cap = doc.add_paragraph(style="RGR_FigCaption")
    p_cap.paragraph_format.space_after = Pt(3)
    rc = p_cap.add_run(caption)
    set_font_tnr(rc, size_pt=12, italic=True)


def add_toc_page(doc):
    # Page 2 right after Title Page break (no extra page break needed)
    p_title = doc.add_paragraph(style="RGR_TOCHeading")
    rt = p_title.add_run("ЗМІСТ")
    set_font_tnr(rt, size_pt=14, bold=True)

    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.first_line_indent = Cm(0)
    p_toc.paragraph_format.line_spacing = 1.25

    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    fldChar1.set(qn("w:dirty"), "true")

    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = ' TOC \\o "1-2" \\h \\z \\u '

    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")

    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")

    r = p_toc.add_run()
    r._r.append(fldChar1)
    r._r.append(instrText)
    r._r.append(fldChar2)
    r_placeholder = p_toc.add_run("Зміст оновлюється автоматично...")
    set_font_tnr(r_placeholder, size_pt=12)
    r_end = p_toc.add_run()
    r_end._r.append(fldChar3)


def build_intro(doc):
    add_h1(doc, "ВСТУП", page_break=True)

    add_p(
        doc,
        "Метою розрахунково-графічної роботи (РГР) є набуття цілісного практичного досвіду "
        "оцінювання захищеності вебзастосунку – від інвентаризації активів і побудови моделі "
        "загроз до автоматизованого та ручного підтвердження вразливостей, їх програмного "
        "усунення, закріплення регресійними тестами та документування результатів у формі "
        "професійного звіту з інформаційної безпеки.",
    )
    add_p(doc, "Для досягнення поставленої мети в роботі виконано такі завдання:")
    add_item(doc, "1. ", "Побудувати модель загроз цільового застосунку (DFD-1, межі довіри, аналіз STRIDE, оцінювання за CVSS v3.1, реєстр ризиків і дерево атак).")
    add_item(doc, "2. ", "Виконати автоматизований аналіз захищеності: статичний аналіз вихідного коду (SAST), аналіз складу програмного забезпечення та генерацію SBOM (SCA), сканування секретів; провести ручний тріаж знахідок із поділом на істинні (TP) та хибнопозитивні (FP).")
    add_item(doc, "3. ", "Підтвердити щонайменше п’ять вразливостей профілю аудиту ручною перевіркою методом білої скриньки з перевіркою на локальному ізольованому стенді.")
    add_item(doc, "4. ", "Усунути підтверджені вразливості в коді та конфігурації, закріпити виправлення автоматизованими регресійними тестами й повторно запустити сканери для порівняння «до/після».")
    add_item(doc, "5. ", "Сформулювати обґрунтовані рекомендації, план усунення залишкових ризиків та вимоги до інтеграції воріт якості безпеки (Quality Gates) у CI/CD.")
    add_p(doc, "Виконання роботи спрямоване на формування програмних результатів навчання ПРН01, ПРН18, ПРН21.")

    add_p(
        doc,
        "Об’єкт аудиту визначено індивідуальним завданням (Варіант 6). Як цільову систему "
        "використано відкритий навчальний вразливий вебзастосунок `NetSPI/django.nV` (система "
        "керування проєктами і задачами Task Manager), розгорнутий виключно у власному "
        "ізольованому контейнерному середовищі. Вихідні параметри варіанта наведено в табл. 0.1.",
    )

    add_table(
        doc,
        "Таблиця 0.1 – Параметри індивідуального завдання (Варіант 6)",
        ["№ варіанта", "Цільовий застосунок", "Мова та технологічний стек", "Профіль поглибленого аудиту"],
        [["6", "Django Vulnerable (`NetSPI/django.nV`)", "Python 3.6, Django 1.8.3, SQLite", "Контроль доступу (`Broken Access Control`, OWASP A01:2021)"]],
        col_widths_mm=[22, 52, 48, 53],
        font_pt=10.5,
    )

    add_p(
        doc,
        "Обсяг і межі оцінювання (Scope): аудит охоплює серверну кодову базу застосунку "
        "`app/taskManager/` (маршрути, обробники запитів, форми, моделі, HTML-шаблони, файл "
        "налаштувань `settings.py`), прямі залежності `requirements.txt` та конфігурацію "
        "розгортання. Усі динамічні перевірки виконано виключно на локальному петльовому "
        "інтерфейсі `http://127.0.0.1:8000` із використанням 48 синтетичних тестових записів "
        "із фікстур (`fixtures/*.json`). Поза межами оцінювання (out-of-scope) перебувають "
        "хостова операційна система, ядро Docker Engine та зовнішні мережеві ресурси.",
    )
    add_p(
        doc,
        "Використаний інструментарій включає середовище контейнеризації Docker Compose, офіційний "
        "калькулятор курсу `cvss.py` (CVSS v3.1), статичні аналізатори `Bandit 1.7.10` та "
        "`Semgrep 1.86.0` (із набором власних правил під профіль контролю доступу), засоби "
        "аналізу залежностей `pip-audit 2.7.3` і `cyclonedx-bom 4.6.1` (CycloneDX 1.5), сканер "
        "секретів `Gitleaks` із розширеною конфігурацією `gitleaks.toml`, фреймворк тестування "
        "`django.test.TestCase` та засоби розробника веббраузера (DevTools).",
    )
    add_p(
        doc,
        "Дотримання заходів безпеки та академічної доброчесності: роботи виконано відповідно до "
        "правил безпеки практикуму — контейнер ізольовано на `127.0.0.1`, запущено від "
        "непривілейованого користувача `10001:10001` із `cap_drop: ALL`, реальні персональні "
        "дані й робочі ключі не використовувалися. Під час підготовки допоміжних конфігурацій "
        "Docker, шаблонів правил Semgrep і структурування тексту застосовувався генеративний "
        "ШІ-асистент; усі розрахунки CVSS, результати сканувань, тріаж знахідок, патчі коду "
        "та регресійні тести виконано й верифіковано безпосередньо на локальному стенді.",
    )


def build_section1(doc):
    add_h1(doc, "РОЗДІЛ 1. ОПИС СИСТЕМИ ТА МОДЕЛЬ ЗАГРОЗ", page_break=True)

    add_h2(doc, "1.1. Архітектура застосунку, ізольований стенд та реєстр активів")
    add_p(
        doc,
        "Вебзастосунок `django.nV` (Task Manager) реалізує багатокористувацьку систему керування "
        "проєктами, задачами, робочими нотатками та файловими вкладеннями. Архітектурно система "
        "побудована за шаблоном MVT (Model–View–Template) фреймворку Django 1.8.3 із базою даних "
        "SQLite (`db.sqlite3`) і локальним каталогом завантажень `static/taskManager/uploads/`. "
        "Сесії користувачів у базовій конфігурації зберігаються на боці клієнта в підписаних "
        "cookie (`signed_cookies`) із серіалізатором `PickleSerializer` та вимкненим прапорцем "
        "`SESSION_COOKIE_HTTPONLY = False`, а хешування паролів виконується через `MD5PasswordHasher`.",
    )
    add_p(
        doc,
        "Рольова модель розмежовує чотири рівні доступу: анонімний користувач (вхід, реєстрація, "
        "відновлення пароля), учасник команди `team_member` (доступ лише до призначених йому "
        "проєктів `Project.users_assigned` і задач), керівник проєктів `project_managers` "
        "(створення й редагування проєктів, розподіл задач) та адміністратор `admin_g` / "
        "`is_superuser` (керування групами користувачів у `/taskManager/manage_groups/`, "
        "системні налаштування `/taskManager/settings/` і панель `/admin/`).",
    )
    add_p(
        doc,
        "Для безпечного дослідження застосунок контейнеризовано (`Dockerfile`, `docker-compose.yml`): "
        "порт опубліковано строго на `127.0.0.1:8000:8000`, процес працює під користувачем "
        "`10001:10001` із вилученими привілеями ядра (`cap_drop: [ALL]`, `no-new-privileges:true`). "
        "Працездатність розгорнутого стенда підтверджено на рис. 1.1.",
    )

    add_figure(
        doc,
        os.path.join(SCREENSHOTS_DIR, "stand.png"),
        "Рисунок 1.1 – Перевірка працездатності ізольованого стенда django.nV (127.0.0.1:8000, HTTP 200 OK)",
        width_mm=IMG_WIDTH_SCREENSHOT_MM,
    )

    add_p(
        doc,
        "Інвентаризацію інформаційних та сервісних активів системи за тріадою конфіденційність / "
        "цілісність / доступність (К/Ц/Д: В – висока, С – середня, Н – низька) наведено в табл. 1.1, "
        "а формалізовані профілі порушника N = <M, Q, R, A, D> – у табл. 1.2.",
    )

    add_table(
        doc,
        "Таблиця 1.1 – Реєстр активів вебзастосунку django.nV",
        ["ID", "Актив", "Місце зберігання / обробки", "К/Ц/Д", "Обґрунтування цінності"],
        [
            ["A1", "Облікові записи, паролі та групи ролей (`User`, `Group`, `is_superuser`)", "БД SQLite (`D1`), процеси `P1`, `P4`", "В/В/В", "Несанкціонована зміна ролей дає повний адміністративний контроль"],
            ["A2", "Ключ підпису `SECRET_KEY` і конфігурація (`settings.py`, `META`)", "Конфігурація (`D3`), `P1`, `P4`", "В/В/С", "Витік ключа дозволяє підробляти `signed_cookies` та RCE через `Pickle`"],
            ["A3", "Сесійні ідентифікатори (`sessionid` cookie)", "Браузер (`E1`–`E3`), потік через `TB1`", "В/В/С", "Викрадення або підробка cookie веде до захоплення сеансу користувача"],
            ["A4", "Дані проєктів, задач і нотаток (`Project`, `Task`, `Notes`)", "БД SQLite (`D1`), процес `P2`", "С/В/С", "Підміна або видалення чужих проєктів порушує бізнес-процеси"],
            ["A5", "Прикріплені файли проєктів та аватари (`File`, `uploads/`)", "Файлове сховище (`D2`), `D1`, `P3`", "В/В/С", "Містять внутрішні документи проєктів; ризик витоку або підміни"],
            ["A6", "Персональні дані (`UserProfile`, `email`) та `reset_token`", "БД SQLite (`D1`), SMTP (`E4`)", "В/В/С", "Витік PII та перехоплення токена відновлення пароля"],
            ["A7", "Доступність вебсервісу Task Manager", "Контейнер застосунку (`TB1`)", "Н/С/В", "Вичерпання диска або блокування БД зупиняє роботу всіх команд"],
        ],
        col_widths_mm=[12, 48, 36, 17, 62],
        font_pt=9.5,
    )

    add_table(
        doc,
        "Таблиця 1.2 – Актуальні профілі порушника системи",
        ["Профіль порушника", "Мотивація (M) та кваліфікація (Q)", "Ресурси (R) і рівень доступу (A)", "Припустимі дії (D)"],
        [
            ["Зовнішній порушник", "Захоплення контролю, витік даних; середня–висока", "HTTP-клієнти, сканери, відкритий код `django.nV`; A0 (анонімний HTTP)", "Перебір маршрутів та ID, підміна полів реєстрації й профілю, звернення без сесії"],
            ["Внутрішній учасник (`team_member`)", "Доступ до чужих проєктів і прав адміна; низька–середня", "Чинний акаунт `team_member`, знання структури URL; A1 (автентифікований)", "Прямі POST-запити до адмін-маршрутів в обхід UI, горизонтальний перебір ID (IDOR)"],
            ["Привілейований інсайдер (`project_managers`)", "Зловживання правами, приховування змін; середня", "Права керівника проєктів; A2 (розширений доступ)", "Модифікація/видалення ресурсів суміжних команд за відсутності журналу аудиту"],
        ],
        col_widths_mm=[34, 42, 45, 54],
        font_pt=9.5,
    )

    add_h2(doc, "1.2. Діаграма потоків даних (DFD-1) та межі довіри")
    add_p(
        doc,
        "Декомпозицію системи на рівні DFD-1 (4 зовнішні сутності `E1`–`E4`, 4 процеси `P1`–`P4`, "
        "3 сховища даних `D1`–`D3` та 23 спрямовані потоки даних) зображено на рис. 1.2 (вихідний "
        "опис у нотації Mermaid наведено в Додатку А).",
    )

    add_figure(
        doc,
        DFD_PNG,
        "Рисунок 1.2 – Діаграма потоків даних рівня DFD-1 вебзастосунку django.nV із межами довіри TB1–TB3",
        width_mm=IMG_WIDTH_DFD_MM,
    )

    add_p(
        doc,
        "На діаграмі виділено три межі довіри: `TB1` відокремлює недовірене зовнішнє середовище "
        "(`E1`–`E4`) від контейнера вебзастосунку (усі HTTP-параметри, заголовки, cookies та "
        "URL-ключі `user_id`, `project_id`, `file_id` підлягають обов’язковій серверній перевірці); "
        "`TB2` є логічною межею розмежування повноважень між ролями й власниками об’єктів усередині "
        "застосунку (саме на перетині `TB1` і `TB2` концентруються дефекти контролю доступу); "
        "`TB3` відокремлює код обробників від інтерпретатора SQLite, файлової системи та конфігурації.",
    )

    add_h2(doc, "1.3. Ідентифікація загроз за методикою STRIDE")
    add_p(
        doc,
        "За схемою STRIDE-per-element для 4 зовнішніх сутностей, 4 процесів, 3 сховищ і 23 потоків "
        "загальна кількість базових гіпотез становить N = 2*4 + 6*4 + 4*3 + 3*23 = 113. Після "
        "відсіювання неактуальних сценаріїв сформовано реєстр із 16 конкретних загроз (табл. 1.3) "
        "з акцентом на профіль контролю доступу (категорія E та суміжні витоки категорії I).",
    )

    add_table(
        doc,
        "Таблиця 1.3 – Ідентифіковані загрози безпеки за методикою STRIDE",
        ["№", "Елемент / потік DFD", "STRIDE", "Зміст загрози", "CWE"],
        [
            ["T-01", "`P4` (`manage_groups`), `E2 -> P4`", "E", "Вертикальне підвищення привілеїв: у POST-гілці відсутня перевірка `has_perm('can_change_group')`, учасник додає себе до `admin_g`", "CWE-862, CWE-269"],
            ["T-02", "`P1` (`register`, `UserForm`), `E1 -> P1`", "E", "Mass Assignment: `UserForm` не виключає `is_superuser` та `is_staff`, дозволяючи анонімно створити суперкористувача", "CWE-915, CWE-269"],
            ["T-03", "`P1` (`profile_by_id`), `E1/E2 -> P1`", "E", "IDOR без автентифікації, перевірки власника та з `@csrf_exempt`: читання профілю і перезапис пароля будь-якого користувача (`admin`)", "CWE-639, CWE-862, CWE-352"],
            ["T-04", "`P2` (`project_delete`, `project_edit`)", "E", "IDOR та видалення через GET без автентифікації й перевірки належності до `users_assigned` або ролі керівника", "CWE-639, CWE-862"],
            ["T-05", "`P3` (`download`), `E1/E2 -> P3`", "I", "Несанкціоноване завантаження чужих файлів проєктів за перебором `file_id` без перевірки автентифікації й участі в проєкті", "CWE-639, CWE-862"],
            ["T-06", "`P4` (`tm_settings`), `E1/E2 -> P4`", "I", "Розкриття змінних середовища та конфігурації сервера (`request.META`) через відкритий маршрут `/taskManager/settings/`", "CWE-862, CWE-200"],
            ["T-07", "`P2` (`task_*`, `note_*`), `E1/E2 -> P2`", "E", "Горизонтальний IDOR і відсутність перевірки автентифікації в операціях перегляду, зміни й видалення задач та нотаток", "CWE-639, CWE-862"],
            ["T-08", "`P3` (`upload`), потоки до `D2`, `D1`", "E", "Ін’єкція команд ОС у `os.system('mv ...')` та SQL-ін’єкція в сирому `INSERT` при завантаженні файлу без перевірки прав", "CWE-78, CWE-89"],
            ["T-09", "`P1` + `D3` (`SECRET_KEY`, `Pickle`)", "S", "Підробка `signed_cookies` будь-якого користувача та RCE при десеріалізації через захардкоджений `SECRET_KEY`", "CWE-798, CWE-502"],
            ["T-10", "Потік `P1 -> E2`, шаблони `P2`", "S", "Викрадення сесійної cookie (`SESSION_COOKIE_HTTPONLY = False`) через збережений XSS (`|safe`, `autoescape off`)", "CWE-1004, CWE-79"],
            ["T-11", "`P1` (`login`, `reset_password`)", "S", "Перелік облікових записів за різними відповідями та перебір 6-значного `reset_token` без обмеження частоти запитів", "CWE-204, CWE-307"],
            ["T-12", "`D1` (`auth_user`) + `D3`", "I", "Швидке офлайн-відновлення паролів із дампу SQLite через використання застарілого `MD5PasswordHasher`", "CWE-916"],
            ["T-13", "`P1` (`change_password`, `reset_password`)", "T", "Міжсайтова підробка запитів зміни/скидання пароля через вимкнення захисту декоратором `@csrf_exempt`", "CWE-352"],
            ["T-14", "`P2`, `P4`, сховище `D1`", "R", "Відсутність журналу аудиту безпекових подій (зміни груп ролей, видалення проєктів, відмови `403`)", "CWE-778"],
            ["T-15", "`P3` (`upload`), сховища `D2`, `D1`", "D", "Вичерпання дискового простору контейнера шляхом завантаження файлів необмеженого обсягу без квот", "CWE-400, CWE-770"],
            ["T-16", "Потік `P1 -> E4` (SMTP `:1025`)", "I", "Передавання одноразового токена відновлення пароля відкритим текстом каналом SMTP без TLS", "CWE-319"],
        ],
        col_widths_mm=[12, 37, 17, 84, 25],
        font_pt=8.8,
    )

    add_h2(doc, "1.4. Оцінювання ризиків (CVSS v3.1), реєстр ризиків та дерево атак")
    add_p(
        doc,
        "Кількісну базову оцінку CVSS v3.1 розраховано калькулятором `tools/cvss.py` і доповнено "
        "якісною матрицею ризику R = P * I (табл. 1.4). Із 16 загроз 12 мають оцінку CVSS >= 7.0 "
        "(5 критичних із балом 9.1–9.8 та 7 високих із балом 7.4–8.8). Рішення з оброблення "
        "ризиків за чотирма стратегіями ISO/IEC 27005 зведено в табл. 1.5.",
    )

    add_table(
        doc,
        "Таблиця 1.4 – Оцінювання та ранжування загроз за CVSS v3.1 і матрицею ризику",
        ["№", "STRIDE", "Вектор CVSS v3.1", "CVSS (рівень)", "P×I", "Ранг ризику"],
        [
            ["T-02", "E", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`", "9.8 (Критичний)", "5×5 = 25", "Неприпустимий"],
            ["T-03", "E", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`", "9.8 (Критичний)", "5×5 = 25", "Неприпустимий"],
            ["T-08", "E", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`", "9.8 (Критичний)", "4×5 = 20", "Неприпустимий"],
            ["T-09", "S", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`", "9.8 (Критичний)", "4×5 = 20", "Неприпустимий"],
            ["T-04", "E", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:H`", "9.1 (Критичний)", "5×4 = 20", "Неприпустимий"],
            ["T-01", "E", "`CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H`", "8.8 (Високий)", "5×5 = 25", "Неприпустимий"],
            ["T-07", "E", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:H/A:L`", "8.6 (Високий)", "5×4 = 20", "Неприпустимий"],
            ["T-10", "S", "`CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:C/C:H/I:L/A:N`", "7.6 (Високий)", "4×4 = 16", "Високий"],
            ["T-05", "I", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N`", "7.5 (Високий)", "5×4 = 20", "Неприпустимий"],
            ["T-06", "I", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N`", "7.5 (Високий)", "5×3 = 15", "Високий"],
            ["T-15", "D", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H`", "7.5 (Високий)", "3×4 = 12", "Високий"],
            ["T-11", "S", "`CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N`", "7.4 (Високий)", "3×4 = 12", "Високий"],
            ["T-13", "T", "`CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:U/C:N/I:H/A:N`", "6.5 (Середній)", "3×4 = 12", "Високий"],
            ["T-12", "I", "`CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N`", "5.5 (Середній)", "2×4 = 8", "Помірний"],
            ["T-16", "I", "`CVSS:3.1/AV:A/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N`", "5.3 (Середній)", "1×4 = 4", "Прийнятний"],
            ["T-14", "R", "`CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:L/A:N`", "4.3 (Середній)", "4×2 = 8", "Помірний"],
        ],
        col_widths_mm=[11, 15, 81, 25, 18, 25],
        font_pt=8.6,
    )

    add_table(
        doc,
        "Таблиця 1.5 – Реєстр ризиків і рішень щодо оброблення (ISO/IEC 27005)",
        ["Ризик", "Стратегія", "Контрзахід та спосіб верифікації", "Залишковий ризик"],
        [
            ["R-01 (T-01, 8.8)", "Зменшити", "`@login_required` + перевірка `_is_admin` / `can_change_group` до розгалуження POST/GET (`403`); автотест", "Низький"],
            ["R-02 (T-02, 9.8)", "Зменшити", "Білий список `fields` у `UserForm`, примусове `is_staff=False, is_superuser=False` та група `team_member`; автотест", "Низький"],
            ["R-03 (T-03, 9.8)", "Зменшити", "`@login_required`, зняття `@csrf_exempt`, перевірка `user_id == request.user.id`, заборона зміни чужого пароля; автотест", "Низький"],
            ["R-04 (T-04, 9.1)", "Зменшити", "`@login_required`, перевірка `_can_manage_project`, `@require_POST` для `project_delete`; автотест", "Низький"],
            ["R-05 (T-05, 7.5)", "Зменшити", "`@login_required`, перевірка членства в `file.project`, канонізація шляху `realpath` у `uploads/`; автотест", "Низький"],
            ["R-06 (T-06, 7.5)", "Усунути / Зменшити", "Закрити `/taskManager/settings/` для всіх, крім `is_superuser`, відфільтрувати секретні ключі з `META` (або вилучити маршрут)", "Низький / Немає"],
            ["R-07 (T-07, 8.6)", "Зменшити", "Централізований `_can_access_project` для `task_*` і `note_*`, `@require_POST` на видалення; автотест", "Низький"],
            ["R-08 (T-08, 9.8)", "Зменшити", "Заміна `os.system` на потоковий запис Python з UUID-іменем та сирого SQL на ORM `File.objects.create`; SAST", "Низький"],
            ["R-09 (T-09, 9.8)", "Зменшити", "Винесення `SECRET_KEY` у змінну середовища `DJANGO_SECRET_KEY`, перехід на БД-сесії та `JSONSerializer`; Gitleaks/SAST", "Низький"],
            ["R-10 (T-10, 7.6)", "Зменшити", "`SESSION_COOKIE_HTTPONLY = True`, вилучення `|safe` / `autoescape off` у шаблонах, впровадження CSP", "Низький"],
            ["R-11 (T-11, 7.4)", "Зменшити", "Уніфікація відповідей входу/відновлення, криптостійкий токен >= 128 біт (`secrets`), rate limiting", "Низький"],
            ["R-12 (T-12, 5.5)", "Зменшити", "Заміна `MD5PasswordHasher` на адаптивний `PBKDF2PasswordHasher` (надалі `Argon2`); SAST + автотест", "Низький"],
            ["R-13 (T-13, 6.5)", "Зменшити", "Вилучення `@csrf_exempt` із `change_password`/`reset_password`/`forgot_password`, додавання `{% csrf_token %}`", "Низький"],
            ["R-14 (T-14, 4.3)", "Зменшити", "Налаштування структурованого журналу безпеки (`LOGGING` у UTC) для фіксації `403`, змін ролей та видалень", "Низький"],
            ["R-15 (T-15, 7.5)", "Зменшити / Передати", "Квота розміру файлу (<= 5 МБ) у формі Django та делегування мережевого захисту від DDoS на reverse-proxy / WAF", "Низький"],
            ["R-16 (T-16, 5.3)", "Прийняти (стенд)", "У локальному контейнері трафік не виходить за `localhost`; для промислового середовища – увімкнути `EMAIL_USE_TLS = True`", "Прийнятний"],
        ],
        col_widths_mm=[28, 25, 97, 25],
        font_pt=9.0,
    )

    add_p(
        doc,
        "Для найкритичнішої цілі порушника – повного захоплення адміністративного контролю над "
        "системою (актив `A1`) – побудовано дерево атак з оцінкою трудовитрат у людино-годинах:",
    )

    add_code_block(
        doc,
        "Мета: Отримати адміністративний контроль над django.nV  [C_root = min(1.0; 1.5; 2.0; 4.0) = 1.0 год]\n"
        "OR\n"
        "+-- [Гілка 1, T-02] Реєстрація суперкористувача через Mass Assignment у UserForm  [C = 1.0 год] <-- НАЙДЕШЕВШИЙ ШЛЯХ\n"
        "|   AND: виявити незахищені поля auth.User (0.5 год) + POST /register/ із привілейованими прапорцями (0.5 год)\n"
        "+-- [Гілка 2, T-03] Перезапис пароля адміністратора через IDOR у /profile/1 без сесії та CSRF  [C = 1.5 год]\n"
        "+-- [Гілка 3, T-01] Додавання власного акаунта до admin_g через незахищений POST /manage_groups/  [C = 2.0 год]\n"
        "+-- [Гілка 4, T-09] Підробка signed_cookies або RCE (Pickle) за відомим SECRET_KEY із settings.py  [C = 4.0 год]",
    )

    add_p(
        doc,
        "Висновки до розділу 1: рівно 50% виявлених загроз (8 із 16: `T-01`–`T-08`) зумовлені "
        "порушенням контролю доступу на перетині меж `TB1` і `TB2`, а найдешевший шлях компрометації "
        "потребує лише 1,0 год. Найефективнішим архітектурним контрзаходом є запровадження "
        "централізованого серверного шару авторизації за принципом повного посередництва.",
    )


def build_section2(doc):
    add_h1(doc, "РОЗДІЛ 2. АВТОМАТИЗОВАНИЙ АНАЛІЗ ЗАХИЩЕНОСТІ", page_break=True)

    add_h2(doc, "2.1. Конфігурація інструментів SAST, SCA, SBOM та власних правил")
    add_p(
        doc,
        "Для відтворюваного автоматизованого аналізу базової версії коду (тег `baseline-vulnerable`) "
        "та подальшої перевірки після виправлень сформовано ізольований інструментальний образ "
        "`rgr-scanners:latest` із фіксованими версіями сканерів і окремий контейнер `Gitleaks` (табл. 2.1).",
    )

    add_table(
        doc,
        "Таблиця 2.1 – Інструменти автоматизованого оцінювання захищеності",
        ["Клас", "Інструмент і версія", "Параметри запуску", "Артефакт звіту"],
        [
            ["SAST", "`Bandit 1.7.10`", "`bandit -r /work/app -f json`", "`bandit.json`"],
            ["SAST", "`Semgrep 1.86.0`", "`semgrep scan --config p/django --config security/semgrep_rules.yml --json` (28 + 7 правил)", "`semgrep.json`"],
            ["SCA", "`pip-audit 2.7.3`", "`pip-audit -r app/requirements.txt --no-deps --format json`", "`pip-audit.json`"],
            ["SBOM", "`cyclonedx-bom 4.6.1`", "`cyclonedx-py requirements app/requirements.txt --of JSON` (CycloneDX 1.5)", "`sbom.json`"],
            ["Secrets", "`Gitleaks` (latest)", "1) базовий набір (`--no-git`); 2) розширений `security/gitleaks.toml` (`django-secret-key`)", "`gitleaks_custom.json`"],
        ],
        col_widths_mm=[18, 38, 84, 35],
        font_pt=9.5,
    )

    add_p(
        doc,
        "Оскільки стандартні профілі SAST слабко виявляють логічні дефекти авторизації в Django, "
        "розроблено 7 власних правил у `security/semgrep_rules.yml` (повний лістинг – у Додатку А): "
        "пошук Mass Assignment через `exclude` у формах моделі `User` (`rgr-django-user-modelform-exclude`), "
        "прямих вибірок `.objects.get(pk=...)` без фільтрації за учасником проєкту (`rgr-django-idor-unscoped-get`), "
        "вимкнення CSRF (`@csrf_exempt`), викликів `os.system`, конкатенації SQL, `PickleSerializer` "
        "та `MD5PasswordHasher`. Також створено конфігурацію `security/gitleaks.toml` із правилом "
        "`django-secret-key`, яка усунула пропуск захардкодженого `SECRET_KEY` базовим набором Gitleaks.",
    )

    add_code_block(
        doc,
        "# Фрагмент security/semgrep_rules.yml (виявлення Mass Assignment у UserForm)\n"
        "- id: rgr-django-user-modelform-exclude\n"
        "  languages: [python]\n"
        "  severity: ERROR\n"
        "  message: \"Використання exclude замість fields у ModelForm для моделі User (CWE-915)\"\n"
        "  pattern: |\n"
        "    class $FORM(...):\n"
        "        class Meta:\n"
        "            model = User\n"
        "            exclude = [...]",
    )

    add_h2(doc, "2.2. Зведені результати сканування та тріаж знахідок (TP / FP / FN)")
    add_p(
        doc,
        "Кількісний підсумок сканування базової збірки та ручної верифікації кожного спрацювання "
        "подано в табл. 2.2. Загалом зафіксовано 57 спрацювань SAST і пошуку секретів (47 істинних "
        "TP, 8 хибних FP та 2 дублікати між правилами), а також 29 записів CVE для єдиної прямої "
        "залежності `Django==1.8.3` (підтримку припинено у квітні 2018 р.), зафіксованої у SBOM.",
    )

    add_table(
        doc,
        "Таблиця 2.2 – Зведена статистика спрацювань сканерів до виправлень",
        ["Інструмент", "Усього", "TP", "FP", "Дубл.", "Характеристика результатів"],
        [
            ["`Bandit 1.7.10`", "5", "3", "2", "0", "1 High (`B605` os.system), 1 Medium (`B608` SQLi), 3 Low (`B105`, з них 2 FP)"],
            ["`Semgrep 1.86.0`", "51", "43", "6", "2", "4 Error, 47 Warning; власні правила дали 28 із 43 підтверджених TP"],
            ["`pip-audit 2.7.3` (SCA)", "29", "14", "15*", "0", "Усі CVE у `Django==1.8.3` (*15 CVE недосяжні в конфігурації SQLite / Django 1.8)"],
            ["`Gitleaks` (базовий)", "0", "0", "0", "0", "False Negative: ключ Django не має фіксованого вендорного префікса"],
            ["`Gitleaks` (`gitleaks.toml`)", "1", "1", "0", "0", "Виявлено `SECRET_KEY` у `app/taskManager/settings.py:24` (ентропія 5.18)"],
            ["Разом (SAST + Secrets)", "57", "47", "8", "2", "11 унікальних класів підтверджених дефектів прикладного коду та конфігурації"],
        ],
        col_widths_mm=[38, 15, 13, 13, 13, 83],
        font_pt=9.3,
    )

    add_p(
        doc,
        "Під час аналізу SCA (`pip-audit`) та специфікації `sbom.json` встановлено, що 14 із 29 CVE "
        "є реально застосовними до `Django 1.8.3` (зокрема `CVE-2019-19844` – захоплення акаунта через "
        "Unicode-колізію скидання пароля, `CVE-2015-8213` – витік налаштувань через шаблонний фільтр, "
        "`CVE-2016-6186` – XSS у `/admin/`, `CVE-2017-7233` – Open Redirect/CSRF). Решта 15 записів OSV "
        "стосуються компонентів PostgreSQL або класів новіших гілок Django і відхилені як контекстні FP. "
        "Консолідовану таблицю ручного тріажу всіх груп знахідок наведено в табл. 2.3.",
    )

    add_table(
        doc,
        "Таблиця 2.3 – Консолідована таблиця тріажу знахідок автоматизованого аналізу",
        ["ID", "Інструмент / правило", "Локалізація (`app/taskManager/...`)", "К-сть", "Загроза / CWE", "Вердикт", "Обґрунтування тріажу"],
        [
            ["F-01", "Semgrep `user-modelform-exclude`", "`forms.py:71–75`", "1", "`T-02` / CWE-915", "TP", "`UserForm.Meta.exclude` пропускає `is_superuser` та `is_staff`"],
            ["F-02", "Semgrep `idor-unscoped-get`", "`views.py` (`download`, `project_*`, `task_*`, `note_*`)", "19", "`T-04,05,07` / CWE-639", "TP", "Прямі вибірки `.objects.get(pk=...)` без перевірки сесії та `users_assigned`"],
            ["F-03", "Semgrep `idor-unscoped-get`", "`views.py:42, 54, 89, 521`", "4", "CWE-639", "FP", "Перед вибіркою вже перевірено `is_authenticated()`, `has_perm` або `filter(users_assigned=...)`"],
            ["F-04", "Semgrep `request-post-after-is-valid`", "`views.py:718–727, 178`", "11", "`T-03,08` / CWE-639", "TP", "У `profile_by_id` сирий `request.POST` змінює чужий пароль в обхід `ProfileForm`"],
            ["F-05", "Semgrep `rgr-django-csrf-exempt`", "`views.py:710, 739, 779, 813`", "4", "`T-03,13` / CWE-352", "TP", "Декоратор `@csrf_exempt` вимикає CSRF на профілі та зміні/скиданні пароля"],
            ["F-06", "Semgrep `django-no-csrf-token`", "Шаблони `change/forgot/reset_password.html`", "3", "`T-13` / CWE-352", "TP", "У трьох POST-формах фактично відсутній тег `{% csrf_token %}`"],
            ["F-07", "Semgrep `django-no-csrf-token`", "`manage_groups.html:11`, `task_edit.html:18`", "2", "CWE-352", "FP", "Хибне спрацювання `p/django`: тег `{% csrf_token %}` присутній у наступному рядку"],
            ["F-08", "Bandit `B605` + Semgrep `os-system`", "`misc.py:33`", "2", "`T-08` / CWE-78", "TP", "Виклик `os.system('mv ...')` із недовіреним ім’ям завантаженого файлу"],
            ["F-09", "Bandit `B608` + Semgrep SQLi", "`views.py:178, 183–185`", "3", "`T-08` / CWE-89", "TP (1 дубл.)", "Форматування рядка `%` у сирому SQL-запиті `insert into taskManager_file`"],
            ["F-10", "Bandit `B105` + Gitleaks custom", "`settings.py:24`", "2", "`T-09` / CWE-798", "TP", "Жорстко закодований `SECRET_KEY` у системі контролю версій"],
            ["F-11", "Bandit `B105`", "`views.py:751, 767`", "2", "CWE-259", "FP", "Присвоєння `reset_token = ''` очищує використаний токен, а не задає секрет"],
            ["F-12", "Semgrep `insecure-session-pickle`", "`settings.py:109`", "1", "`T-09` / CWE-502", "TP", "`PickleSerializer` із клієнтськими cookie створює вектор RCE"],
            ["F-13", "Semgrep `md5-password-hasher`", "`settings.py:101`", "1", "`T-12` / CWE-916", "TP", "Хешування паролів швидким алгоритмом MD5 без розтягування ключа"],
            ["F-14", "Semgrep `open-redirect`", "`views.py:387` (`logout_view`)", "2", "CWE-601", "TP (1 дубл.)", "Перенаправлення на неперевірений GET-параметр `redirect`"],
            ["F-15", "`pip-audit` + CycloneDX SBOM", "`requirements.txt:1` (`Django==1.8.3`)", "29", "14 CVE (2015–21)", "TP", "Фреймворк у статусі End-of-Life містить 14 застосовних вразливостей"],
        ],
        col_widths_mm=[11, 34, 35, 11, 23, 17, 44],
        font_pt=8.5,
    )

    add_p(
        doc,
        "Аналіз меж автоматизованих інструментів (False Negatives): попри високу результативність "
        "кастомних правил, жоден зі сканерів не виявив дві критичні загрози контролю доступу з "
        "моделі Розділу 1: 1) вертикальне підвищення привілеїв у `manage_groups` (`T-01`, CVSS 8.8), "
        "де перевірка `has_perm('can_change_group')` синтаксично присутня, але помилково розташована "
        "лише в гілці GET (`else`); 2) відкритий відлагоджувальний маршрут `tm_settings` (`T-06`, "
        "CVSS 7.5), що віддає `request.META` без авторизації. Це доводить неможливість заміни "
        "ручного аудиту бізнес-логіки авторизації суто статичними аналізаторами.",
    )


def build_section3(doc):
    add_h1(doc, "РОЗДІЛ 3. РУЧНА ПЕРЕВІРКА ТА ПІДТВЕРДЖЕННЯ ВРАЗЛИВОСТЕЙ", page_break=True)

    add_h2(doc, "3.1. Методика white-box аудиту та реєстр підтверджених вразливостей")
    add_p(
        doc,
        "На підставі моделі загроз і результатів тріажу виконано суцільний ручний аудит таблиці "
        "маршрутів `taskManager_urls.py`, контролерів `views.py` та форм `forms.py` на дотримання "
        "трьох обов’язкових умов принципу повного посередництва: 1) наявність перевірки автентифікації "
        "для всіх HTTP-методів; 2) перевірка функціональної ролі (RBAC) до виконання дії; "
        "3) об’єктна авторизація (перевірка власника або участі в `users_assigned` для захисту від IDOR). "
        "Зведений реєстр 6 підтверджених вразливостей контролю доступу (`V-01`–`V-06`) наведено в табл. 3.1.",
    )

    add_table(
        doc,
        "Таблиця 3.1 – Реєстр підтверджених вразливостей профілю «контроль доступу»",
        ["ID", "Загроза", "Назва вразливості", "Маршрут і локалізація в коді", "CWE", "CVSS v3.1", "Джерело"],
        [
            ["V-01", "T-01", "Вертикальне підвищення привілеїв у `manage_groups`", "`/taskManager/manage_groups/` (`views.py:112–165`)", "CWE-862, CWE-269", "8.8 (Високий)", "Ручний аудит (FN SAST)"],
            ["V-02", "T-02", "Mass Assignment при реєстрації (`UserForm`)", "`/taskManager/register/` (`forms.py:71–75`)", "CWE-915, CWE-269", "9.8 (Критичний)", "Semgrep custom + ручний"],
            ["V-03", "T-03", "IDOR, відсутність сесії та CSRF у `profile_by_id`", "`/taskManager/profile/<id>` (`views.py:710–735`)", "CWE-639, CWE-862, CWE-352", "9.8 (Критичний)", "Semgrep + ручний аудит"],
            ["V-04", "T-04", "IDOR і GET-видалення у `project_delete` / `edit`", "`/<id>/project_delete/`, `/edit_project/` (`views.py:350–380`)", "CWE-639, CWE-862", "9.1 (Критичний)", "Semgrep custom + ручний"],
            ["V-05", "T-05", "IDOR при завантаженні файлів у `download`", "`/taskManager/download/<id>/` (`views.py:206–217`)", "CWE-639, CWE-862", "7.5 (Високий)", "Semgrep custom + ручний"],
            ["V-06", "T-06", "Відсутня авторизація маршруту `tm_settings`", "`/taskManager/settings/` (`views.py:837–841`)", "CWE-862, CWE-200", "7.5 (Високий)", "Ручний аудит (FN SAST)"],
        ],
        col_widths_mm=[11, 16, 40, 42, 21, 22, 23],
        font_pt=8.8,
    )

    add_h2(doc, "3.2. Трасування коду та верифікація вразливостей V-01–V-06 на стенді")

    add_h3(doc, "3.2.1. Вразливість V-01: підвищення привілеїв у manage_groups (CWE-862, CVSS 8.8)")
    add_p(
        doc,
        "Вектор `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H`. Трасування функції `manage_groups` "
        "(`views.py:116–163`) показало асиметрію перевірки прав між HTTP-методами: дозвіл "
        "`user.has_perm('can_change_group')` перевіряється виключно в гілці `else` (відображення "
        "форми за GET), тоді як гілка `if request.method == 'POST':` одразу виконує додавання "
        "користувача до групи `admin_g` без перевірки ролі ініціатора:",
    )
    add_code_block(
        doc,
        "# app/taskManager/views.py:116-160 (базова вразлива версія)\n"
        "if user.is_authenticated():\n"
        "    if request.method == 'POST':\n"
        "        accesslevel = request.POST.dict()['accesslevel'].strip()\n"
        "        if accesslevel in ['admin_g', 'project_managers', 'team_member']:\n"
        "            grp = Group.objects.get(name=accesslevel)\n"
        "            specified_user = User.objects.get(pk=post_data['userid'])\n"
        "            specified_user.groups.add(grp)  # <-- Відсутня перевірка прав адміністратора!\n"
        "    else:\n"
        "        if user.has_perm('can_change_group'):  # <-- Перевірка стоїть лише для GET\n"
        "            return render_to_response('taskManager/manage_groups.html', ...)",
    )
    add_p(
        doc,
        "Підтвердження на стенді: автоматизований перевірочний тест `test_v01_manage_groups_blocks_regular_user_post` "
        "на базовому контейнері `baseline-vulnerable` зафіксував, що POST-запит від непривілейованого "
        "учасника `team_member` повертає `HTTP 200` замість очікуваного `403 Forbidden` і включає "
        "обліковий запис до адміністративної групи `admin_g`.",
    )

    add_h3(doc, "3.2.2. Вразливість V-02: Mass Assignment у формі реєстрації UserForm (CWE-915, CVSS 9.8)")
    add_p(
        doc,
        "Вектор `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`. Клас `UserForm` (`forms.py:71–75`) "
        "прив’язаний до системної моделі `auth.User` через чорний список `exclude = ['groups', "
        "'user_permissions', 'last_login', 'date_joined', 'is_active']`, у якому пропущено поля "
        "`is_superuser` та `is_staff`. Оскільки обробник `register` відкритий анонімно (`HTTP 200 OK`, "
        "рис. 3.1) і викликає `user_form.save()` без скидання службових атрибутів, передавання "
        "цих полів у формі створює обліковий запис суперкористувача (підтверджено тестом "
        "`test_v02_register_ignores_privileged_fields`: `AssertionError: True is not false`).",
    )
    add_figure(
        doc,
        os.path.join(SCREENSHOTS_DIR, "v02.png"),
        "Рисунок 3.1 – Підтвердження V-02: публічно доступна форма реєстрації /taskManager/register/ (HTTP 200 OK)",
    )

    add_h3(doc, "3.2.3. Вразливість V-03: IDOR та відсутність автентифікації у profile_by_id (CWE-639, CVSS 9.8)")
    add_p(
        doc,
        "Вектор `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`. Обробник `profile_by_id(request, user_id)` "
        "(`views.py:710–735`) позначений `@csrf_exempt`, не має `@login_required`, не звіряє `user_id` "
        "із `request.user.id` і в POST-гілці читає сирий `request.POST.get('password')`, викликаючи "
        "`user.set_password(...)`. На локальному стенді прямий анонімний запит `GET /taskManager/profile/1` "
        "без сесійної cookie повернув `HTTP 200 OK` із персональними даними та формою редагування "
        "суперкористувача `admin` (`admin@tm.com`, рис. 3.2, ліворуч).",
    )

    add_h3(doc, "3.2.4. Вразливість V-04: IDOR та GET-видалення у project_edit і project_delete (CWE-639, CVSS 9.1)")
    add_p(
        doc,
        "Вектор `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:H`. Обробники `project_edit` та "
        "`project_delete` (`views.py:350–380`) виконують `Project.objects.get(pk=project_id)` без "
        "перевірки сесії, ролі `project_managers` та участі в `users_assigned`, причому `project_delete` "
        "знищує проєкт навіть під час звичайного GET-запиту. На стенді анонімне звернення "
        "`GET /taskManager/1/edit_project/` повернуло `HTTP 200 OK` із повною формою редагування "
        "проєкту `Default` (рис. 3.2, праворуч).",
    )
    add_side_by_side_figures(
        doc,
        os.path.join(SCREENSHOTS_DIR, "v03.png"),
        os.path.join(SCREENSHOTS_DIR, "v04.png"),
        "Рисунок 3.2 – Підтвердження IDOR (HTTP 200 OK без сесії): ліворуч – V-03 (/profile/1), праворуч – V-04 (/1/edit_project/)",
        each_width_mm=83,
    )

    add_h3(doc, "3.2.5. Вразливість V-05: IDOR при завантаженні файлів у download (CWE-639, CVSS 7.5)")
    add_p(
        doc,
        "Вектор `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N`. Функція `download(request, file_id)` "
        "(`views.py:206–217`) завантажує запис `File.objects.get(pk=file_id)` і читає файл із диска "
        "без перевірки автентифікації та належності користувача до `file.project.users_assigned`. "
        "На стенді навіть за відмови в перегляді сторінки проєкту прямий анонімний запит "
        "`GET /taskManager/download/2/` повернув `HTTP 200 OK` і віддав вкладений файл проєкту (рис. 3.3, ліворуч).",
    )

    add_h3(doc, "3.2.6. Вразливість V-06: розкриття request.META на маршруті tm_settings (CWE-862, CVSS 7.5)")
    add_p(
        doc,
        "Вектор `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N`. Відлагоджувальний обробник "
        "`tm_settings` (`views.py:837–841`) повертає повний словник `request.META` будь-якому "
        "відвідувачу без перевірки `is_superuser`. Анонімний запит `GET /taskManager/settings/` "
        "на стенді повернув `HTTP 200 OK` і розкрив змінні середовища процесу контейнера, шляхи "
        "`/app`, `/home/appuser` та параметри WSGI-оточення (рис. 3.3, праворуч).",
    )
    add_side_by_side_figures(
        doc,
        os.path.join(SCREENSHOTS_DIR, "v05.png"),
        os.path.join(SCREENSHOTS_DIR, "v06.png"),
        "Рисунок 3.3 – Підтвердження витоку даних (HTTP 200 OK): ліворуч – V-05 (/download/2/), праворуч – V-06 (/settings/ request.META)",
        each_width_mm=83,
    )

    add_p(
        doc,
        "Висновки до розділу 3: підтверджено всі 6 цільових вразливостей контролю доступу "
        "(3 критичні та 3 високого рівня), включаючи дві логічні вади (`V-01`, `V-06`), пропущені "
        "автоматизованими засобами. Спільною першопричиною є відсутність централізованого шару "
        "перевірки автентифікації, ролей та належності об’єктів.",
    )


def build_section4(doc):
    add_h1(doc, "РОЗДІЛ 4. УСУНЕННЯ ВРАЗЛИВОСТЕЙ І РЕГРЕСІЙНЕ ТЕСТУВАННЯ", page_break=True)

    add_h2(doc, "4.1. Внесені виправлення коду та конфігурації")
    add_p(
        doc,
        "Для системного усунення підтверджених вразливостей `V-01`–`V-06`, суміжних IDOR у задачах "
        "і нотатках (`T-07`) та критичних дефектів SAST/Secrets (`T-08`, `T-09`, `T-10`, `T-12`, "
        "`T-13`, `F-14`) у модулі `app/taskManager/views.py` реалізовано централізовані предикати "
        "авторизації `_is_admin(user)`, `_can_access_project(user, project)` і `_can_manage_project(user, project)` "
        "(табл. 4.1).",
    )

    add_table(
        doc,
        "Таблиця 4.1 – Зведений перелік внесених захисних виправлень",
        ["Вразливість / дефект", "Модифіковані файли", "Зміст реалізованого виправлення"],
        [
            ["V-01 (`manage_groups`)", "`views.py`", "Додано `@login_required`; перевірку `_is_admin(user) or user.has_perm('can_change_group')` винесено на вхід функції до обробки POST (`403 Forbidden`)"],
            ["V-02 (`UserForm`, `register`)", "`forms.py`, `views.py`", "Замінено `exclude` на білий список `fields = ['username', 'first_name', 'last_name', 'email', 'password']`; примусово `is_staff=False`, `is_superuser=False`, роль `team_member`"],
            ["V-03 (`profile_by_id`)", "`views.py`, `profile.html`", "Знято `@csrf_exempt`, додано `@login_required`, перевірку власника/адміна (`403`), `{% csrf_token %}`, прибрано зміну пароля через сирий `request.POST`"],
            ["V-04 (`project_edit/delete`)", "`views.py`", "Додано `@login_required`, перевірку `_can_manage_project` (`403`) та декоратор `@require_POST` на `project_delete` (`405` для GET)"],
            ["V-05 (`download`)", "`views.py`", "Додано `@login_required`, перевірку `_can_access_project(request.user, file.project)`, канонізацію `os.path.realpath` у межах каталогу `uploads/`"],
            ["V-06 (`tm_settings`)", "`views.py`", "Додано `@login_required` та перевірку `request.user.is_superuser` (`403`); відфільтровано ключі `SECRET/KEY/PASS/TOKEN/COOKIE/AUTH` із `request.META`"],
            ["T-07 (`task_*`, `note_*`)", "`views.py`", "Додано `@login_required`, `get_object_or_404`, `_can_access_project` для всіх операцій над задачами й нотатками та `@require_POST` на видалення"],
            ["T-08 (`upload` RCE + SQLi)", "`misc.py`, `views.py`", "Замінено `os.system('mv ...')` на запис потоків `chunks()` із UUID-іменем; сирий SQL замінено на ORM `File.objects.create(...)`"],
            ["T-09, T-10, T-12 (`settings`)", "`settings.py`, `docker-compose.yml`", "`SECRET_KEY` перенесено в `os.environ['DJANGO_SECRET_KEY']`; сесії переведено в БД із `JSONSerializer` і `HttpOnly=True`; `MD5` замінено на `PBKDF2PasswordHasher`"],
            ["T-13, F-14 (CSRF, Redirect)", "`views.py`, 3 HTML-шаблони", "Знято `@csrf_exempt` зі зміни/відновлення пароля, додано `{% csrf_token %}`; у `logout_view` застосовано перевірку `is_safe_url`"],
        ],
        col_widths_mm=[36, 38, 101],
        font_pt=9.0,
    )

    add_p(doc, "Ключові фрагменти патчів (`git diff` відносно тегу `baseline-vulnerable`):")
    add_code_block(
        doc,
        "--- a/app/taskManager/forms.py  +++ b/app/taskManager/forms.py\n"
        "- exclude = ['groups', 'user_permissions', 'last_login', 'date_joined', 'is_active']\n"
        "+ fields = ['username', 'first_name', 'last_name', 'email', 'password']\n"
        "--- a/app/taskManager/views.py  +++ b/app/taskManager/views.py\n"
        "+def _is_admin(user):\n"
        "+    return user.is_authenticated() and (user.is_superuser or user.groups.filter(name='admin_g').exists())\n"
        "+def _can_access_project(user, project):\n"
        "+    return user.is_authenticated() and (_is_admin(user) or project.users_assigned.filter(pk=user.pk).exists())\n"
        "+@login_required\n"
        " def manage_groups(request):\n"
        "+    if not (_is_admin(request.user) or request.user.has_perm('can_change_group')):\n"
        "+        return HttpResponseForbidden('Insufficient permissions to manage groups')\n"
        "-@csrf_exempt\n"
        "+@login_required\n"
        " def profile_by_id(request, user_id):\n"
        "+    if request.user.id != int(user_id) and not _is_admin(request.user):\n"
        "+        return HttpResponseForbidden('Not authorized to access another user profile')\n"
        "+@login_required\n"
        "+@require_POST\n"
        " def project_delete(request, project_id):\n"
        "+    project = get_object_or_404(Project, pk=project_id)\n"
        "+    if not _can_manage_project(request.user, project): return HttpResponseForbidden('Forbidden')",
    )

    add_h2(doc, "4.2. Результати регресійного тестування та повторного аналізу «до/після»")
    add_p(
        doc,
        "У файлі `app/taskManager/tests.py` розроблено 9 регресійних тестів `AccessControlRegressionTests` "
        "(повний код наведено в Додатку В), які перевіряють як блокування несанкціонованих дій для "
        "`V-01`–`V-06`, `T-07`, `T-09`/`T-12`, так і збереження штатної функціональності для "
        "легітимних ролей. Порівняння прогонів `python manage.py test taskManager` наведено в табл. 4.2.",
    )

    add_table(
        doc,
        "Таблиця 4.2 – Результати регресійних тестів безпеки «до» та «після» виправлень",
        ["Тестовий метод (`AccessControlRegressionTests`)", "Перевірювана вимога", "До виправлень", "Після виправлень"],
        [
            ["`test_v01_manage_groups_blocks_regular_user_post`", "Блокування POST у `manage_groups` від `team_member`", "FAIL (`200 != 403`)", "OK (`403 Forbidden`)"],
            ["`test_v01_manage_groups_allows_admin_post`", "Збереження штатної зміни груп адміністратором", "OK (`200 OK`)", "OK (`200 OK`)"],
            ["`test_v02_register_ignores_privileged_fields`", "Ігнорування `is_superuser/is_staff` при реєстрації", "FAIL (`True != False`)", "OK (`False`, `team_member`)"],
            ["`test_v03_profile_by_id_requires_auth_and_owner`", "Захист `/profile/<id>` (`302` анонім, `403` чужий, `200` свій)", "FAIL (`200 != 302`)", "OK (`302` / `403` / `200`)"],
            ["`test_v04_project_delete_and_edit_enforce_access_and_post`", "Заборона IDOR та видалення проєкту через GET (`405`)", "FAIL (проєкт видалено)", "OK (`302` / `403` / `405`)"],
            ["`test_v05_download_requires_auth_and_project_membership`", "Доступ до `/download/<id>/` лише учасникам проєкту", "FAIL (`200 != 302`)", "OK (`302` / `403` / `200`)"],
            ["`test_v06_tm_settings_restricted_to_superuser`", "Доступ до `/settings/` лише `is_superuser` без секретів", "FAIL (`200 != 302`)", "OK (`302` / `403` / `200`)"],
            ["`test_t07_task_and_note_idor_blocked`", "Блокування IDOR на задачах і нотатках чужого проєкту", "FAIL (`200 != 403`)", "OK (`403 Forbidden`)"],
            ["`test_t09_t12_security_settings_hardened`", "Ключ з ENV, `JSONSerializer`, `HttpOnly`, `PBKDF2`", "FAIL (hardcoded key)", "OK"],
            ["Підсумок виконання 9 тестів", "Повне покриття профілю контролю доступу", "1 OK / 8 FAIL", "9 OK / 0 FAIL"],
        ],
        col_widths_mm=[63, 52, 30, 30],
        font_pt=8.9,
    )

    add_p(
        doc,
        "Контрольна перевірка перезібраного стенда в браузері підтвердила коректну роботу механізмів "
        "захисту: анонімні звернення до `/taskManager/settings/` і `/taskManager/profile/1` тепер "
        "отримують `302 Found` із переадресацією на сторінку входу (рис. 4.1), а запит "
        "автентифікованого непривілейованого користувача до `/taskManager/settings/` блокується "
        "відповіддю `403 Forbidden` (рис. 4.2).",
    )

    add_side_by_side_figures(
        doc,
        os.path.join(SCREENSHOTS_DIR, "after_302-1.png"),
        os.path.join(SCREENSHOTS_DIR, "after_302-2.png"),
        "Рисунок 4.1 – Після виправлення: перенаправлення анонімних запитів на вхід (302 Found): ліворуч – /settings/, праворуч – /profile/1",
        each_width_mm=83,
    )
    add_figure(
        doc,
        os.path.join(SCREENSHOTS_DIR, "after_403.png"),
        "Рисунок 4.2 – Після виправлення: відмова в доступі (403 Forbidden) непривілейованому користувачу на /taskManager/settings/",
        width_mm=85,
    )

    add_p(
        doc,
        "Результати повторного запуску всіх п’яти автоматизованих інструментів з ідентичними "
        "конфігураціями зведено в табл. 4.3: кількість підтверджених істинних знахідок (TP) у "
        "прикладному коді та секретах зменшилася з 47 до 0 (−100%). Залишкові спрацювання Bandit (5 Low) "
        "і Semgrep (8 Warning) є виключно задокументованими хибнопозитивними випадками (очищення "
        "`reset_token = ''`, синтетичні паролі в `tests.py`, 4 вже захищені вибірки та шаблони з наявним `{% csrf_token %}`).",
    )

    add_table(
        doc,
        "Таблиця 4.3 – Порівняння результатів автоматизованих сканерів «до» та «після» виправлень",
        ["Інструмент / набір тестів", "До виправлень", "Після виправлень", "Динаміка підтверджених TP"],
        [
            ["`Bandit 1.7.10`", "5 (3 TP / 2 FP)", "5 (0 TP / 5 FP Low)", "−3 TP (−100%): усунуто `B605`, `B608`, `SECRET_KEY`"],
            ["`Semgrep 1.86.0` (`p/django` + custom)", "51 (43 TP / 6 FP / 2 дубл.)", "8 (0 TP / 8 FP / 0 дубл.)", "−43 TP (−100%): 0 Error, усі дефекти доступу/SQLi/CSRF усунуто"],
            ["`Gitleaks` (`security/gitleaks.toml`)", "1 (1 TP / 0 FP)", "0 (0 TP / 0 FP)", "−1 TP (−100%): секрет винесено зі сховища коду в ENV"],
            ["`pip-audit 2.7.3` + `CycloneDX 1.5`", "29 CVE (14 TP / 15 FP)", "29 CVE (14 TP / 15 FP)", "Без змін: залишковий ризик EOL-залежності `Django==1.8.3`"],
            ["Регресійні тести `manage.py test`", "1 OK / 8 FAIL", "9 OK / 0 FAIL", "+8 тестів безпеки успішно проходять"],
        ],
        col_widths_mm=[48, 38, 38, 51],
        font_pt=9.2,
    )


def build_section5(doc):
    add_h1(doc, "РОЗДІЛ 5. РЕКОМЕНДАЦІЇ ТА ПЛАН УСУНЕННЯ ЗАЛИШКОВИХ РИЗИКІВ", page_break=True)

    add_h2(doc, "5.1. Оцінка залишкових ризиків та пріоритезований план дій")
    add_p(
        doc,
        "Після виконання виправлень Розділу 4 повністю нейтралізовано всі критичні й високі ризики "
        "прикладного рівня (`R-01`–`R-09`, `R-12`, `R-13`, `F-14`). Водночас у системі залишаються "
        "інфраструктурні та архітектурні ризики, головним із яких є застаріла версія фреймворку "
        "`Django 1.8.3` (14 застосовних CVE за даними `pip-audit`). Оновлений баланс ризиків "
        "наведено в табл. 5.1, а пріоритезований план їх усунення за рівнями P1–P3 – у табл. 5.2.",
    )

    add_table(
        doc,
        "Таблиця 5.1 – Статус ризиків системи після впровадження виправлень",
        ["Група ризиків реєстру", "Початковий рівень", "Поточний статус", "Залишковий ризик"],
        [
            ["`R-01`–`R-07` (`V-01`–`V-06`, `T-07` – контроль доступу та IDOR)", "Критичний / Високий (7.5–9.8)", "Усунуто (9/9 автотестів OK, Semgrep 0 TP)", "Низький"],
            ["`R-08`, `R-09`, `R-12`, `R-13` (RCE/SQLi, `SECRET_KEY`, MD5, CSRF)", "Середній – Критичний (5.5–9.8)", "Усунуто (Bandit, Semgrep, Gitleaks: 0 TP)", "Низький"],
            ["`F-15` (SCA: застарілий фреймворк `Django==1.8.3`, EOL 2018)", "Критичний (14 застосовних CVE)", "Залишковий ризик (потребує міграції стеку)", "Високий"],
            ["`R-10`, `R-11` (шаблонний XSS `|safe`; перебір 6-значного `reset_token`)", "Високий (7.4–7.6)", "Частково зменшено (`HttpOnly=True` вже активний)", "Середній"],
            ["`R-14`, `R-15` (відсутність audit log; ліміт розміру файлів)", "Середній / Високий (4.3–7.5)", "Залишковий ризик", "Помірний"],
            ["`R-16` (нешифрований локальний SMTP `localhost:1025`)", "Середній (5.3)", "Прийнято для локального стенда", "Прийнятний"],
        ],
        col_widths_mm=[62, 40, 48, 25],
        font_pt=9.2,
    )

    add_table(
        doc,
        "Таблиця 5.2 – Пріоритезований план усунення залишкових ризиків (P1–P3)",
        ["Пріоритет", "Залишковий ризик", "Зміст рекомендованого заходу", "Критерій верифікації"],
        [
            ["P1 (Терміново, 1–2 спринти)", "`F-15`: `Django 1.8.3` та `Python 3.6` (EOL)", "Міграція на Python 3.12+ і Django 4.2/5.2 LTS; перехід на `Argon2PasswordHasher`, `DEBUG=False`, явний `ALLOWED_HOSTS`, `Secure`-cookies та HSTS", "`pip-audit` = 0 вразливостей; оновлений `sbom.json`; `manage.py test` = OK"],
            ["P2 (Високий, 1 спринт)", "`R-10`: збережений XSS у шаблонах", "Вилучення фільтрів `|safe` і блоків `{% autoescape off %}` з HTML-шаблонів; впровадження заголовка `Content-Security-Policy`", "Автотест підтверджує екранування HTML-тегів; присутній CSP-заголовок"],
            ["P2 (Високий, 1 спринт)", "`R-11`: перебір логінів і `reset_token`", "Перехід на стандартний `PasswordResetTokenGenerator` (>= 128 біт), уніфікація повідомлень помилок і rate limiting (`django-axes` / Nginx)", "Однакові відповіді для різних логінів; блокування після N невдалих спроб"],
            ["P3 (Середній, планово)", "`R-14`: відсутність журналу аудиту", "Налаштування структурованого JSON-журналу безпеки в UTC для подій `403`, змін груп у `manage_groups`, видалень і входів", "Кожна подія `403` та зміна ролей фіксує `actor_id`, `action`, `target`, `ts`"],
            ["P3 (Середній, планово)", "`R-15`, `R-16`: квоти файлів і SMTP TLS", "Обмеження завантажень до 5 МБ (`DATA_UPLOAD_MAX_MEMORY_SIZE`, Nginx `client_max_body_size`) та увімкнення `EMAIL_USE_TLS = True` у продакшені", "Файли > 5 МБ відхиляються кодом `413`/`400`; SMTP працює поверх TLS"],
        ],
        col_widths_mm=[28, 34, 68, 45],
        font_pt=9.0,
    )

    add_h2(doc, "5.2. Інтеграція контролю захищеності в конвеєр CI/CD (DevSecOps)")
    add_p(
        doc,
        "Для запобігання повторній появі дефектів контролю доступу при подальшому розвитку системи "
        "рекомендовано закріпити використані інструменти як автоматичні ворота якості (Quality Gates) "
        "на кожен Pull Request у CI/CD:",
    )
    add_item(doc, "1. ", "Обов’язкове проходження регресійних тестів авторизації (`python manage.py test taskManager`) – будь-який `FAIL` блокує злиття гілки.")
    add_item(doc, "2. ", "Статичний аналіз `Semgrep` із проєктним набором `security/semgrep_rules.yml` та `Bandit -ll -x tests.py` – блокування при появі нових спрацювань рівня `ERROR` / `HIGH` / `MEDIUM`.")
    add_item(doc, "3. ", "Сканування секретів `Gitleaks` із конфігурацією `security/gitleaks.toml` як у `pre-commit` хуку розробника, так і в CI-завданні.")
    add_item(doc, "4. ", "Автоматична генерація `CycloneDX SBOM` і перевірка `pip-audit` під час складання релізного Docker-образа, а також дотримання командою правила `default deny` (кожен новий обробник починається з `@login_required`, перевірки об’єктних прав і використовує лише білий список `fields` у `ModelForm`).")


def build_conclusions_and_refs(doc):
    add_h1(doc, "ВИСНОВКИ", page_break=True)
    add_p(
        doc,
        "У результаті виконання розрахунково-графічної роботи проведено повний цикл оцінювання та "
        "підвищення захищеності вебзастосунку `django.nV` за профілем Варіанта 6 («контроль доступу»):",
    )
    add_item(doc, "1. ", "Розгорнуто ізольований Docker-стенд на `127.0.0.1:8000` (користувач `10001:10001`, `cap_drop: ALL`) із синтетичними даними. Інвентаризовано 7 активів, побудовано DFD-1 із межами довіри `TB1`–`TB3` та ідентифіковано 16 загроз за STRIDE (12 із CVSS v3.1 >= 7.0; 50% належать до порушень контролю доступу).")
    add_item(doc, "2. ", "Виконано сканування п’ятьма інструментами (`Bandit`, `Semgrep` + 7 власних правил, `pip-audit`, `CycloneDX 1.5 SBOM`, `Gitleaks` + правило `django-secret-key`). Ручний тріаж відокремив 8 хибних спрацювань SAST і 15 недосяжних CVE, підтвердив 11 класів дефектів коду та виявив критичні пропуски SAST (False Negatives) у логіці авторизації.")
    add_item(doc, "3. ", "Методом white-box із перевіркою на локальному стенді підтверджено 6 вразливостей контролю доступу (`V-01`–`V-06`, CVSS 7.5–9.8): підвищення привілеїв у `manage_groups`, Mass Assignment у `UserForm`, IDOR у профілях, проєктах і файлах, а також відкритий відлагоджувальний маршрут `tm_settings`.")
    add_item(doc, "4. ", "Впроваджено єдиний серверний шар авторизації, білий список полів реєстрації, захист CSRF та безпечну конфігурацію сесій. Результат 9 регресійних тестів покращився з `1 OK / 8 FAIL` до `9 OK / 0 FAIL`, а кількість істинних знахідок SAST і секретів зменшилася з 47 до 0 (−100%).")
    add_item(doc, "5. ", "Сформовано пріоритезований план усунення залишкових ризиків (`P1`–`P3`) на чолі з міграцією з EOL-версії `Django 1.8.3` на актуальну LTS-гілку та визначено набір DevSecOps Quality Gates для CI/CD-конвеєра.")

    add_h1(doc, "ПЕРЕЛІК ПОСИЛАНЬ", page_break=True)
    refs = [
        "Соколовський В. В. Безпека програмного забезпечення. Частина 1. Курс лекцій : навч. посіб. – Київ : КПІ ім. Ігоря Сікорського, 2026. – 15 лекцій.",
        "Соколовський В. В. Безпека програмного забезпечення. Частина 2. Лабораторний практикум : навч. посіб. – Київ : КПІ ім. Ігоря Сікорського, 2026. – 126 с.",
        "OWASP Top 10:2021 – A01:2021 Broken Access Control [Електронний ресурс]. – Режим доступу: https://owasp.org/Top10/A01_2021-Broken_Access_Control/",
        "OWASP Application Security Verification Standard (ASVS) v4.0.3 [Електронний ресурс]. – Режим доступу: https://owasp.org/www-project-application-security-verification-standard/",
        "Common Weakness Enumeration (CWE): CWE-200, CWE-269, CWE-352, CWE-639, CWE-798, CWE-862, CWE-915 [Електронний ресурс] / MITRE. – Режим доступу: https://cwe.mitre.org/",
        "Common Vulnerability Scoring System v3.1: Specification Document [Електронний ресурс] / FIRST. – Режим доступу: https://www.first.org/cvss/v3.1/specification-document",
        "ISO/IEC 27005:2022 Information security, cybersecurity and privacy protection – Guidance on managing information security risks.",
        "Security in Django – Django Documentation [Електронний ресурс] / Django Software Foundation. – Режим доступу: https://docs.djangoproject.com/en/stable/topics/security/",
        "NetSPI/django.nV – Purposefully Vulnerable Django Web Application [Електронний ресурс]. – Режим доступу: https://github.com/NetSPI/django.nV",
        "OWASP CycloneDX Software Bill of Materials Specification v1.5 [Електронний ресурс]. – Режим доступу: https://cyclonedx.org/specification/overview/",
    ]
    for idx, ref in enumerate(refs, 1):
        add_item(doc, f"{idx}. ", ref)


def _read_project_file(rel_path):
    full = os.path.join(ROOT_DIR, rel_path)
    with open(full, "r", encoding="utf-8") as fh:
        return fh.read()


def build_appendices(doc):
    # Bookmark _START_APPENDICES marks the exact first page of Appendices!
    add_h1(
        doc,
        "ДОДАТОК А. КОНФІГУРАЦІЯ ІЗОЛЬОВАНОГО СТЕНДА, DFD ТА ВЛАСНІ ПРАВИЛА АНАЛІЗУ",
        page_break=True,
        bookmark="_START_APPENDICES",
    )

    add_p(doc, "А.1. Конфігурація ізольованого контейнера (`Dockerfile` та `docker-compose.yml`):")
    add_code_block(
        doc,
        "# --- Dockerfile ---\n"
        + _read_project_file("Dockerfile").strip()
        + "\n\n# --- docker-compose.yml ---\n"
        + _read_project_file("docker-compose.yml").strip(),
        keep_together=False,
    )

    add_p(doc, "А.2. Власні правила статичного аналізатора Semgrep (`security/semgrep_rules.yml`) та сканера секретів Gitleaks (`security/gitleaks.toml`):")
    add_code_block(
        doc,
        _read_project_file(os.path.join("security", "semgrep_rules.yml")).strip()
        + "\n\n# --- security/gitleaks.toml ---\n"
        + _read_project_file(os.path.join("security", "gitleaks.toml")).strip(),
        keep_together=False,
    )

    add_p(doc, "А.3. Вихідний опис діаграми потоків даних DFD-1 у нотації Mermaid (`docs/stage1_threat_model/dfd.mmd`):")
    add_code_block(
        doc,
        _read_project_file(os.path.join("docs", "stage1_threat_model", "dfd.mmd")).strip(),
        keep_together=False,
    )

    add_h1(
        doc,
        "ДОДАТОК Б. СПЕЦИФІКАЦІЯ SBOM (CYCLONEDX 1.5) ТА ВИТЯГИ ЗІ ЗВІТІВ СКАНУВАННЯ",
        page_break=True,
    )
    add_p(doc, "Б.1. Згенерований перелік компонентів `reports/before/sbom.json` (формат CycloneDX 1.5):")
    sbom_short = (
        '{\n'
        '  "bomFormat": "CycloneDX",\n'
        '  "specVersion": "1.5",\n'
        '  "serialNumber": "urn:uuid:1ed77cd7-303e-415e-bcb4-b2584c6dd2b1",\n'
        '  "version": 1,\n'
        '  "components": [\n'
        '    {\n'
        '      "bom-ref": "requirements-L1",\n'
        '      "type": "library",\n'
        '      "name": "Django",\n'
        '      "version": "1.8.3",\n'
        '      "purl": "pkg:pypi/django@1.8.3",\n'
        '      "description": "requirements line 1: Django==1.8.3"\n'
        '    }\n'
        '  ]\n'
        '}'
    )
    add_code_block(doc, sbom_short, keep_together=True)

    add_p(doc, "Б.2. Витяги з логів регресійного тестування «до» (`reports/before/regression_tests_before.txt`) та «після» (`reports/after/regression_tests_after.txt`):")
    add_code_block(
        doc,
        "# --- ДО ВИПРАВЛЕНЬ (тег baseline-vulnerable): Ran 9 tests -> FAILED (failures=8) ---\n"
        "FAIL: test_v01_manage_groups_blocks_regular_user_post -> AssertionError: 200 != 403\n"
        "FAIL: test_v02_register_ignores_privileged_fields     -> AssertionError: True is not false\n"
        "FAIL: test_v03_profile_by_id_requires_auth_and_owner  -> AssertionError: 200 != 302\n"
        "FAIL: test_v04_project_delete_and_edit_enforce_access -> AssertionError: 302 != 403 / deleted via GET\n"
        "FAIL: test_v05_download_requires_auth_and_membership  -> AssertionError: 200 != 302\n"
        "FAIL: test_v06_tm_settings_restricted_to_superuser    -> AssertionError: 200 != 302\n"
        "FAIL: test_t07_task_and_note_idor_blocked             -> AssertionError: 200 != 403\n"
        "FAIL: test_t09_t12_security_settings_hardened         -> AssertionError: hardcoded SECRET_KEY\n"
        "OK:   test_v01_manage_groups_allows_admin_post        -> ok\n\n"
        "# --- ПІСЛЯ ВИПРАВЛЕНЬ (гілка master): Ran 9 tests in 0.715s -> OK ---\n"
        "test_t07_task_and_note_idor_blocked ... ok\n"
        "test_t09_t12_security_settings_hardened ... ok\n"
        "test_v01_manage_groups_allows_admin_post ... ok\n"
        "test_v01_manage_groups_blocks_regular_user_post ... ok\n"
        "test_v02_register_ignores_privileged_fields ... ok\n"
        "test_v03_profile_by_id_requires_auth_and_owner ... ok\n"
        "test_v04_project_delete_and_edit_enforce_access_and_post ... ok\n"
        "test_v05_download_requires_auth_and_project_membership ... ok\n"
        "test_v06_tm_settings_restricted_to_superuser ... ok\n"
        "Ran 9 tests in 0.715s — OK",
        keep_together=False,
    )

    add_h1(
        doc,
        "ДОДАТОК В. ЛІСТИНГ РЕГРЕСІЙНИХ ТЕСТІВ БЕЗПЕКИ ТА ВІДОМОСТІ ПРО РЕПОЗИТОРІЙ",
        page_break=True,
    )
    add_p(doc, "В.1. Контрольні Git-коміти локального репозиторію проєкту `rgr-bpz-var6`:")
    add_table(
        doc,
        "Таблиця В.1 – Основні етапи та коміти Git-репозиторію аудиту",
        ["Етап роботи", "Коміт / Git-тег", "Зміст зафіксованих артефактів"],
        [
            ["Етап 1 (Стенд і модель загроз)", "`f36bad4`, `455eaa2`", "Ізольований Docker-стенд `django.nV`, `dfd.mmd`, `scoring.py`, модель загроз STRIDE"],
            ["Етап 2 (Автоматизований аналіз)", "`098760c`", "`Dockerfile.scanners`, `semgrep_rules.yml`, `gitleaks.toml`, звіти `reports/before/`"],
            ["Етап 3 (Базовий вразливий зріз)", "`eda3a69` (`baseline-vulnerable`)", "Ручна верифікація вразливостей контролю доступу `V-01`–`V-06`"],
            ["Етап 4 (Виправлення й автотести)", "`1aadce2`", "Патчі авторизації у `views.py`/`forms.py`/`settings.py`, 9 тестів `tests.py`, `reports/after/`"],
            ["Етап 5 (Рекомендації та знімки)", "`7388f6c`, `73fe58f`", "План усунення залишкових ризиків `P1`–`P3`, CI/CD Quality Gates, доказові знімки стенда"],
        ],
        col_widths_mm=[46, 40, 89],
        font_pt=9.2,
    )

    add_p(doc, "В.2. Повний вихідний код регресійних тестів `app/taskManager/tests.py`:")
    add_code_block(
        doc,
        _read_project_file(os.path.join("app", "taskManager", "tests.py")).strip(),
        keep_together=False,
    )


def main():
    doc = docx.Document(BACKUP_DOCX)
    trim_after_title_page(doc)
    configure_styles(doc)
    configure_page_and_header(doc)

    add_toc_page(doc)
    build_intro(doc)
    build_section1(doc)
    build_section2(doc)
    build_section3(doc)
    build_section4(doc)
    build_section5(doc)
    build_conclusions_and_refs(doc)
    build_appendices(doc)

    doc.save(OUT_DOCX)
    print("Successfully built:", OUT_DOCX)


if __name__ == "__main__":
    main()
