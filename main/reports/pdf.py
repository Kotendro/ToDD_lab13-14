from __future__ import annotations

__all__ = [
    "build_report_pdf",
    "build_pdf_filename",
]

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_FONTS_REGISTERED = False


def _register_fonts() -> None:
    """Зарегистрировать шрифты с кириллицей для ReportLab."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return

    font_dir = Path(settings.BASE_DIR) / "static" / "fonts"
    regular = font_dir / "NotoSans-Regular.ttf"
    bold = font_dir / "NotoSans-Bold.ttf"

    if not regular.exists() or not bold.exists():
        raise RuntimeError(
            "Не найдены шрифты для PDF. Ожидались файлы "
            f"{regular} и {bold}."
        )

    pdfmetrics.registerFont(TTFont("NotoSans", str(regular)))
    pdfmetrics.registerFont(TTFont("NotoSans-Bold", str(bold)))
    pdfmetrics.registerFontFamily("NotoSans", normal="NotoSans", bold="NotoSans-Bold")
    _FONTS_REGISTERED = True


def build_pdf_filename(report_key: str) -> str:
    """Имя файла с отчётом (только ASCII, чтобы не ломать заголовки)."""
    return f"{report_key}_report_{timezone.localdate():%Y-%m-%d}.pdf"


def build_report_pdf(report) -> bytes:
    """
    Сформировать PDF-файл отчёта со списком документов.

    Страница альбомная (в списке посылок много колонок), ширины колонок
    берутся из report.column_widths пропорционально ширине страницы.
    Шапка таблицы повторяется на каждой странице, под таблицей - итоги.
    """
    _register_fonts()

    title_style = ParagraphStyle(
        "ReportTitle", fontName="NotoSans-Bold", fontSize=16, leading=20, spaceAfter=6
    )
    normal_style = ParagraphStyle("ReportNormal", fontName="NotoSans", fontSize=10, leading=14)
    cell_style = ParagraphStyle("ReportCell", fontName="NotoSans", fontSize=8, leading=10)
    header_style = ParagraphStyle("ReportHeader", fontName="NotoSans-Bold", fontSize=8, leading=10)
    empty_style = ParagraphStyle(
        "ReportEmpty",
        fontName="NotoSans",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#4b5563"),
    )

    page_size = landscape(A4)
    margin = 12 * mm
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
        title=report.title,
        author="Курьерская доставка",
    )

    elements = [
        Paragraph(report.title, title_style),
        Paragraph(f"Параметры: {escape(report.parameters_label)}", normal_style),
        Paragraph(f"Сформирован: {timezone.localdate():%d.%m.%Y}", normal_style),
        Spacer(1, 5 * mm),
    ]

    if not report.has_data:
        elements.append(Paragraph("По заданным параметрам документов не найдено.", empty_style))
        document.build(elements)
        return buffer.getvalue()

    available_width = page_size[0] - 2 * margin
    weights = report.column_widths or [1] * len(report.header)
    col_widths = [available_width * weight / sum(weights) for weight in weights]

    data = [[Paragraph(escape(title), header_style) for title in report.header]]
    data += [[Paragraph(escape(value), cell_style) for value in row] for row in report.rows]

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d1d5db")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(table)

    if report.totals:
        elements += [
            Spacer(1, 4 * mm),
            Paragraph(
                " · ".join(
                    f"<b>{escape(label)}:</b> {escape(value)}" for label, value in report.totals
                ),
                normal_style,
            ),
        ]

    document.build(elements)
    return buffer.getvalue()
