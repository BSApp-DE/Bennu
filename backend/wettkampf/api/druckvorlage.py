"""Druckvorlagen-Fundament: CRUD + PDFme-Merge-Daten-Scaffold (WP1, Issue #74)."""
import json
from collections import defaultdict
from typing import Any

from django.db.models import Q
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from ._constants import _PDFME_DOKUMENTE
from ._helpers import _can
from .. import print_views
from ..models import DruckVorlage, Wettkampftag
from ..schemas import CreateDruckVorlageSchema, DruckVorlageSchema, UpdateDruckVorlageSchema


def _visible_queryset(user):
    return DruckVorlage.objects.filter(Q(owner=user) | Q(sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH))


# 1x1 transparentes PNG als Platzhalter, wenn keine Liga (bzw. kein Logo) vorhanden ist.
# pdfme's image-Plugin versucht bei einem leeren String, ein Bild zu dekodieren, was je nach
# Browser/Canvas-Implementierung zu einem hängenden Promise statt eines Fehlers führt.
_BLANK_PIXEL_PNG = (
    'data:image/png;base64,'
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='
)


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


def _bogenkontrollliste_druckdaten(wtag: Wettkampftag) -> list[dict]:
    """PDFme-Merge-Daten für die Bogenkontrollliste: ein Datensatz pro Mannschaft (eine Seite
    je Team), da — anders als bei Rückennummern/Lizenzen — Anwesenheit/Bogen-OK/Match-Spalten
    für das ganze Team auf einen Blick abgehakt werden, nicht pro Schütze einzeln.

    Übernimmt exakt die Mitglieder-/Rückennummer-Logik aus dem alten
    `print_views.build_bogenkontrollliste`, formt das Ergebnis aber in ein flaches
    `tabelle`-2D-Array (JSON-String, pdfme `table`-Schema-Format).

    Die Anw./Bogen-OK/Match-Zellen bleiben bewusst inhaltsleer — die Zellrahmen der Tabelle
    bilden die Ankreuz-Box rein optisch ab, statt von der Glyphen-Abdeckung eines Unicode-
    Checkbox-Zeichens (☐) durch die pdfme-Default-Schriftart abzuhängen.
    """
    ctx = print_views._load_wtag_context(wtag)
    matches = print_views._load_matches(wtag)
    match_numbers = sorted({m.nr for m in matches})

    _LEER_SPALTEN = [''] * (2 + _BOGENKONTROLLE_MAX_MATCHES + 1)  # Anw., Bogen-OK, M1-M7, Bemerkungen

    result = []
    for mann in print_views._load_mannschaften(wtag):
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

        result.append({
            'liga_name': ctx['liga_name'],
            'veranstaltung_name': ctx['veranstaltung_name'],
            'wettkampftag_tag': ctx['wettkampftag_tag'],
            'wettkampftag_datum': ctx['wettkampftag_datum'],
            'wettkampftag_ort': ctx['wettkampftag_ort'],
            'print_date': ctx['print_date'],
            'team_name': f'{mann.verein.name} {mann.nummer}',
            'verein_name': mann.verein.name,
            'naechste_freie_rueckennummer': next_rnr,
            'match_numbers': match_numbers,
            'tabelle': json.dumps(tabelle),
        })
    return result


@api_controller('/druckvorlagen', auth=JWTAuth(), tags=['Druckvorlagen'])
class DruckvorlageController:

    @route.get('', response=list[DruckVorlageSchema])
    def list_druckvorlagen(self, request, dokument_typ: str | None = None):
        if not _can(request.user, 'wettkampf.view_druckvorlage'):
            raise HttpError(403, 'Forbidden')
        qs = _visible_queryset(request.user)
        if dokument_typ:
            qs = qs.filter(dokument_typ=dokument_typ)
        return list(qs)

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
            dokument_typ=data.dokument_typ,
            sichtbarkeit=data.sichtbarkeit,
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
        if data.sichtbarkeit is not None:
            vorlage.sichtbarkeit = data.sichtbarkeit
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
        if not _can(request.user, 'wettkampf.view_druckvorlage'):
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


@api_controller('/wettkampftage/{wettkampftag_id}/druckdaten', auth=JWTAuth(), tags=['Druckvorlagen'])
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
        # WP6-WP9 (#79-#82): je einen weiteren Zweig ergänzen.
        raise HttpError(400, f'Unbekanntes Dokument. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')
