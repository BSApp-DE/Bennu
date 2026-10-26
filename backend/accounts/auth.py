"""Issue #111 — Auth-Klasse, die die aktive Rolle (Header `X-Active-Role`) erzwingt.

Mit Header gelten für den Request nur Rechte und Scopes dieser einen Rolle; der Switch schränkt
ein, erweitert nie. Ohne Header gilt unverändert die Vereinigung aller Rollen.
"""
import copy

from ninja.errors import HttpError
from ninja_jwt.authentication import JWTAuth

from .rollen import ADMIN, ROLLEN_REIHENFOLGE, permissions_fuer_rolle, verfuegbare_rollen

ACTIVE_ROLE_HEADER = 'HTTP_X_ACTIVE_ROLE'


def effektiver_user(user, rolle: str):
    """Kopie des Users, die sich für Berechtigungsprüfungen wie ein User mit nur dieser Rolle
    verhält. Eine Kopie (kein Wrapper), damit ORM-Zugriffe (Reverse-Relations, FK-Zuweisungen)
    unverändert funktionieren; der echte User, sein Permission-Cache und die DB bleiben unberührt."""
    perms = frozenset(permissions_fuer_rolle(user, rolle))
    eff = copy.copy(user)
    eff.__dict__.pop('_perm_cache', None)
    eff.__dict__.pop('_user_perm_cache', None)
    eff.__dict__.pop('_group_perm_cache', None)

    def _gesperrt(*args, **kwargs):
        raise RuntimeError('Der effektive User einer aktiven Rolle darf nicht gespeichert werden.')

    eff.is_staff = rolle == ADMIN
    eff.is_superuser = False
    eff.has_perm = lambda perm, obj=None: perm in perms
    eff.has_perms = lambda perm_list, obj=None: all(p in perms for p in perm_list)
    eff.has_module_perms = lambda app_label: any(p.partition('.')[0] == app_label for p in perms)
    eff.get_all_permissions = lambda obj=None: set(perms)
    eff.get_group_permissions = lambda obj=None: set(perms)
    eff.get_user_permissions = lambda obj=None: set()
    eff.save = _gesperrt
    eff.refresh_from_db = _gesperrt  # würde is_staff/is_superuser aus der DB zurückholen
    eff.aktive_rolle_key = rolle
    return eff


def rolle_aus_request(request, user) -> str | None:
    """Validierte aktive Rolle aus `X-Active-Role` (None bei fehlendem/leerem Header).
    Unbekannter Key → 422, nicht gehaltene Rolle → 403 — nie ein stiller Fallback."""
    rolle = (request.META.get(ACTIVE_ROLE_HEADER) or '').strip()
    if not rolle:
        return None
    if rolle not in ROLLEN_REIHENFOLGE:
        raise HttpError(422, 'Unbekannte Rolle.')
    if rolle not in verfuegbare_rollen(user):
        raise HttpError(403, 'Du besitzt diese Rolle nicht.')
    return rolle


class RollenJWTAuth(JWTAuth):
    def authenticate(self, request, token):
        user = super().authenticate(request, token)
        rolle = rolle_aus_request(request, user)
        if rolle is None:
            return user
        eff = effektiver_user(user, rolle)
        request.user = eff
        return eff
