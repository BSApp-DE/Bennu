# Übung 3 — Liga pflegen und Veranstaltung aufsetzen

> **Trainer-Unterlage.** Das Blatt für die Teilnehmer (ohne Technik und Befehle) ist [../teilnehmer/uebung-3.md](../teilnehmer/uebung-3.md).

| | |
|---|---|
| **Rolle** | Ligaleiter (`training_ligaleiter`) |
| **Dauer** | 15 Minuten |
| **Ziel** | Du legst eine Veranstaltung mit zwei Wettkampftagen an und trägst die Ausrichter ein. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 3
```

Die Liga „Trainingsliga Recurve“ existiert, es gibt noch **keine** Veranstaltung. Das
aktuelle Sportjahr ist das laufende Kalenderjahr.

## Material

**Veranstaltung**

| Feld | Wert |
|---|---|
| Bezeichnung | `Trainingsliga Recurve <Jahr> (Übung)` |
| Liga | Trainingsliga Recurve |
| Sportjahr | aktuelles Jahr |
| Meldedeadline | heute minus 7 Tage |
| Mannschaftsgröße | 4 |
| Startgeld pro Wettkampftag | 20 € |

**Wettkampftage**

| Tag | Datum | Ort | Beginn | Ausrichter |
|---|---|---|---|---|
| 1 | heute | SV Trainingsheim, Schützenstraße 1, 12345 | 10:00 | SV Trainingsheim |
| 2 | heute + 14 Tage | BSC Übungsplatz, Schützenstraße 2, 12345 | 10:00 | BSC Übungsplatz |

## Aufgabe

1. **Liga pflegen:** Öffne **Verwaltung → Ligen** und bearbeite „Trainingsliga Recurve“.
   Ergänze die Beschreibung um einen Satz Deiner Wahl und speichere.
   - Der **Modus** (Satzsystem/KO-System) ist änderbar, solange es keine Veranstaltung gibt.
     Lasse ihn auf *Satzsystem*.
2. **Veranstaltung anlegen:** Öffne **Verwaltung → Veranstaltungen** und lege die
   Veranstaltung aus dem Material an.
3. **Wettkampftage anlegen:** Öffne die Veranstaltung zum Bearbeiten und füge die zwei
   Wettkampftage hinzu. Vergiss die **Ausrichter** nicht.
4. **Phase prüfen:** Welche Phase hat die Veranstaltung? Lies den Hinweistext der
   Phasen-Schaltfläche — **schalte die Phase noch nicht um**.
5. **Kontrolle in der Liste:** Zurück in der Veranstaltungsübersicht — ist die Veranstaltung
   mit Sportjahr und Größe sichtbar?

## Kontrolle

- Veranstaltung mit Größe 4, zwei Wettkampftagen und eingetragenen Ausrichtern.
- Phase steht auf **Geplant**.
- Du kannst erklären, was passiert, wenn der Ausrichter fehlt (niemand kann den Tag
  durchführen) und warum ein Phasenrückschritt nicht möglich ist.

## Trainer-Hinweise

- Das Häkchen **Ausrichter ist für die Durchführung berechtigt** nur kurz erwähnen
  (Verein ist nur Austragungsort, Ligaleiter führt durch).
- Die Veranstaltung dieser Übung wird beim nächsten Reset ersetzt; sie ist reines Training.
- Hilfeartikel: [Verwaltung: Ligen](/hilfe/verwaltungligen), [Liga bearbeiten](/hilfe/ligabearbeiten),
  [Veranstaltung bearbeiten](/hilfe/veranstaltungbearbeiten),
  [Veranstaltung aufsetzen](/hilfe/arbeitsablaeufe/veranstaltung-aufsetzen).
