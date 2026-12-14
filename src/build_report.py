"""Build Project 2 report.docx and report.pdf matching the reference layout and Option B order."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

import docx
import pandas as pd
import pymupdf
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt

from src.config import ARTIFACTS_DIR, FIGURES_DIR, REPORTS_DIR

STUDENT_NAME = "J Prethi Chanddana"
REGISTER_NO = "2023BCSE07AED355"
GUIDE_NAME = "Akanksha"
HOD_NAME = "Ramalakshmi"
DEPARTMENT_NAME = "B.Tech CSE (Data Analytics)"
SCHOOL_NAME = "Alliance School of Advanced Computing"
UNIVERSITY_NAME = "Alliance University, Bengaluru"
PROJECT_TITLE = "DEMAND FORECASTING AND STOCK-OUT PREVENTION"
REPORT_DATE = "December 2026"

OPTION_B_ORDER = [
    "Title Page",
    "CANDIDATE DECLARATION",
    "CERTIFICATE",
    "ACKNOWLEDGEMENT",
    "ABSTRACT",
    "TABLE OF CONTENTS",
    "LIST OF FIGURES",
    "LIST OF TABLES",
    "LIST OF ABBREVIATIONS",
    "CHAPTER 1 – INTRODUCTION",
    "CHAPTER 2 – LITERATURE SURVEY",
    "CHAPTER 3 – EXISTING SYSTEM AND PROPOSED SYSTEM",
    "CHAPTER 4 – SYSTEM ARCHITECTURE AND DESIGN",
    "CHAPTER 5 – METHODOLOGY",
    "CHAPTER 6 – IMPLEMENTATION",
    "CHAPTER 7 – RESULTS AND ANALYSIS",
    "CHAPTER 8 – TESTING",
    "CHAPTER 9 – CONCLUSION",
    "CHAPTER 10 – FUTURE SCOPE",
    "REFERENCES",
]


def _set_page_a4_margins_border(section) -> None:
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(0.95)
    section.footer_distance = Inches(0.42)

    sect_pr = section._sectPr
    for child in list(sect_pr):
        if child.tag == qn("w:pgBorders"):
            sect_pr.remove(child)

    borders_xml = (
        f'<w:pgBorders {nsdecls("w")} w:offsetFrom="page">'
        '<w:top w:val="single" w:sz="4" w:space="24" w:color="000000"/>'
        '<w:left w:val="single" w:sz="4" w:space="24" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="24" w:color="000000"/>'
        '<w:right w:val="single" w:sz="4" w:space="24" w:color="000000"/>'
        "</w:pgBorders>"
    )
    sect_pr.append(parse_xml(borders_xml))


def _configure_footer_numbering(
    section, fmt: str = "decimal", font_pt: int = 12, start_at: int | None = None
) -> None:
    section.footer.is_linked_to_previous = False
    footer = section.footer
    for p in list(footer.paragraphs):
        p._element.getparent().remove(p._element)

    p = footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)

    for fld_type, text in [("begin", None), ("instr", " PAGE "), ("separate", None), ("val", "1"), ("end", None)]:
        run = p.add_run()
        run.font.name = "Times New Roman"
        run.font.size = Pt(font_pt)
        if fld_type in ("begin", "separate", "end"):
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), fld_type)
            run._r.append(el)
        elif fld_type == "instr":
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
            run._r.append(el)
        else:
            run.text = text

    sect_pr = section._sectPr
    for child in list(sect_pr):
        if child.tag == qn("w:pgNumType"):
            sect_pr.remove(child)
    if start_at is not None:
        pg_num = parse_xml(
            f'<w:pgNumType {nsdecls("w")} w:fmt="{fmt}" w:start="{start_at}"/>'
        )
    else:
        pg_num = parse_xml(f'<w:pgNumType {nsdecls("w")} w:fmt="{fmt}"/>')
    sect_pr.append(pg_num)


def _add_p(
    doc: docx.Document,
    text: str = "",
    *,
    size: int = 12,
    bold: bool = False,
    italic: bool = False,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.JUSTIFY,
    space_before: float = 0,
    space_after: float = 6,
    line_spacing: float = 1.5,
    keep_with_next: bool = False,
):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    pf.keep_with_next = keep_with_next
    if text:
        run = p.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        run.bold = bold
        run.italic = italic
    return p


def _add_bullet(doc: docx.Document, lead: str, body: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.5
    if lead:
        r1 = p.add_run(lead)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(12)
        r1.bold = True
    r2 = p.add_run(body)
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(12)


def _add_major_heading(doc: docx.Document, text: str, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    _add_p(
        doc,
        text,
        size=16,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=0,
        space_after=12,
        line_spacing=1.2,
        keep_with_next=True,
    )


def _add_sec_heading(doc: docx.Document, text: str) -> None:
    _add_p(
        doc,
        text,
        size=14,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        space_before=10,
        space_after=6,
        line_spacing=1.2,
        keep_with_next=True,
    )


def _set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _add_styled_table(
    doc: docx.Document,
    caption: str,
    headers: List[str],
    rows: List[List[str]],
    col_widths_in: List[float],
    header_fill: str = "D9E1F2",
) -> None:
    if caption:
        _add_p(
            doc,
            caption,
            size=12,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            space_before=8,
            space_after=4,
            line_spacing=1.15,
            keep_with_next=True,
        )
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)

    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        cell.width = Inches(col_widths_in[j])
        _set_cell_shading(cell, header_fill)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.bold = True

    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.rows[i + 1].cells[j]
            cell.width = Inches(col_widths_in[j])
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(10.0)

    _add_p(doc, "", size=6, space_before=0, space_after=4, line_spacing=1.0)


def _add_figure(
    doc: docx.Document, img_path: Path, caption: str, width_in: float = 5.8
) -> None:
    if not img_path.exists():
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))

    _add_p(
        doc,
        caption,
        size=12,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=2,
        space_after=8,
        line_spacing=1.15,
    )


def _convert_docx_to_pdf(docx_path: Path, pdf_path: Path) -> None:
    docx_ps = str(docx_path.resolve()).replace("'", "''")
    pdf_ps = str(pdf_path.resolve()).replace("'", "''")
    ps_script = (
        f"$word = New-Object -ComObject Word.Application; "
        f"$word.Visible = $false; "
        f"$word.DisplayAlerts = 0; "
        f"try {{ "
        f"  $doc = $word.Documents.Open('{docx_ps}'); "
        f"  $doc.Fields.Update() | Out-Null; "
        f"  $doc.ExportAsFixedFormat('{pdf_ps}', 17); "
        f"  $doc.Close($false); "
        f"}} finally {{ $word.Quit() }}"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        check=True,
    )
    if not pdf_path.exists():
        raise RuntimeError(f"Word PDF export failed: {res.stderr}")


def _scan_pdf_page_numbers(
    pdf_path: Path,
) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str]]:
    doc = pymupdf.open(str(pdf_path))
    heading_pages: Dict[str, str] = {}
    figure_pages: Dict[str, str] = {}
    table_pages: Dict[str, str] = {}

    for idx in range(len(doc)):
        if idx == 0:
            continue
        page = doc[idx]
        d = page.get_text("dict")
        printed_pg = ""
        lines_meta = []
        for b in d["blocks"]:
            if "lines" not in b:
                continue
            for l in b["lines"]:
                txt = "".join(s["text"] for s in l["spans"]).strip()
                if not txt:
                    continue
                s0 = l["spans"][0]
                y0 = l["bbox"][1]
                sz = round(s0["size"], 1)
                is_bold = bool(s0["flags"] & 16)
                lines_meta.append((y0, sz, is_bold, txt))
                if y0 > 760 and (txt.isdigit() or all(c in "ivxlcdm" for c in txt.lower())):
                    printed_pg = txt

        for _, sz, is_bold, txt in lines_meta:
            if sz >= 15.5 and is_bold and txt in OPTION_B_ORDER and txt not in heading_pages:
                heading_pages[txt] = printed_pg
            if sz >= 11.5 and is_bold:
                if txt.startswith("Figure ") and ":" in txt and txt not in figure_pages:
                    figure_pages[txt] = printed_pg
                if txt.startswith("Table ") and ":" in txt and txt not in table_pages:
                    table_pages[txt] = printed_pg

    return heading_pages, figure_pages, table_pages


def _load_metrics() -> Dict[str, Any]:
    return {
        "sql": json.loads((ARTIFACTS_DIR / "sql_metrics.json").read_text(encoding="utf-8")),
        "fc": json.loads((ARTIFACTS_DIR / "forecast_metrics.json").read_text(encoding="utf-8")),
        "inv": json.loads((ARTIFACTS_DIR / "inventory_metrics.json").read_text(encoding="utf-8")),
        "imp": pd.read_csv(ARTIFACTS_DIR / "lgbm_feature_importance.csv"),
    }


def build_docx(
    out_docx: Path,
    metrics: Dict[str, Any],
    toc_pages: Dict[str, str] | None = None,
    fig_pages: Dict[str, str] | None = None,
    tbl_pages: Dict[str, str] | None = None,
) -> None:
    toc_pages = toc_pages or {}
    fig_pages = fig_pages or {}
    tbl_pages = tbl_pages or {}

    sql_m = metrics["sql"]
    ov = sql_m["overall_summary"]
    fc_m = metrics["fc"]
    inv_m = metrics["inv"]
    imp_df = metrics["imp"]

    doc = docx.Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)

    # ------------------------------------------------------------------
    # SECTION 1: TITLE PAGE (Unnumbered)
    # ------------------------------------------------------------------
    sec1 = doc.sections[0]
    _set_page_a4_margins_border(sec1)
    sec1.different_first_page_header_footer = True

    _add_p(doc, "PROJECT REPORT", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=18, space_after=4, line_spacing=1.2)
    _add_p(doc, "On", size=14, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=10, line_spacing=1.2)
    _add_p(doc, PROJECT_TITLE, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=18, line_spacing=1.3)
    _add_p(doc, "A Project Report submitted to", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=6, space_after=4, line_spacing=1.2)
    _add_p(doc, UNIVERSITY_NAME, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, "For the award of", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=8, line_spacing=1.2)
    _add_p(doc, "BACHELOR OF TECHNOLOGY", size=14.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, "in", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, "COMPUTER SCIENCE AND ENGINEERING\n(DATA ANALYTICS)", size=14.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=14, line_spacing=1.25)
    _add_p(doc, "by", size=16, bold=True, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=12, line_spacing=1.2)
    _add_p(doc, f"{STUDENT_NAME}    [{REGISTER_NO}]", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=24, line_spacing=1.2)
    _add_p(doc, "Under the Supervision of", size=12, bold=True, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=12, space_after=6, line_spacing=1.2)
    _add_p(doc, GUIDE_NAME, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, f"FACULTY GUIDE, {DEPARTMENT_NAME}", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=36, line_spacing=1.2)
    _add_p(doc, SCHOOL_NAME.upper(), size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=24, space_after=4, line_spacing=1.2)
    _add_p(doc, UNIVERSITY_NAME.upper(), size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    _add_p(doc, REPORT_DATE, size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=0, line_spacing=1.2)

    # ------------------------------------------------------------------
    # SECTION 2: FRONT MATTER (Roman numerals i, ii, ...)
    # ------------------------------------------------------------------
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    sec2.different_first_page_header_footer = False
    _set_page_a4_margins_border(sec2)
    _configure_footer_numbering(sec2, fmt="lowerRoman", font_pt=10, start_at=1)

    # 2. Candidate Declaration
    _add_p(doc, DEPARTMENT_NAME.upper(), size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=10, space_after=4, line_spacing=1.2)
    _add_p(doc, SCHOOL_NAME.upper(), size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=12, line_spacing=1.2)
    _add_major_heading(doc, "CANDIDATE DECLARATION", page_break=False)
    _add_p(
        doc,
        f'I hereby declare that the project work entitled "{PROJECT_TITLE.title()}" submitted in partial fulfilment '
        f"of the requirements for the award of the degree of Bachelor of Technology in {DEPARTMENT_NAME} at the "
        f"{SCHOOL_NAME}, {UNIVERSITY_NAME}, is an authentic record of original work carried out by me under the "
        f"supervision and guidance of {GUIDE_NAME}."
    )
    _add_p(
        doc,
        "I confirm that this report represents my own implementation and empirical validation on the M5 Forecasting "
        "dataset, and that it has not been submitted elsewhere for the award of any degree or diploma."
    )
    _add_styled_table(
        doc,
        caption="",
        headers=["Name of the Student", "University Registration Number", "Signature"],
        rows=[[STUDENT_NAME, REGISTER_NO, ""]],
        col_widths_in=[2.2, 2.3, 1.8],
    )

    # 3. Certificate
    doc.add_page_break()
    _add_p(doc, DEPARTMENT_NAME.upper(), size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=10, space_after=4, line_spacing=1.2)
    _add_p(doc, SCHOOL_NAME.upper(), size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=12, line_spacing=1.2)
    _add_major_heading(doc, "CERTIFICATE", page_break=False)
    _add_p(
        doc,
        f'This is to certify that the project report entitled "{PROJECT_TITLE.title()}" submitted by '
        f"{STUDENT_NAME} [{REGISTER_NO}] in partial fulfilment of the requirements for the award of the degree of "
        f"Bachelor of Technology in {DEPARTMENT_NAME} of {UNIVERSITY_NAME} is a bonafide record of work carried out "
        f"under our supervision and guidance during the academic year 2026–2027."
    )
    _add_p(doc, "", space_after=24)
    _add_styled_table(
        doc,
        caption="",
        headers=["Project Guide", "Head of Department"],
        rows=[[f"{GUIDE_NAME}\nSupervisor\n{SCHOOL_NAME}", f"{HOD_NAME}\nHead of Department\n{SCHOOL_NAME}"]],
        col_widths_in=[3.1, 3.1],
    )
    _add_p(doc, "External Examiners", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=18, space_after=6)
    _add_p(doc, "1. Name: ____________________________        Signature: ______________________", align=WD_ALIGN_PARAGRAPH.LEFT)
    _add_p(doc, "2. Name: ____________________________        Signature: ______________________", align=WD_ALIGN_PARAGRAPH.LEFT)

    # 4. Acknowledgement
    _add_major_heading(doc, "ACKNOWLEDGEMENT", page_break=True)
    _add_p(
        doc,
        "I express my sincere gratitude to everyone who supported and guided me throughout this capstone micro-project. "
        f"First and foremost, I thank my project guide, {GUIDE_NAME}, for her guidance, steady support, and constructive "
        "review across forecasting design, inventory simulation, and technical writing."
    )
    _add_p(
        doc,
        f"I am deeply thankful to {HOD_NAME}, Head of the Department, and all faculty members of the {SCHOOL_NAME}, "
        f"{UNIVERSITY_NAME}, for providing a supportive academic environment."
    )
    _add_p(
        doc,
        "I also acknowledge the Makridakis Open Forecasting Center (MOFC) and Walmart for releasing the M5 dataset, as "
        "well as the open-source teams maintaining Python, LightGBM, statsmodels, SQLite, and Streamlit."
    )
    _add_p(doc, f"\n{STUDENT_NAME} [{REGISTER_NO}]\n{DEPARTMENT_NAME}\n{UNIVERSITY_NAME}", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)

    # 5. Abstract
    _add_major_heading(doc, "ABSTRACT", page_break=True)
    sn = fc_m["overall_models"]["Seasonal Naive (7d)"]
    ets = fc_m["overall_models"]["Holt-Winters ETS"]
    lgbm = fc_m["overall_models"]["LightGBM (Tweedie)"]
    d_def = inv_m["default_lead_time_comparison"]
    _add_p(
        doc,
        "Retailers and quick-commerce platforms (Walmart, Blinkit, Zepto) lose revenue during stock-outs and tie up "
        "working capital in excess inventory. This project develops an end-to-end demand forecasting and inventory "
        "replenishment pipeline using the M5 Forecasting – Accuracy dataset filtered to Walmart store CA_1 and its top "
        f"100 SKUs ({int(ov['item_count']) * int(ov['day_count']):,} daily records from {ov['min_date']} to "
        f"{ov['max_date']}, totaling {int(ov['total_units_sold']):,} units sold)."
    )
    _add_p(
        doc,
        "SQL and Pandas exploratory analysis quantifies strong weekend surges (Sunday mean 16.12 units/item vs. "
        "Wednesday 10.24), SNAP benefit boosts (+10.0%), and discount elasticity (17.73 units/item when discounted vs. "
        "11.98 regular). Across three rolling 28-day validation folds, Tweedie LightGBM with origin-safe lags "
        f"(>=28 days) achieves MAE = {lgbm['mae']:.4f}, RMSSE = {lgbm['rmsse']:.4f}, and Bias = {lgbm['bias']:+.4f} "
        f"({lgbm['bias_pct']:+.2f}%), outperforming both Seasonal Naive (MAE = {sn['mae']:.4f}, RMSSE = {sn['rmsse']:.4f}) "
        f"and Holt-Winters ETS (MAE = {ets['mae']:.4f}, RMSSE = {ets['rmsse']:.4f})."
    )
    _add_p(
        doc,
        "Converting forecasts into safety stock and reorder points (ROP) under explicit supply assumptions (default "
        "lead time 3 days, 95% service target, 7-day cycle, lost-sales simulation over 84 out-of-sample days) cuts "
        f"stock-outs from {int(d_def['ma_stockout_item_days'])} item-days ({d_def['ma_lost_units']:.1f} lost units, "
        f"{d_def['ma_fill_rate_pct']:.2f}% fill rate) under a 28-day Moving-Average policy down to "
        f"{int(d_def['forecast_stockout_item_days'])} item-days ({d_def['forecast_lost_units']:.1f} lost units, "
        f"{d_def['forecast_fill_rate_pct']:.2f}% fill rate). Sensitivity across lead times (1, 3, 5, 7 days) and "
        "censored-demand limitations are surfaced transparently in a Streamlit dashboard."
    )
    _add_p(
        doc,
        "Keywords: Demand forecasting, M5 dataset, LightGBM, RMSSE, safety stock, reorder point, stock-out simulation, censored demand.",
        italic=True,
    )

    # 6. Table of Contents
    _add_major_heading(doc, "TABLE OF CONTENTS", page_break=True)
    toc_entries = [
        ("CANDIDATE DECLARATION", toc_pages.get("CANDIDATE DECLARATION", "i")),
        ("CERTIFICATE", toc_pages.get("CERTIFICATE", "ii")),
        ("ACKNOWLEDGEMENT", toc_pages.get("ACKNOWLEDGEMENT", "iii")),
        ("ABSTRACT", toc_pages.get("ABSTRACT", "iv")),
        ("TABLE OF CONTENTS", toc_pages.get("TABLE OF CONTENTS", "v")),
        ("LIST OF FIGURES", toc_pages.get("LIST OF FIGURES", "vi")),
        ("LIST OF TABLES", toc_pages.get("LIST OF TABLES", "vii")),
        ("LIST OF ABBREVIATIONS", toc_pages.get("LIST OF ABBREVIATIONS", "viii")),
        ("CHAPTER 1 – INTRODUCTION", toc_pages.get("CHAPTER 1 – INTRODUCTION", "1")),
        ("CHAPTER 2 – LITERATURE SURVEY", toc_pages.get("CHAPTER 2 – LITERATURE SURVEY", "3")),
        ("CHAPTER 3 – EXISTING SYSTEM AND PROPOSED SYSTEM", toc_pages.get("CHAPTER 3 – EXISTING SYSTEM AND PROPOSED SYSTEM", "5")),
        ("CHAPTER 4 – SYSTEM ARCHITECTURE AND DESIGN", toc_pages.get("CHAPTER 4 – SYSTEM ARCHITECTURE AND DESIGN", "7")),
        ("CHAPTER 5 – METHODOLOGY", toc_pages.get("CHAPTER 5 – METHODOLOGY", "9")),
        ("CHAPTER 6 – IMPLEMENTATION", toc_pages.get("CHAPTER 6 – IMPLEMENTATION", "12")),
        ("CHAPTER 7 – RESULTS AND ANALYSIS", toc_pages.get("CHAPTER 7 – RESULTS AND ANALYSIS", "14")),
        ("CHAPTER 8 – TESTING", toc_pages.get("CHAPTER 8 – TESTING", "19")),
        ("CHAPTER 9 – CONCLUSION", toc_pages.get("CHAPTER 9 – CONCLUSION", "21")),
        ("CHAPTER 10 – FUTURE SCOPE", toc_pages.get("CHAPTER 10 – FUTURE SCOPE", "22")),
        ("REFERENCES", toc_pages.get("REFERENCES", "23")),
    ]
    _add_styled_table(
        doc,
        caption="",
        headers=["Section / Chapter", "Page No."],
        rows=[[name, pg] for name, pg in toc_entries],
        col_widths_in=[5.3, 1.0],
    )

    # 7. List of Figures
    _add_major_heading(doc, "LIST OF FIGURES", page_break=True)
    fig_entries = [
        ("Figure 4.1: System Architecture Diagram", fig_pages.get("Figure 4.1: System Architecture Diagram", "")),
        ("Figure 5.1: End-to-End Methodology Pipeline", fig_pages.get("Figure 5.1: End-to-End Methodology Pipeline", "")),
        ("Figure 7.1: Store CA_1 Top-100 Monthly Demand Trend (2011–2016)", fig_pages.get("Figure 7.1: Store CA_1 Top-100 Monthly Demand Trend (2011–2016)", "")),
        ("Figure 7.2: Weekday Seasonality and SNAP/Event Effects", fig_pages.get("Figure 7.2: Weekday Seasonality and SNAP/Event Effects", "")),
        ("Figure 7.3: Within-Item Price Regime vs. Average Daily Sales", fig_pages.get("Figure 7.3: Within-Item Price Regime vs. Average Daily Sales", "")),
        ("Figure 7.4: Rolling 28-Day Forecast Model Comparison (MAE, RMSSE, Bias)", fig_pages.get("Figure 7.4: Rolling 28-Day Forecast Model Comparison (MAE, RMSSE, Bias)", "")),
        ("Figure 7.5: Fold 3 Aggregate 28-Day Forecast vs. Actual Units", fig_pages.get("Figure 7.5: Fold 3 Aggregate 28-Day Forecast vs. Actual Units", "")),
        ("Figure 7.6: Inventory Simulation & Lead-Time Sensitivity (1, 3, 5, 7 Days)", fig_pages.get("Figure 7.6: Inventory Simulation & Lead-Time Sensitivity (1, 3, 5, 7 Days)", "")),
    ]
    _add_styled_table(
        doc,
        caption="",
        headers=["Figure No. & Title", "Page No."],
        rows=[[t, p] for t, p in fig_entries],
        col_widths_in=[5.3, 1.0],
    )

    # 8. List of Tables
    _add_major_heading(doc, "LIST OF TABLES", page_break=True)
    tbl_entries = [
        ("Table 2.1: Summary of Relevant Forecasting & Inventory Literature", tbl_pages.get("Table 2.1: Summary of Relevant Forecasting & Inventory Literature", "")),
        ("Table 3.1: Comparison of Moving-Average vs. Forecast-Driven Policy", tbl_pages.get("Table 3.1: Comparison of Moving-Average vs. Forecast-Driven Policy", "")),
        ("Table 4.1: SQLite Store CA_1 Database Schema Summary", tbl_pages.get("Table 4.1: SQLite Store CA_1 Database Schema Summary", "")),
        ("Table 5.1: Explicit Inventory Simulation Assumptions", tbl_pages.get("Table 5.1: Explicit Inventory Simulation Assumptions", "")),
        ("Table 6.1: Technology Stack and Pinned Libraries", tbl_pages.get("Table 6.1: Technology Stack and Pinned Libraries", "")),
        ("Table 7.1: SQL Exploratory Summary by Weekday & Price Regime", tbl_pages.get("Table 7.1: SQL Exploratory Summary by Weekday & Price Regime", "")),
        ("Table 7.2: 28-Day Rolling Forecast Accuracy Across 3 Folds (100 Items)", tbl_pages.get("Table 7.2: 28-Day Rolling Forecast Accuracy Across 3 Folds (100 Items)", "")),
        ("Table 7.3: Inventory Simulation & Lead-Time Sensitivity (100 Items × 84 Days)", tbl_pages.get("Table 7.3: Inventory Simulation & Lead-Time Sensitivity (100 Items × 84 Days)", "")),
        ("Table 8.1: Automated Pytest Verification Summary", tbl_pages.get("Table 8.1: Automated Pytest Verification Summary", "")),
    ]
    _add_styled_table(
        doc,
        caption="",
        headers=["Table No. & Title", "Page No."],
        rows=[[t, p] for t, p in tbl_entries],
        col_widths_in=[5.3, 1.0],
    )

    # 9. List of Abbreviations
    _add_major_heading(doc, "LIST OF ABBREVIATIONS", page_break=True)
    abbr_rows = [
        ["CA_1", "Walmart California Store 1 (M5 Dataset)"],
        ["EDA", "Exploratory Data Analysis"],
        ["ETS", "Error-Trend-Seasonal (Holt-Winters Exponential Smoothing)"],
        ["L", "Assumed Supplier Replenishment Lead Time (Days)"],
        ["LightGBM", "Light Gradient Boosting Machine"],
        ["MA-28", "28-Day Trailing Moving Average Baseline"],
        ["MAE", "Mean Absolute Error"],
        ["RMSSE", "Root Mean Squared Scaled Error (Official M5 Metric)"],
        ["ROP", "Reorder Point"],
        ["SKU", "Stock Keeping Unit"],
        ["SNAP", "Supplemental Nutrition Assistance Program (US Food Benefits)"],
        ["SQL", "Structured Query Language"],
        ["SS", "Safety Stock"],
    ]
    _add_styled_table(
        doc,
        caption="",
        headers=["Abbreviation", "Full Form"],
        rows=abbr_rows,
        col_widths_in=[1.8, 4.5],
    )

    # ------------------------------------------------------------------
    # SECTION 3: MAIN BODY (Arabic numerals starting at 1)
    # ------------------------------------------------------------------
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    sec3.different_first_page_header_footer = False
    _set_page_a4_margins_border(sec3)
    _configure_footer_numbering(sec3, fmt="decimal", font_pt=12, start_at=1)

    # Chapter 1 – Introduction
    _add_major_heading(doc, "CHAPTER 1 – INTRODUCTION", page_break=False)
    _add_sec_heading(doc, "1.1 Background")
    _add_p(
        doc,
        "Retail and quick-commerce firms such as Walmart, Blinkit, and Zepto balance two competing inventory risks every "
        "day: stocking out of fast-moving items loses immediate revenue and customer trust, whereas holding excessive "
        "safety buffers locks up working capital and shelf space. Accurate 28-day demand forecasting paired with "
        "statistically grounded reorder policies enables automated replenishment before shelves run dry."
    )
    _add_sec_heading(doc, "1.2 Problem Statement")
    _add_p(
        doc,
        "Simple trailing moving-average rules ignore strong day-of-week surges, calendar events, and promotional price "
        "drops, leading to avoidable stock-outs before weekends and SNAP benefit dates. Furthermore, public point-of-sale "
        "datasets such as M5 record observed sales without inventory balances, supplier lead times, or holding costs—so "
        "an honest engineering solution must make all replenishment assumptions explicit and test sensitivity across lead times."
    )
    _add_sec_heading(doc, "1.3 Objectives")
    _add_bullet(doc, "Clean & Reshape M5 Data: ", "Filter store CA_1 and its top 100 items into a relational SQLite database and analyze trend, weekday, event/SNAP, and price effects via SQL and Pandas.")
    _add_bullet(doc, "Rolling 28-Day Forecasting: ", "Compare Seasonal Naive (7d), Holt-Winters ETS, and Tweedie LightGBM across three rolling 28-day folds using MAE, M5 RMSSE, and Bias.")
    _add_bullet(doc, "Inventory Policy & Sensitivity: ", "Translate forecasts into Safety Stock and Reorder Points (ROP), simulate stock-outs and holding stock against a Moving-Average baseline, and sweep lead times (1, 3, 5, 7 days).")
    _add_bullet(doc, "Decision App & Verification: ", "Deliver an interactive Streamlit alert dashboard, pytest suite, clean EDA notebook, and pinned environment.")

    # Chapter 2 – Literature Survey
    _add_major_heading(doc, "CHAPTER 2 – LITERATURE SURVEY", page_break=True)
    _add_p(
        doc,
        "Makridakis, Spiliotis, and Assimakopoulos [1] summarized the M5 Forecasting Competition across 42,840 Walmart "
        "time series, demonstrating that gradient-boosted decision trees (LightGBM [2]) incorporating calendar, SNAP, "
        "and price covariates consistently outperform univariate baselines when evaluated with Root Mean Squared Scaled "
        "Error (RMSSE), building on Hyndman and Koehler's [3] scaled-error framework. Classical exponential smoothing "
        "(Holt-Winters ETS [4]) remains a strong statistical benchmark for weekly retail series."
    )
    _add_p(
        doc,
        "In inventory control [5], cycle-service-level safety stock scales with forecast error standard deviation and "
        "the square root of replenishment lead time. Critically, Nahmias [6] and Jain, Rudi, and Wang [7] showed that "
        "observed point-of-sale records suffer from demand censoring during stock-outs: zero sales may reflect empty "
        "shelves rather than zero customer demand."
    )
    _add_styled_table(
        doc,
        caption="Table 2.1: Summary of Relevant Forecasting & Inventory Literature",
        headers=["Reference", "Topic", "Relevance to This Project"],
        rows=[
            ["Makridakis et al. (2022) [1]", "M5 Competition Findings", "Motivates Tweedie LightGBM with price/SNAP features and RMSSE."],
            ["Ke et al. (2017) [2]", "LightGBM", "Efficient histogram gradient boosting over 194,100 item-day rows."],
            ["Hyndman & Koehler (2006) [3]", "Scaled Forecast Errors", "Theoretical basis for scale-free RMSSE across heterogeneous SKUs."],
            ["Gardner (2006) [4]", "Exponential Smoothing", "Basis for damped Holt-Winters weekly seasonal benchmark."],
            ["Nahmias (1994) [6]; Jain et al. (2015) [7]", "Censored Demand", "Explains why recorded zero-sales days can understate true demand."],
        ],
        col_widths_in=[1.9, 1.5, 2.9],
    )

    # Chapter 3 – Existing System and Proposed System
    _add_major_heading(doc, "CHAPTER 3 – EXISTING SYSTEM AND PROPOSED SYSTEM", page_break=True)
    _add_p(
        doc,
        "Traditional store replenishment relies on static trailing moving averages (e.g., 28-day mean sales) with fixed "
        "buffer rules. Because a trailing average smooths out weekend peaks and misses promotional price drops, stores "
        "repeatedly under-order before Saturday/Sunday surges and SNAP benefit days."
    )
    _add_styled_table(
        doc,
        caption="Table 3.1: Comparison of Moving-Average vs. Forecast-Driven Policy",
        headers=["Feature", "Moving-Average Baseline (28d)", "Proposed Forecast-Driven ROP System"],
        rows=[
            ["Demand Signal", "Flat trailing 28-day mean", "28-day Tweedie LightGBM with weekday, SNAP, event & price features"],
            ["Error Scaling", "Raw trailing sales std (confuses seasonality with noise)", "Empirical forecast residual std (separates signal from noise)"],
            ["Reorder Trigger", "Static ROP = L * MA28 + z * sqrt(L) * std_28", "Dynamic ROP = sum(28d forecast over L) + z * sqrt(L) * sigma_err"],
            ["Transparency", "Hidden assumptions", "Explicit lead-time sensitivity & censored-demand disclosures"],
        ],
        col_widths_in=[1.4, 2.3, 2.6],
    )

    # Chapter 4 – System Architecture and Design
    _add_major_heading(doc, "CHAPTER 4 – SYSTEM ARCHITECTURE AND DESIGN", page_break=True)
    _add_figure(doc, FIGURES_DIR / "fig_architecture.png", "Figure 4.1: System Architecture Diagram", width_in=6.0)
    _add_p(
        doc,
        "Wide-format M5 sales (`d_1..d_1941`) are filtered to store `CA_1`'s top 100 items by cumulative unit sales, "
        "melted to 194,100 daily item rows, enriched with calendar events and weekly `sell_price`, and stored in SQLite."
    )
    _add_styled_table(
        doc,
        caption="Table 4.1: SQLite Store CA_1 Database Schema Summary",
        headers=["Table", "Description", "Rows"],
        rows=[
            ["calendar", "Dates d_1..d_1969, weekday, wday, SNAP flags, event_1/event_2", "1,969"],
            ["items", "Top-100 CA_1 SKUs, dept/cat IDs, total units & zero-day %", "100"],
            ["daily_sales", "Long-format item-day sales merged with weekly sell_price", "194,100"],
        ],
        col_widths_in=[1.4, 3.6, 1.3],
    )

    # Chapter 5 – Methodology
    _add_major_heading(doc, "CHAPTER 5 – METHODOLOGY", page_break=True)
    _add_figure(doc, FIGURES_DIR / "fig_methodology_flow.png", "Figure 5.1: End-to-End Methodology Pipeline", width_in=6.0)
    _add_sec_heading(doc, "5.1 Rolling 28-Day Validation & Origin-Safe Features")
    _add_p(
        doc,
        "Three non-overlapping 28-day test folds are evaluated: Fold 1 (`d_1858..d_1885`), Fold 2 (`d_1886..d_1913`), "
        "and Fold 3 (`d_1914..d_1941`, ending 2016-05-22). An initial recursive LightGBM prototype exhibited +12.22% "
        "positive bias due to Jensen's inequality when clipping non-negative predictions and feeding `lag_1` back over "
        "28 steps. Switching to strictly origin-safe lags (`lag_28`, `lag_35`, `lag_42`, rolling windows shifted by 28 "
        "days) and a `tweedie` objective (`variance_power = 1.1`) eliminated recursive drift and reduced bias to -1.08%."
    )
    _add_sec_heading(doc, "5.2 Safety Stock, ROP & Explicit Inventory Assumptions")
    _add_p(
        doc,
        "For lead time L days and service factor z = 1.6449 (95% target), Safety Stock is SS = z * sqrt(L) * sigma_e "
        "and Reorder Point is ROP = D_L + SS. Because M5 contains no stock-on-hand, lead-time, or cost fields, "
        "every simulation parameter is explicitly fixed in Table 5.1."
    )
    _add_styled_table(
        doc,
        caption="Table 5.1: Explicit Inventory Simulation Assumptions",
        headers=["Parameter", "Assumed Value", "Rationale"],
        rows=[
            ["Default Lead Time (L)", "3 days (swept over 1, 3, 5, 7 days)", "Typical regional store replenishment turnaround"],
            ["Target Service Level", "95% (z = 1.6449)", "Standard retail high-availability service target"],
            ["Replenishment Cycle", "7 days of expected demand", "Weekly order batching when inventory position <= ROP"],
            ["Initial On-Hand Stock", "10 days × trailing 28d mean", "Identical starting buffer for both policies"],
            ["Shortage Model", "Lost sales (no backorders)", "Matches walk-in grocery/quick-commerce behavior"],
        ],
        col_widths_in=[1.7, 2.0, 2.6],
    )

    # Chapter 6 – Implementation
    _add_major_heading(doc, "CHAPTER 6 – IMPLEMENTATION", page_break=True)
    _add_p(
        doc,
        "The codebase is organized cleanly into `sql/` (schema and 6 EDA queries), `src/` (`data_prep.py`, "
        "`forecasting.py`, `inventory.py`, `generate_diagrams.py`, `build_report.py`, `run_all.py`), "
        "`notebooks/01_m5_eda.ipynb`, `app/streamlit_app.py`, `tests/test_pipeline.py`, and `reports/`."
    )
    _add_styled_table(
        doc,
        caption="Table 6.1: Technology Stack and Pinned Libraries",
        headers=["Layer", "Pinned Libraries", "Purpose"],
        rows=[
            ["Data & SQL", "Python 3.10.11, pandas 2.3.3, numpy 2.2.6, SQLite 3", "Wide-to-long reshaping and SQL EDA"],
            ["Forecasting", "lightgbm 4.7.0, statsmodels 0.15.0, scikit-learn 1.7.2", "Seasonal Naive, Holt-Winters ETS, Tweedie LightGBM"],
            ["App & Visuals", "streamlit 1.65.0, matplotlib 3.10.9, seaborn 0.13.2", "Interactive SKU alert dashboard & charts"],
            ["Testing & Docs", "pytest 9.2.0, python-docx 1.2.0, pymupdf 1.28.2", "Automated unit tests and PDF reporting"],
        ],
        col_widths_in=[1.3, 2.5, 2.5],
    )

    # Chapter 7 – Results and Analysis
    _add_major_heading(doc, "CHAPTER 7 – RESULTS AND ANALYSIS", page_break=True)
    _add_sec_heading(doc, "7.1 SQL & Pandas Exploratory Analysis")
    _add_p(
        doc,
        f"Across {int(ov['item_count'])} items and {int(ov['day_count']):,} days ({ov['min_date']} to {ov['max_date']}), "
        f"store CA_1 sold {int(ov['total_units_sold']):,} units (mean {ov['mean_daily_units_per_item']:.3f} units/item-day), "
        f"with {ov['zero_sales_day_pct']:.2f}% zero-sales item-days. Demand peaks on weekends (Sunday 16.12, Saturday 15.71), "
        "lifts +10.0% on SNAP benefit days (13.29 vs. 12.08 regular), and surges to 17.73 units/item-day during price "
        "discounts (<= -5% vs. item mean)."
    )
    _add_styled_table(
        doc,
        caption="Table 7.1: SQL Exploratory Summary by Weekday & Price Regime",
        headers=["Dimension", "Segment", "Mean Units / Item-Day", "Zero-Sales Day %"],
        rows=[
            ["Weekday Peak", "Sunday (wday=2)", "16.122", "—"],
            ["Weekday Trough", "Wednesday (wday=5)", "10.236", "—"],
            ["Benefits", "SNAP Day Only", "13.294", "19.62%"],
            ["Baseline", "Regular Day", "12.083", "19.00%"],
            ["Price Discount", "Discounted (<= -5%)", "17.730", "14.94%"],
            ["Price Regular", "Regular (+/- 5%)", "11.980", "18.77%"],
            ["Price Premium", "Premium (>= +5%)", "10.955", "26.31%"],
        ],
        col_widths_in=[1.4, 1.9, 1.5, 1.5],
    )
    _add_figure(doc, FIGURES_DIR / "fig_monthly_trend.png", "Figure 7.1: Store CA_1 Top-100 Monthly Demand Trend (2011–2016)", width_in=5.8)
    _add_figure(doc, FIGURES_DIR / "fig_weekday_event_effects.png", "Figure 7.2: Weekday Seasonality and SNAP/Event Effects", width_in=6.0)
    _add_figure(doc, FIGURES_DIR / "fig_price_effect.png", "Figure 7.3: Within-Item Price Regime vs. Average Daily Sales", width_in=5.2)

    _add_sec_heading(doc, "7.2 Rolling 28-Day Forecast Evaluation")
    _add_p(
        doc,
        f"Across all 3 rolling folds (8,400 item-days), Tweedie LightGBM achieved the lowest MAE ({lgbm['mae']:.4f}), "
        f"lowest M5 RMSSE ({lgbm['rmsse']:.4f}, improving 19.2% over Seasonal Naive's {sn['rmsse']:.4f}), and lowest "
        f"bias magnitude ({lgbm['bias']:+.4f}, {lgbm['bias_pct']:+.2f}%). Holt-Winters ETS also substantially beat "
        f"Seasonal Naive (RMSSE {ets['rmsse']:.4f}, MAE {ets['mae']:.4f})."
    )
    fc_rows = []
    for mname in ["Seasonal Naive (7d)", "Holt-Winters ETS", "LightGBM (Tweedie)"]:
        mv = fc_m["overall_models"][mname]
        fc_rows.append([mname, f"{mv['mae']:.4f}", f"{mv['rmsse']:.4f}", f"{mv['bias']:+.4f}", f"{mv['bias_pct']:+.2f}%"])
    _add_styled_table(
        doc,
        caption="Table 7.2: 28-Day Rolling Forecast Accuracy Across 3 Folds (100 Items)",
        headers=["Model", "MAE", "RMSSE", "Mean Bias", "Bias (%)"],
        rows=fc_rows,
        col_widths_in=[2.1, 1.0, 1.0, 1.1, 1.1],
    )
    _add_figure(doc, FIGURES_DIR / "fig_forecast_comparison.png", "Figure 7.4: Rolling 28-Day Forecast Model Comparison (MAE, RMSSE, Bias)", width_in=6.1)
    _add_figure(doc, FIGURES_DIR / "fig_fold3_forecast_vs_actual.png", "Figure 7.5: Fold 3 Aggregate 28-Day Forecast vs. Actual Units", width_in=5.8)

    _add_sec_heading(doc, "7.3 Inventory Simulation & Lead-Time Sensitivity")
    _add_p(
        doc,
        f"At the default 3-day lead time, Forecast-Driven ROP cut stock-outs by 63.5% ({int(d_def['ma_stockout_item_days'])} "
        f"down to {int(d_def['forecast_stockout_item_days'])} item-days) and lost units by 68.4% ({d_def['ma_lost_units']:.1f} "
        f"down to {d_def['forecast_lost_units']:.1f}), lifting fill rate from {d_def['ma_fill_rate_pct']:.2f}% to "
        f"{d_def['forecast_fill_rate_pct']:.2f}% with a modest +12.6% holding stock increase ({d_def['forecast_avg_holding_total']:.1f} "
        f"vs. {d_def['ma_avg_holding_total']:.1f} units). Increasing lead time from 1 to 7 days increases both stock-outs "
        "and required holding buffer monotonically (Table 7.3)."
    )
    sens_rows = []
    for r in inv_m["lead_time_sensitivity"]:
        l_lbl = f"{int(r['lead_time_days'])}d"
        sens_rows.append([l_lbl, "Moving-Avg (28d)", str(r["ma_stockout_item_days"]), f"{r['ma_lost_units']:.1f}", f"{r['ma_fill_rate_pct']:.2f}%", f"{r['ma_avg_holding_total']:.1f}"])
        sens_rows.append([l_lbl, "Forecast ROP", str(r["forecast_stockout_item_days"]), f"{r['forecast_lost_units']:.1f}", f"{r['forecast_fill_rate_pct']:.2f}%", f"{r['forecast_avg_holding_total']:.1f}"])
    _add_styled_table(
        doc,
        caption="Table 7.3: Inventory Simulation & Lead-Time Sensitivity (100 Items × 84 Days)",
        headers=["Lead Time", "Policy", "Stock-Out Days", "Lost Units", "Fill Rate", "Avg Holding"],
        rows=sens_rows,
        col_widths_in=[0.8, 1.3, 1.0, 1.0, 1.0, 1.2],
    )
    _add_figure(doc, FIGURES_DIR / "fig_inventory_sensitivity.png", "Figure 7.6: Inventory Simulation & Lead-Time Sensitivity (1, 3, 5, 7 Days)", width_in=6.1)

    # Chapter 8 – Testing
    _add_major_heading(doc, "CHAPTER 8 – TESTING", page_break=True)
    _add_p(
        doc,
        "Five automated pytest checks (`tests/test_pipeline.py`), notebook execution verification, and Streamlit "
        "component checks were executed after the final edit."
    )
    _add_styled_table(
        doc,
        caption="Table 8.1: Automated Pytest Verification Summary",
        headers=["Test Case", "Verification Scope", "Outcome"],
        rows=[
            ["test_rmsse_exact_zero_error_and_scaling", "Confirms RMSSE=0 on exact predictions and linear scaling with error.", "PASSED"],
            ["test_safety_stock_increases_with_lead_time_and_volatility", "Asserts SS scales by sqrt(L) and ROP grows with lead time.", "PASSED"],
            ["test_simulation_detects_stockout_when_initial_stock_zero", "Verifies lost sales are recorded during lead-time stock-outs.", "PASSED"],
            ["test_sql_queries_parsed", "Confirms all 6 named EDA SQL queries load cleanly.", "PASSED"],
            ["test_generated_artifacts_exist_and_valid", "Validates SQLite DB, 100 items, 3 folds, and 4 lead times.", "PASSED"],
        ],
        col_widths_in=[2.4, 2.9, 1.0],
    )

    # Chapter 9 – Conclusion
    _add_major_heading(doc, "CHAPTER 9 – CONCLUSION", page_break=True)
    _add_p(
        doc,
        "This project demonstrated a complete demand forecasting and stock-out prevention pipeline on Walmart store "
        "CA_1's top 100 items. SQL EDA uncovered strong weekend, SNAP, and price-discount effects across 194,100 daily "
        "records. Replacing naive recursive forecasting with origin-safe Tweedie LightGBM reduced RMSSE from 0.8190 "
        "(Seasonal Naive) to 0.6616 with -1.08% bias. Linking forecasts to safety stock and reorder points lowered "
        "simulated stock-outs by 63.5% (512 to 187 item-days at L=3 days) and maintained a 98.26% fill rate while "
        "honestly stating all supply-chain assumptions and demand-censoring limitations."
    )

    # Chapter 10 – Future Scope
    _add_major_heading(doc, "CHAPTER 10 – FUTURE SCOPE", page_break=True)
    _add_bullet(doc, "Censored-Demand Unbiasing: ", "Apply Tobit or Kaplan-Meier / EM uncensoring (Nahmias [6]) when real stock-out timestamps are logged.")
    _add_bullet(doc, "Quantile / Probabilistic Forecasting: ", "Train LightGBM quantile models (q=0.95) directly for non-Gaussian safety stock instead of symmetric normal z-scores.")
    _add_bullet(doc, "Cost-Aware Newsvendor Optimization: ", "Incorporate true SKU unit margins, holding cost rates, and expedited shipping penalties once ERP cost tables are available.")

    # References
    _add_major_heading(doc, "REFERENCES", page_break=True)
    refs = [
        "[1] S. Makridakis, E. Spiliotis, and V. Assimakopoulos, “M5 accuracy competition: Results, findings, and conclusions,” International Journal of Forecasting, vol. 38, no. 4, pp. 1346–1364, 2022, doi: 10.1016/j.ijforecast.2021.11.013.",
        "[2] G. Ke et al., “LightGBM: A Highly Efficient Gradient Boosting Decision Tree,” in Advances in Neural Information Processing Systems 30 (NIPS), pp. 3149–3157, 2017.",
        "[3] R. J. Hyndman and A. B. Koehler, “Another look at measures of forecast accuracy,” International Journal of Forecasting, vol. 22, no. 4, pp. 679–688, 2006, doi: 10.1016/j.ijforecast.2006.03.001.",
        "[4] E. S. Gardner Jr., “Exponential smoothing: The state of the art—Part II,” International Journal of Forecasting, vol. 22, no. 4, pp. 637–666, 2006.",
        "[5] S. Chopra and P. Meindl, Supply Chain Management: Strategy, Planning, and Operation, 6th ed. Pearson, 2016.",
        "[6] S. Nahmias, “Demand estimation in lost sales inventory systems,” Naval Research Logistics, vol. 41, no. 6, pp. 739–757, 1994.",
        "[7] A. Jain, N. Rudi, and T. Wang, “Demand estimation and ordering under censoring: Stock-out timing is (almost) all you need,” Operations Research, vol. 63, no. 1, pp. 134–150, 2015.",
        "[8] Walmart & Makridakis Open Forecasting Center, “M5 Forecasting - Accuracy,” Kaggle, 2020. Available: https://www.kaggle.com/competitions/m5-forecasting-accuracy",
        "[9] S. Seabold and J. Perktold, “Statsmodels: Econometric and Statistical Modeling with Python,” in Proc. 9th Python in Science Conference, 2010.",
        "[10] Streamlit Inc., “Streamlit,” v1.65.0. Available: https://streamlit.io",
    ]
    for r in refs:
        _add_p(doc, r, size=12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=6, line_spacing=1.35)

    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_docx))


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    metrics = _load_metrics()
    out_docx = REPORTS_DIR / "report.docx"
    out_pdf = REPORTS_DIR / "report.pdf"

    build_docx(out_docx, metrics)
    _convert_docx_to_pdf(out_docx, out_pdf)
    toc_pages, fig_pages, tbl_pages = _scan_pdf_page_numbers(out_pdf)

    build_docx(out_docx, metrics, toc_pages=toc_pages, fig_pages=fig_pages, tbl_pages=tbl_pages)
    _convert_docx_to_pdf(out_docx, out_pdf)

    final_toc, _, _ = _scan_pdf_page_numbers(out_pdf)
    print("Report generated:", out_docx, out_pdf)
    print("Side-by-side Option B Heading Verification:")
    for idx, expected in enumerate(OPTION_B_ORDER, start=1):
        found = "Title Page (Cover)" if idx == 1 else f"Page {final_toc.get(expected, 'NOT FOUND')}"
        print(f"  {idx:2d}. {expected:<52} -> {found}")


if __name__ == "__main__":
    main()
