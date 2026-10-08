# Übung 2 — Verein und Schützen verwalten

| | |
|---|---|
| **Rolle** | Sportleiter (`training_sportleiter`) — Verein „SV Trainingsheim“ |
| **Dauer** | 10 Minuten |
| **Ziel** | Du pflegst die Mitglieder Deines Vereins, so wie Deine Sportleiter es täglich tun. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 2
```

Der Verein „SV Trainingsheim“ hat 5 Schützen. Du hast als Sportleiter nur Zugriff auf diesen
Verein.

## Material

Zwei neue Schützen:

| Vorname | Nachname | Geburtsjahr | Nationalität | Mitgliedsnummer | Beitrittsdatum |
|---|---|---|---|---|---|
| Sabine | Voigt | 1988 | DE | `-06` | heute |
| Tom | Lindner | 2001 | DE | `-07` | heute |

> Der Verein-Teil der Mitgliedsnummer (`TRAIN001`) wird automatisch ergänzt, Du tippst nur
> den Rest ein (z. B. `-06`).

## Aufgabe

1. Öffne **Verwaltung → Vereinsmitglieder**. Wie viele Mitglieder siehst Du? Sortiere nach
   Nachname und suche nach „Anna“.
2. Lege mit **Neues Mitglied** beide Schützen aus dem Material an.
3. Bearbeite Sabine Voigt: Ändere das Geburtsjahr auf 1989 und speichere.
   - Wie viele Stellen hat das Feld? Welche Daten werden aus Datenschutzgründen *nicht*
     gespeichert?
4. Lösche Tom Lindner wieder. Er war noch nie in einer Mannschaft — was passiert?
5. Öffne **Verwaltung → Vereine** und den Verein „SV Trainingsheim“. Welche Bereiche gibt
   es (Eckdaten, Logo, Mannschaften, zugeordnete Benutzer)?
6. Prüfe die öffentliche Sicht: **Vereine → SV Trainingsheim**. Ist Sabine Voigt zu sehen?

## Kontrolle

- Sabine Voigt existiert mit Geburtsjahr 1989, Tom Lindner ist verschwunden.
- Du kannst erklären, warum nur das Geburtsjahr erfasst wird und wann ein Mitglied gelöscht
  oder anonymisiert wird.

## Trainer-Hinweise

- Ein Mitglied *ohne* bisherigen Einsatz wird richtig gelöscht. Hatte es einen Einsatz in
  einer Mannschaft, wird es **anonymisiert** statt gelöscht (DSGVO, Ergebnislisten bleiben
  nachvollziehbar) — das zeigst Du nur im Vortrag, Übung 9 entfällt bewusst.
- Mitgliedsnummern sind systemweit eindeutig. `-06` für Sabine ist frei, weil der Seed nur
  `-01` bis `-05` anlegt.
- Hilfeartikel: [Vereinsmitglieder](/hilfe/verwaltungmitglieder),
  [Mitglied bearbeiten](/hilfe/mitgliedbearbeiten), [Verein bearbeiten](/hilfe/vereinbearbeiten).
