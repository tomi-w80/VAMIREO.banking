# Installation – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Version | 0.10.0 |
| Stand | 26.12.2026 |
| Status | Installation für Test- und Abnahmeumgebungen. **Nicht für den Produktivbetrieb freigegeben.** Skripte für Installation, Update, Sicherung, Wiederherstellung und Deinstallation: `scripts/` (TA-B05). |

## 1. Voraussetzungen

| Komponente | Anforderung |
|---|---|
| Betriebssystem | Linux-Server (x86_64) mit Docker Engine ≥ 24 und Docker Compose v2 |
| Ressourcen | 2 vCPU, 6 GB RAM (davon bis 2 GB für ClamAV), 20 GB freier Speicher |
| Netzwerk | Ein externer Reverse-Proxy (z. B. vorhandener Nginx, Traefik, HAProxy) übernimmt TLS und leitet auf den veröffentlichten Port weiter. Ausgehend: LDAPS/STARTTLS zum Domänencontroller, SMTP zum Mailserver, HTTPS zu den ClamAV-Signaturservern (`database.clamav.net`) oder einem internen Spiegel. Für den Bankabruf HTTPS (Port 443) zu den FinTS-Adressen der Bankenliste (sys → Banking); diese Verbindung baut nur der Dienst `bank` auf. |
| Build | Zugriff auf Docker Hub, PyPI und npm beim Erstellen der Images – oder vorab gebaute Images aus einer internen Registry |

Die Anwendung benötigt **keine** anderen VAMIREO-Anwendungen, keine gemeinsame Datenbank und keine externen Cloud-Dienste.

## 2. Aufbau

```
Browser ──HTTPS──▶ externer Reverse-Proxy ──HTTP──▶ proxy (nginx, Port 8491 auf 127.0.0.1)
                                                       ├── /app/      interne Oberfläche (statisch; / leitet dorthin)
                                                       └── /api/      ──▶ backend (FastAPI)
                                                                            ├── db (PostgreSQL 17)
                                                                            ├── redis (Celery-Broker)
                                                                            ├── Volume documents (eigenes Logo, Importdateien und Belege verschlüsselt)
                                                                            └── LDAP/AD (ausgehend)
                                                     worker / bank / scheduler (Celery) ──▶ db, redis, LDAP, SMTP, clamav, Banken
```

| Dienst | Aufgabe | Netzwerke |
|---|---|---|
| `proxy` | Auslieferung der Oberfläche, Weiterleitung `/api`, Sicherheits-Header, Rate-Limits | `edge` |
| `migrate` | Führt beim Start die Datenbankmigrationen aus und beendet sich | `internal` |
| `backend` | REST-API | `edge`, `internal`, `egress` |
| `worker` | Hintergrundaufgaben (E-Mail-Versand, LDAP-Nachprüfung, Update-Mitteilung, Bereinigung von Sitzungen und gelesenen Benachrichtigungen) | `internal`, `egress` |
| `bank` | Bankabrufe per FinTS | `internal`, `egress` |
| `scheduler` | Zeitplan der Hintergrundaufgaben (Celery Beat) | `internal` |
| `db` | PostgreSQL 17 | `internal` |
| `redis` | Nachrichtenbroker (mit Passwort) | `internal` |
| `clamav` | Virenscanner (`clamd`) für Uploads; Signaturaktualisierung mit `freshclam` | `internal`, `clamav_update` |

- Netzwerk `internal` ist als `internal: true` angelegt: Datenbank und Redis haben keinen Internetzugang und keinen veröffentlichten Port.
- Alle Netzwerk- und Volume-Namen beginnen mit dem Compose-Projektnamen (Standard `vamireo-banking`). Mehrere Installationen oder andere Projekte auf demselben Host kollidieren deshalb nicht, solange Projektname und Port verschieden sind.
- Alle Container der Anwendung laufen mit schreibgeschütztem Dateisystem, ohne zusätzliche Linux-Capabilities und mit `no-new-privileges`. Ausnahme: Das offizielle ClamAV-Image braucht ein beschreibbares Dateisystem; es läuft mit `no-new-privileges` und ist nur aus dem internen Netz erreichbar.
- Volumes: `db_data` (Datenbank), `redis_data`, `documents` (eigenes Logo, Importdateien und Belege verschlüsselt; nur `backend`, `worker` und `bank`), `inbox` (überwachter Ordner für Kontoauszüge, §5.4), `clamav_db` (Virensignaturen). `documents` gehört in jede Datensicherung zusammen mit der Datenbank.
- Nach dem ersten Start lädt ClamAV die Signaturen herunter. Das dauert einige Minuten; bis dahin ist der Dienst nicht `healthy`, `worker` startet nicht und Kontoauszüge lassen sich nicht hochladen.

## 3. Installation

### 3.1 Repository und Konfiguration

Installiert wird immer eine **freigegebene Version**: Jede Version steht auf `main` und trägt einen Tag `vX.Y.Z`
(z. B. `v0.10.0`). Die Liste der Versionen zeigt `git tag --list 'v*'`, die Neuerungen `CHANGELOG.md`.

```bash
git clone https://github.com/tomi-w80/VAMIREO.banking.git vamireo-banking
```

```bash
cd vamireo-banking && git checkout v0.10.0
```

```bash
cp .env.example .env
```

In `.env` anpassen:

| Variable | Bedeutung | Standard |
|---|---|---|
| `COMPOSE_PROJECT_NAME` | Projektname, Präfix für Container, Netzwerke, Volumes | `vamireo-banking` |
| `BANKING_HTTP_BIND` / `BANKING_HTTP_PORT` | Adresse und Port, auf dem der externe Reverse-Proxy die Anwendung erreicht | `127.0.0.1` / `8491` |
| `BANKING_TRUSTED_PROXIES` | Nur nötig, wenn der externe Reverse-Proxy auf einem **anderen** Gerät läuft: dessen IP/CIDR. Einen Reverse-Proxy auf demselben Server erkennt die Anwendung selbst (Adresse des Docker-Gateways). | `127.0.0.1/32` |
| `BANKING_SECRETS_DIR` | Verzeichnis mit den Secrets (außerhalb des Repositorys empfohlen) | `./secrets` |
| `BANKING_SESSION_COOKIE_SECURE` | Sitzungs-Cookie nur über HTTPS. In Produktion zwingend `true`; die Anwendung startet sonst nicht. | `true` |
| `BANKING_API_DOCS_ENABLED` | OpenAPI-Beschreibung für Berechtigte unter `/api/internal/v1/openapi.json` | `false` |
| `BANKING_*_CPUS`, `BANKING_*_MEMORY` | Ressourcenlimits je Dienst | siehe `.env.example` |
| `BANKING_BACKUP_KEEP_DAYS` | Aufbewahrung der Datensicherungen in Tagen (§5.1; `0` = nie löschen) | `30` |
| `BANKING_VERSION` | Kennzeichnung der Images; die Skripte setzen sie automatisch aus der Datei `VERSION` | aktuelle Version |
| `BANKING_CLAMAV_NO_FRESHCLAMD` | `true` schaltet die Signaturaktualisierung ab (nur sinnvoll, wenn die Signaturen anderweitig in das Volume `clamav_db` gelangen) | `false` |

`.env` enthält keine Passwörter. Passwörter und Schlüssel liegen ausschließlich im Secrets-Verzeichnis.

### 3.2 Secrets erzeugen

```bash
scripts/generate-secrets.sh
```

Das Skript erzeugt `master_key`, `db_owner_password`, `db_app_password`, `redis_password` und `backup_key` (Schlüssel der Datensicherungen, §5.1) mit Zufallswerten sowie die leere Datei `kerberos.keytab` (für die Windows-Anmeldung, Administrationshandbuch §5.1; ohne Einrichtung bleibt sie leer). Vorhandene Dateien überschreibt es nie. Das Verzeichnis erhält die Rechte `0700`. Die Dateien sind `0644`, damit die Container-Benutzer sie lesen können.

> **Master-Key sichern.** Mit dem Master-Key sind Bankkennungen, gespeicherte PINs, die FinTS-Produktnummer, das LDAP-Bind-Passwort, das SMTP-Passwort, die importierten Dateien und die MFA-Geheimnisse verschlüsselt. Geht er verloren, müssen diese neu eingerichtet werden. Den Schlüssel getrennt von den Datensicherungen aufbewahren.

> **Sicherungsschlüssel sichern.** `secrets/backup_key` (Rechte `0600`) verschlüsselt jede Datensicherung. Ohne ihn lässt sich keine Sicherung wiederherstellen. Eine Kopie gehört an einen getrennten, geschützten Ort (z. B. Tresor oder Passwortverwaltung), nicht neben die Sicherungsdateien.

### 3.3 Images bauen und starten

Kurzweg: `scripts/install.sh` legt `.env` aus `.env.example` an (falls nicht vorhanden), erzeugt fehlende Secrets, baut die Images, startet den Stack und wartet, bis alle Dienste betriebsbereit sind. Vorhandene Daten und Secrets bleiben unverändert. Einzeln geht es so:

```bash
docker compose build
```

```bash
docker compose up -d
```

Beim Bauen werden die Systempakete der Basis-Images aktualisiert (Debian-Spiegel `deb.debian.org`, Alpine-Spiegel). Ist der Spiegel nicht erreichbar, bricht der Build ab, damit kein veraltetes Image entsteht. Ein HTTP-Proxy wird über die Umgebungsvariablen `http_proxy`/`https_proxy` an den Build weitergegeben.

Hinter einem TLS-prüfenden Proxy kann beim Bauen eine zusätzliche CA übergeben werden. Sie wird nur während des Builds verwendet und gelangt nicht ins Image:

```bash
DOCKER_BUILDKIT=1 docker build --secret id=extra_ca,src=/pfad/zur/proxy-ca.pem -f backend/Dockerfile -t vamireo-banking-backend:0.10.0 .
```

```bash
DOCKER_BUILDKIT=1 docker build --secret id=extra_ca,src=/pfad/zur/proxy-ca.pem -f frontend/Dockerfile -t vamireo-banking-proxy:0.10.0 .
```

Kontrolle:

```bash
docker compose ps
```

```bash
curl -s http://127.0.0.1:8491/api/health/ready
```

Alle Dienste müssen `healthy` sein (`migrate` endet mit `exited (0)`). Die Bereitschaftsprüfung liefert `{"status":"ok"}`.

### 3.4 Ersten Administrator anlegen

```bash
docker compose exec backend banking-cli create-admin --username admin --first-name Vorname --last-name Nachname
```

Das Passwort wird verdeckt abgefragt (mindestens 12 Zeichen, darf den Benutzernamen nicht enthalten). Der Befehl verweigert die Ausführung, wenn bereits ein Administrator existiert. Bei der ersten Anmeldung richtet der Administrator die Zwei-Faktor-Anmeldung (TOTP, mit einer Authenticator-App) ein und erhält zehn einmalig verwendbare Wiederherstellungscodes, die er sicher aufbewahrt.

**Familie einrichten:** Die Administratorrolle sieht **keine** Konten und kann sich das Recht dazu nicht selbst geben. Der Administrator legt unter sys → Benutzer für **jede Person ein eigenes Konto** an, auch für sich selbst, und weist die Rolle „Eltern“ (mit Begründung), „Kind“ oder „Mitlesen“ zu. Danach meldet sich ein Elternteil an, legt die Konten an und gibt sie den Kindern frei (Benutzerhandbuch, Abschnitte 2 und 3).

**Anmeldung nur über HTTPS:** Im Betrieb (`BANKING_ENVIRONMENT=production`) ist das Sitzungs-Cookie auf HTTPS beschränkt; über `http://<Server-IP>:8491` ist keine Anmeldung möglich. Zugang über den externen Reverse-Proxy mit TLS (§3.5). Für eine erste Prüfung ohne Reverse-Proxy genügt ein SSH-Tunnel, weil Browser `localhost` als sicher behandeln: `ssh -L 8491:127.0.0.1:8491 <benutzer>@<server>` und dann im eigenen Browser `http://localhost:8491/app/` öffnen.

### 3.5 Externer Reverse-Proxy

Beispiel für Nginx (TLS-Terminierung auf dem Host):

```nginx
server {
    listen 443 ssl;
    server_name banking.example.invalid;
    ssl_certificate     /etc/ssl/certs/banking.pem;
    ssl_certificate_key /etc/ssl/private/banking.key;
    client_max_body_size 12m;  # Kontoauszüge und Belege bis 10 MB

    location / {
        proxy_pass http://127.0.0.1:8491;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

Die Oberfläche ist unter `https://<host>/app/` erreichbar (`https://<host>/` leitet dorthin weiter).

**`X-Forwarded-For` ist wichtig:** Daraus kennt die Anwendung die Adresse der Person und bremst Fehlversuche je Adresse. Weil sie
dieser Angabe vom eigenen Server vertraut, bleibt `BANKING_HTTP_BIND` auf `127.0.0.1`. Nur wenn der Reverse-Proxy auf einem
anderen Gerät läuft, tragen Sie dort die interne Adresse des Servers ein, dazu `BANKING_TRUSTED_PROXIES`, und lassen den Port
in der Firewall nur für den Reverse-Proxy zu.

**Nur im Heimnetz oder über VPN (B-X-03):** Die Anwendung verwaltet Finanzdaten und später Bankzugänge. Geben Sie den Port nicht im Router frei. Für den Zugriff von unterwegs eignet sich ein VPN in das Heimnetz, z. B. über den Router.

Die öffentliche Adresse muss in sys → Einstellungen als „Basis-URL der Anwendung“ eingetragen werden; daraus entstehen die Links in E-Mails. Die Anwendung setzt ein Sitzungs-Cookie mit dem Präfix `__Host-` und benötigt deshalb HTTPS.

## 4. Anbindung an ein Active Directory (optional)

Für einen Haushalt genügen lokale Konten; dieser Abschnitt entfällt dann. Die LDAP-Konfiguration erfolgt in der Oberfläche unter **sys → Verzeichnisdienst (LDAP)** und wirkt ohne Neustart. Einzelheiten: `ADMINISTRATION.md` §4. Erforderlich sind:

- Domänencontroller (Hostname, der im Serverzertifikat steht), Port, LDAPS oder STARTTLS,
- Base-DN, Bind-Konto mit Leserechten,
- DN der **einen** Zugangsgruppe,
- das CA-Zertifikat (PEM), das das Serverzertifikat des Domänencontrollers ausgestellt hat.

Unverschlüsselte Verbindungen und das Abschalten der Zertifikatsprüfung sind nicht vorgesehen.

## 5. Betrieb

| Aufgabe | Befehl |
|---|---|
| Status | `docker compose ps` |
| Protokolle | `docker compose logs -f backend worker bank` |
| Stoppen | `docker compose stop` |
| Starten | `docker compose start` |
| Integrität des Audit-Protokolls prüfen | `docker compose exec backend banking-cli verify-audit` |
| Alte Audit-Einträge entfernen (Vorschau, dann ausführen) | `docker compose run --rm migrate banking-cli purge-audit-log --dry-run` bzw. ohne `--dry-run` |
| Datensicherung | `scripts/backup.sh` (§5.1) |
| Wiederherstellung | `scripts/restore.sh DATEI` (§5.2) |
| Update | `scripts/update.sh` (§5.3) |
| Deinstallation | `scripts/uninstall.sh` (§5.5) |

Technische Protokolle enthalten keine Kontodaten und keine Passwörter.

Alle Skripte lesen `.env` und berücksichtigen `COMPOSE_PROJECT_NAME`, `BANKING_SECRETS_DIR` und `BANKING_BACKUP_DIR`. Weitere Compose-Dateien (z. B. für eigene Anpassungen) werden über `BANKING_COMPOSE_FILES` übergeben, etwa `BANKING_COMPOSE_FILES="-f compose.yaml -f compose.override.yaml"`.

### 5.1 Datensicherung

```bash
scripts/backup.sh
```

Die Sicherung läuft bei laufendem Betrieb. Sie enthält die Datenbank (`pg_dump`, Custom-Format) und die Dokumentablage (Volume `documents`) sowie ein Manifest mit Version, Migrationsstand, Zeitpunkt (UTC) und Prüfsummen. Das Ganze wird mit `secrets/backup_key` symmetrisch verschlüsselt (GnuPG, AES-256) und als `backups/banking-<Zeitpunkt>-v<Version>.tar.gpg` mit den Rechten `0600` abgelegt (anderer Ort: `BANKING_BACKUP_DIR`). Die Skripte brauchen auf dem Host `docker`, `gpg`, `tar` und `sha256sum`.

- **Nicht enthalten** ist der überwachte Importordner (§5.4): Eingelesene Dateien liegen verschlüsselt in `documents`. Dateien, die dort noch auf das Einlesen warten, sichern Sie bei Bedarf selbst.
- **Nicht enthalten** sind die Secrets (Master-Key, Datenbank-Passwörter, Sicherungsschlüssel). Sie werden getrennt gesichert (§3.2).
- **Empfehlung:** täglich sichern, 30 Tage aufbewahren, zusätzlich eine Kopie auf einem **getrennten Gerät** (z. B. NAS). Den **Sicherungsschlüssel** `secrets/backup_key` getrennt davon aufbewahren, etwa in einer Passwortverwaltung.
- **Aufbewahrung:** Nach jeder erfolgreichen Sicherung löscht das Skript Sicherungen in diesem Verzeichnis, die älter als `BANKING_BACKUP_KEEP_DAYS` Tage sind (Standard **30**, Einstellung in `.env`; `0` = nie löschen). Gelöscht werden nur Dateien nach dem Muster `banking-*-v*.tar.gpg`, nie die eben erstellte; scheitert die Sicherung, wird nichts gelöscht. Die Kopie auf dem getrennten System verwalten Sie selbst mit derselben Frist.
- **Täglicher Zeitplan** auf dem Host, z. B. per Cron um 01:30 Uhr mit anschließender Kopie (Zielpfad anpassen):

  ```cron
  30 1 * * * cd /opt/vamireo-banking && scripts/backup.sh >> /var/log/vamireo-banking-backup.log 2>&1 && rsync -a --delete-after --include='banking-*.tar.gpg' --exclude='*' backups/ /mnt/nas/vamireo-banking/
  ```

  Mit `--delete-after` übernimmt die Kopie die Aufbewahrung von 30 Tagen. Das Protokoll enthält keine Daten, nur Dateinamen, Größe und Dauer.
- Wiederherstellung regelmäßig auf einem Testsystem üben (TA-B06).

### 5.2 Wiederherstellung

```bash
scripts/restore.sh backups/banking-20261227T013000Z-v0.10.0.tar.gpg
```

Ablauf:

1. Die Sicherung wird entschlüsselt und anhand der Prüfsummen geprüft. Bei falschem Schlüssel oder beschädigter Datei bricht das Skript ab, ohne etwas zu verändern.
2. Eine Sicherung aus einer **neueren** Version wird abgelehnt; zuerst diese Version bereitstellen.
3. Nach Eingabe von `WIEDERHERSTELLEN` werden die laufenden Anwendungsdienste gestoppt, die Datenbank neu angelegt und eingespielt und die Dokumentablage ersetzt. **Alle seit der Sicherung erfassten Daten gehen dabei verloren.**
4. Der Dienst `migrate` bringt eine ältere Sicherung auf den aktuellen Datenbankstand.
5. Bevor die Dienste wieder starten, werden alle Sitzungen beendet, automatische Bankabrufe angehalten und wartende E-Mails
   verworfen. Sonst würden Abrufe und Nachrichten vom Zeitpunkt der Sicherung ungefragt nachgeholt. Alle melden sich neu
   an; automatische Abrufe laufen weiter, sobald die Person ihren Zugang einmal selbst abruft. Geräte für die
   Anmeldung mit Fingerabdruck werden entfernt, damit kein inzwischen verlorenes wieder gilt; alle richten sie neu ein.
6. Die zuvor laufenden Dienste starten wieder. Das Skript zeigt die Dauer an.

Ohne Terminal (z. B. in Skripten) ist `--yes` nötig: `scripts/restore.sh --yes DATEI`. 

### 5.3 Update

Zuerst die neue Version bereitstellen. Updates erfolgen über die **Versionsnummer** (Tag `vX.Y.Z` auf `main`),
nicht über einen Entwicklungszweig:

```bash
git fetch --tags origin
```

```bash
git checkout v0.10.0
```

Die Versionsnummer ersetzen Sie durch die gewünschte Version. Den Tag setzt der Auftraggeber auf GitHub, bevor er
aktualisiert (Releases → „Draft a new release“ → Tag `vX.Y.Z` auf `main`); den passenden Commit nennt die
Entwicklung mit jeder Version. Liefert `git checkout` „did not match any file(s)“, ist der Tag noch nicht gesetzt. `git checkout` meldet dabei „detached HEAD“; das ist
bei einer Installation über Tags so gewollt. Eine Installation, die bisher einem Entwicklungszweig folgte, wechselt
mit denselben zwei Befehlen auf die Tags. Danach:

```bash
scripts/update.sh
```

Das Skript ergänzt fehlende Secrets einer neuen Version (vorhandene bleiben unverändert), erstellt eine Sicherung (§5.1; nur mit `--no-backup` entfällt sie), baut die Images neu und startet den Stack. Die Datenbankmigrationen laufen automatisch, sind vorwärtsgerichtet und verlustfrei. Rückweg bei Problemen: vorherige Version bereitstellen und `scripts/restore.sh` mit der eben erstellten Sicherung ausführen.

### 5.4 Importordner für Kontoauszüge

Die Anwendung liest Kontoauszüge auch aus einem Ordner. Ohne Einstellung ist das ein Docker-Volume, das von außen schwer
erreichbar ist. Sinnvoll ist deshalb ein Ordner des Servers, zum Beispiel einer, der als Netzwerkfreigabe eingebunden ist.

```bash
sudo install -d -o 10001 -g 10001 -m 0770 /srv/banking-import
```

Tragen Sie den vollen Pfad in `.env` ein:

```bash
BANKING_INBOX=/srv/banking-import
```

Danach neu starten:

```bash
docker compose up -d
```

- Die Anwendung läuft mit der Benutzerkennung (UID) **10001**. Sie muss in den Ordner schreiben und die abgelegten Dateien lesen
  dürfen. Bei Samba erreichen Sie das am einfachsten, wenn die Freigabe alle Zugriffe auf diese Kennung abbildet (`force user`).
- Geben Sie den Ordner nur Personen frei, die alle Kontoauszüge sehen dürfen. **Er ist nicht verschlüsselt.**
- Welches Konto welchen Unterordner nutzt, legen die Eltern in der Anwendung fest (Benutzerhandbuch, Abschnitt 4.5).
- Sicherung und Wiederherstellung lassen den Ordner unberührt. Eingelesene Dateien stecken trotzdem in der Sicherung, weil die
  Anwendung sie zusätzlich verschlüsselt ablegt.

### 5.5 Deinstallation

```bash
scripts/uninstall.sh
```

Entfernt Container und Netze; Datenbank und Dokumente (Volumes) bleiben erhalten. Erst `scripts/uninstall.sh --purge-data` löscht nach Eingabe von `ENDGUELTIG-LOESCHEN` auch die Volumes – endgültig. Vorher ist eine aktuelle Sicherung Pflicht, Secrets und Sicherungen löscht das Skript nie; es nennt ihre Ablageorte.

## 6. Nur für Test- und Entwicklungsumgebungen

| Zweck | Befehl |
|---|---|
| Entwicklungsdienste (PostgreSQL, Redis, Test-AD auf `127.0.0.1`) | `docker compose -f compose.dev.yaml up -d` |
| Stack mit Test-AD und Mailpit (Simulation), ClamAV ohne Signaturaktualisierung | `docker compose -f compose.yaml -f compose.test.yaml up -d` |

Das Test-AD ist ein Samba-Container mit fiktiven Konten und einer eigenen Test-CA. Ergebnisse dagegen gelten als **Simulation** (TA-T03).

## 7. Noch nicht enthalten (folgt laut Entwicklungsplan)

- **Echter Bankabruf:** Der Abruf ist umgesetzt, aber noch nicht an echten Banken geprüft (ADR 0001).
