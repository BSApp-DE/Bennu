---
title: 'Verein bearbeiten'
rollen: ['sportleiter']
---

<script>
	import { Button, Icon } from '@sveltestrap/sveltestrap';
</script>

Auf dieser Seite (erreichbar über [Verwaltung: Vereine](/hilfe/verwaltungvereine))
bearbeitest du die Eckdaten eines Vereins sowie seine Mannschaften.

## Eckdaten

Vereinsname, Vereinsnummer und Region sind Pflichtfelder. Optional: Webseite,
Kontakt-E-Mail, Gründungsjahr und eine Beschreibung.

## Vereinslogo

Ein Logo oder Wappen lässt sich hochladen und erscheint auf der öffentlichen Vereinsseite.

## Mannschaften verwalten

Vor dem Anlegen wählst du im Dropdown die **Wettkampfklasse** (z.B. Recurve, Compound —
vorbelegt mit „Recurve"). Über den Button
<Button color="success" size="sm"><Icon name="plus-lg" /> Neue Mannschaft</Button>
legst du damit eine weitere Mannschaft für deinen Verein an. Sie landet zunächst im **Pool** —
noch ohne Zuordnung zu einer Veranstaltung/Liga, aber bereits mit der gewählten Wettkampfklasse
sichtbar. Der Ligaleiter entscheidet anschließend, ob und in welche Veranstaltung er die
Mannschaft aufnimmt — nur Veranstaltungen der passenden Disziplin sind möglich (z.B. weil dafür
Bedarf für eine neue Liga besteht, oder als Nachmeldung zu einer bestehenden). Erst danach taucht
die Mannschaft in einer Ligatabelle auf.

Pro Mannschaft stehen vier Aktionen zur Verfügung:

- **Zur Mannschaft** <Button color="outline-primary" size="sm"><Icon name="people" /></Button>
  — öffnet die [Mannschaftsverwaltung](/hilfe/mannschaftverwalten) mit Kader, Beschreibung
  und Foto
- **Lizenzen** <Button color="outline-secondary" size="sm"><Icon name="patch-check" /></Button>
  — Startlizenzen als PDF herunterladen und ausdrucken
- **Rückennummern** <Button color="outline-secondary" size="sm"><Icon name="tag" /></Button>
  — Rückennummern-Karten als PDF herunterladen und ausdrucken
- **Löschen** <Button color="outline-danger" size="sm"><Icon name="trash" /></Button> —
  Mannschaft entfernen (mit Bestätigung)

Über den Sportjahr-Wechsler oben in der Kopfzeile lässt sich zwischen den Mannschaften
verschiedener Sportjahre wechseln.

## Zugeordnete Benutzer

Weitere Sportleiter oder Ausrichter für diesen Verein einladen: E-Mail-Adresse eingeben und
die Rolle (Sportleiter oder Ausrichter) auswählen.

Über das X neben einem zugeordneten Benutzer hebst du die Zuweisung zum Verein auf. Vorher
erscheint eine Bestätigungsabfrage mit Benutzername, Rollen und Vereinsname — erst mit
„Zuweisung aufheben" wird die Zuordnung entfernt. Es wird nur die Zuordnung zu diesem Verein
aufgehoben; Benutzerkonto und Rollen bleiben erhalten.
