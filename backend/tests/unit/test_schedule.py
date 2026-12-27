"""Termine wiederkehrender Buchungen (B-I-33)."""

from datetime import date

import pytest

from app.domain.schedule import following


@pytest.mark.parametrize(
    ("first", "interval", "day", "expected"),
    [
        (date(2026, 1, 31), "monthly", date(2026, 1, 31), date(2026, 2, 28)),
        (date(2026, 1, 31), "monthly", date(2026, 2, 28), date(2026, 3, 31)),
        (date(2024, 2, 29), "yearly", date(2024, 2, 29), date(2025, 2, 28)),
        (date(2024, 2, 29), "yearly", date(2027, 2, 28), date(2028, 2, 29)),
        (date(2026, 11, 30), "quarterly", date(2026, 11, 30), date(2027, 2, 28)),
        (date(2026, 8, 31), "halfyearly", date(2027, 2, 28), date(2027, 8, 31)),
        (date(2026, 12, 28), "weekly", date(2026, 12, 28), date(2027, 1, 4)),
        (date(2026, 12, 28), "biweekly", date(2027, 1, 5), date(2027, 1, 11)),
        (date(2026, 5, 5), "monthly", date(2026, 1, 1), date(2026, 5, 5)),
    ],
)
def test_following(first, interval, day, expected):
    assert following(first, interval, day) == expected
