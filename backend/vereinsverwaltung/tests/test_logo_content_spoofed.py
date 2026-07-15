"""Regressionstests: Logo-Upload verifiziert den tatsächlichen Bildinhalt,
nicht nur den client-gesendeten content_type (Issue #107).

Der client-gesendete content_type ist frei wählbar — eine Datei mit z.B.
HTML/JS-Inhalt, aber vorgetäuschtem 'image/png'-content_type, darf nicht
gespeichert werden.
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from tests_base import BaseAPITestCase

REGIONEN_URL = '/api/regionen'
VEREINE_URL = '/api/vereine'

_FAKE_HTML_PAYLOAD = b'<script>alert(document.cookie)</script>'


def _upload_file(client, url, field_name, content, content_type, headers):
    upload = SimpleUploadedFile(f'{field_name}.png', content, content_type=content_type)
    data = encode_multipart(BOUNDARY, {field_name: upload})
    return client.patch(url, data=data, content_type=MULTIPART_CONTENT, **headers)


class VereinLogoContentValidationTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='SpoofTV', identifier='spooftv')

    def test_spoofed_content_type_with_non_image_payload_rejected(self):
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            'logo', _FAKE_HTML_PAYLOAD, 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)
        self.verein.refresh_from_db()
        self.assertFalse(bool(self.verein.logo))


class RegionLogoContentValidationTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()

    def test_spoofed_content_type_with_non_image_payload_rejected(self):
        r = _upload_file(
            self.client, f'{REGIONEN_URL}/{self.region.id}/logo',
            'logo', _FAKE_HTML_PAYLOAD, 'image/webp', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)
        self.region.refresh_from_db()
        self.assertFalse(bool(self.region.logo))
