# Testplan – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 30.12.2026, Version 0.10.0 |
| Grundlagen | VAMIREO.sys Abschnitt 13 (TA-T01–T03), Pflichtenheft Abschnitt 15 (AT-01 bis AT-18) |
| Ergebnisse | `TESTREPORT.md` |

## 1. Grundsätze

- Ausschließlich **fiktive Daten** (B-X-05): Namen wie „Erika Mustermann“, Adressen unter `example.invalid`, Beispiel-IBANs aus öffentlichen Dokumentationen, künstliche CSV-Dateien.
- Tests gegen Test-AD (Samba), lokalen SMTP-Testserver, Mailpit, den nachgestellten FinTS-Server und die Simulationsbank heißen **Simulation** und werden im Testreport so gekennzeichnet (TA-T03, V-F-08).
- Nicht ausgeführte Tests gelten nie als bestanden; übersprungene Tests werden mit Grund aufgeführt.
- Echte Banktests (AT-01, AT-02) führt nur der Auftraggeber auf seinem Server aus, nur lesend und ohne Protokollierung von PIN und TAN.

## 2. Testebenen und Werkzeuge

| Ebene | Werkzeug | Ort | Umgebung |
|---|---|---|---|
| Unit | pytest | `backend/tests/unit` | ohne Dienste bzw. mit Test-DB |
| API | pytest + FastAPI-TestClient | `backend/tests/api` | PostgreSQL 17, eigene Datenbank je Lauf, eingeschränkte Anwendungsrolle |
| Integration LDAP/Kerberos | pytest + ldap3 / gssapi | `backend/tests/ldap` | Samba-AD-Testcontainer mit Test-CA und KDC (**Simulation**) |
| E-Mail | pytest | `backend/tests/api/test_mail.py`, `test_release_notes.py` | lokaler SMTP-Testserver (aiosmtpd) mit Test-CA (**Simulation**) |
| Frontend-Unit | Vitest | `frontend/src/**/*.test.ts` | jsdom |
| Kontrast | Vitest | `frontend/src/styles/contrast.test.ts` | liest `tokens.css` |
| End-to-End und Barrierefreiheit | Playwright (Chromium) mit axe (WCAG 2.2 A/AA) | `e2e/tests` | vollständiger Stack (CI: Compose mit Test-AD und Mailpit) |
| Parallelbetrieb | `scripts/check-parallel.sh` | CI-Job `e2e` | Compose-Stack plus Fremdprojekt |
| Statische Prüfung | ruff, mypy, ESLint, tsc | – | – |
| Abhängigkeiten / Images | pip-audit, npm audit, Trivy | CI | – |
| Schwachstellenscan | OWASP ZAP | von Hand vor jeder Freigabe (TA-X07, Abschnitt 10) | laufender Stack |

**Rechteabdeckungstest** (`tests/api/test_policy_coverage.py`): Jeder interne Endpunkt muss eine Prüfung aus
`app/authz` tragen; Verwaltungsendpunkte verlangen Systemrechte. Ein neuer Endpunkt ohne Prüfung lässt den Test
fehlschlagen. **Navigationstest** (`nav.test.ts`): jede Route der Navigation existiert mit demselben Recht (TA-N06).

## 3. Testumgebung

### 3.1 Backend

```bash
docker compose -f compose.dev.yaml up -d db test-ad
```

```bash
cd backend && pip install -e ".[dev]" && pytest -q -rs
```

- `BANKING_TEST_DB_ADMIN_URL` zeigt auf einen PostgreSQL-Superuser (Standard `postgresql+psycopg://postgres:postgres@127.0.0.1:15432/postgres`).
- `BANKING_TEST_REQUIRE_LDAP=1` lässt LDAP-Tests fehlschlagen statt sie zu überspringen (CI).
- Für die Kerberos-Tests muss die Keytab des Test-AD unter `deploy/test-ad/certs/http.keytab` liegen (wird vom Testcontainer erzeugt; nicht versioniert).
- Fiktive AD-Konten: `erika.musterfrau`, `lena.beispiel`, `ohne.gruppe`, `gesperrt.konto`, `verschachtelt.konto`.

### 3.2 End-to-End

```bash
docker compose -f compose.yaml -f compose.test.yaml up -d --wait
```

```bash
docker compose -f compose.yaml -f compose.test.yaml exec -T backend banking-cli create-admin --username admin --first-name Test --last-name Administrator --password-stdin
```

```bash
cd e2e && npm ci && E2E_ADMIN_PASSWORD='<Passwort>' npx playwright test --trace off
```

- Die Suite braucht einen **leeren** Stack und einen Administrator ohne eingerichtete Zwei-Faktor-Anmeldung; sie richtet diese selbst ein.
- `E2E_BASE_URL` (Standard `http://127.0.0.1:8491`).

### 3.3 Parallelbetrieb

```bash
scripts/check-parallel.sh -f compose.yaml -f compose.test.yaml
```

## 4. Tests der Phase 0.1

| Bereich | Tests | Anforderungen |
|---|---|---|
| Konten und Freigaben | `tests/api/test_accounts.py` | B-R-02 bis B-R-08, B-K-02, B-K-03, B-K-05 bis B-K-07, AT-08, AT-09, AT-15 |
| Anmeldung und Zwei-Faktor | `test_auth_local.py`, `test_smoke.py` | B-X-02, AT-17, TA-P02, TA-P06, TA-R01, TA-R02, TA-A02 |
| Rechte und Administration | `test_authorization.py`, `test_admin.py`, `test_policy_coverage.py` | TA-A03, TA-A04, TA-P01, TA-R03, TA-S02 |
| Anmeldung mit Fingerabdruck | `test_passkeys.py` mit nachgebildetem Gerät (`tests/authenticator.py`), `passkey.test.ts`, Browsertest mit virtuellem Sensor (**Simulation**) | B-X-08, B-X-02, TA-P02, TA-P03 |
| AD und Windows-Anmeldung | `tests/ldap/*` (**Simulation**) | TA-L01–L09, TA-SSO19–26, AT-17 |
| E-Mail, Update-Mitteilung | `test_mail.py`, `test_release_notes.py` (**Simulation**) | TA-M01–M07 |
| Beträge und IBAN | `money.test.ts`, `tests/unit/test_iban.py` | B-K-03, B-K-06 |
| Navigation, Info, Kontrast | `nav.test.ts`, `info.test.ts`, `contrast.test.ts` | B-UI-01, B-UI-02, TA-N06, TA-F02 |
| Ende-zu-Ende mit axe, hell, dunkel und 360 px | `e2e/tests/grundausstattung.spec.ts` | B-UI-03, B-R-06, B-R-08, TA-G08, TA-D02 |
| Sicherung und Wiederherstellung | CI-Job `e2e` | B-X-04, TA-B05, TA-B06, Teil von AT-16 |

## 5. Tests der Phase 0.2

| Bereich | Tests | Anforderungen |
|---|---|---|
| Dateien lesen und schädliche Dateien abweisen | `tests/unit/test_statements.py` | B-I-02, B-I-10, B-I-20, B-I-23, B-I-41 bis B-I-45, B-I-47, TA-X02 |
| Buchungen, Abgleich, Übernahme, Rücknahme, Rechte | `tests/api/test_transactions.py` | B-I-01 bis B-I-05, B-I-11, B-I-21, B-I-24, B-I-30 bis B-I-32, B-M-02, AT-07, AT-08, AT-13, Teil von AT-06 |
| Virenprüfung mit EICAR und ohne Scanner | `test_infected_file_is_rejected`, `test_scanner_unavailable_stores_nothing` | B-I-04, TA-X02 |
| Ende-zu-Ende mit axe, dunkel und 360 px | `e2e/tests/grundausstattung.spec.ts` | B-I-01, B-I-05, B-I-10, B-I-24, B-I-31 |

Die übrigen API-Tests zum Import nehmen das Ergebnis des Virenscanners als „sauber“ an. Künstliche Auszüge stehen in
`backend/tests/statements`; die easybank-PDF ist einem
Original des Auftraggebers nachgebildet, die Excel-Datei nur der Beschreibung im Pflichtenheft.

## 6. Tests der Phase 0.3

| Bereich | Tests | Anforderungen |
|---|---|---|
| Kategorien, Aufteilung, Regeln, Umbuchungen, Sichtbarkeit | `tests/api/test_assignment.py` | B-U-01 bis B-U-08, B-C-01 bis B-C-08, AT-08, AT-10, AT-11, AT-12, AT-14 |
| Aufteilen, Regel aus Buchung, Kategorienauswahl | `parts.test.ts`, `rules.test.ts`, `categories.test.ts` | B-C-03, B-C-04, B-C-07 |
| Ende-zu-Ende mit axe, dunkel und 360 px | `e2e/tests/grundausstattung.spec.ts` | B-UI-03, B-UI-04, B-U-02, B-U-05, B-U-07, B-C-02 bis B-C-05, B-C-07 |
| Sicherung mit Teilbeträgen und Umbuchungen | CI-Job `e2e` | Teil von AT-16 |

## 7. Tests der Phase 0.4

Alle Banktests sind **Simulation**. Es gibt zwei Ebenen: Der FinTS-Adapter spricht mit einem nachgestellten FinTS-Server
(`tests/fints_server.py`), der die Nachrichten von python-fints wirklich liest und beantwortet. Ablauf und Oberfläche
laufen gegen die Simulationsbank.

| Bereich | Tests | Anforderungen |
|---|---|---|
| FinTS-Adapter: Konten, Salden, Umsätze, Freigabe, TAN, Fehler, nur lesend | `tests/unit/test_fints_adapter.py` | B-F-01 bis B-F-03, B-F-07, B-F-08, B-F-11, B-F-14 |
| Einrichtung, Zuordnung, Abruf, Zeitplan, Hinweise, Rechte | `tests/api/test_bank.py` | B-F-02 bis B-F-15, B-K-01, B-K-04 bis B-K-06, B-R-05, B-N-01, AT-03, AT-04, AT-05, AT-18 |
| Rückfragen über Redis | `tests/unit/test_bank_channel.py` (`BANKING_TEST_REDIS_URL`) | B-F-07, B-F-09 |
| Testabruf im Terminal | `tests/unit/test_bank_probe.py` | B-F-09, B-F-13 |
| Ende-zu-Ende mit axe und 360 px | `e2e/tests/grundausstattung.spec.ts` | B-F-02 bis B-F-08, B-F-15, TA-K04, AT-08 |
| Sicherung mit Bankzugängen | CI-Job `e2e` | B-X-04 |

## 8. Tests der Phase 0.5

| Bereich | Tests | Anforderungen |
|---|---|---|
| Zeiträume, wiederkehrende Zahlungen, CSV, Achsen | `tests/unit/test_reports_rules.py` | B-A-01, B-A-05, B-A-07 |
| Auswertungen, Export, Budgets, Vorschau, Hinweise, Sicht des Kindes | `tests/api/test_reports.py` | B-A-01 bis B-A-07, B-N-02, B-I-07, AT-08, AT-11 |
| Zeiträume und Adressen der Oberfläche | `frontend/src/pages/reports/period.test.ts` | B-A-01, B-UI-03 |
| Ende-zu-Ende mit axe und 360 px | `e2e/tests/grundausstattung.spec.ts` | B-A-01 bis B-A-07, B-N-02, B-UI-02, B-UI-03, AT-08 |
| Sicherung mit Budgets und Hinweisen | CI-Job `e2e` | B-X-04 |

## 9. Tests der Phase 0.6

| Bereich | Tests | Anforderungen |
|---|---|---|
| Berichtigen, Schlagwörter, Belege, Sammelbuchungen, Vorlagen, Kassensturz, Importordner, Gesamtexport | `tests/api/test_extras.py` | B-I-06, B-I-22, B-I-33, B-I-34, B-U-09, B-C-09, B-C-10, B-M-03, B-N-01, AT-08 |
| Termine der Vorlagen | `tests/unit/test_schedule.py` | B-I-33 |
| Eingabe von Schlagwörtern, Differenz der Sammelbuchung | `frontend/src/components/TagField.test.tsx`, `tags.test.ts`, `frontend/src/pages/transactions/collective.test.ts` | B-C-09, B-U-09, TA-K04 |
| Ende-zu-Ende mit PDF-Ansicht, axe und 360 px | `e2e/tests/grundausstattung.spec.ts` | wie oben |
| Sicherung mit Belegen und Vorlagen | CI-Job `e2e` | B-X-04 |

## 10. Tests der Phase 0.9

| Bereich | Tests | Anforderungen |
|---|---|---|
| Jeder interne Endpunkt ohne Anmeldung, ohne CSRF-Kennung, ohne Rolle, nur mit Verwaltungs- und nur mit Leserechten | `tests/api/test_security.py` | TA-X07, TA-A04, AT-08, AT-15 |
| Befunde der Sicherheitsdurchsicht | `test_security.py`, `test_bank.py` | B-R-03, B-R-06, B-U-07, B-F-09, B-I-06, B-M-03, TA-X02, TA-X05 |
| Wiederherstellung hält Abrufe, Sitzungen und E-Mails an | `test_restore_stops_what_would_continue_by_itself`; CI-Job `e2e` | B-X-04, AT-16 |
| Alle Seiten am nachgestellten Smartphone: axe hell und dunkel, 360 px, Ziele ab 44 × 44 px | `e2e/tests/grundausstattung.spec.ts` | TA-D02, TA-G08, B-UI-01 |
| Navigation einklappen, Hilfe zur Seite, Sicherheits-Header | ebenda, `help.test.ts` | TA-N04, TA-H07, TA-X01 |
| Lizenzen der Abhängigkeiten | `scripts/licenses.py` in der CI | TA-G11 |
| Tempo mit 200.000 Umsätzen | Messung von Hand | B-X-07 |

**OWASP ZAP:** drei Läufe gegen den eigenen Teststack mit fiktiven Daten, nie gegen fremde Systeme: öffentliche Seiten über den
Proxy sowie die Schnittstelle nach ihrer OpenAPI-Beschreibung, einmal mit der Rolle „Eltern“, einmal mit
„Systemadministration“. Anmeldeadressen sind ausgenommen, weil deren Sperre den Scan beendet. Bewertet werden alle
Meldungen und alle Serverfehler im Protokoll.

## 11. Spätere Phasen

| Phase | Tests |
|---|---|
| 0.2.x | AT-06 vollständig |
| 0.4.x | AT-01 und AT-02 echt durch den Auftraggeber, danach AT-03 bis AT-05 an beiden Banken wiederholen |
| vor 1.0 | Prüfungen des Haushalts nach `PROBEBETRIEB.md` |
