"""Tests für die öffentliche Bracket-API (Issue #7)."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Veranstaltung

PUBLIC_LIGEN_URL = '/api/public/ligen'


class PublicLigaDetailModusTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')

    def test_get_liga_includes_modus_satzsystem(self):
        liga = self.make_liga(
            'Satz-Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.SATZSYSTEM
        )
        r = self.get(f'{PUBLIC_LIGEN_URL}/{liga.id}')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['mode'], 1)

    def test_get_liga_includes_modus_kosystem(self):
        liga = self.make_liga(
            'KO-Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM
        )
        r = self.get(f'{PUBLIC_LIGEN_URL}/{liga.id}')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['mode'], 2)

    def test_get_liga_zeigt_geplante_veranstaltung(self):
        # Issue #38: keine Phasen-Einschränkung auf öffentlichen Seiten
        liga = self.make_liga(
            'Geplant-Liga', region=self.region, disziplin=self.disziplin
        )
        veranstaltung = self.make_veranstaltung(
            'Geplante Veranstaltung', liga=liga, ligaleiter=self.staff,
            phase=Veranstaltung.Phase.GEPLANT, sportjahr=datetime.date.today().year,
        )
        r = self.get(f'{PUBLIC_LIGEN_URL}/{liga.id}')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIsNotNone(data['current_event'])
        self.assertEqual(data['current_event']['id'], veranstaltung.id)
        self.assertEqual(data['current_event']['phase'], Veranstaltung.Phase.GEPLANT)


class PublicBracketTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')

    def _setup_ko_veranstaltung(self, groesse=4):
        liga = self.make_liga(
            'KO-Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM
        )
        veranstaltung = self.make_veranstaltung(
            'KO-Veranstaltung', liga=liga, ligaleiter=self.staff, groesse=groesse,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        wettkampftag = self.make_wettkampftag(veranstaltung, tag=1)
        for i in range(groesse):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, veranstaltung, startposition=i + 1)
        r = self.post_json(f'/api/wettkampftage/{wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        return liga, veranstaltung

    def test_bracket_not_available_for_satzsystem_liga(self):
        liga = self.make_liga(
            'Satz-Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.SATZSYSTEM
        )
        r = self.get(f'{PUBLIC_LIGEN_URL}/{liga.id}/bracket')
        self.assertEqual(r.status_code, 409)

    def test_bracket_4er_structure(self):
        liga, veranstaltung = self._setup_ko_veranstaltung(groesse=4)
        r = self.get(f'{PUBLIC_LIGEN_URL}/{liga.id}/bracket?event_id={veranstaltung.id}')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['league_id'], liga.id)
        self.assertEqual(data['event_id'], veranstaltung.id)
        self.assertEqual(data['size'], 4)
        # Halbfinale + Finale + Spiel um Platz 3
        self.assertEqual(len(data['rounds']), 3)
        rund_labels = [r['label'] for r in data['rounds']]
        self.assertEqual(rund_labels, ['Halbfinale', 'Finale', 'Spiel um Platz 3'])

        hf = data['rounds'][0]
        self.assertEqual(len(hf['matches']), 2)
        for m in hf['matches']:
            self.assertIsNotNone(m['home']['team_name'])
            self.assertIsNotNone(m['away']['team_name'])
            self.assertFalse(m['shoot_off_pending'])

        finale = data['rounds'][1]
        self.assertEqual(len(finale['matches']), 1)
        # Noch keine Ergebnisse -> Plätze sind Platzhalter aus HF
        self.assertIsNone(finale['matches'][0]['home']['team_name'])
        self.assertIsNotNone(finale['matches'][0]['home']['placeholder'])

    def test_bracket_8er_structure(self):
        liga, veranstaltung = self._setup_ko_veranstaltung(groesse=8)
        r = self.get(f'{PUBLIC_LIGEN_URL}/{liga.id}/bracket?event_id={veranstaltung.id}')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['size'], 8)
        rund_labels = [r['label'] for r in data['rounds']]
        self.assertEqual(rund_labels, ['Viertelfinale', 'Halbfinale', 'Finale', 'Spiel um Platz 3'])
        self.assertEqual(len(data['rounds'][0]['matches']), 4)

    def test_bracket_no_veranstaltung(self):
        liga = self.make_liga(
            'KO-Liga-Leer', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM
        )
        r = self.get(f'{PUBLIC_LIGEN_URL}/{liga.id}/bracket')
        self.assertEqual(r.status_code, 404)
