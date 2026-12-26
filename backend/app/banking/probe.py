"""Testabruf im Terminal (B-F-13): prüft den Zugang zu einer Bank, ohne etwas zu speichern.

Aufruf auf dem eigenen Server:  docker compose exec bank python -m app.banking.probe

Liest nur. Die Ausgabe enthält weder Kennung und PIN noch Namen, vollständige Kontonummern oder Beträge und lässt sich
deshalb für eine Fehlermeldung weitergeben.
"""

import getpass
import sys
import time
from collections.abc import Callable

from sqlalchemy import select

from app.banking.base import BankError, Credentials, Dialogue, Polling, Prompt, scrub
from app.banking.sessions import open_session
from app.db.session import get_sessionmaker
from app.models import Bank
from app.services import bank_settings

Ask = Callable[[str], str]


def _pick(ask: Ask, labels: list[str]) -> int:
    for i, label in enumerate(labels, 1):
        print(f"  {i}  {label}")
    while True:
        answer = ask("Nummer: ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(labels):
            return int(answer) - 1


class ConsoleDialogue(Dialogue):
    def __init__(self, ask: Ask, secret: Ask, sleep: Callable[[float], None] = time.sleep) -> None:
        self._ask, self._secret, self._sleep = ask, secret, sleep

    def ask(self, prompt: Prompt) -> str:
        if prompt.kind in ("method", "medium"):
            print("Freigabeverfahren:" if prompt.kind == "method" else "Gerät für die Freigabe:")
            return prompt.choices[_pick(self._ask, [c.label for c in prompt.choices])].value
        if prompt.image:
            print("Dieses Verfahren zeigt ein Bild und geht nur in der Weboberfläche. Bitte ein anderes wählen.")
            raise BankError("cancelled")
        if prompt.text:
            print(prompt.text)
        return self._secret("TAN (Eingabe bleibt unsichtbar): ")

    def confirm(self, prompt: Prompt, poll: Callable[[], bool], timing: Polling) -> None:
        print("Bitte bestätigen Sie den Abruf jetzt in der App Ihrer Bank.")
        self._sleep(timing.first)
        for _ in range(timing.maximum):
            if poll():
                return
            self._sleep(timing.interval)
        raise BankError("expired")


def check(kind: str, credentials: Credentials, dialogue: Dialogue) -> int:
    """Meldet an und fragt jedes Konto ab. Rückgabe: Zahl der Fehler."""
    errors = 0
    session = open_session(kind, credentials, dialogue)
    try:
        session.login()
        accounts = session.accounts()
        print(f"Anmeldung erfolgreich. Verfahren: {session.method_name or 'keines'}. Konten: {len(accounts)}")
        for i, a in enumerate(accounts, 1):
            print(f"\nKonto {i}: {a.type}, Endziffern {a.number[-4:]}, {a.currency}")
            if a.can_balance:
                try:
                    print(f"  Saldo: gemeldet, Stand {session.balance(a)[1]:%d.%m.%Y}")
                except BankError as exc:
                    errors += _report("Saldo", exc)
            else:
                print("  Saldo: bietet die Bank nicht an")
            if a.can_transactions:
                try:
                    got = session.transactions(a, None)
                    days = [e.booking_date for e in got.booked.entries if e.booking_date]
                    span = f", {min(days):%d.%m.%Y} bis {max(days):%d.%m.%Y}" if days else ""
                    print(f"  Umsätze: {len(got.booked.entries)} gebucht, {len(got.pending)} vorgemerkt{span}")
                    bad = sum(bool(e.errors) for e in got.booked.entries)
                    if bad:
                        errors += 1
                        print(f"  {bad} Umsätze sind nicht vollständig lesbar")
                except BankError as exc:
                    errors += _report("Umsätze", exc)
            else:
                print("  Umsätze: bietet die Bank nicht an")
    except BankError as exc:
        errors += _report("Abruf", exc)
    finally:
        session.close()
    return errors


def _report(what: str, exc: BankError) -> int:
    codes = f" (Rückmeldung der Bank: {', '.join(exc.bank_codes)})" if exc.bank_codes else ""
    print(f"  {what}: {exc.message}{codes}")
    return 1


def main(ask: Ask = input, secret: Ask = getpass.getpass) -> int:
    with get_sessionmaker()() as db:
        banks = [b for b in db.scalars(select(Bank).order_by(Bank.kind, Bank.name)) if bank_settings.usable(db, b)]
        product = bank_settings.product_id(db)
        targets = [(b.kind, b.name, b.url, b.blz, b.bic, b.login_label) for b in banks]
    if not targets:
        print("Keine Bank verfügbar. Bitte zuerst unter sys → Banking die FinTS-Produktnummer eintragen.")
        return 1
    print("Testabruf: liest nur und speichert nichts.\n")
    kind, name, url, blz, bic, label = targets[_pick(ask, [t[1] for t in targets])]
    login = secret(f"{label} bei {name} (Eingabe bleibt unsichtbar): ").strip()
    pin = secret("PIN (Eingabe bleibt unsichtbar): ")
    credentials = Credentials(url=url, blz=blz, bic=bic, login=login, customer=None, pin=pin, product=product)
    try:
        errors = check(kind, credentials, ConsoleDialogue(ask, secret))
    except Exception as exc:  # noqa: BLE001 – Der Text könnte Bankdaten enthalten; ausgegeben wird nur die Art
        print(f"Interner Fehler: {scrub(exc)}")
        return 1
    print("\nErgebnis: ohne Fehler" if errors == 0 else f"\nErgebnis: {errors} Fehler")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
