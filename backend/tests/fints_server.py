"""Nachgestellter FinTS-Server für Tests des Adapters (Simulation, keine echte Bank).

Er spricht das Protokoll nur so weit, wie der Adapter es braucht: Dialog, Synchronisierung, Zwei-Schritt-Verfahren
(TAN und App-Freigabe), Kontenliste, Saldo und Umsätze. Alle Angaben sind erfunden.
"""

import base64
import http.server
import itertools
import re
import threading
from dataclasses import dataclass, field

IBAN_1 = "DE17123456780000000001"
IBAN_2 = "DE87123456780000000002"
CAMT = "urn?:iso?:std?:iso?:20022?:tech?:xsd?:camt.052.001.02"

MT940 = (
    "\r\n:20:STARTUMS\r\n:25:12345678/0000000001\r\n:28C:0\r\n:60F:C261201EUR100,00\r\n"
    ":61:2612021202D12,50NMSCNONREF\r\n:86:105?00KARTENZAHLUNG?20SVWZ+Einkauf?32Frischo Markt\r\n"
    ":61:2612031203C50,00NMSCNONREF\r\n:86:166?00GUTSCHRIFT?20SVWZ+Geschenk?32Oma Beispiel\r\n"
    ":62F:C261203EUR137,50\r\n-\r\n"
)
MT942 = (
    "\r\n:20:STARTDISPE\r\n:25:12345678/0000000001\r\n:28C:0\r\n:34F:EURD0,00\r\n:13:2612040900\r\n"
    ":61:2612041204D7,20NMSCNONREF\r\n:86:105?00KARTENZAHLUNG?20SVWZ+Vormerkung?32Tankhof\r\n-\r\n"
)


@dataclass
class Bank:
    """Verhalten des Servers, je Test einstellbar."""

    pin: str = "geheim1"
    tan: str = "654321"
    login_approval: str | None = None  # "app" | "tan"
    statement_approval: bool = False
    polls: int = 2
    methods: tuple[str, ...] = ("app",)
    camt_only: bool = False
    media: tuple[str, ...] = ()
    split: bool = False  # Umsätze in zwei Teilen (Aufsetzpunkt)
    fail: dict[str, str] = field(default_factory=dict)  # Segment → Rückmeldecode
    reject_before: str | None = None  # Umsätze vor diesem Tag (JJJJMMTT) verweigern
    segments: list[str] = field(default_factory=list)
    url: str = ""


def _method(kind: str, media: int) -> str:
    need, count = ("2", str(media)) if media else ("0", "1")
    if kind == "app":
        return f"946:2:SECUREGO:Decoupled::Test-App:6:1:Freigabe:999:N:1:N:0:0:N:N:00:{need}:N:{count}:20:1:1:N:J"
    return f"942:2:MTAN2:mobileTAN::Test-TAN:6:1:SMS:999:N:1:N:0:0:N:N:00:{need}:N:{count}:::::"


class FakeBank:
    def __init__(self, bank: Bank) -> None:
        self.bank = bank
        self._dialogs: dict[str, dict] = {}
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                raw = base64.b64decode(self.rfile.read(int(self.headers["Content-Length"])))
                body = base64.b64encode(outer.answer(raw))
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: object) -> None:
                return

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        bank.url = f"http://127.0.0.1:{self._server.server_port}/"

    def __enter__(self) -> Bank:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self.bank

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()

    # ------------------------------------------------------------------------------------------------- Protokoll

    def answer(self, message: bytes) -> bytes:
        text = message.decode("iso-8859-1")
        dialog_id = re.match(r"HNHBK:1:3\+\d+\+300\+([^+]+)", text)[1]
        if dialog_id == "0":
            dialog_id = f"dialog{len(self._dialogs) + 1}"
            self._dialogs[dialog_id] = {"count": 0}
        dialog = self._dialogs[dialog_id]
        dialog["count"] += 1
        inner = self._reply(text, dialog)
        number = itertools.count(2)
        inner = re.sub(rb"(^|')(HI[A-Z]{3,4})::", lambda m: b"%s%s:%d:" % (m[1], m[2], next(number)), inner)
        count = dialog["count"]
        # Von Hand zusammengesetzt: Die Bibliothek gibt leere Untergruppen beim Schreiben verkürzt aus
        body = (
            "HNVSK:998:3+PIN:1+998+1+1::0+1+2:2:13:@8@00000000:5:1+280:12345678:0:S:0:0+0'"
            f"HNVSD:999:1+@{len(inner)}@"
        ).encode() + inner + f"'HNHBS:{next(number)}:1+{count}'".encode()  # fmt: skip
        head = f"HNHBK:1:3+{{:012d}}+300+{dialog_id}+{count}'"
        return head.format(len(head.format(0)) + len(body)).encode() + body

    def _reply(self, text: str, dialog: dict) -> bytes:
        bank = self.bank
        found = {m[1]: int(m[2]) for m in re.finditer(r"'(HK[A-Z]{3}|DK[A-Z]{3}):(\d+):", text)}
        bank.segments += list(found)
        signature = re.search(r"HNSHA:\d+:\d+\+[^+]*\+[^+]*\+([^:+']+)(?::([^:+']+))?'", text)
        if signature is None or signature[1] != bank.pin:
            return b"HIRMG::2+9050::Fehlerhaft'HIRMS::2:3+9942::PIN falsch'"
        for name, code in bank.fail.items():
            if name in found:
                return (
                    f"HIRMG::2+9050::Teilweise fehlerhaft'HIRMS::2:{found[name]}+{code}::Geheimer Text 4711'".encode()
                )
        out: list[bytes] = [b"HIRMG::2+0010::Nachricht entgegengenommen'"]
        dialog["tan_seg"] = found.get("HKTAN")
        two_step = re.search(r"HNSHK:\d+:4\+PIN:\d\+(\d+)", text)[1] != "999"
        if "HKVVB" in found:
            out += self._open(found, text, dialog, two_step)
        if tan := re.search(r"'HKTAN:(\d+):\d+\+([2S])\+\+?\+*([A-Z0-9]+)", text):
            out += self._approve(tan[1], tan[2], signature[2], dialog)
        out += self._queries(found, text, dialog, two_step)
        return b"".join(out)

    def _challenge(self, segment: int, kind: str) -> list[bytes]:
        code = "3955::Freigabe in der App" if kind == "app" else "0030::Auftrag empfangen"
        text = "Bitte in der App bestätigen" if kind == "app" else "Bitte TAN eingeben"
        return [f"HIRMS::2:{segment}+{code}'HITAN::7:{segment}+4++REF1+{text}'".encode("iso-8859-1")]

    def _approve(self, segment: str, process: str, tan: str | None, dialog: dict) -> list[bytes]:
        if process == "S":
            dialog["polls"] = dialog.get("polls", 0) + 1
            if dialog["polls"] < self.bank.polls:
                return [f"HIRMS::2:{segment}+3956::Noch nicht bestätigt'HITAN::7:{segment}+S++REF1'".encode("latin-1")]
        elif tan != self.bank.tan:
            return [f"HIRMS::2:{segment}+9941::TAN falsch'".encode()]
        out = [f"HIRMS::2:{segment}+0020::Freigegeben'HITAN::7:{segment}+{process}++REF1'".encode()]
        waiting = dialog.pop("waiting", None)
        return out + ([self._statement(*waiting)] if waiting else [])

    def _open(self, found: dict, text: str, dialog: dict, two_step: bool) -> list[bytes]:
        bank = self.bank
        codes = ["0020::Dialog eröffnet"]
        numbers = ":".join("946" if m == "app" else "942" for m in bank.methods)
        codes.append(f"3920::Zugelassene Verfahren:{numbers}")
        statement = "HICAZS" if bank.camt_only else "HIKAZS"
        parameters = f"450:N:N:{CAMT}'" if bank.camt_only else "400:J:N'"
        methods = ":".join(_method(m, len(bank.media)) for m in bank.methods)
        need = "J" if bank.statement_approval else "N"
        segments = [
            "HIBPA::3:4+78+280:12345678+Testbank+1+1+300+500'",
            "HISPAS::1:4+1+1+0+J:N:N'",
            "HISALS::7:4+1+1+0'",
            f"{statement}::{1 if bank.camt_only else 7}:4+1+1+0+{parameters}",
            "HITABS::5:4+1+1+0'",
            f"HITANS::7:4+1+1+0+N:N:0:{methods}'",
            f"HIPINS::1:4+1+1+0+5:20:6:Kennung::HKSPA:N:HKSAL:N:HKTAB:N:HKKAZ:{need}:HKCAZ:{need}'",
        ]
        kinds = "HKCAZ" if bank.camt_only else "HKKAZ"
        segments += [
            "HIUPA::4:4+testuser+3+0'",
            f"HIUPD::6:4+1::280:12345678+{IBAN_1}+testuser+1+EUR+Erika Beispiel++Giro++HKSAL:1+{kinds}:1'",
            f"HIUPD::6:4+2::280:12345678+{IBAN_2}+testuser+50+EUR+Erika Beispiel++Karte++HKSAL:1'",
        ]
        out = [f"HIRMS::2:{found['HKVVB']}+{'+'.join(codes)}'".encode("iso-8859-1")]
        if "HKTAN" in found and two_step:
            if bank.login_approval:
                out += self._challenge(found["HKTAN"], bank.login_approval)
            else:
                out.append(f"HIRMS::2:{found['HKTAN']}+3076::Keine Freigabe nötig'".encode("iso-8859-1"))
        if "HKSYN" in found:
            out.append(f"HISYN::4:{found['HKSYN']}+SYSTEM1'".encode())
        return out + [s.encode("iso-8859-1") for s in segments]

    def _queries(self, found: dict, text: str, dialog: dict, two_step: bool) -> list[bytes]:
        out: list[bytes] = []
        if "HKTAB" in found:
            media = "+".join(f"G:1{':' * 12}{m}" for m in self.bank.media)
            out.append(f"HITAB::5:{found['HKTAB']}+0+{media}'".encode())
        if "HKSPA" in found:
            out.append(
                f"HISPA::1:{found['HKSPA']}+J:{IBAN_1}:TESTDE00XXX:1::280:12345678"
                f"+J:{IBAN_2}:TESTDE00XXX:2::280:12345678'".encode()
            )
        if "HKSAL" in found:
            card = IBAN_2 in text
            amount = "D+99,9" if card else "C+137,5"
            mark, value = amount.split("+")
            out.append(f"HISAL::7:{found['HKSAL']}+{IBAN_1}:TESTDE00XXX+Giro+EUR+{mark}:{value}:EUR:20261203'".encode())
        for name in ("HKKAZ", "HKCAZ"):
            if name in found:
                out += self._transactions(name, found, text, dialog)
        return out

    def _transactions(self, name: str, found: dict, text: str, dialog: dict) -> list[bytes]:
        bank, segment = self.bank, found[name]
        since = re.search(name + r":\d+:\d+\+.*?\+N(?:\+(\d{8}))?", text)
        if bank.reject_before and (not since[1] or since[1] < bank.reject_before):
            return [f"HIRMS::2:{segment}+9215::Zeitraum nicht erlaubt'".encode()]
        if "+teil2" in text:
            return [self._statement(name, segment, 2)]
        if bank.statement_approval:
            dialog["waiting"] = (name, segment, 0)
            return self._challenge(found["HKTAN"], bank.methods[0])
        if bank.split:
            return [f"HIRMS::2:{segment}+3040::Weitere Daten:teil2'".encode(), self._statement(name, segment, 1)]
        return [self._statement(name, segment, 0)]

    def _statement(self, name: str, segment: int, part: int) -> bytes:
        def binary(data: bytes) -> bytes:
            return b"@%d@%s" % (len(data), data)

        if name == "HKCAZ":
            return (
                f"HICAZ::1:{segment}+{IBAN_1}:TESTDE00XXX+{CAMT}+".encode()
                + binary(_camt("BOOK", "12.50", "2026-12-02", "Frischo Markt"))
                + b"+" + binary(_camt("PDNG", "7.20", "2026-12-04", "Tankhof")) + b"'"
            )  # fmt: skip
        data = MT940.encode("iso-8859-1")
        # Mitten in einer Zeile teilen: So liefern es manche Banken
        cut = data.index(b"Geschenk") + 3
        chosen = {0: data, 1: data[:cut], 2: data[cut:]}[part]
        pending = b"+" + binary(MT942.encode()) if part != 1 else b""
        return f"HIKAZ::7:{segment}+".encode() + binary(chosen) + pending + b"'"


def _camt(status: str, amount: str, day: str, name: str) -> bytes:
    return (
        "<?xml version='1.0' encoding='UTF-8'?><Document xmlns='urn:iso:std:iso:20022:tech:xsd:camt.052.001.02'>"
        f"<BkToCstmrAcctRpt><Rpt><Id>1</Id><Acct><Id><IBAN>{IBAN_1}</IBAN></Id></Acct><Ntry>"
        f"<Amt Ccy='EUR'>{amount}</Amt>"
        f"<CdtDbtInd>DBIT</CdtDbtInd><Sts>{status}</Sts><BookgDt><Dt>{day}</Dt></BookgDt><ValDt><Dt>{day}</Dt></ValDt>"
        f"<NtryDtls><TxDtls><RltdPties><Cdtr><Nm>{name}</Nm></Cdtr></RltdPties></TxDtls></NtryDtls></Ntry></Rpt>"
        "</BkToCstmrAcctRpt></Document>"
    ).encode()
