import uuid
from typing import Literal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from vereinsverwaltung.models import Verein
from vereinsverwaltung.utils import (
    is_ausrichter, is_ligaleiter, is_sportleiter, ligaleiter_region_ids, verwaltete_liga_ids,
)
from wettkampf.models import Veranstaltung
from .models import Nachricht
from .schemas import (
    BroadcastCreateSchema, BroadcastResponseSchema, EmpfaengerOptionSchema, NachrichtCreateSchema,
    NachrichtDetailSchema, NachrichtSchema, UngelesenAnzahlSchema,
)
from .tasks import send_immediate_notification_task
from .utils import kann_nachricht_senden_an, ligaleiter_optionen_fuer, sportleiter_der_veranstaltung

User = get_user_model()

# ── Rate-Limiting (Security-Review, Fund #2: unbegrenzte Nachrichtenerstellung) ──────────────
# Pro User statt pro IP (Endpoint ist immer authentifiziert) — verhindert Inbox-Flooding
# (insb. via empfaenger_id='admins') und übermäßiges DB-Wachstum durch Massen-Erstellung.
_NACHRICHT_RATE_LIMIT = 30
_NACHRICHT_RATE_WINDOW = 3600  # 1 Stunde
_BROADCAST_RATE_LIMIT = 10
_BROADCAST_RATE_WINDOW = 3600  # 1 Stunde

# Vereinsrollen-Preset (Issue #122) — Permission-Codename je Zielrolle, analog zum bestehenden
# Muster in _empfaenger_optionen_fuer_ligaleiter.
_ROLLE_PERMISSION = {
    'sportleiter': 'manage_own_verein',
    'ausrichter': 'run_wettkampftag',
}


def _check_rate_limit(user, key_prefix: str, max_attempts: int, window_seconds: int, count: int = 1) -> None:
    """`count` erlaubt, einen Aufruf mit mehreren Empfängern (Issue #122: empfaenger_ids) als
    mehrere Budget-Einheiten zu zählen — sonst könnte ein einzelner Request mit vielen
    Empfängern das Nachrichtenvolumen-Limit umgehen."""
    key = f'{key_prefix}:{user.id}'
    if cache.get(key, 0) + count > max_attempts:
        raise HttpError(429, 'Zu viele Nachrichten. Bitte später erneut versuchen.')


def _record_sent(user, key_prefix: str, window_seconds: int, count: int = 1) -> None:
    key = f'{key_prefix}:{user.id}'
    try:
        cache.incr(key, count)
    except ValueError:
        cache.set(key, count, timeout=window_seconds)


def _empfaenger_option_out(u) -> dict:
    """Issue #144 — reichert eine Empfänger-Option um Vereinszuordnung und Rolle an, damit das
    Frontend `Username (Verein)` bzw. `Username (Ligaleiter)` anzeigen und nach Rolle filtern
    kann. Reihenfolge der Prüfung ist die Präzedenz, falls ein User mehrere Rollen-Permissions
    gleichzeitig hätte (in der Praxis nicht vorgesehen, aber nicht ausgeschlossen)."""
    if is_ligaleiter(u):
        rolle = 'ligaleiter'
    elif is_sportleiter(u):
        rolle = 'sportleiter'
    elif is_ausrichter(u):
        rolle = 'ausrichter'
    else:
        rolle = None
    return {
        'id': u.id,
        'username': u.username,
        'vereine': [v.name for v in u.zugeordnete_vereine.all()],
        'rolle': rolle,
    }


def _nachricht_out(n: Nachricht) -> dict:
    return {
        'id': n.id,
        'sender_id': n.sender_id,
        'sender_username': n.sender.username if n.sender else None,
        'empfaenger_id': n.empfaenger_id,
        'empfaenger_username': n.empfaenger.username if n.empfaenger else None,
        'betreff': n.betreff,
        'text': n.text,
        'parent_id': n.parent_id,
        'broadcast_gruppe': str(n.broadcast_gruppe) if n.broadcast_gruppe else None,
        'gelesen_am': n.gelesen_am,
        'erstellt_am': n.erstellt_am,
    }


def _collect_thread(root: Nachricht) -> list[Nachricht]:
    """Sammelt die gesamte Thread-Kette (Wurzel + alle Antworten, rekursiv über mehrere
    Antwort-Ebenen) chronologisch sortiert."""
    while root.parent_id:
        root = root.parent
    ids = [root.id]
    frontier = [root.id]
    while frontier:
        children = list(Nachricht.objects.filter(parent_id__in=frontier).values_list('id', flat=True))
        if not children:
            break
        ids.extend(children)
        frontier = children
    return list(
        Nachricht.objects.filter(id__in=ids)
        .select_related('sender', 'empfaenger')
        .order_by('erstellt_am')
    )


def _empfaenger_optionen_fuer_ligaleiter(user) -> QuerySet:
    region_ids = ligaleiter_region_ids(user)
    return (
        User.objects.filter(zugeordnete_vereine__region_id__in=region_ids)
        .filter(
            Q(groups__permissions__codename__in=['manage_own_verein', 'run_wettkampftag'])
            | Q(user_permissions__codename__in=['manage_own_verein', 'run_wettkampftag'])
        )
        .exclude(pk=user.pk)
        .distinct()
    )


def _erstelle_nachrichten_fuer(sender, empfaenger_liste: list, betreff: str, text: str) -> list[Nachricht]:
    """Gemeinsamer Fan-out-Baustein: eine Nachricht-Zeile pro Empfänger, mit geteilter
    `broadcast_gruppe` sobald mehr als ein Empfänger, je eine Sofort-Benachrichtigung enqueued.
    Wird von allen Mehrfach-Empfänger-Pfaden genutzt (Admin-Broadcast via `empfaenger_id=
    'admins'`, Veranstaltungs-Broadcast, Mehrfachempfänger `empfaenger_ids` — Issue #122)."""
    gruppe = uuid.uuid4() if len(empfaenger_liste) > 1 else None
    erstellt = [
        Nachricht.objects.create(
            sender=sender, empfaenger=empfaenger, betreff=betreff, text=text, broadcast_gruppe=gruppe,
        )
        for empfaenger in empfaenger_liste
    ]
    for n in erstellt:
        send_immediate_notification_task(n.id)
    return erstellt


@api_controller('/nachrichten', auth=RollenJWTAuth(), tags=['Nachrichten'])
class NachrichtController:

    @route.get('', response=list[NachrichtSchema])
    def list_nachrichten(self, request):
        user = request.user
        qs = Nachricht.objects.filter(Q(sender=user) | Q(empfaenger=user)).select_related('sender', 'empfaenger')
        return [_nachricht_out(n) for n in qs]

    @route.get('/ungelesen-anzahl', response=UngelesenAnzahlSchema)
    def ungelesen_anzahl(self, request):
        anzahl = Nachricht.objects.filter(empfaenger=request.user, gelesen_am__isnull=True).count()
        return {'anzahl': anzahl}

    @route.get('/empfaenger-optionen', response=list[EmpfaengerOptionSchema])
    def empfaenger_optionen(self, request):
        user = request.user
        if user.is_staff:
            qs = User.objects.exclude(pk=user.pk)
        elif is_ligaleiter(user):
            qs = _empfaenger_optionen_fuer_ligaleiter(user)
        elif is_sportleiter(user) or is_ausrichter(user):
            qs = ligaleiter_optionen_fuer(user)
        else:
            qs = User.objects.none()
        return [_empfaenger_option_out(u) for u in qs.prefetch_related('zugeordnete_vereine')]

    @route.post('', response=NachrichtSchema)
    def create_nachricht(self, request, data: NachrichtCreateSchema):
        sender = request.user
        _check_rate_limit(sender, 'nachricht_send', _NACHRICHT_RATE_LIMIT, _NACHRICHT_RATE_WINDOW)

        if data.parent_id is not None:
            parent = get_object_or_404(Nachricht, id=data.parent_id)
            if parent.sender_id != sender.id and parent.empfaenger_id != sender.id and not sender.is_staff:
                raise HttpError(403, 'Forbidden')
            # Empfänger einer Antwort wird IMMER serverseitig auf den Gegenpart der
            # Ursprungsnachricht festgelegt — data.empfaenger_id wird hier bewusst ignoriert
            # (auch der Sonderwert 'admins'). Sonst könnte ein Thread-Teilnehmer über eine
            # "Antwort" beliebige Dritte einschleusen, die dann automatisch den kompletten
            # bisherigen Thread zu sehen bekämen (Security-Review, Fund #1).
            gegenpart_id = parent.empfaenger_id if parent.sender_id == sender.id else parent.sender_id
            if gegenpart_id is None:
                raise HttpError(409, 'Ursprüngliche Nachricht hat keinen gültigen Gegenpart mehr')
            empfaenger = get_object_or_404(User, id=gegenpart_id)
            n = Nachricht.objects.create(
                sender=sender, empfaenger=empfaenger, betreff=data.betreff, text=data.text, parent=parent,
            )
            _record_sent(sender, 'nachricht_send', _NACHRICHT_RATE_WINDOW)
            send_immediate_notification_task(n.id)
            return _nachricht_out(n)

        if data.empfaenger_ids is not None:
            # Mehrfachempfänger (Issue #122) — nur Ligaleiter/Admin, Alles-oder-Nichts-Zustellung:
            # jede ID wird gegen die Berechtigungsmatrix geprüft, bevor überhaupt etwas erstellt
            # wird. Zählt N Budget-Einheiten statt 1, da die Empfängerliste frei wählbar ist
            # (anders als beim begrenzten Admin-/Veranstaltungs-Broadcast) — sonst könnte ein
            # einzelner Aufruf das Nachrichtenvolumen-Limit umgehen.
            if not (sender.is_staff or is_ligaleiter(sender)):
                raise HttpError(403, 'Forbidden')
            empfaenger_liste = list(User.objects.filter(id__in=data.empfaenger_ids))
            if len(empfaenger_liste) != len(data.empfaenger_ids):
                raise HttpError(404, 'Ein oder mehrere Empfänger wurden nicht gefunden')
            for empfaenger in empfaenger_liste:
                if not kann_nachricht_senden_an(sender, empfaenger):
                    raise HttpError(403, 'Forbidden')
            _check_rate_limit(
                sender, 'nachricht_send', _NACHRICHT_RATE_LIMIT, _NACHRICHT_RATE_WINDOW,
                count=len(empfaenger_liste),
            )
            erstellt = _erstelle_nachrichten_fuer(sender, empfaenger_liste, data.betreff, data.text)
            _record_sent(sender, 'nachricht_send', _NACHRICHT_RATE_WINDOW, count=len(empfaenger_liste))
            return _nachricht_out(erstellt[0])

        if data.empfaenger_id == 'admins':
            empfaenger_liste = list(User.objects.filter(is_staff=True).exclude(pk=sender.pk))
            if not empfaenger_liste:
                raise HttpError(400, 'Kein Admin verfügbar')
            erstellt = _erstelle_nachrichten_fuer(sender, empfaenger_liste, data.betreff, data.text)
            _record_sent(sender, 'nachricht_send', _NACHRICHT_RATE_WINDOW)
            return _nachricht_out(erstellt[0])

        empfaenger = get_object_or_404(User, id=data.empfaenger_id)
        if not kann_nachricht_senden_an(sender, empfaenger):
            raise HttpError(403, 'Forbidden')
        n = Nachricht.objects.create(
            sender=sender, empfaenger=empfaenger, betreff=data.betreff, text=data.text,
        )
        _record_sent(sender, 'nachricht_send', _NACHRICHT_RATE_WINDOW)
        send_immediate_notification_task(n.id)
        return _nachricht_out(n)

    # Literal-Path-Route — muss vor `/{nachricht_id}` registriert werden (das generische
    # Pfad-Muster würde "broadcast" sonst fälschlich als nachricht_id matchen, siehe
    # bestehende Konvention in VeranstaltungController: list_sportjahre vor get_veranstaltung).
    @route.post('/broadcast', response=BroadcastResponseSchema)
    def create_broadcast(self, request, data: BroadcastCreateSchema):
        sender = request.user
        _check_rate_limit(sender, 'nachricht_broadcast', _BROADCAST_RATE_LIMIT, _BROADCAST_RATE_WINDOW)
        veranstaltung = get_object_or_404(Veranstaltung, id=data.veranstaltung_id)
        if not is_ligaleiter(sender) and not sender.is_staff:
            raise HttpError(403, 'Forbidden')
        liga_ids = verwaltete_liga_ids(sender)
        if not sender.is_staff and veranstaltung.liga_id not in liga_ids:
            raise HttpError(403, 'Forbidden')

        empfaenger_liste = list(sportleiter_der_veranstaltung(veranstaltung).exclude(pk=sender.pk))
        erstellt = _erstelle_nachrichten_fuer(sender, empfaenger_liste, data.betreff, data.text)
        _record_sent(sender, 'nachricht_broadcast', _BROADCAST_RATE_WINDOW)
        gruppe = erstellt[0].broadcast_gruppe if erstellt else None
        return {'anzahl': len(erstellt), 'broadcast_gruppe': str(gruppe) if gruppe else ''}

    # Literal-Path-Route — muss vor `/{nachricht_id}` registriert werden (Issue #122, gleiche
    # Konvention wie oben bei /broadcast).
    @route.get('/verein-empfaenger', response=list[EmpfaengerOptionSchema])
    def verein_empfaenger(self, request, verein_id: int, rolle: Literal['sportleiter', 'ausrichter']):
        sender = request.user
        if not (sender.is_staff or is_ligaleiter(sender)):
            raise HttpError(403, 'Forbidden')
        verein = get_object_or_404(Verein, id=verein_id)
        if not sender.is_staff and verein.region_id not in ligaleiter_region_ids(sender):
            raise HttpError(403, 'Forbidden')
        codename = _ROLLE_PERMISSION[rolle]
        qs = verein.mitarbeiter.filter(
            Q(groups__permissions__codename=codename) | Q(user_permissions__codename=codename)
        ).exclude(pk=sender.pk).distinct()
        return [_empfaenger_option_out(u) for u in qs.prefetch_related('zugeordnete_vereine')]

    @route.get('/{nachricht_id}', response=NachrichtDetailSchema)
    def get_nachricht(self, request, nachricht_id: int):
        user = request.user
        n = get_object_or_404(Nachricht.objects.select_related('sender', 'empfaenger'), id=nachricht_id)
        if n.sender_id != user.id and n.empfaenger_id != user.id and not user.is_staff:
            raise HttpError(403, 'Forbidden')
        thread = _collect_thread(n)
        data = _nachricht_out(n)
        data['thread'] = [_nachricht_out(t) for t in thread]
        data['broadcast_anzahl'] = (
            Nachricht.objects.filter(broadcast_gruppe=n.broadcast_gruppe).exclude(pk=n.pk).count()
            if n.broadcast_gruppe else 0
        )
        return data

    @route.patch('/{nachricht_id}/gelesen', response=NachrichtSchema)
    def markiere_gelesen(self, request, nachricht_id: int):
        from django.utils import timezone

        n = get_object_or_404(Nachricht.objects.select_related('sender', 'empfaenger'), id=nachricht_id)
        if n.empfaenger_id != request.user.id:
            raise HttpError(403, 'Forbidden')
        if n.gelesen_am is None:
            n.gelesen_am = timezone.now()
            n.save()
        return _nachricht_out(n)
