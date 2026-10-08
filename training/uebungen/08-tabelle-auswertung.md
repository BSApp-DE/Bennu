# Übung 8 — Tabelle und Auswertung

> **Trainer-Unterlage.** Das Blatt für die Teilnehmer (ohne Technik und Befehle) ist [../teilnehmer/uebung-8.md](../teilnehmer/uebung-8.md).

| | |
|---|---|
| **Rolle** | Ligaleiter (`training_ligaleiter`), danach die öffentliche Sicht ohne Anmeldung |
| **Dauer** | 10 Minuten |
| **Ziel** | Du liest Tabelle und Ergebnisse, prüfst die Statistiken und weißt, wie die Veranstaltung abgeschlossen wird. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 8
```

Veranstaltung in der Phase **Laufend**, **alle 6 Matches von Tag 1** sind ausgewertet.
Tag 2 hat bewusst keinen Spielplan (nicht Teil der Schulung).

## Aufgabe

1. **Tabelle lesen:** Öffne **Durchführung → Tag 1**.
   - Welche Mannschaft führt, wie viele Matchpunkte hat sie, wie ist die Satzpunkt-Differenz?
   - Was bedeutet die Angabe in Klammern hinter den Matchpunkten (z. B. „8 (8:4)“)? (Gewonnene :
     abgegebene Matchpunkte.)
   - Wie ist die Tabelle sortiert, wenn zwei Mannschaften gleich viele Matchpunkte haben?
2. **Öffentliche Tabelle:** Öffne in einem privaten Fenster (ohne Anmeldung) die
   Ligaübersicht → „Trainingsliga Recurve“.
   - Vergleiche die Reiter **Tabelle**, **Ergebnisse** und **Statistiken** mit der Tabelle
     aus Schritt 1.
   - Öffne ein Match: Welche Pfeilwerte siehst Du je Satz? Wie ist der Schnitt?
3. **Verein und Schütze:** Öffne unter **Vereine** den Verein des Tabellenführers. Wo
   findest Du den Schützenschnitt und den Tabellenverlauf?
4. **Unentschieden:** Zwei Begegnungen enden **5 : 5** nach Sätzen. Wie viele Matchpunkte
   bekommt jede Mannschaft dafür?
5. **Abschluss (nur ansehen):** Öffne die Veranstaltung zum Bearbeiten und lies die
   Bestätigungsabfrage zum Phasenwechsel auf **Abgeschlossen**. Was ändert sich danach
   (Formular gesperrt, keine Nachmeldung, kein Löschen)? **Bestätige nicht**, wenn Du
   danach noch Tag 2 üben willst — ein Rückschritt ist für Ligaleiter nicht möglich.

## Kontrolle

Erwartete Tabelle nach allen 6 Matches von Tag 1:

| Platz | Mannschaft | Matchpunkte | Satzpunkt-Differenz |
|---|---|---|---|
| 1 | SC Demobogen | 8 | +10 |
| 2 | SV Trainingsheim | 7 | 0 |
| 3 | BSC Übungsplatz | 6 | −2 |
| 4 | Schützenverein Lehrgang | 3 | −8 |

Die öffentliche Tabelle zeigt dieselben Werte.

## Trainer-Hinweise

- Pfeilwerte und Ergebnisse sind fest vorgegeben (`_training_daten.py`), die Tabelle ist
  daher bei jeder Gruppe identisch.
- Zwei Begegnungen enden 5:5 (Match 4 Begegnung #1, Match 6 Begegnung #2) — Anlass, kurz den
  Punkteschlüssel zu wiederholen: Satzsieg 2, Gleichstand 1; 6 Satzpunkte gewinnen das Match
  (2 Matchpunkte); 5:5 = je 1 Matchpunkt.
- Kommt Zeit übrig: manueller **Vorteil** bei Gleichstand in Matchpunkten und Satzdifferenz
  (hier nicht der Fall, nur im Vortrag erwähnen).
- Die DSGVO-Löschung eines Schützen (zweistufig: anonymisieren, dann vollständig
  anonymisieren) zeigst Du nur im Vortrag.
- Hilfeartikel: [Wettkampftag durchführen](/hilfe/durchfuehrungtag),
  [Die Ligaübersicht](/hilfe/ligauebersicht), [Liga-Detailansicht](/hilfe/ligadetailansicht),
  [Vereinsdetails](/hilfe/vereinsdetails).
