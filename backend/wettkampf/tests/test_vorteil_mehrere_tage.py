"""Vorteil (Stern) über mehrere Wettkampftage (Issue #107).

Ein Stern von Tag N gilt für den Stand nach Tag N und für die Vorbereitung von Tag N+1
(Tabelle vor dem Spielplan, Spielplan-Sortierung). Leere Folgetage verdecken ihn nicht.
"""
from tests_base import BaseAPITestCase
from wettkampf.api import _berechne_tabelle, _get_tabelle, _lade_tabellen_daten
from wettkampf.api.scoring import _get_ranked_mannschaften
from wettkampf.models import MannschaftVorteil, Match, Veranstaltung


class VorteilMehrereTageTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        region = self.make_region()
        liga = self.make_liga(region=region)
        self.va = self.make_veranstaltung(liga=liga, groesse=4, phase=Veranstaltung.Phase.LAUFEND)
        self.tag1 = self.make_wettkampftag(veranstaltung=self.va, tag=1)
        self.tag2 = self.make_wettkampftag(veranstaltung=self.va, tag=2)  # noch leer
        # m1 hat die bessere Startposition → ohne Stern liegt m1 vor m0
        self.m0, self.m1, self.m2, self.m3 = [
            self.make_mannschaft(
                verein=self.make_verein(name=f'Verein {i}', region=region, identifier=f'v{i}'),
                veranstaltung=self.va, startposition=pos,
            )
            for i, pos in enumerate([2, 1, 3, 4])
        ]
        # Tag 1: m0 und m1 gewinnen gleich hoch → Gleichstand bei Matchpunkten und Satzdifferenz
        self._paar(1, self.m0, self.m2)
        self._paar(2, self.m1, self.m3)
        MannschaftVorteil.objects.create(wettkampftag=self.tag1, mannschaft=self.m0)

    def _paar(self, begegnung, sieger, verlierer):
        Match.objects.create(
            wettkampftag=self.tag1, nr=1, begegnung=begegnung, mannschaft=sieger,
            scheibennummer=begegnung * 2 - 1, satzpunkte=6, matchpunkte=2,
        )
        Match.objects.create(
            wettkampftag=self.tag1, nr=1, begegnung=begegnung, mannschaft=verlierer,
            scheibennummer=begegnung * 2, satzpunkte=2, matchpunkte=0,
        )

    @staticmethod
    def _pos(tabelle, mannschaft):
        return next(e['position'] for e in tabelle if e.get('team_id', e.get('mannschaft_id')) == mannschaft.id)

    def test_standard_tabelle_ignoriert_leeren_folgetag(self):
        tabelle = _get_tabelle(self.va)
        self.assertLess(self._pos(tabelle, self.m0), self._pos(tabelle, self.m1))

    def test_durchfuehrung_tabelle_vor_spielplan_nutzt_stern_des_vortags(self):
        r = self.get(f'/api/veranstaltungen/{self.va.id}/tabelle?before_tag=2', user=self.staff)
        self.assertEqual(r.status_code, 200)
        tabelle = r.json()
        self.assertLess(self._pos(tabelle, self.m0), self._pos(tabelle, self.m1))
        self.assertTrue(next(e for e in tabelle if e['team_id'] == self.m0.id)['has_advantage'])

    def test_explizite_wettkampftag_id_hat_vorrang(self):
        r = self.get(
            f'/api/veranstaltungen/{self.va.id}/tabelle?before_tag=2&match_day_id={self.tag2.id}',
            user=self.staff,
        )
        tabelle = r.json()
        self.assertLess(self._pos(tabelle, self.m1), self._pos(tabelle, self.m0))

    def test_tabelle_vor_tag_1_hat_keinen_vortag_und_keinen_stern(self):
        r = self.get(f'/api/veranstaltungen/{self.va.id}/tabelle?before_tag=1', user=self.staff)
        self.assertFalse(any(e['has_advantage'] for e in r.json()))

    def test_spielplan_sortierung_fuer_folgetag_nutzt_stern_des_vortags(self):
        ranked = _get_ranked_mannschaften(self.va, before_tag=2)
        self.assertLess(ranked.index(self.m0), ranked.index(self.m1))

    def test_spielplan_folgetag_setzt_gesternten_zuerst(self):
        r = self.post_json(f'/api/wettkampftage/{self.tag2.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        erste = Match.objects.filter(wettkampftag=self.tag2).order_by('nr', 'begegnung', 'id').first()
        # Platz 1 (m0 dank Stern) startet in der ersten Begegnung des Spielplans
        self.assertEqual(erste.mannschaft_id, self.m0.id)

    def test_verlauf_nutzt_je_stand_den_stern_des_jeweiligen_tags(self):
        """Stand nach Tag 1 nutzt den Stern von Tag 1; ein erst an Tag 2 gesetzter Stern wirkt dort noch nicht."""
        MannschaftVorteil.objects.all().delete()
        MannschaftVorteil.objects.create(wettkampftag=self.tag2, mannschaft=self.m0)
        daten = _lade_tabellen_daten(self.va)
        nach_tag1 = _berechne_tabelle(daten, before_tag=2)
        nach_tag2 = _berechne_tabelle(daten, before_tag=3)
        self.assertLess(self._pos(nach_tag1, self.m1), self._pos(nach_tag1, self.m0))
        self.assertLess(self._pos(nach_tag2, self.m0), self._pos(nach_tag2, self.m1))

    def test_oeffentliche_tabelle_stand_nach_tag_nutzt_stern_dieses_tags(self):
        r = self.client.get(f'/api/public/tabelle/{self.va.id}?before_tag=2')
        self.assertEqual(r.status_code, 200)
        tabelle = r.json()
        self.assertLess(self._pos(tabelle, self.m0), self._pos(tabelle, self.m1))
