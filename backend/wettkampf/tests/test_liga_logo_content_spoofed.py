"""Regressionstest: Liga-Logo-Upload verifiziert den tatsächlichen Bildinhalt,
nicht nur den client-gesendeten content_type (Issue #107)."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from tests_base import BaseAPITestCase

LIGEN_URL = '/api/ligen'

_FAKE_HTML_PAYLOAD = b'<script>alert(document.cookie)</script>'


class LigaLogoContentValidationTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga()

    def test_spoofed_content_type_with_non_image_payload_rejected(self):
        upload = SimpleUploadedFile('logo.png', _FAKE_HTML_PAYLOAD, content_type='image/png')
        data = encode_multipart(BOUNDARY, {'logo': upload})
        r = self.client.patch(
            f'{LIGEN_URL}/{self.liga.id}/logo',
            data=data, content_type=MULTIPART_CONTENT, **self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)
        self.liga.refresh_from_db()
        self.assertFalse(bool(self.liga.logo))
