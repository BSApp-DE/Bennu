---
title: 'Anmelden, Registrieren & Passwort vergessen'
rollen: ['besucher']
---

<script>
	import { Icon, Alert } from '@sveltestrap/sveltestrap';
</script>

Diese drei zusammengehörenden Seiten führen dich zu deinem Konto bzw. legen es an.

## Anmelden

Benutzername und Passwort eingeben. Hast du dein Passwort vergessen, führt der Link
„Passwort vergessen?" zur entsprechenden Seite (siehe unten).

Ist für deinen Account eine Zwei-Faktor-Authentifizierung aktiv, folgt nach Benutzername/
Passwort ein zweiter Schritt:

- **Authenticator-App (TOTP)** — 6-stelligen Code aus deiner Authenticator-App eingeben
- **Per E-Mail** — ein Code wird automatisch an deine hinterlegte E-Mail-Adresse gesendet;
  über <Icon name="arrow-clockwise" /> lässt er sich bei Bedarf erneut anfordern

## Registrieren (Als Verein registrieren)

<Alert color="warning">
	Nur verfügbar, wenn die öffentliche Registrierung aktiviert ist — sonst leitet die Seite
	automatisch zurück zur Anmeldung.
</Alert>

Über **Als Verein registrieren** legst du als Sportleiter deinen Verein neu in der App an.
Gehört dein Verein schon zur App, registrierst du dich hier nicht neu — lass dich stattdessen
vom Sportleiter deines Vereins per E-Mail einladen.

Benötigt werden:

- **Benutzername, E-Mail-Adresse und Passwort** (zweimal, zur Bestätigung)
- **Vereinsname** — maximal 50 Zeichen
- **Region** — zur Auswahl stehen nur die untersten Regionen (ohne Unterregionen), da Vereine
  immer der untersten Region zugeordnet sind. Gibt es mehrere Regionen mit gleichem Namen,
  steht die übergeordnete Region in Klammern dahinter
- **Vereinsnummer** — die Vereinsnummer deines Landesverbandes (Großbuchstaben und Ziffern)

Erst wenn alle Felder ausgefüllt sind, lässt sich das Formular absenden. Heißt in der gewählten
Region bereits ein Verein genauso oder ist die Vereinsnummer schon vergeben, erscheint eine
entsprechende Meldung.

Beim Absenden prüft die App automatisch im Hintergrund, dass die Anfrage nicht von einem Bot
stammt. Du musst dafür nichts lösen oder anklicken — dauert die Prüfung einmal etwas länger,
erscheint kurz „Sicherheitsprüfung läuft…". Dafür brauchst du einen aktuellen Browser und eine
sichere (https-)Verbindung.

Mit der Registrierung wird dein Verein sofort angelegt, du erhältst automatisch die Rolle
**Sportleiter** und bist deinem Verein zugeordnet. Der zuständige Ligaleiter wird per
Nachricht über den neuen Verein informiert. Anschließend meldest du dich ganz normal an.

## Passwort vergessen

E-Mail-Adresse eingeben. Aus Sicherheitsgründen erscheint **immer** dieselbe
Erfolgsmeldung — unabhängig davon, ob zu dieser Adresse tatsächlich ein Konto existiert.
So lässt sich über diese Seite nicht herausfinden, welche E-Mail-Adressen im System
registriert sind.
