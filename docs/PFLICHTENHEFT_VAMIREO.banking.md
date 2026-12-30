# Pflichtenheft – VAMIREO.banking

**Fassung:** 0.10 · 30.12.2026  
**Adressat:** Claude Code  
**Projektziel:** Eigenständige, selbst gehostete Finanzverwaltung für Haushalt und Familie im Browser, mit automatischem Bankabruf und Offline-Konten; funktional angelehnt an WISO Mein Geld  
**Status:** Fachlicher Entwurf zur Abstimmung; keine Produktivfreigabe

## 1. Auftrag und Vorgehensweise

VAMIREO.banking führt alle Konten eines Haushalts an einer Stelle zusammen: Bankkonten werden abgerufen, Konten ohne Schnittstelle werden aus Dateien importiert oder von Hand geführt. Jede Buchung lässt sich einer Kategorie zuordnen, Umbuchungen zwischen eigenen Konten verfälschen die Auswertungen nicht, und jede Person sieht nur die Konten, die ihr zugeordnet sind.

Die Kennungen B-[Bereich]-[Nummer] sind dauerhaft. **MUSS** = Voraussetzung für die Abnahme von Version 1.0; **SOLL** = bevorzugte Umsetzung, Abweichung dokumentieren; **KANN** = spätere Ausbaustufe. Mit **[V]** markierte Anforderungen sind Vorschläge, die über die Vorgaben des Auftraggebers hinausgehen; sie gelten erst nach Bestätigung.

### 1.1 Kernfunktionen

An diesen fünf Punkten wird die Anwendung gemessen:

1. Abruf aller Konten der **Harzer Volksbank**, die zum VR-NetKey gehören und über FinTS bereitstehen.
2. Abruf aller Konten der **Postbank**, die zum Zugang gehören und über FinTS bereitstehen.
3. **Offline-Konten** mit Import von PDF-, CSV- und Excel-Dateien (zuerst Kreditkarte der easybank Deutschland) und mit manuellen Buchungen.
4. **Kontenfreigabe je Person:** Kinder sehen nur ihre Konten, Eltern alle.
5. **Kategorien und Umbuchungen**, die in jeder Auswertung richtig zählen.

### 1.2 Rahmen

- **B-G-01 (MUSS):** Verbindliche technische Vorgabe ist [VAMIREO.sys](https://github.com/tomi-w80/VAMIREO.sys/blob/main/TECHNISCHE_ANFORDERUNGEN_VAMIREO.md) (eingesehen: Fassung 1.3 vom 11.12.2026). Sie wird referenziert, nicht kopiert. Vor jeder Phase ist die aktuelle Fassung zu prüfen.
- **B-G-02 (MUSS):** Eigenes Repository `tomi-w80/VAMIREO.banking`, eigenständig lauffähig und versioniert (TA-G03).
- **B-G-03 (MUSS):** Betrieb mit Docker Compose auf dem eigenen Linux-Server, neben anderen VAMIREO-Anwendungen (TA-G04). Skripte für Installation, Update, Sicherung, Wiederherstellung und Deinstallation (TA-B05).
- **B-G-04 (SOLL):** Grundausstattung aus der aktuellsten Vorlage übernehmen (TA-Z01). Aus VAMIREO.verein zusätzlich prüfen und übernehmen: Bankadapter-Schnittstelle mit Simulation, TAN-Ablauf, Import von CAMT, MT940 und CSV. Herkunft und Commit dokumentieren. Andere VAMIREO-Repositories werden nicht verändert.
- **B-G-05 (MUSS):** Arbeit in Phasen mit lauffähigen, getesteten Zwischenständen. Keine Menüpunkte ohne Funktion (TA-G09).
- **B-G-06 (MUSS):** Ausgehende Verbindungen nur zu den bestätigten FinTS-Adressen der eingerichteten Banken sowie zu selbst konfigurierten Diensten wie E-Mail. Keine Cloud-, Analyse- oder KI-Dienste (TA-G02).

### 1.3 Abgrenzung für Version 1.0 [V]

Nicht enthalten sind Überweisungen, Lastschriften und Daueraufträge, Wertpapierhandel, Steuererklärung, doppelte Buchführung und Fremdwährungskonten. Die Anwendung ist gegenüber Banken **nur lesend**. Vereinsfinanzen bleiben in VAMIREO.verein, Belege der Warenwirtschaft in VAMIREO.erp.

### 1.4 Einordnung zu WISO Mein Geld

Vorbild ist der Funktionsumfang, nicht die Gestaltung. Oberfläche, Texte und Kategorienbaum werden selbst entwickelt.

| Funktion im Vorbild | VAMIREO.banking |
|---|---|
| Alle Onlinekonten auf einmal abrufen | 1.0 (B-F-05) |
| Konten online oder offline führen, auch Barkonten | 1.0 (B-K-01) |
| Automatische Kategorien über Regeln | 1.0 (B-C-05) |
| Buchungen aufsplitten | 1.0 (B-C-04) |
| Umbuchungen | 1.0 (Abschnitt 7) |
| Auswertungen, Kontostandsprognose | Auswertungen 1.0, Prognose SOLL |
| Vertragsverwaltung | KANN |
| Depots, Fremdwährung, Versicherungen, Sachwerte | KANN; bis dahin als Offline-Konto mit Saldo |
| Überweisungen und Lastschriften | nicht in 1.0 (OE-04) |

*Quellenhinweis:* Die Produktseite war beim Entwurf nicht direkt abrufbar. Die Übersicht beruht auf Suchergebnissen zu Hersteller- und Drittseiten und ist nicht vollständig (OE-10).

## 2. Oberfläche

- **B-UI-01 (MUSS):** VAMIREO-Schale mit den Reitern **banking** und **sys**, installierbar als App (PWA), hell und dunkel, nutzbar auf PC, Tablet und Smartphone. Eigene Navigationsfarbe, Vorschlag: dunkles Marineblau aus dem Schriftzug des Logos mit Türkis als Akzent. Petrol (recruiting, erp), Blau `#0069B4` und Violett (verein) sind vergeben; Kontrast und Unterscheidbarkeit prüfen (TA-F01, TA-F02).
- **B-UI-06 (MUSS):** Produktlogo ist `assets/branding/vamireo-banking-logo-original.png`. Es wird unverändert verwendet; Zuschnitte, Größen und eine Fassung für dunklen Hintergrund entstehen daraus, ohne Form oder Farben neu zu zeichnen.
- **B-UI-02 (MUSS):** Navigation, sichtbar je nach Recht:

| Gruppe | Punkte |
|---|---|
| Übersicht | Startseite, Aufgaben |
| Konten | Kontenliste, Umsätze, Kontenabruf, Import |
| Zuordnung | Nicht zugeordnet, Umbuchungen, Regeln, Kategorien |
| Auswertungen | Einnahmen/Ausgaben, Kategorien, Vermögensverlauf, Budgets |
| Haushalt | Personen und Kontenfreigaben, Bankzugänge |
| sys | Pflichtgliederung nach VAMIREO.sys, dazu Gruppe „Banking“ (Bankenliste, FinTS-Produktnummer, Importprofile) |

- **B-UI-03 (MUSS):** Die Startseite zeigt alle für die Person sichtbaren Konten nach Gruppen mit Saldo und Stand, die Gesamtsumme, Einnahmen und Ausgaben des Monats und offene Aufgaben (TAN-Freigabe nötig, Import fällig, nicht zugeordnete Buchungen, unklare Umbuchungen). Jede Zahl führt zur passenden gefilterten Liste.
- **B-UI-04 (MUSS):** Umsatzliste über ein, mehrere oder alle sichtbaren Konten mit Volltextsuche und Filtern nach Zeitraum, Konto, Kategorie, Betrag, Gegenseite, Status und Umbuchung. Kategorie direkt in der Zeile wählbar, auch für mehrere markierte Buchungen gemeinsam.
- **B-UI-05 (MUSS):** Bei jedem Saldo steht, wann und woraus er stammt: von der Bank gemeldet, aus einem Auszug oder berechnet.

## 3. Personen, Rollen und Kontenfreigaben

- **B-R-01 (MUSS):** Eine Installation entspricht einem Haushalt mit mehreren Personen, jede mit eigenem Benutzerkonto. Lokale Konten genügen; die Anbindung an ein Verzeichnis ist Teil der Grundausstattung und bleibt optional.
- **B-R-02 (MUSS):** Zugriff wird **je Person und Konto** vergeben. Die Stufen bauen aufeinander auf:

| Stufe | Darf |
|---|---|
| Sehen | Saldo, Umsätze, Belege und Auswertungen des Kontos |
| Bearbeiten | zusätzlich Kategorien, Notizen, Umbuchungen, Import und manuelle Buchungen |
| Verwalten | zusätzlich Kontodaten, Freigaben, Archivieren und Löschen |

- **B-R-03 (MUSS):** Vorgesehene Rollen; sie sind anpassbar:

| Rolle | Konten | Weitere Rechte |
|---|---|---|
| Eltern | **alle Konten**, auch künftig angelegte, Stufe Verwalten | Bankzugänge, Freigaben, Kategorien, Regeln, Budgets |
| Kind | **nur ausdrücklich zugeordnete Konten**, Stufe je Konto | keine Bankzugänge, keine Freigaben |
| Mitlesen | nur ausdrücklich zugeordnete Konten, Stufe Sehen | keine |
| Systemadministration | **keine Konten** | nur sys (TA-A04) |

- **B-R-04 (MUSS):** Ein neues Konto sehen zunächst nur die Person, die es angelegt hat, und Personen mit dem Recht „Alle Konten“. Das gilt auch für Konten, die ein Bankabruf neu findet. Es gibt keine automatische Freigabe an Kinder.
- **B-R-05 (MUSS):** Freigabe und Bankzugang sind getrennt. Beispiel: Das Konto eines Kindes wird über den VR-NetKey eines Elternteils abgerufen und dem Kind zugeordnet. Das Kind sieht das Konto, aber weder den Zugang noch die übrigen Konten.
- **B-R-06 (MUSS):** Nicht freigegebene Konten sind **nirgends** erkennbar: weder in Listen, Summen, Suche, Umbuchungen, Regeln, Benachrichtigungen, Exporten und Fehlermeldungen noch über geratene Adressen. Der Server prüft das bei jedem Aufruf (TA-R03).
- **B-R-07 (MUSS):** Änderungen an Freigaben gelten sofort und stehen im Audit-Protokoll. Mindestens eine Person mit „Alle Konten“ bleibt immer bestehen.
- **B-R-08 (SOLL) [V]:** Eltern können die Ansicht einer Person prüfen („Was sieht …?“), ohne deren Konto zu benutzen.

## 4. Konten

- **B-K-01 (MUSS):** Zwei Arten der Kontoführung:
  - **Online-Konto:** Umsätze kommen über einen Bankzugang; Dateiimport ist zusätzlich möglich.
  - **Offline-Konto:** Umsätze kommen aus Dateien, von Hand oder beidem.
- **B-K-02 (MUSS):** Kontoarten: Girokonto, Tagesgeld/Sparkonto, Festgeld, Kreditkarte, Darlehen, Bausparen, Bargeld, Sonstiges.
- **B-K-03 (MUSS):** Angaben: Bezeichnung, Bank, Inhaber, IBAN oder Kartenkennung (nur letzte vier Stellen), Kontoart, Anfangssaldo mit Datum, Gruppe, Farbe, Status aktiv oder archiviert, „zählt zum Gesamtsaldo“. Währung in 1.0 ist EUR; ein Fremdwährungsbetrag des Umsatzes bleibt als Information erhalten.
- **B-K-04 (MUSS):** Ein Konto kann ohne Verlust von Umsätzen, Kategorien und Freigaben zwischen offline und online wechseln, wenn eine Bank später abrufbar wird oder wegfällt.
- **B-K-05 (MUSS):** Dasselbe Konto (gleiche IBAN) existiert nur einmal, auch wenn es über mehrere Zugänge erreichbar ist.
- **B-K-06 (MUSS):** Beträge als `Decimal` bzw. `numeric`, nie als Gleitkommazahl. Der berechnete Saldo wird mit dem Saldo der Bank oder des Auszugs verglichen; Abweichungen werden mit Datum und Betrag angezeigt und nie still ausgeglichen.
- **B-K-07 (MUSS):** Archivieren erhält alle Daten. Endgültiges Löschen verlangt die Stufe Verwalten, eine Bestätigung mit Angabe der betroffenen Buchungen und löst Umbuchungen sauber auf.

## 5. Bankabruf

### 5.1 Banken

| Bank | Zugang | Stand der Klärung |
|---|---|---|
| **Harzer Volksbank eG** | VR-NetKey oder Alias, PIN, Freigabe per VR SecureGo plus | BLZ 80063508, BIC GENODEF1QLB laut Bank bzw. vr.de; FinTS-Adresse zu bestätigen. Die Bank beschreibt FinTS vor allem für Geschäftskunden: Freischaltung für Privatkonten erfragen |
| **Postbank** | Postbank-ID, Passwort, Freigabe per BestSign | FinTS mit BestSign laut Berichten von 2025 möglich; Adresse und Verhalten zu bestätigen |
| Weitere Banken | FinTS mit PIN/TAN | über die Bankenliste ergänzbar, Abnahme je Bank |

### 5.2 Anforderungen

- **B-F-01 (MUSS):** Abruf über **FinTS 3.0 mit PIN/TAN**. Kein Auslesen von Bank-Webseiten und kein Umgehen von Freigaben.
- **B-F-02 (MUSS):** Einrichten eines Zugangs: Bank wählen, Kennung und PIN eingeben, TAN-Verfahren und gegebenenfalls Gerät wählen, freigeben. Danach zeigt die Anwendung **alle Konten, die die Bank für diesen Zugang meldet**, mit Kontoart und Inhaber. Die Person wählt je Konto: neu anlegen, mit vorhandenem Konto verbinden oder nicht verwenden.
- **B-F-03 (MUSS):** Je gemeldetem Konto ist sichtbar, was die Bank dafür anbietet (Saldo, Umsätze, nichts). Konten ohne abrufbare Umsätze gehen nicht unter, sondern werden als Offline-Konto angeboten. Ob Kreditkarten, Bausparverträge, Darlehen und Depots gemeldet werden, entscheidet die Bank und wird im Echttest festgehalten.
- **B-F-04 (MUSS):** Neue Konten am selben Zugang werden bei späteren Abrufen erkannt und als Aufgabe gemeldet, nicht still angelegt. Entfallene Konten werden gemeldet; ihre Daten bleiben.
- **B-F-05 (MUSS):** Abruf für ein Konto, einen Zugang oder **alle Zugänge auf einmal**. Der Fehler einer Bank hält die übrigen nicht auf. Der Verlauf zeigt je Konto Zeit, Ergebnis, Anzahl neuer Buchungen und Saldo.
- **B-F-06 (MUSS):** Geplanter automatischer Abruf je Zugang mit einstellbaren Zeiten, soweit die PIN gespeichert ist (B-F-09). Verlangt die Bank eine Freigabe, wird der Lauf angehalten und eine Benachrichtigung in der Anwendung und auf Wunsch per E-Mail erzeugt. Die Person startet die Freigabe selbst. So entstehen keine unerwarteten Freigabeanfragen auf dem Smartphone.
- **B-F-07 (MUSS):** Freigabearten: Bestätigung in der Banking-App (SecureGo plus, BestSign) mit begrenzter Statusabfrage sowie TAN-Eingabe mit Text- oder Bildaufgabe, soweit die Bank sie anbietet. Abbruch, Zeitablauf und Wiederanlauf sind geregelt. Je Zugang läuft höchstens ein Vorgang.
- **B-F-08 (MUSS):** Keine automatische Wiederholung nach falscher PIN. Der Zugang wird in der Anwendung sofort angehalten, damit die Bank ihn nicht sperrt.
- **B-F-09 (MUSS):** Die PIN **darf gespeichert werden** (OE-01, entschieden). Beim Einrichten eines Zugangs wählt die Person zwischen „PIN speichern“ (nötig für den geplanten Abruf) und „bei jedem Abruf eingeben“. Eine gespeicherte PIN liegt verschlüsselt in der Datenbank, der Schlüssel nur auf dem Server außerhalb der Datenbank (TA-B08). Sie wird nie wieder angezeigt und ist jederzeit löschbar. TANs werden nie gespeichert. PIN und TAN erscheinen nie in Logs, Audit-Einträgen, E-Mails oder Fehlermeldungen. Voraussetzung ist die Zwei-Faktor-Pflicht nach B-X-02. Diese schützt die Anmeldung, nicht den Server selbst: Wer Datenbank und Schlüssel erlangt, kann die PIN lesen. Deshalb gelten zusätzlich B-X-03 und B-X-04.
- **B-F-10 (MUSS):** Einen Zugang verwaltet nur die Person, die ihn angelegt hat. Andere Berechtigte sehen den Status, aber keine Kennung.
- **B-F-11 (MUSS):** Erster Abruf so weit zurück, wie die Bank es erlaubt, danach mit Überlappung zum letzten Abruf. Lücken zwischen zwei Abrufen werden erkannt und gemeldet.
- **B-F-12 (MUSS):** Vorgemerkte Umsätze sind gekennzeichnet, zählen nicht zum gebuchten Saldo und werden durch die endgültige Buchung ersetzt. Eine schon gewählte Kategorie bleibt erhalten.
- **B-F-13 (MUSS):** Eigene FinTS-Produktnummer der Deutschen Kreditwirtschaft für VAMIREO.banking. Eine Registrierung gilt für alle Banken. Nummern anderer Produkte (Hibiscus) oder der Bibliotheken werden nicht verwendet. Die Nummer ist Konfiguration und steht nicht im Repository. Ohne gültige Nummer kein Echtabruf.
- **B-F-14 (MUSS):** Bankbibliothek hinter einer eigenen Adapter-Schnittstelle. Ausgangspunkt ist die Entscheidung aus VAMIREO.verein (ADR 0001): **python-fints**, ersatzweise **HBCI4Java** (Basis von Hibiscus) als interner Dienst ohne veröffentlichten Port. Vor der Umsetzung wird das für Harzer Volksbank und Postbank in einer eigenen ADR geprüft.
- **B-F-15 (MUSS):** Simulationsadapter für Entwicklung und CI, überall als „Simulation“ gekennzeichnet.
- **B-F-16 (SOLL):** Elektronische Kontoauszüge als PDF abrufen, soweit die Bank das über FinTS anbietet, und am Konto ablegen.

## 6. Offline-Konten: Import und manuelle Buchungen

### 6.1 Gemeinsamer Ablauf

- **B-I-01 (MUSS):** Ablauf: Datei wählen → Konto und Format erkennen → **Vorschau** mit neuen, bereits vorhandenen und fehlerhaften Umsätzen → Übernahme. Ohne Bestätigung wird nichts gebucht. Mehrere Dateien auf einmal sind möglich.
- **B-I-02 (MUSS):** Formate: **PDF, CSV, Excel (XLSX)**, CAMT (052/053, auch als ZIP) und MT940. Aus Excel-Dateien werden nur Werte gelesen, keine Makros, Formeln oder externen Verweise; Größe und Zeilenzahl sind begrenzt.
- **B-I-03 (MUSS):** Dubletten werden auch bei überlappenden Zeiträumen erkannt und zwischen Abruf, CSV, PDF und Handbuchung. Grundlage ist eine Bankreferenz, sonst ein Fingerabdruck aus Datum, Betrag, Gegenseite und Text. Zwei echte gleiche Buchungen an einem Tag bleiben erhalten; Zweifelsfälle entscheidet die Person.
- **B-I-04 (MUSS):** Originaldatei unverändert und verschlüsselt ablegen, mit Prüfsumme, Zeitpunkt und Person. Jede importierte Buchung verweist auf ihre Datei. Uploads durchlaufen Typ- und Virenprüfung (TA-X02).
- **B-I-05 (MUSS):** Ein Import lässt sich als Ganzes zurücknehmen. Wurden Buchungen inzwischen kategorisiert, geteilt oder verknüpft, zeigt die Anwendung das vorher an.
- **B-I-06 (SOLL) [V]:** **Überwachter Ordner** auf dem Server je Konto: Eine abgelegte Datei wird eingelesen und als Aufgabe zur Prüfung vorgelegt. Je Konto einstellbar ist die direkte Übernahme, aber nur bei fehlerfreiem Lesen und stimmigem Saldo.
- **B-I-07 (SOLL) [V]:** Erinnerung, wenn für ein Offline-Konto der erwartete monatliche Auszug fehlt.

### 6.2 CSV und Excel

- **B-I-10 (MUSS):** Importprofil je Bank: Trennzeichen bzw. Tabellenblatt, Zeichensatz, Kopfzeile, Datums- und Zahlenformat, Spaltenzuordnung, Vorzeichenregel, zu überspringende Zeilen. Vorschlag aus den Spaltennamen, Vorschau beim Anpassen.
- **B-I-11 (MUSS):** Profile werden gespeichert und beim nächsten Import automatisch erkannt. Ändert die Bank ihr Format, bricht der Import mit verständlicher Meldung ab, statt falsch zu buchen.

### 6.3 PDF

- **B-I-20 (MUSS):** PDF-Kontoauszüge mit Textebene über ein **Leseprofil je Bank und Layout** auswerten: Auszugsnummer, Zeitraum, Anfangs- und Endsaldo, Umsätze mit mehrzeiligem Text, über mehrere Seiten.
- **B-I-21 (MUSS):** Kontrollrechnung: Anfangssaldo + Umsätze = Endsaldo. Geht sie nicht auf, wird die Abweichung angezeigt und nur nach Prüfung und Korrektur übernommen. Fehlen Salden im Dokument, gilt eine ausgewiesene Summe oder die ausdrückliche Bestätigung.
- **B-I-22 (MUSS):** Erkannte Umsätze sind in der Vorschau neben dem PDF korrigierbar. Korrekturen sind gekennzeichnet.
- **B-I-23 (MUSS):** Erstes Profil: **Kreditkarte der easybank Deutschland** (Abschnitt 6.5).
- **B-I-24 (MUSS):** Ein PDF ohne passendes Profil kann trotzdem als Auszug am Konto abgelegt und von Hand gebucht werden.
- **B-I-25 (KANN):** Texterkennung für eingescannte Auszüge, lokal auf dem Server.

### 6.4 Manuelle Buchungen

- **B-I-30 (MUSS):** In Offline-Konten Buchungen anlegen, ändern und löschen: Datum, Betrag, Einnahme/Ausgabe/Umbuchung, Gegenseite, Text, Kategorie, Notiz. Die Erfassung ist auf dem Smartphone mit wenigen Eingaben möglich, mit Vorschlägen aus früheren Buchungen.
- **B-I-31 (MUSS):** Kommt später ein passender Umsatz per Import, schlägt die Anwendung vor, beide zusammenzuführen. Kategorie und Notiz bleiben erhalten.
- **B-I-32 (MUSS):** Abgerufene und importierte Umsätze behalten ihre Originaldaten. Änderbar sind nur eigene Angaben wie Kategorie, Notiz und Anzeigename.
- **B-I-33 (SOLL):** Wiederkehrende Buchungen als Vorlage mit Intervall, zum Beispiel Taschengeld in bar.
- **B-I-34 (SOLL):** Bestandsabgleich für Bargeld: gezählten Betrag eingeben, Differenz als eigene, gekennzeichnete Buchung anlegen.

### 6.5 Profil easybank Deutschland, Kreditkarte

Die easybank-Kreditkarte (früher Barclays) wird als Offline-Konto der Art Kreditkarte geführt. Zum Export liegt bisher nur die Beschreibung eines anderen Open-Source-Projekts vor: Excel-Datei `Umsätze.xlsx` mit Kopfblock (Kreditrahmen, Verfügungsrahmen, Stand) und den Spalten Referenznummer, zweimal „Buchungsdatum“, Betrag, Beschreibung, Status, Kartennummer, Originalbetrag, Details und weiteren. Ob es zusätzlich CSV gibt und ob der Aufbau stimmt, klären die Musterdateien (OE-02). Bis dahin sind die folgenden Punkte vorläufig.

- **B-I-40 (MUSS):** Umsatzexport (Excel oder CSV) und Monatsabrechnung (PDF) desselben Zeitraums führen zum gleichen Ergebnis ohne Dubletten. Ältere Abrechnungen mit dem Namen Barclays werden erkannt, sofern Muster vorliegen.
- **B-I-41 (MUSS):** Bedeutung der beiden Spalten „Buchungsdatum“ anhand der Musterdateien festlegen (Belegdatum und Buchungstag) und beide Werte speichern.
- **B-I-42 (MUSS):** Referenznummern, die Excel als Zahl gespeichert und dadurch gekürzt hat, gelten nicht als eindeutig; dann greift der Fingerabdruck aus B-I-03.
- **B-I-43 (MUSS):** Umsätze mit Status „vorgemerkt“ werden wie in B-F-12 behandelt.
- **B-I-44 (MUSS):** Bei Fremdwährung zählt der Euro-Betrag; der Originalbetrag bleibt als Information sichtbar.
- **B-I-45 (MUSS):** Mehrere Karten in einer Datei gehören zum selben Konto. Gespeichert werden je Umsatz höchstens die letzten vier Stellen der Karte.
- **B-I-46 (MUSS):** Der Einzug der Abrechnung vom Girokonto wird als **Umbuchung** erkannt (Abschnitt 7), damit die Kartenumsätze nicht doppelt als Ausgabe zählen.
- **B-I-47 (MUSS):** Saldenkontrolle mit den Angaben der Datei; enthält der Verfügungsrahmen vorgemerkte Umsätze, werden diese herausgerechnet.
- **B-I-48 (MUSS):** Für die Tests im Repository werden künstliche Dateien mit gleichem Aufbau erstellt; Musterdateien des Auftraggebers werden nie eingecheckt.

## 7. Umbuchungen

Eine Umbuchung verbindet den Abgang auf einem eigenen Konto mit dem Zugang auf einem anderen. Beispiele: Girokonto an Sparkonto, Ausgleich der Kreditkarte, Bargeldabhebung, Taschengeld.

- **B-U-01 (MUSS):** Beide Seiten bleiben als eigene Buchungen auf ihren Konten erhalten und werden verknüpft. Salden ändern sich dadurch nie.
- **B-U-02 (MUSS):** Automatische Erkennung anhand von entgegengesetzt gleichem Betrag, eigener IBAN der Gegenseite, Datum im Abstand weniger Tage (einstellbar) und Text. Bei eindeutigem Treffer mit passender IBAN wird verknüpft, sonst nur vorgeschlagen. Jede Verknüpfung ist aufhebbar; eine abgelehnte wird nicht erneut vorgeschlagen.
- **B-U-03 (MUSS):** Ist erst eine Seite vorhanden, etwa weil der Auszug des Offline-Kontos noch fehlt, heißt der Zustand „Gegenbuchung erwartet“. Trifft sie ein, wird verknüpft.
- **B-U-04 (MUSS):** Für Offline-Konten ohne Auszüge, zum Beispiel Bargeld, legt die Anwendung die Gegenbuchung auf Wunsch selbst an, auch per Regel („Geldautomat → Bargeld“). Ein späterer Import erzeugt keine Dublette (B-I-31).
- **B-U-05 (MUSS):** **Zählregel für Auswertungen:** Liegen beide Konten in der betrachteten Auswahl, ist die Umbuchung neutral, zählt also weder als Einnahme noch als Ausgabe. Liegt nur eines darin, zählt sie dort als Zu- oder Abgang. Beispiel Taschengeld: In der Gesamtsicht der Eltern ist es neutral, in der Sicht des Kindes auf sein Konto eine Einnahme.
- **B-U-06 (MUSS):** Jede Seite kann eine eigene Kategorie tragen, die nur wirkt, wenn die Umbuchung nach B-U-05 zählt.
- **B-U-07 (MUSS):** Sieht eine Person das Gegenkonto nicht, erscheint die Buchung für sie wie eine gewöhnliche Buchung mit den Angaben der Bank. Weder Name noch Vorhandensein des anderen Kontos in der Anwendung wird verraten (B-R-06).
- **B-U-08 (MUSS):** Teilbeträge einer geteilten Buchung können Umbuchung sein, zum Beispiel eine Kreditrate aus Tilgung (Umbuchung auf das Darlehenskonto) und Zinsen (Ausgabe).
- **B-U-09 (SOLL):** Eine Sammelbuchung mit mehreren Gegenbuchungen verknüpfen. Eine Differenz, etwa eine Gebühr, wird als eigener Teilbetrag ausgewiesen.

## 8. Kategorien und Regeln

- **B-C-01 (MUSS):** Jeder Buchung kann eine Kategorie zugeordnet werden. Buchungen ohne Kategorie sind gültig und stehen unter „Nicht zugeordnet“.
- **B-C-02 (MUSS):** Gemeinsamer Kategorienbaum des Haushalts mit zwei Ebenen (Haupt- und Unterkategorie), Richtung Einnahme, Ausgabe oder beides, Farbe und Symbol. Ein Startbestand wird mitgeliefert und ist frei änderbar.
- **B-C-03 (MUSS):** Kategorien umbenennen, verschieben, zusammenführen und deaktivieren. Verwendete Kategorien werden nicht gelöscht, sondern zusammengeführt oder deaktiviert; die betroffene Anzahl wird vorher angezeigt, ohne fremde Konten offenzulegen.
- **B-C-04 (MUSS):** Buchung in beliebig viele Teilbeträge mit eigener Kategorie und Notiz **aufteilen**. Die Summe muss centgenau stimmen. Auswertungen zählen nur die Teilbeträge.
- **B-C-05 (MUSS):** **Regeln** ordnen neue Buchungen automatisch zu. Bedingungen: Gegenseite, IBAN, Gläubiger-ID, Text, Betrag oder Betragsspanne, Konto, Richtung. Ergebnis: Kategorie, Anzeigename, Umbuchung. Reihenfolge festlegbar; Test und Vorschau vor dem Speichern; Anwendung auf vorhandene Buchungen nur nach Bestätigung.
- **B-C-06 (MUSS):** Von Hand gesetzte Kategorien werden nie durch Regeln überschrieben. Bei jeder Buchung ist erkennbar, ob die Kategorie von Hand oder durch welche Regel gesetzt wurde.
- **B-C-07 (MUSS):** Nach einer Zuordnung von Hand bietet die Anwendung an, daraus eine Regel zu erstellen.
- **B-C-08 (MUSS):** Regeln wirken nur auf Konten, die ihr Ersteller bearbeiten darf, und sind für andere nur sichtbar, soweit sie deren Konten betreffen.
- **B-C-09 (SOLL):** Schlagwörter zusätzlich zur Kategorie, zum Beispiel „Urlaub 2027“.
- **B-C-10 (SOLL):** Belege (PDF, Bild) an Buchungen anhängen.

## 9. Auswertungen und Budgets

- **B-A-01 (MUSS):** Einnahmen und Ausgaben je Monat, Jahr und freiem Zeitraum, mit Vergleich zum Vorzeitraum.
- **B-A-02 (MUSS):** Summen je Haupt- und Unterkategorie mit Diagramm und Tabelle, aufklappbar bis zur einzelnen Buchung.
- **B-A-03 (MUSS):** Verlauf von Kontoständen und Gesamtsaldo. Zeiträume ohne gesicherte Daten sind als Lücke erkennbar.
- **B-A-04 (MUSS):** Jede Auswertung nennt die einbezogenen Konten, folgt der Zählregel B-U-05 und weist nicht zugeordnete Buchungen getrennt aus. Vorgemerkte Umsätze zählen nicht.
- **B-A-05 (MUSS):** Export der Umsätze und Auswertungen als CSV, Auswertungen auch als PDF; stets nur mit sichtbaren Konten.
- **B-A-06 (SOLL):** Budgets je Kategorie und Monat mit Stand und Hinweis bei Überschreitung.
- **B-A-07 (SOLL) [V]:** Wiederkehrende Zahlungen erkennen und daraus den voraussichtlichen Kontostand der nächsten Wochen berechnen, deutlich als Prognose gekennzeichnet.
- **B-A-08 (KANN):** Verträge mit Laufzeit, Kündigungsfrist und Erinnerung.

## 10. Benachrichtigungen

- **B-N-01 (MUSS):** Über die Glocke und auf Wunsch per E-Mail: Freigabe nötig, Abruf fehlgeschlagen, Importdatei zu prüfen, Saldo weicht ab, neues Konto am Zugang. E-Mails enthalten keine Kontonummern, Beträge oder Namen von Gegenseiten.
- **B-N-02 (SOLL):** Einstellbare Hinweise: Kontostand unter einem Wert, hohe Abbuchung, Budget überschritten, Auszug überfällig.

## 11. Übernahme vorhandener Daten

- **B-M-01 (KANN):** Einmalige Übernahme früherer Umsätze aus **WISO Mein Geld** über dessen Dateiexport, mit frei wählbarer Zuordnung der Kategorien, Probelauf und Saldenabgleich. Nicht Voraussetzung für 1.0 (OE-06).
- **B-M-02 (MUSS):** Ohne Übernahme beginnt jedes Konto mit einem Anfangssaldo zum Stichtag. Ältere Umsätze lassen sich später ergänzen, ohne dass sich der heutige Saldo ändert.
- **B-M-03 (MUSS):** Vollständiger Export aller Daten eines Haushalts in offenen Formaten, damit ein späterer Wechsel möglich bleibt.

## 12. Datenmodell (fachlicher Mindestentwurf)

| Entität | Bedeutung |
|---|---|
| Account | Konto, online oder offline, mit Anfangssaldo und Status |
| AccountAccess | Freigabe Person – Konto mit Stufe |
| Bank / BankConnection | Bank mit Adresse; persönlicher Zugang, verschlüsselte Kennung, optional verschlüsselte PIN |
| ConnectionAccount | von der Bank gemeldetes Konto, Verbindung zu Account |
| SyncRun | Abruf mit Zustand, Freigabe, Ergebnis |
| ImportFile / ImportProfile / ImportRun | Originaldatei, Leseprofil, Importlauf mit Vorschau |
| Transaction | Umsatz mit unveränderlichen Originaldaten und Herkunft (Abruf, Datei, manuell) |
| TransactionSplit | Teilbetrag mit Kategorie und Notiz; ungeteilt genau einer |
| Transfer / TransferLeg | Umbuchung und ihre Seiten, bezogen auf Teilbeträge |
| Category / Rule / Tag / Budget | Zuordnung und Planung |
| BalanceSnapshot | gemeldeter Saldo mit Zeitpunkt und Quelle |
| Document | Auszug oder Beleg, verschlüsselt abgelegt |
| AuditEvent / Notification | Nachweis und Hinweise nach VAMIREO.sys |

Die Datenbank sichert zu: Teilbeträge ergeben den Umsatz, ein Teilbetrag gehört zu höchstens einer Umbuchung, die Seiten einer Umbuchung liegen auf verschiedenen Konten, je Zugang ist höchstens ein Abruf offen, eine IBAN ist im Haushalt eindeutig.

## 13. Sicherheit, Datenschutz und Betrieb

- **B-X-01 (MUSS):** Alle Vorgaben aus VAMIREO.sys gelten, insbesondere interne Netze, TLS, serverseitige Rechteprüfung, Audit-Protokoll und Zwei-Faktor für die Administration.
- **B-X-02 (MUSS):** **Zwei-Faktor-Anmeldung für alle Personen bei jeder Anmeldung**, auch für Kinder, nicht abschaltbar und ohne „Gerät merken“. Das verschärft TA-P07 und gilt für jede Anmeldeart; eine Anmeldung allein über Windows oder ein Verzeichniskonto genügt nicht. Als Zwei-Faktor-Anmeldung zählen Passwort oder Windows-Anmeldung mit Einmalcode und ein Passkey nach B-X-08. Der erste Zugriff nach der Kontoanlage ist nur zum Einrichten möglich.
- **B-X-03 (MUSS):** Betrieb im Heimnetz oder über VPN empfohlen; ein öffentlicher Zugang über das Internet ist nicht vorgesehen und wird in der Installationsanleitung entsprechend behandelt.
- **B-X-04 (MUSS):** Verschlüsselte, geprüfte Sicherung von Datenbank und Dateien. Der Schlüssel wird getrennt gesichert. Nach einer Wiederherstellung entstehen weder Dubletten noch ungewollte Abrufe.
- **B-X-05 (MUSS):** **Keine echten Kontoauszüge, IBANs, Kennungen, Produktnummern oder Namen** in Repository, Tests, Bildschirmfotos, Tickets oder externen Diensten. Das Repository ist öffentlich; `.gitignore` schließt übliche Ablageorte aus, ersetzt aber keine Prüfung vor dem Commit.
- **B-X-06 (MUSS):** Echte Bankabrufe nur auf dem Server des Auftraggebers, nach seiner Freigabe und durch ihn selbst.
- **B-X-07 (SOLL):** 20.000 Umsätze je Konto und 200.000 insgesamt; Umsatzliste und Auswertungen antworten dabei in der Regel innerhalb von zwei Sekunden. **[V]**
- **B-X-08 (SOLL):** **Anmeldung mit Fingerabdruck, Gesicht oder Gerätesperre** (Passkeys nach WebAuthn), freiwillig je Person und Gerät, am Smartphone und am PC. Sie ersetzt Passwort und Einmalcode. Das Gerät muss die Person bei jeder Anmeldung prüfen. Einrichten verlangt eine vollständige Anmeldung und einen Einmalcode; Geräte lassen sich einzeln entfernen. Ein gesperrtes oder nicht mehr berechtigtes Verzeichniskonto kommt auch damit nicht hinein. Personen mit Verwaltungsrechten melden sich immer mit Passwort und Einmalcode an.

## 14. Entwicklungsphasen

| Version | Inhalt | Voraussetzung |
|---|---|---|
| 0.1.x | Repository, Grundausstattung, Personen und Kontenfreigaben, Konten; ADR Bankanbindung | Pflichtenheft bestätigt |
| 0.2.x | Offline-Konten: manuelle Buchungen, CSV- und PDF-Import, Profil easybank-Kreditkarte | Musterdateien der easybank |
| 0.3.x | Kategorien, Aufteilung, Regeln, **Umbuchungen** | – |
| 0.4.x | FinTS: Harzer Volksbank, danach Postbank; Zugänge, Freigabe, geplanter Abruf | Produktnummer, Freigabe Echttest |
| 0.5.x | Auswertungen, Export, Budgets, Benachrichtigungen | – |
| 0.6.x | SOLL-Funktionen nach Priorität, ggf. Übernahme aus WISO Mein Geld | OE-06, OE-10 |
| 0.9.x | Parallelbetrieb, Wiederherstellung, Sicherheitsprüfung, Handbücher | – |
| 0.10.x | Anmeldung mit Fingerabdruck (B-X-08), Korrekturen aus dem Probebetrieb | – |
| 1.0.0 | Freigabe nach Abnahme aller MUSS-Anforderungen | – |

**Früher Banktest:** Bereits während 0.1 prüft der Auftraggeber mit einem kleinen, nur lesenden Testprogramm auf seinem Server beide Banken: Anmeldung, gemeldete Konten, Saldo, Umsätze, Freigabe. Erst das Ergebnis bestätigt die Wahl der Bibliothek. Voraussetzung ist die Produktnummer.

## 15. Abnahmetests

| ID | Test | Erwartetes Ergebnis |
|---|---|---|
| AT-01 | Harzer Volksbank: Zugang mit VR-NetKey einrichten und abrufen (echt) | Alle von der Bank gemeldeten Konten erscheinen; Salden stimmen; nicht abrufbare Konten benannt |
| AT-02 | Postbank: Zugang mit BestSign einrichten und abrufen (echt) | wie AT-01 |
| AT-03 | Zweiter Abruf mit überlappendem Zeitraum; Abbruch während der Freigabe | Keine Dubletten; Wiederanlauf möglich |
| AT-04 | Geplanter Abruf, Bank verlangt Freigabe | Lauf hält an, Benachrichtigung, keine unerwartete Anfrage auf dem Smartphone |
| AT-05 | Falsche PIN | Genau ein Versuch, Zugang angehalten, PIN in keinem Log |
| AT-06 | easybank-Kreditkarte: Umsatzexport und PDF-Abrechnung desselben Monats nacheinander | Gleiche Umsätze, keine Dubletten, Endsaldo stimmt |
| AT-07 | PDF mit unlesbarer Zeile oder geändertem Layout | Abweichung angezeigt, keine stille Übernahme |
| AT-08 | Kind meldet sich an; ruft fremde Konten über Adresse, Suche, Export und Auswertung auf | Nur eigene Konten; kein Hinweis auf andere |
| AT-09 | Eltern melden sich an; danach entsteht ein neues Konto | Alle Konten sichtbar, auch das neue; für das Kind nicht |
| AT-10 | Ausgleich der Kreditkarte vom Girokonto, Auszug folgt zwei Wochen später | Erst „Gegenbuchung erwartet“, dann verknüpft; Ausgaben nicht doppelt |
| AT-11 | Taschengeld vom Elternkonto auf das Kinderkonto | Gesamtsicht neutral; Kind sieht Einnahme und kein Elternkonto |
| AT-12 | Kreditrate in Tilgung und Zinsen aufteilen; Summe um 1 Cent falsch | Nur Zinsen sind Ausgabe; falsche Summe abgelehnt |
| AT-13 | Zwei gleiche Buchungen am selben Tag | Beide bleiben erhalten |
| AT-14 | Von Hand gesetzte Kategorie, danach passende Regel | Kategorie bleibt |
| AT-15 | Systemadministration ohne fachliche Rolle | Kein Zugriff auf Konten, auch nicht durch Selbstvergabe |
| AT-16 | Installation auf leerem Server, Sicherung, Wiederherstellung | Salden, Umbuchungen, Dateien und Freigaben identisch |
| AT-17 | Anmeldung ohne zweiten Faktor für Eltern, Kind und Administration, auch über Verzeichniskonto | Kein Zugriff auf Daten |
| AT-18 | Zugang mit gespeicherter PIN; danach PIN löschen | PIN über keine Ansicht oder Schnittstelle lesbar; nach dem Löschen kein geplanter Abruf |

**Definition of Done:** Alle MUSS-Anforderungen und die Checkliste aus VAMIREO.sys Abschnitt 15 sind mit Umsetzung und Test belegt; CI grün; Echttests beider Banken dokumentiert; Handbücher aktuell; Freigabe durch den Auftraggeber.

## 16. Entscheidungen

### 16.1 Getroffen

| Nr. | Frage | Entscheidung |
|---|---|---|
| OE-01 | Bank-PIN speichern? | **26.12.2026:** Ja, möglich; dafür Zwei-Faktor bei jeder Anmeldung Pflicht (B-F-09, B-X-02) |
| OE-02a | Welche Easybank? | **26.12.2026:** easybank Deutschland, Kreditkarte (Abschnitt 6.5) |
| OE-06 | Altdaten übernehmen? | **26.12.2026:** Bisher WISO Mein Geld; Übernahme nicht nötig, aber möglich (B-M-01 KANN) |

Bei der Umsetzung von 0.3 festgelegt, jederzeit änderbar:

- **B-U-05** gilt auch, solange eine Gegenbuchung nur erwartet wird. Sonst wäre die Abbuchung der Kreditkarte bis zum
  nächsten Auszug eine Ausgabe.
- **B-U-02:** höchstens fünf Tage Abstand, einstellbar von 1 bis 14.
- **B-C-05:** Die erste passende Regel entscheidet allein. Regeln werden nicht kombiniert.
- **B-C-02:** Kategorien pflegen nur Eltern; zuordnen darf jede Person mit der Stufe Bearbeiten.

Bei der Umsetzung von 0.4 festgelegt, jederzeit änderbar:

- **B-F-06:** höchstens vier Uhrzeiten je Zugang. Nach einer verlangten Freigabe ruht der Zeitplan bis zum nächsten eigenen
  Abruf. Löst eine Bank die Freigabe schon mit der Anmeldung aus, lässt sich **eine** Anfrage auf dem Smartphone nicht
  vermeiden (ADR 0003); das zeigt der Echttest.
- **B-F-08:** Mit dem Anhalten wird auch die gespeicherte PIN gelöscht.
- **B-F-11:** Überlappung von zehn Tagen. Neue Konten leiten ihren Anfangssaldo aus dem Saldo der Bank ab.
- **B-F-16 (SOLL):** nicht in 0.4; erst klären, ob die Banken elektronische Auszüge über FinTS anbieten.
- **B-F-14:** Prüfung für Harzer Volksbank und Postbank durch den Echttest; bis dahin bleibt ADR 0001 „vorgeschlagen“.
- **B-UI-02:** Zugänge und Abruf stehen auf einer Seite („Kontenabruf“).
- Weitere Eltern sehen Zustand und letzten Abruf eines fremden Zugangs, können ihn aber nicht starten (B-F-10).

Bei der Umsetzung von 0.5 festgelegt, jederzeit änderbar:

- **B-A-04:** Ohne eigene Auswahl zählen die Konten, die zum Gesamtsaldo zählen. Archivierte Konten bleiben in vergangenen
  Einnahmen und Ausgaben enthalten, nicht im Vermögensverlauf.
- **B-A-01:** Ein laufender Zeitraum wird nur bis heute mit dem Vorzeitraum verglichen.
- **B-A-02:** Erstattungen werden bei Kategorien genannt, aber nicht verrechnet; bei Budgets werden sie abgezogen.
- **B-A-03:** Nicht gesicherte Abschnitte erscheinen gestrichelt statt als Unterbrechung; ohne jede Daten bleibt eine Lücke.
  Rein von Hand geführte Konten gelten als gesichert.
- **B-A-06:** Budgets des Haushalts pflegen alle Personen mit dem Recht „Alle Konten“ gemeinsam. Budgets eines Kindes sieht
  nur das Kind, auch die Eltern nicht.
- **B-A-07:** Die Vorschau enthält nur wiederkehrende Zahlungen, keine Schätzung für alltägliche Einkäufe.
- **B-N-02:** „Budget überschritten“ ist eingeschaltet, sobald es ein Budget gibt; die übrigen Hinweise brauchen einen Wert.

Bei der Umsetzung von 0.6 festgelegt, jederzeit änderbar:

- **B-I-22:** Berichtigt wird in der Vorschau, vor der Übernahme. Der gelesene Wert bleibt an der Buchung sichtbar. Das PDF
  zeichnet die Anwendung selbst, ohne PDF-Plugin des Browsers.
- **B-I-06:** Ein Unterordner je Konto. Ohne Rückfrage wird nur gebucht, wenn alle Zeilen lesbar sind und der Kontostand mit dem
  Saldo der Datei übereinstimmt; die Vorgabe ist „aus“. Dateien werden verschoben, nie gelöscht.
- **B-I-33:** Vorlagen erscheinen nicht eigens in der Vorschau des Kontostands. Sie erkennt die Zahlungen nach drei Buchungen selbst.
- **B-I-34:** Kassensturz gibt es nur bei Bargeldkonten, immer mit heutigem Datum.
- **B-U-09:** Eine Differenz ist bis zur Höhe des Betrags möglich und bleibt als eigener Teilbetrag stehen.
- **B-C-09:** höchstens zehn Schlagwörter je Buchung. Es gibt keine gemeinsame Liste, damit niemand Rückschlüsse auf nicht
  sichtbare Konten ziehen kann (B-R-06).
- **B-C-10:** höchstens 20 Belege je Buchung, je 10 MB. Wer das Konto sieht, sieht auch die Belege.
- **B-M-03:** Der Export steht nur Personen mit „Alle Konten“ offen und ist nicht verschlüsselt. Persönliche Budgets und Hinweise
  anderer Personen fehlen darin, weil auch die Eltern sie in der Anwendung nicht sehen (B-A-06).

**Festlegungen aus der Umsetzung von 0.9** (Vorschläge der Entwicklung, bis der Auftraggeber widerspricht):

- **B-X-04:** Nach einer Wiederherstellung läuft nichts von selbst weiter: Alle melden sich neu an, automatische Abrufe warten
  auf einen Abruf durch die Person, alte E-Mails werden verworfen.
- **B-U-07:** Eine Umbuchung mit einem verborgenen Konto gilt für die Person als nicht vorhanden. Verknüpft sie die Buchung
  selbst, ersetzt das die verborgene Verknüpfung. Gegenbuchungen auf Konten ohne Stufe „Bearbeiten“ bleiben unberührt.
- **B-R-03:** „Alle Konten“ kommt nur mit einer eigenen Zuweisung samt Begründung, nie über eine nachträglich geänderte Rolle.
- **B-I-06:** Einen vorhandenen Unterordner wählt nur, wer alle Konten sieht.
- **Abnahme von 1.0:** Geräte-, Bank- und Wiederherstellungstests des Haushalts nach `PROBEBETRIEB.md`.

**Entscheidung des Auftraggebers zu 0.10 (30.12.2026):**

- **B-X-02, B-X-08:** Ein Passkey mit Fingerabdruck, Gesicht oder Gerätesperre zählt als Zwei-Faktor-Anmeldung: Besitz des
  Geräts und Prüfung der Person. Passwort und Einmalcode bleiben als Ersatzweg.

Bei der Umsetzung festgelegt, jederzeit änderbar:

- **B-X-08:** Passkeys gelten für die unter sys → Einstellungen eingetragene Adresse. Ändert sie sich, richten alle ihre Geräte
  neu ein. Höchstens zehn Geräte je Person.
- Passkeys, die das Gerät über ein Google-, Apple- oder anderes Konto sichert, sind erlaubt und als solche erkennbar. Auf
  Smartphones ist das der Normalfall; ein Verbot schlösse sie weitgehend aus.
- Wird ein Gerät entfernt, enden seine Sitzungen. Beim Zurücksetzen der Zwei-Faktor-Anmeldung und nach einer
  Wiederherstellung entfallen alle Geräte.

### 16.2 Offen

| Nr. | Frage | Vorschlag | Nötig bis |
|---|---|---|---|
| OE-02 | Musterdateien der easybank-Kreditkarte | Umsatzexport und PDF-Abrechnung desselben Monats, geschwärzt, Aufbau unverändert; nicht ins Repository | 0.2 |
| OE-03 | FinTS-Produktnummer beantragen | jetzt, bei der Deutschen Kreditwirtschaft; klären, ob VAMIREO.verein eine eigene braucht (Annahme: ja, je Produkt) | 0.1 |
| OE-04 | Überweisungen später? | nicht in 1.0 | 1.0 |
| OE-05 | Dürfen Kinder kategorisieren und Bargeld buchen? | ja, Stufe „Bearbeiten“ auf eigenen Konten | 0.1 |
| OE-07 | Sehen beide Eltern wirklich alles, auch Konten des anderen? | ja, wie vorgegeben; Rolle je Person entziehbar | 0.1 |
| OE-08 | Weitere Banken und Offline-Konten für 1.0? | nur Harzer Volksbank, Postbank, easybank | 0.4 |
| OE-09 | Repository ist öffentlich angelegt. Soll es so bleiben? | wie die übrige Familie möglich, solange B-X-05 eingehalten wird; sonst auf privat stellen | 0.1 |
| OE-10 | Welche Funktionen von WISO Mein Geld werden täglich genutzt und fehlen hier? | Auftraggeber prüft Abschnitt 1.4 | 0.1 |
| OE-11 | Navigationsfarbe | dunkles Marineblau, Akzent Türkis | 0.1 |

## 17. Quellen

- [VAMIREO.sys – Technische Anforderungen, Fassung 1.3](https://github.com/tomi-w80/VAMIREO.sys/blob/main/TECHNISCHE_ANFORDERUNGEN_VAMIREO.md)
- [VAMIREO.verein – ADR 0001 Bankanbindung](https://github.com/tomi-w80/VAMIREO.verein/blob/main/docs/adr/0001-bankanbindung-fints.md)
- [Harzer Volksbank eG – BLZ und BIC](https://www.vr.de/privatkunden/banken/harzer-volksbank-eg-80063508.html), [TAN-Verfahren](https://www.harzer-volksbank.de/banking-und-vertraege/banking/banking-privatkunden/tan-verfahren.html)
- [Postbank – Hinweise zur Kontoanbindung, September 2025 (fino)](https://kws.help.fino.digital/en/support/solutions/articles/80000617079-postbank)
- [FAQ Produktregistrierung der Deutschen Kreditwirtschaft](https://www.fints.org/de/hersteller/faq-produktregistrierung) (nur über Suchergebnisse ausgewertet), [Hinweis in python-fints](https://python-fints.readthedocs.io/en/latest/quickstart.html)
- [Aufbau des easybank-Excel-Exports, Projekt „haben“, Issue 3864](https://github.com/Speicherstadt/haben/issues/3864)
- [WISO Mein Geld – Produktseite](https://www.buhl.de/software/wiso-meingeld/) (nur über Suchergebnisse ausgewertet)

## Änderungsverlauf

| Fassung | Datum | Änderung |
|---|---|---|
| 0.1 | 26.12.2026 | Erster Entwurf |
| 0.2 | 26.12.2026 | Entscheidungen zu PIN, Zwei-Faktor, easybank und Altdaten; Excel-Import und Profil easybank-Kreditkarte; Logo und Navigationsfarbe; Registrierung klargestellt |
| 0.3 | 26.12.2026 | Festlegungen zu Umbuchungen, Regeln und Kategorien aus der Umsetzung von 0.3 (Abschnitt 16.1) |
| 0.4 | 26.12.2026 | Festlegungen zum Bankabruf aus der Umsetzung von 0.4 (Abschnitt 16.1) |
| 0.5 | 26.12.2026 | Festlegungen zu Auswertungen, Budgets, Vorschau und Hinweisen aus der Umsetzung von 0.5 (Abschnitt 16.1) |
| 0.6 | 27.12.2026 | Festlegungen zu Schlagwörtern, Belegen, Kassensturz, Sammelbuchungen und Gesamtexport aus der Umsetzung von 0.6 (Abschnitt 16.1) |
| 0.9 | 27.12.2026 | Festlegungen aus der Sicherheitsprüfung (Abschnitt 16.1), Checkliste für den Probebetrieb |
| 0.10 | 30.12.2026 | Anmeldung mit Fingerabdruck, Gesicht oder Gerätesperre zählt als Zwei-Faktor-Anmeldung (B-X-02, B-X-08, Abschnitt 16.1) |
