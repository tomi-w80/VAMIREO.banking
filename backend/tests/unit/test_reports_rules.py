"""Zeiträume, wiederkehrende Zahlungen und Ausgabeformate ohne Datenbank (B-A-01, B-A-05, B-A-07)."""

import io
import subprocess
import sys
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.domain import periods
from app.domain.periods import add_months
from app.domain.recurring import Item, detect, group_text
from app.services import exports, pdf
from app.services.pdf import scale

TODAY = date(2026, 7, 15)


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        # laufender Monat: nur bis heute vergleichen
        ((2026, 7, 1), (2026, 7, 31), ((2026, 6, 1), (2026, 6, 15), (2026, 7, 15))),
        # voller Monat: unterschiedlich lange Monate
        ((2026, 3, 1), (2026, 3, 31), ((2026, 2, 1), (2026, 2, 28), (2026, 3, 31))),
        ((2026, 2, 1), (2026, 2, 28), ((2026, 1, 1), (2026, 1, 31), (2026, 2, 28))),
        # laufendes und volles Jahr
        ((2026, 1, 1), (2026, 12, 31), ((2025, 1, 1), (2025, 7, 15), (2026, 7, 15))),
        ((2025, 1, 1), (2025, 12, 31), ((2024, 1, 1), (2024, 12, 31), (2025, 12, 31))),
        # freier Zeitraum: gleich viele Tage unmittelbar davor
        ((2026, 6, 10), (2026, 6, 19), ((2026, 5, 31), (2026, 6, 9), (2026, 6, 19))),
    ],
)
def test_previous_period(start, end, expected):
    assert periods.previous(date(*start), date(*end), TODAY) == tuple(date(*d) for d in expected)


def test_buckets_cover_the_period_without_overlap():
    b = periods.buckets(date(2025, 11, 10), date(2026, 2, 5), "month")
    assert b[0] == (date(2025, 11, 10), date(2025, 11, 30)) and b[-1] == (date(2026, 2, 1), date(2026, 2, 5))
    assert all(y[0] == x[1] + timedelta(days=1) for x, y in zip(b, b[1:], strict=False))
    assert [x[0].year for x in periods.buckets(date(2024, 5, 1), date(2026, 3, 1), "year")] == [2024, 2025, 2026]


def monthly(day, amount, count=6, group="a|out|miete", months=1):
    return [Item(add_months(date(2026, 7, day), -months * n), Decimal(amount), group) for n in range(count)][::-1]


def test_monthly_payment_keeps_its_usual_day():
    items = monthly(3, "-850.00")
    items[-1] = Item(date(2026, 7, 5), Decimal("-850.00"), "a|out|miete")  # Wochenende
    (s,) = detect(items, TODAY)
    assert (s.interval.key, s.amount, s.next_day) == ("monthly", Decimal("-850.00"), date(2026, 8, 3))
    assert s.due(date(2026, 10, 10)) == [date(2026, 8, 3), date(2026, 9, 3), date(2026, 10, 3)]


def test_month_end_does_not_drift():
    items = [Item(d, Decimal("-9.99"), "x") for d in (date(2026, 4, 30), date(2026, 5, 31), date(2026, 6, 30))]
    (s,) = detect(items, TODAY)
    assert s.next_day == date(2026, 7, 30)
    january = [Item(d, Decimal("-9.99"), "x") for d in (date(2025, 11, 30), date(2025, 12, 31), date(2026, 1, 31))]
    (s,) = detect(january, date(2026, 2, 1))
    assert s.due(date(2026, 4, 30)) == [date(2026, 2, 28), date(2026, 3, 28), date(2026, 4, 28)]


def test_two_contracts_with_the_same_company_are_separated():
    items = monthly(1, "-12.00", group="v") + monthly(1, "-48.50", group="v")
    assert sorted(s.amount for s in detect(items, TODAY)) == [Decimal("-48.50"), Decimal("-12.00")]


def test_irregular_purchases_and_ended_contracts_are_ignored():
    days = [2, 5, 6, 13, 15, 27, 29, 44, 47, 60, 63, 71]
    shop = [Item(TODAY - timedelta(days=d), Decimal(-20 - d), "markt") for d in days]
    ended = [Item(add_months(i.day, -4), i.amount, "alt") for i in monthly(1, "-30.00")]
    assert detect(shop + ended, TODAY) == []


def test_yearly_needs_two_similar_amounts():
    first, second = date(2025, 5, 2), date(2026, 5, 4)
    (s,) = detect([Item(first, Decimal("-300"), "kfz"), Item(second, Decimal("-318"), "kfz")], TODAY)
    assert s.interval.key == "yearly" and s.amount == Decimal("-318") and s.next_day.year == 2027
    assert detect([Item(first, Decimal("-300"), "k"), Item(second, Decimal("-90"), "k")], TODAY) == []


def test_names_are_compared_without_changing_numbers():
    assert group_text("Stadtwerke  Beispiel, RNr. 4711") == group_text("STADTWERKE BEISPIEL RNR 0815") != ""
    assert group_text("12345") == ""


def test_csv_neutralizes_formulas_and_uses_german_numbers():
    table = exports.Table(["A", "B"], [["=1+1", Decimal("-1234.50")], ["@x;y", date(2026, 1, 2)], ["-3", None]])
    data = exports.to_csv(exports.Document("Titel", "Zeit", [], [table])).decode("utf-8-sig")
    assert data.splitlines()[:4] == ["A;B", "'=1+1;-1234,50", '"\'@x;y";02.01.2026', "'-3;"]


def test_german_amounts():
    assert exports.german(Decimal("-1234567.80")) == "-1.234.567,80"


@pytest.mark.parametrize(("low", "high"), [("0", "0"), ("-3", "12"), ("0", "9999.99"), ("-500", "-20"), ("0", "0.05")])
def test_axis_includes_zero_and_all_values(low, high):
    ticks, a, b = scale(Decimal(low), Decimal(high))
    assert a <= min(float(low), 0) and b >= max(float(high), 0) and 0 in ticks and 2 <= len(ticks) <= 7


def test_pillow_reads_only_logo_formats_and_never_calculates():
    """Begründung der Ausnahme für CVE-2026-137940 in der CI: kein TIFF, kein ImageMath."""
    tiff = io.BytesIO()
    pdf.Picture.new("I", (2, 2)).save(tiff, "TIFF")
    db = SimpleNamespace(get=lambda *_: SimpleNamespace(data=tiff.getvalue()))
    with pytest.raises(OSError):
        pdf._logo(db)
    code = "import sys, app.services.pdf, reportlab.lib.utils; sys.exit('PIL.ImageMath' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0  # noqa: S603
