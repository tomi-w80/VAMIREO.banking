"""FinTS-Adapter gegen einen nachgestellten FinTS-Server (Simulation). Ersetzt keinen Test mit einer echten Bank."""

import logging
from collections.abc import Callable
from datetime import date
from decimal import Decimal

import pytest

from app.banking import fints_adapter
from app.banking.base import BankError, Credentials, Polling, Prompt
from app.domain.iban import is_valid_iban
from tests.fints_server import IBAN_1, IBAN_2, Bank, FakeBank


class Person:
    """Beantwortet Rückfragen wie vorgegeben und merkt sich, was gefragt wurde."""

    def __init__(self, **answers: str) -> None:
        self.answers = answers
        self.asked: list[Prompt] = []
        self.polls = 0

    def ask(self, prompt: Prompt) -> str:
        self.asked.append(prompt)
        return self.answers[prompt.kind]

    def confirm(self, prompt: Prompt, poll: Callable[[], bool], timing: Polling) -> None:
        self.asked.append(prompt)
        while True:
            self.polls += 1
            assert self.polls < 20
            if poll():
                return


@pytest.fixture(autouse=True)
def _local_only(monkeypatch):
    # Nur der Testserver auf diesem Rechner darf ohne TLS angesprochen werden
    monkeypatch.setattr(fints_adapter, "_SCHEMES", ("http://127.0.0.1:",))


def _session(bank: Bank, person: Person, **changes: object):
    values: dict = {
        "url": bank.url, "blz": "12345678", "bic": None, "login": "testuser", "customer": None, "pin": "geheim1",
        "product": "TESTNUMMER",
    }  # fmt: skip
    return fints_adapter.FintsSession(Credentials(**{**values, **changes}), person)


def test_fixture_ibans_are_valid():
    assert is_valid_iban(IBAN_1) and is_valid_iban(IBAN_2)


def test_accounts_balance_and_transactions():
    person = Person()
    with FakeBank(Bank()) as bank:
        s = _session(bank, person)
        s.login()
        giro, card = s.accounts()
        assert (giro.iban, giro.type, giro.product, giro.holder) == (IBAN_1, "girokonto", "Giro", "Erika Beispiel")
        assert giro.can_balance and giro.can_transactions
        assert card.type == "kreditkarte" and card.can_balance and not card.can_transactions
        assert s.balance(giro) == (Decimal("137.50"), date(2026, 12, 3))
        assert s.balance(card)[0] == Decimal("-99.90")
        got = s.transactions(giro, date(2026, 12, 1))
        s.close()
    assert [(e.amount, e.counterparty_name) for e in got.booked.entries] == [
        (Decimal("-12.50"), "Frischo Markt"), (Decimal("50.00"), "Oma Beispiel"),
    ]  # fmt: skip
    assert got.booked.statements[0].balance_ok
    assert [(e.amount, e.pending) for e in got.pending] == [(Decimal("-7.20"), True)]
    assert got.history_days == 400
    assert person.asked == []
    assert s.method == "946" and s.method_name == "Test-App"
    assert "HKEND" in bank.segments


def test_reads_only():
    """Kein Geschäftsvorfall, der einen Auftrag erteilt."""
    with FakeBank(Bank()) as bank:
        s = _session(bank, Person())
        s.login()
        s.transactions(s.accounts()[0], None)
        s.close()
    assert set(bank.segments) <= {"HKIDN", "HKVVB", "HKSYN", "HKTAN", "HKEND", "HKTAB", "HKSPA", "HKSAL", "HKKAZ"}


def test_approval_in_app_at_login_and_reuse_of_state():
    person = Person()
    with FakeBank(Bank(login_approval="app", polls=3)) as bank:
        s = _session(bank, person)
        s.login()
        assert [p.kind for p in person.asked] == ["confirm"]
        assert person.asked[0].text == "Bitte in der App bestätigen" and person.polls == 3
        assert len(s.accounts()) == 2
        state = s.state()
        s.close()
        bank.login_approval = None
        bank.segments.clear()
        again = _session(bank, person, state=state, method=s.method, medium=s.medium)
        again.login()
        assert len(again.accounts()) == 2
        again.close()
    assert "HKSYN" not in bank.segments  # dieselbe Systemkennung, sonst verlangt die Bank jedes Mal eine Freigabe
    assert len(person.asked) == 1


def test_tan_for_transactions_and_choice_of_method_and_medium():
    person = Person(method="942", medium="Handy B", tan="654321")
    with FakeBank(Bank(methods=("app", "tan"), media=("Handy A", "Handy B"))) as bank:
        s = _session(bank, person)
        s.login()
        assert s.medium == "Handy B"
        assert [p.kind for p in person.asked] == ["method", "medium"]
        assert [c.label for c in person.asked[0].choices] == ["Test-App", "Test-TAN"]
        bank.methods, bank.statement_approval = ("tan",), True
        s.close()
        s = _session(bank, person)
        s.login()
        got = s.transactions(s.accounts()[0], None)
        s.close()
    assert person.asked[-1].kind == "tan" and person.asked[-1].text == "Bitte TAN eingeben"
    assert len(got.booked.entries) == 2


def test_wrong_tan():
    with FakeBank(Bank(methods=("tan",), statement_approval=True)) as bank:
        s = _session(bank, Person(tan="000000"))
        s.login()
        with pytest.raises(BankError) as err:
            s.transactions(s.accounts()[0], None)
        s.close()
    assert err.value.code == "tan_wrong"


def test_transactions_in_parts():
    with FakeBank(Bank(split=True)) as bank:
        s = _session(bank, Person())
        s.login()
        got = s.transactions(s.accounts()[0], None)
        s.close()
    assert [e.purpose for e in got.booked.entries] == ["Einkauf", "Geschenk"]
    assert not any(e.errors for e in got.booked.entries)


def test_camt_when_mt940_is_not_offered():
    with FakeBank(Bank(camt_only=True)) as bank:
        s = _session(bank, Person())
        s.login()
        got = s.transactions(s.accounts()[0], None)
        s.close()
    assert [(e.amount, e.counterparty_name) for e in got.booked.entries] == [(Decimal("-12.50"), "Frischo Markt")]
    assert [(e.amount, e.pending) for e in got.pending] == [(Decimal("-7.20"), True)]
    assert got.history_days == 450


def test_full_period_refused_falls_back_to_90_days():
    with FakeBank(Bank()) as bank:
        s = _session(bank, Person())
        s.login()
        bank.reject_before = f"{date.today().replace(year=date.today().year - 1):%Y%m%d}"
        got = s.transactions(s.accounts()[0], None)
        s.close()
    assert got.shortened and got.history_days == 89 and len(got.booked.entries) == 2


@pytest.mark.parametrize(
    ("bank", "changes", "code"),
    [
        (Bank(), {"pin": "falsch"}, "pin_wrong"),
        (Bank(fail={"HKVVB": "3938"}), {}, "locked"),
        (Bank(fail={"HKVVB": "9931"}), {}, "locked"),
        (Bank(fail={"HKVVB": "9010"}), {}, "wrong_bank"),
        (Bank(fail={"HKVVB": "9800"}), {}, "refused"),
        (Bank(), {"product": None}, "no_product"),
        (Bank(), {"url": "http://127.0.0.1:9/"}, "unreachable"),
    ],
)
def test_login_errors(bank: Bank, changes: dict, code: str):
    with FakeBank(bank) as b, pytest.raises(BankError) as err:
        _session(b, Person(), **changes).login()
    assert err.value.code == code
    assert "Geheimer" not in str(err.value) + err.value.message and err.value.__cause__ is None


def test_refused_query_is_an_error_not_an_empty_result():
    with FakeBank(Bank(fail={"HKKAZ": "9210"})) as bank:
        s = _session(bank, Person())
        s.login()
        with pytest.raises(BankError) as err:
            s.transactions(s.accounts()[0], date.today())
        s.close()
    assert err.value.code == "rejected" and "9210" in err.value.bank_codes


def test_only_https(monkeypatch):
    monkeypatch.setattr(fints_adapter, "_SCHEMES", ("https://",))
    with FakeBank(Bank()) as bank, pytest.raises(BankError):
        _session(bank, Person())


def test_nothing_is_logged(caplog, capsys):
    caplog.set_level(logging.DEBUG)
    with FakeBank(Bank(login_approval="app")) as bank:
        s = _session(bank, Person())
        s.login()
        s.transactions(s.accounts()[0], None)
        s.close()
    shown = capsys.readouterr()
    text = caplog.text + shown.out + shown.err
    for secret in ("geheim1", "testuser", "Frischo", IBAN_1, "TESTNUMMER"):
        assert secret not in text
