"""Tests für die externe API (Treffererfassung) — KO-System Stechen-Unterstützung (Issue #36)."""
import datetime
import json

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied
from wettkampf.models import (
    Liga, Mannschaft, Mannschaftsmitglied, Match, Wettkampftag, WettkampftagToken,
)

SPIELPLAN_URL = '/api/extern/spielplan'


class ExternMatchVorteilHeimTests(BaseAPITestCase):
    """PATCH /api/extern/matches/{id}: Stechen-Unterstützung (vorteil_heim) im KO-Modus."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.v1 = self.make_verein(region=self.region, name='V1', identifier='v1')
        self.v2 = self.make_verein(region=self.region, name='V2', identifier='v2')

    def _setup(self, modus):
        liga = self.make_liga(region=self.region, modus=modus)
        veranstaltung = self.make_veranstaltung(liga=liga, groesse=4)
        wtag = Wettkampftag.objects.create(
            veranstaltung=veranstaltung, tag=1, datum=datetime.date.today(),
        )
        token = WettkampftagToken.create_for(wtag, None)
        token.save()

        m_home = Mannschaft.objects.create(verein=self.v1, sportjahr=2025, nummer=1, veranstaltung=veranstaltung)
        m_away = Mannschaft.objects.create(verein=self.v2, sportjahr=2025, nummer=1, veranstaltung=veranstaltung)

        vm1 = Vereinsmitglied.objects.create(
            vorname='A', nachname='Home', geburtsdatum=datetime.date(1990, 1, 1),
            nationalitaet='DE', mitgliedsnummer='H001', verein=self.v1, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        vm2 = Vereinsmitglied.objects.create(
            vorname='B', nachname='Away', geburtsdatum=datetime.date(1990, 1, 1),
            nationalitaet='DE', mitgliedsnummer='A001', verein=self.v2, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        mm_home = Mannschaftsmitglied.objects.create(mannschaft=m_home, vereinsmitglied=vm1, rueckennummer=1)
        mm_away = Mannschaftsmitglied.objects.create(mannschaft=m_away, vereinsmitglied=vm2, rueckennummer=1)

        match_home = Match.objects.create(
            wettkampftag=wtag, nr=1, begegnung=1, mannschaft=m_home, scheibennummer=1,
        )
        match_away = Match.objects.create(
            wettkampftag=wtag, nr=1, begegnung=1, mannschaft=m_away, scheibennummer=2,
        )
        return token, match_home, match_away, mm_home, mm_away

    def _patch(self, token, match_id, payload):
        return self.client.patch(
            f'/api/extern/matches/{match_id}',
            data=json.dumps(payload), content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token.token}',
        )

    def _get(self, token, match_id):
        return self.client.get(
            f'/api/extern/matches/{match_id}', HTTP_AUTHORIZATION=f'Bearer {token.token}',
        )

    def _passen_5_5(self, mm_id):
        """5 vollständige Sätze, jeweils 25:25 Ringe — führt zu Satzpunkten 5:5."""
        return [
            {'mannschaftsmitglied_id': mm_id, 'lfd_nr': satz, 'ringzahl_pfeil1': 12, 'ringzahl_pfeil2': 13}
            for satz in range(1, 6)
        ]

    def test_5_5_im_ko_modus_ohne_vorteil_heim_gibt_400(self):
        token, match_home, match_away, mm_home, mm_away = self._setup(Liga.Modus.KOSYSTEM)

        r1 = self._patch(token, match_home.id, {'passen': self._passen_5_5(mm_home.id)})
        self.assertEqual(r1.status_code, 200)
        r2 = self._patch(token, match_away.id, {'passen': self._passen_5_5(mm_away.id)})
        self.assertEqual(r2.status_code, 400)
        self.assertIn('Vorteil', r2.json()['detail'])

    def test_5_5_im_ko_modus_mit_vorteil_heim_setzt_matchpunkte(self):
        token, match_home, match_away, mm_home, mm_away = self._setup(Liga.Modus.KOSYSTEM)

        self._patch(token, match_home.id, {'passen': self._passen_5_5(mm_home.id)})
        r = self._patch(
            token, match_away.id,
            {'passen': self._passen_5_5(mm_away.id), 'vorteil_heim': True},
        )
        self.assertEqual(r.status_code, 200)

        match_home.refresh_from_db()
        match_away.refresh_from_db()
        self.assertEqual(match_home.matchpunkte, 1)
        self.assertEqual(match_away.matchpunkte, 0)
        self.assertTrue(match_home.vorteil_heim)
        self.assertFalse(match_home.stechen_ausstehend)

    def test_stechen_ausstehend_true_solange_vorteil_heim_fehlt(self):
        token, match_home, match_away, mm_home, mm_away = self._setup(Liga.Modus.KOSYSTEM)

        self._patch(token, match_home.id, {'passen': self._passen_5_5(mm_home.id)})
        self._patch(token, match_away.id, {'passen': self._passen_5_5(mm_away.id)})

        r = self._get(token, match_home.id)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['stechen_ausstehend'])
        self.assertIsNone(r.json()['vorteil_heim'])

    def test_satzsystem_5_5_bleibt_unentschieden_ohne_fehler(self):
        token, match_home, match_away, mm_home, mm_away = self._setup(Liga.Modus.SATZSYSTEM)

        r1 = self._patch(token, match_home.id, {'passen': self._passen_5_5(mm_home.id)})
        self.assertEqual(r1.status_code, 200)
        r2 = self._patch(token, match_away.id, {'passen': self._passen_5_5(mm_away.id)})
        self.assertEqual(r2.status_code, 200)

        match_home.refresh_from_db()
        match_away.refresh_from_db()
        self.assertEqual(match_home.matchpunkte, 1)
        self.assertEqual(match_away.matchpunkte, 1)
        self.assertIsNone(match_home.vorteil_heim)

    def test_spielplan_enthaelt_stechen_ausstehend(self):
        token, match_home, match_away, mm_home, mm_away = self._setup(Liga.Modus.KOSYSTEM)
        self._patch(token, match_home.id, {'passen': self._passen_5_5(mm_home.id)})
        self._patch(token, match_away.id, {'passen': self._passen_5_5(mm_away.id)})

        r = self.client.get(SPIELPLAN_URL, HTTP_AUTHORIZATION=f'Bearer {token.token}')
        self.assertEqual(r.status_code, 200)
        begegnung = r.json()[0]
        self.assertTrue(begegnung['match_heim']['stechen_ausstehend'])

    def test_stechen_ausstehend_false_wenn_nur_ein_team_alle_saetze_eingegeben_hat(self):
        """Regression #43: sp=5 eines Teams aus <5 Sätzen darf kein stechen_ausstehend=True triggern."""
        token, match_home, match_away, mm_home, mm_away = self._setup(Liga.Modus.KOSYSTEM)

        # Gast gewinnt Sätze 1+2, Unentschieden Satz 3, Heim gewinnt Satz 4 → sp=3:5 nach 4 Sätzen
        # Gast submittet alle 5 Sätze (Satz 5 = Gast gewinnt, für uns irrelevant)
        passen_gast = [
            {'mannschaftsmitglied_id': mm_away.id, 'lfd_nr': 1, 'ringzahl_pfeil1': 10, 'ringzahl_pfeil2': 10},
            {'mannschaftsmitglied_id': mm_away.id, 'lfd_nr': 2, 'ringzahl_pfeil1': 10, 'ringzahl_pfeil2': 10},
            {'mannschaftsmitglied_id': mm_away.id, 'lfd_nr': 3, 'ringzahl_pfeil1': 10, 'ringzahl_pfeil2': 10},
            {'mannschaftsmitglied_id': mm_away.id, 'lfd_nr': 4, 'ringzahl_pfeil1': 5,  'ringzahl_pfeil2': 5},
            {'mannschaftsmitglied_id': mm_away.id, 'lfd_nr': 5, 'ringzahl_pfeil1': 10, 'ringzahl_pfeil2': 10},
        ]
        # Heim submittet nur Sätze 1–4 (noch kein Satz 5)
        passen_heim = [
            {'mannschaftsmitglied_id': mm_home.id, 'lfd_nr': 1, 'ringzahl_pfeil1': 5,  'ringzahl_pfeil2': 5},
            {'mannschaftsmitglied_id': mm_home.id, 'lfd_nr': 2, 'ringzahl_pfeil1': 5,  'ringzahl_pfeil2': 5},
            {'mannschaftsmitglied_id': mm_home.id, 'lfd_nr': 3, 'ringzahl_pfeil1': 10, 'ringzahl_pfeil2': 10},
            {'mannschaftsmitglied_id': mm_home.id, 'lfd_nr': 4, 'ringzahl_pfeil1': 10, 'ringzahl_pfeil2': 10},
        ]
        self._patch(token, match_away.id, {'passen': passen_gast})
        r_heim = self._patch(token, match_home.id, {'passen': passen_heim})

        # PATCH muss 200 zurückgeben — kein False-Positive-400
        self.assertEqual(r_heim.status_code, 200)

        # GET Gast-Match: gast.satzpunkte=5 (aus 4 Sätzen), aber kein echtes Stechen
        r_gast = self._get(token, match_away.id)
        self.assertEqual(r_gast.status_code, 200)
        self.assertFalse(r_gast.json()['stechen_ausstehend'])

        # GET Spielplan: stechen_ausstehend ebenfalls False
        r_sp = self.client.get(SPIELPLAN_URL, HTTP_AUTHORIZATION=f'Bearer {token.token}')
        self.assertEqual(r_sp.status_code, 200)
        self.assertFalse(r_sp.json()[0]['match_gast']['stechen_ausstehend'])

    def test_mannschaftsname_ohne_jahreszahl(self):
        """Regression #44: Mannschaftsname darf keine Jahreszahl in Klammern enthalten."""
        token, match_home, match_away, mm_home, mm_away = self._setup(Liga.Modus.SATZSYSTEM)

        # GET Spielplan: name enthält kein (2025)
        r = self.client.get(SPIELPLAN_URL, HTTP_AUTHORIZATION=f'Bearer {token.token}')
        self.assertEqual(r.status_code, 200)
        heim = r.json()[0]['match_heim']['mannschaft']
        self.assertNotIn('(', heim['name'])
        self.assertNotIn(')', heim['name'])
        self.assertIn('sportjahr', heim)
        self.assertEqual(heim['sportjahr'], 2025)

        # GET Match: name ebenfalls ohne Jahreszahl
        r2 = self._get(token, match_home.id)
        self.assertEqual(r2.status_code, 200)
        mannschaft = r2.json()['mannschaft']
        self.assertNotIn('(', mannschaft['name'])
        self.assertIn('sportjahr', mannschaft)
        self.assertEqual(mannschaft['sportjahr'], 2025)
