"""Art einer Importdatei am **Inhalt** erkennen, nicht an Endung oder Browserangabe (B-I-01, TA-X02)."""

import io
import re
import zipfile

from app.domain.bank_statements import MAX_FILE_BYTES, StatementFormatError

MAX_XLSX_PARTS = 2000
MAX_XLSX_UNPACKED = 40 * 1024 * 1024
#: Der gemeinsame Textvorrat wird vollständig in den Speicher gelesen
MAX_XLSX_STRINGS = 5 * 1024 * 1024
MIME = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "zip": "application/zip",
    "camt": "application/xml",
    "mt940": "text/plain",
}


def _zip_kind(data: bytes) -> str:
    """Excel oder ZIP mit CAMT-Dateien. Geprüft wird das Inhaltsverzeichnis, entpackt wird hier fast nichts."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        infos = zf.infolist()
    except (zipfile.BadZipFile, ValueError, OSError):
        raise StatementFormatError("Die Datei ist beschädigt und lässt sich nicht öffnen.") from None
    names = {i.filename.lower() for i in infos}
    if "xl/workbook.xml" not in names:
        return "zip"
    if len(infos) > MAX_XLSX_PARTS or sum(i.file_size for i in infos) > MAX_XLSX_UNPACKED:
        raise StatementFormatError("Die Excel-Datei ist zu groß.")
    # Alles außer den Tabellenblättern liest die Bibliothek am Stück ein
    if sum(i.file_size for i in infos if "/worksheets/" not in i.filename.lower()) > MAX_XLSX_STRINGS:
        raise StatementFormatError("Die Excel-Datei enthält zu viele Texte. Bitte als CSV speichern.")
    if any(n.endswith("vbaproject.bin") for n in names):
        raise StatementFormatError("Excel-Dateien mit Makros werden nicht angenommen.")
    # Alle Teile vorab prüfen: Die Excel-Bibliothek soll nie eine DTD oder Entitäten zu sehen bekommen.
    for info in infos:
        if info.filename.lower().endswith((".xml", ".rels")):
            with zf.open(info) as fh:
                head = fh.read(4096)
            if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
                raise StatementFormatError("Die Excel-Datei enthält unzulässige Bestandteile.")
    return "xlsx"


def detect(data: bytes) -> str:
    """``pdf``, ``xlsx``, ``zip``, ``camt``, ``mt940`` oder ``csv``; sonst ``StatementFormatError``."""
    if not data:
        raise StatementFormatError("Die Datei ist leer.")
    if len(data) > MAX_FILE_BYTES:
        raise StatementFormatError(f"Die Datei ist größer als {MAX_FILE_BYTES // (1024 * 1024)} MB.")
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        return _zip_kind(data)
    if data.startswith(b"\xd0\xcf\x11\xe0"):
        raise StatementFormatError(
            "Alte Excel-Dateien (XLS) und Dateien mit Kennwort werden nicht gelesen. Bitte als XLSX oder CSV speichern."
        )
    head = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n")
    if head.startswith(b"<"):
        return "camt"
    # Text darf keine Steuerzeichen enthalten; so werden Bilder und Programme abgewiesen
    if b"\x00" in data or any(c < 32 and c not in (9, 10, 13, 1, 3) for c in head):
        raise StatementFormatError(
            "Diese Dateiart wird nicht unterstützt. Möglich sind PDF, CSV, XLSX, CAMT und MT940."
        )
    text = head.decode("latin-1")
    if re.search(r"(^|\n|\{4:\r?\n?):20:", text) and (":25:" in text or ":60" in text):
        return "mt940"
    return "csv"
