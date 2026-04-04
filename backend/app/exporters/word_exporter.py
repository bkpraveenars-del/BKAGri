"""Word report exporter for PHENOVISTA using python-docx."""

from __future__ import annotations

import base64
import io
import logging
from datetime import date

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt, RGBColor

logger = logging.getLogger(__name__)

PHENO_GREEN = RGBColor(0x1A, 0x47, 0x31)
PHENO_AMBER = RGBColor(0xF5, 0x9E, 0x0B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _set_cell_bg(cell, hex_color: str) -> None:
    """Set table cell background colour via direct XML manipulation."""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color.lstrip("#"))
    tcPr.append(shd)


def _add_page_number(doc: Document) -> None:
    """Add 'Page X of Y' to the footer of every section."""
    for section in doc.sections:
        footer = section.footer
        paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.clear()
        run = paragraph.add_run("Page ")
        run.font.size = Pt(9)

        fldChar_begin = OxmlElement("w:fldChar")
        fldChar_begin.set(qn("w:fldCharType"), "begin")
        run._r.append(fldChar_begin)

        instrText = OxmlElement("w:instrText")
        instrText.text = "PAGE"
        run._r.append(instrText)

        fldChar_end = OxmlElement("w:fldChar")
        fldChar_end.set(qn("w:fldCharType"), "end")
        run._r.append(fldChar_end)

        run2 = paragraph.add_run(" of ")
        run2.font.size = Pt(9)

        run3 = paragraph.add_run()
        run3.font.size = Pt(9)
        fldChar_begin2 = OxmlElement("w:fldChar")
        fldChar_begin2.set(qn("w:fldCharType"), "begin")
        run3._r.append(fldChar_begin2)
        instrText2 = OxmlElement("w:instrText")
        instrText2.text = "NUMPAGES"
        run3._r.append(instrText2)
        fldChar_end2 = OxmlElement("w:fldChar")
        fldChar_end2.set(qn("w:fldCharType"), "end")
        run3._r.append(fldChar_end2)


def _add_styled_table(doc: Document, table_data: dict) -> None:
    """Add a styled table (green header row, zebra striping) to the document."""
    columns = table_data.get("columns", [])
    rows = table_data.get("rows", [])

    if not columns:
        return

    tbl = doc.add_table(rows=1 + len(rows), cols=len(columns))
    tbl.style = "Table Grid"

    # Header row
    header_cells = tbl.rows[0].cells
    for i, col_name in enumerate(columns):
        cell = header_cells[i]
        _set_cell_bg(cell, "1a4731")
        run = cell.paragraphs[0].add_run(str(col_name))
        run.bold = True
        run.font.color.rgb = WHITE
        run.font.size = Pt(9)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Data rows
    for r_idx, row_data in enumerate(rows):
        row_cells = tbl.rows[r_idx + 1].cells
        fill = "e8f5ee" if r_idx % 2 == 0 else "ffffff"
        for c_idx, value in enumerate(row_data):
            cell = row_cells[c_idx]
            _set_cell_bg(cell, fill)
            run = cell.paragraphs[0].add_run(str(value) if value is not None else "")
            run.font.size = Pt(8)
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()  # spacing after table


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_word_report(result_data: dict, charts: dict[str, str]) -> bytes:
    """Generate a PHENOVISTA Word report and return the .docx bytes.

    Parameters
    ----------
    result_data : dict
        Should contain keys: ``analysis_type``, ``interpretation``,
        ``recommendations``, ``tables`` (list of dicts with title/columns/rows),
        ``user`` (optional), ``metadata`` (optional).
    charts : dict[str, str]
        Mapping of chart name → base64-encoded PNG string.
    """
    doc = Document()

    # Set default font
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    analysis_type = result_data.get("analysis_type", "Statistical Analysis")
    interpretation = result_data.get("interpretation", "")
    recommendations = result_data.get("recommendations", "")
    tables = result_data.get("tables", [])
    user = result_data.get("user", "PHENOVISTA User")
    today = date.today().strftime("%d %B %Y")

    # ── Cover page ─────────────────────────────────────────────────────────
    doc.add_paragraph()  # top spacing

    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.add_run("PHENOVISTA")
    title_run.bold = True
    title_run.font.size = Pt(36)
    title_run.font.color.rgb = PHENO_GREEN

    subtitle_para = doc.add_paragraph()
    subtitle_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle_run = subtitle_para.add_run("Agricultural Data Analysis Platform")
    subtitle_run.font.size = Pt(14)
    subtitle_run.font.color.rgb = PHENO_AMBER

    doc.add_paragraph()

    for label, value in [
        ("Analysis Type", analysis_type.replace("_", " ").title()),
        ("Date", today),
        ("Prepared for", user),
    ]:
        info_para = doc.add_paragraph()
        info_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        bold_run = info_para.add_run(f"{label}: ")
        bold_run.bold = True
        bold_run.font.size = Pt(12)
        val_run = info_para.add_run(str(value))
        val_run.font.size = Pt(12)

    doc.add_page_break()

    # ── Section 1: Executive Summary ──────────────────────────────────────
    doc.add_heading("Executive Summary", level=1)
    # Use the first paragraph of interpretation as summary
    if interpretation:
        first_para = interpretation.split("\n\n")[0].strip()
        doc.add_paragraph(first_para)
    else:
        doc.add_paragraph("No interpretation available.")

    doc.add_paragraph()

    # ── Section 2: Statistical Results ────────────────────────────────────
    doc.add_heading("Statistical Results", level=1)
    if tables:
        for table_data in tables:
            title = table_data.get("title", "Results")
            doc.add_heading(title, level=2)
            _add_styled_table(doc, table_data)
    else:
        doc.add_paragraph("No statistical tables available.")

    # ── Section 3: Visualizations ─────────────────────────────────────────
    if charts:
        doc.add_heading("Visualizations", level=1)
        for chart_name, b64_png in charts.items():
            if not b64_png:
                continue
            try:
                doc.add_heading(chart_name.replace("_", " ").title(), level=2)
                img_bytes = base64.b64decode(b64_png)
                img_stream = io.BytesIO(img_bytes)
                doc.add_picture(img_stream, width=Inches(5.5))
                last_para = doc.paragraphs[-1]
                last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                doc.add_paragraph()
            except Exception as exc:
                logger.warning("Could not embed chart '%s': %s", chart_name, exc)

    # ── Section 4: AI Interpretation ──────────────────────────────────────
    doc.add_heading("AI Interpretation", level=1)
    if interpretation:
        for para_text in interpretation.split("\n\n"):
            para_text = para_text.strip()
            if para_text:
                doc.add_paragraph(para_text)
    else:
        doc.add_paragraph("No AI interpretation available.")

    # ── Section 5: Breeding Recommendations ───────────────────────────────
    doc.add_heading("Breeding Recommendations", level=1)
    if recommendations:
        for para_text in recommendations.split("\n\n"):
            para_text = para_text.strip()
            if para_text:
                doc.add_paragraph(para_text)
    elif interpretation:
        # Try to extract recommendations from interpretation text
        if "Breeding Recommendations" in interpretation:
            rec_section = interpretation.split("Breeding Recommendations", 1)[1].strip()
            for para_text in rec_section.split("\n\n"):
                para_text = para_text.strip().lstrip(":").strip()
                if para_text:
                    doc.add_paragraph(para_text)
        else:
            doc.add_paragraph(
                "Please refer to the interpretation section above for actionable recommendations."
            )
    else:
        doc.add_paragraph("No recommendations available.")

    # ── Footer ─────────────────────────────────────────────────────────────
    _add_page_number(doc)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()
