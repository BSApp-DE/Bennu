"""
BSApp-Liga — Externe App-Schnittstelle (digitale Treffererfassung)
===================================================================

Diese API ermöglicht es externen Anwendungen, Pfeilwerte für einen
Wettkampftag digital zu erfassen.

## Authentifizierungsablauf

1. Ligaleiter generiert in der Verwaltungsoberfläche einen 6-stelligen
   Zugangscode für einen Wettkampftag (``POST /api/wettkampftage/{id}/token``).
2. Der Zugangscode wird in der externen App eingegeben.
3. Die App tauscht den Code gegen einen Bearer-Token:
   ``POST /api/extern/auth``
4. Alle weiteren Requests senden diesen Token im Header:
   ``Authorization: Bearer <token>``
5. Der Token ist bis 23:59:59 Uhr des Tages nach dem Wettkampftag gültig.

## Berechtigungen

Der Token gewährt dieselben Rechte wie die Rolle **Ausrichter**:
- Lesen: Liga, Veranstaltung, Wettkampftag, Mannschaft, Mitglieder
- Schreiben: Passen (Pfeilwerte) und Strafpunkte für Matches des Wettkampftags

Der Zugriff ist auf den Wettkampftag beschränkt, für den der Token ausgestellt wurde.
"""

import datetime
from typing import Optional

from django.core.cache import cache
from django.shortcuts import get_object_or_404
from ninja import Schema
from ninja.security import HttpBearer
from ninja_extra import api_controller, route

from backend.request_utils import get_client_ip as _get_client_ip

_RATE_LIMIT_ATTEMPTS = 100  # max. Fehlversuche
_RATE_LIMIT_WINDOW = 900  # 15 Minuten in Sekunden


def _check_rate_limit(request):
    """Wirft HttpError 429 wenn die IP zu viele Fehlversuche hatte."""
    from ninja.errors import HttpError
    ip = _get_client_ip(request)
    key = f'extern_auth_fail:{ip}'
    count = cache.get(key, 0)
    if count >= _RATE_LIMIT_ATTEMPTS:
        raise HttpError(429, 'Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.')


def _record_failed_attempt(request):
    """Zählt einen Fehlversuch für diese IP."""
    ip = _get_client_ip(request)
    key = f'extern_auth_fail:{ip}'
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=_RATE_LIMIT_WINDOW)


from .models import WettkampftagToken, Wettkampftag, Match, Passe, Mannschaftsmitglied
from .api import _calc_und_speichere_punkte, _get_tabelle, _calc_satzpunkte_only, _is_ko_match


# ── Auth ──────────────────────────────────────────────────────────────────────

class ExternTokenAuth(HttpBearer):
    """Bearer-Token-Authentifizierung für externe Apps."""

    def authenticate(self, request, token: str):
        try:
            wt_token = WettkampftagToken.objects.select_related('wettkampftag').get(token=token)
        except WettkampftagToken.DoesNotExist:
            return None
        if not wt_token.is_valid:
            return None
        return wt_token


# ── Schemas ───────────────────────────────────────────────────────────────────

class ExternAuthRequest(Schema):
    """Anfrage zum Eintauschen eines Zugangscodes gegen einen Bearer-Token."""
    code: str


class ExternAuthResponse(Schema):
    """Antwort auf eine erfolgreiche Code-Einlösung."""
    access_token: str
    token_type: str = 'Bearer'
    expires_at: datetime.datetime
    wettkampftag_id: int
    wettkampftag_tag: int
    datum: datetime.date
    liga_name: str
    veranstaltung_name: str
    ortsname: str


class ExternWettkampftagSchema(Schema):
    id: int
    tag: int
    datum: datetime.date
    ortsname: str
    strasse: str
    plz: str
    ortsinfo: str
    beginn: str
    liga_id: int
    liga_name: str
    disziplin_name: str
    veranstaltung_name: str
    sportjahr: int


class ExternMannschaftSchema(Schema):
    id: int
    name: str
    verein_name: str
    sportjahr: int


class ExternMatchSchema(Schema):
    id: int
    nr: int
    begegnung: int
    scheibennummer: int
    mannschaft: Optional[ExternMannschaftSchema]
    satzpunkte: Optional[int]
    matchpunkte: Optional[int]
    vorteil_heim: Optional[bool] = None
    stechen_ausstehend: bool = False


class ExternBegegnungSchema(Schema):
    nr: int
    match_heim: ExternMatchSchema
    match_gast: ExternMatchSchema


class ExternMannschaftsmitgliedSchema(Schema):
    id: int
    rueckennummer: Optional[int]
    name: str


class ExternPasseSchema(Schema):
    mannschaftsmitglied_id: int
    lfd_nr: int
    ringzahl_pfeil1: Optional[int]
    ringzahl_pfeil2: Optional[int]


class ExternMatchDetailSchema(Schema):
    id: int
    nr: int
    begegnung: int
    scheibennummer: int
    mannschaft: Optional[ExternMannschaftSchema]
    strafpunkte_satz1: int
    strafpunkte_satz2: int
    strafpunkte_satz3: int
    strafpunkte_satz4: int
    strafpunkte_satz5: int
    satzpunkte: Optional[int]
    matchpunkte: Optional[int]
    vorteil_heim: Optional[bool] = None
    stechen_ausstehend: bool = False
    mitglieder: list[ExternMannschaftsmitgliedSchema]
    passen: list[ExternPasseSchema]


class ExternTabellenEintragSchema(Schema):
    position: int
    mannschaft_id: int
    mannschaft_name: str
    verein_id: int
    verein_name: str
    matchpunkte: int
    matchpunkte_neg: int
    satzpunkte_netto: int
    satzpunkte_pos: int
    satzpunkte_neg: int


class ExternPasseInputSchema(Schema):
    mannschaftsmitglied_id: int
    lfd_nr: int
    ringzahl_pfeil1: Optional[int] = None
    ringzahl_pfeil2: Optional[int] = None


class ExternMatchSaveSchema(Schema):
    """Pfeilwerte und Strafpunkte für ein einzelnes Match speichern."""
    strafpunkte_satz1: int = 0
    strafpunkte_satz2: int = 0
    strafpunkte_satz3: int = 0
    strafpunkte_satz4: int = 0
    strafpunkte_satz5: int = 0
    passen: list[ExternPasseInputSchema] = []
    schuetzen_ids: list[int] = []
    vorteil_heim: Optional[bool] = None


class ExternAppLinkSchema(Schema):
    """
    URL-Template für den QR-Code auf dem Schusszettel.

    Verwende ``{match_id}`` als Platzhalter — er wird pro Schusszettel durch die
    tatsächliche Match-ID ersetzt. Beispiel::

        https://myapp.example.com/match/{match_id}

    Mit ``null`` wird das Template entfernt und kein QR-Code gedruckt.
    """
    app_link: Optional[str] = None


# ── Controller ────────────────────────────────────────────────────────────────

@api_controller('/extern', tags=['Externe App (Treffererfassung)'])
class ExternController:
    """
    Endpunkte für externe Apps zur digitalen Treffererfassung.

    Alle Endpunkte außer ``POST /extern/auth`` erfordern einen gültigen
    Bearer-Token, der über ``POST /extern/auth`` bezogen werden kann.
    """

    @route.post(
        '/auth',
        response=ExternAuthResponse,
        auth=None,
        summary='Zugangscode einlösen',
        description=(
                'Tauscht einen 6-stelligen Zugangscode gegen einen Bearer-Token. '
                'Der Token ist bis 23:59:59 Uhr des Tages nach dem Wettkampftag gültig. '
                'Sendet den Token bei allen folgenden Anfragen im Header: '
                '``Authorization: Bearer <token>``'
        ),
    )
    def auth(self, request, data: ExternAuthRequest):
        _check_rate_limit(request)
        try:
            wt_token = WettkampftagToken.objects.select_related(
                'wettkampftag__veranstaltung__liga'
            ).get(code=data.code.upper().strip())
        except WettkampftagToken.DoesNotExist:
            _record_failed_attempt(request)
            from ninja.errors import HttpError
            raise HttpError(401, 'Ungültiger Zugangscode')
        if not wt_token.is_valid:
            _record_failed_attempt(request)
            from ninja.errors import HttpError
            raise HttpError(401, 'Zugangscode ist abgelaufen')
        wt = wt_token.wettkampftag
        return {
            'access_token': wt_token.token,
            'token_type': 'Bearer',
            'expires_at': wt_token.expires_at,
            'wettkampftag_id': wt.id,
            'wettkampftag_tag': wt.tag,
            'datum': wt.datum,
            'liga_name': wt.veranstaltung.liga.name,
            'veranstaltung_name': wt.veranstaltung.name,
            'ortsname': wt.ortsname,
        }

    @route.get(
        '/wettkampftag',
        response=ExternWettkampftagSchema,
        auth=ExternTokenAuth(),
        summary='Wettkampftag-Details abrufen',
        description='Gibt die Details des Wettkampftags zurück, für den der Token ausgestellt wurde.',
    )
    def get_wettkampftag(self, request):
        wt_token: WettkampftagToken = request.auth
        wt = Wettkampftag.objects.select_related(
            'veranstaltung__liga__disziplin'
        ).get(id=wt_token.wettkampftag_id)
        return {
            'id': wt.id,
            'tag': wt.tag,
            'datum': wt.datum,
            'ortsname': wt.ortsname,
            'strasse': wt.strasse,
            'plz': wt.plz,
            'ortsinfo': wt.ortsinfo,
            'beginn': wt.beginn,
            'liga_id': wt.veranstaltung.liga_id,
            'liga_name': wt.veranstaltung.liga.name,
            'disziplin_name': wt.veranstaltung.liga.disziplin.name,
            'veranstaltung_name': wt.veranstaltung.name,
            'sportjahr': wt.veranstaltung.sportjahr,
        }

    @route.get(
        '/spielplan',
        response=list[ExternBegegnungSchema],
        auth=ExternTokenAuth(),
        summary='Spielplan abrufen',
        description=(
                'Gibt alle Begegnungen des Wettkampftags zurück. '
                'Jede Begegnung enthält zwei Matches (Heim = ungerade Scheibennummer, '
                'Gast = gerade Scheibennummer) mit den zugehörigen Match-IDs. '
                'Die Match-IDs werden für ``GET /extern/matches/{match_id}`` und '
                '``PATCH /extern/matches/{match_id}`` benötigt.'
        ),
    )
    def get_spielplan(self, request):
        wt_token: WettkampftagToken = request.auth
        matches = list(
            Match.objects.filter(wettkampftag_id=wt_token.wettkampftag_id)
            .select_related('mannschaft__verein')
            .order_by('nr', 'scheibennummer')
        )

        def mannschaft_out(m: Match):
            if not m.mannschaft:
                return None
            return {
                'id': m.mannschaft_id,
                'name': f'{m.mannschaft.verein.name} {m.mannschaft.nummer}',
                'verein_name': m.mannschaft.verein.name,
                'sportjahr': m.mannschaft.sportjahr,
            }

        def match_out(m: Match, stechen: bool):
            return {
                'id': m.id,
                'nr': m.nr,
                'begegnung': m.begegnung,
                'scheibennummer': m.scheibennummer,
                'mannschaft': mannschaft_out(m),
                'satzpunkte': m.satzpunkte,
                'matchpunkte': m.matchpunkte,
                'vorteil_heim': m.vorteil_heim,
                'stechen_ausstehend': stechen,
            }

        begegnungen = {}
        for m in matches:
            key = (m.nr, m.begegnung)
            if key not in begegnungen:
                begegnungen[key] = []
            begegnungen[key].append(m)

        result = []
        for (nr, _), pair in sorted(begegnungen.items()):
            heim = next((m for m in pair if m.scheibennummer % 2 == 1), pair[0])
            gast = next((m for m in pair if m.scheibennummer % 2 == 0), pair[1])
            stechen = (
                    heim.satzpunkte == 5 and gast.satzpunkte == 5
                    and heim.matchpunkte is None and heim.vorteil_heim is None
            )
            result.append({
                'nr': nr,
                'match_heim': match_out(heim, stechen),
                'match_gast': match_out(gast, stechen),
            })
        return result

    @route.get(
        '/matches/{match_id}',
        response=ExternMatchDetailSchema,
        auth=ExternTokenAuth(),
        summary='Match-Details mit Passen abrufen',
        description=(
                'Gibt Details eines einzelnen Matches zurück, inklusive der '
                'aktuell gespeicherten Pfeilwerte und der verfügbaren '
                'Mannschaftsmitglieder (für die Schützenauswahl).'
        ),
    )
    def get_match(self, request, match_id: int):
        wt_token: WettkampftagToken = request.auth
        match = get_object_or_404(
            Match.objects.select_related('mannschaft__verein')
            .prefetch_related(
                'passen',
                'mannschaft__mitglieder__vereinsmitglied',
            ),
            id=match_id,
            wettkampftag_id=wt_token.wettkampftag_id,
        )

        mitglieder = []
        if match.mannschaft:
            for mm in match.mannschaft.mitglieder.all():
                mitglieder.append({
                    'id': mm.id,
                    'rueckennummer': mm.rueckennummer,
                    'name': f'{mm.vereinsmitglied.vorname} {mm.vereinsmitglied.nachname}',
                })

        passen = [
            {
                'mannschaftsmitglied_id': p.mannschaftsmitglied_id,
                'lfd_nr': p.lfd_nr,
                'ringzahl_pfeil1': p.ringzahl_pfeil1,
                'ringzahl_pfeil2': p.ringzahl_pfeil2,
            }
            for p in match.passen.all()
        ]

        mannschaft = None
        if match.mannschaft:
            mannschaft = {
                'id': match.mannschaft_id,
                'name': f'{match.mannschaft.verein.name} {match.mannschaft.nummer}',
                'verein_name': match.mannschaft.verein.name,
                'sportjahr': match.mannschaft.sportjahr,
            }

        paired = Match.objects.filter(
            wettkampftag_id=match.wettkampftag_id,
            nr=match.nr,
            begegnung=match.begegnung,
        ).exclude(id=match.id).first()
        stechen_ausstehend = (
                paired is not None
                and match.satzpunkte == 5
                and paired.satzpunkte == 5
                and match.matchpunkte is None
                and match.vorteil_heim is None
        )

        return {
            'id': match.id,
            'nr': match.nr,
            'begegnung': match.begegnung,
            'scheibennummer': match.scheibennummer,
            'mannschaft': mannschaft,
            'strafpunkte_satz1': match.strafpunkte_satz1,
            'strafpunkte_satz2': match.strafpunkte_satz2,
            'strafpunkte_satz3': match.strafpunkte_satz3,
            'strafpunkte_satz4': match.strafpunkte_satz4,
            'strafpunkte_satz5': match.strafpunkte_satz5,
            'satzpunkte': match.satzpunkte,
            'matchpunkte': match.matchpunkte,
            'vorteil_heim': match.vorteil_heim,
            'stechen_ausstehend': stechen_ausstehend,
            'mitglieder': mitglieder,
            'passen': passen,
        }

    @route.get(
        '/tabelle',
        response=list[ExternTabellenEintragSchema],
        auth=ExternTokenAuth(),
        summary='Aktuelle Tabelle abrufen',
        description='Gibt die aktuelle Gesamttabelle der Veranstaltung zurück.',
    )
    def get_tabelle(self, request):
        wt_token: WettkampftagToken = request.auth
        wt = Wettkampftag.objects.select_related('veranstaltung').get(id=wt_token.wettkampftag_id)
        return _get_tabelle(wt.veranstaltung)

    @route.patch(
        '/matches/{match_id}',
        response=ExternMatchDetailSchema,
        auth=ExternTokenAuth(),
        summary='Pfeilwerte oder Schützenaufstellung für ein Match speichern',
        description=(
                'Speichert Pfeilwerte und Strafpunkte für ein einzelnes Match. '
                'Bestehende Passen werden **vollständig ersetzt** (nicht gemergt). '
                'Satz- und Matchpunkte werden automatisch berechnet, sobald '
                'alle Passen beider Matches einer Begegnung vorliegen.\n\n'
                '**Variante A — Schützenaufstellung vorab deklarieren (ohne Pfeilwerte):**\n'
                'Wenn `schuetzen_ids` belegt und `passen` leer ist, legt das Backend automatisch '
                'Null-Passen für alle 5 Sätze je Schützen an. Die Reihenfolge der IDs bestimmt '
                'die Schussposition (Index 0 = Position 1). Alle IDs müssen zur Mannschaft des Matches gehören.\n'
                '```json\n'
                '{"schuetzen_ids": [201, 202, 203]}\n'
                '```\n\n'
                '**Variante B — Vollständige Begegnung mit Pfeilwerten (3 Schützen × 5 Sätze × 2 Pfeile):**\n'
                'Wenn `passen` belegt ist, wird `schuetzen_ids` ignoriert.\n'
                '```json\n'
                '{\n'
                '  "strafpunkte_satz1": 0,\n'
                '  "strafpunkte_satz2": 0,\n'
                '  "strafpunkte_satz3": 0,\n'
                '  "strafpunkte_satz4": 0,\n'
                '  "strafpunkte_satz5": 0,\n'
                '  "passen": [\n'
                '    {"mannschaftsmitglied_id": 201, "lfd_nr": 1, "ringzahl_pfeil1": 9, "ringzahl_pfeil2": 8},\n'
                '    ...\n'
                '  ]\n'
                '}\n'
                '```'
        ),
    )
    def save_match(self, request, match_id: int, data: ExternMatchSaveSchema):
        from ninja.errors import HttpError
        wt_token: WettkampftagToken = request.auth
        if wt_token.wettkampftag.datum != datetime.date.today():
            raise HttpError(403, 'Pfeilwerte können nur am Wettkampftag gespeichert werden')
        match = get_object_or_404(
            Match.objects.select_related('mannschaft__verein')
            .prefetch_related('mannschaft__mitglieder__vereinsmitglied'),
            id=match_id,
            wettkampftag_id=wt_token.wettkampftag_id,
        )

        for i in range(1, 6):
            setattr(match, f'strafpunkte_satz{i}', getattr(data, f'strafpunkte_satz{i}'))
        match.save(update_fields=[f'strafpunkte_satz{i}' for i in range(1, 6)])

        Passe.objects.filter(match=match).delete()
        if data.schuetzen_ids and not data.passen:
            for mm_id in data.schuetzen_ids:
                mm = get_object_or_404(Mannschaftsmitglied, id=mm_id, mannschaft=match.mannschaft)
                for satz in range(1, 6):
                    Passe.objects.create(
                        match=match, mannschaftsmitglied=mm, lfd_nr=satz,
                        ringzahl_pfeil1=None, ringzahl_pfeil2=None,
                    )
        else:
            for p in data.passen:
                mm = get_object_or_404(
                    Mannschaftsmitglied,
                    id=p.mannschaftsmitglied_id,
                    mannschaft=match.mannschaft,
                )
                Passe.objects.create(
                    match=match,
                    mannschaftsmitglied=mm,
                    lfd_nr=p.lfd_nr,
                    ringzahl_pfeil1=p.ringzahl_pfeil1,
                    ringzahl_pfeil2=p.ringzahl_pfeil2,
                )

        paired = Match.objects.filter(
            wettkampftag=match.wettkampftag,
            nr=match.nr,
            begegnung=match.begegnung,
        ).exclude(id=match.id).first()
        if paired:
            heim = match if match.scheibennummer % 2 == 1 else paired
            gast = paired if match.scheibennummer % 2 == 1 else match

            if _is_ko_match(heim):
                sp_home, sp_away = _calc_satzpunkte_only(heim, gast)
                if sp_home == 5 and sp_away == 5 and data.vorteil_heim is not None:
                    heim.vorteil_heim = data.vorteil_heim
                    gast.vorteil_heim = data.vorteil_heim
                    heim.save(update_fields=['vorteil_heim'])
                    gast.save(update_fields=['vorteil_heim'])

            _calc_und_speichere_punkte(heim, gast)
            match.refresh_from_db()

            # satzpunkte/matchpunkte sind jetzt persistiert (auch im Pending-Fall unten) —
            # daher kann der Fehler erst NACH dem Speichern geworfen werden, sonst bliebe
            # stechen_ausstehend für die externe App über GET unsichtbar.
            if heim.stechen_ausstehend and gast.satzpunkte == 5:
                raise HttpError(400, 'Vorteil bei 5:5-Satzgleichstand erforderlich (KO-Modus)')

        return self.get_match(request, match_id)

    @route.patch(
        '/app-link',
        response=ExternAppLinkSchema,
        auth=ExternTokenAuth(),
        summary='App-Link-Template setzen oder löschen',
        description=(
                'Setzt das URL-Template für die QR-Codes auf den Schusszettel-PDFs. '
                '``{match_id}`` im Template wird pro Schusszettel durch die jeweilige Match-ID ersetzt, '
                'sodass jeder QR-Code auf den passenden Deep-Link in der App zeigt. '
                'Beispiel: ``https://myapp.example.com/match/{match_id}``. '
                'Mit ``null`` wird das Template entfernt und kein QR-Code gedruckt.'
        ),
    )
    def set_app_link(self, request, data: ExternAppLinkSchema):
        wt_token: WettkampftagToken = request.auth
        wt_token.app_link = data.app_link
        wt_token.save(update_fields=['app_link'])
        return {'app_link': wt_token.app_link}
