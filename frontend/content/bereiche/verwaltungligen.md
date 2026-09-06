---
title: 'Verwaltung: Ligen'
rollen: ['ligaleiter']
---

<script>
	import { Button, Icon } from '@sveltestrap/sveltestrap';
</script>

Unter [Verwaltung → Ligen](/verwaltung/ligen) siehst du alle Ligen, die unter deiner
Zuständigkeit stehen. Über den grünen Button legst du eine neue Liga an.

Die Liga-Zeile selbst ist nicht klickbar — pro Liga stehen stattdessen zwei Buttons zur
Verfügung:

- **Bearbeiten** <Button color="outline-primary" size="sm"><Icon name="pencil" /></Button>
  — öffnet das [Bearbeitungsformular](/hilfe/ligabearbeiten)
- **Löschen** <Button color="outline-danger" size="sm"><Icon name="trash" /></Button> —
  nur für Admins sichtbar
