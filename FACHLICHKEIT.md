# BSApp - Bennu — Fachliche Dokumentation

> Diese Datei enthält die fachliche Domänenlogik der App. Sie ergänzt `CLAUDE.md`
> (technische Konventionen) und soll verhindern, dass Domänenwissen zwischen Chats verloren geht.
> Offizielle Anwenderdokumentation: `/hilfe`-Route der App (Quelle: `frontend/content/bereiche/*.md`)
> Neue oder geänderte Features, die für App-Nutzer sichtbares Verhalten ändern, bekommen zusätzlich (nicht statt) einen `frontend/content/bereiche/*.md`-Artikel — siehe `CLAUDE.md` Feature-Workflow.

### Hilfe-Abdeckung: bewusste Ausnahmen ohne `routeHelp.ts`-Eintrag

Nicht jede Route bekommt einen eigenen Hilfe-Artikel. Bewusst **ohne** Eintrag in `frontend/src/lib/help/routeHelp.ts` (Klick auf das Hilfe-Icon fällt dort auf die `/hilfe`-Übersicht zurück):

- `/verwaltung/benutzer`, `/verwaltung/einstellungen`, `/verwaltung/homepage`, `/verwaltung/news`, `/verwaltung/news/[id]` — reine Admin-Verwaltungsseiten, als selbsterklärend eingestuft (die News-Beiträge selbst sind unter `content/bereiche/news.md` aus Leser-Sicht und das Widget im Startbildschirm-Artikel erklärt)
- `/verwaltung/about`, `/verwaltung/about/[id]` — reine Admin-Verwaltung der Zeitstrahl-Einträge (Issue #222), selbsterklärend wie News; der Leser-Artikel `content/bereiche/about.md` erklärt, dass Administratoren die Einträge pflegen
- `/nachrichten`, `/nachrichten/[id]`, `/nachrichten/neu` — Nachrichtenfunktion gilt als selbsterklärend
- `/news/[id]` — öffentliche News-Detailseite (Artikel mit Bild), selbsterklärend, vergleichbar mit der Match-Detailseite; `/news` **hat** einen Artikel (`content/bereiche/news.md`)
- `/login`, `/register`, `/passwort-vergessen`, `/zugang-anfragen` — **Ausnahme von der „ein Artikel pro Route"-Regel** (siehe `CLAUDE.md`): bekommen bewusst **einen gemeinsamen** Artikel (`content/bereiche/anmeldung.md`), da es sich um einen einzigen zusammenhängenden Auth-Flow mit trivialen Formularen handelt
- `/einladung/[token]`, `/passwort-zuruecksetzen/[token]` — Token-basierte Einmal-Flows, bewusst ohne Artikel
- `/profile` **hat** einen Artikel (`content/bereiche/profile.md`) — war zuvor ebenfalls unbelegt (diente als Test-Fallback in `hilfe.spec.ts`), wurde nachgezogen
- `/tabelle` — reiner Redirect-Stub ohne eigenen Inhalt (leitet auf `/ligen` bzw. `/ligen/[id]?tab=tabelle` um)
- `/beamer/[veranstaltung_id]` — Navbar (inkl. Hilfe-Icon) ist dort komplett ausgeblendet, reine Streaming-Ansicht

---

## Domäne: Bogensport-Ligaverwaltung

BSApp - Bennu verwaltet den Wettkampfbetrieb im Bogensport. Die Kernentitäten sind:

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

| Rolle           | Verantwortlichkeit              | Besonderheit                                  |
| --------------- | ------------------------------- | --------------------------------------------- |
| **Sportleiter** | Verwaltet einen Verein          | Mitglieder, Mannschaften, Anmeldungen         |
| **Ligaleiter**  | Verwaltet eine Liga             | Veranstaltungen, Wettkampftage, Phasenwechsel |
| **Ausrichter**  | Trefferaufnahme am Wettkampftag | Nur Leserechte; Pfeil-Tracking-Rechte folgen  |
| **Admin**       | Darf alles                      | Braucht zusätzlich `is_staff=True` am User    |

> **Wichtig:** `is_staff=True` ist Pflicht für Admin-Endpoints — die Gruppe "Admin" allein reicht nicht.
> Wird der Benutzer als Admin angelegt, muss `is_staff` manuell oder im User-Create-Flow gesetzt werden.

### Sportleiter-Rechte

- `vereinsverwaltung`: view/change Verein, view/add/change/delete Vereinsmitglied
- `wettkampf`: view Disziplin/Liga/Veranstaltung/Wettkampftag (nur lesen)
- `wettkampf`: view/add/change/delete Mannschaft + Mannschaftsmitglied

### Ligaleiter-Rechte

- `vereinsverwaltung`: view/add/change Verein (kein delete), view/add/change/delete Vereinsmitglied — alle scoped auf eigene Region(en)
- `wettkampf`: view/add/change/delete Liga, Veranstaltung, Wettkampftag
- `wettkampf`: view/add/change/delete Mannschaft + Mannschaftsmitglied — scoped auf eigene Region(en)
- `wettkampf`: view/add/change/delete Match, Passe (für Durchführung)

### Ausrichter-Rechte

- `vereinsverwaltung`: view Verein + Vereinsmitglied, add Vereinsmitglied (Nachmeldung). **Vereinsmitglieder sind nur eingeschränkt sichtbar (Issue #83):** `GET /api/mitglieder` und `GET /api/mitglieder/{id}` liefern einem Ausrichter nur Mitglieder von Vereinen, die eine Mannschaft in einer Veranstaltung haben, bei der er einen Wettkampftag ausrichtet — und nur im Fenster Wettkampftag-Datum ±1 Tag (wie bei Nachmeldungen). Außerhalb des Fensters sieht er keine Vereinsmitglieder (Liste leer, Einzelabruf 403).
- `wettkampf`: view Disziplin, Liga, Veranstaltung, Wettkampftag, Mannschaft, Mannschaftsmitglied
- `wettkampf`: add/change Mannschaftsmitglied, view/change Match, view/add/change Passe
- `wettkampf.run_wettkampftag` — Custom-Permission (Rollendiskriminator)
- **Keine Verwaltung für die Rolle Ausrichter (Frontend):** Obwohl der Ausrichter lesende Rechte auf Verein/Vereinsmitglied besitzt (die Durchführung braucht sie für die Nachmeldung), liefern ihm die Verwaltungsseiten (Vereine, Mitglieder) nur Fehler. Daher blendet das Frontend in der **aktiven Rolle `AUSRICHTER`** den Menüpunkt „Verwaltung" aus und sperrt alle Routen unter `/verwaltung` per Layout-Guard (`routes/verwaltung/+layout.svelte`, Umleitung auf `/`). Schützen meldet ein Ausrichter ausschließlich über die Durchführung nach. Gilt auch für einen Admin, der auf die Rolle Ausrichter geschaltet hat. Die Rechte selbst bleiben unverändert (Backend-Scoping greift weiterhin).

### Scoping-Regeln pro Rolle

| Rolle       | Scope                                           | Erkannt über                      |
| ----------- | ----------------------------------------------- | --------------------------------- |
| Ligaleiter  | Alle Objekte in eigener Region (+ Sub-Regionen) | `verwaltete_ligen` → BFS Regionen |
| Sportleiter | Nur eigene `zugeordnete_vereine`                | `Verein.mitarbeiter` (ManyToMany) |
| Ausrichter  | Nur Wettkampftage wo Verein = Ausrichter        | `Verein.mitarbeiter` (ManyToMany) |

**Rollen-Scopes sind additiv (Issue #83) — solange keine aktive Rolle gewählt ist:** Hat ein User mehrere Rollen (z. B. Sportleiter + Ausrichter) und sendet keinen `X-Active-Role`-Header (z. B. Extern-API, Skripte, ältere Clients), sieht er bei den Vereinsmitgliedern die **Vereinigung** der Scopes aller seiner Rollen, nicht nur den ersten Treffer. Die App selbst sendet seit dem Rollenwechsel (siehe unten) immer die aktive Rolle; dann zählt nur der Scope dieser einen Rolle. Umgesetzt in `vereinsverwaltung/utils.py:mitglieder_scope_q` (Ligaleiter: Region, Sportleiter: eigene Vereine, Ausrichter: `ausrichter_sichtbare_verein_ids`). Staff und User ohne eine dieser Rollen werden dort nicht eingeschränkt.

### Rollenwechsel (Epic Rollenswitch: Issues #110–#114)

- **Idee:** Hat ein User mehrere Rollen, wählt er in der Navbar, in welcher er gerade agiert; nur deren Rechte und Scopes zählen (statt additiv, siehe oben). Das vermeidet kumulative Rollen-Checks und die damit verbundenen Verknüpfungsfehler (z. B. blockierte die Ausrichter-Zeitfenster-Prüfung eine Nachmeldung als Sportleiter). Ohne aktive Rolle (kein Header) bleibt das bisherige, additive Verhalten.
- **Rollen-Keys** (feste Reihenfolge, zugleich Fallback-Priorität): `ADMIN`, `LIGALEITER`, `SPORTLEITER`, `AUSRICHTER`. Ermittelt aus den Diskriminator-Permissions (`wettkampf.change_liga`, `vereinsverwaltung.manage_own_verein`, `wettkampf.run_wettkampftag`), nicht aus Gruppennamen. Staff hat alle vier Rollen, alle anderen nur die, deren Diskriminator sie halten (`accounts/rollen.py:verfuegbare_rollen`).
- **Rechte je Rolle** (`permissions_fuer_rolle`): Rechte der gleichnamigen Standardgruppe aus `seed_roles.ROLES` plus direkt zugewiesene User-Permissions, **geschnitten mit den tatsächlich gehaltenen Rechten** — eine Rolle schränkt nur ein, sie erweitert nie (Security-Review #110). Wer die Rolle nicht hält, bekommt eine leere Menge; `ADMIN` = alle Permissions (nur Staff). Die gespeicherte `letzte_rolle` darf nie direkt zur Autorisierung dienen, sondern ist immer gegen `verfuegbare_rollen` zu prüfen. Direkte User-Permissions sind fachlich nicht vorgesehen (das Frontend kennt nur User→Rolle und Rolle→Recht); sie würden nur über Django-Admin entstehen und dann in jeder Rolle gelten — bewusst nicht gesondert behandelt.
- **Letzte Rolle** (`AktiveRolle`, OneToOne zum User): wird serverseitig gespeichert, auch bei nur einer Rolle (damit eine später hinzukommende Rolle die bisherige als `letzte_rolle` behält). Ist die gespeicherte Rolle nicht mehr verfügbar, gilt die erste verfügbare Rolle in fester Reihenfolge (wird persistiert, `ermittle_letzte_rolle`). Ohne Rolle: `None`.
- **API:** `GET /api/auth/rollen` → `{roles: [{key, label}], last_role}`; `PUT /api/auth/aktive-rolle` `{role}` → 200 (403 wenn Rolle nicht gehalten, 422 bei unbekanntem Key); `/api/auth/me` liefert zusätzlich `roles` und `last_role`. Mit `X-Active-Role` (auch an `/auth/me` und `/auth/profile`, Issue #112) spiegeln `permissions`, `is_staff` und `groups` nur die aktive Rolle wider (`groups`: Standardgruppe der aktiven Rolle plus eigene Gruppen); `roles` und `last_role` bleiben die des echten Users.

#### Aktive Rolle erzwingen: `X-Active-Role` (Issue #111)

- **Header:** Das Frontend sendet `X-Active-Role: ADMIN|LIGALEITER|SPORTLEITER|AUSRICHTER`. `accounts/auth.py:RollenJWTAuth` ersetzt `JWTAuth` in allen Controllern und wertet ihn nach der JWT-Prüfung aus.
- **Ohne (oder mit leerem) Header** gilt unverändert die Vereinigung aller Rollen (kompatibel zu Extern-API und bestehendem Verhalten). **Unbekannter Key → 422, nicht gehaltene Rolle → 403** — nie ein stiller Fallback auf breitere Rechte.
- **Mit gültigem Header** arbeitet der Request mit einem „effektiven User" (Kopie des Users, nur für diesen Request): `has_perm`/`has_perms`/`has_module_perms`/`get_all_permissions`/`get_group_permissions` liefern exakt `permissions_fuer_rolle`, `is_staff` ist nur in der Rolle `ADMIN` wahr, `save()` ist gesperrt. Damit respektieren alle Helper (`is_ligaleiter`, `is_sportleiter`, `is_ausrichter`, `verwaltete_liga_ids`, …) die Rolle ohne Einzeländerung; Checks müssen nicht mehr über Rollen hinweg verknüpft werden.
- **Zuordnungen je Rolle:** `verwaltete_liga_ids`/`ligaleiter_region_ids` zählen nur in der Rolle `LIGALEITER`, `sportleiter_verein_ids` nur in `SPORTLEITER`, `ausrichter_verein_ids` nur in `AUSRICHTER` (sonst leer); ohne Header und als `ADMIN` unverändert. Ein Ligaleiter+Sportleiter ist als SPORTLEITER also für keine Liga zuständig (Security-Review #111). „Schränkt ein, erweitert nie" gilt für Permissions; bei Daten-Scopes, die ohne Header per UND/Vorrang gefiltert werden, entspricht eine einzelne Rolle dem Scope eines **reinen Inhabers dieser Rolle**.
- **Admin als Rolle:** Ein Admin mit `X-Active-Role: LIGALEITER|SPORTLEITER|AUSRICHTER` verliert die Staff-Rechte (staff-only Endpoints → 403) und sieht nur seine eigenen Zuordnungen.
- **Ausnahmen (plain `JWTAuth`):** `GET /auth/rollen`, `PUT /auth/aktive-rolle` (sonst Aussperr-Risiko) sowie die Self-Service-Endpoints `/auth/me`, `/auth/profile`, `/auth/change-password`, `/auth/mfa/totp*` (nur eigenes Konto, schreiben per `user.save()`). Extern-API und `auth=None`-Endpoints unverändert. Ein Guard-Test (`test_rollen_auth.JWTAuthGuardTests`) verhindert neues plain `JWTAuth()` außerhalb von `accounts/api.py`.

#### Frontend: Rollenwahl in der Navbar (Issues #112, #113)

- **Auth-Store** (`auth.svelte.ts`): `activeRole`. Nach Login, MFA und Token-Refresh wird `/auth/me` zweimal geladen — erst ohne Header (liefert `letzte_rolle`), dann mit Header, damit `permissions`/`is_staff`/`groups` nur die aktive Rolle widerspiegeln. `hasPermission()`/`hasGroup()`/`user.is_staff` gelten dadurch automatisch für die aktive Rolle. `letzte_rolle` ist immer gesetzt (auch bei nur einer Rolle) — ein Rollenwahl-Dialog ist daher nicht nötig. Beim Logout wird `activeRole` zurückgesetzt.
- **API-Client** (`client.ts`): hängt `X-Active-Role` an jeden Request mit Token. Nicht gesendet bei Login/MFA/Refresh/öffentlichen Aufrufen und bei `/auth/rollen`, `/auth/aktive-rolle` (kein Aussperr-Risiko). Liefert ein Request mit Header 403 und die Rolle ist inzwischen nicht mehr gehalten, fällt der Client auf die `letzte_rolle` des Servers zurück und wiederholt den Request genau einmal (keine Schleife).
- **Navbar** (`RoleSwitch.svelte`, neben dem Sprachwechsler): nur eingeloggt und ab 2 Rollen sichtbar; Admin sieht alle vier Rollen (Testsicht). Auswahl speichert die Rolle serverseitig (`PUT /auth/aktive-rolle`) und lädt die **ganze Seite neu** (kein partielles Daten-Refresh).
- **Anwenderdoku:** `frontend/content/bereiche/startbildschirm.md` (Abschnitt „Rolle wechseln") und `profile.md`.

### Ausrichter-Berechtigung je Wettkampftag (Issue #72, Frontend: Issue #84)

- `Wettkampftag.ausrichter` (Verein) und die Durchführungsrechte sind getrennt: Das Boolean-Feld `ausrichter_berechtigt` (Default `True`) legt fest, ob die Benutzer des Ausrichter-Vereins **diesen** Wettkampftag durchführen dürfen. Bei `False` bleibt der Verein als Austragungsort eingetragen und öffentlich sichtbar (Ausrichtername in Public-API, Druckdaten, Startseite), die Durchführung übernimmt der Ligaleiter selbst.
- **Gesetzt** wird das Feld über `POST`/`PATCH /api/wettkampftage` von Ligaleiter (eigene Liga) und Admin (bzw. wer `change_wettkampftag` besitzt) — ein Ausrichter kann sich nicht selbst berechtigen.
- **Wirkung bei `False`** (alles Ausrichter-Wettkampftag-Abgeleitete entfällt für diesen Tag): Tag in Liste/Detail unsichtbar (404), `advance_bracket`, Vorteil, `save_schusszettel`, Nachmeldung (`add_mitglied`, `create_mitglied`), Druckdaten `mannschaftsschild`/`finalbaum` und die durch den Tag begründete Sichtbarkeit von Vereinsmitgliedern (Issue #83). Hat derselbe Verein weitere berechtigte Tage der Veranstaltung, bleiben die daraus folgenden Rechte bestehen.
- **Umsetzung:** Helper `ausrichter_wettkampftag_kwargs` / `darf_wettkampftag_ausrichten` in `vereinsverwaltung/utils.py` — überall dort, wo Ausrichter-Rechte aus `Wettkampftag.ausrichter` folgen, statt direkt `ausrichter_id in ausrichter_verein_ids(...)` zu prüfen. Ligaleiter, Admin und `change_wettkampftag`-Inhaber sind vom Flag nicht betroffen.
- **Hinweis zu `advance_bracket`:** Die Rolle Ausrichter besitzt `change_match`; früher übersprang das die Wettkampftag-/Zeitfenster-Prüfung komplett. Ausrichter werden dort jetzt immer geprüft (Wettkampftag, Berechtigung, ±1 Tag).

### Ausrichter-Zeitfenster (±1 Tag)

Der Ausrichter darf schreibend auf Wettkampfdaten zugreifen **nur ±1 Tag um das Datum seines Wettkampftags** — Backend erzwingt das serverseitig:

- `save_schusszettel`: prüft `wettkampftag.datum ± 1 Tag` + Ausrichter-Zuständigkeit
- `add_mitglied` (Nachmeldung): prüft aktiven Wettkampftag der Veranstaltung. Die Rollen-Checks (Ligaleiter: Region, Sportleiter: eigener Verein, Ausrichter: Zeitfenster) sind **additiv (ODER)** wie bei `create_mitglied` (#136): Ein Sportleiter+Ausrichter darf seine eigene Mannschaft auch außerhalb des Ausrichter-Fensters nachmelden; fremde Mannschaften nur im Fenster eines eigenen Wettkampftags
- `create_mitglied` (neues Vereinsmitglied): prüft aktiven Wettkampftag mit Mannschaft des Vereins

Frontend zeigt außerhalb des Fensters: Hinweisbox + deaktivierter Speichern-Button + Tastatur gesperrt.
In der Durchführungs-Übersicht: „Durchführen"-Button nur im Zeitfenster sichtbar.

---

## Schlüssel-Fachlichkeiten

### Sportjahr

- Das **aktuelle Sportjahr** entspricht **nicht zwingend dem Kalenderjahr** (z. B. Saison 2025/26 = Sportjahr 2025).
- Es wird **zentral in den Einstellungen** (`AppSetting key='aktuelles_sportjahr'`) gesetzt.
- Neue Mannschaften werden automatisch für das aktuelle Sportjahr angelegt.
- Wenn im Code oder Chat vom „aktuellen Sportjahr" die Rede ist → immer aus den Einstellungen lesen.

### Disziplin

- Die **Disziplin** (z. B. Recurve, Compound) ist auf der **Liga** definiert, **nicht** auf dem Wettkampftag.
- Wettkampftage erben die Disziplin implizit über `Liga → Veranstaltung → Wettkampftag`.
- Seit Issue #62 kann eine **Pool-Mannschaft** (noch keiner Veranstaltung zugeordnet) ebenfalls eine
  Disziplin tragen (`Mannschaft.disziplin`, nullable, `PROTECT`) — muss bei Meldung angegeben werden
  (Frontend-Default „Recurve", Backend-Pflichtfeld ohne Default). Wird eine Mannschaft mit gesetzter
  Disziplin einer Veranstaltung zugeordnet, deren Liga eine andere Disziplin hat, schlägt die
  Zuordnung mit 409 fehl — die Zuordnung muss disziplinrein bleiben. Die automatische Mannschafts-
  nummerierung (`_renumber`/`_nummer_doppelt_ids`) gruppiert Pool-Mannschaften entsprechend nach
  ihrer eigenen Disziplin statt in einer gemeinsamen `None`-Gruppe.

### Mannschaften aus dem Vorjahr übernehmen (Meldeweg des Ligaleiters)

- Alternative zum Pool-Weg (Sportleiter melden, Ligaleiter schreibt ein): Der Ligaleiter übernimmt Mannschaften der
  Vorsaison selbst. Bei allen Ligen **außer der untersten** ist das der Standard.
- Der Dialog zeigt drei Listen mit dem Tabellenplatz der Vorsaison: **Liga darüber** (Abstiegskandidaten = die Letzten),
  **eigene Liga** (Bestand) und **Liga darunter** (Aufstiegskandidaten = die Ersten). So lassen sich Auf- und Abstieg
  beim Übernehmen gleich mit regeln. Sichtbar sind nur Mannschaften von Vereinen der eigenen Region.
- Schalter **„Schützen mit übernehmen“**: aus = Mannschaft kommt ohne Kader (der Sportleiter ordnet neu zu); ein = Kader und
  Rückennummern werden 1:1 aus der Quell-Mannschaft kopiert, vorhandene Mitglieder der Zielmannschaft werden ersetzt.
- Schalter **„aus gleichem Sportjahr übernehmen (Ligen darunter)“**: zeigt nur die Ligen darunter im selben Sportjahr und
  schlägt „Schützen mit übernehmen“ als eingeschaltet vor.
- Es lassen sich höchstens so viele Mannschaften übernehmen, wie in der Veranstaltung noch Plätze frei sind.

### Veranstaltungs-Phase

- Phase 1 = Geplant — Aufstellung änderbar, An-/Abmelden möglich
- Phase 2 = Laufend — Aufstellung **gesperrt** für bestehende Mitglieder (Entfernen/Ändern blockiert).
  **Nachmeldung neuer Mitglieder bleibt über `add_mitglied` möglich** — das Backend blockt Nachmeldungen
  erst ab Phase Abgeschlossen (409). Bei einer Nachmeldung während Laufend wird der/die zuständige
  Ligaleiter automatisch per System-Nachricht informiert (Issue #34, siehe „Messaging-System" unten).
  Stand aktueller Codebase: das Frontend-Formular unter `/verwaltung/mannschaften/[id]` blockt das
  Hinzufügen-Formular derzeit noch pauschal per `isLocked = phase >= 2` mit — die Freischaltung dafür
  ist ein separater, noch offener Frontend-Fix (Schwester-Issue zu #34).
- Phase 3 = Abgeschlossen
- **Phasenwechsel-Regel (Issue #70, Backend erzwungen in `PATCH /api/veranstaltungen/{id}`):** Nicht-Admins (Ligaleiter u. a.) dürfen die Phase nur **genau einen Schritt vorwärts** setzen (Geplant → Laufend → Abgeschlossen); Rückwärts- und Sprung-Wechsel → 409. **Admins (`is_staff`) dürfen jeden Wechsel** (zurück und Sprünge). Gleiche Phase = No-Op; Werte außerhalb 1–3 weist das Schema mit 422 ab. Eine **abgeschlossene** Veranstaltung ist sonst gesperrt (409): Ein Admin darf sie ausschließlich per Request mit _nur_ `phase` (kleinerer Wert) wieder öffnen — jede weitere Feldänderung im selben Request (auch von Admins) → 409, es wird nichts geschrieben. Die Bestätigungsabfrage im Frontend folgt in Issue #82.

### Tabellen-Vorteil (Stern) über mehrere Wettkampftage (Issue #71, #107)

- Der Vorteil (`MannschaftVorteil`) hängt an genau einem Wettkampftag und wirkt bei Gleichstand in Matchpunkten **und** Satzdifferenz (vor dem automatischen direkten Vergleich).
- Ein Stern von Tag N gilt für den Stand nach Tag N **und** für die Vorbereitung von Tag N+1 (Tabelle vor dem Spielplan, Spielplan-Sortierung). Ab Tag N+1 beginnt eine neue Wertung.
- **Stand vor Tag X** (`before_tag`: Tabelle vor dem Spielplan, Spielplan-Sortierung, öffentliche Tabelle „nach Tag X-1“, Tabellenverlauf je Stand) nutzt den Stern des unmittelbaren Vortags. Tag 1 hat keinen Vortag → kein Stern.
- **Aktueller Stand** (ohne `before_tag`) nutzt den Stern des **letzten Tags mit gewerteten Matches**; ein bereits angelegter, leerer Folgetag verdeckt ihn nicht.
- Die Regel steckt im Berechnungskern (`_vorteil_ids` in `wettkampf/api/scoring.py`); ein explizit angegebener Wettkampftag (`wettkampftag_id`) hat Vorrang.

### Mannschaft

- Mannschaften existieren zuerst im **Pool** (kein Veranstaltungsbezug).
- Pool-Mannschaften können zu einer **Veranstaltung angemeldet** werden (Einschreiben).
- Die Kapazität pro Veranstaltung ist begrenzt (`groesse`: 4, 6 oder 8 Teams).
- Eine Mannschaft hat eine **Nummer** (Position in der Liga-Hierarchie des Vereins).
- **Rückennummern** der Mitglieder: kleinste freie ganze Zahl wird automatisch vorgeschlagen.
- **Zwei Mannschaften desselben Vereins** in einer Veranstaltung sind erlaubt. Das Frontend zeigt eine gelbe Warnung, blockiert den Vorgang aber nicht.
- **Platzhalter-Mannschaften:** Wenn eine Veranstaltung weniger Mannschaften hat als ihre `groesse`, kann ein Platzhalter eingefügt werden (Button in der Veranstaltungs-Verwaltung). Das Backend legt automatisch einen Platzhalter-Verein `PLATZ-R{region_id}` in der Region der Liga an (wird wiederverwendet) und weist 3 Platzhalter-Schützen zu. Zweck: Spielplan-Generierung und Schusszetteleingabe funktionieren ohne Fehler.
- **Pool-Filter:** Der Pool zeigt nur Mannschaften aus Vereinen in der Region (+ Sub-Regionen) der Liga — nicht alle Mannschaften des Systems.

### Benutzer-Vereins-Zuordnung (n:m)

- Benutzer können einem oder mehreren Vereinen zugeordnet sein (`Verein.mitarbeiter` ManyToMany).
- Zweck: Sportleiter und Ausrichter bekommen dadurch Kontext für „ihren" Verein.
- **Einladungssystem:** Ligaleiter und Sportleiter (nur eigener Verein) können Benutzer per E-Mail einladen.
  - Eingabe: E-Mail-Adresse + Rolle (Sportleiter oder Ausrichter)
  - User existiert bereits → direkt dem Verein zuordnen + Rolle vergeben (kein Token)
  - User existiert nicht → Einladungs-E-Mail mit Token-Link (gültig 7 Tage)
  - Registrierung via Token funktioniert auch wenn `ALLOW_REGISTRATION=False`
  - Endpunkte: `POST /api/vereine/{id}/einladen`, `GET /api/auth/einladung/{token}`, `POST /api/auth/einladung/{token}/registrieren`

### DSGVO-Löschregel (Vereinsmitglieder)

- Vereinsmitglieder, die bereits in einer Mannschaft eingesetzt wurden (`Mannschaftsmitglied`), **können nicht gelöscht werden** — historische Wettkampfdaten würden fehlen.
- Stattdessen werden die Personendaten **anonymisiert**: Geburtsjahr (auf 1900)/Nationalität/Mitgliedsnummer/Beitrittsdatum/Bio/Foto werden überschrieben bzw. gelöscht, Benutzerkonto-Verlinkung entfernt.
- **Ausnahme:** `vorname`/`nachname` bleiben unverändert erhalten — sie werden benötigt, um historische Ergebnislisten (Match-Details, Vereins-Schützentabelle, Statistiken) weiterhin nachvollziehbar darzustellen. Diese Ausnahme gilt ausschließlich für `Vereinsmitglied`/Schützen.
- Das Frontend zeigt eine gelbe Warnung mit dem Hinweis auf die DSGVO-Anonymisierung.
- Mitglieder ohne Mannschafts-Einsatz werden normal gelöscht (204).

**Zweiter Löschschritt: vollständige Anonymisierung (Issue #92)**

- Ist der Name nicht mehr erforderlich (z. B. die Person verlangt ausdrücklich auch die Löschung ihres Namens), kann ein bereits DSGVO-gelöschtes Mitglied **vollständig anonymisiert** werden: `POST /api/mitglieder/{id}/anonymisieren` überschreibt `vorname` mit `Anonym` und `nachname` mit `[DSGVO-gelöscht]`. Der Schritt ist **nicht rückgängig zu machen**; Ergebnislisten, Statistiken, Mannschaften und Druckdaten (öffentliche API, Externe API, PDFs) zeigen danach den Platzhalter, weil sie den Namen live aus `Vereinsmitglied` lesen.
- **Berechtigt** sind dieselben Rollen wie beim ersten Schritt (`delete_vereinsmitglied`): Admin, Ligaleiter (nur Mitglieder der eigenen Region) und Sportleiter (nur eigener Verein). Das Scoping liegt in einem gemeinsamen Helper (`_pruefe_loeschen_scope`), damit beide Schritte nie auseinanderlaufen.
- **Status** über zwei Zeitstempel am `Vereinsmitglied` (statt wie früher am Präfix `DSGVO-` der Mitgliedsnummer erkennbar): `dsgvo_geloescht_am` (Schritt 1) und `vollstaendig_anonymisiert_am` (Schritt 2); im Mitglieder-Response heißen sie `gdpr_deleted_at` und `fully_anonymized_at`. Altfälle mit `DSGVO-`-Mitgliedsnummer wurden per Migration 0014 mit `dsgvo_geloescht_am` markiert (Migrationszeitpunkt, das echte Löschdatum wurde nie protokolliert).
- **Regeln:** Schritt 2 ohne Schritt 1 → 409. Ein erneuter Aufruf ist idempotent (200, nichts ändert sich). **Ab Schritt 1 sind `PATCH /api/mitglieder/{id}` und das Foto-Hochladen gesperrt (409)**, damit anonymisierte Personendaten nicht über die API zurückgeschrieben werden können (Foto löschen bleibt erlaubt).
- **Frontend (Issue #94):** Auf `/verwaltung/mitglieder/[id]` zeigt ein Hinweis den DSGVO-Status; für berechtigte Nutzer erscheint bei Mitgliedern nach Schritt 1 der rote Button „Vollständig anonymisieren" mit Bestätigungs-Modal (nicht rückgängig). Ab Schritt 1 sind Formular, Biografie und Foto nur lesend (das Backend sperrt Änderungen mit 409). Der Filter „Anonymisierte anzeigen" in der Mitgliederliste (`#show-anonymisierte`) arbeitet mit `dsgvo_geloescht_am` statt mit dem Präfix der Mitgliedsnummer.
- **Automatische Nachmelde-Nachrichten:** Der Text der System-Nachricht an Ligaleiter bei Nachmeldungen enthält den Klartext-Namen (siehe Messaging-System). Beim vollständigen Anonymisieren wird er in diesen Nachrichten (`sender=None`, Betreff „Nachmeldung: …", Text beginnt mit `<Vorname> <Nachname> wurde während der laufenden …`) durch den Platzhalter ersetzt (`nachrichten/utils.py:anonymisiere_namen_in_nachmeldungen`). **Grenzen:** frei von Nutzern geschriebene Nachrichten werden nicht durchsucht; bei gleichnamigen Mitgliedern werden die Nachmelde-Nachrichten beider ersetzt (zugunsten des Datenschutzes); das Benutzerkonto (Benutzername, E-Mail) ist nicht Teil dieses Schritts.

### Datensparsamkeit: Geburtsjahr statt Geburtsdatum (Issue #91)

- Von Vereinsmitgliedern wird **nur das Geburtsjahr** gespeichert (`Vereinsmitglied.geburtsjahr`, ganze Zahl von 1900 bis zum aktuellen Jahr, Backend erzwingt das mit 422). Ein volles Geburtsdatum existiert nicht mehr.
- **Altdaten:** Die Migration (`vereinsverwaltung` 0011–0013, vorsorglich in drei Transaktionen geteilt, gegen PostgreSQL 17 geprüft) übernimmt das Jahr aus dem bisherigen Geburtsdatum; Monat und Tag gehen dabei unwiderruflich verloren. Bereits anonymisierte Altfälle (Platzhalter 1900-01-01) bleiben bei 1900. Rückwärts setzt die Migration den 1. Januar des Jahres.
- Platzhalter-Schützen, DSGVO-Anonymisierung und Importe verwenden 1900 als neutralen Wert. Die Externe API und die öffentliche API haben das Geburtsdatum nie ausgegeben und sind nicht betroffen.

### Kampfrichterlizenz

- Das Feld `kampfrichter` (bool) am Vereinsmitglied darf **nur gesetzt werden**, wenn das Mitglied mit einem Benutzerkonto verknüpft ist.

### Meldedeadline

- Veranstaltungen haben eine `meldedeadline` — nach diesem Datum dürfen keine Mannschaften mehr an-/abgemeldet werden (Business-Logik liegt im Backend).

### Region-Hierarchie: Vereine nur an unterster Ebene

- **Vereine sind immer den untersten Regionen zugeordnet** (Regionen ohne Subregionen) — eine Region, die selbst Unter-Regionen hat, ist rein organisatorisch (z.B. Landesverband) und bekommt keine direkt zugeordneten Vereine.
- Das Verein-Formular (`/verwaltung/vereine/[id]`) filtert die Regionsauswahl entsprechend: `GET /api/regionen?leaf_only=true` (Issue #89).
- Die Regionsverwaltung selbst (`/verwaltung/regionen`) sowie die Liga-Zuordnung (`/verwaltung/ligen/[id]`) zeigen weiterhin **alle** Regionen (auch übergeordnete) — Ligen können auf jeder Hierarchie-Ebene angesiedelt sein, nur Vereine nicht.

---

### Selbstregistrierung als Verein (Issue #79, Frontend: Issue #80)

- Ein Sportleiter, dessen Verein noch nicht existiert, registriert sich selbst über `POST /api/auth/register` und legt dabei seinen Verein an. Weiterhin steuerbar über `ALLOW_REGISTRATION` (403 wenn aus) und das bestehende Registrierungs-Rate-Limit.
- **Pflichtfelder zusätzlich zu Benutzerdaten:** `region_id`, `verein_name` (1–50 Zeichen, getrimmt), `verein_nummer` (getrimmt, Kleinbuchstaben werden großgeschrieben; nur Großbuchstaben und Ziffern, 1–20 Zeichen, sonst 422 — Issue #88, `abc12` und `ABC12` sind dieselbe Nummer). Fehlende Felder → 422.
- **Region:** nur die **unterste** Region (ohne Unterregionen) — Vereine hängen immer an der untersten Region (Issue #89); Region mit Unterregionen → 400, unbekannte Region → 404.
- **Identifier:** `region.get_volles_kuerzel()` + Vereinsnummer, max. 20 Zeichen (400 bei Überschreitung), 409 wenn bereits vergeben.
- **Duplikat-Check:** 409, wenn in derselben Region bereits ein Verein mit gleichem Namen existiert (case-insensitive). Die Zuordnung zu einem **bestehenden** Verein läuft nicht über die Registrierung, sondern per Einladung durch dessen Sportleiter.
- **Atomar:** Benutzer, Verein, `Verein.mitarbeiter`-Zuordnung und Gruppe `Sportleiter` entstehen in einer Transaktion (Fehler → nichts angelegt). Kein Freischalt-Workflow — der Verein ist sofort aktiv.
- **Ligaleiter-Benachrichtigung** (`nachrichten/utils.py:benachrichtige_ligaleiter_neuer_verein`, best effort — ein Fehler lässt die Registrierung nicht scheitern): System-Nachricht (`sender=None`) an `Liga.verantwortlicher` + `co_verantwortliche` aller Ligen, deren Region die Region des Vereins **oder eine übergeordnete Region** ist; dedupliziert, ohne den Akteur. Inhalt: Vereinsname, Identifier, Region, Benutzername des Sportleiters (keine E-Mail). Gemeinsame `broadcast_gruppe` bei mehreren Empfängern; kein Empfänger → kein Fehler.
- **Öffentliche Regionsliste:** `GET /api/public/regionen?leaf_only=true` liefert nur Regionen ohne Unterregionen (ohne Parameter unverändert) und enthält zusätzlich `full_abbreviation` (voller hierarchischer Kürzel-Präfix, z. B. für die Identifier-Vorschau im Registrierungsformular).
- **Captcha ohne Dienstleister (Issue #85, Frontend: Issue #86):** Schutz vor automatisiertem Spam ohne Drittanbieter, Cookies oder neue Abhängigkeiten. Modul `accounts/captcha.py`.
  - `GET /api/auth/captcha` (öffentlich) liefert eine signierte, zustandslose Aufgabe `{enabled, salt, difficulty, issued_at, expires_at, signature}` (HMAC-SHA256 über alle Felder, Schlüssel aus `SECRET_KEY`); bei `REGISTER_CAPTCHA_ENABLED=False` nur `{enabled: false}`. 403 bei `ALLOW_REGISTRATION=False`, IP-Rate-Limit 30 Aufgaben / 10 Min (429).
  - `POST /api/auth/register` erwartet zusätzlich `captcha` (Aufgabe + `nonce`) und das Honeypot-Feld `website` (muss leer bleiben). Das Frontend sucht eine Nonce, sodass `SHA-256(salt + nonce)` mindestens `difficulty` führende Null-Bits hat.
  - **Prüfreihenfolge:** 403 (Registrierung aus) → 429 (Registrierungs-Rate-Limit) → Captcha (400) → bestehende Prüfungen. Captcha-Prüfung: Honeypot leer → Lösung vorhanden → Signatur (manipuliertes `difficulty` etc. scheitert) → nicht abgelaufen → Mindestzeit → Proof-of-Work → Einmal-Verwendung (Replay-Schutz über den Cache). Jeder Fehler liefert dieselbe 400-Meldung.
  - **Einmalig:** Eine gelöste Aufgabe gilt genau für einen Versuch; das Frontend holt nach jedem Absenden eine neue. Mit mehreren Gunicorn-Workern ist dafür ein gemeinsamer Cache nötig (siehe MFA-Cache).
  - **Env:** `REGISTER_CAPTCHA_ENABLED` (Default `True`), `REGISTER_CAPTCHA_DIFFICULTY` (1–28, Default 18), `REGISTER_CAPTCHA_MIN_SECONDS` (Default 3), `REGISTER_CAPTCHA_TTL_SECONDS` (Default 3600).
  - **Grenzen:** Proof-of-Work erhöht nur die Kosten für Bots und hält entschlossene Angreifer nicht auf; das IP-Rate-Limit bleibt zusätzlich bestehen. Registrierung per Einladung ist unverändert.

### Benutzer-Änderungshistorie (Issue #77)

- Zweck: Administratoren sehen, wer wann einen Benutzer einem Verein zugeordnet/entfernt, Rollen oder Flags geändert, angelegt, gelöscht oder sein TOTP zurückgesetzt hat. Sichtbar **nur für `is_staff`**.
- Modell `user_management.BenutzerAenderung`: FKs (`benutzer`, `akteur`, `verein`) sind `SET_NULL`, Namen werden als Schnappschuss mitgespeichert (`benutzer_name`, `akteur_name`, `verein_name`) — Einträge bleiben unbegrenzt erhalten und lesbar, auch nach Löschen von Benutzer/Verein.
- Aktionen: `verein_zugeordnet`, `verein_entfernt`, `rolle_hinzugefuegt`, `rolle_entfernt`, `staff_geaendert`, `aktiv_geaendert`, `benutzer_angelegt`, `benutzer_geloescht`, `totp_zurueckgesetzt`.
- **Rolle** ist eine globale Django-Gruppe am Benutzer (nicht pro Verein). Bei `verein_*` wird daher ein Schnappschuss der Gruppen zum Änderungszeitpunkt (kommagetrennt) in `rolle` gespeichert; bei `rolle_*` der Gruppenname. `staff_geaendert`/`aktiv_geaendert` legen `{"alt": …, "neu": …}` in `details` ab.
- Protokolliert wird **nur bei tatsächlicher Änderung** (erneutes Zuordnen eines bereits zugeordneten Benutzers erzeugt keinen Eintrag) und in derselben Transaktion wie die Änderung. Akteur bei Registrierung per Einladung ist der Einlader (`eingeladen_von`).
- Hook-Punkte: `vereinsverwaltung/api.py` (`add_verein_benutzer`, `remove_verein_benutzer`, `einladen` für Bestandsnutzer), `accounts/api.py` (`register_via_einladung`), `user_management/api.py` (`create_user`, `update_user`, `delete_user`, `reset_user_totp`). Helper: `user_management/historie.py`.
- Endpoint: `GET /api/users/historie` (`is_staff`, sonst 403). Filter `benutzer_id`, `suche` (icontains auf `benutzer_name`-Schnappschuss), `aktion`, `verein_id`; Paginierung `limit` (Default 50, max. 200) / `offset`; Antwort `{items, total}`, neueste zuerst.
- Nicht protokolliert: Löschen eines Vereins (FK wird NULL, Namen-Schnappschuss bleibt in alten Einträgen).

## Öffentliche Seiten (kein Login erforderlich)

Öffentliche Seiten sind für Besucher ohne Konto — Fans, Schützen, Vereinsmitglieder ohne App-Account.
Sie nutzen ausschließlich die Public-API (`/api/public/...`, `auth=None`).

### Navigation (öffentlich)

- **Navbar**: „Ligaübersicht" und „Vereine" als öffentliche Links (links). Rechts: Auth-Links + Sprachwechsler.
- **Brand-Text**: zeigt immer „BSApp - Bennu" — kein dynamischer Liga-Name mehr.
- **`/` (Startseite)**: Allgemeine Willkommensseite — kein Redirect, kein localStorage.

### Startseiten-Modul Nächste Wettkampftage (Issues #166, #167)

Das Widget `naechste_wettkampftage` zeigt die nächsten Termine **nach Datum gruppiert**, weil bei vielen Ligen mehr Termine am selben Datum liegen, als ein flaches Limit anzeigen kann.

- **Daten:** Öffentlich ohne Login, nur Wettkampftage ab heute (Berliner Datum), alle Veranstaltungs-Phasen (Issue #38). `GET /api/homepage/naechste-termine?tage=` (Default 5, 1–50) liefert je Termintag `datum`, `anzahl` (tatsächliche Zahl der Termine), `ligen` (eindeutig, nach Name sortiert) und `termine` (gleiche Felder wie `GET /api/homepage/naechste-wettkampftage`, sortiert nach Liga-Name, Tag). Je Datum werden höchstens 200 Termine ausgeliefert (`anzahl` bleibt echt). Zwei Datenbankabfragen, unabhängig von der Zahl der Termine; das Rate-Limit der öffentlichen API gilt auch hier.
- **`tage` zählt Termintage, nicht Termine:** Ein Tag mit vielen Terminen belegt nur einen Platz; so sieht man auch die folgenden Termintage. Der alte Endpoint `naechste-wettkampftage?count=` bleibt unverändert bestehen.
- **Konfiguration:** Das Widget-Feld `count` (Startseiten-Konfiguration, `/verwaltung/homepage`) bedeutet jetzt **Anzahl Termintage** (Default 5); gespeicherte Konfigurationen funktionieren unverändert weiter.
- **Darstellung (Frontend, #167):** Eine gemeinsame Tabelle (ein Kopf: Datum, Liga/Veranstaltung, Ort, Beginn, Ausrichter), nach Datum gruppiert: Die Datumsspalte ist je Tag über alle Zeilen des Tages verbunden (`rowspan`, eigener `tbody` je Tag). Je Tag sind sofort die ersten **2 Termine** sichtbar (Liga mit Link, Veranstaltung und Tag, Ort, Beginn, Ausrichter); die Terminzeilen sind durchgehend abwechselnd weiß/grau (über Tagesgrenzen hinweg; Datumszelle und „weitere“-Zeile bleiben neutral); es gibt keine Badges neben dem Datum (Anzahl und Ligen ergeben sich aus den Zeilen und dem „weitere“-Button). Unter der Tabelle lädt der Button „Nächste N Termintage anzeigen“ weitere Tage nach (N = konfigurierte Anzahl; es wird `tage` um N erhöht und neu geladen, höchstens bis zur Backend-Grenze von 50; aufgeklappte Tage bleiben erhalten); er verschwindet, sobald das Backend weniger Tage liefert als angefragt. Gibt es mehr, klappt „N weitere Termine anzeigen“ die übrigen Termine dieses Tages auf („Weniger anzeigen“ wieder zu). Alle Termintage sind sofort sichtbar, es ist kein Klick nötig, um überhaupt Termine zu sehen.

### About-Zeitstrahl (Issue #220)

Öffentliche About-Seite mit Zeitstrahl der Projektgeschichte (Frontend: Issue #221 öffentliche Seite `/about`; Issue #222 Verwaltung `/verwaltung/about` mit Liste und Formular `/verwaltung/about/[id]`, nur Admin, Kachel „Über uns“ unter „System“). Eigenes Modell `homepage.AboutEintrag` (Datum, Titel, Text als WYSIWYG-HTML, serverseitig mit `nh3` bereinigt).

- **API:** `GET /api/homepage/about` (öffentlich, neueste zuerst); Pflege nur Admin (`is_staff`) über `/api/homepage/about/verwaltung` (Liste/Detail) sowie `POST /about`, `PATCH`/`DELETE /about/{id}`.
- **Anzeige-Regel (`display`, im Backend je Eintrag über die Gesamtmenge berechnet):** einziger Eintrag im Jahr → `year` (nur Jahreszahl); mehrere im Jahr, aber einziger in diesem Monat → `month` (Monat + Jahr); mehrere im selben Jahr **und** Monat → `day` (genaues Datum). Der Monat zählt nur innerhalb desselben Jahres.
- **Links im Text:** Im Gegensatz zu News/Berichten erlaubt der Text der About-Einträge zusätzlich `<a href>` (nur `http`/`https`/`mailto`, `rel="noopener noreferrer"`, keine weiteren Attribute). Der `RichTextEditor` zeigt die Link-Schaltfläche nur mit dem Prop `links` — aktuell nur im About-Formular, da die übrigen Backends Links entfernen würden.

### Startseiten-Modul News (Issue #97)

Kleine, datierte Beiträge für die Startseite. Eigenes Modell `homepage.NewsBeitrag` (nicht im JSON-Blob `HomepageConfig.widgets`); die Startseite bindet sie über den Widget-Typ `news` ein.

- **Rollen:** Anlegen, Ändern, Löschen und Bild-Verwaltung ausschließlich `is_staff` (Admin) — auch Ligaleiter dürfen das nicht. Lesen ist öffentlich ohne Login.
- **Felder:** Titel (1–150 Zeichen, getrimmt), Text (HTML, serverseitig auf `p, br, strong, em, h2, h3, ul, ol, li` bereinigt; nach Bereinigung nicht leer), Veröffentlichungsdatum (Default heute), optionales Artikelbild. Der Ersteller wird intern gespeichert, aber nie öffentlich ausgeliefert.
- **Sichtbarkeit:** Öffentlich nur Beiträge mit `veroeffentlicht_am <= heute`. Zukünftige Beiträge fehlen in Listen und liefern beim Detail 404; nur die Admin-Verwaltungsliste zeigt sie. Sortierung: neueste zuerst (Datum, dann ID).
- **Widget `news`:** Konfig-Feld `count` (API; gespeichert als `anzahl` im JSON-Blob, ganze Zahl 1–20, Default 3) = Anzahl der auf der Startseite gezeigten neuesten Beiträge; ungültig → 422. Link zu allen Beiträgen über `/news/alle`.
- **Verwaltung (Frontend):** `/verwaltung/news` (nur Admin, Kachel unter „System"): Tabelle mit Titel, Datum und Status „veröffentlicht"/„geplant" (Datum in der Zukunft), Löschen mit Bestätigung. `/verwaltung/news/[id]` (`neu` = Anlegen): Titel, Text (WYSIWYG), Veröffentlichungsdatum, Artikelbild (erst nach dem ersten Speichern, Prüfung Typ + 2 MB vor dem Upload). Das Widget `news` mit „Anzahl" (1–20) wird in `/verwaltung/homepage` hinzugefügt.
- **Bild:** wie Widget-Titelbild — JPEG/PNG/WebP/GIF/SVG, max. 2 MB, Inhalt per Pillow verifiziert, SVG wird zu PNG gerendert. Neuer Upload ersetzt (löscht) die alte Datei; Löschen des Beitrags oder des Bilds entfernt die Datei aus dem Storage.

### Liga-Berichte (Issue #150)

Zeitungsberichte zu einer Liga. Eigenes Modell `homepage.LigaBericht` (Tabelle neben `NewsBeitrag`, das unverändert bleibt und nur vom Admin gepflegt wird). Die Startseite bindet sie über den Widget-Typ `liga_berichte` ein; Frontend: Verwaltung `/verwaltung/berichte` (Issue #151, Admin und Ligaleiter), öffentliche Seiten `/berichte` und `/berichte/[id]`, Reiter „Berichte“ im Liga-Hub `/ligen/[liga_id]` (`?tab=berichte`, lädt nur die Berichte dieser Liga) und Startseiten-Widget `liga_berichte` mit „Alle lesen“ → `/berichte` (Issue #152). Das Detail zeigt das Bild höchstens 300×300 px, die Quelle und den Link zum Original (nur `http`/`https`, extern mit `noopener noreferrer`); Ersteller/Bearbeiter erscheinen nie öffentlich. Anwenderdoku: `bereiche/berichte.md`, `berichtdetail.md`, `verwaltungberichte.md`, `berichtbearbeiten.md`.

- **Zuordnung:** Ein Bericht gehört zu genau einer Liga. Anlegen, Ändern, Löschen und Bild-Verwaltung dürfen der Admin (`is_staff`) und **jeder** Verantwortliche oder Co-Verantwortliche dieser Liga (`Liga.verantwortlicher` + `co_verantwortliche`, über `verwaltete_liga_ids`) — nicht nur der Ersteller. Andere Rollen (Sportleiter, Ausrichter) → 403. Es gibt bewusst **keine eigene Django-Permission**: Voraussetzung sind die bestehende Permission `wettkampf.change_liga` (Ligaleiter) **und** die Zuständigkeit für die Liga — die Zuordnung allein genügt nicht, damit ein Rollenentzug auch bei verbliebener Zuordnung wirkt (Security-Review M5, #162). Das Scoping respektiert `X-Active-Role`: ein Admin in der Rolle `LIGALEITER` sieht und ändert nur seine eigenen Ligen). Ein Liga-Wechsel per PATCH verlangt Zuständigkeit für die Quell- **und** die Ziel-Liga.
- **Schutz vor Stored-DoS (Security-Review M1, #158):** Der Berichtstext ist auf 50.000 Zeichen begrenzt (vor der Bereinigung). Der automatische Auszug wird beim Speichern berechnet und in `LigaBericht.auszug` abgelegt (Migration 0007 befüllt Altberichte); die öffentlichen Lesepfade bereinigen den Volltext nie. `GET /api/homepage/liga-berichte/alle` ist paginiert (`limit` max. 200 = Default, `offset`). Das Rate-Limit der öffentlichen API (`PublicRateLimitMiddleware`) gilt zusätzlich für `/api/homepage/*`.
- **Felder:** Titel (1–150, getrimmt), Text (HTML, auf `p, br, strong, em, h2, h3, ul, ol, li` bereinigt, nach Bereinigung nicht leer), Veröffentlichungsdatum (Default heute), optionaler **Teaser** (Issue #156: reiner Text, max. 250 Zeichen, Tags werden entfernt, Leerraum zusammengefasst; steht als `auszug` auf den Karten — Widget, `/berichte`, Liga-Reiter —, nicht auf der Detailseite; leer = automatischer Auszug aus den ersten 200 Zeichen des Textes, daher kein Nachpflegen alter Berichte nötig), optionales Bild, optionale Quelle (z. B. „Aachener Zeitung“, max. 150), optionaler Link zum Original (nur `http`/`https`, max. 200).
- **Sichtbarkeit:** Öffentlich nur Berichte mit `veroeffentlicht_am <= heute`; Zukunft nur in der Verwaltung (Detail → 404). Sortierung neueste zuerst. Öffentliche Endpoints: `GET /api/homepage/liga-berichte?limit=&liga_id=`, `/liga-berichte/alle?liga_id=`, `/liga-berichte/{id}`.
- **Letzter Bearbeiter:** Es werden Ersteller und **zuletzt Bearbeitender** (+ Zeitpunkt) gespeichert; jede Änderung (PATCH, Bild-Upload, Bild-Löschen) setzt ihn neu. Die Angabe ist ausschließlich in der Verwaltung sichtbar (`GET /api/homepage/liga-berichte/verwaltung`: `erstellt_von_name`, `zuletzt_bearbeitet_von_name`, `zuletzt_bearbeitet_am`; Name = voller Name oder Benutzername, `null` bei gelöschtem User), nie in den öffentlichen Endpoints.
- **Haftung:** Mit dem Einstellen bestätigt der Ligaleiter, dass keine Urheberrechte Dritter verletzt werden und er die redaktionelle Verantwortung übernimmt (Hinweistext im Frontend, Issue #151).
- **Autor (Issue #157, #163):** Jeder Bericht hat einen Autor (Freitext, max. 100 Zeichen, reiner Text) als die Person, bei der die redaktionelle Verantwortung liegt — das kann eine andere Person sein als der Ersteller (z. B. Pressewart). Er wird **öffentlich** nur im Detail (`GET /api/homepage/liga-berichte/{id}`, Anzeige „Von …“ auf `/berichte/[id]`) ausgeliefert, nie in den Listen/Karten. Der Autor ist **Pflicht** und wird nie stillschweigend aus dem Benutzer abgeleitet (Security-Review N3: sonst würden Login-Namen öffentlich): Fehlt er beim Anlegen oder ist er leer → 422; beim Ändern bleibt ein vorhandener Autor erhalten, ein Altbericht ohne Autor verlangt beim nächsten Speichern einen (422 ohne Angabe). Altberichte bleiben bis dahin ohne Autor veröffentlicht (keine Autor-Zeile). Bild-Upload/-Löschen ändern den Autor nicht. Das Formular lässt das Feld leer (keine Vorbelegung) und sperrt Speichern ohne Autor. Datenschutz: Der Autor sollte der öffentlichen Namensnennung zugestimmt haben (Hinweis im Hilfe-Artikel). Der KI-Entwurf setzt den Autor nicht.
- **Widget `liga_berichte`:** Konfig-Feld `count` (API; gespeichert als `anzahl` im JSON-Blob, ganze Zahl 1–20, Default 3); ungültig → 422.
- **Bild:** Regeln wie News (JPEG/PNG/WebP/GIF/SVG→PNG, max. 2 MB, Pillow-Prüfung, Austausch löscht die alte Datei, Löschen des Berichts entfernt die Datei).
  Zusätzliche Härtung der gemeinsamen Bild-Helfer (Security-Review M4, #161; gilt für alle Bild-Uploads wie Berichte, News, Logos, Mitglieds-/Mannschaftsfotos): höchstens 25 Megapixel (vor dem Dekodieren geprüft), keine unnötigen Bildkopien; SVGs werden mit `defusedxml` geparst (keine Entity-/DTD-Bomben), höchstens 5.000 Elemente, verschachtelte `<use>`-Referenzen sind verboten, das Rendern hat ein Zeitlimit von 5 s — jeder Fehler ergibt 400 statt 500.
- **Bilddateien beim Löschen:** Die Datei wird bei jedem Löschen eines Berichts entfernt — auch wenn er per Kaskade mit seiner Liga verschwindet (`post_delete`-Signal, nach dem Commit; Security-Review N7, #164).
- **Link zum Original:** nur `http`/`https`, ohne Leer-/Steuerzeichen und ohne Zugangsdaten im Link (`https://vertraut.de@boese.de` → 422).
- **Fremde geplante Berichte:** Wer für die Liga nicht zuständig ist, bekommt bei einem Bericht mit Veröffentlichungsdatum in der Zukunft 404 statt 403 (die Existenz unveröffentlichter Berichte wird nicht verraten); veröffentlichte Berichte sind ohnehin öffentlich (403).

### KI-Entwurf für Liga-Berichte (Issue #154, Frontend: #155)

Im Berichtsformular kann ein Ligaleiter oder Admin einen Zeitungsbericht-Entwurf per KI erzeugen lassen. Das Ergebnis wird nie automatisch veröffentlicht: Es landet als Entwurf (Titel, Text und Teaser) im Formular und muss vom User geprüft und gespeichert werden.

- **Frontend (Issue #155):** Button „KI-Entwurf“ neben dem Textfeld im Berichtsformular (`/verwaltung/berichte/[id]`), nur sichtbar, wenn `GET /api/ki/status` `enabled` liefert (403/503/Netzwerkfehler → kein Button, kein Toast) und eine Liga gewählt ist. Modal (`KiEntwurfModal.svelte`) mit Saison + Wettkampftag/ganze Saison (aus den öffentlichen Endpoints, daher nur Bezüge mit öffentlichen Daten), Stil, Umfang, Hinweisen, Archiv- und Stilbeispiel-Option sowie Rest-Budget (€ oder Tokens). Ergebnis in leeren Editor → direkt einfügen (die Überschrift kommt ins Titelfeld, nicht in den Text); sonst Auswahl Anfügen/Überschreiben/Abbrechen (Titel und Teaser: Anfügen behält einen vorhandenen Wert, Überschreiben ersetzt ihn, ein leerer KI-Wert überschreibt nie). Danach bleibt ein Hinweis zur Faktenprüfung sichtbar; gespeichert wird erst per „Speichern“. Anwenderdoku: `bereiche/berichtbearbeiten.md`.
- **Rollen:** Admin und (Co-)Verantwortliche der jeweiligen Liga — dieselbe Zuständigkeit wie bei den Liga-Berichten (`verwaltete_liga_ids`, respektiert `X-Active-Role`), daher **keine eigene Django-Permission** und keine Änderung an `seed_roles.py`. Kein Admin-Override pro User.
- **Bezug:** eine Veranstaltung oder ein Wettkampftag der gewählten Liga (genau einer von beiden). Nur Veranstaltungen in Phase Laufend/Abgeschlossen haben öffentliche Daten (wie die öffentliche Tabelle) — sonst 404.
- **Optionen:** Stil (`sachlich`, `lebendig`, `locker-humorvoll`, `vorschau-fokus`), Umfang (`kurz` ≈ 100, `mittel` ≈ 250, `lang` ≈ 400 Wörter), freie Hinweise des Users (max. 1000 Zeichen), optional Archivdaten (Abschlusstabellen früherer Sportjahre derselben Liga, max. 3) und optional Stilbeispiele (die letzten 3 veröffentlichten Berichte der Liga, gekürzt).
- **Datenbasis (Datenschutz):** ausschließlich was die öffentlichen Seiten ohne Login zeigen — dieselben Funktionen wie `wettkampf/public_api.py` (Tabelle vor/nach dem Wettkampftag, Begegnungsergebnisse, Ort, Ausrichter). Keine User, Mitgliedsdaten, E-Mails oder internen Notizen. Die Aufbereitung ist deterministisch im Backend (`kiassistent/prompt.py`); **kein RAG und kein MCP/Function-Calling** (kleine, strukturierte Datenmenge, feste Kosten, das Modell kann keine nicht-öffentlichen Daten anfordern). Hinweise stehen in einem abgegrenzten Block `<nutzerhinweise>`, der Systemprompt behandelt ihn als Inhalt, nicht als Anweisung.
- **Ausgabe:** Das Modell antwortet mit den Kopfzeilen `TITEL: …` und `TEASER: …` und danach dem Artikel in Markdown **ohne Überschrift**. Das Backend trennt beides ab: der Titel (reiner Text, max. 150 Zeichen) kommt in das Titelfeld, der Teaser (reiner Text, max. 250 Zeichen) in das Teaserfeld; fehlt eine Zeile, ist der Wert leer. Fehlt der Titel, wird die erste Markdown-Überschrift des Artikels als Titel genommen und aus dem Text entfernt; eine im Artikel wiederholte Überschrift entfällt. Der Artikel wird in HTML gewandelt und mit der Berichts-Tag-Allowlist bereinigt (`p, br, strong, em, h2, h3, ul, ol, li`; Roh-HTML, Links, Bilder, Tabellen entfallen). Das Frontend erhält `titel`, `text_html` und `teaser`.
- **Schreibweisen im Prompt:** Eine Saison geht immer über zwei Kalenderjahre und wird als „2026/27“ angegeben (nie nur „2026“; intern ist `sportjahr` das Startjahr). Mannschaften mit der Nummer 1 werden ohne Nummer genannt („SGi Ditzingen“), erst ab Nummer 2 gehört sie zum Namen („SGi Ditzingen 2“). Beides stellt das Backend schon in den Daten sicher und der Systemprompt verlangt es zusätzlich.
- **Konfiguration (ENV, Defaults für OpenRouter, jeder OpenAI-kompatible Anbieter geht):** `KI_BASE_URL` (Default `https://openrouter.ai/api/v1`), `KI_API_KEY`, `KI_MODELL`, `KI_PERIODE` (`tag|woche|monat`), Budget `KI_BUDGET_EUR` (mit manuell gepflegten `KI_PREIS_INPUT_PRO_MIO`/`KI_PREIS_OUTPUT_PRO_MIO`) **oder** `KI_BUDGET_TOKENS`, optional `KI_REASONING`, `KI_REASONING_FORMAT`, `KI_MAX_TOKENS_PARAM`, `KI_TIMEOUT` (Gesamtfrist je Aufruf, Default 25 s; im Container auf `GUNICORN_TIMEOUT − 5 s` begrenzt, damit Gunicorn den Worker nicht vorher abschießt — der Aufruf läuft synchron im Request, Security-Review M2, #159; Abbruch per `SIGALRM`-Gesamtfrist plus `urllib3`-`total`-Timeout, ein Abbruch zählt als unsicher und behält die Budget-Schätzung), `KI_COOLDOWN_SECONDS`, `KI_REFERER`, `KI_TITEL`. Der API-Key bleibt im Backend und gelangt nie ins Frontend. Fehlt Key, Modell oder Budget (bzw. die Preise bei EUR) oder ist ein Wert ungültig, ist das Feature **aus**: `GET /api/ki/status` liefert `enabled=false`, der POST antwortet 503, das Frontend blendet den Button aus.
- **Reasoning:** Für Berichte aus strukturierten Daten reicht wenig Denkaufwand (schneller, billiger). `KI_REASONING` (`aus|niedrig|mittel|hoch` oder Anbieter-Rohwert) wird nur gesendet, wenn gesetzt (OpenRouter: `reasoning: {effort}`, sonst `reasoning_effort`). Reasoning-Tokens zählen meist zum Antwort-Limit — das Backend gibt Spielraum (je Umfang 800/1500/2200 Tokens plus Zuschlag je nach Reasoning) und wertet `finish_reason=length` als Fehler (502; das Log nennt dann `completion_tokens` und `reasoning_tokens`). Weil der Anbieter einen abgeschnittenen Aufruf abrechnet, zählt dessen echter Verbrauch zum Budget des Users (sonst ließe sich das Budget mit Reasoning-Modellen umgehen, die das Limit aufbrauchen). Mit der optionalen ENV `KI_MAX_TOKENS` lässt sich das Limit fest überschreiben.
- **Budget pro User:** je Periode (Kalender in `Europe/Berlin`; Woche ab Montag) in Euro oder Tokens aus den echten `usage`-Werten des Anbieters (fehlt `usage`, wird geschätzt, damit das Budget nicht umgangen wird). Aufgebraucht → 429 mit `periode_ende`. **Reservierung (Security-Review M3, #160):** Vor dem Aufruf wird eine pessimistische Schätzung (Prompt-Tokens + `max_tokens`) als zählender Eintrag gebucht und danach auf den echten Verbrauch korrigiert — bricht ein Worker mitten im Aufruf ab, bleibt der Betrag gebucht. Freigegeben wird nur bei sicher nicht abgerechneten Fehlern (Verbindungsfehler, HTTP ≠ 200); ein Lese-Timeout oder eine unlesbare 200-Antwort ohne Verbrauchsangabe lässt die Schätzung stehen, und **jede 200-Antwort mit `usage` zählt mit echtem Verbrauch**, auch wenn der Text unbrauchbar ist (abgeschnitten, leer, `content_filter`). Ein einzelner Aufruf kann das Budget geringfügig überschreiten (Prompt-Limit + `max_tokens`). Ein **globales Kostenlimit** setzt der Betreiber am API-Key des Anbieters, nicht in der App.
- **Missbrauchsschutz:** pro User nur ein Aufruf gleichzeitig und ein Cooldown (Default 20 s) — beides über den Django-Cache, mit mehreren Gunicorn-Workern muss ein gemeinsamer Cache konfiguriert sein (siehe MFA-Cache). Der Prompt ist hart in der Größe begrenzt.
- **Härtung (Security-Review #164):** Die Modellantwort wird auf 60.000 Zeichen gekappt und mit linearen Mustern verarbeitet (kein ReDoS); der Anbieter-Body ist auf 1 MB begrenzt (gestreamt gelesen). `KI_BASE_URL` muss `https://` nutzen (`http://` nur für localhost), bei Euro-Budget müssen beide Preise > 0 sein (sonst Feature aus — für kostenlose Modelle `KI_BUDGET_TOKENS` nutzen), der Key steht nie im `repr`. Lock, Cooldown und Budget werden vor dem aufwendigen Prompt-Aufbau geprüft. Eingefügte Texte werden entschärft (Klammer-Lookalikes, Steuer-/Unsichtbarzeichen, Zeilenumbrüche in einzeiligen Feldern), und der Systemprompt behandelt **alle** Abschnitte als reinen Inhalt. Die Abschnittsmarker sind fest (`<daten>` usw.), nicht je Anfrage zufällig.
- **Protokoll:** Modell `kiassistent.KiNutzung` (User und Liga `SET_NULL` — Abrechnungsdaten bleiben ohne Personenbezug erhalten). Prompts und Antworten werden nicht gespeichert, der API-Key wird nie geloggt.

### Liga-Hub `/ligen/[liga_id]`

Zentraler Anlaufpunkt für alle liga-spezifischen Informationen. Aufgebaut als **Tab-Interface**:

| Tab         | Key (`?tab=`)          | Inhalt                                                         |
| ----------- | ---------------------- | -------------------------------------------------------------- |
| Überblick   | `uebersicht` (default) | Beschreibung der Liga + Wettkampftage des aktuellen Sportjahrs |
| Tabelle     | `tabelle`              | Ligatabelle mit Saison- und Tagstand-Auswahl                   |
| Ergebnisse  | `ergebnisse`           | Match-Ergebnisse nach Tag; Match-Nr klickbar → Detailseite     |
| Statistiken | `statistiken`          | Schützen-Schnitt-Tabelle + Pfeilwerte pro Wettkampftag         |

- Tab-URL: `?tab=tabelle` → Deep-Linking möglich, Browser-History nicht verschmutzt (`replaceState`)
- Mobile: Tabs sind **horizontal scrollbar** (kein Umbruch), aktiver Tab scrollt automatisch ins Sichtfeld

### Match-Detailseite `/ligen/[liga_id]/match/[match_id]`

Zeigt vollständige Pfeilwerte beider Teams für eine Begegnung:

- Ergebnis-Übersichtskarte: alle 5 Sätze, Satzpunkte, Matchpunkte (grün/rot/grau je Ergebnis)
- Zwei Schützen-Tabellen (Heim / Gast): Rückennummer, Name, P1+P2 je Satz, Schnitt
- Endpunkt: `GET /api/public/matches/{match_id}` — findet Heim-Match (ungerade Scheibennummer) und Gast-Match (gerade Scheibennummer) über `(round, pairing, match_day)` (DB: `nr`, `begegnung`, `wettkampftag`)

### Ligaübersicht `/ligen` (Issue #217/#218)

**Aufklappbarer Baum mit Split-View** (nur Frontend, Datenquelle `GET /api/public/ligen`, Baum clientseitig über `parent_league_id`):

- **Baumliste** (`LigaTree.svelte`, ARIA `tree`/`treeitem`, Pfeiltasten): Chevron zum Auf-/Zuklappen, Logo, Name, rechts der Link „Details" (`/ligen/{id}`, Standard-Reiter Überblick). Kinder nach Name sortiert, Einrückung ab Ebene 6 gedeckelt.
- **Akkordeon:** Aufklappen einer Liga schließt alle Zweige außerhalb ihrer Elternkette; Zuklappen schließt auch die Unterligen. Gilt ebenso für Deep-Link, Suchauswahl und Breadcrumb.
- **Desktop (ab `lg`, 992 px):** Seitennavigation links (360 px, per Button zur schmalen Leiste mit den Logos der obersten Ligen einklappbar, Zustand in `localStorage` `ligen.sidebarCollapsed`), rechts das Detailpanel mit `LigaDetail.svelte` (gleicher Inhalt wie `/ligen/[liga_id]`, `embedded`). Zeilenklick wählt die Liga und klappt ihre Unterligen auf. Ohne Auswahl: Platzhalter „Liga auswählen", keine Vorauswahl.
- **URL-Zustand:** `?liga=<id>&tab=<reiter>&disziplin=<name>`; Deep-Link klappt die Elternkette auf, die Disziplin folgt der gewählten Liga; Disziplinwechsel löscht `liga`/`tab`.
- **Mobil:** kein Panel; Zeile mit Unterligen klappt nur auf, Blattliga öffnet `/ligen/{id}`.
- Disziplin-Reiter (feste Reihenfolge Recurve, Compound, Blankbogen, Recurve Sommer, Rest alphabetisch) und Suche (Name + Region, durchsucht alle Ligen, flache Trefferliste) bleiben. Anwenderdoku: `bereiche/ligauebersicht.md`.

### Vereine `/vereine`

**2-stufiger Wizard**:

- Schritt 1: Regions-Hierarchie als Karten (Unter-Regionen haben Diagramm-Icon + Vereins-Anzahl)
- Schritt 2: Vereine der ausgewählten Region (inkl. Sub-Regionen)
- **Suche (ohne Region)**: zeigt zwei Abschnitte — „Regionen" + „Vereine" (cross-cutting)
- **Suche (Region gewählt)**: zeigt nur Vereine der Region

---

## Durchführung: Schusszettel-Workflow

Die Schusszettel-Seite (`/durchfuehrung/[tag_id]/schusszettel/[match_id]`) läuft in zwei Phasen.

### Phase 1 — Schützenauswahl

- Je 3 Schützen für Heim- und Gast-Mannschaft aus den Mannschaftsmitgliedern auswählen
- Erst wenn beide Seiten 3 Schützen haben, ist der „Weiter"-Button aktiv
- Wurden bereits Passen gespeichert, wird Phase 2 direkt geöffnet (kein erneutes Auswählen nötig)

### Phase 2 — Eingabe

- Pfeilwerte (0–10) je Schütze, Satz (1–5) und Pfeil (P1/P2) — gesamt 60 Werte pro Begegnung (Maximum, wenn alle 5 Sätze geschossen werden)
- **Matchlänge:** Satzsieg = 2 Satzpunkte, Gleichstand (beide Summen > 0) = 1:1. Ein Match ist beendet, sobald eine Mannschaft **6 Satzpunkte** erreicht (Sieg, 2 Matchpunkte) oder es nach 5 Sätzen 5:5 steht — es dauert also **3 bis 5 Sätze**. Ein Schütze hat deshalb 3–5 Passen (6–10 Pfeile) je Match; Match-Ringsummen verschiedener Matches sind nicht direkt vergleichbar, Statistiken müssen mit Schnitt je Pfeil arbeiten (Statistik-Planung #181ff.).
- **Reihenfolge je Schütze (Regelwerk, nicht vom Programm erzwungen):** erst der höhere, dann der niedrigere Pfeilwert
  (z. B. 9 und 7, nicht 7 und 9)
- Cursor wandert automatisch vorwärts (Satz für Satz, Schütze für Schütze)
- Strafpunkte/Ringabzug je Satz separat eingebbar (Zeile „Ringabz.“), Abzug von der Satzsumme (technisch
  `strafpunkte_satz1…5` am Match). Nach aktuellem Regelwerk sind es 10 Ringe je Vergehen, bei mehreren Vergehen
  entsprechend ein Vielfaches (2 × 10).
- **Bewusste Entscheidung:** Das Programm prüft diese Regelwerk-Werte nicht (freie Eingabe, keine Validierung auf
  10 oder auf die Pfeil-Reihenfolge). Das Regelwerk müssen die Verantwortlichen kennen, nicht das Programm —
  so erfordern kleine Regeländerungen keine Programmänderung. Keine Validierung dafür einbauen.
- Speichern: schreibt alle Passen + Strafpunkte ins Backend; Punkte (Satz-/Matchpunkte) werden serverseitig berechnet

### Schützen nachträglich ändern

- Zurück zur Auswahl → Auswahl ändern → „Weiter zur Eingabe":
  - Hat sich die Auswahl **geändert**: lokale Werte + Backend-Passen werden gelöscht (save mit leeren Passen), danach frische Eingabe
  - Hat sich die Auswahl **nicht geändert**: bestehende Werte bleiben erhalten, Phase 2 öffnet mit den gespeicherten Daten
- Vergleich der Auswahl ist **mengen-basiert** (Set über Mitglieds-IDs), nicht reihenfolgenabhängig

### Prev/Next-Navigation

- Buttons „Vorheriger" / „Nächster" navigieren zwischen allen Begegnungen des Wettkampftags
- Reihenfolge: nach Bahnnummer (`nr`) sortiert
- Position als Badge angezeigt (z.B. „3 / 8")
- Bei ungespeicherten Änderungen: `window.confirm()` Warnung vor dem Wechsel
- Navigation per `goto()` innerhalb derselben Route → State wird in `loadData()` vollständig zurückgesetzt

### Backend-Regel: Passen ersetzen

- `save_schusszettel` löscht beim Speichern **zuerst alle Passen** des Matches (`Passe.objects.filter(match=match).delete()`), dann werden die neuen angelegt
- Grund: `update_or_create` würde bei Schützenwechsel Passen des alten Schützens im Backend behalten → 4 statt 3 Schützen

---

## API-Konvention: englische Feldnamen

Feldnamen in den API-Schemas (Pydantic) und TS-Interfaces sind Englisch (Regel seit 2026-11-19, Issue #202); Übersetzungen siehe [`docs/schema-glossar.md`](./docs/schema-glossar.md). Fachliche Begriffe in Texten, Datenwerten (Rollen, Phasen) und der UI bleiben Deutsch. Die Externe API (`/api/extern`) wird gesondert betrachtet und ist von der Umstellung ausgenommen. Die Umstellung der bestehenden Schemas läuft modulweise (#203–#208).

**Öffentliche API (#208) — Breaking Change:** Auch die unauthentifizierte `/api/public/*`-API nutzt seitdem englische Feldnamen und Query-Parameter (`event_id`, `league_id`, `team_id`, `match_day_id`, `leaf_only`). Externe Konsumenten der öffentlichen Daten müssen ihre Zugriffe anpassen (Mapping: Glossar, Abschnitt „Öffentliche API“). Die Druckdaten-Merge-Keys der öffentlichen Ergebnisliste bleiben unverändert.

---

## Externe App-API (`/api/extern/...`)

Die Externe App ist eine eigenständige Anwendung (z.B. Smartphone-App) zur digitalen Treffererfassung vor Ort.

### Authentifizierungsablauf (Einmal-PIN, Issue #200)

1. Ligaleiter erzeugt einen **6-stelligen Einmal-PIN** für einen Wettkampftag (`POST /api/wettkampftage/{id}/token`); gültig **30 Minuten**. Pro Wettkampftag gibt es höchstens einen offenen PIN — ein neuer ersetzt nur den offenen PIN, nie bestehende Verbindungen.
2. PIN wird an den Ausrichter vor Ort weitergegeben (Messenger / QR-Code)
3. App tauscht den PIN **einmalig** gegen einen **eigenen Bearer-Token**: `POST /api/extern/auth` (optional `geraetename`, sonst `App n`). Der PIN wird dabei verbraucht; abgelaufen/verbraucht → 401 (zählt als Fehlversuch).
4. Alle weiteren Requests senden `Authorization: Bearer <token>`; der PIN wird nicht mehr gebraucht
5. Token läuft um **23:59:59 Uhr des Folgetages** ab
6. Mehrere Apps pro Wettkampftag können parallel verbunden sein. Der Ligaleiter sieht sie (Gerätename, verbunden seit, zuletzt aktiv, Kurzfingerprint) und trennt sie einzeln oder gesammelt (`DELETE /api/wettkampftage/{id}/verbindungen[/{verbindung_id}]`) — der Token ist sofort ungültig. Den Token selbst liefert keine Verwaltungs-Antwort aus.

### Token-Modell

`WettkampftagPin` (offener PIN, OneToOne zum Wettkampftag):
| Feld | Beschreibung |
|---|---|
| `code` | 6-stelliger PIN (Zeichensatz: `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`), eindeutig |
| `valid_until` | Erzeugung + 30 Minuten |

`WettkampftagToken` (eine Zeile je verbundener App, FK `Wettkampftag.access_tokens`):
| Feld | Beschreibung |
|---|---|
| `token` | 64-Zeichen Bearer-Token (secrets.token_urlsafe) |
| `geraetename` | Gerätename der App (max. 80) |
| `expires_at` | 23:59:59 des Folgetages |
| `connected_since` / `last_active` | verbunden seit / zuletzt aktiv (Schreiben max. 1× pro 60 s) |
| `fingerprint` | Property: letzte 4 Zeichen von sha256(token), Großbuchstaben |

`Wettkampftag.app_link`: URL-Template für QR-Code (nullable) — `{match_id}` wird pro Schusszettel ersetzt; überlebt neue PINs und Trennen.

### QR-Code auf dem Schusszettel

- Der QR-Code erscheint **nur**, wenn die externe App via `PATCH /extern/app-link` ein URL-Template hinterlegt hat
- Template-Beispiel: `https://myapp.example.com/match/{match_id}`
- `{match_id}` wird beim PDF-Druck pro Begegnung durch die echte Match-ID ersetzt → jeder QR-Code zeigt auf den richtigen Deep-Link in der App
- Ohne gesetztes Template: kein QR-Code auf dem Schusszettel (sauberes Papierformular)

### Verfügbare Extern-Endpunkte

- `POST /extern/auth` — Einmal-PIN einlösen → eigener Bearer-Token
- `GET /extern/wettkampftag` — Wettkampftag-Details
- `GET /extern/spielplan` — alle Begegnungen mit Match-IDs
- `GET /extern/matches/{match_id}` — Match-Details + aktuelle Passen
- `PATCH /extern/matches/{match_id}` — Pfeilwerte + Strafpunkte speichern
- `GET /extern/tabelle` — aktuelle Ligatabelle
- `PATCH /extern/app-link` — URL-Template für QR-Codes setzen/löschen

### Brute-Force-Schutz

- `POST /extern/auth` ist durch IP-Rate-Limiting geschützt: 100 Fehlversuche / 15 Minuten → HTTP 429
- Schwellwert bewusst hoch gewählt: viele legitime Nutzer kommen bei Wettkampftagen von derselben NAT-IP

---

## Druckdaten (PDFs)

Seit Epic #70 (Issue #74-#83) läuft die PDF-Erzeugung vollständig clientseitig über **PDFme** statt serverseitig über WeasyPrint (WeasyPrint wurde komplett entfernt). Das Backend liefert nur noch Merge-Daten (JSON), das Frontend rendert das PDF im Browser (in einem Web Worker, um den Main-Thread nicht zu blockieren) aus einer Vorlage (`DruckVorlage`) + diesen Daten.

### DruckVorlage-Modell

- `dokument_typ` — einer von `rueckennummern`, `lizenzen`, `setzliste`, `bogenkontrollliste`, `meldezettel`, `ergebnisliste`, `schusszettel`, `urkunde`, `mannschaftsschild`, `abrechnung`, `finalbaum`, `aushang`
- `sichtbarkeit` — `privat` (nur Ersteller) oder `oeffentlich` (alle Ligaleiter + Admins)
- `ist_standard` — vom System geseedete Vorlagen (nicht editierbar/löschbar, per „Duplizieren" als privater Ausgangspunkt kopierbar)
- Verwaltung (Erstellen/Bearbeiten/Löschen der Vorlagen selbst): nur Ligaleiter + Admin, über die „Druckvorlagen"-Kachel im Vorlagen-Editor (PDFme-Designer)

### PDFme-Designer: "Editable"-Checkbox pro Feld (Issue #46)

Im Eigenschaften-Panel des Designers (`@pdfme/ui`) hat jedes Feld eine "Editable"-Checkbox
(technisch `readOnly` invertiert). Zwei fachlich unterschiedliche Fälle, nicht verwechseln:

- **Platzhalter (dynamisch aus Merge-Daten befüllt):** verhält sich je nach Feldtyp
  unterschiedlich — siehe `frontend/src/lib/pdf/placeholders.ts` (Text: Editable **aus**,
  `{ausdruck}` im Content; Bild/Tabelle: Editable **an**, Feldname = Merge-Key). Maßgeblich
  ist der Hinweistext im "Platzhalter"-Button-Modal des Designers, nicht diese pauschale Regel.
- **Eigene statische Inhalte** (z.B. eine vom PC hochgeladene Unterschrift für eine Urkunde,
  oder ein Text, der nicht dynamisch befüllt werden soll): Editable **muss abgehakt sein**
  (Text- und Bild-Felder gleichermaßen), sonst bleibt das Feld beim Erzeugen des Dokuments
  leer — `@pdfme/common` löst ein nicht-readOnly-Feld immer über `input[schema.name]`
  (Merge-Daten by Name) auf, ein beliebiger, nie befüllter Feldname bleibt dann schlicht leer.
  Tabellen-Felder sind hiervon ausgenommen (siehe Platzhalter-Regel oben).

### Merge-Daten-Endpoints

- `GET /api/wettkampftage/{id}/druckdaten/{dokument_typ}` — wettkampftag-weite Dokumente (alle Typen außer `ergebnisliste`, die ist öffentlich, siehe unten)
- `GET /api/mannschaften/{id}/druckdaten/{dokument_typ}` — mannschafts-scoped, aktuell nur `rueckennummern` und `lizenzen` (kein Wettkampftag-Kontext nötig). Gedacht für Sportleiter, die ihre Mannschafts-Unterlagen drucken wollen. Buttons erscheinen in der Verein-Detailseite (`/verwaltung/vereine/[id]`) für Mannschaften mit Veranstaltungszuordnung.
- `GET /api/veranstaltungen/{id}/druckdaten/{dokument_typ}` — veranstaltungs-weite Dokumente (Issue #13, Fundament für Mannschaftsschilder/Abrechnung). Standardmäßig nur Ligaleiter (eigene Liga) + Admin — kein Sportleiter-Zugriff auf diesen Scope. Ausnahme `mannschaftsschild`: zusätzlich Ausrichter erlaubt, sofern sie mindestens einen Wettkampftag dieser Veranstaltung ausrichten (analog zur sonstigen Ausrichter-Scoping-Konvention über `Wettkampftag.ausrichter`) — die Schilder werden für die reale Aufstellung am Wettkampftag gebraucht.
- `GET /api/public/ergebnisliste/{wettkampftag_id}` — einziges öffentliches (unauthentifiziertes) Druckdokument, da die Ergebnisliste für Zuschauer ohne Login gedacht ist

Zugriff auf die wettkampftag-weiten Endpoints standardmäßig über `wettkampf.view_wettkampftag` (Ligaleiter, Ausrichter, Admin, **auch Sportleiter**). Die Urkunde (`urkunde`) war in Issue #82 ursprünglich enger eingeschränkt (nur Ligaleiter/Admin/Ausrichter, kein Sportleiter). **Seit Issue #94/#95 ist das bewusst gelockert:** Sportleiter haben mittlerweile ebenfalls `wettkampf.view_druckvorlage` (für die Vorlagen-Auswahl bei Rückennummern/Lizenzen) und können darüber auch Urkunden sehen — das ist die aktuell gewollte Fachlichkeit, **kein Sicherheits-Bug** (im Security-Review nach #96/#98-#104 als False Positive eingestuft und geklärt).

### Veranstaltungsbezogene Standardvorlage (Issue #95)

Sportleiter und Ausrichter dürfen selbst **keine** Druckvorlage mehr auswählen (nur noch Ligaleiter/Admin, über `wettkampf.change_druckvorlage`). Stattdessen legt der Ligaleiter pro Veranstaltung und Dokumenttyp optional eine abweichende Standardvorlage fest (`VeranstaltungDruckVorlage`, Verwaltung in der Veranstaltungs-Detailseite unter „Standardvorlagen"). Beim Drucken lösen Sportleiter/Ausrichter automatisch auf: Veranstaltungs-Override falls gesetzt, sonst die globale `ist_standard`-Vorlage des Dokumenttyps — ohne Auswahl-Dropdown (das verschwindet automatisch, sobald der Endpoint nur eine Vorlage zurückliefert). Ligaleiter/Admin behalten die freie Auswahl unverändert.

### Rückennummer-Karte

- Zeigt: Liga-Name, Saison (Format `2025/2026`), Liga-Logo, Schützen-Name, Rückennummer
- **Kein Ausrichter-Feld** — die Rückennummer gilt für alle Wettkampftage der Veranstaltung, jeder Tag hat einen anderen Ausrichter

### Lizenznummer-Format

`{H1H2H3}{liga_id:02d}-{H4H5H6}{veranstaltung_id:03d}-{H7H8H9}{rueckennummer:02d}` — SHA256-Hash von `LN:{liga_id}:{veranstaltung_id}:{mannschaft_id}:{rueckennummer}`. Reproduzierbar, nicht geheim.

### Urkunde

Anders als alle anderen Dokumente hat die Urkunde **keinen** WeasyPrint-Vorgänger — jeder Verein druckt auf sein eigenes Briefpapier, daher ist die Standard-Vorlage bewusst minimal (nur Text-Platzhalter für Mannschaft/Saison/Liga/Platzierung, kein Logo/Rahmen/Unterschriften). Alle Mannschaften der Veranstaltung bekommen automatisch eine Urkunde (keine manuelle Auswahl, keine Beschränkung auf Top-N); Platzierung/Matchpunkte/Satzpunkte kommen aus der bestehenden Tabellen-Berechnung (`_get_tabelle`).

### Mannschaftsschild (Issue #15)

Ein A4-**Querformat**-Dokument pro Veranstaltung (nicht pro Wettkampftag), eine Seite pro Mannschaft — analog zu Setzliste/Rückennummern werden alle Mannschaftsschilder einer Veranstaltung gesammelt in einem PDF gedruckt, nicht einzeln. **Platzhalter-Mannschaften werden eingeschlossen** (bekommen ebenfalls ein Schild) — anders als bei der Startgeld-Abrechnung (Issue #14), da hier kein Geld involviert ist und die Schilder für die reale Aufstellung am Wettkampftag gebraucht werden. `mannschaft_bezeichnung` ist der Vereinsname, ergänzt um die Mannschaftsnummer nur wenn der Verein mehr als eine Mannschaft in dieser Veranstaltung hat (sonst reine Redundanz).

**Zugriff:** Ligaleiter (eigene Liga) + Admin + Ausrichter (sofern sie mindestens einen Wettkampftag dieser Veranstaltung ausrichten) — kein Sportleiter-Zugriff. Der Download-Button sitzt bewusst auf der Durchführungs-Seite (`/durchfuehrung/[tag_id]`) bei den übrigen Druckdaten-Buttons, nicht auf der Veranstaltungs-Verwaltungsseite — Ausrichter haben dort keinen Zugriff, brauchen die Schilder aber am Wettkampftag. Ruft trotzdem den veranstaltungs-weiten Endpoint auf (`scope: veranstaltung`, nicht `wettkampftag`), da alle Mannschaften der gesamten Veranstaltung ein Schild bekommen, nicht nur die am jeweiligen Tag antretenden.

### Aushang (Issue #125)

Ein-Seiten-Aushang (A4 Hochformat) für den Wettkampftag, damit Zuschauer vor Ort per QR-Code direkt zur aktuellen Ligatabelle kommen.

- **Inhalt:** Liga (mit Logo), Wettkampftag-Nr. und Saison, Datum, Beginn, Ort (Straße, PLZ + Ort, Ortsinfo; leere Teile entfallen), Ausrichter, QR-Code und ein kurzer Erklärtext. Kein neues Datenfeld am `Wettkampftag` — alles stammt aus vorhandenen Daten.
- **QR-Ziel:** `{FRONTEND_URL}/ligen/{liga_id}?tab=tabelle` (öffentliche Ligatabelle, kein Login nötig). Die URL enthält nur die Liga-ID. Die Merge-Daten liefern sie zusätzlich als Text (`qr_url`).
- **Zugriff:** wie alle wettkampftag-weiten Druckdaten über `GET /api/wettkampftage/{id}/druckdaten/aushang` mit `wettkampf.view_wettkampftag` — keine zusätzliche Rollenprüfung (bewusste Entscheidung, Issue #125).
- **Merge-Daten:** genau ein Datensatz mit `liga_name`, `saison` (`2025/2026`), `liga_logo_base64` (Platzhalter-PNG ohne Logo), `wettkampftag_nr`, `datum`, `beginn`, `ort`, `ausrichter`, `qr_base64`, `qr_url`.

## Schussreihenfolge in der Schützenauswahl

Die Reihenfolge, in der die 3 Schützen für Heim und Gast ausgewählt (oder umsortiert) werden, bestimmt die **Position im Schusszettel** (Position 1, 2, 3).

- Ausgewählte Schützen zeigen einen Positions-Badge (①②③) direkt auf dem Button
- Unterhalb der Auswahl: Schussreihenfolge-Liste mit ↑/↓-Pfeilen zum Tauschen
- Die Reihenfolge entspricht dem `heimSel[]`/`gastSel[]`-Array → Index 0 = Position 1

## Authentifizierung (MFA)

Alle Benutzer mit einer E-Mail-Adresse oder aktivem TOTP müssen beim Login einen zweiten Faktor eingeben:

- **TOTP aktiv:** 6-stelliger RFC-6238-Code aus der Authenticator-App (z. B. Aegis, Google Authenticator)
- **TOTP inaktiv + E-Mail:** 6-stelliger Einmal-Code per Mail (5 min gültig, in Dev: Konsolenausgabe)
- **Weder noch:** direkter Login (kein zweiter Faktor)

TOTP-Einrichtung im Profil (`/profile`). Admin kann TOTP eines Users zurücksetzen (Benutzerverwaltung → shield-x-Icon).
Django-Admin (`/django-admin/`) ist ebenfalls MFA-geschützt (Middleware).

## Messaging-System (Issue #96, #98–#104)

Nutzer können sich gegenseitig Nachrichten schreiben, um Mail-/SPAM-Probleme bei
organisatorischer Kommunikation zu umgehen. Kein rollenspezifisches Recht nötig — jeder
eingeloggte Nutzer hat Zugriff auf `/nachrichten`; wer wem schreiben darf, entscheidet
serverseitig eine Berechtigungsmatrix (`nachrichten/utils.py:kann_nachricht_senden_an`).

### Berechtigungsmatrix

| Von                    | An                     | Erlaubt? | Bedingung                                                                    |
| ---------------------- | ---------------------- | -------- | ---------------------------------------------------------------------------- |
| jeder                  | Admin (`is_staff`)     | ✅       | immer (Support-Kanal)                                                        |
| Admin                  | jeder                  | ✅       | immer                                                                        |
| Ligaleiter             | Sportleiter/Ausrichter | ✅       | nur wenn der Verein des Empfängers in der (BFS-)Region des Ligaleiters liegt |
| Sportleiter/Ausrichter | Ligaleiter             | ✅       | nur der/die Ligaleiter, deren Liga eine Mannschaft des eigenen Vereins hat   |
| Sportleiter/Ausrichter | Sportleiter/Ausrichter | ❌       | nie                                                                          |
| Ligaleiter             | Ligaleiter             | ❌       | nie — in keinem Issue spezifiziert, deny-by-default                          |
| jeder                  | sich selbst            | ❌       | nie                                                                          |

### Broadcast

Ligaleiter können eine Nachricht an **alle Sportleiter einer Veranstaltung** senden (z.B.
Sitzungseinladung) — `POST /api/nachrichten/broadcast`, RBAC: `veranstaltung.liga_id` muss in
`request.user.verwaltete_ligen` sein. Serverseitiger Fan-out erzeugt eine `Nachricht` pro
Empfänger mit gemeinsamer `broadcast_gruppe` (UUID); die Thread-Ansicht zeigt bei gesetzter
`broadcast_gruppe` den Hinweis „Diese Nachricht ging an N weitere Empfänger".

### Threading

Antworten referenzieren die Ursprungsnachricht über `parent` (Selbst-FK). Die Thread-Ansicht
sammelt beim Öffnen rekursiv die komplette Kette (Wurzel + alle Antworten über beliebig viele
Ebenen), chronologisch sortiert — nicht nur die direkten Antworten.

### Benachrichtigungen

Jeder Nutzer stellt im Profil Intervall und Kanal für Hinweise auf neue interne Nachrichten ein (`Benachrichtigungseinstellung.intervall`; Kanäle siehe „Telegram-Bot → Kontoverknüpfung“ — Mail und/oder Telegram, Intervall und „nur neue Nachrichten“ gelten für jeden gewählten Kanal gleich):

- **Sofort** — eine Benachrichtigung (Mail bzw. Telegram) pro neuer Nachricht (nur Hinweis + Link, nie der Nachrichtentext im Klartext)
- **Stündlich/Täglich/Wöchentlich** — Digest (Mail bzw. Telegram mit Anzahl) bündelt alle seit der letzten Benachrichtigung ungelesenen Nachrichten in einer Mail
- **Default ist Täglich** (nicht Sofort) — bewusste Entscheidung, um den Mailserver bei aktiven Threads nicht zu überlasten; Sofort bleibt explizit wählbar.

### Telegram-Bot (Issues #209, #211)

Optionaler Benachrichtigungskanal, kanal-unabhängig vom Mail-Weg (`benachrichtigungen`-App; Ereignisse getrennt von Zustellkanälen). Ohne `TELEGRAM_BOT_TOKEN` ist alles deaktiviert; `GET /api/config` liefert nur `telegram_bot_username`.

- **Öffentliche Abos** gelten pro Telegram-Konto (`TelegramAccount`, nur `chat_id` — nie Name, Telefonnummer oder E-Mail). Deep-Link `https://t.me/<bot>?start=liga_<id>` bzw. `verein_<id>`.
- **Abo erst nach Bestätigung:** `/start <payload>` zeigt „Bestätigen/Abbrechen"; erst der Bestätigen-Button legt das `PublicSubscription` an (idempotent). Unbekannte/ungültige IDs → freundliche Fehlermeldung.
- **Verwaltung im Bot:** `/abos` (Liste mit Entfernen-Buttons), `/stop`, `/stop_alle` (sofort, ohne Rückfrage), `/hilfe`, `/datenschutz`. Entfernen wirkt nur auf Abos des eigenen Chats. Nur private Chats werden bedient.
- **Blockiert:** Antwortet Telegram mit 403 (oder `my_chat_member` = kicked/left), wird `blocked_at` gesetzt (Zustellung pausiert); erneutes `/start` reaktiviert.
- **Webhook** `POST /api/telegram/webhook`: Echtheit nur über `X-Telegram-Bot-Api-Secret-Token` (sonst 403), antwortet für gültige Updates immer 200; Rate-Limit 30 Updates/Minute je Chat. Registrierung per `python manage.py telegram_set_webhook`.
- **Auslöser (Issue #212, best effort — ein Fehler lässt das Speichern nie scheitern):**
  - `MATCH_FINAL`: sobald beide Matches einer Begegnung entschieden sind (`matchpunkte` gesetzt); ausgelöst beim Speichern des Schusszettels und über die Extern-API. Der `dedupe_key` enthält das Ergebnis: erneutes Speichern ohne Änderung sendet nichts, eine Ergebnis-Korrektur sendet neu.
  - `MATCHDAY_RESULT`: sobald alle Matches des Wettkampftags entschieden sind („Tabelle aktualisiert").
  - `MATCHDAY_REMINDER`: täglich 16:00 UTC (≈ 17/18 Uhr Berlin) für alle Wettkampftage von morgen, in jeder Veranstaltungs-Phase; je Tag und Datum einmal.
  - **Empfänger:** Liga-Abonnenten immer; Verein-Abonnenten nur, wenn eine Mannschaft des Vereins an der Begegnung (Match) bzw. der Veranstaltung (Tag/Erinnerung) teilnimmt. Blockierte Konten und unbestätigte Abos werden übersprungen.
  - **Text:** kurzer deutscher Hinweis + Link auf die öffentliche Seite (`/ligen/<id>/match/<Heim-Match-ID>`, `/ligen/<id>`), nur öffentliche Daten.
- **Zustellung (Huey, `benachrichtigungen/tasks.py`):** ein Auftrag (`DeliveryLog`) je Empfänger. 3 Versuche mit exponentiellem Backoff (30 s, 60 s, 120 s); bei HTTP 429 gilt mindestens das `retry_after` von Telegram; globale Drosselung ~25 Nachrichten/s; HTTP 403 → Konto `blocked_at`, kein Retry. Das Log enthält nie Nachrichteninhalt oder Token.
- **Lokaler Test ohne Tunnel:** `python manage.py telegram_poll` holt Updates per Long-Polling (nur mit `DEBUG=True`, wie Huey-Immediate) und verarbeitet sie wie der Webhook; entfernt beim Start einen gesetzten Webhook (danach ggf. `telegram_set_webhook`). `--once` fragt nur einmal ab.
- **Kontoverknüpfung (Issue #213):** Angemeldete Benutzer erzeugen `POST /api/benachrichtigungen/telegram/link-token` (Einmal-Token, nur SHA-256-Hash gespeichert, 10 Minuten gültig, einmal nutzbar; ein neuer Token macht frühere unbenutzte ungültig; Rate-Limit 5/10 min je User) und öffnen den Deep-Link `t.me/<bot>?start=link_<token>`. Der Bot bindet den Chat an das Konto. Ist der Chat schon mit einem anderen Konto verknüpft, wird ausdrücklich abgelehnt. `GET …/telegram` liefert den Status, `DELETE …/telegram` trennt (Chat ohne öffentliche Abos wird gelöscht, mit Abos nur vom Benutzer gelöst; Telegram wird als Kanal abgewählt).
- **Kanalwahl:** `PATCH /api/auth/profile` mit `notification_channels` (`MAIL` und/oder `TELEGRAM`, mindestens einer; `GET /api/auth/me` liefert die Auswahl). Telegram ist nur wählbar, wenn ein Chat verknüpft ist (409). Default bleibt nur Mail. Ist Telegram gewählt, aber nicht zustellbar (kein erreichbarer Chat, Bot blockiert, Kanal deaktiviert), geht die Benachrichtigung ersatzweise per Mail. Telegram-Hinweise enthalten nur „Du hast eine neue Nachricht“ bzw. die Anzahl ungelesener Nachrichten plus Link auf `/nachrichten` — nie Betreff, Absender oder Inhalt. Die Zustellung hängt direkt in `_send_immediate_notification`/`_send_digest_fuer_intervall` (`nachrichten/tasks.py`); Mail-Verhalten mit den Defaults ist unverändert.
- **Löschung:** Telegram-Konten, Verknüpfungs-Tokens und Kanalwahl hängen am User und verschwinden mit `DELETE /api/users/{id}`.
- **Datenschutz:** keine Inhalte interner Nachrichten an Telegram, nur Hinweis + Link; der Bot-Token wird nie geloggt. Rechtliche Bewertung (Drittanbieter, Drittlandtransfer, Datenschutzerklärung, Verarbeitungsverzeichnis) siehe [`docs/datenschutz-telegram.md`](./docs/datenschutz-telegram.md) — **vor Produktivbetrieb abzuarbeiten** (Issue #216). Web Push/App-Badge (#153) wird später als weiterer Kanal-Adapter ergänzt und ist unabhängig davon.

### Automatische System-Nachrichten

Neben Nutzer-zu-Nutzer-Nachrichten kann das Backend auch selbst Nachrichten erzeugen (`sender=None`,
schema-seitig erlaubt) — für den Empfänger identisch zu einer normalen Nachricht (inkl. Mail-Digest/
Sofort-Benachrichtigung), im Absenderfeld aber ohne Nutzer.

- **Nachmeldung während Laufend** (Issue #34, `nachrichten/utils.py:benachrichtige_ligaleiter_nachmeldung`):
  Wird über `POST /api/mannschaften/{id}/mitglieder` (`add_mitglied`) während Veranstaltungsphase
  Laufend ein neues Mitglied nachgemeldet — egal ob durch Sportleiter oder Ausrichter ausgelöst —,
  bekommen `Liga.verantwortlicher` und alle `Liga.co_verantwortliche` je eine automatische Nachricht
  (dedupliziert, Akteur selbst ausgeschlossen falls er/sie zufällig Ligaleiter ist). Bei mehreren
  Empfängern gemeinsame `broadcast_gruppe`, analog zum Broadcast-Muster oben. Best effort: ein Fehler
  beim Erzeugen der Nachricht lässt die Nachmeldung selbst nicht fehlschlagen.

### Zugangsanfrage Ligaleiter (Issue #95)

Wer Ligaleiter sein soll, aber noch kein Konto hat, erreicht die Administratoren über eine öffentliche Form (Frontend: eigenes Ticket). Die Anfrage landet als automatische System-Nachricht im Nachrichtensystem der Admins — kein neues Modell, kein Status-Workflow, keine Bestätigungsmail, kein automatisches Konto; der Admin meldet sich selbst per E-Mail.

- **Endpoint:** `POST /api/public/zugang-anfragen` (ohne Login, 204). Felder: Name (Pflicht, ≤100), E-Mail (Pflicht), Telefon (optional, ≤30, nur Ziffern und `+ ( ) - /` und Leerzeichen), Region (Pflicht, Freitext, ≤100), übergeordnete Liga (optional, bestehende Liga; unbekannte ID → 404), Nachricht (Pflicht, HTML aus dem `RichTextEditor`, serverseitig mit `nh3` bereinigt, 1–2000 Zeichen gemessen am Klartext). Einzeiler-Felder dürfen keine Zeilenumbrüche enthalten (Mail-/Header-Injection).
- **Schutz:** Proof-of-Work-Captcha + Honeypot `website` (siehe „Captcha ohne Dienstleister"), Challenge über `GET /api/public/zugang-anfragen/captcha` — unabhängig von `ALLOW_REGISTRATION` (der Registrierungs-Endpoint `/api/auth/captcha` bleibt unverändert). Rate-Limit pro IP: 5 Anfragen/Stunde (jede Anfrage zählt, auch fehlgeschlagene) → 429. Prüfreihenfolge: Rate-Limit → Captcha (einheitliche 400) → Liga-Lookup (404) → Versand.
- **Empfänger:** jeder aktive `is_staff`-User erhält genau eine Nachricht (`sender=None`, Betreff „Anfrage Ligaleiter-Zugang: {Name}"), bei mehreren gemeinsame `broadcast_gruppe`. Der Text enthält Name, E-Mail, Telefon (oder „-"), Region, übergeordnete Liga (oder „Keine übergeordnete Liga") und die Nachricht; Einzeiler-Felder werden HTML-escapt, da die Nachrichtenansicht den Text als (sanitisiertes) HTML rendert. Best effort: Fehler werden ohne personenbezogene Daten geloggt; kein aktiver Admin ist kein Fehler. Benachrichtigungsmails enthalten wie immer nie den Nachrichtentext.

Mails laufen über die zentrale Ratenbegrenzung (siehe CLAUDE.md „Mail-Versand & Rate-Limiting").

## Saison-Simulator (Issues #195, #196)

Schätzt am laufenden Satzsystem-Wettkampfbetrieb, mit welcher Wahrscheinlichkeit jede Mannschaft welchen Endplatz erreicht (inkl. Meister-, Aufstiegs- und Abstiegswahrscheinlichkeit). **Immer eine Schätzung**, nie ein Ergebnis.

- **Auf-/Abstiegsplätze:** je Veranstaltung vom Ligaleiter/Admin unter `/verwaltung/veranstaltungen/[id]` gepflegt (`aufstiegsplaetze`/`abstiegsplaetze`, Summe ≤ Ligagröße; nicht vom Besucher). Aufsteiger sind die ersten, Absteiger die letzten Tabellenplätze.
- **Modell:** Matchmodell der Matchprognose (`wettkampf/match_model.py`: Satzsumme je Mannschaft als diskrete Normalverteilung aus Mittel/Std der bisherigen Teamsätze, Zustands-DP bis 6 Satzpunkte bzw. 5:5). Je Resttag werden die Paarungen nach dem Spielplan-Template (`custom_spielplan` oder `_SPIELPLAENE[groesse]`) aus der simulierten Tabelle gebildet (`ranked[home_pos-1]`, `0` = Freilos); Sortierregeln wie die echte Tabelle (Matchpunkte, Satzdifferenz, Direktvergleich, Startposition). 2000 Läufe, deterministischer Seed aus Veranstaltung + Datenstand (`wettkampf/saison_simulation.py`).
- **Nicht simuliert:** der manuelle **Vorteil (Stern)**; ein Wettkampftag mit mindestens einem gewerteten Match gilt als gespielt (nur Tage ganz ohne Ergebnisse sind Resttage). Nur Satzsystem-Ligen (K.-o. → `knockout_mode`); mindestens 10 Sätze je Mannschaft, sonst `not_enough_data`. Ohne Resttage gilt die echte Tabelle (100 %).
- **Bereitstellung:** keine Berechnung im Request. Das Ergebnis liegt in `SaisonSimulation` (eine Zeile je Veranstaltung). Der Huey-Job `wettkampf.tasks.simuliere_saison` (Worker-Service) rechnet es; die Zeile wird gelöscht, wenn die Veranstaltung nicht mehr „Laufend“ oder K.-o. ist.
- **Auslöser (entprellt):** nach `save_schusszettel`, Extern-`PATCH /matches/{id}` und Phasenwechsel ruft `plane_saison_simulation` den Job mit 60 s Verzögerung auf; ein Cache-Lock (`saisonsim:{id}`, 60 s, geteilter Cache über alle Gunicorn-Worker) erlaubt höchstens einen Lauf je Veranstaltung und Minute. Fehler beim Planen brechen den Request nie ab (Log ohne personenbezogene Daten). Im Huey-Immediate-Modus (Dev) läuft der Job synchron und ohne Debounce; in der Test-Suite sind die Auslöser standardmäßig aus (`SAISON_SIMULATION_TRIGGERS`). Ohne laufenden Worker bleibt der Zustand `not_calculated`.
- **Endpoint:** `GET /api/public/veranstaltungen/{id}/saison-simulation` (öffentlich, Phase Laufend/Abgeschlossen sonst 404) liest nur die gespeicherte Zeile. Zustände (`reason`): `not_calculated`, `not_enough_data`, `not_running` (abgeschlossen), `knockout_mode`.

## Offene Features

| Feature                                                            | Status    | Hinweis                                                                    |
| ------------------------------------------------------------------ | --------- | -------------------------------------------------------------------------- |
| Ergebnisse-Tab (Match-Ergebnisse pro Tag)                          | ✅ fertig | `PublicErgebnisse.svelte`                                                  |
| Statistiken-Tab (Schützen-Schnitt, Pfeilwerte)                     | ✅ fertig | `PublicStatistiken.svelte`                                                 |
| Match-Detail-Seite `/ligen/[liga_id]/match/[match_id]`             | ✅ fertig | Pfeilwerte je Satz + Schnitt                                               |
| Schützen-Profil-Seite (persönliche Statistiken über mehrere Jahre) | ⏳ offen  | Von Match-Detail verlinkbar                                                |
| Pfeil-Tracking (Trefferaufnahme)                                   | ⏳ offen  | noch kein `/hilfe`-Artikel (Feature noch nicht umgesetzt)                  |
| SMTP-Versand                                                       | ✅ fertig | Einladungssystem; Konfiguration via Env-Variablen (console-Backend in Dev) |

---

## Einstellungen (AppSetting Key-Value-Store)

| Key                   | Typ | Secret | Beschreibung                                 |
| --------------------- | --- | ------ | -------------------------------------------- |
| `aktuelles_sportjahr` | int | nein   | Bestimmt das Sportjahr für neue Mannschaften |
| `smtp_host`           | str | nein   | SMTP-Server                                  |
| `smtp_port`           | int | nein   | SMTP-Port                                    |
| `smtp_user`           | str | nein   | SMTP-Benutzername                            |
| `smtp_password`       | str | **ja** | SMTP-Passwort (write-only)                   |
| `smtp_from`           | str | nein   | Absender-E-Mail                              |

Neue Einstellungen: Eintrag in `SECTIONS` in `+page.svelte` der Einstellungsseite — keine Migration nötig.
