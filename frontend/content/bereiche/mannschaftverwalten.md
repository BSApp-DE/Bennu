---
title: 'Mannschaftsverwaltung'
rollen: ['sportleiter']
---

<script>
	import { Icon } from '@sveltestrap/sveltestrap';
</script>

Diese Seite (erreichbar über <Icon name="people" /> „Zur Mannschaft" bei
[Verein bearbeiten](/hilfe/vereinbearbeiten)) zeigt Details und Kader einer einzelnen
Mannschaft.

## Mannschafts-Info

Verein, Nummer (Position in der Liga-Hierarchie des Vereins) und Sportjahr. Ist die
Mannschaft noch keiner Veranstaltung zugeordnet, zeigt ein
<span class="badge bg-secondary-subtle text-secondary-emphasis">Pool</span>-Badge das —
sonst Liga und Veranstaltung.

## Mitglieder

Zur Auswahl stehen nur bereits angelegte Vereinsmitglieder — ein neuer Schütze muss zuerst
unter [Verwaltung: Vereinsmitglieder](/hilfe/verwaltungmitglieder) als Vereinsmitglied
angelegt werden, bevor er einer Mannschaft zugeordnet werden kann.

Ausgewählte Mitglieder werden mit einer Rückennummer der Mannschaft zugeordnet
(vorgeschlagen wird die kleinste noch freie Nummer). Je nach Phase der Veranstaltung gilt:

- **Vor bzw. während der Meldephase:** Mitglieder hinzufügen und entfernen möglich
- **Phase Laufend:** bestehende Mitglieder können nicht mehr entfernt werden, neue
  Mitglieder lassen sich aber weiterhin nachmelden
- **Phase Abgeschlossen:** die Aufstellung ist komplett gesperrt

## Beschreibung und Foto

Ein Freitext (Rich-Text) sowie ein Mannschaftsfoto (max. 2 MB) lassen sich hinterlegen —
beide erscheinen auch auf der öffentlichen [Mannschaftsseite](/hilfe/mannschaft).
