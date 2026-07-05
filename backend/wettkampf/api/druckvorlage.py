"""Druckvorlagen-Fundament: CRUD + PDFme-Merge-Daten-Scaffold (WP1, Issue #74)."""
from typing import Any

from django.db.models import Q
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from ._constants import _PDFME_DOKUMENTE
from ._helpers import _can
from ..models import DruckVorlage, Wettkampftag
from ..schemas import CreateDruckVorlageSchema, DruckVorlageSchema, UpdateDruckVorlageSchema


def _visible_queryset(user):
    return DruckVorlage.objects.filter(Q(owner=user) | Q(sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH))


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
        if vorlage.owner_id != request.user.id and not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        if vorlage.ist_standard:
            raise HttpError(409, 'Standard-Vorlagen können nicht bearbeitet werden — bitte duplizieren.')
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
        if vorlage.owner_id != request.user.id and not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        if vorlage.ist_standard:
            raise HttpError(409, 'Standard-Vorlagen können nicht gelöscht werden.')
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
    """Generischer Merge-Daten-Endpoint für PDFme-Dokumente.

    Scaffold in WP1: _PDFME_DOKUMENTE ist leer, jeder dokument_typ liefert 400.
    WP2-WP9 (#75-#82) fügen jeweils einen Eintrag + einen Dispatch-Zweig hinzu.
    """

    @route.get('/{dokument_typ}', response=list[dict[str, Any]])
    def get_druckdaten(self, request, wettkampftag_id: int, dokument_typ: str):
        if dokument_typ not in _PDFME_DOKUMENTE:
            raise HttpError(400, f'Dokumenttyp noch nicht migriert. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        get_object_or_404(Wettkampftag, id=wettkampftag_id)
        # WP2-WP9 (#75-#82): je einen `if dokument_typ == '...': return [...]`-Zweig ergänzen.
        raise HttpError(400, f'Unbekanntes Dokument. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')
