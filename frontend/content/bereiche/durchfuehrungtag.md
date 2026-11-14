---
title: 'Wettkampftag durchführen'
rollen: ['ligaleiter', 'ausrichter']
---

<script>
	import { Button, Icon, Badge, Alert } from '@sveltestrap/sveltestrap';
</script>

Diese Seite (erreichbar über [Durchführung](/hilfe/durchfuehrung)) ist die Zentrale für
einen einzelnen Wettkampftag — hier läuft der komplette Wettkampfbetrieb: Startaufstellung,
Spielplan, Ergebniseingabe, Druckdaten, Nachmeldungen und der App-Zugangscode.

Über <Button color="outline-primary" size="sm"><Icon name="display" /> Beamer-Ansicht</Button>
öffnest du eine reine Anzeige-Ansicht der Tabelle in einem neuen Tab — geeignet zum
Streamen auf einen Beamer, damit Schützen und Zuschauer den aktuellen Stand mitverfolgen
können.

## Startaufstellung

Solange für diesen Wettkampftag noch **kein Spielplan** erstellt wurde, zeigt die Seite
stattdessen die Startaufstellung. Ligaleiter/Admin können die Reihenfolge der Mannschaften
per Drag & Drop ändern und speichern — das legt fest, in welcher Position jede Mannschaft
in den Spielplan einsortiert wird.

## Ligatabelle

Sobald ein Spielplan existiert, ersetzt die Ligatabelle die Startaufstellung: Platz,
Mannschaft, Matchpunkte und Satzpunkt-Differenz.

Sind zwei Mannschaften nach Matchpunkten und Satzpunkt-Differenz gleich platziert, können
Ligaleiter/Admin (und Ausrichter im ±1-Tag-Zeitfenster um den Wettkampftag) einen
**manuellen Vorteil** <Icon name="star-fill" /> setzen — z.B. nach einem Stechen, Losentscheid
oder direktem Vergleich. Die betroffene Mannschaft erhält dadurch die bessere Platzierung.

Bei mehreren Wettkampftagen gilt der Vorteil von Tag N für den Endstand von Tag N und für die
Vorbereitung von Tag N+1: Die Tabelle vor dem Spielplan und die Reihenfolge im neuen Spielplan
berücksichtigen ihn. Ab Tag N+1 beginnt eine neue Wertung — dort setzt du den Vorteil neu.
In der öffentlichen Tabelle zählt der Vorteil des letzten Wettkampftags mit Ergebnissen; der
Tabellenverlauf eines Vereins nutzt je Wettkampftag den Vorteil, der an diesem Tag galt.

## Spielplan

Existiert noch kein Spielplan, kann er über den grünen Button
<Button color="success" size="sm"><Icon name="plus-lg" /></Button> erstellt werden. Danach
zeigt die Seite alle Begegnungen, gruppiert nach Match (im KO-Modus mit Namen wie
„Viertelfinale"/„Halbfinale"/„Goldfinale"/„Bronzefinale" statt „Match X").

Für jede Begegnung mit Ergebnis-Berechtigung führt der Button zur
[Ergebniseingabe](/hilfe/schusszettel):
<Button color="outline-primary" size="sm"><Icon name="pencil-square" /> Schusszettel</Button>

<Alert color="warning">
	Ein bereits erstellter Spielplan lässt sich löschen — dabei gehen alle eingetragenen
	Ergebnisse dieses Wettkampftages unwiderruflich verloren.
</Alert>

Im **KO-Modus** wird die nächste Runde nicht automatisch freigeschaltet: Sind alle
Begegnungen einer Runde ausgewertet, erscheint der Button
<Button color="primary" size="sm"><Icon name="unlock" /> Nächstes Match freischalten</Button>,
der die Sieger in die Folgerunde einträgt. Steht noch ein Stechen aus, bleibt der Button
deaktiviert, bis das Stechen im Schusszettel eingetragen wurde.

## Druckdaten

Direkt von hier lassen sich alle relevanten PDFs für diesen Wettkampftag öffnen:

- **Schusszettel**, **Setzliste**, **Bogenkontrollliste**, **Meldezettel**,
  **Lizenzen**, **Rückennummern** — für alle mit Zugriff auf diese Seite
- **Urkunden** — nur Ligaleiter/Admin/Ausrichter (nicht Sportleiter)
- **Mannschaftsschilder** — nur Ligaleiter/Admin/Ausrichter (nicht Sportleiter); gilt für
  die gesamte Veranstaltung, nicht nur diesen Wettkampftag
- **Aushang** — nur Ligaleiter/Admin/Ausrichter (nicht Sportleiter); ein Blatt (A4 hoch) für
  den Wettkampftag mit Liga (inkl. Logo), Wettkampftag, Datum, Beginn, Ort, Ausrichter und
  einem QR-Code. Wer ihn mit dem Smartphone scannt, landet direkt auf der aktuellen Tabelle
  der Liga (siehe [Liga-Detailansicht](/hilfe/ligadetailansicht))
- **Finalbaum** — nur bei Ligen im KO-System sichtbar (bei Ligen im Satzsystem gibt es keinen
  Turnierbaum); zeigt den kompletten Turnierbaum (Viertelfinale/Halbfinale/Finale/Spiel um
  Platz 3) zum handschriftlichen Mitschreiben am Wettkampftag — bereits bekannte
  Mannschaftsnamen sind vorgedruckt, noch unbekannte Paarungen (Sieger einer Vorrunde steht
  noch nicht fest) bleiben leer zum Selbst-Eintragen; gilt für die gesamte Veranstaltung,
  nicht nur diesen Wettkampftag

<Alert color="warning">
	Das Öffnen der Schusszettel kann einen Moment dauern, da sie erst erzeugt werden müssen
	und viele Daten enthalten.
</Alert>

## Nachmeldung

Nur sichtbar, wenn du nachmelden darfst (Ligaleiter/Admin jederzeit, Ausrichter nur im
±1-Tag-Zeitfenster um den Wettkampftag). Damit lassen sich Schützen, die kurzfristig am
Wettkampftag gemeldet werden, direkt einer Mannschaft hinzufügen — im Anschluss sollten die
Lizenzen- und Rückennummern-PDFs neu heruntergeladen werden, damit sie den neuen Schützen
enthalten.

## App-Zugangscode

Nur für Ligaleiter/Admin. Über den grünen Button generierst du einen Zugangscode für die
digitale Treffererfassungs-App (z. B. [scoring.bsapp.de](https://scoring.bsapp.de)) — der Code
ist bis 23:59 Uhr des Folgetages gültig und lässt
sich jederzeit neu generieren oder widerrufen. Ist ein QR-Code-Template hinterlegt, erscheint
zusätzlich ein QR-Code auf den gedruckten Schusszetteln, über den die App direkt den
passenden Zugangscode einliest.
