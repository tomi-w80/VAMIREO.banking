# Testreport – VAMIREO.banking

Tests gegen Testsysteme sind als **Simulation** gekennzeichnet (TA-T03). Alle Daten sind fiktiv (B-X-05).

## Version 0.10.0 – 30.12.2026

Lokale Ergebnisse und CI. GitHub Actions für den Commit `ade0f3c`
([Lauf 52837036169](https://github.com/tomi-w80/VAMIREO.banking/actions/runs/52837036169)): Jobs backend, frontend, e2e
und images erfolgreich, darin 481 Backend-, 78 Oberflächen- und 31 Browsertests.

| Prüfung | Ergebnis |
|---|---|
| Backend: pytest mit PostgreSQL 17, Redis, ClamAV und Test-AD (Bank, AD, Windows-Anmeldung und E-Mail: **Simulation**) | in der CI 481 bestanden, keiner übersprungen; lokal alle in Teilen bestanden |
| davon Anmeldung mit Fingerabdruck (`test_passkeys.py`, nachgebildetes Gerät: **Simulation**) | 25 bestanden |
| Gesperrtes oder aus der Gruppe entferntes AD-Konto (Test-AD: **Simulation**) | Anmeldung mit eingerichtetem Gerät wird abgelehnt |
| ruff, ruff format, mypy (138 Dateien) | ohne Befund |
| Oberfläche: ESLint, Prettier, TypeScript, Build; Vitest | ohne Befund; 78 bestanden |
| `npm audit`; `pip-audit`; Lizenzen der Abhängigkeiten | ohne Befund bis auf zwei begründete Ausnahmen ohne verfügbare Korrektur (CVE-2026-137940 und GHSA-g75f-g53v-794x, siehe `ARCHITEKTUR.md` Abschnitt 7); alle Lizenzen mit der GPL v3 vereinbar |
| Browser im Compose-Stack: Playwright (Chromium) mit axe | 31 bestanden, darin Einrichten, Anmelden und Entfernen mit virtuellem Sensor bei 360 px Breite (**Simulation**) |
| Datenbank-Update von 0.9.0 mit den Daten der Browsertests | alle 844 Datensätze und 33 Sitzungen unverändert |

**Nicht ausgeführt:** Anmeldung mit Fingerabdruck an echten Smartphones und PCs, Sicherung der Schlüssel über Google-, Apple- oder
Microsoft-Konten. Die bei 0.9.0 genannten Punkte sind weiter offen. Checkliste: `PROBEBETRIEB.md`.

## Version 0.9.0 – 27.12.2026

Lokale Ergebnisse und CI. GitHub Actions für den Commit `605a6e5`
([Lauf 52094352704](https://github.com/tomi-w80/VAMIREO.banking/actions/runs/52094352704)): Jobs backend, frontend, e2e
und images erfolgreich, darin 454 Backend-, 73 Oberflächen- und 30 Browsertests, Sicherung und Wiederherstellung sowie der
Trivy-Scan beider Images.

| Prüfung | Ergebnis |
|---|---|
| Backend: pytest mit PostgreSQL 17, Redis, ClamAV und Test-AD (Bank, AD, Windows-Anmeldung und E-Mail: **Simulation**) | in der CI 454 bestanden, keiner übersprungen; lokal alle in Teilen bestanden |
| davon Sicherheitstests (`test_security.py`) | 11 bestanden; über 150 Endpunkte wirklich mit falschen Rechten aufgerufen |
| ruff, ruff format, mypy (137 Dateien) | ohne Befund |
| Oberfläche: ESLint, Prettier, TypeScript, Build; Vitest | ohne Befund; 73 bestanden |
| `npm audit`; `pip-audit`; Lizenzen der Abhängigkeiten | ohne Befund; weiterhin eine begründete Ausnahme (CVE-2026-137940, siehe `ARCHITEKTUR.md` Abschnitt 7); alle Lizenzen mit der GPL v3 vereinbar |
| Browser im Compose-Stack: Playwright (Chromium) mit axe, hell, dunkel und 360 px Breite | 30 bestanden, darin alle 33 Seiten am nachgestellten Smartphone |
| OWASP ZAP gegen den lokalen Teststack: öffentliche Seiten, Schnittstelle als „Eltern“ (75 Adressen) und als „Systemadministration“ (31 Adressen) | keine echte Schwachstelle, siehe unten |
| Unabhängige Durchsicht des Quelltexts (durch eine zweite KI-Instanz, keine externe Prüfung) | kein Weg für Kind, Mitlesen oder Systemadministration zu fremden Konten; 3 mittlere und 9 geringe Befunde, alle behoben |
| Sicherung, Löschen von Buchungen, Belegen, Budgets, Zugängen und Dateien, Wiederherstellung | alles identisch; danach keine Sitzung und kein Zeitplan aktiv; Wiederherstellung 46 s |
| Adresse der Person hinter dem Reverse-Proxy | richtig übernommen, auch bei gefälschtem erstem Eintrag |
| Parallelbetrieb neben einem Fremdprojekt | bestanden |

**Tempo mit 200.000 Umsätzen in 10 Konten (B-X-07):**

| Aufruf | Dauer |
|---|---|
| Umsatzliste, erste und letzte Seite; ein Konto; Suche | 0,4 s und 0,5 s; 0,1 s; 0,3 s |
| Einnahmen und Ausgaben eines Jahres, über elf Jahre | 1,0 s, 0,8 s |
| Kategorien im Vergleich; Vermögensverlauf | 0,7 s; 0,1 s |
| Vorschau | 1,7 s (vorher 2,8 s) |
| CSV aller 200.000 Umsätze | 36 s, Übertragung beginnt sofort |

**OWASP ZAP:** Eine Meldung „Path Traversal“ (hohes Risiko, niedrige Sicherheit) ist ein Fehlalarm: Der Parameter `status` im
Versandprotokoll filtert nur eine Spalte der Datenbank und öffnet keine Datei. Die übrigen Meldungen sind reine Hinweise. Die
Scans lösten einen Serverfehler aus (Zeichen, die sich nicht speichern lassen); er führt jetzt zu einer verständlichen Meldung.
Ein erster Lauf als „Eltern“ zählt nicht, weil der gleichzeitige Verwaltungs-Scan die Sitzung beendet hatte. Er wurde allein und
mit nachweislich gültiger Sitzung wiederholt.

**Gefunden und behoben:** siehe `CHANGELOG.md` 0.9.0, Abschnitt „Sicherheit“. Außerdem waren vier Tabellen der Verwaltung nicht
per Tastatur rollbar.

**Abnahmetests:** AT-08 und AT-15 zusätzlich über jeden Endpunkt; AT-16 bestanden (in der CI auf einem leeren Rechner
installiert).

**Nicht ausgeführt:** Alles, was echte Geräte, Banken oder Daten braucht: AT-01 und AT-02, Installation als App, mehrseitige
Listen, Excel-Export und Monatsabrechnung der easybank an Originalen, echter E-Mail-Versand, echtes Active Directory, Prüfung mit
Vorleseprogramm. Checkliste: `PROBEBETRIEB.md`.

## Version 0.6.0 – 27.12.2026

Lokale Ergebnisse und CI. GitHub Actions für den Commit `879e1d1`
([Lauf 52078582276](https://github.com/tomi-w80/VAMIREO.banking/actions/runs/52078582276)): Jobs backend, frontend, e2e
und images erfolgreich, darin 440 Backend-, 71 Oberflächen- und 27 Browsertests, die Sicherung mit Belegen sowie der
Trivy-Scan beider Images.

| Prüfung | Ergebnis |
|---|---|
| Backend: pytest mit PostgreSQL 17, Redis, ClamAV und Test-AD (Bank, AD, Windows-Anmeldung und E-Mail: **Simulation**) | in der CI 440 bestanden, keiner übersprungen; lokal in Teilen, ohne die AD-Tests |
| davon neue Funktionen (`test_extras.py`, `test_schedule.py`) | 25 und 9 bestanden |
| ruff, ruff format, mypy (136 Dateien) | ohne Befund |
| Migration von 0.5.0 mit Bestandsdaten, `alembic check` | Konten, Buchungen und Teilbeträge unverändert |
| Oberfläche: ESLint, Prettier, TypeScript, Build; Vitest | ohne Befund; 71 bestanden |
| `npm audit`; `pip-audit` | ohne Befund; weiterhin eine begründete Ausnahme (CVE-2026-137940, siehe `ARCHITEKTUR.md` Abschnitt 7) |
| Browser im Compose-Stack: Playwright (Chromium) mit axe, hell, dunkel und 360 px Breite | 27 bestanden |
| Importordner im Compose-Stack: Dateien abgelegt, vom Dienst `worker` eingelesen | in der Vorschau, Hinweise vorhanden, Dateien verschoben |
| Sicherung, Löschen von Belegen, Vorlagen, Budgets, Zugängen, Buchungen und Dateien, Wiederherstellung | alles identisch; Wiederherstellung 43 s |
| Parallelbetrieb neben einem Fremdprojekt | bestanden |
| Tempo mit 100.000 Umsätzen in 12 Konten | Umsatzliste 0,2 s, nach Schlagwort 0,03 s, Gegenbuchungen 0,02 s, Gesamtexport 19 s |
| Seiten als Bild durchgesehen (hell, dunkel, Smartphone) | nach Korrekturen in Ordnung |

Für den lokalen Browsertest gelten dieselben Einschränkungen beim Bau der Images wie in 0.1.0.

**Gefunden und behoben:** Der Gesamtexport der Eltern enthielt persönliche Budgets und Hinweise der Kinder, obwohl die
Anwendung sie als nur für das Kind sichtbar bezeichnet. Auf dem Smartphone ragte „Berichtigen“ in der Importvorschau über
den Rand.

**Abnahmetests:** AT-08 auch für Schlagwörter, Belege, Vorlagen und Gesamtexport bestanden.

**Nicht ausgeführt:** Importordner auf einer echten Netzwerkfreigabe, Berichtigen an echten Kontoauszügen, AT-01 und AT-02
(echte Banken), Excel-Export und Monatsabrechnung der easybank an Originalen, echter Versand der Hinweise per E-Mail, echtes
Active Directory, Installation als App, OWASP ZAP.

## Version 0.5.0 – 26.12.2026

Lokale Ergebnisse und CI. GitHub Actions für den Commit `7b05fdd`
([Lauf 52011629924](https://github.com/tomi-w80/VAMIREO.banking/actions/runs/52011629924)): Jobs backend, frontend, e2e
und images erfolgreich, darin 406 Backend-, 68 Oberflächen- und 23 Browsertests sowie der Trivy-Scan beider Images.

| Prüfung | Ergebnis |
|---|---|
| Backend: pytest mit PostgreSQL 17, Redis, ClamAV und Test-AD (Bank, AD, Windows-Anmeldung und E-Mail: **Simulation**) | lokal 405 bestanden, keiner übersprungen; nach der letzten Änderung am PDF lokal nur die betroffenen Tests, in der CI alle 406 bestanden |
| davon Auswertungen, Budgets, Vorschau, Export und Hinweise (`test_reports.py`, `test_reports_rules.py`) | 23 und 21 bestanden |
| ruff, ruff format, mypy (128 Dateien) | ohne Befund |
| Migration von 0.4.0 mit Bestandsdaten, `alembic check` | Konten und Buchungen unverändert, neues Recht für Eltern und Kind vergeben |
| Oberfläche: ESLint, Prettier, TypeScript, Build; Vitest | ohne Befund; 68 bestanden |
| `npm audit`; `pip-audit` | ohne Befund; eine begründete Ausnahme (CVE-2026-137940, siehe `ARCHITEKTUR.md` Abschnitt 7) |
| Browser im Compose-Stack: Playwright (Chromium) mit axe, hell, dunkel und 360 px Breite | 23 bestanden |
| Sicherung, Löschen von Budgets, Zugängen, Buchungen und Dateien, Wiederherstellung | alles identisch; Wiederherstellung 43 s |
| Parallelbetrieb neben einem Fremdprojekt | bestanden |
| Tempo mit 100.000 Umsätzen in 12 Konten | Auswertungen 0,1 bis 0,5 s, Vorschau 1,5 s, PDF 0,2 s, CSV aller Umsätze 16 s |
| PDF und Seiten als Bild durchgesehen (hell, dunkel, Smartphone) | nach Korrekturen in Ordnung |

Für den lokalen Browsertest gelten dieselben Einschränkungen beim Bau der Images wie in 0.1.0.

**Gefunden und behoben:** Schnelle Mehrfachauswahl von Konten konnte Klicks verlieren. Unterkategorien fehlten in der
Auswahl für Budgets, wenn ihre Hauptkategorie schon eines hatte. Zwei Verweise auf der Startseite waren für Vorleseprogramme
falsch benannt.

**Abnahmetests:** AT-08 und AT-11 auch für Auswertungen, Budgets, Vorschau und Export bestanden.

**Nicht ausgeführt:** Auswertungen an echten Kontodaten, echter Versand der Hinweise per E-Mail, AT-01 und AT-02 (echte
Banken), Excel-Export und Monatsabrechnung der easybank an Originalen, echtes Active Directory, Installation als App,
OWASP ZAP.

## Version 0.4.0 – 26.12.2026

Lokale Ergebnisse. Zusätzlich ist die CI für Commit `ea23f0b` vollständig grün
([Lauf 51986223585](https://github.com/tomi-w80/VAMIREO.banking/actions/runs/51986223585)): Jobs backend, frontend, e2e
und images, darin Bau der ausgelieferten Images, Trivy, Sicherung mit Bankzugängen und Parallelbetrieb.

**Es wurde keine echte Bank abgerufen.** Alle Bankabrufe sind **Simulation**: der FinTS-Adapter gegen
einen nachgestellten FinTS-Server, Ablauf und Oberfläche gegen die Simulationsbank.

| Prüfung | Ergebnis |
|---|---|
| Backend: pytest mit PostgreSQL 17, Redis, ClamAV und Test-AD (Bank, AD, Windows-Anmeldung und E-Mail: **Simulation**) | 362 bestanden, keiner übersprungen |
| davon Bankabruf (`test_bank.py`), FinTS-Adapter (`test_fints_adapter.py`) | 30 und 19 bestanden |
| ruff, ruff format, mypy (116 Dateien) | ohne Befund |
| Migration von 0.3.0 mit Bestandsdaten, `alembic check` | Konten und Buchungen unverändert, neue Rechte vergeben, Banken angelegt |
| Oberfläche: ESLint, Prettier, TypeScript, Build; Vitest | ohne Befund; 62 bestanden |
| `npm audit`, `pip-audit` (Abhängigkeiten der Anwendung) | ohne Befund |
| Browser im Compose-Stack: Playwright (Chromium) mit axe, hell, dunkel und 360 px Breite | 20 bestanden |
| Testabruf im Terminal im Container `bank` (**Simulation**) | vier Konten gelesen, Ausgabe ohne Kennung, PIN, Namen und Beträge |
| Sicherung, Löschen von Zugängen, Buchungen und Dateien, Wiederherstellung | Zugänge mit gespeicherter PIN, Buchungen, Teilbeträge, Umbuchungen und Dateien identisch; Wiederherstellung 43 s |
| Parallelbetrieb neben einem Fremdprojekt | bestanden |

Für den lokalen Browsertest gelten dieselben Einschränkungen beim Bau der Images wie in 0.1.0.

**Abnahmetests:** AT-03, AT-04, AT-05 und AT-18 mit Simulation bestanden; AT-08 auch für Bankzugänge bestanden.

**Nicht ausgeführt:** AT-01 (Harzer Volksbank) und AT-02 (Postbank). Sie brauchen die FinTS-Produktnummer und laufen beim
Auftraggeber. Ebenso offen: Excel-Export und Monatsabrechnung der easybank an Originalen, echtes Active Directory,
Installation als App, OWASP ZAP.

## Version 0.3.0 – 26.12.2026

Lokale Ergebnisse. Zusätzlich ist die CI für Commit `436a4c7` vollständig grün
([Lauf 51970842155](https://github.com/tomi-w80/VAMIREO.banking/actions/runs/51970842155)): Jobs backend, frontend, e2e
und images, darin Bau der ausgelieferten Images, Trivy, Sicherung mit Teilbeträgen und Umbuchungen sowie
Parallelbetrieb.

| Prüfung | Ergebnis |
|---|---|
| Backend: pytest mit PostgreSQL 17, ClamAV und Test-AD (AD, Windows-Anmeldung und E-Mail: **Simulation**) | 308 bestanden, keiner übersprungen |
| davon Kategorien, Regeln und Umbuchungen (`test_assignment.py`) | 39 bestanden |
| ruff, ruff format, mypy (100 Dateien) | ohne Befund |
| Migration von 0.2.0 mit 500 Buchungen, `alembic check` | Buchungen unverändert, je ein richtiger Teilbetrag, neue Rechte vergeben |
| Oberfläche: ESLint, Prettier, TypeScript, Build; Vitest | ohne Befund; 58 bestanden |
| `npm audit`, `pip-audit` (Abhängigkeiten der Anwendung) | ohne Befund |
| Browser im Compose-Stack: Playwright (Chromium) mit axe, hell, dunkel und 360 px Breite | 16 bestanden |
| Sicherung, Veränderung, Wiederherstellung | Buchungen, Teilbeträge und Umbuchungen identisch; Wiederherstellung 43 s |
| Parallelbetrieb neben einem Fremdprojekt | bestanden |
| Tempo mit 20.000 Umsätzen | Liste 0,1 s, offene Aufgaben 0,1 s, Regel testen 1,6 s; Import mit 31 Regeln: Vorschau 6 s, Übernahme 17 s |

Für den lokalen Browsertest gelten dieselben Einschränkungen beim Bau der Images wie in 0.1.0.

**Gefunden und behoben:** Mit Regeln dauerte die Übernahme von 20.000 Umsätzen 25 s, weil jede Buchung zweimal
geschrieben wurde. Danach wurden die Tests zu Buchungen, Import und Zuordnung wiederholt.

**Beobachtet:** Haben sehr viele Buchungen denselben Betrag (künstlicher Bestand mit nur 400 verschiedenen Beträgen in
20.000 Umsätzen), dauert die Suche nach Umbuchungen rund 6 s.

**Abnahmetests:** AT-10, AT-11, AT-12 und AT-14 bestanden; AT-08 auch für Umbuchungen und Regeln bestanden.

**Nicht ausgeführt:** Umbuchungen an echten Kontoauszügen, Excel-Export und Monatsabrechnung der easybank an Originalen,
echte Bankabrufe, echtes Active Directory, Installation als App, OWASP ZAP.

## Version 0.2.0 – 26.12.2026

Lokale Ergebnisse. Zusätzlich ist die CI für Commit `ffb77dc` vollständig grün
([Lauf 51961635626](https://github.com/tomi-w80/VAMIREO.banking/actions/runs/51961635626)): Jobs backend, frontend, e2e
und images, darin Bau der ausgelieferten Images, Trivy, Sicherung mit Buchungen und Parallelbetrieb.

| Prüfung | Ergebnis |
|---|---|
| Backend: pytest mit PostgreSQL 17, ClamAV und Test-AD (AD, Windows-Anmeldung und E-Mail: **Simulation**) | 268 bestanden, keiner übersprungen |
| davon Buchungen und Import (`test_transactions.py`), Dateien lesen (`test_statements.py`) | 27 und 43 bestanden |
| ruff, ruff format, mypy (94 Dateien) | ohne Befund |
| Migration von 0.1.0, `alembic check` | ohne Abweichung |
| Oberfläche: ESLint, Prettier, TypeScript; Vitest | ohne Befund; 49 bestanden |
| `npm audit`, `pip-audit` (Abhängigkeiten der Anwendung) | ohne Befund |
| Browser im Compose-Stack: Playwright (Chromium) mit axe, hell, dunkel und 360 px Breite | 12 bestanden |
| Sicherung, Löschen der Buchungen und Dateien, Wiederherstellung | Konten, Buchungen und Dateien identisch; Wiederherstellung 42 s |
| Parallelbetrieb neben einem Fremdprojekt | bestanden |
| Tempo mit 20.000 Umsätzen in einer Datei | Vorschau 6 s, Übernahme 9 s, Suche 0,1 s |

Für den lokalen Browsertest gelten dieselben Einschränkungen beim Bau der Images wie in 0.1.0.

**easybank:** Das Leseprofil wurde an einer Original-Transaktionsansicht des Auftraggebers geprüft (eine Seite, sechs
Umsätze, alle Angaben vollständig). Die Datei ist nicht Teil des Repositorys; die automatischen Tests verwenden eine
frei erfundene PDF-Datei im gleichen Aufbau.

**Abnahmetests:** AT-07 und AT-13 bestanden; AT-08 auch für Umsätze und Importe bestanden; AT-06 teilweise (zwei
Transaktionsansichten nacheinander ohne Dubletten, noch keine Monatsabrechnung).

**Nicht ausgeführt:** Excel-Export und Monatsabrechnung der easybank an Originalen, mehrseitige Originale, echte Kontoauszüge anderer Banken, echte Bankabrufe, echtes Active Directory, Installation als App, OWASP ZAP.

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
