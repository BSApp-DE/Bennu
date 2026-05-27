# TICKET-20260527-123: Regionname ausserhalb der Karte

**Datum:** 2026-05-27
**Typ:** Bugfix
**Priorität:** Normal
**Status:** Done

## Beschreibung
Unter Verwaltung/Regionen kann es bei langen Regionnamen passieren, dass sie aus der Karte ragen. z.B. "Württembergischer Schützenverband e.V."  hier kann ggf. umgebrochen oder gekürtzt werden

## Akzeptanzkriterien
Der name ist nicht mehr größer/länger als die Karte

---
## Claude's Notizen / Ausführung

**Ursache:** Die Klasse `min-w-0` auf dem Text-Container-`div` existiert in Bootstrap 5 nicht — sie hatte keinerlei Wirkung. Dadurch konnte das Flex-Kind nicht unter seinen Inhalt-Breite schrumpfen, und `text-truncate` (das `white-space: nowrap` setzt) ließ den Text einfach aus der Karte herausragen.

**Lösung:** Zeilenumbruch statt Truncation — zeigt den vollständigen Namen und ist nutzerfreundlicher:

1. Text-Container: `min-w-0` → `flex-grow-1 overflow-hidden` (beide echte Bootstrap-5-Klassen)
2. Name-Element: `text-truncate` entfernt, CSS-Klasse `region-name` mit `word-break: break-word; overflow-wrap: break-word;` vergeben

Der Name bricht jetzt an Wort- oder notfalls Zeichengrenzen um und bleibt immer innerhalb der Karte.

**Geänderte Datei:** `frontend/src/routes/verwaltung/regionen/+page.svelte`
