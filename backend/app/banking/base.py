"""Schnittstelle zwischen Abrufdienst und Bank (B-F-14). Sie ist unabhängig von der verwendeten Bibliothek.

Die Anbindung liest nur: Es gibt bewusst keine Funktion, die der Bank einen Auftrag erteilt.

Eine Sitzung läuft von der Anmeldung bis zum Ende in einem Prozess. Braucht sie etwas von der Person (PIN, Verfahren,
Freigabe, TAN), fragt sie über ``Dialogue`` nach und wartet dort.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal, Protocol

from app.domain import bank_statements as bs

#: Fehler, nach denen der Zugang angehalten wird: Ein weiterer Versuch könnte ihn bei der Bank sperren (B-F-08)
HALTING = ("pin_wrong", "locked", "refused")

MESSAGES: dict[str, str] = {
    "pin_wrong": "Die Bank hat die Anmeldung abgelehnt. Bitte prüfen Sie Kennung und PIN.",
    "locked": "Der Zugang ist bei der Bank gesperrt. Bitte entsperren Sie ihn zuerst im Online-Banking der Bank.",
    "refused": "Die Bank hat die Anmeldung nicht angenommen.",
    "tan_wrong": "Die Bank hat die TAN oder die Freigabe nicht angenommen.",
    "rejected": "Die Bank hat die Abfrage abgelehnt.",
    "unreachable": "Die Bank ist nicht erreichbar.",
    "certificate": "Das Zertifikat der Bank ließ sich nicht prüfen. Es wurden keine Daten übertragen.",
    "bad_answer": "Die Antwort der Bank ist nicht lesbar.",
    "unsupported": "Die Bank bietet diese Abfrage nicht an.",
    "wrong_bank": "Bankleitzahl und Bankadresse passen nicht zusammen. Bitte prüfen Sie die Bankenliste unter sys.",
    "no_product": "Es ist keine FinTS-Produktnummer hinterlegt. Sie gehört unter sys → Banking.",
    "no_simulation": "Die Simulation ist ausgeschaltet.",
    "approval": "Die Bank verlangt eine Freigabe. Bitte starten Sie den Abruf selbst.",
    "expired": "Die Zeit für die Eingabe oder Freigabe ist abgelaufen.",
    "cancelled": "Der Abruf wurde abgebrochen.",
    "interrupted": "Der Abruf wurde unterbrochen. Bitte starten Sie ihn erneut.",
    "internal": "Beim Abruf ist ein interner Fehler aufgetreten.",
    "statement": "Die Umsätze der Bank sind nicht lesbar.",
    "archived": "Das Konto ist archiviert.",
    "missing": "Die Bank meldet dieses Konto an diesem Zugang nicht mehr.",
    "bank_changed": "Die Adresse der Bank wurde unter sys geändert. Bitte prüfen Sie den Zugang und rufen Sie neu ab.",
    "not_started": "Der Abrufdienst antwortet nicht. Bitte versuchen Sie es später erneut.",
}


class BankError(Exception):
    """Fehler mit fester Kennung. Der Text stammt nie von der Bank und enthält keine Bankdaten (B-F-09)."""

    def __init__(self, code: str, bank_codes: list[str] | None = None) -> None:
        super().__init__(code)
        self.code = code
        #: Rückmeldecodes nach FinTS, z. B. „9942“
        self.bank_codes = bank_codes or []

    @property
    def message(self) -> str:
        return MESSAGES[self.code]


@dataclass(frozen=True)
class Choice:
    value: str
    label: str


@dataclass(frozen=True)
class Prompt:
    """Rückfrage an die Person. ``confirm`` wartet auf die Bestätigung in der App der Bank."""

    kind: Literal["pin", "method", "medium", "confirm", "tan"]
    text: str = ""
    choices: tuple[Choice, ...] = ()
    #: Bildaufgabe (photoTAN, QR) als data:-Adresse
    image: str | None = None
    #: Verfahren, z. B. „SecureGo plus“
    method: str | None = None


@dataclass(frozen=True)
class Polling:
    """Vorgaben der Bank für die Statusabfrage der App-Freigabe, in Sekunden."""

    first: int = 3
    interval: int = 3
    maximum: int = 100


class Dialogue(Protocol):
    def ask(self, prompt: Prompt) -> str: ...

    def confirm(self, prompt: Prompt, poll: Callable[[], bool], timing: Polling) -> None:
        """Wartet, bis ``poll`` wahr wird. Wirft ``BankError`` bei Abbruch oder Zeitablauf."""


@dataclass(frozen=True)
class RemoteAccount:
    """Konto, wie es die Bank für den Zugang meldet."""

    key: str
    iban: str | None
    number: str
    subaccount: str | None
    blz: str
    bic: str | None
    type: str
    product: str | None
    holder: str | None
    currency: str
    can_balance: bool
    can_transactions: bool


@dataclass
class Fetched:
    booked: bs.ParseResult
    pending: list[bs.Entry] = field(default_factory=list)
    #: So viele Tage liefert die Bank höchstens zurück, soweit sie es mitteilt
    history_days: int | None = None
    #: Die Bank hat den ganzen verfügbaren Zeitraum verweigert; geliefert sind nur die letzten Wochen
    shortened: bool = False


@dataclass(frozen=True)
class Credentials:
    url: str
    blz: str
    bic: str | None
    login: str = field(repr=False)
    customer: str | None = field(repr=False)
    pin: str = field(repr=False)
    product: str | None = field(default=None, repr=False)
    state: bytes | None = field(default=None, repr=False)
    method: str | None = None
    medium: str | None = None


class BankSession(ABC):
    """Angemeldete Sitzung. Nach ``login`` stehen Verfahren und Zustand für den nächsten Abruf bereit."""

    method: str | None = None
    method_name: str | None = None
    medium: str | None = None

    @abstractmethod
    def login(self) -> None: ...

    @abstractmethod
    def accounts(self) -> list[RemoteAccount]: ...

    @abstractmethod
    def balance(self, account: RemoteAccount) -> tuple[Decimal, date]: ...

    @abstractmethod
    def transactions(self, account: RemoteAccount, since: date | None) -> Fetched: ...

    @abstractmethod
    def state(self) -> bytes | None: ...

    @abstractmethod
    def close(self) -> None:
        """Beendet den Dialog. Fehler dabei sind ohne Bedeutung und werden verschluckt."""


def scrub(exc: BaseException) -> str:
    """Für das Protokoll: Art des Fehlers und Ort, niemals der Text."""
    tb = exc.__traceback__
    while tb and tb.tb_next:
        tb = tb.tb_next
    where = f"{tb.tb_frame.f_code.co_name}:{tb.tb_lineno}" if tb else "?"
    return f"{type(exc).__name__} in {where}"
