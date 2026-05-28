# TICKET-20260528-978: Abweichender Spielplan

**Datum:** 2026-05-28
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Ich möchte für sonderfälle die möglichkeit haben, einen abweichenden Spielplan (Wann wer gegen wen schießt) einzutragen. Diesen möchte ich für eine Liga frei definieren können. Dies ist aber nur die Ausnahme und muss explizit bestätigt werden.

## Akzeptanzkriterien
Ich habe die Möglichkeit die begegnungen der Matches durch eingabe der Tabellenplatzierung frei zu definieren.

---
## Claude's Notizen / Ausführung

### Ansatz

Pro Veranstaltung (nicht pro Wettkampftag) wird ein abweichendes Spielplan-Template gespeichert.
Das Template definiert Begegnungen über Tabellenplätze (Positionen 1..groesse), nicht über feste Mannschaften.
Ein benutzerdefiniertes Template ist die Ausnahme; der Standard bleibt aktiv, solange keins gesetzt ist.

### Backend

- **`wettkampf/models.py`**: `custom_spielplan = JSONField(null, blank, default=None)` auf `Veranstaltung` — speichert das Template als `[[nr, beg, home_pos, away_pos], ...]`.
- **`wettkampf/schemas.py`**: `has_custom_spielplan: bool` in `VeranstaltungSchema`; neue Schemas `SpielplanTemplateRow`, `SpielplanTemplateOut`, `SpielplanTemplateIn`.
- **`wettkampf/api.py`**:
  - `GET /veranstaltungen/{id}/spielplan-template` — gibt Standard- oder benutzerdefiniertes Template zurück, inklusive `is_custom`-Flag.
  - `PATCH /veranstaltungen/{id}/spielplan-template` — validiert (gleiche Runden/Begegnungsstruktur wie Standard, jede Position genau einmal pro Runde) und speichert.
  - `DELETE /veranstaltungen/{id}/spielplan-template` — setzt `custom_spielplan = None` zurück.
  - `create_spielplan` nutzt bei `v.custom_spielplan is not None` das Custom-Template statt dem Standard.
  - Validierungsfunktion `_validate_spielplan_template()` prüft Struktur und Positions-Eindeutigkeit pro Runde.
- **Migration `0011_custom_spielplan.py`** angelegt und angewendet.

### Frontend

- **`src/lib/api/wettkampf.ts`**: `has_custom_spielplan: boolean` in `Veranstaltung`-Interface; neue Interfaces `SpielplanTemplateRow` und `SpielplanTemplate`; 3 neue API-Methoden (`getSpielplanTemplate`, `setSpielplanTemplate`, `resetSpielplanTemplate`).
- **`/verwaltung/veranstaltungen/[id]/+page.svelte`**: Neue Karte „Abweichender Spielplan" am Ende der Detailseite. Zeigt Badge (Standard / Benutzerdefiniert), collapsiblen Editor mit nach Runden gruppierten Heim/Gast-Positions-Dropdowns sowie Speichern- und Zurücksetzen-Button (mit ConfirmModal).
- **`/durchfuehrung/[tag_id]/+page.svelte`**: Badge „Benutzerdefiniert" im Spielplan-Header wenn `veranstaltung.has_custom_spielplan === true`.
- **i18n** (`de.json` / `en.json`): Neuer Abschnitt `spielplan_template.*` mit allen UI-Texten in DE und EN.
