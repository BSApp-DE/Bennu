---
description: >
  Doku-Pflege für nicht-technische Melder. Setzt DOKU-gelabelte GitLab-Issues direkt in
  content/bereiche/*.md-Artikel um — ohne Freigabe-Gate, da Ersteller vertrauenswürdige
  interne Verbandsmitarbeiter sind. Committet auf DEV und schließt das Issue.
argument-hint: <issue-nummer>
---

Ich möchte das DOKU-Issue #$1 umsetzen. Führe folgenden Ablauf durch:

---

## Phase 1 — Issue laden

1. `git remote get-url origin` → GitLab-Projektpfad ermitteln (`project_id`, z.B. `bsapp/score-systems/liga`)
2. Über `mcp__gitlab__get_issue` und `mcp__gitlab__list_issue_discussions`:
   Issue #$1 vollständig laden
   - Titel, Beschreibung, alle Kommentare, Labels
3. Prüfen: trägt das Issue das Label `DOKU`? Falls nicht, im Chat kurz nachfragen, ob
   trotzdem fortgefahren werden soll — dieser Skill ist ausschließlich für Doku-Meldungen
   gedacht, Code-Feature-/Bug-Tickets laufen über `/work-on` bzw. `/triage-and-fix`.
4. Issue-Inhalt strukturiert im Chat ausgeben:

```
## 📋 DOKU-Issue #$1 — [Titel]

**Status:** [offen/in Bearbeitung]
**Gemeldeter Bedarf:**
[Inhalt]
```

---

## Phase 2 — Fachliche Fundierung (keine Ratespiele)

5. `FACHLICHKEIT.md` lesen für den fachlichen Kontext des gemeldeten Bereichs.
6. Den relevanten App-Code lesen (Frontend-Routen unter `frontend/src/routes/`, ggf.
   Backend-Logik) — verifiziere das tatsächliche Verhalten im Code, bevor irgendetwas
   dokumentiert wird. Erfinde nichts, was nicht im Code oder in `FACHLICHKEIT.md` steht.
7. Bestehende Artikel unter `frontend/content/bereiche/*.md` sichten:
   - Passt ein bestehender Artikel (Slug) zum gemeldeten Bereich → dieser wird aktualisiert.
   - Kein passender Artikel vorhanden → neuen Slug bestimmen (kebab-case), Frontmatter
     `title` + `rollen` gemäß der Struktur aus Issue #42 setzen.

---

## Phase 3 — Bei Unklarheit: Rückfrage statt Raten

8. Ist das gemeldete Anliegen nicht eindeutig genug, oder lässt sich das beschriebene
   Verhalten im Code nicht auffinden: **keine Annahmen treffen.** Stattdessen über
   `mcp__gitlab__create_issue_note` eine konkrete Rückfrage als Kommentar ins Issue
   schreiben — es gibt hier keinen interaktiven Interview-Partner wie bei `/feature`, die
   Rückfrage läuft über das Ticket statt über den Chat — und den Ablauf hier stoppen. Im
   Chat kurz melden, dass auf eine Antwort im Ticket gewartet wird.
9. Ist alles eindeutig, weiter mit Phase 4.

---

## Phase 4 — Umsetzung (kein Freigabe-Gate)

Anders als `/feature` oder `/work-on` wartet dieser Skill **nicht** auf eine Bestätigung vor
der Umsetzung — Ersteller von DOKU-Issues sind vertrauenswürdige interne Mitarbeiter,
direkte Umsetzung ist gewollt.

10. Über `mcp__gitlab__create_issue_note` einen kurzen "In Arbeit"-Kommentar hinterlegen:
    `🚧 In Bearbeitung: Dokumentations-Update für Issue #$1 gestartet.`
11. `git branch --show-current` prüfen — auf `DEV` weiterarbeiten (Direkt-Commits dort
    erlaubt, siehe Git-Workflow in `CLAUDE.md`); falls `main`, zuerst `git checkout DEV`.
12. Den Artikel unter `frontend/content/bereiche/<slug>.md` schreiben oder aktualisieren —
    ausschließlich diese eine Datei (oder mehrere, falls das Issue mehrere Bereiche betrifft).
    **Niemals** Code-, Test- oder Config-Dateien anfassen — dieser Skill schreibt
    ausschließlich in `frontend/content/bereiche/`.
13. Committen auf `DEV` (kein Push).

---

## Phase 5 — Abschluss

14. Über `mcp__gitlab__create_issue_note` folgenden Abschluss-Kommentar hinzufügen:

```
## ✅ Dokumentation aktualisiert

**Commit:** [git-hash] — [commit-message]

**Geänderte/neue Artikel:**
- `frontend/content/bereiche/<slug>.md`

---
*Dieser Kommentar wurde automatisch von Claude Code erstellt.*
```

15. Über `mcp__gitlab__update_issue` (`state_event: close`) das Issue schließen.
16. Im Chat abschließend melden:
    "Dokumentation aktualisiert und Issue #$1 geschlossen. Commit: [git-hash]."
