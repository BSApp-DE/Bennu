"""Druckvorlagen-Fundament: CRUD + PDFme-Merge-Daten-Scaffold (WP1, Issue #74)."""
import json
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
        # WP4-WP9 (#77-#82): je einen weiteren Zweig ergänzen.
        raise HttpError(400, f'Unbekanntes Dokument. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')
