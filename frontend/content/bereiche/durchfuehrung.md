---
title: 'Durchführung'
rollen: ['ligaleiter', 'ausrichter']
---

<script>
	import { Button, Icon } from '@sveltestrap/sveltestrap';
</script>

Unter [Durchführung](/durchfuehrung) siehst du alle Wettkampftage von Veranstaltungen, die
gerade **laufen** (Phase „Laufend") — nach Veranstaltung gruppiert, mit Datum, Ort, Beginn,
Ausrichter und dem Status des Spielplans:

- **Kein Spielplan** — noch nicht erstellt
- **Offen** — Spielplan erstellt, noch keine Begegnung eingetragen
- **X/Y Begegnungen** — teilweise eingetragen
- **Fertig** — alle Begegnungen eingetragen

Über den blauen Button <Button color="primary" size="sm"><Icon name="play-fill" /></Button>
gelangst du zur [Durchführung des jeweiligen Wettkampftags](/hilfe/durchfuehrungtag), wo du
Ergebnisse einträgst oder dich sonst über alles Wissenswerte informierst.

Als **Ausrichter** ist der Button nur innerhalb eines Zeitfensters von einem Tag vor bis
einen Tag nach dem Wettkampftag-Datum aktiv — außerhalb davon steht dort stattdessen
„Außerhalb Zeitfenster". Ligaleiter und Admins haben jederzeit Zugriff.
