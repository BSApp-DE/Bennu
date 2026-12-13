---
title: 'Der Startbildschirm'
rollen: ['besucher', 'sportleiter', 'ausrichter', 'ligaleiter', 'admin']
---

<script>
	import { Icon } from '@sveltestrap/sveltestrap';
</script>

## Die Navbar

Oben auf jeder Seite findest du die Navigation:

- **Ligaübersicht** — führt dich zur Übersicht aller Ligen als aufklappbarer Baum (Liga →
  Unterligen). Von dort aus erreichst du für jede Liga Tabelle, Ergebnisse und
  Statistiken — mehr dazu unter [Die Ligaübersicht](/hilfe/ligauebersicht).
- **Vereine** — führt dich zu einem Auswahl-Assistenten: erst die Region wählen, dann den
  Verein aus der Liste. Auf der Vereinsseite siehst du die Schützen des Vereins mit ihrem
  Schnitt sowie den Tabellenverlauf des Vereins über die Saison.
- **Anmelden**/**Registrieren**, solange du nicht eingeloggt bist; danach dein Benutzername
  mit Profil, Nachrichten sowie „Verwaltung"/„Durchführung" (je nachdem, für welchen Bereich
  du Berechtigungen hast) und „Abmelden"
- **Farbschema** <Icon name="circle-half" /> — der Umschalter neben dem Sprachwechsler. Mehr dazu im
  Abschnitt „Farbschema: Hell, Dunkel oder System“ weiter unten.
- **Rollenwahl** <Icon name="person-badge" /> — erscheint neben dem Sprachwechsler, sobald du
  mehrere Rollen hast. Mehr dazu im Abschnitt „Rolle wechseln“ weiter unten.

## Farbschema: Hell, Dunkel oder System

Die App gibt es in einem hellen und in einem dunklen Farbschema — für alle Besucher, auch ohne
Anmeldung. Du wählst es über den Umschalter in der Navbar (neben dem Sprachwechsler). Das Symbol
zeigt dir, was gerade eingestellt ist:

- **Hell** <Icon name="sun" /> — immer das helle Farbschema.
- **Dunkel** <Icon name="moon-stars" /> — immer das dunkle Farbschema, zum Beispiel bei wenig
  Licht oder in einer abgedunkelten Halle.
- **System** <Icon name="circle-half" /> — die App übernimmt die Einstellung deines Geräts und
  wechselt mit, sobald sich diese ändert. Das ist die Voreinstellung.

Deine Wahl merkt sich der Browser auf diesem Gerät; beim nächsten Besuch ist sie sofort wieder
aktiv. Das dunkle Farbschema gilt für alle Seiten, auch für die Beamer-Ansicht und die
Diagramme. Logos stehen im dunklen Farbschema auf einer weißen Fläche, damit sie gut erkennbar
bleiben. **Gedruckte Dokumente und PDFs** (zum Beispiel Schusszettel oder Urkunden) sind davon
nicht betroffen — sie bleiben immer hell.

## Rolle wechseln

Hast du mehrere Rollen (zum Beispiel Sportleiter und Ausrichter), zeigt die Navbar neben dem
Sprachwechsler deine **aktive Rolle** <Icon name="person-badge" /> an. Mit nur einer Rolle
erscheint die Rollenwahl nicht.

- **Wechseln:** Klick auf die Rollenwahl und dann auf die gewünschte Rolle. Die aktive Rolle
  ist mit einem Haken markiert. Nach dem Wechsel lädt die Seite komplett neu.
- **Was die aktive Rolle bewirkt:** Es zählen nur die Rechte und Zuständigkeiten dieser einen
  Rolle. Als Sportleiter siehst du und bearbeitest du also nur Daten deines Vereins — auch
  wenn du zugleich Ausrichter bist. Menüs, Kacheln und Buttons passen sich entsprechend an.
- **Beim nächsten Login:** Die zuletzt gewählte Rolle ist automatisch wieder aktiv. Auch wenn
  du nur eine Rolle hast, merkt sich die App sie — kommt später eine weitere Rolle dazu, bleibt
  deine bisherige zunächst aktiv.
- **Wurde dir eine Rolle entzogen,** wechselt die App automatisch auf eine deiner übrigen
  Rollen.
- **Admins** können zum Testen auf Ligaleiter, Sportleiter oder Ausrichter schalten. In dieser
  Rolle verlierst du die Admin-Rechte und siehst nur die Daten, die dir selbst zugeordnet sind —
  so erlebst du die App genau wie jemand mit dieser Rolle. Zum Zurückschalten wählst du wieder
  „Admin".

Welche Gruppen dir zugeordnet sind, siehst du auf deinem [Profil](/hilfe/profile).

## Nächste Wettkampftage

Auf der Startseite siehst du die nächsten anstehenden Wettkampftage, **nach Datum gruppiert**.
Die Termine stehen in einer gemeinsamen Tabelle (Datum, Liga/Veranstaltung, Ort, Beginn,
Ausrichter), nach Datum gruppiert: Das Datum steht nur einmal und gilt für alle Zeilen des Tages
darunter. Je Tag siehst du sofort die ersten zwei Termine — Liga (mit Link zur Ligaseite),
Veranstaltung und Wettkampftag, Ort, Beginn und Ausrichter. Hinter dem Liganamen steht als graues
Abzeichen der **Landesverband** der Liga (z. B. „Baden" oder „Württemberg") — so erkennst du auch
bei gleichnamigen Ligen verschiedener Landesverbände sofort, welche gemeint ist. Gibt es an dem Tag mehr Termine, steht
darunter „N weitere Termine anzeigen" — ein Klick zeigt alle Termine dieses Tages, „Weniger
anzeigen" klappt sie wieder ein.

Fehlt der gesuchte Termintag noch, lädt der Button unter der Tabelle („Nächste 5 Termintage
anzeigen") die folgenden Termintage nach, ohne dass die bereits geöffneten Tage zuklappen. Der
Button verschwindet, sobald es keine weiteren Termintage mehr gibt.

Wie viele Termintage die Startseite zeigt, legt ein Admin in der Startseiten-Konfiguration fest
(„Anzahl Termintage"). Liegen viele Termine am selben Datum, belegen sie nur einen Platz in dieser
Liste — so bleiben auch die folgenden Termintage sichtbar.

## News

Ist auf der Startseite der Bereich „News" eingerichtet, siehst du dort die neuesten
Beiträge mit Bild, Titel, Datum und Textauszug. Ein Klick öffnet den ganzen Artikel; über
„Alle News anzeigen" gelangst du zur Übersicht aller Beiträge — mehr dazu unter
[News](/hilfe/news).

## Liga-Berichte

Ist auf der Startseite der Bereich „Liga-Berichte" eingerichtet, siehst du dort die
neuesten Zeitungsberichte aller Ligen mit Bild, Titel, Datum, Liga und Textauszug. Ein Klick
öffnet den ganzen Bericht; über „Alle lesen" gelangst du zur Übersicht aller Berichte — mehr
dazu unter [Berichte](/hilfe/berichte). Wie viele Berichte die Startseite zeigt, legt ein Admin
in der Startseiten-Konfiguration fest.

## App auf dem Handy installieren

Du kannst „BSApp - Bennu" wie eine App auf den Startbildschirm deines Smartphones legen.
Sie öffnet sich dann im Vollbild ohne Browserleiste und trägt das Bennu-Logo.

- **iPhone / iPad (Safari)** — Tippe auf „Teilen" und dann auf „Zum Home-Bildschirm".
- **Android (Chrome)** — Öffne das Menü (drei Punkte) und wähle „App installieren" bzw. „Zum Startbildschirm hinzufügen".
- **Computer (Chrome / Edge)** — Klicke in der Adressleiste auf das Installieren-Symbol.

Die installierte App hat keine Browserleiste und keinen Neu-laden-Button. Zum **Aktualisieren** ziehst Du am Seitenanfang mit dem Finger nach unten (Pull-to-Refresh) und lässt los, sobald das Aktualisieren-Symbol sich vollständig gedreht hat.

Die App braucht weiterhin eine Internetverbindung; Offline-Betrieb gibt es nicht.
