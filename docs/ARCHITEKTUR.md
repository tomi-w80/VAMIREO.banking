# Architektur – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 30.12.2026, Version 0.10.0 |
| Verbindliche Vorgabe | [VAMIREO.sys – Technische Anforderungen](https://github.com/tomi-w80/VAMIREO.sys/blob/main/TECHNISCHE_ANFORDERUNGEN_VAMIREO.md), Fassung 1.3 |
| Entscheidungen | `docs/adr/` (0001 Bankanbindung – vorgeschlagen, 0002 Herkunft der Grundausstattung, 0003 Ablauf des Bankabrufs) |

Dieses Dokument beschreibt nur den Aufbau von VAMIREO.banking und die **Abweichungen** von der Systemvorgabe.
Was dort steht, wird hier nicht wiederholt.

## 1. Grundsätze

- Ein Haushalt je Installation (B-R-01).
- Fachlogik im Backend; die Oberfläche zeigt nur an, was der Server erlaubt (TA-R03).
- Originaldaten (Importzeilen, Bankumsätze) bleiben unverändert; eigene Angaben, Kategorien und Umbuchungen liegen getrennt daneben.
- Geldbeträge als `Decimal`/`numeric(14,2)`, in der Schnittstelle als Text, nie als Gleitkommazahl (B-K-06).
- Zeitpunkte in UTC (`timestamptz`), Fachdaten (Buchungstag, Datum des Anfangssaldos) als `date` in Europe/Berlin (TA-G06).
- Wiederholbare Hintergrundaufträge sind idempotent: Eindeutigkeitsschlüssel in der Datenbank statt Prüfung im Code.

## 2. Technologie

| Bereich | Technik |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Datenbank | PostgreSQL 17 |
| Hintergrundaufträge | Celery mit Redis als Broker; Zeitplan über `scheduler` (Celery beat) |
| Oberfläche | React 19, TypeScript, Vite, TanStack Query; Systemschrift, keine externen Dateien |
| Proxy | nginx (CSP `default-src 'self'`, HSTS, Rate-Limits) |
| PDF-Ausgabe | ReportLab (BSD) mit der beiliegenden Schrift DejaVu Sans; Diagramme als Vektorgrafik |
| Virenprüfung | ClamAV (`clamd`, INSTREAM über das interne Netz) |
| Anmeldung | lokal (Argon2id, TOTP), LDAP/AD (LDAPS/StartTLS), Windows-Anmeldung (Kerberos/SPNEGO), Passkeys (WebAuthn, Bibliothek `webauthn`) |
| Tests | pytest (echte PostgreSQL), Vitest, Playwright mit axe |
| Bankanbindung | eigene Schnittstelle mit python-fints und Simulationsbank (ADR 0001, 0003); an echten Banken noch nicht geprüft |

## 3. Container und Netze

```mermaid
flowchart LR
  U[Browser / App] -->|HTTPS über Reverse-Proxy| P[proxy<br/>nginx]
  subgraph edge
    P
  end
  P --> B[backend]
  subgraph internal
    B --> DB[(db<br/>PostgreSQL)]
    B --> R[(redis)]
    W[worker] --> DB
    W --> R
    K[bank] --> DB
    K --> R
    S[scheduler] --> R
    B --> C[clamav]
    W --> C
  end
  B -->|egress: LDAP, SMTP| X[AD / Mailserver]
  W -->|egress: SMTP| X
  K -->|egress: HTTPS, FinTS| Y[Banken]
```

| Dienst | Aufgabe | Netze |
|---|---|---|
| `proxy` | einziger veröffentlichter Port (Standard 8491), statische Dateien, Weiterleitung `/api/` | edge |
| `migrate` | Alembic-Migrationen vor dem Start | internal |
| `backend` | API | edge, internal, egress |
| `worker` | Mailversand, LDAP-Nachprüfung, Bereinigung | internal, egress |
| `bank` | Bankabrufe; einziger Dienst mit Verbindung zu Banken | internal, egress |
| `scheduler` | Zeitplan | internal |
| `db`, `redis` | ohne veröffentlichten Port (TA-B01) | internal |
| `clamav` | Virenprüfung; Signaturaktualisierung über eigenes Netz | internal, clamav_update |

Der Dienst `bank` verbindet sich nur mit den Adressen der Bankenliste. Scheitert python-fints an einer der Banken, kommt ein interner Dienst mit HBCI4Java ohne veröffentlichten Port hinzu (ADR 0001).

Testergänzungen (`compose.test.yaml`): `mailpit` (SMTP-Simulation), `test-ad` (Samba-AD mit Kerberos, Simulation).

## 4. Backend

```text
backend/app/
├── api/internal/        Router (dünn): auth, accounts, transactions (mit Import), assignment (Kategorien, Regeln,
│                        Umbuchungen), bank (Zugänge, Abruf), reports (Auswertungen, Budgets, Vorschau), notifications, admin/*
├── authn/               Anmeldung, Sitzungen, CSRF
├── authz/               Rechtekatalog, Principal, Sichtbarkeit der Konten (accounts.py)
├── banking/             Schnittstelle zur Bank: base.py, fints_adapter.py, simulation.py, channel.py (Rückfragen),
│                        probe.py (Testabruf im Terminal)
├── domain/              reine Fachfunktionen ohne Datenbank: iban.py, statement_files.py (Dateityp),
│                        bank_statements.py (CAMT, MT940), statement_tables.py (CSV, Excel, easybank-PDF),
│                        pdf_tables.py (PDF-Tabellen, eigener Prozess), periods.py (Zeiträume), recurring.py
│                        (wiederkehrende Zahlungen), schedule.py (Termine der Vorlagen)
├── services/            Anwendungslogik: bank_* (Zugänge, Abruf, Verbuchung, Hinweise), accounts, transactions, imports, categories, rules, transfers, reports, budgets, forecast, exports und pdf (Ausgabe), alerts und notices (Hinweise), tags, receipts (Belege), collective (Sammelbuchungen), cash (Kassensturz), booking_templates (Vorlagen), inbox (Importordner), household_export (Gesamtexport), files (Ablage), outbox (queue_mail), organization, settings, ldap …
├── models/              SQLAlchemy-Modelle (siehe DATENMODELL.md)
├── workers/             Celery-Aufgaben und Zeitplan
└── cli.py               banking-cli (create-admin, Bereinigung)
```

- **Rechteprüfung:** Jeder interne Endpunkt hängt an `require(...)` aus `app/authz`; `tests/api/test_policy_coverage.py` schlägt fehl, wenn ein Endpunkt ohne Prüfung hinzukommt.
- **Sichtbarkeit der Konten:** Alle Zugriffe laufen über `visible_accounts` und `account_or_404` in `app/authz/accounts.py`. Dort werden Rolle und Freigabe zusammengeführt; nicht sichtbare Konten liefern dieselbe Antwort wie nicht vorhandene (B-R-06). Umsätze und Importe bauen auf derselben Abfrage auf, Auswertungen, Budgets, Vorschau und Exporte ebenso.
- **Dateiimport:** Typ nach Inhalt erkennen → Virenprüfung im Arbeitsspeicher → lesen → Vorschau in der Datenbank, Datei verschlüsselt ablegen. Eine Datei mit Virenfund wird **abgewiesen und nicht aufbewahrt**; eine Quarantäne entfällt deshalb. XML ohne DTD und Entitäten (`defusedxml`), Excel nur Werte, ZIP und Tabellen mit Größengrenzen. PDF liest ein eigener Prozess ohne Umgebungsvariablen, mit höchstens 40 Sekunden, 512 MB und 200 Seiten.
- **Importordner:** `services/inbox.py` läuft jede Minute im Dienst `worker` und nutzt denselben Weg wie das Hochladen, einschließlich Virenprüfung, mit den aktuellen Rechten der Person, die den Ordner eingerichtet hat. Verknüpfungen werden nie verfolgt, Ordnernamen sind auf `a–z`, Ziffern, `-` und `_` begrenzt. Ohne Rückfrage gebucht wird nur bei vollständig lesbarer Datei und stimmigem Saldo.
- **Berichtigen:** Die gelesenen Werte bleiben in `statement_import_rows.original` und an der Buchung in `corrected` stehen (B-I-22).
- **Belege:** gleiche Prüfungen wie beim Dateiimport, verschlüsselt unter `receipts/<ID>.enc`. Ausgeliefert werden sie nur an Personen, die das Konto sehen, mit festem Dateityp und `nosniff`.
- **Gesamtexport:** `services/household_export.py` schreibt die ZIP-Datei während des Herunterladens mit einheitlichem Datenstand; auf dem Server entsteht keine Datei. Zugangsdaten, Passwörter und persönliche Budgets anderer Personen fehlen.
- **Umbuchungen:** `services/transfers.py` erkennt Paare über alle Konten des Haushalts, in dieser Reihenfolge: erwartete Gegenbuchung, IBAN eines eigenen Kontos, Regel mit Gegenkonto. Änderungen laufen über eine Sperre nacheinander. Was eine Person davon erfährt, entscheidet allein die Ausgabe (`to_out` in `services/transactions.py`): Ist eines der Konten für sie nicht sichtbar, fehlt jeder Hinweis (B-U-07).
- **Regeln:** `services/rules.py` wendet Regeln beim Erfassen und nach einem Import an. Die erste passende entscheidet; Zuordnungen von Hand und aufgeteilte Buchungen bleiben unberührt (B-C-06).
- **Auswertungen:** `services/reports.py` rechnet in der Datenbank mit denselben Zählregeln wie die Umsatzliste. Jede Zahl lässt sich dadurch als gefilterte Liste öffnen; ein Test vergleicht beides auf den Cent.
- **Export:** `services/exports.py` erzeugt aus einer Auswertung ein Dokument, das als CSV oder PDF ausgegeben wird. CSV-Zellen, die mit einem Formelzeichen beginnen, erhalten ein Hochkomma.
- **Hinweise:** `services/alerts.py` prüft alle fünf Minuten im Zeitplan. Jeder Hinweis erscheint einmal; Texte nennen weder Konto noch Betrag.
- **Bankabruf:** `services/bank_sync.py` führt einen Abruf durch (ADR 0003). Verbucht wird je Konto in einer eigenen Transaktion, damit ein Fehler die übrigen Konten nicht aufhält. Umsätze durchlaufen denselben Abgleich wie importierte Dateien. Fehlertexte der Bibliothek werden nie protokolliert, nur Art und Rückmeldecode.
- **Anmeldung:** Eine Sitzung durchläuft Stufen (Code eingeben → Passwort ändern → Zwei-Faktor einrichten → vollständig). Vor der letzten Stufe liefert der Server keine Rechte und keine Daten (B-X-02).
- **Passkeys** (`services/passkeys.py`, B-X-08): Adresse und Domäne stammen aus der Einstellung, nie aus dem Kopf der Anfrage. Aufgaben (Challenges) tragen Zweck, Ablauf (5 Minuten) und Prüfwert in sich; ohne Anmeldung entsteht so kein Datenbankeintrag, und eine eingelöste gilt nicht noch einmal. Das Gerät muss die Person prüfen. `sessions.passkey_id` kennzeichnet solche Sitzungen, sie erhalten nie Verwaltungsrechte (`authz/principal.py`).
- **E-Mail:** transaktionale Outbox (`email_messages`); fachliche Module rufen nur `queue_mail(template_key, recipient, context, related, idempotency_key)` auf (TA-M04).

## 5. Oberfläche

```text
frontend/src/
├── components/          gemeinsame Bausteine, darunter PdfView.tsx (PDF-Ansicht) und TagField.tsx (Schlagwörter)
├── components/shell/    Kopfzeile, Navigation (nav.ts ist die Konfiguration), Theme
├── pages/               Übersicht, Benutzereinstellungen, Benachrichtigungen
├── pages/accounts/      Kontenliste, Kontoformular, Freigaben
├── pages/transactions/  Umsatzliste, Buchung erfassen und ansehen, Belege, Sammelbuchung, Vorlagen
├── pages/assignment/    Kategorien, Regeln, Umbuchungen
├── pages/reports/       Auswertungen, Budgets, Vorschau; Diagramme (charts.tsx) als SVG ohne Bibliothek
├── pages/bank/          Bankzugänge, Abrufdialog, Verlauf
├── pages/imports/       Dateien, Vorschau, Spaltenzuordnung
├── pages/admin/         sys-Seiten
├── pages/info/          Software-Info, Handbuch (aus docs/ beim Build)
└── styles/tokens.css    alle Farben (hell und dunkel)
```

- Navigation aus `nav.ts`; `nav.test.ts` prüft die Reihenfolge der Sys-Gruppen, das Recht jedes Punktes und dass jede Route dasselbe Recht verlangt (TA-N06).
- Diagramme verwenden zwei feste Datenfarben, geprüft auf Farbfehlsichtigkeit und beide Darstellungen. Sie sind mit Maus, Finger und Pfeiltasten ablesbar; alle Werte stehen zusätzlich als Text oder Tabelle auf der Seite.
- Zugänge und Abruf stehen gemeinsam unter **Konten → Kontenabruf** statt auf zwei Seiten (B-UI-02).
- PDF-Dateien zeichnet **pdf.js** (Apache-2.0) im Browser auf eine Leinwand. Es wird nur bei Bedarf geladen und liegt auf dem eigenen Server. Damit braucht die Seite weder ein PDF-Plugin noch eine Lockerung der Content-Security-Policy.
- Beträge bleiben im Browser Text (`components/money.ts`); verbindlich rechnet nur der Server. Beim Aufteilen zeigt die Oberfläche den offenen Rest, gerechnet in ganzen Cent.

## 6. Navigationsfarbe (TA-F01–F04)

**Dunkles Marineblau** aus dem Schriftzug des Logos, Akzent **Türkis** aus der Bildmarke (OE-11, Vorschlag). Andere
Anwendungen der Familie verwenden Violett (verein), Petrol (recruiting) und Blau `#0069B4` (Gesamtsystem).

| Variable | Hell | Dunkel |
|---|---|---|
| `--shell-nav` (Grundfarbe, Manifest, `theme-color`) | `#002b66` | `#0a2148` |
| `--shell-nav-hover` | `#0b3a7d` | `#123163` |
| `--shell-nav-active` | `#124c99` | `#1a427f` |
| `--shell-tab-active` | `#0f4289` | `#16386d` |
| `--shell-head` (Kopfzeile, neutral) | `#1e252e` | `#12161b` |
| `--shell-accent` (Markierung, Fokus) | `#4fe3da` | `#4fe3da` |

Kontraste (WCAG 2.2, geprüft in `frontend/src/styles/contrast.test.ts`):

| Paar | Hell | Dunkel | Mindestwert |
|---|---|---|---|
| Schrift auf Navigation | 13,7 : 1 | 15,9 : 1 | 4,5 : 1 |
| Schrift auf Hover | 11,0 : 1 | 12,8 : 1 | 4,5 : 1 |
| Schrift auf aktivem Punkt | 8,3 : 1 | 9,9 : 1 | 4,5 : 1 |
| Schrift auf aktivem Reiter | 9,7 : 1 | 11,5 : 1 | 4,5 : 1 |
| Markierung auf Navigation | 8,7 : 1 | 10,1 : 1 | 3 : 1 |
| Markierung auf aktivem Punkt | 5,3 : 1 | 6,3 : 1 | 3 : 1 |
| gedämpfte Schrift auf Navigation | 9,3 : 1 | 10,8 : 1 | 4,5 : 1 |
| Name des Haushalts auf Kopfzeile | 12,3 : 1 | 14,5 : 1 | 4,5 : 1 |

## 7. Abweichungen von der Systemvorgabe

| Thema | Umsetzung | Begründung |
|---|---|---|
| Zwei-Faktor-Verfahren (TA-P02) | zusätzlich Passkeys, nicht für Verwaltungsrechte | Entscheidung des Auftraggebers (B-X-08) |
| Zwei-Faktor (TA-P07) | für alle Pflicht statt freiwillig | Entscheidung des Auftraggebers (OE-01, B-X-02) |
| Changelog (TA-C01) | Versionsliste auf der Seite Software-Info, kein eigener Menüpunkt | wie VAMIREO.verein |
| Logo in E-Mails (TA-O03) | E-Mails sind reiner Text ohne Logo | Die Vorgabe sagt „auf Wunsch“; reiner Text ist überall lesbar und lädt nichts nach |
| Quarantäne für Uploads (TA-X02) | Dateien mit Befund werden abgewiesen, nicht aufbewahrt | Schadcode muss nicht auf dem Server liegen; die Person hat das Original |
| Gemeinsame Anmeldung (TA-SSO01–10) | nicht vorhanden | der Anmeldedienst existiert noch nicht |

**Ausnahmen in der Schwachstellenprüfung:** CVE-2026-137940 (Pillow, Bibliothek für das Logo im PDF) ist ausgenommen, weil es noch
keine korrigierte Version gibt. Die Lücke betrifft Berechnungen mit `ImageMath` auf präparierten TIFF-Dateien. Die Anwendung ruft
`ImageMath` nicht auf und liest nur PNG, JPEG und WebP; ein Test prüft beides. GHSA-g75f-g53v-794x (bleach, von
`python-fints` benötigt) ist ausgenommen, weil es ebenfalls keine korrigierte Version gibt. Die Lücke betrifft nur
`linkify(parse_email=True)`; `python-fints` ruft allein `clean` auf, die Anwendung nutzt bleach nicht, ein Test prüft beides.
Beide Ausnahmen entfallen mit der nächsten korrigierten Version.

Herkunft der Grundausstattung und Vorschläge für die Vorlage: ADR 0002.

## 8. Betrieb

- Installation, Update und Sicherung: `INSTALLATION.md`, `ADMINISTRATION.md`.
- Standardport 8491; produktiv hinter einem Reverse-Proxy mit HTTPS.
- Build hinter TLS-prüfenden Proxys: optionales BuildKit-Secret `extra_ca` (siehe `INSTALLATION.md`).
