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
| Landesverband (einer Liga, aufgelöst aus dem Regionenbaum) | `association_name` |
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

### Stammdaten Liga / Veranstaltung / Wettkampftag / Mannschaft (Issue #206)
| Deutsch | Englisch |
|---|---|
| Disziplin (`disziplin_id`, `disziplin_name`) | `discipline` (`discipline_id`, `discipline_name`) |
| Übergeordnete Liga | `parent_league` (`parent_league_id`, `parent_league_name`) |
| Verantwortlicher (E-Mail) | `manager` (`manager_id`, `manager_email`) |
| Co-Verantwortliche (IDs) | `co_managers` (`co_manager_ids`) |
| Ligaleiter (Liste an der Veranstaltung) | `league_managers` |
| Hat Veranstaltungen | `has_events` |
| Liga-Modus (`liga_modus`) | `league_mode` |
| Größe (Teamanzahl) | `size` |
| Hat eigenen Spielplan | `has_custom_schedule` |
| Standardvorlagen (Veranstaltung) | `default_templates` (`document_type`, `template_id`, `template_name`) |
| Ausrichter berechtigt | `host_authorized` |
| Nummer fixiert / doppelt (Mannschaft) | `number_pinned` / `number_duplicate` |
| Mitgliederanzahl (Mannschaft) | `members_count` |
| Quell-Mannschaft (Schützen übernehmen) | `source_team_id` |
| Vorjahres-Sektion: Liga darüber / eigene Liga / Ligen darunter | `league_above` / `own_league` / `leagues_below` |
| Vorjahres-Sektion: Veranstaltung vorhanden / Mannschaften | `event_exists` / `teams` |
| Einsatzübersicht: Bezeichnung / gleiche Disziplin / aktuelle Mannschaften | `label` / `same_discipline` / `current_teams` |
| Query: `sportjahr` / `include_abgeschlossen` / `gleiches_jahr` | `sport_year` / `include_completed` / `same_year` |
| Query: `verein_id` / `veranstaltung_id` (Mannschaften, Wettkampftage) | `club_id` / `event_id` |

### Durchführung & Druckvorlagen (Issue #207)
| Deutsch | Englisch |
|---|---|
| Match/Passe: `wettkampftag_id` / `nr` / `begegnung` | `match_day_id` / `number` / `pairing` |
| Mannschaft(-sname) im Match / in der Tabelle | `team_id` / `team_name` |
| Verein in der Tabelle | `club_id` / `club_name` |
| `scheibennummer` | `target_number` |
| `satzpunkte` / `matchpunkte` | `set_points` / `match_points` |
| `satzpunkte_netto` / `_pos` / `_neg` | `set_points_net` / `set_points_pos` / `set_points_neg` |
| `matchpunkte_neg` | `match_points_neg` |
| `strafpunkte_satzN` | `penalty_points_setN` |
| `passen` | `volleys` |
| `mannschaftsmitglied_id` / `vereinsmitglied_name` | `team_member_id` / `member_name` |
| `rueckennummer` / `lfd_nr` | `back_number` / `sequence_number` |
| `ringzahl_pfeilN` | `ring_value_arrowN` |
| `vorteil_heim` / `hat_vorteil` | `advantage_home` / `has_advantage` |
| `stechen_ausstehend` | `shoot_off_pending` |
| `startposition` | `start_position` |
| Spielplan-Zeile: `nr` / `beg` / `scheibe_home|away` / `parent_nr` | `number` / `pair` / `target_home|away` / `parent_number` |
| Startaufstellung / Vorteil: `mannschaft_id(s)` | `team_id` / `team_ids` |
| Druckvorlage: `dokument_typ` / `sichtbarkeit` | `document_type` / `visibility` |
| Druckvorlage: `ist_standard` / `ist_veranstaltung_standard` | `is_default` / `is_event_default` |
| Druckvorlage: `erstellt_am` / `aktualisiert_am` | `created_at` / `updated_at` |
| Query: Tabelle `wettkampftag_id` / Druckvorlagen `dokument_typ` | `match_day_id` / `document_type` |

**Ausnahme — Druckdaten-Merge-Keys:** Die Schlüssel der Druckdaten (`GET /api/wettkampftage/{id}/druckdaten/{typ}`, z. B. `vorname`, `mannschaft_name`, `team1_name`) sind **Daten** und Platzhalter in gespeicherten PDFme-Vorlagen, keine API-Feldnamen — sie bleiben deutsch (Entscheidung 2026-11-19).

### Öffentliche API (`/api/public/*`, #208)
| Deutsch | Englisch |
|---|---|
| `uebergeordnete_liga_id` / `_name` | `parent_league_id` / `parent_league_name` |
| `aktuelle_veranstaltung` / `wettkampftage` / `modus` | `current_event` / `match_days` / `mode` |
| Wettkampftag: `tag` / `datum` / `beginn` / `ausrichter_name` | `day_number` / `date` / `start_time` / `host_name` |
| `disziplin_name` / `liga_name` / `verein_name` / `saison` | `discipline_name` / `league_name` / `club_name` / `season` |
| `tag_schnitte` / `saison_schnitt` / `schnitt` / `schnitte` | `day_averages` / `season_average` / `average` / `averages` |
| `vereinsmitglied_id` / `match_nr` / `saetze` / `pfeil1` | `member_id` / `match_number` / `sets` / `arrow1` |
| Ergebnis: `nr` (Runde) / `begegnung` / `gegner_*` | `round` / `pairing` / `opponent_*` |
| `satzpunkte_heim|gast` / `matchpunkte_heim|gast` | `set_points_home|away` / `match_points_home|away` |
| Bracket: `runden` / `groesse` / `ist_f3_runde` / `ist_sieger` | `rounds` / `size` / `is_third_place_round` / `is_winner` |
| Bracket-Runde: `nr` | `number` |
| Region: `kuerzel` / `kuerzel_volles` | `abbreviation` / `full_abbreviation` |
| Verein: `gegruendet` / `mannschaften` / `mitglieder` | `founded` / `teams` / `members` |
| Statistik: `sportjahre` / `schuetzen` / `serien` / `punkte` / `platz` | `sport_years` / `shooters` / `series` / `points` / `rank` |
| Satzchance (#193): `laeuft` / `satz_nr` / `summe` / `verbleibende_pfeile` / `datenbasis` | `running` / `set_number` / `total` / `remaining_arrows` / `data_basis` |
| Satzchance: `chancen.heim_satzsieg` / `unentschieden` / `gast_satzsieg` | `chances.home_win` / `draw` / `away_win` |
| Aufstellungsvergleich (#198): `gegner_id` / `varianten` / `mitglieder` / `satz_schnitt` / `satz_std_abw` / `beste_variante` / `gegner_genuegend_daten` | `opponent_id` / `variants` / `member_ids` / `set_average` / `set_std_dev` / `best_variant` / `opponent_enough_data` |
| Aufstellungsvergleich: `chancen.sieg` / `unentschieden` / `niederlage`, `erwartete_satzpunkte.mannschaft` / `gegner` | `chances.win` / `draw` / `loss`, `expected_set_points.team` / `opponent` |
| Saison-Simulation (#196): `verfuegbar` / `grund` / `berechnet_am` / `datenstand_tag` / `anzahl_laeufe` | `available` / `reason` / `calculated_at` / `data_day` / `runs` |
| Saison-Simulation: `mannschaften` / `aktueller_platz` / `platz_wahrscheinlichkeiten` / `meister` / `erwarteter_platz` | `teams` / `current_place` / `place_probabilities` / `champion` / `expected_place` |
| Auf-/Abstieg: `aufstiegsplaetze` / `abstiegsplaetze` (Veranstaltung) | `promotion_places` / `relegation_places` |
| Query: `veranstaltung_id` / `liga_id` / `mannschaft_id` / `wettkampftag_id` / `nur_unterste` | `event_id` / `league_id` / `team_id` / `match_day_id` / `leaf_only` |
