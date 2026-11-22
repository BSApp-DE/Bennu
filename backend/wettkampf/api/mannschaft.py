import logging
from datetime import date as _date, timedelta

from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404
from ninja import File
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from nachrichten.utils import benachrichtige_ligaleiter_nachmeldung
from vereinsverwaltung.models import Verein, Vereinsmitglied
from vereinsverwaltung.utils import (
    ausrichter_verein_ids, ausrichter_wettkampftag_kwargs, is_ausrichter, is_ligaleiter, is_sportleiter,
    ligaleiter_region_ids, sportleiter_verein_ids, verwaltete_liga_ids,
)
from ._constants import _PDFME_DOKUMENTE
from ._helpers import _can, _verify_raster_image
from .druckvorlage import _lizenzen_druckdaten, _rueckennummern_druckdaten
from ..models import Disziplin, Liga, Mannschaft, Mannschaftsmitglied, Veranstaltung, Wettkampftag
from ..schemas import (
    AssignMannschaftSchema, LineupCompareIn, LineupCompareOut, CreateMannschaftSchema, CreateMannschaftsmitgliedSchema,
    MannschaftSchema, MannschaftsmitgliedSchema, UebernehmeSchuetzenSchema, UpdateMannschaftSchema,
    UpdateMannschaftsmitgliedSchema,
)


logger = logging.getLogger(__name__)


def _verein_scope_ok(user, verein, *, rolle_erforderlich: bool = False) -> bool:
    """Issues #117/#119 — Vereins-Scope für Mannschafts-Schreibpfade. Die Rollen-Scopes sind
    additiv (ODER): Ligaleiter → Region, Sportleiter → eigener Verein. Staff darf immer. Ohne
    Ligaleiter-/Sportleiter-Rolle gibt es keinen Vereins-Scope (reine Permission-Nutzer wie bisher
    erlaubt), außer `rolle_erforderlich=True` — dann ist der Zugriff nur mit einer dieser Rollen
    möglich (ein reiner Ausrichter darf z.B. keine Kader ersetzen)."""
    if user.is_staff:
        return True
    checks: list[bool] = []
    if is_ligaleiter(user):
        checks.append(verein.region_id in ligaleiter_region_ids(user))
    if is_sportleiter(user):
        checks.append(verein.id in sportleiter_verein_ids(user))
    if not checks:
        return not rolle_erforderlich
    return any(checks)


def _get_liga_levels() -> dict[int, int]:
    parents = {l.id: l.uebergeordnete_liga_id for l in Liga.objects.only('id', 'uebergeordnete_liga_id')}
    levels: dict[int, int] = {}
    for liga_id in parents:
        level = 0
        current = liga_id
        seen: set[int] = set()
        while parents.get(current) is not None and current not in seen:
            seen.add(current)
            current = parents[current]  # type: ignore[assignment]
            level += 1
        levels[liga_id] = level
    return levels


def _region_subtree(root_id: int) -> set[int]:
    from vereinsverwaltung.models import Region
    all_ids = {root_id}
    queue = [root_id]
    while queue:
        children = list(
            Region.objects.filter(region_uebergeordnet_id__in=queue).values_list('id', flat=True)
        )
        new = [c for c in children if c not in all_ids]
        all_ids.update(new)
        queue = new
    return all_ids


def _renumber(verein_id: int, sportjahr: int) -> None:
    """Nummeriert Mannschaften eines Vereins/Sportjahres neu — getrennt je Disziplin.

    Manuell fixierte Nummern (nummer_fixiert=True) werden nicht verändert und für die
    automatische Vergabe innerhalb ihrer Disziplin-Gruppe reserviert (übersprungen).
    Pool-Mannschaften (noch keiner Veranstaltung zugeordnet) haben noch keine Disziplin
    und bilden eine eigene Gruppe.
    """
    levels = _get_liga_levels()
    teams = list(
        Mannschaft.objects.filter(verein_id=verein_id, sportjahr=sportjahr)
        .select_related('veranstaltung__liga')
    )

    groups: dict[int | None, list[Mannschaft]] = {}
    for m in teams:
        disziplin_id = m.veranstaltung.liga.disziplin_id if m.veranstaltung_id else m.disziplin_id
        groups.setdefault(disziplin_id, []).append(m)

    for group in groups.values():
        fixed_numbers = {m.nummer for m in group if m.nummer_fixiert}

        assigned = [m for m in group if m.veranstaltung_id and not m.nummer_fixiert]
        assigned.sort(key=lambda m: levels.get(m.veranstaltung.liga_id, 999))

        pool = [m for m in group if not m.veranstaltung_id and not m.nummer_fixiert]
        pool.sort(key=lambda m: m.id)

        candidate = 1
        for m in assigned + pool:
            while candidate in fixed_numbers:
                candidate += 1
            Mannschaft.objects.filter(id=m.id).update(nummer=candidate)
            candidate += 1


def _nummer_doppelt_ids(verein_id: int, sportjahr: int) -> set[int]:
    """IDs der Mannschaften, deren Nummer innerhalb ihrer Disziplin-Gruppe mehrfach vorkommt."""
    teams = list(
        Mannschaft.objects.filter(verein_id=verein_id, sportjahr=sportjahr)
        .select_related('veranstaltung__liga')
    )
    groups: dict[int | None, list[Mannschaft]] = {}
    for m in teams:
        disziplin_id = m.veranstaltung.liga.disziplin_id if m.veranstaltung_id else m.disziplin_id
        groups.setdefault(disziplin_id, []).append(m)

    doppelt: set[int] = set()
    for group in groups.values():
        counts: dict[int, int] = {}
        for m in group:
            counts[m.nummer] = counts.get(m.nummer, 0) + 1
        doppelt.update(m.id for m in group if counts[m.nummer] > 1)
    return doppelt


def _mannschaft_out(m: Mannschaft, doppelt_ids: set[int] | None = None) -> dict:
    if doppelt_ids is None:
        doppelt_ids = _nummer_doppelt_ids(m.verein_id, m.sportjahr)
    return {
        'id': m.id,
        'club_id': m.verein_id,
        'club_name': m.verein.name,
        'sport_year': m.sportjahr,
        'number': m.nummer,
        'event_id': m.veranstaltung_id,
        'event_name': m.veranstaltung.name if m.veranstaltung else None,
        'event_phase': m.veranstaltung.phase if m.veranstaltung else None,
        'league_id': m.veranstaltung.liga_id if m.veranstaltung else None,
        'league_name': m.veranstaltung.liga.name if m.veranstaltung else None,
        'discipline_id': m.disziplin_id,
        'discipline_name': m.disziplin.name if m.disziplin else None,
        'members_count': getattr(m, 'mitglieder_count', None) or m.mitglieder.count(),
        'start_position': m.startposition,
        'number_pinned': m.nummer_fixiert,
        'number_duplicate': m.id in doppelt_ids,
        'description': m.beschreibung,
        'photo_url': m.foto.url if m.foto else None,
    }


def _mitglied_out(mm: Mannschaftsmitglied) -> dict:
    vm = mm.vereinsmitglied
    return {
        'id': mm.id,
        'team_id': mm.mannschaft_id,
        'member_id': mm.vereinsmitglied_id,
        'member_name': f'{vm.vorname} {vm.nachname}',
        'back_number': mm.rueckennummer,
    }


@api_controller('/mannschaften', auth=RollenJWTAuth(), tags=['Mannschaften'])
class MannschaftController:

    @route.get('', response=list[MannschaftSchema])
    def list_mannschaften(
            self, request,
            club_id: int | None = None,
            sport_year: int | None = None,
            event_id: int | None = None,
            pool: bool = False,
    ):
        verein_id, sportjahr, veranstaltung_id = club_id, sport_year, event_id
        if not _can(request.user, 'wettkampf.view_mannschaft'):
            raise HttpError(403, 'Forbidden')
        qs = Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin').annotate(
            mitglieder_count=Count('mitglieder')
        )
        if verein_id:
            qs = qs.filter(verein_id=verein_id)
        if sportjahr:
            qs = qs.filter(sportjahr=sportjahr)
        if pool:
            qs = qs.filter(veranstaltung__isnull=True)
            if veranstaltung_id:
                v = get_object_or_404(Veranstaltung.objects.select_related('liga__region'), id=veranstaltung_id)
                region_ids = _region_subtree(v.liga.region_id)
                qs = qs.filter(verein__region_id__in=region_ids)
                # Issue #62 — nur zur Disziplin der Ziel-Liga passende (oder noch undefinierte,
                # historische) Pool-Mannschaften anbieten; disziplinfremde würden beim Zuweisen
                # ohnehin mit 409 abgelehnt.
                qs = qs.filter(Q(disziplin_id=v.liga.disziplin_id) | Q(disziplin_id__isnull=True))
        elif veranstaltung_id:
            qs = qs.filter(veranstaltung_id=veranstaltung_id)

        # Issue #31 — IDOR-Fix: ohne veranstaltung_id-Kontext (auch pool=True ohne
        # veranstaltung_id) griff bisher gar kein Rollen-Scoping — jeder mit
        # view_mannschaft konnte durch Weglassen/Ändern von verein_id alle Mannschaften
        # aller Vereine sehen. Mit veranstaltung_id bleibt der Zugriff bewusst offen
        # (fachlich öffentlicher Veranstaltungs-Kader, siehe public_api-Äquivalent).
        if not veranstaltung_id and not request.user.is_staff:
            if is_sportleiter(request.user):
                erlaubte_vereine = sportleiter_verein_ids(request.user)
                if verein_id and verein_id not in erlaubte_vereine:
                    raise HttpError(403, 'Forbidden')
                qs = qs.filter(verein_id__in=erlaubte_vereine)
            elif is_ligaleiter(request.user):
                erlaubte_regionen = ligaleiter_region_ids(request.user)
                if verein_id:
                    verein = get_object_or_404(Verein, id=verein_id)
                    if verein.region_id not in erlaubte_regionen:
                        raise HttpError(403, 'Forbidden')
                qs = qs.filter(verein__region_id__in=erlaubte_regionen)
            elif is_ausrichter(request.user):
                erlaubte_vereine = ausrichter_verein_ids(request.user)
                if verein_id and verein_id not in erlaubte_vereine:
                    raise HttpError(403, 'Forbidden')
                qs = qs.filter(verein_id__in=erlaubte_vereine)

        teams = list(qs)
        doppelt_cache: dict[tuple[int, int], set[int]] = {}
        for m in teams:
            key = (m.verein_id, m.sportjahr)
            if key not in doppelt_cache:
                doppelt_cache[key] = _nummer_doppelt_ids(*key)
        return [_mannschaft_out(m, doppelt_cache[(m.verein_id, m.sportjahr)]) for m in teams]

    @route.get('/{mannschaft_id}', response=MannschaftSchema)
    def get_mannschaft(self, request, mannschaft_id: int):
        if not _can(request.user, 'wettkampf.view_mannschaft'):
            raise HttpError(403, 'Forbidden')
        qs = Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin').annotate(
            mitglieder_count=Count('mitglieder')
        )
        if is_ligaleiter(request.user):
            # Pool-Mannschaften (veranstaltung=NULL) greifen nur über das Region-Scoping.
            qs = qs.filter(
                Q(veranstaltung__liga_id__in=verwaltete_liga_ids(request.user))
                | Q(verein__region_id__in=ligaleiter_region_ids(request.user))
            )
        elif is_sportleiter(request.user):
            qs = qs.filter(verein_id__in=sportleiter_verein_ids(request.user))
        m = get_object_or_404(qs, id=mannschaft_id)
        return _mannschaft_out(m)

    @route.patch('/{mannschaft_id}', response=MannschaftSchema)
    def update_mannschaft(self, request, mannschaft_id: int, data: UpdateMannschaftSchema):
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin'),
            id=mannschaft_id,
        )
        if is_ligaleiter(request.user) and m.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and m.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        fields = data.model_fields_set
        setzliste_fields = {'start_position', 'number', 'number_pinned'}
        if fields & setzliste_fields and m.veranstaltung and m.veranstaltung.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Setzliste nur in Phase Geplant änderbar')
        m.startposition = data.start_position
        update_fields = ['startposition']
        if 'number' in fields and data.number is not None:
            m.nummer = data.number
            m.nummer_fixiert = True
            update_fields += ['nummer', 'nummer_fixiert']
        if 'number_pinned' in fields and data.number_pinned is not None:
            m.nummer_fixiert = data.number_pinned
            if 'nummer_fixiert' not in update_fields:
                update_fields.append('nummer_fixiert')
        if 'description' in fields and data.description is not None:
            m.beschreibung = data.description
            update_fields.append('beschreibung')
        m.save(update_fields=update_fields)
        _renumber(m.verein_id, m.sportjahr)
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin')
            .annotate(mitglieder_count=Count('mitglieder'))
            .get(id=m.id)
        )

    @route.post('', response=MannschaftSchema)
    def create_mannschaft(self, request, data: CreateMannschaftSchema):
        if not _can(request.user, 'wettkampf.add_mannschaft'):
            raise HttpError(403, 'Forbidden')
        verein = get_object_or_404(Verein, id=data.club_id)
        if not _verein_scope_ok(request.user, verein):
            raise HttpError(403, 'Forbidden')
        disziplin = get_object_or_404(Disziplin, id=data.discipline_id)
        existing = Mannschaft.objects.filter(verein=verein, sportjahr=data.sport_year).count()
        m = Mannschaft.objects.create(
            verein=verein, sportjahr=data.sport_year, nummer=existing + 1, disziplin=disziplin
        )
        _renumber(verein.id, data.sport_year)
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin').annotate(
                mitglieder_count=Count('mitglieder')
            ).get(id=m.id)
        )

    @route.post('/{mannschaft_id}/aufstellungsvergleich', response=LineupCompareOut)
    def compare_lineups(self, request, mannschaft_id: int, data: LineupCompareIn):
        """Aufstellungsvergleich (#198): rein lesend, nichts wird gespeichert. Exakte Faltung der
        Pfeilverteilungen (kein Zufall) + Matchmodell #191."""
        from ..match_model import match_outcome, ring_distribution, team_set_sums
        from ..public_api import FORECAST_MIN_SETS, _convolve, _satzchance_distributions

        team = get_object_or_404(Mannschaft.objects.select_related('verein'), id=mannschaft_id)
        user = request.user
        if not (user.is_staff or (
            is_sportleiter(user) and team.verein_id in sportleiter_verein_ids(user)
        )):
            raise HttpError(403, 'Forbidden')

        wanted = {mid for variant in data.variants for mid in variant}
        kader = {
            mm.id: mm.vereinsmitglied_id
            for mm in Mannschaftsmitglied.objects.filter(mannschaft=team, id__in=wanted)
        }
        if set(kader) != wanted:
            raise HttpError(400, 'Alle Schützen müssen zum Kader dieser Mannschaft gehören.')

        opponent = None
        if data.opponent_id is not None:
            if data.opponent_id == team.id:
                raise HttpError(400, 'Die Mannschaft kann nicht gegen sich selbst antreten.')
            if not team.veranstaltung_id:
                raise HttpError(400, 'Gegner nur innerhalb derselben Veranstaltung möglich.')
            opponent = get_object_or_404(
                Mannschaft, id=data.opponent_id, veranstaltung_id=team.veranstaltung_id,
            )

        members = set(kader.values())
        if team.veranstaltung_id:
            per_member, pool_loader = _satzchance_distributions(team.veranstaltung_id, members)
        else:
            per_member, pool_loader = {m: None for m in members}, (lambda: None)
        pool_cell: list = []

        def pool():
            if not pool_cell:
                pool_cell.append(pool_loader())
            return pool_cell[0]

        opp_dist = None
        opp_enough = None
        if opponent is not None:
            opp_sums = team_set_sums([opponent.id])[opponent.id]
            opp_enough = len(opp_sums) >= FORECAST_MIN_SETS
            if opp_enough:
                opp_dist = ring_distribution(opp_sums)

        variants = []
        for variant in data.variants:
            dist = [1.0]
            kinds: set[str] = set()
            for mid in variant:
                pmf = per_member[kader[mid]]
                if pmf is None:
                    pmf = pool()
                    kinds.add('season')
                else:
                    kinds.add('shooters')
                if pmf is None:
                    raise HttpError(409, 'Nicht genug Ringdaten für diese Schützen.')
                dist = _convolve(_convolve(dist, pmf), pmf)
            mean = sum(x * p for x, p in enumerate(dist))
            std = sum((x - mean) ** 2 * p for x, p in enumerate(dist)) ** 0.5
            entry = {
                'member_ids': list(variant),
                'set_average': round(mean, 2),
                'set_std_dev': round(std, 2),
                'data_basis': 'mixed' if len(kinds) > 1 else kinds.pop(),
                'chances': None,
                'expected_set_points': None,
            }
            if opp_dist is not None:
                res = match_outcome(dist, opp_dist)
                win_p, loss_p = round(res['win'] * 100, 1), round(res['loss'] * 100, 1)
                entry['chances'] = {
                    'win': win_p, 'loss': loss_p,
                    'draw': max(0.0, round(100 - win_p - loss_p, 1)),
                }
                entry['expected_set_points'] = {
                    'team': round(sum(a * p for (a, _), p in res['finals'].items()), 2),
                    'opponent': round(sum(b * p for (_, b), p in res['finals'].items()), 2),
                }
            variants.append(entry)

        def score(i):
            v = variants[i]
            if v['chances'] is not None:
                return (v['chances']['win'], v['chances']['draw'], v['set_average'])
            return (v['set_average'],)

        best = max(range(len(variants)), key=lambda i: (score(i), -i))
        return {
            'team_id': team.id,
            'opponent_id': opponent.id if opponent else None,
            'variants': variants,
            'best_variant': best,
            'opponent_enough_data': opp_enough,
        }

    @route.get('/{mannschaft_id}/druckdaten/{dokument_typ}', response=list[dict])
    def get_mannschaft_druckdaten(self, request, mannschaft_id: int, dokument_typ: str):
        """Generischer PDFme-Merge-Daten-Endpoint, mannschafts-scoped (Gegenstück zu
        DruckdatenScaffoldController für Wettkampftag-weite Dokumente)."""
        if dokument_typ not in _PDFME_DOKUMENTE:
            raise HttpError(400, f'Dokumenttyp noch nicht migriert. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        mann = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin')
            .prefetch_related('mitglieder__vereinsmitglied', 'veranstaltung__wettkampftage'),
            id=mannschaft_id,
        )
        if is_sportleiter(request.user) and mann.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if dokument_typ == 'rueckennummern':
            liga = mann.veranstaltung.liga if mann.veranstaltung else None
            return _rueckennummern_druckdaten(liga, mann.sportjahr, [mann])
        if dokument_typ == 'lizenzen':
            if not mann.veranstaltung:
                raise HttpError(409, 'Mannschaft ist keiner Veranstaltung zugeordnet')
            return _lizenzen_druckdaten(mann.veranstaltung.liga, mann.veranstaltung, [mann])
        # WP3-WP9 (#76-#82): je einen weiteren Zweig ergänzen (sofern für Mannschaften relevant).
        raise HttpError(400, f'Unbekanntes Dokument. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')

    @route.delete('/{mannschaft_id}', response={204: None})
    def delete_mannschaft(self, request, mannschaft_id: int):
        if not _can(request.user, 'wettkampf.delete_mannschaft'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(Mannschaft.objects.select_related('veranstaltung', 'verein'), id=mannschaft_id)
        if is_ligaleiter(request.user) and m.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and m.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if m.veranstaltung and m.veranstaltung.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Nur in Phase Geplant löschbar')
        verein_id, sportjahr = m.verein_id, m.sportjahr
        m.delete()
        _renumber(verein_id, sportjahr)
        return 204, None

    @route.post('/{mannschaft_id}/assign', response=MannschaftSchema)
    def assign_mannschaft(self, request, mannschaft_id: int, data: AssignMannschaftSchema):
        m = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin'),
            id=mannschaft_id,
        )
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=data.event_id)
        is_own = v.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_mannschaft') and not is_own:
            raise HttpError(403, 'Forbidden')
        # Issue #117 — zusätzlich Vereins-Scope der (Quell-)Mannschaft; Ligaleiter der Ziel-Liga
        # dürfen weiterhin Mannschaften in ihre eigene Veranstaltung melden.
        # Ist die Mannschaft bereits in einer Veranstaltung einer FREMDEN Liga gemeldet, genügt die
        # Zuständigkeit für die Ziel-Liga nicht — dann ist nur der Vereins-Sportleiter (oder Staff)
        # berechtigt, sie von dort wegzuziehen.
        quelle_fremd = bool(
            m.veranstaltung_id and m.veranstaltung_id != v.id
            and m.veranstaltung.liga_id not in verwaltete_liga_ids(request.user)
        )
        if quelle_fremd and not request.user.is_staff:
            if not (is_sportleiter(request.user) and m.verein_id in sportleiter_verein_ids(request.user)):
                raise HttpError(403, 'Forbidden')
        elif not (is_own and not request.user.is_staff and is_ligaleiter(request.user)) \
                and not _verein_scope_ok(request.user, m.verein):
            raise HttpError(403, 'Forbidden')
        if m.veranstaltung_id and m.veranstaltung.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Wechsel aus einer laufenden oder abgeschlossenen Veranstaltung nicht möglich')
        if v.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Nur in Phase Geplant anmeldbar')
        if m.sportjahr != v.sportjahr:
            raise HttpError(409, f'Sportjahr stimmt nicht überein ({m.sportjahr} ≠ {v.sportjahr})')
        if m.disziplin_id and m.disziplin_id != v.liga.disziplin_id:
            raise HttpError(409, 'Wettkampfklasse der Mannschaft passt nicht zur Disziplin der Liga')
        # Kapazitätsprüfung + Zuordnung atomar, Veranstaltung gesperrt: parallele Zuordnungen
        # dürfen die Ligagröße nicht überschreiten.
        with transaction.atomic():
            Veranstaltung.objects.select_for_update().get(id=v.id)
            if Mannschaft.objects.filter(veranstaltung=v).exclude(id=m.id).count() >= v.groesse:
                raise HttpError(409, f'Veranstaltung ist voll ({v.groesse} Teams)')
            m.veranstaltung = v
            m.save()
            _renumber(m.verein_id, m.sportjahr)
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin').annotate(
                mitglieder_count=Count('mitglieder')
            ).get(id=m.id)
        )

    @route.post('/{ziel_mannschaft_id}/uebernehme-schuetzen', response=MannschaftSchema)
    def uebernehme_schuetzen(self, request, ziel_mannschaft_id: int, data: UebernehmeSchuetzenSchema):
        """Übernimmt Schützen+Rückennummern 1:1 aus einer Quell-Mannschaft desselben Vereins
        (Issue #117) — z.B. KO-Runde muss dieselbe Besetzung wie die vorangehende Gruppenphase
        haben, da Rückennummer-Karten bereits gedruckt sind."""
        if not _can(request.user, 'wettkampf.add_mannschaftsmitglied'):
            raise HttpError(403, 'Forbidden')
        ziel = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin'), id=ziel_mannschaft_id
        )
        quelle = get_object_or_404(Mannschaft.objects.select_related('verein'), id=data.source_team_id)
        # Issue #119 — Kaderersetzung ist eine Verwaltungsoperation: nur Ligaleiter (Region) bzw.
        # Sportleiter (eigener Verein) bzw. Staff; ein reiner Ausrichter darf das nicht.
        if not _verein_scope_ok(request.user, ziel.verein, rolle_erforderlich=True):
            raise HttpError(403, 'Forbidden')
        if quelle.verein_id != ziel.verein_id:
            raise HttpError(400, 'Quell- und Zielmannschaft gehören zu unterschiedlichen Vereinen')
        if quelle.id == ziel.id:
            raise HttpError(400, 'Quelle und Ziel dürfen nicht identisch sein')
        if ziel.veranstaltung_id and ziel.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Kader einer abgeschlossenen Veranstaltung kann nicht mehr geändert werden')

        try:
            with transaction.atomic():
                Mannschaftsmitglied.objects.filter(mannschaft=ziel).delete()
                Mannschaftsmitglied.objects.bulk_create([
                    Mannschaftsmitglied(
                        mannschaft=ziel, vereinsmitglied=mm.vereinsmitglied, rueckennummer=mm.rueckennummer,
                    )
                    for mm in Mannschaftsmitglied.objects.filter(mannschaft=quelle)
                ])
        except ProtectedError:
            raise HttpError(409, 'Kader kann nicht ersetzt werden, da bereits Ergebnisse erfasst wurden')
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin')
            .annotate(mitglieder_count=Count('mitglieder'))
            .get(id=ziel.id)
        )

    @route.post('/{mannschaft_id}/unassign', response=MannschaftSchema)
    def unassign_mannschaft(self, request, mannschaft_id: int):
        m = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung'),
            id=mannschaft_id,
        )
        # Issue #117 — der Vereins-Scope gilt auch für Pool-Mannschaften (ohne Veranstaltung).
        is_own = bool(m.veranstaltung) and m.veranstaltung.liga_id in verwaltete_liga_ids(request.user)
        if not request.user.is_staff and not request.user.has_perm('wettkampf.change_mannschaft') and not is_own:
            raise HttpError(403, 'Forbidden')
        if not (is_own and not request.user.is_staff and is_ligaleiter(request.user)) \
                and not _verein_scope_ok(request.user, m.verein):
            raise HttpError(403, 'Forbidden')
        if m.veranstaltung:
            if m.veranstaltung.phase != Veranstaltung.Phase.GEPLANT:
                raise HttpError(409, 'Nur in Phase Geplant abmeldbar')
        verein_id, sportjahr = m.verein_id, m.sportjahr
        m.veranstaltung = None
        m.save()
        _renumber(verein_id, sportjahr)
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin').annotate(
                mitglieder_count=Count('mitglieder')
            ).get(id=m.id)
        )

    @route.get('/{mannschaft_id}/mitglieder', response=list[MannschaftsmitgliedSchema])
    def list_mitglieder(self, request, mannschaft_id: int):
        if not _can(request.user, 'wettkampf.view_mannschaft'):
            raise HttpError(403, 'Forbidden')
        get_object_or_404(Mannschaft, id=mannschaft_id)
        qs = Mannschaftsmitglied.objects.select_related('vereinsmitglied').filter(
            mannschaft_id=mannschaft_id
        )
        return [_mitglied_out(mm) for mm in qs]

    @route.patch('/{mannschaft_id}/foto', response=MannschaftSchema)
    def upload_foto(self, request, mannschaft_id: int, foto: UploadedFile = File(...)):
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin'), id=mannschaft_id)
        if is_ligaleiter(request.user) and m.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and m.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        allowed = {'image/jpeg', 'image/png', 'image/webp'}
        if foto.content_type not in allowed:
            raise HttpError(400, 'Ungültiges Dateiformat. Erlaubt: JPG, PNG, WebP')
        if foto.size > 2 * 1024 * 1024:
            raise HttpError(400, 'Foto darf maximal 2 MB groß sein')
        # Issue #25: gemeinsamer Verify+Endungs-Normalisierungs-Helper statt reinem
        # PIL-Verify — verhindert, dass eine als Bild getarnte Datei unter ihrer
        # Original-Endung (z.B. .html) gespeichert wird.
        foto = _verify_raster_image(foto)
        if m.foto:
            m.foto.delete(save=False)
        m.foto = foto
        m.save(update_fields=['foto'])
        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin')
            .annotate(mitglieder_count=Count('mitglieder'))
            .get(id=m.id)
        )

    @route.delete('/{mannschaft_id}/foto', response={204: None})
    def delete_foto(self, request, mannschaft_id: int):
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin'), id=mannschaft_id)
        if is_ligaleiter(request.user) and m.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and m.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if m.foto:
            m.foto.delete(save=False)
            m.foto = None
            m.save(update_fields=['foto'])
        return 204, None

    @route.post('/{mannschaft_id}/mitglieder', response=MannschaftsmitgliedSchema)
    def add_mitglied(self, request, mannschaft_id: int, data: CreateMannschaftsmitgliedSchema):
        if not (_can(request.user, 'wettkampf.change_mannschaft') or _can(request.user,
                                                                          'wettkampf.add_mannschaftsmitglied')):
            raise HttpError(403, 'Forbidden')
        m = get_object_or_404(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga', 'disziplin'), id=mannschaft_id
        )
        if m.veranstaltung and m.veranstaltung.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            raise HttpError(409, 'Nachmeldung nach Abschluss der Veranstaltung nicht möglich')
        # Scoping-Checks sind additiv (OR): ein User mit mehreren Rollen (z.B. Sportleiter +
        # Ausrichter) darf nachmelden, sobald IRGENDEINE seiner Rollen den Zugriff erlaubt.
        # Analog zu create_mitglied (Issue #136) — vorher blockte das Ausrichter-Zeitfenster
        # einen Sportleiter bei der Nachmeldung für seine eigene Mannschaft.
        role_checks: list[bool] = []
        role_messages: list[str] = []
        if is_ligaleiter(request.user):
            ok = m.verein.region_id in ligaleiter_region_ids(request.user)
            role_checks.append(ok)
            if not ok:
                role_messages.append('Forbidden')
        if is_sportleiter(request.user):
            ok = m.verein_id in sportleiter_verein_ids(request.user)
            role_checks.append(ok)
            if not ok:
                role_messages.append('Forbidden')
        if is_ausrichter(request.user) and not request.user.has_perm('wettkampf.change_wettkampftag'):
            today = _date.today()
            # Issue #119 — Pool-Mannschaft (ohne Veranstaltung) hat keinen berechtigten Wettkampftag:
            # für die Ausrichter-Rolle immer abgelehnt (additive Rollen bleiben unberührt).
            ok = bool(m.veranstaltung) and Wettkampftag.objects.filter(
                veranstaltung=m.veranstaltung,
                **ausrichter_wettkampftag_kwargs(request.user),
                datum__gte=today - timedelta(days=1),
                datum__lte=today + timedelta(days=1),
            ).exists()
            role_checks.append(ok)
            if not ok:
                role_messages.append('Nachmeldungen nur am Wettkampftag (±1 Tag) möglich')
        if role_checks and not any(role_checks):
            raise HttpError(403, role_messages[0] if len(role_messages) == 1 else 'Forbidden')
        vm = get_object_or_404(Vereinsmitglied, id=data.member_id, verein=m.verein)
        if Mannschaftsmitglied.objects.filter(mannschaft=m, vereinsmitglied=vm).exists():
            raise HttpError(409, 'Mitglied bereits in der Mannschaft')
        mm = Mannschaftsmitglied.objects.create(
            mannschaft=m, vereinsmitglied=vm, rueckennummer=data.back_number
        )
        # Issue #34 — Ligaleiter der zuständigen Liga automatisch informieren, wenn während
        # der laufenden Saison nachgemeldet wird (Sportleiter-Seite oder Ausrichter-Modal,
        # beide laufen über diesen Endpoint). Best effort: ein Fehler hier darf die bereits
        # erfolgreiche Nachmeldung nicht scheitern lassen.
        if m.veranstaltung and m.veranstaltung.phase == Veranstaltung.Phase.LAUFEND:
            try:
                benachrichtige_ligaleiter_nachmeldung(m, vm, request.user)
            except Exception:
                logger.exception('Ligaleiter-Benachrichtigung bei Nachmeldung fehlgeschlagen (mannschaft_id=%s)', m.id)
        return _mitglied_out(
            Mannschaftsmitglied.objects.select_related('vereinsmitglied').get(id=mm.id)
        )


@api_controller('/mannschaftsmitglieder', auth=RollenJWTAuth(), tags=['Mannschaftsmitglieder'])
class MannschaftsmitgliedController:

    @route.patch('/{mm_id}', response=MannschaftsmitgliedSchema)
    def update_mitglied(self, request, mm_id: int, data: UpdateMannschaftsmitgliedSchema):
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        mm = get_object_or_404(
            Mannschaftsmitglied.objects.select_related(
                'mannschaft__veranstaltung', 'mannschaft__verein', 'vereinsmitglied'
            ),
            id=mm_id,
        )
        if is_ligaleiter(request.user) and mm.mannschaft.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and mm.mannschaft.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if mm.mannschaft.veranstaltung and mm.mannschaft.veranstaltung.phase >= Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Mannschaftsaufstellung nur in Phase Geplant bearbeitbar')
        if 'back_number' in data.model_fields_set:
            mm.rueckennummer = data.back_number
        mm.save()
        return _mitglied_out(mm)

    @route.delete('/{mm_id}', response={204: None})
    def remove_mitglied(self, request, mm_id: int):
        if not _can(request.user, 'wettkampf.change_mannschaft'):
            raise HttpError(403, 'Forbidden')
        mm = get_object_or_404(
            Mannschaftsmitglied.objects.select_related('mannschaft__veranstaltung', 'mannschaft__verein'),
            id=mm_id,
        )
        if is_ligaleiter(request.user) and mm.mannschaft.verein.region_id not in ligaleiter_region_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if is_sportleiter(request.user) and mm.mannschaft.verein_id not in sportleiter_verein_ids(request.user):
            raise HttpError(403, 'Forbidden')
        if mm.mannschaft.veranstaltung and mm.mannschaft.veranstaltung.phase >= Veranstaltung.Phase.LAUFEND:
            raise HttpError(409, 'Mannschaftsaufstellung nur in Phase Geplant bearbeitbar')
        mm.delete()
        return 204, None
