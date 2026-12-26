# Changelog

Alle wesentlichen Änderungen an VAMIREO.banking. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/),
Versionen nach [Semantic Versioning](https://semver.org/lang/de/).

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
