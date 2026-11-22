"""Gemeinsames Matchmodell (Issue #191 Matchprognose, #195 Saison-Simulator).

Aus den Satzsummen zweier Mannschaften (Ringe nach Strafpunkten) wird je Satz eine diskrete
Normalverteilung über 0..60 Ringe gebildet; daraus folgen je Satz Sieg / 1:1 / Niederlage und per
Zustands-DP die exakte Verteilung der **Endergebnisse** (Satzpunkte A:B). Keine Zufallszahlen.
"""
import math
import statistics
from collections import defaultdict

from .models import Match, Passe

BEST_MATCH_FINISHED_SET_POINTS = 6  # a match ends once one side has >= 6 set points (or 5:5)
MODEL_MIN_STD = 1.0  # floor for the ring std dev (avoids degenerate distributions)
MODEL_MAX_RINGS = 60  # team set = 3 shooters x 2 arrows x 10 rings


def team_set_sums(team_ids) -> dict[int, list[int]]:
    """Completed team set sums (rings minus penalty points) per team, using a constant number of
    queries: one for the matches (penalties) and one aggregating query over the Passen."""
    from django.db.models import Count, F, Q, Sum

    penalties = {
        row['id']: row
        for row in Match.objects.filter(mannschaft_id__in=team_ids).values(
            'id', 'mannschaft_id', *[f'strafpunkte_satz{i}' for i in range(1, 6)]
        )
    }
    sums: dict[int, list[int]] = {tid: [] for tid in team_ids}
    rows = (
        Passe.objects.filter(match_id__in=penalties.keys())
        .order_by()
        .values('match_id', 'lfd_nr')
        .annotate(
            total=Sum(F('ringzahl_pfeil1') + F('ringzahl_pfeil2')),
            incomplete=Count(
                'id', filter=Q(ringzahl_pfeil1__isnull=True) | Q(ringzahl_pfeil2__isnull=True)
            ),
        )
    )
    for row in rows:
        if row['incomplete'] or not 1 <= row['lfd_nr'] <= 5:
            continue
        match = penalties[row['match_id']]
        penalty = match[f"strafpunkte_satz{row['lfd_nr']}"] or 0
        sums[match['mannschaft_id']].append(max(0, row['total'] - penalty))
    return sums


def ring_distribution_from_moments(mean: float, std: float) -> list[float]:
    """Discrete normal distribution of a team set sum over 0..60 rings (continuity correction,
    tails folded into 0 and 60). `std` is floored at MODEL_MIN_STD."""
    std = max(std, MODEL_MIN_STD)

    def cdf(x: float) -> float:
        return 0.5 * (1 + math.erf((x - mean) / (std * math.sqrt(2))))

    top = MODEL_MAX_RINGS
    pmf = []
    for x in range(top + 1):
        lo = 0.0 if x == 0 else cdf(x - 0.5)
        hi = 1.0 if x == top else cdf(x + 0.5)
        pmf.append(hi - lo)
    return pmf


def ring_distribution(values: list[int]) -> list[float]:
    return ring_distribution_from_moments(statistics.fmean(values), statistics.pstdev(values))


def match_outcome(p_own: list[float], p_other: list[float]) -> dict:
    """Exact outcome distribution of a match between two set-sum distributions.

    Per set: 2:0 / 0:2 for the higher sum, 1:1 on equal sums > 0, nothing on 0:0. A match ends at
    >= 6 set points; anything undecided after 5 sets counts as 5:5 (draw). Returns win/draw/loss,
    the most probable final result `likely` and `finals` = {(own, other): probability}.
    """
    cum_other = []
    acc = 0.0
    for p in p_other:
        acc += p
        cum_other.append(acc)
    p_win = sum(p_own[x] * cum_other[x - 1] for x in range(1, len(p_own)))
    p_draw = sum(p_own[x] * p_other[x] for x in range(1, len(p_own)))
    p_nothing = p_own[0] * p_other[0]
    p_loss = max(0.0, 1.0 - p_win - p_draw - p_nothing)
    steps = ((2, 0, p_win), (1, 1, p_draw), (0, 2, p_loss), (0, 0, p_nothing))

    live = {(0, 0): 1.0}
    win = loss = 0.0
    done_draw = 0.0
    finals: dict = defaultdict(float)  # final set points (own, other) → probability
    for _ in range(5):
        nxt: dict = defaultdict(float)
        for (a, b), prob in live.items():
            for da, db, p in steps:
                q = prob * p
                if q == 0.0:
                    continue
                na, nb = a + da, b + db
                if na >= BEST_MATCH_FINISHED_SET_POINTS or nb >= BEST_MATCH_FINISHED_SET_POINTS:
                    finals[(na, nb)] += q
                    if na > nb:
                        win += q
                    else:
                        loss += q
                else:
                    nxt[(na, nb)] += q
        live = nxt
    for (a, b), prob in live.items():  # after 5 sets: not decided → draw
        finals[(5, 5)] += prob  # undecided after 5 sets counts as 5:5
        done_draw += prob
    # Most probable final result; exact ties: closer result first, then higher own score.
    likely = max(finals, key=lambda k: (round(finals[k], 12), -abs(k[0] - k[1]), k[0]))
    return {'win': win, 'draw': done_draw, 'loss': loss, 'likely': likely, 'finals': dict(finals)}


def forecast_match(own: list[int], other: list[int]) -> dict:
    """Match outcome probabilities (win/draw/loss) and most probable result from the teams' set sums."""
    result = match_outcome(ring_distribution(own), ring_distribution(other))
    return {k: result[k] for k in ('win', 'draw', 'loss', 'likely')}
