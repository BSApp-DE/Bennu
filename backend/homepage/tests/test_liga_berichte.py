"""Tests für Liga-Berichte (Issue #150)."""
import datetime
import json
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart
from django.utils import timezone

from homepage.models import HomepageConfig, LigaBericht
from homepage.tests.test_titelbild import _minimal_png
from tests_base import BaseAPITestCase

BASE = '/api/homepage/liga-berichte'
CONFIG_URL = '/api/homepage/config'
ROLLE = 'HTTP_X_ACTIVE_ROLE'

_MEDIA = tempfile.mkdtemp(prefix='liga_berichte_test_media_')


def tearDownModule():
    shutil.rmtree(_MEDIA, ignore_errors=True)


def _heute():
    return timezone.localdate()


@override_settings(MEDIA_ROOT=_MEDIA)
class LigaBerichtBase(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.liga_a = self.make_liga('Liga A')
        self.liga_b = self.make_liga('Liga B')
        self.admin = self.make_staff('adm_lb')
        self.leiter_a = self.grant(self.make_user('leiter_a_lb'), 'change_liga')
        self.liga_a.verantwortlicher = self.leiter_a
        self.liga_a.save()
        self.co_a = self.grant(self.make_user('co_a_lb'), 'change_liga')
        self.liga_a.co_verantwortliche.add(self.co_a)
        self.leiter_b = self.grant(self.make_user('leiter_b_lb'), 'change_liga')
        self.liga_b.verantwortlicher = self.leiter_b
        self.liga_b.save()
        self.sport = self.grant(self.make_user('sport_lb'), 'manage_own_verein')
        self.ausrichter = self.grant(self.make_user('aus_lb'), 'run_wettkampftag')

    def make(self, liga=None, titel='Titel', text='<p>Hallo Welt</p>', tage=0, **kw):
        kw.setdefault('autor', 'Test Autor')  # Issue #163: Autor ist Pflicht (kein Login-Name-Fallback)
        return LigaBericht.objects.create(
            liga=liga or self.liga_a, titel=titel, text=text,
            veroeffentlicht_am=_heute() + datetime.timedelta(days=tage), **kw,
        )

    def body(self, **kw):
        data = {'liga_id': self.liga_a.id, 'titel': 'Neuer Bericht', 'text': '<p>Inhalt</p>',
                'autor': 'Test Autor'}  # Issue #163: Autor ist Pflicht
        data.update(kw)
        return data

    def upload(self, bericht_id, user, content=None, content_type='image/png'):
        upload = SimpleUploadedFile('bild.png', content or _minimal_png(), content_type=content_type)
        data = encode_multipart(BOUNDARY, {'bild': upload})
        return self.client.patch(
            f'{BASE}/{bericht_id}/bild', data=data, content_type=MULTIPART_CONTENT, **self.auth(user),
        )


class PublicTests(LigaBerichtBase):

    def test_neueste_nur_veroeffentlicht_sortiert_und_limit(self):
        alt = self.make(titel='alt', tage=-5)
        neu = self.make(liga=self.liga_b, titel='neu', tage=-1)
        self.make(titel='zukunft', tage=1)
        r = self.client.get(BASE)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([b['id'] for b in r.json()], [neu.id, alt.id])
        self.assertEqual(len(self.client.get(BASE + '?limit=1').json()), 1)
        self.assertEqual(self.client.get(BASE + '?limit=0').status_code, 422)
        self.assertEqual(self.client.get(BASE + '?limit=21').status_code, 422)

    def test_listenform_und_keine_editor_felder(self):
        self.make(quelle='Aachener Zeitung', erstellt_von=self.leiter_a,
                  zuletzt_bearbeitet_von=self.leiter_a)
        item = self.client.get(BASE).json()[0]
        self.assertEqual(
            set(item),
            {'id', 'titel', 'auszug', 'veroeffentlicht_am', 'bild_url', 'quelle', 'liga_id', 'liga_name'},
        )
        self.assertEqual(item['liga_name'], 'Liga A')
        self.assertEqual(item['quelle'], 'Aachener Zeitung')

    def test_liga_filter(self):
        a = self.make(liga=self.liga_a)
        self.make(liga=self.liga_b)
        self.assertEqual([b['id'] for b in self.client.get(f'{BASE}?liga_id={self.liga_a.id}').json()], [a.id])
        self.assertEqual([b['id'] for b in self.client.get(f'{BASE}/alle?liga_id={self.liga_a.id}').json()], [a.id])
        self.assertEqual(self.client.get(f'{BASE}/alle?liga_id=99999').json(), [])

    def test_alle_ohne_zukunft(self):
        for i in range(5):
            self.make(titel=f'n{i}', tage=-i)
        self.make(titel='zukunft', tage=3)
        r = self.client.get(f'{BASE}/alle')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 5)

    def test_detail_mit_text_und_quelle_url_ohne_editor_felder(self):
        b = self.make(quelle_url='https://example.org/x', erstellt_von=self.leiter_a)
        r = self.client.get(f'{BASE}/{b.id}')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['text'], '<p>Hallo Welt</p>')
        self.assertEqual(data['quelle_url'], 'https://example.org/x')
        for key in ('erstellt_von', 'erstellt_von_name', 'zuletzt_bearbeitet_von',
                    'zuletzt_bearbeitet_von_name', 'zuletzt_bearbeitet_am', 'erstellt_am'):
            self.assertNotIn(key, data)

    def test_detail_zukunft_und_unbekannt_404(self):
        b = self.make(tage=2)
        self.assertEqual(self.client.get(f'{BASE}/{b.id}').status_code, 404)
        self.assertEqual(self.client.get(f'{BASE}/99999').status_code, 404)


class VerwaltungListTests(LigaBerichtBase):

    def test_unauthentifiziert_401(self):
        self.assertEqual(self.client.get(f'{BASE}/verwaltung').status_code, 401)

    def test_admin_sieht_alles_inkl_zukunft_und_bearbeiter(self):
        a = self.make(tage=2, erstellt_von=self.leiter_a, zuletzt_bearbeitet_von=self.co_a)
        self.make(liga=self.liga_b)
        r = self.get(f'{BASE}/verwaltung', self.admin)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 2)
        item = next(x for x in r.json() if x['id'] == a.id)
        self.assertEqual(item['erstellt_von_name'], 'leiter_a_lb')
        self.assertEqual(item['zuletzt_bearbeitet_von_name'], 'co_a_lb')
        self.assertIn('zuletzt_bearbeitet_am', item)

    def test_ligaleiter_nur_eigene_ligen_und_co(self):
        a = self.make(liga=self.liga_a)
        self.make(liga=self.liga_b)
        for user in (self.leiter_a, self.co_a):
            r = self.get(f'{BASE}/verwaltung', user)
            self.assertEqual([b['id'] for b in r.json()], [a.id])

    def test_geloeschter_bearbeiter_name_null(self):
        b = self.make(erstellt_von=self.co_a, zuletzt_bearbeitet_von=self.co_a)
        self.liga_a.co_verantwortliche.remove(self.co_a)
        self.co_a.delete()
        item = self.get(f'{BASE}/verwaltung', self.admin).json()[0]
        self.assertEqual(item['id'], b.id)
        self.assertIsNone(item['erstellt_von_name'])
        self.assertIsNone(item['zuletzt_bearbeitet_von_name'])

    def test_andere_rollen_403(self):
        for user in (self.sport, self.ausrichter, self.make_user('plain_lb')):
            self.assertEqual(self.get(f'{BASE}/verwaltung', user).status_code, 403)

    def test_admin_in_ligaleiter_rolle_ohne_zustaendigkeit_leer(self):
        self.make()
        r = self.client.get(f'{BASE}/verwaltung', **self.auth(self.admin), **{ROLLE: 'LIGALEITER'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])


class CreateTests(LigaBerichtBase):

    def test_unauthentifiziert_401(self):
        self.assertEqual(self.post_json(BASE, self.body()).status_code, 401)

    def test_ligaleiter_legt_an_und_setzt_beide_user(self):
        r = self.post_json(BASE, self.body(quelle=' AZ ', quelle_url='https://example.org'), self.leiter_a)
        self.assertEqual(r.status_code, 201, r.content)
        data = r.json()
        self.assertEqual(data['quelle'], 'AZ')
        self.assertEqual(data['veroeffentlicht_am'], _heute().isoformat())
        b = LigaBericht.objects.get(pk=data['id'])
        self.assertEqual(b.erstellt_von, self.leiter_a)
        self.assertEqual(b.zuletzt_bearbeitet_von, self.leiter_a)

    def test_co_und_admin_duerfen(self):
        self.assertEqual(self.post_json(BASE, self.body(), self.co_a).status_code, 201)
        self.assertEqual(self.post_json(BASE, self.body(liga_id=self.liga_b.id), self.admin).status_code, 201)

    def test_fremde_liga_403(self):
        r = self.post_json(BASE, self.body(liga_id=self.liga_b.id), self.leiter_a)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(LigaBericht.objects.count(), 0)

    def test_andere_rollen_403(self):
        for user in (self.sport, self.ausrichter):
            self.assertEqual(self.post_json(BASE, self.body(), user).status_code, 403)

    def test_unbekannte_liga_404(self):
        self.assertEqual(self.post_json(BASE, self.body(liga_id=99999), self.admin).status_code, 404)

    def test_validierung_422(self):
        for bad in (
            {'titel': ''}, {'titel': 'x' * 151}, {'text': '<script>x</script>'}, {'text': '   '},
            {'quelle': 'x' * 151}, {'quelle_url': 'javascript:alert(1)'}, {'quelle_url': 'ftp://x.de'},
            {'quelle_url': 'kein-link'},
        ):
            r = self.post_json(BASE, self.body(**bad), self.admin)
            self.assertEqual(r.status_code, 422, bad)
        self.assertEqual(LigaBericht.objects.count(), 0)

    def test_html_wird_bereinigt(self):
        r = self.post_json(BASE, self.body(text='<p>ok</p><script>alert(1)</script><img src=x onerror=y>'), self.admin)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['text'], '<p>ok</p>')

    def test_zukunftsdatum_nur_in_verwaltung(self):
        morgen = (_heute() + datetime.timedelta(days=1)).isoformat()
        b = self.post_json(BASE, self.body(veroeffentlicht_am=morgen), self.admin).json()
        self.assertEqual(self.client.get(f'{BASE}/{b["id"]}').status_code, 404)


class UpdateDeleteTests(LigaBerichtBase):

    def test_unauthentifiziert_401(self):
        b = self.make()
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'titel': 'x'}).status_code, 401)
        self.assertEqual(self.delete(f'{BASE}/{b.id}').status_code, 401)

    def test_patch_partiell_und_last_editor(self):
        b = self.make(erstellt_von=self.leiter_a, zuletzt_bearbeitet_von=self.leiter_a, quelle='alt')
        r = self.patch_json(f'{BASE}/{b.id}', {'titel': 'Neu'}, self.co_a)
        self.assertEqual(r.status_code, 200, r.content)
        b.refresh_from_db()
        self.assertEqual(b.titel, 'Neu')
        self.assertEqual(b.quelle, 'alt')
        self.assertEqual(b.erstellt_von, self.leiter_a)
        self.assertEqual(b.zuletzt_bearbeitet_von, self.co_a)
        self.assertEqual(r.json()['zuletzt_bearbeitet_von_name'], 'co_a_lb')

    def test_patch_quelle_leeren(self):
        b = self.make(quelle='AZ', quelle_url='https://example.org')
        r = self.patch_json(f'{BASE}/{b.id}', {'quelle': '', 'quelle_url': ''}, self.admin)
        self.assertEqual(r.status_code, 200)
        b.refresh_from_db()
        self.assertEqual((b.quelle, b.quelle_url), ('', ''))

    def test_patch_fremde_liga_403_und_unveraendert(self):
        b = self.make(liga=self.liga_b)
        r = self.patch_json(f'{BASE}/{b.id}', {'titel': 'Hack'}, self.leiter_a)
        self.assertEqual(r.status_code, 403)
        b.refresh_from_db()
        self.assertEqual(b.titel, 'Titel')

    def test_patch_liga_wechsel_braucht_zustaendigkeit_fuer_ziel(self):
        b = self.make(liga=self.liga_a)
        r = self.patch_json(f'{BASE}/{b.id}', {'liga_id': self.liga_b.id}, self.leiter_a)
        self.assertEqual(r.status_code, 403)
        b.refresh_from_db()
        self.assertEqual(b.liga_id, self.liga_a.id)
        r = self.patch_json(f'{BASE}/{b.id}', {'liga_id': self.liga_b.id}, self.admin)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['liga_id'], self.liga_b.id)

    def test_patch_404_422_und_rollen(self):
        b = self.make()
        self.assertEqual(self.patch_json(f'{BASE}/99999', {'titel': 'x'}, self.admin).status_code, 404)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'liga_id': 99999}, self.admin).status_code, 404)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'text': '<script></script>'}, self.admin).status_code, 422)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'quelle_url': 'javascript:x'}, self.admin).status_code, 422)
        for user in (self.sport, self.ausrichter):
            self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'titel': 'x'}, user).status_code, 403)

    def test_delete_scoping_und_204(self):
        b = self.make(liga=self.liga_b)
        self.assertEqual(self.delete(f'{BASE}/{b.id}', self.leiter_a).status_code, 403)
        self.assertEqual(self.delete(f'{BASE}/99999', self.admin).status_code, 404)
        self.assertEqual(self.delete(f'{BASE}/{b.id}', self.leiter_b).status_code, 204)
        self.assertFalse(LigaBericht.objects.filter(pk=b.id).exists())

    def test_delete_entfernt_bilddatei(self):
        b = self.make()
        self.assertEqual(self.upload(b.id, self.leiter_a).status_code, 200)
        b.refresh_from_db()
        storage, name = b.bild.storage, b.bild.name
        self.assertTrue(storage.exists(name))
        self.assertEqual(self.delete(f'{BASE}/{b.id}', self.leiter_a).status_code, 204)
        self.assertFalse(storage.exists(name))

    def test_delete_scoping_in_rolle_sportleiter_auch_fuer_ligaleiter(self):
        """Mit aktiver Rolle SPORTLEITER zählt die Liga-Zuständigkeit nicht (Issue #111)."""
        user = self.grant(self.make_user('ll_sp_lb'), 'change_liga', 'manage_own_verein')
        self.liga_a.co_verantwortliche.add(user)
        b = self.make()
        r = self.client.delete(f'{BASE}/{b.id}', **self.auth(user), **{ROLLE: 'SPORTLEITER'})
        self.assertEqual(r.status_code, 403)


class BildTests(LigaBerichtBase):

    def test_upload_setzt_last_editor_und_url(self):
        b = self.make(erstellt_von=self.leiter_a, zuletzt_bearbeitet_von=self.leiter_a)
        r = self.upload(b.id, self.co_a)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn('liga_berichte/', r.json()['bild_url'])
        b.refresh_from_db()
        self.assertEqual(b.zuletzt_bearbeitet_von, self.co_a)
        self.assertEqual(self.client.get(f'{BASE}/{b.id}').json()['bild_url'], r.json()['bild_url'])

    def test_upload_ersetzt_alte_datei(self):
        b = self.make()
        self.upload(b.id, self.admin)
        b.refresh_from_db()
        storage = b.bild.storage
        anzahl = len(storage.listdir('liga_berichte')[1])
        self.upload(b.id, self.admin)
        b.refresh_from_db()
        # Alte Datei wurde ersetzt, nicht angehäuft
        self.assertEqual(len(storage.listdir('liga_berichte')[1]), anzahl)
        self.assertTrue(storage.exists(b.bild.name))

    def test_upload_fehler(self):
        b = self.make()
        self.assertEqual(self.upload(b.id, self.admin, content_type='text/plain').status_code, 400)
        self.assertEqual(self.upload(b.id, self.admin, content=b'kein bild').status_code, 400)
        big = _minimal_png() + b'0' * (2 * 1024 * 1024 + 1)
        self.assertEqual(self.upload(b.id, self.admin, content=big).status_code, 400)
        self.assertEqual(self.upload(99999, self.admin).status_code, 404)

    def test_upload_fremde_liga_und_rollen_403(self):
        b = self.make(liga=self.liga_b)
        self.assertEqual(self.upload(b.id, self.leiter_a).status_code, 403)
        self.assertEqual(self.upload(b.id, self.sport).status_code, 403)

    def test_upload_unauthentifiziert_401(self):
        b = self.make()
        upload = SimpleUploadedFile('b.png', _minimal_png(), content_type='image/png')
        data = encode_multipart(BOUNDARY, {'bild': upload})
        r = self.client.patch(f'{BASE}/{b.id}/bild', data=data, content_type=MULTIPART_CONTENT)
        self.assertEqual(r.status_code, 401)

    def test_bild_loeschen_stempelt_bearbeiter(self):
        b = self.make()
        self.upload(b.id, self.leiter_a)
        r = self.delete(f'{BASE}/{b.id}/bild', self.co_a)
        self.assertEqual(r.status_code, 204)
        b.refresh_from_db()
        self.assertFalse(b.bild)
        self.assertEqual(b.zuletzt_bearbeitet_von, self.co_a)

    def test_bild_loeschen_ohne_bild_204_und_scoping(self):
        b = self.make()
        self.assertEqual(self.delete(f'{BASE}/{b.id}/bild', self.leiter_a).status_code, 204)
        self.assertEqual(self.delete(f'{BASE}/{b.id}/bild', self.leiter_b).status_code, 403)
        self.assertEqual(self.delete(f'{BASE}/99999/bild', self.admin).status_code, 404)
        self.assertEqual(self.delete(f'{BASE}/{b.id}/bild').status_code, 401)


class WidgetTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.admin = self.make_staff('adm_lbw')

    def _patch(self, widget):
        return self.patch_json(CONFIG_URL, {'widgets': [widget]}, self.admin)

    def test_anzahl_default_und_gueltig(self):
        r = self._patch({'id': 'w1', 'type': 'liga_berichte'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['widgets'][0]['anzahl'], 3)
        for n in (1, 20):
            r = self._patch({'id': 'w1', 'type': 'liga_berichte', 'anzahl': n})
            self.assertEqual(r.json()['widgets'][0]['anzahl'], n)
        self.assertEqual(HomepageConfig.get_singleton().widgets[0]['anzahl'], 20)

    def test_anzahl_ungueltig_422(self):
        for bad in (0, 21, -1, '5', 2.5, True, None):
            r = self._patch({'id': 'w1', 'type': 'liga_berichte', 'anzahl': bad})
            self.assertEqual(r.status_code, 422, bad)
            self.assertIn('Berichte', json.loads(r.content)['detail'])

    def test_news_widget_unveraendert(self):
        r = self._patch({'id': 'n1', 'type': 'news', 'anzahl': 0})
        self.assertEqual(r.status_code, 422)
        self.assertIn('News', json.loads(r.content)['detail'])
        self.assertEqual(self._patch({'id': 'n1', 'type': 'news'}).json()['widgets'][0]['anzahl'], 3)
