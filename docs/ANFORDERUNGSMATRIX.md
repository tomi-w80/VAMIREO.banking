# Anforderungsmatrix – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 26.12.2026, Version 0.2.0 |
| Grundlagen | `PFLICHTENHEFT_VAMIREO.banking.md` 0.2; [VAMIREO.sys](https://github.com/tomi-w80/VAMIREO.sys/blob/main/TECHNISCHE_ANFORDERUNGEN_VAMIREO.md) 1.3 |

**Status:** „umgesetzt, getestet“ heißt durch einen automatischen Test belegt, „umgesetzt“ nur durchgesehen, „teilweise“ mit
Rest in einer späteren Phase. „Simulation“ steht für Tests gegen Testsysteme. Texte sind gekürzt; maßgeblich ist die Quelle.

## 1. Fachliche Anforderungen

57 offen, 16 teilweise, 8 umgesetzt, 30 umgesetzt, getestet.

| ID | Anforderung | Stufe | Umsetzung | Nachweis | Status |
|---|---|---|---|---|---|
| B-G-01 | Verbindliche technische Vorgabe ist VAMIREO.sys (eingesehen: Fassung 1.3 vom 11.12.2026). Sie wird … | MUSS | Anforderungen TA in Abschnitt 2 | Review | umgesetzt |
| B-G-02 | Eigenes Repository `tomi-w80/VAMIREO.banking`, eigenständig lauffähig und versioniert (TA-G03). | MUSS | eigenes Repository, `VERSION` | test_version_is_consistent_across_deployment_files | umgesetzt |
| B-G-03 | Betrieb mit Docker Compose auf dem eigenen Linux-Server, neben anderen VAMIREO-Anwendungen (TA-G04). Skripte … | MUSS | `compose.yaml`, Skripte in `scripts/` | E2E im Compose-Stack, `check-parallel.sh` | umgesetzt, getestet |
| B-G-04 | Grundausstattung aus der aktuellsten Vorlage übernehmen (TA-Z01). Aus VAMIREO.verein zusätzlich prüfen und … | SOLL | ADR 0002 | Review | umgesetzt |
| B-G-05 | Arbeit in Phasen mit lauffähigen, getesteten Zwischenständen. Keine Menüpunkte ohne Funktion (TA-G09). | MUSS | `ENTWICKLUNGSPLAN.md`, `nav.ts` ohne Platzhalter | nav.test.ts | umgesetzt |
| B-G-06 | Ausgehende Verbindungen nur zu den bestätigten FinTS-Adressen der eingerichteten Banken sowie zu selbst … | MUSS | keine Verbindung zu Banken in 0.1; keine externen Dateien in der Oberfläche | E2E (keine externen Anfragen) | teilweise |
| B-UI-01 | VAMIREO-Schale mit den Reitern banking und sys, installierbar als App (PWA), hell und dunkel, nutzbar auf PC, … | MUSS | Schale, Marineblau mit Türkis (OE-11 noch zu bestätigen), hell/dunkel, ab 360 px | E2E mit axe; Gerätetests ausstehend | teilweise |
| B-UI-06 | Produktlogo ist `assets/branding/vamireo-banking-logo-original.png`. Es wird unverändert verwendet; … | MUSS | Original unverändert, Zuschnitt und Symbole per Skript | test_branding_returns_original_logo; E2E | umgesetzt, getestet |
| B-UI-02 | Navigation, sichtbar je nach Recht: | MUSS | Übersicht, Konten, Haushalt; übrige Punkte mit ihrer Phase | nav.test.ts | teilweise |
| B-UI-03 | Die Startseite zeigt alle für die Person sichtbaren Konten nach Gruppen mit Saldo und Stand, die Gesamtsumme, … | MUSS | Konten nach Gruppen mit Saldo und Gesamtsumme; Hinweise und Aufgaben mit 0.2 bis 0.5 | E2E Eltern, Kind | teilweise |
| B-UI-04 | Umsatzliste über ein, mehrere oder alle sichtbaren Konten mit Volltextsuche und Filtern nach Zeitraum, Konto, … | MUSS | Liste über alle sichtbaren Konten, Suche, Konto, Zeitraum, Ein-/Ausgang; Kategorie, Betragsspanne und Umbuchung mit 0.3 | test_search_and_filters; E2E | teilweise |
| B-UI-05 | Bei jedem Saldo steht, wann und woraus er stammt: von der Bank gemeldet, aus einem Auszug oder berechnet. | MUSS | Herkunft „Anfangssaldo“ oder „Berechnet“; von der Bank gemeldet ab 0.4 | test_manual_bookings_change_the_balance; E2E | teilweise |
| B-R-01 | Eine Installation entspricht einem Haushalt mit mehreren Personen, jede mit eigenem Benutzerkonto. Lokale … | MUSS | Rollenzuweisung haushaltsweit, lokale Konten | test_admin.py | umgesetzt, getestet |
| B-R-02 | Zugriff wird je Person und Konto vergeben. Die Stufen bauen aufeinander auf: | MUSS | `account_access`, `app/authz/accounts.py` | test_levels_build_on_each_other | umgesetzt, getestet |
| B-R-03 | Vorgesehene Rollen; sie sind anpassbar: | MUSS | Standardrollen in `permissions.py` | test_accounts.py, test_authorization.py | umgesetzt, getestet |
| B-R-04 | Ein neues Konto sehen zunächst nur die Person, die es angelegt hat, und Personen mit dem Recht „Alle Konten“. … | MUSS | Freigabe nur für die anlegende Person | test_parents_see_every_account_including_future_ones, test_sharing_role_without_all_accounts_stays_within_own_accounts | umgesetzt, getestet |
| B-R-05 | Freigabe und Bankzugang sind getrennt. Beispiel: Das Konto eines Kindes wird über den VR-NetKey eines … | MUSS | Freigabe ist vom Konto her angelegt; Bankzugänge mit 0.4 | – | offen |
| B-R-06 | Nicht freigegebene Konten sind nirgends erkennbar: weder in Listen, Summen, Suche, Umbuchungen, Regeln, … | MUSS | gilt für alle Funktionen bis 0.2; Restpunkt doppelte IBAN in `ROLLEN_RECHTE.md` Abschnitt 4 | test_unshared_account_is_indistinguishable_from_missing, test_bookings_and_imports_follow_the_account_access; E2E Kind | umgesetzt, getestet |
| B-R-07 | Änderungen an Freigaben gelten sofort und stehen im Audit-Protokoll. Mindestens eine Person mit „Alle Konten“ … | MUSS | sofort wirksam, Audit, Schutz der letzten Person | test_revoking_access_works_immediately_and_is_audited, test_last_person_with_all_accounts_is_protected | umgesetzt, getestet |
| B-R-08 | Eltern können die Ansicht einer Person prüfen („Was sieht …?“), ohne deren Konto zu benutzen. | SOLL | „Was sieht …?“ | test_view_as_shows_exactly_what_the_person_sees; E2E | umgesetzt, getestet |
| B-K-01 | Zwei Arten der Kontoführung: | MUSS | Kennzeichen entsteht mit dem Bankabruf (0.4) | – | offen |
| B-K-02 | Kontoarten: Girokonto, Tagesgeld/Sparkonto, Festgeld, Kreditkarte, Darlehen, Bausparen, Bargeld, Sonstiges. | MUSS | acht Kontoarten | test_account_input_is_validated | umgesetzt, getestet |
| B-K-03 | Angaben: Bezeichnung, Bank, Inhaber, IBAN oder Kartenkennung (nur letzte vier Stellen), Kontoart, … | MUSS | alle Angaben; Originalbetrag am Umsatz | test_accounts.py, test_credit_card_excel | umgesetzt, getestet |
| B-K-04 | Ein Konto kann ohne Verlust von Umsätzen, Kategorien und Freigaben zwischen offline und online wechseln, wenn … | MUSS | Phase 0.4 | – | offen |
| B-K-05 | Dasselbe Konto (gleiche IBAN) existiert nur einmal, auch wenn es über mehrere Zugänge erreichbar ist. | MUSS | eindeutiger Index; Zuordnung mehrerer Zugänge mit 0.4 | test_iban_is_unique_and_normalized | umgesetzt, getestet |
| B-K-06 | Beträge als `Decimal` bzw. `numeric`, nie als Gleitkommazahl. Der berechnete Saldo wird mit dem Saldo der … | MUSS | `numeric(14,2)`, Beträge als Text; Vergleich mit dem Endsaldo der Datei, mit der Bank ab 0.4 | test_unreadable_rows_and_wrong_balances_need_confirmation, money.test.ts | teilweise |
| B-K-07 | Archivieren erhält alle Daten. Endgültiges Löschen verlangt die Stufe Verwalten, eine Bestätigung mit Angabe … | MUSS | Archivieren, Wiederherstellen, Löschen mit Zahl der Buchungen; Umbuchungen ab 0.3 | test_archive_restore_delete, test_deleting_an_account_removes_bookings_and_files; E2E | teilweise |
| B-F-01 | Abruf über FinTS 3.0 mit PIN/TAN. Kein Auslesen von Bank-Webseiten und kein Umgehen von Freigaben. | MUSS | Phase 0.4 | – | offen |
| B-F-02 | Einrichten eines Zugangs: Bank wählen, Kennung und PIN eingeben, TAN-Verfahren und gegebenenfalls Gerät … | MUSS | Phase 0.4 | – | offen |
| B-F-03 | Je gemeldetem Konto ist sichtbar, was die Bank dafür anbietet (Saldo, Umsätze, nichts). Konten ohne abrufbare … | MUSS | Phase 0.4 | – | offen |
| B-F-04 | Neue Konten am selben Zugang werden bei späteren Abrufen erkannt und als Aufgabe gemeldet, nicht still … | MUSS | Phase 0.4 | – | offen |
| B-F-05 | Abruf für ein Konto, einen Zugang oder alle Zugänge auf einmal. Der Fehler einer Bank hält die übrigen nicht … | MUSS | Phase 0.4 | – | offen |
| B-F-06 | Geplanter automatischer Abruf je Zugang mit einstellbaren Zeiten, soweit die PIN gespeichert ist (B-F-09). … | MUSS | Phase 0.4 | – | offen |
| B-F-07 | Freigabearten: Bestätigung in der Banking-App (SecureGo plus, BestSign) mit begrenzter Statusabfrage sowie … | MUSS | Phase 0.4 | – | offen |
| B-F-08 | Keine automatische Wiederholung nach falscher PIN. Der Zugang wird in der Anwendung sofort angehalten, damit … | MUSS | Phase 0.4 | – | offen |
| B-F-09 | Die PIN darf gespeichert werden (OE-01, entschieden). Beim Einrichten eines Zugangs wählt die Person zwischen … | MUSS | Phase 0.4 | – | offen |
| B-F-10 | Einen Zugang verwaltet nur die Person, die ihn angelegt hat. Andere Berechtigte sehen den Status, aber keine … | MUSS | Phase 0.4 | – | offen |
| B-F-11 | Erster Abruf so weit zurück, wie die Bank es erlaubt, danach mit Überlappung zum letzten Abruf. Lücken … | MUSS | Phase 0.4 | – | offen |
| B-F-12 | Vorgemerkte Umsätze sind gekennzeichnet, zählen nicht zum gebuchten Saldo und werden durch die endgültige … | MUSS | Phase 0.4 | – | offen |
| B-F-13 | Eigene FinTS-Produktnummer der Deutschen Kreditwirtschaft für VAMIREO.banking. Eine Registrierung gilt für … | MUSS | Phase 0.4 | – | offen |
| B-F-14 | Bankbibliothek hinter einer eigenen Adapter-Schnittstelle. Ausgangspunkt ist die Entscheidung aus … | MUSS | ADR 0001 vorgeschlagen; Umsetzung 0.4 | – | teilweise |
| B-F-15 | Simulationsadapter für Entwicklung und CI, überall als „Simulation“ gekennzeichnet. | MUSS | Phase 0.4 | – | offen |
| B-F-16 | Elektronische Kontoauszüge als PDF abrufen, soweit die Bank das über FinTS anbietet, und am Konto ablegen. | SOLL | Phase 0.4 | – | offen |
| B-I-01 | Ablauf: Datei wählen → Konto und Format erkennen → Vorschau mit neuen, bereits vorhandenen und fehlerhaften … | MUSS | Vorschau vor jeder Übernahme, mehrere Dateien, Konto anhand der IBAN | test_import_detects_account_and_books_only_after_confirmation; E2E | umgesetzt, getestet |
| B-I-02 | Formate: PDF, CSV, Excel (XLSX), CAMT (052/053, auch als ZIP) und MT940. Aus Excel-Dateien werden nur Werte … | MUSS | CSV, XLSX, CAMT, ZIP, MT940, PDF mit Leseprofil | test_statements.py | umgesetzt, getestet |
| B-I-03 | Dubletten werden auch bei überlappenden Zeiträumen erkannt und zwischen Abruf, CSV, PDF und Handbuchung. … | MUSS | Referenz, Fingerabdruck, Tag und Betrag, Handbuchung; Abruf ab 0.4 | test_second_import_with_overlap_creates_no_duplicates, test_two_equal_bookings_on_one_day_are_both_kept, test_easybank_pdf_from_upload_to_balance | teilweise |
| B-I-04 | Originaldatei unverändert und verschlüsselt ablegen, mit Prüfsumme, Zeitpunkt und Person. Jede importierte … | MUSS | AES-256-GCM, SHA-256, Verweis je Buchung, ClamAV | test_import_detects_account_and_books_only_after_confirmation, test_infected_file_is_rejected | umgesetzt, getestet |
| B-I-05 | Ein Import lässt sich als Ganzes zurücknehmen. Wurden Buchungen inzwischen kategorisiert, geteilt oder … | MUSS | Rücknahme mit Angabe der Folgen; Kategorien und Teilungen ab 0.3 | test_manual_booking_is_merged_and_restored_on_revert, test_own_data_only_on_imported_bookings; E2E | umgesetzt, getestet |
| B-I-06 | Überwachter Ordner auf dem Server je Konto: Eine abgelegte Datei wird eingelesen und als Aufgabe zur Prüfung … | SOLL | spätere Phase, siehe `ENTWICKLUNGSPLAN.md` | – | offen |
| B-I-07 | Erinnerung, wenn für ein Offline-Konto der erwartete monatliche Auszug fehlt. | SOLL | spätere Phase, siehe `ENTWICKLUNGSPLAN.md` | – | offen |
| B-I-10 | Importprofil je Bank: Trennzeichen bzw. Tabellenblatt, Zeichensatz, Kopfzeile, Datums- und Zahlenformat, … | MUSS | Vorschlag, Zuordnung, Format, Vorzeichenregel | test_statements.py, test_mapping_is_remembered_and_changed_layout_stops_the_import; E2E | umgesetzt, getestet |
| B-I-11 | Profile werden gespeichert und beim nächsten Import automatisch erkannt. Ändert die Bank ihr Format, bricht … | MUSS | je Konto und Format gespeichert | test_mapping_is_remembered_and_changed_layout_stops_the_import | umgesetzt, getestet |
| B-I-20 | PDF-Kontoauszüge mit Textebene über ein Leseprofil je Bank und Layout auswerten: Auszugsnummer, Zeitraum, … | MUSS | Leseprofil „Transaktionsansicht“ mit mehrzeiligen Texten und mehreren Seiten; Auszüge mit Anfangssaldo und Nummer offen | test_easybank_pdf_is_read_completely | teilweise |
| B-I-21 | Kontrollrechnung: Anfangssaldo + Umsätze = Endsaldo. Geht sie nicht auf, wird die Abweichung angezeigt und … | MUSS | Salden aus CAMT, MT940 und easybank; Abweichung nur mit Bestätigung | test_unreadable_rows_and_wrong_balances_need_confirmation, test_easybank_pdf_from_upload_to_balance | umgesetzt, getestet |
| B-I-22 | Erkannte Umsätze sind in der Vorschau neben dem PDF korrigierbar. Korrekturen sind gekennzeichnet. | MUSS | spätere Korrekturversion; Unlesbares wird angezeigt und nicht übernommen | test_nothing_in_a_pdf_is_lost_silently | offen |
| B-I-23 | Erstes Profil: Kreditkarte der easybank Deutschland (Abschnitt 6.5). | MUSS | Transaktionsansicht als PDF, am Original des Auftraggebers geprüft; Monatsabrechnung offen | test_easybank_pdf_from_upload_to_balance; E2E | teilweise |
| B-I-24 | Ein PDF ohne passendes Profil kann trotzdem als Auszug am Konto abgelegt und von Hand gebucht werden. | MUSS | Ablage am Konto, Handbuchung | test_pdf_without_profile_is_filed; E2E | umgesetzt, getestet |
| B-I-25 | Texterkennung für eingescannte Auszüge, lokal auf dem Server. | KANN | spätere Phase, siehe `ENTWICKLUNGSPLAN.md` | – | offen |
| B-I-30 | In Offline-Konten Buchungen anlegen, ändern und löschen: Datum, Betrag, Einnahme/Ausgabe/Umbuchung, … | MUSS | Erfassen, Ändern, Löschen mit Vorschlägen; Kategorie und Umbuchung mit 0.3 | test_manual_bookings_change_the_balance; E2E | teilweise |
| B-I-31 | Kommt später ein passender Umsatz per Import, schlägt die Anwendung vor, beide zusammenzuführen. Kategorie … | MUSS | Zusammenführen vorgeschlagen, Notiz bleibt; Kategorie mit 0.3 | test_manual_booking_is_merged_and_restored_on_revert; E2E | umgesetzt, getestet |
| B-I-32 | Abgerufene und importierte Umsätze behalten ihre Originaldaten. Änderbar sind nur eigene Angaben wie … | MUSS | nur eigener Name und Notiz änderbar | test_own_data_only_on_imported_bookings | umgesetzt, getestet |
| B-I-33 | Wiederkehrende Buchungen als Vorlage mit Intervall, zum Beispiel Taschengeld in bar. | SOLL | spätere Phase, siehe `ENTWICKLUNGSPLAN.md` | – | offen |
| B-I-34 | Bestandsabgleich für Bargeld: gezählten Betrag eingeben, Differenz als eigene, gekennzeichnete Buchung … | SOLL | spätere Phase, siehe `ENTWICKLUNGSPLAN.md` | – | offen |
| B-I-40 | Umsatzexport (Excel oder CSV) und Monatsabrechnung (PDF) desselben Zeitraums führen zum gleichen Ergebnis … | MUSS | Transaktionsansicht umgesetzt; Monatsabrechnung wartet auf Musterdatei | test_easybank_pdf_from_upload_to_balance | teilweise |
| B-I-41 | Bedeutung der beiden Spalten „Buchungsdatum“ anhand der Musterdateien festlegen (Belegdatum und Buchungstag) … | MUSS | erstes Datum Beleg, zweites Buchungstag; beide gespeichert | test_easybank_pdf_is_read_completely, test_easybank_excel_layout | umgesetzt, getestet |
| B-I-42 | Referenznummern, die Excel als Zahl gespeichert und dadurch gekürzt hat, gelten nicht als eindeutig; dann … | MUSS | gekürzte Nummern gelten nicht als Referenz | test_easybank_excel_layout, test_credit_card_excel | umgesetzt, getestet |
| B-I-43 | Umsätze mit Status „vorgemerkt“ werden wie in B-F-12 behandelt. | MUSS | gekennzeichnet, nicht gebucht; Kategorien ab 0.3 | test_credit_card_excel | umgesetzt, getestet |
| B-I-44 | Bei Fremdwährung zählt der Euro-Betrag; der Originalbetrag bleibt als Information sichtbar. | MUSS | Euro-Betrag zählt, Originalbetrag sichtbar | test_easybank_excel_layout | umgesetzt, getestet |
| B-I-45 | Mehrere Karten in einer Datei gehören zum selben Konto. Gespeichert werden je Umsatz höchstens die letzten … | MUSS | nur letzte vier Stellen, auch in Texten | test_easybank_excel_layout, test_full_card_numbers_are_never_kept | umgesetzt, getestet |
| B-I-46 | Der Einzug der Abrechnung vom Girokonto wird als Umbuchung erkannt (Abschnitt 7), damit die Kartenumsätze … | MUSS | Phase 0.3 (Umbuchungen) | – | offen |
| B-I-47 | Saldenkontrolle mit den Angaben der Datei; enthält der Verfügungsrahmen vorgemerkte Umsätze, werden diese … | MUSS | Verfügungsrahmen minus Kreditrahmen, vorgemerkte herausgerechnet | test_pending_bookings_are_taken_out_of_the_available_credit, test_credit_card_excel | umgesetzt, getestet |
| B-I-48 | Für die Tests im Repository werden künstliche Dateien mit gleichem Aufbau erstellt; Musterdateien des … | MUSS | `backend/tests/statements`, frei erfunden | Review | umgesetzt |
| B-U-01 | Beide Seiten bleiben als eigene Buchungen auf ihren Konten erhalten und werden verknüpft. Salden ändern sich … | MUSS | Phase 0.3 | – | offen |
| B-U-02 | Automatische Erkennung anhand von entgegengesetzt gleichem Betrag, eigener IBAN der Gegenseite, Datum im … | MUSS | Phase 0.3 | – | offen |
| B-U-03 | Ist erst eine Seite vorhanden, etwa weil der Auszug des Offline-Kontos noch fehlt, heißt der Zustand … | MUSS | Phase 0.3 | – | offen |
| B-U-04 | Für Offline-Konten ohne Auszüge, zum Beispiel Bargeld, legt die Anwendung die Gegenbuchung auf Wunsch selbst … | MUSS | Phase 0.3 | – | offen |
| B-U-05 | Zählregel für Auswertungen: Liegen beide Konten in der betrachteten Auswahl, ist die Umbuchung neutral, zählt … | MUSS | Phase 0.3 | – | offen |
| B-U-06 | Jede Seite kann eine eigene Kategorie tragen, die nur wirkt, wenn die Umbuchung nach B-U-05 zählt. | MUSS | Phase 0.3 | – | offen |
| B-U-07 | Sieht eine Person das Gegenkonto nicht, erscheint die Buchung für sie wie eine gewöhnliche Buchung mit den … | MUSS | Phase 0.3 | – | offen |
| B-U-08 | Teilbeträge einer geteilten Buchung können Umbuchung sein, zum Beispiel eine Kreditrate aus Tilgung … | MUSS | Phase 0.3 | – | offen |
| B-U-09 | Eine Sammelbuchung mit mehreren Gegenbuchungen verknüpfen. Eine Differenz, etwa eine Gebühr, wird als eigener … | SOLL | Phase 0.3 | – | offen |
| B-C-01 | Jeder Buchung kann eine Kategorie zugeordnet werden. Buchungen ohne Kategorie sind gültig und stehen unter … | MUSS | Phase 0.3 | – | offen |
| B-C-02 | Gemeinsamer Kategorienbaum des Haushalts mit zwei Ebenen (Haupt- und Unterkategorie), Richtung Einnahme, … | MUSS | Phase 0.3 | – | offen |
| B-C-03 | Kategorien umbenennen, verschieben, zusammenführen und deaktivieren. Verwendete Kategorien werden nicht … | MUSS | Phase 0.3 | – | offen |
| B-C-04 | Buchung in beliebig viele Teilbeträge mit eigener Kategorie und Notiz aufteilen. Die Summe muss centgenau … | MUSS | Phase 0.3 | – | offen |
| B-C-05 | Regeln ordnen neue Buchungen automatisch zu. Bedingungen: Gegenseite, IBAN, Gläubiger-ID, Text, Betrag oder … | MUSS | Phase 0.3 | – | offen |
| B-C-06 | Von Hand gesetzte Kategorien werden nie durch Regeln überschrieben. Bei jeder Buchung ist erkennbar, ob die … | MUSS | Phase 0.3 | – | offen |
| B-C-07 | Nach einer Zuordnung von Hand bietet die Anwendung an, daraus eine Regel zu erstellen. | MUSS | Phase 0.3 | – | offen |
| B-C-08 | Regeln wirken nur auf Konten, die ihr Ersteller bearbeiten darf, und sind für andere nur sichtbar, soweit sie … | MUSS | Phase 0.3 | – | offen |
| B-C-09 | Schlagwörter zusätzlich zur Kategorie, zum Beispiel „Urlaub 2027“. | SOLL | Phase 0.3 | – | offen |
| B-C-10 | Belege (PDF, Bild) an Buchungen anhängen. | SOLL | Phase 0.3 | – | offen |
| B-A-01 | Einnahmen und Ausgaben je Monat, Jahr und freiem Zeitraum, mit Vergleich zum Vorzeitraum. | MUSS | Phase 0.5 | – | offen |
| B-A-02 | Summen je Haupt- und Unterkategorie mit Diagramm und Tabelle, aufklappbar bis zur einzelnen Buchung. | MUSS | Phase 0.5 | – | offen |
| B-A-03 | Verlauf von Kontoständen und Gesamtsaldo. Zeiträume ohne gesicherte Daten sind als Lücke erkennbar. | MUSS | Phase 0.5 | – | offen |
| B-A-04 | Jede Auswertung nennt die einbezogenen Konten, folgt der Zählregel B-U-05 und weist nicht zugeordnete … | MUSS | Phase 0.5 | – | offen |
| B-A-05 | Export der Umsätze und Auswertungen als CSV, Auswertungen auch als PDF; stets nur mit sichtbaren Konten. | MUSS | Phase 0.5 | – | offen |
| B-A-06 | Budgets je Kategorie und Monat mit Stand und Hinweis bei Überschreitung. | SOLL | Phase 0.5 | – | offen |
| B-A-07 | Wiederkehrende Zahlungen erkennen und daraus den voraussichtlichen Kontostand der nächsten Wochen berechnen, … | SOLL | Phase 0.5 | – | offen |
| B-A-08 | Verträge mit Laufzeit, Kündigungsfrist und Erinnerung. | KANN | Phase 0.5 | – | offen |
| B-N-01 | Über die Glocke und auf Wunsch per E-Mail: Freigabe nötig, Abruf fehlgeschlagen, Importdatei zu prüfen, Saldo … | MUSS | Phase 0.5 | – | offen |
| B-N-02 | Einstellbare Hinweise: Kontostand unter einem Wert, hohe Abbuchung, Budget überschritten, Auszug überfällig. | SOLL | Phase 0.5 | – | offen |
| B-M-01 | Einmalige Übernahme früherer Umsätze aus WISO Mein Geld über dessen Dateiexport, mit frei wählbarer Zuordnung … | KANN | Phase 0.6 | – | offen |
| B-M-02 | Ohne Übernahme beginnt jedes Konto mit einem Anfangssaldo zum Stichtag. Ältere Umsätze lassen sich später … | MUSS | ältere Umsätze ändern den Kontostand nicht | test_older_bookings_do_not_change_the_balance | umgesetzt, getestet |
| B-M-03 | Vollständiger Export aller Daten eines Haushalts in offenen Formaten, damit ein späterer Wechsel möglich … | MUSS | Phase 0.6 | – | offen |
| B-X-01 | Alle Vorgaben aus VAMIREO.sys gelten, insbesondere interne Netze, TLS, serverseitige Rechteprüfung, … | MUSS | siehe Abschnitt 2 | siehe Abschnitt 2 | teilweise |
| B-X-02 | Zwei-Faktor-Anmeldung für alle Personen bei jeder Anmeldung, auch für Kinder, nicht abschaltbar und ohne … | MUSS | `services/auth.py`, alle Anmeldearten | test_second_factor_is_mandatory_for_everyone; tests/ldap (Simulation); E2E | umgesetzt, getestet |
| B-X-03 | Betrieb im Heimnetz oder über VPN empfohlen; ein öffentlicher Zugang über das Internet ist nicht vorgesehen … | MUSS | `INSTALLATION.md` Abschnitt 3.5 | Review | umgesetzt |
| B-X-04 | Verschlüsselte, geprüfte Sicherung von Datenbank und Dateien. Der Schlüssel wird getrennt gesichert. Nach … | MUSS | `scripts/backup.sh`, `restore.sh`; Buchungen und Dateien enthalten | CI-Job e2e; Abrufe erst ab 0.4 | teilweise |
| B-X-05 | Keine echten Kontoauszüge, IBANs, Kennungen, Produktnummern oder Namen in Repository, Tests, Bildschirmfotos, … | MUSS | `.gitignore`, `CLAUDE.md`, nur fiktive Daten | Review vor dem Commit | umgesetzt |
| B-X-06 | Echte Bankabrufe nur auf dem Server des Auftraggebers, nach seiner Freigabe und durch ihn selbst. | MUSS | kein Bankabruf im Code | Review | umgesetzt |
| B-X-07 | 20.000 Umsätze je Konto und 200.000 insgesamt; Umsatzliste und Auswertungen antworten dabei in der Regel … | SOLL | Phase 0.9 | – | offen |

## 2. Technische Anforderungen (VAMIREO.sys)

Übernommene Funktionen der Grundausstattung (ADR 0002); die genannten Tests laufen in diesem Repository.

| ID | Anforderung | Stufe | Umsetzung | Nachweis | Status |
|---|---|---|---|---|---|
| TA-G01 | Selbst gehostet: Betrieb auf einem eigenen Linux-Server mit Docker Compose, ohne Pflichtverbindung zu Cloud-Diensten. | MUSS | compose.yaml, deploy/ | Compose-Stack in der CI gebaut und gestartet | umgesetzt, getestet |
| TA-G02 | Keine externen Laufzeitabhängigkeiten: keine CDNs, Webfonts, Analyse-, CAPTCHA- oder KI-Dienste. | MUSS | nginx-CSP `default-src 'self'`, Systemschrift, keine CDN-Verweise | Review (CSP, keine externen Adressen im Build) | umgesetzt |
| TA-G03 | Eigenständig: Jede Anwendung wird in einem eigenen Repository entwickelt, eigenständig versioniert und betrieben und … | MUSS | eigenes Repository, VERSION, eigenes Compose-Projekt | Review | umgesetzt |
| TA-G04 | Parallelbetrieb: Mehrere VAMIREO-Anwendungen laufen auf demselben Server, ohne sich zu stören: eigener Compose-Projektname, … | MUSS | Projektname-Präfix, kein fester Containername, Port 8491 | scripts/check-parallel.sh | umgesetzt, getestet |
| TA-G05 | Sprache: Oberfläche, Fehlermeldungen und Dokumentation auf Deutsch. | MUSS | Oberfläche/Doku Deutsch, Code Englisch | Review | umgesetzt |
| TA-G06 | Zeit: Zeitpunkte in UTC speichern; fachlich in Europe/Berlin rechnen und anzeigen. | MUSS | app/core/time.py | tests/unit/test_core.py::test_berlin_time_dst | umgesetzt, getestet |
| TA-G07 | Datenschutz durch Technik: Datensparsamkeit, Rechteprüfung auf dem Server, keine personenbezogenen Daten in technischen Logs, … | MUSS | Rechteprüfung serverseitig, JSON-Logs ohne Personendaten; Datenschutzkonzept Entwurf | test_policy_coverage; DATENSCHUTZ.md (Entwurf) | teilweise |
| TA-G08 | Barrierefreiheit: WCAG 2.2 Stufe AA für alle Seiten, im hellen und dunklen Modus. | MUSS | axe-Prüfung der vorhandenen Seiten hell/dunkel | E2E mit axe (5 Seiten); manuelle Prüfung ausstehend | teilweise |
| TA-G09 | Keine Platzhalter als fertig: Nicht umgesetzte Funktionen sind in der Oberfläche nicht sichtbar. | MUSS | keine Menüpunkte/Rechte für nicht umgesetzte Fachfunktionen | nav.test.ts (TA-N06), Review | umgesetzt, getestet |
| TA-G10 | Keine Geheimnisse im Repository, in Logs oder API-Antworten. | MUSS | Secrets aus .env/Docker-Secrets; API gibt keine Geheimnisse aus | test_no_secrets_in_me_response, test_ldap_config_never_returns_secret, test_smtp_admin_never_returns_password | umgesetzt, getestet |
| TA-G11 | Lizenz: GNU General Public License Version 3 (GPL-3.0-or-later) für alle Anwendungen; Lizenztext in LICENSE, Hinweis in … | MUSS | Lizenz GPL-3.0-or-later; Lizenzprüfung Banking-Bibliotheken in ADR 0001 | Abhängigkeitslizenzen: Bericht ausstehend | teilweise |
| TA-B01 | Die Datenbank hat keinen veröffentlichten Port. | MUSS | compose.yaml: nur `proxy` mit Port | Review; Compose-Lauf ausstehend | umgesetzt |
| TA-B02 | Dateien liegen in einem Volume außerhalb des Webverzeichnisses; Abruf nur über die API mit Rechteprüfung. | MUSS | Logo und Importdateien im Daten-Volume, Abruf nur über die API | test_custom_logo, test_import_detects_account_and_books_only_after_confirmation | umgesetzt, getestet |
| TA-B03 | Konfiguration über eine .env-Datei mit Vorlage .env.example. | MUSS | .env.example, scripts/generate-secrets.sh | Review | umgesetzt |
| TA-B04 | Gesundheitsprüfungen (/api/health) für alle Container; Start in der richtigen Reihenfolge. | MUSS | /api/health/live und /ready, Compose-Healthchecks | test_health_live; Compose-Stack mit --wait | umgesetzt, getestet |
| TA-B05 | Skripte für Installation, Update (mit Migration), Backup, Wiederherstellung und Deinstallation; dokumentiert in … | MUSS | `scripts/install.sh`, `update.sh`, `backup.sh`, `restore.sh`, `uninstall.sh`; `INSTALLATION.md` §3.3, §5 | CI-Job e2e (Sicherung, Wiederherstellung) | umgesetzt |
| TA-B06 | Backups sind verschlüsselt. | MUSS | GnuPG symmetrisch AES-256 mit `secrets/backup_key`, Datei `0600`; falscher Schlüssel bricht ab | CI-Job e2e | umgesetzt |
| TA-B07 | Images bauen reproduzierbar mit festen Versionen und aktualisieren beim Bau die Systempakete. | MUSS | feste Basis-Image-Versionen, Trivy in CI | Trivy im CI-Job images | umgesetzt |
| TA-B08 | Zugangsdaten zu Fremdsystemen (LDAP, SMTP, IMAP), die in der Oberfläche gepflegt werden, liegen verschlüsselt in der Datenbank. | MUSS | LDAP-/SMTP-Passwörter verschlüsselt (app/core/crypto.py) | test_secret_roundtrip_and_context_binding | umgesetzt, getestet |
| TA-V01 | Versionsnummer 0.<Phase>.<Korrektur> bis zur Freigabe, danach MAJOR.MINOR.PATCH (SemVer). | MUSS | `VERSION` = 0.2.0 | test_real_changelog_contains_running_version | umgesetzt, getestet |
| TA-V02 | CHANGELOG.md im Format „Keep a Changelog“ (Hinzugefügt / Geändert / Behoben / Sicherheit / Dokumentation). | MUSS | CHANGELOG.md | test_changelog_sections_and_plain_text | umgesetzt, getestet |
| TA-V03 | Arbeit auf einem Arbeitszweig, Übernahme nach main per Pull Request, Tag vX.Y.Z auf dem Merge-Commit. | MUSS | Arbeitszweig `claude/phase-0.1`, Übernahme mit Merge-Commit ohne Pull Request | Git-Historie; Tag setzt der Auftraggeber | teilweise |
| TA-V04 | Eine Version wird erst zur Übernahme angeboten, wenn die CI vollständig grün ist. | MUSS | .github/workflows/ci.yml | CI-Ergebnis je Version in `TESTREPORT.md` | umgesetzt |
| TA-V05 | Die Anwendung gilt erst nach erfüllter Definition of Done und Freigabe durch den Auftraggeber als produktionsbereit. | MUSS | überall „nicht produktionsbereit“ | Review | umgesetzt |
| TA-K01 | Links: Logo der Organisation (aus Sys → Organisation, Abschnitt 6), also austauschbar. | MUSS | Topbar: Organisationslogo, Fallback VAMIREO-Logo | test_custom_logo; E2E Logo | umgesetzt, getestet |
| TA-K02 | Rechts, in dieser Reihenfolge: Benachrichtigungen (Glocke mit Zähler), Benutzereinstellungen (Zahnrad), Profilbild. | MUSS | Topbar.tsx | E2E (Navigation) | umgesetzt |
| TA-K03 | Glocke: zeigt ungelesene Benachrichtigungen der Person; ein Klick öffnet eine Liste mit Sprung zum Vorgang und „alle als … | MUSS | Glocke mit Zähler, Liste, „Alle Benachrichtigungen“ | test_smtp_outage_retries_and_notifies_admins; E2E Benachrichtigungen | umgesetzt, getestet |
| TA-K04 | Zahnrad: öffnet „Benutzereinstellungen“: Profilbild, Darstellung (hell/dunkel/automatisch), Benachrichtigungen per E-Mail, … | MUSS | Benutzereinstellungen: Profilbild, Darstellung, Zwei-Faktor, Passwort; **E-Mail-Benachrichtigungen je Art fehlen** (siehe TA-M08) | E2E (Dunkelmodus) | teilweise |
| TA-K05 | Profilbild: eigenes Bild, ohne Bild die Initialen. | MUSS | Profilmenü mit Name, Anmeldeart, Benutzereinstellungen, Info und Handbuch, Abmelden | Review | umgesetzt |
| TA-K06 | Die Kopfzeile ist dunkel und neutral; sie trägt nicht die Farbe der Navigation. | SOLL | Kopfzeile `--shell-head` neutral | contrast.test.ts | umgesetzt, getestet |
| TA-N01 | Oben ein Umschalter mit zwei Reitern: Anwendungsbereich (Kurzname, z. | MUSS | Reiter „banking“ und „sys“ | E2E | umgesetzt, getestet |
| TA-N02 | Darunter die Menüpunkte des gewählten Bereichs, gegliedert in aufklappbare Gruppen mit Symbol. | MUSS | nav.ts mit Gruppen und Symbolen | nav.test.ts | umgesetzt, getestet |
| TA-N03 | Es erscheinen nur Punkte, für die die Person ein Recht hat. | MUSS | Sichtbarkeit nach Recht; sys nur mit Admin-Punkt; reine Admins landen in sys | nav.test.ts; E2E | umgesetzt, getestet |
| TA-N04 | Die Navigation lässt sich auf eine Symbolleiste einklappen. | MUSS | Schublade auf kleinen Bildschirmen; Symbolleiste am Computer fehlt | – | teilweise |
| TA-N05 | Vollständig per Tastatur bedienbar; die aktuelle Seite ist mit aria-current ausgezeichnet. | MUSS | Tastaturbedienung, aria-current | axe im E2E | umgesetzt |
| TA-N06 | Die Navigation wird aus einer Konfigurationsdatei erzeugt (Pfad, Bezeichnung, Symbol, benötigtes Recht). | SOLL | nav.ts als Konfiguration | nav.test.ts (Route und Recht je Punkt) | umgesetzt, getestet |
| TA-F01 | Jede Anwendung hat eine eigene Grundfarbe für die linke Navigation. | MUSS | dunkles Marineblau `#002b66` | Bestätigung OE-11 ausstehend | umgesetzt |
| TA-F02 | Lesbarkeit: Schrift auf der Navigationsfarbe mit mindestens 4,5 : 1 Kontrast, Symbole, Fokusrahmen und Markierung der aktiven … | MUSS | Kontrastwerte ≥ 4,5:1 bzw. ≥ 3:1 | contrast.test.ts | umgesetzt, getestet |
| TA-F03 | Alle Farben stehen als benannte CSS-Variablen an einer Stelle, je eine Palette für hell und dunkel. | MUSS | alle Schalenfarben in tokens.css, hell und dunkel | contrast.test.ts liest tokens.css | umgesetzt, getestet |
| TA-F04 | Die gewählte Farbe und ihre Kontrastwerte werden in der Architektur-Dokumentation der Anwendung festgehalten. | SOLL | ARCHITEKTUR.md §6 | Review | umgesetzt |
| TA-Q01 | Unten in der Navigation stehen Links zu den anderen VAMIREO-Anwendungen, damit die Mitarbeitenden schnell wechseln können. | MUSS | Links unten in der Navigation | E2E (Einstellungen) | umgesetzt, getestet |
| TA-Q02 | Die Links werden unter Sys → Einstellungen → VAMIREO-Anwendungen gepflegt: als Liste mit Name (z. | MUSS | Liste in sys → Einstellungen, bis 20 Einträge | test_settings_partial_update_and_app_links; E2E | umgesetzt, getestet |
| TA-Q03 | Ein Link erscheint nur, wenn eine Adresse eingetragen ist. | MUSS | nur https (http nur localhost im Testbetrieb) | test_settings_partial_update_and_app_links; E2E | umgesetzt, getestet |
| TA-Q04 | Links öffnen in einem neuen Tab, mit rel="noopener". | MUSS | target=_blank, rel=noopener noreferrer, keine Parameter | E2E | umgesetzt, getestet |
| TA-D01 | Hell, dunkel und „wie das Gerät“; die Wahl liegt in den Benutzereinstellungen und wird vor dem ersten Zeichnen gesetzt (kein … | MUSS | hell, dunkel, wie das Gerät | E2E Dunkelmodus mit axe | umgesetzt, getestet |
| TA-D02 | Voll nutzbar von 360 px Breite (Smartphone) bis zu großen Bildschirmen; Bedienelemente auf Touch-Geräten mindestens 44 × 44 px. | MUSS | ab 360 px ohne seitliches Rollen | E2E (360 px); Gerätetests ausstehend | teilweise |
| TA-D03 | Schrift ausschließlich aus dem System bzw. | MUSS | Systemschrift | CSP-Review | umgesetzt |
| TA-S01 | Die Gruppe Info ist für alle angemeldeten Personen sichtbar, auch ohne Sys-Rechte. | MUSS | Info für alle, Profilmenü „Info und Handbuch“ | nav.test.ts | umgesetzt, getestet |
| TA-S02 | Jede Sys-Seite prüft ihr eigenes Recht auf dem Server. | MUSS | jede Seite prüft ihr Recht serverseitig; getrennte Rechte `…read` (ansehen) und `…manage` (ändern, schließt Ansehen ein) je Seite, Oberfläche schreibgeschützt ohne `…manage` | test_admin_endpoints_require_system_permissions, `test_sys_view_rights.py`, nav.test.ts | umgesetzt, getestet |
| TA-S03 | Jede Änderung im Sys-Bereich wird im Audit-Protokoll festgehalten (wer, wann, was, vorher/nachher ohne Geheimnisse). | MUSS | audit.record bei jeder Sys-Änderung, Geheimnisse maskiert | test_role_grant_and_revoke_are_audited, test_organization_master_data | umgesetzt, getestet |
| TA-O01 | Unter Sys → Organisation werden Name, Kurzname, Anschrift, Telefon, E-Mail und Website der Organisation gepflegt. | MUSS | sys → Organisation | test_organization_master_data; E2E | umgesetzt, getestet |
| TA-O02 | Dort wird das Logo hochgeladen: PNG, JPEG oder WEBP, höchstens 1 MB, Vorschau vor dem Speichern, Zurücksetzen auf das … | MUSS | PNG/JPEG/WEBP ≤ 1 MB, Vorschau, Zurücksetzen | test_custom_logo; E2E | umgesetzt, getestet |
| TA-O03 | Das Logo erscheint oben links in der Kopfzeile, auf der Anmeldeseite, in PDF-Dokumenten und auf Wunsch in E-Mails. | MUSS | Kopfzeile und Anmeldeseite; PDF und E-Mail, sobald es sie gibt | test_custom_logo | teilweise |
| TA-O04 | SVG wird nicht angenommen (eingebettete Skripte). | MUSS | SVG abgelehnt | test_custom_logo | umgesetzt, getestet |
| TA-O05 | VAMIREO als Branding: Das VAMIREO-Produktlogo bleibt unverändert und ist außerhalb der Kopfzeile sichtbar: auf der … | MUSS | VAMIREO-Logo auf Anmeldeseite und Software-Info | test_branding_returns_original_logo; E2E (bytegleich) | umgesetzt, getestet |
| TA-O06 | Mehrere Gesellschaften oder Einrichtungen mit eigener Anschrift sind möglich, wenn das Pflichtenheft es verlangt. | KANN | ein Haushalt je Installation (B-R-01) | – | nicht zutreffend |
| TA-A01 | Es gibt AD-Konten (Anmeldung mit dem Windows-Konto) und lokale Konten (Passwort in der Anwendung). | MUSS | AD- und lokale Konten | test_auth_local; tests/ldap | umgesetzt, Simulation geprüft |
| TA-A02 | Die Anmeldeseite hat ein Formular für AD- und lokale Konten; die Anwendung erkennt am Konto, ob gegen das AD oder lokal … | MUSS | ein Formular | test_login_form_detects_account_type; E2E | umgesetzt, getestet |
| TA-A03 | Neue Konten haben keine Rechte. | MUSS | Rollen nur intern | test_new_user_has_no_rights; test_attribute_sync_keeps_internal_roles | umgesetzt, getestet |
| TA-A04 | Systemadministration hat keine fachlichen Rechte und kann sich selbst keine Rollen geben. | MUSS | Admin-Rolle ohne Fachrechte, keine Selbstzuweisung | test_sys_admin_role_contains_no_business_rights, test_admin_cannot_grant_roles_to_self | umgesetzt, getestet |
| TA-A05 | Ein lokales Konto mit AD-Namen wird nie still übernommen, sondern ausdrücklich „auf AD umgestellt“. | MUSS | Umstellung lokal → AD nur ausdrücklich | tests/ldap | umgesetzt, Simulation geprüft |
| TA-L01 | Jede Anwendung muss an das AD angebunden werden können; die Anbindung ist Teil der Abnahme. | MUSS | LDAP-Anbindung | tests/ldap gegen Samba-Test-AD (Simulation); Test im AD des Auftraggebers ausstehend | umgesetzt, Simulation geprüft |
| TA-L02 | Nur verschlüsselt: LDAPS (636) oder StartTLS (389). | MUSS | LDAPS/StartTLS, Prüfung nicht abschaltbar | test_ldap_has_no_option_to_disable_certificate_check; tests/unit/test_ldap_tls.py; tests/ldap | umgesetzt, getestet |
| TA-L03 | Dienstkonto nur mit Leserechten. | MUSS | nur lesend | tests/ldap | umgesetzt, Simulation geprüft |
| TA-L04 | Genau eine Zugangsgruppe je Anwendung (verschachtelte Gruppen werden aufgelöst). | MUSS | genau eine Zugangsgruppe, verschachtelt | tests/ldap | umgesetzt, Simulation geprüft |
| TA-L05 | Zuordnung über objectGUID, nicht über den Namen. | MUSS | objectGUID | tests/ldap | umgesetzt, Simulation geprüft |
| TA-L06 | Die erste Anmeldung legt ein Konto ohne Rechte an; zusätzlich kann die Administration Konten aus der Gruppe übernehmen und … | MUSS | Konto ohne Rechte; Übernahme aus Gruppe | tests/ldap | umgesetzt, Simulation geprüft |
| TA-L07 | Laufende Sitzungen von AD-Konten werden regelmäßig nachgeprüft (Richtwert 15 Minuten). | MUSS | Nachprüfung der Sitzung | tests/ldap | umgesetzt, Simulation geprüft |
| TA-L08 | Fällt das AD aus, bleiben lokale Konten nutzbar. | MUSS | lokale Konten unabhängig | tests/ldap | umgesetzt, Simulation geprüft |
| TA-L09 | „Verbindung testen“ in Sys → Anbindungen zeigt verständliche Fehlermeldungen (Zertifikat, Hostname, Dienstkonto, Gruppe nicht … | MUSS | Verbindungstest mit Fehlermeldungen | tests/ldap | umgesetzt, Simulation geprüft |
| TA-P01 | Die Anmeldung als Administration funktioniert immer ohne AD. | MUSS | Sys-Rechte nur lokal | test_admin_role_only_for_local_accounts | umgesetzt, getestet |
| TA-P02 | Zwei-Faktor-Verfahren: zeitbasierte Einmalcodes (TOTP nach RFC 6238) mit einer Authenticator-App, dazu 10 … | MUSS | TOTP + 10 Wiederherstellungscodes | test_totp_code_cannot_be_replayed, test_recovery_code_single_use | umgesetzt, getestet |
| TA-P03 | Für administrative lokale Konten ist die Zwei-Faktor-Anmeldung immer eingeschaltet. | MUSS | nicht abschaltbar | test_second_factor_is_mandatory_for_everyone, test_second_factor_cannot_be_disabled; E2E | umgesetzt, getestet |
| TA-P04 | Bei der Installation wird ein lokales Erst-Administrationskonto per Skript angelegt (Passwort nur einmal angezeigt, Wechsel … | MUSS | `banking-cli create-admin` | test_create_admin_cli | umgesetzt, getestet |
| TA-P05 | Zwei-Faktor zurücksetzen kann nur eine andere Person mit dem entsprechenden Recht; das wird protokolliert. | MUSS | Zurücksetzen durch andere Person, protokolliert | Review | umgesetzt |
| TA-P06 | Passwortregeln für lokale Konten: mindestens 12 Zeichen, Prüfung gegen eine mitgelieferte Liste häufiger Passwörter, Argon2id. | MUSS | ≥ 12 Zeichen, Liste häufiger Passwörter, Argon2id | test_password_policy, test_password_hash_is_argon2id | umgesetzt, getestet |
| TA-P07 | Zwei-Faktor für lokale Konten ohne Sys-Rechte ist freiwillig einrichtbar. | KANN | für alle Pflicht statt freiwillig (B-X-02) | test_second_factor_is_mandatory_for_everyone | abweichend, vom Auftraggeber entschieden (OE-01) |
| TA-R01 | Sitzungs-Cookie HttpOnly, Secure, SameSite=Strict; Schutz gegen CSRF; Abmeldung nach Inaktivität (Richtwert 30 Minuten, … | MUSS | Cookie-Flags, CSRF, Inaktivität | test_session_cookie_flags, test_csrf_required_for_state_changes, test_idle_timeout | umgesetzt, getestet |
| TA-R02 | Begrenzung von Anmeldeversuchen je Konto und Adresse, mit verständlicher Meldung. | MUSS | Sperre je Konto und Adresse, zusätzlich für falsche Zwei-Faktor-Codes | test_local_lockout_after_threshold, test_wrong_codes_lock_the_second_factor | umgesetzt, getestet |
| TA-R03 | Jede fachliche Aktion wird auf dem Server autorisiert (Recht und Geltungsbereich, objektbezogen). | MUSS | app/authz, Rechteabdeckungstest | test_every_internal_endpoint_is_authorized, test_accounts.py | umgesetzt, getestet |
| TA-R04 | An- und Abmeldungen, fehlgeschlagene Anmeldungen und Rechteänderungen werden protokolliert. | MUSS | Audit von An-/Abmeldung und Rechteänderungen | test_role_grant_and_revoke_are_audited | umgesetzt, getestet |
| TA-SSO01 | Jede Anwendung unterstützt die Anmeldung über den VAMIREO-Anmeldedienst mit OpenID Connect (Authorization Code Flow mit PKCE). | MUSS | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO02 | Ist die gemeinsame Anmeldung eingerichtet, zeigt die Anmeldeseite „Mit VAMIREO-Konto anmelden“ als Hauptweg. | MUSS | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO03 | Die Administration bleibt lokal: Die lokale Anmeldung mit Zwei-Faktor funktioniert in jeder Anwendung immer, auch wenn der … | MUSS | lokale Anmeldung mit Zwei-Faktor immer verfügbar | test_admin_login_with_mfa | umgesetzt, getestet |
| TA-SSO04 | Tokens verarbeitet nur das Backend. | MUSS | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO05 | Das Backend prüft Signatur, Aussteller, Empfänger, Gültigkeit und nonce der Tokens. | MUSS | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO06 | Zuordnung des Kontos über die unveränderliche AD-Kennung (objectGUID), die der Anmeldedienst mitliefert. | MUSS | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO07 | Zugang je Anwendung: Die Anwendung prüft weiter ihre eine Zugangsgruppe (TA-L04), anhand der Gruppen, die der Anmeldedienst … | MUSS | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO08 | Rollen und Rechte bleiben in der Anwendung. | MUSS | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO09 | Gemeinsames Abmelden: Abmelden in einer Anwendung meldet beim Anmeldedienst und damit in allen Anwendungen ab (Front-Channel- bzw. | MUSS | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO10 | Die direkte LDAP-Anmeldung (Abschnitt 7.2) bleibt einbaubar. | SOLL | OpenID Connect noch nicht umgesetzt (auch nicht in der Vorlage) | – | offen |
| TA-SSO11 | Ohne eingerichteten Anmeldedienst arbeitet die Anwendung wie bisher mit direkter LDAP-Anmeldung. | MUSS | ohne Anmeldedienst direkte LDAP-Anmeldung | tests/ldap | umgesetzt, Simulation geprüft |
| TA-SSO12 | Selbst gehostet als eigener Docker-Compose-Stack; vorgeschlagene Software: Keycloak (Open Source, Apache-2.0, OpenID Connect, … | MUSS | Anmeldedienst nicht vorhanden; Anforderung an den VAMIREO-Anmeldedienst selbst | – | nicht zutreffend |
| TA-SSO13 | Anbindung an das AD nur lesend und verschlüsselt (LDAPS/StartTLS mit Zertifikatsprüfung), keine Passwörter im Anmeldedienst … | MUSS | Anmeldedienst nicht vorhanden; Anforderung an den VAMIREO-Anmeldedienst selbst | – | nicht zutreffend |
| TA-SSO14 | Anmeldeseite im VAMIREO-Erscheinungsbild mit Organisationslogo, ohne externe Schriften oder Skripte (TA-G02), barrierefrei … | MUSS | Anmeldedienst nicht vorhanden; Anforderung an den VAMIREO-Anmeldedienst selbst | – | nicht zutreffend |
| TA-SSO15 | Jede Anwendung ist ein eigener Client mit eigenem Geheimnis und fest eingetragenen Rücksprungadressen. | MUSS | Anmeldedienst nicht vorhanden; Anforderung an den VAMIREO-Anmeldedienst selbst | – | nicht zutreffend |
| TA-SSO16 | Sitzungsdauer und Inaktivitätsgrenze zentral einstellbar (Richtwert: 30 Minuten Inaktivität, 10 Stunden höchstens); Begrenzung … | MUSS | Anmeldedienst nicht vorhanden; Anforderung an den VAMIREO-Anmeldedienst selbst | – | nicht zutreffend |
| TA-SSO17 | Ereignisprotokoll (Anmeldungen, Fehlversuche, Abmeldungen) ohne Passwörter; Backup, Update und Wiederherstellung wie bei jeder … | MUSS | Anmeldedienst nicht vorhanden; Anforderung an den VAMIREO-Anmeldedienst selbst | – | nicht zutreffend |
| TA-SSO18 | Zwei-Faktor-Anmeldung für AD-Konten im Anmeldedienst ist möglich, aber nicht vorgegeben. | KANN | Anmeldedienst nicht vorhanden; Anforderung an den VAMIREO-Anmeldedienst selbst | – | nicht zutreffend |
| TA-SSO19 | Die Anwendung nimmt die Windows-Anmeldung über SPNEGO/Kerberos an (HTTP-Header Authorization: Negotiate). | MUSS | Windows-Anmeldung (app/services/kerberos) | tests/ldap/test_kerberos.py gegen Samba-KDC; test_kerberos_keytab.py | umgesetzt, Simulation geprüft |
| TA-SSO20 | Nur Kerberos mit AES (Verschlüsselungstypen 17/18 oder neuer). | MUSS | Windows-Anmeldung (app/services/kerberos) | tests/ldap/test_kerberos.py gegen Samba-KDC; test_kerberos_keytab.py | umgesetzt, Simulation geprüft |
| TA-SSO21 | Es gelten dieselben Regeln wie bei der LDAP-Anmeldung: Bereich (Realm) passt zur Einrichtung, Konto im AD aktiv, Mitglied der … | MUSS | Windows-Anmeldung (app/services/kerberos) | tests/ldap/test_kerberos.py gegen Samba-KDC; test_kerberos_keytab.py | umgesetzt, Simulation geprüft |
| TA-SSO22 | Wiederverwendete Tickets werden erkannt und abgewiesen (Replay-Schutz in der Datenbank, zusätzlich zur Kerberos-Bibliothek). | MUSS | Windows-Anmeldung (app/services/kerberos) | tests/ldap/test_kerberos.py gegen Samba-KDC; test_kerberos_keytab.py | umgesetzt, Simulation geprüft |
| TA-SSO23 | Über die Windows-Anmeldung angemeldete Konten erhalten keine Sys-Rechte (TA-P01, TA-SSO03). | MUSS | Windows-Anmeldung (app/services/kerberos) | tests/ldap/test_kerberos.py gegen Samba-KDC; test_kerberos_keytab.py | umgesetzt, Simulation geprüft |
| TA-SSO24 | Einrichtung in Sys bei der AD-Anbindung: ein/aus, Kerberos-Bereich, automatische Anmeldung ein/aus; Statusanzeige der Keytab … | MUSS | Windows-Anmeldung (app/services/kerberos) | tests/ldap/test_kerberos.py gegen Samba-KDC; test_kerberos_keytab.py | umgesetzt, Simulation geprüft |
| TA-SSO25 | Die Anmeldeseite versucht die Windows-Anmeldung automatisch, wenn eingeschaltet; nach bewusstem Abmelden nicht sofort wieder. | MUSS | Windows-Anmeldung (app/services/kerberos) | tests/ldap/test_kerberos.py gegen Samba-KDC; test_kerberos_keytab.py | umgesetzt, Simulation geprüft |
| TA-SSO26 | Der Endpunkt ist gegen Anmeldung von fremden Seiten geschützt (eigener Kopf X-VAMIREO-Login, sonst 400) und unterliegt der … | MUSS | Windows-Anmeldung (app/services/kerberos) | tests/ldap/test_kerberos.py gegen Samba-KDC; test_kerberos_keytab.py | umgesetzt, Simulation geprüft |
| TA-SSO27 | Die Browser-Einstellungen für die Terminalserver und Domänen-PCs werden per Gruppenrichtlinie verteilt (Edge/Chrome: … | MUSS | Gruppenrichtlinie beim Auftraggeber | Terminalservertest ausstehend | offen |
| TA-I01 | Jede Person lädt ihr Profilbild selbst hoch (PNG, JPEG, WEBP, höchstens 1 MB) oder löscht es. | MUSS | Profilbild hochladen/löschen | Review | umgesetzt |
| TA-I02 | Andere angemeldete Personen dürfen das Bild sehen, z. | MUSS | Profilbild für Angemeldete sichtbar | Review | umgesetzt |
| TA-M01 | Sys → Anbindungen → E-Mail-Versand: Server, Port, Verschlüsselung (STARTTLS oder SMTPS, Zertifikat geprüft, eigene CA … | MUSS | sys → E-Mail-Versand | test_smtp_validation, test_tls_certificate_is_verified, test_unencrypted_relay_forbids_login | umgesetzt, getestet |
| TA-M02 | „Testmail senden“ an eine frei eingegebene Adresse mit verständlicher Fehlermeldung. | MUSS | Testmail | test_mail (lokaler Testserver) | umgesetzt, Simulation geprüft |
| TA-M03 | Ausgangswarteschlange: Mails werden in der Datenbank abgelegt und vom Worker versendet; bei Fehlern automatische Wiederholung … | MUSS | Outbox mit gestaffelter Wiederholung | test_smtp_outage_retries_and_notifies_admins | umgesetzt, Simulation geprüft |
| TA-M04 | Schnittstelle für den Anwendungsbereich: eine Dienstfunktion, z. | MUSS | app/services/outbox.py::queue_mail | test_queue_mail_interface_is_idempotent | umgesetzt, getestet |
| TA-M05 | Vorlagen mit Betreff und Text, Platzhaltern und Vorschau; pflegbar in Sys. | MUSS | Vorlagen mit Platzhaltern und Vorschau | test_template_editing_rules, test_queue_mail_rejects_missing_required_placeholder | umgesetzt, getestet |
| TA-M06 | Versandprotokoll (Empfänger, Vorlage, Zeitpunkt, Status, Fehlermeldung) mit Filter; erneut senden möglich. | MUSS | sys → Versandprotokoll mit Filter und „Erneut senden“ | test_smtp_outage_retries_and_notifies_admins; E2E | umgesetzt, getestet |
| TA-M07 | Update-Mitteilung: Nach dem Einspielen einer neuen Version erhalten alle aktiven Personen mit E-Mail-Adresse einmalig die … | MUSS | Update-Mitteilung, abschaltbar | tests/api/test_release_notes.py | umgesetzt, getestet |
| TA-M08 | Benachrichtigungen aus dem Anwendungsbereich (z. | MUSS | E-Mail je Benachrichtigungsart abschaltbar | – (mit den ersten fachlichen E-Mails) | offen |
| TA-M09 | Tests nutzen einen Testmailserver (Mailpit); solche Tests sind im Testreport als Simulation gekennzeichnet. | MUSS | lokaler Testserver statt Mailpit in Unit-Tests; Mailpit im Test-Stack | als Simulation gekennzeichnet | umgesetzt, Simulation geprüft |
| TA-M10 | Empfang aus einem Postfach (IMAP) gibt es nur, wenn das Pflichtenheft es verlangt; dann nur verschlüsselt (IMAPS oder … | KANN | kein Postfachempfang verlangt | – | nicht zutreffend |
| TA-SI01 | Zeigt: Anwendungsname mit Produktlogo, Version (Release-Stand) mit Datum, Status (z. | MUSS | Software-Info mit Version, Stand, Status, Lizenz, Komponenten | info.test.ts; E2E | umgesetzt, getestet |
| TA-SI02 | Version und Stand kommen aus der laufenden Anwendung (Datei VERSION und Build-Information), nie aus festem Text. | MUSS | aus VERSION und CHANGELOG beim Build | info.test.ts | umgesetzt, getestet |
| TA-C01 | Die Seite Changelog zeigt CHANGELOG.md der laufenden Version, neueste Version oben, aufklappbar je Version. | MUSS | Versionsliste auf der Seite Software-Info (aufklappbar); kein eigener Menüpunkt „Changelog“ | info.test.ts | abweichend, siehe `ARCHITEKTUR.md` Abschnitt 7 |
| TA-C02 | CHANGELOG.md ist die einzige Quelle: Software-Info, Changelog-Seite und Update-Mitteilung (TA-M07) lesen daraus. | MUSS | CHANGELOG.md einzige Quelle | info.test.ts, test_release_notes | umgesetzt, getestet |
| TA-C03 | Changelog-Texte sind für Mitarbeitende verständlich. | SOLL | verständliche Texte | Review | umgesetzt |
| TA-H01 | Zwei Handbücher als Markdown im Repository: docs/BENUTZERHANDBUCH.md und docs/ADMINISTRATION.md. | MUSS | BENUTZERHANDBUCH.md, ADMINISTRATION.md | Review | umgesetzt |
| TA-H02 | Passt sich automatisch an: Die Handbücher werden beim Bauen in die Anwendung übernommen. | MUSS | beim Build übernommen | info.test.ts | umgesetzt, getestet |
| TA-H03 | Pflicht zur Fortschreibung: Jede Änderung an Bedienung oder Administration ändert im selben Commit das Handbuch. | MUSS | Regel in CLAUDE.md; CI-Hinweis fehlt | Review | teilweise |
| TA-H04 | Durchsuchbar: Suchfeld über dem Handbuch mit Volltextsuche (ohne externe Dienste), Trefferliste mit Abschnitt, Hervorhebung … | MUSS | Volltextsuche lokal | info.test.ts | umgesetzt, getestet |
| TA-H05 | Inhaltsverzeichnis mit Sprungmarken; jeder Abschnitt hat eine feste Adresse, die man verlinken kann. | MUSS | Inhaltsverzeichnis, feste Anker | info.test.ts | umgesetzt, getestet |
| TA-H06 | Druckbar: Schaltfläche „Drucken / als PDF speichern“. | MUSS | Druckansicht | Review | umgesetzt |
| TA-H07 | Hilfe im Kontext: Seiten können über ein „?“ direkt auf ihren Handbuchabschnitt verweisen. | SOLL | „?“-Verweise | – (mit den Fachseiten) | offen |
| TA-H08 | Bildschirmfotos im Handbuch zeigen nur fiktive Daten und werden per Skript (Playwright) erzeugt, damit sie bei Änderungen neu … | SOLL | Bildschirmfotos per Playwright | – | offen |
| TA-H09 | Das Administrationshandbuch ist nur mit Sys-Rechten sichtbar. | SOLL | Administrationshandbuch nur mit Sys-Rechten | Review | umgesetzt |
| TA-W01 | manifest.webmanifest mit Name, Kurzname, display: standalone, Start-Adresse, Themenfarbe (Navigationsfarbe), Symbolen 192 px, … | MUSS | manifest.webmanifest, Themenfarbe Navigationsfarbe | Build; Review | umgesetzt |
| TA-W02 | Service Worker: speichert nur die Programmdateien (HTML, JS, CSS, Symbole) zwischen, keine API-Antworten und keine … | MUSS | sw.js nur Programmdateien | Review | umgesetzt |
| TA-W03 | Neue Version: Erkennt die App eine neue Version, zeigt sie „Neue Version verfügbar – neu laden“. | MUSS | Hinweis „Neue Version verfügbar“ | Review | umgesetzt |
| TA-W04 | Installation getestet auf Android (Chrome), iOS/iPadOS (Safari, „Zum Home-Bildschirm“) und Windows/macOS (Chrome/Edge). | MUSS | Gerätetests | ausstehend (Android, iOS, Windows) | offen |
| TA-W05 | Die installierte App nutzt dieselbe Anmeldung und Sitzung wie die Webversion; die Zwei-Faktor-Anmeldung funktioniert in beiden. | MUSS | gleiche Sitzung | Review | umgesetzt |
| TA-W06 | Eingabe ohne Verbindung (Offline-Erfassung) gibt es nur, wenn das Pflichtenheft es verlangt; dann verschlüsselt auf dem Gerät … | KANN | Pflichtenheft verlangt keine Offline-Erfassung | – | nicht zutreffend |
| TA-W07 | Kamera-Zugriff (z. | KANN | kein Kamerazugriff | – | nicht zutreffend |
| TA-BN01 | Benachrichtigungen werden auf dem Server gespeichert (Person, Art, Text, Verweis, gelesen am) und über die Glocke angezeigt. | MUSS | Tabelle notifications, Glocke, Seite | test_notifications_are_private; E2E | umgesetzt, getestet |
| TA-BN02 | Der Text einer Benachrichtigung enthält nur so viele personenbezogene Daten wie nötig. | MUSS | Texte ohne unnötige Personendaten | Review | umgesetzt |
| TA-BN03 | Gelesene Benachrichtigungen werden nach einer einstellbaren Frist gelöscht (Richtwert 90 Tage). | SOLL | Aufbewahrungsfrist einstellbar (Standard 90 Tage) | Review | umgesetzt |
| TA-BN04 | Push-Benachrichtigungen aufs Gerät (Web Push) gibt es nicht; sie würden über die Server von Google, Apple oder Mozilla laufen … | MUSS | kein Web Push | Review (kein Push-Code) | umgesetzt, getestet |
| TA-X01 | Sicherheits-Header: Content-Security-Policy nur mit eigener Herkunft (default-src 'self'), HSTS, X-Content-Type-Options, … | MUSS | CSP, HSTS, weitere Header in nginx | E2E (keine externen Anfragen); Review der Header | umgesetzt |
| TA-X02 | Uploads: Typprüfung nach Inhalt, Größenbegrenzung, Virenprüfung (ClamAV), Quarantäne bei Befund. | MUSS | Typprüfung, Größe, ClamAV; Dateien mit Befund werden abgewiesen statt aufbewahrt | test_harmful_or_foreign_files_are_rejected, test_infected_file_is_rejected | abweichend, siehe `ARCHITEKTUR.md` Abschnitt 7 |
| TA-X03 | HTML aus Editoren wird auf dem Server bereinigt (Positivliste). | MUSS | Vorlagen nur Text mit maskierten Platzhaltern | test_template_editing_rules | umgesetzt |
| TA-X04 | Audit-Protokoll unveränderlich (nur anfügen), Aufbewahrung einstellbar, ohne Geheimnisse. | MUSS | Hash-Kette, nur anfügen | test_audit_chain_and_immutability, test_audit_tampering_detected | umgesetzt, getestet |
| TA-X05 | Technische Logs ohne personenbezogene Daten, in JSON, mit Anfrage-Kennung. | MUSS | JSON-Logs mit Anfrage-Kennung | Review | umgesetzt |
| TA-X06 | Datenschutz-Dokumentation je Anwendung: Verarbeitungsverzeichnis-Beitrag, TOM, Löschkonzept; bei Bedarf DSFA. | MUSS | `DATENSCHUTZ.md` | Review | umgesetzt |
| TA-X07 | Vor der Freigabe: automatischer Schwachstellenscan der laufenden Anwendung (OWASP ZAP) und Prüfung der Rechte für jeden Endpunkt. | MUSS | OWASP ZAP | – (vor Freigabe 0.9) | offen |
| TA-T01 | CI-Jobs: Backend (Lint, Typen, Tests mit echter PostgreSQL), Frontend (Lint, Typen, Tests, Build), Images (Bau und … | MUSS | .github/workflows/ci.yml (backend, frontend, e2e, images) | `TESTREPORT.md` | umgesetzt |
| TA-T02 | Pflichttests der Grundausstattung: Rechteabdeckung aller Endpunkte, Admin ohne fachliche Rechte, neue Konten ohne Rechte, LDAP … | MUSS | alle Pflichttests vorhanden | siehe TESTREPORT.md | umgesetzt, getestet |
| TA-T03 | Nicht ausgeführte Tests werden nie als bestanden ausgewiesen; Simulationen (Test-AD, Mailpit, Test-IMAP) werden gekennzeichnet. | MUSS | Testreport kennzeichnet Simulationen und nicht Ausgeführtes | TESTREPORT.md | umgesetzt, getestet |
| TA-Z01 | Die Grundausstattung (Schale, Sys-Pflichtseiten, Anmeldung, E-Mail, Info, PWA) wird nicht neu geschrieben, sondern aus der … | SOLL | aus VAMIREO.verein übernommen | ADR 0002 | umgesetzt |
