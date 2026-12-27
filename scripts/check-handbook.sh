#!/usr/bin/env bash
# Weist darauf hin, wenn Seiten oder Menüpunkte geändert wurden, das Handbuch aber nicht (TA-H03).
#   scripts/check-handbook.sh [<Bereich>]     Bereich für git diff, Standard HEAD~1..HEAD
# Nur ein Hinweis, kein Fehler: Nicht jede Änderung an einer Seite ändert die Bedienung.
set -euo pipefail
cd "$(dirname "$0")/.."
range="${1:-HEAD~1..HEAD}"
if ! files=$(git diff --name-only "$range" 2>/dev/null); then
  echo "Handbuchprüfung: Bereich $range ist nicht vorhanden, übersprungen."
  exit 0
fi
pages=$(grep -E '^frontend/src/(pages/.*\.tsx|components/shell/nav\.ts)$' <<<"$files" | grep -v '\.test\.' || true)
books=$(grep -E '^docs/(BENUTZERHANDBUCH|ADMINISTRATION)\.md$' <<<"$files" || true)
if [ -n "$pages" ] && [ -z "$books" ]; then
  echo "::warning title=Handbuch prüfen (TA-H03)::Seiten geändert, Handbuch nicht: $(tr '\n' ' ' <<<"$pages")"
else
  echo "Handbuchprüfung: in Ordnung."
fi
