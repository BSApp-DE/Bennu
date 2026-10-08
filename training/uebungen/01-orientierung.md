# Übung 1 — Orientierung: Menü, Hilfe, öffentliche Seiten

> **Trainer-Unterlage.** Das Blatt für die Teilnehmer (ohne Technik und Befehle) ist [../teilnehmer/uebung-1.md](../teilnehmer/uebung-1.md).

| | |
|---|---|
| **Rolle** | erst Ligaleiter (`training_ligaleiter`), dann Sportleiter (`training_sportleiter`) |
| **Dauer** | 10 Minuten |
| **Ziel** | Du findest dich in der App zurecht, kennst die öffentliche Sicht und weißt, wo die Hilfe liegt. |

## Ausgangszustand

```bash
./training/gruppen.sh reset 1
```

Region „Trainingsregion“, Liga „Trainingsliga Recurve“, 7 Vereine mit je 5 Schützen. Noch
keine Veranstaltung und keine Mannschaft.

## Aufgabe

1. **Öffentliche Sicht (ohne Anmeldung):** Öffne die Adresse deiner Gruppe.
   - Was steht im Hinweis-Widget auf der Startseite?
   - Öffne **Ligaübersicht** → Region → „Trainingsliga Recurve“. Welche Reiter gibt es? Warum
     sind Tabelle und Ergebnisse noch leer?
   - Öffne **Vereine** → „SV Trainingsheim“. Welche Schützen gehören zum Verein?
2. **Anmelden als Ligaleiter:** `training_ligaleiter` mit dem Gruppenpasswort.
   - Welche Punkte siehst du in der Menüleiste und im Benutzermenü (oben rechts)?
   - Öffne **Verwaltung**. Welche Kacheln gibt es? Notiere die Bereiche.
   - Öffne **Durchführung**. Warum ist die Liste leer?
3. **Profil und Sprache:** Öffne dein Profil. Wechsle die Sprache (DE | EN) und wieder zurück.
4. **Hilfe:** Öffne **Hilfe** im Benutzermenü.
   - Finde den Arbeitsablauf „Veranstaltung aufsetzen“.
   - Öffne eine Seite der Verwaltung und klicke das Hilfe-Symbol (Fragezeichen). Welcher
     Artikel öffnet sich?
5. **Rollenwechsel:** Melde dich ab und als `training_sportleiter` wieder an.
   - Vergleiche die Kacheln unter **Verwaltung** mit denen des Ligaleiters. (Der Sportleiter
     sieht nur *Vereine*, *Vereinsmitglieder* und *Mannschaften*.)
   - In der Menüleiste fehlt außerdem **Durchführung**. Was fehlt noch? Warum?

## Kontrolle

- Du kannst erklären, was die Rollen Ligaleiter, Sportleiter und Ausrichter sehen und
  nicht sehen.
- Du hast den Hilfe-Bereich gefunden und den kontextsensitiven Hilfe-Link benutzt.

## Trainer-Hinweise

- Zum Einstieg lohnt der Vergleich Ligaleiter ↔ Sportleiter: Sportleiter pflegen nur den
  eigenen Verein, dessen Mitglieder und Mannschaften; Ligen, Veranstaltungen und
  Druckvorlagen verwaltet der Ligaleiter. Der Sportleiter sieht nur den Bereich
  Vereinsverwaltung (Vereine, Vereinsmitglieder, Mannschaften) und keine Durchführung.
- „Durchführung“ ist leer, solange keine Veranstaltung in der Phase **Laufend** existiert.
- Hilfeartikel: [Startbildschirm](/hilfe/startbildschirm), [Verwaltung](/hilfe/verwaltung),
  [Profil](/hilfe/profile).
