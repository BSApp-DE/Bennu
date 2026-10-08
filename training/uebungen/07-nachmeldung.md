# Übung 7 — Nachmeldung am Wettkampftag

| | |
|---|---|
| **Rolle** | Teil A: Ausrichter (`training_ausrichter`), Teil B: Ligaleiter (`training_ligaleiter`) |
| **Dauer** | 10 Minuten |
| **Ziel** | Du meldest am Wettkampftag einen neuen Schützen nach und prüfst, wer darüber informiert wird. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 7
```

Veranstaltung in der Phase **Laufend**, Tag 1 ist heute. Die Matches 1 bis 3 sind
ausgewertet. Der Kader von „Schützenverein Lehrgang“ hat 4 Schützen.

## Material

`material/nachmeldung-uebung7.pdf` (ausdrucken) — der Meldezettel:

| Feld | Wert |
|---|---|
| Verein / Mannschaft | Schützenverein Lehrgang (Nr. 1) |
| Name | Mira Brandt |
| Geburtsjahr | 1992 |
| Nationalität | DE |
| Mitgliedsnummer (Teil, den Du eintippst) | `-06` |
| Beitrittsdatum | heute |
| Rückennummer | 5 |

## Aufgabe

### Teil A — als Ausrichter

1. Melde Dich als `training_ausrichter` an, öffne **Durchführung → Tag 1**.
2. Klicke im Bereich **Nachmeldung** auf **Schütze nachmelden**. Wähle die Mannschaft **Schützenverein Lehrgang 1**.
3. Wähle **Neues Mitglied anlegen**, trage die Daten vom Meldezettel ein und speichere die
   Nachmeldung. Rückennummer ist vorbelegt (5).
   - Warum darfst Du als Ausrichter einen Schützen eines *fremden* Vereins anlegen? (Nur am
     Wettkampftag, im Zeitfenster ±1 Tag.)
4. Öffne die **Lizenzen**- und **Rückennummern**-PDFs neu. Ist Mira Brandt jetzt enthalten?
5. **Bonus:** Versuche über die Mannschaftsverwaltung einen bestehenden Schützen aus dieser
   Mannschaft zu entfernen. Was meldet das System? (In Phase Laufend ist die Aufstellung
   gesperrt, neue Schützen lassen sich aber weiterhin nachmelden.)

### Teil B — als Ligaleiter

6. Melde Dich als `training_ligaleiter` an und öffne **Nachrichten**.
   - Welche Nachricht liegt dort? Erwartet: eine System-Nachricht (ohne Absender) mit dem
     Betreff „Nachmeldung: Schützenverein Lehrgang (Mannschaft 1)“ und dem Namen des
     nachgemeldeten Schützen.
7. Öffne **Verwaltung → Veranstaltungen → Bearbeiten → Gemeldete Mannschaften** und prüfe
   den Kader der Mannschaft: Ist Mira Brandt dort aufgeführt?

## Kontrolle

- Mira Brandt gehört zur Mannschaft „Schützenverein Lehrgang“ mit Rückennummer 5.
- Der Ligaleiter hat eine automatische Nachricht zur Nachmeldung erhalten.
- Du kannst erklären, warum die Nachmeldung in der laufenden Veranstaltung möglich ist,
  das Entfernen von Schützen aber nicht.

## Trainer-Hinweise

- Neben „Neues Mitglied anlegen“ gibt es **Vorhandenes Mitglied**: Das fünfte Mitglied des
  Vereins (`TRAIN003-05`) ist bereits angelegt, aber nicht in der Mannschaft. Gruppen, die
  schnell sind, können das als Zusatzübung nachmelden.
- Die Mitgliedsnummer ist systemweit eindeutig. `-06` ist frei, weil der Seed für jeden
  Verein nur `-01` bis `-05` anlegt.
- Nachmeldungen sind bis zur Phase **Abgeschlossen** möglich (danach 409).
- Hilfeartikel: [Wettkampftag durchführen — Nachmeldung](/hilfe/durchfuehrungtag),
  [Mannschaftsverwaltung](/hilfe/mannschaftverwalten).
