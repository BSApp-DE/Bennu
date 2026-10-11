"""Berechtigungsmatrix für Nachrichten (Issue #98) — wer darf wem schreiben.

Baut auf den bestehenden Rollen-Scoping-Helpern aus `vereinsverwaltung/utils.py`
auf (BFS-Regionen für Ligaleiter, Vereinszuordnung für Sportleiter/Ausrichter).
"""
import html
import logging
import uuid

from django.contrib.auth import get_user_model
from django.db.models import Q, QuerySet

from vereinsverwaltung.utils import (
    ausrichter_verein_ids, is_ausrichter, is_ligaleiter, is_sportleiter, ligaleiter_region_ids,
    sportleiter_verein_ids,
)
from wettkampf.models import Mannschaft
from .models import Nachricht
from .tasks import send_immediate_notification_task

User = get_user_model()
logger = logging.getLogger(__name__)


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


def anonymisiere_namen_in_nachmeldungen(alter_vorname: str, alter_nachname: str) -> int:
    """Issue #92 — ersetzt den Klartext-Namen eines vollständig DSGVO-anonymisierten Mitglieds in den
    automatischen Nachmelde-Nachrichten (`benachrichtige_ligaleiter_nachmeldung`) durch den Platzhalter.

    Betroffen sind nur System-Nachrichten (`sender=None`, Betreff "Nachmeldung: …"), deren Text mit
    genau dem erzeugten Muster "<Vorname> <Nachname> wurde während der laufenden …" beginnt.
    Frei geschriebene Nachrichten von Nutzern werden NICHT durchsucht. Bei zwei gleichnamigen
    Mitgliedern werden die Nachrichten beider ersetzt (bewusst zugunsten des Datenschutzes).
    Bereits versendete Benachrichtigungs-E-Mails enthalten nie den Nachrichtentext. Gibt die Anzahl
    angepasster Nachrichten zurück."""
    from vereinsverwaltung.models import ANONYM_NACHNAME, ANONYM_VORNAME

    alt = f'{alter_vorname} {alter_nachname} wurde während der laufenden '
    neu = f'{ANONYM_VORNAME} {ANONYM_NACHNAME} wurde während der laufenden '
    anzahl = 0
    for n in Nachricht.objects.filter(sender__isnull=True, betreff__startswith='Nachmeldung:', text__startswith=alt):
        Nachricht.objects.filter(pk=n.pk).update(text=neu + n.text[len(alt):])
        anzahl += 1
    return anzahl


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


def benachrichtige_ligaleiter_nachmeldung(mannschaft, vereinsmitglied, akteur) -> None:
    """Issue #34 — automatische System-Nachricht (sender=None) an die für die Liga der
    Veranstaltung zuständigen Ligaleiter (Liga.verantwortlicher + co_verantwortliche),
    sobald während Phase Laufend ein Mitglied nachgemeldet wird — unabhängig davon, ob
    über die Sportleiter-Seite oder das Ausrichter-Nachmeldemodal ausgelöst.

    Best effort: der Aufrufer fängt Exceptions ab, ein Fehler hier darf die eigentliche
    Nachmeldung (Mitglied ist bereits angelegt) nicht scheitern lassen.
    """
    liga = mannschaft.veranstaltung.liga
    empfaenger_ids = set()
    if liga.verantwortlicher_id:
        empfaenger_ids.add(liga.verantwortlicher_id)
    empfaenger_ids.update(liga.co_verantwortliche.values_list('id', flat=True))
    empfaenger_ids.discard(akteur.id)  # nie an sich selbst, falls Akteur selbst Ligaleiter ist
    if not empfaenger_ids:
        logger.debug(
            'Nachmeldung während Laufend ohne Ligaleiter-Empfänger (Liga %s ohne '
            'verantwortlicher/co_verantwortliche oder Akteur ist der einzige Ligaleiter)',
            liga.id,
        )
        return

    empfaenger_liste = list(User.objects.filter(id__in=empfaenger_ids))
    betreff = f'Nachmeldung: {mannschaft.verein.name} (Mannschaft {mannschaft.nummer})'
    text = (
        f'{vereinsmitglied.vorname} {vereinsmitglied.nachname} wurde während der laufenden '
        f'Saison in Mannschaft {mannschaft.nummer} von {mannschaft.verein.name} '
        f'({mannschaft.veranstaltung.name}, Liga {liga.name}) nachgemeldet.'
    )
    # Gemeinsame broadcast_gruppe nur bei mehreren Empfängern — identisches Muster wie
    # nachrichten/api.py::_erstelle_nachrichten_fuer (Broadcast-/Mehrfachempfänger-Pfade).
    gruppe = uuid.uuid4() if len(empfaenger_liste) > 1 else None
    erstellt = [
        Nachricht.objects.create(
            sender=None, empfaenger=empfaenger, betreff=betreff, text=text, broadcast_gruppe=gruppe,
        )
        for empfaenger in empfaenger_liste
    ]
    for n in erstellt:
        send_immediate_notification_task(n.id)


def benachrichtige_ligaleiter_neuer_verein(verein, akteur) -> None:
    """Issue #79 — System-Nachricht (sender=None) an die zuständigen Ligaleiter, wenn sich ein
    Sportleiter selbst registriert und dabei einen neuen Verein anlegt.

    Empfänger: Liga.verantwortlicher + co_verantwortliche aller Ligen, deren Region die Region
    des Vereins oder eine ihrer übergeordneten Regionen ist (analog zur BFS-Semantik von
    `ligaleiter_region_ids`, nur in Gegenrichtung). Best effort: der Aufrufer fängt Exceptions ab,
    ein Fehler hier darf die bereits erfolgte Registrierung nicht scheitern lassen.
    """
    from vereinsverwaltung.models import Region
    from wettkampf.models import Liga

    region_ids = set()
    region_id = verein.region_id
    while region_id is not None and region_id not in region_ids:
        region_ids.add(region_id)
        region_id = Region.objects.filter(pk=region_id).values_list(
            'region_uebergeordnet_id', flat=True
        ).first()

    empfaenger_ids = set()
    for liga in Liga.objects.filter(region_id__in=region_ids).prefetch_related('co_verantwortliche'):
        if liga.verantwortlicher_id:
            empfaenger_ids.add(liga.verantwortlicher_id)
        empfaenger_ids.update(c.id for c in liga.co_verantwortliche.all())
    empfaenger_ids.discard(akteur.id)
    if not empfaenger_ids:
        logger.debug(
            'Neuer Verein %s (Region %s) ohne Ligaleiter-Empfänger', verein.id, verein.region_id
        )
        return

    empfaenger_liste = list(User.objects.filter(id__in=empfaenger_ids))
    betreff = f'Neuer Verein registriert: {verein.name}'
    text = (
        f'Der Verein „{verein.name}“ ({verein.identifier}) in der Region {verein.region.region_name} '
        f'wurde neu registriert. Sportleiter: {akteur.username}.'
    )
    gruppe = uuid.uuid4() if len(empfaenger_liste) > 1 else None
    erstellt = [
        Nachricht.objects.create(
            sender=None, empfaenger=empfaenger, betreff=betreff, text=text, broadcast_gruppe=gruppe,
        )
        for empfaenger in empfaenger_liste
    ]
    for n in erstellt:
        send_immediate_notification_task(n.id)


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


def benachrichtige_admins_zugangsanfrage(
    name: str, email: str, telefon: str | None, region: str, liga, nachricht_html: str,
) -> int:
    """Issue #95 — System-Nachricht (sender=None) an alle aktiven Admins (`is_staff`), wenn jemand
    über die öffentliche Form Ligaleiter-Zugang anfragt. Gibt die Anzahl erzeugter Nachrichten zurück.

    Die Nachrichtenansicht rendert den Text als HTML (sanitisiert) — alle Einzeiler-Felder werden
    deshalb escapt, damit Nutzereingaben nicht als Formatierung/Links erscheinen. `nachricht_html`
    muss bereits mit nh3 bereinigt sein (ZugangAnfrageSchema). Best effort: Fehler werden geloggt
    (ohne personenbezogene Daten) und brechen die Anfrage nicht ab; kein Admin ist kein Fehler.
    """
    try:
        admins = list(User.objects.filter(is_staff=True, is_active=True))
        if not admins:
            logger.warning('Zugangsanfrage Ligaleiter eingegangen, aber kein aktiver Admin vorhanden')
            return 0

        e = html.escape
        text = (
            f'<p><strong>Name:</strong> {e(name)}<br>'
            f'<strong>E-Mail:</strong> {e(email)}<br>'
            f'<strong>Telefon:</strong> {e(telefon) if telefon else "-"}<br>'
            f'<strong>Region:</strong> {e(region)}<br>'
            f'<strong>Übergeordnete Liga:</strong> '
            f'{e(liga.name) if liga else "Keine übergeordnete Liga"}</p>'
            f'<p><strong>Nachricht:</strong></p>{nachricht_html}'
        )
        betreff = f'Anfrage Ligaleiter-Zugang: {name}'
        gruppe = uuid.uuid4() if len(admins) > 1 else None
        erstellt = [
            Nachricht.objects.create(
                sender=None, empfaenger=admin, betreff=betreff, text=text, broadcast_gruppe=gruppe,
            )
            for admin in admins
        ]
    except Exception:
        logger.exception('Zugangsanfrage Ligaleiter: Nachricht an Admins konnte nicht erzeugt werden')
        return 0

    for n in erstellt:
        try:
            send_immediate_notification_task(n.id)
        except Exception:
            logger.exception('Zugangsanfrage Ligaleiter: Benachrichtigung für Nachricht %s fehlgeschlagen', n.id)
    return len(erstellt)
