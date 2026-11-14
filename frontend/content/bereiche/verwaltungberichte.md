---
title: 'Verwaltung: Liga-Berichte'
rollen: ['ligaleiter', 'admin']
---

<script>
	import { Button, Icon } from '@sveltestrap/sveltestrap';
</script>

Unter [Verwaltung → Liga-Berichte](/verwaltung/berichte) pflegst du Zeitungsberichte zu deinen
Ligen. Als Ligaleiter (Verantwortlicher oder Co-Verantwortlicher) siehst du die Berichte deiner
eigenen Ligen, Admins sehen alle. Über den grünen Button legst du einen neuen Bericht an.

Die Tabelle zeigt pro Bericht:

- **Titel**, die zugehörige **Liga** und der **Autor** (bei älteren Berichten „—")
- **Veröffentlicht am** — das Datum, ab dem der Bericht öffentlich sichtbar ist
- **Status** — „veröffentlicht" oder „geplant" (Datum liegt in der Zukunft; geplante Berichte
  sind nur hier sichtbar)
- **Zuletzt bearbeitet** — wer den Bericht zuletzt geändert hat und wann. Ist die Person nicht
  mehr in der App vorhanden, steht dort „—". Diese Angabe siehst du nur in der Verwaltung, sie
  erscheint nie öffentlich.

Betreust du mehrere Ligen, kannst du die Liste über „Liga" über der Tabelle auf eine Liga
einschränken.

Pro Bericht gibt es zwei Buttons:

- **Bearbeiten** <Button color="outline-primary" size="sm"><Icon name="pencil" /></Button>
  — öffnet das [Bearbeitungsformular](/hilfe/berichtbearbeiten)
- **Löschen** <Button color="outline-danger" size="sm"><Icon name="trash" /></Button> —
  nach einer Bestätigung wird der Bericht samt Bild endgültig gelöscht

Jeder (Co-)Verantwortliche einer Liga darf deren Berichte bearbeiten und löschen, nicht nur
die Person, die den Bericht angelegt hat.
