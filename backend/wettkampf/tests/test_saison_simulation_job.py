"""Saison-Simulator: Modell, Huey-Job, entprellte Auslöser und Endpoint (Issue #196)."""
import datetime
import json
from unittest import mock

from django.core.cache import cache
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from tests_base import BaseAPITestCase

from wettkampf import tasks
from wettkampf.models import (
    Liga, Mannschaft, Mannschaftsmitglied, Match, Passe, SaisonSimulation, Veranstaltung, Wettkampftag,
    WettkampftagToken,
)
from wettkampf.saison_simulation import berechne_saison_simulation

LAUFEND = Veranstaltung.Phase.LAUFEND
HUEY_QUEUE = {'immediate': False}
HUEY_IMMEDIATE = {'immediate': True}


class SimBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.liga = self.make_liga(modus=Liga.Modus.SATZSYSTEM)
        self.ev = self.make_veranstaltung(liga=self.liga, phase=LAUFEND)
        self.ev.groesse = 4
        self.ev.aufstiegsplaetze, self.ev.abstiegsplaetze = 1, 1
        self.ev.save()
        self.day1 = self.make_wettkampftag(self.ev, tag=1)
        self.day2 = self.make_wettkampftag(self.ev, tag=2)
        self.teams = []
        for i in range(1, 5):
            t = self.make_mannschaft(
                self.make_verein(name=f'V{i}', identifier=f'v{i}'), self.ev, nummer=2 if i == 2 else 1)
            t.startposition = i
            t.save()
            t.mm = Mannschaftsmitglied.objects.create(
                mannschaft=t, vereinsmitglied=self.make_mitglied(t.verein))
            self.teams.append(t)
        self.nr = 0
        self.url = f'/api/public/veranstaltungen/{self.ev.id}/saison-simulation'

    def add_sets(self, count=12, rings=40):
        for t in self.teams:
            for _ in range(count):
                self.nr += 1
                m = Match.objects.create(wettkampftag=self.day1, nr=100 + self.nr, begegnung=1,
                                         mannschaft=t, scheibennummer=1)
                Passe.objects.create(match=m, mannschaftsmitglied=t.mm, lfd_nr=1,
                                     ringzahl_pfeil1=min(rings, 10), ringzahl_pfeil2=max(rings - 10, 0))

    def score_first_match(self):
        Match.objects.create(wettkampftag=self.day1, nr=1, begegnung=1, mannschaft=self.teams[0],
                             scheibennummer=1, matchpunkte=2, satzpunkte=6)
        Match.objects.create(wettkampftag=self.day1, nr=1, begegnung=1, mannschaft=self.teams[1],
                             scheibennummer=2, matchpunkte=0, satzpunkte=2)


class JobTests(SimBase):
    def test_job_stores_and_updates_one_row(self):
        self.score_first_match()
        self.add_sets()
        row = berechne_saison_simulation(self.ev.id)
        self.assertEqual(row.datenstand_tag, 1)
        self.assertEqual(row.anzahl_laeufe, 2000)
        teams = row.ergebnis['teams']
        self.assertEqual(len(teams), 4)
        self.assertEqual({t['current_place'] for t in teams}, {1, 2, 3, 4})
        for t in teams:
            self.assertAlmostEqual(sum(t['place_probabilities']), 100.0, delta=0.3)
            self.assertEqual(t['champion'], t['place_probabilities'][0])
        berechne_saison_simulation(self.ev.id)
        self.assertEqual(SaisonSimulation.objects.filter(veranstaltung=self.ev).count(), 1)

    def test_job_deletes_row_when_not_running(self):
        self.score_first_match()
        self.add_sets()
        berechne_saison_simulation(self.ev.id)
        self.ev.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.ev.save()
        self.assertIsNone(berechne_saison_simulation(self.ev.id))
        self.assertFalse(SaisonSimulation.objects.exists())

    def test_job_deletes_row_for_knockout_league(self):
        SaisonSimulation.objects.create(veranstaltung=self.ev, berechnet_am=datetime.datetime.now(
            datetime.timezone.utc), ergebnis={})
        self.liga.modus = Liga.Modus.KOSYSTEM
        self.liga.save()
        self.assertIsNone(berechne_saison_simulation(self.ev.id))
        self.assertFalse(SaisonSimulation.objects.exists())

    def test_job_marks_too_little_data(self):
        self.score_first_match()
        self.add_sets(count=3)
        row = berechne_saison_simulation(self.ev.id)
        self.assertEqual(row.ergebnis, {'reason': 'not_enough_data'})
        self.assertEqual(row.anzahl_laeufe, 0)

    def test_unknown_event_is_ignored(self):
        self.assertIsNone(berechne_saison_simulation(999999))

    def test_task_runs_in_immediate_mode(self):
        self.score_first_match()
        self.add_sets()
        tasks.simuliere_saison(self.ev.id)
        self.assertTrue(SaisonSimulation.objects.filter(veranstaltung=self.ev).exists())


@override_settings(SAISON_SIMULATION_TRIGGERS=True)
class DebounceTests(SimBase):
    @override_settings(HUEY=HUEY_QUEUE)
    def test_second_trigger_within_a_minute_schedules_nothing(self):
        with mock.patch.object(tasks.simuliere_saison, 'schedule') as schedule:
            tasks.plane_saison_simulation(self.ev.id)
            tasks.plane_saison_simulation(self.ev.id)
        schedule.assert_called_once_with(args=(self.ev.id,), delay=60)

    @override_settings(HUEY=HUEY_QUEUE)
    def test_lock_is_per_event(self):
        with mock.patch.object(tasks.simuliere_saison, 'schedule') as schedule:
            tasks.plane_saison_simulation(1)
            tasks.plane_saison_simulation(2)
        self.assertEqual(schedule.call_count, 2)

    @override_settings(HUEY=HUEY_QUEUE)
    def test_trigger_runs_again_after_lock_expired(self):
        with mock.patch.object(tasks.simuliere_saison, 'schedule') as schedule:
            tasks.plane_saison_simulation(self.ev.id)
            cache.delete(f'saisonsim:{self.ev.id}')
            tasks.plane_saison_simulation(self.ev.id)
        self.assertEqual(schedule.call_count, 2)

    @override_settings(HUEY=HUEY_IMMEDIATE)
    def test_immediate_mode_runs_without_debounce(self):
        with mock.patch.object(tasks, 'simuliere_saison') as task:
            tasks.plane_saison_simulation(self.ev.id)
            tasks.plane_saison_simulation(self.ev.id)
        self.assertEqual(task.call_count, 2)
        task.schedule.assert_not_called()

    @override_settings(HUEY=HUEY_QUEUE)
    def test_scheduling_failure_never_raises(self):
        with mock.patch.object(tasks.simuliere_saison, 'schedule', side_effect=RuntimeError('redis down')):
            with self.assertLogs('wettkampf.tasks', level='ERROR') as logs:
                tasks.plane_saison_simulation(self.ev.id)  # darf nicht werfen
        self.assertIn(str(self.ev.id), logs.output[0])

    def test_triggers_are_off_in_tests_by_default(self):
        with override_settings(SAISON_SIMULATION_TRIGGERS=None):
            with mock.patch.object(tasks.simuliere_saison, 'schedule') as schedule:
                tasks.plane_saison_simulation(self.ev.id)
        schedule.assert_not_called()


@override_settings(SAISON_SIMULATION_TRIGGERS=True, HUEY=HUEY_QUEUE)
class TriggerTests(SimBase):
    def test_phase_change_enqueues(self):
        admin = self.make_staff()
        self.ev.phase = Veranstaltung.Phase.GEPLANT
        self.ev.save()
        with mock.patch.object(tasks.simuliere_saison, 'schedule') as schedule:
            r = self.patch_json(f'/api/veranstaltungen/{self.ev.id}', {'phase': LAUFEND}, admin)
        self.assertEqual(r.status_code, 200, r.content)
        schedule.assert_called_once()

    def test_phase_change_survives_trigger_failure(self):
        admin = self.make_staff()
        self.ev.phase = Veranstaltung.Phase.GEPLANT
        self.ev.save()
        with mock.patch.object(tasks.simuliere_saison, 'schedule', side_effect=RuntimeError('boom')), \
                self.assertLogs('wettkampf.tasks', level='ERROR'):
            r = self.patch_json(f'/api/veranstaltungen/{self.ev.id}', {'phase': LAUFEND}, admin)
        self.assertEqual(r.status_code, 200, r.content)
        self.ev.refresh_from_db()
        self.assertEqual(self.ev.phase, LAUFEND)

    def test_non_phase_update_does_not_enqueue(self):
        admin = self.make_staff()
        with mock.patch.object(tasks.simuliere_saison, 'schedule') as schedule:
            self.patch_json(f'/api/veranstaltungen/{self.ev.id}', {'name': 'Neu'}, admin)
        schedule.assert_not_called()

    def _schusszettel(self, admin):
        home = Match.objects.create(wettkampftag=self.day2, nr=1, begegnung=1,
                                    mannschaft=self.teams[0], scheibennummer=1)
        away = Match.objects.create(wettkampftag=self.day2, nr=1, begegnung=1,
                                    mannschaft=self.teams[1], scheibennummer=2)
        return self.post_json('/api/schusszettel', {
            'match_home': {'id': home.id, 'volleys': []},
            'match_away': {'id': away.id, 'volleys': []},
        }, admin)

    def test_schusszettel_enqueues_and_survives_failure(self):
        admin = self.make_staff()
        with mock.patch.object(tasks.simuliere_saison, 'schedule') as schedule:
            r = self._schusszettel(admin)
        self.assertEqual(r.status_code, 200, r.content)
        schedule.assert_called_once_with(args=(self.ev.id,), delay=60)

    def test_schusszettel_survives_trigger_failure(self):
        admin = self.make_staff()
        with mock.patch.object(tasks.simuliere_saison, 'schedule', side_effect=RuntimeError('boom')), \
                self.assertLogs('wettkampf.tasks', level='ERROR'):
            r = self._schusszettel(admin)
        self.assertEqual(r.status_code, 200, r.content)

    def test_extern_match_patch_enqueues(self):
        self.day1.datum = datetime.date.today()
        self.day1.save()
        token = WettkampftagToken.create_for(self.day1, None)
        token.save()
        home = Match.objects.create(wettkampftag=self.day1, nr=1, begegnung=1,
                                    mannschaft=self.teams[0], scheibennummer=1)
        Match.objects.create(wettkampftag=self.day1, nr=1, begegnung=1,
                             mannschaft=self.teams[1], scheibennummer=2)
        with mock.patch.object(tasks.simuliere_saison, 'schedule') as schedule:
            r = self.client.patch(
                f'/api/extern/matches/{home.id}', data=json.dumps({'passen': []}),
                content_type='application/json', HTTP_AUTHORIZATION=f'Bearer {token.token}')
        self.assertEqual(r.status_code, 200, r.content)
        schedule.assert_called_once_with(args=(self.ev.id,), delay=60)


class EndpointTests(SimBase):
    def test_unknown_and_planned_event_are_404(self):
        self.assertEqual(self.client.get('/api/public/veranstaltungen/999999/saison-simulation').status_code, 404)
        self.ev.phase = Veranstaltung.Phase.GEPLANT
        self.ev.save()
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_not_calculated_yet(self):
        d = self.client.get(self.url).json()
        self.assertFalse(d['available'])
        self.assertEqual(d['reason'], 'not_calculated')
        self.assertEqual(d['teams'], [])

    def test_not_enough_data(self):
        self.score_first_match()
        self.add_sets(count=3)
        berechne_saison_simulation(self.ev.id)
        d = self.client.get(self.url).json()
        self.assertEqual((d['available'], d['reason']), (False, 'not_enough_data'))
        self.assertIsNotNone(d['calculated_at'])

    def test_finished_event_is_not_running(self):
        self.ev.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.ev.save()
        self.assertEqual(self.client.get(self.url).json()['reason'], 'not_running')

    def test_knockout_league(self):
        self.liga.modus = Liga.Modus.KOSYSTEM
        self.liga.save()
        self.assertEqual(self.client.get(self.url).json()['reason'], 'knockout_mode')

    def test_available_result_with_names_and_places(self):
        self.score_first_match()
        self.add_sets()
        berechne_saison_simulation(self.ev.id)
        r = self.client.get(self.url)  # öffentlich, ohne Login
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertTrue(d['available'])
        self.assertIsNone(d['reason'])
        self.assertEqual((d['data_day'], d['runs']), (1, 2000))
        self.assertEqual((d['promotion_places'], d['relegation_places']), (1, 1))
        self.assertEqual([t['current_place'] for t in d['teams']], [1, 2, 3, 4])
        self.assertEqual(d['teams'][0]['name'], 'V1')  # Nummer 1 ohne Nummer
        self.assertIn('V2 2', [t['name'] for t in d['teams']])  # ab Nummer 2 mit Nummer
        for t in d['teams']:
            self.assertEqual(len(t['place_probabilities']), 4)
            self.assertEqual(t['champion'], t['place_probabilities'][0])

    def test_constant_query_count_and_no_calculation(self):
        self.score_first_match()
        self.add_sets()
        berechne_saison_simulation(self.ev.id)
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertLessEqual(len(ctx), 3)  # Veranstaltung(+Liga), gespeicherte Zeile, Mannschaften
        with mock.patch('wettkampf.public_api.SaisonSimulation.objects') as objs:
            objs.filter.return_value.first.return_value = None
            self.assertEqual(self.client.get(self.url).json()['reason'], 'not_calculated')
