# TICKET-20260531-555: LIGALEITER-Neue Benutzer

**Datum:** 2026-05-31
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Als Ligaleiter möchte ich neue Benutzer zu einem Verein einladen. Hierzu mögchte ich eine E-Mail eingeben bei der Benutzerzuordnung. Diese E-Mail Adresse bekommt dann eine E-Mail in der ein Link zum Registrieren beinhaltet ist. Damit kann ich Sportleiter oder Ausrichter direkt einem Verein zuordnen. Am besten das Zuordnen der Benutzer immer über die E-Mail adresse machen. Das Backend soll dann entscheiden ob ein neuer Nutzer eingeladen werden muss oder ob der Benutzer existeirt und nur zugeordnet werden muss

## Akzeptanzkriterien
Ich gebe eine EMail und eine Rolle (Sportleiter und oder Ausrichter) in die vereins/Benutzer Zuordnung ein. Es wird eine Mail versendet und der Eingeladene kann sich einen Benutzer darüber anlegen. Als Sportleiter soll das gleiche für mein Verein möglich sein.

---
## Claude's Notizen / Ausführung
**Backend:**
- `settings.py`: E-Mail-Konfiguration via Env-Variablen ergänzt (`EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL`, `FRONTEND_URL`). Standard in Dev: `console.EmailBackend` (Ausgabe im Terminal).
- Neues Modell `VereinsEinladung` (Migration 0006): `verein`, `email`, `rolle` (Sportleiter/Ausrichter), `token` (UUID), `eingeladen_von`, `erstellt_am`. Ablauf nach 7 Tagen.
- `POST /vereine/{id}/einladen`: E-Mail + Rolle als Input. Existiert User mit dieser E-Mail → sofort zuordnen + Gruppe vergeben (Status: `zugeordnet`). Existiert nicht → Einladungs-Token anlegen/aktualisieren + E-Mail versenden (Status: `eingeladen`). Bestehende Einladungen für dieselbe E-Mail+Verein werden via `update_or_create` überschrieben.
- `GET /auth/einladung/{token}`: Gibt E-Mail, Vereinsname und Rolle zurück (öffentlich, für die Registrierungsseite).
- `POST /auth/einladung/{token}/registrieren`: Username + Passwort → User anlegen, Verein-Zuordnung + Rolle setzen, Token löschen. Funktioniert auch wenn `ALLOW_REGISTRATION=False`.
- Permission für Einladung: Staff (immer), Ligaleiter (Regions-Scope), Sportleiter (nur wenn selbst `mitarbeiter` des Vereins).

**Frontend:**
- Verein-Detailseite: Dropdown durch E-Mail+Rolle-Formular ersetzt. Sportleiter-Gruppe kann nun ebenfalls einladen (Backend prüft Mitgliedschaft).
- Neue Seite `/einladung/[token]`: Lädt Token-Info, zeigt Vereinsname + Rolle, nimmt Username + Passwort an und ruft Registrierungs-Endpoint auf. Nach Erfolg Weiterleitung zur Login-Seite.
- i18n: 16 neue Keys in `de.json` und `en.json`.
