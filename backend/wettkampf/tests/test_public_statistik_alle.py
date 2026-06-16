"""Tests für GET /public/statistik/schnitte/alle (Issue #14)."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Veranstaltung, Wettkampftag, Mannschaft, Mannschaftsmitglied, Match, Passe
from vereinsverwaltung.models import Vereinsmitglied

URL = '/api/public/statistik/schnitte/alle'


class StatistikAlleSetup(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        region = self.make_region()
        self.v1 = self.make_verein(region=region, name='Verein A', identifier='va')
        self.v2 = self.make_verein(region=region, name='Verein B', identifier='vb')
        self.va = self.make_veranstaltung(ligaleiter=self.staff, groesse=4)
        self.va.phase = Veranstaltung.Phase.LAUFEND
        self.va.save()
        self.wtag = self.make_wettkampftag(veranstaltung=self.va)
        self.m1 = Mannschaft.objects.create(
            verein=self.v1, sportjahr=2025, nummer=1, veranstaltung=self.va,
        )
        self.m2 = Mannschaft.objects.create(
            verein=self.v2, sportjahr=2025, nummer=1, veranstaltung=self.va,
        )
        self.vm1 = Vereinsmitglied.objects.create(
            vorname='Anna', nachname='Alpha',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='A001', verein=self.v1, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        self.vm2 = Vereinsmitglied.objects.create(
            vorname='Bernd', nachname='Beta',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='B001', verein=self.v2, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        self.mm1 = Mannschaftsmitglied.objects.create(
            mannschaft=self.m1, vereinsmitglied=self.vm1, rueckennummer=1,
        )
        self.mm2 = Mannschaftsmitglied.objects.create(
            mannschaft=self.m2, vereinsmitglied=self.vm2, rueckennummer=1,
        )
        self.match1 = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=self.m1, scheibennummer=1,
        )
        self.match2 = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=self.m2, scheibennummer=2,
        )


class StatistikAlleTests(StatistikAlleSetup):

    def test_gibt_alle_schuetzen_aller_vereine_zurueck(self):
        # vm1: Schnitt 9.0 (9+9), vm2: Schnitt 8.0 (8+8)
        Passe.objects.create(match=self.match1, mannschaftsmitglied=self.mm1,
                              ringzahl_pfeil1=9, ringzahl_pfeil2=9, lfd_nr=1)
        Passe.objects.create(match=self.match2, mannschaftsmitglied=self.mm2,
                              ringzahl_pfeil1=8, ringzahl_pfeil2=8, lfd_nr=1)

        r = self.get(f'{URL}?veranstaltung_id={self.va.id}')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 2)
        # Absteigend nach Schnitt: vm1 (9.0) vor vm2 (8.0)
        self.assertEqual(data[0]['saison_schnitt'], 9.0)
        self.assertEqual(data[0]['verein_name'], 'Verein A')
        self.assertEqual(data[1]['saison_schnitt'], 8.0)
        self.assertEqual(data[1]['verein_name'], 'Verein B')

    def test_verein_name_im_response(self):
        Passe.objects.create(match=self.match1, mannschaftsmitglied=self.mm1,
                              ringzahl_pfeil1=10, ringzahl_pfeil2=10, lfd_nr=1)
        r = self.get(f'{URL}?veranstaltung_id={self.va.id}')
        self.assertEqual(r.status_code, 200)
        row = r.json()[0]
        self.assertIn('verein_name', row)
        self.assertIn('name', row)
        self.assertIn('saison_schnitt', row)

    def test_absteigende_sortierung_nach_saison_schnitt(self):
        # vm2 bekommt höheren Schnitt
        Passe.objects.create(match=self.match1, mannschaftsmitglied=self.mm1,
                              ringzahl_pfeil1=7, ringzahl_pfeil2=7, lfd_nr=1)
        Passe.objects.create(match=self.match2, mannschaftsmitglied=self.mm2,
                              ringzahl_pfeil1=10, ringzahl_pfeil2=10, lfd_nr=1)

        r = self.get(f'{URL}?veranstaltung_id={self.va.id}')
        data = r.json()
        self.assertGreater(data[0]['saison_schnitt'], data[1]['saison_schnitt'])

    def test_leere_liste_ohne_passen(self):
        r = self.get(f'{URL}?veranstaltung_id={self.va.id}')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    def test_404_bei_unbekannter_veranstaltung(self):
        r = self.get(f'{URL}?veranstaltung_id=99999')
        self.assertEqual(r.status_code, 404)

    def test_404_bei_geplanter_veranstaltung(self):
        self.va.phase = Veranstaltung.Phase.GEPLANT
        self.va.save()
        r = self.get(f'{URL}?veranstaltung_id={self.va.id}')
        self.assertEqual(r.status_code, 404)

    def test_404_bei_abgeschlossener_veranstaltung_nicht(self):
        # Phase ABGESCHLOSSEN (3) ist erlaubt
        self.va.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.va.save()
        Passe.objects.create(match=self.match1, mannschaftsmitglied=self.mm1,
                              ringzahl_pfeil1=9, ringzahl_pfeil2=9, lfd_nr=1)
        r = self.get(f'{URL}?veranstaltung_id={self.va.id}')
        self.assertEqual(r.status_code, 200)
