# Benutzerhandbuch – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Version | 0.10.0 |
| Stand | 30.12.2026 |
| Zielgruppe | alle Personen des Haushalts |

> **Stand 0.10.0:** Sie können Konten führen und freigeben, bei der Bank abrufen, von Hand buchen, Kontoauszüge
> importieren, Buchungen zuordnen, Belege ablegen und auswerten. Der Bankabruf ist bisher nur mit einer Simulation geprüft. Die Anwendung ist **nicht
> produktionsbereit**.

Personen und Rollen richtet die Systemadministration ein (Administrationshandbuch). Beide Handbücher finden Sie auch in
der Anwendung im Profilmenü unter **Info und Handbuch**.

## 1. Anmelden

1. Öffnen Sie `https://<Adresse>/app/` und geben Sie Benutzername und Passwort ein.
2. Geben Sie den sechsstelligen Code aus Ihrer Authenticator-App ein. Das ist **bei jeder Anmeldung mit Passwort** nötig,
   für alle. Schneller geht es mit dem Fingerabdruck (Abschnitt 1.1).

**Beim ersten Mal** ändern Sie zuerst das Startpasswort (mindestens 12 Zeichen). Danach scannen Sie den QR-Code mit einer
Authenticator-App. Sie erhalten **zehn Wiederherstellungscodes**. Bewahren Sie sie getrennt vom Smartphone auf: Jeder
ersetzt einmal den Code aus der App.

- **Smartphone verloren:** Melden Sie sich mit einem Wiederherstellungscode an. Sind keine mehr da, setzt die
  Systemadministration die Zwei-Faktor-Anmeldung zurück.
- **Mehrfach falscher Code:** Die Eingabe ist vorübergehend gesperrt. Warten Sie 15 Minuten.
- Nach 30 Minuten ohne Aktivität werden Sie abgemeldet (Standardwert).
- Ist die Windows-Anmeldung eingerichtet, entfällt das Passwort, nicht aber der Code.

### 1.1 Mit Fingerabdruck anmelden

Auf eingerichteten Geräten ersetzt der Fingerabdruck Passwort **und** Code. Gesicht oder Gerätesperre gehen ebenso, am PC
zum Beispiel Windows Hello oder Touch ID. Richten Sie jedes Gerät einmal ein:

1. Melden Sie sich **auf diesem Gerät** mit Passwort und Code an und öffnen Sie das Zahnrad, dann **Anmeldung mit
   Fingerabdruck**.
2. Geben Sie eine Bezeichnung und den aktuellen Code aus der App ein. Jeder Code gilt nur einmal: Warten Sie direkt nach der
   Anmeldung auf den nächsten.
3. Wählen Sie **„Fingerabdruck einrichten“** und bestätigen Sie am Gerät.

Danach genügt auf der Anmeldeseite **„Mit Fingerabdruck anmelden“**.

- **Gerätesperre:** Wer die PIN Ihres Handys kennt und es in der Hand hat, kommt damit auch hinein. Hinterlegen Sie auf dem
  Gerät keine fremden Fingerabdrücke.
- **Sicherung durch das Gerät:** Smartphones sichern den Schlüssel meist in Ihrem Google- oder Apple-Konto, damit er auch auf
  Ihren anderen Geräten gilt. Die Liste zeigt das an. Schützen Sie dieses Konto gut. Ihr Fingerabdruck wird nie übertragen.
- **Gerät verloren oder verkauft:** Entfernen Sie es in der Liste. Es wird sofort abgemeldet. Löschen Sie den Passkey
  zusätzlich in den Einstellungen des Geräts, sonst bietet es ihn weiter an.
- **Keine Schaltfläche zu sehen?** Öffnen Sie die Anwendung unter der Adresse, die Ihre Systemadministration nennt, nicht
  über eine IP-Adresse.
- **Verwaltungsrechte:** Wer sie hat, meldet sich immer mit Passwort und Code an.

## 2. Konten

### 2.1 Übersicht und Kontenliste

Die **Übersicht** und **Konten → Kontenliste** zeigen alle Konten, die Sie sehen dürfen, nach Gruppen. Unter jedem Saldo
steht, woher er stammt: Anfangssaldo, daraus und den Buchungen berechnet oder von der Bank gemeldet. **online** heißt, das
Konto wird bei der Bank abgerufen, **offline**, Sie führen es selbst. Der **Gesamtsaldo** zählt nur Konten, die Sie sehen, die
aktiv sind und die zum Gesamtsaldo zählen. **Offene Aufgaben** nennt Buchungen ohne Kategorie, Umbuchungen,
Bankzugänge, Kontoauszüge und wiederkehrende Buchungen, die auf Sie warten. Darunter stehen Einnahmen und Ausgaben des laufenden Monats; ein Tipp auf eine Zahl
zeigt ihre Umsätze.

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

Auf der Seite des Kontos unter **Kontodaten, Freigaben und Importordner**, mit der Stufe Verwalten. **Archivieren** nimmt das Konto aus dem Gesamtsaldo und behält alle
Angaben; es lässt sich wiederherstellen. **Endgültig löschen** geht nur bei archivierten Konten, entfernt auch
Buchungen und Auszüge und lässt sich nicht rückgängig machen. Die Rückfrage nennt die Zahl der Buchungen.

## 3. Umsätze

### 3.1 Ansehen und suchen

Die letzten Umsätze stehen auf der Seite des Kontos, alle unter **Konten → Umsätze**. Die Suche findet Namen, Texte,
Notizen, IBANs und Beträge (`12,50`). Mehrere Wörter müssen alle vorkommen. Die Summen gelten für alle gefundenen
Umsätze, nicht nur für die angezeigte Seite. Umbuchungen zwischen den angezeigten Konten zählen darin nicht mit.

Zusätzlich lässt sich nach einem oder mehreren Konten, Art, Zeitraum, Kategorie, Schlagwort, Beleg, Umbuchung, Status und Betrag filtern.
Eine Hauptkategorie schließt ihre Unterkategorien ein. **Als CSV speichern** lädt alle gefundenen Umsätze herunter, nicht
nur die angezeigte Seite. Aufgeteilte Buchungen haben darin eine Zeile je Teil.

**Vorgemerkte** Umsätze hat die Bank angekündigt, aber noch nicht gebucht. Sie sind gekennzeichnet und zählen weder zum
Kontostand noch zu den Summen. Eine Kategorie können Sie schon vergeben; sie bleibt, wenn der Umsatz gebucht wird.

### 3.2 Von Hand buchen

**Buchung erfassen** auf der Seite des Kontos oder unter Umsätze (Stufe Bearbeiten). Wählen Sie Ausgabe oder Einnahme,
geben Sie den Betrag ohne Vorzeichen an und sagen Sie, an wen, von wem oder wofür. Frühere Namen werden vorgeschlagen.
Ohne Kategorie entscheiden Ihre Regeln. Ein Tipp auf die Buchung öffnet sie zum Ändern oder Löschen.

Mit **Umbuchung** erfassen Sie beide Seiten in einem Schritt, zum Beispiel vom Girokonto auf das Bargeldkonto.

### 3.3 Eigener Name und Notiz

Bei importierten Umsätzen bleiben die Angaben der Bank unverändert. Sie können einen **eigenen Namen** vergeben, der sie
in der Liste ersetzt, und eine **Notiz** ergänzen.

### 3.4 Schlagwörter

Schlagwörter fassen Buchungen über Kategorien hinweg zusammen, zum Beispiel „Urlaub 2027“. Öffnen Sie eine Buchung, tippen Sie
das Schlagwort ein und bestätigen Sie mit der Eingabetaste. Möglich sind zehn je Buchung. Für viele Buchungen auf einmal nutzen
Sie **Mehrere auswählen**. Der Filter **Schlagwort** zeigt alle zugehörigen Umsätze mit ihrer Summe.

Umbenennen, zusammenführen und entfernen: **Zuordnung → Kategorien**, Abschnitt Schlagwörter. Das betrifft nur Buchungen, die
Sie bearbeiten dürfen.

### 3.5 Belege

Öffnen Sie eine Buchung und wählen Sie **Beleg anhängen**. Möglich sind PDF, JPEG, PNG und WebP bis 10 MB, höchstens 20 je
Buchung. **Ansehen** zeigt den Beleg direkt in der Anwendung. Er wird sofort gespeichert, auch ohne „Speichern“. Wer das Konto
sieht, sieht auch die Belege. Löschen Sie eine Buchung, werden ihre Belege mit gelöscht.

### 3.6 Wiederkehrende Buchungen

**Konten → Wiederkehrende Buchungen** ist für Zahlungen gedacht, die kein Kontoauszug liefert, zum Beispiel Taschengeld in bar.
Legen Sie eine Vorlage mit Betrag, Konto, Wiederholung und nächstem Termin an. Auch Umbuchungen sind möglich.

- **Mit Rückfrage** (Vorgabe): Zum Termin erscheint ein Hinweis. Sie buchen, auch mit anderem Betrag oder Datum, oder lassen
  den Termin aus.
- **Ohne Rückfrage:** Die Anwendung bucht zum Termin selbst.

Für Konten mit Bankabruf oder Import brauchen Sie keine Vorlagen, sonst steht die Zahlung doppelt da.

### 3.7 Kassensturz

Zählen Sie Ihr Bargeld und wählen Sie auf der Seite eines Bargeldkontos **Kassensturz**. Die Differenz zum Kontostand wird mit
heutigem Datum gebucht und ist in der Liste als Kassensturz gekennzeichnet.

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
| Nicht lesbar | Datum oder Betrag fehlt oder ist unklar | wird nicht übernommen; bitte berichtigen |

Nennt die Datei einen Endsaldo, vergleicht die Anwendung ihn mit dem Kontostand. Bei Abweichungen oder unlesbaren Zeilen
müssen Sie ausdrücklich bestätigen. Häufigste Ursache: Ein Auszug dazwischen fehlt, oder der Anfangssaldo stimmt nicht.

**Berichtigen:** Ist eine Zeile falsch oder nicht lesbar, wählen Sie **Berichtigen** und tragen die richtigen Werte ein. Bei
PDF-Dateien steht das Original daneben, auf dem Smartphone darunter. Berichtigte Buchungen bleiben gekennzeichnet; beim Öffnen
sehen Sie, was in der Datei stand. Ändern Sie danach die Spaltenzuordnung, gehen die Berichtigungen verloren.

### 4.2 Spalten zuordnen

Erkennt die Anwendung die Spalten nicht, wählen Sie Buchungstag und Betrag, am besten auch Gegenseite und
Verwendungszweck. Stehen Ausgaben ohne Minus in der Datei, setzen Sie **Vorzeichen umkehren**. Die Zuordnung wird mit der
Übernahme für dieses Konto gemerkt. Ändert die Bank später ihre Spalten, fragt die Anwendung nach, statt falsch zu buchen.

### 4.3 Import zurücknehmen

Unter **Auszüge importieren** die Datei öffnen und **Import zurücknehmen** wählen. Die Rückfrage nennt, was entfernt wird
und wo eigene Namen, Notizen oder Zuordnungen verloren gehen. Zusammengeführte Buchungen werden wieder zu Ihren Handbuchungen. Danach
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

### 4.5 Importordner

Statt jede Datei hochzuladen, können Sie sie in einen Ordner auf dem Server legen. Ob und wie Sie diesen Ordner von Ihrem Gerät
aus erreichen, legt die Systemadministration fest.

1. Seite des Kontos → **Kontodaten, Freigaben und Importordner**. Unterordner benennen, zum Beispiel `easybank`, und **Ordner
   überwachen** wählen.
2. Datei in diesen Unterordner legen. Sie wird innerhalb weniger Minuten eingelesen, und Sie erhalten einen Hinweis.
3. Vorschau prüfen und übernehmen wie gewohnt.

- **Ohne Rückfrage übernehmen** (abschaltbar, Vorgabe aus) bucht eine Datei nur dann von selbst, wenn alle Zeilen lesbar sind und
  der Kontostand mit dem Saldo der Datei übereinstimmt. Dateien ohne Saldo müssen Sie immer prüfen.
- Eingelesene Dateien liegen danach im Unterordner `eingelesen`, nicht lesbare in `fehler`. Gelöscht wird dort nichts.
- Eingelesen wird mit den Rechten der Person, die den Ordner eingerichtet hat.

## 5. Buchungen zuordnen

### 5.1 Kategorie vergeben

Wählen Sie die Kategorie direkt in der Zeile der Umsatzliste. **Zuordnung → Nicht zugeordnet** zeigt alles, was noch offen
ist. Mit **Mehrere auswählen** ordnen Sie viele Buchungen auf einmal zu. Mit der Tastatur wird erst mit der Eingabetaste
oder beim Verlassen des Feldes gespeichert.

### 5.2 Aufteilen

Buchung öffnen und **Buchung aufteilen** wählen, zum Beispiel für einen Einkauf aus Lebensmitteln und Drogerie. Jeder
Teilbetrag hat eine eigene Kategorie und Notiz. Speichern geht erst, wenn der ganze Betrag verteilt ist. Um die Aufteilung
aufzuheben, entfernen Sie die Teilbeträge bis auf einen.

### 5.3 Regeln

**Zuordnung → Regeln**. Am einfachsten öffnen Sie eine Buchung und wählen **Regel daraus erstellen**.

| Teil | Möglichkeiten |
|---|---|
| Wenn | Gegenseite, Text, Ausgabe oder Einnahme, Konto, Betrag, IBAN, Gläubiger-ID. Alles Angegebene muss zutreffen |
| Dann | Kategorie, eigener Name, Umbuchung mit einem eigenen Konto |

- Bei Gegenseite und Text trennen Sie mehrere Möglichkeiten mit Semikolon: `Markt; Bäckerei`. Groß- und Kleinschreibung
  spielen keine Rolle.
- **Testen** zeigt vor dem Speichern, welche vorhandenen Buchungen passen.
- Neue und importierte Buchungen werden von oben nach unten geprüft, die **erste passende** Regel entscheidet.
- Vorhandene Buchungen ändern sich nur, wenn Sie die Rückfrage bestätigen. Kategorien, die jemand von Hand vergeben hat,
  und aufgeteilte Buchungen bleiben immer unverändert.
- Eine Regel wirkt nur auf Konten, die die Person bearbeiten darf, die sie angelegt hat.

### 5.4 Umbuchungen

Eine Umbuchung verschiebt Geld zwischen eigenen Konten: Ausgleich der Kreditkarte, Sparrate, Geldautomat, Taschengeld. Sie
zählt weder als Einnahme noch als Ausgabe, solange beide Konten in der Ansicht enthalten sind. Betrachten Sie nur eines
der Konten, zählt sie dort ganz normal. Kontostände ändern sich durch das Verknüpfen nie.

- **Automatisch:** Steht bei der Buchung die IBAN eines Ihrer Konten und passt genau eine Gegenbuchung, wird verknüpft.
  Tragen Sie deshalb bei allen Konten die IBAN ein.
- **Vorschläge** unter **Zuordnung → Umbuchungen**: gleicher Betrag, höchstens fünf Tage Abstand (Standardwert). Sie
  entscheiden mit **Verknüpfen** oder **Keine Umbuchung**. Abgelehntes erscheint nicht wieder.
- **Gegenbuchung erwartet:** Die andere Seite fehlt noch, etwa weil der Auszug erst später kommt. Sie wird beim Import von
  selbst verknüpft.
- **Von Hand:** Buchung öffnen und bei **Umbuchung mit** das andere Konto wählen. Für Konten ohne Auszug, zum Beispiel
  Bargeld, legt die Anwendung die Gegenbuchung auf Wunsch an.
- **Aufheben:** Buchung öffnen und „Keine Umbuchung“ wählen.

**Sammelbuchungen:** Gehören mehrere Buchungen zu einem Betrag, öffnen Sie die größere und wählen **Mehrere Gegenbuchungen**.
Kreuzen Sie die passenden Buchungen an. Eine Differenz, etwa eine Gebühr, bleibt als eigener Teilbetrag mit Kategorie und Notiz
stehen.

**Beispiel easybank-Kreditkarte:** Legen Sie eine Regel an. Wenn die Gegenseite „easybank“ enthält und es eine Ausgabe ist,
dann als Umbuchung mit der Kreditkarte führen. Die monatliche Abbuchung zählt danach nicht mehr zusätzlich zu den
einzelnen Einkäufen. „Gegenbuchung anlegen“ lassen Sie aus, denn die Gutschrift steht in der Umsatzliste der Karte.

**Beispiel Kreditrate:** Teilen Sie die Rate auf. Die Tilgung ist eine Umbuchung mit dem Darlehenskonto, die Zinsen
erhalten die Kategorie „Kreditzinsen“.

### 5.5 Kategorien pflegen

**Zuordnung → Kategorien** (Ändern: Rolle Eltern). Kategorien haben zwei Ebenen und gelten für den ganzen Haushalt.

- **Zusammenführen** überträgt alle Buchungen und Regeln auf eine andere Kategorie. Das lässt sich nicht rückgängig machen.
- **Deaktivieren** nimmt eine Kategorie aus der Auswahl; bisherige Buchungen behalten sie.
- **Löschen** geht nur, solange sie nirgends verwendet wird.

## 6. Personen und Freigaben

**Haushalt → Personen und Freigaben** (Rolle Eltern)

Wählen Sie je Person und Konto die Stufe. Die Änderung gilt sofort.

| Stufe | Bedeutung |
|---|---|
| Kein Zugriff | Das Konto ist für die Person nirgends erkennbar |
| Sehen | Saldo, Umsätze, Kontodaten und importierte Dateien |
| Bearbeiten | zusätzlich buchen, Auszüge importieren und Buchungen zuordnen |
| Verwalten | zusätzlich Kontodaten ändern, archivieren und löschen |

- **Eltern** sehen und verwalten alle Konten, auch künftige. Das lässt sich nur über die Rolle ändern.
- **Mitlesen** erlaubt höchstens Sehen.
- **Umbuchungen:** Sieht eine Person nur eines der beiden Konten, ist es für sie eine gewöhnliche Buchung. Taschengeld ist
  beim Kind also eine Einnahme, ohne dass Ihr Konto erkennbar wird. Den Verwendungszweck der Bank sieht das Kind aber.
- **„Was sieht …?“** zeigt genau die Kontenliste, die diese Person selbst sieht.
- Dieselbe Einstellung finden Sie auf der Seite jedes Kontos unter „Wer sieht dieses Konto?“.

### 6.1 Alle Daten exportieren

**Haushalt → Personen und Freigaben → Alle Daten exportieren** erzeugt eine ZIP-Datei mit Konten, Umsätzen, Kategorien, Regeln,
Kontoauszügen und Belegen in offenen Formaten, zum Beispiel für einen Wechsel des Programms. `LIESMICH.txt` erklärt den Inhalt.
Persönliche Budgets anderer Personen sind nicht enthalten.

> Die Datei ist **nicht verschlüsselt** und enthält die Finanzdaten aller Personen. Bewahren Sie sie sicher auf. Sie ersetzt
> keine Datensicherung.

## 7. Kontenabruf bei der Bank

**Konten → Kontenabruf** (Rolle Eltern). Die Anwendung liest Umsätze und Salden. Aufträge wie Überweisungen kann sie nicht
erteilen. Voraussetzung ist die FinTS-Produktnummer, die die Systemadministration einträgt.

### 7.1 Zugang einrichten

1. **Zugang einrichten** wählen, dann Bank und Kennung angeben: bei der Volksbank VR-NetKey oder Alias, bei der Postbank die
   Postbank-ID.
2. PIN eingeben und entscheiden, ob sie gespeichert wird (7.4).
3. Freigabeverfahren wählen und den Abruf in der App Ihrer Bank bestätigen oder die TAN eingeben. Je Schritt haben Sie fünf
   Minuten.
4. Danach erscheinen **alle Konten, die die Bank zu Ihrer Kennung meldet**. Entscheiden Sie je Konto:

| Auswahl | Wirkung |
|---|---|
| Neues Konto anlegen | Der Anfangssaldo wird beim ersten Abruf aus dem Saldo der Bank berechnet |
| Verbinden | Ein vorhandenes Konto wird ab jetzt abgerufen. Buchungen, Kategorien und Freigaben bleiben |
| Nicht verwenden | Das Konto wird gemerkt und nicht mehr angeboten |

5. Noch einmal **Abrufen** wählen: Jetzt kommen die Umsätze, so weit die Bank zurückreicht.

Neben jedem Konto steht, was die Bank anbietet. „Nur Saldo“ kommt oft bei Kreditkarten vor, „nicht abrufbar“ zum Beispiel bei
Depots. Umsätze solcher Konten importieren oder buchen Sie wie bisher selbst.

### 7.2 Abrufen

**Alle abrufen** oder **Abrufen** beim Zugang, für ein einzelnes Konto auf dessen Seite. Bereits vorhandene Umsätze werden
erkannt, auch wenn sie von Hand oder aus einer Datei stammen. Der **Verlauf** zeigt je Konto Ergebnis, neue Buchungen und
Saldo. Meldet eine Bank einen Fehler, laufen die übrigen Zugänge weiter.

- **Saldo weicht ab:** Der berechnete Kontostand passt nicht zum Saldo der Bank. Prüfen Sie Anfangssaldo und doppelte oder
  fehlende Buchungen.
- **Lücke:** Lag der letzte Abruf länger zurück, als die Bank Umsätze liefert, nennt die Anwendung den fehlenden Zeitraum.
  Importieren Sie dafür einen Kontoauszug.

### 7.3 Automatisch abrufen

Unter **Einstellungen** beim Zugang bis zu vier Uhrzeiten eintragen. Dafür muss die PIN gespeichert sein. Verlangt die Bank
eine Freigabe, hält die Anwendung den Abruf an und benachrichtigt Sie. Rufen Sie dann einmal selbst ab, danach läuft der
Zeitplan weiter. Je nach Bank kann vorher **eine** Freigabeanfrage auf dem Smartphone erscheinen. Lehnen Sie sie ab, wenn Sie
gerade nicht selbst abrufen.

### 7.4 PIN und Sicherheit

- **Nicht gespeichert** (Vorgabe): Sie geben die PIN bei jedem Abruf ein.
- **Gespeichert:** verschlüsselt auf Ihrem Server, nie wieder angezeigt, unter Einstellungen jederzeit löschbar. Wer den
  Server vollständig übernimmt, könnte sie lesen.
- Eine TAN wird nie gespeichert.
- **Falsche PIN:** Die Anwendung hält den Zugang sofort an, löscht eine gespeicherte PIN und versucht es nicht noch einmal,
  damit die Bank Sie nicht sperrt. Prüfen Sie Kennung und PIN im Online-Banking, bevor Sie erneut abrufen.
- Den Zugang verwalten nur Sie. Andere Eltern sehen Zustand und letzten Abruf, aber keine Kennung.

### 7.5 Konten der Kinder

Meldet Ihr Zugang auch das Konto eines Kindes, legen Sie es wie jedes andere an und geben es unter **Personen und Freigaben**
frei. Das Kind sieht das Konto, aber nicht Ihren Zugang.

### 7.6 Verbindung lösen, Zugang löschen

Beides behält Konten, Buchungen, Kategorien und Freigaben. Die Konten sind danach offline und lassen sich von Hand oder per
Import weiterführen. Nur vorgemerkte Umsätze entfallen.

## 8. Auswertungen

Alle Auswertungen stehen in der Navigation unter **Auswertungen**. Es zählen nur Konten, die Sie sehen. Ohne eigene Auswahl
sind es die Konten, die zum Gesamtsaldo zählen; unter jeder Auswertung steht, welche einbezogen sind. Zeitraum und Konten
stehen in der Adresse, Sie können die Ansicht also als Lesezeichen speichern.

Umbuchungen zwischen den einbezogenen Konten zählen nicht mit, vorgemerkte Umsätze auch nicht. Wählen Sie nur ein Konto,
zählen Umbuchungen auf andere Konten dort als Eingang oder Ausgang.

**Als PDF** und **Als CSV** speichern die Auswertung mit den gewählten Filtern. Die Datei enthält Ihre Finanzdaten; geben Sie
sie nur bewusst weiter.

### 8.1 Einnahmen und Ausgaben

Diagramm und Tabelle je Monat oder Jahr, dazu der Vergleich zum Vorzeitraum. Ein laufender Monat oder ein laufendes Jahr wird
nur bis heute verglichen. Beginnen die Daten eines Kontos erst später, weist die Seite darauf hin. Ein Tipp auf einen Betrag
zeigt genau die Umsätze, aus denen er besteht.

### 8.2 Kategorien im Vergleich

Summen je Hauptkategorie, unter **Unterkategorien** aufgeschlüsselt. **Erstattungen** sind Eingänge in einer
Ausgabenkategorie; sie werden genannt, aber nicht abgezogen. Eigene Zeilen gibt es für **Nicht zugeordnet** und für Umbuchungen
mit Konten, die nicht einbezogen sind.

### 8.3 Vermögensverlauf

Gesamtsaldo und Stand je Konto, bis 92 Tage täglich, sonst zum Monatsende. **Gestrichelt** ist die Linie, wenn für mindestens
ein Konto gesicherte Daten fehlen: Die Buchungen beginnen erst später, beim Bankabruf fehlt ein Abschnitt oder der letzte
Auszug ist älter. Die Tabelle nennt die betroffenen Konten.

### 8.4 Budgets

**Budget anlegen**, Kategorie und Betrag je Monat angeben. Der Betrag gilt ab dem gezeigten Monat, bis Sie ihn ändern oder das
Budget beenden; frühere Monate bleiben, wie sie waren. Erstattungen werden abgezogen. Ein Budget für eine Hauptkategorie
umfasst ihre Unterkategorien.

Wer alle Konten verwaltet, führt die Budgets des Haushalts gemeinsam. Kinder legen eigene Budgets an, die **nur sie selbst**
sehen, auch die Eltern nicht.

### 8.5 Vorschau

Die Anwendung erkennt Zahlungen, die wöchentlich, monatlich, vierteljährlich, halbjährlich oder jährlich wiederkehren, und
rechnet damit bis zu sechs Monate voraus. **Alltägliche Einkäufe und einmalige Zahlungen sind nicht enthalten.** Der
wirkliche Stand kann also niedriger sein. Läuft eine Zahlung nicht weiter, nehmen Sie das Häkchen **In der Vorschau**
heraus; das gilt nur für Sie.

### 8.6 Hinweise einstellen

| Hinweis | Einstellen |
|---|---|
| Kontostand unter Ihrem Wert | Seite des Kontos → **Meine Hinweise** |
| Auszug überfällig | Seite des Kontos → **Meine Hinweise**, z. B. nach 35 Tagen bei einem monatlichen Auszug |
| Hohe Abbuchung | **Zahnrad → Benachrichtigungen**, Betrag eintragen; gilt für neue Umsätze aus Abruf und Import |
| Budget überschritten | von selbst, sobald es ein Budget gibt |

Unter **Zahnrad → Benachrichtigungen** wählen Sie je Art, ob der Hinweis in der Glocke erscheint und ob er zusätzlich per
E-Mail kommt. Die E-Mail nennt weder Konto noch Betrag. Die Anwendung prüft alle fünf Minuten.

## 9. Oberfläche und Einstellungen

- **Links** steht die Navigation, auf dem Smartphone hinter der Schaltfläche oben links. Der Reiter **sys** erscheint nur
  mit Verwaltungsrechten. Unten können Links zu anderen VAMIREO-Anwendungen stehen. Am Computer verkleinert
  **„Navigation einklappen“** sie auf eine schmale Leiste mit Symbolen; ein Klick auf ein Symbol mit mehreren Seiten klappt
  sie wieder aus.
- **Fragezeichen:** öffnet den Abschnitt dieses Handbuchs zur aktuellen Seite. Auf dem Smartphone steht es im Profilmenü
  als „Hilfe zu dieser Seite“.
- **Glocke:** Benachrichtigungen, etwa wenn ein Kontoauszug zu prüfen oder eine Buchung fällig ist, die Bank eine Freigabe verlangt, ein automatischer Abruf scheitert, ein neues
  Konto gemeldet wird oder ein Saldo abweicht. Eltern erfahren hier auch, wenn eine weitere Person Zugriff auf alle Konten
  erhält. Wird ein Gerät für den Fingerabdruck eingerichtet, erhalten Sie ebenfalls einen Hinweis. Gelesene Einträge werden nach 90 Tagen gelöscht (Standardwert).
- **Zahnrad:** Profilbild, Darstellung (hell, dunkel, wie das Gerät), **Benachrichtigungen** je Art (Abschnitt 8.6),
  Passwort, **Anmeldung mit Fingerabdruck** (Abschnitt 1.1) und **neue Wiederherstellungscodes**. Die bisherigen Codes werden dabei ungültig.
- Alles ist mit der Tastatur bedienbar.

## 10. Info und Handbuch

Im Profilmenü unter **Info und Handbuch** stehen die installierte Version mit allen Änderungen und die Handbücher mit
Suche und Druckansicht. Nach einem Update erhalten Sie einmal eine E-Mail mit den Neuerungen, wenn der E-Mail-Versand
eingerichtet und Ihre Adresse hinterlegt ist.

## 11. Als App installieren

| Gerät | So geht es |
|---|---|
| Windows, macOS (Edge, Chrome) | Profilmenü → **„Als App installieren“** oder im Browsermenü „Apps“ → „Diese Website als App installieren“. |
| Android (Chrome) | Profilmenü → **„Als App installieren“** oder Browsermenü (⋮) → „App installieren“. |
| iPhone und iPad (Safari) | Teilen-Symbol → **„Zum Home-Bildschirm“**. |

Die App braucht eine Verbindung zum Server. Kontodaten werden nicht auf dem Gerät gespeichert. Die Installation wurde
noch nicht auf echten Geräten geprüft; eine Checkliste steht in `docs/PROBEBETRIEB.md`.

## 12. Sicherheit

- Geben Sie Passwörter, Codes, PIN und TAN niemals weiter, auch nicht an die Administration.
- Nutzen Sie die Anwendung im Heimnetz oder über VPN.
