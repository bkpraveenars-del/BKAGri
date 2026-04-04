"""PDF report exporter for PHENOVISTA using ReportLab PLATYPUS."""

from __future__ import annotations

import base64
import io
import logging
from datetime import date

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import KeepTogether

logger = logging.getLogger(__name__)

# Brand colours
PHENO_GREEN = colors.HexColor("#1a4731")
PHENO_AMBER = colors.HexColor("#f59e0b")
PHENO_LIGHT = colors.HexColor("#e8f5ee")
WHITE = colors.white
BLACK = colors.black
LIGHT_GREY = colors.HexColor("#f5f5f5")


# ---------------------------------------------------------------------------
# Page template with header / footer
# ---------------------------------------------------------------------------

def _on_page(canvas, doc):
    """Draw header line and page-number footer on every page."""
    canvas.saveState()
    width, height = A4

    # Thin green rule below header area
    canvas.setStrokeColor(PHENO_GREEN)
    canvas.setLineWidth(1.5)
    canvas.line(2 * cm, height - 2 * cm, width - 2 * cm, height - 2 * cm)

    # Footer
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(2 * cm, 1.2 * cm, "PHENOVISTA Agricultural Data Analysis Platform")
    canvas.drawRightString(
        width - 2 * cm, 1.2 * cm, f"Page {doc.page}"
    )
    canvas.restoreState()


# ---------------------------------------------------------------------------
# Style helpers
# ---------------------------------------------------------------------------

def _build_styles() -> dict:
    base = getSampleStyleSheet()

    styles = {
        "cover_title": ParagraphStyle(
            "cover_title",
            parent=base["Title"],
            fontSize=40,
            textColor=PHENO_GREEN,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "cover_subtitle": ParagraphStyle(
            "cover_subtitle",
            parent=base["Normal"],
            fontSize=16,
            textColor=PHENO_AMBER,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "cover_info": ParagraphStyle(
            "cover_info",
            parent=base["Normal"],
            fontSize=12,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "h1": ParagraphStyle(
            "h1",
            parent=base["Heading1"],
            fontSize=16,
            textColor=PHENO_GREEN,
            spaceBefore=16,
            spaceAfter=8,
            borderPad=2,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontSize=12,
            textColor=PHENO_GREEN,
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["Normal"],
            fontSize=10,
            leading=15,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
        ),
        "footer_note": ParagraphStyle(
            "footer_note",
            parent=base["Normal"],
            fontSize=8,
            textColor=colors.grey,
        ),
    }
    return styles


def _table_style(n_rows: int) -> TableStyle:
    """Build a TableStyle with green header and zebra striping."""
    style_cmds = [
        # Header
        ("BACKGROUND", (0, 0), (-1, 0), PHENO_GREEN),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        # Data rows
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("ALIGN", (0, 1), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PHENO_LIGHT, WHITE]),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#dddddd")),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
        ("TOPPADDING", (0, 1), (-1, -1), 4),
    ]
    return TableStyle(style_cmds)


def _build_table_flowable(table_data: dict, available_width: float) -> Table | None:
    """Convert a result table dict to a ReportLab Table flowable."""
    columns = table_data.get("columns", [])
    rows = table_data.get("rows", [])
    if not columns:
        return None

    col_width = available_width / max(len(columns), 1)
    col_widths = [col_width] * len(columns)

    table_rows = [[str(c) for c in columns]]
    for row in rows:
        table_rows.append([str(v) if v is not None else "" for v in row])

    tbl = Table(table_rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(_table_style(len(table_rows)))
    return tbl


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_pdf_report(result_data: dict, charts: dict[str, str]) -> bytes:
    """Generate a PHENOVISTA PDF report and return the bytes.

    Parameters
    ----------
    result_data : dict
        Keys: ``analysis_type``, ``interpretation``, ``recommendations``,
        ``tables``, ``user``, ``metadata``.
    charts : dict[str, str]
        Mapping of chart name → base64-encoded PNG string.
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=3 * cm,
        bottomMargin=2.5 * cm,
    )

    available_width = A4[0] - 4 * cm
    styles = _build_styles()
    story: list = []

    analysis_type = result_data.get("analysis_type", "Statistical Analysis")
    interpretation = result_data.get("interpretation", "")
    recommendations = result_data.get("recommendations", "")
    tables = result_data.get("tables", [])
    user = result_data.get("user", "PHENOVISTA User")
    today = date.today().strftime("%d %B %Y")

    # ── Cover page ─────────────────────────────────────────────────────────
    story.append(Spacer(1, 3 * cm))
    story.append(Paragraph("PHENOVISTA", styles["cover_title"]))
    story.append(Paragraph("Agricultural Data Analysis Platform", styles["cover_subtitle"]))
    story.append(Spacer(1, 1 * cm))
    story.append(HRFlowable(width="80%", thickness=2, color=PHENO_AMBER, spaceAfter=20))
    story.append(Spacer(1, 0.5 * cm))

    for label, value in [
        ("<b>Analysis Type:</b>", analysis_type.replace("_", " ").title()),
        ("<b>Date:</b>", today),
        ("<b>Prepared for:</b>", user),
    ]:
        story.append(Paragraph(f"{label} {value}", styles["cover_info"]))

    story.append(PageBreak())

    # ── Section 1: Executive Summary ──────────────────────────────────────
    story.append(Paragraph("1. Executive Summary", styles["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=PHENO_GREEN, spaceAfter=8))
    if interpretation:
        first_para = interpretation.split("\n\n")[0].strip()
        story.append(Paragraph(first_para, styles["body"]))
    else:
        story.append(Paragraph("No interpretation available.", styles["body"]))
    story.append(Spacer(1, 0.5 * cm))

    # ── Section 2: Statistical Results ────────────────────────────────────
    story.append(Paragraph("2. Statistical Results", styles["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=PHENO_GREEN, spaceAfter=8))

    if tables:
        for table_data in tables:
            title = table_data.get("title", "Results")
            story.append(Paragraph(title, styles["h2"]))
            tbl_flowable = _build_table_flowable(table_data, available_width)
            if tbl_flowable:
                story.append(KeepTogether([tbl_flowable]))
            story.append(Spacer(1, 0.4 * cm))
    else:
        story.append(Paragraph("No statistical tables available.", styles["body"]))

    # ── Section 3: Visualizations ─────────────────────────────────────────
    if charts:
        story.append(Paragraph("3. Visualizations", styles["h1"]))
        story.append(HRFlowable(width="100%", thickness=1, color=PHENO_GREEN, spaceAfter=8))

        for chart_name, b64_png in charts.items():
            if not b64_png:
                continue
            try:
                img_bytes = base64.b64decode(b64_png)
                img_stream = io.BytesIO(img_bytes)
                # Determine image size to fit width
                img_obj = Image(img_stream, width=available_width, kind="proportional")
                caption = chart_name.replace("_", " ").title()
                story.append(Paragraph(caption, styles["h2"]))
                story.append(KeepTogether([img_obj, Spacer(1, 0.5 * cm)]))
            except Exception as exc:
                logger.warning("Could not embed chart '%s' in PDF: %s", chart_name, exc)

    # ── Section 4: AI Interpretation ──────────────────────────────────────
    story.append(Paragraph("4. AI Interpretation", styles["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=PHENO_GREEN, spaceAfter=8))
    if interpretation:
        for para_text in interpretation.split("\n\n"):
            para_text = para_text.strip()
            if para_text:
                story.append(Paragraph(para_text, styles["body"]))
    else:
        story.append(Paragraph("No AI interpretation available.", styles["body"]))

    # ── Section 5: Breeding Recommendations ───────────────────────────────
    story.append(Paragraph("5. Breeding Recommendations", styles["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=PHENO_GREEN, spaceAfter=8))

    rec_text = recommendations
    if not rec_text and interpretation and "Breeding Recommendations" in interpretation:
        rec_text = interpretation.split("Breeding Recommendations", 1)[1].strip().lstrip(":").strip()

    if rec_text:
        for para_text in rec_text.split("\n\n"):
            para_text = para_text.strip()
            if para_text:
                story.append(Paragraph(para_text, styles["body"]))
    else:
        story.append(Paragraph(
            "Please refer to the interpretation section for actionable recommendations.",
            styles["body"],
        ))

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    buf.seek(0)
    return buf.read()
