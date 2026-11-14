"""Liga-Berichte (Issue #150): öffentliche Leseendpoints und Verwaltung durch Admin und
(Co-)Verantwortliche der jeweiligen Liga. Zuständigkeit über `verwaltete_liga_ids`
(respektiert `X-Active-Role`) **und** die vorhandene Permission `change_liga` (Security-Review M5);
keine eigene Django-Permission."""
import html

import nh3
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import File, Query
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja_extra import api_controller, route

from accounts.auth import RollenJWTAuth
from vereinsverwaltung.utils import is_ligaleiter, verwaltete_liga_ids
from wettkampf.api import _svg_to_png
from wettkampf.api._helpers import _verify_raster_image
from wettkampf.models import Liga

from .api import (
    _ALLOWED_IMAGE_TYPES,
    _MAX_IMAGE_SIZE,
    _NEWS_ANZAHL_MAX,
    _auszug,
    _clean_news_text,
)
from .models import LigaBericht
from .schemas import (
    LigaBerichtAdminSchema,
    LigaBerichtDetailSchema,
    LigaBerichtIn,
    LigaBerichtListSchema,
    LigaBerichtPatch,
    NewsBildSchema,
)


_TEASER_MAX = 250


def _clean_teaser(value: str) -> str:
    """Teaser ist reiner Text: Tags entfernen, Entities auflösen, Leerraum zusammenfassen."""
    plain = html.unescape(nh3.clean(value or '', tags=set()))
    return ' '.join(plain.split())[:_TEASER_MAX]


_AUTOR_MAX = 100
_ALLE_MAX = 200


def _clean_autor(value: str) -> str:
    """Autor ist reiner Text (Name): Tags entfernen, Entities auflösen, Leerraum zusammenfassen."""
    plain = html.unescape(nh3.clean(value or '', tags=set()))
    return ' '.join(plain.split())[:_AUTOR_MAX]


def _anzeigename(user):
    if user is None:
        return None
    return user.get_full_name().strip() or user.get_username()


def _list(b: LigaBericht) -> LigaBerichtListSchema:
    return LigaBerichtListSchema(
        id=b.id, titel=b.titel, auszug=b.teaser or b.auszug or _auszug(b.text),
        veroeffentlicht_am=b.veroeffentlicht_am,
        bild_url=b.bild.url if b.bild else None,
        quelle=b.quelle, liga_id=b.liga_id, liga_name=b.liga.name,
    )


def _detail(b: LigaBericht) -> LigaBerichtDetailSchema:
    return LigaBerichtDetailSchema(
        **_list(b).dict(), text=b.text, quelle_url=b.quelle_url, autor=b.autor,
    )


def _admin(b: LigaBericht) -> LigaBerichtAdminSchema:
    return LigaBerichtAdminSchema(
        **_detail(b).dict(),
        teaser=b.teaser,
        erstellt_am=b.erstellt_am,
        erstellt_von_name=_anzeigename(b.erstellt_von),
        zuletzt_bearbeitet_von_name=_anzeigename(b.zuletzt_bearbeitet_von),
        zuletzt_bearbeitet_am=b.zuletzt_bearbeitet_am,
    )


def _qs():
    return LigaBericht.objects.select_related('liga', 'erstellt_von', 'zuletzt_bearbeitet_von')


def _published(liga_id: int | None = None):
    qs = _qs().filter(veroeffentlicht_am__lte=timezone.localdate())
    if liga_id is not None:
        qs = qs.filter(liga_id=liga_id)
    return qs


def _darf_liga(user, liga_id: int) -> bool:
    """Admin, oder Ligaleiter (`change_liga`) mit Zuständigkeit für die Liga. Die Zuordnung allein
    genügt nicht: bei Rollenentzug (Permission weg) muss eine verbliebene Zuordnung wirkungslos sein
    (Security-Review M5, Issue #162)."""
    return bool(user.is_staff) or (
        user.has_perm('wettkampf.change_liga') and liga_id in verwaltete_liga_ids(user)
    )


def _require_liga(request, liga_id: int) -> None:
    if not _darf_liga(request.user, liga_id):
        raise HttpError(403, 'Du bist für diese Liga nicht zuständig.')


def _require_verwalter(request) -> None:
    user = request.user
    if not (user.is_staff or is_ligaleiter(user)):
        raise HttpError(403, 'Nur Administratoren und Ligaleiter können Liga-Berichte verwalten.')


def _get_verwaltbar(request, bericht_id: int) -> LigaBericht:
    b = get_object_or_404(_qs(), pk=bericht_id)
    if not _darf_liga(request.user, b.liga_id):
        if b.veroeffentlicht_am > timezone.localdate():
            # Unveröffentlichte Berichte fremder Ligen existieren für Unberechtigte nicht
            # (Security-Review N7, Issue #164); veröffentlichte sind ohnehin öffentlich → 403
            raise HttpError(404, 'Nicht gefunden.')
        raise HttpError(403, 'Du bist für diese Liga nicht zuständig.')
    return b


def _autor_festlegen(gesendet, vorhanden: str) -> str:
    """Autor mit redaktioneller Verantwortung (Issues #157/#163) — nie leer speichern und nie
    stillschweigend den Login-Namen veröffentlichen.
    - nicht gesendet: ein bestehender Autor bleibt; fehlt er (neu/Altbericht) → 422
    - gesendet, aber leer: 422"""
    if gesendet is None:
        if vorhanden:
            return vorhanden
        raise HttpError(422, 'Bitte gib einen Autor an.')
    autor = _clean_autor(gesendet)
    if not autor:
        raise HttpError(422, 'Der Autor darf nicht leer sein.')
    return autor


def _stamp(b: LigaBericht, user) -> None:
    b.zuletzt_bearbeitet_von = user


@api_controller('/homepage', tags=['Liga-Berichte'], auth=None)
class LigaBerichteController:

    # Statische Pfade (/alle, /verwaltung) vor /{id}; zusätzlich Int-Konverter.

    @route.get('/liga-berichte', response=list[LigaBerichtListSchema])
    def neueste(self, request, limit: int = Query(3, ge=1, le=_NEWS_ANZAHL_MAX),
                liga_id: int | None = None):
        return [_list(b) for b in _published(liga_id)[:limit]]

    @route.get('/liga-berichte/alle', response=list[LigaBerichtListSchema])
    def alle(self, request, liga_id: int | None = None,
             limit: int = Query(_ALLE_MAX, ge=1, le=_ALLE_MAX), offset: int = Query(0, ge=0)):
        # Begrenzt (Security-Review M1): neueste zuerst, `offset` zum Blättern
        return [_list(b) for b in _published(liga_id)[offset:offset + limit]]

    @route.get('/liga-berichte/verwaltung', response=list[LigaBerichtAdminSchema], auth=RollenJWTAuth())
    def verwaltung(self, request):
        _require_verwalter(request)
        qs = _qs()
        if not request.user.is_staff:
            qs = qs.filter(liga_id__in=verwaltete_liga_ids(request.user))
        return [_admin(b) for b in qs]

    @route.post('/liga-berichte', response={201: LigaBerichtAdminSchema}, auth=RollenJWTAuth())
    def create(self, request, data: LigaBerichtIn):
        _require_verwalter(request)
        liga = get_object_or_404(Liga, pk=data.liga_id)
        _require_liga(request, liga.id)
        b = LigaBericht(
            liga=liga, titel=data.titel, text=_clean_news_text(data.text),
            teaser=_clean_teaser(data.teaser),
            autor=_autor_festlegen(data.autor, ''),
            quelle=data.quelle, quelle_url=data.quelle_url,
            erstellt_von=request.user, zuletzt_bearbeitet_von=request.user,
        )
        b.auszug = _auszug(b.text)
        if data.veroeffentlicht_am:
            b.veroeffentlicht_am = data.veroeffentlicht_am
        b.save()
        return 201, _admin(b)

    @route.get('/liga-berichte/{int:bericht_id}', response=LigaBerichtDetailSchema)
    def detail(self, request, bericht_id: int):
        return _detail(get_object_or_404(_published(), pk=bericht_id))

    @route.patch('/liga-berichte/{int:bericht_id}', response=LigaBerichtAdminSchema, auth=RollenJWTAuth())
    def update(self, request, bericht_id: int, data: LigaBerichtPatch):
        b = _get_verwaltbar(request, bericht_id)
        fields = data.dict(exclude_unset=True)
        if data.liga_id is not None and data.liga_id != b.liga_id:
            neue_liga = get_object_or_404(Liga, pk=data.liga_id)
            _require_liga(request, neue_liga.id)
            b.liga = neue_liga
        if data.titel is not None:
            b.titel = data.titel
        if data.text is not None:
            b.text = _clean_news_text(data.text)
            b.auszug = _auszug(b.text)
        if data.veroeffentlicht_am is not None:
            b.veroeffentlicht_am = data.veroeffentlicht_am
        b.autor = _autor_festlegen(data.autor if 'autor' in fields else None, b.autor)
        if 'teaser' in fields and data.teaser is not None:
            b.teaser = _clean_teaser(data.teaser)
        if 'quelle' in fields and data.quelle is not None:
            b.quelle = data.quelle
        if 'quelle_url' in fields and data.quelle_url is not None:
            b.quelle_url = data.quelle_url
        _stamp(b, request.user)
        b.save()
        return _admin(b)

    @route.delete('/liga-berichte/{int:bericht_id}', response={204: None}, auth=RollenJWTAuth())
    def delete(self, request, bericht_id: int):
        b = _get_verwaltbar(request, bericht_id)
        if b.bild:
            b.bild.delete(save=False)
        b.delete()
        return 204, None

    @route.patch('/liga-berichte/{int:bericht_id}/bild', response=NewsBildSchema, auth=RollenJWTAuth())
    def bild_upload(self, request, bericht_id: int, bild: UploadedFile = File(...)):
        b = _get_verwaltbar(request, bericht_id)
        if bild.content_type not in _ALLOWED_IMAGE_TYPES:
            raise HttpError(400, 'Ungültiges Dateiformat')
        if bild.size > _MAX_IMAGE_SIZE:
            raise HttpError(400, 'Bild darf maximal 2 MB groß sein')
        if bild.content_type == 'image/svg+xml':
            bild = _svg_to_png(bild)
        else:
            bild = _verify_raster_image(bild)
        if b.bild:
            b.bild.delete(save=False)
        b.bild = bild
        _stamp(b, request.user)
        b.save()
        return NewsBildSchema(bild_url=b.bild.url)

    @route.delete('/liga-berichte/{int:bericht_id}/bild', response={204: None}, auth=RollenJWTAuth())
    def bild_delete(self, request, bericht_id: int):
        b = _get_verwaltbar(request, bericht_id)
        if b.bild:
            b.bild.delete(save=False)
            b.bild = None
            _stamp(b, request.user)
            b.save()
        return 204, None
