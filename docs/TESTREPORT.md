# Testreport – VAMIREO.banking

Tests gegen Testsysteme sind als **Simulation** gekennzeichnet (TA-T03). Alle Daten sind fiktiv (B-X-05).

## Version 0.1.0 – 26.12.2026

Lokale Ergebnisse. Zusätzlich ist die CI für Commit `bff3d87` vollständig grün
([Lauf 51953383935](https://github.com/tomi-w80/VAMIREO.banking/actions/runs/51953383935)): Jobs backend, frontend, e2e
und images, darin Bau der ausgelieferten Images, Trivy und der vollständige Stack.

| Prüfung | Ergebnis |
|---|---|
| Backend: pytest mit PostgreSQL 17, ClamAV und Test-AD (AD, Windows-Anmeldung und E-Mail: **Simulation**) | 198 bestanden, keiner übersprungen |
| davon Konten und Kontenfreigaben (`test_accounts.py`) | 28 bestanden |
| ruff, ruff format, mypy (84 Dateien) | ohne Befund |
| Migrationen auf leerer Datenbank, `alembic check` | ohne Abweichung |
| Oberfläche: ESLint, Prettier, TypeScript, Build; Vitest | ohne Befund; 48 bestanden |
| `npm audit`, `pip-audit` (Abhängigkeiten der Anwendung) | ohne Befund |
| Browser im Compose-Stack: Playwright (Chromium) mit axe, hell, dunkel und 360 px Breite | 9 bestanden |
| Sicherung, Veränderung, Wiederherstellung | Konten und Freigaben identisch; 1 s Sicherung, 42 s Wiederherstellung |
| Parallelbetrieb neben einem Fremdprojekt | bestanden |

Für den lokalen Browsertest wurden die Images ohne die Aktualisierung der Systempakete und ohne die
Kerberos-Bibliothek gebaut, weil die Paketserver in der Entwicklungsumgebung gesperrt sind. Die unveränderten Images
baut und prüft die CI.

**Gefunden und behoben:** gegenseitige Blockade von Passwortwechsel und Zwei-Faktor-Code nach einer
Passwortrücksetzung; Kopfzeile auf 360 px breiter als der Bildschirm.

**Abnahmetests:** AT-08, AT-09 und AT-15 bestanden; AT-17 bestanden (Verzeichniskonto: Simulation); AT-16 teilweise.

**Nicht ausgeführt:** echte Bankabrufe (kein Bankcode in 0.1), echtes Active Directory, Installation als App auf Android,
iOS und Windows, OWASP ZAP.
