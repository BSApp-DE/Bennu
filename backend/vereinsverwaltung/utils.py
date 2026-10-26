from datetime import date, timedelta

from django.db.models import Q

from .models import Region


def compute_volles_kuerzel_map(regions: list) -> dict:
    """Berechnet {region_id: volles_kuerzel} ohne N+1-Queries."""
    id_map = {r.id: r for r in regions}
    cache: dict[int, str] = {}

    def get_kuerzel(rid: int) -> str:
        if rid in cache:
            return cache[rid]
        r = id_map.get(rid)
        if r is None:
            return ''
        if r.region_uebergeordnet_id is None:
            result = r.region_kuerzel
        else:
            result = get_kuerzel(r.region_uebergeordnet_id) + r.region_kuerzel
        cache[rid] = result
        return result

    return {r.id: get_kuerzel(r.id) for r in regions}


def _rolle_zaehlt(user, *rollen: str) -> bool:
    """Issue #111 — Zuordnungs-Relationen (Vereine, Ligen) gelten nur in der aktiven Rolle, für die
    sie gedacht sind. Ohne aktive Rolle (kein Header) und als ADMIN unverändert wie bisher."""
    aktiv = getattr(user, 'aktive_rolle_key', None)
    return aktiv is None or aktiv == 'ADMIN' or aktiv in rollen


def is_ligaleiter(user) -> bool:
    return not user.is_staff and user.has_perm('wettkampf.change_liga')


def is_sportleiter(user) -> bool:
    return not user.is_staff and user.has_perm('vereinsverwaltung.manage_own_verein')


def sportleiter_verein_ids(user) -> set[int]:
    if not _rolle_zaehlt(user, 'SPORTLEITER'):
        return set()
    return set(user.zugeordnete_vereine.values_list('id', flat=True))


def is_ausrichter(user) -> bool:
    return not user.is_staff and user.has_perm('wettkampf.run_wettkampftag')


def ausrichter_verein_ids(user) -> set[int]:
    if not _rolle_zaehlt(user, 'AUSRICHTER'):
        return set()
    return set(user.zugeordnete_vereine.values_list('id', flat=True))


def ausrichter_wettkampftag_kwargs(user, prefix: str = '') -> dict:
    """Issue #72 — Filter-Kwargs für Wettkampftage, die ein Ausrichter durchführen darf: sein
    zugeordneter Verein ist `ausrichter` UND der Ligaleiter hat ihn nicht ausgeschlossen
    (`ausrichter_berechtigt`). Mit `prefix` über Relationen nutzbar (z. B. 'veranstaltung__wettkampftage__');
    alle Kwargs gehören in dasselbe `filter()`, damit sie sich auf denselben Wettkampftag beziehen."""
    return {
        f'{prefix}ausrichter_id__in': ausrichter_verein_ids(user),
        f'{prefix}ausrichter_berechtigt': True,
    }


def darf_wettkampftag_ausrichten(user, wettkampftag) -> bool:
    """Issue #72 — Einzelobjekt-Variante von `ausrichter_wettkampftag_kwargs`."""
    return bool(
        wettkampftag.ausrichter_berechtigt
        and wettkampftag.ausrichter_id in ausrichter_verein_ids(user)
    )


def ausrichter_sichtbare_verein_ids(user) -> set[int]:
    """Issue #83 — Vereine, deren Mitglieder ein Ausrichter lesen darf: Vereine mit einer
    Mannschaft in einer Veranstaltung, bei der er (über seinen zugeordneten Verein) einen
    Wettkampftag ausrichtet, nur im Fenster Wettkampftag-Datum ±1 Tag (wie Nachmeldungen)."""
    from wettkampf.models import Mannschaft

    heute = date.today()
    return set(
        Mannschaft.objects.filter(
            **ausrichter_wettkampftag_kwargs(user, 'veranstaltung__wettkampftage__'),
            veranstaltung__wettkampftage__datum__gte=heute - timedelta(days=1),
            veranstaltung__wettkampftage__datum__lte=heute + timedelta(days=1),
        ).values_list('verein_id', flat=True)
    )


def mitglieder_scope_q(user) -> Q | None:
    """Issue #83 — Sichtbarkeits-Filter auf `Vereinsmitglied` für Ligaleiter/Sportleiter/Ausrichter.
    Die Rollen-Scopes sind additiv (Vereinigung): ein User mit mehreren Rollen sieht alles,
    was IRGENDEINE seiner Rollen erlaubt. `None` = kein Rollen-Scoping (Staff bzw. User ohne
    eine dieser Rollen)."""
    q: Q | None = None
    if is_ligaleiter(user):
        q = Q(verein__region_id__in=ligaleiter_region_ids(user))
    if is_sportleiter(user):
        teil = Q(verein_id__in=sportleiter_verein_ids(user))
        q = teil if q is None else q | teil
    if is_ausrichter(user):
        teil = Q(verein_id__in=ausrichter_sichtbare_verein_ids(user))
        q = teil if q is None else q | teil
    return q


def verwaltete_liga_ids(user) -> set[int]:
    """Alle Liga-IDs, für die ein User zuständig ist — als primärer Ligaleiter
    (Liga.verantwortlicher) oder als Co-Ligaleiter (Liga.co_verantwortliche). Nur in der
    Ligaleiter-Rolle (bzw. ohne aktive Rolle / als Admin), siehe `_rolle_zaehlt`."""
    if not _rolle_zaehlt(user, 'LIGALEITER'):
        return set()
    return set(user.verwaltete_ligen.values_list('id', flat=True)) | set(
        user.co_verwaltete_ligen.values_list('id', flat=True)
    )


def darf_liga_schreiben(user, liga_id: int, perm: str) -> bool:
    """Issues #115/#116 — Schreibzugriff auf Objekte einer Liga. Staff darf immer; wer für die
    Liga zuständig ist (`verwaltete_liga_ids`) ebenfalls; eine reine Modell-Permission genügt nur
    für Nutzer, die keine Ligaleiter sind (sie darf den Liga-Scope eines Ligaleiters nie ersetzen)."""
    if user.is_staff or liga_id in verwaltete_liga_ids(user):
        return True
    return user.has_perm(perm) and not is_ligaleiter(user)


def ligaleiter_region_ids(user) -> set[int]:
    """BFS from the regions of the user's own Ligen down to all sub-regions.
    Uses user.verwaltete_ligen (reverse FK on Liga.verantwortlicher) und
    user.co_verwaltete_ligen (reverse M2M auf Liga.co_verantwortliche) — no wettkampf import needed."""
    if not _rolle_zaehlt(user, 'LIGALEITER'):
        return set()
    seed_ids = set(user.verwaltete_ligen.values_list('region_id', flat=True)) | set(
        user.co_verwaltete_ligen.values_list('region_id', flat=True)
    )
    if not seed_ids:
        return set()
    all_ids = set(seed_ids)
    to_process = list(seed_ids)
    while to_process:
        children = list(
            Region.objects.filter(region_uebergeordnet_id__in=to_process).values_list('id', flat=True)
        )
        new_children = [c for c in children if c not in all_ids]
        all_ids.update(new_children)
        to_process = new_children
    return all_ids
