"""Tests für automatisches Logo-Resize + WebP-Konvertierung + GIF-Frame-Reduktion
(Issue #24)."""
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


def _jpeg_bytes(width: int, height: int) -> bytes:
    buf = io.BytesIO()
    Image.new('RGB', (width, height), color=(200, 100, 50)).save(buf, format='JPEG')
    return buf.getvalue()


def _webp_bytes(width: int, height: int) -> bytes:
    buf = io.BytesIO()
    Image.new('RGBA', (width, height), color=(1, 2, 3, 255)).save(buf, format='WEBP')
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

    def test_png_is_converted_to_webp(self):
        """Speicherplatz-Optimierung (Issue #24): PNG wird nach WebP konvertiert,
        Alpha-Kanal bleibt dabei erhalten (Logos mit transparentem Hintergrund)."""
        buf = io.BytesIO()
        Image.new('RGBA', (60, 60), color=(10, 20, 30, 128)).save(buf, format='PNG')
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            buf.getvalue(), 'image/png', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        with Image.open(self.verein.logo) as img:
            self.assertEqual(img.format, 'WEBP')
            self.assertEqual(img.convert('RGBA').getpixel((0, 0))[3], 128)  # Alpha erhalten

    def test_jpeg_stays_jpeg(self):
        """JPEG wird nicht nach WebP konvertiert (bereits verlustbehaftet komprimiert)."""
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            _jpeg_bytes(60, 60), 'image/jpeg', self.auth(self.staff), filename='logo.jpg',
        )
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        with Image.open(self.verein.logo) as img:
            self.assertEqual(img.format, 'JPEG')

    def test_animated_gif_is_reduced_to_first_frame_and_converted_to_webp(self):
        r = _upload_file(
            self.client, f'{VEREINE_URL}/{self.verein.id}/logo',
            _animated_gif_bytes(), 'image/gif', self.auth(self.staff), filename='logo.gif',
        )
        self.assertEqual(r.status_code, 200)
        self.verein.refresh_from_db()
        with Image.open(self.verein.logo) as img:
            self.assertFalse(getattr(img, 'is_animated', False))
            self.assertEqual(img.format, 'WEBP')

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

    def test_command_converts_stored_png_to_webp(self):
        """PNG-Bestandsbild wird auch ohne Übergröße konvertiert (Speicherplatz-
        Optimierung, Issue #24)."""
        self._set_verein_logo(_png_bytes(100, 100))
        call_command('resize_existing_logos')
        self.verein.refresh_from_db()
        with Image.open(self.verein.logo) as img:
            self.assertEqual(img.format, 'WEBP')

    def test_command_skips_already_optimal_logo(self):
        """Bereits kleines + korrektes Zielformat (WebP) → kein erneutes Schreiben."""
        self._set_verein_logo(_webp_bytes(100, 100), name='logo.webp')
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
            self.assertEqual(img.format, 'WEBP')
