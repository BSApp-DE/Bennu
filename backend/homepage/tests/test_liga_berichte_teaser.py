"""Tests für den optionalen Teaser-Text der Liga-Berichte (Issue #156)."""
import datetime

from homepage.models import LigaBericht
from homepage.tests.test_liga_berichte import BASE, LigaBerichtBase, _heute

LANGER_TEXT = '<p>' + ('Wort ' * 100) + '</p>'


class TeaserCreateTests(LigaBerichtBase):

    def test_create_mit_teaser_wird_gespeichert_und_im_admin_geliefert(self):
        r = self.post_json(BASE, self.body(teaser='  Kurzer   Anreiz\nzum Lesen  '), self.leiter_a)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()['teaser'], 'Kurzer Anreiz zum Lesen')
        self.assertEqual(LigaBericht.objects.get(pk=r.json()['id']).teaser, 'Kurzer Anreiz zum Lesen')

    def test_create_ohne_teaser_ist_leer(self):
        r = self.post_json(BASE, self.body(), self.admin)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['teaser'], '')

    def test_teaser_maximal_250_zeichen(self):
        self.assertEqual(self.post_json(BASE, self.body(teaser='x' * 250), self.admin).status_code, 201)
        r = self.post_json(BASE, self.body(teaser='x' * 251), self.admin)
        self.assertEqual(r.status_code, 422)
        self.assertEqual(LigaBericht.objects.count(), 1)

    def test_html_im_teaser_wird_zu_klartext(self):
        r = self.post_json(
            BASE,
            self.body(teaser='<b>Fett</b> &amp; <script>alert(1)</script><img src=x onerror=y>ok'),
            self.admin,
        )
        self.assertEqual(r.status_code, 201)
        teaser = r.json()['teaser']
        self.assertEqual(teaser, 'Fett & ok')
        self.assertNotIn('<', teaser)

    def test_nur_leerraum_gilt_als_nicht_gesetzt(self):
        r = self.post_json(BASE, self.body(teaser='   \n  '), self.admin)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['teaser'], '')

    def test_unauthentifiziert_und_fremde_liga_unveraendert(self):
        self.assertEqual(self.post_json(BASE, self.body(teaser='x')).status_code, 401)
        r = self.post_json(BASE, self.body(liga_id=self.liga_b.id, teaser='x'), self.leiter_a)
        self.assertEqual(r.status_code, 403)
        for user in (self.sport, self.ausrichter):
            self.assertEqual(self.post_json(BASE, self.body(teaser='x'), user).status_code, 403)


class TeaserUpdateTests(LigaBerichtBase):

    def test_patch_setzt_aendert_und_leert_den_teaser(self):
        b = self.make(teaser='alt', erstellt_von=self.leiter_a, zuletzt_bearbeitet_von=self.leiter_a)
        r = self.patch_json(f'{BASE}/{b.id}', {'teaser': 'Neu'}, self.co_a)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['teaser'], 'Neu')
        b.refresh_from_db()
        self.assertEqual(b.teaser, 'Neu')
        self.assertEqual(b.zuletzt_bearbeitet_von, self.co_a)
        r = self.patch_json(f'{BASE}/{b.id}', {'teaser': ''}, self.admin)
        self.assertEqual(r.status_code, 200)
        b.refresh_from_db()
        self.assertEqual(b.teaser, '')

    def test_patch_ohne_teaser_laesst_ihn_unveraendert(self):
        b = self.make(teaser='bleibt')
        self.patch_json(f'{BASE}/{b.id}', {'titel': 'Anderer Titel'}, self.admin)
        b.refresh_from_db()
        self.assertEqual(b.teaser, 'bleibt')

    def test_patch_422_bei_zu_langem_teaser_und_html_klartext(self):
        b = self.make(teaser='ok')
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'teaser': 'x' * 251}, self.admin).status_code, 422)
        r = self.patch_json(f'{BASE}/{b.id}', {'teaser': '<i>Kursiv</i>'}, self.admin)
        self.assertEqual(r.json()['teaser'], 'Kursiv')
        b.refresh_from_db()
        self.assertEqual(b.teaser, 'Kursiv')

    def test_patch_fremde_liga_403_und_teaser_unveraendert(self):
        b = self.make(liga=self.liga_b, teaser='fremd')
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'teaser': 'Hack'}, self.leiter_a).status_code, 403)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'teaser': 'Hack'}).status_code, 401)
        b.refresh_from_db()
        self.assertEqual(b.teaser, 'fremd')


class TeaserOeffentlichTests(LigaBerichtBase):

    def test_auszug_ist_der_teaser_wenn_gesetzt(self):
        b = self.make(text=LANGER_TEXT, teaser='Das ist der Teaser')
        self.assertEqual(self.client.get(BASE).json()[0]['auszug'], 'Das ist der Teaser')
        self.assertEqual(self.client.get(f'{BASE}/alle').json()[0]['auszug'], 'Das ist der Teaser')
        self.assertEqual(self.client.get(f'{BASE}/{b.id}').json()['auszug'], 'Das ist der Teaser')

    def test_ohne_teaser_greift_der_automatische_auszug(self):
        b = self.make(text=LANGER_TEXT)
        auszug = self.client.get(BASE).json()[0]['auszug']
        self.assertTrue(auszug.startswith('Wort Wort'))
        self.assertTrue(auszug.endswith('…'))
        self.assertEqual(self.client.get(f'{BASE}/{b.id}').json()['auszug'], auszug)

    def test_oeffentliche_antworten_haben_kein_eigenes_teaser_feld(self):
        b = self.make(teaser='Teaser')
        self.assertNotIn('teaser', self.client.get(BASE).json()[0])
        self.assertNotIn('teaser', self.client.get(f'{BASE}/{b.id}').json())

    def test_zukunftsbericht_mit_teaser_bleibt_verborgen(self):
        b = self.make(teaser='Geheim', tage=3)
        self.assertEqual(self.client.get(BASE).json(), [])
        self.assertEqual(self.client.get(f'{BASE}/{b.id}').status_code, 404)

    def test_verwaltung_liefert_teaser_getrennt_vom_auszug(self):
        b = self.make(text=LANGER_TEXT, teaser='Nur Teaser')
        item = self.get(f'{BASE}/verwaltung', self.admin).json()[0]
        self.assertEqual(item['id'], b.id)
        self.assertEqual(item['teaser'], 'Nur Teaser')
        self.assertEqual(item['auszug'], 'Nur Teaser')
        b.teaser = ''
        b.save()
        item = self.get(f'{BASE}/verwaltung', self.admin).json()[0]
        self.assertEqual(item['teaser'], '')
        self.assertTrue(item['auszug'].startswith('Wort'))
        self.assertEqual(item['veroeffentlicht_am'], _heute().isoformat())
        self.assertIsInstance(datetime.date.fromisoformat(item['veroeffentlicht_am']), datetime.date)
