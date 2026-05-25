# BSApp-Liga — Fachliche Dokumentation

> Diese Datei enthält die fachliche Domänenlogik der App. Sie ergänzt `CLAUDE.md`
> (technische Konventionen) und soll verhindern, dass Domänenwissen zwischen Chats verloren geht.
> Offizielle Anwenderdokumentation: https://docs.bsapp.de/books/funktionen-der-app

---

## Domäne: Bogensport-Ligaverwaltung

BSApp-Liga verwaltet den Wettkampfbetrieb im Bogensport. Die Kernentitäten sind:

```
Region
  └── Verein (hat Vereinsmitglieder)
        └── Mannschaft (gehört zu einem Verein, optional einer Veranstaltung zugewiesen)
              └── Mannschaftsmitglied (Vereinsmitglied + Rückennummer)

Liga (hat eine Disziplin)
  └── Veranstaltung (ein Liga-Sportjahr-Event)
        └── Wettkampftag (konkreter Spieltag mit Datum, Ort, Ausrichter)
```

---

## Rollen & Berechtigungen

Verwaltet via `python manage.py seed_roles` (idempotent, läuft im Docker-Entrypoint).
Neue Permissions bei neuen Features → **immer in `seed_roles.py` ergänzen**.

| Rolle | Verantwortlichkeit | Besonderheit |
|---|---|---|
| **Sportleiter** | Verwaltet einen Verein | Mitglieder, Mannschaften, Anmeldungen |
| **Ligaleiter** | Verwaltet eine Liga | Veranstaltungen, Wettkampftage, Phasenwechsel |
| **Ausrichter** | Trefferaufnahme am Wettkampftag | Nur Leserechte; Pfeil-Tracking-Rechte folgen |
| **Admin** | Darf alles | Braucht zusätzlich `is_staff=True` am User |

> **Wichtig:** `is_staff=True` ist Pflicht für Admin-Endpoints — die Gruppe "Admin" allein reicht nicht.
> Wird der Benutzer als Admin angelegt, muss `is_staff` manuell oder im User-Create-Flow gesetzt werden.

### Sportleiter-Rechte
- `vereinsverwaltung`: view/change Verein, view/add/change/delete Vereinsmitglied
- `wettkampf`: view Disziplin/Liga/Veranstaltung/Wettkampftag (nur lesen)
- `wettkampf`: view/add/change/delete Mannschaft + Mannschaftsmitglied

### Ligaleiter-Rechte
- `vereinsverwaltung`: view Verein + Vereinsmitglied (nur lesen)
- `wettkampf`: view/add/change/delete Liga, Veranstaltung, Wettkampftag
- `wettkampf`: view/change Mannschaft (zuweisen/abmelden), view Mannschaftsmitglied

### Ausrichter-Rechte
- `vereinsverwaltung`: view Verein + Vereinsmitglied
- `wettkampf`: view Disziplin, Liga, Veranstaltung, Wettkampftag, Mannschaft, Mannschaftsmitglied
- *(Pfeil-Tracking-Permissions werden nach Feature-Migration ergänzt)*

---

## Schlüssel-Fachlichkeiten (gesammelt aus Migration)

### Sportjahr
- Das **aktuelle Sportjahr** entspricht **nicht zwingend dem Kalenderjahr** (z. B. Saison 2025/26 = Sportjahr 2025).
- Es wird **zentral in den Einstellungen** (`AppSetting key='aktuelles_sportjahr'`) gesetzt.
- Neue Mannschaften werden automatisch für das aktuelle Sportjahr angelegt.
- Wenn im Code oder Chat vom „aktuellen Sportjahr" die Rede ist → immer aus den Einstellungen lesen.

### Disziplin
- Die **Disziplin** (z. B. Recurve, Compound) ist auf der **Liga** definiert, **nicht** auf dem Wettkampftag.
- Wettkampftage erben die Disziplin implizit über `Liga → Veranstaltung → Wettkampftag`.

### Veranstaltungs-Phase
- Phase 1 = Geplant — Aufstellung änderbar, An-/Abmelden möglich
- Phase 2 = Laufend — Aufstellung **gesperrt** (`isLocked = phase >= 2`), keine neuen Mitglieder
- Phase 3 = Abgeschlossen

### Mannschaft
- Mannschaften existieren zuerst im **Pool** (kein Veranstaltungsbezug).
- Pool-Mannschaften können zu einer **Veranstaltung angemeldet** werden (Einschreiben).
- Die Kapazität pro Veranstaltung ist begrenzt (`groesse`: 4, 6 oder 8 Teams).
- Eine Mannschaft hat eine **Nummer** (Position in der Liga-Hierarchie des Vereins).
- **Rückennummern** der Mitglieder: kleinste freie ganze Zahl wird automatisch vorgeschlagen.

### Kampfrichterlizenz
- Das Feld `kampfrichter` (bool) am Vereinsmitglied darf **nur gesetzt werden**, wenn das Mitglied mit einem Benutzerkonto verknüpft ist.

### Meldedeadline
- Veranstaltungen haben eine `meldedeadline` — nach diesem Datum dürfen keine Mannschaften mehr an-/abgemeldet werden (Business-Logik liegt im Backend).

---

## Offene Feature-Migrationen

| Feature | Status | Quelle |
|---|---|---|
| Pfeil-Tracking | ⏳ offen | docs.bsapp.de → OLD/ |
| SMTP-Versand | ⏳ offen | Einstellungen-Infrastruktur vorhanden |

---

## Einstellungen (AppSetting Key-Value-Store)

| Key | Typ | Secret | Beschreibung |
|---|---|---|---|
| `aktuelles_sportjahr` | int | nein | Bestimmt das Sportjahr für neue Mannschaften |
| `smtp_host` | str | nein | SMTP-Server |
| `smtp_port` | int | nein | SMTP-Port |
| `smtp_user` | str | nein | SMTP-Benutzername |
| `smtp_password` | str | **ja** | SMTP-Passwort (write-only) |
| `smtp_from` | str | nein | Absender-E-Mail |

Neue Einstellungen: Eintrag in `SECTIONS` in `+page.svelte` der Einstellungsseite — keine Migration nötig.
