from collections import defaultdict
from decimal import Decimal

from django.db.models import Count
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route
from accounts.auth import RollenJWTAuth

from vereinsverwaltung.utils import (
    ausrichter_wettkampftag_kwargs, darf_liga_schreiben, is_ausrichter, is_ligaleiter, is_sportleiter,
    ligaleiter_region_ids, sportleiter_verein_ids, verwaltete_liga_ids,
)
from ._constants import _KO_SPIELPLAENE, _PDFME_DOKUMENTE, _SPIELPLAENE
from ._helpers import _can
from .druckvorlage import (
    _abrechnung_druckdaten, _finalbaum_druckdaten, _mannschaftsschild_druckdaten, _visible_queryset,
)
from ..models import (
    Liga, Mannschaft, Mannschaftsmitglied, Passe, Veranstaltung, VeranstaltungDruckVorlage, Wettkampftag,
)
from ..schemas import (
    CreateVeranstaltungSchema, EinsatzMitgliedSchema, EinsatzVeranstaltungSchema, MannschaftSchema,
    SpielplanTemplateIn, SpielplanTemplateOut, SpielplanTemplateRow, UpdateVeranstaltungSchema,
    VeranstaltungSchema, VorjahresLigaSection, VorjahresMannschaftenResponse, VorjahresMannschaftInfo,
)


def _is_valid_custom_spielplan(v: Veranstaltung) -> bool:
    if v.custom_spielplan is None:
        return False
    if v.liga.modus == Liga.Modus.KOSYSTEM:
        default = _KO_SPIELPLAENE.get(v.groesse, [])
    else:
        default = _SPIELPLAENE.get(v.groesse, [])
    expected_pairs = {(r[0], r[1]) for r in default}
    stored_pairs = {(r[0], r[1]) for r in v.custom_spielplan}
    return expected_pairs == stored_pairs


def _check_auf_abstieg(groesse: int, aufstieg: int, abstieg: int) -> None:
    """Auf- und Abstiegsplätze dürfen sich nicht überschneiden (Summe höchstens Ligagröße)."""
    if aufstieg + abstieg > groesse:
        raise HttpError(400, 'Auf- und Abstiegsplätze dürfen zusammen nicht mehr als die Ligagröße betragen')


def _veranstaltung_qs():
    """Queryset-Basis für Endpoints, die _veranstaltung_out() aufrufen — lädt die Liga
    inkl. Verantwortlicher/Co-Verantwortliche für die abgeleitete Ligaleiter-Liste vor."""
    return Veranstaltung.objects.select_related('liga__verantwortlicher').prefetch_related(
        'liga__co_verantwortliche'
    )


def _ligaleiter_out(liga: Liga) -> list[dict]:
    """Ligaleiter einer Veranstaltung wird dynamisch aus ihrer Liga abgeleitet
    (Liga.verantwortlicher + alle Liga.co_verantwortliche, Issue #7/#8)."""
    result = []
    if liga.verantwortlicher_id:
        result.append({'id': liga.verantwortlicher_id, 'email': liga.verantwortlicher.email})
    result.extend({'id': u.id, 'email': u.email} for u in liga.co_verantwortliche.all())
    return result


def _veranstaltung_out(v: Veranstaltung) -> dict:
    return {
        'id': v.id,
        'name': v.name,
        'sport_year': v.sportjahr,
        'league_id': v.liga_id,
        'league_name': v.liga.name,
        'league_mode': v.liga.modus,
        'league_managers': _ligaleiter_out(v.liga),
        'registration_deadline': v.meldedeadline,
        'size': v.groesse,
        'phase': v.phase,
        'has_custom_schedule': _is_valid_custom_spielplan(v),
        'entry_fee': v.startgeld,
        'promotion_places': v.aufstiegsplaetze,
        'relegation_places': v.abstiegsplaetze,
        'default_templates': [
            {'document_type': sv.dokument_typ, 'template_id': sv.vorlage_id, 'template_name': sv.vorlage.name}
            for sv in v.standard_vorlagen.select_related('vorlage').all()
        ],
    }


def _apply_standard_vorlagen(v: Veranstaltung, user, mapping: dict[str, int | None]) -> None:
    """Setzt/entfernt veranstaltungsbezogene Standardvorlagen (Issue #95), ein dokument_typ nach
    dem anderen. Nutzt filter(...).delete() + create() statt update_or_create (Konvention siehe
    CLAUDE.md) — hier zusätzlich nötig, weil bei Vorlagenwechsel die alte Zuordnung entfernt und
    nicht nur überschrieben werden darf.
    """
    for dokument_typ, vorlage_id in mapping.items():
        if dokument_typ not in _PDFME_DOKUMENTE:
            raise HttpError(400, f'Unbekannter Dokumenttyp: {dokument_typ}')
        if vorlage_id is None:
            VeranstaltungDruckVorlage.objects.filter(veranstaltung=v, dokument_typ=dokument_typ).delete()
            continue
        vorlage = get_object_or_404(_visible_queryset(user), id=vorlage_id)
        if vorlage.dokument_typ != dokument_typ:
            raise HttpError(400, f'Vorlage passt nicht zu Dokumenttyp {dokument_typ}')
        VeranstaltungDruckVorlage.objects.filter(veranstaltung=v, dokument_typ=dokument_typ).delete()
        VeranstaltungDruckVorlage.objects.create(veranstaltung=v, dokument_typ=dokument_typ, vorlage=vorlage)


def _validate_spielplan_template(rows: list[SpielplanTemplateRow], groesse: int) -> None:
    default = _SPIELPLAENE.get(groesse)
    if not default:
        raise HttpError(400, f'Kein Standard-Template für Ligagröße {groesse}')
    expected_pairs = {(r[0], r[1]) for r in default}
    given_pairs = {(r.number, r.pair) for r in rows}
    if expected_pairs != given_pairs:
        raise HttpError(400, 'Runden/Begegnungs-Struktur stimmt nicht mit der Ligagröße überein')
    rounds: dict = defaultdict(list)
    for r in rows:
        if r.home != 0 and r.home == r.away:
            raise HttpError(400, f'Runde {r.number}, Begegnung {r.pair}: Heim und Gast müssen verschieden sein')
        if r.home != 0 and not (1 <= r.home <= groesse):
            raise HttpError(400, f'Positionen müssen zwischen 1 und {groesse} liegen (oder 0 für Freilos)')
        if r.away != 0 and not (1 <= r.away <= groesse):
            raise HttpError(400, f'Positionen müssen zwischen 1 und {groesse} liegen (oder 0 für Freilos)')
        rounds[r.number].extend([p for p in (r.home, r.away) if p != 0])
    for nr, positions in rounds.items():
        if len(positions) != len(set(positions)):
            raise HttpError(400, f'Runde {nr}: Jede Tabellenposition darf nur einmal vorkommen')


def _validate_ko_spielplan_template(rows: list[SpielplanTemplateRow], groesse: int) -> None:
    default = _KO_SPIELPLAENE.get(groesse)
    if not default:
        raise HttpError(400, f'Kein KO-Standard-Template für Ligagröße {groesse}')

    # Duplikat-Check vor dem Set-Vergleich: given_pairs ist ein Set und würde eine Zeile mit
    # doppeltem (nr, beg) sonst stillschweigend kollabieren lassen (Issue #69).
    if len({(r.number, r.pair) for r in rows}) != len(rows):
        raise HttpError(400, 'Runde/Begegnung-Kombination doppelt vergeben')

    expected_pairs = {(r[0], r[1]) for r in default}
    given_pairs = {(r.number, r.pair) for r in rows}
    if expected_pairs != given_pairs:
        raise HttpError(400, 'Runden/Begegnungs-Struktur stimmt nicht mit der Ligagröße überein')

    round1_positions = []
    for r in rows:
        if r.number == 1:
            round1_positions.extend([r.home, r.away])
        elif r.home != 0 or r.away != 0:
            # Ab Runde 2 kommen Teams ausschließlich über die Eltern-Begegnung (parent_home/
            # parent_away) — ein direkt gesetzter home/away würde in _create_ko_spielplan bei
            # home_pos > groesse einen ungefangenen IndexError (500) auslösen und andernfalls
            # die Bracket-Eltern-Logik umgehen (Issue #69).
            raise HttpError(
                400,
                f'Runde {r.number}, Begegnung {r.pair}: home/away müssen 0 sein '
                f'(Teams kommen aus der Eltern-Begegnung)',
            )
    if sorted(round1_positions) != list(range(1, groesse + 1)):
        raise HttpError(400, f'Runde 1: Jede Position 1..{groesse} muss genau einmal vorkommen')

    # Scheibennummern begrenzen: kein Scheibenanzahl-Feld im Domänenmodell vorhanden, daher aus
    # dem eigenen Standard-Template der Ligagröße abgeleitet (4er nutzt z.B. Scheibe 3-6, 8er
    # 1-8 — kein einheitlicher Bezug zu `groesse`), damit der gültige Standard nie abgelehnt
    # wird (Issue #69).
    scheiben_max = max(s for r in default for s in (r[4], r[5]))
    scheiben_by_round: dict[int, list[int]] = defaultdict(list)
    for r in rows:
        for s in (r.target_home, r.target_away):
            if s is None or not (1 <= s <= scheiben_max):
                raise HttpError(
                    400,
                    f'Runde {r.number}, Begegnung {r.pair}: Scheibennummer muss zwischen 1 und '
                    f'{scheiben_max} liegen',
                )
        scheiben_by_round[r.number].extend([r.target_home, r.target_away])
    for nr, scheiben in scheiben_by_round.items():
        if len(scheiben) != len(set(scheiben)):
            # scheibe_home/scheibe_away sind bei KO (anders als Satzsystem) frei editierbare
            # Nutzereingaben — ohne diese Prüfung würde eine doppelt vergebene Scheibe erst
            # beim Match.objects.create() als ungefangener IntegrityError (500, DB-
            # UniqueConstraint wettkampftag/nr/scheibennummer) auffliegen (Issue #69).
            raise HttpError(400, f'Runde {nr}: Jede Scheibennummer darf pro Runde nur einmal vorkommen')

    by_pair = {(r.number, r.pair): r for r in rows}
    for r in rows:
        if not r.parent_number:
            continue
        if r.parent_number >= r.number:
            raise HttpError(
                400, f'Runde {r.number}, Begegnung {r.pair}: parent_nr muss kleiner als die eigene Runde sein'
            )
        if (r.parent_number, r.parent_home) not in by_pair or (r.parent_number, r.parent_away) not in by_pair:
            raise HttpError(
                400, f'Runde {r.number}, Begegnung {r.pair}: referenzierte Eltern-Begegnung existiert nicht'
            )


@api_controller('/veranstaltungen', auth=RollenJWTAuth(), tags=['Veranstaltungen'])
class VeranstaltungController:

    @route.get('', response=list[VeranstaltungSchema])
    def list_veranstaltungen(
            self, request, sport_year: int | None = None, include_completed: bool = False,
    ):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        qs = _veranstaltung_qs()
        if not include_completed:
            qs = qs.exclude(phase=Veranstaltung.Phase.ABGESCHLOSSEN)
        if sport_year:
            qs = qs.filter(sportjahr=sport_year)
        if is_ligaleiter(request.user):
            liga_ids = list(verwaltete_liga_ids(request.user))
            qs = qs.filter(liga_id__in=liga_ids)
        return [_veranstaltung_out(v) for v in qs]

    @route.get('/sportjahre', response=list[int])
    def list_sportjahre(self, request, include_completed: bool = False):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        qs = Veranstaltung.objects
        if not include_completed:
            qs = qs.exclude(phase=Veranstaltung.Phase.ABGESCHLOSSEN)
        if is_ligaleiter(request.user):
            liga_ids = list(verwaltete_liga_ids(request.user))
            qs = qs.filter(liga_id__in=liga_ids)
        # order_by() vor distinct() zwingend: Veranstaltung.Meta.ordering =
        # ['-sportjahr', 'name'] würde sonst als zusätzliche DISTINCT-Spalte
        # einfließen (Django-Falle bei values_list().distinct() + Default-
        # Ordering) - dedupliziert dann nur bei gleichem sportjahr UND name,
        # nicht pro sportjahr (Issue #140).
        return sorted(
            qs.order_by().values_list('sportjahr', flat=True).distinct(), reverse=True
        )

    @route.get('/{veranstaltung_id}', response=VeranstaltungSchema)
    def get_veranstaltung(self, request, veranstaltung_id: int):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        qs = _veranstaltung_qs()
        if is_ligaleiter(request.user):
            liga_ids = list(verwaltete_liga_ids(request.user))
            qs = qs.filter(liga_id__in=liga_ids)
        v = get_object_or_404(qs, id=veranstaltung_id)
        return _veranstaltung_out(v)

    @route.get('/{veranstaltung_id}/druckdaten/{dokument_typ}', response=list[dict])
    def get_veranstaltung_druckdaten(self, request, veranstaltung_id: int, dokument_typ: str):
        """Generischer PDFme-Merge-Daten-Endpoint, veranstaltungs-scoped (Gegenstück zu
        DruckdatenScaffoldController/get_mannschaft_druckdaten für veranstaltungsweite Dokumente,
        z.B. Abrechnung/Mannschaftsschilder). Standardmäßig nur Ligaleiter (eigene Liga) + Admin —
        Sportleiter haben keinen Zugriff auf diesen Scope. Ausnahme 'mannschaftsschild' (Issue #15):
        zusätzlich Ausrichter, die mindestens einen Wettkampftag dieser Veranstaltung ausrichten
        (analog zur Ausrichter-Scoping-Konvention in `advance_bracket`) — die Schilder werden für
        die reale Aufstellung am Wettkampftag gebraucht, nicht nur für die Ligaleiter-Verwaltung.
        Ausnahme 'finalbaum' (Issue #59): zusätzlich Ausrichter (wie 'mannschaftsschild') UND
        Sportleiter mit mindestens einer eigenen Mannschaft in dieser Veranstaltung — derselbe
        Nutzerkreis wie beim Schusszettel/Setzliste, da der Turnierbaum am Wettkampftag gebraucht
        wird, nicht nur zur Ligaleiter-Verwaltung."""
        if dokument_typ not in _PDFME_DOKUMENTE:
            raise HttpError(400, f'Dokumenttyp noch nicht migriert. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')
        v = get_object_or_404(
            Veranstaltung.objects.select_related('liga__verantwortlicher'), id=veranstaltung_id
        )
        is_own = v.liga_id in verwaltete_liga_ids(request.user)
        is_own_ausrichter_mannschaftsschild = (
            dokument_typ == 'mannschaftsschild' and is_ausrichter(request.user)
            and Wettkampftag.objects.filter(
                veranstaltung=v, **ausrichter_wettkampftag_kwargs(request.user),
            ).exists()
        )
        # Finalbaum (Issue #59): breiterer Nutzerkreis als der Ligaleiter-only-Default dieser
        # Route-Familie — Kampfrichter (Ausrichter) und Sportleiter brauchen den Ausdruck am
        # Wettkampftag genauso wie beim Schusszettel/Setzliste, nicht nur die Ligaleiter-
        # Verwaltung. Schwächt die bestehende enge Prüfung für mannschaftsschild/abrechnung nicht.
        is_own_finalbaum = dokument_typ == 'finalbaum' and (
            (is_ausrichter(request.user) and Wettkampftag.objects.filter(
                veranstaltung=v, **ausrichter_wettkampftag_kwargs(request.user),
            ).exists())
            or (is_sportleiter(request.user) and Mannschaft.objects.filter(
                veranstaltung=v, verein_id__in=sportleiter_verein_ids(request.user),
            ).exists())
        )
        if (
                not request.user.is_staff and not is_own
                and not is_own_ausrichter_mannschaftsschild and not is_own_finalbaum
        ):
            raise HttpError(403, 'Forbidden')
        if dokument_typ == 'mannschaftsschild':
            return _mannschaftsschild_druckdaten(v)
        if dokument_typ == 'abrechnung':
            return _abrechnung_druckdaten(v)
        if dokument_typ == 'finalbaum':
            if v.liga.modus != Liga.Modus.KOSYSTEM:
                raise HttpError(409, 'Finalbaum nur für KO-System-Ligen verfügbar')
            return _finalbaum_druckdaten(v)
        raise HttpError(400, f'Unbekanntes Dokument. Gültig: {", ".join(_PDFME_DOKUMENTE) or "-"}')

    @route.post('', response=VeranstaltungSchema)
    def create_veranstaltung(self, request, data: CreateVeranstaltungSchema):
        if not _can(request.user, 'wettkampf.add_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        if is_ligaleiter(request.user) and data.league_id not in verwaltete_liga_ids(request.user):
            raise HttpError(403, 'Liga nicht zugewiesen')
        liga = get_object_or_404(Liga, id=data.league_id)
        if Veranstaltung.objects.filter(liga=liga, sportjahr=data.sport_year).exists():
            raise HttpError(409, 'Diese Liga hat bereits eine Veranstaltung in diesem Sportjahr')
        _check_auf_abstieg(data.size, data.promotion_places or 0, data.relegation_places or 0)
        v = Veranstaltung.objects.create(
            name=data.name,
            sportjahr=data.sport_year,
            liga=liga,
            meldedeadline=data.registration_deadline,
            groesse=data.size,
            startgeld=data.entry_fee if data.entry_fee is not None else Decimal('0.00'),
            aufstiegsplaetze=data.promotion_places or 0,
            abstiegsplaetze=data.relegation_places or 0,
        )
        return _veranstaltung_out(
            _veranstaltung_qs().get(id=v.id)
        )

    @route.patch('/{veranstaltung_id}', response=VeranstaltungSchema)
    def update_veranstaltung(self, request, veranstaltung_id: int, data: UpdateVeranstaltungSchema):
        v = get_object_or_404(_veranstaltung_qs(), id=veranstaltung_id)
        if not darf_liga_schreiben(request.user, v.liga_id, 'wettkampf.change_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        # Issue #70 — Phasenwechsel: Nicht-Admins nur genau einen Schritt vorwärts, Admins frei.
        # Alles wird vor dem ersten Schreibzugriff geprüft, eine abgelehnte Anfrage ändert nichts.
        # (Ungültige Werte außerhalb 1–3 weist bereits UpdateVeranstaltungSchema mit 422 ab.)
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN:
            # Ausnahme: Admin darf eine abgeschlossene Veranstaltung ausschließlich durch
            # Zurücksetzen der Phase wieder öffnen — jede andere Feldänderung bleibt gesperrt.
            nur_phase_zurueck = (
                request.user.is_staff
                and data.phase is not None
                and data.phase < v.phase
                and data.model_dump(exclude_unset=True, exclude={'phase'}, exclude_none=True) == {}
            )
            if not nur_phase_zurueck:
                raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht mehr bearbeitet werden')
        phase_aendert = data.phase is not None and data.phase != v.phase
        if phase_aendert and not request.user.is_staff and data.phase != v.phase + 1:
            raise HttpError(
                409,
                'Phasenwechsel nur schrittweise vorwärts möglich (Geplant → Laufend → Abgeschlossen)',
            )
        if data.name is not None:
            v.name = data.name
        if data.sport_year is not None:
            v.sportjahr = data.sport_year
        if data.league_id is not None:
            neue_liga = get_object_or_404(Liga, id=data.league_id)
            # Issue #116 — auch die Ziel-Liga muss in der Zuständigkeit liegen (kein „Verschieben“
            # in fremde Ligen).
            if neue_liga.id != v.liga_id and not darf_liga_schreiben(
                    request.user, neue_liga.id, 'wettkampf.change_veranstaltung'):
                raise HttpError(403, 'Forbidden')
            v.liga = neue_liga
        if data.registration_deadline is not None:
            v.meldedeadline = data.registration_deadline
        if data.size is not None:
            v.groesse = data.size
        if data.phase is not None:
            v.phase = data.phase
        if data.entry_fee is not None:
            v.startgeld = data.entry_fee
        if data.promotion_places is not None:
            v.aufstiegsplaetze = data.promotion_places
        if data.relegation_places is not None:
            v.abstiegsplaetze = data.relegation_places
        _check_auf_abstieg(v.groesse, v.aufstiegsplaetze, v.abstiegsplaetze)
        v.save()
        if phase_aendert:
            from ..tasks import plane_saison_simulation  # Issue #196: Prognose bei Phasenwechsel
            plane_saison_simulation(v.id)
        if data.default_templates is not None:
            _apply_standard_vorlagen(v, request.user, data.default_templates)
        return _veranstaltung_out(
            _veranstaltung_qs().get(id=v.id)
        )

    @route.delete('/{veranstaltung_id}', response={204: None})
    def delete_veranstaltung(self, request, veranstaltung_id: int):
        if not _can(request.user, 'wettkampf.delete_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        # Issue #116 — Zuständigkeit für die Liga + Abschlusssperre (Admin darf weiterhin aufräumen).
        if not darf_liga_schreiben(request.user, v.liga_id, 'wettkampf.delete_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        if v.phase == Veranstaltung.Phase.ABGESCHLOSSEN and not request.user.is_staff:
            raise HttpError(409, 'Abgeschlossene Veranstaltungen können nicht gelöscht werden')
        v.delete()
        return 204, None

    @route.post('/{veranstaltung_id}/platzhalter', response=MannschaftSchema)
    def add_platzhalter(self, request, veranstaltung_id: int):
        import datetime
        from vereinsverwaltung.models import Verein, Vereinsmitglied
        from .mannschaft import _mannschaft_out, _renumber

        v = get_object_or_404(
            Veranstaltung.objects.select_related('liga__region'), id=veranstaltung_id
        )
        if not darf_liga_schreiben(request.user, v.liga_id, 'wettkampf.change_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        if v.phase != Veranstaltung.Phase.GEPLANT:
            raise HttpError(409, 'Platzhalter nur in Phase Geplant hinzufügbar')

        current_count = Mannschaft.objects.filter(veranstaltung=v).count()
        if current_count >= v.groesse:
            raise HttpError(409, f'Veranstaltung ist bereits voll ({v.groesse} Mannschaften)')

        region = v.liga.region
        identifier = f'PLATZ-R{region.id}'
        platz_verein, _ = Verein.objects.get_or_create(
            identifier=identifier,
            defaults={'name': 'Platzhalter', 'region': region},
        )

        m = Mannschaft.objects.filter(
            verein=platz_verein, sportjahr=v.sportjahr, veranstaltung__isnull=True
        ).first()
        if m:
            m.veranstaltung = v
            m.save(update_fields=['veranstaltung'])
        else:
            m = Mannschaft.objects.create(
                verein=platz_verein,
                sportjahr=v.sportjahr,
                nummer=Mannschaft.objects.filter(verein=platz_verein, sportjahr=v.sportjahr).count() + 1,
                veranstaltung=v,
            )
        _renumber(platz_verein.id, v.sportjahr)

        for i in range(1, 4):
            vm_nr = f'PLATZ-{platz_verein.id}-{i}'
            vm, _ = Vereinsmitglied.objects.get_or_create(
                mitgliedsnummer=vm_nr,
                defaults={
                    'vorname': 'Platzhalter',
                    'nachname': f'Schütze {i}',
                    'geburtsjahr': 1900,
                    'nationalitaet': 'XX',
                    'verein': platz_verein,
                    'beitrittsdatum': datetime.date(1900, 1, 1),
                },
            )
            Mannschaftsmitglied.objects.get_or_create(
                mannschaft=m, vereinsmitglied=vm, defaults={'rueckennummer': i}
            )

        return _mannschaft_out(
            Mannschaft.objects.select_related('verein', 'veranstaltung__liga')
            .annotate(mitglieder_count=Count('mitglieder'))
            .get(id=m.id)
        )

    @route.get('/{veranstaltung_id}/spielplan-template', response=SpielplanTemplateOut)
    def get_spielplan_template(self, request, veranstaltung_id: int):
        if not _can(request.user, 'wettkampf.view_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=veranstaltung_id)
        is_ko = v.liga.modus == Liga.Modus.KOSYSTEM

        def _rows(source):
            if is_ko:
                return [
                    SpielplanTemplateRow(
                        number=r[0], pair=r[1], home=r[2], away=r[3], target_home=r[4], target_away=r[5],
                        parent_number=r[6], parent_home=r[7], parent_away=r[8],
                    )
                    for r in source
                ]
            return [SpielplanTemplateRow(number=r[0], pair=r[1], home=r[2], away=r[3]) for r in source]

        if _is_valid_custom_spielplan(v):
            return SpielplanTemplateOut(rows=_rows(v.custom_spielplan), is_custom=True)
        default = (_KO_SPIELPLAENE if is_ko else _SPIELPLAENE).get(v.groesse, [])
        return SpielplanTemplateOut(rows=_rows(default), is_custom=False)

    @route.patch('/{veranstaltung_id}/spielplan-template', response=SpielplanTemplateOut)
    def set_spielplan_template(self, request, veranstaltung_id: int, data: SpielplanTemplateIn):
        v = get_object_or_404(Veranstaltung.objects.select_related('liga'), id=veranstaltung_id)
        if not darf_liga_schreiben(request.user, v.liga_id, 'wettkampf.change_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        if v.liga.modus == Liga.Modus.KOSYSTEM:
            _validate_ko_spielplan_template(data.rows, v.groesse)
            v.custom_spielplan = [
                [r.number, r.pair, r.home, r.away, r.target_home, r.target_away, r.parent_number, r.parent_home,
                 r.parent_away]
                for r in data.rows
            ]
        else:
            _validate_spielplan_template(data.rows, v.groesse)
            v.custom_spielplan = [[r.number, r.pair, r.home, r.away] for r in data.rows]
        v.save(update_fields=['custom_spielplan'])
        return SpielplanTemplateOut(rows=data.rows, is_custom=True)

    @route.delete('/{veranstaltung_id}/spielplan-template', response={204: None})
    def reset_spielplan_template(self, request, veranstaltung_id: int):
        v = get_object_or_404(Veranstaltung, id=veranstaltung_id)
        if not darf_liga_schreiben(request.user, v.liga_id, 'wettkampf.change_veranstaltung'):
            raise HttpError(403, 'Forbidden')
        v.custom_spielplan = None
        v.save(update_fields=['custom_spielplan'])
        return 204, None

    @route.get('/{veranstaltung_id}/vorjahres-mannschaften', response=VorjahresMannschaftenResponse)
    def get_vorjahres_mannschaften(self, request, veranstaltung_id: int, same_year: bool = False):
        v = get_object_or_404(Veranstaltung.objects.select_related('liga__uebergeordnete_liga'), id=veranstaltung_id)
        if not darf_liga_schreiben(request.user, v.liga_id, 'wettkampf.change_veranstaltung'):
            raise HttpError(403, 'Forbidden')

        from .scoring import _get_tabelle

        ziel_jahr = v.sportjahr if same_year else v.sportjahr - 1
        allowed_region_ids = None
        if is_ligaleiter(request.user):
            allowed_region_ids = ligaleiter_region_ids(request.user)

        def _build_section(liga: Liga | None, ziel_jahr: int) -> VorjahresLigaSection:
            if liga is None:
                return VorjahresLigaSection(event_exists=False, teams=[])
            prev_va = Veranstaltung.objects.filter(liga=liga, sportjahr=ziel_jahr).first()
            if prev_va is None:
                return VorjahresLigaSection(
                    league_id=liga.id, league_name=liga.name,
                    event_exists=False, teams=[],
                )
            # Alle Mannschaften der Vorjahresveranstaltung mit Verein-Region laden
            mann_region: dict[int, int] = dict(
                Mannschaft.objects.filter(veranstaltung=prev_va)
                .values_list('id', 'verein__region_id')
            )
            tabelle = _get_tabelle(prev_va)
            if tabelle:
                entries = [
                    VorjahresMannschaftInfo(
                        team_id=e['mannschaft_id'],
                        club_id=e['verein_id'],
                        club_name=e['verein_name'],
                        position=e['position'],
                    )
                    for e in tabelle
                    if allowed_region_ids is None or mann_region.get(e['mannschaft_id']) in allowed_region_ids
                ]
            else:
                qs = Mannschaft.objects.filter(veranstaltung=prev_va).select_related('verein').order_by('nummer')
                if allowed_region_ids is not None:
                    qs = qs.filter(verein__region_id__in=allowed_region_ids)
                entries = [
                    VorjahresMannschaftInfo(
                        team_id=m.id,
                        club_id=m.verein_id,
                        club_name=m.verein.name,
                        position=i,
                    )
                    for i, m in enumerate(qs, 1)
                ]
            return VorjahresLigaSection(
                league_id=liga.id, league_name=liga.name,
                event_exists=True, teams=entries,
            )

        current_liga = v.liga
        parent_liga = current_liga.uebergeordnete_liga
        sub_ligas = Liga.objects.filter(uebergeordnete_liga=current_liga).order_by('name')

        leere_section = VorjahresLigaSection(event_exists=False, teams=[])
        return VorjahresMannschaftenResponse(
            league_above=leere_section if same_year else _build_section(parent_liga, ziel_jahr),
            own_league=leere_section if same_year else _build_section(current_liga, ziel_jahr),
            leagues_below=[_build_section(l, ziel_jahr) for l in sub_ligas],
        )

    @route.get('/{veranstaltung_id}/einsatzuebersicht', response=list[EinsatzMitgliedSchema])
    def get_einsatzuebersicht(self, request, veranstaltung_id: int):
        v = get_object_or_404(
            Veranstaltung.objects.select_related('liga__disziplin'), id=veranstaltung_id
        )
        if not request.user.is_staff:
            liga_ids = verwaltete_liga_ids(request.user)
            if not is_ligaleiter(request.user) or v.liga_id not in liga_ids:
                raise HttpError(403, 'Forbidden')

        vereinsmitglied_ids = list(
            Mannschaftsmitglied.objects.filter(mannschaft__veranstaltung=v)
            .values_list('vereinsmitglied_id', flat=True).distinct()
        )
        if not vereinsmitglied_ids:
            return []

        mitgliedschaften = list(
            Mannschaftsmitglied.objects.filter(
                vereinsmitglied_id__in=vereinsmitglied_ids,
                mannschaft__veranstaltung__sportjahr=v.sportjahr,
            )
            .select_related(
                'vereinsmitglied', 'mannschaft__verein',
                'mannschaft__veranstaltung__liga__disziplin',
            )
        )

        tags_by_mm: dict[int, set[int]] = defaultdict(set)
        for mm_id, tag in Passe.objects.filter(
                mannschaftsmitglied_id__in=[mm.id for mm in mitgliedschaften]
        ).values_list('mannschaftsmitglied_id', 'match__wettkampftag__tag').distinct():
            tags_by_mm[mm_id].add(tag)

        mitglieder: dict[int, dict] = {}
        for mm in mitgliedschaften:
            vm = mm.vereinsmitglied
            mannschaft = mm.mannschaft
            va = mannschaft.veranstaltung
            entry = mitglieder.setdefault(vm.id, {
                'member_id': vm.id,
                'first_name': vm.vorname,
                'last_name': vm.nachname,
                'current_teams': [],
                'events': {},
            })
            mannschaft_name = f'{mannschaft.verein.name} {mannschaft.nummer}'
            if va.id == v.id:
                entry['current_teams'].append(mannschaft_name)
            entry['events'][va.id] = EinsatzVeranstaltungSchema(
                event_id=va.id,
                label=va.name,
                discipline=va.liga.disziplin.name,
                same_discipline=va.liga.disziplin_id == v.liga.disziplin_id,
                team=mannschaft_name,
                appearances=sorted(tags_by_mm.get(mm.id, set())),
            )

        return [
            EinsatzMitgliedSchema(
                member_id=e['member_id'],
                first_name=e['first_name'],
                last_name=e['last_name'],
                current_teams=e['current_teams'],
                events=sorted(e['events'].values(), key=lambda x: x.event_id),
            )
            for e in sorted(mitglieder.values(), key=lambda e: (e['last_name'], e['first_name']))
        ]
