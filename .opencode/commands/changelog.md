---
description: >
  Pflegt frontend/content/changelog/changelog.md am Ende eines Features: ergänzt einen
  kuratierten Eintrag unter "## Unreleased" und stampt die Sektion zu einer Versions-Nummer,
  sobald der letzte Commit, der changelog.md geändert hat, bereits in main gemerged ist.
  Kein Freigabe-Gate — mechanischer Abschluss-Schritt für bereits freigegebene Arbeit
  (Issue #55).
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
3. Letzten Commit ermitteln, der `changelog.md` selbst geändert hat — NICHT den
   aktuellen DEV-Tip prüfen: DEV läuft nach dem letzten `/changelog`-Aufruf für
   gewöhnlich mit weiteren, changelog-fremden Commits weiter, während main
   zwischenzeitlich trotzdem schon bis zu genau diesem Commit gemerged sein kann
   (Issue #57 Folgefix — ein Vergleich gegen den DEV-Tip meldete hier fälschlich
   "noch nicht gemerged", obwohl der Inhalt unter `## Unreleased` längst produktiv war):
   ```
   git log -1 --format=%H -- frontend/content/changelog/changelog.md
   ```
4. `git merge-base --is-ancestor <dieser Commit> origin/main` prüfen (Exit-Code, nicht
   Hash-Gleichheit — ein GitLab-Merge erzeugt auf `main` immer einen eigenen
   Merge-Commit-Hash, ein `git rev-parse`-Vergleich der Branch-HEADs wäre daher
   strukturell nie gleich, siehe Issue #53 Folgefix).
5. **Kein Vorfahre (Exit-Code ≠ 0):** der Commit, der die aktuelle `## Unreleased`-Sektion
   zuletzt geändert hat, ist noch nicht in main — kein main-Release seit dem letzten
   Eintrag. Stamp-Schritt überspringen, weiter mit Phase 3.
6. **Vorfahre (Exit-Code 0):** der Inhalt unter `## Unreleased` ist bereits über main
   ausgeliefert. `frontend/content/changelog/changelog.md` lesen:
   - Ist die Sektion direkt unter `## Unreleased` bereits leer (kein Bullet) → wurde schon
     gestampt, Stamp-Schritt überspringen, weiter mit Phase 3.
   - Enthält sie mindestens einen Bullet → stampen:
     a. Version + Build-Datum ermitteln — in dieser Reihenfolge, erste erfolgreiche Quelle
        gewinnt (jede folgende ist nur ein Ersatz für die vorige, keine gleichwertige
        Alternative):
        1. **Container Registry (primäre Quelle):** neuster Image-Tag + dessen
           Push-Zeitpunkt — das ist das tatsächlich veröffentlichte Artefakt, kein
           abgeleiteter Wert. Nur nutzbar, wenn ein Tool/Zugriff dafür existiert (aktuell
           kein GitLab-MCP-Tool dafür verfügbar — `discover_tools` zeigt nur
           `dependency_proxy`, das ist GitLabs externer Image-*Cache*, nicht die eigene
           Registry; ggf. `curl` gegen die GitLab-Registry-API mit vorhandenem Token, oder
           Registry-UI, falls im Environment erreichbar).
        2. **Fallback — Test-Instanz:** `curl https://liga-test.bsapp.de/api/version` —
           diese Instanz wird nächtlich automatisch auf den `:latest`-Image-Tag
           aktualisiert, liest also den tatsächlich gebackenen Wert des zuletzt gebauten
           main-Artefakts, genau wie die Registry, nur über die App statt direkt über
           GitLab. **Zuverlässiger als Schritt 3** (siehe dortige Warnung) — bei einem
           main-Merge, der noch am selben Tag liegt, ggf. erst am Folgetag korrekt (nächtlicher
           Redeploy), dann kurz nachfragen statt zu raten.
        3. **Fallback — Pipeline-Status (mit Vorsicht):** `build-and-push`-Pipeline zum
           main-Merge-Commit über GitLab (`list_commit_statuses` → `get_pipeline`)
           nachschlagen, deren `created_at` (UTC-Datum) als Build-Datum nehmen. **Erwiesen
           unzuverlässig** (Issue #53/#57-Nacharbeit): bei einem echten main-Merge wich das
           daraus abgeleitete Datum vom tatsächlichen, über Schritt 2 verifizierten
           Build-Datum um einen Tag ab — Ursache nicht abschließend geklärt (Pipeline-Retry,
           abweichender Runner-Zeitpunkt zur Job-Ausführung o. ä.). Nur nutzen, wenn 1./2.
           nicht möglich sind, und das Ergebnis dann als unsicher behandeln (siehe unten).
           Liefert zudem nicht direkt die `$CI_PIPELINE_IID` (MCP-Tool gibt nur die interne
           `id`, nicht die `iid` zurück, Stand dieser Skill-Version).
        4. **Fallback — lokaler Dev-Server:** `curl -s --max-time 2 http://localhost:8000/api/version`,
           sofern er läuft. Achtung: liefert nur die Version des lokal laufenden Servers,
           nicht zwingend die des main-Builds, der den Stamp auslöst — nur verwenden, wenn
           1.–3. nicht möglich sind.
        - Erfolg über 1./2./4. → `version`/`build_date` übernehmen, im Chat kurz nennen,
          welche Quelle verwendet wurde.
        - Nur Schritt 3 verfügbar, oder gar kein Ergebnis → **nicht raten**. Im Chat kurz
          nachfragen: "Konnte Version/Build-Datum des main-Builds nicht sicher ermitteln —
          welche Version (Docker-Tag / `$CI_PIPELINE_IID`) und welches Build-Datum soll ich
          für den Stamp eintragen?" und auf Antwort warten, bevor es weitergeht.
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
