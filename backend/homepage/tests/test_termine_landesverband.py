"""Startseiten-Widget „Nächste Wettkampftage“: Landesverband der Liga (`association_name`)."""
import datetime

from django.utils import timezone

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Region
from wettkampf.models import Veranstaltung, Wettkampftag

URL = '/api/homepage/naechste-termine'
ALT_URL = '/api/homepage/naechste-wettkampftage'


class TermineLandesverbandTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.bund = Region.objects.create(region_name='Deutschland', region_kuerzel='DE', region_typ='Bund')
        self.baden = Region.objects.create(
            region_name='Baden', region_kuerzel='BA', region_typ='Landesverband', region_uebergeordnet=self.bund)
        self.wuertt = Region.objects.create(
            region_name='Württemberg', region_kuerzel='WU', region_typ='Landesverband',
            region_uebergeordnet=self.bund)
        # gleichnamige Bezirke in beiden Landesverbänden (wie im echten Datenbestand: „Stuttgart“)
        self.bezirk_baden = Region.objects.create(
            region_name='Stuttgart', region_kuerzel='S', region_typ='Bezirk', region_uebergeordnet=self.baden)
        self.bezirk_wuertt = Region.objects.create(
            region_name='Stuttgart', region_kuerzel='S', region_typ='Bezirk', region_uebergeordnet=self.wuertt)
        self.datum = timezone.localdate() + datetime.timedelta(days=5)

    def termin(self, liga):
        va = Veranstaltung.objects.create(
            name=f'{liga.name} 2026', sportjahr=2026, liga=liga,
            meldedeadline=datetime.date(2026, 6, 1), groesse=4,
        )
        return Wettkampftag.objects.create(veranstaltung=va, tag=1, datum=self.datum)

    def test_gleichnamige_ligen_zeigen_ihren_landesverband(self):
        self.termin(self.make_liga('Landesliga', region=self.baden))
        self.termin(self.make_liga('Landesliga', region=self.wuertt))
        r = self.client.get(URL)
        self.assertEqual(r.status_code, 200, r.content)
        termine = r.json()[0]['appointments']
        self.assertEqual(sorted(t['association_name'] for t in termine), ['Baden', 'Württemberg'])

    def test_liga_in_bezirk_loest_den_landesverband_ueber_den_regionenbaum_auf(self):
        self.termin(self.make_liga('Bezirksliga', region=self.bezirk_wuertt))
        self.termin(self.make_liga('Bezirksliga', region=self.bezirk_baden))
        termine = self.client.get(URL).json()[0]['appointments']
        self.assertEqual(sorted(t['association_name'] for t in termine), ['Baden', 'Württemberg'])

    def test_kein_landesverband_im_baum_ergibt_none(self):
        ohne = Region.objects.create(region_name='Irgendwo', region_kuerzel='X', region_typ='Bezirk')
        self.termin(self.make_liga('Solo-Liga', region=ohne))
        termine = self.client.get(URL).json()[0]['appointments']
        self.assertIsNone(termine[0]['association_name'])

    def test_alter_endpoint_liefert_das_feld_ebenfalls(self):
        self.termin(self.make_liga('Landesliga', region=self.baden))
        r = self.client.get(ALT_URL)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()[0]['association_name'], 'Baden')
