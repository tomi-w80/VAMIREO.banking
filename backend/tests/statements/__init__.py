"""Frei erfundene Kontoauszüge für die Tests, im Aufbau üblicher Bankexporte (B-I-48, B-X-05)."""

import io
from datetime import datetime

from openpyxl import Workbook

IBAN = "DE89370400440532013000"  # Beispiel-IBAN aus öffentlichen Dokumentationen

# Aufbau wie bei Volksbanken üblich: viele Spalten, Semikolon, deutsches Zahlenformat
VOLKSBANK_HEAD = (
    "Bezeichnung Auftragskonto;IBAN Auftragskonto;BIC Auftragskonto;Bankname Auftragskonto;Buchungstag;Valutadatum;"
    "Name Zahlungsbeteiligter;IBAN Zahlungsbeteiligter;BIC (SWIFT-Code) Zahlungsbeteiligter;Buchungstext;"
    "Verwendungszweck;Betrag;Waehrung;Saldo nach Buchung;Bemerkung"
)


def volksbank_csv(rows, iban=IBAN, head=VOLKSBANK_HEAD):  # noqa: ANN001, ANN201
    lines = [head]
    for day, name, purpose, amount in rows:
        lines.append(f"Giro;{iban};;Musterbank;{day};{day};{name};;;Umsatz;{purpose};{amount};EUR;;")
    return "\r\n".join(lines).encode("utf-8-sig")


def easybank_xlsx(rows, extra_rows=()):  # noqa: ANN001, ANN201
    """Aufbau nach Pflichtenheft 6.5 (vorläufig, bis Musterdateien vorliegen): Kopfblock, dann die Tabelle.

    rows: (Referenz, Belegdatum, Buchungstag, Betrag, Beschreibung, Status, Kartennummer, Originalbetrag)
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Umsätze"
    ws.append(["Kreditkarte Muster"])
    ws.append(["Kreditrahmen", 3000])
    ws.append(["Verfügungsrahmen", 2700.5])
    ws.append(["Stand", "31.01.2026"])
    ws.append([])
    ws.append(["Referenznummer", "Buchungsdatum", "Buchungsdatum", "Betrag", "Beschreibung", "Status", "Kartennummer",
               "Originalbetrag", "Details"])  # fmt: skip
    for r in [*rows, *extra_rows]:
        ws.append(list(r))
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


EASYBANK_ROWS = [
    ("REF-0001", "03.01.2026", "05.01.2026", "-42,90 €", "Supermarkt Beispiel", "Berechnet", "4000 00** **** 1234", ""),
    ("REF-0002", datetime(2026, 1, 9), datetime(2026, 1, 10), -19.99, "Buchladen Beispiel", "Berechnet", "**** 5678",
     "21,50 USD"),
    ("REF-0003", "30.01.2026", "30.01.2026", "-5,00 €", "Kiosk Beispiel", "Vorgemerkt", "**** 1234", ""),
    (12345678901234567890, "12.01.2026", "13.01.2026", "300,00 €", "Zahlung vom Girokonto", "Berechnet", "", ""),
]  # fmt: skip


def camt053(entries, opening="1000.00", closing=None, iban=IBAN, day="2026-01-31"):  # noqa: ANN001, ANN201
    """entries: (Datum, Betrag mit Vorzeichen, Name, Zweck, Referenz)"""
    from decimal import Decimal

    total = Decimal(opening) + sum(Decimal(e[1]) for e in entries)
    closing = Decimal(closing) if closing else total

    def bal(code, amount, dt):  # noqa: ANN001, ANN202
        ind = "DBIT" if Decimal(amount) < 0 else "CRDT"
        return (
            f"<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp><Amt Ccy='EUR'>{abs(Decimal(amount))}</Amt>"
            f"<CdtDbtInd>{ind}</CdtDbtInd><Dt><Dt>{dt}</Dt></Dt></Bal>"
        )

    body = ""
    for d, amount, name, purpose, ref in entries:
        out = Decimal(amount) < 0
        party = "Cdtr" if out else "Dbtr"
        body += (
            f"<Ntry><Amt Ccy='EUR'>{abs(Decimal(amount))}</Amt><CdtDbtInd>{'DBIT' if out else 'CRDT'}</CdtDbtInd>"
            f"<Sts>BOOK</Sts><BookgDt><Dt>{d}</Dt></BookgDt><ValDt><Dt>{d}</Dt></ValDt><AcctSvcrRef>{ref}</AcctSvcrRef>"
            f"<NtryDtls><TxDtls><RltdPties><{party}><Nm>{name}</Nm></{party}></RltdPties>"
            f"<RmtInf><Ustrd>{purpose}</Ustrd></RmtInf></TxDtls></NtryDtls></Ntry>"
        )
    return (
        "<?xml version='1.0' encoding='UTF-8'?><Document xmlns='urn:iso:std:iso:20022:tech:xsd:camt.053.001.08'>"
        f"<BkToCstmrStmt><Stmt><Id>1</Id><Acct><Id><IBAN>{iban}</IBAN></Id></Acct>"
        f"{bal('OPBD', opening, '2026-01-01')}{bal('CLBD', closing, day)}{body}</Stmt></BkToCstmrStmt></Document>"
    ).encode()


MT940 = b""":20:STARTUMS\r
:25:37040044/0532013000\r
:28C:00001/001\r
:60F:C260101EUR1000,00\r
:61:2601050105D42,90NMSCNONREF\r
:86:005?00LASTSCHRIFT?20SVWZ+Einkauf Beispiel?21markt?32SUPERMARKT BEISPIEL\r
:61:2601150115C100,00NMSCNONREF\r
:86:166?00GUTSCHRIFT?20SVWZ+Erstattung?32MUSTER AG\r
:62F:C260131EUR1057,10\r
-\r
"""
