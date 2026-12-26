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


def volksbank_csv(rows, iban=IBAN, head=VOLKSBANK_HEAD, ibans=()):  # noqa: ANN001, ANN201
    lines = [head]
    for i, (day, name, purpose, amount) in enumerate(rows):
        other = ibans[i] if ibans else ""
        lines.append(f"Giro;{iban};;Musterbank;{day};{day};{name};{other};;Umsatz;{purpose};{amount};EUR;;")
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
    ws.append(["Verfügungsrahmen", 2932.11])  # 3000 − 62,89 Kontostand − 5,00 vorgemerkt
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


# ------------------------------------------------------------------------------------------- easybank als PDF

PDF_HEAD = ["Referenznummer", "Buchungsdatum", "Buchungsdatum", "Betrag", "Beschreibung", "Typ", "Status",
            "Kartennummer", "Originalbetrag", "Details"]  # fmt: skip
_X = [20, 125, 185, 245, 285, 345, 390, 440, 530, 600, 740]


def easybank_pdf_row(ref, receipt, day, amount, shop, status="noch nicht abgerechnet", card="1234", original=None):  # noqa: ANN001, ANN201
    """Zeile der „Transaktionsansicht“; lange Angaben brechen wie im Original in der Zelle um."""
    wrapped = amount.replace(" ", "\n") if len(amount) > 7 else amount
    return [ref, receipt, day, wrapped, shop, "Belastung", status.replace("nicht ", "nicht\n"), f"400000******{card}",
            original or amount, f"{shop.upper()}\nMusterstadt\nDE"]  # fmt: skip


PDF_ROWS = [
    easybank_pdf_row("70000000000000000000001", "24.01.2026", "25.01.2026", "-7,10 €", "Markt"),
    easybank_pdf_row("70000000000000000000002", "23.01.2026", "24.01.2026", "-14,54 €", "Apotheke", card="5678"),
    easybank_pdf_row("70000000000000000000003", "20.01.2026", "21.01.2026", "-1.019,99 €", "Buchladen", "abgerechnet",
                     original="-1.100,00 USD"),
]  # fmt: skip


def easybank_pdf(rows=PDF_ROWS, head=PDF_HEAD, title="Transaktionsansicht", available="1.958,37", per_page=2, extra=""):  # noqa: ANN001, ANN201
    """Künstliche PDF im Aufbau der Transaktionsansicht, die Kopfzeile wiederholt sich auf jeder Seite."""

    def show(x, y, value):  # noqa: ANN001, ANN202
        raw = value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        return f"BT /F1 6 Tf {x} {y} Td ({raw}) Tj ET\n"

    pages = []
    chunks = [rows[i : i + per_page] for i in range(0, len(rows), per_page)] or [[]]
    for number, chunk in enumerate(chunks, start=1):
        out, y = "", 560
        if number == 1:
            out += show(380, 575, title)
            info = [("Kontonummer", "0532013000"), ("IBAN", IBAN), ("Kreditrahmen", "3.000,00"),
                    ("Verfügungsrahmen", available), ("Status", "Aktiv"), ("Stand", "26 Jan 26")]  # fmt: skip
            for i, (k, v) in enumerate(info):
                out += show(30, 560 - 12 * i, k) + show(350, 560 - 12 * i, v)
            y = 470
        for row in [head, *chunk]:
            height = 8 * max(c.count("\n") + 1 for c in row) + 8
            for x0, x1, cell in zip(_X, _X[1:], row, strict=False):
                out += f"{x0} {y - height} {x1 - x0} {height} re S\n"
                for i, line in enumerate(cell.split("\n")):
                    out += show(x0 + 3, y - 10 - 8 * i, line)
            y -= height
        out += show(380, 20, f"Seite {number} von {len(chunks)}")
        if extra and number == len(chunks):
            out += show(30, 40, extra)
        pages.append(out.encode("cp1252"))
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [b"<</Type/Catalog/Pages 2 0 R>>",
               f"<</Type/Pages/Kids[{kids}]/Count {len(pages)}>>".encode(),
               b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"]  # fmt: skip
    for i, content in enumerate(pages):
        objects.append(
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 842 595]/Resources<</Font<</F1 3 0 R>>>>/Contents %d 0 R>>"
            % (5 + 2 * i)
        )
        objects.append(b"<</Length %d>>stream\n" % len(content) + content + b"\nendstream")
    data, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(data))
        data += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = b"".join(b"%010d 00000 n \n" % o for o in offsets)
    size = len(objects) + 1
    return (
        data
        + b"xref\n0 %d\n0000000000 65535 f \n" % size
        + xref
        + (b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (size, len(data)))
    )
