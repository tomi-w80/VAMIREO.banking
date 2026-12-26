"""FinTS 3.0 mit PIN/TAN über python-fints (B-F-01, B-F-07, B-F-14).

Abweichungen von den Vorgaben der Bibliothek, jeweils aus Sicherheitsgründen:

- Verbindung nur per https zur eingerichteten Adresse, mit Zeitgrenzen, ohne Weiterleitungen, begrenzte Antwortgröße.
- Keine Protokollierung: Die Bibliothek schreibt sonst Antworten der Bank ins Protokoll.
- Ihre Ausnahmen werden nie weitergereicht, weil ihr Text ganze Bankantworten enthalten kann. Nach außen gehen nur
  Kennung und Rückmeldecodes (``BankError``).
- Lehnt die Bank eine Abfrage ab, liefert die Bibliothek teils ein leeres Ergebnis. Hier ist das ein Fehler, damit
  „abgelehnt“ nicht wie „keine Umsätze“ aussieht.
"""

import base64
import logging
import warnings
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import nh3
import requests
from fints.client import FinTS3PinTanClient, FinTSClientMode, NeedTANResponse
from fints.connection import FinTSHTTPSConnection
from fints.exceptions import (
    FinTSClientPINError,
    FinTSClientTemporaryAuthError,
    FinTSConnectionError,
    FinTSUnsupportedOperation,
)
from fints.message import FinTSInstituteMessage
from fints.models import SEPAAccount
from fints.parser import FinTSParserWarning
from fints.segments.saldo import HKSAL5, HKSAL6, HKSAL7
from fints.segments.statement import HKCAZ1, HKKAZ5, HKKAZ6, HKKAZ7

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
from app.version import __version__

MAX_ANSWER = 30 * 1024 * 1024
TIMEOUT = (10, 60)
#: Ohne neue Freigabe liefern Banken höchstens 90 Tage; so weit reicht der zweite Versuch
SHORT_HISTORY = 89
_SCHEMES = ("https://",)
_PIN_CODES = {"9340", "9910", "9942"}
_LOCK_CODES = {"3938", "9930", "9931"}
_TAN_CODES = {"9941", "9943", "9951", "9955"}
_ONE_STEP = "999"
_IMAGE_TYPES = ("image/png", "image/jpeg", "image/gif")

# Die Protokolle der Bibliothek enthalten Bankdaten und werden vollständig abgeschaltet.
_library_log = logging.getLogger("fints")
_library_log.setLevel(logging.CRITICAL + 1)
_library_log.propagate = False
_library_log.addHandler(logging.NullHandler())
warnings.filterwarnings("ignore", category=FinTSParserWarning)


def account_type(code: int | None) -> str:
    """Kontoart nach FinTS (HIUPD) in die Kontoarten der Anwendung übersetzen (B-K-02)."""
    ranges = ((1, 9, "girokonto"), (10, 19, "tagesgeld"), (20, 29, "festgeld"), (40, 49, "darlehen"),
              (50, 59, "kreditkarte"), (70, 79, "bausparen"))  # fmt: skip
    return next((name for low, high, name in ranges if low <= (code or 0) <= high), "sonstiges")


class _ConnectionFailure(FinTSConnectionError):
    """Trägt den eigenen Fehler unverändert durch die Bibliothek, die andere Ausnahmen umdeutet."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class _Connection(FinTSHTTPSConnection):
    def __init__(self, url: str) -> None:
        if not url.startswith(_SCHEMES):
            raise BankError("unreachable")
        super().__init__(url)

    def send(self, msg: Any) -> FinTSInstituteMessage:
        try:
            with self.session.post(
                self.url,
                data=base64.b64encode(msg.render_bytes()),
                headers={"Content-Type": "text/plain"},
                timeout=TIMEOUT,
                allow_redirects=False,
                stream=True,
            ) as answer:
                if answer.status_code != 200:
                    raise _ConnectionFailure("unreachable")
                body = bytearray()
                for chunk in answer.iter_content(65536):
                    body += chunk
                    if len(body) > MAX_ANSWER:
                        raise _ConnectionFailure("bad_answer")
        except requests.exceptions.SSLError:
            raise _ConnectionFailure("certificate") from None
        except (requests.RequestException, OSError):
            raise _ConnectionFailure("unreachable") from None
        try:
            return FinTSInstituteMessage(segments=base64.b64decode(bytes(body)))
        except Exception:  # noqa: BLE001 – der Fehlertext enthielte die Bankantwort
            raise _ConnectionFailure("bad_answer") from None


class _Client(FinTS3PinTanClient):
    """Merkt sich die Rückmeldecodes und gibt Umsätze und Salden unverarbeitet zurück."""

    def __init__(self, credentials: Credentials) -> None:
        self.codes: list[str] = []
        super().__init__(
            credentials.blz,
            credentials.login,
            credentials.pin,
            credentials.url,
            customer_id=credentials.customer or None,
            from_data=credentials.state,
            product_id=credentials.product,
            product_version=__version__[:5],
            mode=FinTSClientMode.INTERACTIVE,
        )
        self.connection = _Connection(credentials.url)

    def _process_response(self, dialog: Any, segment: Any, response: Any) -> None:
        self.codes.append(str(response.code))
        super()._process_response(dialog, segment, response)

    def _raw_balance(self, command_seg: Any, response: Any) -> Any:
        return next(iter(response.response_segments(command_seg, "HISAL")), None)

    def raw_balance(self, account: SEPAAccount) -> Any:
        with self._get_dialog() as dialog:
            command = self._find_highest_supported_command(HKSAL5, HKSAL6, HKSAL7)
            seg = command(account=command._fields["account"].type.from_sepa_account(account), all_accounts=False)
            return self._send_with_possible_retry(dialog, seg, self._raw_balance)

    def raw_mt940(self, account: SEPAAccount, since: date | None) -> Any:
        with self._get_dialog() as dialog:
            command = self._find_highest_supported_command(HKKAZ5, HKKAZ6, HKKAZ7)
            target = command._fields["account"].type.from_sepa_account(account)
            return self._fetch_with_touchdowns(
                dialog,
                lambda touchdown: command(
                    account=target, all_accounts=False, date_start=since, touchdown_point=touchdown
                ),
                # Manche Banken teilen die Daten beliebig auf; deshalb erst zusammensetzen, dann lesen
                lambda parts: (
                    b"".join(p.statement_booked or b"" for p in parts),
                    b"".join(p.statement_pending or b"" for p in parts),
                ),
                "HIKAZ",
            )

    def raw_camt(self, account: SEPAAccount, since: date | None) -> Any:
        with self._get_dialog() as dialog:
            command = self._find_highest_supported_command(HKCAZ1)
            return self._get_transactions_xml(dialog, command, account, since, None)

    def history_days(self, *names: str) -> int | None:
        """Aufbewahrungszeit laut Bankparameterdaten (HIKAZS, HICAZS)."""
        for name in names:
            for seg in self.bpd.find_segments(name):
                days = getattr(getattr(seg, "parameter", None), "storage_duration", None)
                if days is None:
                    # Von der Bibliothek nicht ausgewertetes Segment: Das erste Feld der Parameter sind die Tage
                    extra = getattr(seg, "_additional_data", None) or []
                    first = extra[-1] if extra else None
                    first = first[0] if isinstance(first, list) and first else first
                    days = int(first) if isinstance(first, str) and first.isdigit() else None
                if days:
                    return int(days)
        return None


class FintsSession(BankSession):
    def __init__(self, credentials: Credentials, dialogue: Dialogue) -> None:
        if not credentials.product:
            raise BankError("no_product")
        self._credentials = credentials
        self._dialogue = dialogue
        self._opened = False
        self._logged_in = False
        self._approving = False
        self._sepa: dict[str, SEPAAccount] = {}
        self._client = self._guard(lambda: _Client(credentials))

    # --------------------------------------------------------------------------------------------- Fehler

    def _failure(self, exc: Exception) -> BankError:
        codes = list(dict.fromkeys(self._client.codes)) if hasattr(self, "_client") else []
        bad = [c for c in codes if c.startswith("9") or c in _LOCK_CODES]
        if isinstance(exc, FinTSClientTemporaryAuthError) or _LOCK_CODES & set(codes):
            return BankError("locked", bad)
        if _PIN_CODES & set(codes):
            return BankError("pin_wrong", bad)
        if _TAN_CODES & set(codes):
            return BankError("tan_wrong", bad)
        if self._approving and bad:
            return BankError("tan_wrong", bad)
        if "9010" in codes and not self._logged_in:
            return BankError("wrong_bank", bad)
        if isinstance(exc, FinTSUnsupportedOperation):
            return BankError("unsupported", bad)
        if isinstance(exc, FinTSClientPINError) or bad:
            return BankError("rejected" if self._logged_in else "refused", bad)
        return BankError("bad_answer", bad)

    def _guard[T](self, action: Callable[[], T]) -> T:
        """Führt eine Abfrage aus. Jede Ablehnung der Bank wird zu ``BankError``, auch eine still übergangene."""
        if hasattr(self, "_client"):
            self._client.codes.clear()
        try:
            result = action()
        except BankError:
            raise
        except _ConnectionFailure as exc:
            raise BankError(exc.code) from None
        except Exception as exc:  # noqa: BLE001 – Text und Kette enthalten Bankdaten
            raise self._failure(exc) from None
        if hasattr(self, "_client") and any(c.startswith("9") for c in self._client.codes):
            raise self._failure(Exception())
        return result

    # --------------------------------------------------------------------------------------------- Freigabe

    def _resolve(self, answer: Any) -> Any:
        """Freigabe einholen, falls die Bank eine verlangt (B-F-07)."""
        while isinstance(answer, NeedTANResponse):
            if answer.decoupled:
                answer = self._confirm(answer)
                continue
            image = None
            if answer.challenge_matrix and answer.challenge_matrix[0] in _IMAGE_TYPES:
                mime, data = answer.challenge_matrix
                image = f"data:{mime};base64,{base64.b64encode(data).decode()}"
            tan = self._dialogue.ask(Prompt("tan", _plain(answer.challenge), image=image, method=self.method_name))
            answer = self._send(answer, tan)
        return answer

    def _send(self, waiting: Any, tan: str) -> Any:
        self._approving = True
        try:
            return self._guard(lambda: self._client.send_tan(waiting, tan))
        finally:
            self._approving = False

    def _confirm(self, waiting: Any) -> Any:
        state = {"answer": waiting}

        def poll() -> bool:
            state["answer"] = self._send(state["answer"], "")
            return not isinstance(state["answer"], NeedTANResponse)

        self._dialogue.confirm(
            Prompt("confirm", _plain(waiting.challenge), method=self.method_name), poll, self._timing()
        )
        return state["answer"]

    def _timing(self) -> Polling:
        p = self._client.get_tan_mechanisms().get(self._client.get_current_tan_mechanism())
        first, interval, most = (
            getattr(p, name, None) for name in ("wait_before_first_poll", "wait_before_next_poll",
                                                "decoupled_max_poll_number")
        )  # fmt: skip
        return Polling(max(int(first or 3), 2), max(int(interval or 3), 2), int(most or 100))

    # --------------------------------------------------------------------------------------------- Anmeldung

    def login(self) -> None:
        c = self._client
        if self._credentials.method and self._credentials.state:
            c.set_tan_mechanism(self._credentials.method)
            c.selected_tan_medium = self._credentials.medium
        else:
            self._choose_method()
        if c.selected_tan_medium is None and self._guard(c.is_tan_media_required):
            self._choose_medium()
        self._note_method()
        self._guard(c.__enter__)
        self._opened = True
        if isinstance(c.init_tan_response, NeedTANResponse):
            self._resolve(c.init_tan_response)
            c.init_tan_response = None
        self._note_method()
        self._logged_in = True

    def _choose_method(self) -> None:
        c = self._client
        try:
            self._guard(c.fetch_tan_mechanisms)
        except BankError as exc:
            # 9075 heißt hier nur: Für alles Weitere ist ein Zwei-Schritt-Verfahren nötig
            if exc.code != "refused" or not c.get_tan_mechanisms() or set(exc.bank_codes) - {"9075", "9050"}:
                raise
        methods = {k: p for k, p in c.get_tan_mechanisms().items() if k != _ONE_STEP}
        if not methods:
            raise BankError("unsupported")
        chosen = next(iter(methods))
        if len(methods) > 1:
            choices = tuple(Choice(k, str(p.name)) for k, p in methods.items())
            chosen = self._dialogue.ask(Prompt("method", choices=choices))
            if chosen not in methods:
                raise BankError("cancelled")
        c.set_tan_mechanism(chosen)

    def _choose_medium(self) -> None:
        c = self._client
        try:
            _, media = self._guard(c.get_tan_media)
        except BankError as exc:
            if exc.code in ("pin_wrong", "locked", "unreachable", "certificate"):
                raise
            # Nicht jede Bank nennt die Geräte; dann entscheidet sie selbst
            media = []
        names = list(dict.fromkeys(str(m.tan_medium_name) for m in media if m.tan_medium_name))
        if len(names) > 1:
            choices = tuple(Choice(n, n) for n in names)
            chosen = self._dialogue.ask(Prompt("medium", choices=choices))
            if chosen not in names:
                raise BankError("cancelled")
        else:
            chosen = names[0] if names else ""
        c.selected_tan_medium = chosen

    def _note_method(self) -> None:
        self.method = self._client.get_current_tan_mechanism()
        parameter = self._client.get_tan_mechanisms().get(self.method)
        self.method_name = str(parameter.name)[:60] if parameter else None
        self.medium = self._client.selected_tan_medium

    # --------------------------------------------------------------------------------------------- Abfragen

    def accounts(self) -> list[RemoteAccount]:
        c = self._client
        try:
            sepa = self._resolve(self._guard(c.get_sepa_accounts)) or []
        except BankError as exc:
            if exc.code in ("unreachable", "certificate", "cancelled", "expired", "approval"):
                raise
            sepa = []  # Die Liste ist optional; IBAN und Kontonummer stehen auch in den Benutzerdaten
        bics = {a.iban: a.bic for a in sepa}
        by_number = {(a.accountnumber, a.subaccount or ""): a for a in sepa}
        info = c.get_information()
        offered = info["bank"].get("supported_operations", {})
        out: dict[str, RemoteAccount] = {}
        for a in info["accounts"]:
            number, sub = str(a["account_number"] or ""), str(a["subaccount_number"] or "")
            match = by_number.get((number, sub))
            iban = (a["iban"] or (match.iban if match else None) or "").replace(" ", "").upper() or None
            blz = str(getattr(a["bank_identifier"], "bank_code", None) or self._credentials.blz)
            allowed = {op.name for op, ok in a["supported_operations"].items() if ok}
            known = {op.name for op, ok in offered.items() if ok}
            # Nennt die Bank je Konto keine Geschäftsvorfälle, gelten die der Bank
            usable = (allowed & known) if allowed else known
            holder = " ".join(n.strip() for n in a["owner_name"] if n) or None
            account = RemoteAccount(
                key=iban or f"{blz}/{number}/{sub}",
                iban=iban,
                number=number,
                subaccount=sub or None,
                blz=blz,
                bic=bics.get(iban) or self._credentials.bic,
                type=account_type(int(a["type"]) if a["type"] is not None else None),
                product=(a["product_name"] or "").strip()[:60] or None,
                holder=holder[:100] if holder else None,
                currency=a["currency"] or "EUR",
                can_balance="GET_BALANCE" in usable,
                can_transactions=bool({"GET_TRANSACTIONS", "GET_TRANSACTIONS_XML"} & usable),
            )
            out.setdefault(account.key, account)
        for s in sepa:
            if s.iban and s.iban not in out:
                out[s.iban] = RemoteAccount(
                    s.iban, s.iban, s.accountnumber or "", s.subaccount or None, s.blz or self._credentials.blz, s.bic,
                    "sonstiges", None, None, "EUR", True, True,
                )  # fmt: skip
        self._sepa = {k: SEPAAccount(a.iban, a.bic, a.number, a.subaccount or "", a.blz) for k, a in out.items()}
        return list(out.values())

    def balance(self, account: RemoteAccount) -> tuple[Decimal, date]:
        seg = self._resolve(self._guard(lambda: self._client.raw_balance(self._sepa[account.key])))
        booked = getattr(seg, "balance_booked", None)
        if booked is None:
            raise BankError("bad_answer")
        # Balance2 führt den Betrag in einem eigenen Feld, Balance1 unmittelbar
        inner = getattr(booked.amount, "amount", booked.amount)
        value = Decimal(inner).quantize(Decimal("0.01"))
        return (-value if booked.credit_debit.value == "D" else value), booked.date

    def transactions(self, account: RemoteAccount, since: date | None) -> Fetched:
        history = self._client.history_days("HIKAZS", "HICAZS")
        if since is None and history:
            since = berlin_today() - timedelta(days=history)
        try:
            fetched = self._fetch(account, since)
        except BankError as exc:
            limit = berlin_today() - timedelta(days=SHORT_HISTORY)
            if exc.code != "rejected" or (since is not None and since >= limit):
                raise
            fetched = self._fetch(account, limit)
            fetched.shortened, history = True, SHORT_HISTORY
        fetched.history_days = history
        return fetched

    def _fetch(self, account: RemoteAccount, since: date | None) -> Fetched:
        target = self._sepa[account.key]
        try:
            booked, pending = self._resolve(self._guard(lambda: self._client.raw_mt940(target, since)))
        except BankError as exc:
            if exc.code != "unsupported":
                raise
            streams, pending_streams = self._resolve(self._guard(lambda: self._client.raw_camt(target, since)))
            return _from_camt(streams, pending_streams, account.iban)
        return _from_mt940(booked, pending)

    def state(self) -> bytes | None:
        return self._client.deconstruct(including_private=True)

    def close(self) -> None:
        if self._opened:
            self._opened = False
            try:
                self._client.__exit__(None, None, None)
            except Exception:  # noqa: BLE001, S110 – das Ende des Dialogs ist unverbindlich
                pass


def _plain(text: str | None) -> str:
    """Aufgabentext der Bank ohne Auszeichnung, begrenzt."""
    raw = (text or "").replace("<br>", "\n").replace("<br/>", "\n").replace("<p>", "\n")
    return nh3.clean(raw, tags=set()).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").strip()[:1000]


def _from_mt940(booked: bytes, pending: bytes) -> Fetched:
    def lines(data: bytes) -> bytes:
        return data.replace(b"@@", b"\r\n")

    try:
        result = bs.parse_mt940(lines(booked)) if booked.strip() else bs.ParseResult(format="mt940")
        waiting = bs.parse_mt940(lines(pending), pending=True).entries if pending.strip() else []
    except bs.StatementFormatError:
        raise BankError("statement") from None
    return Fetched(result, waiting)


def _from_camt(streams: list[bytes], pending_streams: list[bytes | None], own_iban: str | None) -> Fetched:
    result = bs.ParseResult(format="camt.052")
    waiting: list[bs.Entry] = []
    try:
        for data in streams:
            if data:
                part = bs.parse_camt(bytes(data), own_iban)
                result.format = part.format
                result.statements += part.statements
                result.entries += part.entries
        for extra in pending_streams:
            if extra:
                waiting += bs.parse_camt(bytes(extra), own_iban).entries
    except bs.StatementFormatError:
        raise BankError("statement") from None
    for e in waiting:
        e.pending = True
    waiting += [e for e in result.entries if e.pending]
    result.entries = [e for e in result.entries if not e.pending]
    return Fetched(result, waiting)
