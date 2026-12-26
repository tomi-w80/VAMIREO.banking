"""Auswertungen als PDF: Logo und Angaben des Haushalts, Diagramm und Tabellen (B-A-05, TA-O01, TA-O03).

Die Schrift liegt bei (DejaVu Sans), damit Umlaute, Sonderzeichen und „€“ überall gleich erscheinen. Texte aus Buchungen
und Konten werden maskiert, bevor sie in die Auszeichnung von ReportLab gelangen.
"""

import io
from decimal import Decimal
from functools import lru_cache
from html import escape
from math import ceil, floor, log10
from pathlib import Path
from typing import Any

from PIL import Image as Picture
from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Flowable, KeepTogether, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle
from reportlab.platypus import Table as Grid
from sqlalchemy.orm import Session

from app.api.public.branding import original_logo
from app.core.time import format_berlin, utcnow
from app.models import BrandingAsset
from app.services.exports import Cell, Chart, Document, Table, german
from app.services.organization import get_organization
from app.version import PRODUCT_NAME

FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"
INK, MUTED, LINE = colors.HexColor("#16212f"), colors.HexColor("#5a6778"), colors.HexColor("#d5dce6")
NAVY, HEAD = colors.HexColor("#002b66"), colors.HexColor("#eef2f7")
SERIES = (colors.HexColor("#257de0"), colors.HexColor("#f47230"))
WIDTH = A4[0] - 36 * mm


@lru_cache
def _fonts() -> None:
    pdfmetrics.registerFont(TTFont("DejaVu", str(FONTS / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONTS / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold")


def _style(size: float, color: Any = INK, bold: bool = False, **extra: Any) -> ParagraphStyle:
    font = "DejaVu-Bold" if bold else "DejaVu"
    return ParagraphStyle(f"s{size}{bold}", fontName=font, fontSize=size, leading=size * 1.35, textColor=color, **extra)


def _logo(db: Session) -> Picture.Image:
    asset = db.get(BrandingAsset, "logo")
    # Nur die Formate, die auch das Hochladen erlaubt; andere Leser von Pillow bleiben ungenutzt
    data = io.BytesIO(asset.data if asset else original_logo())
    picture = Picture.open(data, formats=("PNG", "JPEG", "WEBP"))
    picture.load()
    picture.thumbnail((900, 400))
    # Durchsichtige Flächen auf Weiß, Formen und Farben unverändert (TA-O05)
    rgba = picture.convert("RGBA")
    flat = Picture.new("RGB", rgba.size, "white")
    flat.paste(rgba, mask=rgba.getchannel("A"))
    return flat


class _Pages(Canvas):
    """Fußzeile mit „Seite x von y“: Die Gesamtzahl steht erst am Ende fest."""

    footer = ""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._states: list[dict[str, Any]] = []

    def showPage(self) -> None:  # noqa: N802
        self._states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        for number, state in enumerate(self._states, 1):
            self.__dict__.update(state)
            self.setFont("DejaVu", 7)
            self.setFillColor(MUTED)
            self.drawString(18 * mm, 10 * mm, self.footer)
            self.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Seite {number} von {len(self._states)}")
            super().showPage()
        super().save()


def _header(db: Session) -> Flowable:
    from reportlab.platypus import Image

    org = get_organization(db)
    logo = _logo(db)
    scale = min(52 * mm / logo.width, 18 * mm / logo.height)
    data = io.BytesIO()
    logo.save(data, "PNG")
    data.seek(0)
    image = Image(data, logo.width * scale, logo.height * scale, hAlign="LEFT")
    place = " ".join(p for p in (org.postal_code, org.city) if p)
    lines = [f"<b>{escape(org.name)}</b>", *(escape(v) for v in (org.street, place, org.phone, org.email) if v)]
    text = Paragraph("<br/>".join(lines), _style(8, MUTED, alignment=TA_RIGHT))
    grid = Grid([[image, text]], colWidths=[60 * mm, WIDTH - 60 * mm])
    grid.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ]
        )
    )
    return grid


# ------------------------------------------------------------------------------------------------- Tabellen


def _cell(value: Cell) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return german(value)
    return escape(value) if isinstance(value, str) else f"{value:%d.%m.%Y}" if hasattr(value, "year") else str(value)


def _numeric(table: Table, column: int) -> bool:
    return any(isinstance(r[column], Decimal | int) for r in table.rows) or table.columns[column] == "Anteil"


def _table(table: Table) -> Flowable:
    n = len(table.columns)
    numeric = [_numeric(table, c) for c in range(n)]
    size = 8 if n <= 5 else 7.5
    body: list[list[Any]] = [
        [
            Paragraph(escape(c), _style(size - 0.5, INK, True, alignment=TA_RIGHT if numeric[i] else 0))
            for i, c in enumerate(table.columns)
        ]
    ]
    style: list[tuple[Any, ...]] = [
        ("BACKGROUND", (0, 0), (-1, 0), HEAD),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for number, row in enumerate(table.rows):
        strong = number in table.strong
        body.append(
            [
                Paragraph(
                    _cell(c),
                    _style(size, INK, strong, alignment=TA_RIGHT)
                    if numeric[i]
                    else _style(size, INK, strong, leftIndent=10 if i == 0 and number in table.indent else 0),
                )
                for i, c in enumerate(row)
            ]
        )
    first = 0.34 if n <= 4 else 0.28
    rest = (1 - first) / (n - 1)
    grid = LongTable(body, colWidths=[WIDTH * first, *[WIDTH * rest] * (n - 1)], repeatRows=1)
    grid.setStyle(TableStyle(style))
    return grid


# ------------------------------------------------------------------------------------------------- Diagramme


def scale(low: Decimal, high: Decimal, zero: bool = True) -> tuple[list[float], float, float]:
    """Runde Achsenwerte, die alle Werte einschließen; Balken beginnen immer bei 0, eine Linie muss es nicht."""
    a, b = (min(float(low), 0.0), max(float(high), 0.0)) if zero else (float(low), float(high))
    if a == b:
        a, b = a - (0 if zero else 1), b + 1
    raw = (b - a) / 4
    magnitude = 10 ** floor(log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    first, last = floor(a / step + 1e-9), ceil(b / step - 1e-9)
    ticks = [i * step for i in range(first, last + 1)]
    return ticks, ticks[0], ticks[-1]


def _axis(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".") if abs(value) >= 10 or value == 0 else german(Decimal(f"{value:.2f}"))


def _label(d: Drawing, x: float, y: float, text: str, anchor: str = "start", color: Any = MUTED) -> None:
    d.add(String(x, y, text, fontName="DejaVu", fontSize=7, fillColor=color, textAnchor=anchor))


def _shorten(text: str, width: float) -> str:
    while text and pdfmetrics.stringWidth(text, "DejaVu", 7) > width:
        text = text[:-2] + "…" if len(text) > 2 else ""
    return text


def _bars(chart: Chart) -> Drawing:
    """Waagerechte Balken, je Kategorie einer, mit Betrag am Ende."""
    values = [v or Decimal(0) for v in chart.series[0][1]]
    row, left, right = 14.0, 45 * mm, 24 * mm
    d = Drawing(WIDTH, row * len(values) + 4)
    high = float(max(values)) or 1.0
    for i, (name, value) in enumerate(zip(chart.labels, values, strict=True)):
        y = d.height - (i + 1) * row
        _label(d, 0, y + 3, _shorten(name, left - 6), color=INK)
        width = (WIDTH - left - right) * float(value) / high
        d.add(Rect(left, y + 1, max(width, 0.5), 9, fillColor=SERIES[0], strokeColor=None))
        _label(d, left + width + 4, y + 3, f"{german(value)} €", color=INK)
    return d


def _plot(chart: Chart) -> Drawing:
    """Säulen oder Linie über einer gemeinsamen Achse in Euro."""
    known = [v for _, vs in chart.series for v in vs if v is not None] or [Decimal(0)]
    ticks, low, high = scale(min(known), max(known), zero=chart.kind != "line")
    left, bottom, top = 17 * mm, 14.0, 16.0
    d = Drawing(WIDTH, 62 * mm)
    plot_w, plot_h = WIDTH - left, d.height - bottom - top

    def y(value: float) -> float:
        return bottom + (value - low) / (high - low) * plot_h

    _label(d, 0, d.height - 8, "EUR")
    for t in ticks:
        d.add(Line(left, y(t), WIDTH, y(t), strokeColor=MUTED if t == 0 else LINE, strokeWidth=0.6 if t == 0 else 0.4))
        _label(d, left - 4, y(t) - 2.5, _axis(t), "end")
    n = len(chart.labels)
    slot = plot_w / max(n, 1)
    every = max(1, ceil(n * 34 / plot_w))
    if chart.kind == "columns":
        width = min((slot - 6) / len(chart.series), 16)
        for i in range(n):
            x0 = left + slot * i + (slot - width * len(chart.series)) / 2
            for s, (_, values) in enumerate(chart.series):
                value = float(values[i] or 0)
                d.add(
                    Rect(x0 + s * width, y(min(value, 0)), max(width - 1.5, 0.8), abs(y(value) - y(0)),
                         fillColor=SERIES[s], strokeColor=None)
                )  # fmt: skip
        x = left
        for s, (name, _) in enumerate(chart.series):
            d.add(Rect(x, d.height - 8, 7, 7, fillColor=SERIES[s], strokeColor=None))
            _label(d, x + 11, d.height - 7, name, color=INK)
            x += 75
    else:
        points = [
            None if v is None else (left + slot * (i + 0.5), y(float(v))) for i, v in enumerate(chart.series[0][1])
        ]
        for i in range(1, n):
            a, b = points[i - 1], points[i]
            if a and b:
                dashed = chart.uncertain[i] or chart.uncertain[i - 1]
                line = PolyLine([*a, *b], strokeColor=SERIES[0], strokeWidth=1.6)
                if dashed:
                    line.strokeDashArray = [3, 2]
                    line.strokeColor = MUTED
                d.add(line)
        if n and (last := points[-1]):
            d.add(Circle(*last, 3, fillColor=SERIES[0], strokeColor=colors.white, strokeWidth=1))
    for i in range(0, n, every):
        _label(d, left + slot * (i + 0.5), 3, chart.labels[i], "middle")
    return d


def render(db: Session, doc: Document) -> bytes:
    _fonts()
    out = io.BytesIO()
    template = SimpleDocTemplate(
        out, pagesize=A4, leftMargin=18 * mm - 6, rightMargin=18 * mm - 6, topMargin=14 * mm, bottomMargin=18 * mm,
        title=f"{doc.title}, {doc.period}", author=get_organization(db).name, creator=PRODUCT_NAME, lang="de",
    )  # fmt: skip
    names = ", ".join(
        escape(a.name) + (" (Simulation)" if a.simulated else "") + (" (archiviert)" if a.archived else "")
        for a in doc.accounts
    )
    count = "1 Konto" if len(doc.accounts) == 1 else f"{len(doc.accounts)} Konten"
    story: list[Flowable] = [
        _header(db),
        Spacer(1, 6 * mm),
        Paragraph(escape(doc.title), _style(16, NAVY, True)),
        Paragraph(escape(doc.period), _style(10)),
        Spacer(1, 2 * mm),
        Paragraph(f"<b>Einbezogen ({count}):</b> {names or 'keine'}", _style(8)),
        Spacer(1, 5 * mm),
    ]
    if doc.chart and doc.chart.labels:
        story += [_bars(doc.chart) if doc.chart.kind == "bars" else _plot(doc.chart), Spacer(1, 5 * mm)]
    for t in doc.tables:
        if t.title:
            story.append(
                Paragraph(escape(t.title), _style(11, NAVY, True, spaceBefore=6, spaceAfter=4, keepWithNext=1))
            )
        story += [_table(t), Spacer(1, 4 * mm)]
    story.append(KeepTogether([Paragraph(escape(n), _style(7.5, MUTED)) for n in doc.notes]))
    footer = f"{PRODUCT_NAME} · erstellt am {format_berlin(utcnow())}"
    template.build(story, canvasmaker=type("Pages", (_Pages,), {"footer": footer}))
    return out.getvalue()
