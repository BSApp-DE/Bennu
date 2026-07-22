"""Tests für Verein-/Ligaleiter-Anreicherung der Empfänger-Optionen (Issue #144)."""
from tests_base import BaseAPITestCase

NACHRICHTEN_URL = '/api/nachrichten'


class EmpfaengerOptionenVereinTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)
        self.ligaleiter = self.grant(self.make_user('ligaleiter'), 'change_liga')
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

        self.verein = self.make_verein(name='SV Musterstadt', region=self.region)
        self.sportleiter = self.grant(self.make_user('sportleiter'), 'manage_own_verein')
        self.verein.mitarbeiter.add(self.sportleiter)

        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        self.make_mannschaft(verein=self.verein, veranstaltung=self.veranstaltung)

    def test_sportleiter_option_enthaelt_verein_und_rolle(self):
        r = self.get(f'{NACHRICHTEN_URL}/empfaenger-optionen', user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        option = next(o for o in r.json() if o['username'] == 'sportleiter')
        self.assertEqual(option['vereine'], ['SV Musterstadt'])
        self.assertEqual(option['rolle'], 'sportleiter')

    def test_ligaleiter_option_hat_rolle_ligaleiter_und_keinen_verein(self):
        r = self.get(f'{NACHRICHTEN_URL}/empfaenger-optionen', user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        option = next(o for o in r.json() if o['username'] == 'ligaleiter')
        self.assertEqual(option['rolle'], 'ligaleiter')
        self.assertEqual(option['vereine'], [])

    def test_verein_empfaenger_endpoint_enthaelt_verein_name(self):
        r = self.get(
            f'{NACHRICHTEN_URL}/verein-empfaenger?verein_id={self.verein.id}&rolle=sportleiter',
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 200)
        option = next(o for o in r.json() if o['username'] == 'sportleiter')
        self.assertEqual(option['vereine'], ['SV Musterstadt'])
