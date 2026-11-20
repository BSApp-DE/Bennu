---
title: 'Veranstaltung bearbeiten'
rollen: ['ligaleiter']
---

<script>
	import { Button, Icon, Badge, Alert } from '@sveltestrap/sveltestrap';
</script>

Auf dieser Seite (erreichbar über [Verwaltung: Veranstaltungen](/hilfe/verwaltungveranstaltungen))
legst du eine Veranstaltung an oder bearbeitest sie — eine Veranstaltung ist die konkrete
Durchführung einer Liga in einem bestimmten Sportjahr.

## Stammdaten

- **Bezeichnung** — sollte eindeutig sein, z.B. inkl. Jahreszahl, damit sich Veranstaltungen
  derselben Liga über mehrere Jahre nicht doppeln
- **Liga** — welche bereits angelegte Liga hier ausgetragen wird
- **Sportjahr** — bei Veranstaltungen über den Jahreswechsel hinweg das Jahr, in dem sie
  beginnt (z.B. „2026" für die Saison 2026/2027); ab dem Start des Folgejahres schreibt ein
  Admin das Sportjahr um, der Ligaleiter muss sich darum nicht kümmern
- **Meldedeadline** — Datum, bis zu dem sich Mannschaften anmelden müssen
- **Mannschaftsgröße** — 4, 6 oder 8 Teams
- **Startgeld pro Wettkampftag** — Betrag in €, aus dem sich die Abrechnung (siehe unten)
  berechnet; Gesamtbetrag je Mannschaft = Startgeld × Anzahl Wettkampftage
- **Aufstiegsplätze / Abstiegsplätze** — wie viele Mannschaften am Saisonende aufsteigen (die
  ersten Tabellenplätze) bzw. absteigen (die letzten Plätze); gemeinsam höchstens so viele wie
  die Mannschaftsgröße. Du legst das für jede Veranstaltung einzeln fest und kannst es jederzeit
  anpassen, solange sie nicht „Abgeschlossen" ist. Besucher können es nicht verändern. Die Werte
  dienen als Grundlage für Prognosen („Wahrscheinlichkeit auf Auf- bzw. Abstieg"), 0 heißt:
  keine Auf- bzw. Absteiger

<Alert color="warning">
	Liga, Sportjahr und Mannschaftsgröße lassen sich nur in Phase „Geplant" ändern. Sobald die
	Veranstaltung „Abgeschlossen" ist, ist das komplette Formular gesperrt — auch Bezeichnung,
	Meldedeadline und Startgeld.
</Alert>

## Phase

<Badge color="secondary">Geplant</Badge> → <Badge color="primary">Laufend</Badge> →
<Badge color="success">Abgeschlossen</Badge>

Die Phase wird manuell per Button umgeschaltet. Vor jedem Wechsel erscheint eine
Bestätigungsabfrage, die die Auswirkungen der neuen Phase nennt — erst mit „Phase wechseln"
wird umgeschaltet.

- **Geplant** — Vorbereitungsphase. Alle Felder sind änderbar, Mannschaften können frei
  ein- und ausgetragen (an-/abgemeldet) werden.
- **Laufend** — der Wettkampfbetrieb läuft. Liga, Sportjahr und Mannschaftsgröße sind
  gesperrt, bereits gemeldete Mannschaften können nicht mehr abgemeldet werden — neue
  Schützen lassen sich aber weiterhin in eine gemeldete Mannschaft nachmelden (der
  zuständige Ligaleiter wird dabei automatisch benachrichtigt). Erst jetzt erscheint an
  den Wettkampftagen der **Durchführen**-Button.
- **Abgeschlossen** — die Veranstaltung ist beendet. Das gesamte Formular ist nur noch
  lesbar, keine Nachmeldungen mehr möglich, die Veranstaltung kann nicht mehr gelöscht
  werden.

<Alert color="warning">
	Ein Rücksprung in eine frühere Phase ist <strong>nicht möglich</strong> — es gibt dafür
	bewusst keinen Button. Vor dem Umschalten auf „Laufend" oder „Abgeschlossen" also prüfen,
	ob wirklich alles vorbereitet ist.
</Alert>

## Abrechnung

Nur für Ligaleiter/Admin sichtbar. Erstellt eine Startgeld-Abrechnung für alle gemeldeten
Mannschaften der Veranstaltung, gruppiert nach Verein — Platzhalter-Mannschaften werden dabei
nicht berücksichtigt.

## Standardvorlagen

Legt je Dokumenttyp (Rückennummern, Lizenzen, Setzliste, Bogenkontrollliste, Meldezettel,
Schusszettel, Urkunde, Mannschaftsschild, Aushang) fest, welche Druckvorlage Sportleiter und
Ausrichter für diese Veranstaltung automatisch bekommen — sie können selbst keine Vorlage
auswählen. Ohne Auswahl gilt die globale Standardvorlage des jeweiligen Dokumenttyps.

## Wettkampftage

Über den grünen Button <Button color="success" size="sm"><Icon name="plus-lg" /></Button>
fügst du einen Wettkampftag hinzu (Tag-Nr., Datum, Ort/Adresse, Beginn, Ausrichter). Der
**Ausrichter** ist wichtig — nicht vergessen anzugeben, sonst hat später niemand Zugriff auf
die Durchführung dieses Tages.

Normalerweise darf der eingetragene Ausrichter den Tag auch durchführen. Möchtest du den Verein
nur als Austragungsort eintragen und die Durchführung selbst übernehmen, nimmst du das Häkchen
bei **Ausrichter ist für die Durchführung berechtigt** heraus. Der Verein bleibt dann als
Ausrichter eingetragen und sichtbar, seine Benutzer können diesen Wettkampftag aber nicht
durchführen — in der Liste steht dann der Hinweis „Durchführung durch Ligaleiter".

Sobald die Veranstaltung läuft (Phase „Laufend"), erscheint pro Wettkampftag zusätzlich ein
**Durchführen**-Button, der zur [Wettkampftag-Durchführung](/hilfe/durchfuehrungtag) führt.

## Gemeldete Mannschaften

Zeigt die Kapazität (z.B. „6 / 8 Teams gemeldet") und bietet mehrere Wege, Mannschaften
einzuschreiben:

- **Aus Vorjahr übernehmen** — übernimmt Mannschaften der Vorjahresveranstaltung (eigene
  Liga, Liga darüber = Abstiegskandidaten, Liga darunter = Aufstiegskandidaten), optional
  inkl. Schützen (Rückennummern werden 1:1 übernommen)
- **Aus Pool einschreiben** — schreibt eine bereits existierende, aber noch nicht gemeldete
  Mannschaft desselben Sportjahres ein; die Auswahlliste zeigt dabei nur Mannschaften, deren
  Wettkampfklasse zur Disziplin dieser Liga passt
- **Platzhalter** — füllt einen freien Platz mit einer Platzhalter-Mannschaft (inkl. 3
  Schützen) auf, falls es noch nicht genug echte Meldungen gibt; der Platzhalter lässt sich
  später durch die tatsächliche Mannschaft ersetzen

Die Mannschaftsnummer wird automatisch vergeben, lässt sich aber manuell fixieren
(<Icon name="lock-fill" />-Symbol) und bei Bedarf wieder auf automatische Vergabe
zurücksetzen. Eine doppelt vergebene Nummer wird mit einem Hinweis-Symbol markiert.

Abmelden (zurück in den Pool) ist nur möglich, solange die Veranstaltung noch nicht läuft.

**Einsatzübersicht** (nur Ligaleiter/Admin) zeigt, welche Schützen an welchen
Wettkampftagen bereits eingesetzt wurden — damit lässt sich schnell prüfen, ob es Verstöße
gegen die Einsatzregeln gibt. Filterbar nach einzelner Mannschaft oder für alle.

Über den Button „Nachricht an alle" lässt sich außerdem eine Broadcast-Nachricht an die
Sportleiter aller Vereine mit gemeldeten Mannschaften dieser Veranstaltung senden.

## Abweichender Spielplan

Normalerweise nutzt jeder Wettkampftag den Standard-Spielplan für die gewählte
Mannschaftsgröße. Hier kann stattdessen ein individuelles Begegnungs-Schema hinterlegt
werden — das wirkt sich auf alle künftigen Spielpläne dieser Veranstaltung aus, bereits
erstellte Spielpläne einzelner Wettkampftage bleiben unverändert. Über „Auf Standard
zurücksetzen" lässt sich die Anpassung wieder verwerfen.

Der Editor unterscheidet sich je nach Liga-Modus:

- **Satzsystem** — pro Runde und Begegnung wird der Heim-/Gast-Tabellenplatz festgelegt
  (inkl. Freilose).
- **KO-System** — der komplette Turnierbaum ist editierbar: in Runde 1 die Startpaarungen
  (Setzliste) und Scheibenzuordnung. In echten Zwischenrunden mit mehreren möglichen
  Vorrunden-Begegnungen (z.B. Halbfinale bei einem 8er-Turnier) lässt sich zusätzlich
  festlegen, aus welcher Vorrunden-Begegnung Heim- und Gast-Team kommen — so lässt sich z.B.
  eine andere Halbfinal-Paarung hinterlegen. Bronze- und Gold-Finale ergeben sich dagegen
  immer zwingend aus den Verlierern bzw. Siegern der beiden Halbfinal-Begegnungen (keine
  echte Wahl) und zeigen dort nur noch die Scheibenzuordnung als editierbar an.
