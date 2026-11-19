"""Druckvorlagen-Fundament: CRUD + PDFme-Merge-Daten-Scaffold (WP1, Issue #74)."""
import base64
import io
import json
from collections import defaultdict
from datetime import date
from typing import Any

import qrcode
import qrcode.image.pil
from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from vereinsverwaltung.utils import is_sportleiter, sportleiter_verein_ids, verwaltete_liga_ids
from ._bracket import assemble_bracket
from ._constants import _PDFME_DOKUMENTE
from ._helpers import _can
from .. import print_views
from ..models import DruckVorlage, Mannschaft, Veranstaltung, VeranstaltungDruckVorlage, Wettkampftag
from ..schemas import CreateDruckVorlageSchema, DruckVorlageSchema, UpdateDruckVorlageSchema


def _visible_queryset(user):
    return DruckVorlage.objects.filter(Q(owner=user) | Q(sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH))


def _resolve_scope_veranstaltung(request, scope_type: str, scope_id: int):
    """Löst den Scope (Mannschaft/Wettkampftag) einer DruckModal-Anfrage auf die zugehörige
    Veranstaltung auf — inkl. derselben Autorisierungs-Checks wie die bestehenden
    Druckdaten-Endpoints (`get_mannschaft_druckdaten`/`get_druckdaten`), da über diesen Scope
    ggf. auch eine private Vorlage eines anderen Users ausgeliefert wird (Issue #95)."""
    if scope_type == 'mannschaft':
        mann = get_object_or_404(Mannschaft.objects.select_related('veranstaltung', 'verein'), id=scope_id)
        if is_sportleiter(request.user) and mann.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        return mann.veranstaltung
    if scope_type == 'wettkampftag':
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        wtag = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=scope_id)
        return wtag.veranstaltung
    if scope_type == 'veranstaltung':
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=scope_id)
        if not request.user.is_staff and v.liga_id not in verwaltete_liga_ids(request.user):
            raise HttpError(403, 'Forbidden')
        return v
    raise HttpError(400, 'Ungültiger scope_type')


def _veranstaltung_from_scope_unchecked(scope_type: str, scope_id: int):
    """Wie `_resolve_scope_veranstaltung`, aber ohne Autorisierungs-Checks — nur für den
    Ligaleiter/Admin-Zweig in `list_druckvorlagen` (Issue #116), der ohnehin die volle
    Vorlagenliste liefert und hier nur den Default-Auswahl-Hinweis (`ist_veranstaltung_standard`)
    berechnet. Ein unauflösbarer/ungültiger Scope liefert `None` statt eines Fehlers, da die
    Liste selbst davon unberührt bleiben soll."""
    if scope_type == 'mannschaft':
        mann = Mannschaft.objects.select_related('veranstaltung').filter(id=scope_id).first()
        return mann.veranstaltung if mann else None
    if scope_type == 'wettkampftag':
        wtag = Wettkampftag.objects.select_related('veranstaltung').filter(id=scope_id).first()
        return wtag.veranstaltung if wtag else None
    if scope_type == 'veranstaltung':
        return Veranstaltung.objects.filter(id=scope_id).first()
    return None


def _resolve_standard_vorlage(veranstaltung, dokument_typ: str):
    """Veranstaltungsbezogener Override (Issue #95) hat Vorrang vor der globalen `ist_standard`-
    Vorlage. Wird für Sportleiter/Ausrichter genutzt, die keine Vorlage selbst auswählen dürfen."""
    if veranstaltung is not None:
        override = VeranstaltungDruckVorlage.objects.filter(
            veranstaltung=veranstaltung, dokument_typ=dokument_typ
        ).select_related('vorlage').first()
        if override:
            return override.vorlage
    return DruckVorlage.objects.filter(dokument_typ=dokument_typ, ist_standard=True).first()


# 1x1 transparentes PNG als Platzhalter, wenn keine Liga (bzw. kein Logo) vorhanden ist.
# pdfme's image-Plugin versucht bei einem leeren String, ein Bild zu dekodieren, was je nach
# Browser/Canvas-Implementierung zu einem hängenden Promise statt eines Fehlers führt.
_BLANK_PIXEL_PNG = (
    'data:image/png;base64,'
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='
)


def _qr_base64(url: str) -> str:
    """Erzeugt einen QR-Code als data-URI. Verschoben aus `print_views.py` (WP8, Issue #81) —
    einziger verbleibender Nutzer war `build_schusszettel`, das durch `_schusszettel_druckdaten`
    ersetzt wurde."""
    img = qrcode.make(url, image_factory=qrcode.image.pil.PilImage)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return f'data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}'


def _rueckennummern_druckdaten(liga, sportjahr: int, mannschaften) -> list[dict]:
    """PDFme-Merge-Daten für Rückennummern: ein Dict pro Schütze, sortiert nach (Verein, Rückennummer).

    `mannschaften` muss `mitglieder__vereinsmitglied` prefetched haben (siehe `_load_mannschaften`).
    `liga` darf None sein (Mannschaft ohne Veranstaltung) — liefert dann leere Liga-Felder.
    """
    liga_name = liga.name if liga else ''
    liga_logo_b64 = (print_views._logo_base64(liga.logo) if liga else None) or _BLANK_PIXEL_PNG
    saison = f'{sportjahr}/{sportjahr + 1}'
    rows = []
    for mann in mannschaften:
        for mm in mann.mitglieder.all():
            vm = mm.vereinsmitglied
            sort_key = (mann.verein.name, mm.rueckennummer if mm.rueckennummer is not None else 999)
            rows.append((sort_key, {
                'vorname': vm.vorname,
                'nachname': vm.nachname,
                'verein_name': mann.verein.name,
                'mannschaft_name': f'{mann.verein.name} {mann.nummer}',
                'rueckennummer': str(mm.rueckennummer) if mm.rueckennummer is not None else '',
                'liga_name': liga_name,
                'saison': saison,
                'liga_logo_b64': liga_logo_b64,
            }))
    rows.sort(key=lambda r: r[0])
    return [r[1] for r in rows]


def _lizenzen_druckdaten(liga, veranstaltung, mannschaften) -> list[dict]:
    """PDFme-Merge-Daten für Lizenzen: ein Dict pro Schütze, sortiert nach (Verein, Rückennummer).

    `mannschaften` muss `mitglieder__vereinsmitglied` prefetched haben (siehe `_load_mannschaften`).
    `veranstaltung` darf None sein (Mannschaft ohne Veranstaltung) — Aufrufer muss das vorher
    abfangen (siehe `get_mannschaft_druckdaten`), da ohne Veranstaltung weder Lizenznummer noch
    Wettkampftage sinnvoll berechnet werden können.

    `wettkampftage` ist ein JSON-String einer 2D-Zellen-Matrix (pdfme `table`-Schema-Format) —
    eine Zeile pro Wettkampftag der Veranstaltung, für die dynamische "Nachweis der
    Teilnahme"-Tabelle in der Standard-Vorlage. Das `table`-Schema wertet `{ausdruck}`-Syntax
    nicht aus (wie Bild-Felder), sondern erwartet den vorformatierten JSON-String direkt als
    Feldwert unter einem Feldnamen, der exakt diesem Merge-Daten-Key entspricht.
    """
    liga_name = liga.name if liga else ''
    liga_logo_b64 = (print_views._logo_base64(liga.logo) if liga else None) or _BLANK_PIXEL_PNG
    sportjahr = veranstaltung.sportjahr if veranstaltung else None
    liga_id = liga.id if liga else 0
    veranstaltung_id = veranstaltung.id if veranstaltung else 0
    wettkampftage_json = json.dumps([
        [f'{w.tag}. Wettkampftag ({w.datum.strftime("%d.%m.%Y") if w.datum else "-"})', '']
        for w in (veranstaltung.wettkampftage.order_by('tag') if veranstaltung else [])
    ])
    rows = []
    for mann in mannschaften:
        for mm in mann.mitglieder.all():
            vm = mm.vereinsmitglied
            rueckennummer = mm.rueckennummer or 0
            sort_key = (mann.verein.name, mm.rueckennummer if mm.rueckennummer is not None else 999)
            rows.append((sort_key, {
                'vorname': vm.vorname,
                'nachname': vm.nachname,
                'verein_name': mann.verein.name,
                'mannschaft_name': f'{mann.verein.name} {mann.nummer}',
                'rueckennummer': str(mm.rueckennummer) if mm.rueckennummer is not None else '',
                'lizenznummer': print_views._lizenznummer(liga_id, veranstaltung_id, mann.id, rueckennummer),
                'liga_name': liga_name,
                'liga_logo_b64': liga_logo_b64,
                'sportjahr': sportjahr,
                'wettkampftage': wettkampftage_json,
            }))
    rows.sort(key=lambda r: r[0])
    return [r[1] for r in rows]


# Die Standard-Setzliste-Vorlage hat einen fest deklarierten 5-Spalten-Tabellenkopf
# (Runde + 4 Bahnen-Paare) — pdfme's `table`-Schema-Kopf ist Teil der Vorlage, nicht der
# Merge-Daten, kann also nicht dynamisch pro Wettkampftag variieren. 4 Paare entspricht dem
# Maximum (Liga-Größe 8, siehe `_SPIELPLAENE`); bei kleineren Ligen (4/6 Teams, 2/3 Paare)
# bleiben die überzähligen Spalten leer.
_SETZLISTE_MAX_PAARE = 4


def _setzliste_druckdaten(wtag: Wettkampftag) -> list[dict]:
    """PDFme-Merge-Daten für die Setzliste: ein einziger Datensatz (eine Seite), da die
    Setzliste — anders als Rückennummern/Lizenzen — kein Dokument pro Schütze ist, sondern
    eine einzelne Runden×Bahnen-Matrix für den gesamten Wettkampftag.

    Übernimmt exakt die Gruppierungs-/Bahnen-Paar-Logik aus dem alten
    `print_views.build_setzliste`, formt das Ergebnis aber in ein flaches `tabelle`-2D-Array
    (JSON-String, pdfme `table`-Schema-Format) statt der verschachtelten Django-Template-Struktur.
    """
    ctx = print_views._load_wtag_context(wtag)
    matches = print_views._load_matches(wtag)

    grouped: dict = defaultdict(list)
    for m in matches:
        grouped[(m.nr, m.begegnung)].append(m)

    scheiben_set: set[tuple] = set()
    for pair in grouped.values():
        if len(pair) == 2:
            home = next((x for x in pair if x.scheibennummer % 2 == 1), pair[0])
            away = next((x for x in pair if x.scheibennummer % 2 == 0), pair[1])
            scheiben_set.add((home.scheibennummer, away.scheibennummer))
    scheiben_paare = sorted(scheiben_set)

    rounds_map: dict[int, dict] = {}
    for (nr, _beg), pair in grouped.items():
        if len(pair) != 2:
            continue
        home = next((x for x in pair if x.scheibennummer % 2 == 1), pair[0])
        away = next((x for x in pair if x.scheibennummer % 2 == 0), pair[1])
        rounds_map.setdefault(nr, {})[(home.scheibennummer, away.scheibennummer)] = (home, away)

    def _cell_text(home, away) -> str:
        home_name = f'{home.mannschaft.verein.name} {home.mannschaft.nummer}' if home.mannschaft else '—'
        away_name = f'{away.mannschaft.verein.name} {away.mannschaft.nummer}' if away.mannschaft else '—'
        return (
            f'Scheibe {home.scheibennummer}: {home_name}\n'
            f'Scheibe {away.scheibennummer}: {away_name}\n'
            'M.Pkte: ____'
        )

    tabelle = []
    for nr in sorted(rounds_map.keys()):
        row = [str(nr)]
        for sp in scheiben_paare:
            cell = rounds_map[nr].get(sp)
            row.append(_cell_text(*cell) if cell else '')
        while len(row) <= _SETZLISTE_MAX_PAARE:
            row.append('')
        tabelle.append(row)

    return [{
        'liga_name': ctx['liga_name'],
        'veranstaltung_name': ctx['veranstaltung_name'],
        'wettkampftag_tag': ctx['wettkampftag_tag'],
        'wettkampftag_datum': ctx['wettkampftag_datum'],
        'wettkampftag_uhrzeit': ctx['wettkampftag_uhrzeit'],
        'wettkampftag_ort': ctx['wettkampftag_ort'],
        'print_date': ctx['print_date'],
        'tabelle': json.dumps(tabelle),
    }]


# Die Standard-Bogenkontrollliste-Vorlage hat einen fest deklarierten Tabellenkopf mit 7
# Match-Spalten (M1-M7) — pdfme's `table`-Schema-Kopf ist Teil der Vorlage, nicht der
# Merge-Daten. 7 entspricht dem Maximum (Liga-Größe 8 im Satzsystem hat 7 Runden, siehe
# `_SPIELPLAN_8`); bei kürzeren Wettkampftagen (z.B. 4er-KO mit 4 Runden) bleiben die
# überzähligen Spalten leer.
_BOGENKONTROLLE_MAX_MATCHES = 7

# Bis zu 4 Mannschaften werden pro Seite gestapelt (siehe Standard-Vorlage: pdfme rückt einen
# Team-Block automatisch nach oben nach, wenn der Team-Block davor weniger Mitglieder hat als
# die deklarierte Kadergröße — siehe `_bogenkontrollliste_template`). 4 passt auf eine A4-Seite
# und deckt eine 8er-Liga in genau 2 statt 8 Seiten ab, eine 4er-Liga sogar ohne Leerraum.
_BOGENKONTROLLE_TEAMS_PRO_SEITE = 4


def _bogenkontrollliste_druckdaten(wtag: Wettkampftag) -> list[dict]:
    """PDFme-Merge-Daten für die Bogenkontrollliste: ein Datensatz pro Seite mit bis zu
    `_BOGENKONTROLLE_TEAMS_PRO_SEITE` gestapelten Mannschafts-Blöcken (`team1_*`..`team4_*`),
    da eine Bogenkontrollliste mit einer Seite pro Mannschaft unnötig viel Papier verbraucht
    (Anwesenheit/Bogen-OK/Match-Spalten werden ohnehin nur einmal pro Team auf einen Blick
    abgehakt, nicht pro Schütze einzeln).

    Übernimmt exakt die Mitglieder-/Rückennummer-Logik aus dem alten
    `print_views.build_bogenkontrollliste`, formt das Ergebnis aber in ein flaches
    `tabelle`-2D-Array (JSON-String, pdfme `table`-Schema-Format) je Team-Slot. Nicht
    vollständig gefüllte Slots (letzte Seite bei einer Liga-Größe, die kein Vielfaches von 4
    ist) bekommen leere Werte — die Team-Kopfzeile bleibt dabei sichtbar (statisches
    Rechteck+Text, nicht daten-getrieben), die Tabelle schrumpft auf ihre reine Kopfzeile.

    Die Anw./Bogen-OK/Match-Zellen bleiben bewusst inhaltsleer — die Zellrahmen der Tabelle
    bilden die Ankreuz-Box rein optisch ab, statt von der Glyphen-Abdeckung eines Unicode-
    Checkbox-Zeichens (☐) durch die pdfme-Default-Schriftart abzuhängen.
    """
    ctx = print_views._load_wtag_context(wtag)
    matches = print_views._load_matches(wtag)
    match_numbers = sorted({m.nr for m in matches})

    _LEER_SPALTEN = [''] * (2 + _BOGENKONTROLLE_MAX_MATCHES + 1)  # Anw., Bogen-OK, M1-M7, Bemerkungen

    def _team_daten(mann) -> dict:
        mitglieder = [
            {
                'name': f'{mm.vereinsmitglied.vorname} {mm.vereinsmitglied.nachname}',
                'rueckennummer': mm.rueckennummer,
            }
            for mm in mann.mitglieder.all()
        ]
        rnr_values = [m['rueckennummer'] for m in mitglieder if m['rueckennummer'] is not None]
        next_rnr = max(rnr_values) + 1 if rnr_values else 1

        tabelle = [
            [str(m['rueckennummer']) if m['rueckennummer'] is not None else '', m['name'], *_LEER_SPALTEN]
            for m in mitglieder
        ]
        tabelle.append([str(next_rnr), '', *_LEER_SPALTEN])

        return {
            'name': f'{mann.verein.name} {mann.nummer}',
            'verein_name': mann.verein.name,
            'naechste_freie_rueckennummer': next_rnr,
            'tabelle': json.dumps(tabelle),
        }

    teams = [_team_daten(mann) for mann in print_views._load_mannschaften(wtag)]

    result = []
    for i in range(0, len(teams), _BOGENKONTROLLE_TEAMS_PRO_SEITE):
        gruppe = teams[i:i + _BOGENKONTROLLE_TEAMS_PRO_SEITE]
        seite = {
            'liga_name': ctx['liga_name'],
            'veranstaltung_name': ctx['veranstaltung_name'],
            'wettkampftag_tag': ctx['wettkampftag_tag'],
            'wettkampftag_datum': ctx['wettkampftag_datum'],
            'wettkampftag_ort': ctx['wettkampftag_ort'],
            'print_date': ctx['print_date'],
            'match_numbers': match_numbers,
        }
        for slot in range(_BOGENKONTROLLE_TEAMS_PRO_SEITE):
            team = gruppe[slot] if slot < len(gruppe) else None
            prefix = f'team{slot + 1}_'
            seite[f'{prefix}name'] = team['name'] if team else ''
            seite[f'{prefix}verein_name'] = team['verein_name'] if team else ''
            seite[f'{prefix}naechste_freie_rueckennummer'] = team['naechste_freie_rueckennummer'] if team else None
            seite[f'{prefix}tabelle'] = team['tabelle'] if team else json.dumps([])
        result.append(seite)
    return result


# Der Meldezettel wird auf einen exakten Visitenkarten-Bogen gedruckt (2 Spalten × 5 Zeilen,
# 85×54mm, siehe `seed_druckvorlagen._meldezettel_template`). Zeile 1 ist die Kopf-Karte
# (Schützen-Übersicht), die restlichen 8 Kartenplätze (Zeile 2-5 × 2 Spalten) sind entweder
# eine Match-Karte oder — fest auf dem letzten Platz — die Lizenzen-Rückgabe-Karte. 7 entspricht
# dem Maximum an Runden (Liga-Größe 8 im Satzsystem, siehe `_SPIELPLAN_8`), sodass Match-Karten
# + Lizenzen-Karte nie mehr als 8 Plätze belegen.
_MELDEZETTEL_MAX_MATCHES = 7


def _meldezettel_druckdaten(wtag: Wettkampftag) -> list[dict]:
    """PDFme-Merge-Daten für den Meldezettel: ein Datensatz pro Mannschaft (ein Visitenkarten-
    Bogen je Team). Übernimmt exakt die Gruppierungslogik aus dem alten
    `print_views.build_meldezettel` (Begegnungs-Zuordnung je Mannschaft inkl. Gegner-Name).

    Die Zweispalten-Aufteilung der Schützen-Liste (`schuetzen_col1`/`schuetzen_col2`) passiert
    — anders als im Ticket vorgeschlagen — weiterhin serverseitig: PDFme-Vorlagen sind statisch
    und können ein Array nicht selbst in zwei Hälften teilen, anders als die alte Django-
    Template-Engine. Beide Spalten werden als mehrzeiliger Text (`\\n`-getrennt) statt als
    `table`-Schema geliefert, da die Karte keine Tabellen-Optik (Kopfzeile/Gitternetz) braucht.

    Match-Felder sind fest durchnummeriert (`match1_nr`..`match7_nr`) statt eines Arrays, da
    jede Match-Karte ein eigenes, festes Feld auf der Vorlage ist (siehe
    `_MELDEZETTEL_MAX_MATCHES`) — nicht genutzte Match-Slots (weniger als 7 Runden) bleiben leer.
    """
    ctx = print_views._load_wtag_context(wtag)
    matches = print_views._load_matches(wtag)

    match_by_mannschaft: dict[int, list] = defaultdict(list)
    pairs: dict = defaultdict(list)
    for m in matches:
        pairs[(m.nr, m.begegnung)].append(m)
    for (nr, _beg), pair in pairs.items():
        if len(pair) != 2:
            continue
        home = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        away = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
        home_name = f'{home.mannschaft.verein.name} {home.mannschaft.nummer}' if home.mannschaft else '—'
        away_name = f'{away.mannschaft.verein.name} {away.mannschaft.nummer}' if away.mannschaft else '—'
        for m, gegner_name in [(home, away_name), (away, home_name)]:
            if m.mannschaft_id:
                match_by_mannschaft[m.mannschaft_id].append({
                    'nr': nr, 'scheibe': m.scheibennummer, 'gegner_name': gegner_name,
                })

    def _spalte_text(spalte: list[dict]) -> str:
        return '\n'.join(
            f"{s['rueckennummer'] if s['rueckennummer'] is not None else '–'}  {s['name']}"
            for s in spalte
        )

    result = []
    for mann in print_views._load_mannschaften(wtag):
        schuetzen = [
            {
                'name': f'{mm.vereinsmitglied.vorname} {mm.vereinsmitglied.nachname}',
                'rueckennummer': mm.rueckennummer,
            }
            for mm in mann.mitglieder.all()
        ]
        mid = (len(schuetzen) + 1) // 2
        team_matches = sorted(match_by_mannschaft.get(mann.id, []), key=lambda x: x['nr'])

        seite = {
            'liga_name': ctx['liga_name'],
            'wettkampftag_tag': ctx['wettkampftag_tag'],
            'wettkampftag_datum': ctx['wettkampftag_datum'],
            'wettkampftag_ort': ctx['wettkampftag_ort'],
            'ausrichter_name': ctx['ausrichter_name'],
            'team_name': f'{mann.verein.name} {mann.nummer}',
            'verein_name': mann.verein.name,
            'schuetzen_col1': _spalte_text(schuetzen[:mid]),
            'schuetzen_col2': _spalte_text(schuetzen[mid:]),
            'schuetzen_anzahl': len(schuetzen),
        }
        for i in range(_MELDEZETTEL_MAX_MATCHES):
            m = team_matches[i] if i < len(team_matches) else None
            prefix = f'match{i + 1}_'
            seite[f'{prefix}nr'] = str(m['nr']) if m else ''
            seite[f'{prefix}scheibe'] = str(m['scheibe']) if m else ''
            seite[f'{prefix}gegner_name'] = m['gegner_name'] if m else ''
        result.append(seite)
    return result


# Rundenergebnisse werden — wie im alten WeasyPrint-Layout — als eigener "MATCH N"-Block
# dargestellt (dunkle Kopfzeile + Begegnungs-Tabelle), nicht als eine große Tabelle mit
# Runden-Spalte: pdfme's `table`-Schema hat keine Colspan-Zeilen. Jede Runde bekommt daher
# einen eigenen, festen Vorlagen-Slot (statischer "Match N"-Balken + dynamische Tabelle) —
# analog zum Bogenkontrollliste-Team-Slot-Muster (WP5). 7 entspricht dem Maximum an Runden
# (Liga-Größe 8 im Satzsystem, siehe `_SPIELPLAN_8`).
_ERGEBNISLISTE_MAX_ROUNDS = 7


def _ergebnisliste_druckdaten(wtag: Wettkampftag) -> list[dict]:
    """PDFme-Merge-Daten für die öffentliche Ergebnisliste: ein einziger Datensatz (eine Seite).

    Übernimmt exakt die Gruppierungs-/Berechnungslogik aus dem alten
    `print_views.build_ergebnisliste` (Runden-Ergebnisse + Tabellenstand inkl. `mp_gegen`).
    Pro Runde ein `round{n}_tabelle`-Feld (eigener Vorlagen-Slot, siehe
    `_ERGEBNISLISTE_MAX_ROUNDS`) statt einer großen Tabelle — damit sieht das Ergebnis wie im
    alten Layout aus (dunkler "Match N"-Balken zwischen den Runden), nicht wie eine einzige
    lange Liste mit Runden-Spalte. Nur die erste Runde zeigt die Spalten-Kopfzeile (S1-S5 etc.)
    an — analog zur alten CSS-Vorlage, die den Tabellenkopf auch nur einmal oben zeigt.

    Alle Tabellen (Runden + Tabellenstand) sind pdfme's dynamischer Layout-Typ: jede rückt zur
    Generierungszeit automatisch direkt hinter die vorherige nach — schrumpft oder wächst
    abhängig von der tatsächlichen Zeilenzahl (siehe `_bogenkontrollliste_team_slot` für das
    gleiche, bereits erprobte Nachrück-Prinzip).

    Anders als die übrigen Dokumente wird diese Funktion von einem **öffentlichen** Endpoint
    (`public_api.py`, `auth=None`) aufgerufen, nicht vom authentifizierten
    `DruckdatenScaffoldController` — daher kein Aufruf hier, sondern eigener Dispatch in
    `public_api.py`.
    """
    from .scoring import _calc_satz_summe, _get_tabelle

    ctx = print_views._load_wtag_context(wtag)
    va = wtag.veranstaltung
    matches_today = print_views._load_matches(wtag)

    passen_by_match: dict = defaultdict(list)
    for m in matches_today:
        for p in m.passen.all():
            passen_by_match[m.id].append(p)

    pairs_dict: dict = defaultdict(list)
    for m in matches_today:
        pairs_dict[(m.nr, m.begegnung)].append(m)

    rounds_dict: dict = defaultdict(list)
    for (nr, _beg), pair in pairs_dict.items():
        if len(pair) != 2:
            continue
        heim = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        gast = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
        heim_name = f'{heim.mannschaft.verein.name} {heim.mannschaft.nummer}' if heim.mannschaft else '—'
        gast_name = f'{gast.mannschaft.verein.name} {gast.mannschaft.nummer}' if gast.mannschaft else '—'
        heim_saetze = [_calc_satz_summe(heim, i, passen_by_match) for i in range(1, 6)]
        gast_saetze = [_calc_satz_summe(gast, i, passen_by_match) for i in range(1, 6)]
        sp = f'{heim.satzpunkte} : {gast.satzpunkte}' if heim.satzpunkte is not None and gast.satzpunkte is not None else '–'
        mp = f'{heim.matchpunkte} : {gast.matchpunkte}' if heim.matchpunkte is not None and gast.matchpunkte is not None else '–'
        rounds_dict[nr].append({
            'row': [
                heim_name, *[str(s) if s else '0' for s in heim_saetze],
                gast_name, *[str(s) if s else '0' for s in gast_saetze],
                sp, mp,
            ],
            'sort_key': heim_name,
        })

    round_numbers = sorted(rounds_dict.keys())

    tabelle_base = _get_tabelle(va, before_tag=wtag.tag + 1)
    all_pairs: dict = defaultdict(list)
    for m in print_views.Match.objects.filter(
            wettkampftag__veranstaltung=va,
            matchpunkte__isnull=False,
            wettkampftag__tag__lte=wtag.tag,
    ).select_related('mannschaft'):
        all_pairs[(m.wettkampftag_id, m.nr, m.begegnung)].append(m)

    mp_gegen: dict[int, int] = {}
    for pair_ms in all_pairs.values():
        if len(pair_ms) == 2:
            m1, m2 = pair_ms
            if m1.mannschaft_id:
                mp_gegen[m1.mannschaft_id] = mp_gegen.get(m1.mannschaft_id, 0) + (m2.matchpunkte or 0)
            if m2.mannschaft_id:
                mp_gegen[m2.mannschaft_id] = mp_gegen.get(m2.mannschaft_id, 0) + (m1.matchpunkte or 0)

    standings_tabelle = [
        [
            str(row['position']),
            row['mannschaft_name'],
            f"{'+' if row['satzpunkte_netto'] > 0 else ''}{row['satzpunkte_netto']}",
            f"{row['matchpunkte']} : {mp_gegen.get(row['mannschaft_id'], 0)}",
        ]
        for row in tabelle_base
    ]

    seite = {
        'liga_name': ctx['liga_name'],
        'wettkampftag_tag': ctx['wettkampftag_tag'],
        'sportjahr': ctx['sportjahr'],
        'sportjahr_ende': ctx['sportjahr'] + 1,
        'standings_tabelle': json.dumps(standings_tabelle),
    }
    for i in range(_ERGEBNISLISTE_MAX_ROUNDS):
        prefix = f'round{i + 1}_'
        if i < len(round_numbers):
            nr = round_numbers[i]
            rows = [r['row'] for r in sorted(rounds_dict[nr], key=lambda x: x['sort_key'])]
            seite[f'{prefix}nr'] = str(nr)
            seite[f'{prefix}tabelle'] = json.dumps(rows)
        else:
            seite[f'{prefix}nr'] = ''
            seite[f'{prefix}tabelle'] = json.dumps([])
    return [seite]


_SCHUSSZETTEL_SAETZE = list(range(1, 6))


def _schusszettel_druckdaten(wtag: Wettkampftag) -> list[dict]:
    """PDFme-Merge-Daten für den Schusszettel: ein Datensatz pro physischer Seite (zwei
    Zettel-Hälften, Heim+Gast derselben Begegnung — Paarungslogik 1:1 aus dem alten
    `print_views.build_schusszettel` übernommen, inkl. KO-Platzhalter ("Sieger aus Runde X,
    Begegnung Y") und Stechen-Hinweis).

    Felder sind flach mit `erste_`/`zweite_`-Präfix statt eines verschachtelten
    `erste_haelfte`/`zweite_haelfte`-Objekts (wie im Ticket skizziert) — PDFme-Vorlagen binden
    nur an flache Top-Level-Keys, analog zu `team{n}_*` (WP5) / `match{n}_*` (WP6). Fehlt die
    zweite Hälfte (ungerade Zettel-Anzahl), werden alle `zweite_*`-Felder mit Leerwerten belegt
    statt den Key wegzulassen — die Vorlage bindet fest an diese Feldnamen.

    Schützen-/Ringabzug-Tabellen sind flache `table`-2D-Arrays (JSON-Strings). Der ursprünglich
    zweizeilige Tabellenkopf ("1. Satz/Pfeile" + "Pfeil 1"/"Pfeil 2") wird einzeilig
    ("1.Satz P1", "1.Satz P2", …) abgebildet, da PDFme kein Rowspan/Colspan im Tabellenkopf
    kennt.
    """
    from .scoring import _satzpunkte_je_satz

    ctx = print_views._load_wtag_context(wtag)
    matches = print_views._load_matches(wtag)

    try:
        app_link = wtag.access_token.app_link or None
    except Exception:
        app_link = None

    passen_by_match: dict[int, list] = defaultdict(list)
    for m in matches:
        for p in m.passen.all():
            passen_by_match[m.id].append(p)

    pairs_dict: dict = defaultdict(list)
    for m in matches:
        pairs_dict[(m.nr, m.begegnung)].append(m)

    match_round_lookup: dict[int, tuple[int, int]] = {m.id: (m.nr, m.begegnung) for m in matches}

    def _team_label(m, is_home: bool) -> str:
        if m.mannschaft:
            return f'{m.mannschaft.verein.name} {m.mannschaft.nummer}'
        parent_id = m.bracket_parent_home_id if is_home else m.bracket_parent_away_id
        parent = match_round_lookup.get(parent_id) if parent_id else None
        if parent:
            return f'Sieger aus Runde {parent[0]}, Begegnung {parent[1]}'
        return '—'

    def _satz_summen(m) -> list:
        passen = passen_by_match.get(m.id, [])
        totals = []
        for satz in _SCHUSSZETTEL_SAETZE:
            satz_passen = [p for p in passen if p.lfd_nr == satz]
            if satz_passen and all(
                    p.ringzahl_pfeil1 is not None and p.ringzahl_pfeil2 is not None
                    for p in satz_passen
            ):
                totals.append(sum((p.ringzahl_pfeil1 or 0) + (p.ringzahl_pfeil2 or 0) for p in satz_passen))
            else:
                totals.append('')
        return totals

    def _schuetzen_tabelle(m) -> str:
        passen = passen_by_match.get(m.id, [])
        by_mm: dict[int, dict] = {}
        for p in passen:
            mid = p.mannschaftsmitglied_id
            vm = p.mannschaftsmitglied.vereinsmitglied
            if mid not in by_mm:
                by_mm[mid] = {
                    'name': f'{vm.vorname} {vm.nachname}',
                    'rueckennummer': p.mannschaftsmitglied.rueckennummer or '',
                    'saetze': {s: {'pfeil1': '', 'pfeil2': ''} for s in _SCHUSSZETTEL_SAETZE},
                }
            satz = p.lfd_nr
            if p.ringzahl_pfeil1 is not None:
                by_mm[mid]['saetze'][satz]['pfeil1'] = p.ringzahl_pfeil1
            if p.ringzahl_pfeil2 is not None:
                by_mm[mid]['saetze'][satz]['pfeil2'] = p.ringzahl_pfeil2
        schuetzen = sorted(by_mm.values(), key=lambda x: (x['rueckennummer'] or 999, x['name']))
        while len(schuetzen) < 3:
            schuetzen.append({
                'name': '', 'rueckennummer': '',
                'saetze': {s: {'pfeil1': '', 'pfeil2': ''} for s in _SCHUSSZETTEL_SAETZE},
            })

        rows = []
        for s in schuetzen[:3]:
            label = f"#{s['rueckennummer']} {s['name']}" if s['rueckennummer'] else s['name']
            row = [label]
            for satz in _SCHUSSZETTEL_SAETZE:
                row += [str(s['saetze'][satz]['pfeil1']), str(s['saetze'][satz]['pfeil2'])]
            rows.append(row)
        return json.dumps(rows)

    def _ringabzug_tabelle(m) -> str:
        rows = []
        for i, satz in enumerate(_SCHUSSZETTEL_SAETZE, start=1):
            fp = getattr(m, f'strafpunkte_satz{satz}') or ''
            rows.append([f'{i}. Satz', str(fp) if fp != '' else ''])
        return json.dumps(rows)

    def _score_summary_tabelle(
            heim_name, gast_name, heim_sp, gast_sp, heim_mp, gast_mp, satzpunkte_je_satz,
    ) -> str:
        def _cell(v):
            return str(v) if v is not None else ''

        # Sätze ohne vollständige Ringzahlen bleiben leer (Ausfüllfeld für die Handeintragung).
        heim_saetze = [_cell(sp[0]) if sp else '' for sp in satzpunkte_je_satz]
        gast_saetze = [_cell(sp[1]) if sp else '' for sp in satzpunkte_je_satz]
        return json.dumps([
            [heim_name, *heim_saetze, _cell(heim_sp), _cell(heim_mp)],
            [gast_name, *gast_saetze, _cell(gast_sp), _cell(gast_mp)],
        ])

    def _make_haelfte(
            m, team_name, heim_name, gast_name, heim_sp, gast_sp, heim_mp, gast_mp, satzpunkte_je_satz, qr,
    ) -> dict:
        haelfte = {
            'team_name': team_name,
            'heim_name': heim_name,
            'gast_name': gast_name,
            'nr': str(m.nr),
            'scheibennummer': str(m.scheibennummer),
            'stechen_hinweis': 'Stechen ausstehend bei 5:5-Satzgleichstand' if m.stechen_ausstehend else '',
            'schuetzen_tabelle': _schuetzen_tabelle(m),
            'ringabzug_tabelle': _ringabzug_tabelle(m),
            'score_summary_tabelle': _score_summary_tabelle(
                heim_name, gast_name, heim_sp, gast_sp, heim_mp, gast_mp, satzpunkte_je_satz,
            ),
            'qr_base64': qr or _BLANK_PIXEL_PNG,
        }
        # Summe steht als eigene Zeile UNTER der Schützen-Tabelle statt als Tabellenzeile darin
        # (User-Feedback, Issue #81) — je Satz-Gruppe ein eigenes Merge-Feld.
        for i, wert in enumerate(_satz_summen(m), start=1):
            haelfte[f'summe_satz{i}'] = str(wert) if wert != '' else ''
        return haelfte

    def _leere_haelfte() -> dict:
        haelfte = {
            'team_name': '', 'heim_name': '', 'gast_name': '',
            'nr': '', 'scheibennummer': '', 'stechen_hinweis': '',
            'schuetzen_tabelle': json.dumps([]), 'ringabzug_tabelle': json.dumps([]),
            'score_summary_tabelle': json.dumps([]), 'qr_base64': _BLANK_PIXEL_PNG,
        }
        for i in range(1, 6):
            haelfte[f'summe_satz{i}'] = ''
        return haelfte

    sorted_pairs = [
        (nr, beg, pairs_dict[(nr, beg)])
        for (nr, beg) in sorted(pairs_dict.keys())
        if len(pairs_dict[(nr, beg)]) == 2
    ]
    all_matches = []
    for _, _beg, pair in sorted_pairs:
        home = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        away = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
        all_matches.extend([home, away])

    if app_link:
        qr_by_match_id = {m.id: _qr_base64(app_link.replace('{match_id}', str(m.id))) for m in all_matches}
    else:
        qr_by_match_id = {m.id: None for m in all_matches}

    haelften = []
    for _nr, _beg, pair in sorted_pairs:
        home = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        away = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
        heim_name = _team_label(home, is_home=True)
        gast_name = _team_label(away, is_home=False)
        satzpunkte_je_satz = _satzpunkte_je_satz(home, away, passen_by_match)
        for m, is_home in [(home, True), (away, False)]:
            team_name = heim_name if is_home else gast_name
            haelften.append(_make_haelfte(
                m, team_name, heim_name, gast_name,
                home.satzpunkte, away.satzpunkte, home.matchpunkte, away.matchpunkte,
                satzpunkte_je_satz, qr_by_match_id[m.id],
            ))

    result = []
    for i in range(0, len(haelften), 2):
        erste = haelften[i]
        zweite = haelften[i + 1] if i + 1 < len(haelften) else _leere_haelfte()
        seite = {
            'wettkampftag_tag': ctx['wettkampftag_tag'],
            'veranstaltung_name': ctx['veranstaltung_name'],
        }
        for prefix, h in [('erste_', erste), ('zweite_', zweite)]:
            for key, value in h.items():
                seite[f'{prefix}{key}'] = value
        result.append(seite)
    return result


def _aushang_druckdaten(wtag: Wettkampftag) -> list[dict]:
    """PDFme-Merge-Daten für den Aushang (Issue #125): genau ein Datensatz pro Wettkampftag.
    Der QR-Code verweist auf die öffentliche Ligatabelle; die URL enthält nur die Liga-ID,
    keine Nutzereingaben."""
    veranstaltung = wtag.veranstaltung
    liga = veranstaltung.liga
    qr_url = f"{settings.FRONTEND_URL.rstrip('/')}/ligen/{liga.id}?tab=tabelle"
    ort = ', '.join(p for p in [
        wtag.strasse, ' '.join(x for x in [wtag.plz, wtag.ortsname] if x), wtag.ortsinfo,
    ] if p)
    return [{
        'liga_name': liga.name,
        'saison': f'{veranstaltung.sportjahr}/{veranstaltung.sportjahr + 1}',
        'liga_logo_base64': print_views._logo_base64(liga.logo) or _BLANK_PIXEL_PNG,
        'wettkampftag_nr': str(wtag.tag),
        'datum': wtag.datum.strftime('%d.%m.%Y') if wtag.datum else '',
        'beginn': wtag.beginn or '',
        'ort': ort,
        'ausrichter': wtag.ausrichter.name if wtag.ausrichter else '',
        'qr_base64': _qr_base64(qr_url),
        'qr_url': qr_url,
    }]


def _urkunde_druckdaten(wtag: Wettkampftag) -> list[dict]:
    """PDFme-Merge-Daten für den Urkundendruck (Issue #82, WP9). Satzsystem-Ligen: ein Dict pro
    Mannschaft der GESAMTEN Veranstaltung (nicht nur der an diesem Wettkampftag antretenden
    Teams), Platzierung/Matchpunkte/Satzpunkte aus der bestehenden Tabellen-Berechnung
    `_get_tabelle` (`scoring.py`). KO-Ligen (Issue #118): `_get_tabelle`s Round-Robin-Metrik ist
    für den KO-Turnierverlauf strukturell ungeeignet (Platz 2/Verlierer-Goldfinale und
    Platz 3/Sieger-Bronzefinale haben identisches Sieg/Niederlage-Muster und fallen auf die
    Setzlisten-Startposition zurück) — hier kommen exakt 4 Platzierungen aus den tatsächlichen
    Finalrunden-Ergebnissen (`_get_ko_platzierung`), alle anderen Mannschaften bekommen keine
    Urkunde.
    """
    from ..models import Liga
    from .scoring import _get_ko_platzierung, _get_tabelle

    ctx = print_views._load_wtag_context(wtag)
    saison = f"{ctx['sportjahr']}/{ctx['sportjahr'] + 1}"

    if wtag.veranstaltung.liga.modus == Liga.Modus.KOSYSTEM:
        rows = [
            {
                'mannschaft_name': f'{p["mannschaft"].verein.name} {p["mannschaft"].nummer}',
                'verein_name': p['mannschaft'].verein.name,
                'platzierung': p['position'],
                'matchpunkte': None,
                'satzpunkte_netto': None,
            }
            for p in _get_ko_platzierung(wtag.veranstaltung)
        ]
    else:
        rows = [
            {
                'mannschaft_name': row['mannschaft_name'],
                'verein_name': row['verein_name'],
                'platzierung': row['position'],
                'matchpunkte': row['matchpunkte'],
                'satzpunkte_netto': row['satzpunkte_netto'],
            }
            for row in _get_tabelle(wtag.veranstaltung)
        ]

    return [
        {
            **row,
            'liga_name': ctx['liga_name'],
            'saison': saison,
            'sportjahr': ctx['sportjahr'],
            'wettkampftag_datum': ctx['wettkampftag_datum'],
            'wettkampftag_ort': ctx['wettkampftag_ort'],
            'ausrichter_name': ctx['ausrichter_name'],
            'liga_logo_b64': ctx['liga_logo_b64'] or _BLANK_PIXEL_PNG,
        }
        for row in rows
    ]


def _mannschaftsschild_druckdaten(v: Veranstaltung) -> list[dict]:
    """PDFme-Merge-Daten für die Mannschaftsschilder (Issue #15): ein Dict pro Mannschaft der
    GESAMTEN Veranstaltung, **inklusive Platzhalter-Mannschaften** (anders als bei der
    Startgeld-Abrechnung, Issue #14 — hier ist kein Geld involviert, die Schilder werden für die
    reale Aufstellung am Wettkampftag gebraucht). Platzhalter sind normale `Mannschaft`-
    Datensätze (siehe `add_platzhalter`), daher kein gesonderter Ausschluss/Einschluss nötig.

    `mannschaft_bezeichnung` ist der Vereinsname, ergänzt um die Mannschaftsnummer nur wenn der
    Verein mehr als eine Mannschaft in dieser Veranstaltung hat (sonst wäre die Nummer für die
    Aufstellung am Wettkampftag reine Redundanz).
    """
    mannschaften = list(
        Mannschaft.objects.filter(veranstaltung=v).select_related('verein').order_by('verein__name', 'nummer')
    )
    counts: dict[int, int] = defaultdict(int)
    for mann in mannschaften:
        counts[mann.verein_id] += 1
    return [
        {
            'mannschaft_bezeichnung': (
                f'{mann.verein.name} {mann.nummer}' if counts[mann.verein_id] > 1 else mann.verein.name
            ),
            'veranstaltung_name': v.name,
        }
        for mann in mannschaften
    ]


def _abrechnung_druckdaten(v: Veranstaltung) -> list[dict]:
    """PDFme-Merge-Daten für die Startgeld-Abrechnung (Issue #14): ein einziger Datensatz (eine
    flache Tabelle), analog `_setzliste_druckdaten` — die Abrechnung ist kein Dokument pro
    Mannschaft, sondern eine einzelne Vereinsnummer/Verein/Mannschaft-Übersicht für die gesamte
    Veranstaltung. Spaltenauswahl orientiert sich an der bisherigen, vom Ligaleiter manuell
    gepflegten Referenz-Abrechnung (Excel/Word-Vorgänger).

    Eine Zeile pro echter Mannschaft, sortiert nach Vereinsname. Platzhalter-Mannschaften
    (Verein-`identifier` beginnt mit `PLATZ-R`, siehe `add_platzhalter`) werden ausgeschlossen —
    kein echter Verein zum Abrechnen (anders als bei den Mannschaftsschildern, Issue #15, wo kein
    Geld involviert ist).

    Berechnung erfolgt für ALLE Wettkampftage der Veranstaltung (`veranstaltung.wettkampftage.
    count()`), unabhängig von tatsächlicher Teilnahme (keine Berücksichtigung von Nachmeldungen/
    Absagen — fachliche Entscheidung aus dem Planungsgespräch zu #14).
    """
    anzahl_wettkampftage = v.wettkampftage.count()
    mannschaften = list(
        Mannschaft.objects.filter(veranstaltung=v)
        .exclude(verein__identifier__startswith='PLATZ-R')
        .select_related('verein')
        .order_by('verein__name', 'nummer')
    )
    counts: dict[int, int] = defaultdict(int)
    for mann in mannschaften:
        counts[mann.verein_id] += 1
    gesamt_pro_mannschaft = v.startgeld * anzahl_wettkampftage
    tabelle = [
        [
            mann.verein.identifier,
            mann.verein.name,
            f'{mann.verein.name} {mann.nummer}' if counts[mann.verein_id] > 1 else mann.verein.name,
            str(anzahl_wettkampftage),
            f'{v.startgeld:.2f} €',
            f'{gesamt_pro_mannschaft:.2f} €',
        ]
        for mann in mannschaften
    ]
    gesamtsumme = gesamt_pro_mannschaft * len(mannschaften)
    ligaleiter = v.liga.verantwortlicher
    ligaleiter_name = (ligaleiter.get_full_name() or ligaleiter.email) if ligaleiter else ''
    return [{
        'veranstaltung_name': v.name,
        'liga_name': v.liga.name,
        'sportjahr': str(v.sportjahr),
        'print_date': date.today().strftime('%d.%m.%Y'),
        'ligaleiter_name': ligaleiter_name,
        'gesamtsumme': f'{gesamtsumme:.2f} €',
        'tabelle': json.dumps(tabelle),
    }]


_FINALBAUM_LABEL_PREFIXE = {
    'Viertelfinale': 'vf', 'Halbfinale': 'hf', 'Finale': 'finale', 'Spiel um Platz 3': 'platz3',
}


def _finalbaum_druckdaten(v: Veranstaltung) -> list[dict]:
    """PDFme-Merge-Daten für den Finalbaum-Druck (Issue #59): ein einziger Datensatz für den
    kompletten KO-Turnierbaum einer Veranstaltung, analog `_abrechnung_druckdaten`. Nutzt
    dieselbe Bracket-Assembly wie der öffentliche Bracket-Endpoint (`assemble_bracket`,
    `_bracket.py`) — keine doppelte Runden-Labelling-/Bronze-vor-Gold-Logik.

    Feldnamen sind flach je Runden-Präfix + Begegnung (z.B. `vf1_heim_name`,
    `hf2_gast_satzpunkte`). Finale/„Spiel um Platz 3" haben immer genau eine Begegnung und
    bekommen daher keine Nummer im Präfix (`finale_heim_name` statt `finale1_heim_name`).

    Unbekannte Mannschaftsnamen (Sieger einer vorangehenden Runde steht noch nicht fest) werden
    bewusst als leerer String ausgegeben — anders als beim Schusszettel-Platzhaltertext ("Sieger
    aus Runde X, Begegnung Y") trägt der Kampfrichter hier den tatsächlichen Mannschaftsnamen von
    Hand ein, sobald er feststeht. Satzpunkte analog: Wert falls im System bereits erfasst, sonst
    leer.
    """
    result = assemble_bracket(v)
    row: dict = {}
    for runde in result['runden']:
        base_prefix = _FINALBAUM_LABEL_PREFIXE.get(runde['label'], f"runde{runde['nr']}")
        einzelne_begegnung = len(runde['matches']) == 1
        for match in runde['matches']:
            prefix = base_prefix if einzelne_begegnung else f"{base_prefix}{match['begegnung']}"
            for seite in ('heim', 'gast'):
                row[f'{prefix}_{seite}_name'] = match[seite]['mannschaft_name'] or ''
                satzpunkte = match[seite]['satzpunkte']
                row[f'{prefix}_{seite}_satzpunkte'] = str(satzpunkte) if satzpunkte is not None else ''
    return [row]


@api_controller('/druckvorlagen', auth=RollenJWTAuth(), tags=['Druckvorlagen'])
class DruckvorlageController:

    @route.get('', response=list[DruckVorlageSchema])
    def list_druckvorlagen(
            self, request, document_type: str | None = None,
            scope_type: str | None = None, scope_id: int | None = None,
    ):
        if not _can(request.user, 'wettkampf.view_druckvorlage'):
            raise HttpError(403, 'Forbidden')
        # Sportleiter/Ausrichter dürfen keine Vorlage auswählen (Issue #95) — bei gesetztem Scope
        # bekommen sie serverseitig nur die aufgelöste Einzel-Vorlage zurück (Veranstaltungs-
        # Override oder globaler ist_standard-Fallback). Ligaleiter/Admin (change_druckvorlage)
        # behalten die volle, freie Auswahl — für sie greift dieser Zweig bewusst nicht.
        if scope_type and scope_id and document_type and not _can(request.user, 'wettkampf.change_druckvorlage'):
            veranstaltung = _resolve_scope_veranstaltung(request, scope_type, scope_id)
            vorlage = _resolve_standard_vorlage(veranstaltung, document_type)
            return [vorlage] if vorlage else []
        qs = _visible_queryset(request.user)
        if document_type:
            qs = qs.filter(dokument_typ=document_type)
        vorlagen = list(qs)
        # Ligaleiter/Admin behalten die volle Auswahl, aber der Client soll die Veranstaltungs-
        # Standardvorlage als Default vorschlagen können statt nur der globalen ist_standard-
        # Vorlage (Issue #116) — dafür hier zusätzlich markieren, welche Vorlage das ist.
        if scope_type and scope_id and document_type:
            veranstaltung = _veranstaltung_from_scope_unchecked(scope_type, scope_id)
            if veranstaltung is not None:
                standard = _resolve_standard_vorlage(veranstaltung, document_type)
                standard_id = standard.id if standard else None
                for v in vorlagen:
                    v.ist_veranstaltung_standard = v.id == standard_id
        return vorlagen

    @route.get('/{vorlage_id}', response=DruckVorlageSchema)
    def get_druckvorlage(self, request, vorlage_id: int):
        if not _can(request.user, 'wettkampf.view_druckvorlage'):
            raise HttpError(403, 'Forbidden')
        return get_object_or_404(_visible_queryset(request.user), id=vorlage_id)

    @route.post('', response=DruckVorlageSchema)
    def create_druckvorlage(self, request, data: CreateDruckVorlageSchema):
        if not _can(request.user, 'wettkampf.add_druckvorlage'):
            raise HttpError(403, 'Forbidden')
        return DruckVorlage.objects.create(
            name=data.name,
            dokument_typ=data.document_type,
            sichtbarkeit=data.visibility,
            owner=request.user,
            template_json=data.template_json,
        )

    @route.patch('/{vorlage_id}', response=DruckVorlageSchema)
    def update_druckvorlage(self, request, vorlage_id: int, data: UpdateDruckVorlageSchema):
        if not _can(request.user, 'wettkampf.change_druckvorlage'):
            raise HttpError(403, 'Forbidden')
        vorlage = get_object_or_404(DruckVorlage, id=vorlage_id)
        if vorlage.ist_standard:
            raise HttpError(409, 'Standard-Vorlagen können nicht bearbeitet werden — bitte duplizieren.')
        if vorlage.owner_id != request.user.id and not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        if data.name is not None:
            vorlage.name = data.name
        if data.visibility is not None:
            vorlage.sichtbarkeit = data.visibility
        if data.template_json is not None:
            vorlage.template_json = data.template_json
        vorlage.save()
        return vorlage

    @route.delete('/{vorlage_id}', response={204: None})
    def delete_druckvorlage(self, request, vorlage_id: int):
        if not _can(request.user, 'wettkampf.delete_druckvorlage'):
            raise HttpError(403, 'Forbidden')
        vorlage = get_object_or_404(DruckVorlage, id=vorlage_id)
        if vorlage.ist_standard:
            raise HttpError(409, 'Standard-Vorlagen können nicht gelöscht werden.')
        if vorlage.owner_id != request.user.id and not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        vorlage.delete()
        return 204, None

    @route.post('/{vorlage_id}/duplizieren', response=DruckVorlageSchema)
    def duplizieren(self, request, vorlage_id: int):
        # add_druckvorlage, nicht view_druckvorlage: Duplizieren erzeugt einen neuen, eigenen
        # Datensatz — ist also fachlich ein "Anlegen". Sportleiter/Ausrichter (nur
        # view_druckvorlage, dürfen laut Issue #94 keine Vorlagen anlegen) könnten sonst über
        # diesen Endpoint trotzdem eigene Vorlagen erzeugen.
        if not _can(request.user, 'wettkampf.add_druckvorlage'):
            raise HttpError(403, 'Forbidden')
        quelle = get_object_or_404(_visible_queryset(request.user), id=vorlage_id)
        return DruckVorlage.objects.create(
            name=f'{quelle.name} (Kopie)',
            dokument_typ=quelle.dokument_typ,
            sichtbarkeit=DruckVorlage.Sichtbarkeit.PRIVAT,
            owner=request.user,
            template_json=quelle.template_json,
            ist_standard=False,
        )


@api_controller('/wettkampftage/{wettkampftag_id}/druckdaten', auth=RollenJWTAuth(), tags=['Druckvorlagen'])
class DruckdatenScaffoldController:
    """Generischer Merge-Daten-Endpoint für PDFme-Dokumente, wettkampftag-weit.

    _PDFME_DOKUMENTE listet die bereits migrierten Typen. WP2-WP9 (#75-#82) fügen
    jeweils einen Eintrag + einen Dispatch-Zweig hinzu.
    """

    @route.get('/{dokument_typ}', response=list[dict[str, Any]])
    def get_druckdaten(self, request, wettkampftag_id: int, dokument_typ: str):
        if dokument_typ not in _PDFME_DOKUMENTE:
            raise HttpError(400, f'Dokumenttyp noch nicht migriert. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        wtag = get_object_or_404(
            Wettkampftag.objects.select_related('veranstaltung__liga')
            .prefetch_related('veranstaltung__wettkampftage'),
            id=wettkampftag_id,
        )
        if dokument_typ == 'rueckennummern':
            return _rueckennummern_druckdaten(
                wtag.veranstaltung.liga, wtag.veranstaltung.sportjahr, print_views._load_mannschaften(wtag)
            )
        if dokument_typ == 'lizenzen':
            return _lizenzen_druckdaten(
                wtag.veranstaltung.liga, wtag.veranstaltung, print_views._load_mannschaften(wtag)
            )
        if dokument_typ == 'setzliste':
            return _setzliste_druckdaten(wtag)
        if dokument_typ == 'bogenkontrollliste':
            return _bogenkontrollliste_druckdaten(wtag)
        if dokument_typ == 'meldezettel':
            return _meldezettel_druckdaten(wtag)
        if dokument_typ == 'schusszettel':
            return _schusszettel_druckdaten(wtag)
        if dokument_typ == 'urkunde':
            # Ursprünglich (Issue #82) war der Urkunden-Zugriff enger als bei den übrigen
            # Dokumenten (nur Ligaleiter, Admin, Ausrichter). Seit Issue #94 hat Sportleiter
            # ebenfalls `view_druckvorlage` (siehe `seed_roles.py`) und kann Urkunden daher
            # über diesen Check nun ebenfalls sehen — das ist mittlerweile so gewollt, die
            # fachliche Anforderung aus #82 wurde mit #94/#95 bewusst gelockert (kein offener
            # Sicherheits-Fund, siehe Security-Review nach #96/#98-#104).
            if not _can(request.user, 'wettkampf.view_druckvorlage'):
                raise HttpError(403, 'Forbidden')
            return _urkunde_druckdaten(wtag)
        if dokument_typ == 'aushang':
            return _aushang_druckdaten(wtag)
        raise HttpError(400, f'Unbekanntes Dokument. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')
