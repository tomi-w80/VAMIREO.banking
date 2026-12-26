# Entwicklungsplan – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Aktueller Projektstatus | Phase 0.1 (Grundausstattung, Personen, Kontenfreigaben, Konten) umgesetzt; **nicht produktionsbereit** |
| Stand | 26.12.2026, Version 0.1.0 |
| Grundlage | Pflichtenheft Abschnitt 14 |

## 1. Phasen

| Version | Inhalt | Voraussetzung | Stand |
|---|---|---|---|
| 0.1.x | Grundausstattung, Personen und Kontenfreigaben, Konten, ADR Bankanbindung | Pflichtenheft | umgesetzt |
| 0.2.x | Offline-Konten: manuelle Buchungen, CSV-, Excel- und PDF-Import, Profil easybank-Kreditkarte | Musterdateien (OE-02) | offen |
| 0.3.x | Kategorien, Aufteilung, Regeln, Umbuchungen | – | offen |
| 0.4.x | FinTS: Harzer Volksbank, danach Postbank | Produktnummer (OE-03), Freigabe Echttest | offen |
| 0.5.x | Auswertungen, Export, Budgets, Benachrichtigungen | – | offen |
| 0.6.x | SOLL-Funktionen, ggf. Übernahme aus WISO Mein Geld | OE-10 | offen |
| 0.9.x | Parallelbetrieb, Wiederherstellung, Sicherheitsprüfung, Gerätetests | – | offen |
| 1.0.0 | Freigabe nach Abnahme aller MUSS-Anforderungen | Definition of Done | offen |

## 2. In 0.1.0 noch nicht enthalten

- **Buchungen:** Der Kontostand ist der Anfangssaldo. Buchungen und Import kommen mit 0.2.
- **Online- und Offline-Kennzeichen (B-K-01, B-K-04):** erst mit dem Bankabruf sinnvoll (0.4).
- **Früher Banktest:** Das kleine, nur lesende Testprogramm entsteht, sobald die FinTS-Produktnummer vorliegt.

## 3. Ablauf je Version

Umsetzen, Tests ausführen, `CHANGELOG.md`, Handbücher, Anforderungsmatrix und Testreport nachtragen, CI abwarten,
Übernahme nach `main` durch den Auftraggeber freigeben lassen, Tag `vX.Y.Z` setzen.
