# Datenschutz – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 26.12.2026, Version 0.1.0 |
| Einordnung | Verwaltung der eigenen Finanzen im Haushalt. Ob weitergehende Pflichten gelten, etwa bei anderer Nutzung, prüft der Betreiber. |

## 1. Grundsätze

- **Selbst gehostet, keine externen Dienste.** Ausgehend nur: Virensignaturen, der eigene Mailserver, optional das eigene
  Verzeichnis und ab 0.4 die FinTS-Adressen der eingerichteten Banken.
- **Zugriff je Person und Konto.** Nicht freigegebene Konten sind nirgends erkennbar (`ROLLEN_RECHTE.md`).
- **Zwei-Faktor für alle** bei jeder Anmeldung.
- **Protokolle ohne Inhalte:** Das Audit-Protokoll nennt wer, wann und was, aber keine Kontonamen, IBANs oder Beträge.
- **Nur fiktive Daten** in Entwicklung, Tests und im öffentlichen Repository (B-X-05).

## 2. Daten

| Kategorie | Beispiele | Tabelle |
|---|---|---|
| Benutzerkonten | Name, Benutzername, E-Mail, Rollen, Profilbild | `users`, `user_role_assignments`, `user_avatars` |
| Anmeldedaten | Passwort-Hash (Argon2id), verschlüsseltes TOTP-Geheimnis, gehashte Wiederherstellungscodes | `users` |
| Sitzungen, Anmeldeversuche | Zeitpunkte, Token, Benutzername und IP nur als Hash | `sessions`, `login_attempts` |
| Konten | Bezeichnung, Bank, Inhaber, IBAN, letzte vier Kartenziffern, Saldo | `accounts` |
| Freigaben | Person, Konto, Stufe | `account_access` |
| E-Mails, Benachrichtigungen | Empfänger, Text, Status | `email_messages`, `notifications` |
| Haushalt | Name, optional Anschrift und Kontakt | `settings` |
| Audit-Protokoll | Person, Zeitpunkt, Aktion, technische Kennung | `audit_log` |

Umsätze, Importdateien und Bankzugänge kommen mit späteren Phasen hinzu.

## 3. Schutz

Verschlüsselt gespeichert sind Zugangsdaten zu Mailserver und Verzeichnis, TOTP-Geheimnisse und jede Datensicherung.
**Nicht** gesondert verschlüsselt sind Kontodaten in der laufenden Datenbank; sie ist nur intern erreichbar. Wer die
Festplatte des Servers schützen will, verschlüsselt sie zusätzlich auf Betriebssystemebene.

## 4. Aufbewahrung und Löschung

| Daten | Frist |
|---|---|
| Gelesene Benachrichtigungen | 90 Tage (einstellbar) |
| Audit-Protokoll | 24 Monate (einstellbar), Löschung per Befehl |
| Sitzungen, Anmeldeversuche | automatische Bereinigung |
| Konten | bis zum endgültigen Löschen durch eine Person mit der Stufe Verwalten; in Sicherungen bis zu deren Ablauf (30 Tage) |
