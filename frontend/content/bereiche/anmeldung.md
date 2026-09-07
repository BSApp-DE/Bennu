---
title: 'Anmelden, Registrieren & Passwort vergessen'
rollen: ['besucher']
---

<script>
	import { Icon, Alert } from '@sveltestrap/sveltestrap';
</script>

Diese drei zusammengehörenden Seiten führen dich zu deinem Konto.

## Anmelden

Benutzername und Passwort eingeben. Hast du dein Passwort vergessen, führt der Link
„Passwort vergessen?" zur entsprechenden Seite (siehe unten).

Ist für deinen Account eine Zwei-Faktor-Authentifizierung aktiv, folgt nach Benutzername/
Passwort ein zweiter Schritt:

- **Authenticator-App (TOTP)** — 6-stelligen Code aus deiner Authenticator-App eingeben
- **Per E-Mail** — ein Code wird automatisch an deine hinterlegte E-Mail-Adresse gesendet;
  über <Icon name="arrow-clockwise" /> lässt er sich bei Bedarf erneut anfordern

## Registrieren

<Alert color="warning">
	Nur verfügbar, wenn die öffentliche Registrierung aktiviert ist — sonst leitet die Seite
	automatisch zurück zur Anmeldung.
</Alert>

Benötigt Benutzername, E-Mail-Adresse sowie Passwort (zweimal, zur Bestätigung).

## Passwort vergessen

E-Mail-Adresse eingeben. Aus Sicherheitsgründen erscheint **immer** dieselbe
Erfolgsmeldung — unabhängig davon, ob zu dieser Adresse tatsächlich ein Konto existiert.
So lässt sich über diese Seite nicht herausfinden, welche E-Mail-Adressen im System
registriert sind.
