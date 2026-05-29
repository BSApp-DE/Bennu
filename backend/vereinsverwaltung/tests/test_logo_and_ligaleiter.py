"""Tests für Logo-Upload und Ligaleiter-Filterung in vereinsverwaltung."""
import struct
import zlib
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Region, Verein, Vereinsmitglied

REGIONEN_URL = '/api/regionen'
VEREINE_URL = '/api/vereine'
MITGLIEDER_URL = '/api/mitglieder'


def _minimal_png():
    """Minimales, gültiges 1x1 PNG als Bytes."""
    def _chunk(name, data):
        c = struct.pack('>I', len(data)) + name + data
        return c + struct.pack('>I', zlib.crc32(name + data) & 0xFFFFFFFF)
    png = b'\x89PNG\r\n\x1a\n'
    png += _chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
    png += _chunk(b'IDAT', zlib.compress(b'\x00\xff\xff\xff'))
    png += _chunk(b'IEND', b'')
    return png


def _upload_file(client, url, field_name, content, content_type, headers):
    upload = SimpleUploadedFile(f'{field_name}.png', content, content_type=content_type)
    data = encode_multipart(BOUNDARY, {field_name: upload})
    return client.patch(url, data=data, content_type=MULTIPART_CONTENT, **headers)


class VereinLogoUploadTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='LogoTV', identifier='logotv')

    def test_upload_logo_valid_png(self):
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            'logo', _minimal_png(), 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        self.assertTrue(bool(self.verein.logo))

    def test_upload_logo_invalid_type(self):
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            'logo', b'not an image', 'text/plain', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)

    def test_upload_logo_too_large(self):
        huge = b'\x00' * (3 * 1024 * 1024)
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            'logo', huge, 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)

    def test_delete_logo_staff(self):
        _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            'logo', _minimal_png(), 'image/png', self.auth(self.staff),
        )
        r = self.delete(f'{VEREINE_URL}/{self.verein.id}/logo', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.verein.refresh_from_db()
        self.assertFalse(bool(self.verein.logo))

    def test_delete_logo_no_logo_is_ok(self):
        r = self.delete(f'{VEREINE_URL}/{self.verein.id}/logo', user=self.staff)
        self.assertEqual(r.status_code, 204)


class RegionLogoUploadTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()

    def test_upload_region_logo_staff(self):
        r = _upload_file(
            self.client, f'{REGIONEN_URL}/{self.region.id}/logo',
            'logo', _minimal_png(), 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)

    def test_upload_region_logo_invalid_type(self):
        r = _upload_file(
            self.client, f'{REGIONEN_URL}/{self.region.id}/logo',
            'logo', b'garbage', 'application/octet-stream', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)

    def test_upload_region_logo_too_large(self):
        huge = b'\x00' * (3 * 1024 * 1024)
        r = _upload_file(
            self.client, f'{REGIONEN_URL}/{self.region.id}/logo',
            'logo', huge, 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)

    def test_delete_region_logo_staff(self):
        _upload_file(
            self.client, f'{REGIONEN_URL}/{self.region.id}/logo',
            'logo', _minimal_png(), 'image/png', self.auth(self.staff),
        )
        r = self.delete(f'{REGIONEN_URL}/{self.region.id}/logo', user=self.staff)
        self.assertEqual(r.status_code, 204)


class MitgliedCreateEdgeCaseTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region)

    def test_create_mitglied_invalid_verein(self):
        r = self.post_json(MITGLIEDER_URL, {
            'vorname': 'X',
            'nachname': 'Y',
            'geburtsdatum': '1990-01-01',
            'nationalitaet': 'DE',
            'mitgliedsnummer': 'BADV001',
            'verein_id': 999999,
            'beitrittsdatum': '2020-01-01',
            'kampfrichter': False,
        }, user=self.staff)
        self.assertEqual(r.status_code, 404)
