---
description: >
  Pflegt frontend/content/changelog/changelog.md am Ende eines Features: ergänzt einen
  kuratierten Eintrag unter "## Unreleased" und stampt die Sektion zu einer Versions-Nummer,
  sobald DEV zuletzt vollständig nach main gemerged wurde. Kein Freigabe-Gate — mechanischer
  Abschluss-Schritt für bereits freigegebene Arbeit (Issue #55).
argument-hint: <kurzbeschreibung>
---

Ich möchte den Changelog-Eintrag für das gerade fertiggestellte Feature/den Fix
"$ARGUMENTS" pflegen. Führe folgenden Ablauf durch:

---

## Phase 1 — Branch-Check

1. `git branch --show-current` prüfen. Auf `main`: sofort stoppen — das ist ein
   Fehlzustand (Direkt-Commits auf `main` verboten, siehe Git-Workflow in `AGENTS.md`).
   Auf `DEV` oder einem Feature-Branch: dort weiterarbeiten.

---

## Phase 2 — Stamp-Check (`## Unreleased` → Versions-Sektion)

2. `git fetch origin main DEV` — aktuelle Remote-Refs holen.
3. `git merge-base --is-ancestor origin/DEV origin/main` prüfen (Exit-Code, nicht
   Hash-Gleichheit — ein GitLab-Merge erzeugt auf `main` immer einen eigenen
   Merge-Commit-Hash, `git rev-parse`-Vergleich der HEADs wäre daher strukturell nie
   gleich, siehe Issue #53 Folgefix).
4. **Kein Vorfahre (Exit-Code ≠ 0):** main ist noch nicht auf dem Stand von DEV — kein
   main-Release seit dem letzten Eintrag. Stamp-Schritt überspringen, weiter mit Phase 3.
5. **Vorfahre (Exit-Code 0):** DEV wurde zuletzt vollständig nach main gemerged.
   `frontend/content/changelog/changelog.md` lesen:
   - Ist die Sektion direkt unter `## Unreleased` bereits leer (kein Bullet) → wurde schon
     gestampt, Stamp-Schritt überspringen, weiter mit Phase 3.
   - Enthält sie mindestens einen Bullet → stampen:
     a. Version + Build-Datum ermitteln: `curl -s --max-time 2 http://localhost:8000/api/version`
        (lokaler Dev-Server, sofern er läuft).
        - Erfolg → `version`/`build_date` aus der JSON-Antwort übernehmen.
        - Fehlschlag (Server läuft nicht, Timeout, o.ä.) → **nicht raten**. Im Chat kurz
          nachfragen: "Konnte `/api/version` nicht erreichen — welche Version
          (Docker-Tag / `$CI_PIPELINE_IID` des main-Builds) und welches Build-Datum soll
          ich für den Stamp eintragen?" und auf Antwort warten, bevor es weitergeht.
     b. `changelog.md` bearbeiten: Die `## Unreleased`-Überschrift in
        `## v<version> - <build_date>` umbenennen, direkt darüber eine neue, leere
        `## Unreleased`-Überschrift einfügen (Platzhalter für künftige Einträge).

---

## Phase 3 — Kuratierten Eintrag ergänzen

6. Unter der (ggf. neuen) `## Unreleased`-Überschrift einen Bullet ergänzen:
   - 1–2 Sätze, fachlich statt technisch (keine Datei-, Funktions- oder Commit-Bezeichner)
   - „Du"-Ansprache, gleicher Ton wie der Rest der App (siehe Styleguide in `AGENTS.md`)
   - beschreibt „$ARGUMENTS" so, wie eine Verbandsmitarbeiterin bzw. ein
     Verbandsmitarbeiter den Nutzen versteht — nicht, wie es implementiert wurde
   - Format: `- <Text>` als letzte Zeile der Unreleased-Sektion

---

## Phase 4 — Commit

7. `git add frontend/content/changelog/changelog.md`
8. Committen: `docs(changelog): Eintrag für $ARGUMENTS` (plus Attribution-Zeilen, falls vom
   aktuellen Environment vorgegeben).
9. Kein Push — folgt der üblichen DEV-Konvention dieses Repos, Push macht der Nutzer manuell.

---

## Phase 5 — Abschluss

10. Im Chat kurz melden: welcher Eintrag ergänzt wurde, und ob zusätzlich gestampt wurde.
    **Kein Freigabe-Gate nötig** — dies ist ein mechanischer Abschluss-Schritt für bereits
    freigegebene Arbeit (analog `/dokumentation`, anders als `/feature`/`/work-on`).
