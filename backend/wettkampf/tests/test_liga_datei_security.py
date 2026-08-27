"""Regressionstests für Issue #25: Liga-Datei-Upload (PATCH /ligen/{id}/dateien) darf
sich nicht auf den client-kontrollierten content_type verlassen — die gespeicherte
Datei-Endung muss immer aus dem tatsächlich verifizierten Inhalt stammen, nie aus dem
client-gesendeten Dateinamen (Endungs-Schmuggel / Stored-XSS über /media/)."""
import io

from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from tests_base import BaseAPITestCase

LIGEN_URL = '/api/ligen'

_FAKE_HTML_PAYLOAD = b'<script>alert(document.cookie)</script>'
_MINIMAL_PDF = b'%PDF-1.4\n%%EOF'


def _png_bytes(width: int = 30, height: int = 20) -> bytes:
    buf = io.BytesIO()
    Image.new('RGB', (width, height), color=(1, 2, 3)).save(buf, format='PNG')
    return buf.getvalue()


def _upload_datei(client, liga_id, content, content_type, filename, headers, name='Anhang'):
    upload = SimpleUploadedFile(filename, content, content_type=content_type)
    data = encode_multipart(BOUNDARY, {'name': name, 'datei': upload})
    return client.patch(
        f'{LIGEN_URL}/{liga_id}/dateien', data=data, content_type=MULTIPART_CONTENT, **headers,
    )


class LigaDateiUploadSecurityTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga()

    def test_spoofed_image_content_type_with_html_payload_rejected(self):
        """content_type=image/png, aber echte Bytes sind kein Bild → 400, wie bei den
        anderen Bild-Uploads (Issue #107-Muster)."""
        r = _upload_datei(
            self.client, self.liga.id, _FAKE_HTML_PAYLOAD, 'image/png', 'evil.png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.liga.dateien.count(), 0)

    def test_html_smuggled_as_pdf_content_type_rejected(self):
        """HTML-Payload mit gefälschtem content_type=application/pdf → Magic-Bytes-Check
        (_verify_pdf) schlägt fehl, kein Stored-XSS über eine .pdf-getarnte HTML-Datei."""
        r = _upload_datei(
            self.client, self.liga.id, _FAKE_HTML_PAYLOAD, 'application/pdf', 'evil.pdf', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.liga.dateien.count(), 0)

    def test_valid_image_with_html_extension_gets_renamed_to_safe_extension(self):
        """Kernfall Issue #25: gültige PNG-Bytes, aber Client benennt die Datei .html und
        gibt content_type=image/png an — die gespeicherte Datei MUSS eine sichere Endung
        bekommen, sonst würde der Webserver sie später als text/html ausliefern."""
        r = _upload_datei(
            self.client, self.liga.id, _png_bytes(), 'image/png', 'evil.html', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)
        d = self.liga.dateien.get()
        ext = d.datei.name.rsplit('.', 1)[-1].lower()
        self.assertIn(ext, ('jpg', 'jpeg', 'png', 'webp', 'gif'))
        self.assertFalse(r.json()['is_pdf'])

    def test_valid_pdf_upload_accepted_and_renamed(self):
        r = _upload_datei(
            self.client, self.liga.id, _MINIMAL_PDF, 'application/pdf', 'ausschreibung.pdf', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)
        d = self.liga.dateien.get()
        self.assertTrue(d.datei.name.lower().endswith('.pdf'))
        self.assertTrue(r.json()['is_pdf'])

    def test_pdf_with_smuggled_html_extension_gets_pdf_extension(self):
        """Gültige PDF-Bytes, aber Client-Dateiname endet auf .exe — Endung wird trotzdem
        auf .pdf normalisiert, nicht der client-gesendete Name übernommen."""
        r = _upload_datei(
            self.client, self.liga.id, _MINIMAL_PDF, 'application/pdf', 'not-a-virus.exe', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)
        d = self.liga.dateien.get()
        self.assertTrue(d.datei.name.lower().endswith('.pdf'))

    def test_download_endpoint_forces_attachment(self):
        upload_r = _upload_datei(
            self.client, self.liga.id, _MINIMAL_PDF, 'application/pdf', 'a.pdf', self.auth(self.staff),
        )
        datei_id = upload_r.json()['id']
        r = self.client.get(f'{LIGEN_URL}/{self.liga.id}/dateien/{datei_id}/download')
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment', r.headers.get('Content-Disposition', ''))


class GuardedMediaServeExtensionAllowlistTests(BaseAPITestCase):
    """Issue #25, Defense-in-Depth: /media/ liefert nur noch eine feste Endungs-Allowlist
    aus — schützt auch bereits (z.B. vor diesem Fix) unsicher gespeicherte Dateien."""

    def test_unsafe_extension_under_media_is_404(self):
        import shutil
        from pathlib import Path
        from django.conf import settings

        media_root = Path(settings.MEDIA_ROOT)
        test_dir = media_root / '_issue25_guard_test'
        test_dir.mkdir(parents=True, exist_ok=True)
        self.addCleanup(shutil.rmtree, test_dir, ignore_errors=True)
        (test_dir / 'evil.html').write_bytes(b'<script>alert(1)</script>')

        r = self.client.get('/media/_issue25_guard_test/evil.html')
        self.assertEqual(r.status_code, 404)

    def test_safe_extension_under_media_still_served(self):
        import shutil
        from pathlib import Path
        from django.conf import settings

        media_root = Path(settings.MEDIA_ROOT)
        test_dir = media_root / '_issue25_guard_test_ok'
        test_dir.mkdir(parents=True, exist_ok=True)
        self.addCleanup(shutil.rmtree, test_dir, ignore_errors=True)
        (test_dir / 'ok.png').write_bytes(_png_bytes())

        r = self.client.get('/media/_issue25_guard_test_ok/ok.png')
        self.assertEqual(r.status_code, 200)
