# Entwicklungsplan – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Aktueller Projektstatus | Phase 0.3 (Kategorien, Regeln, Umbuchungen) umgesetzt; **nicht produktionsbereit** |
| Stand | 26.12.2026, Version 0.3.0 |
| Grundlage | Pflichtenheft Abschnitt 14 |

## 1. Phasen

| Version | Inhalt | Voraussetzung | Stand |
|---|---|---|---|
| 0.1.x | Grundausstattung, Personen und Kontenfreigaben, Konten, ADR Bankanbindung | Pflichtenheft | umgesetzt |
| 0.2.0 | Offline-Konten: manuelle Buchungen, Import von CSV, Excel, CAMT, MT940 und der easybank-Transaktionsansicht (PDF), Ablage anderer PDF | – | umgesetzt |
| 0.2.x | Monatsabrechnung (PDF) und Excel-Export der easybank-Kreditkarte an Originalen | Musterdateien (OE-02) | offen |
| 0.3.0 | Kategorien, Aufteilung, Regeln, Umbuchungen | – | umgesetzt |
| 0.4.x | FinTS: Harzer Volksbank, danach Postbank | Produktnummer (OE-03), Freigabe Echttest | offen |
| 0.5.x | Auswertungen, Export, Budgets, Benachrichtigungen | – | offen |
| 0.6.x | SOLL-Funktionen, ggf. Übernahme aus WISO Mein Geld | OE-10 | offen |
| 0.9.x | Parallelbetrieb, Wiederherstellung, Sicherheitsprüfung, Gerätetests | – | offen |
| 1.0.0 | Freigabe nach Abnahme aller MUSS-Anforderungen | Definition of Done | offen |

## 2. In 0.3.0 noch nicht enthalten

- **Monatsabrechnung und Excel-Export der easybank (B-I-40):** wartet auf Musterdateien. Der Excel-Export ist nur mit
  einer künstlichen Datei getestet. Ob die Transaktionsansicht über mehrere Seiten gleich aufgebaut ist, zeigt erst ein
  längeres Original; Unlesbares fällt in der Vorschau auf.
- **Umsätze in der Vorschau korrigieren (B-I-22):** Unlesbare Zeilen sind bis dahin von Hand zu buchen.
- **SOLL-Punkte des Imports:** überwachter Ordner (B-I-06), Erinnerung an fehlende Auszüge (B-I-07), Vorlagen für
  wiederkehrende Buchungen (B-I-33), Kassensturz (B-I-34).
- **SOLL-Punkte der Zuordnung:** Sammelbuchung mit mehreren Gegenbuchungen (B-U-09), Schlagwörter (B-C-09), Belege
  (B-C-10); vorgesehen für 0.6.
- **Online- und Offline-Kennzeichen (B-K-01, B-K-04):** erst mit dem Bankabruf sinnvoll (0.4).
- **Früher Banktest:** Das kleine, nur lesende Testprogramm entsteht, sobald die FinTS-Produktnummer vorliegt.

## 3. Ablauf je Version

Umsetzen, Tests ausführen, `CHANGELOG.md`, Handbücher, Anforderungsmatrix und Testreport nachtragen, CI abwarten,
Übernahme nach `main` durch den Auftraggeber freigeben lassen, Tag `vX.Y.Z` setzen.
