# Entwicklungsplan – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Aktueller Projektstatus | Phase 0.2 (Buchungen, Dateiimport) umgesetzt, ohne PDF-Leseprofil; **nicht produktionsbereit** |
| Stand | 26.12.2026, Version 0.2.0 |
| Grundlage | Pflichtenheft Abschnitt 14 |

## 1. Phasen

| Version | Inhalt | Voraussetzung | Stand |
|---|---|---|---|
| 0.1.x | Grundausstattung, Personen und Kontenfreigaben, Konten, ADR Bankanbindung | Pflichtenheft | umgesetzt |
| 0.2.0 | Offline-Konten: manuelle Buchungen, Import von CSV, Excel, CAMT und MT940, Ablage von PDF | – | umgesetzt |
| 0.2.1 | PDF-Leseprofil und geprüfter Excel-Export der easybank-Kreditkarte | Musterdateien (OE-02) | offen |
| 0.3.x | Kategorien, Aufteilung, Regeln, Umbuchungen | – | offen |
| 0.4.x | FinTS: Harzer Volksbank, danach Postbank | Produktnummer (OE-03), Freigabe Echttest | offen |
| 0.5.x | Auswertungen, Export, Budgets, Benachrichtigungen | – | offen |
| 0.6.x | SOLL-Funktionen, ggf. Übernahme aus WISO Mein Geld | OE-10 | offen |
| 0.9.x | Parallelbetrieb, Wiederherstellung, Sicherheitsprüfung, Gerätetests | – | offen |
| 1.0.0 | Freigabe nach Abnahme aller MUSS-Anforderungen | Definition of Done | offen |

## 2. In 0.2.0 noch nicht enthalten

- **PDF auslesen (B-I-20, B-I-22, B-I-23) und easybank geprüft (B-I-40, B-I-41, B-I-47):** wartet auf Musterdateien. Der
  Excel-Export der easybank ist nur mit einer künstlichen Datei nach der Beschreibung im Pflichtenheft getestet.
- **SOLL-Punkte des Imports:** überwachter Ordner (B-I-06), Erinnerung an fehlende Auszüge (B-I-07), Vorlagen für
  wiederkehrende Buchungen (B-I-33), Kassensturz (B-I-34).
- **Filter nach Kategorie, Betragsspanne und Umbuchung (B-UI-04):** mit 0.3.
- **Online- und Offline-Kennzeichen (B-K-01, B-K-04):** erst mit dem Bankabruf sinnvoll (0.4).
- **Früher Banktest:** Das kleine, nur lesende Testprogramm entsteht, sobald die FinTS-Produktnummer vorliegt.

## 3. Ablauf je Version

Umsetzen, Tests ausführen, `CHANGELOG.md`, Handbücher, Anforderungsmatrix und Testreport nachtragen, CI abwarten,
Übernahme nach `main` durch den Auftraggeber freigeben lassen, Tag `vX.Y.Z` setzen.
