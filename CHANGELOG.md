# Changelog

Alle wesentlichen Änderungen an VAMIREO.banking. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/),
Versionen nach [Semantic Versioning](https://semver.org/lang/de/).

## [0.10.0] – 2026-12-30

Schneller anmelden: Fingerabdruck statt Passwort und Code.

### Hinzugefügt

- **Anmeldung mit Fingerabdruck**, Gesicht oder Gerätesperre, am Smartphone und am PC. Sie ersetzt auf eingerichteten Geräten
  Passwort und Code. Einrichten unter Zahnrad → „Anmeldung mit Fingerabdruck“. Passwort und Code gehen weiterhin.
- Geräte lassen sich einzeln entfernen und werden dabei abgemeldet. Wird ein neues eingerichtet, erhalten Sie einen Hinweis.

### Sicherheit

- Personen mit Verwaltungsrechten melden sich weiterhin immer mit Passwort und Code an.
- Gesperrte oder aus der Zugangsgruppe entfernte Domänenkonten kommen auch mit Fingerabdruck nicht hinein.
- Das Zurücksetzen der Zwei-Faktor-Anmeldung und eine Wiederherstellung entfernen alle Geräte.

### Hinweis zum Update

- Voraussetzung ist die öffentliche HTTPS-Adresse unter **sys → Einstellungen**, mit einem Namen statt einer IP-Adresse.

## [0.9.0] – 2026-12-27

Vorbereitung des Probebetriebs: Sicherheitsprüfung, Tempo mit großen Datenmengen und Bedienung mit dem Finger.

### Hinzugefügt

- **Hilfe zur Seite:** Das Fragezeichen in der Kopfzeile öffnet den passenden Abschnitt im Handbuch.
- **Navigation einklappen:** Am Computer lässt sich die Navigation auf eine schmale Leiste mit Symbolen verkleinern.
- **Checkliste für den Probebetrieb** (`docs/PROBEBETRIEB.md`) mit Geräte-, Bank- und Wiederherstellungstests.

### Geändert

- Auf Smartphones und Tablets sind alle Schaltflächen und Felder mindestens 44 × 44 Pixel groß.
- Vorschau und CSV-Export sind bei sehr vielen Umsätzen schneller; der Export beginnt sofort.
- **Nach einer Wiederherstellung** müssen sich alle neu anmelden. Automatische Bankabrufe pausieren, bis Sie einmal selbst
  abrufen, und alte E-Mails gehen nicht noch einmal hinaus.

### Sicherheit

- **Adressen hinter dem Reverse-Proxy:** Bisher galt für alle Personen dieselbe Adresse. Fehlversuche einer Person konnten
  so die Anmeldung aller bremsen. Die Anwendung erkennt den Reverse-Proxy auf demselben Server jetzt selbst.
- **Eltern-Rechte:** „Alle Konten“ lässt sich einer schon vergebenen Rolle nicht mehr nachträglich hinzufügen. Die Eltern
  erfahren auch, wenn ein Benutzerkonto mit diesem Recht wieder aktiviert wird.
- **Umbuchungen:** Ein Kind kann über eine Gegenbuchung keine Buchung auf einem Konto mehr ändern oder löschen, das es nicht
  bearbeiten darf, und aus Fehlermeldungen nicht mehr auf solche Konten schließen.
- **Passwörter für E-Mail-Server und Verzeichnisdienst** müssen neu eingegeben werden, wenn sich die Serveradresse ändert.
- **Bank-PIN:** Ändert die Administration die Bankadresse während eines Abrufs, bricht er ab, bevor die PIN gesendet wird.
- Zu viele falsche Codes beenden auch beim Erzeugen neuer Wiederherstellungscodes die Sitzung.
- Technische Protokolle enthalten bei Datenbankfehlern keine Inhalte mehr. Browser merken sich für ein Jahr, dass die Anwendung nur über HTTPS erreichbar ist.
- Der Export aller Daten enthält keine Angaben zu Bankzugängen anderer Personen.
- Importordner: Einen schon vorhandenen Ordner können nur Personen mit „Alle Konten“ auswählen.
- Präparierte Excel-Dateien mit riesigen Textmengen werden abgelehnt.

## [0.6.0] – 2026-12-27

### Hinzugefügt

- **Berichtigen in der Importvorschau:** Falsch oder nicht gelesene Umsätze lassen sich vor der Übernahme ändern. Bei
  PDF-Dateien steht das Original daneben. Berichtigte Buchungen bleiben gekennzeichnet, mit dem gelesenen Wert.
- **Schlagwörter** fassen Buchungen über Kategorien hinweg zusammen, zum Beispiel alle Ausgaben eines Urlaubs. Sie
  lassen sich für mehrere Buchungen auf einmal vergeben, filtern, umbenennen und zusammenführen.
- **Belege:** PDF und Bilder direkt an der Buchung ablegen und ansehen. Die Dateien liegen verschlüsselt auf dem Server.
- **Wiederkehrende Buchungen** aus Vorlagen, zum Beispiel Taschengeld in bar. Zum Termin bucht die Anwendung selbst oder
  erinnert daran.
- **Kassensturz** für Bargeldkonten: Die Differenz zum gezählten Betrag entsteht als eigene, gekennzeichnete Buchung.
- **Sammelbuchungen:** Eine Buchung mit mehreren Gegenbuchungen verknüpfen. Eine Differenz, etwa eine Gebühr, bleibt als
  eigener Teilbetrag stehen.
- **Importordner:** Kontoauszüge aus einem Ordner des Servers werden von selbst eingelesen und zur Prüfung vorgelegt, auf
  Wunsch ohne Rückfrage übernommen, wenn alles lesbar ist und der Kontostand stimmt.
- **Export aller Daten** des Haushalts als ZIP-Datei in offenen Formaten, mit Kontoauszügen und Belegen.
- Hinweise, wenn ein Kontoauszug zu prüfen ist oder eine wiederkehrende Buchung ansteht.

### Geändert

- Die CSV-Datei der Umsätze enthält eine Spalte „Schlagwörter“ vor der Spalte „Status“.
- Beim Konto abgelegte PDF-Auszüge lassen sich direkt ansehen.
- Der Reverse-Proxy muss weiterhin Dateien bis 12 MB durchlassen, jetzt auch für Belege.

## [0.5.0] – 2026-12-26

### Hinzugefügt

- **Einnahmen und Ausgaben** je Monat, Jahr oder in einem freien Zeitraum, mit Diagramm, Tabelle und Vergleich zum
  Vorzeitraum. Jede Zahl führt zu den Umsätzen, aus denen sie besteht.
- **Kategorien im Vergleich:** Summen je Haupt- und Unterkategorie, mit Anteil, Erstattungen und Vorzeitraum.
- **Vermögensverlauf** für alle Konten zusammen und einzeln. Zeiträume ohne gesicherte Daten sind gestrichelt.
- **Budgets** je Kategorie und Monat. Wer alle Konten verwaltet, führt sie gemeinsam; Kinder haben eigene Budgets, die nur
  sie sehen.
- **Vorschau:** Die Anwendung erkennt wiederkehrende Zahlungen und schätzt daraus die Kontostände der nächsten Wochen.
- **Export:** Umsatzliste als CSV, Auswertungen und Budgets als CSV und PDF. Enthalten sind nur Konten, die Sie sehen.
- **Einstellbare Hinweise** in der Glocke und auf Wunsch per E-Mail: Kontostand unter einem Wert, hohe Abbuchung, Budget
  überschritten, Auszug überfällig.
- Startseite mit Einnahmen und Ausgaben des laufenden Monats.
- Umsatzliste: mehrere Konten gleichzeitig wählen.

### Geändert

- Neues Recht „Budgets verwalten“. Die Rollen Eltern und Kind erhalten es beim Update automatisch.
- Die Einstellungen für Benachrichtigungen stehen jetzt je Hinweis getrennt für Glocke und E-Mail.

## [0.4.0] – 2026-12-26

### Hinzugefügt

- Kontenabruf bei der Bank per FinTS, nur lesend. Nach der Anmeldung erscheinen alle Konten, die die Bank meldet. Jedes
  lässt sich neu anlegen, mit einem vorhandenen Konto verbinden oder auslassen. Harzer Volksbank und Postbank sind
  vorbereitet, weitere Banken lassen sich ergänzen. **Der Abruf ist bisher nur mit Simulationen geprüft.**
- Freigabe in der App der Bank oder TAN, auch mit Bildaufgabe, direkt im Abrufdialog.
- Abruf für ein Konto, einen Zugang oder alle Zugänge, mit Verlauf. Auf Wunsch automatisch zu festen Uhrzeiten.
- Konten wechseln ohne Verlust zwischen online und offline.
- Vorgemerkte Umsätze sind gekennzeichnet und zählen nicht zum Kontostand. Eine Kategorie bleibt bei der Buchung erhalten.
- Vergleich mit dem Saldo der Bank, Hinweise auf Abweichungen und nicht abgedeckte Zeiträume.
- Hinweise in der Glocke, auf Wunsch per E-Mail je Art: Freigabe nötig, Abruf fehlgeschlagen, neues oder entfallenes Konto,
  Saldo weicht ab.
- Verwaltung: Seite „Banken und FinTS“ mit Produktnummer, Bankenliste und Simulationsbank zum Ausprobieren.
- Testabruf im Terminal, um eine Bank vor dem ersten Einsatz zu prüfen.

### Geändert

- Neuer Dienst `bank` für die Abrufe. Er braucht ausgehendes HTTPS zu den Adressen der Banken.

### Sicherheit

- Die PIN wird nur auf Wunsch gespeichert, verschlüsselt und erst, wenn die Bank sie angenommen hat. TANs werden nie
  gespeichert. Nach einer falschen PIN hält die Anwendung den Zugang an und versucht es nicht noch einmal.
- Einen Bankzugang verwaltet nur die Person, die ihn angelegt hat. Kinder sehen freigegebene Konten, aber keinen Zugang.
- Verbindungen gibt es nur zu den Adressen der Bankenliste, immer mit geprüftem Zertifikat.

## [0.3.0] – 2026-12-26

### Hinzugefügt

- Kategorien in zwei Ebenen mit Farbe und Symbol. 60 Kategorien sind angelegt und lassen sich umbenennen, verschieben,
  zusammenführen, deaktivieren und ergänzen. Zuordnen geht direkt in der Umsatzliste, auch für mehrere Buchungen auf
  einmal.
- Buchungen in Teilbeträge aufteilen, jeder mit eigener Kategorie und Notiz.
- Regeln ordnen neue Buchungen automatisch zu: Kategorie, eigener Name oder Umbuchung. Sie lassen sich vor dem Speichern
  testen und nach einer Rückfrage auf vorhandene Buchungen anwenden. Von Hand vergebene Kategorien bleiben immer erhalten.
- Umbuchungen zwischen eigenen Konten, zum Beispiel der Ausgleich der Kreditkarte, zählen in den Summen nicht mehr als
  Ausgabe und Einnahme. Eindeutige Paare verknüpft die Anwendung selbst, andere schlägt sie vor. Fehlt eine Seite noch,
  wartet die Umbuchung auf den nächsten Auszug.
- Gegenbuchungen auf Wunsch automatisch anlegen, etwa vom Geldautomaten auf das Bargeldkonto.
- Seite „Nicht zugeordnet“ und offene Aufgaben auf der Übersicht.
- Umsatzliste: Filter nach Kategorie, Umbuchung und Betrag.
- Einstellung, wie viele Tage zwischen beiden Seiten einer Umbuchung liegen dürfen (Standard 5).

### Geändert

- Die Gläubiger-ID von Lastschriften wird aus CAMT, MT940 und CSV übernommen.
- Beim Zurücknehmen eines Imports nennt die Rückfrage auch Buchungen mit eigener Zuordnung.

### Sicherheit

- Sieht eine Person nur eines der beiden Konten, erscheint eine Umbuchung für sie als gewöhnliche Buchung ohne Hinweis
  auf das andere Konto. Regeln, die ein nicht freigegebenes Konto nennen, bleiben verborgen.

## [0.2.0] – 2026-12-26

### Hinzugefügt

- Buchungen von Hand erfassen, ändern und löschen, mit Vorschlägen aus früheren Buchungen. Eine Notiz und ein eigener
  Name sind bei jeder Buchung möglich, die Angaben der Bank bleiben dabei unverändert.
- Umsätze aller sichtbaren Konten in einer Liste, mit Suche nach Text oder Betrag, Filtern und Summen.
- Kontoauszüge importieren: CSV und Excel mit merkbarer Spaltenzuordnung, CAMT (auch als ZIP) und MT940. Vor jeder
  Übernahme steht eine Vorschau. Bereits vorhandene Umsätze werden erkannt, von Hand erfasste Buchungen mit dem Umsatz
  der Bank zusammengeführt, und jeder Import lässt sich als Ganzes zurücknehmen.
- Kontrolle des Kontostands gegen den Endsaldo der Datei. Abweichungen und unlesbare Zeilen sind vor der Übernahme
  ausdrücklich zu bestätigen.
- easybank-Kreditkarte: Die „Transaktionsansicht“ aus dem Online-Banking wird als PDF gelesen. Der Kontostand wird mit
  Kreditrahmen und Verfügungsrahmen abgeglichen. Andere PDF-Auszüge lassen sich beim Konto ablegen.

### Geändert

- Der Saldo eines Kontos ergibt sich jetzt aus Anfangssaldo und Buchungen. Umsätze bis zum Tag des Anfangssaldos lassen
  sich ergänzen, ohne den Kontostand zu ändern.
- Kontodaten und Freigaben stehen auf der Kontoseite hinter einer Schaltfläche, die Umsätze stehen zuerst.

### Sicherheit

- Jede Importdatei wird vor dem Speichern auf Viren geprüft und verschlüsselt abgelegt. Ist der Virenscanner nicht
  erreichbar, wird keine Datei angenommen.
- PDF-Dateien werden in einem eigenen Prozess mit begrenzter Zeit und begrenztem Speicher gelesen.
- Dateien mit Makros oder eingebetteten Definitionen werden abgelehnt, vollständige Kartennummern in Texten gekürzt.

## [0.1.0] – 2026-12-26

### Hinzugefügt

- Konten anlegen, ändern, archivieren, wiederherstellen und löschen: acht Kontoarten, Anfangssaldo mit Datum,
  Gruppe, Farbe und Gesamtsaldo.
- Personen und Kontenfreigaben: Eltern sehen alle Konten, auch künftige. Kinder und Mitlesende sehen nur Konten, die
  ihnen freigegeben sind, mit den Stufen Sehen, Bearbeiten und Verwalten.
- „Was sieht …?“ zeigt Eltern genau die Konten, die eine andere Person sieht.
- Grundausstattung der VAMIREO-Familie: Benutzer, Rollen, Active Directory, E-Mail, Vorlagen, Protokoll,
  Datensicherung, Systemstatus und Handbuch.

### Sicherheit

- Zwei-Faktor-Anmeldung für alle Personen bei jeder Anmeldung, nicht abschaltbar. Nach mehreren falschen Codes ist
  die Eingabe vorübergehend gesperrt.
- Die Systemadministration sieht keine Konten. Erhält eine weitere Person Zugriff auf alle Konten, werden die
  bisherigen Eltern benachrichtigt.
