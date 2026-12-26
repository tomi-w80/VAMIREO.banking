# ADR 0002 – Herkunft der Grundausstattung

| | |
|---|---|
| Status | Angenommen |
| Datum | 26.12.2026 |
| Anforderungen | TA-Z01, B-X-01 |

## Entscheidung

Die Grundausstattung (Anmeldung, Rechte, sys-Bereich, E-Mail, Oberflächenrahmen, Skripte, CI) stammt aus
[VAMIREO.verein](https://github.com/tomi-w80/VAMIREO.verein), Commit `e2c3a18` (Version 0.1.0), mit den allgemeinen
Verbesserungen bis `8a7974a` (Version 0.5.3): getrennte Rechte zum Ansehen und Ändern, Sicherungs-, Update- und
Installationsskripte. Beide Anwendungen stehen unter GPL-3.0-or-later. Fachlicher Code des Vereins wurde entfernt.

## Bewusste Unterschiede

| Thema | VAMIREO.banking |
|---|---|
| Zwei-Faktor-Anmeldung | für alle Personen und jede Anmeldeart Pflicht, nicht abschaltbar (B-X-02) |
| Falsche Zwei-Faktor-Codes | begrenzt; danach endet die Sitzung und die Eingabe ist vorübergehend gesperrt |
| Wiederherstellungscodes | 10 statt 8 (TA-P02) und selbst erneuerbar |
| Anmeldeformular | ein Formular, die Kontoart wird erkannt (TA-A02) |
| Darstellung | hell, dunkel und „wie das Gerät“ (TA-D01) |
| Fachliche Rechte | Freigabe je Person und Konto statt nur nach Rolle (B-R-02) |

## Vorschläge für VAMIREO.verein und die Vorlage

An anderen Repositories wurde nichts geändert. Beim Übernehmen fiel auf:

1. **Fehler:** Wird bei aktiver Zwei-Faktor-Anmeldung das Passwort zurückgesetzt, verlangt der Server gleichzeitig den
   Passwortwechsel und den Code und weist beides ab. Die Person kommt nicht mehr hinein, bis auch die
   Zwei-Faktor-Anmeldung zurückgesetzt wird. Hier behoben (`services/auth.py`, `authz/deps.py`).
2. Falsche Zwei-Faktor-Codes sind nicht begrenzt.
3. Auf 360 px Breite ragt die Kopfzeile über den Bildschirmrand (TA-D02).
4. Die Navigation lässt sich am Computer nicht auf eine Symbolleiste einklappen (TA-N04), auch hier noch nicht.
