from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from ninja import File, Form
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from vereinsverwaltung.models import Region
from vereinsverwaltung.utils import (
    darf_liga_schreiben, is_ligaleiter, ligaleiter_region_ids, verwaltete_liga_ids,
)
from ._helpers import (
    _can, _sanitize_html, _svg_to_png, _verify_generic_image, _verify_pdf, _verify_raster_image,
)
from ..models import Disziplin, Liga, LigaDatei, Veranstaltung
from ..schemas import (
    CreateLigaSchema, DisziplinSchema, LigaSchema, LigaDateiSchema, UpdateLigaSchema,
)


def _datei_out(d: LigaDatei) -> dict:
    return {
        'id': d.id,
        'name': d.name,
        # Issue #25: nie die rohe /media/-URL exponieren — Downloads laufen ausschließlich
        # über den geschützten /download-Endpoint (siehe download_datei unten), der auch
        # den Content-Disposition-Header setzt. is_pdf wird aus der tatsächlichen,
        # serverseitig verifizierten Endung ermittelt (siehe upload_datei).
        'is_pdf': d.datei.name.lower().endswith('.pdf'),
        'uploaded_at': d.uploaded_at,
    }


def _pruefe_uebergeordnete_fuer_ligaleiter(user, liga_id, uebergeordnete_id, geaendert: bool):
    """Bug #133 — Ligaleiter (nicht Staff) müssen jede Liga unter eine übergeordnete Liga hängen,
    für die sie selbst zuständig sind; nur Admins dürfen Wurzel-Ligen anlegen. Die Zuständigkeit
    wird nur bei einer tatsächlichen Änderung geprüft: Beim Anlegen ist die Elternliga Pflicht,
    beim Speichern einer bestehenden Liga bleibt der Stand (auch ohne oder mit fremder
    Elternliga) unangetastet, solange die Elternliga nicht geändert wird."""
    if not is_ligaleiter(user):
        return
    if liga_id is not None and not geaendert:
        return
    if uebergeordnete_id is None:
        raise HttpError(400, 'Eine Liga braucht eine übergeordnete Liga')
    if liga_id is not None and uebergeordnete_id == liga_id:
        raise HttpError(400, 'Eine Liga kann nicht ihre eigene übergeordnete Liga sein')
    if geaendert and uebergeordnete_id not in verwaltete_liga_ids(user):
        raise HttpError(403, 'Übergeordnete Liga nicht erlaubt')


def _liga_out(l: Liga) -> dict:
    if hasattr(l, '_prefetched_objects_cache') and 'dateien' in l._prefetched_objects_cache:
        dateien = [_datei_out(d) for d in l.dateien.all()]
    else:
        dateien = []
    return {
        'id': l.id,
        'name': l.name,
        'region_id': l.region_id,
        'region_name': l.region.region_name,
        'disziplin_id': l.disziplin_id,
        'disziplin_name': l.disziplin.name,
        'uebergeordnete_liga_id': l.uebergeordnete_liga_id,
        'uebergeordnete_liga_name': l.uebergeordnete_liga.name if l.uebergeordnete_liga else None,
        'verantwortlicher_id': l.verantwortlicher_id,
        'verantwortlicher_email': l.verantwortlicher.email if l.verantwortlicher else None,
        'co_verantwortliche': [{'id': u.id, 'email': u.email} for u in l.co_verantwortliche.all()],
        'beschreibung': l.beschreibung,
        'logo_url': l.logo.url if l.logo else None,
        'dateien': dateien,
        'modus': l.modus,
        'hat_veranstaltungen': Veranstaltung.objects.filter(liga=l).exists(),
    }


@api_controller('/disziplinen', auth=RollenJWTAuth(), tags=['Disziplinen'])
class DisziplinController:

    @route.get('', response=list[DisziplinSchema])
    def list_disziplinen(self, request):
        return list(Disziplin.objects.all())


@api_controller('/ligen', auth=RollenJWTAuth(), tags=['Ligen'])
class LigaController:

    @route.get('', response=list[LigaSchema])
    def list_ligen(self, request):
        if not _can(request.user, 'wettkampf.view_liga'):
            raise HttpError(403, 'Forbidden')
        qs = Liga.objects.select_related(
            'region', 'disziplin', 'uebergeordnete_liga', 'verantwortlicher'
        ).prefetch_related('co_verantwortliche')
        if not request.user.is_staff and request.user.has_perm('wettkampf.change_liga'):
            # Vormals nur `verantwortlicher=request.user` — ließ Co-Ligaleiter (#7) leer
            # ausgehen, da sie kein primärer Verantwortlicher sind.
            qs = qs.filter(id__in=verwaltete_liga_ids(request.user))
        return [_liga_out(l) for l in qs]

    @route.get('/{liga_id}', response=LigaSchema)
    def get_liga(self, request, liga_id: int):
        if not _can(request.user, 'wettkampf.view_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(
            Liga.objects.select_related('region', 'disziplin', 'uebergeordnete_liga', 'verantwortlicher')
            .prefetch_related('dateien', 'co_verantwortliche'),
            id=liga_id,
        )
        return _liga_out(l)

    @route.post('', response=LigaSchema)
    def create_liga(self, request, data: CreateLigaSchema):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        if not _can(request.user, 'wettkampf.add_liga'):
            raise HttpError(403, 'Forbidden')
        if is_ligaleiter(request.user) and data.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Region nicht erlaubt')
        if is_ligaleiter(request.user) and data.verantwortlicher_id not in (None, request.user.id):
            raise HttpError(403, 'Als Ligaleiter darfst du nur dich selbst als Verantwortlichen eintragen')
        _pruefe_uebergeordnete_fuer_ligaleiter(
            request.user, None, data.uebergeordnete_liga_id, geaendert=True
        )
        region = get_object_or_404(Region, id=data.region_id)
        disziplin = get_object_or_404(Disziplin, id=data.disziplin_id)
        uebergeordnete = (
            get_object_or_404(Liga, id=data.uebergeordnete_liga_id)
            if data.uebergeordnete_liga_id else None
        )
        verantwortlicher = (
            get_object_or_404(User, id=data.verantwortlicher_id)
            if data.verantwortlicher_id else None
        )
        l = Liga.objects.create(
            name=data.name,
            region=region,
            disziplin=disziplin,
            uebergeordnete_liga=uebergeordnete,
            verantwortlicher=verantwortlicher,
            beschreibung=_sanitize_html(data.beschreibung),
            modus=data.modus,
        )
        l.refresh_from_db()
        return _liga_out(Liga.objects.select_related(
            'region', 'disziplin', 'uebergeordnete_liga', 'verantwortlicher'
        ).prefetch_related('co_verantwortliche').get(id=l.id))

    @route.patch('/{liga_id}', response=LigaSchema)
    def update_liga(self, request, liga_id: int, data: UpdateLigaSchema):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        if not _can(request.user, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(Liga, id=liga_id)
        # Issue #115 — Zuständigkeit anhand des UNVERÄNDERTEN Zielobjekts prüfen, bevor irgendetwas
        # (auch verantwortlicher_id) geändert wird; sonst könnte sich ein fremder Ligaleiter selbst
        # als Verantwortlichen eintragen und die Liga übernehmen.
        if not darf_liga_schreiben(request.user, l.id, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        with transaction.atomic():
            return self._update_liga(request, l, data, User)

    def _update_liga(self, request, l, data, User):
        if data.name is not None:
            l.name = data.name
        if data.region_id is not None:
            if is_ligaleiter(request.user) and data.region_id not in ligaleiter_region_ids(request.user):
                raise HttpError(403, 'Region nicht erlaubt')
            l.region = get_object_or_404(Region, id=data.region_id)
        if data.disziplin_id is not None:
            l.disziplin = get_object_or_404(Disziplin, id=data.disziplin_id)
        neue_uebergeordnete_id = (
            data.uebergeordnete_liga_id
            if 'uebergeordnete_liga_id' in data.model_fields_set
            else l.uebergeordnete_liga_id
        )
        _pruefe_uebergeordnete_fuer_ligaleiter(
            request.user, l.id, neue_uebergeordnete_id,
            geaendert=neue_uebergeordnete_id != l.uebergeordnete_liga_id,
        )
        if 'uebergeordnete_liga_id' in data.model_fields_set:
            l.uebergeordnete_liga = (
                get_object_or_404(Liga, id=data.uebergeordnete_liga_id)
                if data.uebergeordnete_liga_id else None
            )
        if 'verantwortlicher_id' in data.model_fields_set and data.verantwortlicher_id != l.verantwortlicher_id:
            if is_ligaleiter(request.user) and data.verantwortlicher_id not in (None, request.user.id):
                raise HttpError(403, 'Als Ligaleiter darfst du nur dich selbst als Verantwortlichen eintragen')
            # Hauptverantwortlichen ändern/entfernen darf nur Staff oder der Hauptverantwortliche selbst;
            # ein Co-Verantwortlicher kann ihn nicht verdrängen.
            if not request.user.is_staff and request.user.id != l.verantwortlicher_id:
                raise HttpError(403, 'Nur der Hauptverantwortliche oder ein Admin darf den Verantwortlichen ändern')
            l.verantwortlicher = (
                get_object_or_404(User, id=data.verantwortlicher_id)
                if data.verantwortlicher_id else None
            )
        if data.beschreibung is not None:
            l.beschreibung = _sanitize_html(data.beschreibung)
        if data.modus is not None and data.modus != l.modus:
            if Veranstaltung.objects.filter(liga=l).exists():
                raise HttpError(
                    409, 'Modus kann nicht mehr geändert werden, da bereits Veranstaltungen existieren'
                )
            l.modus = data.modus
        l.save()
        if data.co_verantwortliche_ids is not None:
            bereits_zustaendig = (
                request.user.is_staff
                or request.user.id == l.verantwortlicher_id
                or l.co_verantwortliche.filter(id=request.user.id).exists()
            )
            if not bereits_zustaendig:
                raise HttpError(403, 'Forbidden')
            ziel_nutzer = list(User.objects.filter(id__in=data.co_verantwortliche_ids))
            if not request.user.is_staff:
                for u in ziel_nutzer:
                    if not u.has_perm('wettkampf.change_liga'):
                        raise HttpError(400, 'Nutzer ist kein Ligaleiter')
            l.co_verantwortliche.set(ziel_nutzer)
        return _liga_out(Liga.objects.select_related(
            'region', 'disziplin', 'uebergeordnete_liga', 'verantwortlicher'
        ).prefetch_related('co_verantwortliche').get(id=l.id))

    @route.delete('/{liga_id}', response={204: None})
    def delete_liga(self, request, liga_id: int):
        if not _can(request.user, 'wettkampf.delete_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(Liga, id=liga_id)
        if not darf_liga_schreiben(request.user, l.id, 'wettkampf.delete_liga'):
            raise HttpError(403, 'Forbidden')
        try:
            l.delete()
        except Exception:
            raise HttpError(409, 'Liga wird noch verwendet')
        return 204, None

    @route.patch('/{liga_id}/logo', response=LigaSchema)
    def upload_logo(self, request, liga_id: int, logo: UploadedFile = File(...)):
        if not _can(request.user, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(
            Liga.objects.select_related('region', 'disziplin', 'uebergeordnete_liga', 'verantwortlicher'),
            id=liga_id,
        )
        if not darf_liga_schreiben(request.user, l.id, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        allowed = {'image/jpeg', 'image/png', 'image/webp', 'image/svg+xml', 'image/gif'}
        if logo.content_type not in allowed:
            raise HttpError(400, 'Ungültiges Dateiformat. Erlaubt: JPG, PNG, WebP, SVG, GIF')
        if logo.size > 2 * 1024 * 1024:
            raise HttpError(400, 'Logo darf maximal 2 MB groß sein')
        if logo.content_type == 'image/svg+xml':
            logo = _svg_to_png(logo)
        else:
            logo = _verify_raster_image(logo)
        if l.logo:
            l.logo.delete(save=False)
        l.logo = logo
        l.save(update_fields=['logo'])
        return _liga_out(l)

    @route.delete('/{liga_id}/logo', response={204: None})
    def delete_logo(self, request, liga_id: int):
        if not _can(request.user, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(Liga, id=liga_id)
        if not darf_liga_schreiben(request.user, l.id, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        if l.logo:
            l.logo.delete(save=False)
            l.logo = None
            l.save(update_fields=['logo'])
        return 204, None

    @route.patch('/{liga_id}/dateien', response=LigaDateiSchema)
    def upload_datei(self, request, liga_id: int, name: str = Form(...), datei: UploadedFile = File(...)):
        if not _can(request.user, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(Liga, id=liga_id)
        if not darf_liga_schreiben(request.user, l.id, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        allowed = {'application/pdf', 'image/jpeg', 'image/png', 'image/webp', 'image/gif'}
        if datei.content_type not in allowed:
            raise HttpError(400, 'Ungültiges Dateiformat. Erlaubt: PDF, JPG, PNG, WebP, GIF')
        if datei.size > 10 * 1024 * 1024:
            raise HttpError(400, 'Datei darf maximal 10 MB groß sein')
        # Issue #25: content_type ist client-kontrolliert und darf nicht als alleiniger
        # Nachweis gelten — Magic-Bytes-Verify (PDF) bzw. Pillow-Decode + Endungs-
        # Normalisierung (Bilder) verhindern, dass eine als PDF/Bild getarnte Datei
        # (z.B. HTML mit gefälschtem content_type) unter ihrer Original-Endung landet.
        if datei.content_type == 'application/pdf':
            datei = _verify_pdf(datei)
        else:
            datei = _verify_generic_image(datei)
        d = LigaDatei.objects.create(liga=l, name=name, datei=datei)
        return _datei_out(d)

    @route.get('/{liga_id}/dateien/{datei_id}/download', auth=None)
    def download_datei(self, request, liga_id: int, datei_id: int):
        d = get_object_or_404(LigaDatei, id=datei_id, liga_id=liga_id)
        file_path = d.datei.path
        response = FileResponse(open(file_path, 'rb'), as_attachment=True, filename=d.datei.name.split('/')[-1])
        return response

    @route.delete('/{liga_id}/dateien/{datei_id}', response={204: None})
    def delete_datei(self, request, liga_id: int, datei_id: int):
        if not _can(request.user, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        d = get_object_or_404(LigaDatei.objects.select_related('liga'), id=datei_id, liga_id=liga_id)
        if not darf_liga_schreiben(request.user, liga_id, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        d.datei.delete(save=False)
        d.delete()
        return 204, None
