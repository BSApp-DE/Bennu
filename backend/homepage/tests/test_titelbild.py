"""Tests für das Titelbild von Textblock-Widgets (HomepageWidgetBild)."""
import struct
import zlib

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY

from homepage.models import HomepageConfig, HomepageWidgetBild
from tests_base import BaseAPITestCase

CONFIG_URL = '/api/homepage/config'


def _titelbild_url(widget_id):
    return f'/api/homepage/config/widgets/{widget_id}/titelbild'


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


def _upload(client, widget_id, content, content_type, headers):
    upload = SimpleUploadedFile('titelbild.png', content, content_type=content_type)
    data = encode_multipart(BOUNDARY, {'cover_image': upload})
    return client.patch(_titelbild_url(widget_id), data=data, content_type=MULTIPART_CONTENT, **headers)


class TitelbildUploadTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.user = self.make_user('normaluser')

    def test_upload_als_staff_erfolgreich(self):
        r = _upload(self.client, 'widget-1', _minimal_png(), 'image/png', self.auth(self.staff))
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['widget_id'], 'widget-1')
        self.assertTrue(data['cover_image_url'])
        self.assertTrue(HomepageWidgetBild.objects.filter(widget_id='widget-1').exists())

    def test_upload_forbidden_normaler_user(self):
        r = _upload(self.client, 'widget-1', _minimal_png(), 'image/png', self.auth(self.user))
        self.assertEqual(r.status_code, 403)

    def test_upload_unauthenticated(self):
        upload = SimpleUploadedFile('titelbild.png', _minimal_png(), content_type='image/png')
        data = encode_multipart(BOUNDARY, {'cover_image': upload})
        r = self.client.patch(_titelbild_url('widget-1'), data=data, content_type=MULTIPART_CONTENT)
        self.assertEqual(r.status_code, 401)

    def test_upload_ungueltiges_format_abgelehnt(self):
        r = _upload(
            self.client, 'widget-1', b'not-an-image', 'application/pdf', self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 400)

    def test_upload_zu_gross_abgelehnt(self):
        oversized = b'\x00' * (2 * 1024 * 1024 + 1)
        r = _upload(self.client, 'widget-1', oversized, 'image/png', self.auth(self.staff))
        self.assertEqual(r.status_code, 400)

    def test_upload_ersetzt_bestehendes_bild(self):
        _upload(self.client, 'widget-1', _minimal_png(), 'image/png', self.auth(self.staff))
        r = _upload(self.client, 'widget-1', _minimal_png(), 'image/png', self.auth(self.staff))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(HomepageWidgetBild.objects.filter(widget_id='widget-1').count(), 1)


class TitelbildDeleteTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.user = self.make_user('normaluser')
        _upload(self.client, 'widget-1', _minimal_png(), 'image/png', self.auth(self.staff))

    def test_delete_als_staff_erfolgreich(self):
        r = self.client.delete(_titelbild_url('widget-1'), **self.auth(self.staff))
        self.assertEqual(r.status_code, 204)
        self.assertFalse(HomepageWidgetBild.objects.filter(widget_id='widget-1').exists())

    def test_delete_nicht_vorhanden_ist_idempotent(self):
        r = self.client.delete(_titelbild_url('unbekannt'), **self.auth(self.staff))
        self.assertEqual(r.status_code, 204)

    def test_delete_forbidden_normaler_user(self):
        r = self.client.delete(_titelbild_url('widget-1'), **self.auth(self.user))
        self.assertEqual(r.status_code, 403)
        self.assertTrue(HomepageWidgetBild.objects.filter(widget_id='widget-1').exists())

    def test_delete_unauthenticated(self):
        r = self.client.delete(_titelbild_url('widget-1'))
        self.assertEqual(r.status_code, 401)


class TitelbildConfigIntegrationTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()

    def test_get_config_enthaelt_titelbild_url_nur_fuer_passendes_widget(self):
        _upload(self.client, 'widget-mit-bild', _minimal_png(), 'image/png', self.auth(self.staff))
        config = HomepageConfig.get_singleton()
        config.widgets = [
            {'id': 'widget-mit-bild', 'type': 'text_block', 'title': 'A', 'content': ''},
            {'id': 'widget-ohne-bild', 'type': 'text_block', 'title': 'B', 'content': ''},
        ]
        config.save()

        r = self.client.get(CONFIG_URL)
        self.assertEqual(r.status_code, 200)
        widgets = {w['id']: w for w in r.json()['widgets']}
        self.assertIn('cover_image_url', widgets['widget-mit-bild'])
        self.assertTrue(widgets['widget-mit-bild']['cover_image_url'])
        self.assertNotIn('cover_image_url', widgets['widget-ohne-bild'])

    def test_update_config_raeumt_verwaiste_titelbilder_auf(self):
        _upload(self.client, 'widget-alt', _minimal_png(), 'image/png', self.auth(self.staff))
        self.assertTrue(HomepageWidgetBild.objects.filter(widget_id='widget-alt').exists())

        widgets = [{'id': 'widget-neu', 'type': 'text_block', 'title': 'Neu', 'content': ''}]
        r = self.patch_json(CONFIG_URL, {'widgets': widgets}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(HomepageWidgetBild.objects.filter(widget_id='widget-alt').exists())

    def test_update_config_behaelt_titelbild_fuer_weiterhin_vorhandenes_widget(self):
        _upload(self.client, 'widget-1', _minimal_png(), 'image/png', self.auth(self.staff))

        widgets = [{'id': 'widget-1', 'type': 'text_block', 'title': 'Bleibt', 'content': ''}]
        r = self.patch_json(CONFIG_URL, {'widgets': widgets}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(HomepageWidgetBild.objects.filter(widget_id='widget-1').exists())

    def test_update_config_persistiert_kein_titelbild_url_feld(self):
        widgets = [
            {'id': 'widget-1', 'type': 'text_block', 'title': 'X', 'content': '', 'cover_image_url': 'stale'}
        ]
        r = self.patch_json(CONFIG_URL, {'widgets': widgets}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('cover_image_url', r.json()['widgets'][0])
        self.assertNotIn('cover_image_url', HomepageConfig.get_singleton().widgets[0])
