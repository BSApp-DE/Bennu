"""KI-Entwurf für Liga-Berichte (Issue #154).

Zugriff: Admin und (Co-)Verantwortliche der jeweiligen Liga — exakt dieselbe Zuständigkeit wie bei
den Liga-Berichten (`verwaltete_liga_ids`, respektiert `X-Active-Role`), daher keine eigene Django-
Permission. Der API-Key verlässt das Backend nie; das Ergebnis wird nie automatisch veröffentlicht."""
import logging

from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ninja_extra import api_controller, route

from accounts.auth import RollenJWTAuth
from homepage.liga_berichte import _require_liga, _require_verwalter
from vereinsverwaltung.utils import is_ligaleiter, verwaltete_liga_ids
from wettkampf.models import Liga, Veranstaltung, Wettkampftag

from . import budget
from .ausgabe import verarbeite_antwort
from .client import KiFehler, chat_completion
from .config import EINHEIT_EUR, get_config
from .prompt import PUBLIC_PHASEN, STILE, UMFAENGE, baue_prompt
from .schemas import KiEntwurfIn, KiEntwurfOut, KiLimitOut, KiStatusSchema

logger = logging.getLogger('kiassistent')

_NICHT_EINGERICHTET = 'Der KI-Entwurf ist nicht eingerichtet.'
_KEINE_DATEN = 'Für diesen Bezug gibt es noch keine öffentlichen Daten.'


def _zahl(wert, einheit: str) -> float:
    return round(float(wert), 4) if einheit == EINHEIT_EUR else float(int(wert))


@api_controller('/ki', tags=['KI'], auth=RollenJWTAuth())
class KiController:

    @route.get('/status', response=KiStatusSchema)
    def status(self, request):
        # Nur wer tatsächlich eine Liga betreut (oder Admin ist) kann den Entwurf nutzen — so
        # bleibt der Button auch in einer anderen aktiven Rolle ausgeblendet.
        if not (
            request.user.is_staff
            or (is_ligaleiter(request.user) and verwaltete_liga_ids(request.user))
        ):
            raise HttpError(403, 'Nur Administratoren und Ligaleiter können den KI-Entwurf nutzen.')
        cfg = get_config()
        if not cfg.enabled:
            return KiStatusSchema(enabled=False)
        stand = budget.budget_stand(request.user, cfg)
        return KiStatusSchema(
            enabled=True,
            periode=cfg.periode,
            periode_ende=stand.periode_ende,
            budget_einheit=cfg.einheit,
            budget_gesamt=_zahl(stand.gesamt, cfg.einheit),
            budget_verbraucht=_zahl(stand.verbraucht, cfg.einheit),
            budget_rest=_zahl(stand.rest, cfg.einheit),
            stile=[{'key': k, 'label': v[0]} for k, v in STILE.items()],
            umfaenge=[{'key': k, 'label': v[0]} for k, v in UMFAENGE.items()],
        )

    @route.post('/liga-bericht-entwurf', response={200: KiEntwurfOut, 429: KiLimitOut})
    def liga_bericht_entwurf(self, request, data: KiEntwurfIn):
        _require_verwalter(request)
        cfg = get_config()
        if not cfg.enabled:
            logger.info('KI-Entwurf abgelehnt, Feature deaktiviert: %s', cfg.fehler)
            raise HttpError(503, _NICHT_EINGERICHTET)

        liga = get_object_or_404(Liga.objects.select_related('disziplin', 'region'), pk=data.liga_id)
        _require_liga(request, liga.id)

        wettkampftag = None
        if data.wettkampftag_id is not None:
            wettkampftag = get_object_or_404(
                Wettkampftag.objects.select_related('veranstaltung', 'ausrichter'),
                pk=data.wettkampftag_id, veranstaltung__liga=liga,
            )
            veranstaltung = wettkampftag.veranstaltung
        else:
            veranstaltung = get_object_or_404(Veranstaltung, pk=data.veranstaltung_id, liga=liga)
        if veranstaltung.phase not in PUBLIC_PHASEN:
            raise HttpError(404, _KEINE_DATEN)

        try:
            budget.hole_lock(request.user, cfg)
        except budget.LimitFehler as e:
            return 429, self._limit(e)
        aufgerufen = False
        try:
            # Günstige Prüfungen zuerst (Lock, Cooldown, Budget), erst danach der aufwendige
            # Prompt-Aufbau mit Tabellenberechnungen (Security-Review N2, Issue #164)
            try:
                budget.pruefe_budget(request.user, cfg)
            except budget.LimitFehler as e:
                return 429, self._limit(e)
            prompt = baue_prompt(
                liga=liga, veranstaltung=veranstaltung, wettkampftag=wettkampftag,
                stil=data.stil, umfang=data.umfang, hinweise=data.hinweise,
                archiv=data.archiv, stilbeispiele=data.stilbeispiele, reasoning=cfg.reasoning,
            )

            max_tokens = cfg.max_tokens or prompt.max_tokens
            try:
                # Pessimistische Schätzung sofort buchen: bleibt bei Worker-Abbruch/Timeout gebucht
                nutzung = budget.reserviere(
                    request.user, liga, cfg,
                    schaetzung=(budget.schaetze_input_tokens(prompt.messages), max_tokens),
                )
            except budget.LimitFehler as e:
                return 429, self._limit(e)
            aufgerufen = True
            try:
                ergebnis = chat_completion(cfg, prompt.messages, max_tokens)
            except KiFehler as e:
                if e.input_tokens is not None and e.output_tokens is not None:
                    # Der Anbieter hat den Aufruf abgerechnet (z. B. abgeschnittene Antwort):
                    # der echte Verbrauch zählt zum Budget, auch wenn der User nichts erhält.
                    budget.schliesse_ab(nutzung, cfg, e.input_tokens, e.output_tokens)
                elif not e.unsicher:
                    budget.gib_frei(nutzung)  # sicher nicht abgerechnet (Verbindungsfehler, HTTP ≠ 200)
                # sonst (unsicher, z. B. Lese-Timeout): die Schätzung bleibt gebucht
                raise HttpError(e.status, e.detail)
            # Der Anbieter hat geantwortet (Tokens sind verbraucht) → zählt zum Budget
            budget.schliesse_ab(nutzung, cfg, ergebnis.input_tokens, ergebnis.output_tokens)
            try:
                text_html, teaser, titel = verarbeite_antwort(ergebnis.text)
            except ValueError:
                raise HttpError(502, 'Die Antwort der KI war nicht verwertbar. Bitte versuche es erneut.')
            stand = budget.budget_stand(request.user, cfg)
            return 200, KiEntwurfOut(
                titel=titel,
                text_html=text_html,
                teaser=teaser,
                budget_einheit=cfg.einheit,
                budget_rest=_zahl(stand.rest, cfg.einheit),
                input_tokens=ergebnis.input_tokens,
                output_tokens=ergebnis.output_tokens,
            )
        finally:
            budget.gib_lock_frei(request.user)
            if aufgerufen:
                budget.starte_cooldown(request.user, cfg)

    @staticmethod
    def _limit(e: 'budget.LimitFehler') -> KiLimitOut:
        return KiLimitOut(
            detail=e.detail, grund=e.grund, periode_ende=e.periode_ende, retry_after=e.retry_after,
        )
