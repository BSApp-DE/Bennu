---
title: 'Detailansicht einer Liga'
rollen: ['besucher', 'sportleiter', 'ligaleiter']
---

<script>
	import { Icon } from '@sveltestrap/sveltestrap';
</script>

Die Detailansicht einer Liga (aufrufbar über die [Ligaübersicht](/hilfe/ligauebersicht))
gliedert sich in fünf Reiter:

- **Überblick** <Icon name="house" /> — aktuelle Saison, kommende Wettkampftage mit
  Datum/Uhrzeit/Ort/Ausrichter
- **Tabelle** <Icon name="bar-chart-line" /> — die aktuelle Ligatabelle der laufenden
  Saison (bei Ligen im K.-o.-Modus zeigt der Reiter stattdessen <Icon name="diagram-2" />
  „Turnierbaum" statt einer Tabelle)
- **Ergebnisse** <Icon name="list-ol" /> — Mannschaftsbegegnungen nach Wettkampftag, ein
  Klick auf eine Begegnung öffnet die Match-Detailansicht
- **Statistiken** <Icon name="graph-up" /> — Pfeilschnitte und Einzelpfeilwerte der
  Schützen
- **Berichte** <Icon name="journal-text" /> — Zeitungsberichte zu dieser Liga

## Tabelle

Zeigt die Ligatabelle der aktuellen Saison. Über eine Auswahl lässt sich auch eine
vergangene Saison oder ein einzelner Wettkampftag ansehen (Tabellenstand zu diesem Zeitpunkt).

## Ergebnisse

Listet die Begegnungen nach Wettkampftag auf. Ein Klick auf eine Begegnung führt zur
Match-Detailseite mit den Pfeilwerten beider Mannschaften je Satz.

## Statistiken

Zeigt Pfeilschnitte und Einzelpfeilwerte der Schützen, gefiltert nach Mannschaft und
Wettkampftag.

## Berichte

Listet die veröffentlichten Berichte, die zu dieser Liga eingestellt wurden — die neuesten
stehen oben. Jeder Eintrag zeigt Bild, Titel, Datum, ggf. die Quelle (z. B. die Zeitung) und
einen kurzen Textauszug. Ein Klick öffnet den ganzen Bericht, siehe
[Bericht lesen](/hilfe/berichtdetail). Berichte aller Ligen findest du gesammelt unter
[Berichte](/hilfe/berichte).
