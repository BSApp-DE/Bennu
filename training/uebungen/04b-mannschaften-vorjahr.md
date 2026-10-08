# Übung 4b — Mannschaften aus dem Vorjahr übernehmen

> **Trainer-Unterlage.** Das Blatt für die Teilnehmer (ohne Technik und Befehle) ist [../teilnehmer/uebung-4b.md](../teilnehmer/uebung-4b.md).

| | |
|---|---|
| **Rolle** | Ligaleiter (`training_ligaleiter`) |
| **Dauer** | 20 Minuten |
| **Ziel** | Du übernimmst Mannschaften aus der Vorsaison, regelst dabei Auf- und Abstieg und probierst aus, was der Schalter „Schützen mit übernehmen“ bewirkt. |

Das ist der **zweite Meldeweg** neben Übung 4: Dort melden die Sportleiter ihre Mannschaften in den Pool und der Ligaleiter
schreibt sie ein. Hier übernimmt der Ligaleiter die Mannschaften der Vorsaison **selbst** — bei allen Ligen außer der
untersten ist das der Standard.

## Ausgangszustand

```bash
./training/gruppen.sh reset 4b
```

- Die aktuelle Veranstaltung „Trainingsliga Recurve <Jahr>“ (Größe 4, Phase **Geplant**) ist leer: **0 / 4 Teams**,
  auch der Pool ist leer.
- Es gibt zwei weitere Ligen: die **Trainings-Oberliga Recurve** (Liga darüber) und die **Trainings-Unterliga Recurve**
  (Liga darunter). Alle drei Ligen haben eine **abgeschlossene Vorjahressaison** mit vier Mannschaften (Kader 4–5 Schützen)
  und fertiger Tabelle.
- Der Ligaleiter ist für alle drei Ligen verantwortlich, damit er die Mannschaften sehen darf.

Tabellen der Vorsaison:

| Platz | Liga darüber (Oberliga) | Eigene Liga | Liga darunter (Unterliga) |
|---|---|---|---|
| 1 | Bogensportclub Musterstadt | SC Demobogen | **ASV Feldmark** |
| 2 | TSV Schulungsfeld | **SV Trainingsheim** | SC Talblick |
| 3 | ASV Probelauf | **BSC Übungsplatz** | BSV Flussaue |
| 4 | **TSV Gipfelstürmer** | Schützenverein Lehrgang | SG Waldrand |

Fett = wird in der Übung übernommen. Die Plätze ergeben sich aus den fest vorgegebenen Ergebnissen (in jeder Liga
dieselbe Tabelle).

## Material

Für die Teilnehmer steht die Regel für diese Übung im Arbeitsheft (Tabelle „Wer soll in die neue Saison?“): Der Erste der
eigenen Liga steigt auf, der Letzte steigt ab, aus der Oberliga kommt der Letzte (Absteiger) herunter, aus der Unterliga
der Erste (Aufsteiger) herauf.

## Aufgabe

1. Öffne **Verwaltung → Veranstaltungen → Bearbeiten** der aktuellen Veranstaltung. Unter **Gemeldete Mannschaften**
   steht „0 / 4 Teams gemeldet“.
2. Klicke **Aus Vorjahr übernehmen**. Sieh dir die drei Abschnitte an: **Liga darüber – Abstiegskandidaten**, **Eigene Liga –
   Bestandsmannschaften**, **Liga darunter – Aufstiegskandidaten**. Die Zahl vor dem Namen ist der Platz der Vorsaison.
3. **Runde 1 (ohne Schützen):** Wähle bei der eigenen Liga **SV Trainingsheim** (Platz 2) und **BSC Übungsplatz** (Platz 3),
   lass den Schalter **Schützen mit übernehmen** ausgeschaltet und bestätige mit **Übernehmen**.
4. Prüfe **Gemeldete Mannschaften**: „2 / 4 Teams gemeldet“, Spalte **Mitglieder** zeigt 0 und 0.
5. **Runde 2 (mit Schützen):** Öffne **Aus Vorjahr übernehmen** erneut, schalte **Schützen mit übernehmen** ein und wähle
   **TSV Gipfelstürmer** (Absteiger, Liga darüber, Platz 4) und **ASV Feldmark** (Aufsteiger, Liga darunter, Platz 1).
   Beachte die Anzeige „2 / 2 freie Plätze ausgewählt“.
6. Prüfe wieder: „4 / 4 Teams gemeldet“, Mitglieder **4** (TSV Gipfelstürmer) und **5** (ASV Feldmark).
7. Besprecht: Wann lässt man den Schalter aus, wann ein? Was unterscheidet diesen Weg vom Pool-Weg?

## Kontrolle

- „4 / 4 Teams gemeldet“: SV Trainingsheim, BSC Übungsplatz, TSV Gipfelstürmer, ASV Feldmark.
- Mitglieder: 0, 0, 4 und 5.
- Die Teilnehmer können erklären, wann sie Mannschaften aus dem Vorjahr übernehmen und wann sie über den Pool kommen.

## Trainer-Hinweise

- **Schalter „Schützen mit übernehmen“:**
  - *Aus*: Die Mannschaft wird ohne Kader angelegt, der Sportleiter ordnet die Schützen neu zu. Sinnvoll, wenn sich die
    Besetzung jedes Jahr ändert.
  - *Ein*: Kader und **Rückennummern werden 1:1 kopiert**, vorhandene Mitglieder der Zielmannschaft werden ersetzt. Sinnvoll,
    wenn die Besetzung bleiben soll (die Rückennummern sind oft schon gedruckt).
- **Zweiter Schalter „Mannschaften aus gleichem Sportjahr übernehmen (Ligen darunter)“:** zeigt nur die Liga darunter im
  *selben* Sportjahr (nicht die Vorsaison) und schaltet „Schützen mit übernehmen“ automatisch ein. Dafür ist im Seed
  **nichts vorbereitet**, bitte nur erklären.
- **Regeln im Dialog:**
  - „Liga darüber“ zeigt standardmäßig die **letzten** vier (Abstiegskandidaten), „Liga darunter“ die **ersten** vier
    (Aufstiegskandidaten); mit „Alle anzeigen“ klappt man die ganze Tabelle auf. Bei mehreren Ligen darunter gibt es Reiter.
  - Man kann nie mehr Mannschaften wählen, als in der Veranstaltung noch Plätze frei sind.
  - Sichtbar sind nur Mannschaften von Vereinen der eigenen Region.
  - Gibt es für den Verein im aktuellen Sportjahr schon eine Mannschaft im Pool, wird sie genutzt; sonst legt die App eine
    neue an.
- Der **Erste der eigenen Liga** (SC Demobogen) und der **Letzte** (Schützenverein Lehrgang) werden in der Übung bewusst
  *nicht* übernommen: Sie wechseln die Liga und würden dort gemeldet.
- Im Vergleich zu Übung 4 werden die Sportleiter hier **nicht aktiv**. Sie müssen den Kader gegebenenfalls nachpflegen (wenn
  die Schützen nicht mit übernommen wurden).
- Hilfeartikel: [Veranstaltung bearbeiten](/hilfe/veranstaltungbearbeiten).
