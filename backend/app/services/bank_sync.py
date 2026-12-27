"""Bankabruf: starten, durchführen, beantworten, planen (B-F-05 bis B-F-12).

Ein Abruf läuft im Dienst ``bank`` von der Anmeldung bis zum Ende in einem Prozess. Die Oberfläche fragt nur seinen
Stand ab. Braucht die Bank etwas von der Person, wartet der Abruf darauf; die Antwort erreicht ihn über einen
flüchtigen Kanal (``app.banking.channel``) und wird nie gespeichert.

Kein Abruf wird von selbst wiederholt: Übernimmt der Dienst ihn einmal, zählt er als versucht. Eine PIN oder TAN geht
dadurch nie zweimal an die Bank.
"""

import logging
import time
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol, cast

from sqlalchemy import CursorResult, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.authz.accounts import account_or_404, visible_accounts
from app.authz.principal import Principal, load_principal
from app.banking import channel
from app.banking.base import (
    HALTING,
    MESSAGES,
    BankError,
    BankSession,
    Credentials,
    Polling,
    Prompt,
    RemoteAccount,
    scrub,
)
from app.banking.sessions import open_session
from app.core.errors import AppError, bad_request, not_found
from app.core.time import BERLIN, berlin_today, utcnow
from app.db.session import get_sessionmaker
from app.models import (
    OPEN_RUNS,
    Account,
    Bank,
    BankConnection,
    ConnectionAccount,
    SyncResult,
    SyncRun,
    User,
)
from app.schemas.banking import PromptOut, ResultOut, RunOut
from app.services import audit, bank_booking, bank_settings, notices
from app.services.bank_connections import own, seal, unseal
from app.workers.trigger import trigger_sync

log = logging.getLogger(__name__)

#: So lange wartet ein Abruf auf eine Eingabe oder Freigabe
ANSWER_TIME = timedelta(minutes=5)
#: Meldet sich der Abrufdienst so lange nicht, gilt der Abruf als unterbrochen
LEASE = timedelta(minutes=10)
#: So lange darf ein Abruf auf einen freien Platz im Abrufdienst warten
QUEUE_TIME = timedelta(minutes=10)
#: Eine verpasste Uhrzeit wird so lange nachgeholt, z. B. nach einem Neustart
GRACE = timedelta(hours=2)
#: Fehler, nach denen auch die übrigen Konten nicht mehr abgerufen werden
FATAL = ("pin_wrong", "locked", "refused", "unreachable", "certificate", "cancelled", "expired", "approval")
_RUN_STATUS = {"cancelled": "cancelled", "expired": "expired", "approval": "approval"}


class Receiver(Protocol):
    def get(self, timeout: float) -> dict[str, Any] | None: ...


#: Austauschbar für Tests ohne Redis
open_receiver: Callable[[uuid.UUID], AbstractContextManager[Receiver]] = channel.Receiver


def _changed(result: object) -> int:
    return cast("CursorResult[Any]", result).rowcount or 0


# ------------------------------------------------------------------------------------------------- Starten


def _new_run(db: Session, c: BankConnection, kind: str, user_id: uuid.UUID | None, only: uuid.UUID | None) -> uuid.UUID:
    run = SyncRun(
        id=uuid.uuid4(),
        connection_id=c.id,
        trigger=kind,
        only_id=only,
        started_by=user_id,
        lease_until=utcnow() + timedelta(minutes=1),
    )
    db.add(run)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if "uq_sync_runs_open" in str(exc.orig):
            raise AppError(409, "sync_running", "Für diesen Zugang läuft schon ein Abruf.") from None
        raise
    return run.id


def start(
    db: Session, principal: Principal, connection_id: uuid.UUID, account_id: uuid.UUID | None = None
) -> uuid.UUID:
    c = own(db, principal, connection_id)
    if not bank_settings.usable(db, c.bank):
        code = "no_simulation" if c.bank.kind == "simulation" else "no_product"
        raise bad_request(MESSAGES[code] if c.bank.is_active else "Diese Bank ist unter sys ausgeschaltet.", code=code)
    only = None
    if account_id:
        account_or_404(db, principal, account_id)
        only = next((ca.id for ca in c.accounts if ca.account_id == account_id), None)
        if only is None:
            raise not_found()
    run_id = _new_run(db, c, "manual" if c.accounts else "setup", principal.user.id, only)
    db.commit()
    trigger_sync(run_id)
    return run_id


def start_all(db: Session, principal: Principal) -> list[uuid.UUID]:
    """Alle eigenen Zugänge abrufen, jeden für sich. Schon laufende Abrufe werden mit genannt (B-F-05)."""
    out = []
    for c in db.scalars(select(BankConnection).where(BankConnection.owner_id == principal.user.id)).all():
        if not any(ca.account_id for ca in c.accounts) or not bank_settings.usable(db, c.bank):
            continue
        running = db.scalar(select(SyncRun.id).where(SyncRun.connection_id == c.id, SyncRun.status.in_(OPEN_RUNS)))
        out.append(running or start(db, principal, c.id))
    if not out:
        raise bad_request("Es gibt keinen Zugang mit verbundenen Konten.")
    return out


# ------------------------------------------------------------------------------------------------- Rückfragen


def _own_run(db: Session, principal: Principal, run_id: uuid.UUID) -> SyncRun:
    run = db.get(SyncRun, run_id, populate_existing=True)
    if run is None:
        raise not_found()
    own(db, principal, run.connection_id)
    return run


def _gone() -> AppError:
    return AppError(409, "prompt_gone", "Dieser Schritt ist nicht mehr aktuell.")


def answer(db: Session, principal: Principal, run_id: uuid.UUID, prompt_id: uuid.UUID, value: str, save: bool) -> None:
    run = _own_run(db, principal, run_id)
    prompt = run.prompt or {}
    if run.status != "waiting" or prompt.get("id") != str(prompt_id) or prompt.get("kind") == "confirm":
        raise _gone()
    if not channel.send(run.id, {"prompt": str(prompt_id), "value": value, "save": save}):
        raise _gone()


def cancel(db: Session, principal: Principal, run_id: uuid.UUID) -> None:
    run = _own_run(db, principal, run_id)
    done = db.execute(
        update(SyncRun)
        .where(SyncRun.id == run.id, SyncRun.status == "queued")
        .values(status="cancelled", error="cancelled", message=MESSAGES["cancelled"], finished_at=utcnow())
    )
    db.commit()
    if _changed(done) or run.status not in OPEN_RUNS:
        return
    if not channel.send(run.id, {"cancel": True}):
        raise bad_request("Der Abruf lässt sich gerade nicht abbrechen. Er endet nach einigen Minuten von selbst.")


# ------------------------------------------------------------------------------------------------- Ausgabe


def _label(ca: ConnectionAccount | None, names: dict[uuid.UUID, str]) -> str:
    if ca is None:
        return "Konto"
    return names.get(ca.account_id) or ca.product or "Konto" if ca.account_id else ca.product or "Konto"


def _run_out(run: SyncRun, c: BankConnection, names: dict[uuid.UUID, str]) -> RunOut:
    by_id = {ca.id: ca for ca in c.accounts}
    return RunOut(
        id=run.id,
        connection_id=c.id,
        connection_name=c.name,
        simulation=c.bank.kind == "simulation",
        trigger=run.trigger,
        status=run.status,
        prompt=PromptOut.model_validate(run.prompt) if run.prompt else None,
        message=run.message,
        bank_codes=run.bank_codes,
        created_at=run.created_at,
        finished_at=run.finished_at,
        results=[
            ResultOut(
                label=_label(by_id.get(r.connection_account_id), names),
                status=r.status,
                message=MESSAGES.get(r.error) if r.error else None,
                messages=r.messages,
                new=r.new_count,
                merged=r.merged_count,
                known=r.known_count,
                pending=r.pending_count,
                balance=r.balance,
                balance_date=r.balance_date,
            )
            for r in run.results
        ],
    )


def get_run(db: Session, principal: Principal, run_id: uuid.UUID) -> RunOut:
    run = _own_run(db, principal, run_id)
    c = own(db, principal, run.connection_id)
    names = {a.id: a.name for a, _ in db.execute(visible_accounts(principal)).tuples()}
    return _run_out(run, c, names)


def list_runs(db: Session, principal: Principal, connection_id: uuid.UUID | None) -> list[RunOut]:
    """Verlauf der eigenen Zugänge (B-F-05)."""
    stmt = select(BankConnection).where(BankConnection.owner_id == principal.user.id)
    if connection_id:
        stmt = stmt.where(BankConnection.id == own(db, principal, connection_id).id)
    mine = {c.id: c for c in db.scalars(stmt)}
    names = {a.id: a.name for a, _ in db.execute(visible_accounts(principal)).tuples()}
    runs = db.scalars(
        select(SyncRun).where(SyncRun.connection_id.in_(mine)).order_by(SyncRun.created_at.desc()).limit(50)
    )
    return [_run_out(r, mine[r.connection_id], names) for r in runs]


# ------------------------------------------------------------------------------------------------- Durchführen


class RunDialogue:
    """Rückfragen eines laufenden Abrufs. Ein geplanter Abruf fragt nie, er hält an (B-F-06)."""

    def __init__(self, run_id: uuid.UUID, receiver: Receiver, interactive: bool) -> None:
        self._run_id = run_id
        self._receiver = receiver
        self._interactive = interactive
        #: Die Person möchte die gerade eingegebene PIN speichern
        self.save_pin = False

    def _set(self, **values: object) -> None:
        """Stand schreiben und Lebenszeichen geben. Wirft, wenn der Abruf inzwischen als beendet gilt."""
        with get_sessionmaker()() as db:
            result = db.execute(
                update(SyncRun)
                .where(SyncRun.id == self._run_id, SyncRun.status.in_(("running", "waiting")))
                .values(lease_until=utcnow() + LEASE, **values)
            )
            db.commit()
        if not _changed(result):
            raise BankError("interrupted")

    def checkpoint(self) -> None:
        message = self._receiver.get(0)
        if message and message.get("cancel"):
            raise BankError("cancelled")
        self._set()

    def _show(self, prompt: Prompt) -> tuple[str, datetime]:
        if not self._interactive:
            raise BankError("approval")
        prompt_id, expires = str(uuid.uuid4()), utcnow() + ANSWER_TIME
        self._set(
            status="waiting",
            prompt={
                "id": prompt_id,
                "kind": prompt.kind,
                "text": prompt.text,
                "choices": [{"value": c.value, "label": c.label} for c in prompt.choices],
                "image": prompt.image,
                "method": prompt.method,
                "expires_at": expires.isoformat(),
            },
        )
        return prompt_id, expires

    def _wait(self, prompt_id: str, until: datetime) -> dict[str, Any] | None:
        while (left := (until - utcnow()).total_seconds()) > 0:
            message = self._receiver.get(min(left, 5.0))
            if message is None:
                continue
            if message.get("cancel"):
                raise BankError("cancelled")
            if message.get("prompt") == prompt_id and message.get("value"):
                return message
        return None

    def ask(self, prompt: Prompt) -> str:
        prompt_id, expires = self._show(prompt)
        message = self._wait(prompt_id, expires)
        if message is None:
            raise BankError("expired")
        self._set(status="running", prompt=None)
        if prompt.kind == "pin":
            self.save_pin = bool(message.get("save"))
        return str(message["value"])

    def confirm(self, prompt: Prompt, poll: Callable[[], bool], timing: Polling) -> None:
        prompt_id, expires = self._show(prompt)
        pause = timing.first
        for _ in range(timing.maximum):
            if utcnow() >= expires:
                break
            self._wait(prompt_id, min(expires, utcnow() + timedelta(seconds=pause)))
            if poll():
                self._set(status="running", prompt=None)
                return
            pause = timing.interval
        raise BankError("expired")


@dataclass
class _Job:
    """Angaben des Zugangs, einmal gelesen. Während des Abrufs bleibt keine Datenbanktransaktion offen."""

    run_id: uuid.UUID
    connection_id: uuid.UUID
    owner_id: uuid.UUID
    scheduled: bool
    only_id: uuid.UUID | None
    kind: str
    credentials: Credentials
    first: bool


def execute(run_id: uuid.UUID) -> str | None:
    """Einen Abruf durchführen. ``None``: Er war nicht mehr offen."""
    started = time.monotonic()
    # Erst zuhören, dann übernehmen: So geht auch ein sehr früher Abbruch nicht verloren
    with open_receiver(run_id) as receiver:
        with get_sessionmaker()() as db:
            claimed = db.execute(
                update(SyncRun)
                .where(SyncRun.id == run_id, SyncRun.status == "queued")
                .values(status="running", lease_until=utcnow() + LEASE)
            )
            db.commit()
            if not _changed(claimed):
                return None
        session: BankSession | None = None
        error: BankError | None = None
        job: _Job | None = None
        try:
            job = _load(run_id)
            dialogue = RunDialogue(run_id, receiver, interactive=not job.scheduled)
            pin = job.credentials.pin or dialogue.ask(Prompt("pin"))
            job.credentials = Credentials(**{**job.credentials.__dict__, "pin": pin})
            session = open_session(job.kind, job.credentials, dialogue)
            session.login()
            _logged_in(job, session, pin if dialogue.save_pin else None)
            _run_accounts(job, session, dialogue)
        except BankError as exc:
            error = exc
        except Exception as exc:  # noqa: BLE001 – der Text könnte Bankdaten enthalten
            log.error("Bankabruf unerwartet beendet: %s", scrub(exc))
            error = BankError("internal")
        finally:
            if session is not None:
                session.close()
        status = _finish(run_id, job, error)
    log.info("Bankabruf beendet: %s nach %.0f s", status, time.monotonic() - started)
    return status


def _load(run_id: uuid.UUID) -> _Job:
    with get_sessionmaker()() as db:
        run = db.get_one(SyncRun, run_id)
        c = db.get_one(BankConnection, run.connection_id)
        bank = c.bank
        owner = db.get_one(User, c.owner_id)
        if not bank.is_active or not owner.is_active:
            raise BankError("cancelled")
        if bank.kind == "simulation" and not bank_settings.simulation_enabled(db):
            raise BankError("no_simulation")
        product = bank_settings.product_id(db) if bank.kind == "fints" else None
        if bank.kind == "fints" and not product:
            raise BankError("no_product")
        return _Job(
            run_id=run.id,
            connection_id=c.id,
            owner_id=c.owner_id,
            scheduled=run.trigger == "schedule",
            only_id=run.only_id,
            kind=bank.kind,
            first=not c.accounts,
            credentials=Credentials(
                url=bank.url,
                blz=bank.blz,
                bic=bank.bic,
                login=unseal(c.id, "login", c.login_enc) or "",
                customer=unseal(c.id, "customer", c.customer_enc),
                pin=unseal(c.id, "pin", c.pin_enc) or "",
                product=product,
                state=_state(c),
                method=c.tan_method,
                medium=c.tan_medium,
            ),
        )


def _state(c: BankConnection) -> bytes | None:
    value = unseal(c.id, "state", c.state_enc)
    return value.encode("latin-1") if value else None


def _remember(session: BankSession, connection_id: uuid.UUID) -> dict[str, object]:
    state = session.state()
    return {
        "state_enc": seal(connection_id, "state", state.decode("latin-1")) if state else None,
        "tan_method": session.method,
        "tan_method_name": session.method_name,
        "tan_medium": session.medium,
    }


def _write_connection(db: Session, connection_id: uuid.UUID, **values: object) -> None:
    # Ohne neue Version: Ein Abruf im Hintergrund macht offene Eingaben der Person nicht ungültig
    db.execute(update(BankConnection).where(BankConnection.id == connection_id).values(**values))


def _logged_in(job: _Job, session: BankSession, new_pin: str | None) -> None:
    """Erfolgreiche Anmeldung festhalten. Erst jetzt wird eine PIN gespeichert (B-F-09)."""
    values = _remember(session, job.connection_id)
    if new_pin:
        values["pin_enc"] = seal(job.connection_id, "pin", new_pin)
    with get_sessionmaker()() as db:
        # Wurde die Adresse der Bank inzwischen geändert, darf hier keine PIN wieder gültig werden
        bank = select(Bank.url, Bank.blz).join(BankConnection, BankConnection.bank_id == Bank.id)
        now = db.execute(bank.where(BankConnection.id == job.connection_id).with_for_update(of=Bank)).one()
        if tuple(now) != (job.credentials.url, job.credentials.blz):
            raise BankError("bank_changed")
        _write_connection(db, job.connection_id, status="active", halt_reason=None, approval_needed=False, **values)
        if new_pin:
            _audit(db, job, "bank.connection.pin_saved", {})
        db.commit()


def _audit(db: Session, job: _Job, action: str, details: dict[str, object]) -> None:
    audit.record(
        db,
        action,
        audit.Actor(job.owner_id, None),
        object_type="bank_connection",
        object_id=job.connection_id,
        details=details,
        system=job.scheduled,
    )


def _run_accounts(job: _Job, session: BankSession, dialogue: RunDialogue) -> None:
    remote = {a.key: a for a in session.accounts()}
    targets = _merge_accounts(job, remote)
    for ca_id, key in targets:
        dialogue.checkpoint()
        try:
            _sync_account(job, session, dialogue, ca_id, remote.get(key))
        except BankError as exc:
            _record_failure(job, ca_id, exc)
            if exc.code in FATAL:
                raise
    with get_sessionmaker()() as db:
        _write_connection(db, job.connection_id, last_success_at=utcnow(), **_remember(session, job.connection_id))
        db.commit()


def _merge_accounts(job: _Job, remote: dict[str, RemoteAccount]) -> list[tuple[uuid.UUID, str]]:
    """Gemeldete Konten abgleichen: neue merken, entfallene kennzeichnen (B-F-04). Gibt die abzurufenden zurück."""
    if not remote and not job.first:
        # Eine leere Liste ist eher eine Störung als das Ende aller Konten
        raise BankError("bad_answer")
    with get_sessionmaker()() as db:
        c = db.get_one(BankConnection, job.connection_id)
        known = {ca.bank_key: ca for ca in c.accounts}
        for i, (key, a) in enumerate(remote.items()):
            ca = known.get(key)
            if ca is None:
                ca = ConnectionAccount(id=uuid.uuid4(), connection_id=c.id, bank_key=key)
                db.add(ca)
                if not job.first:
                    notices.send(db, job.owner_id, "bank_account_new", str(ca.id))
            ca.position, ca.iban, ca.product, ca.holder = i, a.iban, a.product, a.holder
            ca.type, ca.currency, ca.missing_since = a.type, a.currency, None
            ca.can_balance, ca.can_transactions = a.can_balance, a.can_transactions
        for key, ca in known.items():
            if key not in remote and ca.missing_since is None:
                ca.missing_since = utcnow()
                if ca.account_id:
                    notices.send(db, job.owner_id, "bank_account_missing", f"{ca.id}:{berlin_today()}")
        db.commit()
        return [
            (ca.id, ca.bank_key)
            for ca in sorted(known.values(), key=lambda x: x.position)
            if ca.account_id and job.only_id in (None, ca.id)
        ]


def _sync_account(
    job: _Job, session: BankSession, dialogue: RunDialogue, ca_id: uuid.UUID, remote: RemoteAccount | None
) -> None:
    if remote is None:
        raise BankError("missing")
    with get_sessionmaker()() as db:
        ca = db.get_one(ConnectionAccount, ca_id)
        account = db.get(Account, ca.account_id) if ca.account_id else None
        if account is None:
            return
        if account.archived_at:
            raise BankError("archived")
        begin = bank_booking.since(ca, account)
    fetched = session.transactions(remote, begin) if remote.can_transactions else None
    dialogue.checkpoint()
    balance, note = None, None
    if remote.can_balance:
        try:
            balance = session.balance(remote)
        except BankError as exc:
            if exc.code in FATAL:
                raise
            note = "Den Saldo hat die Bank nicht mitgeteilt."
    if balance is None and fetched:
        balance = bank_booking.statement_balance(fetched)
    dialogue.checkpoint()

    with get_sessionmaker()() as db:
        account = db.scalar(select(Account).where(Account.id == account.id).with_for_update())
        ca = db.get_one(ConnectionAccount, ca_id)
        if account is None or ca.account_id != account.id:
            return
        booked = bank_booking.book(db, ca, account, fetched, job.owner_id) if fetched else bank_booking.Booked()
        messages = [*booked.messages, *([note] if note else [])]
        if fetched and fetched.shortened:
            messages.append("Die Bank liefert ohne neue Freigabe nur die letzten 90 Tage.")
        if balance:
            difference = bank_booking.store_balance(db, ca, account, *balance)
            if difference and not booked.later:
                messages.append("Der berechnete Saldo weicht vom Saldo der Bank ab. Bitte prüfen Sie die Buchungen.")
                if db.scalar(visible_accounts(_principal(db, job.owner_id)).where(Account.id == account.id)):
                    # Dieselbe Abweichung wird nur einmal gemeldet; der Schlüssel enthält keinen Betrag
                    mark = uuid.uuid5(ca.id, str(difference))
                    notices.send(db, job.owner_id, "bank_balance", str(mark), f"/konten/{account.id}")
        elif ca.derive_opening:
            messages.append("Die Bank meldet keinen Saldo. Bitte tragen Sie beim Konto den Anfangssaldo ein.")
        ca.last_success_at = utcnow()
        db.add(
            SyncResult(
                run_id=job.run_id,
                connection_account_id=ca.id,
                status="ok",
                messages=messages,
                new_count=booked.new,
                merged_count=booked.merged,
                known_count=booked.known,
                pending_count=booked.pending,
                balance=balance[0] if balance else None,
                balance_date=balance[1] if balance else None,
                gap_from=booked.gap[0] if booked.gap else None,
                gap_to=booked.gap[1] if booked.gap else None,
            )
        )
        db.commit()


def _principal(db: Session, user_id: uuid.UUID) -> Principal:
    return load_principal(db, db.get_one(User, user_id))


def _record_failure(job: _Job, ca_id: uuid.UUID, exc: BankError) -> None:
    with get_sessionmaker()() as db:
        db.add(
            SyncResult(
                run_id=job.run_id,
                connection_account_id=ca_id,
                status="skipped" if exc.code in ("archived", "missing") else "failed",
                error=exc.code,
            )
        )
        db.commit()


def _finish(run_id: uuid.UUID, job: _Job | None, error: BankError | None) -> str:
    with get_sessionmaker()() as db:
        results = list(db.scalars(select(SyncResult.status).where(SyncResult.run_id == run_id)))
        failed = "failed" in results
        if error:
            # Abgebrochen bleibt abgebrochen; sonst zählt, was bis dahin geladen wurde
            status = _RUN_STATUS.get(error.code) or ("partial" if "ok" in results else "failed")
        else:
            status = "done" if not failed else "partial" if "ok" in results else "failed"
        closed = db.execute(
            update(SyncRun)
            .where(SyncRun.id == run_id, SyncRun.status.in_(OPEN_RUNS))
            .values(
                status=status,
                prompt=None,
                error=error.code if error else None,
                message=error.message if error else None,
                bank_codes=error.bank_codes[:10] if error else [],
                finished_at=utcnow(),
            )
        )
        if job and _changed(closed):
            _consequences(db, job, status, error)
            _audit(db, job, "bank.sync.finished", {"status": status, "error": error.code if error else None})
        db.commit()
    return status


def _consequences(db: Session, job: _Job, status: str, error: BankError | None) -> None:
    if error and error.code in HALTING:
        # Nie dieselbe PIN noch einmal senden: Die Bank sperrt nach wenigen Fehlversuchen (B-F-08)
        _write_connection(db, job.connection_id, status="halted", halt_reason=error.code, pin_enc=None)
    if status == "approval":
        _write_connection(db, job.connection_id, approval_needed=True)
        notices.send(db, job.owner_id, "bank_approval", str(job.run_id))
    elif job.scheduled and status in ("failed", "partial"):
        notices.send(db, job.owner_id, "bank_failed", f"{job.connection_id}:{berlin_today()}")


# ------------------------------------------------------------------------------------------------- Aufsicht


def supervise(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Alle 30 Sekunden: Unterbrochenes abschließen, Liegengebliebenes anstoßen, Fälliges starten."""
    now = now or utcnow()
    closed = _changed(
        db.execute(
            update(SyncRun)
            .where(SyncRun.status.in_(("running", "waiting")), SyncRun.lease_until < now)
            .values(status="failed", prompt=None, error="interrupted", message=MESSAGES["interrupted"], finished_at=now)
        )
    )
    closed += _changed(
        db.execute(
            update(SyncRun)
            .where(SyncRun.status == "queued", SyncRun.created_at < now - QUEUE_TIME)
            .values(status="failed", error="not_started", message=MESSAGES["not_started"], finished_at=now)
        )
    )
    # Ging der Anstoß verloren (z. B. Redis neu gestartet), wird er wiederholt; übernommen wird nur einmal
    again = list(
        db.scalars(
            update(SyncRun)
            .where(SyncRun.status == "queued", SyncRun.lease_until < now)
            .values(lease_until=now + timedelta(minutes=1))
            .returning(SyncRun.id)
        )
    )
    db.commit()
    due = _start_due(db, now)
    for run_id in (*again, *due):
        trigger_sync(run_id)
    return {"closed": closed, "again": len(again), "started": len(due)}


def _latest_due(schedule: list[str], now: datetime) -> datetime | None:
    """Jüngste verstrichene Uhrzeit, heute oder gestern (Europe/Berlin)."""
    local = now.astimezone(BERLIN)
    times = [
        datetime.combine(local.date() - timedelta(days=d), datetime.strptime(t, "%H:%M").time(), BERLIN)
        for d in (0, 1)
        for t in schedule
    ]
    return max((t for t in times if t <= local), default=None)


def _start_due(db: Session, now: datetime) -> list[uuid.UUID]:
    out = []
    candidates = db.scalars(
        select(BankConnection)
        .join(User, User.id == BankConnection.owner_id)
        .where(
            User.is_active.is_(True),
            BankConnection.status == "active",
            BankConnection.approval_needed.is_(False),
            BankConnection.pin_enc.is_not(None),
            BankConnection.schedule != [],
        )
    ).all()
    for c in candidates:
        due = _latest_due(c.schedule, now)
        if due is None or now - due > GRACE or (c.last_scheduled_at and c.last_scheduled_at >= due):
            continue
        if not bank_settings.usable(db, c.bank) or not any(ca.account_id for ca in c.accounts):
            continue
        if "connections.manage" not in _principal(db, c.owner_id).permissions:
            continue
        connection_id = c.id
        _write_connection(db, connection_id, last_scheduled_at=now)
        try:
            out.append(_new_run(db, c, "schedule", None, None))
        except AppError:
            # Es läuft schon ein Abruf; dieser Termin gilt damit als erledigt
            _write_connection(db, connection_id, last_scheduled_at=now)
        db.commit()
    return out
