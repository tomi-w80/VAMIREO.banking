"""Termine wiederkehrender Buchungen (B-I-33). Reine Rechenregeln ohne Datenbank."""

from datetime import date, timedelta

from app.domain.periods import add_months

WEEKS = {"weekly": 1, "biweekly": 2}
MONTHS = {"monthly": 1, "quarterly": 3, "halfyearly": 6, "yearly": 12}


def occurrence(first: date, interval: str, number: int) -> date:
    """Der ``number``-te Termin nach dem ersten, gezählt ab dem ersten: 31.01., 28.02., 31.03."""
    if interval in WEEKS:
        return first + timedelta(weeks=WEEKS[interval] * number)
    return add_months(first, MONTHS[interval] * number)


def following(first: date, interval: str, day: date) -> date:
    """Erster Termin nach ``day``."""
    number = 0
    if day >= first:
        if interval in WEEKS:
            number = (day - first).days // (7 * WEEKS[interval])
        else:
            number = ((day.year - first.year) * 12 + day.month - first.month) // MONTHS[interval]
    while occurrence(first, interval, number) <= day:
        number += 1
    return occurrence(first, interval, number)
