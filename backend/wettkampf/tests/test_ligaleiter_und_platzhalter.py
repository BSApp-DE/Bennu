"""Tests für Ligaleiter-Veranstaltungsfilter, Pool-Regionalfilter und Platzhalter."""
import datetime

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Verein, Vereinsmitglied
from wettkampf.models import Liga, Veranstaltung, Mannschaft, Mannschaftsmitglied

VERANSTALTUNGEN_URL = '/api/veranstaltungen'
MANNSCHAFTEN_URL = '/api/mannschaften'
WETTKAMPFTAGE_URL = '/api/wettkampftage'


class LigaleiterFilterBase(BaseAPITestCase):
    """
    Basisklasse: Ligaleiter mit eigener Liga + Veranstaltung + Wettkampftag.
    Ein Staff-User legt eine weitere, fremde Veranstaltung an.
    """

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('Eigene Region')
        self.ligaleiter = self._make_ligaleiter()

        self.liga = Liga.objects.get(verantwortlicher=self.ligaleiter)
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.ligaleiter)
        self.wettkampftag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

        # Fremde Veranstaltung eines anderen Ligaleiters
        self.andere_liga = self.make_liga(region=self.make_region('Andere Region'))
        self.andere_veranstaltung = self.make_veranstaltung(
            liga=self.andere_liga, ligaleiter=self.staff
        )
        self.anderer_wettkampftag = self.make_wettkampftag(veranstaltung=self.andere_veranstaltung, tag=1)

    def _make_ligaleiter(self):
        user = self.make_user('ligaleiter')
        user = self.grant(user, 'change_liga', 'add_veranstaltung', 'change_veranstaltung',
                          'view_veranstaltung', 'view_wettkampftag', 'change_wettkampftag',
                          'add_mannschaft', 'change_mannschaft', 'delete_mannschaft', 'view_mannschaft')
        Liga.objects.create(
            name='Eigene Liga', region=self.region,
            disziplin=self.make_disziplin(), verantwortlicher=user,
        )
        return user


class LigaleiterVeranstaltungenFilterTests(LigaleiterFilterBase):

    def test_staff_sieht_alle_veranstaltungen(self):
        r = self.get(VERANSTALTUNGEN_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        ids = [v['id'] for v in r.json()]
        self.assertIn(self.veranstaltung.id, ids)
        self.assertIn(self.andere_veranstaltung.id, ids)

    def test_ligaleiter_sieht_nur_eigene_veranstaltungen(self):
        r = self.get(VERANSTALTUNGEN_URL, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        ids = [v['id'] for v in r.json()]
        self.assertIn(self.veranstaltung.id, ids)
        self.assertNotIn(self.andere_veranstaltung.id, ids)

    def test_ligaleiter_sportjahre_nur_eigene(self):
        r = self.get(f'{VERANSTALTUNGEN_URL}/sportjahre', user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        # Nur Sportjahre der eigenen Veranstaltung dürfen erscheinen
        self.assertEqual(len(r.json()), 1)


class LigaleiterWettkampftageFilterTests(LigaleiterFilterBase):

    def test_staff_sieht_alle_wettkampftage(self):
        r = self.get(WETTKAMPFTAGE_URL, user=self.staff)
        self.assertEqual(r.status_code, 200)
        ids = [w['id'] for w in r.json()]
        self.assertIn(self.wettkampftag.id, ids)
        self.assertIn(self.anderer_wettkampftag.id, ids)

    def test_ligaleiter_sieht_nur_eigene_wettkampftage(self):
        r = self.get(WETTKAMPFTAGE_URL, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        ids = [w['id'] for w in r.json()]
        self.assertIn(self.wettkampftag.id, ids)
        self.assertNotIn(self.anderer_wettkampftag.id, ids)


class PoolRegionalfilterTests(LigaleiterFilterBase):
    """Pool-Mannschaften werden auf den Regionsbaum der Liga gefiltert."""

    def setUp(self):
        super().setUp()
        self.verein_in_region = self.make_verein(region=self.region, name='TV Eigen', identifier='tvein2')
        self.verein_other = self.make_verein(region=self.andere_liga.region, name='TV Fremd2', identifier='tvfrmd2')
        self.pool_in = self.make_mannschaft(verein=self.verein_in_region, sportjahr=2025)
        self.pool_out = self.make_mannschaft(verein=self.verein_other, sportjahr=2025)

    def test_pool_ohne_filter_zeigt_alle(self):
        r = self.get(MANNSCHAFTEN_URL, user=self.staff, pool=True, sportjahr=2025)
        self.assertEqual(r.status_code, 200)
        ids = [m['id'] for m in r.json()]
        self.assertIn(self.pool_in.id, ids)
        self.assertIn(self.pool_out.id, ids)

    def test_pool_mit_veranstaltung_id_filtert_nach_region(self):
        r = self.get(MANNSCHAFTEN_URL, user=self.staff, pool=True,
                     sportjahr=2025, veranstaltung_id=self.veranstaltung.id)
        self.assertEqual(r.status_code, 200)
        ids = [m['id'] for m in r.json()]
        self.assertIn(self.pool_in.id, ids)
        self.assertNotIn(self.pool_out.id, ids)

    def test_pool_veranstaltung_id_filtert_nicht_zugewiesene_heraus(self):
        """veranstaltung_id darf im Pool-Modus nicht als Zuordnungsfilter wirken."""
        assigned = self.make_mannschaft(
            verein=self.verein_in_region, sportjahr=2025, veranstaltung=self.veranstaltung
        )
        r = self.get(MANNSCHAFTEN_URL, user=self.staff, pool=True,
                     sportjahr=2025, veranstaltung_id=self.veranstaltung.id)
        ids = [m['id'] for m in r.json()]
        self.assertNotIn(assigned.id, ids)   # zugewiesen → nicht im Pool


class PlatzhalterTests(LigaleiterFilterBase):

    def _platzhalter_url(self, vid=None):
        return f'{VERANSTALTUNGEN_URL}/{vid or self.veranstaltung.id}/platzhalter'

    def test_platzhalter_anlegen(self):
        r = self.post_json(self._platzhalter_url(), {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['veranstaltung_id'], self.veranstaltung.id)
        # Platzhalter-Verein wurde angelegt
        self.assertTrue(Verein.objects.filter(identifier__startswith='PLATZ-R').exists())

    def test_platzhalter_hat_schuetzen(self):
        self.post_json(self._platzhalter_url(), {}, user=self.staff)
        platz_verein = Verein.objects.get(identifier__startswith='PLATZ-R')
        m = Mannschaft.objects.get(verein=platz_verein, veranstaltung=self.veranstaltung)
        self.assertEqual(m.mitglieder.count(), 3)

    def test_platzhalter_verein_wird_wiederverwendet(self):
        """Zweiter Aufruf nutzt denselben Platzhalter-Verein."""
        self.post_json(self._platzhalter_url(), {}, user=self.staff)
        count_before = Verein.objects.filter(identifier__startswith='PLATZ-R').count()

        # Zweite Veranstaltung in der gleichen Liga-Region
        v2 = self.make_veranstaltung(liga=self.liga, ligaleiter=self.ligaleiter, sportjahr=2026)
        self.post_json(f'{VERANSTALTUNGEN_URL}/{v2.id}/platzhalter', {}, user=self.staff)
        count_after = Verein.objects.filter(identifier__startswith='PLATZ-R').count()
        self.assertEqual(count_before, count_after)

    def test_platzhalter_mannschaft_wird_wiederverwendet(self):
        """Pool-Mannschaft des Platzhalter-Vereins wird reassigniert statt neu angelegt."""
        # Platzhalter anlegen, dann abmelden → landet im Pool
        r = self.post_json(self._platzhalter_url(), {}, user=self.staff)
        mannschaft_id = r.json()['id']
        self.post_json(f'{MANNSCHAFTEN_URL}/{mannschaft_id}/unassign', {}, user=self.staff)

        mannschaft_count_before = Mannschaft.objects.count()

        # Erneut Platzhalter anlegen → muss dieselbe Mannschaft nutzen
        r2 = self.post_json(self._platzhalter_url(), {}, user=self.staff)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(Mannschaft.objects.count(), mannschaft_count_before)
        self.assertEqual(r2.json()['id'], mannschaft_id)

    def test_platzhalter_voll_rejected(self):
        """Platzhalter bei voller Veranstaltung → 409."""
        for i in range(self.veranstaltung.groesse):
            v = self.make_verein(name=f'V{i}', identifier=f'vid{i}xx')
            self.make_mannschaft(verein=v, sportjahr=2025, veranstaltung=self.veranstaltung, nummer=i + 1)
        r = self.post_json(self._platzhalter_url(), {}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_platzhalter_nur_in_geplant(self):
        """Platzhalter in LAUFEND-Phase → 409."""
        self.veranstaltung.phase = Veranstaltung.Phase.LAUFEND
        self.veranstaltung.save()
        r = self.post_json(self._platzhalter_url(), {}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_platzhalter_forbidden_fuer_normalen_user(self):
        other = self.make_user('nobody')
        r = self.post_json(self._platzhalter_url(), {}, user=other)
        self.assertEqual(r.status_code, 403)

    def test_platzhalter_unauthenticated(self):
        r = self.post_json(self._platzhalter_url(), {})
        self.assertEqual(r.status_code, 401)
