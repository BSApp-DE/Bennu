---
title: 'Anmelden, Registrieren, Zugang anfragen & Passwort vergessen'
rollen: ['besucher']
---

<script>
	import { Icon, Alert } from '@sveltestrap/sveltestrap';
</script>

Diese zusammengehörenden Seiten führen dich zu deinem Konto bzw. legen es an.

## Anmelden

Benutzername und Passwort eingeben. Hast du dein Passwort vergessen, führt der Link
„Passwort vergessen?" zur entsprechenden Seite (siehe unten).

Ist für deinen Account eine Zwei-Faktor-Authentifizierung aktiv, folgt nach Benutzername/
Passwort ein zweiter Schritt:

- **Authenticator-App (TOTP)** — 6-stelligen Code aus deiner Authenticator-App eingeben
- **Per E-Mail** — ein Code wird automatisch an deine hinterlegte E-Mail-Adresse gesendet;
  über <Icon name="arrow-clockwise" /> lässt er sich bei Bedarf erneut anfordern
- **Per Telegram** — wenn Du im [Profil](/hilfe/profile) Telegram als Kanal für den Login-Code gewählt
  hast, kommt der Code dorthin. Hast Du keinen Zugriff mehr auf Telegram, klickst Du auf dem
  Code-Schirm auf „Code per E-Mail senden“ und erhältst ihn an Deine hinterlegte Adresse.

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
  steht die übergeordnete Region in Klammern dahinter. Unter der Auswahl siehst du außerdem
  immer die komplette Einordnung deiner gewählten Region, z. B. „Deutschland › Württemberg ›
  Stuttgart" — so erkennst du auch bei gleichnamigen Regionen sicher die richtige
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

## Zugang als Ligaleiter anfragen

Du sollst Ligaleiter werden und hast noch kein Konto? Dann findest du auf der Anmeldeseite
(und auf der Registrierungsseite) den Link **Zugang als Ligaleiter anfragen**. Du brauchst
dafür keinen Login — und das funktioniert auch, wenn die öffentliche Registrierung
ausgeschaltet ist.

Folgende Angaben stehen im Formular:

- **Name** und **E-Mail-Adresse** — Pflicht, damit sich die Administratoren bei dir melden können
- **Telefon** — freiwillig
- **Region** — Pflicht, du schreibst sie einfach als Text hinein
- **Übergeordnete Liga** — freiwillig; standardmäßig „Keine übergeordnete Liga", sonst wählst du
  eine bestehende Liga aus
- **Nachricht** — Pflicht, höchstens 2000 Zeichen; ein Zähler unter dem Feld zeigt dir, wie
  viel Platz noch ist

Wie bei der Registrierung prüft die App beim Absenden automatisch im Hintergrund, dass die
Anfrage nicht von einem Bot stammt — du musst nichts lösen. Nach dem Absenden erscheint eine
grüne Bestätigung und das Formular wird geleert. Die Administratoren erhalten deine Anfrage als
Nachricht in der App und melden sich anschließend per E-Mail bei dir. Aus Sicherheitsgründen
sind pro Stunde nur wenige Anfragen möglich; erscheint die Meldung „Zu viele Anfragen",
versuche es später noch einmal.

## Passwort vergessen

E-Mail-Adresse eingeben. Aus Sicherheitsgründen erscheint **immer** dieselbe
Erfolgsmeldung — unabhängig davon, ob zu dieser Adresse tatsächlich ein Konto existiert.
So lässt sich über diese Seite nicht herausfinden, welche E-Mail-Adressen im System
registriert sind.
