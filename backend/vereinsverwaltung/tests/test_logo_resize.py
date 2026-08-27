"""Tests für automatisches Logo-Resize + GIF-Frame-Reduktion (Issue #24)."""
import io

from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from tests_base import BaseAPITestCase
from wettkampf.api._helpers import _RASTER_MAX_DIMENSION

VEREINE_URL = '/api/vereine'
REGIONEN_URL = '/api/regionen'


def _png_bytes(width: int, height: int) -> bytes:
    buf = io.BytesIO()
    Image.new('RGB', (width, height), color=(10, 20, 30)).save(buf, format='PNG')
    return buf.getvalue()


def _animated_gif_bytes(width: int = 200, height: int = 100, frames: int = 3) -> bytes:
    imgs = [Image.new('RGB', (width, height), color=(i * 30, 0, 0)) for i in range(frames)]
    buf = io.BytesIO()
    imgs[0].save(buf, format='GIF', save_all=True, append_images=imgs[1:], duration=100, loop=0)
    return buf.getvalue()


def _upload_file(client, url, content, content_type, headers, filename='logo.png'):
    upload = SimpleUploadedFile(filename, content, content_type=content_type)
    data = encode_multipart(BOUNDARY, {'logo': upload})
    return client.patch(url, data=data, content_type=MULTIPART_CONTENT, **headers)


class LogoResizeUploadTests(BaseAPITestCase):
    """Prüft das Resize-Verhalten direkt am Upload-Endpunkt (Verein)."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='ResizeTV', identifier='resizetv')

    def test_oversized_png_is_downscaled(self):
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            _png_bytes(2000, 500), 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        with Image.open(self.verein.logo) as img:
            self.assertLessEqual(max(img.size), _RASTER_MAX_DIMENSION)
            # Seitenverhältnis (4:1) bleibt erhalten.
            self.assertAlmostEqual(img.size[0] / img.size[1], 4.0, delta=0.05)

    def test_small_png_is_not_upscaled(self):
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            _png_bytes(50, 40), 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        with Image.open(self.verein.logo) as img:
            self.assertEqual(img.size, (50, 40))

    def test_animated_gif_is_reduced_to_first_frame(self):
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            _animated_gif_bytes(), 'image/gif', self.auth(self.staff), filename='logo.gif',
        )
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        with Image.open(self.verein.logo) as img:
            self.assertFalse(getattr(img, 'is_animated', False))

    def test_spoofed_content_type_still_rejected(self):
        """Regression: Issue #107-Schutz muss nach dem Resize-Umbau weiter greifen."""
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            b'<script>alert(1)</script>', 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)
        self.verein.refresh_from_db()
        self.assertFalse(bool(self.verein.logo))


class ResizeExistingLogosCommandTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='CmdTV', identifier='cmdtv')

    def _set_verein_logo(self, content: bytes, name: str = 'logo.png') -> None:
        self.verein.logo.save(name, SimpleUploadedFile(name, content), save=True)

    def test_command_resizes_oversized_stored_logo(self):
        self._set_verein_logo(_png_bytes(2000, 1000))
        call_command('resize_existing_logos')
        self.verein.refresh_from_db()
        with Image.open(self.verein.logo) as img:
            self.assertLessEqual(max(img.size), _RASTER_MAX_DIMENSION)

    def test_command_is_idempotent(self):
        self._set_verein_logo(_png_bytes(2000, 1000))
        call_command('resize_existing_logos')
        self.verein.refresh_from_db()
        first_name = self.verein.logo.name
        call_command('resize_existing_logos')
        self.verein.refresh_from_db()
        self.assertEqual(self.verein.logo.name, first_name)

    def test_command_skips_already_small_logo(self):
        self._set_verein_logo(_png_bytes(100, 100))
        original_name = self.verein.logo.name
        call_command('resize_existing_logos')
        self.verein.refresh_from_db()
        self.assertEqual(self.verein.logo.name, original_name)

    def test_command_reduces_animated_gif_in_liga_logo(self):
        liga = self.make_liga(region=self.region)
        liga.logo.save('logo.gif', SimpleUploadedFile('logo.gif', _animated_gif_bytes()), save=True)
        call_command('resize_existing_logos')
        liga.refresh_from_db()
        with Image.open(liga.logo) as img:
            self.assertFalse(getattr(img, 'is_animated', False))
