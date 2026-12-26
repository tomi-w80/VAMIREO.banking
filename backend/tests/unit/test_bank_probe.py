"""Testabruf im Terminal: liest nur und gibt nichts Vertrauliches aus (B-F-13, B-F-09)."""

import re

from app.banking import probe, simulation
from app.banking.base import Credentials


def _run(pin: str, method: str, capsys) -> tuple[int, str]:
    c = Credentials(url="", blz="99999999", bic=None, login="erika-geheim", customer=None, pin=pin)
    dialogue = probe.ConsoleDialogue(lambda _: method, lambda _: simulation.TAN, sleep=lambda _: None)
    errors = probe.check("simulation", c, dialogue)
    return errors, capsys.readouterr().out


def test_probe_reports_accounts_without_confidential_data(capsys):
    errors, out = _run(simulation.PIN, "1", capsys)
    assert errors == 0
    assert "Konten: 4" in out and "gebucht" in out and "bietet die Bank nicht an" in out
    assert "erika-geheim" not in out and simulation.PIN not in out
    # Weder Namen noch IBAN oder Beträge
    assert "Erika" not in out and not re.search(r"DE\d{2}|\d,\d{2}\b|\d\.\d{2}\b(?!\.\d{4})(?!\d*\.)", out)


def test_probe_names_wrong_pin(capsys):
    errors, out = _run("falsch", "1", capsys)
    assert errors == 1 and "abgelehnt" in out and "9942" in out and "falsch" not in out


def test_probe_declines_picture_tan(capsys):
    errors, out = _run(simulation.PIN, "2", capsys)
    assert errors == 1 and "Weboberfläche" in out
