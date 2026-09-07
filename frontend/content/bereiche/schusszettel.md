---
title: 'Schusszettel'
rollen: ['ligaleiter', 'ausrichter']
---

<script>
	import { Icon, Badge, Alert } from '@sveltestrap/sveltestrap';
</script>

Auf dieser Seite (erreichbar über den Schusszettel-Button einer Begegnung in der
[Wettkampftag-Durchführung](/hilfe/durchfuehrungtag)) trägst du die Ergebnisse einer
einzelnen Begegnung ein. Der Ablauf läuft in zwei Schritten.

## 1. Schützenauswahl

Für die Schützen beider Mannschaften wählst du je 3 Personen aus den Mannschaftsmitgliedern
aus. Dafür stehen zwei Wege zur Verfügung:

- die Nummer oben im grauen Feld neben dem „#" eintragen, oder
- die Schützen der Reihe nach anklicken

Bei einem Vertipper lässt sich die Reihenfolge über die Pfeile nachträglich ändern. Der
Button „Weiter zur Eingabe" wird erst aktiv, sobald beide Seiten 3 Schützen haben.

## 2. Eingabe

Oben blau umrandet siehst du, für welchen Schützen du gerade Werte einträgst. Die Pfeilwerte
(0–10) je Satz (1–5) und Pfeil (P1/P2) trägst du direkt über die Zahlentasten deiner
Tastatur ein, der Cursor wandert danach automatisch zum nächsten Feld (Satz für Satz,
Schütze für Schütze):

- **Zifferntasten 0–9** — Pfeilwert eintragen
- **„+"** — trägt direkt eine 10 ein
- **Rücktaste/Entf** — löscht den aktuellen Wert
- **„-"** — springt zum ersten Pfeil des ersten Schützen der jeweils anderen Mannschaft

Strafpunkte lassen sich je Satz separat eintragen. Beim Speichern werden alle Pfeilwerte
und Strafpunkte ins Backend übertragen — Satz- und Matchpunkte berechnet das Backend
automatisch daraus.

### Zwischen Begegnungen wechseln

Über „Vorheriger"/„Nächster" navigierst du zu den anderen Begegnungen desselben
Wettkampftags (sortiert nach Bahnnummer, Position als <Badge color="secondary">3 / 8</Badge>
angezeigt). Bei ungespeicherten Änderungen erscheint vorher eine Warnung.

### Schützen nachträglich ändern

Über „Zurück zur Auswahl" lässt sich die Schützenauswahl noch einmal ändern:

<Alert color="warning">
	Wird die Auswahl dabei tatsächlich geändert, werden beim erneuten Speichern alle bereits
	eingetragenen Pfeilwerte dieser Begegnung gelöscht — die Eingabe beginnt dann von vorn.
	Bleibt die Auswahl unverändert, bleiben die bisherigen Werte erhalten.
</Alert>
