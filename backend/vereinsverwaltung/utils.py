from .models import Region


def is_ligaleiter(user) -> bool:
    return not user.is_staff and user.has_perm('wettkampf.change_liga')


def is_sportleiter(user) -> bool:
    return not user.is_staff and user.has_perm('vereinsverwaltung.manage_own_verein')


def sportleiter_verein_ids(user) -> set[int]:
    return set(user.zugeordnete_vereine.values_list('id', flat=True))


def is_ausrichter(user) -> bool:
    return not user.is_staff and user.has_perm('wettkampf.run_wettkampftag')


def ausrichter_verein_ids(user) -> set[int]:
    return set(user.zugeordnete_vereine.values_list('id', flat=True))


def verwaltete_liga_ids(user) -> set[int]:
    """Alle Liga-IDs, für die ein User zuständig ist — als primärer Ligaleiter
    (Liga.verantwortlicher) oder als Co-Ligaleiter (Liga.co_verantwortliche)."""
    return set(user.verwaltete_ligen.values_list('id', flat=True)) | set(
        user.co_verwaltete_ligen.values_list('id', flat=True)
    )


def ligaleiter_region_ids(user) -> set[int]:
    """BFS from the regions of the user's own Ligen down to all sub-regions.
    Uses user.verwaltete_ligen (reverse FK on Liga.verantwortlicher) und
    user.co_verwaltete_ligen (reverse M2M auf Liga.co_verantwortliche) — no wettkampf import needed."""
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
