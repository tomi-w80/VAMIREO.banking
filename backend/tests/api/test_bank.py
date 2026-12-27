"""Bankabruf: Zugänge, Zuordnung, Buchen, Freigaben, Zeitplan (B-F, B-K-04…06, B-R-05, B-N-01).

Die Bank ist nachgestellt (``FakeBank``) oder die eingebaute Simulation. Alle Angaben sind frei erfunden.
"""

import io
import json
import uuid
import zipfile
from contextlib import contextmanager
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, text

from app.banking.base import BankError, BankSession, Choice, Fetched, Polling, Prompt, RemoteAccount
from app.core.time import BERLIN, berlin_today, utcnow
from app.domain import bank_statements as bs
from app.domain.iban import german_iban
from app.services import bank_sync
from tests.api.test_accounts import API, create, family, share  # noqa: F401
from tests.conftest import set_settings

TODAY = berlin_today()
GIRO = german_iban("80063508", "1000000001")
SAVINGS = german_iban("80063508", "1000000002")
PIN = "geheime-pin-81"


def day(offset: int):
    return TODAY + timedelta(days=offset)


def entry(offset: int, amount: str, name: str = "Frischo Markt", purpose: str = "Einkauf", **more):
    return bs.Entry(
        0, booking_date=day(offset), amount=Decimal(amount), counterparty_name=name, purpose=purpose, **more
    )


def remote(iban=GIRO, type_="girokonto", product="VR-Giro", balance=True, transactions=True):
    return RemoteAccount(iban, iban, iban[-10:], None, "80063508", None, type_, product, "Erika Beispiel", "EUR",
                         balance, transactions)  # fmt: skip


class FakeBank:
    """Verhalten der nachgestellten Bank, je Test einstellbar."""

    def __init__(self):
        self.accounts = [remote()]
        self.booked: dict[str, list[bs.Entry]] = {}
        self.pending: dict[str, list[bs.Entry]] = {}
        self.balances: dict[str, str] = {GIRO: "100.00"}
        self.fail: dict[str, BankError] = {}
        self.approval = False
        self.history = None
        self.methods = False
        self.since: dict[str, object] = {}
        self.pins: list[str] = []
        self.states: list[bytes | None] = []

    def open(self, kind, credentials, dialogue):
        bank = self

        class Session(BankSession):
            method, method_name, medium = "946", "SecureGo plus", None

            def login(self):
                bank.pins.append(credentials.pin)
                bank.states.append(credentials.state)
                if "login" in bank.fail:
                    raise bank.fail["login"]
                if bank.methods:
                    choices = (Choice("946", "SecureGo plus"), Choice("942", "SMS"))
                    self.method = dialogue.ask(Prompt("method", choices=choices))
                if bank.approval:
                    dialogue.confirm(Prompt("confirm", "Bitte bestätigen"), lambda: True, Polling(0, 0, 3))

            def accounts(self):
                return bank.accounts

            def balance(self, account):
                if account.iban not in bank.balances:
                    raise BankError("unsupported")
                return Decimal(bank.balances[account.iban]), TODAY

            def transactions(self, account, since):
                bank.since[account.iban] = since
                if account.iban in bank.fail:
                    raise bank.fail[account.iban]
                entries = [bs.Entry(**e.__dict__) for e in bank.booked.get(account.iban, [])]
                waiting = [bs.Entry(**e.__dict__) for e in bank.pending.get(account.iban, [])]
                return Fetched(bs.ParseResult("mt940", entries=entries), waiting, bank.history)

            def state(self):
                return b'{"system": "kennung-4711"}'

            def close(self):
                bank.closed = True

        return Session()


@pytest.fixture
def answers():
    """Antworten der Person je Art der Rückfrage; ein Abbruch heißt ``cancel``."""
    return {"pin": PIN}


@pytest.fixture
def started(monkeypatch, answers):
    """Ersetzt nur Redis und den Dienst ``bank``: Abrufe werden gesammelt und im Test selbst durchgeführt."""
    queue: list[uuid.UUID] = []
    monkeypatch.setattr(bank_sync, "trigger_sync", queue.append)

    @contextmanager
    def receiver(run_id):
        class Receiver:
            def get(self, timeout):
                from app.db.session import get_sessionmaker
                from app.models import SyncRun

                with get_sessionmaker()() as db:
                    prompt = db.get_one(SyncRun, run_id).prompt
                if prompt is None:
                    return None
                value = answers.get(prompt["kind"])
                if value == "cancel":
                    return {"cancel": True}
                return {"prompt": prompt["id"], "value": value, "save": answers.get("save", False)} if value else None

        yield Receiver()

    monkeypatch.setattr(bank_sync, "open_receiver", receiver)
    return queue


@pytest.fixture
def bank(monkeypatch, started):
    fake = FakeBank()
    monkeypatch.setattr(bank_sync, "open_session", fake.open)
    return fake


@pytest.fixture
def product(db, family):  # noqa: F811
    from app.models import User
    from app.schemas.banking import BankingSettingsIn
    from app.services import bank_settings

    class P:
        user = db.scalar(select(User).limit(1))
        actor = __import__("app.services.audit", fromlist=["Actor"]).Actor(None, None)

    bank_settings.save(db, P(), BankingSettingsIn(version=0, product="TESTNUMMER0001", simulation=True))


@pytest.fixture
def mum(family, product):  # noqa: F811
    return family["mutter"]


def ok(r, status=200):
    assert r.status_code == status, r.text
    return r.json() if r.content else None


def bank_id(s, name="Harzer Volksbank"):
    return next(b["id"] for b in ok(s.client.get(f"{API}/bank/banks")) if b["name"] == name)


def connect(s, login_="vrkennung4711", name="Harzer Volksbank"):
    return ok(s.client.post(f"{API}/bank/connections", json={"bank_id": bank_id(s, name), "login": login_}), 201)


def sync(s, connection, started, status="done", **body):
    run = ok(s.client.post(f"{API}/bank/connections/{connection['id']}/sync", json=body), 202)
    assert started.pop() == uuid.UUID(run["id"])
    bank_sync.execute(uuid.UUID(run["id"]))
    run = ok(s.client.get(f"{API}/bank/runs/{run['id']}"))
    assert run["status"] == status, run
    return run


def reload(s, connection):
    return next(c for c in ok(s.client.get(f"{API}/bank/connections")) if c["id"] == connection["id"])


def decide(s, connection, index=0, **body):
    ca = reload(s, connection)["accounts"][index]
    return s.client.post(f"{API}/bank/connections/{connection['id']}/accounts/{ca['id']}", json=body)


def account(s, connection, index=0):
    ref = reload(s, connection)["accounts"][index]["account"]
    return ok(s.client.get(f"{API}/accounts/{ref['id']}"))


def items(s, **params):
    return ok(s.client.get(f"{API}/transactions", params=params))["items"]


def notices(s):
    return [n["type"] for n in ok(s.client.get(f"{API}/notifications"))]


@pytest.fixture
def linked(mum, bank, started):
    """Zugang mit verbundenem, neu angelegtem Girokonto, noch ohne Umsätze."""
    c = connect(mum)
    sync(mum, c, started)
    ok(decide(mum, c, action="create"))
    return c


# ------------------------------------------------------------------------------------------------- Einrichten


def test_setup_lists_all_accounts_and_books_nothing(mum, bank, started):
    bank.accounts += [
        remote(SAVINGS, "tagesgeld", "Tagesgeld"),
        remote(None or "80063508/99/", "sonstiges", "Depot", False, False),
    ]
    c = connect(mum)
    assert c["status"] == "new" and c["login_masked"] == "••••711" and "vrkennung" not in json.dumps(c)
    run = sync(mum, c, started)
    assert run["trigger"] == "setup" and run["results"] == []
    c = reload(mum, c)
    assert [(a["product"], a["type"], a["can_transactions"], a["state"]) for a in c["accounts"]] == [
        ("VR-Giro", "girokonto", True, "open"), ("Tagesgeld", "tagesgeld", True, "open"),
        ("Depot", "sonstiges", False, "open"),
    ]  # fmt: skip
    assert c["status"] == "active" and c["tan_method"] == "SecureGo plus" and not c["pin_saved"]
    assert ok(mum.client.get(f"{API}/accounts"))["accounts"] == []


def test_new_account_gets_opening_balance_from_bank(mum, linked, bank, started):
    bank.booked[GIRO] = [entry(-30, "-20.00"), entry(-2, "50.00", "Oma Beispiel", "Geschenk")]
    run = sync(mum, linked, started)
    r = run["results"][0]
    assert (r["status"], r["new"], r["balance"], r["messages"]) == ("ok", 2, "100.00", [])
    assert bank.since[GIRO] is None  # so weit zurück wie möglich
    a = account(mum, linked)
    assert (a["opening_balance"], a["opening_date"]) == ("70.00", str(day(-31)))
    assert (a["balance"], a["balance_source"], a["iban"]) == ("100.00", "computed", GIRO)
    assert a["bank"]["online"] and a["bank"]["balance"] == "100.00" and a["bank"]["difference"] == "0.00"
    assert all(t["source"] == "bank" for t in items(mum))


def test_second_fetch_overlaps_and_adds_only_new(mum, linked, bank, started):
    bank.booked[GIRO] = [entry(-3, "-5.00"), entry(-3, "-5.00")]
    sync(mum, linked, started)
    bank.booked[GIRO] += [entry(-1, "-7.00")]
    bank.balances[GIRO] = "93.00"
    r = sync(mum, linked, started)["results"][0]
    assert (r["new"], r["known"], r["messages"]) == (1, 2, [])
    assert bank.since[GIRO] == TODAY - timedelta(days=10)
    assert len(items(mum)) == 3


def test_link_existing_account_and_merge_manual_booking(mum, bank, started):
    existing = create(mum, "Haushaltskonto", iban=GIRO, opening_balance="80.00", opening_date=str(day(-20)))
    manual = {"account_id": existing["id"], "booking_date": str(day(-3)), "amount": "-12.00", "purpose": "Einkauf"}
    ok(mum.client.post(f"{API}/transactions", json={**manual, "note": "von Hand"}), 201)
    c = connect(mum)
    sync(mum, c, started)
    assert reload(mum, c)["accounts"][0]["suggestion"]["name"] == "Haushaltskonto"
    ok(decide(mum, c, action="link", account_id=existing["id"]))
    bank.booked[GIRO] = [entry(-2, "-12.00"), entry(-1, "32.00")]
    r = sync(mum, c, started)["results"][0]
    assert (r["new"], r["merged"], r["messages"]) == (1, 1, [])
    assert bank.since[GIRO] == day(-19)  # der Anfangssaldo enthält alles davor
    merged = next(t for t in items(mum) if t["amount"] == "-12.00")
    assert (merged["note"], merged["counterparty_name"], merged["source"]) == ("von Hand", "Frischo Markt", "bank")
    assert account(mum, c)["opening_balance"] == "80.00"


def test_link_is_checked(mum, family, bank, started):  # noqa: F811
    other = create(mum, "Anderes Konto", iban=SAVINGS)
    c = connect(mum)
    sync(mum, c, started)
    assert decide(mum, c, action="link", account_id=other["id"]).status_code == 400
    assert decide(mum, c, action="link", account_id=str(uuid.uuid4())).status_code == 404
    ok(decide(mum, c, action="ignore"))
    assert reload(mum, c)["accounts"][0]["state"] == "ignored"
    ok(decide(mum, c, action="reset"))
    ok(decide(mum, c, action="create", name="Giro"))
    assert decide(mum, c, action="create").status_code == 400
    # Ein Konto wird nur über einen Zugang abgerufen (B-K-05)
    dad = family["vater"]
    d = connect(dad)
    sync(dad, d, started)
    assert reload(dad, d)["accounts"][0]["suggestion"] is None
    assert decide(dad, d, action="link", account_id=account(mum, c)["id"]).status_code == 400
    assert decide(dad, d, action="create").status_code == 400


def test_back_to_offline_keeps_everything(mum, linked, bank, started):
    bank.booked[GIRO] = [entry(-1, "-5.00")]
    bank.pending[GIRO] = [entry(0, "-3.00")]
    sync(mum, linked, started)
    a = account(mum, linked)
    r = mum.client.delete(f"{API}/bank/connections/{linked['id']}", params={"version": reload(mum, linked)["version"]})
    assert r.status_code == 204
    after = ok(mum.client.get(f"{API}/accounts/{a['id']}"))
    assert after["bank"]["online"] is False and after["balance"] == a["balance"]
    assert [t["amount"] for t in items(mum)] == ["-5.00"]  # Vorgemerktes käme ohne Abruf nie zur Buchung


# ------------------------------------------------------------------------------------------------- Vorgemerkt


def test_pending_keeps_category_when_booked(mum, linked, bank, started):
    bank.booked[GIRO] = [entry(-9, "10.00")]
    bank.pending[GIRO] = [entry(0, "-7.20", "Tankhof", "Vormerkung"), entry(0, "-1.00", "Fällt weg")]
    r = sync(mum, linked, started)["results"][0]
    assert (r["new"], r["pending"], r["messages"]) == (1, 2, [])
    a = account(mum, linked)
    assert a["balance"] == "100.00" and a["transactions"] == 3
    listed = ok(mum.client.get(f"{API}/transactions"))
    assert listed["sum_out"] in ("0", "0.00")
    waiting = next(t for t in items(mum, pending=True) if t["amount"] == "-7.20")
    category = ok(mum.client.get(f"{API}/categories"))["categories"][0]["id"]
    part = {"id": waiting["parts"][0]["id"], "amount": "-7.20", "category_id": category}
    ok(
        mum.client.put(
            f"{API}/transactions/{waiting['id']}/parts", json={"version": waiting["version"], "parts": [part]}
        )
    )

    bank.booked[GIRO] += [entry(0, "-7.20", "Tankhof Nord GmbH", "Tanken")]
    bank.pending[GIRO] = []
    bank.balances[GIRO] = "92.80"
    r = sync(mum, linked, started)["results"][0]
    assert (r["new"], r["known"], r["pending"], r["messages"]) == (1, 1, 0, [])
    booked = next(t for t in items(mum) if t["amount"] == "-7.20")
    assert (booked["id"], booked["pending"], booked["purpose"]) == (waiting["id"], False, "Tanken")
    assert booked["parts"][0]["category_id"] == category
    assert len(items(mum)) == 2


def test_pending_cannot_be_a_transfer_or_deleted(mum, linked, bank, started):
    other = create(mum, "Sparkonto", iban=SAVINGS)
    bank.pending[GIRO] = [entry(0, "-50.00", "Erika Beispiel", "Sparen", counterparty_iban=SAVINGS)]
    sync(mum, linked, started)
    t = items(mum)[0]
    assert t["parts"][0]["transfer"] is None
    part = {"id": t["parts"][0]["id"], "amount": "-50.00", "transfer": {"account_id": other["id"]}}
    r = mum.client.put(f"{API}/transactions/{t['id']}/parts", json={"version": t["version"], "parts": [part]})
    assert r.status_code == 400 and "vorgemerkt" in r.json()["message"]
    assert mum.client.delete(f"{API}/transactions/{t['id']}", params={"version": t["version"]}).status_code == 400


# ------------------------------------------------------------------------------------------------- Saldo und Lücken


def test_balance_difference_is_reported_once(mum, linked, bank, started):
    bank.booked[GIRO] = [entry(-1, "-5.00")]
    sync(mum, linked, started)
    bank.balances[GIRO] = "90.00"
    for _ in range(2):
        r = sync(mum, linked, started)["results"][0]
        assert "weicht" in r["messages"][0]
    assert notices(mum) == ["bank_balance"]
    assert account(mum, linked)["bank"]["difference"] == "-10.00"


def test_gap_is_reported(mum, linked, bank, started, db):
    bank.booked[GIRO] = [entry(-1, "-5.00")]
    sync(mum, linked, started)
    db.execute(text("UPDATE connection_accounts SET synced_until = :d"), {"d": day(-200)})
    db.commit()
    bank.history = 89
    r = sync(mum, linked, started)["results"][0]
    assert f"{day(-200):%d.%m.%Y} bis {day(-90):%d.%m.%Y}" in r["messages"][0]


def test_balance_only_account_shows_bank_balance(mum, bank, started):
    bank.accounts = [remote(None or GIRO, "kreditkarte", "Karte", True, False)]
    bank.balances[GIRO] = "-184.30"
    c = connect(mum)
    sync(mum, c, started)
    ok(decide(mum, c, action="create"))
    sync(mum, c, started)
    bank.balances[GIRO] = "-200.00"
    assert sync(mum, c, started)["results"][0]["messages"] == []
    a = account(mum, c)
    assert (a["balance"], a["balance_source"], a["bank"]["difference"]) == ("-200.00", "bank", None)


def test_own_opening_balance_is_not_overwritten(mum, linked, bank, started):
    a = account(mum, linked)
    fields = ("name", "type", "bank_name", "holder", "iban", "group_name", "color", "include_in_total", "version")
    body = {k: a[k] for k in fields} | {"opening_balance": "33.00", "opening_date": str(day(-5))}
    ok(mum.client.put(f"{API}/accounts/{a['id']}", json=body))
    sync(mum, linked, started)
    assert account(mum, linked)["opening_balance"] == "33.00"


# ------------------------------------------------------------------------------------------------- Fehler


def test_one_account_fails_others_continue(mum, linked, bank, started):
    bank.accounts = [remote(), remote(SAVINGS, "tagesgeld", "Tagesgeld")]
    bank.balances[SAVINGS] = "10.00"
    sync(mum, linked, started)
    ok(decide(mum, linked, 1, action="create"))
    bank.fail[GIRO] = BankError("rejected", ["9210"])
    run = sync(mum, linked, started, "partial")
    assert [r["status"] for r in run["results"]] == ["failed", "ok"]
    assert run["results"][0]["message"] == "Die Bank hat die Abfrage abgelehnt."


def test_wrong_pin_halts_and_is_never_repeated(mum, linked, bank, started, answers, db):
    answers["save"] = True
    sync(mum, linked, started)
    c = reload(mum, linked)
    assert c["pin_saved"]
    ok(
        mum.client.put(
            f"{API}/bank/connections/{c['id']}", json={"version": c["version"], "name": "VR", "schedule": ["06:30"]}
        )
    )
    bank.fail["login"] = BankError("pin_wrong", ["9942"])
    run = sync(mum, linked, started, "failed")
    assert run["bank_codes"] == ["9942"]
    c = reload(mum, linked)
    assert (c["status"], c["pin_saved"]) == ("halted", False) and "abgelehnt" in c["halt_message"]
    before = len(bank.pins)
    db.execute(text("UPDATE bank_connections SET last_scheduled_at = NULL"))
    db.commit()
    assert (
        bank_sync.supervise(db, datetime.combine(TODAY, datetime.min.time(), BERLIN) + timedelta(hours=6, minutes=31))[
            "started"
        ]
        == 0
    )
    assert len(bank.pins) == before
    # Erst ein erfolgreicher eigener Abruf hebt den Halt auf
    del bank.fail["login"]
    sync(mum, linked, started)
    assert reload(mum, linked)["status"] == "active"


def test_pin_is_saved_only_after_successful_login(mum, bank, started, answers, db):
    answers["save"] = True
    bank.fail["login"] = BankError("unreachable")
    c = connect(mum)
    sync(mum, c, started, "failed")
    assert not reload(mum, c)["pin_saved"]
    del bank.fail["login"]
    sync(mum, c, started)
    assert reload(mum, c)["pin_saved"]
    blob = db.scalar(text("SELECT pin_enc FROM bank_connections"))
    assert PIN.encode() not in bytes(blob)
    answers["pin"] = "wird-nicht-gefragt"
    sync(mum, c, started)
    assert bank.pins[-1] == PIN and bank.states[-1] == b'{"system": "kennung-4711"}'
    assert ok(mum.client.delete(f"{API}/bank/connections/{c['id']}/pin"))["pin_saved"] is False


def test_cancel_expire_and_interrupt(mum, linked, bank, started, answers, monkeypatch, db):
    answers["pin"] = "cancel"
    assert sync(mum, linked, started, "cancelled")["message"] == "Der Abruf wurde abgebrochen."
    answers["pin"] = None
    monkeypatch.setattr(bank_sync, "ANSWER_TIME", timedelta(seconds=0.2))
    sync(mum, linked, started, "expired")
    # Je Zugang höchstens ein Vorgang
    url = f"{API}/bank/connections/{linked['id']}/sync"
    run = ok(mum.client.post(url, json={}), 202)
    assert mum.client.post(url, json={}).json()["code"] == "sync_running"
    ok(mum.client.post(f"{API}/bank/runs/{run['id']}/cancel"), 204)
    assert bank_sync.execute(uuid.UUID(run["id"])) is None
    # Neustart des Dienstes mitten im Abruf
    run = ok(mum.client.post(url, json={}), 202)
    db.execute(text("UPDATE sync_runs SET status = 'running', lease_until = now() - interval '1 second' WHERE id = :i"),
               {"i": run["id"]})  # fmt: skip
    db.commit()
    assert bank_sync.supervise(db)["closed"] == 1
    assert "unterbrochen" in ok(mum.client.get(f"{API}/bank/runs/{run['id']}"))["message"]
    # Dienst nicht erreichbar: erst erneut anstoßen, dann aufgeben
    run = ok(mum.client.post(url, json={}), 202)
    started.clear()
    assert bank_sync.supervise(db, utcnow() + timedelta(minutes=2))["again"] == 1 and len(started) == 1
    assert bank_sync.supervise(db, utcnow() + timedelta(minutes=11))["closed"] == 1


def test_unexpected_error_reveals_nothing(mum, linked, bank, started, caplog):
    bank.fail[GIRO] = ValueError(f"Umsatz von {GIRO}")
    run = sync(mum, linked, started, "failed")
    assert run["message"] == "Beim Abruf ist ein interner Fehler aufgetreten."
    assert "ValueError" in caplog.text and GIRO not in caplog.text and PIN not in caplog.text


def test_new_and_missing_accounts_are_reported(mum, linked, bank, started):
    bank.accounts = [remote(SAVINGS, "tagesgeld", "Tagesgeld")]
    run = sync(mum, linked, started)
    assert run["results"][0]["status"] == "skipped"
    assert sorted(notices(mum)) == ["bank_account_missing", "bank_account_new"]
    found = {a["product"]: a for a in reload(mum, linked)["accounts"]}
    assert found["VR-Giro"]["missing"] and found["Tagesgeld"]["state"] == "open"
    assert len(ok(mum.client.get(f"{API}/accounts"))["accounts"]) == 1  # nichts still angelegt


# ------------------------------------------------------------------------------------------------- Zeitplan


@pytest.fixture
def scheduled(mum, linked, started, answers, db):
    answers["save"] = True
    sync(mum, linked, started)
    c = reload(mum, linked)
    c = ok(
        mum.client.put(
            f"{API}/bank/connections/{c['id']}", json={"version": c["version"], "name": "VR", "schedule": ["06:30"]}
        )
    )
    db.execute(text("UPDATE bank_connections SET last_scheduled_at = NULL"))
    db.commit()
    return c


AT = datetime.combine(TODAY, datetime.min.time(), BERLIN) + timedelta(hours=6, minutes=31)


def run_schedule(db, started, at=AT):
    counts = bank_sync.supervise(db, at)
    return bank_sync.execute(started.pop()) if counts["started"] else None


def test_schedule_needs_saved_pin(mum, linked):
    c = reload(mum, linked)
    r = mum.client.put(
        f"{API}/bank/connections/{c['id']}", json={"version": c["version"], "name": "VR", "schedule": ["06:30"]}
    )
    assert r.status_code == 400 and "gespeicherte PIN" in r.json()["message"]


def test_schedule_runs_once_per_time(mum, scheduled, bank, started, db):
    assert run_schedule(db, started, AT - timedelta(minutes=5)) is None
    assert run_schedule(db, started) == "done"
    assert run_schedule(db, started) is None
    assert run_schedule(db, started, AT + timedelta(days=1, hours=5)) is None  # zu lange her
    assert run_schedule(db, started, AT + timedelta(days=2)) == "done"
    assert ok(mum.client.get(f"{API}/bank/runs"))[0]["trigger"] == "schedule"


def test_schedule_stops_at_approval_until_own_fetch(mum, scheduled, bank, started, db):
    bank.approval = True
    assert run_schedule(db, started) == "approval"
    c = reload(mum, scheduled)
    assert c["approval_needed"] and c["pin_saved"] and c["status"] == "active"
    assert notices(mum) == ["bank_approval"]
    assert run_schedule(db, started, AT + timedelta(days=1)) is None
    sync(mum, scheduled, started)
    assert not reload(mum, scheduled)["approval_needed"]
    bank.approval = False
    assert run_schedule(db, started, AT + timedelta(days=2)) == "done"


def test_foreign_connections_show_no_settings(family, mum, scheduled):  # noqa: F811
    dad = family["vater"]
    seen = ok(dad.client.get(f"{API}/bank/connections"))
    assert [(c["name"], c["schedule"]) for c in seen] == [("Harzer Volksbank", [])]
    for person, count in ((mum, 1), (dad, 0)):
        zf = zipfile.ZipFile(io.BytesIO(person.client.post(f"{API}/household/export").content))
        assert len(json.loads(zf.read("daten/bank_connections.json"))) == count
        assert all(a["account_id"] for a in json.loads(zf.read("daten/connection_accounts.json"))) or person is mum


def test_changed_bank_address_during_a_run_keeps_the_pin_deleted(
    family, mum, linked, bank, started, answers, monkeypatch,  # noqa: F811
):  # fmt: skip
    """Die Adresse ändert sich zwischen Start und Anmeldung: Die PIN wird nicht wieder gespeichert (B-F-09)."""
    technik = family["technik"].client
    answers["save"] = True
    opened = bank.open

    def slow(kind, credentials, dialogue):
        row = next(b for b in ok(technik.get(f"{API}/admin/banking/banks")) if b["name"] == "Harzer Volksbank")
        body = {k: row[k] for k in ("name", "blz", "bic", "is_active", "version", "login_label")}
        ok(technik.put(f"{API}/admin/banking/banks/{row['id']}", json=body | {"url": "https://neu.example.org/fints"}))
        return opened(kind, credentials, dialogue)

    monkeypatch.setattr(bank_sync, "open_session", slow)
    sync(mum, linked, started, "failed")
    c = reload(mum, linked)
    assert c["status"] == "halted" and not c["pin_saved"]


def test_restore_stops_what_would_continue_by_itself(mum, scheduled, bank, started, db, capsys):
    """Nach einer Wiederherstellung ist der Stand veraltet: keine alte PIN senden, keine alte Sitzung, keine Mail."""
    from app.cli import main
    from app.models import EmailMessage, SyncRun, UserSession

    open_run = db.scalar(select(SyncRun).limit(1))
    open_run.status, open_run.finished_at = "queued", None
    mail = {"to_address": "a@example.invalid", "subject": "x", "body_text": "x", "message_id_header": "<x>"}
    db.add(EmailMessage(idempotency_key="k", audience="intern", next_attempt_at=TODAY, **mail))
    db.commit()
    assert main(["after-restore"]) == 0
    db.expire_all()
    out = capsys.readouterr().out
    assert "1 wartende E-Mails" in out and "nächsten eigenen Abruf: 1" in out
    assert db.scalars(select(UserSession.id).where(UserSession.state == "active")).first() is None
    assert db.scalar(select(EmailMessage.status)) == "abgebrochen"
    assert db.get_one(SyncRun, open_run.id).status == "failed"
    assert run_schedule(db, started) is None  # Zeitplan ruht, die PIN bleibt gespeichert
    connection = db.execute(text("SELECT approval_needed, pin_enc IS NOT NULL FROM bank_connections")).one()
    assert tuple(connection) == (True, True)
    assert mum.client.get(f"{API}/accounts").status_code == 401


def test_failed_schedule_notifies_and_mails_on_request(mum, scheduled, bank, started, db):
    db.execute(
        text("UPDATE smtp_config SET enabled = true, host = 'mail.example.invalid', from_address = 'a@example.invalid'")
    )
    db.commit()
    set_settings(db, app_base_url="https://banking.example.invalid")
    db.commit()
    prefs = ok(mum.client.get(f"{API}/notifications/preferences"))
    assert {p["type"] for p in prefs} >= {"bank_approval", "bank_failed"} and not any(p["email"] for p in prefs)
    bank.fail["login"] = BankError("unreachable")
    assert run_schedule(db, started) == "failed"
    assert notices(mum) == ["bank_failed"]
    assert db.scalar(text("SELECT count(*) FROM email_messages")) == 0
    ok(mum.client.put(f"{API}/notifications/preferences/bank_approval", json={"email": True}), 204)
    del bank.fail["login"]
    bank.approval = True
    assert run_schedule(db, started, AT + timedelta(days=1)) == "approval"
    subject, body = db.execute(text("SELECT subject, body_text FROM email_messages")).one()
    assert "Freigabe" in subject and "https://banking.example.invalid/app/bankzugaenge" in body
    assert not any(secret in subject + body for secret in (GIRO, PIN, "VR-Giro", "Harzer", "100"))
    assert mum.client.put(f"{API}/notifications/preferences/quatsch", json={"email": True}).status_code == 404


# ------------------------------------------------------------------------------------------------- Rechte


def test_connection_belongs_to_its_owner(mum, linked, bank, started, family):  # noqa: F811
    bank.booked[GIRO] = [entry(-1, "-5.00")]
    sync(mum, linked, started)
    dad = family["vater"]
    seen = reload(dad, linked)
    assert not seen["is_own"] and seen["login_masked"] is None and seen["owner_name"]
    assert [a["account"]["name"] for a in seen["accounts"]] == ["VR-Giro"]
    base = f"{API}/bank/connections/{linked['id']}"
    for r in (
        dad.client.post(f"{base}/sync", json={}),
        dad.client.delete(f"{base}/pin"),
        dad.client.delete(base, params={"version": seen["version"]}),
        dad.client.put(base, json={"version": seen["version"], "name": "X", "schedule": []}),
        decide(dad, linked, action="reset"),
    ):
        assert r.status_code == 404
    run = ok(mum.client.get(f"{API}/bank/runs"))[0]
    assert ok(dad.client.get(f"{API}/bank/runs")) == []
    for path, method in (("", "get"), ("/cancel", "post")):
        assert getattr(dad.client, method)(f"{API}/bank/runs/{run['id']}{path}").status_code == 404


def test_child_sees_only_the_account(mum, linked, bank, started, family):  # noqa: F811
    bank.booked[GIRO] = [entry(-1, "-5.00")]
    sync(mum, linked, started)
    a = account(mum, linked)
    kid = family["kind"]
    assert ok(kid.client.get(f"{API}/accounts"))["accounts"] == []
    share(mum, a, family["kind"], "view")
    seen = ok(kid.client.get(f"{API}/accounts"))["accounts"][0]
    assert seen["bank"]["online"] and seen["bank"]["balance"] == "100.00"
    assert "Harzer" not in json.dumps(seen["bank"])
    for path in ("banks", "connections", "runs"):
        assert kid.client.get(f"{API}/bank/{path}").status_code == 403
    assert not any(p["type"].startswith("bank") for p in ok(kid.client.get(f"{API}/notifications/preferences")))


def test_answer_reaches_only_the_waiting_prompt(mum, linked, started, db, monkeypatch):
    sent = []
    monkeypatch.setattr(bank_sync.channel, "send", lambda run_id, message: sent.append(message) or True)
    run = ok(mum.client.post(f"{API}/bank/connections/{linked['id']}/sync", json={}), 202)
    prompt_id = str(uuid.uuid4())
    url = f"{API}/bank/runs/{run['id']}/answer"
    assert mum.client.post(url, json={"prompt_id": prompt_id, "value": PIN}).status_code == 409
    prompt = {"id": prompt_id, "kind": "pin", "text": "", "choices": [], "image": None, "method": None,
              "expires_at": utcnow().isoformat()}  # fmt: skip
    db.execute(
        text("UPDATE sync_runs SET status = 'waiting', prompt = cast(:p as jsonb) WHERE status = 'queued'"),
        {"p": json.dumps(prompt)},
    )
    db.commit()
    assert mum.client.post(url, json={"prompt_id": str(uuid.uuid4()), "value": PIN}).status_code == 409
    ok(mum.client.post(url, json={"prompt_id": prompt_id, "value": PIN, "save": True}), 204)
    assert sent == [{"prompt": prompt_id, "value": PIN, "save": True}]
    r = mum.client.post(url, json={"prompt_id": prompt_id, "value": "x" * 100})
    assert r.status_code == 422 and "xxx" not in r.text
    monkeypatch.setattr(bank_sync.channel, "send", lambda run_id, message: False)
    assert mum.client.post(url, json={"prompt_id": prompt_id, "value": PIN}).json()["code"] == "prompt_gone"


def test_secrets_never_reach_the_database_in_clear(mum, linked, bank, started, answers, owner_engine):
    answers.update(save=True, method="946")
    bank.methods = True
    sync(mum, linked, started)
    bank.fail["login"] = BankError("pin_wrong", ["9942"])
    sync(mum, linked, started, "failed")
    with owner_engine.connect() as c:
        tables = c.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).scalars().all()
        dump = {t: str(c.execute(text(f'SELECT * FROM "{t}"')).all()) for t in tables}  # noqa: S608
    for table, content in dump.items():
        for secret in (PIN, "vrkennung4711", "kennung-4711", "TESTNUMMER0001"):
            assert secret not in content, table
    for table in ("audit_log", "notifications", "email_messages"):
        assert GIRO not in dump.get(table, "") and "VR-Giro" not in dump.get(table, "")


# ------------------------------------------------------------------------------------------------- Simulation und sys


def test_simulation_end_to_end(mum, started, answers):
    answers.update(pin="12345", method="tan", tan="123456")
    c = connect(mum, "erika", "Simulationsbank")
    assert c["simulation"]
    sync(mum, c, started)
    assert [a["type"] for a in reload(mum, c)["accounts"]] == ["girokonto", "tagesgeld", "kreditkarte", "sonstiges"]
    real = create(mum, "Echtes Konto")
    assert decide(mum, c, action="link", account_id=real["id"]).status_code == 400
    for i in range(3):
        ok(decide(mum, c, i, action="create"))
    run = sync(mum, c, started)
    assert all(r["status"] == "ok" and r["messages"] == [] for r in run["results"])
    assert run["results"][0]["new"] > 100
    listed = ok(mum.client.get(f"{API}/accounts"))
    simulated = [a for a in listed["accounts"] if a["simulated"]]
    assert len(simulated) == 3 and listed["counted"] == 1
    assert {a["bank"]["difference"] for a in simulated} == {"0.00", None}
    # Zweiter Abruf bringt nichts doppelt
    assert sync(mum, c, started)["results"][0]["new"] == 0


def test_simulation_wrong_pin_and_tan(mum, started, answers):
    answers["pin"] = "00000"
    c = connect(mum, "erika", "Simulationsbank")
    sync(mum, c, started, "failed")
    assert reload(mum, c)["status"] == "halted"
    answers.update(pin="12345", method="tan", tan="999999")
    assert "TAN" in sync(mum, c, started, "failed")["message"]


def test_sync_all(mum, linked, bank, started):
    runs = ok(mum.client.post(f"{API}/bank/sync"), 202)
    assert len(runs) == 1 and started == [uuid.UUID(runs[0]["id"])]
    assert ok(mum.client.post(f"{API}/bank/sync"), 202)[0]["id"] == runs[0]["id"]


def test_admin_settings_and_banks(admin, db, mum, linked, bank, started, answers):
    answers["save"] = True
    sync(mum, linked, started)
    base = f"{API}/admin/banking"
    s = ok(admin.client.get(f"{base}/settings"))
    assert s["product_set"] and s["product_masked"] == "••••0001" and "TESTNUMMER" not in json.dumps(s)
    assert admin.client.get(f"{API}/bank/connections").status_code == 403  # keine fachlichen Rechte (TA-A04)
    assert mum.client.get(f"{base}/settings").status_code == 403
    banks = {b["name"]: b for b in ok(admin.client.get(f"{base}/banks"))}
    vr = banks["Harzer Volksbank"]
    assert vr["connections"] == 1
    body = {k: vr[k] for k in ("name", "blz", "bic", "url", "login_label", "hint", "is_active", "version")}
    for url in ("http://bank.example.de/", "https://127.0.0.1/", "https://redis/", "https://bank.internal/",
                "https://a@bank.example.de/", "https://bank.example.de:6379/", "https://[::1]/"):  # fmt: skip
        assert admin.client.put(f"{base}/banks/{vr['id']}", json={**body, "url": url}).status_code == 422, url
    ok(admin.client.put(f"{base}/banks/{vr['id']}", json={**body, "url": "https://neu.example.de/fints"}))
    c = reload(mum, linked)
    assert c["status"] == "halted" and not c["pin_saved"] and "Adresse" in c["halt_message"]
    assert admin.client.delete(f"{base}/banks/{vr['id']}", params={"version": vr["version"] + 1}).status_code == 400
    new = {"name": "Testbank", "blz": "12345678", "url": "https://fints.example.de/x"}
    added = next(b for b in ok(admin.client.post(f"{base}/banks", json=new), 201) if b["name"] == "Testbank")
    assert admin.client.post(f"{base}/banks", json=new).status_code == 400
    ok(admin.client.delete(f"{base}/banks/{added['id']}", params={"version": added["version"]}))
    ok(admin.client.put(f"{base}/settings", json={"version": s["version"], "product": "", "simulation": False}))
    assert [b["ready"] for b in ok(mum.client.get(f"{API}/bank/banks"))] == [False, False]
    assert mum.client.post(f"{API}/bank/connections/{linked['id']}/sync", json={}).json()["code"] == "no_product"
