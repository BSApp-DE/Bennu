---
title: 'Wettkampftag durchführen'
rollen: ['ligaleiter', 'ausrichter']
---

<script>
	import { Button, Icon, Badge, Alert } from '@sveltestrap/sveltestrap';
</script>

Diese Seite (erreichbar über [Durchführung](/hilfe/durchfuehrung)) ist die Zentrale für
einen einzelnen Wettkampftag — hier läuft der komplette Wettkampfbetrieb: Startaufstellung,
Spielplan, Ergebniseingabe, Druckdaten, Nachmeldungen und die App-Verbindungen.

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

## App-Verbindungen

Nur für Ligaleiter/Admin. Hier verbindest du digitale Treffererfassungs-Apps
(z. B. [scoring.bsapp.de](https://scoring.bsapp.de)) mit dem Wettkampftag.

- **PIN erzeugen:** Über den grünen Button „Neuen PIN erzeugen" bekommst du einen 6-stelligen
  PIN, den du in der App eingibst. Der PIN gilt nur 30 Minuten und lässt sich genau einmal
  einlösen — sobald sich eine App verbunden hat, verschwindet er. Für eine weitere App erzeugst
  du einfach einen neuen PIN; bereits verbundene Apps bleiben dabei bestehen. Über „PIN
  widerrufen" machst du einen noch offenen PIN ungültig.
- **Verbundene Apps:** Die Tabelle zeigt Gerätename (mit kurzer Kennung zur Unterscheidung
  gleichnamiger Geräte), den Zeitpunkt der Verbindung und wann die App zuletzt aktiv war.
  Mehrere Apps können gleichzeitig verbunden sein.
- **Trennen:** Mit „Trennen" (nach Bestätigung) kappst du die Verbindung einer einzelnen App,
  mit „Alle trennen" (ab zwei Apps) alle auf einmal. Getrennte Apps können sofort keine
  Ergebnisse mehr übertragen und brauchen für eine neue Verbindung einen neuen PIN.
- **QR-Code:** Ist ein QR-Code-Template hinterlegt, erscheint zusätzlich ein QR-Code auf den
  gedruckten Schusszetteln, über den die App direkt die passende Begegnung öffnet. Der Link
  bleibt auch beim Erzeugen neuer PINs und beim Trennen von Apps erhalten.
