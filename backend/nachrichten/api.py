import uuid

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from ninja_jwt.authentication import JWTAuth

from vereinsverwaltung.utils import is_ausrichter, is_ligaleiter, is_sportleiter, ligaleiter_region_ids
from wettkampf.models import Veranstaltung

from .models import Nachricht
from .schemas import (
    BroadcastCreateSchema, BroadcastResponseSchema, EmpfaengerOptionSchema, NachrichtCreateSchema,
    NachrichtDetailSchema, NachrichtSchema, UngelesenAnzahlSchema,
)
from .tasks import send_immediate_notification_task
from .utils import kann_nachricht_senden_an, ligaleiter_optionen_fuer, sportleiter_der_veranstaltung

User = get_user_model()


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


def _empfaenger_optionen_fuer_ligaleiter(user) -> list:
    region_ids = ligaleiter_region_ids(user)
    return list(
        User.objects.filter(zugeordnete_vereine__region_id__in=region_ids)
        .filter(
            Q(groups__permissions__codename__in=['manage_own_verein', 'run_wettkampftag'])
            | Q(user_permissions__codename__in=['manage_own_verein', 'run_wettkampftag'])
        )
        .exclude(pk=user.pk)
        .distinct()
    )


@api_controller('/nachrichten', auth=JWTAuth(), tags=['Nachrichten'])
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
        return [{'id': u.id, 'username': u.username} for u in qs]

    @route.post('', response=NachrichtSchema)
    def create_nachricht(self, request, data: NachrichtCreateSchema):
        sender = request.user
        parent = None
        if data.parent_id is not None:
            parent = get_object_or_404(Nachricht, id=data.parent_id)
            if parent.sender_id != sender.id and parent.empfaenger_id != sender.id and not sender.is_staff:
                raise HttpError(403, 'Forbidden')

        if data.empfaenger_id == 'admins':
            empfaenger_liste = list(User.objects.filter(is_staff=True).exclude(pk=sender.pk))
            if not empfaenger_liste:
                raise HttpError(400, 'Kein Admin verfügbar')
            gruppe = uuid.uuid4()
            erstellt = [
                Nachricht.objects.create(
                    sender=sender, empfaenger=empfaenger, betreff=data.betreff, text=data.text,
                    parent=parent, broadcast_gruppe=gruppe,
                )
                for empfaenger in empfaenger_liste
            ]
            for n in erstellt:
                send_immediate_notification_task(n.id)
            return _nachricht_out(erstellt[0])

        empfaenger = get_object_or_404(User, id=data.empfaenger_id)
        if not kann_nachricht_senden_an(sender, empfaenger):
            raise HttpError(403, 'Forbidden')
        n = Nachricht.objects.create(
            sender=sender, empfaenger=empfaenger, betreff=data.betreff, text=data.text, parent=parent,
        )
        send_immediate_notification_task(n.id)
        return _nachricht_out(n)

    # Literal-Path-Route — muss vor `/{nachricht_id}` registriert werden (das generische
    # Pfad-Muster würde "broadcast" sonst fälschlich als nachricht_id matchen, siehe
    # bestehende Konvention in VeranstaltungController: list_sportjahre vor get_veranstaltung).
    @route.post('/broadcast', response=BroadcastResponseSchema)
    def create_broadcast(self, request, data: BroadcastCreateSchema):
        sender = request.user
        veranstaltung = get_object_or_404(Veranstaltung, id=data.veranstaltung_id)
        if not is_ligaleiter(sender) and not sender.is_staff:
            raise HttpError(403, 'Forbidden')
        liga_ids = set(sender.verwaltete_ligen.values_list('id', flat=True))
        if not sender.is_staff and veranstaltung.liga_id not in liga_ids:
            raise HttpError(403, 'Forbidden')

        empfaenger_liste = list(sportleiter_der_veranstaltung(veranstaltung).exclude(pk=sender.pk))
        gruppe = uuid.uuid4()
        erstellt = [
            Nachricht.objects.create(
                sender=sender, empfaenger=empfaenger, betreff=data.betreff, text=data.text,
                broadcast_gruppe=gruppe,
            )
            for empfaenger in empfaenger_liste
        ]
        for n in erstellt:
            send_immediate_notification_task(n.id)
        return {'anzahl': len(erstellt), 'broadcast_gruppe': str(gruppe)}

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
