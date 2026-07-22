"""Tests für GET /public/vereine/{id}/schuetzen-schnitt (Issue #142)."""
import datetime

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied
from wettkampf.models import Veranstaltung, Mannschaft, Mannschaftsmitglied, Match, Passe


class VereinSchuetzenSchnittSetup(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='Verein A', identifier='va')
        self.recurve = self.make_disziplin('Recurve')
        self.compound = self.make_disziplin('Compound')

        self.liga_recurve = self.make_liga(
            name='Liga Recurve', region=self.region, disziplin=self.recurve,
        )
        self.liga_compound = self.make_liga(
            name='Liga Compound', region=self.region, disziplin=self.compound,
        )
        self.va_recurve = self.make_veranstaltung(
            liga=self.liga_recurve, ligaleiter=self.staff, groesse=4,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        self.va_compound = self.make_veranstaltung(
            liga=self.liga_compound, ligaleiter=self.staff, groesse=4,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        self.wtag_recurve = self.make_wettkampftag(veranstaltung=self.va_recurve)
        self.wtag_compound = self.make_wettkampftag(veranstaltung=self.va_compound)

        self.vm = Vereinsmitglied.objects.create(
            vorname='Anna', nachname='Alpha',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='A001', verein=self.verein, beitrittsdatum=datetime.date(2020, 1, 1),
        )

        self.mannschaft_recurve = Mannschaft.objects.create(
            verein=self.verein, sportjahr=2025, nummer=1, veranstaltung=self.va_recurve,
        )
        self.mannschaft_compound = Mannschaft.objects.create(
            verein=self.verein, sportjahr=2025, nummer=1, veranstaltung=self.va_compound,
        )
        self.mm_recurve = Mannschaftsmitglied.objects.create(
            mannschaft=self.mannschaft_recurve, vereinsmitglied=self.vm, rueckennummer=1,
        )
        self.mm_compound = Mannschaftsmitglied.objects.create(
            mannschaft=self.mannschaft_compound, vereinsmitglied=self.vm, rueckennummer=1,
        )
        self.match_recurve = Match.objects.create(
            wettkampftag=self.wtag_recurve, nr=1, begegnung=1,
            mannschaft=self.mannschaft_recurve, scheibennummer=1,
        )
        self.match_compound = Match.objects.create(
            wettkampftag=self.wtag_compound, nr=1, begegnung=1,
            mannschaft=self.mannschaft_compound, scheibennummer=1,
        )


class VereinSchuetzenSchnittTests(VereinSchuetzenSchnittSetup):

    def test_ein_schuetze_mit_zwei_bogenarten_erscheint_als_zwei_zeilen(self):
        Passe.objects.create(match=self.match_recurve, mannschaftsmitglied=self.mm_recurve,
                             ringzahl_pfeil1=9, ringzahl_pfeil2=9, lfd_nr=1)
        Passe.objects.create(match=self.match_compound, mannschaftsmitglied=self.mm_compound,
                             ringzahl_pfeil1=7, ringzahl_pfeil2=7, lfd_nr=1)

        r = self.get(f'/api/public/vereine/{self.verein.id}/schuetzen-schnitt')
        self.assertEqual(r.status_code, 200)
        data = r.json()

        self.assertEqual(len(data['schuetzen']), 2)
        disziplinen = {s['disziplin_name'] for s in data['schuetzen']}
        self.assertEqual(disziplinen, {'Recurve', 'Compound'})
        for s in data['schuetzen']:
            self.assertEqual(s['vereinsmitglied_id'], self.vm.id)
            self.assertEqual(s['name'], 'Anna Alpha')

        by_disziplin = {s['disziplin_name']: s for s in data['schuetzen']}
        self.assertEqual(by_disziplin['Recurve']['schnitte']['2025'], 9.0)
        self.assertEqual(by_disziplin['Compound']['schnitte']['2025'], 7.0)

    def test_schuetze_mit_nur_einer_bogenart_hat_trotzdem_disziplin_name(self):
        Passe.objects.create(match=self.match_recurve, mannschaftsmitglied=self.mm_recurve,
                             ringzahl_pfeil1=8, ringzahl_pfeil2=8, lfd_nr=1)

        r = self.get(f'/api/public/vereine/{self.verein.id}/schuetzen-schnitt')
        self.assertEqual(r.status_code, 200)
        data = r.json()

        self.assertEqual(len(data['schuetzen']), 1)
        self.assertEqual(data['schuetzen'][0]['disziplin_name'], 'Recurve')

    def test_404_bei_unbekanntem_verein(self):
        r = self.get('/api/public/vereine/99999/schuetzen-schnitt')
        self.assertEqual(r.status_code, 404)

    def test_leere_liste_ohne_passen(self):
        r = self.get(f'/api/public/vereine/{self.verein.id}/schuetzen-schnitt')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['schuetzen'], [])
