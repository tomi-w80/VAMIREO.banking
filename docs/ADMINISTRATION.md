# Administration – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Version | 0.10.0 |
| Stand | 26.12.2026 |
| Umfang | Benutzer, Rollen, Organisation, Verzeichnisdienst und Windows-Anmeldung, E-Mail-Versand, Versandprotokoll, E-Mail-Vorlagen, Einstellungen, Audit-Protokoll, Systeminformationen, Update-Mitteilungen, Banken und FinTS |

Alle Verwaltungsseiten liegen im Bereich **sys**. Sichtbar ist nur, wofür die angemeldete Person ein Recht besitzt. Jede Änderung wird auf dem Server geprüft und im Audit-Protokoll festgehalten.

## 0. Bereich „sys“

Oben in der Seitennavigation wechseln Sie zwischen **banking** (Konten) und **sys** (Verwaltung). Gliederung nach der VAMIREO-Systemvorgabe:

| Gruppe | Seiten |
|---|---|
| Benutzer und Rechte | Benutzer, Rollen und Rechte |
| Organisation | Organisation |
| Banking | Banken und FinTS |
| Anbindungen | Verzeichnisdienst (LDAP), E-Mail-Versand, Versandprotokoll, E-Mail-Vorlagen |
| System | Einstellungen, Audit-Protokoll, Systeminformationen |
| Info | Software-Info, Handbuch |

Die Gruppe **Info** sehen alle angemeldeten Personen. Den Reiter **sys** sieht nur, wer mindestens eine Verwaltungsseite öffnen darf. Wer ausschließlich Verwaltungsrechte hat, landet nach der Anmeldung direkt in sys.

## 1. Grundsätze

- **Administration sieht keine Konten.** Die Rolle „Systemadministration“ erlaubt die technische Verwaltung, aber keinen Zugriff auf Konten und Salden. Wer den Server betreibt und auch Konten sehen soll, bekommt dafür ein zweites Benutzerkonto mit der Rolle „Eltern“.
- **Neue Benutzer haben keine Rechte** – lokal angelegte Konten ebenso wie Konten, die bei der ersten AD-Anmeldung entstehen.
- **Keine Selbstvergabe.** Niemand kann sich selbst Rollen zuweisen oder eine Rolle ändern, die er selbst innehat.
- **Administration nur mit lokalen Konten.** Rollen mit Systemrechten lassen sich nur lokalen Konten zuweisen; so bleibt die Verwaltung auch bei einem AD-Ausfall möglich. Fachliche Rollen dürfen AD-Konten erhalten.
- **Zwei-Faktor-Anmeldung für alle, immer an.** Jede Person richtet sie bei der ersten Anmeldung ein und gibt bei jeder Anmeldung den Code ein, auch Kinder und auch nach einer Windows-Anmeldung. Abschalten lässt sie sich nicht. Die Anmeldung mit Fingerabdruck ersetzt sie nur für Personen ohne Verwaltungsrechte (Abschnitt 2.1).
- **Genau eine AD-Gruppe.** Die AD-Gruppe entscheidet nur, *ob* sich jemand anmelden darf. Rollen werden ausschließlich hier vergeben.
- **Interne Deaktivierung hat Vorrang** vor der AD-Gruppe und beendet laufende Sitzungen sofort.
- **Gleichzeitige Bearbeitung:** Haben zwei Personen denselben Datensatz geöffnet, wird die zweite Änderung abgewiesen („Der Datensatz wurde zwischenzeitlich geändert“). Seite neu laden und die Änderung erneut vornehmen.
- **Keine Bank-PIN, keine TAN, keine Passwörter** in Tickets, E-Mails oder Notizfeldern.

## 2. Benutzer

**sys → Benutzer und Rechte → Benutzer** (Ansehen `system.users.read`, Ändern `system.users.manage`)

| Aktion | Hinweise |
|---|---|
| Lokales Konto anlegen | Benutzername, Vorname, Nachname, optional E-Mail, Startpasswort. Bei der ersten Anmeldung muss das Passwort geändert werden. |
| AD-Konten | Entstehen bei der ersten Anmeldung eines Mitglieds der Zugangsgruppe oder durch Übernahme aus der Gruppe. Name und E-Mail werden bei jeder Anmeldung aus dem AD aktualisiert; Rollen bleiben unberührt. |
| Deaktivieren / Aktivieren | Deaktivierung beendet alle Sitzungen des Kontos sofort. |
| Passwort zurücksetzen (lokal) | Setzt ein neues Startpasswort; laufende Sitzungen werden beendet. |
| Zwei-Faktor-Anmeldung zurücksetzen | Für Personen, die Gerät und Wiederherstellungscodes verloren haben. Nur durch eine andere Person; wird protokolliert. Bei der nächsten Anmeldung wird sie neu eingerichtet. Alle Geräte für die Anmeldung mit Fingerabdruck werden dabei entfernt. |

**Passwortrichtlinie (lokale Konten):** mindestens 12 Zeichen, nicht der Benutzername, keine verbreiteten Passwörter. Bewusst keine Pflicht zu Sonderzeichen (Länge vor Komplexität).

**Sperre:** Nach mehreren Fehlversuchen wird ein lokales Konto vorübergehend gesperrt (Standard 5 Versuche, 15 Minuten; einstellbar, siehe 9). Die Meldung verrät nicht, ob ein Konto existiert. Dieselbe Zahl gilt für falsche Zwei-Faktor-Codes innerhalb von 15 Minuten; danach endet die Anmeldung und die Code-Eingabe ist vorübergehend gesperrt.

**Letzte Administration:** Es bleibt immer mindestens ein aktives lokales Konto mit Benutzer- und Rollenverwaltung. Änderungen, die das verletzen würden, werden abgewiesen.

**Letzte Person mit „Alle Konten“:** Ebenso bleibt immer mindestens eine aktive Person mit diesem Recht, sobald es eine gibt. Vergeben Sie die Rolle „Eltern“ deshalb zuerst neu, bevor Sie sie jemandem entziehen.

### 2.1 Anmeldung mit Fingerabdruck

Jede Person richtet ihre Geräte selbst ein (Benutzerhandbuch, Abschnitt 1.1). Voraussetzung ist die **öffentliche Adresse der
Anwendung** unter **sys → Einstellungen**, mit `https://` und einem Namen statt einer IP-Adresse. Der Browser darf dort keine
Zertifikatswarnung zeigen. Eine zusätzliche Einstellung gibt es nicht.

- **Adresse ändern:** Eingerichtete Geräte gelten nur für die bisherige Adresse. Alle richten sie danach neu ein.
- **Verwaltungsrechte:** Wer Systemrechte hat, kann kein Gerät einrichten und sich nicht per Fingerabdruck anmelden. Bekommt
  jemand sie später, gelten sie erst nach einer Anmeldung mit Passwort und Code.
- **AD-Konten:** Bei jeder Anmeldung wird im Verzeichnis geprüft, ob das Konto aktiv und in der Zugangsgruppe ist. Ein neues
  Passwort im AD entfernt die Geräte nicht; sperren Sie dafür das Konto oder setzen Sie hier die Zwei-Faktor-Anmeldung zurück.
- **Gerät verloren:** Die Person entfernt es selbst. Kommt sie nicht mehr hinein, setzen Sie ihre Zwei-Faktor-Anmeldung zurück.
- **Sperre nach falschen Passwörtern:** Sie gilt für die Anmeldung mit Passwort. Wer ein eingerichtetes Gerät hat, kommt weiter hinein.
- **Protokoll:** `user.passkey.added`, `user.passkey.removed` und bei der Anmeldung `method: passkey`.

## 3. Rollen und Rechte

**sys → Benutzer und Rechte → Rollen und Rechte** (Ansehen `system.roles.read`, Ändern `system.roles.manage`); zugewiesen wird auf der Seite des Benutzers.

| Rolle | Zweck |
|---|---|
| Systemadministration | Technische Verwaltung, keine Konten; nur für lokale Benutzerkonten |
| Eltern | Alle Konten sehen und verwalten, auch künftige; Konten anlegen und freigeben |
| Kind | Nur freigegebene Konten, je Konto Sehen, Bearbeiten oder Verwalten; keine Freigaben |
| Mitlesen | Nur freigegebene Konten, höchstens Sehen |

- Rollen vergibt die Systemadministration hier. **Welche Konten** ein Kind sieht, legen die Eltern unter **Haushalt → Personen und Freigaben** fest.
- Rollen mit „Alle Konten“ brauchen eine **Begründung**. Die bisherigen Eltern erhalten eine Benachrichtigung, wenn eine weitere Person dieses Recht bekommt oder ein Benutzerkonto damit wieder aktiviert wird. Einer schon vergebenen Rolle lässt sich „Alle Konten“ nicht nachträglich hinzufügen; weisen Sie stattdessen eine Rolle mit diesem Recht zu.
- Eigene Rollen lassen sich aus den Einzelrechten zusammenstellen (`ROLLEN_RECHTE.md`).
- Jede Zuweisung gilt für den gesamten Haushalt, optional mit Ablaufdatum. Vergabe und Entzug wirken bei der nächsten Anfrage, ohne neue Anmeldung.

> **Grenze des Schutzes:** Wer die Systemadministration hat, kann Passwörter und Zwei-Faktor zurücksetzen und sich so im Extremfall Zugang über das Konto einer anderen Person verschaffen. Das steht im Audit-Protokoll, lässt sich technisch aber nicht verhindern. Wer den Server selbst kontrolliert, kommt an alle Daten.

## 4. Verzeichnisdienst (LDAP/Active Directory)

Für einen Haushalt optional; lokale Konten genügen.

**sys → Anbindungen → Verzeichnisdienst (LDAP)** (Ansehen `system.ldap.read`, Ändern `system.ldap.manage`). Änderungen wirken sofort, ohne Neustart.

| Feld | Hinweis |
|---|---|
| Aktiviert | Ohne Aktivierung ist nur die lokale Anmeldung möglich. |
| Modus | Active Directory (Kontostatus über `userAccountControl`) oder generisches LDAP |
| Server | Ein oder mehrere Domänencontroller. Der Name muss zum Serverzertifikat passen. |
| Port / Verschlüsselung | LDAPS (636) oder STARTTLS (389). Unverschlüsselt ist nicht möglich. |
| Base-DN, Bind-DN, Bind-Passwort | Das Bind-Passwort wird verschlüsselt gespeichert und nie wieder angezeigt („gesetzt“/„nicht gesetzt“). Leer lassen = unverändert. Ändern sich Server, Port, Verbindungsart oder CA-Zertifikat, ist es neu einzugeben. |
| Benutzerfilter | Platzhalter `{username}`, z. B. `(&(objectClass=user)(sAMAccountName={username}))` |
| Zugangsgruppe (DN) | Die **eine** Gruppe, deren Mitglieder sich anmelden dürfen |
| Verschachtelte Gruppen | Standard aus. Im AD-Modus über `LDAP_MATCHING_RULE_IN_CHAIN`. |
| Attribute | Benutzername, stabile Verzeichnis-ID (AD: `objectGUID`), Vorname, Nachname, E-Mail |
| CA-Zertifikate | PEM, ein oder mehrere Zertifikate. Ungültige Eingaben werden abgewiesen. Eine Option zum Abschalten der Prüfung gibt es nicht. |
| Prüfintervall | Wie oft laufende LDAP-Sitzungen gegen das AD geprüft werden (Standard 300 s, 60–3600 s) |
| Zeitlimit | Verbindungs- und Antwortzeit je Anfrage (1–30 s) |

**Prüffunktionen** auf derselben Seite:

1. *Verbindung testen* – TLS-Aufbau, Zertifikat und Bind.
2. *Benutzer testen* – Sucht ein Konto und meldet Kontostatus und Gruppenmitgliedschaft; mit Passwort zusätzlich die Anmeldung.

**Verhalten im Betrieb:**

- Konto im AD deaktiviert oder aus der Gruppe entfernt → keine neue Anmeldung; bestehende Sitzungen enden spätestens nach dem Prüfintervall.
- AD nicht erreichbar → keine neue LDAP-Anmeldung; bestehende LDAP-Sitzungen werden nach Ablauf des Prüfintervalls gesperrt, bis das AD wieder antwortet. Lokale Konten (insbesondere der Administrator) funktionieren weiter.
- Es gibt ein Anmeldeformular. Die Anwendung erkennt am Benutzernamen, ob es ein lokales Konto oder ein AD-Konto ist. Ein lokales Konto wird nie gegen das AD geprüft und umgekehrt.
- AD-Passwörter werden weder gespeichert noch protokolliert.

### 4.1 Windows-Anmeldung (Single Sign-on)

Auf den **Terminalservern** und auf PCs der Domäne meldet der Browser die Person mit ihrer Windows-Anmeldung an (Kerberos über „Negotiate“). Eine erneute Passworteingabe entfällt. Dafür braucht es keinen zusätzlichen Anmeldedienst; die Anwendung prüft das Kerberos-Ticket selbst.

**Was geprüft wird:** wie bei der Passwortanmeldung per LDAP – Konto aktiv und nicht abgelaufen, Mitglied der Zugangsgruppe, intern nicht deaktiviert. Neue Personen erhalten keine Rechte. **Der Zwei-Faktor-Code bleibt auch hier Pflicht.** Sitzungen aus der Windows-Anmeldung werden im selben Intervall gegen das AD nachgeprüft. **Voraussetzung ist deshalb eine funktionierende LDAP-Anbindung (Abschnitt 4).**

**Was nicht geht (bewusst):**
- Administration per Windows-Anmeldung: Systemrechte haben nur lokale Konten (Abschnitt 1).
- NTLM: Wird abgewiesen. Funktioniert Kerberos nicht (z. B. Aufruf über die IP-Adresse statt über den Namen), erscheint die normale Anmeldeseite.
- Jedes Ticket gilt nur einmal (Schutz vor Wiedereinspielen).

**Einrichtung durch die IT (einmalig):**

1. **DNS-Name festlegen**, unter dem alle die Anwendung aufrufen, z. B. `banking.firma.local`. Kerberos funktioniert nur über diesen Namen, nicht über die IP-Adresse und nicht über einen CNAME, der auf einen anderen Namen zeigt (dann den Ziel-A-Eintrag verwenden).
2. **Dienstkonto im AD anlegen**, z. B. `svc-banking-http`: ohne Anmelderechte an Rechnern, Passwort läuft nicht ab. Unter *Konto* „Dieses Konto unterstützt Kerberos AES 256-Bit-Verschlüsselung“ aktivieren.
3. **SPN eintragen** (auf einem DC, als Domänen-Administrator):
   `setspn -S HTTP/banking.firma.local FIRMA\svc-banking-http`
4. **Keytab erzeugen** (nur AES, kein RC4):
   `ktpass /princ HTTP/banking.firma.local@FIRMA.LOCAL /mapuser FIRMA\svc-banking-http /crypto AES256-SHA1 /ptype KRB5_NT_PRINCIPAL /pass * /out banking.keytab`
   `ktpass` setzt dabei das Passwort des Dienstkontos neu. Die Keytab ist ein Schlüssel: nur verschlüsselt übertragen und nicht aufbewahren, wo andere sie lesen können.
5. **Keytab auf dem Server ablegen** als `secrets/kerberos.keytab` (Rechte wie die übrigen Secrets) und das Backend neu starten: `docker compose up -d backend`.
6. **sys → Verzeichnisdienst (LDAP) → Windows-Anmeldung:** Realm eintragen (z. B. `FIRMA.LOCAL`), „Windows-Anmeldung einschalten“, speichern. Die Seite zeigt die Prinzipale und die Verschlüsselung der Keytab und nennt fehlende Voraussetzungen. Die Schlüssel selbst werden nie angezeigt.
7. **Browser auf den Terminalservern freigeben** (Gruppenrichtlinie), damit sie das Ticket senden:
   - **Edge und Chrome:** Richtlinie `AuthServerAllowlist` = `banking.firma.local` (Edge: *Microsoft Edge → HTTP-Authentifizierung*; Chrome: *Google Chrome → HTTP-Authentifizierung*). Alternativ die Adresse in die Zone „Lokales Intranet“ aufnehmen (*Internetsteuerung → Sicherheit → Site-zu-Zonen-Zuweisungsliste*, Wert 1).
   - **Firefox:** Richtlinie `Authentication → SPNEGO` = `banking.firma.local` (entspricht `network.negotiate-auth.trusted-uris`).

**Einstellungen:**

| Feld | Hinweis |
|---|---|
| Windows-Anmeldung einschalten | Aus = die Schaltfläche erscheint nicht, der Anmeldeendpunkt antwortet nicht. |
| Kerberos-Realm | Die Domäne in Großbuchstaben. Tickets aus anderen Realms werden abgewiesen. |
| Automatisch anmelden | An: Die Anmeldeseite versucht die Windows-Anmeldung sofort und leitet bei Erfolg direkt weiter. Aus: nur über die Schaltfläche „Mit Windows-Anmeldung anmelden“. Nach dem Abmelden wird im selben Browserfenster nicht automatisch neu angemeldet. |

Optional lässt sich in der `.env` mit `BANKING_KERBEROS_SERVICE_PRINCIPAL=HTTP/banking.firma.local@FIRMA.LOCAL` festlegen, dass nur genau dieser Prinzipal der Keytab angenommen wird.

**Fehlersuche:**
- *„Dieser Rechner hat kein Windows-Anmeldeticket gesendet“*: Browser-Richtlinie aus Schritt 7 fehlt, Aufruf nicht über den eingetragenen Namen, oder der Rechner ist nicht in der Domäne. Auf dem Terminalserver mit `klist` prüfen, ob ein Ticket für `HTTP/banking.firma.local` geholt wurde.
- *Windows-Anmeldung fehlgeschlagen*: Im Audit-Protokoll steht bei „Anmeldung fehlgeschlagen“ der Grund, z. B. `invalid_ticket` (Keytab passt nicht zum SPN oder die Schlüsselversion ist veraltet – nach erneutem `ktpass` die neue Keytab ablegen), `not_in_group`, `account_disabled`, `foreign_realm`, `ntlm_not_allowed`.
- Die Uhrzeit von Server und Domänencontrollern darf höchstens 5 Minuten abweichen (NTP).

## 5. Organisation

**sys → Organisation** (Ansehen `system.org.read`, Ändern `system.org.manage`)

Name, Kurzname, Anschrift, Telefon, E-Mail und Website des Haushalts. Alle Angaben außer dem Namen sind freiwillig. Der Kurzname (sonst der Name) steht in der Kopfzeile und in E-Mails (`{{haushalt}}`). Die Website braucht `https://` oder `http://`. Anschrift und Kontaktdaten erscheinen im Audit-Protokoll nur als „geändert“.

### 5.1 Logo

Am Seitenende: **Logo hochladen** (PNG, JPEG oder WebP, höchstens 1 MB; SVG wird abgelehnt, der Inhalt wird geprüft). Vor dem Speichern zeigt die Seite eine **Vorschau**; erst „Logo speichern“ übernimmt es. Das Logo erscheint oben links in der Kopfzeile und auf der Anmeldeseite. **„VAMIREO-Logo wiederherstellen“** entfernt das eigene Logo. Das VAMIREO.banking-Produktlogo bleibt unabhängig davon auf der Anmeldeseite, in der Software-Info und als App-Symbol sichtbar.

## 6. Versandprotokoll

**sys → Anbindungen → Versandprotokoll** (Ansehen `system.smtp.read`, Ändern `system.smtp.manage`)

- Liste aller E-Mails mit Empfänger, Vorlage, Zeitpunkt, Versuchen, Status und letzter Fehlermeldung – **ohne** Nachrichtentext.
- Filter nach Status (ausstehend, wird gesendet, übergeben, fehlgeschlagen, abgebrochen) und Suche nach Empfänger oder Vorlage.
- **Erneut senden** bei fehlgeschlagenen Nachrichten: Dieselbe Nachricht wird erneut eingereiht; es entsteht keine zweite Nachricht. Die Aktion wird protokolliert (`email.requeued`).

## 7. E-Mail-Versand (SMTP)

**sys → Anbindungen → E-Mail-Versand** (Ansehen `system.smtp.read`, Ändern `system.smtp.manage`)

| Feld | Hinweis |
|---|---|
| Server, Port | Mailserver, z. B. der des E-Mail-Anbieters |
| Verbindungssicherheit | `STARTTLS` (Standard, meist Port 587), `TLS` (Port 465) oder „ohne Verschlüsselung – nur internes Relay“. Die letzte Option muss ausdrücklich bestätigt werden und erlaubt keine Anmeldung mit Benutzername und Passwort. |
| CA-Zertifikat (PEM) | optional; nötig, wenn das Serverzertifikat von einer internen CA stammt. Die Zertifikatsprüfung ist nicht abschaltbar. |
| Benutzername, Passwort | Das Passwort wird verschlüsselt gespeichert und nie angezeigt. Leer lassen = unverändert; „Passwort löschen“ entfernt es. Ändern sich Server, Port, Verbindungssicherheit oder CA-Zertifikat, ist es neu einzugeben. |
| Absenderadresse, Absendername, Antwortadresse | Absenderadresse ist Pflicht, sobald der Versand aktiv ist |
| Zustellversuche, Zeitlimit | Standard 6 Versuche; Abstände 1 min, 5 min, 15 min, 1 h, 4 h |

**Testversand:** Schickt eine Testnachricht an eine frei wählbare Adresse und meldet Erfolg oder den Fehler des Servers. Der Test wird protokolliert.

**Verhalten im Betrieb:** E-Mails werden zusammen mit dem auslösenden Vorgang gespeichert und anschließend vom Hintergrunddienst versendet. Fällt der Mailserver aus, wird der Versand mit wachsenden Abständen wiederholt. Nach dem letzten Versuch gilt die Nachricht als „fehlgeschlagen“, und alle Personen mit dem Recht `system.smtp.manage` erhalten eine Benachrichtigung (Glocke).

## 8. E-Mail-Vorlagen

**sys → Anbindungen → E-Mail-Vorlagen** (Ansehen `config.templates.read`, Ändern `config.templates.manage`)

- Die Anwendung enthält die interne Vorlage **„Benachrichtigung per E-Mail“**.
- Platzhalter in doppelten geschweiften Klammern: `{{vorname}}`, `{{nachname}}`, `{{haushalt}}` sowie nur intern `{{betreff}}`, `{{hinweis}}`, `{{link}}`. Unbekannte Platzhalter, unzulässige Platzhalter und fehlende Pflichtplatzhalter werden beim Speichern abgewiesen. Werte werden beim Einsetzen maskiert; Vorlagen können keinen Code ausführen.
- **Vorschau mit Beispieldaten** zeigt den eingegebenen Text mit fiktiven Werten.
- Jede Änderung erhöht die Version; versendete Nachrichten merken sich die verwendete Version.

## 9. Einstellungen

**sys → System → Einstellungen** (Ansehen `system.settings.read`, Ändern `system.settings.manage`)

| Einstellung | Standard | Bereich / Hinweis |
|---|---|---|
| Abmeldung nach Inaktivität | 30 min | 5–480 min |
| Maximale Sitzungsdauer | 10 h | 1–24 h |
| Höchster Abstand zwischen beiden Buchungen einer Umbuchung | 5 Tage | 1–14 |
| Sperre lokaler Konten nach Fehlversuchen | 5 | 3–20 |
| Sperrdauer | 15 min | 1–1440 min |
| Anmeldeversuche je IP-Adresse (15 Minuten) | 20 | 5–1000 |
| Öffentliche Adresse der Anwendung | leer | z. B. `https://banking.example.invalid`; Grundlage für Links in E-Mails und für die Anmeldung mit Fingerabdruck (Abschnitt 2.1). Ohne Adresse enthalten E-Mails keinen Link, und die Schaltfläche fehlt. |
| VAMIREO-Anwendungen | VAMIREO.doku, VAMIREO.erp, VAMIREO.project ohne Adresse | Liste mit Name und Adresse, bis zu 20 Einträge, Reihenfolge mit den Pfeilen. Ein Eintrag erscheint unten in der Navigation nur mit Adresse. Nur `https://` (im Testbetrieb auch `http://localhost`). Links öffnen sich in einem neuen Tab und übergeben keine Anmeldedaten. |
| Aufbewahrung des Audit-Protokolls | 24 Monate | 6–120 Monate; Grundlage für `purge-audit-log` (siehe 10) |
| Gelesene Benachrichtigungen löschen nach | 90 Tage | 7–730 Tage; täglich um 02:17 Uhr |
| Update-Mitteilungen | ein | siehe 12 |

Die Zwei-Faktor-Pflicht ist immer an und erscheint deshalb nicht als Einstellung.

## 10. Audit-Protokoll

**sys → System → Audit-Protokoll** (Recht `audit.read`)

- Erfasst Anmeldungen und Fehlversuche, Rollenvergaben und -entzüge sowie jede Änderung im Bereich sys.
- Dazu kommen das Anlegen, Ändern, Archivieren und Löschen von Konten sowie jede Änderung einer Freigabe.
- Einträge enthalten Akteur, Zeitpunkt, Aktion und Objektverweis, aber keine Passwörter und keine vertraulichen Werte. Bei Konten stehen dort nur eine technische Kennung und die Namen der geänderten Felder, weder Kontoname noch IBAN noch Beträge.
- Die Einträge sind durch eine Hash-Kette verknüpft; die Datenbankrolle der Anwendung darf sie nur anlegen. „Integrität prüfen“ prüft die Kette, auf der Kommandozeile `banking-cli verify-audit`.
- Filter nach Aktion, Objekt und Zeitraum; **Export CSV** mit dem zusätzlichen Recht `audit.export` (wird selbst protokolliert).
- Einträge älter als die Aufbewahrungsfrist entfernt der Befehl

  ```bash
  docker compose run --rm migrate banking-cli purge-audit-log --dry-run
  ```

  ```bash
  docker compose run --rm migrate banking-cli purge-audit-log
  ```

  `--dry-run` zeigt nur die Anzahl. Der Befehl hinterlässt den Eintrag `audit.purged`.

## 11. Systeminformationen

**sys → System → Systeminformationen** (Recht `system.info.read`) zeigt Version, Umgebung, Datenbankversion, Migrationsstand und die Erreichbarkeit von Redis – keine Zugangsdaten.

## 12. Update-Mitteilungen per E-Mail

VAMIREO.banking informiert alle Personen per E-Mail, sobald eine neue Version läuft.

- **Empfänger:** alle aktiven Benutzerkonten mit E-Mail-Adresse, lokal und aus dem AD, unabhängig von Rollen. Deaktivierte Konten und Konten ohne E-Mail-Adresse erhalten nichts.
- **Inhalt:** Betreff „VAMIREO.banking ‹Version›: Neuerungen“, persönliche Anrede und die Änderungen der Version aus dem Changelog – derselbe Text wie unter sys → Info → Software-Info, als reiner Text. Wurden beim Update Versionen übersprungen, enthält die Mitteilung alle Versionen seit der zuletzt gemeldeten. Ist die öffentliche Adresse gesetzt (9), steht ein Link auf die Software-Info darunter. Die Mitteilung enthält keine Kontodaten.
- **Zeitpunkt:** Der Hintergrunddienst prüft beim Start und danach alle 5 Minuten. Jede Version wird **genau einmal** gemeldet, jede Person erhält sie höchstens einmal – auch nach Neustarts. Nach einem Rückgriff auf eine ältere Version wird nichts versendet.
- **Voraussetzung:** Der E-Mail-Versand (7) ist eingerichtet und aktiv. Solange er aus ist, wird gewartet; sobald er eingeschaltet wird, geht die Mitteilung für die laufende Version hinaus.
- **Abschalten:** sys → Einstellungen → „Update-Mitteilungen“. Wird die Option später wieder eingeschaltet, geht die Mitteilung für die laufende Version hinaus, falls diese noch nicht gemeldet wurde.
- **Nachweis:** Die Nachrichten laufen wie alle E-Mails über die Versandwarteschlange mit Wiederholungen (7). Der Versand der Mitteilung wird im Audit-Protokoll als `release.notified` mit Version und Anzahl der Empfänger festgehalten.

## 13. Software-Info und Handbuch

**sys → Info** (für alle angemeldeten Personen; auch über das Profilmenü „Info und Handbuch“)

- **Software-Info:** Version, Projektstatus und die Änderungen je Version. Quelle sind `VERSION`, `docs/ENTWICKLUNGSPLAN.md` und `CHANGELOG.md`; sie werden beim Bau übernommen und passen immer zur installierten Version.
- **Handbuch:** Benutzerhandbuch und Administrationshandbuch (nur mit Verwaltungsrechten) mit Inhaltsverzeichnis, **Suche** über beide Handbücher und **Druckansicht**. Die Suche läuft im Browser; Suchbegriffe werden nicht an den Server gesendet.

## 14. Datensicherung

Sicherung, Wiederherstellung, Update und Deinstallation laufen über die Skripte in `scripts/`; siehe `INSTALLATION.md` Abschnitt 5. Die Sicherung ist verschlüsselt und enthält alle Konten, Umsätze, importierten Dateien und Freigaben, aber nicht die Schlüssel aus `secrets/`.

**Nach einer Wiederherstellung** melden sich alle neu an. Automatische Bankabrufe pausieren, bis die Person ihren Zugang
einmal selbst abruft. E-Mails, die zum Zeitpunkt der Sicherung noch warteten, werden nicht mehr verschickt.

## 15. Kontoauszüge und Virenscanner

- Kontoauszüge importieren die Personen selbst; die Administration sieht weder Dateien noch Umsätze.
- Meldet jemand „Der Virenscanner ist gerade nicht erreichbar“, prüfen Sie den Dienst `clamav`. Nach der Installation und
  nach einem Neustart braucht er einige Minuten. Ohne ihn wird keine Datei angenommen.
- Bei „Datei zu groß“ oder Fehler 413 begrenzt meist der vorgelagerte Reverse-Proxy die Größe (`INSTALLATION.md`
  Abschnitt 3.5). Nötig sind 12 MB.
- Im Audit-Protokoll stehen Hochladen, Übernahme, Rücknahme und Verwerfen mit Kennung und Anzahl, ohne Dateinamen und
  Beträge.
- **Belege** gelten als Uploads wie Kontoauszüge: gleiche Größe, gleicher Virenscanner.

### 15.1 Importordner

Kontoauszüge lassen sich auch in einen Ordner des Servers legen. Den Unterordner je Konto richten die Eltern in der Anwendung ein;
den Hauptordner legen Sie bei der Installation fest (`BANKING_INBOX`, `INSTALLATION.md` Abschnitt 5.4). Der Dienst `worker` prüft
ihn jede Minute.

| Meldung | Lösung |
|---|---|
| Der Hauptordner ist auf dem Server nicht beschreibbar | Eigentümer auf UID 10001 setzen, `INSTALLATION.md` Abschnitt 5.4 |
| Datei bleibt liegen | Dateien werden erst gelesen, wenn sie 30 Sekunden unverändert sind. Prüfen Sie `docker compose logs worker` und den Dienst `clamav` |
| Datei liegt in `fehler` | Der Grund steht auf der Seite des Kontos |

Dateien in `eingelesen` und `fehler` löscht die Anwendung nie. Sie sind **unverschlüsselt**; räumen Sie die Ordner auf.

## 16. Banken und FinTS

**sys → Banking → Banken und FinTS** (Ansehen `system.banking.read`, Ändern `system.banking.manage`). Bankzugänge richten
die Eltern selbst ein; die Administration sieht weder Zugänge noch Kennungen.

### 16.1 Produktnummer

Für echte Banken braucht die Anwendung eine **eigene FinTS-Produktnummer**. Sie ist kostenlos, gilt für alle Banken und
wird bei der [Deutschen Kreditwirtschaft](https://www.fints.org/de/hersteller/produktregistrierung) beantragt. Tragen Sie
sie hier ein. Sie wird verschlüsselt gespeichert und nur mit den letzten Stellen angezeigt. Ohne Nummer ist kein Abruf
möglich. Die Nummer gehört nicht in Tickets, E-Mails oder das öffentliche Repository.

### 16.2 Bankenliste

Angelegt sind Harzer Volksbank und Postbank. **Vergleichen Sie die FinTS-Adressen vor dem ersten Abruf mit den Angaben
Ihrer Bank.** Weitere Banken fügen Sie mit Name, Bankleitzahl und FinTS-Adresse hinzu. Erlaubt sind nur öffentliche
Adressen mit `https://` auf Port 443.

> Ändern Sie Adresse oder Bankleitzahl einer Bank, werden alle Zugänge dieser Bank angehalten und ihre gespeicherten PINs
> gelöscht. So geht keine PIN unbemerkt an eine neue Adresse.

### 16.3 Testabruf im Terminal

Prüfen Sie jede Bank zuerst mit dem Testprogramm. Es liest nur, speichert nichts und zeigt weder Kennung noch PIN, Namen,
vollständige Kontonummern oder Beträge. Die Ausgabe können Sie deshalb für eine Fehlermeldung weitergeben.

```bash
docker compose exec bank python -m app.banking.probe
```

Starten Sie nach „Die Bank hat die Anmeldung abgelehnt“ keinen zweiten Versuch, bevor Kennung und PIN geprüft sind. Banken
sperren den Zugang meist nach wenigen Fehlversuchen.

### 16.4 Simulationsbank

Mit „Simulationsbank anbieten“ lässt sich der Abruf ohne Bank ausprobieren: beliebige Kennung, PIN `12345`, TAN `123456`.
Die Konten sind als Simulation gekennzeichnet und zählen nicht zum Gesamtsaldo. Schalten Sie sie danach wieder aus.

### 16.5 Wenn der Abruf nicht läuft

| Meldung | Bedeutung |
|---|---|
| Der Abrufdienst antwortet nicht | Dienst `bank` prüfen: `docker compose ps bank`, `docker compose logs bank` |
| Die Bank ist nicht erreichbar | Ausgehendes HTTPS zur FinTS-Adresse ist gesperrt, oder die Bank hat eine Störung |
| Das Zertifikat der Bank ließ sich nicht prüfen | Adresse prüfen; ein Proxy, der TLS aufbricht, ist nicht zulässig |
| Bankleitzahl und Bankadresse passen nicht zusammen | Bankenliste korrigieren |
| Rückmeldung der Bank mit Nummer | vierstelliger FinTS-Code; er enthält keine persönlichen Daten |

Das Protokoll des Dienstes nennt nur Ergebnis, Dauer und Fehlerart. Im Audit-Protokoll stehen Einrichten, Ändern und
Löschen von Zugängen, das Speichern und Löschen einer PIN sowie jede Zuordnung, ohne Kennung und Kontonamen.

## 17. Noch nicht enthalten

- Gemeinsame Anmeldung über den VAMIREO-Anmeldedienst (OpenID Connect), sobald dieser verfügbar ist.
