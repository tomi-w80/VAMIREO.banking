# Rollen und Rechte – VAMIREO.banking

| Merkmal | Wert |
|---|---|
| Stand | 30.12.2026, Version 0.10.0 |
| Quelle der Wahrheit | `backend/app/authz/permissions.py`, `backend/app/authz/accounts.py` |
| Anforderungen | B-R-01 bis B-R-08, TA-A03, TA-A04, TA-P01, TA-R03, TA-S02 |

## 1. Zwei Ebenen

Eine Person darf etwas mit einem Konto nur, wenn **beides** passt:

1. **Rolle** (vergibt die Systemadministration): Was darf die Person grundsätzlich?
2. **Freigabe je Konto** (vergeben die Eltern): Welche Konten sieht sie und mit welcher Stufe?

| Stufe | Darf |
|---|---|
| Sehen | Saldo, Umsätze, Kontodaten, importierte Dateien herunterladen, Auswertungen, Vorschau, Export, eigene Hinweise |
| Bearbeiten | Buchungen erfassen, ändern, löschen; Auszüge importieren und zurücknehmen; Kategorien zuordnen, aufteilen, Umbuchungen (Stufe auf beiden Konten nötig) |
| Verwalten | Kontodaten ändern, archivieren, löschen; mit einem eigenen Bankzugang verbinden; mit dem Recht „Freigeben“ auch freigeben |

## 2. Rollen

| Recht | Bedeutung | Eltern | Kind | Mitlesen | Systemadministration |
|---|---|---|---|---|---|
| `accounts.read` | zugeordnete Konten sehen | ● | ● | ● | – |
| `accounts.write` | zugeordnete Konten bearbeiten und verwalten, soweit die Freigabe reicht | ● | ● | – | – |
| `accounts.create` | Konten anlegen | ● | – | – | – |
| `accounts.share` | Freigaben für selbst verwaltete Konten | ● | – | – | – |
| `accounts.all` | alle Konten, auch künftige, Stufe Verwalten | ● | – | – | – |
| `categories.manage` | gemeinsame Kategorien pflegen | ● | – | – | – |
| `rules.manage` | eigene Regeln pflegen; mit „Alle Konten“ auch die anderer | ● | ● | – | – |
| `budgets.manage` | Budgets pflegen: mit „Alle Konten“ die des Haushalts, sonst eigene | ● | ● | – | – |
| `connections.manage` | eigene Bankzugänge einrichten und abrufen; Stand der Zugänge anderer sehen | ● | – | – | – |
| `system.*`, `config.templates.*`, `audit.read` | Verwaltung (sys), je Seite getrennt nach Ansehen und Ändern | – | – | – | ● |
| `audit.export` | Protokoll exportieren | – | – | – | – (einzeln vergebbar) |

Ohne `accounts.write` wirkt jede Freigabe höchstens als „Sehen“, auch eine früher vergebene höhere.

## 3. Regeln

1. **Nicht freigegeben heißt nicht vorhanden** (B-R-06): Der Server antwortet genauso wie bei einer erfundenen Adresse.
   Summen und Listen enthalten nur sichtbare Konten.
2. Ein neues Konto sehen nur die anlegende Person und Personen mit „Alle Konten“ (B-R-04).
3. Freigaben und Rollen wirken ab der nächsten Anfrage und stehen im Audit-Protokoll, ohne Kontonamen und Beträge.
4. Sobald es Personen mit „Alle Konten“ gibt, bleibt mindestens eine aktive erhalten (B-R-07).
5. Niemand kann sich selbst Rollen geben oder die eigene Rolle ändern. Rollen mit „Alle Konten“ brauchen eine
   Begründung; die bisherigen Eltern werden benachrichtigt.
6. Systemrechte wirken nur bei lokalen Konten (TA-P01). Neue Personen haben keine Rechte (TA-A03).
7. „Was sieht …?“ steht nur Personen mit „Alle Konten“ offen, weil die Ansicht sonst fremde Konten verriete.

8. **Umbuchungen** (B-U-07) sieht nur, wer beide Konten sieht. Sonst erscheint die Buchung wie jede andere, auch in Suche,
   Summen und Aufgaben. Ändert oder löscht die Person ihre Seite, löst sich die Umbuchung ohne Hinweis.
9. **Regeln** (B-C-08) wirken nur auf Konten, die ihr Ersteller aktuell bearbeiten darf. Andere sehen eine Regel nur, wenn
   sie ihr Konto nennt oder dort schon zugeordnet hat, und nie, wenn sie ein für sie nicht sichtbares Konto nennt.
10. **Bankzugänge** (B-F-10) verwaltet und nutzt nur die Person, die sie angelegt hat, auch gegenüber „Alle Konten“. Andere
    Personen mit `connections.manage` sehen Bank, Inhaber des Zugangs, Zustand und letzten Abruf, aber weder Kennung noch
    Einstellungen, und nur, wenn darüber ein für sie sichtbares Konto abgerufen wird.
11. **Zugang und Freigabe sind getrennt** (B-R-05): Wird das Konto eines Kindes über den Zugang eines Elternteils
    abgerufen, sieht das Kind das Konto und dessen letzten Abruf, aber keinen Hinweis auf den Zugang.
12. **Schlagwörter, Belege, Vorlagen** folgen der Stufe am Konto: Sehen zeigt sie, Bearbeiten ändert sie. Eine Vorlage für eine
    Umbuchung sieht nur, wer beide Konten sieht. Eine Vorlage, die selbst bucht, nutzt die aktuellen Rechte der Person, die sie
    zuletzt gespeichert hat.
13. **Importordner** richtet ein, wer das Konto verwalten darf. Eingelesen wird mit den aktuellen Rechten dieser Person.
14. **Export aller Daten** verlangt „Alle Konten“. Persönliche Budgets und Hinweise anderer Personen sind nicht enthalten.
15. `system.banking.*` verwaltet nur Bankenliste, Produktnummer und Simulation, keine Zugänge.

## 4. Bekannte Grenzen

- **Angaben der Bank:** Die Texte einer Buchung bleiben unverändert. Nennt die Bank auf dem Konto des Kindes Name oder IBAN
  der Eltern als Auftraggeber, sieht das Kind sie. Verborgen bleibt, dass das Konto in der Anwendung geführt wird.

- **Systemadministration:** Sie sieht keine Konten, kann aber Passwörter und Zwei-Faktor zurücksetzen oder ein zweites
  Benutzerkonto mit der Rolle „Eltern“ versehen. Beides steht im Audit-Protokoll, Letzteres löst die Benachrichtigung aus.
  Wer den Server selbst kontrolliert, kommt an alle Daten.
- **Doppelte IBAN:** Trägt jemand die IBAN eines Kontos ein, das er oder sie nicht sieht, lehnt die Anwendung sie mit
  „Das Konto kann mit dieser IBAN nicht gespeichert werden“ ab. Wer eine IBAN schon kennt, könnte daraus schließen, dass sie im Haushalt vorkommt.
  Name, Inhaber und Saldo bleiben verborgen. Die Alternative, doppelte Konten, widerspräche B-K-05.
- **Umbuchungen:** Ist die Buchung eines Kindes schon mit einem verborgenen Konto verknüpft, schlägt die Anwendung sie nicht als
  Umbuchung vor. Wer zwei passende eigene Buchungen hat, könnte das bemerken und daraus auf eine Verknüpfung schließen.
  Verknüpft das Kind selbst, gilt seine Zuordnung; die andere Seite wartet dann wieder auf eine Gegenbuchung.
- **Regeln:** Hat eine Regel zugeordnet, die jemand nicht sieht, heißt es nur „durch eine Regel“. Dasselbe steht bei gelöschten
  Regeln.

## 5. Nachweise

| Regel | Test |
|---|---|
| Fremde Konten nicht erkennbar (AT-08) | `test_unshared_account_is_indistinguishable_from_missing`, E2E „Kind“ |
| Umsätze und Importe folgen der Freigabe, IBAN-Erkennung verrät keine fremden Konten | `test_bookings_and_imports_follow_the_account_access` |
| Umbuchungen und Regeln verraten keine fremden Konten | `test_pocket_money_is_neutral_for_parents_and_income_for_the_child`, `test_foreign_rules_are_hidden_unless_they_concern_own_accounts`, `test_assignment_follows_the_account_access` |
| Eltern sehen neue Konten (AT-09) | `test_parents_see_every_account_including_future_ones` |
| Systemadministration ohne Konten (AT-15) | `test_system_administration_has_no_access_to_accounts` |
| Stufen und Deckelung | `test_levels_build_on_each_other`, `test_read_only_role_caps_the_level` |
| Entzug wirkt sofort, Protokoll ohne Inhalte | `test_revoking_access_works_immediately_and_is_audited` |
| Letzte Person mit „Alle Konten“ | `test_last_person_with_all_accounts_is_protected` |
| Keine Verwaltungsrechte über den Fingerabdruck (B-X-08) | `test_administration_always_needs_password_and_code`, `test_later_admin_role_gives_nothing_to_a_passkey_session` |
| Zwei-Faktor für alle (AT-17) | `test_second_factor_is_mandatory_for_everyone`, AD und Windows in `tests/ldap` (Simulation) |
| Bankzugänge nur für die eigene Person, Kind sieht nur das Konto | `test_connection_belongs_to_its_owner`, `test_child_sees_only_the_account`; E2E |
| Jeder Endpunkt mit Rechteprüfung, wirklich aufgerufen mit falschen Rechten | `tests/api/test_policy_coverage.py`, `test_every_endpoint_rejects_the_wrong_people` |
| Verborgene Umbuchungen und Gegenbuchungen | `test_hidden_transfer_stays_hidden_in_collective_bookings_and_links`, `test_child_cannot_change_a_booking_on_a_hidden_account` |
| „Alle Konten“ nicht unbemerkt | `test_all_accounts_cannot_be_granted_unnoticed` |
