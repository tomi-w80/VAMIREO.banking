"""Prüfung und Darstellung der IBAN nach ISO 13616 (Prüfziffer ISO 7064 MOD 97-10)."""

import re

_IBAN = re.compile(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}")
# Länge der IBAN je Land (Auszug der SEPA-Länder; unbekannte Länder werden nur formal geprüft)
_IBAN_LENGTH = {"DE": 22, "AT": 20, "CH": 21, "NL": 18, "BE": 16, "FR": 27, "IT": 27, "ES": 24, "LU": 20, "PL": 28}


def normalize(value: str) -> str:
    """Leerzeichen entfernen und in Großbuchstaben wandeln."""
    return "".join(value.split()).upper()


def _mod97(text: str) -> int:
    digits = "".join(str(int(ch, 36)) for ch in text)
    return int(digits) % 97


def is_valid_iban(value: str) -> bool:
    v = normalize(value)
    if not _IBAN.fullmatch(v):
        return False
    expected = _IBAN_LENGTH.get(v[:2])
    if expected is not None and len(v) != expected:
        return False
    return _mod97(v[4:] + v[:4]) == 1


def format_iban(value: str) -> str:
    """IBAN in Vierergruppen für die Anzeige."""
    v = normalize(value)
    return " ".join(v[i : i + 4] for i in range(0, len(v), 4))


def german_iban(blz: str, number: str) -> str:
    """IBAN aus Bankleitzahl und Kontonummer, mit berechneter Prüfziffer."""
    bban = f"{blz}{number.zfill(10)}"
    return f"DE{98 - _mod97(f'{bban}DE00'):02d}{bban}"
