"""Berechtigungsmatrix für Nachrichten (Issue #98) — wer darf wem schreiben.

Baut auf den bestehenden Rollen-Scoping-Helpern aus `vereinsverwaltung/utils.py`
auf (BFS-Regionen für Ligaleiter, Vereinszuordnung für Sportleiter/Ausrichter).
"""
from django.contrib.auth import get_user_model
from django.db.models import Q, QuerySet

from vereinsverwaltung.utils import (
    ausrichter_verein_ids, is_ausrichter, is_ligaleiter, is_sportleiter, ligaleiter_region_ids,
    sportleiter_verein_ids,
)
from wettkampf.models import Mannschaft

User = get_user_model()


def kann_nachricht_senden_an(sender, empfaenger) -> bool:
    """Berechtigungsmatrix (Issue #96/#98):
    - jeder <-> is_staff-User (Admin-Support) erlaubt
    - Ligaleiter <-> Sportleiter/Ausrichter eines Vereins in der eigenen (BFS-)Region erlaubt
    - Sportleiter/Ausrichter <-> Sportleiter/Ausrichter verboten
    - alles andere (u.a. Ligaleiter <-> Ligaleiter) standardmäßig verboten
    """
    if sender is None or empfaenger is None or sender.pk == empfaenger.pk:
        return False
    if sender.is_staff or empfaenger.is_staff:
        return True

    sender_ist_sportleiter_oder_ausrichter = is_sportleiter(sender) or is_ausrichter(sender)
    empfaenger_ist_sportleiter_oder_ausrichter = is_sportleiter(empfaenger) or is_ausrichter(empfaenger)

    if is_ligaleiter(sender) and empfaenger_ist_sportleiter_oder_ausrichter:
        empfaenger_regionen = set(
            empfaenger.zugeordnete_vereine.values_list('region_id', flat=True)
        )
        return bool(empfaenger_regionen & ligaleiter_region_ids(sender))

    if is_ligaleiter(empfaenger) and sender_ist_sportleiter_oder_ausrichter:
        sender_regionen = set(sender.zugeordnete_vereine.values_list('region_id', flat=True))
        return bool(sender_regionen & ligaleiter_region_ids(empfaenger))

    return False


def sportleiter_der_veranstaltung(veranstaltung) -> QuerySet:
    """Alle Sportleiter-User, deren Verein eine Mannschaft in der gegebenen Veranstaltung hat."""
    verein_ids = list(
        Mannschaft.objects.filter(veranstaltung=veranstaltung).values_list('verein_id', flat=True)
    )
    return User.objects.filter(
        zugeordnete_vereine__id__in=verein_ids,
    ).filter(
        Q(groups__permissions__codename='manage_own_verein') | Q(user_permissions__codename='manage_own_verein')
    ).distinct()


def ligaleiter_optionen_fuer(user) -> QuerySet:
    """Welche Ligaleiter darf ein Sportleiter/Ausrichter anschreiben — alle Ligen, an denen
    der eigene Verein per Mannschaft (über eine Veranstaltung) teilnimmt."""
    verein_ids = sportleiter_verein_ids(user) | ausrichter_verein_ids(user)
    liga_ids = list(
        Mannschaft.objects.filter(verein_id__in=verein_ids, veranstaltung__isnull=False)
        .values_list('veranstaltung__liga_id', flat=True).distinct()
    )
    return User.objects.filter(
        Q(verwaltete_ligen__id__in=liga_ids) | Q(co_verwaltete_ligen__id__in=liga_ids)
    ).distinct()
