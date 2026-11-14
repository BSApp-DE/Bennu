"""Budget pro User und Periode, Parallel-Lock und Cooldown (Issue #154).

Das Budget zählt nur erfolgreiche Aufrufe (`KiNutzung.status == ok`). Ein einzelner Aufruf kann
das Budget geringfügig überschreiten (begrenzt durch Prompt-Limit und `max_tokens`) — das ist
bewusst akzeptiert, ein globales Kostenlimit gehört an den API-Key des Anbieters.

Lock und Cooldown liegen im Django-Cache; mit mehreren Gunicorn-Workern muss ein gemeinsamer
Cache (DB-Cache/Redis) konfiguriert sein (siehe CLAUDE.md, MFA-Cache)."""
import datetime
import time
from dataclasses import dataclass
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from .config import EINHEIT_EUR, KiConfig
from .models import KiNutzung

_MIO = Decimal(1_000_000)
_CENT = Decimal('0.000001')


class LimitFehler(Exception):
    """Aufruf wird aus Limit-Gründen abgelehnt (→ HTTP 429)."""

    def __init__(self, grund: str, detail: str, periode_ende: datetime.datetime | None = None,
                 retry_after: int | None = None):
        super().__init__(detail)
        self.grund = grund  # 'budget' | 'cooldown' | 'parallel'
        self.detail = detail
        self.periode_ende = periode_ende
        self.retry_after = retry_after


@dataclass(frozen=True)
class BudgetStand:
    gesamt: Decimal
    verbraucht: Decimal
    rest: Decimal
    periode_start: datetime.datetime
    periode_ende: datetime.datetime


def periode_grenzen(periode: str, jetzt: datetime.datetime | None = None):
    """Start (inklusive) und Ende (exklusive) der aktuellen Periode in der Projekt-Zeitzone."""
    tz = ZoneInfo(settings.TIME_ZONE)
    lokal = (jetzt or timezone.now()).astimezone(tz)
    heute = lokal.date()
    if periode == 'tag':
        start_d, ende_d = heute, heute + datetime.timedelta(days=1)
    elif periode == 'woche':  # ISO-Woche, Montag 00:00
        start_d = heute - datetime.timedelta(days=heute.weekday())
        ende_d = start_d + datetime.timedelta(days=7)
    else:  # monat
        start_d = heute.replace(day=1)
        ende_d = (start_d + datetime.timedelta(days=32)).replace(day=1)
    midnight = datetime.time.min
    return (
        datetime.datetime.combine(start_d, midnight, tzinfo=tz),
        datetime.datetime.combine(ende_d, midnight, tzinfo=tz),
    )


def berechne_kosten(cfg: KiConfig, input_tokens: int, output_tokens: int) -> Decimal:
    """Kosten in EUR aus den echten Token-Zahlen und den manuell gepflegten Preisen je 1 Mio."""
    kosten = (
        Decimal(input_tokens) * cfg.preis_input + Decimal(output_tokens) * cfg.preis_output
    ) / _MIO
    return kosten.quantize(_CENT)


def verbrauch(user, cfg: KiConfig, start, ende) -> Decimal:
    qs = KiNutzung.objects.filter(
        user_id=user.pk, status=KiNutzung.Status.OK, zeitpunkt__gte=start, zeitpunkt__lt=ende,
    )
    if cfg.einheit == EINHEIT_EUR:
        summe = qs.aggregate(s=Sum('kosten_eur'))['s']
    else:
        summe = qs.aggregate(s=Sum(F('input_tokens') + F('output_tokens')))['s']
    return Decimal(summe or 0)


def budget_stand(user, cfg: KiConfig) -> BudgetStand:
    start, ende = periode_grenzen(cfg.periode)
    verbraucht = verbrauch(user, cfg, start, ende)
    return BudgetStand(
        gesamt=cfg.budget,
        verbraucht=verbraucht,
        rest=max(cfg.budget - verbraucht, Decimal(0)),
        periode_start=start,
        periode_ende=ende,
    )


def pruefe_budget(user, cfg: KiConfig) -> None:
    """Günstige Vorabprüfung ohne Schreibzugriff (eine Aggregat-Abfrage): 429, wenn das Budget der
    Periode aufgebraucht ist. Die verbindliche Prüfung samt Reservierung bleibt `reserviere`."""
    stand = budget_stand(user, cfg)
    if stand.verbraucht >= cfg.budget:
        raise LimitFehler(
            'budget', 'Dein KI-Budget für diese Periode ist aufgebraucht.',
            periode_ende=stand.periode_ende,
        )


def reserviere(user, liga, cfg: KiConfig, schaetzung: tuple[int, int] | None = None) -> KiNutzung:
    """Prüft das Budget und legt vor dem LLM-Call eine Zeile an, die nach dem Aufruf auf den echten
    Verbrauch korrigiert wird. Die Prüfung läuft in einer Transaktion mit Zeilen-Sperre auf dem
    User (PostgreSQL), damit parallele Anfragen desselben Users serialisiert werden.

    Mit `schaetzung=(Input-Tokens, max. Output-Tokens)` wird eine **zählende** Reservierung gebucht
    (Status `ok`, pessimistische Werte): Bricht der Worker mitten im Aufruf ab, bleibt der Betrag
    gebucht (Security-Review M3, Issue #160). Ohne Schätzung entsteht wie bisher eine nicht
    zählende Zeile (Status `fehler`)."""
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        stand = budget_stand(user, cfg)
        if stand.verbraucht >= cfg.budget:
            raise LimitFehler(
                'budget',
                'Dein KI-Budget für diese Periode ist aufgebraucht.',
                periode_ende=stand.periode_ende,
            )
        if schaetzung is None:
            return KiNutzung.objects.create(user_id=user.pk, liga=liga)
        tokens_in, tokens_out = schaetzung
        return KiNutzung.objects.create(
            user_id=user.pk, liga=liga, status=KiNutzung.Status.OK,
            input_tokens=tokens_in, output_tokens=tokens_out,
            kosten_eur=berechne_kosten(cfg, tokens_in, tokens_out),
        )


def schliesse_ab(nutzung: KiNutzung, cfg: KiConfig, input_tokens: int, output_tokens: int) -> None:
    nutzung.input_tokens = input_tokens
    nutzung.output_tokens = output_tokens
    nutzung.kosten_eur = berechne_kosten(cfg, input_tokens, output_tokens)
    nutzung.status = KiNutzung.Status.OK
    nutzung.save(update_fields=['input_tokens', 'output_tokens', 'kosten_eur', 'status'])


def schaetze_input_tokens(messages: list[dict]) -> int:
    """Grobe, eher großzügige Schätzung der Prompt-Tokens (deutscher Text ≈ 3 Zeichen je Token)."""
    zeichen = sum(len(str(m.get('content', ''))) for m in messages)
    return zeichen // 3 + 1


def gib_frei(nutzung: KiNutzung) -> None:
    """Reservierung zurücknehmen: der Aufruf wurde sicher nicht abgerechnet."""
    nutzung.input_tokens = 0
    nutzung.output_tokens = 0
    nutzung.kosten_eur = 0
    nutzung.status = KiNutzung.Status.FEHLER
    nutzung.save(update_fields=['input_tokens', 'output_tokens', 'kosten_eur', 'status'])


# ── Parallel-Lock und Cooldown ────────────────────────────────────────────────

def _lock_key(user_id) -> str:
    return f'ki:lock:{user_id}'


def _cooldown_key(user_id) -> str:
    return f'ki:cooldown:{user_id}'


def hole_lock(user, cfg: KiConfig) -> None:
    """Genau ein laufender Aufruf pro User; der Lock läuft nach Timeout+Puffer von selbst ab."""
    if not cache.add(_lock_key(user.pk), '1', int(cfg.timeout) + 15):
        raise LimitFehler('parallel', 'Es läuft bereits ein KI-Entwurf von Dir. Bitte warte kurz.',
                          retry_after=5)
    if cfg.cooldown > 0:
        bis = cache.get(_cooldown_key(user.pk))
        rest = int(bis - time.time()) + 1 if bis else 0
        if rest > 0:
            gib_lock_frei(user)
            raise LimitFehler(
                'cooldown', f'Bitte warte noch {rest} Sekunden bis zum nächsten KI-Entwurf.',
                retry_after=rest,
            )


def gib_lock_frei(user) -> None:
    cache.delete(_lock_key(user.pk))


def starte_cooldown(user, cfg: KiConfig) -> None:
    if cfg.cooldown > 0:
        cache.set(_cooldown_key(user.pk), time.time() + cfg.cooldown, cfg.cooldown)
