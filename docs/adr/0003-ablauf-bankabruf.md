# ADR 0003 – Ablauf des Bankabrufs

| | |
|---|---|
| Status | Angenommen; Verhalten der beiden Banken wird im Echttest geprüft |
| Datum | 26.12.2026 |
| Anforderungen | B-F-05 bis B-F-09, B-F-11, B-F-12, B-F-14, B-F-15, B-G-06 |

## Kontext

Ein Abruf kann unterwegs etwas von der Person brauchen: PIN, Freigabeverfahren, Bestätigung in der App oder TAN.
ADR 0001 ging davon aus, einen solchen Vorgang zu speichern und später fortzusetzen. Dafür müsste der Zustand der
laufenden Bankverbindung, zu dem auch die PIN gehört, zwischen zwei Anfragen aufbewahrt werden.

## Entscheidung

1. **Ein Abruf, ein Prozess.** Der Dienst `bank` führt einen Abruf von der Anmeldung bis zum Ende durch und wartet selbst
   auf Eingaben. Der Zustand der Verbindung bleibt im Arbeitsspeicher.
2. **Eigener Dienst**, damit wartende Abrufe weder E-Mails noch Bereinigungen aufhalten. Höchstens vier Abrufe laufen
   gleichzeitig, je Zugang einer (eindeutiger Index).
3. **Rückfragen:** Die offene Frage steht in der Datenbank, die Antwort nie. Sie geht verschlüsselt über einen flüchtigen
   Kanal (Redis Pub/Sub) an den wartenden Prozess. Hört niemand zu, wird sie abgewiesen und nirgends aufgehoben.
4. **Zeitgrenzen:** fünf Minuten je Eingabe. Ohne Lebenszeichen gilt ein Abruf nach zehn Minuten als unterbrochen. Er wird
   nicht von selbst wiederholt; die Person startet ihn neu.
5. **Geplanter Abruf fragt nie.** Verlangt die Bank eine Freigabe, endet er mit „Freigabe nötig“, und der Zeitplan ruht bis
   zum nächsten eigenen Abruf.
6. **Falsche PIN, Sperre oder abgelehnte Anmeldung** halten den Zugang an und löschen die gespeicherte PIN. Eine PIN wird
   erst gespeichert, wenn die Bank sie angenommen hat.
7. **Bankadressen** stehen nur in der Bankenliste (sys), ausschließlich HTTPS auf Port 443 mit geprüftem Zertifikat, ohne
   Weiterleitungen. Ändert sich Adresse oder Bankleitzahl, werden die Zugänge angehalten und ihre PINs gelöscht.
8. **Umsätze** kommen als MT940, sonst als CAMT, und durchlaufen denselben Leser und Abgleich wie importierte Dateien.
9. **Simulationsbank** als zweiter Adapter mit demselben Ablauf. Ihre Konten sind gekennzeichnet, zählen nie zum Gesamtsaldo
   und lassen sich nicht mit echten verbinden.

## Folgen

- Ein Neustart des Dienstes bricht laufende Abrufe ab. Bereits verbuchte Konten bleiben verbucht, der Rest folgt beim
  nächsten Abruf; Dubletten entstehen durch den Abgleich nicht.
- **Grenze von Punkt 5:** Manche Banken lösen die Freigabe schon mit der Anmeldung aus. Dann kann beim geplanten Abruf
  **eine** Anfrage auf dem Smartphone erscheinen. Danach ruht der Zeitplan. Wie sich beide Banken verhalten, zeigt erst
  der Echttest.
- Elektronische Kontoauszüge als PDF (B-F-16, SOLL) sind nicht enthalten. Ob die Banken sie anbieten, klärt der Echttest.
