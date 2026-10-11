"""Tests für das Startseiten-Modul News (Issue #97)."""
import datetime
import os
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.test.client import MULTIPART_CONTENT, encode_multipart, BOUNDARY
from django.utils import timezone

from homepage.models import HomepageConfig, NewsBeitrag
from tests_base import BaseAPITestCase
from homepage.tests.test_titelbild import _minimal_png

BASE = '/api/homepage/news'
CONFIG_URL = '/api/homepage/config'

_MEDIA = tempfile.mkdtemp(prefix='news_test_media_')


def tearDownModule():
    shutil.rmtree(_MEDIA, ignore_errors=True)


def _heute():
    return timezone.localdate()


def _make(titel='Titel', text='<p>Hallo Welt</p>', tage=0, **kw):
    return NewsBeitrag.objects.create(
        titel=titel, text=text,
        veroeffentlicht_am=_heute() + datetime.timedelta(days=tage), **kw,
    )


def _upload(client, news_id, content, content_type, headers, name='bild.png'):
    upload = SimpleUploadedFile(name, content, content_type=content_type)
    data = encode_multipart(BOUNDARY, {'bild': upload})
    return client.patch(f'{BASE}/{news_id}/bild', data=data, content_type=MULTIPART_CONTENT, **headers)


@override_settings(MEDIA_ROOT=_MEDIA)
class NewsPublicTests(BaseAPITestCase):

    def test_liste_nur_veroeffentlicht_neueste_zuerst(self):
        alt = _make('alt', tage=-5)
        neu = _make('neu', tage=-1)
        _make('zukunft', tage=1)
        r = self.client.get(BASE)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([n['id'] for n in r.json()], [neu.id, alt.id])

    def test_limit_default_und_grenzen(self):
        for i in range(5):
            _make(f'n{i}', tage=-i)
        self.assertEqual(len(self.client.get(BASE).json()), 3)
        self.assertEqual(len(self.client.get(BASE + '?limit=1').json()), 1)
        self.assertEqual(len(self.client.get(BASE + '?limit=20').json()), 5)
        self.assertEqual(self.client.get(BASE + '?limit=0').status_code, 422)
        self.assertEqual(self.client.get(BASE + '?limit=21').status_code, 422)

    def test_alle_ohne_limit_ohne_zukunft(self):
        for i in range(25):
            _make(f'n{i}', tage=-i)
        _make('zukunft', tage=3)
        self.assertEqual(len(self.client.get(BASE + '/alle').json()), 25)

    def test_gleiches_datum_sortiert_nach_id_absteigend(self):
        a = _make('a')
        b = _make('b')
        ids = [n['id'] for n in self.client.get(BASE + '/alle').json()]
        self.assertEqual(ids, [b.id, a.id])

    def test_auszug_ohne_tags_und_gekuerzt(self):
        n = _make(text='<p>' + 'wort ' * 100 + '</p><ul><li>x</li></ul>')
        auszug = self.client.get(BASE).json()[0]['auszug']
        self.assertNotIn('<', auszug)
        self.assertLessEqual(len(auszug), 201)
        self.assertTrue(auszug.endswith('…'))
        self.assertEqual(n.id, self.client.get(BASE).json()[0]['id'])

    def test_liste_enthaelt_keinen_text_und_keinen_ersteller(self):
        _make(erstellt_von=self.make_staff())
        item = self.client.get(BASE).json()[0]
        self.assertNotIn('text', item)
        self.assertNotIn('erstellt_von', item)
        self.assertIsNone(item['bild_url'])

    def test_detail_mit_text(self):
        n = _make(text='<p>Inhalt</p>')
        r = self.client.get(f'{BASE}/{n.id}')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['text'], '<p>Inhalt</p>')
        self.assertNotIn('erstellt_von', r.json())

    def test_detail_zukunft_404(self):
        n = _make(tage=2)
        self.assertEqual(self.client.get(f'{BASE}/{n.id}').status_code, 404)

    def test_detail_unbekannt_404(self):
        self.assertEqual(self.client.get(f'{BASE}/99999').status_code, 404)

    def test_static_pfade_werden_nicht_als_id_gelesen(self):
        self.assertEqual(self.client.get(BASE + '/alle').status_code, 200)


@override_settings(MEDIA_ROOT=_MEDIA)
class NewsAdminTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.user = self.make_user('normal')
        self.ligaleiter = self.make_user('ligaleiter')

    def test_verwaltung_enthaelt_zukunft(self):
        _make('jetzt')
        _make('zukunft', tage=4)
        r = self.client.get(BASE + '/verwaltung', **self.auth(self.staff))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 2)

    def test_verwaltung_401_403(self):
        self.assertEqual(self.client.get(BASE + '/verwaltung').status_code, 401)
        self.assertEqual(self.client.get(BASE + '/verwaltung', **self.auth(self.user)).status_code, 403)

    def test_create_happy_path(self):
        r = self.post_json(BASE, {'titel': '  Neu  ', 'text': '<p>Text</p>'}, self.staff)
        self.assertEqual(r.status_code, 201)
        body = r.json()
        self.assertEqual(body['titel'], 'Neu')
        self.assertEqual(body['veroeffentlicht_am'], _heute().isoformat())
        n = NewsBeitrag.objects.get(pk=body['id'])
        self.assertEqual(n.erstellt_von, self.staff)

    def test_create_mit_datum(self):
        d = (_heute() + datetime.timedelta(days=7)).isoformat()
        r = self.post_json(BASE, {'titel': 'X', 'text': '<p>a</p>', 'veroeffentlicht_am': d}, self.staff)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['veroeffentlicht_am'], d)

    def test_create_401_403(self):
        payload = {'titel': 'X', 'text': '<p>a</p>'}
        self.assertEqual(self.post_json(BASE, payload).status_code, 401)
        self.assertEqual(self.post_json(BASE, payload, self.user).status_code, 403)
        self.grant(self.ligaleiter, 'change_liga')
        self.assertEqual(self.post_json(BASE, payload, self.ligaleiter).status_code, 403)
        self.assertEqual(NewsBeitrag.objects.count(), 0)

    def test_create_validierung_422(self):
        for payload in (
            {'titel': '', 'text': '<p>a</p>'},
            {'titel': '   ', 'text': '<p>a</p>'},
            {'titel': 'x' * 151, 'text': '<p>a</p>'},
            {'titel': 'X', 'text': ''},
            {'titel': 'X', 'text': '<script>alert(1)</script>'},
            {'titel': 'X', 'text': '<p>  </p>'},
        ):
            r = self.post_json(BASE, payload, self.staff)
            self.assertEqual(r.status_code, 422, payload)

    def test_titel_150_zeichen_ok(self):
        r = self.post_json(BASE, {'titel': 'x' * 150, 'text': '<p>a</p>'}, self.staff)
        self.assertEqual(r.status_code, 201)

    def test_html_wird_bereinigt(self):
        r = self.post_json(
            BASE, {'titel': 'X', 'text': '<p>ok<script>alert(1)</script><img src=x onerror=1></p>'},
            self.staff,
        )
        text = r.json()['text']
        self.assertNotIn('script', text)
        self.assertNotIn('<img', text)
        self.assertIn('ok', text)

    def test_patch_happy_path_und_bereinigung(self):
        n = _make()
        r = self.patch_json(
            f'{BASE}/{n.id}', {'titel': 'Neu', 'text': '<p>x</p><script>1</script>'}, self.staff,
        )
        self.assertEqual(r.status_code, 200)
        n.refresh_from_db()
        self.assertEqual(n.titel, 'Neu')
        self.assertNotIn('script', n.text)

    def test_patch_teilweise_laesst_rest_unveraendert(self):
        n = _make(titel='A', text='<p>B</p>')
        self.patch_json(f'{BASE}/{n.id}', {'titel': 'C'}, self.staff)
        n.refresh_from_db()
        self.assertEqual((n.titel, n.text), ('C', '<p>B</p>'))

    def test_patch_404_401_403_422(self):
        n = _make()
        self.assertEqual(self.patch_json(f'{BASE}/99999', {'titel': 'X'}, self.staff).status_code, 404)
        self.assertEqual(self.patch_json(f'{BASE}/{n.id}', {'titel': 'X'}).status_code, 401)
        self.assertEqual(self.patch_json(f'{BASE}/{n.id}', {'titel': 'X'}, self.user).status_code, 403)
        self.assertEqual(self.patch_json(f'{BASE}/{n.id}', {'titel': ''}, self.staff).status_code, 422)
        self.assertEqual(self.patch_json(f'{BASE}/{n.id}', {'text': '<script>1</script>'}, self.staff).status_code, 422)

    def test_delete_happy_path_401_403_404(self):
        n = _make()
        self.assertEqual(self.client.delete(f'{BASE}/{n.id}').status_code, 401)
        self.assertEqual(self.client.delete(f'{BASE}/{n.id}', **self.auth(self.user)).status_code, 403)
        self.assertEqual(self.client.delete(f'{BASE}/99999', **self.auth(self.staff)).status_code, 404)
        self.assertEqual(self.client.delete(f'{BASE}/{n.id}', **self.auth(self.staff)).status_code, 204)
        self.assertFalse(NewsBeitrag.objects.filter(pk=n.id).exists())


@override_settings(MEDIA_ROOT=_MEDIA)
class NewsBildTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.user = self.make_user('normal')
        self.news = _make()

    def _upload(self, content=None, ctype='image/png', user=None, news_id=None):
        headers = self.auth(user or self.staff)
        return _upload(self.client, news_id or self.news.id, content or _minimal_png(), ctype, headers)

    def test_upload_happy_path(self):
        r = self._upload()
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['bild_url'])
        self.news.refresh_from_db()
        self.assertTrue(os.path.exists(self.news.bild.path))
        self.assertEqual(self.client.get(f'{BASE}/{self.news.id}').json()['bild_url'], r.json()['bild_url'])

    def test_upload_401_403_404(self):
        upload = SimpleUploadedFile('b.png', _minimal_png(), content_type='image/png')
        data = encode_multipart(BOUNDARY, {'bild': upload})
        r = self.client.patch(f'{BASE}/{self.news.id}/bild', data=data, content_type=MULTIPART_CONTENT)
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self._upload(user=self.user).status_code, 403)
        self.assertEqual(self._upload(news_id=99999).status_code, 404)

    def test_upload_ungueltiger_typ(self):
        self.assertEqual(self._upload(b'hallo', 'text/plain').status_code, 400)

    def test_upload_zu_gross(self):
        self.assertEqual(self._upload(b'0' * (2 * 1024 * 1024 + 1)).status_code, 400)

    def test_upload_gefaelschter_typ(self):
        r = self._upload(b'<html><script>alert(1)</script></html>', 'image/png')
        self.assertEqual(r.status_code, 400)
        self.news.refresh_from_db()
        self.assertFalse(self.news.bild)

    def test_upload_svg_wird_zu_png(self):
        svg = (b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
               b'<rect width="10" height="10" fill="red"/></svg>')
        r = self._upload(svg, 'image/svg+xml')
        self.assertEqual(r.status_code, 200)
        self.news.refresh_from_db()
        self.assertTrue(self.news.bild.name.endswith('.png'))

    def test_ersetzen_entfernt_alte_datei(self):
        self._upload()
        self.news.refresh_from_db()
        alt = self.news.bild.path
        # Eindeutig anderer Dateiname, damit alt/neu unterscheidbar sind
        r = _upload(self.client, self.news.id, _minimal_png(), 'image/png',
                    self.auth(self.staff), name='zweites.png')
        self.assertEqual(r.status_code, 200)
        self.news.refresh_from_db()
        self.assertNotEqual(alt, self.news.bild.path)
        self.assertFalse(os.path.exists(alt))
        self.assertTrue(os.path.exists(self.news.bild.path))

    def test_bild_loeschen_entfernt_datei(self):
        self._upload()
        self.news.refresh_from_db()
        pfad = self.news.bild.path
        r = self.client.delete(f'{BASE}/{self.news.id}/bild', **self.auth(self.staff))
        self.assertEqual(r.status_code, 204)
        self.news.refresh_from_db()
        self.assertFalse(self.news.bild)
        self.assertFalse(os.path.exists(pfad))

    def test_bild_loeschen_ohne_bild_idempotent_und_auth(self):
        url = f'{BASE}/{self.news.id}/bild'
        self.assertEqual(self.client.delete(url, **self.auth(self.staff)).status_code, 204)
        self.assertEqual(self.client.delete(url).status_code, 401)
        self.assertEqual(self.client.delete(url, **self.auth(self.user)).status_code, 403)
        self.assertEqual(
            self.client.delete(f'{BASE}/99999/bild', **self.auth(self.staff)).status_code, 404)

    def test_beitrag_loeschen_entfernt_bild(self):
        self._upload()
        self.news.refresh_from_db()
        pfad = self.news.bild.path
        self.client.delete(f'{BASE}/{self.news.id}', **self.auth(self.staff))
        self.assertFalse(os.path.exists(pfad))


class NewsWidgetTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()

    def _save(self, widget):
        return self.patch_json(CONFIG_URL, {'widgets': [widget]}, self.staff)

    def test_anzahl_wird_gespeichert(self):
        r = self._save({'id': 'n1', 'type': 'news', 'anzahl': 5})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(HomepageConfig.get_singleton().widgets[0]['anzahl'], 5)

    def test_default_anzahl_3(self):
        r = self._save({'id': 'n1', 'type': 'news'})
        self.assertEqual(r.json()['widgets'][0]['anzahl'], 3)

    def test_grenzen_1_und_20_ok(self):
        self.assertEqual(self._save({'id': 'n1', 'type': 'news', 'anzahl': 1}).status_code, 200)
        self.assertEqual(self._save({'id': 'n1', 'type': 'news', 'anzahl': 20}).status_code, 200)

    def test_ungueltige_anzahl_422(self):
        for wert in (0, 21, -1, 'drei', 2.5, None, True):
            r = self._save({'id': 'n1', 'type': 'news', 'anzahl': wert})
            self.assertEqual(r.status_code, 422, wert)

    def test_andere_widgets_unberuehrt(self):
        r = self._save({'id': 't1', 'type': 'text_block', 'content': '<p>x</p>', 'anzahl': 99})
        self.assertEqual(r.status_code, 200)
