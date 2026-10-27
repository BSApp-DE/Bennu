---
title: 'Verwaltung: Vereinsmitglieder'
rollen: ['sportleiter']
---

<script>
	import { Button, Icon } from '@sveltestrap/sveltestrap';
</script>

Unter [Verwaltung → Vereinsmitglieder](/verwaltung/mitglieder) findest du alle Mitglieder
deiner Vereine als Tabelle — sortierbar und über das Suchfeld filterbar.

- **Neues Mitglied** <Button color="success" size="sm"><Icon name="plus-lg" /></Button>
  anlegen
- **Bearbeiten** <Button color="outline-primary" size="sm"><Icon name="pencil" /></Button>
  — öffnet das [Bearbeitungsformular](/hilfe/mitgliedbearbeiten)
- **Löschen** <Button color="outline-danger" size="sm"><Icon name="trash" /></Button> —
  wurde das Mitglied bereits in einer Mannschaft eingesetzt, wird es nicht gelöscht,
  sondern anonymisiert: Geburtsjahr, Nationalität, Mitgliedsnummer und Beitrittsdatum
  werden zurückgesetzt, Biografie und Foto entfernt. **Vor- und Nachname bleiben
  erhalten** — Ergebnislisten sind eine öffentliche, redaktionelle Veröffentlichung von
  Wettkampfergebnissen (vergleichbar mit einem Zeitungsartikel) und bleiben unter dem
  echten Namen nachvollziehbar. Über die Checkbox „Anonymisierte anzeigen" lassen sich
  diese Einträge ein-/ausblenden. Verlangt die Person ausdrücklich auch die Löschung ihres
  Namens, öffnest du das anonymisierte Mitglied und wählst dort „Vollständig
  anonymisieren" (siehe [Vereinsmitglied bearbeiten](/hilfe/mitgliedbearbeiten)).

Ist noch kein Mitglied angelegt, siehst du statt der Tabelle einen Hinweis. Mit der Berechtigung
zum Anlegen steht dort direkt der Button **Neues Mitglied** bereit. Sind nur anonymisierte
Mitglieder vorhanden, bleibt die Tabelle sichtbar (leer, solange „Anonymisierte anzeigen" aus ist).
