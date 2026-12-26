# Benutzerhandbuch – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Version | 0.2.0 |
| Stand | 26.12.2026 |
| Zielgruppe | alle Personen des Haushalts |

> **Stand 0.2.0:** Sie können Konten führen und freigeben, von Hand buchen und Kontoauszüge importieren. Kategorien und
> Umbuchungen folgen mit Version 0.3, der Abruf bei der Bank mit 0.4. Die Anwendung ist **nicht produktionsbereit**.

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
steht, woher er stammt. Er ist der Anfangssaldo oder daraus und den Buchungen berechnet. Der **Gesamtsaldo** zählt nur Konten, die Sie sehen, die
aktiv sind und die zum Gesamtsaldo zählen.

### 2.2 Konto anlegen

**Konten → Kontenliste → Konto anlegen** (Rolle Eltern)

| Feld | Hinweis |
|---|---|
| Bezeichnung, Kontoart | Pflicht |
| Bank, Inhaber, IBAN | freiwillig; dieselbe IBAN gibt es nur einmal |
| Letzte vier Ziffern der Karte | nur bei Kreditkarten; die ganze Nummer wird nie gespeichert |
| Anfangssaldo und Datum | Stand am **Ende** des Tages, am besten aus dem letzten Kontoauszug. Schulden mit Minus, z. B. `-250,00` bei einer Kreditkarte. Buchungen ab dem Folgetag zählen dazu; ältere lassen sich ergänzen, ohne den Kontostand zu ändern |
| Gruppe, Farbe | nur zur Gliederung, z. B. „Alltag“, „Kinder“ |
| Zählt zum Gesamtsaldo | abschalten z. B. bei einem Darlehen |

Ein neues Konto sehen nur Sie und Personen, die alle Konten verwalten. Kinder sehen es erst nach einer Freigabe.

### 2.3 Ändern, archivieren, löschen

Auf der Seite des Kontos unter **Kontodaten und Freigaben bearbeiten**, mit der Stufe Verwalten. **Archivieren** nimmt das Konto aus dem Gesamtsaldo und behält alle
Angaben; es lässt sich wiederherstellen. **Endgültig löschen** geht nur bei archivierten Konten, entfernt auch
Buchungen und Auszüge und lässt sich nicht rückgängig machen. Die Rückfrage nennt die Zahl der Buchungen.

## 3. Umsätze

### 3.1 Ansehen und suchen

Die letzten Umsätze stehen auf der Seite des Kontos, alle unter **Konten → Umsätze**. Die Suche findet Namen, Texte,
Notizen, IBANs und Beträge (`12,50`). Mehrere Wörter müssen alle vorkommen. Die Summen gelten für alle gefundenen
Umsätze, nicht nur für die angezeigte Seite.

### 3.2 Von Hand buchen

**Buchung erfassen** auf der Seite des Kontos oder unter Umsätze (Stufe Bearbeiten). Wählen Sie Ausgabe oder Einnahme,
geben Sie den Betrag ohne Vorzeichen an und sagen Sie, an wen, von wem oder wofür. Frühere Namen werden vorgeschlagen.
Ein Tipp auf die Buchung öffnet sie zum Ändern oder Löschen.

### 3.3 Eigener Name und Notiz

Bei importierten Umsätzen bleiben die Angaben der Bank unverändert. Sie können einen **eigenen Namen** vergeben, der sie
in der Liste ersetzt, und eine **Notiz** ergänzen.

## 4. Kontoauszüge importieren

1. **Konten → Auszüge importieren** öffnen. Konto wählen oder „Automatisch erkennen“ lassen. Das klappt, wenn die Datei
   eine IBAN nennt, die bei einem Ihrer Konten eingetragen ist.
2. Eine oder mehrere Dateien wählen. **Es wird noch nichts gebucht.**
3. Vorschau prüfen und **Umsätze übernehmen**.

| Datei | Hinweis |
|---|---|
| CSV, Excel (XLSX) | Spalten werden vorgeschlagen und lassen sich zuordnen |
| CAMT (auch ZIP), MT940 | werden ohne Zuordnung gelesen |
| PDF der easybank-Kreditkarte | „Transaktionsansicht“ aus dem Online-Banking, siehe 4.4 |
| andere PDF | werden nur beim Konto **abgelegt**; Umsätze bitte von Hand buchen oder zusätzlich CSV/Excel importieren |

Gibt es mehrere Formate, nehmen Sie CAMT: Es enthält Salden und eindeutige Referenzen. Je Datei sind 10 MB und
20.000 Umsätze möglich.

### 4.1 Was die Vorschau zeigt

| Kennzeichen | Bedeutung | Vorgabe |
|---|---|---|
| Neu | noch nicht vorhanden | übernehmen |
| Schon von Hand erfasst | gleicher Betrag, höchstens fünf Tage Abstand | zusammenführen; Ihre Notiz bleibt |
| Vermutlich vorhanden | gleicher Tag und Betrag wie ein früherer Import | auslassen; bei zwei echten gleichen Käufen „Trotzdem buchen“ |
| Bereits vorhanden | gleiche Bankreferenz | wird nie doppelt gebucht |
| Vorgemerkt | von der Bank noch nicht gebucht | kommt mit einem späteren Auszug |
| Nicht lesbar | Datum oder Betrag fehlt oder ist unklar | wird nicht übernommen |

Nennt die Datei einen Endsaldo, vergleicht die Anwendung ihn mit dem Kontostand. Bei Abweichungen oder unlesbaren Zeilen
müssen Sie ausdrücklich bestätigen. Häufigste Ursache: Ein Auszug dazwischen fehlt, oder der Anfangssaldo stimmt nicht.

### 4.2 Spalten zuordnen

Erkennt die Anwendung die Spalten nicht, wählen Sie Buchungstag und Betrag, am besten auch Gegenseite und
Verwendungszweck. Stehen Ausgaben ohne Minus in der Datei, setzen Sie **Vorzeichen umkehren**. Die Zuordnung wird mit der
Übernahme für dieses Konto gemerkt. Ändert die Bank später ihre Spalten, fragt die Anwendung nach, statt falsch zu buchen.

### 4.3 Import zurücknehmen

Unter **Auszüge importieren** die Datei öffnen und **Import zurücknehmen** wählen. Die Rückfrage nennt, was entfernt wird
und wo eigene Namen oder Notizen verloren gehen. Zusammengeführte Buchungen werden wieder zu Ihren Handbuchungen. Danach
steht die Vorschau erneut bereit, oder Sie verwerfen die Datei.

### 4.4 easybank-Kreditkarte

1. Legen Sie einmalig ein Konto der Art **Kreditkarte** an und tragen Sie die IBAN ein, die oben in der PDF-Datei steht.
   Den Anfangssaldo entnehmen Sie der letzten Abrechnung, bei offenem Betrag mit Minus.
2. Speichern Sie im Online-Banking die Umsatzliste („Transaktionsansicht“) als PDF und importieren Sie sie. Das Konto wird
   erkannt.

- Der Buchungstag ist das zweite „Buchungsdatum“ der Bank; das erste, der Tag des Einkaufs, steht als Wertstellung dabei.
- „Noch nicht abgerechnet“ heißt gebucht, aber noch nicht in einer Monatsabrechnung. Diese Umsätze werden übernommen.
- Jeder Umsatz hat eine Referenznummer. Überschneiden sich zwei Dateien, wird deshalb nichts doppelt gebucht.
- Der Kontostand wird mit „Verfügungsrahmen minus Kreditrahmen“ verglichen. Weicht er ab, fehlen meist ältere Umsätze,
  oder der Anfangssaldo stimmt nicht.
- Die Monatsabrechnung als PDF hat einen anderen Aufbau und wird bisher nur abgelegt.

## 5. Personen und Freigaben

**Haushalt → Personen und Freigaben** (Rolle Eltern)

Wählen Sie je Person und Konto die Stufe. Die Änderung gilt sofort.

| Stufe | Bedeutung |
|---|---|
| Kein Zugriff | Das Konto ist für die Person nirgends erkennbar |
| Sehen | Saldo, Umsätze, Kontodaten und importierte Dateien |
| Bearbeiten | zusätzlich buchen und Auszüge importieren |
| Verwalten | zusätzlich Kontodaten ändern, archivieren und löschen |

- **Eltern** sehen und verwalten alle Konten, auch künftige. Das lässt sich nur über die Rolle ändern.
- **Mitlesen** erlaubt höchstens Sehen.
- **„Was sieht …?“** zeigt genau die Kontenliste, die diese Person selbst sieht.
- Dieselbe Einstellung finden Sie auf der Seite jedes Kontos unter „Wer sieht dieses Konto?“.

## 6. Oberfläche und Einstellungen

- **Links** steht die Navigation, auf dem Smartphone hinter der Schaltfläche oben links. Der Reiter **sys** erscheint nur
  mit Verwaltungsrechten. Unten können Links zu anderen VAMIREO-Anwendungen stehen.
- **Glocke:** Benachrichtigungen. Eltern erfahren hier, wenn eine weitere Person Zugriff auf alle Konten erhält. Gelesene
  Einträge werden nach 90 Tagen gelöscht (Standardwert).
- **Zahnrad:** Profilbild, Darstellung (hell, dunkel, wie das Gerät), Passwort und **neue Wiederherstellungscodes**. Die
  bisherigen Codes werden dabei ungültig.
- Alles ist mit der Tastatur bedienbar.

## 7. Info und Handbuch

Im Profilmenü unter **Info und Handbuch** stehen die installierte Version mit allen Änderungen und die Handbücher mit
Suche und Druckansicht. Nach einem Update erhalten Sie einmal eine E-Mail mit den Neuerungen, wenn der E-Mail-Versand
eingerichtet und Ihre Adresse hinterlegt ist.

## 8. Als App installieren

| Gerät | So geht es |
|---|---|
| Windows, macOS (Edge, Chrome) | Profilmenü → **„Als App installieren“** oder im Browsermenü „Apps“ → „Diese Website als App installieren“. |
| Android (Chrome) | Profilmenü → **„Als App installieren“** oder Browsermenü (⋮) → „App installieren“. |
| iPhone und iPad (Safari) | Teilen-Symbol → **„Zum Home-Bildschirm“**. |

Die App braucht eine Verbindung zum Server. Kontodaten werden nicht auf dem Gerät gespeichert. Die Installation wurde
noch nicht auf allen Geräten geprüft.

## 9. Sicherheit

- Geben Sie Passwörter, Codes, PIN und TAN niemals weiter, auch nicht an die Administration.
- Nutzen Sie die Anwendung im Heimnetz oder über VPN.
