"""Dateiimport von Kontoauszügen (B-I-01 bis B-I-05, B-I-10, B-I-11, B-I-21, B-I-22, B-I-24, B-I-31).

Ablauf: Datei hochladen → Vorschau, nichts gebucht → Entscheidungen je Umsatz → übernehmen oder verwerfen.
Ein übernommener Import lässt sich als Ganzes zurücknehmen und steht danach wieder als Vorschau bereit.

Abgleich mit vorhandenen Buchungen (B-I-03): Jede vorhandene Buchung wird höchstens einem Umsatz zugeordnet. Zwei
gleiche Umsätze am selben Tag gelten deshalb nur dann beide als vorhanden, wenn beide schon gebucht sind.
"""

import hashlib
import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.authz.accounts import RANK, account_or_404, visible_accounts
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.core.ids import uuid7
from app.core.time import berlin_today, utcnow
from app.domain import bank_statements as bs
from app.domain import iban as iban_rules
from app.domain import statement_files, statement_tables
from app.models import (
    Account,
    ImportProfile,
    Receipt,
    StatementImport,
    StatementImportRow,
    Transaction,
    TransactionPart,
)
from app.schemas.transactions import (
    BalanceCheck,
    CorrectionIn,
    Decision,
    ImportDetail,
    ImportOut,
    ImportRowOut,
    Mapping,
    MatchOut,
)
from app.services import audit, files, rules, transfers
from app.services.transactions import require_active

ZERO = Decimal("0.00")
#: Formate mit Spaltenzuordnung durch die Person
TABLES = ("csv", "xlsx")
#: So viele Tage dürfen manuelle Buchung und Umsatz der Bank auseinanderliegen (B-I-31)
MATCH_DAYS = 5
ORIGINAL = (
    "booking_date", "value_date", "amount", "counterparty_name", "counterparty_iban", "counterparty_bic", "purpose",
    "booking_text", "bank_reference", "end_to_end_id", "mandate_reference", "creditor_id", "original_amount",
    "card_last4",
)  # fmt: skip
#: In der Vorschau korrigierbar (B-I-22)
CORRECTABLE = ("booking_date", "amount", "counterparty_name", "purpose")
MANUAL = ("booking_date", "amount", "counterparty_name", "purpose")
_ALLOWED: dict[str, tuple[Decision, ...]] = {
    "new": ("import", "skip"),
    "match": ("merge", "import", "skip"),
    "possible_duplicate": ("skip", "import"),
}


# ------------------------------------------------------------------------------------------------- Zugriff


def get_import(
    db: Session, principal: Principal, import_id: uuid.UUID, minimum: str = "view"
) -> tuple[StatementImport, Account, str]:
    imp = db.get(StatementImport, import_id)
    if imp is None:
        raise not_found()
    account, level = account_or_404(db, principal, imp.account_id, minimum)  # type: ignore[arg-type]
    return imp, account, level


def _changeable(
    db: Session, principal: Principal, import_id: uuid.UUID, version: int
) -> tuple[StatementImport, Account]:
    imp, account, _ = get_import(db, principal, import_id, "edit")
    if imp.version != version:
        raise conflict(extra={"current_version": imp.version})
    return imp, account


def _touch(imp: StatementImport) -> None:
    """Neue Version auch dann, wenn sich nur Zeilen der Vorschau geändert haben."""
    imp.summary = {**imp.summary, "revision": int(imp.summary.get("revision", 0)) + 1}


# ------------------------------------------------------------------------------------------------- Lesen


def _parse(kind: str, data: bytes, own_iban: str | None, mapping: dict[str, Any] | None) -> bs.ParseResult:
    try:
        if kind in (*TABLES, "pdf"):
            return statement_tables.parse_table(kind, data, mapping or {})
        return bs.parse(data, kind, own_iban=own_iban)
    except statement_tables.UnknownLayoutError:
        raise
    except bs.StatementFormatError as exc:
        raise bad_request(str(exc), code="unreadable") from None


def _belongs(stmt: bs.Statement, iban: str) -> bool | None:
    """Gehört der Auszug zu dieser IBAN? ``None``, wenn die Datei kein Konto nennt."""
    if stmt.account_iban:
        return iban_rules.normalize(stmt.account_iban) == iban
    if stmt.account_ref and "/" in stmt.account_ref and iban.startswith("DE"):
        blz, _, number = stmt.account_ref.partition("/")
        digits = "".join(ch for ch in number if ch.isdigit())
        return blz.strip() == iban[4:12] and digits.zfill(10) == iban[12:22]
    return None


def _detect_account(db: Session, principal: Principal, result: bs.ParseResult) -> Account:
    """Konto anhand der IBAN der Datei finden (B-I-01). Nicht freigegebene Konten bleiben unerwähnt (B-R-06)."""
    for account, level in db.execute(visible_accounts(principal).where(Account.iban.is_not(None))).tuples():
        if RANK[level] >= RANK["edit"] and any(_belongs(s, account.iban or "") for s in result.statements):
            return account
    raise bad_request(
        "Das Konto ließ sich nicht erkennen. Bitte wählen Sie es aus.",
        {"account_id": "Bitte Konto wählen"},
        code="account_unknown",
    )


def _account_problems(account: Account, statements: list[bs.Statement]) -> tuple[list[str], list[str]]:
    named = [s for s in statements if s.account_iban or s.account_ref]
    if not named:
        return [], ["Die Datei nennt kein Konto. Bitte prüfen Sie, ob das gewählte Konto stimmt."]
    if not account.iban:
        label = named[0].account_iban or named[0].account_ref
        return [], [f"Die Datei gehört zu {label}. Beim gewählten Konto ist keine IBAN hinterlegt; bitte prüfen."]
    if any(_belongs(s, account.iban) is False for s in named):
        return ["Die Datei gehört zu einem anderen Konto als dem gewählten."], []
    return [], []


# ------------------------------------------------------------------------------------------------- Abgleich


def _as_entry(tx: Transaction) -> bs.Entry:
    return bs.Entry(0, booking_date=tx.booking_date, amount=tx.amount, counterparty_iban=tx.counterparty_iban,
                    purpose=tx.purpose)  # fmt: skip


Outcome = tuple[str, list[str], uuid.UUID | None]


def classify(db: Session, account: Account, entries: list[bs.Entry]) -> list[Outcome]:
    """Ergebnis je Umsatz: Aktion, Hinweise, passende vorhandene Buchung. Reihenfolge wie in der Datei."""
    out: list[Outcome | None] = [None] * len(entries)
    today = berlin_today()
    seen_refs: set[str] = set()
    for i, e in enumerate(entries):
        if e.errors:
            out[i] = ("error", list(e.errors), None)
        elif e.pending:
            out[i] = ("pending", ["Vorgemerkt: wird erst übernommen, wenn die Bank den Umsatz bucht."], None)
        elif e.booking_date is None or e.booking_date > today:
            out[i] = ("outside", ["Buchungstag liegt in der Zukunft."], None)
        elif e.bank_reference and e.bank_reference in seen_refs:
            out[i] = ("duplicate", ["Die Bankreferenz kommt in dieser Datei mehrfach vor."], None)
        elif e.bank_reference:
            seen_refs.add(e.bank_reference)
    todo = [i for i, o in enumerate(out) if o is None]
    if not todo:
        return cast(list[Outcome], out)
    days = [cast(date, entries[i].booking_date) for i in todo]
    window = timedelta(days=MATCH_DAYS)
    pool = {
        tx.id: tx
        for tx in db.scalars(
            select(Transaction).where(
                Transaction.account_id == account.id,
                Transaction.pending.is_(False),
                Transaction.booking_date.between(min(days) - window, max(days) + window),
            )
        )
    }
    known_refs = _known_references(db, account, [entries[i].bank_reference for i in todo])

    def take(candidates: Iterable[Transaction]) -> Transaction | None:
        return next((pool.pop(tx.id) for tx in candidates if tx.id in pool), None)

    # 1. Bankreferenz: sicher dieselbe Buchung
    for i in todo:
        ref = entries[i].bank_reference
        if ref and ref in known_refs:
            pool.pop(known_refs[ref], None)
            out[i] = ("duplicate", ["Bereits übernommen (gleiche Bankreferenz)."], known_refs[ref])
    # 2. und 3. frühere Importe und Abrufe: erst alle Angaben gleich, dann nur Tag und Betrag
    for key, message in (
        (bs.fingerprint, "Bereits vorhanden: gleicher Tag, Betrag, Gegenkonto und Text."),
        (bs.loose_key, "Möglicherweise vorhanden: gleicher Tag und Betrag, Angaben weichen ab."),
    ):
        by_key: dict[str | None, list[Transaction]] = defaultdict(list)
        for tx in pool.values():
            if tx.source != "manual":
                by_key[key(_as_entry(tx))].append(tx)
        for i in todo:
            if out[i] is None and (hit := take(by_key[key(entries[i])])):
                out[i] = ("possible_duplicate", [message], hit.id)
    # 4. manuelle Buchung mit gleichem Betrag in zeitlicher Nähe, die nächstgelegene zuerst (B-I-31)
    manual: dict[Decimal, list[Transaction]] = defaultdict(list)
    for tx in pool.values():
        if tx.source == "manual":
            manual[tx.amount].append(tx)
    for distance in range(MATCH_DAYS + 1):
        for i in todo:
            e = entries[i]
            if out[i] is None and e.amount is not None and e.booking_date is not None:
                near = [t for t in manual[e.amount] if abs((t.booking_date - e.booking_date).days) == distance]
                if hit := take(near):
                    out[i] = ("match", ["Passt zu einer von Hand erfassten Buchung."], hit.id)
    return [o or ("new", [], None) for o in out]


def _known_references(db: Session, account: Account, refs: list[str | None]) -> dict[str, uuid.UUID]:
    wanted = [r for r in refs if r]
    found: dict[str, uuid.UUID] = {}
    for start in range(0, len(wanted), 5000):
        stmt = select(Transaction.bank_reference, Transaction.id).where(
            Transaction.account_id == account.id, Transaction.bank_reference.in_(wanted[start : start + 5000])
        )
        found.update({ref: tx_id for ref, tx_id in db.execute(stmt).tuples() if ref})
    return found


def _entry(row: StatementImportRow) -> bs.Entry:
    values = dict(row.values)
    for k in ("booking_date", "value_date"):
        values[k] = date.fromisoformat(values[k]) if values.get(k) else None
    values["amount"] = Decimal(values["amount"]) if values.get("amount") is not None else None
    # Lesefehler stehen nur in den Hinweisen der Zeile und müssen beim erneuten Abgleich erhalten bleiben
    return bs.Entry(position=row.position, errors=list(row.messages) if row.action == "error" else [], **values)


def _rows(db: Session, imp: StatementImport) -> list[StatementImportRow]:
    stmt = select(StatementImportRow).where(StatementImportRow.import_id == imp.id)
    return list(db.scalars(stmt.order_by(StatementImportRow.position)))


def _analyze(db: Session, imp: StatementImport, account: Account, result: bs.ParseResult) -> None:
    """Vorschau (neu) aufbauen."""
    db.execute(delete(StatementImportRow).where(StatementImportRow.import_id == imp.id))
    errors, warnings = _account_problems(account, result.statements)
    summary: dict[str, Any] = {"needs_mapping": False, "headers": [], "sheets": []}
    if isinstance(result, statement_tables.TableResult):
        imp.mapping = result.mapping if imp.format in TABLES else None
        summary.update(needs_mapping=result.needs_mapping, headers=result.headers, sheets=result.sheets)
        if result.needs_mapping:
            warnings = []
    earlier = db.scalar(
        select(func.count()).where(
            StatementImport.account_id == account.id,
            StatementImport.file_sha256 == imp.file_sha256,
            StatementImport.status == "applied",
            StatementImport.id != imp.id,
        )
    )
    if earlier:
        warnings.append("Diese Datei wurde bereits importiert. Vorhandene Umsätze sind markiert.")
    if not result.entries and not summary["needs_mapping"]:
        warnings.append("Die Datei enthält keine Umsätze.")
    days = [e.booking_date for e in result.entries if e.booking_date]
    imp.summary = {
        **summary,
        "revision": int((imp.summary or {}).get("revision", 0)) + 1,
        "errors": errors,
        "warnings": result.warnings + warnings,
        "statements": [s.as_values() for s in result.statements],
        "period": [min(days).isoformat(), max(days).isoformat()] if days else None,
    }
    outcomes = classify(db, account, result.entries)
    for entry, (action, messages, match_id) in zip(result.entries, outcomes, strict=True):
        db.add(
            StatementImportRow(
                import_id=imp.id,
                position=entry.position,
                values=entry.as_values(),
                action=action,
                messages=messages,
                decision=_ALLOWED.get(action, ("skip",))[0],
                match_id=match_id,
            )
        )
    db.flush()


def _reclassify(db: Session, account: Account, rows: list[StatementImportRow], entries: list[bs.Entry]) -> bool:
    """Vorschau an den jetzigen Stand des Kontos anpassen. Entscheidungen bleiben, wo sich nichts geändert hat."""
    changed = False
    for row, (action, messages, match_id) in zip(rows, classify(db, account, entries), strict=True):
        if (row.action, row.match_id) != (action, match_id):
            row.action, row.messages, row.match_id = action, messages, match_id
            row.decision = _ALLOWED.get(action, ("skip",))[0]
            changed = True
    return changed


def _correct(row: StatementImportRow, wanted: dict[str, Any]) -> None:
    """Angaben einer Zeile ersetzen und die gelesenen Werte daneben aufheben (B-I-22)."""
    read = {**row.values, **(row.original or {}).get("values", {})}
    errors = (row.original or {}).get("errors", row.messages if row.action == "error" else [])
    changed = {k: read[k] for k in CORRECTABLE if read.get(k) != wanted[k]}
    values = {**read, **wanted}
    if changed or errors:
        # Der Betrag ist jetzt von Hand in Euro angegeben, auch wenn die Datei eine andere Währung nennt
        if read.get("currency") != "EUR":
            changed["currency"] = read.get("currency")
            values["currency"] = "EUR"
        row.original = {"values": changed, "errors": errors}
        if row.action == "error":
            row.decision = "import"
    else:
        row.original = None
    # Der Abgleich danach legt Aktion und Hinweise neu fest
    row.values, row.action, row.messages, row.match_id = values, "new", [], None


# ------------------------------------------------------------------------------------------------- Ablauf


def _record(db: Session, principal: Principal, action: str, imp: StatementImport, **details: object) -> None:
    # Ohne Dateinamen: Er enthält bei vielen Banken die Kontonummer
    audit.record(
        db,
        f"statement.{action}",
        principal.actor,
        object_type="statement_import",
        object_id=imp.id,
        details={"account_id": str(imp.account_id), "format": imp.format, **details},
    )


def upload(
    db: Session, principal: Principal, data: bytes, file_name: str | None, account_id: uuid.UUID | None
) -> uuid.UUID:
    account = account_or_404(db, principal, account_id, "edit")[0] if account_id else None
    try:
        kind = statement_files.detect(data)
    except bs.StatementFormatError as exc:
        raise bad_request(str(exc), code="unreadable") from None
    files.check_virus(data)
    result: bs.ParseResult | None = None
    notes: list[str] = []
    try:
        result = _parse(kind, data, account.iban if account else None, None)
    except statement_tables.UnknownLayoutError as exc:
        # PDF ohne Leseprofil: nur ablegen (B-I-24)
        notes = [str(exc)] if str(exc) else []
        if account is None:
            raise bad_request(
                "Bei PDF-Dateien wählen Sie bitte das Konto aus.",
                {"account_id": "Bitte Konto wählen"},
                code="account_unknown",
            ) from None
    else:
        account = account or _detect_account(db, principal, result)
        if kind in TABLES:
            profile = db.get(ImportProfile, (account.id, kind))
            if profile:
                result = _parse(kind, data, account.iban, profile.mapping)
        elif kind in ("camt", "zip"):
            result = _parse(kind, data, account.iban, None)
    require_active(account)
    imp = StatementImport(
        id=uuid7(),
        account_id=account.id,
        format=result.format if result else "pdf",
        status="preview" if result else "filed",
        file_name=files.clean_name(file_name, "Kontoauszug"),
        file_sha256=hashlib.sha256(data).hexdigest(),
        file_size=len(data),
        summary={"warnings": notes},
        created_by=principal.user.id,
    )
    db.add(imp)
    db.flush()
    if result:
        _analyze(db, imp, account, result)
    _record(db, principal, "uploaded", imp, size=imp.file_size)
    files.store(imp.id, data)
    try:
        db.commit()
    except Exception:
        files.remove(imp.id)
        raise
    return imp.id


def _kind(imp: StatementImport, data: bytes) -> str:
    return imp.format if imp.format in TABLES else statement_files.detect(data)


def set_mapping(db: Session, principal: Principal, import_id: uuid.UUID, version: int, mapping: Mapping) -> None:
    imp, account = _changeable(db, principal, import_id, version)
    if imp.status != "preview" or imp.format not in TABLES:
        raise bad_request("Eine Spaltenzuordnung gibt es nur in der Vorschau von CSV- und Excel-Dateien.")
    _analyze(db, imp, account, _parse(imp.format, files.load(imp.id), account.iban, mapping.model_dump()))
    db.commit()


def set_decision(
    db: Session, principal: Principal, import_id: uuid.UUID, row_id: uuid.UUID, version: int, decision: Decision
) -> None:
    imp, _, row = _preview_row(db, principal, import_id, row_id, version)
    if decision not in _ALLOWED.get(row.action, ()):
        raise bad_request("Diese Entscheidung ist für den Umsatz nicht möglich.")
    row.decision = decision
    _touch(imp)
    db.commit()


def _preview_row(
    db: Session, principal: Principal, import_id: uuid.UUID, row_id: uuid.UUID, version: int
) -> tuple[StatementImport, Account, StatementImportRow]:
    imp, account = _changeable(db, principal, import_id, version)
    row = db.get(StatementImportRow, row_id)
    if imp.status != "preview" or row is None or row.import_id != imp.id:
        raise not_found()
    return imp, account, row


def correct(
    db: Session, principal: Principal, import_id: uuid.UUID, row_id: uuid.UUID, version: int, data: CorrectionIn
) -> None:
    """Falsch oder nicht gelesene Angaben berichtigen; danach wird neu abgeglichen (B-I-22)."""
    imp, account, row = _preview_row(db, principal, import_id, row_id, version)
    if row.action == "pending":
        raise bad_request("Vorgemerkte Umsätze werden nicht übernommen und lassen sich nicht berichtigen.")
    _correct(row, {"booking_date": data.booking_date.isoformat(), "amount": str(data.amount.quantize(ZERO)),
                   "counterparty_name": data.counterparty_name, "purpose": data.purpose})  # fmt: skip
    _after_correction(db, imp, account)


def restore_row(db: Session, principal: Principal, import_id: uuid.UUID, row_id: uuid.UUID, version: int) -> None:
    """Berichtigung verwerfen: wieder die Angaben der Datei."""
    imp, account, row = _preview_row(db, principal, import_id, row_id, version)
    if row.original is None:
        raise bad_request("Dieser Umsatz ist nicht berichtigt.")
    row.values = {**row.values, **row.original["values"]}
    errors = row.original["errors"]
    row.original = None
    row.action, row.messages, row.decision = ("error", errors, "skip") if errors else ("new", [], "import")
    row.match_id = None
    _after_correction(db, imp, account)


def _after_correction(db: Session, imp: StatementImport, account: Account) -> None:
    rows = _rows(db, imp)
    _reclassify(db, account, rows, [_entry(r) for r in rows])
    # Berichtigte Zeilen beginnen als „neu“; ihre Entscheidung folgt dem Ergebnis des Abgleichs
    for row in rows:
        if row.decision not in _ALLOWED.get(row.action, ("skip",)):
            row.decision = _ALLOWED.get(row.action, ("skip",))[0]
    _touch(imp)
    db.commit()


def _keep_corrections(db: Session, imp: StatementImport, account: Account, before: list[StatementImportRow]) -> None:
    """Berichtigungen nach der Rücknahme eines Imports wieder eintragen, sofern die Zeile dieselbe ist."""
    corrected = {r.position: r for r in before if r.original}
    if not corrected:
        return
    rows = _rows(db, imp)
    for row in rows:
        old = corrected.get(row.position)
        if old and old.original and {**old.values, **old.original["values"]} == row.values:
            _correct(row, {k: old.values[k] for k in CORRECTABLE})
    db.flush()
    _reclassify(db, account, rows, [_entry(r) for r in rows])


def apply(db: Session, principal: Principal, import_id: uuid.UUID, version: int, confirm: bool) -> None:
    imp, account = _changeable(db, principal, import_id, version)
    # Sperrt das Konto, damit zwei Importe nicht gleichzeitig dieselben Umsätze buchen
    db.execute(select(Account.id).where(Account.id == account.id).with_for_update())
    db.refresh(imp)
    if imp.status != "preview" or imp.version != version:
        raise conflict()
    require_active(account)
    if imp.summary["errors"]:
        raise bad_request(imp.summary["errors"][0])
    if imp.summary["needs_mapping"]:
        raise bad_request("Bitte ordnen Sie zuerst die Spalten zu.")
    rows = _rows(db, imp)
    entries = [_entry(r) for r in rows]
    if _reclassify(db, account, rows, entries):
        _touch(imp)
        db.commit()
        raise conflict("Das Konto hat sich seit der Vorschau geändert. Bitte prüfen Sie die aktualisierte Vorschau.")
    if not any(r.decision != "skip" for r in rows):
        raise bad_request("Es ist kein Umsatz zur Übernahme ausgewählt.")
    if _problems(db, imp, account, rows) and not confirm:
        raise bad_request("Bitte bestätigen Sie, dass Sie die Hinweise geprüft haben.", code="confirm_required")
    merged = {t.id: t for t in db.scalars(select(Transaction).where(Transaction.id.in_(
        [r.match_id for r in rows if r.decision == "merge"])))}  # fmt: skip
    booked: list[Transaction] = []
    for row, entry in zip(rows, entries, strict=True):
        if row.decision == "skip":
            continue
        values = {f: getattr(entry, f) for f in ORIGINAL}
        values["corrected"] = _corrected(row)
        if row.decision == "merge" and row.match_id:
            tx = merged[row.match_id]
            tx.manual_data = {k: str(v) if v is not None else None for k in MANUAL for v in [getattr(tx, k)]}
            for k, v in values.items():
                setattr(tx, k, v)
            tx.source, tx.import_id = "import", imp.id
        else:
            tx = Transaction(
                id=uuid7(),
                account_id=account.id,
                source="import",
                import_id=imp.id,
                created_by=principal.user.id,
                **values,
            )
            db.add(tx)
        booked.append(tx)
    imp.status, imp.applied_at, imp.applied_by = "applied", utcnow(), principal.user.id
    if imp.format in TABLES and imp.mapping:
        db.merge(ImportProfile(account_id=account.id, format=imp.format, mapping=imp.mapping))
    # Zuordnen vor dem ersten Schreiben, damit jede neue Buchung nur einmal geschrieben wird
    rules.assign_new(db, booked)
    _record(db, principal, "applied", imp, transactions=sum(r.decision != "skip" for r in rows), merged=len(merged))
    db.commit()


def apply_if_clean(db: Session, principal: Principal, import_id: uuid.UUID) -> bool:
    """Ohne Rückfrage übernehmen: nur wenn alles gelesen ist und der Endsaldo der Datei stimmt (B-I-06)."""
    imp, account, _ = get_import(db, principal, import_id, "edit")
    rows = _rows(db, imp)
    s = imp.summary
    if imp.status != "preview" or s["errors"] or s["needs_mapping"] or _problems(db, imp, account, rows):
        return False
    check = _balance(db, imp, account, rows)
    if check is None or not check.ok or any(r.action == "possible_duplicate" for r in rows):
        return False
    if all(r.decision == "skip" for r in rows):
        return False
    apply(db, principal, import_id, imp.version, False)
    return True


def _corrected(row: StatementImportRow) -> dict[str, Any] | None:
    """Kennzeichen an der Buchung: Feld → gelesener Wert, auch wenn dieser gar nicht lesbar war."""
    if row.original is None:
        return None
    return {k: v for k, v in row.original["values"].items() if k in CORRECTABLE} or None


def revert(db: Session, principal: Principal, import_id: uuid.UUID, version: int) -> None:
    """Import als Ganzes zurücknehmen (B-I-05). Zusammengeführte Buchungen werden wieder zu manuellen."""
    imp, account = _changeable(db, principal, import_id, version)
    if imp.status != "applied":
        raise bad_request("Nur übernommene Importe lassen sich zurücknehmen.")
    require_active(account)
    removed = restored = 0
    booked = list(db.scalars(select(Transaction).where(Transaction.import_id == imp.id)))
    receipts = files.receipt_ids(db, and_(Transaction.import_id == imp.id, Transaction.manual_data.is_(None)))
    # Umbuchungen warten danach wieder auf ihre Gegenbuchung (B-U-03)
    transfers.before_delete(
        db, [tx for tx in booked if tx.manual_data is None], transfers.account_ids(db, principal, "edit")
    )
    for tx in booked:
        if tx.manual_data is None:
            db.delete(tx)
            removed += 1
            continue
        original = tx.manual_data
        for k in set(ORIGINAL) - set(MANUAL):
            setattr(tx, k, None)
        tx.booking_date = date.fromisoformat(original["booking_date"])
        tx.amount = Decimal(original["amount"])
        tx.counterparty_name, tx.purpose = original["counterparty_name"], original["purpose"]
        tx.source, tx.import_id, tx.manual_data, tx.corrected = "manual", None, None, None
        restored += 1
    imp.status, imp.applied_at, imp.applied_by = "preview", None, None
    db.flush()
    data = files.load(imp.id)
    before = _rows(db, imp)
    for row in before:
        db.expunge(row)
    _analyze(db, imp, account, _parse(_kind(imp, data), data, account.iban, imp.mapping))
    _keep_corrections(db, imp, account, before)
    _record(db, principal, "reverted", imp, removed=removed, restored=restored)
    db.commit()
    files.remove_receipts(receipts)


def discard(db: Session, principal: Principal, import_id: uuid.UUID, version: int) -> None:
    """Vorschau oder abgelegtes PDF samt Originaldatei löschen."""
    imp, _ = _changeable(db, principal, import_id, version)
    if imp.status == "applied":
        raise bad_request("Dieser Import ist übernommen. Bitte nehmen Sie ihn zuerst zurück.")
    _record(db, principal, "discarded", imp)
    db.delete(imp)
    db.commit()
    files.remove(import_id)


# ------------------------------------------------------------------------------------------------- Ausgabe


def _balance(
    db: Session, imp: StatementImport, account: Account, rows: list[StatementImportRow]
) -> BalanceCheck | None:
    """Kontostand am Tag des letzten Endsaldos der Datei, in der Vorschau einschließlich der Auswahl."""
    closing = [s for s in imp.summary.get("statements", []) if s["closing_balance"] and s["closing_date"]]
    if not closing:
        return None
    last = max(closing, key=lambda s: s["closing_date"])
    day = date.fromisoformat(last["closing_date"])
    if day < account.opening_date:
        return None
    stmt = select(func.sum(Transaction.amount)).where(
        Transaction.account_id == account.id,
        Transaction.pending.is_(False),
        Transaction.booking_date > account.opening_date,
        Transaction.booking_date <= day,
    )
    if imp.status == "preview":
        merged = [r.match_id for r in rows if r.decision == "merge"]
        if merged:
            stmt = stmt.where(Transaction.id.not_in(merged))
        chosen = [_entry(r) for r in rows if r.decision != "skip"]
        extra = sum(
            (e.amount for e in chosen if e.amount and e.booking_date and account.opening_date < e.booking_date <= day),
            ZERO,
        )
    else:
        extra = ZERO
    computed = account.opening_balance + (db.scalar(stmt) or ZERO) + extra
    in_file = Decimal(last["closing_balance"])
    return BalanceCheck(
        date=day, file=in_file, computed=computed, ok=computed == in_file, derived=bool(last.get("closing_derived"))
    )


def _file_adds_up(imp: StatementImport, rows: list[StatementImportRow]) -> bool:
    """Ergeben Anfangssaldo und Umsätze den Endsaldo der Datei? Berichtigte Beträge zählen mit ihrem neuen Wert."""
    statements = imp.summary.get("statements", [])
    change = ZERO
    for r in rows:
        if r.original:
            read = {**r.values, **r.original["values"]}["amount"]
            # Unlesbare Zeilen fehlen in der Summe der Datei ganz
            change += Decimal(r.values["amount"]) - (Decimal(read) if read and not r.original["errors"] else ZERO)
    if not change:
        return all(s["balance_ok"] is not False for s in statements)
    known = [s for s in statements if s["balance_ok"] is not None]
    if len(known) < len(statements):
        return True
    moved = sum((Decimal(s["closing_balance"]) - Decimal(s["opening_balance"]) for s in known), ZERO)
    return moved == sum((Decimal(s["entry_sum"]) for s in known), ZERO) + change


def _problems(db: Session, imp: StatementImport, account: Account, rows: list[StatementImportRow]) -> list[str]:
    """Punkte, die vor der Übernahme ausdrücklich zu bestätigen sind (B-I-21, AT-07)."""
    out = []
    if broken := sum(r.action == "error" for r in rows):
        out.append(
            "1 Zeile ist nicht lesbar und wird nicht übernommen."
            if broken == 1
            else f"{broken} Zeilen sind nicht lesbar und werden nicht übernommen."
        )
    if not _file_adds_up(imp, rows):
        out.append("In der Datei ergeben Anfangssaldo und Umsätze nicht den Endsaldo.")
    check = _balance(db, imp, account, rows)
    if check and not check.ok:
        out.append(f"Der Kontostand am {check.date:%d.%m.%Y} weicht nach dem Import vom Endsaldo der Datei ab.")
    return out


def _out(imp: StatementImport, account: Account, level: str, transactions: int) -> dict[str, Any]:
    return {
        "id": imp.id,
        "account_id": account.id,
        "account_name": account.name,
        "level": level,
        "format": imp.format,
        "format_label": bs.FORMAT_LABELS[imp.format],
        "status": imp.status,
        "file_name": imp.file_name,
        "file_size": imp.file_size,
        "created_at": imp.created_at,
        "applied_at": imp.applied_at,
        "transactions": transactions,
        "version": imp.version,
    }


def list_imports(db: Session, principal: Principal, account_id: uuid.UUID | None) -> list[ImportOut]:
    stmt = visible_accounts(principal)
    if account_id:
        stmt = stmt.where(Account.id == account_id)
    accounts = {a.id: (a, level) for a, level in db.execute(stmt).tuples()}
    counts = dict(
        db.execute(
            select(Transaction.import_id, func.count())
            .where(Transaction.account_id.in_(accounts), Transaction.import_id.is_not(None))
            .group_by(Transaction.import_id)
        )
        .tuples()
        .all()
    )
    imports = db.scalars(
        select(StatementImport)
        .where(StatementImport.account_id.in_(accounts))
        .order_by(StatementImport.created_at.desc())
        .limit(500)
    )
    return [ImportOut(**_out(i, *accounts[i.account_id], counts.get(i.id, 0))) for i in imports]


def open_previews(db: Session, principal: Principal) -> int:
    """Vorschauen, die noch zu übernehmen oder zu verwerfen sind."""
    ids = transfers.account_ids(db, principal, "edit", active=True)
    stmt = select(func.count()).where(StatementImport.account_id.in_(ids), StatementImport.status == "preview")
    return db.scalar(stmt) or 0


def detail(db: Session, principal: Principal, import_id: uuid.UUID) -> ImportDetail:
    db.expire_all()
    imp, account, level = get_import(db, principal, import_id)
    rows = _rows(db, imp) if imp.status == "preview" else []
    matches = {
        t.id: MatchOut.model_validate(t)
        for t in db.scalars(select(Transaction).where(Transaction.id.in_([r.match_id for r in rows if r.match_id])))
    }
    booked = list(db.scalars(select(Transaction).where(Transaction.import_id == imp.id)))
    amounts = [Decimal(r.values["amount"]) for r in rows if r.decision != "skip"] or [t.amount for t in booked]
    counts: dict[str, int] = defaultdict(int)
    for r in rows:
        counts[r.action] += 1
        counts[f"decision_{r.decision}"] += 1
    # Von Hand zugeordnete oder aufgeteilte Buchungen: Diese Arbeit geht bei einer Rücknahme verloren
    assigned = set(
        db.scalars(
            select(TransactionPart.transaction_id)
            .join(Transaction, Transaction.id == TransactionPart.transaction_id)
            .where(
                Transaction.import_id == imp.id,
                or_(
                    TransactionPart.category_source == "manual",
                    TransactionPart.note.is_not(None),
                    TransactionPart.position > 1,
                ),
            )
        )
    )
    receipts = select(Receipt.transaction_id).join(Transaction, Transaction.id == Receipt.transaction_id)
    with_receipt = set(db.scalars(receipts.where(Transaction.import_id == imp.id)))
    s = imp.summary
    chosen_days = [r.values["booking_date"] for r in rows if r.decision != "skip"]
    if before := sum(date.fromisoformat(d) <= account.opening_date for d in chosen_days):
        text = "1 Umsatz liegt" if before == 1 else f"{before} Umsätze liegen"
        change = "ändert" if before == 1 else "ändern"
        notes = [
            f"{text} nicht nach dem Anfangssaldo vom {account.opening_date:%d.%m.%Y} und {change} den Kontostand nicht."
        ]
    else:
        notes = []
    return ImportDetail(
        **_out(imp, account, level, len(booked)),
        period=s.get("period"),
        errors=s.get("errors", []),
        warnings=s.get("warnings", []) + notes,
        problems=_problems(db, imp, account, rows) if imp.status == "preview" else [],
        needs_mapping=s.get("needs_mapping", False),
        headers=s.get("headers", []),
        sheets=s.get("sheets", []),
        mapping=imp.mapping,
        fields=statement_tables.FIELDS if imp.format in TABLES else {},
        counts=dict(counts),
        sum_in=sum((a for a in amounts if a > 0), ZERO),
        sum_out=sum((a for a in amounts if a < 0), ZERO),
        balance=_balance(db, imp, account, rows),
        revert={
            "removed": sum(t.manual_data is None for t in booked),
            "restored": sum(t.manual_data is not None for t in booked),
            "with_own_data": sum(
                t.manual_data is None
                and bool(t.note or t.display_name or t.tags or t.id in assigned or t.id in with_receipt)
                for t in booked
            ),
        }
        if imp.status == "applied"
        else None,
        rows=[
            ImportRowOut(
                id=r.id,
                position=r.position,
                action=r.action,
                messages=r.messages,
                decision=cast(Decision, r.decision),
                match=matches.get(r.match_id) if r.match_id else None,
                original=r.original["values"] if r.original else None,
                **{k: r.values.get(k) for k in ("booking_date", "value_date", "amount", "counterparty_name", "purpose",
                                                "booking_text", "original_amount")},
            )
            for r in rows
        ],
    )  # fmt: skip


def download(db: Session, principal: Principal, import_id: uuid.UUID) -> tuple[bytes, str, str]:
    imp, _, _ = get_import(db, principal, import_id)
    data = files.load(imp.id)
    if hashlib.sha256(data).hexdigest() != imp.file_sha256:
        raise bad_request("Die Prüfsumme der Originaldatei stimmt nicht.", code="checksum")
    return data, imp.file_name, statement_files.MIME[_kind(imp, data) if imp.format != "pdf" else "pdf"]
