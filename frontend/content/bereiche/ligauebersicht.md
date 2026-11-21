---
title: 'Die Ligaübersicht'
rollen: ['besucher', 'sportleiter', 'ligaleiter']
---

<script>
	import { Icon } from '@sveltestrap/sveltestrap';
</script>

Unter [Ligaübersicht](/ligen) findest du alle Ligen — ganz ohne Login, auch als Besucher.
Die Ligen sind wie ein Baum aufgebaut: oben die großen Ligen, darunter ihre Unterligen,
darunter wieder deren Unterligen.

## Ligen finden

Die Ligen stehen als Liste, jede Zeile zeigt Logo und Name.

- **Aufklappen** <Icon name="chevron-right" /> — Der Pfeil vor dem Namen klappt die Unterligen
  auf (<Icon name="chevron-down" /> = aufgeklappt). Es ist immer nur ein Zweig offen: Öffnest du
  eine Liga in einem anderen Zweig, schließt sich der vorherige. Klappst du eine Liga zu,
  sind auch ihre Unterligen wieder zu.
- **Details** <Icon name="chevron-right" /> — Der Button am Zeilenende öffnet die
  [Detailansicht der Liga](/hilfe/ligadetailansicht) auf einer eigenen Seite.
- **Tastatur** — Mit den Pfeiltasten ↑ und ↓ springst du zwischen den Zeilen, mit → und ←
  klappst du auf und zu.

Über der Liste wählst du per Reiter die **Disziplin** (z. B. Recurve, Compound). Die Reiter
stehen in fester Reihenfolge: Recurve, Compound, Blankbogen, Recurve Sommer, danach alle
weiteren Disziplinen alphabetisch. Ohne Auswahl ist Recurve voreingestellt. Gibt es nur eine
Disziplin, entfällt die Reiter-Leiste.

Die **Suche** findet Ligen nach Name oder Region — immer über alle Disziplinen. Die Treffer
erscheinen als flache Liste mit Region.

## Am Computer: Liste und Details nebeneinander

Auf einem großen Bildschirm siehst du links die Liste und rechts die Details der Liga, die du
angeklickt hast — mit allen Reitern (Überblick, Tabelle, Ergebnisse, Statistiken, Berichte),
genau wie auf der eigenen Detailseite. Ein Klick auf eine Liga wählt sie aus und klappt
ihre Unterligen auf; oberhalb der Details zeigt eine Pfadleiste, wo die Liga im Baum steht
(ein Klick auf einen Eintrag wählt diese Liga, „Alle Ligen" hebt die Auswahl auf).

Mit dem Button <Icon name="layout-sidebar-inset" /> oben in der Liste klappst du sie zu einer
schmalen Leiste zusammen, damit die Details mehr Platz haben; ein weiterer Klick auf den
Button (oder auf ein Logo in der Leiste) klappt sie wieder auf. Dein Browser merkt sich die
Einstellung. Solange du noch keine Liga gewählt hast, steht rechts ein Hinweis, eine Liga
auszuwählen.

Die Adresse in der Adresszeile enthält deine Auswahl (`?liga=…`, `?tab=…`, `?disziplin=…`) —
du kannst die Seite also direkt mit einer bestimmten Liga und einem bestimmten Reiter verlinken.

## Auf dem Handy

Auf kleinen Bildschirmen gibt es keine Detailansicht neben der Liste. Tippst du eine Liga mit
Unterligen an, klappt sie nur auf; eine Liga ohne Unterligen öffnet direkt ihre
Detailansicht. Über **Details** gelangst du bei jeder Liga direkt dorthin.

## Detailansicht einer Liga

Die Detailansicht mit Reitern für Überblick, Tabelle, Ergebnisse und Statistiken ist unter
[Detailansicht einer Liga](/hilfe/ligadetailansicht) beschrieben.
