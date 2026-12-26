# Benutzerhandbuch – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Version | 0.1.0 |
| Stand | 26.12.2026 |
| Zielgruppe | alle Personen des Haushalts |

> **Stand 0.1.0:** Sie können Konten anlegen und freigeben. Buchungen und der Import von Kontoauszügen folgen mit
> Version 0.2, der Abruf bei der Bank mit 0.4. Die Anwendung ist **nicht produktionsbereit**.

Personen und Rollen richtet die Systemadministration ein (Administrationshandbuch). Beide Handbücher finden Sie auch in
der Anwendung im Profilmenü unter **Info und Handbuch**.

## 1. Anmelden

1. Öffnen Sie `https://<Adresse>/app/` und geben Sie Benutzername und Passwort ein.
2. Geben Sie den sechsstelligen Code aus Ihrer Authenticator-App ein. Das ist **bei jeder Anmeldung** nötig, für alle.

**Beim ersten Mal** ändern Sie zuerst das Startpasswort (mindestens 12 Zeichen). Danach scannen Sie den QR-Code mit einer
Authenticator-App. Sie erhalten **zehn Wiederherstellungscodes**. Bewahren Sie sie getrennt vom Smartphone auf: Jeder
ersetzt einmal den Code aus der App.

- **Smartphone verloren:** Melden Sie sich mit einem Wiederherstellungscode an. Sind keine mehr da, setzt die
  Systemadministration die Zwei-Faktor-Anmeldung zurück.
- **Mehrfach falscher Code:** Die Eingabe ist vorübergehend gesperrt. Warten Sie 15 Minuten.
- Nach 30 Minuten ohne Aktivität werden Sie abgemeldet (Standardwert).
- Ist die Windows-Anmeldung eingerichtet, entfällt das Passwort, nicht aber der Code.

## 2. Konten

### 2.1 Übersicht und Kontenliste

Die **Übersicht** und **Konten → Kontenliste** zeigen alle Konten, die Sie sehen dürfen, nach Gruppen. Unter jedem Saldo
steht, woher er stammt. In 0.1.0 ist das immer der Anfangssaldo. Der **Gesamtsaldo** zählt nur Konten, die Sie sehen, die
aktiv sind und die zum Gesamtsaldo zählen.

### 2.2 Konto anlegen

**Konten → Kontenliste → Konto anlegen** (Rolle Eltern)

| Feld | Hinweis |
|---|---|
| Bezeichnung, Kontoart | Pflicht |
| Bank, Inhaber, IBAN | freiwillig; dieselbe IBAN gibt es nur einmal |
| Letzte vier Ziffern der Karte | nur bei Kreditkarten; die ganze Nummer wird nie gespeichert |
| Anfangssaldo und Datum | Stand am **Ende** des Tages, am besten aus dem letzten Kontoauszug. Schulden mit Minus, z. B. `-250,00` bei einer Kreditkarte |
| Gruppe, Farbe | nur zur Gliederung, z. B. „Alltag“, „Kinder“ |
| Zählt zum Gesamtsaldo | abschalten z. B. bei einem Darlehen |

Ein neues Konto sehen nur Sie und Personen, die alle Konten verwalten. Kinder sehen es erst nach einer Freigabe.

### 2.3 Ändern, archivieren, löschen

Auf der Seite des Kontos, mit der Stufe Verwalten. **Archivieren** nimmt das Konto aus dem Gesamtsaldo und behält alle
Angaben; es lässt sich wiederherstellen. **Endgültig löschen** geht nur bei archivierten Konten und lässt sich nicht
rückgängig machen.

## 3. Personen und Freigaben

**Haushalt → Personen und Freigaben** (Rolle Eltern)

Wählen Sie je Person und Konto die Stufe. Die Änderung gilt sofort.

| Stufe | Bedeutung |
|---|---|
| Kein Zugriff | Das Konto ist für die Person nirgends erkennbar |
| Sehen | Saldo und Kontodaten |
| Bearbeiten | künftig auch Buchungen und Kategorien; in 0.1.0 wie Sehen |
| Verwalten | zusätzlich Kontodaten ändern, archivieren und löschen |

- **Eltern** sehen und verwalten alle Konten, auch künftige. Das lässt sich nur über die Rolle ändern.
- **Mitlesen** erlaubt höchstens Sehen.
- **„Was sieht …?“** zeigt genau die Kontenliste, die diese Person selbst sieht.
- Dieselbe Einstellung finden Sie auf der Seite jedes Kontos unter „Wer sieht dieses Konto?“.

## 4. Oberfläche und Einstellungen

- **Links** steht die Navigation, auf dem Smartphone hinter der Schaltfläche oben links. Der Reiter **sys** erscheint nur
  mit Verwaltungsrechten. Unten können Links zu anderen VAMIREO-Anwendungen stehen.
- **Glocke:** Benachrichtigungen. Eltern erfahren hier, wenn eine weitere Person Zugriff auf alle Konten erhält. Gelesene
  Einträge werden nach 90 Tagen gelöscht (Standardwert).
- **Zahnrad:** Profilbild, Darstellung (hell, dunkel, wie das Gerät), Passwort und **neue Wiederherstellungscodes**. Die
  bisherigen Codes werden dabei ungültig.
- Alles ist mit der Tastatur bedienbar.

## 5. Info und Handbuch

Im Profilmenü unter **Info und Handbuch** stehen die installierte Version mit allen Änderungen und die Handbücher mit
Suche und Druckansicht. Nach einem Update erhalten Sie einmal eine E-Mail mit den Neuerungen, wenn der E-Mail-Versand
eingerichtet und Ihre Adresse hinterlegt ist.

## 6. Als App installieren

| Gerät | So geht es |
|---|---|
| Windows, macOS (Edge, Chrome) | Profilmenü → **„Als App installieren“** oder im Browsermenü „Apps“ → „Diese Website als App installieren“. |
| Android (Chrome) | Profilmenü → **„Als App installieren“** oder Browsermenü (⋮) → „App installieren“. |
| iPhone und iPad (Safari) | Teilen-Symbol → **„Zum Home-Bildschirm“**. |

Die App braucht eine Verbindung zum Server. Kontodaten werden nicht auf dem Gerät gespeichert. Die Installation wurde
noch nicht auf allen Geräten geprüft.

## 7. Sicherheit

- Geben Sie Passwörter, Codes, PIN und TAN niemals weiter, auch nicht an die Administration.
- Nutzen Sie die Anwendung im Heimnetz oder über VPN.
