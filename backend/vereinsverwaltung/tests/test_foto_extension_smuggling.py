"""Regressionstest Issue #25: Mitglieder-Foto-Upload nutzt jetzt denselben Verify+
Endungs-Normalisierungs-Helper wie die Logo-Uploads statt reinem PIL-Verify — verhindert
Endungs-Schmuggel (z.B. gültige PNG-Bytes unter einem .html-Dateinamen)."""
import io

from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from tests_base import BaseAPITestCase

MITGLIEDER_URL = '/api/mitglieder'


def _png_bytes(width: int = 30, height: int = 20) -> bytes:
    buf = io.BytesIO()
    Image.new('RGB', (width, height), color=(4, 5, 6)).save(buf, format='PNG')
    return buf.getvalue()


def _upload_foto(client, mitglied_id, content, content_type, filename, headers):
    upload = SimpleUploadedFile(filename, content, content_type=content_type)
    data = encode_multipart(BOUNDARY, {'photo': upload})
    return client.patch(
        f'{MITGLIEDER_URL}/{mitglied_id}/foto', data=data, content_type=MULTIPART_CONTENT, **headers,
    )


class MitgliedFotoExtensionSmugglingTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.mitglied = self.make_mitglied()

    def test_valid_image_with_html_extension_gets_renamed_to_safe_extension(self):
        r = _upload_foto(
            self.client, self.mitglied.id, _png_bytes(), 'image/png', 'evil.html', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)
        self.mitglied.refresh_from_db()
        ext = self.mitglied.foto.name.rsplit('.', 1)[-1].lower()
        self.assertIn(ext, ('jpg', 'jpeg', 'png', 'webp', 'gif'))

    def test_spoofed_content_type_with_non_image_payload_still_rejected(self):
        """Regression: Issue #107-Schutz muss nach der Umstellung auf
        _verify_raster_image weiter greifen."""
        r = _upload_foto(
            self.client, self.mitglied.id, b'<script>alert(1)</script>', 'image/png', 'evil.png',
            self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)
        self.mitglied.refresh_from_db()
        self.assertFalse(bool(self.mitglied.foto))
