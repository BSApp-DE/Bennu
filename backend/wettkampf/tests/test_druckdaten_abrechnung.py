"""Tests für Issue #14: Startgeld-Abrechnung-Druckdaten (veranstaltungs-scoped, Dispatch-Zweig
'abrechnung' im Endpoint aus Issue #13) + das neue Veranstaltung.startgeld-Feld."""
import json
from decimal import Decimal

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft

VERANSTALTUNGEN_URL = '/api/veranstaltungen'


class AbrechnungDruckdatenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.ligaleiter = self.grant(self.make_user('ll_abrechnung'), 'change_liga')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, sportjahr=2025)
        self.veranstaltung.startgeld = Decimal('50.00')
        self.veranstaltung.save()
        self.make_wettkampftag(veranstaltung=self.veranstaltung, tag=1)
        self.make_wettkampftag(veranstaltung=self.veranstaltung, tag=2)
        self.make_wettkampftag(veranstaltung=self.veranstaltung, tag=3)
        self.make_wettkampftag(veranstaltung=self.veranstaltung, tag=4)

        self.fremder_ligaleiter = self.grant(self.make_user('fremder_ll_abrechnung'), 'change_liga')

        self.sportleiter = self.make_user('sportleiter_abrechnung')
        self.grant(self.sportleiter, 'manage_own_verein')

        self.ausrichter = self.make_user('ausrichter_abrechnung')
        self.grant(self.ausrichter, 'run_wettkampftag')

        self.url = f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/druckdaten/abrechnung'

    def test_happy_path_berechnung_und_sortierung(self):
        verein_a = self.make_verein(name='SV Adler', identifier='sva-ab')
        verein_b = self.make_verein(name='BSC Pfeil', identifier='bscp-ab')
        self.make_mannschaft(verein=verein_a, veranstaltung=self.veranstaltung, nummer=1)
        self.make_mannschaft(verein=verein_a, veranstaltung=self.veranstaltung, nummer=2)
        self.make_mannschaft(verein=verein_b, veranstaltung=self.veranstaltung, nummer=1)

        r = self.get(self.url, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        row = data[0]
        self.assertEqual(row['veranstaltung_name'], self.veranstaltung.name)
        self.assertEqual(row['liga_name'], self.liga.name)
        self.assertEqual(row['sportjahr'], '2025')
        self.assertEqual(row['ligaleiter_name'], self.ligaleiter.email)
        self.assertTrue(row['print_date'])

        tabelle = json.loads(row['tabelle'])
        self.assertEqual(len(tabelle), 3)
        # sortiert nach Verein: BSC Pfeil vor SV Adler
        self.assertEqual(tabelle[0][0], 'bscp-ab')  # Vereinsnummer
        self.assertEqual(tabelle[0][1], 'BSC Pfeil')
        self.assertEqual(tabelle[0][2], 'BSC Pfeil')  # nur eine Mannschaft → kein Suffix
        self.assertEqual(tabelle[1][0], 'sva-ab')
        self.assertEqual(tabelle[1][1], 'SV Adler')
        self.assertEqual(tabelle[1][2], 'SV Adler 1')  # zwei Mannschaften → Suffix
        self.assertEqual(tabelle[2][2], 'SV Adler 2')
        for zeile in tabelle:
            self.assertEqual(zeile[3], '4')  # anzahl_wettkampftage
            self.assertEqual(zeile[4], '50.00 €')  # startgeld_pro_wettkampftag
            self.assertEqual(zeile[5], '200.00 €')  # gesamt = 50 * 4

        # Gesamtsumme über alle 3 Mannschaften: 3 * 200 €
        self.assertEqual(row['gesamtsumme'], '600.00 €')

    def test_platzhalter_mannschaft_ausgeschlossen(self):
        verein = self.make_verein(name='SV Adler', identifier='sva-ab2')
        self.make_mannschaft(verein=verein, veranstaltung=self.veranstaltung, nummer=1)

        platz_verein = self.make_verein(name='Platzhalter', identifier=f'platz-r{self.liga.region_id}')
        Mannschaft.objects.create(
            verein=platz_verein, sportjahr=self.veranstaltung.sportjahr, nummer=1,
            veranstaltung=self.veranstaltung,
        )

        r = self.get(self.url, user=self.staff)
        self.assertEqual(r.status_code, 200)
        tabelle = json.loads(r.json()[0]['tabelle'])
        self.assertEqual(len(tabelle), 1)
        self.assertEqual(tabelle[0][1], 'SV Adler')

    def test_staff_happy_path(self):
        self.make_mannschaft(veranstaltung=self.veranstaltung)
        r = self.get(self.url, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_sportleiter_forbidden(self):
        r = self.get(self.url, user=self.sportleiter)
        self.assertEqual(r.status_code, 403)

    def test_ausrichter_forbidden(self):
        """Anders als bei mannschaftsschild gibt es für abrechnung KEINE Ausrichter-Ausnahme."""
        r = self.get(self.url, user=self.ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_fremder_ligaleiter_forbidden(self):
        r = self.get(self.url, user=self.fremder_ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_unknown_veranstaltung_404(self):
        r = self.get(f'{VERANSTALTUNGEN_URL}/999999/druckdaten/abrechnung', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_leere_veranstaltung_liefert_leere_tabelle(self):
        r = self.get(self.url, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(json.loads(data[0]['tabelle']), [])
        self.assertEqual(data[0]['gesamtsumme'], '0.00 €')


class VeranstaltungStartgeldTests(BaseAPITestCase):
    """Feld Veranstaltung.startgeld: Default 0, setzbar per POST/PATCH nur für Ligaleiter
    (eigene Liga) / Admin (gleiche Rechte-Gates wie die übrigen Veranstaltungs-Felder)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.ligaleiter = self.grant(self.make_user('ll_startgeld'), 'change_liga')
        self.grant(self.ligaleiter, 'add_veranstaltung')
        self.grant(self.ligaleiter, 'view_veranstaltung')
        self.liga = self.make_liga()
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

    def test_default_startgeld_ist_null(self):
        v = self.make_veranstaltung(liga=self.liga, sportjahr=2025)
        r = self.get(f'{VERANSTALTUNGEN_URL}/{v.id}', user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['entry_fee'], '0.00')

    def test_create_mit_startgeld(self):
        r = self.post_json(VERANSTALTUNGEN_URL, {
            'name': 'Neue Veranstaltung', 'sport_year': 2026, 'league_id': self.liga.id,
            'registration_deadline': '2026-06-01', 'size': 4, 'entry_fee': '75.50',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['entry_fee'], '75.50')

    def test_patch_startgeld(self):
        v = self.make_veranstaltung(liga=self.liga, sportjahr=2025)
        r = self.patch_json(f'{VERANSTALTUNGEN_URL}/{v.id}', {'entry_fee': '30.00'}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['entry_fee'], '30.00')
