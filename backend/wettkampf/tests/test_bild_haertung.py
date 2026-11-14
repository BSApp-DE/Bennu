"""Security-Review M4 (Issue #161): Pixel- und SVG-Limits der gemeinsamen Bild-Helfer."""
import io
import signal
import threading
import time
from unittest import mock

from django.core.files.uploadedfile import InMemoryUploadedFile, SimpleUploadedFile
from django.test import SimpleTestCase
from ninja.errors import HttpError
from PIL import Image

from backend.zeitlimit import ZeitlimitUeberschritten, zeitlimit
from homepage.models import LigaBericht
from homepage.tests.test_liga_berichte import BASE, LigaBerichtBase
from homepage.tests.test_titelbild import _minimal_png
from wettkampf.api import _helpers
from wettkampf.api._helpers import (
    _svg_to_png, _verify_generic_image, _verify_raster_image,
)


def _png_bytes(breite: int, hoehe: int, modus='L') -> bytes:
    buf = io.BytesIO()
    Image.new(modus, (breite, hoehe)).save(buf, 'PNG')
    return buf.getvalue()


def _upload(daten: bytes, name='bild.png', content_type='image/png'):
    return InMemoryUploadedFile(io.BytesIO(daten), 'bild', name, content_type, len(daten), None)


def _svg(inhalt: str) -> bytes:
    return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '\
           f'width="100" height="100">{inhalt}</svg>'.encode()


def _use_bombe(tiefe: int) -> bytes:
    defs = '<g id="g0"><rect width="10" height="10"/></g>'
    for i in range(1, tiefe + 1):
        defs += f'<g id="g{i}"><use xlink:href="#g{i - 1}"/><use xlink:href="#g{i - 1}" x="1"/></g>'
    return _svg(f'<defs>{defs}</defs><use xlink:href="#g{tiefe}"/>')


class PixelLimitTests(SimpleTestCase):

    def test_zu_viele_pixel_werden_vor_dem_dekodieren_abgelehnt(self):
        daten = _png_bytes(6000, 6000)  # 36 MP, als PNG nur wenige kB
        self.assertLess(len(daten), 200_000)
        for pruefer in (_verify_raster_image, _verify_generic_image):
            with self.subTest(pruefer.__name__):
                with mock.patch.object(Image.Image, 'load', side_effect=AssertionError('dekodiert')):
                    with self.assertRaises(HttpError) as ctx:
                        pruefer(_upload(daten))
                self.assertEqual(ctx.exception.status_code, 400)
                self.assertIn('Pixel', str(ctx.exception.message))

    def test_grosses_aber_erlaubtes_bild_wird_verkleinert(self):
        ergebnis = _verify_raster_image(_upload(_png_bytes(3000, 3000, 'RGB')))
        bild = Image.open(ergebnis.file)
        self.assertLessEqual(max(bild.size), 1000)

    def test_normale_bilder_bleiben_gueltig(self):
        self.assertIsNotNone(_verify_raster_image(_upload(_minimal_png())))
        self.assertIsNotNone(_verify_generic_image(_upload(_minimal_png())))

    def test_kein_bild_bleibt_400(self):
        with self.assertRaises(HttpError) as ctx:
            _verify_raster_image(_upload(b'GIF kein Bild'))
        self.assertEqual(ctx.exception.status_code, 400)

    def test_kleine_animation_wird_zum_ersten_frame(self):
        buf = io.BytesIO()
        frames = [Image.new('RGB', (40, 40), farbe) for farbe in ('red', 'blue')]
        frames[0].save(buf, 'GIF', save_all=True, append_images=frames[1:])
        ergebnis = _verify_raster_image(_upload(buf.getvalue(), 'a.gif', 'image/gif'))
        self.assertEqual(Image.open(ergebnis.file).format, 'WEBP')


class SvgHaertungTests(SimpleTestCase):

    def _render(self, daten: bytes):
        return _svg_to_png(_upload(daten, 'logo.svg', 'image/svg+xml'))

    def _abgelehnt(self, daten: bytes, maximal_sekunden=2.0):
        start = time.monotonic()
        with self.assertRaises(HttpError) as ctx:
            self._render(daten)
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertLess(time.monotonic() - start, maximal_sekunden)
        return ctx.exception

    def test_harmloses_svg_wird_gerendert(self):
        ergebnis = self._render(_svg('<rect width="50" height="50" fill="red"/>'))
        self.assertEqual(Image.open(ergebnis.file).format, 'PNG')

    def test_einfache_use_referenz_bleibt_erlaubt(self):
        daten = _svg('<defs><rect id="r" width="10" height="10"/></defs><use xlink:href="#r"/>')
        self.assertEqual(Image.open(self._render(daten).file).format, 'PNG')

    def test_verschachtelte_use_bombe_wird_sofort_abgelehnt(self):
        daten = _use_bombe(16)
        self.assertLess(len(daten), 3000)
        self._abgelehnt(daten)

    def test_selbstreferenz_wird_abgelehnt(self):
        self._abgelehnt(_svg('<g id="a"><use xlink:href="#a"/></g>'))

    def test_entity_bombe_wird_abgelehnt(self):
        bombe = (
            '<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "aaaaaaaaaa">'
            '<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;"><!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]>'
            '<svg xmlns="http://www.w3.org/2000/svg"><text>&c;</text></svg>'
        ).encode()
        self._abgelehnt(bombe)

    def test_externe_entity_wird_abgelehnt(self):
        daten = (
            '<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
            '<svg xmlns="http://www.w3.org/2000/svg"><text>&x;</text></svg>'
        ).encode()
        self._abgelehnt(daten)

    def test_kaputtes_svg_ist_400_statt_500(self):
        for daten in (b'<svg', b'kein xml', b'', b'<svg xmlns="http://www.w3.org/2000/svg"><foo></svg>'):
            with self.subTest(daten):
                self._abgelehnt(daten)

    def test_zu_viele_elemente_werden_abgelehnt(self):
        self._abgelehnt(_svg('<rect width="1" height="1"/>' * (_helpers._SVG_MAX_ELEMENTE + 10)))

    def test_renderfehler_der_bibliothek_wird_zu_400(self):
        with mock.patch('wettkampf.api._helpers.cairosvg.svg2png', side_effect=ValueError('boom')):
            with self.assertRaises(HttpError) as ctx:
                self._render(_svg('<rect width="1" height="1"/>'))
        self.assertEqual(ctx.exception.status_code, 400)

    def test_zeitlimit_bricht_zu_langes_rendern_ab(self):
        def langsam(**kw):
            while True:  # reine CPU-Schleife wie bei cairosvg
                pass

        with mock.patch.object(_helpers, '_SVG_ZEITLIMIT_SEKUNDEN', 1), \
                mock.patch('wettkampf.api._helpers.cairosvg.svg2png', side_effect=langsam):
            start = time.monotonic()
            with self.assertRaises(HttpError) as ctx:
                self._render(_svg('<rect width="1" height="1"/>'))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertLess(time.monotonic() - start, 3.0)


class ZeitlimitTests(SimpleTestCase):

    def test_bricht_endlosschleife_ab_und_stellt_signal_zurueck(self):
        alt = signal.getsignal(signal.SIGALRM)
        with self.assertRaises(ZeitlimitUeberschritten):
            with zeitlimit(0.3):
                while True:
                    pass
        self.assertEqual(signal.getsignal(signal.SIGALRM), alt)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL)[0], 0)

    def test_schneller_block_laeuft_normal_und_stoppt_den_timer(self):
        with zeitlimit(5):
            ergebnis = 1 + 1
        self.assertEqual(ergebnis, 2)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL)[0], 0)

    def test_null_oder_negativ_ist_ein_noop(self):
        for wert in (0, -1):
            with zeitlimit(wert):
                pass

    def test_in_nebenthreads_ist_der_kontext_ein_noop(self):
        ergebnisse = []

        def arbeit():
            with zeitlimit(0.05):
                time.sleep(0.2)
                ergebnisse.append('fertig')

        t = threading.Thread(target=arbeit)
        t.start()
        t.join()
        self.assertEqual(ergebnisse, ['fertig'])


class EndpointTests(LigaBerichtBase):
    """Die Härtung wirkt an den tatsächlichen Upload-Endpoints (hier: Berichtsbild)."""

    def test_ueberbreites_bild_ist_400_und_aendert_nichts(self):
        b = self.make()
        r = self.upload(b.id, self.leiter_a, content=_png_bytes(6000, 6000))
        self.assertEqual(r.status_code, 400)
        b.refresh_from_db()
        self.assertFalse(b.bild)

    def test_use_bombe_ist_400_statt_17_sekunden_cpu(self):
        b = self.make()
        start = time.monotonic()
        r = self.upload(b.id, self.leiter_a, content=_use_bombe(16), content_type='image/svg+xml')
        self.assertEqual(r.status_code, 400)
        self.assertLess(time.monotonic() - start, 3.0)

    def test_kaputtes_svg_ist_400_statt_500(self):
        b = self.make()
        r = self.upload(b.id, self.leiter_a, content=b'<svg', content_type='image/svg+xml')
        self.assertEqual(r.status_code, 400)

    def test_gueltige_bilder_funktionieren_weiter(self):
        b = self.make()
        self.assertEqual(self.upload(b.id, self.leiter_a).status_code, 200)
        svg = _svg('<rect width="50" height="50" fill="red"/>')
        self.assertEqual(self.upload(b.id, self.leiter_a, content=svg, content_type='image/svg+xml').status_code, 200)
        self.assertTrue(LigaBericht.objects.get(pk=b.id).bild)
        self.assertEqual(self.client.get(f'{BASE}/{b.id}').status_code, 200)
