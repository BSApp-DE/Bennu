"""Issue #110 — Rollenermittlung und „letzte aktive Rolle" (Grundlage des Rollenwechsels).

Rollen werden aus den Diskriminator-Permissions abgeleitet, nicht aus Gruppennamen.
"""
from accounts.management.commands.seed_roles import ROLES

ADMIN = 'ADMIN'
LIGALEITER = 'LIGALEITER'
SPORTLEITER = 'SPORTLEITER'
AUSRICHTER = 'AUSRICHTER'

# Feste Reihenfolge — zugleich Fallback-Priorität in ermittle_letzte_rolle.
ROLLEN_REIHENFOLGE = (ADMIN, LIGALEITER, SPORTLEITER, AUSRICHTER)

ROLLEN_LABELS = {
    ADMIN: 'Admin',
    LIGALEITER: 'Ligaleiter',
    SPORTLEITER: 'Sportleiter',
    AUSRICHTER: 'Ausrichter',
}

_DISKRIMINATOR = {
    LIGALEITER: 'wettkampf.change_liga',
    SPORTLEITER: 'vereinsverwaltung.manage_own_verein',
    AUSRICHTER: 'wettkampf.run_wettkampftag',
}

_GRUPPENNAME = {
    LIGALEITER: 'Ligaleiter',
    SPORTLEITER: 'Sportleiter',
    AUSRICHTER: 'Ausrichter',
}


def verfuegbare_rollen(user) -> list[str]:
    """Rollen-Keys des Users in fester Reihenfolge. Staff hat alle vier."""
    if user.is_staff:
        return list(ROLLEN_REIHENFOLGE)
    return [r for r in ROLLEN_REIHENFOLGE if r != ADMIN and user.has_perm(_DISKRIMINATOR[r])]


def permissions_fuer_rolle(user, rolle: str) -> set[str]:
    """Effektive Permissions in der gewählten Rolle (`app_label.codename`).

    Die Rolle schränkt ein, erweitert nie: Wer die Rolle nicht hält, bekommt `set()`. ADMIN: alle
    Permissions (nur für Staff erreichbar). Sonst: Rechte der Standardgruppe aus seed_roles.ROLES
    plus direkt zugewiesene User-Permissions, geschnitten mit den tatsächlich gehaltenen Rechten
    (Staff hat ohnehin alle).
    """
    from django.contrib.auth.models import Permission

    if rolle not in verfuegbare_rollen(user):
        return set()
    if rolle == ADMIN:
        return {
            f'{app}.{code}'
            for app, code in Permission.objects.values_list('content_type__app_label', 'codename')
        }
    perms = set(ROLES[_GRUPPENNAME[rolle]])
    perms |= {
        f'{app}.{code}'
        for app, code in user.user_permissions.values_list('content_type__app_label', 'codename')
    }
    if not user.is_staff:
        perms &= user.get_all_permissions()
    return perms


def ermittle_letzte_rolle(user) -> str | None:
    """Gespeicherte Rolle, falls noch verfügbar; sonst erste verfügbare (wird persistiert).

    Persistiert auch bei genau einer Rolle, damit eine später hinzukommende Rolle die bisherige
    nicht als „letzte" verliert. Ohne Rolle: None.
    """
    from .models import AktiveRolle

    verfuegbar = verfuegbare_rollen(user)
    if not verfuegbar:
        return None
    gespeichert = AktiveRolle.objects.filter(user=user).values_list('rolle', flat=True).first()
    if gespeichert in verfuegbar:
        return gespeichert
    AktiveRolle.objects.update_or_create(user=user, defaults={'rolle': verfuegbar[0]})
    return verfuegbar[0]


# Name der Standardgruppe je Rolle (auch ADMIN) — für die rollenbezogene Gruppenanzeige in /auth/me.
STANDARD_GRUPPEN = {**_GRUPPENNAME, ADMIN: 'Admin'}
