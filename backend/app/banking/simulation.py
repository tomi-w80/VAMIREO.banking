"""Simulationsbank (B-F-15): erfundene Konten und Umsätze, keine Verbindung nach außen.

Alles ergibt sich aus Kennung und Datum. Derselbe Tag liefert deshalb immer dieselben Umsätze, und mit jedem Tag kommen
neue hinzu. Die Umsätze durchlaufen als MT940 denselben Leser wie die einer echten Bank.
"""

import base64
import hashlib
import json
import random
from datetime import date, timedelta
from decimal import Decimal

from app.banking.base import (
    BankError,
    BankSession,
    Choice,
    Credentials,
    Dialogue,
    Fetched,
    Polling,
    Prompt,
    RemoteAccount,
)
from app.core.time import berlin_today
from app.domain import bank_statements as bs
from app.domain.iban import german_iban

PIN = "12345"
TAN = "123456"
HISTORY_DAYS = 180
_METHODS = {"app": "Simulations-App", "tan": "Simulations-TAN"}
#: So oft fragt die Anwendung nach, bis die Simulations-App „bestätigt“
_POLLS = 3
_START = date(2024, 1, 1)

# Gegenseite, Verwendungszweck, kleinster und größter Betrag in Cent
_SHOPS = (
    ("Frischo Markt", "Einkauf Filiale 12", 900, 6500),
    ("Bäckerei Krume", "Danke für Ihren Einkauf", 250, 1200),
    ("Tankhof Nord", "Tanken Säule 4", 3500, 7800),
    ("Apotheke am Tor", "Rechnung", 500, 3200),
    ("Lesewelt Buchhandel", "Bestellung", 900, 4500),
)


def _picture() -> str:
    """Bildaufgabe als kleines, gekennzeichnetes SVG."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' width='180' height='90'><rect width='180' height='90' fill='#fff'/>"
        "<text x='90' y='38' font-size='15' text-anchor='middle' fill='#123'>Simulation</text>"
        f"<text x='90' y='64' font-size='18' text-anchor='middle' fill='#123'>TAN {TAN}</text></svg>"
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


class SimulationSession(BankSession):
    def __init__(self, credentials: Credentials, dialogue: Dialogue) -> None:
        self._c = credentials
        self._dialogue = dialogue
        self.method = credentials.method
        seed = int(hashlib.sha256(f"simulation:{credentials.login}".encode()).hexdigest()[:8], 16)
        self._number = 1_000_000_000 + seed % 8_000_000_000

    def login(self) -> None:
        if self._c.pin != PIN:
            raise BankError("pin_wrong", ["9942"])
        known = json.loads(self._c.state)["approved"] if self._c.state else None
        if not self.method or known is None:
            choices = tuple(Choice(k, f"{v} (Simulation)") for k, v in _METHODS.items())
            self.method = self._dialogue.ask(Prompt("method", choices=choices))
            if self.method not in _METHODS:
                raise BankError("cancelled")
        self.method_name = f"{_METHODS[self.method]} (Simulation)"
        if known is None or (berlin_today() - date.fromisoformat(known)).days > 90:
            self._approve()
            known = berlin_today().isoformat()
        self._approved = known

    def _approve(self) -> None:
        if self.method == "app":
            polls = iter(range(1, 1000))
            text = "Simulation: Die Freigabe erfolgt nach einigen Sekunden von selbst."
            self._dialogue.confirm(
                Prompt("confirm", text, method=self.method_name), lambda: next(polls) >= _POLLS, Polling(1, 1, 60)
            )
            return
        prompt = Prompt("tan", "Simulation: Bitte geben Sie die TAN aus dem Bild ein.", image=_picture(),
                        method=self.method_name)  # fmt: skip
        if self._dialogue.ask(prompt) != TAN:
            raise BankError("tan_wrong", ["9941"])

    def accounts(self) -> list[RemoteAccount]:
        def account(i: int, type_: str, product: str, balance: bool, transactions: bool) -> RemoteAccount:
            number = str(self._number + i)
            iban = german_iban(self._c.blz, number)
            return RemoteAccount(iban, iban, number, None, self._c.blz, None, type_, product, "Erika Beispiel",
                                 "EUR", balance, transactions)  # fmt: skip

        return [
            account(0, "girokonto", "Giro (Simulation)", True, True),
            account(1, "tagesgeld", "Tagesgeld (Simulation)", True, True),
            account(2, "kreditkarte", "Kreditkarte (Simulation)", True, False),
            account(3, "sonstiges", "Depot (Simulation)", False, False),
        ]

    def _day(self, account: RemoteAccount, day: date) -> list[tuple[Decimal, str, str, str, str]]:
        """Umsätze eines Tages: Betrag, Gegenseite, Gegen-IBAN, Verwendungszweck, Buchungstext."""
        giro, savings = str(self._number), str(self._number + 1)
        out: list[tuple[Decimal, str, str, str, str]] = []
        if account.type == "tagesgeld":
            if day.day == 5:
                out.append(
                    (Decimal("150.00"), "Erika Beispiel", german_iban(self._c.blz, giro), "Sparen", "GUTSCHRIFT")
                )
            return out
        if day.day == 28:
            out.append((Decimal("2480.00"), "Musterwerk GmbH", german_iban(self._c.blz, "1111111111"),
                        f"Gehalt {day:%m/%Y}", "GEHALT"))  # fmt: skip
        if day.day == 1:
            out.append((Decimal("-820.00"), "Hausverwaltung Muster", german_iban(self._c.blz, "2222222222"),
                        f"Miete {day:%m/%Y}", "DAUERAUFTRAG"))  # fmt: skip
        if day.day == 5:
            out.append(
                (Decimal("-150.00"), "Erika Beispiel", german_iban(self._c.blz, savings), "Sparen", "DAUERAUFTRAG")
            )
        rnd = random.Random(f"{self._number}:{day}")  # noqa: S311 – erfundene Umsätze, kein Geheimnis
        for shop, purpose, low, high in rnd.sample(_SHOPS, rnd.choice((0, 1, 1, 2))):
            amount = -Decimal(rnd.randint(low, high)) / 100
            out.append((amount, shop, german_iban(self._c.blz, "3333333333"), purpose, "KARTENZAHLUNG"))
        return out

    def balance(self, account: RemoteAccount) -> tuple[Decimal, date]:
        today = berlin_today()
        if account.type == "kreditkarte":
            return Decimal("-184.30"), today
        start = Decimal("1500.00") if account.type == "girokonto" else Decimal("3000.00")
        days = (today - _START).days + 1
        moved = sum((a for i in range(days) for a, *_ in self._day(account, _START + timedelta(i))), Decimal("0.00"))
        return start + moved, today

    def transactions(self, account: RemoteAccount, since: date | None) -> Fetched:
        today = berlin_today()
        first = max(since or date.min, today - timedelta(days=HISTORY_DAYS))
        booked = [(first + timedelta(i), e) for i in range((today - first).days + 1)
                  for e in self._day(account, first + timedelta(i))]  # fmt: skip
        tomorrow = today + timedelta(days=1)
        waiting = [(tomorrow, e) for e in self._day(account, tomorrow)]
        return Fetched(
            bs.parse_mt940(_mt940(account, booked)),
            bs.parse_mt940(_mt940(account, waiting), pending=True).entries if waiting else [],
            HISTORY_DAYS,
        )

    def state(self) -> bytes | None:
        return json.dumps({"approved": self._approved}).encode()

    def close(self) -> None:
        return None


def _mt940(account: RemoteAccount, items: list[tuple[date, tuple[Decimal, str, str, str, str]]]) -> bytes:
    lines = [":20:SIMULATION", f":25:{account.blz}/{account.number}", ":28C:0"]
    for day, (amount, name, iban, purpose, text) in items:
        mark = "D" if amount < 0 else "C"
        value = f"{abs(amount):.2f}".replace(".", ",")
        lines.append(f":61:{day:%y%m%d}{day:%m%d}{mark}{value}NMSCNONREF")
        lines.append(f":86:105?00{text}?20SVWZ+{purpose}?31{iban}?32{name}")
    return "\r\n".join([*lines, "-", ""]).encode()
