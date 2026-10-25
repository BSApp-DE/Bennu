"""Schusszettel-Druckdaten: Satzpunkte je Satz im Mini-Ergebnisraster (`score_summary_tabelle`)."""
import json

from tests_base import BaseAPITestCase
from wettkampf.models import Match, Mannschaftsmitglied, Passe


class SchusszettelSatzpunkteTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        veranstaltung = self.make_veranstaltung(sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=veranstaltung)
        self.mann_a = self.make_mannschaft(verein=self.make_verein('Aachener SV'), veranstaltung=veranstaltung)
        self.mann_b = self.make_mannschaft(
            verein=self.make_verein('Bonner BSV'), veranstaltung=veranstaltung, nummer=2,
        )
        self.heim = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_a, scheibennummer=1,
        )
        self.gast = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_b, scheibennummer=2,
        )
        self.mm_heim = self._mitglied(self.mann_a, 'Anna')
        self.mm_gast = self._mitglied(self.mann_b, 'Bernd')

    def _mitglied(self, mannschaft, vorname):
        vm = self.make_mitglied(verein=mannschaft.verein, vorname=vorname)
        return Mannschaftsmitglied.objects.create(mannschaft=mannschaft, vereinsmitglied=vm, rueckennummer=1)

    def _passe(self, match, mm, satz, p1, p2):
        Passe.objects.create(match=match, mannschaftsmitglied=mm, lfd_nr=satz, ringzahl_pfeil1=p1, ringzahl_pfeil2=p2)

    def _zeilen(self):
        r = self.get(f'/api/wettkampftage/{self.wtag.id}/druckdaten/schusszettel', user=self.staff)
        self.assertEqual(r.status_code, 200)
        return json.loads(r.json()[0]['erste_score_summary_tabelle'])

    def test_satzpunkte_je_satz_gefuellt(self):
        # Satz 1 Sieg Heim, Satz 2 Gleichstand, Satz 3 Sieg Gast, Satz 4 nur Heim erfasst, Satz 5 leer.
        for satz, h, g in [(1, 25, 20), (2, 15, 15), (3, 10, 15)]:
            self._passe(self.heim, self.mm_heim, satz, h, h)
            self._passe(self.gast, self.mm_gast, satz, g, g)
        self._passe(self.heim, self.mm_heim, 4, 10, 10)
        self.heim.satzpunkte, self.gast.satzpunkte = 3, 3
        self.heim.save()
        self.gast.save()

        heim, gast = self._zeilen()
        self.assertEqual(heim[1:6], ['2', '1', '0', '', ''])
        self.assertEqual(gast[1:6], ['0', '1', '2', '', ''])
        self.assertEqual(heim[6], '3')
        self.assertEqual(gast[6], '3')

    def test_strafpunkte_fliessen_in_satzpunkte_ein(self):
        self._passe(self.heim, self.mm_heim, 1, 25, 25)
        self._passe(self.gast, self.mm_gast, 1, 20, 20)
        self.heim.strafpunkte_satz1 = 20
        self.heim.save()

        heim, gast = self._zeilen()
        self.assertEqual((heim[1], gast[1]), ('0', '2'))

    def test_ohne_ergebnisse_bleiben_felder_leer(self):
        heim, gast = self._zeilen()
        self.assertEqual(heim[1:6], [''] * 5)
        self.assertEqual(gast[1:6], [''] * 5)
