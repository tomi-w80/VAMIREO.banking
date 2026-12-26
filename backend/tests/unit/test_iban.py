"""Prüfziffer der IBAN. Nur Beispielnummern aus öffentlichen Dokumentationen, keine echten Konten (B-X-05)."""

import pytest

from app.domain import iban


@pytest.mark.parametrize("value", ["DE89370400440532013000", "de89 3704 0044 0532 0130 00", "GB82WEST12345698765432"])
def test_valid_ibans(value: str) -> None:
    assert iban.is_valid_iban(value)


@pytest.mark.parametrize("value", ["DE89370400440532013001", "DE8937040044053201300", "DE89 3704 0044", "12345"])
def test_invalid_ibans(value: str) -> None:
    assert not iban.is_valid_iban(value)


def test_format_iban() -> None:
    assert iban.format_iban("de89370400440532013000") == "DE89 3704 0044 0532 0130 00"
