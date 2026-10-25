"""Issue #125 — Druckdokument `aushang`: Merge-Daten (QR auf die Ligatabelle) und Standardvorlage."""
import base64
import datetime
import io
import re

from django.core.management import call_command
from django.test import override_settings
from PIL import Image

from tests_base import BaseAPITestCase
from wettkampf.models import DruckVorlage

URL = '/api/wettkampftage/{}/druckdaten/aushang'


@override_settings(FRONTEND_URL='https://liga.example.org/')
class AushangDruckdatenTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga('Landesliga')
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, sportjahr=2025)
        self.ausrichter_verein = self.make_verein('SV Gastgeber')
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        self.wtag.datum = datetime.date(2025, 11, 8)
        self.wtag.beginn = '10:00'
        self.wtag.strasse = 'Schützenweg 1'
        self.wtag.plz = '12345'
        self.wtag.ortsname = 'Musterstadt'
        self.wtag.ortsinfo = 'Halle 2'
        self.wtag.ausrichter = self.ausrichter_verein
        self.wtag.save()

    def test_admin_liefert_einen_datensatz_mit_allen_feldern(self):
        r = self.get(URL.format(self.wtag.id), user=self.staff)
        self.assertEqual(r.status_code, 200)
        daten = r.json()
        self.assertEqual(len(daten), 1)
        d = daten[0]
        self.assertEqual(d['liga_name'], 'Landesliga')
        self.assertEqual(d['saison'], '2025/2026')
        self.assertEqual(d['wettkampftag_nr'], str(self.wtag.tag))
        self.assertEqual(d['datum'], '08.11.2025')
        self.assertEqual(d['beginn'], '10:00')
        self.assertEqual(d['ort'], 'Schützenweg 1, 12345 Musterstadt, Halle 2')
        self.assertEqual(d['ausrichter'], 'SV Gastgeber')
        self.assertTrue(d['liga_logo_base64'].startswith('data:image/png;base64,'))

    def test_qr_url_und_png(self):
        d = self.get(URL.format(self.wtag.id), user=self.staff).json()[0]
        self.assertEqual(d['qr_url'], f'https://liga.example.org/ligen/{self.liga.id}?tab=tabelle')
        prefix = 'data:image/png;base64,'
        self.assertTrue(d['qr_base64'].startswith(prefix))
        img = Image.open(io.BytesIO(base64.b64decode(d['qr_base64'][len(prefix):])))
        self.assertEqual(img.format, 'PNG')

    def test_leere_ortsteile_und_kein_ausrichter(self):
        self.wtag.strasse = self.wtag.plz = self.wtag.ortsinfo = ''
        self.wtag.ausrichter = None
        self.wtag.save()
        d = self.get(URL.format(self.wtag.id), user=self.staff).json()[0]
        self.assertEqual(d['ort'], 'Musterstadt')
        self.assertEqual(d['ausrichter'], '')

    def test_ligaleiter_und_ausrichter_wie_bei_anderen_druckdaten(self):
        ligaleiter = self.grant(self.make_user('ll'), 'change_liga', 'view_wettkampftag')
        ausrichter = self.grant(self.make_user('au'), 'run_wettkampftag', 'view_wettkampftag')
        self.assertEqual(self.get(URL.format(self.wtag.id), user=ligaleiter).status_code, 200)
        self.assertEqual(self.get(URL.format(self.wtag.id), user=ausrichter).status_code, 200)

    def test_ohne_token_401(self):
        self.assertEqual(self.client.get(URL.format(self.wtag.id)).status_code, 401)

    def test_ohne_berechtigung_403(self):
        self.assertEqual(self.get(URL.format(self.wtag.id), user=self.make_user('nix')).status_code, 403)

    def test_unbekannter_wettkampftag_404(self):
        self.assertEqual(self.get(URL.format(999999), user=self.staff).status_code, 404)


class AushangSeedTests(BaseAPITestCase):
    def test_seed_legt_genau_eine_standardvorlage_an_und_ist_idempotent(self):
        call_command('seed_druckvorlagen')
        call_command('seed_druckvorlagen')
        vorlagen = DruckVorlage.objects.filter(dokument_typ='aushang', ist_standard=True)
        self.assertEqual(vorlagen.count(), 1)

    def test_vorlage_ist_a4_hochformat_und_bindet_nur_vorhandene_merge_keys(self):
        call_command('seed_druckvorlagen')
        tpl = DruckVorlage.objects.get(dokument_typ='aushang', ist_standard=True).template_json
        self.assertEqual((tpl['basePdf']['width'], tpl['basePdf']['height']), (210, 297))
        schema = tpl['schemas'][0]
        keys = {'liga_name', 'saison', 'liga_logo_base64', 'wettkampftag_nr', 'datum', 'beginn', 'ort',
                'ausrichter', 'qr_base64', 'qr_url'}
        for feld in schema:
            if feld['type'] == 'image':
                self.assertIn(feld['name'], keys)
            elif feld['readOnly']:
                for platzhalter in re.findall(r'\{(\w+)\}', feld['content']):
                    self.assertIn(platzhalter, keys)
        self.assertEqual({f['name'] for f in schema if f['type'] == 'image'}, {'liga_logo_base64', 'qr_base64'})
