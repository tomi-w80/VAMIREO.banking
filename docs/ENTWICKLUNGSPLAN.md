# Entwicklungsplan – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Aktueller Projektstatus | Phase 0.5 (Auswertungen) umgesetzt; Bankabruf an echten Banken noch nicht geprüft; **nicht produktionsbereit** |
| Stand | 26.12.2026, Version 0.5.0 |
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
| 0.6.x | SOLL-Funktionen, ggf. Übernahme aus WISO Mein Geld | OE-10 | offen |
| 0.9.x | Parallelbetrieb, Wiederherstellung, Sicherheitsprüfung, Gerätetests | – | offen |
| 1.0.0 | Freigabe nach Abnahme aller MUSS-Anforderungen | Definition of Done | offen |

## 2. In 0.5.0 noch nicht enthalten

- **Echter Bankabruf:** Der Abruf ist nur mit Simulationen geprüft. Der Echttest bei Harzer Volksbank (AT-01) und Postbank
  (AT-02) braucht die FinTS-Produktnummer (OE-03) und läuft auf dem Server des Auftraggebers. Welche Konten die Banken
  melden, wie weit sie zurückreichen und wann sie eine Freigabe verlangen, ist bis dahin offen.
- **Pillow aktualisieren:** Sobald CVE-2026-137940 behoben ist, Version anheben und die Ausnahme in der CI entfernen
  (`ARCHITEKTUR.md` Abschnitt 7).
- **Kontoauszüge der Bank als PDF (B-F-16, SOLL):** erst nach dem Echttest.
- **Monatsabrechnung und Excel-Export der easybank (B-I-40):** wartet auf Musterdateien. Der Excel-Export ist nur mit
  einer künstlichen Datei getestet. Ob die Transaktionsansicht über mehrere Seiten gleich aufgebaut ist, zeigt erst ein
  längeres Original; Unlesbares fällt in der Vorschau auf.
- **Umsätze in der Vorschau korrigieren (B-I-22):** Unlesbare Zeilen sind bis dahin von Hand zu buchen.
- **SOLL-Punkte des Imports:** überwachter Ordner (B-I-06), Vorlagen für
  wiederkehrende Buchungen (B-I-33), Kassensturz (B-I-34).
- **SOLL-Punkte der Zuordnung:** Sammelbuchung mit mehreren Gegenbuchungen (B-U-09), Schlagwörter (B-C-09), Belege
  (B-C-10); vorgesehen für 0.6.
- **Vollständiger Export des Haushalts (B-M-03, MUSS)** und Verträge mit Kündigungsfrist (B-A-08, KANN): vorgesehen für 0.6.

## 3. Ablauf je Version

Umsetzen, Tests ausführen, `CHANGELOG.md`, Handbücher, Anforderungsmatrix und Testreport nachtragen, CI abwarten,
Übernahme nach `main` durch den Auftraggeber freigeben lassen, Tag `vX.Y.Z` setzen.
