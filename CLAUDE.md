# CLAUDE.md – Arbeitsregeln für VAMIREO.banking

Grundlagen in dieser Rangfolge:

1. **VAMIREO-Systemvorgabe** – https://github.com/tomi-w80/VAMIREO.sys/blob/main/TECHNISCHE_ANFORDERUNGEN_VAMIREO.md
   (eingesehen: Fassung 1.3). Sie wird referenziert, nicht kopiert. Vor jeder Phase auf eine neuere Fassung prüfen.
2. **Pflichtenheft** – `docs/PFLICHTENHEFT_VAMIREO.banking.md`. Kennungen `B-…` bleiben dauerhaft.
3. Planungsdokumente in `docs/`, Grundsatzentscheidungen in `docs/adr/`.

Der aktuelle Stand steht in `docs/ENTWICKLUNGSPLAN.md` (Zeile „Aktueller Projektstatus“).

## Nicht verhandelbare Regeln

1. **Das Repository ist öffentlich.** Keine echten Kontoauszüge, IBANs, Kennungen, Namen oder die FinTS-Produktnummer in
   Code, Tests, Commits, Bildern, Tickets oder externen Diensten (B-X-05). Nur fiktive Daten.
2. **PIN und TAN** nie protokollieren, per E-Mail senden oder anzeigen. Eine TAN wird nie gespeichert; eine PIN nur auf
   ausdrücklichen Wunsch je Zugang und verschlüsselt (B-F-09).
3. **Echte Bankabrufe nur durch den Auftraggeber auf seinem Server** (B-X-06). Simulationen sind als solche gekennzeichnet.
4. **Nicht freigegebene Konten sind nirgends erkennbar** (B-R-06). Jeder Zugriff auf Konten läuft über
   `app/authz/accounts.py` (`visible_accounts`, `account_or_404`), nie über eine eigene Abfrage.
5. Jeder Endpunkt prüft ein Recht aus `app/authz`; den Rechteabdeckungstest nicht umgehen.
6. **Systemadministration hat keine fachlichen Rechte** und kann sich keine geben. Neue Benutzer haben keine Rechte.
7. **Zwei-Faktor für alle bei jeder Anmeldung**, ohne „Gerät merken“ (B-X-02). Ein Passkey mit Prüfung der Person zählt als
   Zwei-Faktor, aber nie für Verwaltungsrechte (B-X-08).
8. **Beträge nie als Gleitkommazahl:** `Decimal`/`numeric`, in der Schnittstelle als Text (B-K-06).
9. Keine Geheimnisse in Repository, Protokollen oder API-Antworten. Das Audit-Protokoll enthält keine Kontonamen,
   IBANs oder Beträge.
10. Original-Logo in `assets/branding/` unverändert lassen; Zuschnitte erzeugt `scripts/make-app-icons.py`.
11. Keine Platzhalter: Nicht umgesetzte Funktionen erscheinen weder in der Oberfläche noch als umgesetzt in der Matrix.
12. Keine externen Laufzeitdienste (CDN, Webfonts, Analyse, KI). Ausnahme ist allein die Bankanbindung.
13. Andere VAMIREO-Repositories nicht ändern; Verbesserungen als Vorschlag dokumentieren.

## Arbeitsweise

- Oberfläche, Meldungen und Dokumentation auf Deutsch, Code-Bezeichner auf Englisch.
- Zeitpunkte in UTC speichern, Fachdaten als `date` in Europe/Berlin.
- Arbeitszweig → `main` nach grüner CI und Freigabe; danach Tag `vX.Y.Z`. Gesetzte Tags nie verschieben.
- Bedienung oder Administration geändert: Handbuch im selben Commit nachtragen. `CHANGELOG.md` speist die Software-Info
  und die Update-Mitteilung.
- Nicht ausgeführte Tests nie als bestanden ausweisen.
- Entscheidungen des Auftraggebers in Pflichtenheft Abschnitt 16 eintragen, statt sie still festzulegen.
