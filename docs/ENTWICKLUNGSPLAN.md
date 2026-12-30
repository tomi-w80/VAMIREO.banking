# Entwicklungsplan – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Aktueller Projektstatus | Phase 0.9 und Anmeldung mit Fingerabdruck umgesetzt, soweit ohne echte Banken, Geräte und Daten möglich; Probebetrieb durch den Haushalt steht aus; **nicht produktionsbereit** |
| Stand | 30.12.2026, Version 0.10.0 |
| Grundlage | Pflichtenheft Abschnitt 14 |

## 1. Phasen

| Version | Inhalt | Voraussetzung | Stand |
|---|---|---|---|
| 0.1.x | Grundausstattung, Personen und Kontenfreigaben, Konten, ADR Bankanbindung | Pflichtenheft | umgesetzt |
| 0.2.0 | Offline-Konten: manuelle Buchungen, Import von CSV, Excel, CAMT, MT940 und der easybank-Transaktionsansicht (PDF), Ablage anderer PDF | – | umgesetzt |
| 0.2.x | Monatsabrechnung (PDF) und Excel-Export der easybank-Kreditkarte an Originalen | Musterdateien (OE-02) | offen |
| 0.3.0 | Kategorien, Aufteilung, Regeln, Umbuchungen | – | umgesetzt |
| 0.4.0 | Bankabruf per FinTS mit Zugängen, Freigabe und Zeitplan, geprüft mit Simulation | – | umgesetzt |
| 0.4.x | Echttest Harzer Volksbank, danach Postbank, und nötige Anpassungen | Produktnummer (OE-03), Freigabe Echttest | offen |
| 0.5.0 | Auswertungen, Export, Budgets, Vorschau, einstellbare Hinweise | – | umgesetzt |
| 0.6.0 | Berichtigen beim Import, Schlagwörter, Belege, Sammelbuchungen, Vorlagen, Kassensturz, Importordner, vollständiger Export | – | umgesetzt |
| 0.6.x | ggf. Übernahme aus WISO Mein Geld | OE-10 | offen |
| 0.9.0 | Sicherheitsprüfung, Tempo, Wiederherstellung, Bedienung mit dem Finger, Checkliste für den Probebetrieb | – | umgesetzt |
| 0.10.0 | Anmeldung mit Fingerabdruck, Gesicht oder Gerätesperre (B-X-08), auf Wunsch aus dem Probebetrieb | – | umgesetzt |
| 0.10.x | Probebetrieb des Haushalts mit Geräte- und Banktests (`PROBEBETRIEB.md`), nötige Korrekturen | Mitwirkung des Auftraggebers | offen |
| 1.0.0 | Freigabe nach Abnahme aller MUSS-Anforderungen | Definition of Done | offen |

## 2. In 0.10.0 noch nicht enthalten

- **Echter Bankabruf:** Der Abruf ist nur mit Simulationen geprüft. Der Echttest bei Harzer Volksbank (AT-01) und Postbank
  (AT-02) braucht die FinTS-Produktnummer (OE-03) und läuft auf dem Server des Auftraggebers. Welche Konten die Banken
  melden, wie weit sie zurückreichen und wann sie eine Freigabe verlangen, ist bis dahin offen.
- **Fingerabdruck auf echten Geräten (B-X-08):** Geprüft ist er mit einem nachgebildeten Sensor. iPhone, Android und Windows Hello
  testet der Haushalt nach `PROBEBETRIEB.md`.
- **Pillow und bleach aktualisieren:** Sobald CVE-2026-137940 und GHSA-g75f-g53v-794x behoben sind, Versionen anheben und die Ausnahmen in der CI entfernen
  (`ARCHITEKTUR.md` Abschnitt 7).
- **Kontoauszüge der Bank als PDF (B-F-16, SOLL):** erst nach dem Echttest.
- **Monatsabrechnung und Excel-Export der easybank (B-I-40):** wartet auf Musterdateien. Der Excel-Export ist nur mit
  einer künstlichen Datei getestet. Ob die Transaktionsansicht über mehrere Seiten gleich aufgebaut ist, zeigt erst ein
  längeres Original; Unlesbares fällt in der Vorschau auf.
- **Übernahme aus WISO Mein Geld (B-M-01, OE-10):** nur auf Wunsch. Umsätze lassen sich schon jetzt je Konto als CSV importieren.
- **Verträge mit Kündigungsfrist (B-A-08, KANN):** ohne festen Termin.
- **Diagramme auf schmalen Bildschirmen:** Die letzte Monatsbeschriftung kann leicht angeschnitten sein; die Tabelle darunter
  ist vollständig.
- **Bildschirmfotos im Handbuch (TA-H08, SOLL):** ohne festen Termin.
- **Prüfung mit Vorleseprogramm (TA-G08):** ausstehend; automatisch geprüft sind alle Seiten.

## 3. Ablauf je Version

Umsetzen, Tests ausführen, `CHANGELOG.md`, Handbücher, Anforderungsmatrix und Testreport nachtragen, CI abwarten,
Übernahme nach `main` durch den Auftraggeber freigeben lassen, Tag `vX.Y.Z` setzen.
