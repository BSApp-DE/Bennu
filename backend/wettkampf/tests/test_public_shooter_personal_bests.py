"""Tests für `GET /api/public/shooters/{member_id}/personal-bests` (Issue #181)."""
import datetime

from tests_base import BaseAPITestCase

from wettkampf.api.scoring import _calc_und_speichere_punkte
from wettkampf.models import Mannschaftsmitglied, Match, Passe, Veranstaltung, Wettkampftag

LAUFEND = Veranstaltung.Phase.LAUFEND
GEPLANT = Veranstaltung.Phase.GEPLANT


class PersonalBestsTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.verein = self.make_verein(name='Heim', identifier='heim')
        self.member = self.make_mitglied(self.verein)
        self.opp_verein = self.make_verein(name='Gast', identifier='gast')
        self.nr = 0
        self.ev_cache = {}

    def event(self, sportjahr=2025, phase=LAUFEND):
        key = (sportjahr, phase)
        if key not in self.ev_cache:
            ev = self.make_veranstaltung(name=f'V{sportjahr}{phase}', sportjahr=sportjahr, phase=phase)
            mine = self.make_mannschaft(self.verein, ev, sportjahr=sportjahr)
            opp = self.make_mannschaft(self.opp_verein, ev, sportjahr=sportjahr, nummer=2)
            self.ev_cache[key] = (
                ev, mine, opp,
                Mannschaftsmitglied.objects.create(mannschaft=mine, vereinsmitglied=self.member),
                Mannschaftsmitglied.objects.create(
                    mannschaft=opp, vereinsmitglied=self.make_mitglied(self.opp_verein, vorname='Ola')
                ),
            )
        return self.ev_cache[key]

    def match(self, mine, theirs, tag=1, date=(2025, 9, 1), sportjahr=2025, phase=LAUFEND,
              member_home=True, calc=True):
        """mine: Passen des Schützen [(pfeil1, pfeil2)]; theirs: Ringsumme des Gegners je Satz."""
        ev, my_team, opp_team, my_mm, opp_mm = self.event(sportjahr, phase)
        day, _ = Wettkampftag.objects.get_or_create(
            veranstaltung=ev, tag=tag, defaults={'datum': datetime.date(*date)}
        )
        self.nr += 1
        mine_scheibe, opp_scheibe = (1, 2) if member_home else (2, 1)
        m_mine = Match.objects.create(wettkampftag=day, nr=self.nr, begegnung=1, mannschaft=my_team,
                                      scheibennummer=mine_scheibe)
        m_opp = Match.objects.create(wettkampftag=day, nr=self.nr, begegnung=1, mannschaft=opp_team,
                                     scheibennummer=opp_scheibe)
        for i, (a, b) in enumerate(mine, start=1):
            Passe.objects.create(match=m_mine, mannschaftsmitglied=my_mm, lfd_nr=i,
                                 ringzahl_pfeil1=a, ringzahl_pfeil2=b)
        for i, total in enumerate(theirs, start=1):
            Passe.objects.create(match=m_opp, mannschaftsmitglied=opp_mm, lfd_nr=i,
                                 ringzahl_pfeil1=min(total, 10), ringzahl_pfeil2=max(total - 10, 0))
        if calc:
            home, away = (m_mine, m_opp) if member_home else (m_opp, m_mine)
            _calc_und_speichere_punkte(home, away)
        return m_mine, m_opp

    def url(self, member_id=None, event_id=None):
        u = f'/api/public/shooters/{member_id or self.member.id}/personal-bests'
        return u + (f'?event_id={event_id}' if event_id is not None else '')

    def test_happy_path_unauthenticated(self):
        # 3 Sätze, Schütze gewinnt alle (3·2 = 6 Satzpunkte → beendet): Ringe 20+18+16 = 54 / 6 Pfeile
        m_mine, _ = self.match([(10, 10), (9, 9), (8, 8)], [5, 5, 5], tag=2, date=(2025, 9, 15))
        r = self.client.get(self.url())
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertIsNone(d['event_id'])
        bs = d['best_set']
        self.assertEqual((bs['rings'], bs['set_number']), (20, 1))
        self.assertEqual((bs['match_day_number'], bs['date']), (2, '2025-09-15'))
        self.assertEqual((bs['season'], bs['opponent_name']), ('2025/2026', 'Gast 2'))
        self.assertEqual(bs['match_id'], m_mine.id)
        bm = d['best_match']
        self.assertEqual(bm['average'], 9.0)
        self.assertEqual((bm['rings'], bm['arrow_count'], bm['pass_count']), (54, 6, 3))
        self.assertEqual(bm['match_id'], m_mine.id)
        self.assertEqual(bm['opponent_name'], 'Gast 2')
        ev, *_ = self.event()
        self.assertEqual(bs['league_id'], ev.liga_id)
        self.assertEqual(bm['league_id'], ev.liga_id)

    def test_match_id_is_home_match_when_member_is_away(self):
        m_mine, m_opp = self.match([(10, 10)] * 3, [0, 0, 0], member_home=False)
        d = self.client.get(self.url()).json()
        self.assertEqual(d['best_set']['match_id'], m_opp.id)
        self.assertEqual(d['best_match']['match_id'], m_opp.id)

    def test_best_set_ties_earliest_date_then_lower_set_number(self):
        self.match([(10, 10), (10, 10), (1, 1)], [0, 0, 0], tag=2, date=(2025, 10, 1))
        early, _ = self.match([(5, 5), (10, 10), (1, 1)], [0, 0, 0], tag=1, date=(2025, 9, 1))
        d = self.client.get(self.url()).json()
        self.assertEqual(d['best_set']['rings'], 20)
        self.assertEqual(d['best_set']['match_day_number'], 1)
        self.assertEqual(d['best_set']['set_number'], 2)
        self.assertEqual(d['best_set']['match_id'], early.id)
        # gleiche Passe-Summe im selben Match → niedrigere Satznummer
        Passe.objects.all().delete()
        Match.objects.all().delete()
        self.match([(10, 10), (10, 10), (10, 10)], [0, 0, 0])
        self.assertEqual(self.client.get(self.url()).json()['best_set']['set_number'], 1)

    def test_three_pass_vs_five_pass_match_compared_by_average(self):
        # 3 Sätze (beendet, Schnitt 9.0) gegen 5 Sätze (beendet, Schnitt 8.4, höhere Ringsumme 84)
        short, _ = self.match([(9, 9)] * 3, [0, 0, 0], tag=1, date=(2025, 9, 1))
        self.match([(9, 9), (9, 9), (8, 8), (8, 8), (8, 8)], [0, 0, 20, 20, 20], tag=2, date=(2025, 9, 8))
        bm = self.client.get(self.url()).json()['best_match']
        self.assertEqual(bm['average'], 9.0)
        self.assertEqual(bm['pass_count'], 3)
        self.assertEqual(bm['match_id'], short.id)

    def test_unfinished_encounter_ignored_for_best_match_but_not_best_set(self):
        # nur 2 Sätze gespielt → 4 Satzpunkte, noch nicht beendet
        self.match([(10, 10), (10, 10)], [0, 0], tag=1)
        done, _ = self.match([(5, 5)] * 3, [0, 0, 0], tag=2, date=(2025, 9, 8))
        d = self.client.get(self.url()).json()
        self.assertEqual(d['best_set']['rings'], 20)
        self.assertEqual(d['best_match']['average'], 5.0)
        self.assertEqual(d['best_match']['match_id'], done.id)

    def test_only_unfinished_encounters_gives_no_best_match(self):
        self.match([(10, 10), (10, 10)], [0, 0])
        d = self.client.get(self.url()).json()
        self.assertIsNotNone(d['best_set'])
        self.assertIsNone(d['best_match'])

    def test_five_five_counts_as_finished(self):
        # Sätze: 2x gewonnen, 2x verloren, 1x gleich → 5:5
        self.match([(10, 10), (10, 10), (1, 1), (1, 1), (5, 5)], [5, 5, 20, 20, 10])
        bm = self.client.get(self.url()).json()['best_match']
        self.assertIsNotNone(bm)
        self.assertEqual(bm['pass_count'], 5)

    def test_encounter_without_calculated_points_not_finished(self):
        self.match([(10, 10)] * 3, [0, 0, 0], calc=False)
        self.assertIsNone(self.client.get(self.url()).json()['best_match'])

    def test_best_match_tie_more_arrows_then_earlier_date(self):
        self.match([(9, 9)] * 3, [0, 0, 0], tag=1, date=(2025, 9, 1))  # Schnitt 9.0, 6 Pfeile
        longer, _ = self.match([(9, 9)] * 4, [0, 0, 0, 0], tag=2, date=(2025, 9, 8))  # 9.0, 8 Pfeile
        bm = self.client.get(self.url()).json()['best_match']
        self.assertEqual(bm['arrow_count'], 8)
        self.assertEqual(bm['match_id'], longer.id)

    def test_incomplete_passe_ignored(self):
        self.match([(10, 10), (None, 5), (9, 9), (9, 9)], [0, 0, 0, 0])
        d = self.client.get(self.url()).json()
        self.assertEqual(d['best_match']['pass_count'], 3)

    def test_season_filter_vs_all(self):
        ev1, *_ = self.event(2025)
        self.match([(5, 5)] * 3, [0, 0, 0], sportjahr=2025)
        self.match([(10, 10)] * 3, [0, 0, 0], sportjahr=2024, date=(2024, 9, 1))
        d_all = self.client.get(self.url()).json()
        self.assertEqual(d_all['best_set']['rings'], 20)
        self.assertEqual(d_all['best_set']['season'], '2024/2025')
        d_one = self.client.get(self.url(event_id=ev1.id)).json()
        self.assertEqual(d_one['event_id'], ev1.id)
        self.assertEqual(d_one['best_set']['rings'], 10)
        self.assertEqual(d_one['best_match']['average'], 5.0)

    def test_empty_data(self):
        d = self.client.get(self.url()).json()
        self.assertIsNone(d['best_set'])
        self.assertIsNone(d['best_match'])

    def test_phase_1_and_404s(self):
        self.match([(10, 10)] * 3, [0, 0, 0], phase=GEPLANT)
        ev, *_ = self.event(2025, GEPLANT)
        self.assertEqual(self.client.get(self.url(event_id=ev.id)).status_code, 404)
        self.assertIsNone(self.client.get(self.url()).json()['best_set'])  # Phase 1 zählt nicht
        self.assertEqual(self.client.get(self.url(member_id=999999)).status_code, 404)
        self.assertEqual(self.client.get(self.url(event_id=999999)).status_code, 404)

    def test_member_without_scores_in_event_404(self):
        self.match([(10, 10)] * 3, [0, 0, 0])
        ev, *_ = self.event()
        other = self.make_mitglied(self.verein, vorname='Eva', nachname='Muster')
        self.assertEqual(self.client.get(self.url(member_id=other.id, event_id=ev.id)).status_code, 404)

    def test_anonymised_member_ok(self):
        from django.utils import timezone
        self.match([(7, 8)] * 3, [0, 0, 0])
        self.member.vorname = 'Anonym'
        self.member.nachname = '[DSGVO-gelöscht]'
        self.member.dsgvo_geloescht_am = timezone.now()
        self.member.save()
        self.assertEqual(self.client.get(self.url()).json()['best_set']['rings'], 15)
