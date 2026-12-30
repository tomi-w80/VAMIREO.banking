"""Voraussetzung der Ausnahme GHSA-g75f-g53v-794x in der Schwachstellenprüfung (ARCHITEKTUR.md, Abschnitt 7)."""

import re
from importlib.util import find_spec
from pathlib import Path


def test_vulnerable_part_of_bleach_is_not_used():
    spec = find_spec("fints")
    assert spec and spec.submodule_search_locations
    fints = "\n".join(p.read_text() for d in spec.submodule_search_locations for p in Path(d).rglob("*.py"))
    assert set(re.findall(r"bleach\.(\w+)", fints)) == {"clean"} and "from bleach" not in fints
    app = Path(__file__).resolve().parents[2] / "app"
    assert not [p for p in app.rglob("*.py") if "bleach" in p.read_text()]
