# Übung 4 — Mannschaften melden und einschreiben

> **Trainer-Unterlage.** Das Blatt für die Teilnehmer (ohne Technik und Befehle) ist [../teilnehmer/uebung-4.md](../teilnehmer/uebung-4.md).

| | |
|---|---|
| **Rolle** | Teil A: Sportleiter (`training_sportleiter`), Teil B: Ligaleiter (`training_ligaleiter`) |
| **Dauer** | 15 Minuten |
| **Ziel** | Der Sportleiter meldet eine Mannschaft samt Kader, der Ligaleiter schreibt alle vier Mannschaften in die Veranstaltung ein. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 4
```

- Veranstaltung „Trainingsliga Recurve <Jahr>“ (Größe 4, Phase **Geplant**) mit zwei
  Wettkampftagen.
- Drei Mannschaften liegen im **Pool** (noch keiner Veranstaltung zugeordnet): BSC
  Übungsplatz, Schützenverein Lehrgang, SC Demobogen — jeweils mit 4–5 Schützen.
- Die vierte Mannschaft — **SV Trainingsheim** — fehlt. Diese meldest du jetzt.

## Aufgabe

### Teil A — als Sportleiter

1. Öffne **Verwaltung → Vereine** und den Verein „SV Trainingsheim“.
2. Wähle bei der Wettkampfklasse **Recurve** und lege mit **Neue Mannschaft** eine
   Mannschaft an. Sie liegt zunächst im **Pool**.
3. Öffne die Mannschaft über **Zur Mannschaft** (Symbol „Personen“) und ordne **vier**
   Schützen zu. Nimm die Rückennummern 1 bis 4 (die kleinste freie wird vorgeschlagen).
   - Warum fehlt ein neuer Schütze in der Auswahlliste, wenn er noch kein Vereinsmitglied
     ist? (Siehe Übung 2.)
4. Prüfe unter **Verwaltung → Mannschaften** den Filter **Pool (ohne Veranstaltung)**.
   Wie viele Mannschaften liegen jetzt im Pool? (Antwort: 1 — die anderen drei sind
   unter dem Verein des Sportleiters nicht sichtbar. Im Ligaleiter-Teil siehst du alle vier.)

### Teil B — als Ligaleiter

5. Melde dich als `training_ligaleiter` an. Öffne **Verwaltung → Mannschaften** mit dem
   Filter **Pool (ohne Veranstaltung)**. Wie viele Mannschaften liegen im Pool?
6. Öffne **Verwaltung → Veranstaltungen → Bearbeiten** und scrolle zu **Gemeldete
   Mannschaften**.
7. Klicke **Aus Pool einschreiben**, wähle im Feld **Mannschaft aus Pool wählen** eine
   Mannschaft und bestätige mit **Einschreiben**. Wiederhole das, bis alle vier eingeschrieben sind.
   - Welche Anzeige erscheint, wenn alle Plätze belegt sind (z. B. „4 / 4 Teams gemeldet“)?
   - Wie werden die Mannschaftsnummern vergeben? Was bewirkt das Schloss-Symbol?
8. Melde eine Mannschaft wieder **ab**: Sie geht zurück in den Pool — das geht nur, solange
   die Phase **Geplant** ist. Schreibe sie danach erneut ein.

## Kontrolle

- Alle vier Mannschaften sind in der Veranstaltung, die Anzeige zeigt „4 / 4“.
- Der Sportleiter konnte nur seine eigene Mannschaft anlegen, nicht einschreiben.
- Du kannst erklären, warum die Meldung zweistufig ist (Sportleiter meldet, Ligaleiter
  entscheidet über die Aufnahme).

## Trainer-Hinweise

- Rolle ist hier wichtig: Der Sportleiter sieht nur seinen Verein. Teil B zeigt die
  Gesamtsicht. Wenn die Gruppe schnell ist, kann sie die **Einsatzübersicht** und den
  Button **Sportleiter der Veranstaltung anschreiben** (Nachricht an die Sportleiter aller
  gemeldeten Vereine) ansehen.
- Die **Mannschaftsnummer** bleibt 1, weil jeder Verein genau eine Mannschaft hat.
- Dies ist der **Pool-Weg**. Der zweite Meldeweg — der Ligaleiter übernimmt die Mannschaften aus dem Vorjahr selbst und
  regelt dabei Auf- und Abstieg — folgt in [Übung 4b](04b-mannschaften-vorjahr.md).
- Hilfeartikel: [Verein bearbeiten](/hilfe/vereinbearbeiten),
  [Mannschaftsverwaltung](/hilfe/mannschaftverwalten),
  [Verwaltung: Mannschaften](/hilfe/mannschaftenuebersicht),
  [Veranstaltung bearbeiten](/hilfe/veranstaltungbearbeiten).
