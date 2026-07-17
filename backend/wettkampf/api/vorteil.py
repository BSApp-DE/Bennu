"""Manueller Tabellen-Vorteil bei Gleichstand, pro Wettkampftag (Issue #71)."""
from datetime import date as _date

from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from vereinsverwaltung.utils import ausrichter_verein_ids, is_ausrichter, is_ligaleiter
from ..models import Mannschaft, MannschaftVorteil, Wettkampftag
from ..schemas import VorteilCreateSchema


def _check_vorteil_permission(request, wtag: Wettkampftag) -> None:
    if request.user.is_staff:
        return
    if is_ligaleiter(request.user):
        liga_ids = set(request.user.verwaltete_ligen.values_list('id', flat=True))
        if wtag.veranstaltung.liga_id in liga_ids:
            return
    if is_ausrichter(request.user):
        if (
                wtag.ausrichter_id in ausrichter_verein_ids(request.user)
                and wtag.datum and abs((wtag.datum - _date.today()).days) <= 1
        ):
            return
    raise HttpError(403, 'Forbidden')


@api_controller('/wettkampftage/{wettkampftag_id}/vorteil', auth=JWTAuth(), tags=['Durchführung'])
class VorteilController:

    @route.get('', response=list[int])
    def list_vorteile(self, request, wettkampftag_id: int):
        wtag = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        _check_vorteil_permission(request, wtag)
        return list(MannschaftVorteil.objects.filter(wettkampftag=wtag).values_list('mannschaft_id', flat=True))

    @route.post('', response={204: None})
    def set_vorteil(self, request, wettkampftag_id: int, data: VorteilCreateSchema):
        wtag = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        _check_vorteil_permission(request, wtag)
        mannschaft = get_object_or_404(Mannschaft, id=data.mannschaft_id)
        MannschaftVorteil.objects.get_or_create(wettkampftag=wtag, mannschaft=mannschaft)
        return 204, None

    @route.delete('/{mannschaft_id}', response={204: None})
    def remove_vorteil(self, request, wettkampftag_id: int, mannschaft_id: int):
        wtag = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        _check_vorteil_permission(request, wtag)
        deleted, _ = MannschaftVorteil.objects.filter(
            wettkampftag=wtag, mannschaft_id=mannschaft_id
        ).delete()
        if not deleted:
            raise HttpError(404, 'Vorteil nicht gefunden')
        return 204, None
