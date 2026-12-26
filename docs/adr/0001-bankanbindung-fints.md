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
Verbindung zu einer echten Bank wurde bisher **nicht** aufgebaut.

## Entscheidung

1. **Eigene Schnittstelle** (`app/banking/base.py`) im Backend, unabhängig von der Bibliothek, dazu ein als „Simulation“
   gekennzeichneter Adapter für Entwicklung und Tests.
2. **Erste Umsetzung mit python-fints.** Sie braucht keine zweite Laufzeitumgebung. Den Ablauf mit Freigabe und TAN
   regelt ADR 0003.
3. **Rückfall: HBCI4Java** (die Bibliothek unter Hibiscus) als interner Dienst ohne veröffentlichten Port, falls
   python-fints an einer der beiden Banken scheitert.
4. **Hibiscus selbst wird nicht verwendet:** Es bringt eigene Datenhaltung und Oberfläche mit.
5. **Nur lesen.** Version 1.0 sendet keine Aufträge an Banken.
6. **Ausgehende Verbindungen** nur zu den eingerichteten FinTS-Adressen, Zertifikatsprüfung nicht abschaltbar. Keine
   automatische Wiederholung mit PIN oder TAN.
7. **PIN** standardmäßig nur für den laufenden Abruf; auf Wunsch je Zugang verschlüsselt gespeichert (OE-01). Die TAN
   wird nie gespeichert.

## Folgen

- Seit 0.4.0 ist python-fints 5.0.1 eingebunden (LGPL-3.0), geprüft nur gegen einen nachgestellten FinTS-Server und die
  Simulationsbank.
- Jede FinTS-Software braucht eine eigene Produktnummer der Deutschen Kreditwirtschaft (OE-03). Ohne sie kein Echttest.
- Der Auftraggeber testet zuerst nur lesend auf seinem Server (`python -m app.banking.probe`, Administrationshandbuch
  Abschnitt 16). Danach wird dieser ADR angenommen oder geändert.
