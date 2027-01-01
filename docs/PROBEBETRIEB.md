# Probebetrieb – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 30.12.2026, Version 0.10.0 |
| Zweck | Prüfungen, die nur der Haushalt selbst mit eigenen Geräten, Konten und Banken machen kann |
| Danach | Freigabe von Version 1.0, wenn alle Punkte erledigt oder bewusst zurückgestellt sind |

Führen Sie das bisherige Programm während des Probebetriebs weiter, am besten einen vollen Monat. Ergebnisse gehören
**nicht** mit echten Daten in dieses öffentliche Repository: Melden Sie nur, was nicht stimmt, ohne Namen, IBAN, Beträge
oder Bildschirmfotos von Konten.

## 1. Vor dem Start

- [ ] Version 0.10.0 installiert, alle Dienste `healthy` (`INSTALLATION.md` Abschnitt 3.3 oder 5.3)
- [ ] Zugriff nur über HTTPS im Heimnetz oder VPN; Port im Router **nicht** freigegeben
- [ ] `master_key` und `backup_key` getrennt vom Server gesichert (Abschnitt 3.2)
- [ ] Tägliche Sicherung eingerichtet, mit Kopie auf einem zweiten Gerät (Abschnitt 5.1)
- [ ] Eigenes Benutzerkonto je Person, Wiederherstellungscodes sicher abgelegt
- [ ] E-Mail-Versand eingerichtet und Testnachricht angekommen (freiwillig)

## 2. Konten und Personen

- [ ] Alle Konten mit richtigem Anfangssaldo und Datum angelegt
- [ ] **Haushalt → Personen und Freigaben:** „Was sieht …?“ für jedes Kind geprüft
- [ ] Mit dem Benutzerkonto eines Kindes angemeldet: Es sieht nur seine Konten, auch bei Umsätzen und Auswertungen

## 3. easybank-Kreditkarte

- [ ] Transaktionsansicht als PDF importiert, alle Zeilen lesbar
- [ ] Eine Liste **über mehrere Seiten** importiert, keine Zeile fehlt am Seitenumbruch
- [ ] Dieselbe Datei noch einmal importiert: Alles wird als vorhanden erkannt
- [ ] Kontostand stimmt mit der Bank überein
- [ ] Monatliche Abbuchung vom Girokonto zählt als Umbuchung, nicht als Ausgabe
- [ ] Importordner probiert (freiwillig)

## 4. Bankabruf (erst mit FinTS-Produktnummer)

Zuerst die Harzer Volksbank, danach die Postbank. Beginnen Sie mit dem Testabruf im Terminal (`ADMINISTRATION.md`
Abschnitt 16.3), dann in der Anwendung. Die Anwendung liest nur; Überweisungen gibt es nicht.

**Bei einer Ablehnung nicht wiederholt probieren.** Nach mehreren falschen Versuchen sperrt die Bank den Zugang.

| Prüfung | Volksbank | Postbank |
|---|---|---|
| Zugang eingerichtet, Freigabe in der Bank-App angekommen | ☐ | ☐ |
| Alle erwarteten Konten erscheinen; fehlende notiert | ☐ | ☐ |
| Salden stimmen mit dem Online-Banking überein | ☐ | ☐ |
| Zweiter Abruf erzeugt keine doppelten Buchungen | ☐ | ☐ |
| Notiert: ältester gelieferter Umsatz | ☐ | ☐ |
| Notiert: wie oft die Bank eine neue Freigabe verlangt | ☐ | ☐ |
| Automatischer Abruf mit gespeicherter PIN läuft (freiwillig) | ☐ | ☐ |

## 5. Geräte

| Prüfung | Android (Chrome) | iPhone/iPad (Safari) | Windows/macOS |
|---|---|---|---|
| Als App installiert (Benutzerhandbuch Abschnitt 11) | ☐ | ☐ | ☐ |
| Anmelden mit Code, auch nach Schließen der App | ☐ | ☐ | ☐ |
| Fingerabdruck oder Gesicht einrichten und damit anmelden, auch in der installierten App | ☐ | ☐ | ☐ |
| Umsätze suchen, Kategorie zuordnen, Buchung erfassen | ☐ | ☐ | ☐ |
| PDF hochladen und Beleg ansehen | ☐ | ☐ | ☐ |
| Dunkle Darstellung und große Schrift lesbar | ☐ | ☐ | ☐ |

Nutzt jemand ein Vorleseprogramm oder nur die Tastatur, probieren Sie Anmelden, Buchen und Zuordnen auch damit.

## 6. Wiederherstellung üben

Eine Sicherung, die nie zurückgespielt wurde, ist keine. Am besten auf einem zweiten Rechner oder in einer virtuellen
Maschine, **nicht** über die laufende Installation:

- [ ] Gleiche Version installiert, dieselben Schlüssel (`master_key`, `backup_key`) eingesetzt
- [ ] `scripts/restore.sh` mit der letzten Sicherung ausgeführt
- [ ] Kontostände, Umbuchungen, Freigaben und ein Beleg stichprobenartig verglichen
- [ ] Testsystem danach gelöscht

## 7. Nach einem Monat

- [ ] Monatssummen mit dem bisherigen Programm verglichen, Abweichungen geklärt
- [ ] Vorschau und Budgets passen zum Alltag
- [ ] Liste fehlender Funktionen erstellt (Pflichtenheft OE-10)
- [ ] Entschieden: Freigabe von Version 1.0 oder weitere Korrekturen
