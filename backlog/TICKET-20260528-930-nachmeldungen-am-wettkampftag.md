# TICKET-20260528-930: Nachmeldungen am Wettkampftag

**Datum:** 2026-05-28
**Typ:** Feature
**Priorität:** Normal
**Status:** Done

## Beschreibung
Es kommt vor, dass ein oder mehrere Schützen an einem Wettkampftag nachgemeldet werden müssen. Hierfür muss der Ausrichter die möglichkeit haben für Mannschaften Schützen anzulegen. Ggf. muss er hierfür auch neue Vereinsmitglieder anlegen. dies soll über die Durchführung geschehen. Es muss nicht immer angezeigt werden es würde hierfür Buttons und Modals genügen. Es muss dann aber die Möglichkeit bestehen für den Schützen eine Rückennummer und eine Lizenz auszudrucken.

## Akzeptanzkriterien
* Ich habe 1 bis 2 Buttons in der Durchführung mit denen ich Masken bekomme um neue Schützen für eine Mannschaft anzulegen. 
* Es werden Componenten verwendet wo es sinnig ist, sodass kein Doppelter Code besteht. 

---
## Claude's Notizen / Ausführung

### Analyse
- Alle benötigten API-Endpunkte existieren bereits:
  - `GET /mannschaften?veranstaltung_id=X` → Mannschaften laden
  - `GET /mitglieder?verein_id=Y` → Vereinsmitglieder des Vereins laden
  - `GET /mannschaften/{id}/mitglieder` → bestehende Mitglieder + nächste Rückennummer ableiten
  - `POST /mitglieder` → neues Vereinsmitglied anlegen
  - `POST /mannschaften/{id}/mitglieder` → Schütze zur Mannschaft hinzufügen
- Kein neuer Backend-Endpoint nötig.

### Änderungen

**`seed_roles.py`** — Ausrichter erhält neue Permissions für Nachmeldungen:
- `vereinsverwaltung.add_vereinsmitglied` (neues Mitglied anlegen)
- `wettkampf.add_mannschaftsmitglied` (zur Mannschaft hinzufügen)
- `wettkampf.change_mannschaftsmitglied` (Rückennummer setzen)

**`src/lib/components/NachmeldungModal.svelte`** — neue wiederverwendbare Komponente:
- Wählt Mannschaft aus der Veranstaltung (Dropdown)
- Modus "Vorhandenes Mitglied": Suche + Listenauswahl aus Vereinsmitgliedern des Vereins
- Modus "Neues Mitglied anlegen": Formular mit Pflichtfeldern (Vorname, Nachname, Geburtsdatum, Mitgliedsnummer)
- Rückennummer wird automatisch auf max+1 vorbelegt
- Erfolgs-Hinweis: Lizenzen/Rückennummern-PDF neu herunterladen

**`routes/durchfuehrung/[tag_id]/+page.svelte`**:
- Neue Card "Nachmeldung" mit Button "Schütze nachmelden" (nur für `canManage`)
- NachmeldungModal eingebunden

### Druckfähigkeit nach Nachmeldung
Die Anforderung "Rückennummer und Lizenz ausdrucken" ist durch die bestehenden PDFs abgedeckt:
Nach der Nachmeldung lädt der Ausrichter die bereits vorhandenen Druckdaten **Lizenzen** und **Rückennummern** neu herunter — der neue Schütze erscheint automatisch darin.
