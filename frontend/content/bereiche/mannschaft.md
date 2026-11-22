---
title: 'Mannschaft'
rollen: ['besucher', 'sportleiter', 'ligaleiter']
---

Die Mannschaftsseite (erreichbar über die Vereinsinfo der jeweiligen
[Vereinsdetails](/hilfe/vereinsdetails)) zeigt Rückennummer und Verein, die zugehörige
Liga/Saison, optional ein Mannschaftsfoto (zum Vergrößern anklickbar) sowie eine
Beschreibung.

## Kader

Kleine Karten aller Mitglieder: Davor steht die Rückennummer, in der Karte der Name. Ein Klick auf eine Karte öffnet die
[Schützenseite](/hilfe/schuetze) dieses Schützen.

## Statistiken

Ist die Mannschaft einer Veranstaltung zugeordnet, findest Du darunter den Bereich
„Statistiken“, gegliedert in Reiter. Der Reiter **Bilanz** zeigt die Saison der Mannschaft auf
einen Blick:

- **Matchbilanz:** Siege, Unentschieden und Niederlagen (grün, grau, rot). Begegnungen mit noch
  offenem Stechen zählen erst nach der Entscheidung.
- **Satzbilanz:** gewonnene, unentschiedene und verlorene Sätze samt Anteil der gewonnenen Sätze,
  dazu ein Balken, der die Verteilung zeigt.
- **Satzpunkte:** Satzpunkte für:gegen mit Quote (Anteil der eigenen Satzpunkte an allen).

Solange noch keine Begegnung gewertet ist, steht dort „Noch keine gewerteten Begegnungen“.

Der Reiter **Direkter Vergleich** zeigt, wie die Mannschaft gegen einen bestimmten Gegner
derselben Saison abgeschnitten hat. Wähle den Gegner in der Auswahl; angezeigt werden die
Bilanz aus Sicht der Mannschaft (Siege, Unentschieden, Niederlagen), die Summe der Satzpunkte
und eine Tabelle aller Begegnungen mit Tag, Datum, Satz- und Matchpunkten. Über „Details“ gelangst
Du zur Detailseite der Begegnung. Noch nicht gespielte Begegnungen sind mit „Noch nicht gespielt“
markiert und zählen nicht zur Bilanz; ein Stechen, das noch offen ist, ebenfalls nicht. Haben
die beiden Mannschaften in der Saison noch nicht gegeneinander geschossen, steht dort ein
entsprechender Hinweis. Mit dem Link-Parameter `?gegner=<Nummer der Mannschaft>` lässt sich ein
Gegner direkt vorwählen.

Unter dem Vergleich zeigt die **Matchprognose** eine **Schätzung**, wie ein Match der beiden
Mannschaften ausgehen könnte: ein Balken mit den Chancen auf Sieg (grün), Unentschieden (grau)
und Niederlage (rot) – die Prozentwerte stehen zusätzlich als Text daneben – sowie das wahrscheinlichste
Ergebnis in Satzpunkten (ein Match endet bei 6 Satzpunkten, z. B. 6:2, oder mit 5:5). Grundlage sind die bisherigen Satzergebnisse beider Mannschaften in dieser Saison; die
Prognose ist kein Ergebnis, sondern nur eine Einschätzung der Chancen. Haben beide Mannschaften
noch keine 10 gewerteten Sätze, erscheint stattdessen der Hinweis „Zu wenig Daten“. In einer Liga
mit K.-o.-System entscheidet bei Gleichstand das Stechen; die Chance darauf ist dann je zur Hälfte
auf Sieg und Niederlage verteilt. Dieselbe Prognose findest Du auf der Seite jeder Begegnung (siehe
[Begegnung im Detail](/hilfe/matchdetail)).

Der Reiter **Ergebnisprofil** zeigt, wie gleichmäßig die Mannschaft ihre Sätze schießt. Das
Ergebnis eines Satzes ist die Summe der Ringe aller drei Schützen (höchstens 60) nach Abzug von
Strafpunkten. Angezeigt werden der **Schnitt je Satz**, die **Standardabweichung** (wie stark die
Satzergebnisse um den Schnitt schwanken – je kleiner, desto gleichmäßiger) und der
**Variationskoeffizient** (die Standardabweichung in Prozent des Schnitts). Daraus ergibt sich die
Einstufung: unter 6 % „Sehr konstant“ (grün), unter 10 % „Konstant“ (blau), ab 10 % „Schwankend“
(gelb). Dazu kommen zwei Karten mit dem **besten** und dem **schlechtesten Satzergebnis** samt Tag,
Datum und Gegner; „Zur Begegnung“ öffnet die Detailseite. Liegen weniger als 10 Sätze vor, erscheint
der Hinweis „Zu wenig Daten“ statt der Einstufung.

Der Reiter **Tabellenverlauf** zeigt, wie sich die Mannschaft in der Tabelle der Saison entwickelt
hat. Das Liniendiagramm trägt für jeden gewerteten Wettkampftag den **Tabellenplatz** (links, Platz 1
oben) und die **Matchpunkte** insgesamt (rechts) ein; beide Werte gelten jeweils nach dem
Wettkampftag. Die Tabelle darunter hat pro Wettkampftag eine Zeile mit Platz, Matchpunkten und
der Satzpunktdifferenz (Satzpunkte für minus gegen, über die ganze Saison) sowie der **Tagesbilanz**: Sie fasst alle Begegnungen der Mannschaft an diesem Tag
zusammen (Siege, Unentschieden und Niederlagen, die an dem Tag geholten Matchpunkte und die
Satzpunkte für:gegen). Ein Klick auf den Tag klappt die einzelnen Begegnungen auf, jeweils mit der Match-Nummer,
Ausgang (S = Sieg, U = Unentschieden, N = Niederlage), Satzpunkten, Gegner und einem Link zur
Begegnung. Ein Stern neben dem Platz zeigt, dass die Mannschaft an diesem Tag den Vorteil bei
Gleichstand hatte. War die Mannschaft an einem Tag nicht im Einsatz, steht dort „kein Spiel“. Den
Verlauf aller Mannschaften eines Vereins findest Du in den [Vereinsdetails](/hilfe/vereinsdetails).

Der Reiter **Knappe Ergebnisse** zeigt, wie sich die Mannschaft in engen Situationen schlägt. Mit
den beiden Auswahlfeldern legst Du fest, was „knapp“ heißt: Ein **Satz** ist knapp, wenn sich die
Ringsummen beider Mannschaften um höchstens 1, 2, 3 oder 5 Ringe unterscheiden (Voreinstellung 2);
ein **Match** ist knapp, wenn es beendet ist und die Satzpunkte höchstens 2 oder 4 auseinanderliegen
(Voreinstellung 2). Je eine Karte für Sätze und Matches nennt gewonnene, unentschiedene und verlorene
Fälle samt Anteil der gewonnenen. Ein Stechen, das noch offen ist, zählt nicht.

Der Reiter **Comeback** zählt, wie oft die Mannschaft im Match deutlich zurücklag und wie das Match
ausging. Mit der Auswahl legst Du fest, ab wie vielen Satzpunkten Rückstand oder Vorsprung gezählt
wird (2 oder 4, Voreinstellung 4). Die Karte **Rückstände** zeigt, wie oft die Mannschaft das Match
trotz Rückstand gewonnen („gedreht“), unentschieden gespielt oder verloren hat, dazu die
Comeback-Quote. Die Karte **Vorsprung abgegeben** zählt Matches, in denen die Mannschaft mindestens
so weit vorn lag und nicht gewonnen hat. Die Tabelle listet die betroffenen Begegnungen mit dem
Satzverlauf (Stand der Satzpunkte nach jedem Satz), dem Ausgang (S, U, N) und einem Link zur
Begegnung. Gezählt werden nur beendete Matches mit entschiedenem Ausgang.
