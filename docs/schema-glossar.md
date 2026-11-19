# Schema-Glossar (DE → EN)

Verbindliche Übersetzungstabelle für **Feldnamen** in Pydantic-Schemas (Backend) und TypeScript-API-Interfaces (Frontend). Regel und Ausnahmen: [`CLAUDE.md`](../CLAUDE.md), Abschnitt „Schema-Feldnamen Englisch“ (Issue #202).

Ein Begriff wird überall gleich übersetzt. Fehlt ein Begriff, wird er in **derselben** Änderung hier ergänzt (und, falls es ein deutsches Wort ist, in `GERMAN_TOKENS` des Guard-Tests `backend/accounts/tests/test_schema_english.py`).

## Regeln

- **Gilt für:** JSON-Keys der Schemas (Request und Response), die TS-Interfaces, **Query-Parameter** (seit 2026-11-19, z. B. `?leaf_only=true`, `?club_id=`) und die Feldnamen von Multipart-Uploads (`photo` statt `foto`). Request- und Response-Schema einer Ressource nutzen identische Namen.
- **Gilt nicht für:** Datenwerte (z. B. Rollen-Keys `SPORTLEITER`, Phasen `GEPLANT`), DB-Modellfelder, Fehlermeldungen, UI-Texte/i18n, URL-Pfade (inkl. Pfadparameter-Namen wie `{verein_id}` und Segmente wie `/foto`) und die **Externe API** (`/api/extern/*`, wird gesondert betrachtet).
- **Mapping:** ORM-Felder bleiben unverändert. Response: Pydantic-Resolver (`resolve_<feld>`) oder `Field(validation_alias=...)`; Request: explizites Mapping in `api.py`.
- Suffixe: `_id`/`_ids` bleiben (`verein_id` → `club_id`), `_name` bleibt, `_am` → `_at` (`erstellt_am` → `created_at`), Wahrheitswerte `ist_`/`hat_` → `is_`/`has_`.
- Zahlenanhang bleibt (`satz1` → `set1`, `pfeil1` → `arrow1`).

## Begriffe

### Organisation
| Deutsch | Englisch |
|---|---|
| Verein, Vereine | `club`, `clubs` |
| Mannschaft, Mannschaften | `team`, `teams` |
| Mannschaftsmitglied | `team_member` |
| Vereinsmitglied, Mitglied, Mitglieder | `member`, `members` |
| Schütze, Schützen | `shooter`, `shooters` |
| Mitgliedsnummer | `member_number` |
| Liga, Ligen | `league`, `leagues` |
| Ligaleiter | `league_manager` |
| Verantwortlicher / Verantwortliche | `manager` / `managers` |
| Co-Verantwortliche | `co_managers` |
| Region | `region` |
| Ausrichter | `host` |
| Veranstaltung(en) | `event`, `events` |
| Wettkampftag(e) | `match_day`, `match_days` |
| Tag (Nr. des Wettkampftags) | `day_number` |
| Sportjahr(e) | `sport_year`, `sport_years` |
| Saison | `season` |
| Modus | `mode` |
| Disziplin | `discipline` |
| Benutzer | `user` |
| Rolle(n) | `role`, `roles` |
| Gruppe | `group` |

### Wettkampf
| Deutsch | Englisch |
|---|---|
| Spielplan | `schedule` |
| Begegnung (`beg`) | `pairing` (`pair`) |
| Runde(n) | `round`, `rounds` |
| Match, Matches | `match`, `matches` |
| Scheibe / Scheibennummer | `target` / `target_number` |
| Satz, Sätze | `set`, `sets` |
| Satzpunkte | `set_points` |
| Matchpunkte | `match_points` |
| Passe(n) | `volley`, `volleys` |
| Pfeil | `arrow` |
| Ringzahl | `ring_value` |
| Strafpunkte | `penalty_points` |
| Stechen | `shoot_off` |
| Vorteil (Heim) | `advantage` |
| Heim / Gast | `home` / `away` |
| Gegner | `opponent` |
| Sieger | `winner` |
| Tabelle | `standings` |
| Platz | `rank` |
| Punkte | `points` |
| Schnitt(e) | `average`, `averages` |
| Gesamt | `total` |
| Netto | `net` |
| Serien | `series` |
| Statistiken | `statistics` |
| Startposition | `start_position` |
| Startgeld | `entry_fee` |
| Rückennummer | `back_number` |
| Meldedeadline | `registration_deadline` |
| Einsätze | `appearances` |
| lfd. (laufende) Nr. | `sequence_number` |
| Nr. / Nummer | `number` |
| Vorlage(n) | `template`, `templates` |
| Fixiert | `pinned` |
| Ausstehend | `pending` |

### Stammdaten & Orte
| Deutsch | Englisch |
|---|---|
| Name | `name` |
| Vorname / Nachname | `first_name` / `last_name` |
| Geburtsjahr | `birth_year` |
| Nationalität | `nationality` |
| Telefon | `phone` |
| Kürzel | `abbreviation` |
| Gegründet | `founded` |
| Ortsname | `location_name` |
| Ortsinfo | `location_info` |
| Straße | `street` |
| Region: Kürzel / volles Kürzel / Typ / übergeordnete | `region_abbreviation` / `region_full_abbreviation` / `region_type` / `region_parent_id` |
| Gegründet (Verein) | `founded` |
| Beitrittsdatum | `joined_on` |
| Foto | `photo` (`photo_url`) |
| Suche (Query) | `search` |
| nur unterste (Query) | `leaf_only` |
| PLZ | `postal_code` |
| Beginn | `start_time` |
| Ende | `end_time` |
| Datum | `date` |
| Termin(e) | `appointment`, `appointments` |
| Typ | `type` |
| Einheit | `unit` |
| Bezeichnung | `label` |
| Beschreibung | `description` |
| Titel | `title` |
| Titelbild | `cover_image` |
| Bild / Foto | `image` / `photo` |
| Dateien | `files` |
| Quelle | `source` |
| Autor | `author` |
| Hinweise | `notes` |
| Grund | `reason` |
| Umfang / Umfänge | `length` / `lengths` |
| Titelbild | `cover_image` (`cover_image_url`) |
| Bild (Upload) | `image` (`image_url`) |
| Betreff / Absender-Nachricht | `subject` / `message` |
| Veröffentlicht am | `published_on` |
| Gelesen am | `read_at` |
| Budget gesamt / verbraucht / Rest | `budget_total` / `budget_used` / `budget_remaining` |
| Periode / Periodenende | `period` / `period_end` |
| Stil / Stilbeispiele | `style` / `style_examples` |
| Hinweise (Notizen) | `notes` |
| Grund (Limit) | `reason` |
| Stil / Stile / Stilbeispiele | `style` / `styles` / `style_examples` |
| Sichtbarkeit | `visibility` |
| Veröffentlicht | `published` |
| Archiv | `archive` |
| Auszug | `excerpt` |
| Periode | `period` |

### Kommunikation & Verwaltung
| Deutsch | Englisch |
|---|---|
| Nachricht(en) | `message`, `messages` |
| Betreff | `subject` |
| Empfänger | `recipient` |
| Akteur | `actor` |
| Aktion | `action` |
| Benachrichtigungsintervall | `notification_interval` |
| Gelesen | `read` |
| Gelöscht (DSGVO) | `deleted` (`gdpr_…` statt `dsgvo_…`) |
| Anonymisiert | `anonymized` (`fully_anonymized_at`) |
| Vollständig | `fully` / `complete` |
| DSGVO | `gdpr` (`gdpr_deleted_at`) |
| Zeitpunkt | `timestamp` |

### Wortbausteine
| Deutsch | Englisch |
|---|---|
| ist / hat | `is` / `has` |
| nur | `only` |
| neue | `new` |
| aktuell / aktuelle(s) | `current` |
| letzte | `last` |
| zuletzt | `last` (`zuletzt_aktiv` → `last_active`) |
| erstellt / aktualisiert / bearbeitet | `created` / `updated` / `edited` |
| am (Zeitstempel) | `_at` |
| von | `from` |
| gültig | `valid` (`gültig_bis` → `valid_until`) |
| verbunden seit | `connected_since` |
| Kennung | `fingerprint` |
| Gerätename | `device_name` |
| Verbunden/Verbindungen | `connection`, `connections` |
| verbraucht | `consumed` |
| eigene | `own` |
| übergeordnete | `parent` |
| darüber / darunter | `above` / `below` |
| gleiche | `same` |
| doppelt | `duplicate` |
| berechtigt | `authorized` |
