"""Wiederkehrende Zahlungen aus vergangenen Buchungen erkennen (B-A-07). Reine Rechenregeln ohne Datenbank."""

import hashlib
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from statistics import median
from typing import Any

from app.domain.periods import add_months, month_end

LOOKBACK = 800  # Tage; jährliche Zahlungen müssen zweimal vorkommen


@dataclass(frozen=True)
class Interval:
    key: str
    months: int  # 0: wöchentlich
    low: int
    high: int
    least: int  # nötige Buchungen
    grace: int  # so viele Tage darf die nächste Zahlung überfällig sein, bevor die Reihe als beendet gilt


INTERVALS = (
    Interval("weekly", 0, 6, 8, 5, 4),
    Interval("monthly", 1, 25, 36, 3, 10),
    Interval("quarterly", 3, 82, 101, 3, 20),
    Interval("halfyearly", 6, 170, 196, 3, 30),
    Interval("yearly", 12, 350, 381, 2, 30),
)


@dataclass(frozen=True)
class Item:
    day: date
    amount: Decimal
    group: str  # Konto, Richtung und Gegenseite
    ref: Any = None


@dataclass(frozen=True)
class Series:
    key: str
    interval: Interval
    amount: Decimal
    items: tuple[Item, ...]
    next_day: date

    def due(self, until: date) -> list[date]:
        """Voraussichtliche Tage bis einschließlich ``until``."""
        out, n, day = [], 0, self.next_day
        while day <= until:
            out.append(day)
            n += 1
            m = self.interval.months
            day = add_months(self.next_day, n * m) if m else self.next_day + timedelta(days=7 * n)
        return out


def group_text(value: str) -> str:
    """Gegenseite ohne wechselnde Nummern und Schreibweisen."""
    return " ".join(re.sub(r"[\d\W_]+", " ", value.lower()).split())


def _interval(days: Sequence[date]) -> Interval | None:
    gaps = [(b - a).days for a, b in zip(days, days[1:], strict=False)][-6:]
    if not gaps:
        return None
    for i in INTERVALS:
        outside = sum(not i.low <= g <= i.high for g in gaps)
        if len(days) >= i.least and i.low <= median(gaps) <= i.high and outside <= (1 if len(gaps) >= 5 else 0):
            return i
    return None


def _clusters(items: Sequence[Item]) -> list[list[Item]]:
    """Gleiche Gegenseite, aber verschiedene Verträge: nach ähnlichem Betrag trennen."""
    out: list[list[Item]] = []
    for item in sorted(items, key=lambda i: (abs(i.amount), i.day)):
        if out and abs(item.amount) <= abs(out[-1][-1].amount) * Decimal("1.1"):
            out[-1].append(item)
        else:
            out.append([item])
    return [sorted(c, key=lambda i: i.day) for c in out]


def _next(items: Sequence[Item], interval: Interval) -> date:
    last = items[-1].day
    if not interval.months:
        return last + timedelta(days=7)
    usual = [i.day.day for i in items[-6:]]
    target = add_months(last, interval.months)
    if max(usual) - min(usual) > 10:  # Monatswechsel, etwa 31. und 1.
        return target
    # Verschiebt ein Wochenende eine Zahlung, zählt danach wieder der übliche Tag
    return target.replace(day=min(int(median(usual)), month_end(target).day))


def _series(items: Sequence[Item], today: date, similar: bool) -> Series | None:
    interval = _interval([i.day for i in items])
    if interval is None:
        return None
    if interval.least < 3 and not similar:
        # Zwei Buchungen im Jahresabstand sind nur bei ähnlichem Betrag ein Hinweis
        a, b = sorted(abs(i.amount) for i in items[-2:])
        if b > a * Decimal("1.25"):
            return None
    following = _next(items, interval)
    if following + timedelta(days=interval.grace) < today:
        return None
    recent = sorted(i.amount for i in items[-3:])
    amount = recent[len(recent) // 2] if len(recent) > 2 else items[-1].amount
    text = f"{items[0].group}|{interval.key}|{abs(amount):.0f}"
    return Series(hashlib.sha256(text.encode()).hexdigest(), interval, amount, tuple(items), following)


def detect(items: Iterable[Item], today: date) -> list[Series]:
    groups: dict[str, list[Item]] = defaultdict(list)
    for item in items:
        groups[item.group].append(item)
    found: list[Series] = []
    for members in groups.values():
        members.sort(key=lambda i: i.day)
        if whole := _series(members, today, False):
            found.append(whole)
        else:
            found += [s for c in _clusters(members) if len(c) > 1 and (s := _series(c, today, True))]
    return sorted(found, key=lambda s: (s.next_day, s.items[-1].group, s.amount))
