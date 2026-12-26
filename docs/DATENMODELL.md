# Datenmodell – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 26.12.2026, Version 0.1.0 |
| Schema | Alembic-Migrationen `0001` (Grundausstattung), `0002` (Konten und Kontenfreigaben) |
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
| `sessions` | Sitzungen | nur Hash des Tokens; Inaktivitäts- und Höchstdauer; Nachprüfung bei AD-Konten |
| `login_attempts` | Anmeldeversuche | Benutzername und IP nur als Hash |
| `kerberos_replay` | Schutz vor Wiedereinspielen von Kerberos-Tickets | nur Hash, wird bereinigt |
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

- Der **Anfangssaldo** gilt am Ende des angegebenen Tages. Spätere Buchungen zählen ab dem Folgetag.
- IBAN und Inhaber liegen **unverschlüsselt** in der Datenbank, damit Eindeutigkeit und spätere Zuordnung möglich sind.
  Die Datensicherung ist verschlüsselt, die Datenbank hat keinen veröffentlichten Port.

## 4. Geplant

Buchungen, Importe, Kategorien, Umbuchungen und Bankzugänge beschreibt Pflichtenheft Abschnitt 12. Jede Phase legt ihre
Tabellen mit eigener Migration an und ergänzt dieses Dokument. Ein Kennzeichen „online/offline“ (B-K-01) entsteht mit
dem Bankabruf in 0.4: Ein Konto ist online, sobald ihm ein Bankzugang zugeordnet ist.
