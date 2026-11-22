"""Issues #118/#120/#121 — Zugangscode nur für Ligaleiter/Staff, Passen atomar ersetzen, Wertebereiche."""
import datetime
import json

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied
from wettkampf.models import (
    Mannschaft, Mannschaftsmitglied, Match, Passe, Wettkampftag, WettkampftagPin, WettkampftagToken,
)


class TokenZugriffTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)
        self.v = self.make_veranstaltung(liga=self.liga)
        self.wtag = self.make_wettkampftag(self.v)
        self.url = f'/api/wettkampftage/{self.wtag.id}/token'
        self.leiter = self.grant(self.make_user('leiter'), 'change_liga', 'view_wettkampftag', 'change_wettkampftag')
        self.liga.verantwortlicher = self.leiter
        self.liga.save()
        self.co = self.grant(self.make_user('co'), 'change_liga', 'view_wettkampftag', 'change_wettkampftag')
        self.liga.co_verantwortliche.add(self.co)
        self.fremd = self.grant(self.make_user('fremd'), 'change_liga', 'view_wettkampftag', 'change_wettkampftag')
        self.ausrichter = self.grant(
            self.make_user('ausrichter'), 'run_wettkampftag', 'view_wettkampftag', 'change_wettkampftag',
        )
        self.staff = self.make_staff()

    def test_verantwortliche_und_staff_duerfen_alles(self):
        for user in (self.leiter, self.co, self.staff):
            self.assertEqual(self.post_json(self.url, {}, user=user).status_code, 200)
            self.assertEqual(self.get(self.url, user=user).status_code, 200)
            self.assertEqual(self.delete(self.url, user=user).status_code, 204)

    def test_ausrichter_und_fremder_ligaleiter_gesperrt(self):
        self.post_json(self.url, {}, user=self.staff)
        for user in (self.ausrichter, self.fremd):
            self.assertEqual(self.get(self.url, user=user).status_code, 403)
            self.assertEqual(self.post_json(self.url, {}, user=user).status_code, 403)
            self.assertEqual(self.delete(self.url, user=user).status_code, 403)
        self.assertTrue(WettkampftagPin.objects.filter(wettkampftag=self.wtag).exists())

    def test_unbekannter_wettkampftag_404(self):
        self.assertEqual(self.get('/api/wettkampftage/999999/token', user=self.staff).status_code, 404)


class PassenSpeichernBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='V1', identifier='v1')
        self.verein2 = self.make_verein(region=self.region, name='V2', identifier='v2')
        liga = self.make_liga(region=self.region)
        veranstaltung = self.make_veranstaltung(liga=liga, groesse=4)
        self.wtag = Wettkampftag.objects.create(
            veranstaltung=veranstaltung, tag=1, datum=datetime.date.today(),
        )
        veranstaltung.phase = veranstaltung.Phase.LAUFEND
        veranstaltung.save()
        self.token = WettkampftagToken.create_for(self.wtag, None)
        self.token.save()
        m1 = Mannschaft.objects.create(verein=self.verein, sportjahr=2025, nummer=1, veranstaltung=veranstaltung)
        m2 = Mannschaft.objects.create(verein=self.verein2, sportjahr=2025, nummer=1, veranstaltung=veranstaltung)
        self.mm1 = self._mm(m1, self.verein, 'H001')
        self.mm2 = self._mm(m2, self.verein2, 'A001')
        self.match1 = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=m1, scheibennummer=1)
        self.match2 = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=m2, scheibennummer=2)
        Passe.objects.create(match=self.match1, mannschaftsmitglied=self.mm1, lfd_nr=1,
                             ringzahl_pfeil1=9, ringzahl_pfeil2=8)

    @staticmethod
    def _mm(mannschaft, verein, nr):
        vm = Vereinsmitglied.objects.create(
            vorname='A', nachname=nr, geburtsjahr=1990, nationalitaet='DE', mitgliedsnummer=nr,
            verein=verein, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        return Mannschaftsmitglied.objects.create(mannschaft=mannschaft, vereinsmitglied=vm, rueckennummer=1)

    def _extern(self, payload):
        return self.client.patch(
            f'/api/extern/matches/{self.match1.id}', data=json.dumps(payload),
            content_type='application/json', HTTP_AUTHORIZATION=f'Bearer {self.token.token}',
        )

    def _passe(self, mm_id, lfd_nr=1, p1=10, p2=10):
        return {'mannschaftsmitglied_id': mm_id, 'lfd_nr': lfd_nr, 'ringzahl_pfeil1': p1, 'ringzahl_pfeil2': p2}

    def _passe_web(self, mm_id, lfd_nr=1, p1=10, p2=10):
        return {'team_member_id': mm_id, 'sequence_number': lfd_nr, 'ring_value_arrow1': p1, 'ring_value_arrow2': p2}

    def assert_alte_passe_erhalten(self):
        passen = list(Passe.objects.filter(match=self.match1))
        self.assertEqual(len(passen), 1)
        self.assertEqual((passen[0].ringzahl_pfeil1, passen[0].ringzahl_pfeil2), (9, 8))


class ExternWertebereichTests(PassenSpeichernBase):
    def test_ungueltige_werte_422_und_passen_unveraendert(self):
        ungueltig = [
            {'passen': [self._passe(self.mm1.id, p1=11)]},
            {'passen': [self._passe(self.mm1.id, p2=-1)]},
            {'passen': [self._passe(self.mm1.id, lfd_nr=0)]},
            {'passen': [self._passe(self.mm1.id, lfd_nr=6)]},
            {'strafpunkte_satz1': -10},
            {'strafpunkte_satz3': 61},
        ]
        for payload in ungueltig:
            with self.subTest(payload=payload):
                self.assertEqual(self._extern(payload).status_code, 422)
        self.assert_alte_passe_erhalten()

    def test_grenzwerte_und_beliebige_strafpunkte_erlaubt(self):
        r = self._extern({
            'strafpunkte_satz1': 60, 'strafpunkte_satz2': 7, 'strafpunkte_satz3': 0,
            'passen': [self._passe(self.mm1.id, lfd_nr=5, p1=0, p2=10)],
        })
        self.assertEqual(r.status_code, 200)
        self.match1.refresh_from_db()
        self.assertEqual((self.match1.strafpunkte_satz1, self.match1.strafpunkte_satz2), (60, 7))


class PassenAtomarTests(PassenSpeichernBase):
    def test_extern_fremder_schuetze_laesst_alte_passen_stehen(self):
        r = self._extern({'passen': [self._passe(self.mm1.id, lfd_nr=2), self._passe(self.mm2.id, lfd_nr=3)]})
        self.assertEqual(r.status_code, 404)
        self.assert_alte_passe_erhalten()

    def test_extern_doppelte_passe_400_alte_passen_bleiben(self):
        r = self._extern({'passen': [self._passe(self.mm1.id, lfd_nr=2), self._passe(self.mm1.id, lfd_nr=2)]})
        self.assertEqual(r.status_code, 400)
        self.assert_alte_passe_erhalten()

    def test_extern_strafpunkte_werden_bei_fehler_nicht_gespeichert(self):
        r = self._extern({'strafpunkte_satz1': 20, 'passen': [self._passe(self.mm2.id)]})
        self.assertEqual(r.status_code, 404)
        self.match1.refresh_from_db()
        self.assertEqual(self.match1.strafpunkte_satz1, 0)

    def test_schusszettel_fremder_schuetze_laesst_alte_passen_stehen(self):
        staff = self.make_staff()
        payload = {
            'match_home': {'id': self.match1.id, 'volleys': [self._passe_web(self.mm2.id)]},
            'match_away': {'id': self.match2.id, 'volleys': []},
        }
        r = self.post_json('/api/schusszettel', payload, user=staff)
        self.assertEqual(r.status_code, 404)
        self.assert_alte_passe_erhalten()

    def test_schusszettel_wertebereich_422(self):
        staff = self.make_staff()
        for bad in (self._passe_web(self.mm1.id, p1=11), self._passe_web(self.mm1.id, lfd_nr=6)):
            payload = {
                'match_home': {'id': self.match1.id, 'volleys': [bad]},
                'match_away': {'id': self.match2.id, 'volleys': []},
            }
            self.assertEqual(self.post_json('/api/schusszettel', payload, user=staff).status_code, 422)
        payload = {
            'match_home': {'id': self.match1.id, 'penalty_points_set2': -10, 'volleys': []},
            'match_away': {'id': self.match2.id, 'volleys': []},
        }
        self.assertEqual(self.post_json('/api/schusszettel', payload, user=staff).status_code, 422)
        self.assert_alte_passe_erhalten()

    def test_schusszettel_gueltig_ersetzt_passen(self):
        staff = self.make_staff()
        payload = {
            'match_home': {'id': self.match1.id, 'volleys': [self._passe_web(self.mm1.id, lfd_nr=2, p1=7, p2=6)]},
            'match_away': {'id': self.match2.id, 'volleys': []},
        }
        self.assertEqual(self.post_json('/api/schusszettel', payload, user=staff).status_code, 200)
        self.assertEqual(
            list(Passe.objects.filter(match=self.match1).values_list('lfd_nr', 'ringzahl_pfeil1')), [(2, 7)],
        )
