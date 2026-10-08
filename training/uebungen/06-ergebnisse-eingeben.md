# Übung 6 — Ergebnisse per Schusszettel eingeben

> **Trainer-Unterlage.** Das Blatt für die Teilnehmer (ohne Technik und Befehle) ist [../teilnehmer/uebung-6.md](../teilnehmer/uebung-6.md).

| | |
|---|---|
| **Rolle** | Ausrichter (`training_ausrichter`) — richtet Tag 1 beim SV Trainingsheim aus |
| **Dauer** | 15 Minuten |
| **Ziel** | Du trägst die Ergebnisse von zwei Begegnungen vom Papier-Schusszettel ins System ein. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 6
```

Veranstaltung in der Phase **Laufend**, Startaufstellung und Spielplan für Tag 1 stehen,
noch **keine** Ergebnisse. Tag 1 ist heute — du liegst im Zeitfenster des Ausrichters.

## Material

`teilnehmer/schusszettel-uebung6.pdf` (ausdrucken, 2 Seiten) — die ausgefüllten Zettel von
**Match 1, Begegnung #1 und #2**, im Original-Layout der App (Druck „Schusszettel“ mit
eingetragenen Werten):

| Seite | Begegnung | Heim | Gast |
|---|---|---|---|
| 1 | Match 1, Begegnung #1 | SV Trainingsheim | SC Demobogen |
| 2 | Match 1, Begegnung #2 | BSC Übungsplatz | Schützenverein Lehrgang |

Auf dem Zettel sind je Satz die Pfeilwerte der Schützen 1 bis 3 und ein eventueller
Ringabzug (in der App **Ringabz.**) notiert. Sätze, die nicht mehr gespielt wurden (Begegnung bereits entschieden), sind
leer — dafür trägst du nichts ein.

## Aufgabe

1. Melde dich als `training_ausrichter` an und öffne **Durchführung**. Öffne Tag 1 über
   **Durchführung**.
   - Welche Bereiche siehst du? Was fehlt im Vergleich zum Ligaleiter (z. B. App-Zugangscode,
     Startaufstellung ändern)?
2. Öffne bei **Match 1, Begegnung #1** (SV Trainingsheim – SC Demobogen) den **Schusszettel**.
3. **Schützenauswahl:** Wähle für beide Mannschaften die Schützen **Nr. 1, 2 und 3** :
   Tippe die Nummer in das Feld **Nr.:** ein und bestätige mit Enter, oder klicke die Schützen
   der Reihe nach an. Dann **Weiter zur Eingabe**.
4. **Eingabe:** Trage die Pfeilwerte vom Papier ein, Satz für Satz und Schütze für Schütze.
   Je Schütze erst der **höhere**, dann der niedrigere Wert (9, 7 — nicht 7, 9).
   Der Cursor springt selbst weiter.
   - **0–9** tragen den Wert ein, **+** trägt direkt eine **10** ein.
   - **-** springt zur anderen Mannschaft, **Rücktaste** löscht einen Wert.
5. **Speichern.** Das System berechnet Satz- und Matchpunkte selbst. Vergleiche mit der
   Lösung (siehe unten).
6. Wiederhole 2–5 für **Match 1, Begegnung #2**. Hier hat der Gast in **Satz 2 einen
   Ringabzug von 10 Ringen** — trage **10** in der Zeile **Ringabz.** unter Satz 2 ein.
7. Wechsle mit **Nächster/Vorheriger** zwischen den Begegnungen. Was passiert, wenn du
   ungespeicherte Änderungen hast?
8. Sieh dir danach die **Ligatabelle** auf der Tag-Seite an.

## Kontrolle

| Begegnung | Satzpunkte | Matchpunkte |
|---|---|---|
| Match 1, Begegnung #1 — SV Trainingsheim : SC Demobogen | 1 : 7 | 0 : 2 |
| Match 1, Begegnung #2 — BSC Übungsplatz : Schützenverein Lehrgang | 6 : 4 | 2 : 0 |

Tabelle danach: SC Demobogen und BSC Übungsplatz haben je 2 Matchpunkte, SV Trainingsheim
und Schützenverein Lehrgang 0.

Weichen die Werte ab, ist ein Pfeilwert falsch eingetragen. Öffne die Begegnung erneut und
vergleiche satzweise mit dem Zettel.

## Trainer-Hinweise

- Die Teilnehmer geben **nur 2 von 12 Begegnungen** ein. Der Reset vor Übung 7 liefert die
  Ergebnisse der Matches 1 bis 3 (die Werte von Match 1 sind identisch zu den Zetteln).
- Der Ausrichter hat nur im Zeitfenster **Tag-Datum ± 1 Tag** Schreibrechte; außerhalb
  steht „Außerhalb Zeitfenster“.
- Wer die Schützen nachträglich ändert, verliert beim Speichern alle bereits eingetragenen
  Pfeilwerte der Begegnung (Warnung im Schusszettel).
- Fachregeln: Je Schütze steht erst der höhere, dann der niedrigere Pfeilwert. Nach aktuellem Regelwerk
  beträgt der Ringabzug 10 Ringe je Vergehen (bei mehreren entsprechend mehr). Das Programm prüft das nicht.
- Pro Begegnung treten 3 Schützen je Seite an, im Kader sind 4–5 — der Rest ist Ersatz.
- Lösungen für den Trainer: [loesung-uebung6.md](loesung-uebung6.md).
- Hilfeartikel: [Schusszettel](/hilfe/schusszettel),
  [Wettkampftag durchführen](/hilfe/durchfuehrungtag).
