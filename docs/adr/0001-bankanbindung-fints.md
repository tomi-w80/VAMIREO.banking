# ADR 0001 – Bankanbindung über FinTS

| | |
|---|---|
| Status | **Vorgeschlagen**; endgültig nach dem frühen Banktest (Pflichtenheft Abschnitt 14) |
| Datum | 26.12.2026 |
| Anforderungen | B-F-01 bis B-F-09, B-X-05, B-X-06 |

## Kontext

VAMIREO.banking soll Konten und Umsätze der Harzer Volksbank und der Postbank abrufen. Die Bibliotheken wurden für
[VAMIREO.verein, ADR 0001](https://github.com/tomi-w80/VAMIREO.verein/blob/main/docs/adr/0001-bankanbindung-fints.md)
verglichen (HBCI4Java, Hibiscus Server, python-fints). Der Vergleich gilt hier ebenso und wird nicht wiederholt. Eine
Verbindung zu einer Bank wurde bisher **nicht** aufgebaut.

## Entscheidung

1. **Eigene Schnittstelle `BankingAdapter`** im Backend, unabhängig von der Bibliothek, dazu ein als „Simulation“
   gekennzeichneter Adapter für Entwicklung und Tests.
2. **Erste Umsetzung mit python-fints.** Sie braucht keine zweite Laufzeitumgebung, und ein Vorgang mit TAN lässt sich
   unterbrechen und fortsetzen.
3. **Rückfall: HBCI4Java** (die Bibliothek unter Hibiscus) als interner Dienst ohne veröffentlichten Port, falls
   python-fints an einer der beiden Banken scheitert.
4. **Hibiscus selbst wird nicht verwendet:** Es bringt eigene Datenhaltung und Oberfläche mit.
5. **Nur lesen.** Version 1.0 sendet keine Aufträge an Banken.
6. **Ausgehende Verbindungen** nur zu den eingerichteten FinTS-Adressen, Zertifikatsprüfung nicht abschaltbar. Keine
   automatische Wiederholung mit PIN oder TAN.
7. **PIN** standardmäßig nur für den laufenden Abruf; auf Wunsch je Zugang verschlüsselt gespeichert (OE-01). Die TAN
   wird nie gespeichert.

## Folgen

- In 0.1 bis 0.3 gibt es keine Bankbibliothek im Code und keine Verbindung zu Banken.
- Jede FinTS-Software braucht eine eigene Produktnummer der Deutschen Kreditwirtschaft (OE-03). Ohne sie kein Echttest.
- Der Auftraggeber testet zuerst nur lesend auf seinem Server. Danach wird dieser ADR angenommen oder geändert.
