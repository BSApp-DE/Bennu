# Schulung — Ablauf, Vorbereitung, Übungen

Dieser Ordner enthält alles für die Schulung der Liga-App: pro Gruppe eine eigene Instanz,
nach jedem Vortragsblock eine Übung. Zielgruppe sind Ligaleiter, die auch die Sicht der
Sportleiter und Ausrichter kennenlernen, um ihren Sportleitern helfen zu können.

```
training/
  README.md                 diese Datei
  gruppen.sh                Instanzen starten, zurücksetzen, stoppen (Bash, Ubuntu)
  uebungen/                 Trainer: eine Datei pro Übung (Ausgangszustand, Hinweise, Lösungen)
  teilnehmer/               Teilnehmer: Arbeitsheft (PDF), Blatt je Übung, Schusszettel, Meldezettel
  werkzeuge/                Playwright-Skript, das den Schusszettel im Original-Layout der App erzeugt
```

## Vorbereitung (einmalig, ca. 10 Minuten)

1. `.env` im Repo-Root anlegen (`cp .env.example .env`) und mindestens setzen:
   - `SECRET_KEY=…` (beliebig, lang)
   - `TRAINING_PASSWORD=…` (Passwort der drei Demo-User, in allen Gruppen gleich)
2. Port-Freigabe, falls eine Firewall läuft (4 Gruppen = Port 8001–8004):
   `sudo ufw allow 8001:8004/tcp`
3. Material ausdrucken (je einmal pro Gruppe bzw. Teilnehmer):
   - `teilnehmer/arbeitsheft.pdf` — alle Übungen, ein Blatt je Übung
   - `teilnehmer/schusszettel-uebung6.pdf` (2 Seiten)
   - `teilnehmer/meldezettel-uebung7.pdf`
   Das Lösungsblatt `uebungen/loesung-uebung6.md` bleibt beim Trainer.

## Am Schulungstag

```bash
./training/gruppen.sh start 4      # baut das Image, startet Gruppe 1–4 (Port 8001–8004)
./training/gruppen.sh reset 1      # alle Gruppen auf den Zustand VOR Übung 1
./training/gruppen.sh status       # URLs der Gruppen (zum Aufschreiben/Verteilen)
./training/gruppen.sh logins       # Zugangsdaten zum Austeilen
```

Vor **jeder** Übung setzt du alle Gruppen auf den Ausgangszustand zurück:

```bash
./training/gruppen.sh reset <Übungsnummer>       # alle Gruppen
./training/gruppen.sh reset <Übungsnummer> 3     # nur Gruppe 3 (z. B. für Nachzügler)
```

Der Reset löscht alle fachlichen Daten und baut den Zustand vor der Übung neu auf — so
startet jede Gruppe mit denselben Daten, auch wenn eine Übung vorher nicht geklappt hat.
Die Demo-User bleiben bestehen: Teilnehmer bleiben eingeloggt, müssen aber die Seite
neu laden (F5).

Nach der Schulung: `./training/gruppen.sh stop`.

### Zugänge

| Rolle | Benutzername | Hinweis |
|---|---|---|
| Ligaleiter | `training_ligaleiter` | Verantwortlich für die „Trainingsliga Recurve“ |
| Sportleiter | `training_sportleiter` | Gehört zum Verein „SV Trainingsheim“ |
| Ausrichter | `training_ausrichter` | Gehört zum Verein „SV Trainingsheim“, richtet Tag 1 aus |

Passwort: der Wert von `TRAINING_PASSWORD`. Es gibt keine MFA.

## Übersicht der Übungen

| # | Übung | Rolle | Dauer | Datei |
|---|---|---|---|---|
| 1 | Orientierung: Menü, Hilfe, öffentliche Seiten | Ligaleiter, Sportleiter | 10 Min. | [01](uebungen/01-orientierung.md) |
| 2 | Verein und Schützen verwalten | Sportleiter | 10 Min. | [02](uebungen/02-verein-und-schuetzen.md) |
| 3 | Liga pflegen, Veranstaltung aufsetzen | Ligaleiter | 15 Min. | [03](uebungen/03-veranstaltung-aufsetzen.md) |
| 4 | Mannschaften melden und einschreiben (Pool) | Sportleiter, Ligaleiter | 15 Min. | [04](uebungen/04-mannschaften-melden.md) |
| 4b | Mannschaften aus dem Vorjahr übernehmen (Auf- und Abstieg) | Ligaleiter | 20 Min. | [04b](uebungen/04b-mannschaften-vorjahr.md) |
| 5 | Wettkampftag vorbereiten | Ligaleiter | 15 Min. | [05](uebungen/05-wettkampftag-vorbereiten.md) |
| 6 | Ergebnisse per Schusszettel eingeben | Ausrichter | 15 Min. | [06](uebungen/06-ergebnisse-eingeben.md) |
| 7 | Nachmeldung am Wettkampftag | Ausrichter, Ligaleiter | 10 Min. | [07](uebungen/07-nachmeldung.md) |
| 8 | Tabelle und Auswertung (inkl. Stern/Vorteil) | Ligaleiter | 15 Min. | [08](uebungen/08-tabelle-auswertung.md) |
| Demo | Externe Scoring-App (nur Trainer zeigt) | Trainer | 5–10 Min. | [Demo](uebungen/demo-externe-app.md) |

Die Übungen bauen fachlich aufeinander auf, **technisch aber nicht**: jede hat ihren
eigenen Reset-Zustand. Übung 4b ist der zweite Meldeweg (statt Pool: Vorjahr übernehmen) und hat einen eigenen Zustand mit Liga
darüber, Liga darunter und abgeschlossenen Vorjahressaisons.

### Zeitplan-Vorschlag (ca. 5,5 Stunden)

| Zeit | Block |
|---|---|
| 0:00 | Begrüßung, Gruppen bilden, Zugänge verteilen (`logins`, `status`) |
| 0:20 | Vortrag: Rollen, Menüführung, Hilfe → **Übung 1** |
| 0:50 | Vortrag: Vereine und Mitglieder → **Übung 2** |
| 1:20 | Pause |
| 1:35 | Vortrag: Ligen, Veranstaltungen, Phasen → **Übung 3** |
| 2:10 | Vortrag: Mannschaftsmeldung über den Pool → **Übung 4** |
| 2:45 | Vortrag: Vorjahr übernehmen, Auf- und Abstieg → **Übung 4b** |
| 3:20 | Pause |
| 3:35 | Vortrag: Wettkampftag, Spielplan → **Übung 5** |
| 4:05 | Vortrag: Schusszettel, Ergebnisse → **Übung 6** |
| 4:40 | Vortrag: Nachmeldung → **Übung 7** |
| 5:05 | Vortrag: Tabelle, Statistiken, Abschluss → **Übung 8** |
| 5:35 | Demo externe App, DSGVO-Löschung (nur Vortrag), Fragen |

Plane pro Übung zusätzlich 5 Minuten Besprechung (Kontrollfragen) und Reset ein. Ist die
Zeit knapp, entfällt Übung 1 oder 8 zuerst; Übung 4b lässt sich als Vorführung am Beamer halten.

## Hinweise für den Trainer

- **Zeitfenster des Ausrichters:** Der Seed legt Tag 1 auf den heutigen Tag. Ein Ausrichter
  darf nur ±1 Tag um das Datum schreiben (Schusszettel, Nachmeldung). Läuft eine Instanz
  über mehrere Tage, vor der Schulung einmal `reset` ausführen.
- **Mannschaftsgröße:** Die Liga hat 4 Mannschaften (Ligagröße 4 → 6 Runden mit je 2
  Begegnungen). Kader sind 4–5 Schützen, je Begegnung treten 3 an.
- **Ergebnisse:** Alle Pfeilwerte sind fest vorgegeben (`teilnehmer/schusszettel-uebung6.pdf`).
  Die Seeds für Übung 7 und 8 schreiben dieselben Werte, deshalb passt das Ergebnis der
  Teilnehmer zur Tabelle der nächsten Übung. Erwartete Werte: [loesung-uebung6.md](uebungen/loesung-uebung6.md).
- **Daten sind nicht persistent:** Ein `docker compose down` oder Neustart verwirft die
  SQLite-Datenbank (gewollt). Danach `reset <n>` ausführen.
- **Hochgeladene Dateien** (Logos, Fotos) bleiben nach einem Reset im Container liegen,
  tauchen aber nirgends mehr auf. `gruppen.sh stop` räumt sie weg.

## Material neu erzeugen

Ändert sich der Seed (z. B. Namen, Pfeilwerte), müssen die PDFs neu erzeugt werden:

```bash
cd backend
python manage.py training_pdfs          # schreibt nach ../training/teilnehmer und ../training/uebungen
```

Das Kommando braucht eine Systemschrift mit Umlauten (Arial oder DejaVu Sans). Es erzeugt
Arbeitsheft, Teilnehmerblätter, Meldezettel (Übung 7) und die Lösung. Es nutzt dieselben Daten
wie `seed_training_uebung`, die Papierzettel passen also immer zum Seed.

### Schusszettel (Übung 6) neu erzeugen

Der Schusszettel ist **der echte Druck der App** (Original-Layout, mit eingetragenen Pfeilwerten),
nicht von uns nachgebaut. Ändern sich Seed oder Vorlage, erzeugst du ihn so neu — gegen eine
Wegwerf-Datenbank, denn der Seed löscht alle Daten:

```bash
python manage.py seed_training_uebung 6        # Zustand vor Übung 6
cd backend && python manage.py training_pdfs   # schreibt werkzeuge/schusszettel-daten.json
cd .. && TRAINING_PASSWORD=... node training/werkzeuge/schusszettel-exportieren.cjs
```

Das Skript trägt Match 1 (Begegnung #1 und #2) per Playwright ein und lädt den Druck über
„Druckdaten → Schusszettel“ herunter. Heraus kommt ein PDF mit allen 12 Begegnungen; für die
Übung brauchst du nur die **Seiten 1 und 2** (in `teilnehmer/schusszettel-uebung6.pdf`). Details
und Voraussetzungen stehen im Kopf der Datei.

## Technik im Überblick

- `docker-compose.training.yml` startet eine schlanke Instanz (SQLite, kein Redis/Worker).
  `gruppen.sh` startet sie mehrfach mit unterschiedlichem Projektnamen und Port.
- `python manage.py seed_training_uebung <1-8|4b>` löscht alle fachlichen Daten und baut den
  Zustand vor der Übung auf (`backend/vereinsverwaltung/management/commands/`). Es läuft
  nur mit `DEBUG=True` (in der Trainings-Compose gesetzt).
- Manuell ohne Skript: `docker compose -p gruppe1 -f docker-compose.training.yml exec app python manage.py seed_training_uebung 4`
