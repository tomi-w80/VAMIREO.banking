# Changelog

Alle wesentlichen Änderungen an VAMIREO.banking. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/),
Versionen nach [Semantic Versioning](https://semver.org/lang/de/).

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
