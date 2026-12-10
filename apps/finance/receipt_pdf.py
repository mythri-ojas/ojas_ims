"""ReportLab A5 fee-receipt PDF renderer (P016-B3).

Uses immutable presentation context. Missing logo uses text branding fallback
and does not block PDF generation. Rendering never mutates Receipt/Payment.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from common.receipt_branding import receipt_logo_filesystem_path
from apps.finance.receipt_presentation import build_receipt_presentation

NAVY = colors.HexColor("#071B36")
TEAL = colors.HexColor("#167D83")
BLUE = colors.HexColor("#225B78")
TEXT = colors.HexColor("#172B42")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#E2E8F0")
LIGHT_TEAL = colors.HexColor("#E7F3F2")
WHITE = colors.white

_FONT_REGISTERED = False
_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"


def _pdf_font_candidates() -> list[tuple[str, str, str]]:
    """Return (regular_name, bold_name, directory-relative paths) candidates."""
    base = Path(settings.BASE_DIR) / "static" / "fonts" / "pdf"
    return [
        ("OjasReceipt", "OjasReceipt-Bold", str(base / "FreeSans.ttf"), str(base / "FreeSansBold.ttf")),
        ("OjasReceipt", "OjasReceipt-Bold", str(base / "DejaVuSans.ttf"), str(base / "DejaVuSans-Bold.ttf")),
        ("OjasReceipt", "OjasReceipt-Bold", str(base / "NotoSans-Regular.ttf"), str(base / "NotoSans-Bold.ttf")),
    ]


def ensure_receipt_pdf_fonts() -> tuple[str, str]:
    """Register embeddable TTFs once. Falls back to Helvetica if unavailable."""
    global _FONT_REGISTERED, _FONT_REGULAR, _FONT_BOLD
    if _FONT_REGISTERED:
        return _FONT_REGULAR, _FONT_BOLD
    for regular_name, bold_name, regular_path, bold_path in _pdf_font_candidates():
        if Path(regular_path).is_file() and Path(bold_path).is_file():
            try:
                pdfmetrics.registerFont(TTFont(regular_name, regular_path))
                pdfmetrics.registerFont(TTFont(bold_name, bold_path))
                # Prefer a font that can measure the rupee glyph.
                if pdfmetrics.stringWidth("₹", regular_name, 10) > 0:
                    _FONT_REGULAR = regular_name
                    _FONT_BOLD = bold_name
                    _FONT_REGISTERED = True
                    return _FONT_REGULAR, _FONT_BOLD
            except Exception:
                continue
    _FONT_REGULAR = "Helvetica"
    _FONT_BOLD = "Helvetica-Bold"
    _FONT_REGISTERED = True
    return _FONT_REGULAR, _FONT_BOLD


def _escape(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


class ReceiptPdfError(Exception):
    """Safe, user-facing PDF generation failure."""


def render_receipt_pdf_bytes(receipt) -> bytes:
    """Return A5 portrait PDF bytes for ``receipt`` (Student Copy)."""
    try:
        return _render_receipt_pdf_bytes(receipt)
    except ReceiptPdfError:
        raise
    except Exception as exc:
        raise ReceiptPdfError(
            "The receipt PDF could not be generated. The original receipt was not changed. "
            "Please try again or contact an administrator if the problem continues."
        ) from exc


def _render_receipt_pdf_bytes(receipt) -> bytes:
    font_regular, font_bold = ensure_receipt_pdf_fonts()
    data = build_receipt_presentation(receipt, output_kind="pdf")
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A5,
        leftMargin=9 * mm,
        rightMargin=9 * mm,
        topMargin=8 * mm,
        bottomMargin=8 * mm,
        title=data["receipt_number"],
        author=data["company_name"],
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="RxBrand",
            fontName=font_bold,
            fontSize=11,
            textColor=NAVY,
            leading=13,
            alignment=TA_LEFT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxCompany",
            fontName=font_regular,
            fontSize=7.5,
            textColor=TEXT,
            leading=9.5,
            alignment=TA_LEFT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxTitle",
            fontName=font_bold,
            fontSize=12,
            textColor=NAVY,
            leading=14,
            alignment=TA_CENTER,
            spaceBefore=4,
            spaceAfter=2,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxMeta",
            fontName=font_regular,
            fontSize=8,
            textColor=TEXT,
            leading=10,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxSection",
            fontName=font_bold,
            fontSize=8,
            textColor=TEAL,
            leading=10,
            spaceBefore=4,
            spaceAfter=2,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxBody",
            fontName=font_regular,
            fontSize=8,
            textColor=TEXT,
            leading=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxAmountWords",
            fontName=font_bold,
            fontSize=8.5,
            textColor=NAVY,
            leading=11,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxFooter",
            fontName=font_regular,
            fontSize=7,
            textColor=MUTED,
            leading=9,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxVoid",
            fontName=font_bold,
            fontSize=16,
            textColor=colors.HexColor("#B91C1C"),
            leading=18,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxRight",
            fontName=font_regular,
            fontSize=8,
            textColor=TEXT,
            leading=10,
            alignment=TA_RIGHT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxRightBold",
            fontName=font_bold,
            fontSize=8,
            textColor=TEXT,
            leading=10,
            alignment=TA_RIGHT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RxLabel",
            fontName=font_regular,
            fontSize=8,
            textColor=MUTED,
            leading=10,
        )
    )

    story: list = []

    logo_path = Path(receipt_logo_filesystem_path())
    brand_block = _brand_paragraphs(data, styles)
    if logo_path.is_file():
        try:
            logo = Image(str(logo_path), width=18 * mm, height=18 * mm)
            header = Table([[logo, brand_block]], colWidths=[22 * mm, 105 * mm])
            header.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                        ("TOPPADDING", (0, 0), (-1, -1), 0),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ]
                )
            )
            story.append(header)
        except Exception:
            story.extend(brand_block)
    else:
        story.extend(brand_block)

    story.append(Spacer(1, 2 * mm))
    story.append(HRFlowable(width="100%", thickness=1, color=TEAL, spaceBefore=1, spaceAfter=3))
    story.append(Paragraph(_escape(data["document_title"]), styles["RxTitle"]))
    story.append(
        Paragraph(
            _escape(
                f"Receipt No. {data['receipt_number']} · Issued {data['issued_at_display']}"
            ),
            styles["RxMeta"],
        )
    )
    story.append(
        Paragraph(
            _escape(f"Status: {data['status_label']} · {data['copy_label']} · {data['copy_note']}"),
            styles["RxMeta"],
        )
    )

    if data["is_void"]:
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph("VOID — Not a valid payment acknowledgement", styles["RxVoid"]))
        void_bits = []
        if data["voided_at_display"]:
            void_bits.append(f"Voided: {data['voided_at_display']}")
        if data["voided_by"] and data["voided_by"] != "—":
            void_bits.append(f"By: {data['voided_by']}")
        if data["void_reason"]:
            void_bits.append(f"Reason: {data['void_reason']}")
        if void_bits:
            story.append(Paragraph(_escape(" · ".join(void_bits)), styles["RxMeta"]))

    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("STUDENT", styles["RxSection"]))
    student_rows = [
        [_label("Student", styles), Paragraph(_escape(data["student_name"]), styles["RxBody"])],
        [_label("Admission", styles), Paragraph(_escape(data["admission_number"]), styles["RxBody"])],
        [_label("Course", styles), Paragraph(_escape(data["course_name"]), styles["RxBody"])],
        [_label("Batch", styles), Paragraph(_escape(data["batch_number"]), styles["RxBody"])],
    ]
    student_table = Table(student_rows, colWidths=[28 * mm, 100 * mm])
    student_table.setStyle(_info_table_style())
    story.append(student_table)

    story.append(Paragraph("FEE PARTICULARS", styles["RxSection"]))
    fee_rows = [
        [_label("Standard course fee", styles), Paragraph(_escape(data["standard_fee_display"]), styles["RxRight"])],
        [_label("Agreed course fee", styles), Paragraph(_escape(data["agreed_fee_display"]), styles["RxRight"])],
        [_label("Previously paid", styles), Paragraph(_escape(data["previous_paid_display"]), styles["RxRight"])],
        [
            Paragraph("<b>Current payment</b>", styles["RxBody"]),
            Paragraph(f"<b>{_escape(data['current_payment_display'])}</b>", styles["RxRightBold"]),
        ],
        [_label("Total paid", styles), Paragraph(_escape(data["total_paid_display"]), styles["RxRight"])],
        [_label("Outstanding balance", styles), Paragraph(_escape(data["outstanding_display"]), styles["RxRight"])],
    ]
    fee_table = Table(fee_rows, colWidths=[78 * mm, 50 * mm])
    fee_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 3), (-1, 3), LIGHT_TEAL),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(fee_table)

    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("AMOUNT RECEIVED", styles["RxSection"]))
    story.append(
        Paragraph(
            _escape(f"{data['current_payment_display']} — {data['amount_in_words']}"),
            styles["RxAmountWords"],
        )
    )

    story.append(Paragraph("PAYMENT INFORMATION", styles["RxSection"]))
    pay_rows = [
        [_label("Mode", styles), Paragraph(_escape(data["payment_mode"]), styles["RxBody"])],
        [_label("Payment ID", styles), Paragraph(_escape(data["payment_number"]), styles["RxBody"])],
        [_label("Payment date", styles), Paragraph(_escape(data["payment_date_display"]), styles["RxBody"])],
    ]
    if data["external_reference"]:
        pay_rows.append(
            [_label("Reference", styles), Paragraph(_escape(data["external_reference"]), styles["RxBody"])]
        )
    pay_rows.append(
        [_label("Received by", styles), Paragraph(_escape(data["received_by"]), styles["RxBody"])]
    )
    pay_table = Table(pay_rows, colWidths=[28 * mm, 100 * mm])
    pay_table.setStyle(_info_table_style())
    story.append(pay_table)

    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", thickness=0.6, color=BORDER, spaceBefore=1, spaceAfter=3))
    story.append(Paragraph(_escape(data["footer_computer_generated"]), styles["RxFooter"]))
    story.append(
        Paragraph(
            _escape(f"{data['copy_label']} · {data['footer_thanks']}"),
            styles["RxFooter"],
        )
    )

    def _draw_void_watermark(canvas, _doc):
        if not data["is_void"]:
            return
        canvas.saveState()
        canvas.setFillColor(colors.Color(0.7, 0.1, 0.1, alpha=0.18))
        canvas.setFont(font_bold, 54)
        canvas.translate(A5[0] / 2, A5[1] / 2)
        canvas.rotate(35)
        canvas.drawCentredString(0, 0, "VOID")
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_void_watermark, onLaterPages=_draw_void_watermark)
    return buffer.getvalue()


def _label(text: str, styles) -> Paragraph:
    return Paragraph(_escape(text), styles["RxLabel"])


def _info_table_style() -> TableStyle:
    return TableStyle(
        [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ]
    )


def _brand_paragraphs(data: dict, styles) -> list:
    address = "<br/>".join(_escape(line) for line in data["address_lines"])
    contact = (
        f"{_escape('Phone: ' + data['phone'])} · {_escape('Email: ' + data['email'])}"
        f"<br/>{_escape(data['website'])}"
    )
    return [
        Paragraph(_escape(data["company_short_name"]), styles["RxBrand"]),
        Paragraph(_escape(data["company_name"]), styles["RxCompany"]),
        Paragraph(address, styles["RxCompany"]),
        Paragraph(contact, styles["RxCompany"]),
    ]


def pdf_page_size_points() -> tuple[float, float]:
    """Expose A5 page size for tests."""
    return A5
