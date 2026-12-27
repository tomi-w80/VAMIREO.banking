#!/usr/bin/env python3
"""Lizenzen der ausgelieferten Abhängigkeiten prüfen und auflisten (TA-G11).

  scripts/licenses.py python            Python-Pakete der Umgebung, in der das Skript läuft (nur Laufzeitpakete)
  scripts/licenses.py node              npm-Pakete aus frontend/node_modules (ohne Entwicklungspakete)

Gibt eine Markdown-Tabelle aus und endet mit Fehler, wenn eine Lizenz fehlt oder nicht als mit der GPL v3 vereinbar
bekannt ist. Eine neue Lizenz wird erst nach Prüfung in ``COMPATIBLE`` aufgenommen.
"""

import json
import re
import sys
import tomllib
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPATIBLE = {
    "0BSD", "Apache-2.0", "BSD", "BSD-2-Clause", "BSD-3-Clause", "GPL-2.0-or-later", "GPL-3.0-or-later", "HPND", "ISC",
    "LGPL", "LGPL-3.0", "LGPL-3.0-only", "LGPL-3.0-or-later", "MIT", "MIT-CMU", "MPL-2.0", "PSF-2.0", "Unlicense", "Zlib",
}  # fmt: skip
#: Schreibweisen älterer Pakete → SPDX
SPELLING = [
    (r"apache", "Apache-2.0"), (r"bsd-3|3-clause|new bsd|modified bsd", "BSD-3-Clause"),
    (r"bsd-2|2-clause", "BSD-2-Clause"),
    (r"bsd", "BSD"), (r"\bmit\b", "MIT"), (r"isc", "ISC"), (r"lesser general public|lgpl", "LGPL"),
    (r"gnu general public license v2 or later|gplv2\+", "GPL-2.0-or-later"),
    (r"mozilla public license 2|mpl-?2", "MPL-2.0"), (r"python software foundation|psf", "PSF-2.0"),
    (r"unlicense", "Unlicense"), (r"hpnd|historical permission", "HPND"),
]  # fmt: skip


def normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def spdx(text: str) -> list[str]:
    """Einzelne Lizenzen eines Ausdrucks; bei „OR“ genügt eine vereinbare."""
    out = []
    for term in re.split(r"\s+AND\s+|\s*;\s*", text.strip("() ")):
        options = [o.strip("() ") for o in re.split(r"\s+OR\s+|/", term)]
        found = [o if o in COMPATIBLE else next((s for p, s in SPELLING if re.search(p, o, re.I)), o) for o in options]
        out.append(next((f for f in found if f in COMPATIBLE), found[0]))
    return sorted(set(out))


def _wanted(requirement: str) -> list[tuple[str, str]]:
    """Paketname, einmal ohne und je einmal mit den verlangten Extras."""
    m = re.match(r"([A-Za-z0-9_.-]+)\s*(?:\[([^\]]*)\])?", requirement.strip())
    assert m
    return [(m[1], ""), *((m[1], e.strip()) for e in (m[2] or "").split(",") if e.strip())]


def python_packages() -> list[tuple[str, str, list[str]]]:
    seen: dict[str, tuple[str, str, list[str]]] = {}
    project = tomllib.loads((ROOT / "backend/pyproject.toml").read_text())["project"]
    todo = [pair for req in project["dependencies"] for pair in _wanted(req)]
    done = set()
    while todo:
        name, extra = todo.pop()
        if (normal(name), extra) in done:
            continue
        done.add((normal(name), extra))
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue  # nur auf anderen Systemen nötig
        meta = dist.metadata
        trove = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
        stated = meta.get("License-Expression") or " OR ".join(t for t in trove if t != "OSI Approved")
        if not stated:
            stated = (meta.get("License") or "").strip().split("\n")[0]
        seen[normal(name)] = (meta["Name"], dist.version, spdx(stated) if stated else [])
        for req in dist.requires or []:
            head, _, marker = req.partition(";")
            wanted = re.search(r"extra\s*==\s*['\"]([^'\"]+)", marker)
            if wanted and wanted[1] != extra:
                continue
            todo += _wanted(head)
    return [seen[k] for k in sorted(seen)]


def node_packages() -> list[tuple[str, str, list[str]]]:
    lock = json.loads((ROOT / "frontend/package-lock.json").read_text())
    out = {}
    for path, info in lock["packages"].items():
        if not path or info.get("dev") or info.get("optional"):
            continue
        name = path.rpartition("node_modules/")[2]
        file = ROOT / "frontend" / path / "package.json"
        stated = info.get("license") or (json.loads(file.read_text()).get("license") if file.exists() else "")
        out[name, info["version"]] = (name, info["version"], spdx(stated) if isinstance(stated, str) and stated else [])
    return [out[k] for k in sorted(out)]


def main() -> int:
    kind = sys.argv[1] if len(sys.argv) == 2 else ""
    if kind not in ("python", "node"):
        print(__doc__, file=sys.stderr)
        return 2
    found = python_packages() if kind == "python" else node_packages()
    if len(found) < 10:
        print(f"Nur {len(found)} Pakete gefunden; sind die Abhängigkeiten installiert?", file=sys.stderr)
        return 1
    print("| Paket | Version | Lizenz |\n|---|---|---|")
    for name, version, licenses in found:
        print(f"| {name} | {version} | {', '.join(licenses) or 'nicht angegeben'} |")
    bad = [f"{n} {v}: {', '.join(ls) or 'nicht angegeben'}" for n, v, ls in found if not ls or set(ls) - COMPATIBLE]
    for line in bad:
        print(f"Lizenz prüfen: {line}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
