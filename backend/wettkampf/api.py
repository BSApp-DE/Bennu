import functools
import io
from collections import defaultdict

import cairosvg
import nh3
from django.core.files.uploadedfile import InMemoryUploadedFile

_ALLOWED_HTML_TAGS = {'p', 'br', 'strong', 'em', 'h2', 'h3', 'ul', 'ol', 'li'}
_SVG_MAX_DIMENSION = 1000


def _sanitize_html(raw: str) -> str:
    return nh3.clean(raw, tags=_ALLOWED_HTML_TAGS)


def _svg_to_png(upload: 'UploadedFile') -> 'InMemoryUploadedFile':
    """Render SVG to PNG (max 1000px, no external refs). Returns an InMemoryUploadedFile."""
    png_bytes = cairosvg.svg2png(
        file_obj=upload,
        unsafe=False,
        output_width=_SVG_MAX_DIMENSION,
        output_height=_SVG_MAX_DIMENSION,
    )
    buf = io.BytesIO(png_bytes)
    base_name = upload.name.rsplit('.', 1)[0] if '.' in upload.name else upload.name
    return InMemoryUploadedFile(buf, 'logo', f'{base_name}.png', 'image/png', len(png_bytes), None)


from django.contrib.auth import get_user_model
from django.db.models import Count
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja import File, Form
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from vereinsverwaltung.models import Region, Verein, Vereinsmitglied
from vereinsverwaltung.utils import is_ligaleiter, ligaleiter_region_ids, is_ausrichter, ausrichter_verein_ids
from .models import Disziplin, Liga, LigaDatei, Veranstaltung, Wettkampftag, WettkampftagToken, Mannschaft, Mannschaftsmitglied, Match, Passe
from . import print_views
from .schemas import (
    CreateLigaSchema, CreateVeranstaltungSchema, CreateWettkampftagSchema,
    DisziplinSchema, LigaSchema, LigaDateiSchema, UpdateLigaSchema,
    UpdateVeranstaltungSchema, UpdateWettkampftagSchema,
    VeranstaltungSchema, WettkampftagSchema,
    MannschaftSchema, CreateMannschaftSchema, AssignMannschaftSchema, UpdateMannschaftSchema,
    MannschaftsmitgliedSchema, CreateMannschaftsmitgliedSchema, UpdateMannschaftsmitgliedSchema,
    TabellenEintragSchema, StartaufstellungSchema,
    MatchSchema, BegegnungSchema, SchusszettelSaveSchema,
    WettkampftagTokenSchema,
    SpielplanTemplateIn, SpielplanTemplateOut, SpielplanTemplateRow,
    AdvanceBracketResponse,
)

User = get_user_model()


# ── helpers ──────────────────────────────────────────────────────────────────

def _datei_out(d: LigaDatei) -> dict:
    return {
        'id': d.id,
        'name': d.name,
        'url': d.datei.url,
        'uploaded_at': d.uploaded_at,
    }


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
        'beschreibung': l.beschreibung,
        'logo_url': l.logo.url if l.logo else None,
        'dateien': dateien,
        'modus': l.modus,
        'hat_veranstaltungen': Veranstaltung.objects.filter(liga=l).exists(),
    }


def _is_valid_custom_spielplan(v: Veranstaltung) -> bool:
    if v.custom_spielplan is None:
        return False
    default = _SPIELPLAENE.get(v.groesse, [])
    expected_pairs = {(r[0], r[1]) for r in default}
    stored_pairs = {(r[0], r[1]) for r in v.custom_spielplan}
    return expected_pairs == stored_pairs


def _veranstaltung_out(v: Veranstaltung) -> dict:
    return {
        'id': v.id,
        'name': v.name,
        'sportjahr': v.sportjahr,
        'liga_id': v.liga_id,
        'liga_name': v.liga.name,
        'liga_modus': v.liga.modus,
        'ligaleiter_id': v.ligaleiter_id,
        'ligaleiter_email': v.ligaleiter.email,
        'meldedeadline': v.meldedeadline,
        'groesse': v.groesse,
        'phase': v.phase,
        'has_custom_spielplan': _is_valid_custom_spielplan(v),
    }


def _wettkampftag_out(w: Wettkampftag) -> dict:
    total = getattr(w, '_total_matches', None)
    scored = getattr(w, '_scored_matches', None)
    if total is None:
        total = w.matches.count()
        scored = w.matches.filter(matchpunkte__isnull=False).count()
    return {
        'id': w.id,
        'veranstaltung_id': w.veranstaltung_id,
        'veranstaltung_name': w.veranstaltung.name,
        'veranstaltung_phase': w.veranstaltung.phase,
        'tag': w.tag,
        'datum': w.datum,
        'strasse': w.strasse,
        'plz': w.plz,
        'ortsname': w.ortsname,
        'ortsinfo': w.ortsinfo,
        'beginn': w.beginn,
        'ausrichter_id': w.ausrichter_id,
        'ausrichter_name': w.ausrichter.name if w.ausrichter else None,
        'total_matches': total,
        'scored_matches': scored,
        'liga_modus': w.veranstaltung.liga.modus,
    }


def _can(user, perm: str) -> bool:
    return user.is_staff or user.has_perm(perm)


# ── Disziplin ─────────────────────────────────────────────────────────────────

@api_controller('/disziplinen', auth=JWTAuth(), tags=['Disziplinen'])
class DisziplinController:

    @route.get('', response=list[DisziplinSchema])
    def list_disziplinen(self, request):
        return list(Disziplin.objects.all())


# ── Liga ──────────────────────────────────────────────────────────────────────

@api_controller('/ligen', auth=JWTAuth(), tags=['Ligen'])
class LigaController:

    @route.get('', response=list[LigaSchema])
    def list_ligen(self, request):
        if not _can(request.user, 'wettkampf.view_liga'):
            raise HttpError(403, 'Forbidden')
        qs = Liga.objects.select_related(
            'region', 'disziplin', 'uebergeordnete_liga', 'verantwortlicher'
        )
        if not request.user.is_staff and request.user.has_perm('wettkampf.change_liga'):
            qs = qs.filter(verantwortlicher=request.user)
        return [_liga_out(l) for l in qs]

    @route.get('/{liga_id}', response=LigaSchema)
    def get_liga(self, request, liga_id: int):
        if not _can(request.user, 'wettkampf.view_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(
            Liga.objects.select_related('region', 'disziplin', 'uebergeordnete_liga', 'verantwortlicher')
                .prefetch_related('dateien'),
            id=liga_id,
        )
        return _liga_out(l)

    @route.post('', response=LigaSchema)
    def create_liga(self, request, data: CreateLigaSchema):
        if not _can(request.user, 'wettkampf.add_liga'):
            raise HttpError(403, 'Forbidden')
        if is_ligaleiter(request.user) and data.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Region nicht erlaubt')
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
        ).get(id=l.id))

    @route.patch('/{liga_id}', response=LigaSchema)
    def update_liga(self, request, liga_id: int, data: UpdateLigaSchema):
        if not _can(request.user, 'wettkampf.change_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(Liga, id=liga_id)
        if data.name is not None:
            l.name = data.name
        if data.region_id is not None:
            if is_ligaleiter(request.user) and data.region_id not in ligaleiter_region_ids(request.user):
                raise HttpError(403, 'Region nicht erlaubt')
            l.region = get_object_or_404(Region, id=data.region_id)
        if data.disziplin_id is not None:
            l.disziplin = get_object_or_404(Disziplin, id=data.disziplin_id)
        if 'uebergeordnete_liga_id' in data.model_fields_set:
            l.uebergeordnete_liga = (
                get_object_or_404(Liga, id=data.uebergeordnete_liga_id)
                if data.uebergeordnete_liga_id else None
            )
        if 'verantwortlicher_id' in data.model_fields_set:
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
        return _liga_out(Liga.objects.select_related(
            'region', 'disziplin', 'uebergeordnete_liga', 'verantwortlicher'
        ).get(id=l.id))

    @route.delete('/{liga_id}', response={204: None})
    def delete_liga(self, request, liga_id: int):
        if not _can(request.user, 'wettkampf.delete_liga'):
            raise HttpError(403, 'Forbidden')
        l = get_object_or_404(Liga, id=liga_id)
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
        allowed = {'image/jpeg', 'image/png', 'image/webp', 'image/svg+xml', 'image/gif'}
        if logo.content_type not in allowed:
            raise HttpError(400, 'Ungültiges Dateiformat. Erlaubt: JPG, PNG, WebP, SVG, GIF')
        if logo.size > 2 * 1024 * 1024:
            raise HttpError(400, 'Logo darf maximal 2 MB groß sein')
        if logo.content_type == 'image/svg+xml':
            logo = _svg_to_png(logo)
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
        allowed = {'application/pdf', 'image/jpeg', 'image/png', 'image/webp', 'image/gif'}
        if datei.content_type not in allowed:
            raise HttpError(400, 'Ungültiges Dateiformat. Erlaubt: PDF, JPG, PNG, WebP, GIF')
        if datei.size > 10 * 1024 * 1024:
            raise HttpError(400, 'Datei darf maximal 10 MB groß sein')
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
        d = get_object_or_404(LigaDatei, id=datei_id, liga_id=liga_id)
        d.datei.delete(save=False)
        d.delete()
        return 204, None


# ── Veranstaltung ─────────────────────────────────────────────────────────────

@api_controller('/veranstaltungen', auth=JWTAuth(), tags=['Veranstaltungen'])
class VeranstaltungController:

    @route.get('', response=list[VeranstaltungSchema])
    def list_veranstaltungen(self, request, sportjahr: int | None = None):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        qs = Veranstaltung.objects.select_related('liga', 'ligaleiter')
        if sportjahr:
            qs = qs.filter(sportjahr=sportjahr)
        if is_ligaleiter(request.user):
            liga_ids = list(request.user.verwaltete_ligen.values_list('id', flat=True))
            qs = qs.filter(liga_id__in=liga_ids)
        return [_veranstaltung_out(v) for v in qs]

    @route.get('/sportjahre', response=list[int])
    def list_sportjahre(self, request):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        qs = Veranstaltung.objects
        if is_ligaleiter(request.user):
            liga_ids = list(request.user.verwaltete_ligen.values_list('id', flat=True))
            qs = qs.filter(liga_id__in=liga_ids)
        return sorted(qs.values_list('sportjahr', flat=True).distinct(), reverse=True)

    @route.get('/{veranstaltung_id}', response=VeranstaltungSchema)
    def get_veranstaltung(self, request, veranstaltung_id: int):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        v = get_object_or_404(
            Veranstaltung.objects.select_related('liga', 'ligaleiter'),
            id=veranstaltung_id,
        )
        return _veranstaltung_out(v)

    @route.post('', response=VeranstaltungSchema)
    def create_veranstaltung(self, request, data: CreateVeranstaltungSchema):
        if not _can(request.user, 'wettkampf.add_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        liga = get_object_or_404(Liga, id=data.liga_id)
        ligaleiter = get_object_or_404(User, id=data.ligaleiter_id)
        if Veranstaltung.objects.filter(liga=liga, sportjahr=data.sportjahr).exists():
            raise HttpError(409, 'Diese Liga hat bereits eine Veranstaltung in diesem Sportjahr')
        v = Veranstaltung.objects.create(
            name=data.name,
            sportjahr=data.sportjahr,
            liga=liga,
            ligaleiter=ligaleiter,
            meldedeadline=data.meldedeadline,
            groesse=data.groesse,
        )
        return _veranstaltung_out(
            Veranstaltung.objects.select_related('liga', 'ligaleiter').get(id=v.id)
        )

    @route.patch('/{veranstaltung_id}', response=VeranstaltungSchema)
    def update_veranstaltung(self, request, veranstaltung_id: int, data: UpdateVeranstaltungSchema):
        v = get_object_or_404(Veranstaltung.objects.select_related('liga', 'ligaleiter'), id=veranstaltung_id)
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_veranstaltung') and not is_own:
            raise HttpError(403, 'Forbidden')
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')

        if data.name is not None:
            v.name = data.name
        if data.sportjahr is not None:
            v.sportjahr = data.sportjahr
        if data.liga_id is not None:
            v.liga = get_object_or_404(Liga, id=data.liga_id)
        if data.ligaleiter_id is not None:
            v.ligaleiter = get_object_or_404(User, id=data.ligaleiter_id)
        if data.meldedeadline is not None:
            v.meldedeadline = data.meldedeadline
        if data.groesse is not None:
            v.groesse = data.groesse
        if data.phase is not None:
            v.phase = data.phase
        v.save()
        return _veranstaltung_out(
            Veranstaltung.objects.select_related('liga', 'ligaleiter').get(id=v.id)
        )

    @route.delete('/{veranstaltung_id}', response={204: None})
    def delete_veranstaltung(self, request, veranstaltung_id: int):
        if not _can(request.user, 'wettkampf.delete_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        v.delete()
        return 204, None

    @route.post('/{veranstaltung_id}/platzhalter', response=MannschaftSchema)
    def add_platzhalter(self, request, veranstaltung_id: int):
        import datetime
        from vereinsverwaltung.models import Verein, Vereinsmitglied

        v = get_object_or_404(
            Veranstaltung.objects.select_related('liga__region'), id=veranstaltung_id
        )
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not _can(request.user, 'wettkampf.change_veranstaltung') and not is_own:
            raise HttpError(403, 'Forbidden')
        if v.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Platzhalter nur in Phase Geplant hinzufügbar')

        current_count = Mannschaft.objects.filter(veranstaltung=v).count()
        if current_count >= v.groesse:
            raise HttpError(409, f'Veranstaltung ist bereits voll ({v.groesse} Mannschaften)')

        region = v.liga.region
        identifier = f'PLATZ-R{region.id}'
        platz_verein, _ = Verein.objects.get_or_create(
            identifier=identifier,
            defaults={'name': 'Platzhalter', 'region': region},
        )

        # Vorhandene Pool-Mannschaft wiederverwenden, statt neue anzulegen
        m = Mannschaft.objects.filter(
            verein=platz_verein, sportjahr=v.sportjahr, veranstaltung__isnull=True
        ).first()
        if m:
            m.veranstaltung = v
            m.save(update_fields=['veranstaltung'])
        else:
            m = Mannschaft.objects.create(
                verein=platz_verein,
                sportjahr=v.sportjahr,
                nummer=Mannschaft.objects.filter(verein=platz_verein, sportjahr=v.sportjahr).count() + 1,
                veranstaltung=v,
            )
        _renumber(platz_verein.id, v.sportjahr)

        # Platzhalter-Schützen anlegen (einmalig pro Verein, dann wiederverwenden)
        for i in range(1, 4):
            vm_nr = f'PLATZ-{platz_verein.id}-{i}'
            vm, _ = Vereinsmitglied.objects.get_or_create(
                mitgliedsnummer=vm_nr,
                defaults={
                    'vorname': 'Platzhalter',
                    'nachname': f'Schütze {i}',
                    'geburtsdatum': datetime.date(1900, 1, 1),
                    'nationalitaet': 'XX',
                    'verein': platz_verein,
                    'beitrittsdatum': datetime.date(1900, 1, 1),
                },
            )
            Mannschaftsmitglied.objects.get_or_create(
                mannschaft=m, vereinsmitglied=vm, defaults={'rueckennummer': i}
            )

        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga')
            .annotate(mitglieder_count=Count('mitglieder'))
            .get(id=m.id)
        )

    @route.get('/{veranstaltung_id}/spielplan-template', response=SpielplanTemplateOut)
    def get_spielplan_template(self, request, veranstaltung_id: int):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        if v.custom_spielplan is not None:
            default = _SPIELPLAENE.get(v.groesse, [])
            expected_pairs = {(r[0], r[1]) for r in default}
            stored_pairs = {(r[0], r[1]) for r in v.custom_spielplan}
            if expected_pairs == stored_pairs:
                rows = [SpielplanTemplateRow(nr=r[0], beg=r[1], home=r[2], away=r[3]) for r in v.custom_spielplan]
                return SpielplanTemplateOut(rows=rows, is_custom=True)
            # Gespeichertes Template passt nicht zur aktuellen Ligagröße → ignorieren
        template = _SPIELPLAENE.get(v.groesse, [])
        rows = [SpielplanTemplateRow(nr=r[0], beg=r[1], home=r[2], away=r[3]) for r in template]
        return SpielplanTemplateOut(rows=rows, is_custom=False)

    @route.patch('/{veranstaltung_id}/spielplan-template', response=SpielplanTemplateOut)
    def set_spielplan_template(self, request, veranstaltung_id: int, data: SpielplanTemplateIn):
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=veranstaltung_id)
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not _can(request.user, 'wettkampf.change_veranstaltung') and not is_own:
            raise HttpError(403, 'Forbidden')
        _validate_spielplan_template(data.rows, v.groesse)
        v.custom_spielplan = [[r.nr, r.beg, r.home, r.away] for r in data.rows]
        v.save(update_fields=['custom_spielplan'])
        return SpielplanTemplateOut(rows=data.rows, is_custom=True)

    @route.delete('/{veranstaltung_id}/spielplan-template', response={204: None})
    def reset_spielplan_template(self, request, veranstaltung_id: int):
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not _can(request.user, 'wettkampf.change_veranstaltung') and not is_own:
            raise HttpError(403, 'Forbidden')
        v.custom_spielplan = None
        v.save(update_fields=['custom_spielplan'])
        return 204, None


def _validate_spielplan_template(rows: list[SpielplanTemplateRow], groesse: int) -> None:
    from collections import defaultdict
    default = _SPIELPLAENE.get(groesse)
    if not default:
        raise HttpError(400, f'Kein Standard-Template für Ligagröße {groesse}')
    expected_pairs = {(r[0], r[1]) for r in default}
    given_pairs = {(r.nr, r.beg) for r in rows}
    if expected_pairs != given_pairs:
        raise HttpError(400, 'Runden/Begegnungs-Struktur stimmt nicht mit der Ligagröße überein')
    rounds: dict = defaultdict(list)
    for r in rows:
        # 0 = Freilos; non-zero positions must be in range and distinct within a match
        if r.home != 0 and r.home == r.away:
            raise HttpError(400, f'Runde {r.nr}, Begegnung {r.beg}: Heim und Gast müssen verschieden sein')
        if r.home != 0 and not (1 <= r.home <= groesse):
            raise HttpError(400, f'Positionen müssen zwischen 1 und {groesse} liegen (oder 0 für Freilos)')
        if r.away != 0 and not (1 <= r.away <= groesse):
            raise HttpError(400, f'Positionen müssen zwischen 1 und {groesse} liegen (oder 0 für Freilos)')
        rounds[r.nr].extend([p for p in (r.home, r.away) if p != 0])
    for nr, positions in rounds.items():
        if len(positions) != len(set(positions)):
            raise HttpError(400, f'Runde {nr}: Jede Tabellenposition darf nur einmal vorkommen')


# ── Wettkampftag ──────────────────────────────────────────────────────────────

@api_controller('/wettkampftage', auth=JWTAuth(), tags=['Wettkampftage'])
class WettkampftagController:

    @route.get('', response=list[WettkampftagSchema])
    def list_wettkampftage(self, request, veranstaltung_id: int | None = None):
        from django.db.models import Q
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        qs = Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter')
        if veranstaltung_id is not None:
            qs = qs.filter(veranstaltung_id=veranstaltung_id)
        elif is_ligaleiter(request.user):
            # Ligaleiter sehen Wettkampftage aller Veranstaltungen ihrer verwalteten Ligen
            liga_ids = list(request.user.verwaltete_ligen.values_list('id', flat=True))
            qs = qs.filter(veranstaltung__liga_id__in=liga_ids)
        elif is_ausrichter(request.user):
            # Ausrichter sehen nur Wettkampftage, für die ihr Verein als Ausrichter eingetragen ist
            qs = qs.filter(ausrichter_id__in=ausrichter_verein_ids(request.user))
        qs = qs.annotate(
            _total_matches=Count('matches', distinct=True),
            _scored_matches=Count('matches', filter=Q(matches__matchpunkte__isnull=False), distinct=True),
        )
        return [_wettkampftag_out(w) for w in qs.order_by('datum', 'id')]

    @route.get('/{wettkampftag_id}', response=WettkampftagSchema)
    def get_wettkampftag(self, request, wettkampftag_id: int):
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        w = get_object_or_404(
            Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter'),
            id=wettkampftag_id,
        )
        return _wettkampftag_out(w)

    @route.post('', response=WettkampftagSchema)
    def create_wettkampftag(self, request, data: CreateWettkampftagSchema):
        # veranstaltung_id kommt aus dem Body (nicht aus der URL), da POST /{id} und
        # PATCH /{id} sonst dasselbe URL-Pattern belegen → Django gibt 405 zurück.
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=data.veranstaltung_id)
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.add_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        if v.liga.modus == Liga.Modus.KOSYSTEM:
            existing_count = Wettkampftag.objects.filter(veranstaltung=v).count()
            if existing_count >= 1:
                raise HttpError(409, 'KO-Modus erlaubt nur 1 Wettkampftag pro Veranstaltung')
        if Wettkampftag.objects.filter(veranstaltung=v, tag=data.tag).exists():
            raise HttpError(409, f'Tag {data.tag} existiert bereits')
        ausrichter = get_object_or_404(Verein, id=data.ausrichter_id) if data.ausrichter_id else None
        w = Wettkampftag.objects.create(
            veranstaltung=v,
            tag=data.tag,
            datum=data.datum,
            strasse=data.strasse,
            plz=data.plz,
            ortsname=data.ortsname,
            ortsinfo=data.ortsinfo,
            beginn=data.beginn,
            ausrichter=ausrichter,
        )
        return _wettkampftag_out(
            Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter').get(id=w.id)
        )

    @route.patch('/{wettkampftag_id}', response=WettkampftagSchema)
    def update_wettkampftag(self, request, wettkampftag_id: int, data: UpdateWettkampftagSchema):
        w = get_object_or_404(
            Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter'),
            id=wettkampftag_id,
        )
        is_own = w.veranstaltung.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        if w.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')

        if data.tag is not None:
            w.tag = data.tag
        if data.datum is not None:
            w.datum = data.datum
        if data.strasse is not None:
            w.strasse = data.strasse
        if data.plz is not None:
            w.plz = data.plz
        if data.ortsname is not None:
            w.ortsname = data.ortsname
        if data.ortsinfo is not None:
            w.ortsinfo = data.ortsinfo
        if data.beginn is not None:
            w.beginn = data.beginn
        if 'ausrichter_id' in data.model_fields_set:
            w.ausrichter = get_object_or_404(Verein, id=data.ausrichter_id) if data.ausrichter_id else None
        w.save()
        return _wettkampftag_out(
            Wettkampftag.objects.select_related('veranstaltung__liga', 'ausrichter').get(id=w.id)
        )

    @route.delete('/{wettkampftag_id}', response={204: None})
    def delete_wettkampftag(self, request, wettkampftag_id: int):
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        is_own = w.veranstaltung.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.delete_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        if w.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        w.delete()
        return 204, None

    @route.post('/{wettkampftag_id}/token', response=WettkampftagTokenSchema, tags=['Wettkampftage'])
    def generate_token(self, request, wettkampftag_id: int):
        """Erstellt oder erneuert den Zugangscode für einen Wettkampftag."""
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        is_own = w.veranstaltung.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        WettkampftagToken.objects.filter(wettkampftag=w).delete()
        token = WettkampftagToken.create_for(w, request.user)
        token.save()
        return {'code': token.code, 'expires_at': token.expires_at, 'is_valid': token.is_valid, 'app_link': token.app_link}

    @route.get('/{wettkampftag_id}/token', response=WettkampftagTokenSchema, tags=['Wettkampftage'])
    def get_token(self, request, wettkampftag_id: int):
        """Gibt den aktuellen Zugangscode zurück."""
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        try:
            token = WettkampftagToken.objects.get(wettkampftag_id=wettkampftag_id)
        except WettkampftagToken.DoesNotExist:
            raise HttpError(404, 'Kein Token vorhanden')
        return {'code': token.code, 'expires_at': token.expires_at, 'is_valid': token.is_valid, 'app_link': token.app_link}

    @route.delete('/{wettkampftag_id}/token', response={204: None}, tags=['Wettkampftage'])
    def delete_token(self, request, wettkampftag_id: int):
        """Widerruft den Zugangscode."""
        w = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        is_own = w.veranstaltung.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        deleted, _ = WettkampftagToken.objects.filter(wettkampftag=w).delete()
        if not deleted:
            raise HttpError(404, 'Kein Token vorhanden')
        return 204, None

    @route.post('/{wettkampftag_id}/advance-bracket', response=AdvanceBracketResponse, tags=['Durchführung'])
    def advance_bracket(self, request, wettkampftag_id: int, dry_run: bool = False):
        wtag = get_object_or_404(
            Wettkampftag.objects.select_related('veranstaltung__liga'),
            id=wettkampftag_id,
        )
        v = wtag.veranstaltung
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_match') and not is_own:
            if not is_ausrichter(request.user) or wtag.ausrichter_id not in ausrichter_verein_ids(request.user):
                raise HttpError(403, 'Forbidden')
            from datetime import date as _date
            if not wtag.datum or abs((wtag.datum - _date.today()).days) > 1:
                raise HttpError(403, 'Bracket-Fortschaltung nur am Wettkampftag (±1 Tag) möglich')
        if not _is_ko_wettkampftag(wtag):
            raise HttpError(400, 'Bracket-Fortschaltung nur im KO-Modus verfügbar')
        if v.phase != Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Bracket-Fortschaltung nur in Phase Laufend möglich')

        all_matches = list(
            Match.objects.filter(wettkampftag=wtag)
            .select_related('mannschaft')
            .order_by('nr', 'begegnung', 'scheibennummer')
        )

        matches_by_round: dict[int, list[Match]] = defaultdict(list)
        for m in all_matches:
            matches_by_round[m.nr].append(m)

        highest_scored = 0
        for nr in sorted(matches_by_round.keys(), reverse=True):
            if all(m.matchpunkte is not None for m in matches_by_round[nr]):
                highest_scored = nr
                break

        if highest_scored == 0:
            raise HttpError(400, 'Keine vollständig gescorte Runde gefunden')

        advanced_rounds, updated_matches = _advance_bracket_round(
            wtag, highest_scored, dry_run=dry_run
        )

        return {
            'advanced_rounds': advanced_rounds,
            'updated_matches': updated_matches,
        }


# ── Mannschaft helpers ────────────────────────────────────────────────────────

def _get_liga_levels() -> dict[int, int]:
    """Berechnet Liga-Tiefe: 0 = Wurzel (höchste Liga), 1 = direkte Unterliga usw.

    Traversiert die uebergeordnete_liga-Kette für jede Liga in Python,
    um beliebig tiefe Hierarchien ohne rekursive SQL-CTEs zu unterstützen.
    Zyklenschutz via `seen`-Set.
    """
    parents = {l.id: l.uebergeordnete_liga_id for l in Liga.objects.only('id', 'uebergeordnete_liga_id')}
    levels: dict[int, int] = {}
    for liga_id in parents:
        level = 0
        current = liga_id
        seen: set[int] = set()
        while parents.get(current) is not None and current not in seen:
            seen.add(current)
            current = parents[current]  # type: ignore[assignment]
            level += 1
        levels[liga_id] = level
    return levels


def _region_subtree(root_id: int) -> set[int]:
    """BFS: gibt root_id + alle Unter-Regionen zurück."""
    from vereinsverwaltung.models import Region
    all_ids = {root_id}
    queue = [root_id]
    while queue:
        children = list(
            Region.objects.filter(region_uebergeordnet_id__in=queue).values_list('id', flat=True)
        )
        new = [c for c in children if c not in all_ids]
        all_ids.update(new)
        queue = new
    return all_ids


def _renumber(verein_id: int, sportjahr: int) -> None:
    """Nummeriert alle Mannschaften eines Vereins für ein Sportjahr neu.

    Regel: Die Mannschaft in der höchsten Liga bekommt Nummer 1,
    die nächste Nummer 2 usw. (aufsteigend nach Liga-Tiefe sortiert).
    Pool-Mannschaften (ohne Veranstaltung) werden sequenziell nach den
    zugeordneten Teams nummeriert und behalten so ihren relativen Rang.
    """
    levels = _get_liga_levels()
    assigned = list(
        Mannschaft.objects.filter(
            verein_id=verein_id, sportjahr=sportjahr, veranstaltung__isnull=False
        ).select_related('veranstaltung__liga')
    )
    # Tiefe 0 (höchste Liga) → Nummer 1, Tiefe 1 → Nummer 2, …
    assigned.sort(key=lambda m: levels.get(m.veranstaltung.liga_id, 999))
    for i, m in enumerate(assigned, 1):
        Mannschaft.objects.filter(id=m.id).update(nummer=i)

    # Pool-Teams erhalten fortlaufende Nummern nach den eingeschriebenen Teams
    pool = list(
        Mannschaft.objects.filter(
            verein_id=verein_id, sportjahr=sportjahr, veranstaltung__isnull=True
        ).order_by('id')
    )
    next_num = len(assigned) + 1
    for m in pool:
        Mannschaft.objects.filter(id=m.id).update(nummer=next_num)
        next_num += 1


def _mannschaft_out(m: Mannschaft) -> dict:
    return {
        'id': m.id,
        'verein_id': m.verein_id,
        'verein_name': m.verein.name,
        'sportjahr': m.sportjahr,
        'nummer': m.nummer,
        'veranstaltung_id': m.veranstaltung_id,
        'veranstaltung_name': m.veranstaltung.name if m.veranstaltung else None,
        'veranstaltung_phase': m.veranstaltung.phase if m.veranstaltung else None,
        'liga_id': m.veranstaltung.liga_id if m.veranstaltung else None,
        'liga_name': m.veranstaltung.liga.name if m.veranstaltung else None,
        'mitglieder_count': getattr(m, 'mitglieder_count', None) or m.mitglieder.count(),
        'startposition': m.startposition,
    }


def _mitglied_out(mm: Mannschaftsmitglied) -> dict:
    vm = mm.vereinsmitglied
    return {
        'id': mm.id,
        'mannschaft_id': mm.mannschaft_id,
        'vereinsmitglied_id': mm.vereinsmitglied_id,
        'vereinsmitglied_name': f'{vm.vorname} {vm.nachname}',
        'rueckennummer': mm.rueckennummer,
    }


# ── MannschaftController ──────────────────────────────────────────────────────

@api_controller('/mannschaften', auth=JWTAuth(), tags=['Mannschaften'])
class MannschaftController:

    @route.get('', response=list[MannschaftSchema])
    def list_mannschaften(
        self, request,
        verein_id: int | None = None,
        sportjahr: int | None = None,
        veranstaltung_id: int | None = None,
        pool: bool = False,
    ):
        if not _can(request.user, 'wettkampf.view_mannschaft'):
            raise HttpError(403, 'Forbidden')
        qs = Mannschaft.objects.select_related('verein', 'veranstaltung__liga').annotate(
            mitglieder_count=Count('mitglieder')
        )
        if verein_id:
            qs = qs.filter(verein_id=verein_id)
        if sportjahr:
            qs = qs.filter(sportjahr=sportjahr)
        if pool:
            # Im Pool-Modus veranstaltung_id NICHT als Zuordnungs-Filter verwenden —
            # sie dient nur dazu, den Regionsbaum der Liga zu bestimmen.
            qs = qs.filter(veranstaltung__isnull=True)
            if veranstaltung_id:
                v = get_object_or_404(Veranstaltung.objects.select_related('liga__region'), id=veranstaltung_id)
                region_ids = _region_subtree(v.liga.region_id)
                qs = qs.filter(verein__region_id__in=region_ids)
        elif veranstaltung_id:
            qs = qs.filter(veranstaltung_id=veranstaltung_id)
        return [_mannschaft_out(m) for m in qs]

    @route.get('/{mannschaft_id}', response=MannschaftSchema)
    def get_mannschaft(self, request, mannschaft_id: int):
        if not _can(request.user, 'wettkampf.view_mannschaft'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga').annotate(
                mitglieder_count=Count('mitglieder')
            ),
            id=mannschaft_id,
        )
        return _mannschaft_out(m)

    @route.patch('/{mannschaft_id}', response=MannschaftSchema)
    def update_mannschaft(self, request, mannschaft_id: int, data: UpdateMannschaftSchema):
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga'),
            id=mannschaft_id,
        )
        if is_ligaleiter(request.user) and m.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if m.veranstaltung and m.veranstaltung.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Setzliste nur in Phase Geplant änderbar')
        m.startposition = data.startposition
        m.save(update_fields=['startposition'])
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga')
            .annotate(mitglieder_count=Count('mitglieder'))
            .get(id=m.id)
        )

    @route.post('', response=MannschaftSchema)
    def create_mannschaft(self, request, data: CreateMannschaftSchema):
        if not _can(request.user, 'wettkampf.add_mannschaft'):
            raise HttpError(403, 'Forbidden')
        verein = get_object_or_404(Verein, id=data.verein_id)
        if is_ligaleiter(request.user) and verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        existing = Mannschaft.objects.filter(verein=verein, sportjahr=data.sportjahr).count()
        m = Mannschaft.objects.create(verein=verein, sportjahr=data.sportjahr, nummer=existing + 1)
        _renumber(verein.id, data.sportjahr)
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga').annotate(
                mitglieder_count=Count('mitglieder')
            ).get(id=m.id)
        )

    @route.get('/{mannschaft_id}/print/{dokument}')
    def print_mannschaft_dokument(self, request, mannschaft_id: int, dokument: str):
        if dokument not in ('lizenzen', 'rueckennummern'):
            raise HttpError(400, 'Gültige Dokumente: lizenzen, rueckennummern')
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        mann = get_object_or_404(Mannschaft, id=mannschaft_id)
        # Sportleiter darf nur eigene Vereine drucken
        from vereinsverwaltung.utils import is_sportleiter, sportleiter_verein_ids
        if is_sportleiter(request.user) and mann.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if dokument == 'rueckennummern':
            return print_views.build_rueckennummern_fuer_mannschaft(mann)
        return print_views.build_lizenzen_fuer_mannschaft(mann)

    @route.delete('/{mannschaft_id}', response={204: None})
    def delete_mannschaft(self, request, mannschaft_id: int):
        if not _can(request.user, 'wettkampf.delete_mannschaft'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(Mannschaft.objects.select_related('veranstaltung', 'verein'), id=mannschaft_id)
        if is_ligaleiter(request.user) and m.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if m.veranstaltung and m.veranstaltung.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Nur in Phase Geplant löschbar')
        verein_id, sportjahr = m.verein_id, m.sportjahr
        m.delete()
        _renumber(verein_id, sportjahr)
        return 204, None

    @route.post('/{mannschaft_id}/assign', response=MannschaftSchema)
    def assign_mannschaft(self, request, mannschaft_id: int, data: AssignMannschaftSchema):
        m = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga'),
            id=mannschaft_id,
        )
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=data.veranstaltung_id)
        is_ligaleiter = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_mannschaft') and not is_ligaleiter:
            raise HttpError(403, 'Forbidden')
        if v.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Nur in Phase Geplant anmeldbar')
        if m.sportjahr != v.sportjahr:
            raise HttpError(409, f'Sportjahr stimmt nicht überein ({m.sportjahr} ≠ {v.sportjahr})')
        if Mannschaft.objects.filter(veranstaltung=v).count() >= v.groesse:
            raise HttpError(409, f'Veranstaltung ist voll ({v.groesse} Teams)')
        # Zweite Mannschaft desselben Vereins ist erlaubt — Frontend zeigt Warnung
        m.veranstaltung = v
        m.save()
        _renumber(m.verein_id, m.sportjahr)
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga').annotate(
                mitglieder_count=Count('mitglieder')
            ).get(id=m.id)
        )

    @route.post('/{mannschaft_id}/unassign', response=MannschaftSchema)
    def unassign_mannschaft(self, request, mannschaft_id: int):
        m = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung'),
            id=mannschaft_id,
        )
        if m.veranstaltung:
            is_ligaleiter = m.veranstaltung.ligaleiter_id == request.user.id
            if not request.user.is_staff and not request.user.has_perm('wettkampf.change_mannschaft') and not is_ligaleiter:
                raise HttpError(403, 'Forbidden')
            if m.veranstaltung.phase != Veranstaltung.Phase.GEPLANT:
                raise HttpError(409, 'Nur in Phase Geplant abmeldbar')
        verein_id, sportjahr = m.verein_id, m.sportjahr
        m.veranstaltung = None
        m.save()
        _renumber(verein_id, sportjahr)
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga').annotate(
                mitglieder_count=Count('mitglieder')
            ).get(id=m.id)
        )

    @route.get('/{mannschaft_id}/mitglieder', response=list[MannschaftsmitgliedSchema])
    def list_mitglieder(self, request, mannschaft_id: int):
        if not _can(request.user, 'wettkampf.view_mannschaft'):
            raise HttpError(403, 'Forbidden')
        get_object_or_404(Mannschaft, id=mannschaft_id)
        qs = Mannschaftsmitglied.objects.select_related('vereinsmitglied').filter(
            mannschaft_id=mannschaft_id
        )
        return [_mitglied_out(mm) for mm in qs]

    @route.post('/{mannschaft_id}/mitglieder', response=MannschaftsmitgliedSchema)
    def add_mitglied(self, request, mannschaft_id: int, data: CreateMannschaftsmitgliedSchema):
        if not (_can(request.user, 'wettkampf.change_mannschaft') or _can(request.user, 'wettkampf.add_mannschaftsmitglied')):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(Mannschaft.objects.select_related('verein', 'veranstaltung'), id=mannschaft_id)
        # Nachmeldungen sind in Laufend erlaubt; nur Abgeschlossen sperrt
        if m.veranstaltung and m.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Nachmeldung nach Abschluss der Veranstaltung nicht möglich')
        if is_ausrichter(request.user) and not request.user.has_perm('wettkampf.change_wettkampftag') and m.veranstaltung:
            from datetime import date as _date, timedelta
            today = _date.today()
            aktiv = Wettkampftag.objects.filter(
                veranstaltung=m.veranstaltung,
                ausrichter_id__in=ausrichter_verein_ids(request.user),
                datum__gte=today - timedelta(days=1),
                datum__lte=today + timedelta(days=1),
            ).exists()
            if not aktiv:
                raise HttpError(403, 'Nachmeldungen nur am Wettkampftag (±1 Tag) möglich')
        vm = get_object_or_404(Vereinsmitglied, id=data.vereinsmitglied_id, verein=m.verein)
        if Mannschaftsmitglied.objects.filter(mannschaft=m, vereinsmitglied=vm).exists():
            raise HttpError(409, 'Mitglied bereits in der Mannschaft')
        mm = Mannschaftsmitglied.objects.create(
            mannschaft=m, vereinsmitglied=vm, rueckennummer=data.rueckennummer
        )
        return _mitglied_out(
            Mannschaftsmitglied.objects.select_related('vereinsmitglied').get(id=mm.id)
        )


# ── MannschaftsmitgliedController ────────────────────────────────────────────

@api_controller('/mannschaftsmitglieder', auth=JWTAuth(), tags=['Mannschaftsmitglieder'])
class MannschaftsmitgliedController:

    @route.patch('/{mm_id}', response=MannschaftsmitgliedSchema)
    def update_mitglied(self, request, mm_id: int, data: UpdateMannschaftsmitgliedSchema):
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        mm = get_object_or_404(
            Mannschaftsmitglied.objects.select_related('mannschaft__veranstaltung', 'vereinsmitglied'),
            id=mm_id,
        )
        # Rückennummern sind ab Phase Laufend (2) gesperrt
        if mm.mannschaft.veranstaltung and mm.mannschaft.veranstaltung.phase >= Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Mannschaftsaufstellung nur in Phase Geplant bearbeitbar')
        if 'rueckennummer' in data.model_fields_set:
            mm.rueckennummer = data.rueckennummer
        mm.save()
        return _mitglied_out(mm)

    @route.delete('/{mm_id}', response={204: None})
    def remove_mitglied(self, request, mm_id: int):
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        mm = get_object_or_404(
            Mannschaftsmitglied.objects.select_related('mannschaft__veranstaltung'),
            id=mm_id,
        )
        # Rückennummern sind ab Phase Laufend (2) gesperrt
        if mm.mannschaft.veranstaltung and mm.mannschaft.veranstaltung.phase >= Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Mannschaftsaufstellung nur in Phase Geplant bearbeitbar')
        mm.delete()
        return 204, None


# ── Spielplan-Templates ───────────────────────────────────────────────────────
# Tupel: (nr, begegnung, home_position, away_position)
# Position ist 1-basiert (1 = bestplatzierte Mannschaft)
# Scheibennummer = (begegnung-1)*2 + 1 (home) bzw. +2 (away)

_SPIELPLAN_8: list[tuple[int, int, int, int]] = [
    (1,1,5,4),(1,2,2,7),(1,3,1,8),(1,4,3,6),
    (2,1,3,5),(2,2,8,4),(2,3,7,1),(2,4,6,2),
    (3,1,4,7),(3,2,1,6),(3,3,2,5),(3,4,8,3),
    (4,1,8,2),(4,2,7,3),(4,3,6,4),(4,4,1,5),
    (5,1,7,6),(5,2,5,8),(5,3,3,2),(5,4,4,1),
    (6,1,1,3),(6,2,4,2),(6,3,8,6),(6,4,5,7),
    (7,1,2,1),(7,2,6,5),(7,3,4,3),(7,4,7,8),
]

# Jeder gegen jeden (1x), geordnet aufsteigend nach Spannungsdichte
# Runde 5 enthält (1,2) — das spannendste Match
_SPIELPLAN_6: list[tuple[int, int, int, int]] = [
    (1,1,1,6),(1,2,2,5),(1,3,3,4),
    (2,1,3,6),(2,2,4,2),(2,3,5,1),
    (3,1,2,6),(3,2,3,1),(3,3,4,5),
    (4,1,5,6),(4,2,1,4),(4,3,2,3),
    (5,1,4,6),(5,2,5,3),(5,3,1,2),
]

# Jeder gegen jeden (2x), geordnet aufsteigend nach Spannungsdichte
# Runde 6 enthält (2,1) — die spannendste Begegnung
_SPIELPLAN_4: list[tuple[int, int, int, int]] = [
    (1,1,1,4),(1,2,2,3),
    (2,1,1,3),(2,2,2,4),
    (3,1,1,2),(3,2,3,4),
    (4,1,4,1),(4,2,3,2),
    (5,1,3,1),(5,2,4,2),
    (6,1,2,1),(6,2,4,3),
]

_SPIELPLAENE: dict[int, list[tuple[int, int, int, int]]] = {
    4: _SPIELPLAN_4,
    6: _SPIELPLAN_6,
    8: _SPIELPLAN_8,
}


# ── KO-Spielplan-Templates ────────────────────────────────────────────────────
# Tupel: (nr, begegnung, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_beg_home, parent_beg_away)
# Position ist 1-basiert (1 = Setzlistenerste)
# parent_nr/parent_beg = 0 → keine Parents (Vorrunde)
# parent_nr/parent_beg != 0 → Eltern-Begegnung aus der specified Runde

_KO_SPIELPLAN_4: list[tuple[int, int, int, int, int, int, int, int, int]] = [
    # Runde 1: Halbfinale
    (1, 1, 1, 4, 3, 4, 0, 0, 0),
    (1, 2, 2, 3, 5, 6, 0, 0, 0),
    # Runde 2: Finale
    (2, 1, 0, 0, 3, 4, 1, 1, 2),
    # Runde 3: Spiel um Platz 3
    (3, 1, 0, 0, 3, 4, 1, 1, 2),
]

_KO_SPIELPLAN_8: list[tuple[int, int, int, int, int, int, int, int, int]] = [
    # Runde 1: Viertelfinale
    (1, 1, 1, 8, 1, 2, 0, 0, 0),
    (1, 2, 2, 7, 3, 4, 0, 0, 0),
    (1, 3, 3, 6, 5, 6, 0, 0, 0),
    (1, 4, 4, 5, 7, 8, 0, 0, 0),
    # Runde 2: Halbfinale
    (2, 1, 0, 0, 3, 4, 1, 1, 4),
    (2, 2, 0, 0, 5, 6, 1, 2, 3),
    # Runde 3: Finale
    (3, 1, 0, 0, 3, 4, 2, 1, 2),
    # Runde 4: Spiel um Platz 3
    (4, 1, 0, 0, 3, 4, 2, 1, 2),
]

_KO_SPIELPLAENE: dict[int, list[tuple[int, int, int, int, int, int, int, int, int]]] = {
    4: _KO_SPIELPLAN_4,
    8: _KO_SPIELPLAN_8,
}


# ── Durchführungs-Helpers ─────────────────────────────────────────────────────

def _passe_out(p: Passe) -> dict:
    vm = p.mannschaftsmitglied.vereinsmitglied
    return {
        'id': p.id,
        'match_id': p.match_id,
        'mannschaftsmitglied_id': p.mannschaftsmitglied_id,
        'vereinsmitglied_name': f'{vm.vorname} {vm.nachname}',
        'rueckennummer': p.mannschaftsmitglied.rueckennummer,
        'lfd_nr': p.lfd_nr,
        'ringzahl_pfeil1': p.ringzahl_pfeil1,
        'ringzahl_pfeil2': p.ringzahl_pfeil2,
    }


def _match_out(m: Match) -> dict:
    name = None
    if m.mannschaft_id:
        try:
            name = f'{m.mannschaft.verein.name} {m.mannschaft.nummer}'
        except Exception:
            pass
    passen = []
    if hasattr(m, '_prefetched_objects_cache') and 'passen' in m._prefetched_objects_cache:
        passen = [_passe_out(p) for p in m.passen.all()]
    return {
        'id': m.id,
        'wettkampftag_id': m.wettkampftag_id,
        'nr': m.nr,
        'begegnung': m.begegnung,
        'mannschaft_id': m.mannschaft_id,
        'mannschaft_name': name,
        'scheibennummer': m.scheibennummer,
        'satzpunkte': m.satzpunkte,
        'matchpunkte': m.matchpunkte,
        'strafpunkte_satz1': m.strafpunkte_satz1,
        'strafpunkte_satz2': m.strafpunkte_satz2,
        'strafpunkte_satz3': m.strafpunkte_satz3,
        'strafpunkte_satz4': m.strafpunkte_satz4,
        'strafpunkte_satz5': m.strafpunkte_satz5,
        'passen': passen,
        'bracket_parent_home_id': m.bracket_parent_home_id,
        'bracket_parent_away_id': m.bracket_parent_away_id,
        'vorteil_heim': m.vorteil_heim,
        'stechen_ausstehend': m.stechen_ausstehend,
    }


def _calc_satz_summe(match: Match, satz_nr: int, passen_by_match: dict) -> int | None:
    """Ringzahlsumme für einen Satz. None wenn Daten fehlen."""
    passen = [p for p in passen_by_match.get(match.id, []) if p.lfd_nr == satz_nr]
    if not passen:
        return None
    total = 0
    for p in passen:
        if p.ringzahl_pfeil1 is None or p.ringzahl_pfeil2 is None:
            return None
        total += p.ringzahl_pfeil1 + p.ringzahl_pfeil2
    straf = getattr(match, f'strafpunkte_satz{satz_nr}') or 0
    return max(0, total - straf)


def _calc_satzpunkte_only(match_home: Match, match_away: Match) -> tuple[int, int]:
    """Berechnet Satzpunkte beider Matches ohne zu speichern. Gibt (sp_home, sp_away)."""
    passen_by_match: dict = defaultdict(list)
    for p in Passe.objects.filter(
        match__in=[match_home, match_away]
    ).select_related('mannschaftsmitglied'):
        passen_by_match[p.match_id].append(p)

    sp_home, sp_away = 0, 0
    for satz in range(1, 6):
        s_home = _calc_satz_summe(match_home, satz, passen_by_match)
        s_away = _calc_satz_summe(match_away, satz, passen_by_match)
        if s_home is None or s_away is None:
            continue
        if s_home > s_away:
            sp_home += 2
        elif s_away > s_home:
            sp_away += 2
        elif s_home > 0 and s_away > 0:
            sp_home += 1
            sp_away += 1

    return sp_home, sp_away


def _calc_und_speichere_punkte(match_home: Match, match_away: Match) -> None:
    """Berechnet Satz- und Matchpunkte für beide Matches und speichert sie."""
    sp_home, sp_away = _calc_satzpunkte_only(match_home, match_away)

    match_home.satzpunkte = sp_home
    match_away.satzpunkte = sp_away

    if sp_home >= 6:
        match_home.matchpunkte = 2
        match_away.matchpunkte = 0
    elif sp_away >= 6:
        match_home.matchpunkte = 0
        match_away.matchpunkte = 2
    elif sp_home == 5 and sp_away == 5:
        vh = match_home.vorteil_heim
        if vh is not None:
            match_home.matchpunkte = 1 if vh else 0
            match_away.matchpunkte = 0 if vh else 1
        else:
            is_ko = _is_ko_match(match_home)
            if is_ko:
                match_home.matchpunkte = None
                match_away.matchpunkte = None
            else:
                match_home.matchpunkte = 1
                match_away.matchpunkte = 1
    else:
        match_home.matchpunkte = None
        match_away.matchpunkte = None

    match_home.save(update_fields=['satzpunkte', 'matchpunkte'])
    match_away.save(update_fields=['satzpunkte', 'matchpunkte'])


def _is_ko_match(match: Match) -> bool:
    return match.wettkampftag.veranstaltung.liga.modus == Liga.Modus.KOSYSTEM


def _is_ko_wettkampftag(wtag: Wettkampftag) -> bool:
    return wtag.veranstaltung.liga.modus == Liga.Modus.KOSYSTEM


def _get_encounter_winner_loser(parent_match: Match) -> tuple:
    pair = list(
        Match.objects.filter(
            wettkampftag_id=parent_match.wettkampftag_id,
            nr=parent_match.nr,
            begegnung=parent_match.begegnung,
        ).select_related('mannschaft').order_by('scheibennummer')
    )
    if len(pair) != 2:
        return None, None
    home, away = pair[0], pair[1]

    mp_home = home.matchpunkte or -1
    mp_away = away.matchpunkte or -1

    if mp_home > mp_away:
        return home.mannschaft, away.mannschaft
    elif mp_away > mp_home:
        return away.mannschaft, home.mannschaft
    elif home.vorteil_heim is True:
        return home.mannschaft, away.mannschaft
    elif home.vorteil_heim is False:
        return away.mannschaft, home.mannschaft
    else:
        return None, None


def _advance_bracket_round(
    wtag: Wettkampftag,
    highest_scored: int,
    dry_run: bool = False,
) -> tuple[int, list[int]]:
    all_matches = list(
        Match.objects.filter(wettkampftag=wtag)
        .select_related('mannschaft')
        .order_by('nr', 'begegnung', 'scheibennummer')
    )

    matches_by_round: dict[int, list[Match]] = defaultdict(list)
    for m in all_matches:
        matches_by_round[m.nr].append(m)

    rounds = sorted(matches_by_round.keys())
    if highest_scored not in matches_by_round or highest_scored + 1 not in matches_by_round:
        raise HttpError(400, 'Keine nächste Runde vorhanden')

    for m in matches_by_round[highest_scored]:
        if m.stechen_ausstehend:
            raise HttpError(
                400,
                f'Stechen ausstehend in Begegnung R{m.nr}/B{m.begegnung} (Match {m.id})',
            )

    parent_winners: dict[int, Mannschaft] = {}
    parent_losers: dict[int, Mannschaft] = {}
    for m in matches_by_round[highest_scored]:
        home_pm = m
        winner, loser = _get_encounter_winner_loser(home_pm)
        if winner is None or loser is None:
            raise HttpError(
                400,
                f'Stechen ausstehend in Begegnung R{m.nr}/B{m.begegnung}',
            )
        parent_winners[home_pm.id] = winner
        parent_losers[home_pm.id] = loser

    target_round = highest_scored + 1
    updated: list[int] = []

    for m in matches_by_round[target_round]:
        is_home = m.scheibennummer % 2 == 1
        parent_id = m.bracket_parent_home_id if is_home else m.bracket_parent_away_id
        if parent_id and parent_id in parent_winners:
            if not dry_run:
                m.mannschaft = parent_winners[parent_id]
                m.save(update_fields=['mannschaft'])
            updated.append(m.id)

    f3_round = target_round + 1
    if f3_round in matches_by_round and matches_by_round[f3_round]:
        for m in matches_by_round[f3_round]:
            is_home = m.scheibennummer % 2 == 1
            parent_id = m.bracket_parent_home_id if is_home else m.bracket_parent_away_id
            if parent_id and parent_id in parent_losers:
                if not dry_run:
                    m.mannschaft = parent_losers[parent_id]
                    m.save(update_fields=['mannschaft'])
                updated.append(m.id)

    return target_round, updated


def _get_tabelle(veranstaltung: Veranstaltung, before_tag: int | None = None) -> list[dict]:
    """Aktuelle Tabelle einer Veranstaltung berechnen."""
    mannschaften = list(
        Mannschaft.objects.filter(veranstaltung=veranstaltung).select_related('verein')
    )

    stats: dict[int, dict] = {
        m.id: {'mp': 0, 'mp_neg': 0, 'sp_pos': 0, 'sp_neg': 0, 'sp_net': 0, 'startposition': m.startposition}
        for m in mannschaften
    }
    head_to_head: dict[tuple, tuple] = {}

    match_qs = Match.objects.filter(
        wettkampftag__veranstaltung=veranstaltung,
        matchpunkte__isnull=False,
    ).select_related('wettkampftag', 'mannschaft')
    if before_tag is not None:
        match_qs = match_qs.filter(wettkampftag__tag__lt=before_tag)

    grouped: dict = defaultdict(list)
    for m in match_qs.order_by('wettkampftag_id', 'nr', 'begegnung'):
        grouped[(m.wettkampftag_id, m.nr, m.begegnung)].append(m)

    for pair in grouped.values():
        if len(pair) != 2:
            continue
        m1, m2 = pair[0], pair[1]
        mid1, mid2 = m1.mannschaft_id, m2.mannschaft_id
        sp1 = m1.satzpunkte or 0
        sp2 = m2.satzpunkte or 0
        if mid1 in stats:
            stats[mid1]['mp'] += m1.matchpunkte or 0
            stats[mid1]['mp_neg'] += m2.matchpunkte or 0
            stats[mid1]['sp_pos'] += sp1
            stats[mid1]['sp_neg'] += sp2
            stats[mid1]['sp_net'] += sp1 - sp2
        if mid2 in stats:
            stats[mid2]['mp'] += m2.matchpunkte or 0
            stats[mid2]['mp_neg'] += m1.matchpunkte or 0
            stats[mid2]['sp_pos'] += sp2
            stats[mid2]['sp_neg'] += sp1
            stats[mid2]['sp_net'] += sp2 - sp1
        # Direktvergleich-Daten sammeln
        if mid1 in stats and mid2 in stats:
            k12 = (mid1, mid2)
            k21 = (mid2, mid1)
            prev = head_to_head.get(k12, (0, 0))
            head_to_head[k12] = (prev[0] + (m1.matchpunkte or 0), prev[1] + (m2.matchpunkte or 0))
            head_to_head[k21] = (head_to_head[k12][1], head_to_head[k12][0])

    def _cmp(m1: Mannschaft, m2: Mannschaft) -> int:
        s1, s2 = stats[m1.id], stats[m2.id]
        if s1['mp'] != s2['mp']:
            return -1 if s1['mp'] > s2['mp'] else 1
        if s1['sp_net'] != s2['sp_net']:
            return -1 if s1['sp_net'] > s2['sp_net'] else 1
        h2h = head_to_head.get((m1.id, m2.id), (0, 0))
        if h2h[0] != h2h[1]:
            return -1 if h2h[0] > h2h[1] else 1
        sp1 = s1.get('startposition') or 999
        sp2 = s2.get('startposition') or 999
        return -1 if sp1 < sp2 else (1 if sp1 > sp2 else 0)

    mannschaften.sort(key=functools.cmp_to_key(_cmp))

    return [
        {
            'position': pos,
            'mannschaft_id': m.id,
            'mannschaft_name': f'{m.verein.name} {m.nummer}',
            'verein_id': m.verein_id,
            'verein_name': m.verein.name,
            'matchpunkte': stats[m.id]['mp'],
            'matchpunkte_neg': stats[m.id]['mp_neg'],
            'satzpunkte_netto': stats[m.id]['sp_net'],
            'satzpunkte_pos': stats[m.id]['sp_pos'],
            'satzpunkte_neg': stats[m.id]['sp_neg'],
            'startposition': m.startposition,
        }
        for pos, m in enumerate(mannschaften, 1)
    ]


def _get_ranked_mannschaften(veranstaltung: Veranstaltung, before_tag: int) -> list[Mannschaft]:
    """Mannschaften in Ranglistreihenfolge für Spielplan-Erzeugung."""
    tabelle = _get_tabelle(veranstaltung, before_tag=before_tag)
    id_to_pos = {e['mannschaft_id']: e['position'] for e in tabelle}
    mannschaften = list(Mannschaft.objects.filter(veranstaltung=veranstaltung).select_related('verein'))

    if not any(stats['matchpunkte'] > 0 for stats in (tabelle or [])):
        # Vor dem 1. Wettkampftag: nach startposition sortieren
        mannschaften.sort(key=lambda m: (m.startposition or 999, m.id))
    else:
        mannschaften.sort(key=lambda m: id_to_pos.get(m.id, 999))

    return mannschaften


# ── TabelleController ─────────────────────────────────────────────────────────

@api_controller('/veranstaltungen/{veranstaltung_id}/tabelle', auth=JWTAuth(), tags=['Durchführung'])
class TabelleController:

    @route.get('', response=list[TabellenEintragSchema])
    def get_tabelle(self, request, veranstaltung_id: int, before_tag: int | None = None):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        return _get_tabelle(v, before_tag=before_tag)

    @route.post('/startaufstellung', response=list[TabellenEintragSchema])
    def set_startaufstellung(self, request, veranstaltung_id: int, data: StartaufstellungSchema):
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_veranstaltung') and not is_own:
            raise HttpError(403, 'Forbidden')
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        mannschaften = list(Mannschaft.objects.filter(veranstaltung=v))
        id_set = {m.id for m in mannschaften}
        if set(data.mannschaft_ids) != id_set:
            raise HttpError(400, 'Mannschaft-IDs stimmen nicht mit der Veranstaltung überein')
        for pos, mid in enumerate(data.mannschaft_ids, 1):
            Mannschaft.objects.filter(id=mid).update(startposition=pos)
        return _get_tabelle(v)


# ── SpielplanController ───────────────────────────────────────────────────────

@api_controller('/wettkampftage/{wettkampftag_id}/spielplan', auth=JWTAuth(), tags=['Durchführung'])
class SpielplanController:

    @route.get('', response=list[BegegnungSchema])
    def get_spielplan(self, request, wettkampftag_id: int):
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        wtag = get_object_or_404(Wettkampftag, id=wettkampftag_id)
        return _matches_to_begegnungen(wtag)

    @route.post('', response=list[BegegnungSchema])
    def create_spielplan(self, request, wettkampftag_id: int):
        wtag = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung__liga'), id=wettkampftag_id)
        v = wtag.veranstaltung
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        if v.phase != Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Spielplan nur in Phase Laufend erstellbar')

        mannschaften = list(Mannschaft.objects.filter(veranstaltung=v).select_related('verein'))
        if len(mannschaften) != v.groesse:
            raise HttpError(
                409,
                f'Anzahl Mannschaften ({len(mannschaften)}) stimmt nicht mit Ligagröße ({v.groesse}) überein'
            )

        Match.objects.filter(wettkampftag=wtag).delete()

        if v.liga.modus == Liga.Modus.KOSYSTEM:
            return self._create_ko_spielplan(wtag, v, mannschaften)
        else:
            return self._create_satzsystem_spielplan(wtag, v, mannschaften)

    def _create_satzsystem_spielplan(self, wtag, v, mannschaften):
        ranked = _get_ranked_mannschaften(v, before_tag=wtag.tag)
        if v.custom_spielplan is not None:
            template = [tuple(r) for r in v.custom_spielplan]
        else:
            template = _SPIELPLAENE.get(v.groesse)
        if not template:
            raise HttpError(400, f'Kein Spielplan für Ligagröße {v.groesse}')

        for nr, begegnung, home_pos, away_pos in template:
            scheibe_home = (begegnung - 1) * 2 + 1
            scheibe_away = (begegnung - 1) * 2 + 2
            home_mannschaft = ranked[home_pos - 1] if home_pos != 0 else None
            away_mannschaft = ranked[away_pos - 1] if away_pos != 0 else None
            Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=home_mannschaft, scheibennummer=scheibe_home,
            )
            Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=begegnung,
                mannschaft=away_mannschaft, scheibennummer=scheibe_away,
            )

        return _matches_to_begegnungen(wtag)

    def _create_ko_spielplan(self, wtag, v, mannschaften):
        positions = sorted([m.startposition for m in mannschaften if m.startposition is not None])
        expected = list(range(1, v.groesse + 1))
        if positions != expected:
            raise HttpError(
                400,
                f'Setzliste unvollständig: erwartet Positionen 1..{v.groesse}, gefunden {positions}'
            )

        template = _KO_SPIELPLAENE.get(v.groesse)
        if not template:
            raise HttpError(400, f'Kein KO-Spielplan für {v.groesse} Mannschaften')

        ranked = sorted(mannschaften, key=lambda m: m.startposition or 999)

        matches_by_beg: dict[tuple[int, int], tuple] = {}

        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            home_mannschaft = ranked[home_pos - 1] if home_pos != 0 else None
            away_mannschaft = ranked[away_pos - 1] if away_pos != 0 else None

            home_match = Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=beg,
                mannschaft=home_mannschaft, scheibennummer=scheibe_home,
            )
            away_match = Match.objects.create(
                wettkampftag=wtag, nr=nr, begegnung=beg,
                mannschaft=away_mannschaft, scheibennummer=scheibe_away,
            )
            matches_by_beg[(nr, beg)] = (home_match, away_match)

        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            if parent_nr != 0 and parent_home != 0 and parent_away != 0:
                parent_home_tuple = matches_by_beg.get((parent_nr, parent_home))
                parent_away_tuple = matches_by_beg.get((parent_nr, parent_away))
                if parent_home_tuple and parent_away_tuple:
                    current_tuple = matches_by_beg[(nr, beg)]
                    parent_home_match = parent_home_tuple[0]
                    parent_away_match = parent_away_tuple[0]
                    current_tuple[0].bracket_parent_home = parent_home_match
                    current_tuple[0].bracket_parent_away = parent_away_match
                    current_tuple[0].save()
                    current_tuple[1].bracket_parent_home = parent_home_match
                    current_tuple[1].bracket_parent_away = parent_away_match
                    current_tuple[1].save()

        return _matches_to_begegnungen(wtag)

    @route.delete('', response={204: None})
    def delete_spielplan(self, request, wettkampftag_id: int):
        wtag = get_object_or_404(Wettkampftag.objects.select_related('veranstaltung'), id=wettkampftag_id)
        v = wtag.veranstaltung
        is_own = v.ligaleiter_id == request.user.id
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_wettkampftag') and not is_own:
            raise HttpError(403, 'Forbidden')
        Match.objects.filter(wettkampftag=wtag).delete()
        return 204, None


def _matches_to_begegnungen(wtag: Wettkampftag) -> list[dict]:
    matches = (
        Match.objects.filter(wettkampftag=wtag)
        .select_related('mannschaft__verein')
        .prefetch_related('passen__mannschaftsmitglied__vereinsmitglied')
        .order_by('nr', 'scheibennummer')
    )
    grouped: dict = defaultdict(list)
    for m in matches:
        grouped[(m.nr, m.begegnung)].append(m)

    result = []
    for (nr, beg), pair in sorted(grouped.items()):
        if len(pair) != 2:
            continue
        home = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
        away = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
        result.append({
            'nr': nr,
            'begegnung': beg,
            'match_home': _match_out_with_passen(home),
            'match_away': _match_out_with_passen(away),
        })
    return result


def _match_out_with_passen(m: Match) -> dict:
    name = None
    if m.mannschaft_id:
        try:
            name = f'{m.mannschaft.verein.name} {m.mannschaft.nummer}'
        except Exception:
            pass
    return {
        'id': m.id,
        'wettkampftag_id': m.wettkampftag_id,
        'nr': m.nr,
        'begegnung': m.begegnung,
        'mannschaft_id': m.mannschaft_id,
        'mannschaft_name': name,
        'scheibennummer': m.scheibennummer,
        'satzpunkte': m.satzpunkte,
        'matchpunkte': m.matchpunkte,
        'strafpunkte_satz1': m.strafpunkte_satz1,
        'strafpunkte_satz2': m.strafpunkte_satz2,
        'strafpunkte_satz3': m.strafpunkte_satz3,
        'strafpunkte_satz4': m.strafpunkte_satz4,
        'strafpunkte_satz5': m.strafpunkte_satz5,
        'passen': [_passe_out(p) for p in m.passen.all()],
        'bracket_parent_home_id': m.bracket_parent_home_id,
        'bracket_parent_away_id': m.bracket_parent_away_id,
        'vorteil_heim': m.vorteil_heim,
        'stechen_ausstehend': m.stechen_ausstehend,
    }


# ── SchusszettelController ────────────────────────────────────────────────────

@api_controller('/schusszettel', auth=JWTAuth(), tags=['Durchführung'])
class SchusszettelController:

    @route.get('/{match_id}', response=BegegnungSchema)
    def get_begegnung(self, request, match_id: int):
        if not _can(request.user, 'wettkampf.view_match'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(Match.objects.select_related('wettkampftag__veranstaltung'), id=match_id)
        pair = list(
            Match.objects.filter(
                wettkampftag=m.wettkampftag, nr=m.nr, begegnung=m.begegnung
            ).select_related('mannschaft__verein')
            .prefetch_related('passen__mannschaftsmitglied__vereinsmitglied')
        )
        if len(pair) != 2:
            raise HttpError(404, 'Begegnung nicht gefunden')
        home = next((x for x in pair if x.scheibennummer % 2 == 1), pair[0])
        away = next((x for x in pair if x.scheibennummer % 2 == 0), pair[1])
        return {
            'nr': m.nr,
            'begegnung': m.begegnung,
            'match_home': _match_out_with_passen(home),
            'match_away': _match_out_with_passen(away),
        }

    @route.post('', response=BegegnungSchema)
    def save_schusszettel(self, request, data: SchusszettelSaveSchema):
        if not _can(request.user, 'wettkampf.change_match'):
            raise HttpError(403, 'Forbidden')

        match_home = get_object_or_404(
            Match.objects.select_related('wettkampftag__veranstaltung__liga', 'mannschaft__verein'), id=data.match_home.id
        )
        match_away = get_object_or_404(
            Match.objects.select_related('wettkampftag__veranstaltung__liga', 'mannschaft__verein'), id=data.match_away.id
        )

        if match_home.wettkampftag_id != match_away.wettkampftag_id or match_home.begegnung != match_away.begegnung:
            raise HttpError(400, 'Matches gehören nicht zur gleichen Begegnung')

        if is_ausrichter(request.user) and not request.user.has_perm('wettkampf.change_wettkampftag'):
            from datetime import date as _date, timedelta
            wtag = match_home.wettkampftag
            if wtag.ausrichter_id not in ausrichter_verein_ids(request.user):
                raise HttpError(403, 'Forbidden')
            if not wtag.datum or abs((wtag.datum - _date.today()).days) > 1:
                raise HttpError(403, 'Schusszettel können nur am Wettkampftag (±1 Tag) gespeichert werden')

        for match, match_input in [(match_home, data.match_home), (match_away, data.match_away)]:
            for i in range(1, 6):
                setattr(match, f'strafpunkte_satz{i}', getattr(match_input, f'strafpunkte_satz{i}'))
            match.save(update_fields=[f'strafpunkte_satz{i}' for i in range(1, 6)])

            Passe.objects.filter(match=match).delete()

            for passe_input in match_input.passen:
                mm = get_object_or_404(
                    Mannschaftsmitglied.objects.select_related('vereinsmitglied'),
                    id=passe_input.mannschaftsmitglied_id,
                    mannschaft=match.mannschaft,
                )
                Passe.objects.create(
                    match=match,
                    mannschaftsmitglied=mm,
                    lfd_nr=passe_input.lfd_nr,
                    ringzahl_pfeil1=passe_input.ringzahl_pfeil1,
                    ringzahl_pfeil2=passe_input.ringzahl_pfeil2,
                )

        if _is_ko_match(match_home):
            sp_home, sp_away = _calc_satzpunkte_only(match_home, match_away)
            if sp_home == 5 and sp_away == 5:
                vh = data.match_home.vorteil_heim
                if vh is None:
                    raise HttpError(400, 'Vorteil bei 5:5-Satzgleichstand erforderlich (KO-Modus)')
                match_home.vorteil_heim = vh
                match_away.vorteil_heim = vh
                match_home.save(update_fields=['vorteil_heim'])
                match_away.save(update_fields=['vorteil_heim'])

        _calc_und_speichere_punkte(match_home, match_away)

        pair = list(
            Match.objects.filter(
                wettkampftag=match_home.wettkampftag,
                nr=match_home.nr,
                begegnung=match_home.begegnung,
            ).select_related('mannschaft__verein')
            .prefetch_related('passen__mannschaftsmitglied__vereinsmitglied')
        )
        home = next((x for x in pair if x.scheibennummer % 2 == 1), pair[0])
        away = next((x for x in pair if x.scheibennummer % 2 == 0), pair[1])
        return {
            'nr': match_home.nr,
            'begegnung': match_home.begegnung,
            'match_home': _match_out_with_passen(home),
            'match_away': _match_out_with_passen(away),
        }


# ── DruckdatenController ──────────────────────────────────────────────────────

_DOKUMENTE = ('rueckennummern', 'lizenzen', 'setzliste', 'bogenkontrollliste', 'meldezettel', 'schusszettel')


@api_controller('/wettkampftage/{wettkampftag_id}/print', auth=JWTAuth(), tags=['Druckdaten'])
class DruckdatenController:

    @route.get('/{dokument}')
    def print_dokument(self, request, wettkampftag_id: int, dokument: str):
        if dokument not in _DOKUMENTE:
            raise HttpError(400, f'Unbekanntes Dokument. Gültig: {", ".join(_DOKUMENTE)}')
        if not _can(request.user, 'wettkampf.view_wettkampftag'):
            raise HttpError(403, 'Forbidden')
        wtag = get_object_or_404(
            Wettkampftag.objects.select_related(
                'veranstaltung__liga', 'veranstaltung__ligaleiter', 'ausrichter'
            ).prefetch_related('veranstaltung__wettkampftage'),
            id=wettkampftag_id,
        )
        if dokument == 'rueckennummern':
            return print_views.build_rueckennummern(wtag)
        if dokument == 'lizenzen':
            return print_views.build_lizenzen(wtag)
        if dokument == 'setzliste':
            return print_views.build_setzliste(wtag)
        if dokument == 'bogenkontrollliste':
            return print_views.build_bogenkontrollliste(wtag)
        if dokument == 'meldezettel':
            return print_views.build_meldezettel(wtag)
        # schusszettel
        base_url = request.build_absolute_uri('/').rstrip('/')
        return print_views.build_schusszettel(wtag, base_url)
