# Übung 5 — Wettkampftag vorbereiten

> **Trainer-Unterlage.** Das Blatt für die Teilnehmer (ohne Technik und Befehle) ist [../teilnehmer/uebung-5.md](../teilnehmer/uebung-5.md).

| | |
|---|---|
| **Rolle** | Ligaleiter (`training_ligaleiter`) |
| **Dauer** | 15 Minuten |
| **Ziel** | Du startest die Veranstaltung, legst die Startaufstellung fest, erzeugst den Spielplan und öffnest die Unterlagen. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 5
```

Die Veranstaltung ist in der Phase **Geplant**. Alle vier Mannschaften (je 4–5 Schützen)
sind zugeordnet. Tag 1 ist heute. Es gibt noch keine Startaufstellung und keinen Spielplan.

## Aufgabe

1. **Phase umschalten:** Öffne **Verwaltung → Veranstaltungen → Bearbeiten** und schalte
   die Phase über die Schaltfläche **Laufend** im Bereich **Phase** um. Lies die Bestätigungsabfrage genau,
   bevor du bestätigst.
   - Was ist ab jetzt gesperrt? Was ist weiterhin möglich?
   - Warum gibt es keinen Rückschritt?
2. **Durchführung öffnen:** Öffne **Durchführung**. Welche Wettkampftage siehst du, und mit
   welchem Spielplan-Status (z. B. „Kein Spielplan“)? Öffne Tag 1 über den blauen Button **Durchführung** (Play-Symbol).
3. **Startaufstellung festlegen:** Ordne die vier Mannschaften per Drag & Drop so, dass **SC
   Demobogen** auf Platz 1 steht, und speichere mit **Startaufstellung speichern**. Sie legt fest, welche
   Mannschaft in welche Position des Spielplans einsortiert wird.
4. **Spielplan erstellen:** Klicke den grünen Button **Spielplan erstellen**.
   - Wie viele Matches und Begegnungen entstehen? (Liga mit 4 Mannschaften: **Match 1 bis 6**
     mit je 2 Begegnungen **#1** und **#2**.)
   - Wer spielt in Match 1 gegen wen?
5. **Druckdaten:** Öffne unter **Druckdaten** diese PDFs und sieh dir jedes kurz an:
   Schusszettel, Setzliste, Bogenkontrollliste, Meldezettel, Lizenzen, Rückennummern.
   - Das Erzeugen des Schusszettels kann einen Moment dauern. Warum?
6. **Beamer-Ansicht:** Öffne die **Beamer-Ansicht** in einem neuen Tab. Was zeigt sie?
7. **Tabelle prüfen:** Wie sieht die Ligatabelle jetzt aus (noch keine Ergebnisse)?

## Kontrolle

- Veranstaltung steht auf **Laufend**, Tag 1 hat 12 Begegnungen (6 Matches × 2).
- Du hast die Schusszettel (PDF) geöffnet.
- Du kannst erklären, wer den Spielplan erstellt (Ligaleiter) und wer später die Ergebnisse
  einträgt (Ausrichter).

## Trainer-Hinweise

- **Wichtig:** Der Ausrichter kann weder die Startaufstellung ändern noch den Spielplan
  erstellen — das bleibt beim Ligaleiter. Übung 6 setzt voraus, dass er das vorher getan hat.
- Die Reihenfolge der Startaufstellung ist hier beliebig. Vor Übung 6 normiert der Reset
  sie wieder, damit die Papier-Schusszettel zu den Begegnungen passen.
- Ein bereits erstellter Spielplan lässt sich löschen — dabei gehen alle Ergebnisse dieses
  Tages unwiderruflich verloren (Hinweis im Vortrag).
- Hilfeartikel: [Durchführung](/hilfe/durchfuehrung),
  [Wettkampftag durchführen](/hilfe/durchfuehrungtag),
  [Wettkampftag: Planung bis Durchführung](/hilfe/arbeitsablaeufe/wettkampftag-planung-durchfuehrung).
