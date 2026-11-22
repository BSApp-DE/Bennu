"""Tests für den Autor mit redaktioneller Verantwortung (Issue #157)."""
from homepage.models import LigaBericht
from homepage.tests.test_liga_berichte import BASE, LigaBerichtBase


class AutorCreateTests(LigaBerichtBase):

    def test_create_mit_autor_getrimmt_und_im_admin_geliefert(self):
        r = self.post_json(BASE, self.body(author='  Erika   Muster  '), self.leiter_a)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()['author'], 'Erika Muster')
        self.assertEqual(LigaBericht.objects.get(pk=r.json()['id']).autor, 'Erika Muster')

    def test_autor_kann_eine_andere_person_sein_als_der_ersteller(self):
        r = self.post_json(BASE, self.body(author='Pressewart SV Beispiel'), self.leiter_a)
        b = LigaBericht.objects.get(pk=r.json()['id'])
        self.assertEqual(b.autor, 'Pressewart SV Beispiel')
        self.assertEqual(b.erstellt_von, self.leiter_a)

    def test_ohne_autor_ist_422_und_der_login_name_wird_nie_veroeffentlicht(self):
        # Issue #163: kein stiller Fallback auf den Benutzernamen/vollen Namen des Speichernden
        daten = self.body()
        del daten['author']
        r = self.post_json(BASE, daten, self.leiter_a)
        self.assertEqual(r.status_code, 422)
        self.assertIn('Autor', r.json()['detail'])
        self.assertEqual(LigaBericht.objects.count(), 0)

    def test_auch_mit_vollem_namen_des_users_gibt_es_keinen_fallback(self):
        self.leiter_a.first_name, self.leiter_a.last_name = 'Erika', 'Muster'
        self.leiter_a.save()
        daten = self.body()
        del daten['author']
        self.assertEqual(self.post_json(BASE, daten, self.leiter_a).status_code, 422)
        self.assertEqual(LigaBericht.objects.count(), 0)

    def test_expliziter_leerer_autor_ist_422(self):
        for leer in ('', '   ', '\n', '<b></b>', '<script>x</script>'):
            with self.subTest(repr(leer)):
                self.assertEqual(self.post_json(BASE, self.body(author=leer), self.admin).status_code, 422)
        self.assertEqual(LigaBericht.objects.count(), 0)

    def test_zu_langer_autor_422(self):
        self.assertEqual(self.post_json(BASE, self.body(author='x' * 100), self.admin).status_code, 201)
        self.assertEqual(self.post_json(BASE, self.body(author='x' * 101), self.admin).status_code, 422)

    def test_html_im_autor_wird_zu_klartext(self):
        r = self.post_json(BASE, self.body(author='<b>Max</b> &amp; <i>Co</i><script>alert(1)</script>'), self.admin)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['author'], 'Max & Co')

    def test_zugriff_unveraendert(self):
        self.assertEqual(self.post_json(BASE, self.body(author='A')).status_code, 401)
        self.assertEqual(
            self.post_json(BASE, self.body(league_id=self.liga_b.id, author='A'), self.leiter_a).status_code, 403,
        )
        for user in (self.sport, self.ausrichter):
            self.assertEqual(self.post_json(BASE, self.body(author='A'), user).status_code, 403)


class AutorUpdateTests(LigaBerichtBase):

    def test_patch_setzt_und_aendert_den_autor(self):
        b = self.make(autor='Alt')
        r = self.patch_json(f'{BASE}/{b.id}', {'author': 'Neu'}, self.co_a)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['author'], 'Neu')
        b.refresh_from_db()
        self.assertEqual((b.autor, b.zuletzt_bearbeitet_von), ('Neu', self.co_a))

    def test_patch_ohne_autor_laesst_ihn_unveraendert(self):
        b = self.make(autor='Bleibt')
        self.patch_json(f'{BASE}/{b.id}', {'title': 'Anderer Titel'}, self.leiter_a)
        b.refresh_from_db()
        self.assertEqual(b.autor, 'Bleibt')

    def test_altbericht_ohne_autor_braucht_beim_naechsten_speichern_einen_autor(self):
        b = self.make(autor='')  # wie vor Issue #157
        r = self.patch_json(f'{BASE}/{b.id}', {'title': 'Geändert'}, self.co_a)
        self.assertEqual(r.status_code, 422)
        self.assertIn('Autor', r.json()['detail'])
        b.refresh_from_db()
        self.assertEqual((b.titel, b.autor), ('Titel', ''))  # nichts wurde geändert

    def test_altbericht_kann_mit_explizitem_autor_gespeichert_werden(self):
        b = self.make(autor='')
        r = self.patch_json(f'{BASE}/{b.id}', {'author': 'Pressewart'}, self.leiter_a)
        self.assertEqual(r.json()['author'], 'Pressewart')

    def test_patch_mit_leerem_autor_ist_422_und_aendert_nichts(self):
        b = self.make(autor='Bleibt')
        for leer in ('', '   '):
            self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'author': leer}, self.admin).status_code, 422)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'author': 'x' * 101}, self.admin).status_code, 422)
        b.refresh_from_db()
        self.assertEqual(b.autor, 'Bleibt')

    def test_patch_html_im_autor_wird_klartext(self):
        b = self.make(autor='Alt')
        r = self.patch_json(f'{BASE}/{b.id}', {'author': '<i>Max</i>'}, self.admin)
        self.assertEqual(r.json()['author'], 'Max')

    def test_patch_fremde_liga_403_und_autor_unveraendert(self):
        b = self.make(liga=self.liga_b, autor='Fremd')
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'author': 'Hack'}, self.leiter_a).status_code, 403)
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'author': 'Hack'}).status_code, 401)
        b.refresh_from_db()
        self.assertEqual(b.autor, 'Fremd')

    def test_bild_endpoints_aendern_den_autor_nicht(self):
        b = self.make(autor='')  # Altbericht ohne Autor
        self.assertEqual(self.upload(b.id, self.leiter_a).status_code, 200)
        self.assertEqual(self.delete(f'{BASE}/{b.id}/bild', self.leiter_a).status_code, 204)
        b.refresh_from_db()
        self.assertEqual(b.autor, '')


class AutorOeffentlichTests(LigaBerichtBase):

    def test_autor_nur_im_oeffentlichen_detail(self):
        b = self.make(autor='Erika Muster')
        detail = self.client.get(f'{BASE}/{b.id}').json()
        self.assertEqual(detail['author'], 'Erika Muster')
        for url in (BASE, f'{BASE}/alle'):
            item = self.client.get(url).json()[0]
            self.assertNotIn('autor', item)
        # Ersteller/Bearbeiter bleiben weiterhin nicht öffentlich
        for key in ('erstellt_von', 'erstellt_von_name', 'zuletzt_bearbeitet_von_name'):
            self.assertNotIn(key, detail)

    def test_altbericht_hat_leeren_autor_im_detail(self):
        b = self.make(autor='')
        self.assertEqual(self.client.get(f'{BASE}/{b.id}').json()['author'], '')

    def test_zukunftsbericht_bleibt_verborgen(self):
        b = self.make(autor='Geheim', tage=3)
        self.assertEqual(self.client.get(f'{BASE}/{b.id}').status_code, 404)

    def test_verwaltung_liefert_den_autor(self):
        self.make(autor='Erika Muster')
        item = self.get(f'{BASE}/verwaltung', self.admin).json()[0]
        self.assertEqual(item['author'], 'Erika Muster')
