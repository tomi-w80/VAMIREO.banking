"""Tabelle mit gezeichneten Linien aus einem PDF lesen (B-I-20, B-I-23).

Das Lesen läuft in einem eigenen Prozess mit begrenztem Speicher und begrenzter Zeit: Ein absichtlich beschädigtes PDF
kann so weder die Anwendung anhalten noch deren Umgebung mit Schlüsseln sehen. Diese Datei wird dazu direkt gestartet
und darf deshalb nichts aus ``app`` einbinden.

Grundsatz: Kein Zeichen geht still verloren. Was in keiner Zelle steht, wird als eigene Zeile zurückgegeben und fällt in
der Vorschau als nicht lesbar auf.
"""

import io
import json
import re
import subprocess  # nosec B404 – startet nur diese Datei
import sys
from collections.abc import Iterable, Iterator
from typing import Any

MAX_PAGES = 200
MAX_CHARS = 2_000_000
TIMEOUT_SECONDS = 40
MAX_MEMORY = 512 * 1024 * 1024
_PAGE_NUMBER = re.compile(r"(Seite\s*)?\d+(\s*(von|/)\s*\d+)?", re.I)

Char = tuple[float, float, float, float, str]  # x0, x1, Mitte y, Höhe, Zeichen


def extract(data: bytes) -> list[list[str]] | None:
    """Zeilen des Dokuments: Angaben über der Tabelle, Kopfzeile, Tabelle. ``None``, wenn nichts lesbar ist."""
    try:
        done = subprocess.run(  # noqa: S603  # nosec B603 – fester Befehl, Daten nur über die Eingabe
            [sys.executable, "-I", __file__],
            input=data,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
            env={},
            check=False,
        )
        return json.loads(done.stdout) if done.returncode == 0 else None
    except (subprocess.TimeoutExpired, ValueError):
        return None


def _clusters(values: Iterable[float], tolerance: float = 2.0) -> list[float]:
    out: list[list[float]] = []
    for v in sorted(values):
        if out and v - out[-1][-1] <= tolerance:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(c) / len(c) for c in out]


def _lines(chars: list[Char], gap: float | None = None) -> Iterator[list[str]]:
    """Zeichen zu Textzeilen verbinden, von oben nach unten; ``gap`` trennt weit auseinanderliegende Texte."""
    rows: list[list[Char]] = []
    for c in sorted(chars, key=lambda c: -c[2]):
        if rows and abs(rows[-1][0][2] - c[2]) <= max(c[3], 1) * 0.4:
            rows[-1].append(c)
        else:
            rows.append([c])
    for row in rows:
        parts, right = [""], None
        for x0, x1, _, height, char in sorted(row):
            if right is not None and gap and x0 - right > gap:
                parts.append("")
            elif right is not None and x0 - right > height * 0.15:
                parts[-1] += " "
            parts[-1] += char
            right = x1 if right is None or not char.isspace() else right
        texts = [" ".join(p.split()) for p in parts]
        if any(texts):
            yield [t for t in texts if t]


def _slot(edges: list[float], value: float) -> int | None:
    return next((i for i in range(len(edges) - 1) if edges[i] <= value < edges[i + 1]), None)


def _page(chars: list[Char], shapes: list[tuple[float, float, float, float]]) -> list[list[str]]:
    xs = _clusters(v for x0, y0, x1, y1 in shapes if y1 - y0 > 5 for v in (x0, x1))
    ys = _clusters(v for x0, y0, x1, y1 in shapes if x1 - x0 > 5 for v in (y0, y1))
    cells: dict[tuple[int, int], list[Char]] = {}
    above: list[Char] = []
    below: list[Char] = []
    for c in chars:
        row, col = _slot(ys, c[2]), _slot(xs, (c[0] + c[1]) / 2)
        if row is not None and col is not None:
            cells.setdefault((row, col), []).append(c)
        else:
            (above if ys and c[2] > ys[-1] else below).append(c)
    rows = list(_lines(above, gap=20))
    for r in range(len(ys) - 2, -1, -1):
        line = [" ".join(t for part in _lines(cells.get((r, c), [])) for t in part) for c in range(len(xs) - 1)]
        if any(line):
            rows.append(line)
    return rows + [line for line in _lines(below, gap=20) if not _PAGE_NUMBER.fullmatch(" ".join(line))]


def _walk(item: Any) -> Iterator[Any]:
    yield item
    if hasattr(item, "__iter__"):
        for child in item:
            yield from _walk(child)


def read(data: bytes) -> list[list[str]]:
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTChar, LTCurve

    rows: list[list[str]] = []
    count = 0
    for number, page in enumerate(extract_pages(io.BytesIO(data), laparams=None, maxpages=MAX_PAGES + 1), start=1):
        chars: list[Char] = []
        shapes = []
        for item in _walk(page):
            if isinstance(item, LTChar):
                chars.append((item.x0, item.x1, (item.y0 + item.y1) / 2, item.y1 - item.y0, item.get_text()))
            elif isinstance(item, LTCurve):  # auch Linien und Rechtecke
                shapes.append(item.bbox)
        count += len(chars) + len(shapes)
        if number > MAX_PAGES or count > MAX_CHARS:
            raise ValueError("zu umfangreich")
        rows += _page(chars, shapes)
    return rows


def main() -> None:
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY, MAX_MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (TIMEOUT_SECONDS, TIMEOUT_SECONDS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    json.dump(read(sys.stdin.buffer.read()), sys.stdout)


if __name__ == "__main__":
    main()
