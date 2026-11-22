from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from ninja import File
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from wettkampf.api import _svg_to_png
from wettkampf.api._helpers import _verify_raster_image
from user_management.historie import gruppen_schnappschuss, protokolliere
from user_management.models import BenutzerAenderung

from .models import ANONYM_NACHNAME, ANONYM_VORNAME, Region, Verein, VereinsEinladung, Vereinsmitglied
from .schemas import (
    CreateVereinSchema,
    CreateVereinsmitgliedSchema,
    DeleteMitgliedResultSchema,
    EinladungResultSchema,
    EinladungSchema,
    RegionCreateSchema,
    RegionSchema,
    RegionUpdateSchema,
    UpdateVereinSchema,
    UpdateVereinsmitgliedSchema,
    VereinBenutzerSchema,
    VereinsEinladungSchema,
    VereinSchema,
    VereinsmigliedSchema,
)
from .utils import compute_volles_kuerzel_map, is_ausrichter, ausrichter_wettkampftag_kwargs, is_ligaleiter, is_sportleiter, ligaleiter_region_ids, \
    mitglieder_scope_q, sportleiter_verein_ids

User = get_user_model()


_compute_volles_kuerzel_map = compute_volles_kuerzel_map


def _region_descendant_ids(region: Region) -> set:
    """Alle Nachfahren-IDs einer Region (iterativ über subregionen), für Zyklus-Checks."""
    ids: set = set()
    stack = list(region.subregionen.all())
    while stack:
        r = stack.pop()
        if r.id in ids:
            continue
        ids.add(r.id)
        stack.extend(r.subregionen.all())
    return ids


def _region_to_dict(r: Region, volles_kuerzel: str | None = None) -> dict:
    return {
        'id': r.id,
        'region_name': r.region_name,
        'region_abbreviation': r.region_kuerzel,
        'region_full_abbreviation': volles_kuerzel if volles_kuerzel is not None else r.get_volles_kuerzel(),
        'region_type': r.region_typ,
        'region_parent_id': r.region_uebergeordnet_id,
        'logo_url': r.logo.url if r.logo else None,
    }


def _verein_to_dict(v: Verein) -> dict:
    return {
        'id': v.id,
        'name': v.name,
        'identifier': v.identifier,
        'region_id': v.region_id,
        'region_name': v.region.region_name,
        'region_full_abbreviation': v.region.get_volles_kuerzel(),
        'website': v.website,
        'description': v.description,
        'email': v.email,
        'founded': v.gegruendet,
        'logo_url': v.logo.url if v.logo else None,
    }


def _check_einladung_permission(user, verein: 'Verein') -> None:
    """Staff und Ligaleiter (Region) und Sportleiter (eigener Verein) dürfen einladen."""
    if user.is_staff:
        return
    if is_ligaleiter(user):
        if verein.region_id not in ligaleiter_region_ids(user):
            raise HttpError(403, 'Forbidden')
        return
    # Sportleiter darf nur für Vereine einladen, denen er selbst zugeordnet ist
    if user.has_perm('vereinsverwaltung.change_verein') and verein.mitarbeiter.filter(pk=user.pk).exists():
        return
    raise HttpError(403, 'Forbidden')


def _check_logo_permission(request, verein_id: int) -> None:
    if request.user.is_staff:
        return
    if not request.user.has_perm('vereinsverwaltung.change_verein'):
        raise HttpError(403, 'Forbidden')
    if is_ligaleiter(request.user):
        try:
            verein = Verein.objects.get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        if verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        return
    # Sportleiter: muss dem Verein als Mitarbeiter zugeordnet sein
    if not request.user.zugeordnete_vereine.filter(pk=verein_id).exists():
        raise HttpError(403, 'Forbidden')


@api_controller('/regionen', tags=['Regionen'])
class RegionController:

    @route.get('', response=list[RegionSchema], auth=RollenJWTAuth())
    def list_regionen(self, request, leaf_only: bool = False):
        # Alle Regionen für korrekte Kürzel-Hierarchie-Berechnung laden
        all_regions = list(Region.objects.all())
        kuerzel_map = _compute_volles_kuerzel_map(all_regions)

        qs = Region.objects.all()
        if is_ligaleiter(request.user):
            region_ids = ligaleiter_region_ids(request.user)
            qs = qs.filter(id__in=region_ids)
        elif is_sportleiter(request.user):
            verein_ids = sportleiter_verein_ids(request.user)
            region_ids = set(Verein.objects.filter(id__in=verein_ids).values_list('region_id', flat=True))
            qs = qs.filter(id__in=region_ids)
        if leaf_only:
            # Vereine sind immer den untersten Regionen zugeordnet — Regionen mit
            # Subregionen ausschließen (kein zusätzlicher Query, all_regions ist bereits geladen)
            parent_ids = {r.region_uebergeordnet_id for r in all_regions if r.region_uebergeordnet_id}
            qs = qs.exclude(id__in=parent_ids)
        return [_region_to_dict(r, kuerzel_map.get(r.id)) for r in qs]

    @route.post('', response=RegionSchema, auth=RollenJWTAuth())
    def create_region(self, request, data: RegionCreateSchema):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.add_region')):
            raise HttpError(403, 'Forbidden')
        parent = None
        if data.region_parent_id is not None:
            try:
                parent = Region.objects.get(pk=data.region_parent_id)
            except Region.DoesNotExist:
                raise HttpError(404, 'Region not found')
        region = Region.objects.create(
            region_name=data.region_name,
            region_kuerzel=data.region_abbreviation,
            region_typ=data.region_type,
            region_uebergeordnet=parent,
        )
        return _region_to_dict(region)

    @route.patch('/{region_id}', response=RegionSchema, auth=RollenJWTAuth())
    def update_region(self, request, region_id: int, data: RegionUpdateSchema):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.change_region')):
            raise HttpError(403, 'Forbidden')
        try:
            region = Region.objects.get(pk=region_id)
        except Region.DoesNotExist:
            raise HttpError(404, 'Region not found')

        payload = data.model_dump(exclude_unset=True)

        if 'region_parent_id' in payload:
            new_parent_id = payload.pop('region_parent_id')
            if new_parent_id is None:
                region.region_uebergeordnet = None
            else:
                if new_parent_id == region_id:
                    raise HttpError(400, 'Eine Region kann nicht ihre eigene übergeordnete Region sein')
                try:
                    parent = Region.objects.get(pk=new_parent_id)
                except Region.DoesNotExist:
                    raise HttpError(404, 'Region not found')
                if new_parent_id in _region_descendant_ids(region):
                    raise HttpError(400, 'Die übergeordnete Region darf keine eigene Unterregion sein')
                region.region_uebergeordnet = parent

        field_map = {'region_abbreviation': 'region_kuerzel', 'region_type': 'region_typ'}
        for field, value in payload.items():
            setattr(region, field_map.get(field, field), value)
        region.save()
        return _region_to_dict(region)

    @route.delete('/{region_id}', response={204: None}, auth=RollenJWTAuth())
    def delete_region(self, request, region_id: int):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.delete_region')):
            raise HttpError(403, 'Forbidden')
        try:
            region = Region.objects.get(pk=region_id)
        except Region.DoesNotExist:
            raise HttpError(404, 'Region not found')

        from wettkampf.models import Liga
        if Liga.objects.filter(region_id=region_id).exists():
            raise HttpError(409, 'Region kann nicht gelöscht werden: es sind noch Ligen zugeordnet.')
        if Verein.objects.filter(region_id=region_id).exists():
            raise HttpError(409, 'Region kann nicht gelöscht werden: es sind noch Vereine zugeordnet.')
        if Region.objects.filter(region_uebergeordnet_id=region_id).exists():
            raise HttpError(409, 'Region kann nicht gelöscht werden: es existieren noch Unterregionen.')

        if region.logo:
            region.logo.delete(save=False)
        region.delete()
        return 204, None

    @route.patch('/{region_id}/logo', response=RegionSchema, auth=RollenJWTAuth())
    def upload_region_logo(self, request, region_id: int, logo: UploadedFile = File(...)):
        region = Region.objects.get(pk=region_id)
        if not request.user.is_staff:
            allowed_ids = ligaleiter_region_ids(request.user) if is_ligaleiter(request.user) else set()
            if region_id not in allowed_ids:
                raise HttpError(403, 'Forbidden')
        allowed = {'image/jpeg', 'image/png', 'image/webp', 'image/svg+xml', 'image/gif'}
        if logo.content_type not in allowed:
            raise HttpError(400, 'Ungültiges Dateiformat')
        if logo.size > 2 * 1024 * 1024:
            raise HttpError(400, 'Logo darf maximal 2 MB groß sein')
        if logo.content_type == 'image/svg+xml':
            logo = _svg_to_png(logo)
        else:
            logo = _verify_raster_image(logo)
        if region.logo:
            region.logo.delete(save=False)
        region.logo = logo
        region.save(update_fields=['logo'])
        return _region_to_dict(region)

    @route.delete('/{region_id}/logo', response={204: None}, auth=RollenJWTAuth())
    def delete_region_logo(self, request, region_id: int):
        region = Region.objects.get(pk=region_id)
        if not request.user.is_staff:
            allowed_ids = ligaleiter_region_ids(request.user) if is_ligaleiter(request.user) else set()
            if region_id not in allowed_ids:
                raise HttpError(403, 'Forbidden')
        if region.logo:
            region.logo.delete(save=False)
            region.logo = None
            region.save(update_fields=['logo'])
        return 204, None


@api_controller('/vereine', tags=['Vereine'])
class VereinController:

    @route.get('', response=list[VereinSchema], auth=RollenJWTAuth())
    def list_vereine(self, request):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.view_verein')):
            raise HttpError(403, 'Forbidden')
        qs = Verein.objects.select_related('region').all()
        if is_ligaleiter(request.user):
            region_ids = ligaleiter_region_ids(request.user)
            qs = qs.filter(region_id__in=region_ids)
        elif is_sportleiter(request.user):
            qs = qs.filter(id__in=sportleiter_verein_ids(request.user))
        return [_verein_to_dict(v) for v in qs]

    @route.post('', response=VereinSchema, auth=RollenJWTAuth())
    def create_verein(self, request, data: CreateVereinSchema):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.add_verein')):
            raise HttpError(403, 'Forbidden')
        try:
            region = Region.objects.get(pk=data.region_id)
        except Region.DoesNotExist:
            raise HttpError(404, 'Region not found')
        if is_ligaleiter(request.user) and region.id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if Verein.objects.filter(identifier=data.identifier).exists():
            raise HttpError(409, 'Identifier already taken')
        verein = Verein.objects.create(
            name=data.name,
            identifier=data.identifier,
            region=region,
            website=data.website,
            description=data.description,
            email=data.email,
            gegruendet=data.founded,
        )
        verein.region = region
        return _verein_to_dict(verein)

    @route.get('/{verein_id}', response=VereinSchema, auth=RollenJWTAuth())
    def get_verein(self, request, verein_id: int):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.view_verein')):
            raise HttpError(403, 'Forbidden')
        try:
            v = Verein.objects.select_related('region').get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        if is_ligaleiter(request.user):
            if v.region_id not in ligaleiter_region_ids(request.user):
                raise HttpError(403, 'Forbidden')
        elif is_sportleiter(request.user):
            if verein_id not in sportleiter_verein_ids(request.user):
                raise HttpError(403, 'Forbidden')
        return _verein_to_dict(v)

    @route.patch('/{verein_id}', response=VereinSchema, auth=RollenJWTAuth())
    def update_verein(self, request, verein_id: int, data: UpdateVereinSchema):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.change_verein')):
            raise HttpError(403, 'Forbidden')
        try:
            verein = Verein.objects.select_related('region').get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        if is_ligaleiter(request.user) and verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if data.name is not None:
            verein.name = data.name
        old_identifier = verein.identifier
        if data.identifier is not None:
            if Verein.objects.filter(identifier=data.identifier).exclude(pk=verein_id).exists():
                raise HttpError(409, 'Identifier already taken')
            verein.identifier = data.identifier
        if data.region_id is not None:
            try:
                verein.region = Region.objects.get(pk=data.region_id)
            except Region.DoesNotExist:
                raise HttpError(404, 'Region not found')
        if data.website is not None:
            verein.website = data.website
        if data.description is not None:
            verein.description = data.description
        if data.email is not None:
            verein.email = data.email
        if 'founded' in data.model_fields_set:
            verein.gegruendet = data.founded
        verein.save()
        # Kaskadierung: Mitgliedsnummern anpassen wenn Vereinsidentifier geändert wurde
        if verein.identifier != old_identifier:
            mitglieder = list(verein.mitglieder.all())
            updated = []
            for m in mitglieder:
                if m.mitgliedsnummer.startswith(old_identifier):
                    m.mitgliedsnummer = verein.identifier + m.mitgliedsnummer[len(old_identifier):]
                    updated.append(m)
            if updated:
                Vereinsmitglied.objects.bulk_update(updated, ['mitgliedsnummer'])
        return _verein_to_dict(verein)

    @route.delete('/{verein_id}', response={204: None}, auth=RollenJWTAuth())
    def delete_verein(self, request, verein_id: int):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.delete_verein')):
            raise HttpError(403, 'Forbidden')
        try:
            verein = Verein.objects.get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        verein.delete()
        return 204, None

    @route.patch('/{verein_id}/logo', response=VereinSchema, auth=RollenJWTAuth())
    def upload_logo(self, request, verein_id: int, logo: UploadedFile = File(...)):
        verein = Verein.objects.select_related('region').get(pk=verein_id)
        _check_logo_permission(request, verein_id)
        allowed = {'image/jpeg', 'image/png', 'image/webp', 'image/svg+xml', 'image/gif'}
        if logo.content_type not in allowed:
            raise HttpError(400, 'Ungültiges Dateiformat. Erlaubt: JPG, PNG, WebP, SVG, GIF')
        if logo.size > 2 * 1024 * 1024:
            raise HttpError(400, 'Logo darf maximal 2 MB groß sein')
        if logo.content_type == 'image/svg+xml':
            logo = _svg_to_png(logo)
        else:
            logo = _verify_raster_image(logo)
        if verein.logo:
            verein.logo.delete(save=False)
        verein.logo = logo
        verein.save(update_fields=['logo'])
        return _verein_to_dict(verein)

    @route.delete('/{verein_id}/logo', response={204: None}, auth=RollenJWTAuth())
    def delete_logo(self, request, verein_id: int):
        verein = Verein.objects.select_related('region').get(pk=verein_id)
        _check_logo_permission(request, verein_id)
        if verein.logo:
            verein.logo.delete(save=False)
            verein.logo = None
            verein.save(update_fields=['logo'])
        return 204, None

    def _check_benutzer_permission(self, request, verein: 'Verein') -> None:
        if request.user.is_staff:
            return
        if is_ligaleiter(request.user):
            if verein.region_id not in ligaleiter_region_ids(request.user):
                raise HttpError(403, 'Forbidden')
            return
        if is_sportleiter(request.user):
            if verein.id not in sportleiter_verein_ids(request.user):
                raise HttpError(403, 'Forbidden')
            return
        raise HttpError(403, 'Forbidden')

    @route.get('/{verein_id}/benutzer', response=list[VereinBenutzerSchema], auth=RollenJWTAuth())
    def list_verein_benutzer(self, request, verein_id: int):
        try:
            verein = Verein.objects.get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        self._check_benutzer_permission(request, verein)
        return [
            {'id': u.id, 'username': u.username, 'email': u.email,
             'groups': list(u.groups.values_list('name', flat=True))}
            for u in verein.mitarbeiter.prefetch_related('groups').all()
        ]

    @route.post('/{verein_id}/benutzer/{user_id}', response={204: None}, auth=RollenJWTAuth())
    def add_verein_benutzer(self, request, verein_id: int, user_id: int):
        try:
            verein = Verein.objects.get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        self._check_benutzer_permission(request, verein)
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            raise HttpError(404, 'User not found')
        with transaction.atomic():
            if not verein.mitarbeiter.filter(pk=user.pk).exists():
                verein.mitarbeiter.add(user)
                protokolliere(user, request.user, BenutzerAenderung.Aktion.VEREIN_ZUGEORDNET,
                              verein=verein, rolle=gruppen_schnappschuss(user))
        return 204, None

    @route.delete('/{verein_id}/benutzer/{user_id}', response={204: None}, auth=RollenJWTAuth())
    def remove_verein_benutzer(self, request, verein_id: int, user_id: int):
        try:
            verein = Verein.objects.get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        self._check_benutzer_permission(request, verein)
        with transaction.atomic():
            user = verein.mitarbeiter.filter(pk=user_id).first()
            if user is not None:
                verein.mitarbeiter.remove(user)
                protokolliere(user, request.user, BenutzerAenderung.Aktion.VEREIN_ENTFERNT,
                              verein=verein, rolle=gruppen_schnappschuss(user))
        return 204, None

    @route.post('/{verein_id}/einladen', response=EinladungResultSchema, auth=RollenJWTAuth())
    def einladen(self, request, verein_id: int, data: EinladungSchema):
        from django.contrib.auth.models import Group

        from backend.mail_utils import send_branded_mail_rate_limited

        try:
            verein = Verein.objects.get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')

        _check_einladung_permission(request.user, verein)

        if data.role not in ('Sportleiter', 'Ausrichter'):
            raise HttpError(400, 'Rolle muss Sportleiter oder Ausrichter sein')

        email = data.email.strip().lower()

        existing_user = User.objects.filter(email__iexact=email).first()
        if existing_user:
            with transaction.atomic():
                war_zugeordnet = verein.mitarbeiter.filter(pk=existing_user.pk).exists()
                verein.mitarbeiter.add(existing_user)
                try:
                    gruppe = Group.objects.get(name=data.role)
                except Group.DoesNotExist:
                    gruppe = None
                hatte_rolle = gruppe is None or existing_user.groups.filter(pk=gruppe.pk).exists()
                if gruppe is not None:
                    existing_user.groups.add(gruppe)
                if not hatte_rolle:
                    protokolliere(existing_user, request.user,
                                  BenutzerAenderung.Aktion.ROLLE_HINZUGEFUEGT, rolle=gruppe.name)
                if not war_zugeordnet:
                    protokolliere(existing_user, request.user,
                                  BenutzerAenderung.Aktion.VEREIN_ZUGEORDNET, verein=verein,
                                  rolle=gruppen_schnappschuss(existing_user))
            return {
                'status': 'zugeordnet',
                'message': f'{existing_user.username} wurde dem Verein zugeordnet und erhält die Rolle {data.role}.',
            }

        # Alte Einladung löschen statt update_or_create: token (default=uuid4) und
        # erstellt_am (auto_now_add) werden nur bei create() neu gesetzt — mit
        # update_or_create würde bei erneuter Einladung derselbe (ggf. bereits
        # abgelaufene) Token samt altem erstellt_am erneut verschickt.
        VereinsEinladung.objects.filter(verein=verein, email=email).delete()
        einladung = VereinsEinladung.objects.create(
            verein=verein,
            email=email,
            rolle=data.role,
            eingeladen_von=request.user,
        )

        send_branded_mail_rate_limited(
            subject=f'Einladung zu {verein.name}',
            template_name='emails/einladung.html',
            context={
                'club_name': verein.name,
                'role': data.role,
                'token': einladung.token,
                'ablauf_tage': VereinsEinladung.ABLAUF_TAGE,
            },
            recipient_list=[email],
        )
        return {
            'status': 'eingeladen',
            'message': f'Eine Einladungs-E-Mail wurde an {email} gesendet.',
        }

    @route.get('/{verein_id}/einladungen', response=list[VereinsEinladungSchema], auth=RollenJWTAuth())
    def list_verein_einladungen(self, request, verein_id: int):
        try:
            verein = Verein.objects.get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        _check_einladung_permission(request.user, verein)
        return [
            {'id': e.id, 'email': e.email, 'role': e.rolle, 'created_at': e.erstellt_am}
            for e in verein.einladungen.order_by('-erstellt_am')
        ]

    @route.delete('/{verein_id}/einladungen/{einladung_id}', response={204: None}, auth=RollenJWTAuth())
    def widerrufe_einladung(self, request, verein_id: int, einladung_id: int):
        try:
            verein = Verein.objects.get(pk=verein_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        _check_einladung_permission(request.user, verein)
        try:
            einladung = VereinsEinladung.objects.get(pk=einladung_id, verein=verein)
        except VereinsEinladung.DoesNotExist:
            raise HttpError(404, 'Einladung not found')
        einladung.delete()
        return 204, None


def _mitglied_to_dict(m: Vereinsmitglied) -> dict:
    return {
        'id': m.id,
        'first_name': m.vorname,
        'last_name': m.nachname,
        'birth_year': m.geburtsjahr,
        'nationality': m.nationalitaet,
        'member_number': m.mitgliedsnummer,
        'club_id': m.verein_id,
        'club_name': m.verein.name,
        'joined_on': m.beitrittsdatum,
        'bio': m.bio,
        'photo_url': m.foto.url if m.foto else None,
        'user_id': m.user_id,
        'gdpr_deleted_at': m.dsgvo_geloescht_am,
        'fully_anonymized_at': m.vollstaendig_anonymisiert_am,
    }


def _pruefe_loeschen_scope(user, mitglied: Vereinsmitglied) -> None:
    """Rollen-Scoping für das Löschen/Anonymisieren eines Mitglieds (gemeinsam für `delete_mitglied`
    und `anonymisiere_mitglied`, damit beide Schritte nie auseinanderlaufen): Ligaleiter nur in der
    eigenen Region, Sportleiter nur im eigenen Verein; Staff unbeschränkt."""
    if is_ligaleiter(user) and mitglied.verein.region_id not in ligaleiter_region_ids(user):
        raise HttpError(403, 'Forbidden')
    if is_sportleiter(user) and mitglied.verein_id not in sportleiter_verein_ids(user):
        raise HttpError(403, 'Forbidden')


def _sperre_dsgvo_geloescht(mitglied: Vereinsmitglied) -> None:
    """Ein per DSGVO gelöschtes Mitglied darf nicht mehr bearbeitet werden (Issue #92) — sonst
    ließen sich anonymisierte Personendaten über die API wieder zurückschreiben."""
    if mitglied.dsgvo_geloescht_am is not None:
        raise HttpError(
            409, 'Das Mitglied wurde gemäß DSGVO gelöscht bzw. anonymisiert und kann nicht mehr bearbeitet werden.'
        )


@api_controller('/mitglieder', tags=['Vereinsmitglieder'])
class VereinsmigliedController:

    @route.get('', response=list[VereinsmigliedSchema], auth=RollenJWTAuth())
    def list_mitglieder(self, request, club_id: int | None = None):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.view_vereinsmitglied')):
            raise HttpError(403, 'Forbidden')
        qs = Vereinsmitglied.objects.select_related('verein').all()
        if club_id:
            qs = qs.filter(verein_id=club_id)
        # Issue #83 — additiver Rollen-Scope (Ligaleiter ∪ Sportleiter ∪ Ausrichter).
        scope = mitglieder_scope_q(request.user)
        if scope is not None:
            qs = qs.filter(scope)
        return [_mitglied_to_dict(m) for m in qs]

    @route.post('', response=VereinsmigliedSchema, auth=RollenJWTAuth())
    def create_mitglied(self, request, data: CreateVereinsmitgliedSchema):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.add_vereinsmitglied')):
            raise HttpError(403, 'Forbidden')
        try:
            verein = Verein.objects.get(pk=data.club_id)
        except Verein.DoesNotExist:
            raise HttpError(404, 'Verein not found')
        # Scoping-Checks sind additiv (OR), nicht kumulativ (AND): ein User mit mehreren
        # Rollen gleichzeitig (z.B. Sportleiter + Ausrichter) darf anlegen, sobald
        # IRGENDEINE seiner Rollen den Zugriff erlaubt — nicht erst wenn ALLE zutreffenden
        # Rollen-Checks bestehen. Vorher blockte z.B. der Sportleiter-Check (nur eigener
        # Verein) einen Ausrichter, der während seines Wettkampftags einen Schützen eines
        # GEGNERISCHEN Vereins nachmelden wollte (Issue #136).
        role_checks: list[bool] = []
        role_messages: list[str] = []
        if is_ligaleiter(request.user):
            ok = verein.region_id in ligaleiter_region_ids(request.user)
            role_checks.append(ok)
            if not ok:
                role_messages.append('Forbidden')
        if is_sportleiter(request.user):
            ok = data.club_id in sportleiter_verein_ids(request.user)
            role_checks.append(ok)
            if not ok:
                role_messages.append('Forbidden')
        if is_ausrichter(request.user):
            from datetime import date as _date, timedelta
            from wettkampf.models import Wettkampftag
            today = _date.today()
            ok = Wettkampftag.objects.filter(
                **ausrichter_wettkampftag_kwargs(request.user),
                datum__gte=today - timedelta(days=1),
                datum__lte=today + timedelta(days=1),
                veranstaltung__mannschaften__verein_id=data.club_id,
            ).exists()
            role_checks.append(ok)
            if not ok:
                role_messages.append('Nachmeldungen nur am Wettkampftag (±1 Tag) möglich')
        if role_checks and not any(role_checks):
            raise HttpError(403, role_messages[0] if len(role_messages) == 1 else 'Forbidden')
        # Mitgliedsnummer ohne Leerzeichen speichern (Geschäftsregel aus altem System)
        mitgliedsnummer = data.member_number.replace(' ', '')
        if Vereinsmitglied.objects.filter(mitgliedsnummer=mitgliedsnummer).exists():
            raise HttpError(409, 'Mitgliedsnummer already taken')
        mitglied = Vereinsmitglied.objects.create(
            vorname=data.first_name,
            nachname=data.last_name,
            geburtsjahr=data.birth_year,
            nationalitaet=data.nationality,
            mitgliedsnummer=mitgliedsnummer,
            verein=verein,
            beitrittsdatum=data.joined_on,
        )
        mitglied.verein = verein
        return _mitglied_to_dict(mitglied)

    @route.get('/{mitglied_id}', response=VereinsmigliedSchema, auth=RollenJWTAuth())
    def get_mitglied(self, request, mitglied_id: int):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.view_vereinsmitglied')):
            raise HttpError(403, 'Forbidden')
        try:
            m = Vereinsmitglied.objects.select_related('verein').get(pk=mitglied_id)
        except Vereinsmitglied.DoesNotExist:
            raise HttpError(404, 'Mitglied not found')
        scope = mitglieder_scope_q(request.user)
        if scope is not None and not Vereinsmitglied.objects.filter(scope, pk=m.pk).exists():
            raise HttpError(403, 'Forbidden')
        return _mitglied_to_dict(m)

    @route.patch('/{mitglied_id}', response=VereinsmigliedSchema, auth=RollenJWTAuth())
    def update_mitglied(self, request, mitglied_id: int, data: UpdateVereinsmitgliedSchema):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.change_vereinsmitglied')):
            raise HttpError(403, 'Forbidden')
        try:
            mitglied = Vereinsmitglied.objects.select_related('verein').get(pk=mitglied_id)
        except Vereinsmitglied.DoesNotExist:
            raise HttpError(404, 'Mitglied not found')
        if is_ligaleiter(request.user) and mitglied.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and mitglied.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        _sperre_dsgvo_geloescht(mitglied)
        if data.first_name is not None:
            mitglied.vorname = data.first_name
        if data.last_name is not None:
            mitglied.nachname = data.last_name
        if data.birth_year is not None:
            mitglied.geburtsjahr = data.birth_year
        if data.nationality is not None:
            mitglied.nationalitaet = data.nationality
        if data.member_number is not None:
            mitgliedsnummer = data.member_number.replace(' ', '')
            if Vereinsmitglied.objects.filter(mitgliedsnummer=mitgliedsnummer).exclude(pk=mitglied_id).exists():
                raise HttpError(409, 'Mitgliedsnummer already taken')
            mitglied.mitgliedsnummer = mitgliedsnummer
        if data.club_id is not None:
            try:
                mitglied.verein = Verein.objects.get(pk=data.club_id)
            except Verein.DoesNotExist:
                raise HttpError(404, 'Verein not found')
        if data.joined_on is not None:
            mitglied.beitrittsdatum = data.joined_on
        if data.bio is not None:
            mitglied.bio = data.bio
        mitglied.save()
        return _mitglied_to_dict(mitglied)

    @route.delete('/{mitglied_id}', response={204: None, 200: DeleteMitgliedResultSchema}, auth=RollenJWTAuth())
    def delete_mitglied(self, request, mitglied_id: int):
        from datetime import date
        from django.db.models import ProtectedError

        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.delete_vereinsmitglied')):
            raise HttpError(403, 'Forbidden')
        try:
            mitglied = Vereinsmitglied.objects.select_related('verein').get(pk=mitglied_id)
        except Vereinsmitglied.DoesNotExist:
            raise HttpError(404, 'Mitglied not found')
        _pruefe_loeschen_scope(request.user, mitglied)
        try:
            mitglied.delete()
            return 204, None
        except ProtectedError:
            # Mitglied ist in einer Mannschaft — DSGVO-Anonymisierung statt Löschung
            # (Name bleibt für Ergebnislisten erhalten)
            mitglied.geburtsjahr = 1900
            mitglied.nationalitaet = 'XX'
            mitglied.mitgliedsnummer = f'DSGVO-{mitglied.pk}'
            mitglied.beitrittsdatum = date(1900, 1, 1)
            mitglied.bio = ''
            if mitglied.foto:
                mitglied.foto.delete(save=False)
                mitglied.foto = None
            mitglied.user = None
            if mitglied.dsgvo_geloescht_am is None:
                mitglied.dsgvo_geloescht_am = timezone.now()
            mitglied.save()
            return 200, {
                'status': 'anonymisiert',
                'message': (
                    'Das Mitglied ist in einer Mannschaft eingesetzt und kann nicht gelöscht werden. '
                    'Die persönlichen Daten wurden gemäß DSGVO anonymisiert.'
                ),
            }

    @route.post('/{mitglied_id}/anonymisieren', response=VereinsmigliedSchema, auth=RollenJWTAuth())
    def anonymisiere_mitglied(self, request, mitglied_id: int):
        """Zweiter DSGVO-Löschschritt (Issue #92): Vor- und Nachname eines bereits per Löschen
        anonymisierten Mitglieds werden überschrieben. Nicht rückgängig zu machen. Gleiche
        Berechtigung und gleiches Scoping wie `delete_mitglied`."""
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.delete_vereinsmitglied')):
            raise HttpError(403, 'Forbidden')
        try:
            mitglied = Vereinsmitglied.objects.select_related('verein').get(pk=mitglied_id)
        except Vereinsmitglied.DoesNotExist:
            raise HttpError(404, 'Mitglied not found')
        _pruefe_loeschen_scope(request.user, mitglied)

        with transaction.atomic():
            # Zeile sperren: zwei gleichzeitige Aufrufe dürfen den Namen nicht doppelt ersetzen
            mitglied = (
                Vereinsmitglied.objects.select_for_update(of=('self',)).select_related('verein').get(pk=mitglied_id)
            )
            if mitglied.dsgvo_geloescht_am is None:
                raise HttpError(409, 'Das Mitglied muss zuerst gelöscht (DSGVO-anonymisiert) werden.')
            if mitglied.vollstaendig_anonymisiert_am is not None:
                return _mitglied_to_dict(mitglied)  # idempotent: bereits vollständig anonymisiert

            alter_vorname, alter_nachname = mitglied.vorname, mitglied.nachname
            mitglied.vorname = ANONYM_VORNAME
            mitglied.nachname = ANONYM_NACHNAME
            mitglied.vollstaendig_anonymisiert_am = timezone.now()
            mitglied.save(update_fields=['vorname', 'nachname', 'vollstaendig_anonymisiert_am'])

            # Automatische Nachmelde-Nachrichten enthalten den Klartext-Namen (nachrichten/utils.py)
            from nachrichten.utils import anonymisiere_namen_in_nachmeldungen
            anonymisiere_namen_in_nachmeldungen(alter_vorname, alter_nachname)
        return _mitglied_to_dict(mitglied)

    @route.patch('/{mitglied_id}/foto', response=VereinsmigliedSchema, auth=RollenJWTAuth())
    def upload_foto(self, request, mitglied_id: int, photo: UploadedFile = File(...)):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.change_vereinsmitglied')):
            raise HttpError(403, 'Forbidden')
        try:
            mitglied = Vereinsmitglied.objects.select_related('verein').get(pk=mitglied_id)
        except Vereinsmitglied.DoesNotExist:
            raise HttpError(404, 'Mitglied not found')
        if is_ligaleiter(request.user) and mitglied.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and mitglied.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        _sperre_dsgvo_geloescht(mitglied)
        allowed = {'image/jpeg', 'image/png', 'image/webp'}
        if photo.content_type not in allowed:
            raise HttpError(400, 'Nur JPG, PNG oder WebP erlaubt.')
        if photo.size > 2 * 1024 * 1024:
            raise HttpError(400, 'Foto zu groß (max. 2 MB).')
        # Issue #25: gemeinsamer Verify+Endungs-Normalisierungs-Helper statt reinem
        # PIL-Verify — verhindert, dass eine als Bild getarnte Datei unter ihrer
        # Original-Endung (z.B. .html) gespeichert wird.
        photo = _verify_raster_image(photo)
        if mitglied.foto:
            mitglied.foto.delete(save=False)
        mitglied.foto = photo
        mitglied.save(update_fields=['foto'])
        return _mitglied_to_dict(mitglied)

    @route.delete('/{mitglied_id}/foto', response={204: None}, auth=RollenJWTAuth())
    def delete_foto(self, request, mitglied_id: int):
        if not (request.user.is_staff or request.user.has_perm('vereinsverwaltung.change_vereinsmitglied')):
            raise HttpError(403, 'Forbidden')
        try:
            mitglied = Vereinsmitglied.objects.select_related('verein').get(pk=mitglied_id)
        except Vereinsmitglied.DoesNotExist:
            raise HttpError(404, 'Mitglied not found')
        if is_ligaleiter(request.user) and mitglied.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and mitglied.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if mitglied.foto:
            mitglied.foto.delete(save=False)
            mitglied.foto = None
            mitglied.save(update_fields=['foto'])
        return 204, None
