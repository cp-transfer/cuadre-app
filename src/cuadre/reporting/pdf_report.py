
"""80 mm thermal receipt PDF generation for completed reconciliations."""

from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Flowable, Paragraph, Spacer, Table, TableStyle

from cuadre.calculations import calculate_expected_cash, format_cop
from cuadre.gui.questions import QUESTION_DEFINITIONS
from cuadre.models import Reconciliation


PAGE_WIDTH = 80 * mm
SIDE_MARGIN = 4 * mm
PRINT_HORIZONTAL_OFFSET = 3 * mm
TOP_MARGIN = 2 * mm
BOTTOM_MARGIN = 2 * mm
HEADER_HEIGHT = 40 * mm
FOOTER_HEIGHT = 18 * mm
HEADER_GAP = 3 * mm
FOOTER_GAP = 2 * mm

NAVY = colors.HexColor("#3F3F54")
CHARCOAL = colors.HexColor("#2B2B2B")
YELLOW = colors.HexColor("#EEDA63")
WHITE = colors.white
MUTED = colors.HexColor("#777783")
BORDER = colors.HexColor("#E2E2E6")

ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets" / "logos"


def _paragraph_text(value: str) -> str:
    """Escape text for ReportLab paragraphs and preserve line breaks."""
    return escape(str(value)).replace("\n", "<br/>")


class _ReceiptHeader(Flowable):
    """Branded receipt header matching the application preview."""

    def __init__(self, reconciliation, submitted_at):
        super().__init__()
        self.reconciliation = reconciliation
        self.submitted_at = submitted_at
        self.width = PAGE_WIDTH
        self.height = HEADER_HEIGHT

    def wrap(self, available_width, available_height):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.saveState()

        c.setFillColor(NAVY)
        c.roundRect(
            0, 0, self.width, self.height,
            2 * mm, fill=1, stroke=0,
        )

        logo = ASSETS_DIR / "logo_header.png"
        if logo.is_file():
            c.drawImage(
                str(logo),
                (self.width - 22 * mm) / 2,
                self.height - 19 * mm,
                width=22 * mm,
                height=17 * mm,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )

        store_line = (
            f"C.P. COMPANY  ·  {self.reconciliation.store_code}"
            f"  ·  {self.reconciliation.store_name}"
        )
        c.setFillColor(YELLOW)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawCentredString(
            self.width / 2, 17 * mm, store_line
        )

        c.setFillColor(WHITE)
        c.setFont("Helvetica-Bold", 13.5)
        c.drawCentredString(
            self.width / 2, 12.5 * mm, "Reporte cuadre de caja"
        )

        c.setFont("Helvetica-Bold", 8)
        metadata = (
            f"Fecha: {self.reconciliation.date:%d/%m/%Y}"
            f"     Hora: {self.submitted_at:%H:%M}"
        )
        c.drawCentredString(
            self.width / 2, 7.5 * mm, metadata
        )

        employee = self.reconciliation.employee_name or "—"
        employee_style = ParagraphStyle(
            "ReceiptHeaderEmployee",
            fontName="Helvetica-Bold",
            fontSize=7.5,
            leading=8.5,
            alignment=1,
            textColor=WHITE,
            splitLongWords=1,
        )
        employee_paragraph = Paragraph(
            f"Nombre: {_paragraph_text(employee)}",
            employee_style,
        )
        employee_width = self.width - 2 * SIDE_MARGIN
        _, employee_height = employee_paragraph.wrap(
            employee_width, 6 * mm
        )
        employee_paragraph.drawOn(
            c,
            SIDE_MARGIN,
            1.5 * mm + max(0, (6 * mm - employee_height) / 2),
        )

        c.restoreState()


class _ReceiptFooter(Flowable):
    """Branded receipt footer."""

    def __init__(self):
        super().__init__()
        self.width = PAGE_WIDTH
        self.height = FOOTER_HEIGHT

    def wrap(self, available_width, available_height):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.saveState()

        c.setFillColor(CHARCOAL)
        c.roundRect(
            0, 0, self.width, self.height,
            2 * mm, fill=1, stroke=0,
        )

        logo = ASSETS_DIR / "logo_w_footer.png"
        if logo.is_file():
            c.drawImage(
                str(logo),
                5 * mm,
                2 * mm,
                width=70 * mm,
                height=14 * mm,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )

        c.restoreState()


def _make_styles():
    return {
        "section": ParagraphStyle(
            "ReceiptSection",
            fontName="Helvetica-BoldOblique",
            fontSize=9,
            leading=11,
            textColor=NAVY,
            spaceBefore=3 * mm,
            spaceAfter=1 * mm,
        ),
        "label": ParagraphStyle(
            "ReceiptLabel",
            fontName="Helvetica-Oblique",
            fontSize=7.2,
            leading=9,
            textColor=CHARCOAL,
        ),
        "value": ParagraphStyle(
            "ReceiptValue",
            fontName="Helvetica",
            fontSize=7.2,
            leading=9,
            alignment=TA_RIGHT,
            textColor=CHARCOAL,
            splitLongWords=1,
        ),
        "note": ParagraphStyle(
            "ReceiptNote",
            fontName="Helvetica-Oblique",
            fontSize=6.5,
            leading=8,
            leftIndent=2 * mm,
            rightIndent=1 * mm,
            textColor=MUTED,
            splitLongWords=1,
        ),
    }


def _make_row(label: str, value: str, styles):
    """Create a label/value row with a subtle bottom separator."""

    label_paragraph = Paragraph(_paragraph_text(label), styles["label"])
    value_paragraph = Paragraph(_paragraph_text(value), styles["value"])

    table = Table(
        [[label_paragraph, value_paragraph]],
        colWidths=[
            (PAGE_WIDTH - 2 * SIDE_MARGIN) * 0.43,
            (PAGE_WIDTH - 2 * SIDE_MARGIN) * 0.57,
        ],
        hAlign="LEFT",
    )

    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 1 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 1.2 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2 * mm),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, BORDER),
    ]))

    return table


def _add_note(story, note: str, styles):
    if note:
        story.append(
            Paragraph(
                f"Nota: {_paragraph_text(note)}",
                styles["note"],
            )
        )


def _build_receipt_story(reconciliation: Reconciliation):
    """Build report content in the same order as the application preview."""

    if not reconciliation.is_complete:
        raise ValueError(
            "Cash verification is required before generating the report."
        )

    styles = _make_styles()
    story = []
    amounts = reconciliation.amounts

    def section(title):
        story.append(Paragraph(_paragraph_text(title), styles["section"]))

    def row(label, value):
        story.append(_make_row(label, value, styles))

    section("Información de la tienda")

    row(
        "Tienda",
        f"{reconciliation.store_code} · {reconciliation.store_name}",
    )
    row("Fecha", reconciliation.date.strftime("%d/%m/%Y"))

    if reconciliation.employee_name:
        row("Empleado", reconciliation.employee_name)

    section("Detalle de la conciliación")

    for question in QUESTION_DEFINITIONS:
        field_name = question.field_name
        value = getattr(amounts, field_name)

        if field_name == "coupons_sold_other_method":
            details = amounts.coupons_sold_other_method_details
            row(
                "Otros ingresos",
                f"{format_cop(value)} — {details}",
            )

        elif field_name == "bags":
            row(
                "Bolsas",
                f"{value} - {format_cop(amounts.bags_value)}",
            )

            for note_field in ("bags", "bags_value"):
                _add_note(
                    story,
                    amounts.field_notes.get(note_field, ""),
                    styles,
                )

            continue

        elif field_name == "bags_value":
            continue

        elif question.value_type == "money":
            row(question.label, format_cop(value))

        else:
            row(question.label, str(value))

        _add_note(
            story,
            amounts.field_notes.get(field_name, ""),
            styles,
        )

    section("Verificación de efectivo")

    expected_cash = calculate_expected_cash(amounts)
    row("Efectivo esperado", format_cop(expected_cash))

    verification = reconciliation.cash_verification

    if verification.matches_expected:
        row(
            "Verificación",
            "El efectivo coincide con el valor esperado.",
        )
    else:
        row(
            "Verificación",
            "El efectivo NO coincide con el valor esperado.",
        )
        _add_note(
            story,
            f"Explicación de la diferencia: "
            f"{verification.discrepancy_note}",
            styles,
        )

    return story


def generate_reconciliation_pdf(
    reconciliation: Reconciliation,
    output_path: str | Path,
    submitted_at: datetime | None = None,
) -> Path:
    """Generate an 80 mm variable-length receipt PDF."""

    if not isinstance(reconciliation, Reconciliation):
        raise TypeError("reconciliation must be a Reconciliation instance.")

    if not reconciliation.is_complete:
        raise ValueError(
            "Cash verification is required before generating the report."
        )

    if submitted_at is None:
        submitted_at = datetime.now().astimezone()

    if not isinstance(submitted_at, datetime):
        raise TypeError("submitted_at must be a datetime.")

    if submitted_at.tzinfo is None or submitted_at.utcoffset() is None:
        raise ValueError("submitted_at must be timezone-aware.")

    submitted_at = submitted_at.astimezone()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    story = _build_receipt_story(reconciliation)

    available_width = PAGE_WIDTH - 2 * SIDE_MARGIN

    # Measure every flowable before creating the final variable-height page.
    measurement_canvas = canvas.Canvas(
        BytesIO(),
        pagesize=(PAGE_WIDTH, 10000 * mm),
    )

    body_height = 0

    for item in story:
        body_height += item.getSpaceBefore()
        _, item_height = item.wrapOn(
            measurement_canvas,
            available_width,
            10000 * mm,
        )
        body_height += item_height
        body_height += item.getSpaceAfter()

    page_height = (
        TOP_MARGIN
        + HEADER_HEIGHT
        + HEADER_GAP
        + body_height
        + FOOTER_GAP
        + FOOTER_HEIGHT
        + BOTTOM_MARGIN
    )

    page_size = (PAGE_WIDTH, page_height)
    document = canvas.Canvas(str(output_path), pagesize=page_size)

    document.setTitle("Conciliación de caja")
    document.setAuthor("C.P. COMPANY")
    document.saveState()
    document.translate(-PRINT_HORIZONTAL_OFFSET, 0)

    header = _ReceiptHeader(reconciliation, submitted_at)
    header.wrap(PAGE_WIDTH, HEADER_HEIGHT)
    header.drawOn(
        document,
        0,
        page_height - TOP_MARGIN - HEADER_HEIGHT,
    )

    footer = _ReceiptFooter()
    footer.wrap(PAGE_WIDTH, FOOTER_HEIGHT)
    footer.drawOn(document, 0, 0)

    y = page_height - TOP_MARGIN - HEADER_HEIGHT - HEADER_GAP

    for item in story:
        y -= item.getSpaceBefore()

        _, item_height = item.wrapOn(
            document,
            available_width,
            page_height,
        )

        y -= item_height
        item.drawOn(document, SIDE_MARGIN, y)
        y -= item.getSpaceAfter()

    document.restoreState()
    document.showPage()
    document.save()

    return output_path
