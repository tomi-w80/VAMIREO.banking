# Datenmodell – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 30.12.2026, Version 0.10.0 |
| Schema | Alembic-Migrationen `0001` (Grundausstattung), `0002` (Konten und Kontenfreigaben), `0003` (Buchungen und Dateiimport), `0004` (Kategorien, Regeln, Umbuchungen), `0005` (Bankabruf) |
| Grundlage | Pflichtenheft §12 (fachlicher Mindestentwurf), VAMIREO.sys |

## 1. Regeln für alle Tabellen

- **Technische IDs** sind UUIDv7: nicht erratbar und unabhängig von IBAN oder Kontonummer.
- **Zeitpunkte** als `timestamptz` in UTC; **Fachdaten** als `date` in Europe/Berlin (TA-G06).
- **Geldbeträge** als `numeric(14,2)`/`Decimal`, in der Schnittstelle als Text (B-K-06).
- **Optimistische Sperre** über `version` bei allen bearbeitbaren Stammdaten (Konflikt → HTTP 409).
- **Eindeutigkeit und Wertebereiche in der Datenbank**, nicht nur im Code.
- Kein gespeicherter zweiter Saldo: Salden werden berechnet und gegen Bank oder Auszug geprüft.

## 2. Tabellen der Grundausstattung (umgesetzt in 0.1.0)

```mermaid
erDiagram
  users ||--o{ user_role_assignments : erhält
  roles ||--o{ user_role_assignments : "wird vergeben"
  roles ||--o{ role_permissions : enthält
  permissions ||--o{ role_permissions : ""
  users ||--o{ sessions : hat
  users ||--o{ passkeys : richtet_ein
  users ||--o| user_avatars : hat
  users ||--o{ notifications : erhält
  email_templates ||--o{ email_messages : "Vorlage für"
  users ||--o{ email_messages : "Empfänger (optional)"
```

| Tabelle | Inhalt | Hinweise |
|---|---|---|
| `users` | lokale und AD-Konten | `account_type` lokal/ldap; AD-Zuordnung über `directory_id` (objectGUID); Passwort nur als Argon2id-Hash; TOTP-Geheimnis verschlüsselt; Wiederherstellungscodes gehasht |
| `roles`, `permissions`, `role_permissions` | Rollen und Rechtekatalog | Katalog aus `app/authz/permissions.py`, bei jeder Migration abgeglichen |
| `user_role_assignments` | Rollenzuweisung | `scope_type` nur `global` (ein Haushalt je Installation); Begründung, Ablaufdatum, Entzug mit Zeitpunkt (historisiert, nicht gelöscht) |
| `sessions` | Sitzungen | nur Hash des Tokens; Inaktivitäts- und Höchstdauer; Nachprüfung bei AD-Konten; `passkey_id` bei Anmeldung mit Fingerabdruck, ohne Fremdschlüssel, damit der Vermerk das Entfernen des Geräts überdauert |
| `login_attempts` | Anmeldeversuche | Benutzername und IP nur als Hash |
| `passkeys` | Geräte für die Anmeldung mit Fingerabdruck | Kennung, öffentlicher Schlüssel, Zähler, Adresse, Bezeichnung; keine biometrischen Daten, kein Geheimnis |
| `kerberos_replay` | Schutz vor Wiedereinspielen von Kerberos-Tickets und Passkey-Aufgaben | nur Hash, wird bereinigt |
| `user_avatars` | Profilbilder | PNG/JPEG/WebP, ≤ 1 MB |
| `settings` | versionierte Einstellungen als JSON je Schlüssel | u. a. `system` (Sitzungen, Anmeldeschutz, App-Links, Aufbewahrung), `organization` (Stammdaten des Haushalts) |
| `branding_assets` | eigenes Logo | ohne Eintrag gilt das VAMIREO-Logo |
| `ldap_config` | Verzeichnisdienst | Bind-Passwort verschlüsselt, nie in API-Antworten |
| `smtp_config` | E-Mail-Versand | Passwort verschlüsselt |
| `email_templates` | Vorlagen | Version je Änderung, Pflichtplatzhalter |
| `email_messages` | Outbox und Versandprotokoll | `idempotency_key` eindeutig; Status ausstehend → wird gesendet → an SMTP übergeben / fehlgeschlagen / abgebrochen; `related_type`/`related_id` verweisen auf den fachlichen Vorgang |
| `notifications` | Benachrichtigungen | je Person; `dedup_key`; gelesene werden nach Frist gelöscht |
| `audit_log` | Audit-Protokoll | nur anfügen (Datenbankrechte), Hash-Kette (`prev_hash`, `hash`), keine Geheimnisse |

## 3. Konten (0.1.0)

```mermaid
erDiagram
  accounts ||--o{ account_access : "freigegeben für"
  users ||--o{ account_access : erhält
```

| Tabelle | Inhalt | Regeln |
|---|---|---|
| `accounts` | Bezeichnung, Kontoart, Bank, Inhaber, IBAN, letzte vier Kartenziffern, Währung, Anfangssaldo mit Datum, Gruppe, Farbe, „zählt zum Gesamtsaldo“, archiviert am | IBAN eindeutig, auch gegenüber archivierten Konten (B-K-05); Währung nur EUR; Kartenziffern nur bei Kreditkarten; Löschen nur nach dem Archivieren |
| `account_access` | Person, Konto, Stufe `view`/`edit`/`manage`, vergeben von | eine Zeile je Person und Konto; ohne Zeile ist das Konto für die Person nicht vorhanden; Personen mit `accounts.all` brauchen keine Zeile |

- Der **Anfangssaldo** gilt am Ende des angegebenen Tages. Buchungen zählen ab dem Folgetag; ältere sind erlaubt und ändern
  den Kontostand nicht (B-M-02).
- IBAN und Inhaber liegen **unverschlüsselt** in der Datenbank, damit Eindeutigkeit und spätere Zuordnung möglich sind.
  Die Datensicherung ist verschlüsselt, die Datenbank hat keinen veröffentlichten Port.

## 4. Buchungen und Dateiimport (0.2.0)

```mermaid
erDiagram
  accounts ||--o{ transactions : enthält
  accounts ||--o{ statement_imports : "erhält Dateien"
  accounts ||--o{ import_profiles : "merkt Zuordnung"
  statement_imports ||--o{ transactions : "bucht"
  statement_imports ||--o{ statement_import_rows : "Vorschau"
  transactions |o--o{ statement_import_rows : "passende Buchung"
```

| Tabelle | Inhalt | Regeln |
|---|---|---|
| `transactions` | Buchungstag, Wertstellung, Betrag, Gegenseite, Texte, Referenzen, Originalbetrag, letzte vier Kartenziffern; getrennt davon eigener Name und Notiz | `source` `manual`, `import` oder `bank`; `pending` = vorgemerkt, zählt nicht zum Saldo; Originaldaten importierter Buchungen sind über die Schnittstelle nicht änderbar (B-I-32); Bankreferenz je Konto eindeutig; `manual_data` bewahrt die Handbuchung beim Zusammenführen |
| `statement_imports` | Datei, Format, Prüfsumme, Zustand, Zuordnung, Ergebnis der Prüfung | `preview` → `applied` und zurück; PDF ohne Leseprofil `filed` |
| `statement_import_rows` | gelesene Umsätze mit Ergebnis des Abgleichs und Entscheidung | nur Arbeitsstand der Vorschau |
| `import_profiles` | Spaltenzuordnung je Konto und Format | wird bei der Übernahme gespeichert |

- Die **Originaldatei** liegt verschlüsselt (AES-256-GCM) im Volume `documents` unter `imports/<ID>.enc`, nicht in der
  Datenbank. Sie wird mit dem Verwerfen des Imports oder dem Löschen des Kontos entfernt.
- **Abgleich** (B-I-03) in dieser Reihenfolge: Bankreferenz, gleiche Angaben, gleicher Tag und Betrag, Handbuchung mit
  gleichem Betrag bis fünf Tage Abstand. Jede vorhandene Buchung wird höchstens einmal zugeordnet, deshalb bleiben zwei
  gleiche Buchungen eines Tages erhalten.
- Die Übernahme sperrt das Konto und gleicht erneut ab. Hat sich seit der Vorschau etwas geändert, wird nichts gebucht.

## 5. Zuordnung (0.3.0)

```mermaid
erDiagram
  transactions ||--|{ transaction_parts : "besteht aus"
  categories |o--o{ transaction_parts : ordnet
  categories |o--o{ categories : "Hauptkategorie"
  rules |o--o{ transaction_parts : "zugeordnet durch"
  transfers |o--o{ transaction_parts : "eine oder zwei Seiten"
  accounts ||--o{ transfers : "Abgang und Zugang"
  users ||--o{ rules : "angelegt von"
```

| Tabelle | Inhalt | Regeln |
|---|---|---|
| `transaction_parts` | Betrag, Kategorie mit Herkunft (`manual`/`rule`), Regel, Notiz, Umbuchung | jede Buchung hat mindestens einen; ein Trigger prüft beim Commit, dass die Summe den Betrag der Buchung ergibt (B-C-04) |
| `categories` | Hauptkategorie, Name, Richtung, Farbe, Symbol, aktiv | zwei Ebenen; Name je Hauptkategorie eindeutig; Startbestand wird genau einmal angelegt |
| `rules` | Reihenfolge, Bedingungen, Wirkung, Ersteller | wirkt nur auf Konten, die der Ersteller aktuell bearbeiten darf (B-C-08) |
| `transfers` | Konto des Abgangs, Konto des Zugangs, Herkunft, angelegte Gegenbuchung | zwei Teilbeträge = verknüpft, einer = „Gegenbuchung erwartet“ (B-U-03) |
| `transfer_rejections` | abgelehnte oder aufgehobene Paare | werden nicht erneut vorgeschlagen (B-U-02) |

- Kategorie und Umbuchung hängen **nur am Teilbetrag**. Eine nicht aufgeteilte Buchung hat genau einen. Summen und spätere
  Auswertungen zählen immer Teilbeträge.
- **Zählregel** (B-U-05): Ein Teilbetrag ist neutral, wenn beide Konten seiner Umbuchung in der betrachteten Auswahl liegen,
  auch solange die Gegenbuchung noch erwartet wird.
- Vorschläge werden bei jeder Anzeige berechnet und nicht gespeichert.

## 6. Bankabruf (0.4.0)

```mermaid
erDiagram
  banks ||--o{ bank_connections : "Zugänge bei"
  users ||--o{ bank_connections : besitzt
  bank_connections ||--o{ connection_accounts : "meldet"
  accounts |o--o| connection_accounts : "abgerufen über"
  bank_connections ||--o{ sync_runs : "Abrufe"
  sync_runs ||--o{ sync_results : "je Konto"
  accounts ||--o{ balance_snapshots : "Saldo der Bank"
  users ||--o{ notification_preferences : "E-Mail je Art"
```

| Tabelle | Inhalt | Regeln |
|---|---|---|
| `banks` | Name, BLZ, BIC, FinTS-Adresse, Bezeichnung der Kennung, Hinweis | BLZ eindeutig; Adresse nur `https://`; Startbestand Harzer Volksbank, Postbank und Simulationsbank |
| `bank_connections` | Person, Bank, Kennung, PIN, Freigabeverfahren, Zeitplan, Zustand | Kennung, PIN und Zustand der Bibliothek nur verschlüsselt; `new`/`active`/`halted`; die Produktnummer liegt verschlüsselt in `settings` |
| `connection_accounts` | von der Bank gemeldetes Konto, Angebot, Verbindung zum eigenen Konto, abgerufen bis | ein Konto wird nur über einen Zugang abgerufen (B-K-05); „nicht verwenden“ wird gemerkt |
| `sync_runs` | Auslöser, Zustand, offene Rückfrage, Fehlerart, Rückmeldecodes, Frist | höchstens ein offener Abruf je Zugang; enthält nie eine Antwort der Person |
| `sync_results` | je Konto neue, zusammengeführte, bekannte und vorgemerkte Umsätze, Saldo, Lücke | Verlauf (B-F-05) |
| `balance_snapshots` | von der Bank gemeldeter Saldo mit Datum | Vergleich mit dem berechneten Saldo (B-K-06) |
| `notification_preferences` | Person, Art, E-Mail ja/nein; seit 0.5.0 auch Glocke ja/nein und Betrag | ohne Zeile Glocke ja, E-Mail nein; Betrag nur bei „Hohe Abbuchung“ |

- Ein Konto ist **online**, solange ein gemeldetes Konto damit verbunden ist, sonst offline (B-K-01). Umsätze, Kategorien und
  Freigaben hängen am Konto und bleiben beim Wechsel unberührt (B-K-04).
- **Vorgemerkte Umsätze** werden mit jedem Abruf abgeglichen. Wird einer gebucht, geht dieselbe Zeile in die Buchung über und
  behält ihre Kategorie (B-F-12); sonst entfällt sie.
- `accounts.simulated` kennzeichnet Konten der Simulationsbank. Sie zählen nie zum Gesamtsaldo.

## 7. Auswertungen (0.5.0)

| Tabelle | Inhalt | Regeln |
|---|---|---|
| `budgets` | Kategorie, Monat, Betrag, Person | Betrag gilt ab dem Monat bis zur nächsten Zeile; leer beendet das Budget. Ohne Person: Budget des Haushalts |
| `account_alerts` | Person, Konto, Mindeststand, Tage bis zum nächsten Auszug | persönliche Hinweise; entfallen mit Konto oder Person |
| `hidden_recurring` | Person, Schlüssel der Zahlung (Hash) | aus der eigenen Vorschau herausgenommen |

Auswertungen, Vermögensverlauf und Vorschau werden bei jedem Aufruf aus den Buchungen berechnet und nicht gespeichert.

## 8. Belege, Vorlagen und Importordner (0.6.0)

| Tabelle | Inhalt | Regeln |
|---|---|---|
| `receipts` | Buchung, Dateiname, Typ, Größe, Prüfsumme, wer und wann | Datei verschlüsselt unter `receipts/<ID>.enc` im Volume `documents`; entfällt mit der Buchung |
| `booking_templates` | Konto, Betrag, Texte, Schlagwörter, Kategorie, Gegenkonto, Wiederholung, nächster und letzter Termin, selbst buchen | der erste Termin bestimmt den Tag im Monat (31. → Monatsende); ohne nächsten Termin beendet |
| `account_inboxes` | Unterordner je Konto, ohne Rückfrage übernehmen, einrichtende Person, letzte Datei, letzter Fehler | Ordnername eindeutig |

Neue Spalten: `transactions.tags` (höchstens zehn), `transactions.adjustment` (Kassensturz), `transactions.corrected` und
`statement_import_rows.original` (gelesene Werte vor einer Berichtigung).

- **Schlagwörter** stehen an der Buchung, nicht in einer gemeinsamen Liste. Eine Liste könnte verraten, was auf nicht
  sichtbaren Konten vorkommt (B-R-06).
- **Sammelbuchungen** brauchen keine eigene Tabelle: Jeder Teilbetrag ist mit seiner Gegenbuchung über `transfers` verknüpft.
