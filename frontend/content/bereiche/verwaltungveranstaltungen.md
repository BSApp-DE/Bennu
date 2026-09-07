---
title: 'Verwaltung: Veranstaltungen'
rollen: ['ligaleiter']
---

<script>
	import { Button, Icon } from '@sveltestrap/sveltestrap';
</script>

Unter [Verwaltung → Veranstaltungen](/verwaltung/veranstaltungen) siehst du alle
Veranstaltungen — also alle Ligen, die innerhalb eines Sportjahres aktiv sind (oder waren) —
unter deiner Zuständigkeit. Über den grünen Button legst du eine neue Veranstaltung an.

## Filter

- **Sportjahr-Auswahl** — schränkt die Liste auf ein bestimmtes Sportjahr ein, Standard ist
  „Alle Sportjahre"
- **Schalter „Abgeschlossene anzeigen"** — abgeschlossene Veranstaltungen (Phase
  „Abgeschlossen") sind standardmäßig ausgeblendet; über den Schalter blendest du sie ein

## Tabelle

Angezeigt werden Bezeichnung, Liga, Sportjahr, Meldedeadline, Mannschaftsgröße und Phase
(farbiges Badge: grau = Geplant, blau = Laufend, grün = Abgeschlossen).

Die Zeile selbst ist nicht klickbar — pro Veranstaltung stehen stattdessen zwei Buttons zur
Verfügung:

- **Bearbeiten** <Button color="outline-primary" size="sm"><Icon name="pencil" /></Button>
  — öffnet das [Formular](/hilfe/veranstaltungbearbeiten) mit allen Details, Wettkampftagen
  und Mannschaften
- **Löschen** <Button color="outline-danger" size="sm"><Icon name="trash" /></Button> — nur
  solange die Veranstaltung noch nicht abgeschlossen ist
