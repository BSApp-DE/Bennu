"""Tests für den About-Zeitstrahl (Issue #220)."""
import datetime

from homepage.models import AboutEintrag
from tests_base import BaseAPITestCase

BASE = '/api/homepage/about'


def _mk(datum, titel='T', text='<p>x</p>'):
    return AboutEintrag.objects.create(datum=datum, titel=titel, text=text)


class AboutPublicTests(BaseAPITestCase):
    def test_public_ohne_login_neueste_zuerst(self):
        _mk(datetime.date(2020, 5, 1), 'alt')
        _mk(datetime.date(2024, 5, 1), 'neu')
        res = self.client.get(BASE)
        self.assertEqual(res.status_code, 200)
        self.assertEqual([e['title'] for e in res.json()], ['neu', 'alt'])
        self.assertEqual(set(res.json()[0]), {'id', 'date', 'title', 'text', 'display'})

    def test_leer(self):
        self.assertEqual(self.client.get(BASE).json(), [])

    def test_display_regeln(self):
        _mk(datetime.date(2019, 3, 4), 'einzig-jahr')
        _mk(datetime.date(2021, 1, 10), 'monat-a')
        _mk(datetime.date(2021, 6, 10), 'monat-b')
        _mk(datetime.date(2022, 4, 1), 'tag-a')
        _mk(datetime.date(2022, 4, 20), 'tag-b')
        _mk(datetime.date(2022, 9, 5), 'monat-c')
        d = {e['title']: e['display'] for e in self.client.get(BASE).json()}
        self.assertEqual(d, {
            'einzig-jahr': 'year', 'monat-a': 'month', 'monat-b': 'month',
            'tag-a': 'day', 'tag-b': 'day', 'monat-c': 'month',
        })

    def test_gleicher_monat_anderes_jahr_zaehlt_nicht(self):
        _mk(datetime.date(2020, 3, 1), 'a')
        _mk(datetime.date(2021, 3, 1), 'b')
        d = {e['title']: e['display'] for e in self.client.get(BASE).json()}
        self.assertEqual(d, {'a': 'year', 'b': 'year'})


class AboutAdminTests(BaseAPITestCase):
    def setUp(self):
        self.admin = self.make_staff('admin_about')
        self.user = self.make_user('normal_about', 'pw12345678!')

    def test_unauthenticated_401(self):
        for method, url in [
            ('get', f'{BASE}/verwaltung'), ('post', BASE), ('delete', f'{BASE}/1'),
        ]:
            self.assertEqual(getattr(self.client, method)(url).status_code, 401, url)

    def test_forbidden_403(self):
        e = _mk(datetime.date(2020, 1, 1))
        h = self.auth(self.user)
        self.assertEqual(self.client.get(f'{BASE}/verwaltung', **h).status_code, 403)
        self.assertEqual(self.client.get(f'{BASE}/verwaltung/{e.id}', **h).status_code, 403)
        self.assertEqual(self.post_json(BASE, {'date': '2020-01-01', 'title': 'x', 'text': '<p>a</p>'}, user=self.user).status_code, 403)
        self.assertEqual(self.patch_json(f'{BASE}/{e.id}', {'title': 'y'}, user=self.user).status_code, 403)
        self.assertEqual(self.delete(f'{BASE}/{e.id}', user=self.user).status_code, 403)
        self.assertEqual(AboutEintrag.objects.get(pk=e.id).titel, 'T')

    def test_create_sanitizt(self):
        res = self.post_json(BASE, {
            'date': '2020-02-03', 'title': '  Start  ',
            'text': '<p>ok</p><script>alert(1)</script>',
        }, user=self.admin)
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body['title'], 'Start')
        self.assertNotIn('script', body['text'])
        self.assertEqual(body['display'], 'year')
        self.assertEqual(AboutEintrag.objects.get().erstellt_von, self.admin)

    def test_links_bleiben_erhalten_gefaehrliche_nicht(self):
        text = (
            '<p><a href="https://example.org/x" onclick="x()">ok</a> '
            '<a href="javascript:alert(1)">bad</a> <a href="mailto:a@b.de">mail</a></p>'
        )
        res = self.post_json(BASE, {'date': '2020-02-03', 'title': 'L', 'text': text}, user=self.admin)
        self.assertEqual(res.status_code, 201)
        out = res.json()['text']
        self.assertIn('href="https://example.org/x"', out)
        self.assertIn('rel="noopener noreferrer"', out)
        self.assertIn('href="mailto:a@b.de"', out)
        self.assertNotIn('javascript', out)
        self.assertNotIn('onclick', out)
        # Auch beim Bearbeiten
        eid = res.json()['id']
        res = self.patch_json(f'{BASE}/{eid}', {'text': '<p><a href="javascript:x">y</a></p>'}, user=self.admin)
        self.assertNotIn('javascript', res.json()['text'])

    def test_create_validierung(self):
        for data in [
            {'date': '2020-02-03', 'title': '', 'text': '<p>a</p>'},
            {'date': '2020-02-03', 'title': 'x', 'text': '<script></script>'},
            {'date': 'kein-datum', 'title': 'x', 'text': '<p>a</p>'},
        ]:
            self.assertEqual(self.post_json(BASE, data, user=self.admin).status_code, 422, data)

    def test_verwaltung_liste_und_detail(self):
        e = _mk(datetime.date(2020, 1, 1))
        h = self.auth(self.admin)
        self.assertEqual(len(self.client.get(f'{BASE}/verwaltung', **h).json()), 1)
        res = self.client.get(f'{BASE}/verwaltung/{e.id}', **h)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['id'], e.id)
        self.assertEqual(self.client.get(f'{BASE}/verwaltung/9999', **h).status_code, 404)

    def test_patch(self):
        e = _mk(datetime.date(2020, 1, 1))
        res = self.patch_json(f'{BASE}/{e.id}', {'title': 'Neu', 'date': '2021-05-05', 'text': '<p>n</p>'}, user=self.admin)
        self.assertEqual(res.status_code, 200)
        e.refresh_from_db()
        self.assertEqual((e.titel, e.datum, e.text), ('Neu', datetime.date(2021, 5, 5), '<p>n</p>'))

    def test_patch_404(self):
        self.assertEqual(self.patch_json(f'{BASE}/9999', {'title': 'x'}, user=self.admin).status_code, 404)

    def test_delete(self):
        e = _mk(datetime.date(2020, 1, 1))
        self.assertEqual(self.delete(f'{BASE}/{e.id}', user=self.admin).status_code, 204)
        self.assertFalse(AboutEintrag.objects.exists())
        self.assertEqual(self.delete(f'{BASE}/{e.id}', user=self.admin).status_code, 404)
