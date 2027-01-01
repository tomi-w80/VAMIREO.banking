# Datenschutz – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 30.12.2026, Version 0.10.0 |
| Einordnung | Verwaltung der eigenen Finanzen im Haushalt. Ob weitergehende Pflichten gelten, etwa bei anderer Nutzung, prüft der Betreiber. |

## 1. Grundsätze

- **Selbst gehostet, keine externen Dienste.** Ausgehend nur: Virensignaturen, der eigene Mailserver, optional das eigene
  Verzeichnis und die FinTS-Adressen der eingerichteten Banken.
- **Zugriff je Person und Konto.** Nicht freigegebene Konten sind nirgends erkennbar (`ROLLEN_RECHTE.md`).
- **Zwei-Faktor für alle** bei jeder Anmeldung, mit Einmalcode oder mit einem Passkey (Gerät und Fingerabdruck, Gesicht oder Gerätesperre).
- **Protokolle ohne Inhalte:** Das Audit-Protokoll nennt wer, wann und was, aber keine Kontonamen, IBANs oder Beträge.
- **Nur fiktive Daten** in Entwicklung, Tests und im öffentlichen Repository (B-X-05).

## 2. Daten

| Kategorie | Beispiele | Tabelle |
|---|---|---|
| Benutzerkonten | Name, Benutzername, E-Mail, Rollen, Profilbild | `users`, `user_role_assignments`, `user_avatars` |
| Anmeldedaten | Passwort-Hash (Argon2id), verschlüsseltes TOTP-Geheimnis, gehashte Wiederherstellungscodes | `users` |
| Geräte für den Fingerabdruck | Bezeichnung, öffentlicher Schlüssel, zuletzt genutzt, ob das Gerät den Schlüssel in einem Konto sichert. **Keine biometrischen Daten**, sie bleiben im Gerät | `passkeys` |
| Sitzungen, Anmeldeversuche | Zeitpunkte, Token, Benutzername und IP nur als Hash | `sessions`, `login_attempts` |
| Konten | Bezeichnung, Bank, Inhaber, IBAN, letzte vier Kartenziffern, Saldo | `accounts` |
| Umsätze | Datum, Betrag, Gegenseite mit IBAN, Verwendungszweck, eigene Namen, Notizen und Schlagwörter; bei Berichtigungen auch der gelesene Wert | `transactions` |
| Zuordnung | Kategorien, Teilbeträge mit Notiz, Regeln mit Ersteller, Umbuchungen | `transaction_parts`, `categories`, `rules`, `transfers`, `transfer_rejections` |
| Kontoauszüge | Originaldatei, gelesene Umsätze der Vorschau, Prüfsumme, wer und wann | Volume `documents`, `statement_imports`, `statement_import_rows` |
| Belege | Datei, Dateiname, Prüfsumme, wer und wann | Volume `documents`, `receipts` |
| Vorlagen, Importordner | Betrag, Texte und Termine; Name des Unterordners, einrichtende Person | `booking_templates`, `account_inboxes` |
| Bankzugänge | Kennung und auf Wunsch PIN (verschlüsselt), Freigabeverfahren, gemeldete Konten mit IBAN und Inhaber | `bank_connections`, `connection_accounts` |
| Bankabrufe | Zeit, Ergebnis, Rückmeldecodes, Salden der Bank | `sync_runs`, `sync_results`, `balance_snapshots` |
| Budgets, Hinweise | Kategorie und Betrag, Mindeststand je Konto, ausgeblendete Zahlungen | `budgets`, `account_alerts`, `hidden_recurring` |
| Freigaben | Person, Konto, Stufe | `account_access` |
| E-Mails, Benachrichtigungen | Empfänger, Text, Status | `email_messages`, `notifications`, `notification_preferences` |
| Haushalt | Name, optional Anschrift und Kontakt | `settings` |
| Audit-Protokoll | Person, Zeitpunkt, Aktion, technische Kennung | `audit_log` |

Vollständige Kartennummern werden beim Einlesen auf die letzten vier Ziffern gekürzt; in der Originaldatei bleiben sie
stehen. **TANs werden nie gespeichert.** An die Bank gehen Kennung, PIN, Freigaben und die FinTS-Produktnummer, sonst nichts.

**Exporte** (CSV, PDF) enthalten nur Konten, die die Person sieht. Sie werden beim Herunterladen erzeugt und nicht auf dem Server
gespeichert; danach liegt der Schutz bei der Person. **Budgets eines Kindes** sieht in der Anwendung nur das Kind.

Der **Export aller Daten** steht nur Personen mit „Alle Konten“ offen. Er ist unverschlüsselt und enthält auch Buchungen, Schlagwörter,
Kontoauszüge und Belege der Kinder, aber keine persönlichen Budgets und Hinweise anderer Personen. Jeder Export steht im
Audit-Protokoll.

## 3. Schutz

Verschlüsselt gespeichert sind Bankkennung, PIN und FinTS-Produktnummer, Zugangsdaten zu Mailserver und Verzeichnis, TOTP-Geheimnisse, importierte Dateien, Belege und
jede Datensicherung. **Unverschlüsselt** liegen Dateien im überwachten Importordner, auch nach dem Einlesen. **Nicht** gesondert verschlüsselt sind Kontodaten und Umsätze in der laufenden Datenbank; sie ist nur intern erreichbar. **Grenze:** Der
Server muss eine gespeicherte PIN selbst entschlüsseln können. Wer Datenbank und Schlüssel erlangt, kann sie lesen. Wer die
Festplatte des Servers schützen will, verschlüsselt sie zusätzlich auf Betriebssystemebene.

## 4. Aufbewahrung und Löschung

| Daten | Frist |
|---|---|
| Gelesene Benachrichtigungen | 90 Tage (einstellbar) |
| Audit-Protokoll | 24 Monate (einstellbar), Löschung per Befehl |
| Sitzungen, Anmeldeversuche | automatische Bereinigung |
| Kennung und PIN | bis zum Löschen durch die Person; die PIN auch nach abgelehnter Anmeldung oder geänderter Bankadresse; in Sicherungen bis zu deren Ablauf |
| Kontoauszüge | bis zum Verwerfen des Imports oder Löschen des Kontos |
| Belege | bis zum Löschen durch eine Person mit der Stufe Bearbeiten oder mit Buchung und Konto |
| Dateien im Importordner | unbegrenzt; die Anwendung verschiebt sie nur, der Betreiber räumt auf |
| Konten mit Umsätzen | bis zum endgültigen Löschen durch eine Person mit der Stufe Verwalten; in Sicherungen bis zu deren Ablauf (30 Tage) |
