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
