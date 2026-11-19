"""Security-Review M5 (Issue #162): Die Zuordnung zur Liga allein genügt nicht — es braucht `change_liga`."""
from unittest import mock

from django.core.cache import cache

from homepage.models import LigaBericht
from homepage.tests.test_liga_berichte import BASE, LigaBerichtBase
from kiassistent.client import ChatErgebnis
from kiassistent.tests.helpers import ki_settings

STATUS = '/api/ki/status'
KI = '/api/ki/liga-bericht-entwurf'


class ZuordnungOhnePermissionTests(LigaBerichtBase):
    """User mit verbliebener (Co-)Zuordnung, aber ohne `change_liga` (Rollenentzug)."""

    def setUp(self):
        super().setUp()
        self.entzogen = self.make_user('entzogen_perm')  # keine einzige Permission
        self.liga_a.co_verantwortliche.add(self.entzogen)
        self.liga_b.verantwortlicher = self.entzogen
        self.liga_b.save()

    def test_verwaltungsliste_403(self):
        self.make()
        self.assertEqual(self.get(f'{BASE}/verwaltung', self.entzogen).status_code, 403)

    def test_anlegen_403_und_nichts_wird_gespeichert(self):
        r = self.post_json(BASE, self.body(), self.entzogen)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(LigaBericht.objects.count(), 0)

    def test_aendern_loeschen_und_bild_403(self):
        b = self.make(titel='Original')
        self.assertEqual(self.patch_json(f'{BASE}/{b.id}', {'title': 'Hack'}, self.entzogen).status_code, 403)
        self.assertEqual(self.delete(f'{BASE}/{b.id}', self.entzogen).status_code, 403)
        self.assertEqual(self.upload(b.id, self.entzogen).status_code, 403)
        self.assertEqual(self.delete(f'{BASE}/{b.id}/bild', self.entzogen).status_code, 403)
        b.refresh_from_db()
        self.assertEqual(b.titel, 'Original')

    def test_liga_wechsel_ziel_ohne_permission_403(self):
        b = self.make()
        r = self.patch_json(f'{BASE}/{b.id}', {'league_id': self.liga_b.id}, self.leiter_a)
        self.assertEqual(r.status_code, 403)  # leiter_a ist für Liga B nicht zuständig

    def test_mit_permission_bleibt_alles_erlaubt(self):
        self.entzogen = self.grant(self.entzogen, 'change_liga')
        self.assertEqual(self.get(f'{BASE}/verwaltung', self.entzogen).status_code, 200)
        self.assertEqual(self.post_json(BASE, self.body(author='A'), self.entzogen).status_code, 201)

    def test_permission_ohne_zuordnung_reicht_nicht(self):
        fremd = self.grant(self.make_user('perm_ohne_zuordnung'), 'change_liga')
        self.assertEqual(self.post_json(BASE, self.body(), fremd).status_code, 403)
        self.assertEqual(self.get(f'{BASE}/verwaltung', fremd).json(), [])


@ki_settings()
class KiOhnePermissionTests(LigaBerichtBase):

    def setUp(self):
        super().setUp()
        cache.clear()
        self.entzogen = self.make_user('entzogen_ki')
        self.liga_a.co_verantwortliche.add(self.entzogen)
        patcher = mock.patch(
            'kiassistent.api.chat_completion',
            return_value=ChatErgebnis(text='TITEL: T\n\nText.', input_tokens=1, output_tokens=1),
        )
        self.chat = patcher.start()
        self.addCleanup(patcher.stop)

    def test_status_und_entwurf_403_ohne_llm_aufruf(self):
        self.assertEqual(self.get(STATUS, self.entzogen).status_code, 403)
        wettkampftag = self.make_wettkampftag(self.make_veranstaltung('V', liga=self.liga_a, phase=2))
        r = self.post_json(KI, {'league_id': self.liga_a.id, 'match_day_id': wettkampftag.id,
                                'style': 'lebendig', 'length': 'mittel'}, self.entzogen)
        self.assertEqual(r.status_code, 403)
        self.chat.assert_not_called()

    def test_status_mit_permission_ist_200(self):
        self.entzogen = self.grant(self.entzogen, 'change_liga')
        self.assertEqual(self.get(STATUS, self.entzogen).status_code, 200)
