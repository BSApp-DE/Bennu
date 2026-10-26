from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import transaction
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from .historie import gruppen_schnappschuss, protokolliere, protokolliere_gruppen_diff
from .models import BenutzerAenderung
from .schemas import (
    BenutzerHistorieSchema,
    CreateGroupSchema,
    CreateUserSchema,
    GroupDetailSchema,
    PermissionSchema,
    UpdateGroupSchema,
    UpdateUserAdminSchema,
    UserAdminSchema,
)

User = get_user_model()

_EXCLUDED_APPS = {'admin', 'contenttypes', 'sessions'}


def _user_to_dict(user) -> dict:
    try:
        totp_active = user.totp.is_active
    except Exception:
        totp_active = False
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'is_staff': user.is_staff,
        'is_active': user.is_active,
        'groups': list(user.groups.values_list('name', flat=True)),
        'totp_active': totp_active,
    }


def _validate_permission_grant(user, permission_ids: list[int]) -> None:
    """Issue #28 — Nicht-Staff darf über create_group/update_group keine Permission vergeben,
    die er nicht selbst besitzt (Defense-in-Depth: verhindert Eskalation, falls auth.add_group/
    auth.change_group künftig einer Nicht-Staff-Rolle zugewiesen wird — heute hat laut
    seed_roles.py nur die Staff-Admin-Rolle diese Rechte, der Pfad ist also aktuell nicht
    begehbar). Staff bleibt uneingeschränkt."""
    if user.is_staff or not permission_ids:
        return
    owned = user.get_all_permissions()
    allowed_ids = {
        p.id for p in Permission.objects.select_related('content_type').filter(pk__in=permission_ids)
        if f'{p.content_type.app_label}.{p.codename}' in owned
    }
    if set(permission_ids) - allowed_ids:
        raise HttpError(403, 'Forbidden: cannot grant permissions you do not have')


def _validate_group_assignment(user, group_ids: list[int]) -> None:
    """Issue #28 (Nachtrag) — Nicht-Staff mit auth.change_user darf einem User keine Gruppe
    zuweisen, deren Rechte er selbst nicht besitzt — sonst Eskalation z.B. auf die Admin-Gruppe
    direkt über update_user, ohne den bereits durch _validate_permission_grant abgesicherten
    Weg über create_group/update_group zu nehmen. Staff bleibt uneingeschränkt."""
    if user.is_staff or not group_ids:
        return
    owned = user.get_all_permissions()
    ziel_perms = Permission.objects.select_related('content_type').filter(
        group__pk__in=group_ids,
    ).distinct()
    for p in ziel_perms:
        if f'{p.content_type.app_label}.{p.codename}' not in owned:
            raise HttpError(403, 'Forbidden')


def _group_to_dict(group) -> dict:
    return {
        'id': group.id,
        'name': group.name,
        'permissions': [
            {
                'id': p.id,
                'name': p.name,
                'codename': p.codename,
                'app_label': p.content_type.app_label,
            }
            for p in group.permissions.select_related('content_type').all()
        ],
    }


@api_controller('/users', tags=['Users'])
class UserController:

    @route.get('', response=list[UserAdminSchema], auth=RollenJWTAuth())
    def list_users(self, request, group: str | None = None):
        can_list_all = request.user.is_staff or request.user.has_perm('auth.view_user')
        can_list_by_group = request.user.has_perm('wettkampf.change_veranstaltung')
        if not can_list_all and not (can_list_by_group and group):
            raise HttpError(403, 'Forbidden')
        qs = User.objects.prefetch_related('groups').order_by('username')
        if group:
            qs = qs.filter(groups__name=group)
        return [_user_to_dict(u) for u in qs]

    @route.get('/historie', response=BenutzerHistorieSchema, auth=RollenJWTAuth())
    def historie(
        self,
        request,
        benutzer_id: int | None = None,
        suche: str | None = None,
        aktion: str | None = None,
        verein_id: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ):
        # Issue #77 — nur Administratoren. Vor '/{user_id}'-Routen registriert.
        if not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        qs = BenutzerAenderung.objects.all()
        if benutzer_id is not None:
            qs = qs.filter(benutzer_id=benutzer_id)
        if suche:
            qs = qs.filter(benutzer_name__icontains=suche)
        if aktion:
            qs = qs.filter(aktion=aktion)
        if verein_id is not None:
            qs = qs.filter(verein_id=verein_id)
        total = qs.count()
        items = [
            {
                'id': e.id,
                'zeitpunkt': e.zeitpunkt,
                'benutzer_id': e.benutzer_id,
                'benutzer_name': e.benutzer_name,
                'benutzer_geloescht': e.benutzer_id is None,
                'akteur_name': e.akteur_name,
                'aktion': e.aktion,
                'verein_id': e.verein_id,
                'verein_name': e.verein_name,
                'rolle': e.rolle,
                'details': e.details,
            }
            for e in qs[offset:offset + limit]
        ]
        return {'items': items, 'total': total}

    @route.post('', response=UserAdminSchema, auth=RollenJWTAuth())
    def create_user(self, request, data: CreateUserSchema):
        if not (request.user.is_staff or request.user.has_perm('auth.add_user')):
            raise HttpError(403, 'Forbidden')
        if User.objects.filter(username__iexact=data.username).exists():
            raise HttpError(400, 'Username already taken')
        # Issue #28 (Nachtrag 2) — gleiche Eskalations-Primitive wie in update_user: Nicht-Staff
        # mit auth.add_user darf keinen Staff-Account anlegen und keine Gruppe vergeben, deren
        # Rechte er selbst nicht besitzt.
        if not request.user.is_staff and data.is_staff:
            raise HttpError(403, 'Forbidden')
        _validate_group_assignment(request.user, data.groups)
        with transaction.atomic():
            user = User.objects.create_user(
                username=data.username,
                email=data.email,
                password=data.password,
                is_staff=data.is_staff,
                is_active=data.is_active,
            )
            protokolliere(user, request.user, BenutzerAenderung.Aktion.BENUTZER_ANGELEGT)
            if data.groups:
                user.groups.set(Group.objects.filter(pk__in=data.groups))
                protokolliere_gruppen_diff(
                    user, request.user, set(),
                    set(user.groups.values_list('name', flat=True)),
                )
        return _user_to_dict(user)

    @route.patch('/{user_id}', response=UserAdminSchema, auth=RollenJWTAuth())
    def update_user(self, request, user_id: int, data: UpdateUserAdminSchema):
        if not (request.user.is_staff or request.user.has_perm('auth.change_user')):
            raise HttpError(403, 'Forbidden')
        try:
            user = User.objects.prefetch_related('groups').get(pk=user_id)
        except User.DoesNotExist:
            raise HttpError(404, 'User not found')

        # Issue #28 — Staff-Grenze hart verankern: is_staff nur durch Staff änderbar,
        # Staff-/Superuser-Ziele nur durch Staff bearbeitbar (Defense-in-Depth, siehe
        # _validate_permission_grant für die analoge Begründung bei Gruppen).
        if not request.user.is_staff:
            if data.is_staff is not None:
                raise HttpError(403, 'Forbidden')
            if user.is_staff or user.is_superuser:
                raise HttpError(403, 'Forbidden')

        with transaction.atomic():
            if data.is_staff is not None and data.is_staff != user.is_staff:
                protokolliere(
                    user, request.user, BenutzerAenderung.Aktion.STAFF_GEAENDERT,
                    details={'alt': user.is_staff, 'neu': data.is_staff},
                )
            if data.is_active is not None and data.is_active != user.is_active:
                protokolliere(
                    user, request.user, BenutzerAenderung.Aktion.AKTIV_GEAENDERT,
                    details={'alt': user.is_active, 'neu': data.is_active},
                )
            if data.is_staff is not None:
                user.is_staff = data.is_staff
            if data.is_active is not None:
                user.is_active = data.is_active
            user.save()

            if data.groups is not None:
                _validate_group_assignment(request.user, data.groups)
                vorher = set(user.groups.values_list('name', flat=True))
                user.groups.set(Group.objects.filter(pk__in=data.groups))
                nachher = set(user.groups.values_list('name', flat=True))
                protokolliere_gruppen_diff(user, request.user, vorher, nachher)

        return _user_to_dict(user)

    @route.delete('/{user_id}', response={204: None}, auth=RollenJWTAuth())
    def delete_user(self, request, user_id: int):
        if not (request.user.is_staff or request.user.has_perm('auth.delete_user')):
            raise HttpError(403, 'Forbidden')
        if request.user.id == user_id:
            raise HttpError(400, 'Cannot delete your own account')
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            raise HttpError(404, 'User not found')
        if not request.user.is_staff and (user.is_staff or user.is_superuser):
            raise HttpError(403, 'Forbidden')
        with transaction.atomic():
            protokolliere(user, request.user, BenutzerAenderung.Aktion.BENUTZER_GELOESCHT,
                          rolle=gruppen_schnappschuss(user))
            user.delete()
        return 204, None

    @route.delete('/{user_id}/totp', response={204: None}, auth=RollenJWTAuth())
    def reset_user_totp(self, request, user_id: int):
        if not request.user.is_staff:
            raise HttpError(403, 'Forbidden')
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            raise HttpError(404, 'User not found')
        with transaction.atomic():
            try:
                user.totp.delete()
            except Exception:
                pass
            else:
                protokolliere(user, request.user, BenutzerAenderung.Aktion.TOTP_ZURUECKGESETZT)
        return 204, None


@api_controller('/groups', tags=['Roles'])
class GroupController:

    @route.get('', response=list[GroupDetailSchema], auth=RollenJWTAuth())
    def list_groups(self, request):
        if not (request.user.is_staff or request.user.has_perm('auth.view_group')):
            raise HttpError(403, 'Forbidden')
        return [
            _group_to_dict(g)
            for g in Group.objects.prefetch_related(
                'permissions__content_type'
            ).order_by('name')
        ]

    @route.post('', response=GroupDetailSchema, auth=RollenJWTAuth())
    def create_group(self, request, data: CreateGroupSchema):
        if not (request.user.is_staff or request.user.has_perm('auth.add_group')):
            raise HttpError(403, 'Forbidden')
        if Group.objects.filter(name=data.name).exists():
            raise HttpError(400, 'Role name already taken')
        _validate_permission_grant(request.user, data.permissions)
        group = Group.objects.create(name=data.name)
        if data.permissions:
            group.permissions.set(Permission.objects.filter(pk__in=data.permissions))
        return _group_to_dict(group)

    @route.patch('/{group_id}', response=GroupDetailSchema, auth=RollenJWTAuth())
    def update_group(self, request, group_id: int, data: UpdateGroupSchema):
        if not (request.user.is_staff or request.user.has_perm('auth.change_group')):
            raise HttpError(403, 'Forbidden')
        try:
            group = Group.objects.get(pk=group_id)
        except Group.DoesNotExist:
            raise HttpError(404, 'Role not found')
        if data.name is not None:
            group.name = data.name
            group.save()
        if data.permissions is not None:
            _validate_permission_grant(request.user, data.permissions)
            group.permissions.set(Permission.objects.filter(pk__in=data.permissions))
        return _group_to_dict(group)

    @route.delete('/{group_id}', response={204: None}, auth=RollenJWTAuth())
    def delete_group(self, request, group_id: int):
        if not (request.user.is_staff or request.user.has_perm('auth.delete_group')):
            raise HttpError(403, 'Forbidden')
        try:
            group = Group.objects.get(pk=group_id)
        except Group.DoesNotExist:
            raise HttpError(404, 'Role not found')
        group.delete()
        return 204, None


@api_controller('/permissions', tags=['Permissions'])
class PermissionController:

    @route.get('', response=list[PermissionSchema], auth=RollenJWTAuth())
    def list_permissions(self, request):
        if not (
                request.user.is_staff
                or request.user.has_perm('auth.add_group')
                or request.user.has_perm('auth.change_group')
        ):
            raise HttpError(403, 'Forbidden')
        return [
            {
                'id': p.id,
                'name': p.name,
                'codename': p.codename,
                'app_label': p.content_type.app_label,
            }
            for p in Permission.objects.select_related('content_type')
            .exclude(content_type__app_label__in=_EXCLUDED_APPS)
            .order_by('content_type__app_label', 'codename')
        ]
