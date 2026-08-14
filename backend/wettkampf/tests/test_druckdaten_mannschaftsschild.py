"""Tests für Issue #15: Mannschaftsschilder-Druckdaten (veranstaltungs-scoped, Dispatch-Zweig
'mannschaftsschild' im Endpoint aus Issue #13)."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Wettkampftag

VERANSTALTUNGEN_URL = '/api/veranstaltungen'


class MannschaftsschildDruckdatenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.ligaleiter = self.grant(self.make_user('ll_schild'), 'change_liga')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, sportjahr=2025)

        self.fremder_ligaleiter = self.grant(self.make_user('fremder_ll_schild'), 'change_liga')

        self.sportleiter = self.make_user('sportleiter_schild')
        self.grant(self.sportleiter, 'manage_own_verein')

        self.ausrichter = self.make_user('ausrichter_schild')
        self.grant(self.ausrichter, 'run_wettkampftag')

        self.url = f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/druckdaten/mannschaftsschild'

    def test_happy_path_ligaleiter_eigene_liga(self):
        verein_a = self.make_verein(name='SV Adler', identifier='sva')
        verein_b = self.make_verein(name='BSC Pfeil', identifier='bscp')
        self.make_mannschaft(verein=verein_a, veranstaltung=self.veranstaltung, nummer=1)
        self.make_mannschaft(verein=verein_a, veranstaltung=self.veranstaltung, nummer=2)
        self.make_mannschaft(verein=verein_b, veranstaltung=self.veranstaltung, nummer=1)

        r = self.get(self.url, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 3)
        bezeichnungen = sorted(row['mannschaft_bezeichnung'] for row in data)
        # verein_b hat nur eine Mannschaft in der Veranstaltung → nur Vereinsname
        # verein_a hat zwei → Vereinsname + Nummer
        self.assertEqual(bezeichnungen, ['BSC Pfeil', 'SV Adler 1', 'SV Adler 2'])
        for row in data:
            self.assertEqual(row['veranstaltung_name'], self.veranstaltung.name)

    def test_happy_path_inkl_platzhalter_mannschaft(self):
        from wettkampf.models import Mannschaft
        verein = self.make_verein(name='SV Adler', identifier='sva2')
        self.make_mannschaft(verein=verein, veranstaltung=self.veranstaltung, nummer=1)

        platz_verein = self.make_verein(name='Platzhalter', identifier=f'platz-r{self.liga.region_id}')
        Mannschaft.objects.create(
            verein=platz_verein, sportjahr=self.veranstaltung.sportjahr, nummer=1,
            veranstaltung=self.veranstaltung,
        )

        r = self.get(self.url, user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 2)
        bezeichnungen = sorted(row['mannschaft_bezeichnung'] for row in data)
        self.assertEqual(bezeichnungen, ['Platzhalter', 'SV Adler'])

    def test_staff_happy_path(self):
        self.make_mannschaft(veranstaltung=self.veranstaltung)
        r = self.get(self.url, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 1)

    def test_sportleiter_forbidden(self):
        r = self.get(self.url, user=self.sportleiter)
        self.assertEqual(r.status_code, 403)

    def test_ausrichter_ohne_wettkampftag_dieser_veranstaltung_forbidden(self):
        r = self.get(self.url, user=self.ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_ausrichter_mit_wettkampftag_dieser_veranstaltung_erlaubt(self):
        ausrichter_verein = self.make_verein(name='Ausrichter-Verein', identifier='av-schild')
        self.ausrichter.zugeordnete_vereine.add(ausrichter_verein)
        Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=1, datum=datetime.date(2025, 9, 1),
            ausrichter=ausrichter_verein,
        )
        self.make_mannschaft(veranstaltung=self.veranstaltung)

        r = self.get(self.url, user=self.ausrichter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 1)

    def test_ausrichter_fremder_wettkampftag_forbidden(self):
        """Ausrichter eines Wettkampftags einer ANDEREN Veranstaltung darf hier nicht mitlesen."""
        ausrichter_verein = self.make_verein(name='Ausrichter-Verein', identifier='av-fremd')
        self.ausrichter.zugeordnete_vereine.add(ausrichter_verein)
        andere_veranstaltung = self.make_veranstaltung(liga=self.make_liga(), sportjahr=2025)
        Wettkampftag.objects.create(
            veranstaltung=andere_veranstaltung, tag=1, datum=datetime.date(2025, 9, 1),
            ausrichter=ausrichter_verein,
        )

        r = self.get(self.url, user=self.ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_fremder_ligaleiter_forbidden(self):
        r = self.get(self.url, user=self.fremder_ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_unknown_veranstaltung_404(self):
        r = self.get(f'{VERANSTALTUNGEN_URL}/999999/druckdaten/mannschaftsschild', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_leere_veranstaltung_liefert_leere_liste(self):
        r = self.get(self.url, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])
