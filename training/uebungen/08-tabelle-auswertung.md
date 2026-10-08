# Übung 8 — Tabelle und Auswertung

> **Trainer-Unterlage.** Das Blatt für die Teilnehmer (ohne Technik und Befehle) ist [../teilnehmer/uebung-8.md](../teilnehmer/uebung-8.md).

| | |
|---|---|
| **Rolle** | Ligaleiter (`training_ligaleiter`), danach die öffentliche Sicht ohne Anmeldung |
| **Dauer** | 15 Minuten |
| **Ziel** | Du liest Tabelle und Ergebnisse, entscheidest einen Gleichstand mit dem Stern (Vorteil), prüfst die Statistiken und weißt, wie die Veranstaltung abgeschlossen wird. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 8
```

Veranstaltung in der Phase **Laufend**, **alle 6 Matches von Tag 1** sind ausgewertet.
Tag 2 hat bewusst keinen Spielplan (nicht Teil der Schulung).

**Besonderheit:** SV Trainingsheim und BSC Übungsplatz liegen auf Platz 2 und 3 in Matchpunkten **und** Satzpunkt-Differenz
gleichauf. Deshalb erscheint bei beiden der **Stern** (manueller Vorteil).

## Aufgabe

1. **Tabelle lesen:** Öffne **Durchführung → Tag 1**.
   - Welche Mannschaft führt, wie viele Matchpunkte hat sie, wie ist die Satzpunkt-Differenz?
   - Was bedeutet die Angabe in Klammern hinter den Matchpunkten (z. B. „9 (9:3)“)? (Gewonnene :
     verlorene Matchpunkte.)
2. **Gleichstand und Stern:** Bei SV Trainingsheim und BSC Übungsplatz steht rechts ein **Stern**.
   - Was haben die beiden Mannschaften gemeinsam? (Gleiche Matchpunkte und gleiche Satzpunkt-Differenz.)
   - Wer steht vorne, wenn niemand den Stern setzt? (SV Trainingsheim — der direkte Vergleich steht 2 : 2, dann
     entscheidet die Startposition.)
3. **Stern setzen:** Klicke den Stern bei **BSC Übungsplatz**. Der Stern wird gefüllt, die Mannschaft rückt auf Platz 2.
   Entferne den Stern danach wieder (erneut klicken), damit die Tabelle wieder dem Ausgangszustand entspricht.
4. **Öffentliche Tabelle:** Öffne in einem privaten Fenster (ohne Anmeldung) die
   Ligaübersicht → „Trainingsliga Recurve“.
   - Vergleiche die Reiter **Tabelle**, **Ergebnisse** und **Statistiken** mit der Tabelle
     aus Schritt 1.
   - Öffne ein Match: Welche Pfeilwerte siehst du je Satz? Wie ist der Schnitt?
5. **Unentschieden:** Eine Begegnung endet **5 : 5** nach Sätzen (Match 6, Begegnung #2). Wie viele Matchpunkte
   bekommt jede Mannschaft dafür?
6. **Abschluss (nur ansehen):** Öffne die Veranstaltung zum Bearbeiten und lies die
   Bestätigungsabfrage zum Phasenwechsel auf **Abgeschlossen**. Was ändert sich danach
   (Formular gesperrt, keine Nachmeldung, kein Löschen)? **Bestätige nicht**, wenn du
   danach noch Tag 2 üben willst — ein Rückschritt ist für Ligaleiter nicht möglich.

## Kontrolle

Erwartete Tabelle nach allen 6 Matches von Tag 1 (ohne gesetzten Stern):

| Platz | Mannschaft | Matchpunkte | Satzpunkt-Differenz | Stern |
|---|---|---|---|---|
| 1 | SC Demobogen | 9 | +12 | — |
| 2 | SV Trainingsheim | 6 | −2 | ☆ |
| 3 | BSC Übungsplatz | 6 | −2 | ☆ |
| 4 | Schützenverein Lehrgang | 3 | −8 | — |

Mit gesetztem Stern bei BSC Übungsplatz steht diese Mannschaft auf Platz 2 und SV Trainingsheim auf Platz 3. Die öffentliche
Tabelle zeigt (ohne Stern) dieselben Werte.

## Trainer-Hinweise

- **Der Stern (Vorteil):**
  - Er erscheint nur bei Mannschaften, die mit einem Tabellennachbarn in **Matchpunkten und Satzpunkt-Differenz** gleichauf
    liegen. Sehen und setzen dürfen ihn Ligaleiter (und der Ausrichter im Zeitfenster ±1 Tag), Sportleiter nicht.
  - Er ist eine **manuelle Entscheidung**, z. B. nach Stechen, Losentscheid oder direktem Vergleich (so steht es im
    Tooltip des gefüllten Sterns). Das Programm legt bewusst nicht fest, wie entschieden wird — das Regelwerk liegt bei den
    Verantwortlichen.
  - Reihenfolge der App bei Gleichstand: Matchpunkte → Satzpunkt-Differenz → **Stern** → direkter Vergleich → Startposition.
  - Der Vorteil gilt nur für den **jeweiligen Wettkampftag** (nicht dauerhaft) und lässt sich wieder entfernen.
- **Öffentliche Tabelle:** Sie berechnet den Stand im Kontext des **letzten** Wettkampftags (hier Tag 2) und zeigt den Stern
  von Tag 1 daher **nicht** an, auch nicht unter „Stand nach Tag 1“. Darum die Reihenfolge der Übung: Stern setzen und
  wieder entfernen, *dann* die öffentliche Tabelle vergleichen. Falls ein Teilnehmer fragt, warum der Stern öffentlich fehlt:
  Das ist das aktuelle Verhalten der App (Rückfrage an die Entwicklung offen).
- Pfeilwerte und Ergebnisse sind fest vorgegeben (`_training_daten.py`), die Tabelle ist daher bei jeder Gruppe identisch.
  Der Gleichstand entsteht, weil Match 4, Begegnung #1 (SC Demobogen – SV Trainingsheim) 6 : 4 endet; Match 1 bis 3
  (Übung 6 und 7) sind davon nicht betroffen.
- Eine Begegnung endet 5:5 (Match 6 Begegnung #2) — Anlass, kurz den Punkteschlüssel zu wiederholen: Satzsieg 2,
  Gleichstand 1; 6 Satzpunkte gewinnen das Match (2 Matchpunkte); 5:5 = je 1 Matchpunkt.
- Die DSGVO-Löschung eines Schützen (zweistufig: anonymisieren, dann vollständig
  anonymisieren) zeigst du nur im Vortrag.
- Hilfeartikel: [Wettkampftag durchführen](/hilfe/durchfuehrungtag),
  [Die Ligaübersicht](/hilfe/ligauebersicht), [Liga-Detailansicht](/hilfe/ligadetailansicht),
  [Vereinsdetails](/hilfe/vereinsdetails).
