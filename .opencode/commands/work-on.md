---
description: >
  Ticket-gesteuertes Arbeiten. Holt alle Infos zu einem GitHub-Issue, analysiert den
  betroffenen Code, erstellt einen Implementierungsplan, schreibt einen "In Arbeit"-
  Kommentar ins Ticket und begleitet die Umsetzung bis zum Abschluss-Kommentar.
argument-hint: <issue-nummer>
---

Ich möchte an Issue #$ARGUMENTS arbeiten. Führe folgenden Ablauf durch:

---

## Phase 0 — Branch- und Freeze-Prüfung (siehe `CLAUDE.md`, „Release-Freeze & Hotfixes“)

Bevor du irgendetwas änderst: `git fetch origin`, `git branch --show-current`, und für jedes Issue prüfen, ob der Fehler in **Produktion** (`origin/main`) existiert.
- **Bug in Prod** → Hotfix-Flow: Branch `hotfix/<beschreibung>` von `origin/main`, minimal fixen, PR gegen `main`, danach Rück-Merge `origin/main` → `DEV` inkl. Migrations-Prüfung (`makemigrations --check --dry-run`). **Nicht** auf `DEV` fixen, **nie** direkt auf `main`.
- **Nur in `DEV`-Code** → normal auf `DEV`.
- **Feature-Issue** → ausschließlich `DEV`; `main` ist eingefroren, solange der Freeze gilt.
- Unsicher oder Hotfix braucht eine **Migration** → vor der Umsetzung beim User nachfragen (Migrations-Regeln in `CLAUDE.md` beachten).
- Der Plan, den du zur Freigabe vorlegst, nennt den Ziel-Branch ausdrücklich.

---

## Phase 1 — Issue laden

1. `git remote get-url origin` → GitHub-Repo ermitteln (`owner/repo`, z.B. `BSApp-DE/bennu`)
2. Über die GitHub-CLI (`gh`): Issue #$ARGUMENTS vollständig laden
   - Titel, Beschreibung, alle Kommentare, Labels, zugewiesene Person
3. Alle vorhandenen Kommentare lesen — besonders auf bereits diskutierte
   Lösungsansätze oder Hinweise achten
4. Issue-Inhalt strukturiert im Chat ausgeben:

```
## 📋 Issue #$ARGUMENTS — [Titel]

**Labels:** [Labels]
**Status:** [offen/in Bearbeitung]
**Beschreibung:**
[Inhalt]

**Bisherige Diskussion:**
[Zusammenfassung der Kommentare, falls vorhanden]
```

---

## Phase 2 — Codebase analysieren

5. Relevante Dateien identifizieren basierend auf dem Issue-Inhalt:
   - Bei Security-Issues: betroffene Endpoints, Schemas, Middleware
   - Bei Feature-Issues: betroffene Module, bestehende ähnliche Implementierungen
   - Bei Bug-Issues: betroffene Dateien, verwandte Tests
6. `git log --oneline -10` → letzten Commits anschauen für Kontext
7. Relevante Dateien lesen und analysieren

---

## Phase 3 — Implementierungsplan erstellen

8. Einen konkreten, schrittweisen Plan erstellen:

```
## 🗺️ Implementierungsplan

### Betroffene Dateien
- `pfad/datei.py` — [was sich ändert]
- `pfad/datei.ts` — [was sich ändert]

### Schritte
1. [Schritt 1 mit Begründung]
2. [Schritt 2 mit Begründung]
3. [Tests anpassen/erstellen]
4. [Manuell prüfen: ...]

### Offene Fragen / Risiken
- [Falls etwas unklar ist oder Rückfragen nötig sind]

### Geschätzter Aufwand
[Klein / Mittel / Groß]
```

---

## Phase 4 — "In Arbeit"-Kommentar ins Ticket schreiben

9. Über die GitHub-CLI (`gh`) folgenden Kommentar zu Issue #$ARGUMENTS
   hinzufügen:

```
## 🚧 In Bearbeitung

**Bearbeiter:** [git config user.name]
**Gestartet:** [aktuelles Datum]

### Geplante Umsetzung
[Implementierungsplan aus Phase 3 — Betroffene Dateien + Schritte]

### Offene Fragen
[Falls vorhanden, sonst weglassen]

---
*Dieser Kommentar wurde automatisch erstellt.*
```

---

## Phase 5 — Warten auf Freigabe

10. Den Plan im Chat präsentieren und EXPLIZIT fragen:

"Der Plan steht und ich habe einen Kommentar in Issue #$ARGUMENTS hinterlassen.
Soll ich mit der Umsetzung beginnen? (ja = ich fange an / nein = Plan anpassen)"

Erst nach ausdrücklicher Bestätigung mit der Implementierung beginnen.

---

## Phase 6 — Umsetzung

11. Plan schrittweise umsetzen
12. Nach jedem größeren Teilschritt kurz im Chat bestätigen was erledigt wurde
13. Tests ausführen: `python manage.py test` und/oder `npm run check`
14. **Doku-Update prüfen (Issue #44):** Ändert die Umsetzung für App-Nutzer sichtbares Verhalten
    (neue Seite, geänderter Workflow, neue Rolle/Berechtigung)? Falls ja: passenden
    `frontend/content/bereiche/*.md`-Artikel anlegen oder aktualisieren, bevor der
    Abschluss-Kommentar geschrieben wird (Phase 7).

---

## Phase 7 — Abschluss-Kommentar ins Ticket

15. Nach erfolgreicher Implementierung und bestandenen Tests über den
    GitHub-CLI (`gh`) folgenden Kommentar zu Issue #$ARGUMENTS hinzufügen:

```
## ✅ Implementierung abgeschlossen

**Commit:** [git-hash] — [commit-message]
**Branch:** [aktueller Branch]

### Umgesetzte Änderungen
- `pfad/datei.py` — [was geändert wurde]
- `pfad/datei.ts` — [was geändert wurde]

### Tests
- [Welche Tests ausgeführt, Ergebnis]

### Hinweise für den Review
[Was beim Code-Review besonders geprüft werden sollte]

---
*Dieser Kommentar wurde automatisch erstellt.*
```

16. Label `IN REVIEW` setzen: `gh issue edit <N> --add-label "IN REVIEW"` (ergänzt, ersetzt keine bestehenden Labels)
    des Issues + `IN REVIEW` (die Label-Liste wird ersetzt, vorhandene Labels also mitgeben).
    Das Issue wird nicht geschlossen — das bleibt Sache des Nutzers nach dem Merge.

17. Im Chat abschließend melden:
    "Implementierung abgeschlossen. Kommentar in Issue #$ARGUMENTS hinterlegt, Label 'IN REVIEW' gesetzt.
    Das Ticket bitte nach dem Merge schließen."
