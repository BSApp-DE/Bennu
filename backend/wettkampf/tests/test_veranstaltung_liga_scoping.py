"""Tests für Issue #8: Veranstaltung.ligaleiter-Feld entfernt, alle is_own-Autorisierungsstellen
laufen jetzt über Liga-Scoping (veranstaltung.liga_id in verwaltete_liga_ids(user))."""

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Veranstaltung, Wettkampftag

VERANSTALTUNGEN_URL = '/api/veranstaltungen'
WETTKAMPFTAGE_URL = '/api/wettkampftage'
MANNSCHAFTEN_URL = '/api/mannschaften'


class VeranstaltungSchemaLigaleiterTests(BaseAPITestCase):
    """VeranstaltungSchema.ligaleiter ist eine aus der Liga abgeleitete Liste
    (Liga.verantwortlicher + Liga.co_verantwortliche), kein eigenes Feld mehr."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.primaer = self.make_user('primaer_va')
        self.co = self.make_user('co_va')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.primaer
        self.liga.save()
        self.liga.co_verantwortliche.add(self.co)
        self.veranstaltung = self.make_veranstaltung(liga=self.liga)

    def test_ligaleiter_liste_enthaelt_primaer_und_co(self):
        r = self.get(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        ids = {u['id'] for u in r.json()['ligaleiter']}
        self.assertEqual(ids, {self.primaer.id, self.co.id})

    def test_ligaleiter_liste_leer_ohne_verantwortlichen(self):
        liga_ohne = self.make_liga(name='Liga ohne Leitung')
        v = self.make_veranstaltung(liga=liga_ohne, sportjahr=2026)
        r = self.get(f'{VERANSTALTUNGEN_URL}/{v.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['ligaleiter'], [])


class WettkampftagLigaScopingTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.ligaleiter = self.grant(self.make_user('ll_wtag'), 'change_liga')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga)
        self.fremde_liga = self.make_liga(name='Fremde Liga 2')
        self.fremde_veranstaltung = self.make_veranstaltung(liga=self.fremde_liga, sportjahr=2026)

    def test_create_wettkampftag_eigene_liga_erlaubt(self):
        r = self.post_json(WETTKAMPFTAGE_URL, {
            'veranstaltung_id': self.veranstaltung.id, 'tag': 1, 'datum': '2025-09-01',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_create_wettkampftag_fremde_liga_verboten(self):
        r = self.post_json(WETTKAMPFTAGE_URL, {
            'veranstaltung_id': self.fremde_veranstaltung.id, 'tag': 1, 'datum': '2025-09-01',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)


class SpielplanLigaScopingTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.ligaleiter = self.grant(self.make_user('ll_spielplan'), 'change_liga')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga)
        self.wettkampftag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        self.fremde_liga = self.make_liga(name='Fremde Liga 3')
        self.fremde_veranstaltung = self.make_veranstaltung(liga=self.fremde_liga, sportjahr=2026)
        self.fremder_wettkampftag = self.make_wettkampftag(veranstaltung=self.fremde_veranstaltung, tag=1)

    def test_delete_spielplan_eigene_liga_erlaubt(self):
        r = self.delete(f'{WETTKAMPFTAGE_URL}/{self.wettkampftag.id}/spielplan', user=self.ligaleiter)
        self.assertEqual(r.status_code, 204)

    def test_delete_spielplan_fremde_liga_verboten(self):
        r = self.delete(f'{WETTKAMPFTAGE_URL}/{self.fremder_wettkampftag.id}/spielplan', user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)


class MannschaftAssignLigaScopingTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.ligaleiter = self.grant(self.make_user('ll_assign'), 'change_liga')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga)
        self.verein = self.make_verein(region=self.liga.region)
        self.mannschaft = self.make_mannschaft(verein=self.verein, sportjahr=self.veranstaltung.sportjahr)
        self.fremde_liga = self.make_liga(name='Fremde Liga 4')
        self.fremde_veranstaltung = self.make_veranstaltung(liga=self.fremde_liga, sportjahr=2026)
        self.fremder_verein = self.make_verein(region=self.fremde_liga.region, name='Fremdverein')
        self.fremde_mannschaft = self.make_mannschaft(
            verein=self.fremder_verein, sportjahr=self.fremde_veranstaltung.sportjahr,
        )

    def test_assign_mannschaft_eigene_liga_erlaubt(self):
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.mannschaft.id}/assign',
            {'veranstaltung_id': self.veranstaltung.id},
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 200)

    def test_assign_mannschaft_fremde_liga_verboten(self):
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.fremde_mannschaft.id}/assign',
            {'veranstaltung_id': self.fremde_veranstaltung.id},
            user=self.ligaleiter,
        )
        self.assertEqual(r.status_code, 403)
