# VAMIREO.banking

Selbst gehostete Finanzverwaltung für Haushalt und Familie. Eigenständige Anwendung der VAMIREO-Familie, Betrieb mit
Docker Compose auf dem eigenen Server.

> **Status:** Version 0.10.0, **nicht produktionsbereit**. Konten mit Freigaben je Person, Buchungen, der Import von
> Kontoauszügen (CSV, Excel, CAMT, MT940, PDF der easybank-Kreditkarte), Kategorien, Regeln, Umbuchungen,
> Belege, Auswertungen, Budgets, die Anmeldung mit Fingerabdruck, ein vollständiger Export und der Bankabruf per FinTS sind umgesetzt. Der Abruf ist bisher nur mit Simulationen geprüft, nicht an echten Banken.

## Starten

```bash
git clone https://github.com/tomi-w80/VAMIREO.banking.git vamireo-banking && cd vamireo-banking
```

```bash
scripts/install.sh
```

```bash
docker compose exec backend banking-cli create-admin --username admin --first-name Vorname --last-name Nachname
```

Die Anmeldung braucht HTTPS oder `localhost`; Einzelheiten in der [Installationsanleitung](docs/INSTALLATION.md).

## Unterlagen

| Dokument | Inhalt |
|---|---|
| [Pflichtenheft](docs/PFLICHTENHEFT_VAMIREO.banking.md) | Fachliche Anforderungen |
| [Entwicklungsplan](docs/ENTWICKLUNGSPLAN.md) | Phasen und Stand |
| [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md), [Administration](docs/ADMINISTRATION.md) | auch in der Anwendung unter Info |
| [Installation](docs/INSTALLATION.md) | Einrichtung, Sicherung, Update |
| [Architektur](docs/ARCHITEKTUR.md), [Datenmodell](docs/DATENMODELL.md), [Rollen und Rechte](docs/ROLLEN_RECHTE.md) | Technik |
| [Anforderungsmatrix](docs/ANFORDERUNGSMATRIX.md), [Testplan](docs/TESTPLAN.md), [Testreport](docs/TESTREPORT.md) | Nachweise |
| [Probebetrieb](docs/PROBEBETRIEB.md) | Checkliste vor der Freigabe von 1.0 |
| [Datenschutz](docs/DATENSCHUTZ.md), [ADRs](docs/adr/) | Schutz und Entscheidungen |
| [VAMIREO-Systemvorgabe](https://github.com/tomi-w80/VAMIREO.sys/blob/main/TECHNISCHE_ANFORDERUNGEN_VAMIREO.md) | Verbindliche technische Vorgabe |

**Keine echten Bankdaten einchecken:** Kontoauszüge, IBANs, Kennungen und die FinTS-Produktnummer gehören nicht in
dieses öffentliche Repository, auch nicht als Testdaten.

Lizenz: [GNU General Public License v3](LICENSE). Beiliegende Schrift DejaVu Sans:
[eigene freie Lizenz](backend/app/assets/fonts/LICENSE_DEJAVU).
