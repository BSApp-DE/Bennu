"""Security-Review #164 (N7): quelle_url-Validierung, 404 für unveröffentlichte fremde Berichte,
Bilddateien beim Kaskaden-Löschen."""
from django.core.files.storage import default_storage

from homepage.models import LigaBericht
from homepage.tests.test_liga_berichte import BASE, LigaBerichtBase


class QuelleUrlTests(LigaBerichtBase):

    def test_gueltige_links_bleiben_erlaubt(self):
        for url in ('https://example.org', 'http://example.org/pfad?x=1#a', 'https://example.org:8443/a',
                    'https://sub.example.org/a%20b'):
            with self.subTest(url):
                r = self.post_json(BASE, self.body(source_url=url), self.admin)
                self.assertEqual(r.status_code, 201, url)
                self.assertEqual(r.json()['source_url'], url)

    def test_leer_und_steuerzeichen_im_link_sind_422(self):
        for url in ('https://exa mple.org', 'https://example.org/a b', 'https://example.org/\tx',
                    'https://example.org/\nx', 'https://example.org/\x00x', 'https://example.org/\x7f'):
            with self.subTest(repr(url)):
                self.assertEqual(self.post_json(BASE, self.body(source_url=url), self.admin).status_code, 422)

    def test_zugangsdaten_im_link_sind_422(self):
        for url in ('https://vertraut.de@boese.de/x', 'https://user:pass@example.org', 'http://@example.org',
                    'https://a@b@c.de'):
            with self.subTest(url):
                self.assertEqual(self.post_json(BASE, self.body(source_url=url), self.admin).status_code, 422)

    def test_weiterhin_nur_http_und_https(self):
        for url in ('javascript:alert(1)', 'ftp://x.de', 'data:text/html,x', 'kein-link', '//example.org'):
            with self.subTest(url):
                self.assertEqual(self.post_json(BASE, self.body(source_url=url), self.admin).status_code, 422)

    def test_patch_prueft_genauso(self):
        b = self.make(quelle_url='https://example.org')
        for url in ('https://a@b.de', 'https://exa mple.org'):
            self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'source_url': url}, self.admin).status_code, 422)
        b.refresh_from_db()
        self.assertEqual(b.quelle_url, 'https://example.org')


class ExistenzVerratTests(LigaBerichtBase):
    """Unveröffentlichte Berichte fremder Ligen existieren für Unberechtigte nicht (404)."""

    def test_unveroeffentlichter_fremder_bericht_ist_404_bei_allen_schreibzugriffen(self):
        b = self.make(liga=self.liga_b, tage=5, titel='Geheim')
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'title': 'Hack'}, self.leiter_a).status_code, 404)
        self.assertEqual(self.delete(f'{BASE}/{b.id}', self.leiter_a).status_code, 404)
        self.assertEqual(self.upload(b.id, self.leiter_a).status_code, 404)
        self.assertEqual(self.delete(f'{BASE}/{b.id}/bild', self.leiter_a).status_code, 404)
        b.refresh_from_db()
        self.assertEqual(b.titel, 'Geheim')

    def test_antwort_gleicht_der_fuer_nicht_existierende_ids(self):
        b = self.make(liga=self.liga_b, tage=5)
        echt = self.patch_json(f'{BASE}/{b.id}', {'title': 'x'}, self.leiter_a)
        fehlt = self.patch_json(f'{BASE}/99999', {'title': 'x'}, self.leiter_a)
        self.assertEqual(echt.status_code, fehlt.status_code)

    def test_veroeffentlichter_fremder_bericht_bleibt_403(self):
        b = self.make(liga=self.liga_b)  # öffentlich sichtbar, Existenz ohnehin bekannt
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'title': 'x'}, self.leiter_a).status_code, 403)
        self.assertEqual(self.delete(f'{BASE}/{b.id}', self.leiter_a).status_code, 403)

    def test_zustaendige_sehen_und_aendern_ihre_geplanten_berichte(self):
        b = self.make(liga=self.liga_a, tage=5)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'title': 'Neu'}, self.leiter_a).status_code, 200)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'title': 'Admin'}, self.admin).status_code, 200)

    def test_rollenentzug_verraet_geplante_berichte_nicht(self):
        entzogen = self.make_user('entzogen_haertung')  # Zuordnung, aber keine Permission
        self.liga_a.co_verantwortliche.add(entzogen)
        b = self.make(liga=self.liga_a, tage=5)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'title': 'x'}, entzogen).status_code, 404)

    def test_unauthentifiziert_bleibt_401(self):
        b = self.make(liga=self.liga_b, tage=5)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'title': 'x'}).status_code, 401)


class BildDateiLoeschenTests(LigaBerichtBase):

    def _bericht_mit_bild(self, liga):
        b = self.make(liga=liga)
        self.assertEqual(self.upload(b.id, self.admin).status_code, 200)
        b.refresh_from_db()
        self.assertTrue(default_storage.exists(b.bild.name))
        return b

    def test_loeschen_der_liga_entfernt_die_bilddateien_ihrer_berichte(self):
        liga = self.make_liga('Zu loeschen')
        b = self._bericht_mit_bild(liga)
        name = b.bild.name
        with self.captureOnCommitCallbacks(execute=True):
            liga.delete()
        self.assertFalse(LigaBericht.objects.filter(pk=b.pk).exists())
        self.assertFalse(default_storage.exists(name))

    def test_loeschen_des_berichts_entfernt_die_datei_wie_bisher(self):
        b = self._bericht_mit_bild(self.liga_a)
        name = b.bild.name
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.delete(f'{BASE}/{b.id}', self.admin).status_code, 204)
        self.assertFalse(default_storage.exists(name))

    def test_bericht_ohne_bild_loest_keinen_fehler_aus(self):
        b = self.make()
        with self.captureOnCommitCallbacks(execute=True):
            b.delete()

    def test_datei_bleibt_bei_rollback_erhalten(self):
        # Die Datei wird erst nach dem Commit gelöscht — ohne Commit (Rollback) bleibt sie bestehen.
        b = self._bericht_mit_bild(self.liga_a)
        name = b.bild.name
        b.delete()  # on_commit-Callback wird im TestCase nicht ausgeführt
        self.assertTrue(default_storage.exists(name))
        default_storage.delete(name)
