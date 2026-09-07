---
title: 'Die Ligaübersicht'
rollen: ['besucher', 'sportleiter', 'ligaleiter']
---

<script>
	import { Icon } from '@sveltestrap/sveltestrap';
</script>

Unter [Ligaübersicht](/ligen) findest du alle Ligen — ganz ohne Login, auch als Besucher.

## Ligen auswählen

Ligen werden hierarchisch als Kacheln dargestellt. Eine Kachel mit Unterligen zeigt ein
Diagramm-Icon (<Icon name="diagram-3" />); klickst du sie an, klappen die Unterligen darunter
auf und die Kachel wechselt zu einem blauen Pfeil-Icon (<Icon name="arrow-right-circle" />) —
ein zweiter Klick öffnet dann die Detailansicht. Eine Liga ohne weitere Unterteilung
(Blattliga) zeigt stattdessen ein Statistik-Icon (<Icon name="bar-chart-line" />) und öffnet
direkt die Detailansicht. Eine Suchleiste oben ermöglicht die direkte Suche nach Liga-Name
oder Region.

## Detailansicht einer Liga

Ein Klick auf eine Liga (bzw. auf eine Blattliga direkt) öffnet ihre Detailansicht mit
Reitern für Überblick, Tabelle, Ergebnisse und Statistiken — Details dazu siehe
[Detailansicht einer Liga](/hilfe/ligadetailansicht).
