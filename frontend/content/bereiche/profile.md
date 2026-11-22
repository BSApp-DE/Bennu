---
title: 'Profil'
rollen: ['sportleiter', 'ausrichter', 'ligaleiter', 'admin']
---

<script>
	import { Badge, Icon } from '@sveltestrap/sveltestrap';
</script>

Auf dieser Seite (erreichbar über deinen Benutzernamen oben rechts →
<Icon name="person-gear" /> „Profil") verwaltest du deinen eigenen Account.

## Persönliche Daten

Zeigt deinen Benutzernamen (nicht änderbar) sowie deine Gruppen als
<Badge color="secondary">Badge</Badge>-Liste.

Hast du mehrere Rollen, zeigt die Liste nur die Gruppe deiner **aktiven Rolle** (plus eigene
Zusatzgruppen) — die anderen Rollen bleiben dir erhalten und erscheinen wieder, sobald du die
Rolle wechselst. Wie das geht, steht im Abschnitt „Rolle wechseln“ des Artikels [Der Startbildschirm](/hilfe/startbildschirm).

## E-Mail ändern

Änderst du die hinterlegte E-Mail-Adresse, musst du zusätzlich dein aktuelles Passwort
eingeben — bleibt die Adresse unverändert, reicht ein Klick auf Speichern ohne Passwort.

## Passwort ändern

Erfordert immer das aktuelle Passwort sowie das neue Passwort zweimal (Bestätigung).

## Zwei-Faktor-Authentifizierung (TOTP)

Zeigt den aktuellen Status als Badge (<Badge color="success">Aktiv</Badge> /
<Badge color="secondary">Inaktiv</Badge>). Einrichten erzeugt einen QR-Code zum Scannen mit
einer Authenticator-App (z.B. Google Authenticator) plus einen manuell eintragbaren Schlüssel
— bestätigt wird mit dem ersten generierten 6-stelligen Code. Deaktivieren erfordert dein
aktuelles Passwort.

## Benachrichtigungen

Legt fest, wie oft du per E-Mail über neue Nachrichten informiert wirst: Sofort, Stündlich,
Täglich oder Wöchentlich.

## Benachrichtigungskanäle (E-Mail und Telegram)

Ist der Telegram-Kanal eingerichtet, erscheint auf der Profilseite die Karte „Benachrichtigungskanäle“.
Dort schaltest Du mit je einem Schiebeschalter **E-Mail** und **Telegram** unabhängig voneinander
an oder aus – mindestens ein Kanal bleibt immer aktiv. Die Änderung wird sofort gespeichert.

- **Mit Telegram verbinden:** Nach Eingabe Deines aktuellen Passworts erzeugt der Button einen Link, der 10 Minuten gültig ist. Öffne ihn in
  Telegram und tippe auf „Start“; die Seite erkennt die Verbindung automatisch. Erst danach lässt sich
  der Telegram-Schalter nutzen.
- **Verbindung trennen:** Nach einer Rückfrage wird Telegram getrennt, der Kanal E-Mail ist danach wieder aktiv.
- **Datenschutz:** Telegram erhält nur einen Hinweis samt Link, nie den Inhalt Deiner Nachrichten.
  Gespeichert wird lediglich die Chat-Kennung.

Das Intervall für E-Mails stellst Du weiterhin im Abschnitt „Benachrichtigungen“ ein.

### Login-Code per E-Mail oder Telegram

In derselben Karte wählst Du, wohin der Code beim Anmelden geschickt wird (sofern Du keine
Authenticator-App eingerichtet hast – sie hat Vorrang). „Per Telegram“ ist nur wählbar, wenn Telegram
verbunden ist. Zur Bestätigung gibst Du Dein aktuelles Passwort ein, damit niemand mit einer fremden
Sitzung den Code umleiten kann. Beim Trennen von Telegram wird der Login-Code wieder per E-Mail geschickt.
Kommt der Telegram-Code nicht an, sendest Du ihn beim Anmelden per Klick auf „Code per E-Mail senden“.
