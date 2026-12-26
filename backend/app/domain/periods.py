"""Zeiträume der Auswertungen: Monate, Vorzeitraum, Abschnitte (B-A-01, B-A-03)."""

from calendar import monthrange
from datetime import date, timedelta


def month_start(day: date) -> date:
    return day.replace(day=1)


def month_end(day: date) -> date:
    return day.replace(day=monthrange(day.year, day.month)[1])


def add_months(day: date, months: int) -> date:
    """Gleicher Tag in einem anderen Monat, sonst dessen letzter Tag."""
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def months_between(start: date, end: date) -> int:
    """Zahl der berührten Kalendermonate."""
    return (end.year - start.year) * 12 + end.month - start.month + 1


def previous(start: date, end: date, today: date) -> tuple[date, date, date]:
    """Vorzeitraum: (Beginn, Ende, verglichenes Ende des gewählten Zeitraums).

    Beginnt der Zeitraum am Monatsersten, wird um ganze Monate verschoben, sonst um ebenso viele Tage. Ein laufender
    Zeitraum wird nur bis heute verglichen: Dezember bis zum 26. mit November bis zum 26.
    """
    effective = min(end, today) if start <= today else end
    if start.day == 1:
        shift = months_between(start, end)
        last = add_months(effective, -shift)
        if effective == month_end(effective):
            last = month_end(last)
        return add_months(start, -shift), last, effective
    days = (end - start).days + 1
    return start - timedelta(days=days), effective - timedelta(days=days), effective


def buckets(start: date, end: date, unit: str) -> list[tuple[date, date]]:
    """Zeitraum in Monate oder Jahre teilen; Randabschnitte sind entsprechend kürzer."""
    out: list[tuple[date, date]] = []
    cursor = start
    while cursor <= end:
        stop = month_end(cursor) if unit == "month" else date(cursor.year, 12, 31)
        out.append((cursor, min(stop, end)))
        cursor = stop + timedelta(days=1)
    return out
