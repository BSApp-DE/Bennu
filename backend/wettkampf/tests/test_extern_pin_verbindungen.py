"""Issue #200 — Einmal-PIN, mehrere App-Verbindungen, Trennen."""
import datetime
import json

from django.core.cache import cache
from django.utils import timezone

from tests_base import BaseAPITestCase
from wettkampf.models import Wettkampftag, WettkampftagPin, WettkampftagToken


class PinVerbindungBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)
        self.v = self.make_veranstaltung(liga=self.liga)
        self.wtag = self.make_wettkampftag(self.v)
        # Bearer-Token gilt bis Folgetag 23:59 → Datum auf heute, sonst sofort abgelaufen.
        Wettkampftag.objects.filter(pk=self.wtag.pk).update(datum=datetime.date.today())
        self.wtag.refresh_from_db()
        self.base = f'/api/wettkampftage/{self.wtag.id}'
        self.leiter = self.grant(self.make_user('leiter'), 'change_liga', 'view_wettkampftag', 'change_wettkampftag')
        self.liga.verantwortlicher = self.leiter
        self.liga.save()
        self.staff = self.make_staff()

    def new_pin(self, user=None):
        r = self.post_json(f'{self.base}/token', {}, user=user or self.leiter)
        self.assertEqual(r.status_code, 200)
        return r.json()['code']

    def redeem(self, code, **extra):
        return self.client.post(
            '/api/extern/auth', data=json.dumps({'code': code, **extra}), content_type='application/json',
        )

    def bearer(self, token):
        return {'HTTP_AUTHORIZATION': f'Bearer {token}'}


class PinEinloesenTests(PinVerbindungBase):
    def test_pin_format_und_gueltigkeit(self):
        r = self.post_json(f'{self.base}/token', {}, user=self.leiter)
        data = r.json()
        self.assertEqual(set(data), {'code', 'valid_until', 'is_valid'})
        self.assertEqual(len(data['code']), 6)
        self.assertTrue(data['is_valid'])
        pin = WettkampftagPin.objects.get(wettkampftag=self.wtag)
        delta = pin.valid_until - timezone.now()
        self.assertTrue(datetime.timedelta(minutes=29) < delta <= datetime.timedelta(minutes=30))

    def test_pin_nur_einmal_einloesbar(self):
        code = self.new_pin()
        r1 = self.redeem(code)
        self.assertEqual(r1.status_code, 200)
        self.assertTrue(r1.json()['access_token'])
        r2 = self.redeem(code)
        self.assertEqual(r2.status_code, 401)
        self.assertFalse(WettkampftagPin.objects.filter(wettkampftag=self.wtag).exists())

    def test_abgelaufener_pin_401(self):
        code = self.new_pin()
        WettkampftagPin.objects.update(valid_until=timezone.now() - datetime.timedelta(seconds=1))
        self.assertEqual(self.redeem(code).status_code, 401)
        self.assertEqual(WettkampftagToken.objects.count(), 0)

    def test_unbekannter_pin_401_und_zaehlt_als_fehlversuch(self):
        self.assertEqual(self.redeem('ZZZZZZ').status_code, 401)

    def test_rate_limit(self):
        from wettkampf import extern_api
        for _ in range(extern_api._RATE_LIMIT_ATTEMPTS):
            self.assertEqual(self.redeem('NOPE00').status_code, 401)
        self.assertEqual(self.redeem('NOPE00').status_code, 429)

    def test_geraetename_und_default_namen(self):
        r = self.redeem(self.new_pin(), geraetename='  Tablet Halle  ')
        self.assertEqual(r.json()['geraetename'], 'Tablet Halle')
        r2 = self.redeem(self.new_pin())
        self.assertEqual(r2.json()['geraetename'], 'App 2')
        r3 = self.redeem(self.new_pin())
        self.assertEqual(r3.json()['geraetename'], 'App 3')

    def test_geraetename_zu_lang_422(self):
        self.assertEqual(self.redeem(self.new_pin(), geraetename='x' * 81).status_code, 422)

    def test_code_case_insensitive(self):
        self.assertEqual(self.redeem(self.new_pin().lower()).status_code, 200)


class VerbindungenTests(PinVerbindungBase):
    def connect(self, **extra):
        return self.redeem(self.new_pin(), **extra).json()['access_token']

    def test_mehrere_verbindungen_neuer_pin_laesst_sie_unberuehrt(self):
        t1, t2 = self.connect(), self.connect()
        self.new_pin()
        for t in (t1, t2):
            r = self.client.get('/api/extern/wettkampftag', **self.bearer(t))
            self.assertEqual(r.status_code, 200)
        self.assertEqual(WettkampftagToken.objects.filter(wettkampftag=self.wtag).count(), 2)

    def test_get_liefert_pin_und_verbindungen_ohne_token(self):
        token = self.connect(geraetename='Tablet')
        pin = self.new_pin()
        r = self.get(f'{self.base}/token', user=self.leiter)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['pin']['code'], pin)
        self.assertEqual(len(data['connections']), 1)
        conn = data['connections'][0]
        self.assertEqual(conn['device_name'], 'Tablet')
        self.assertEqual(len(conn['fingerprint']), 4)
        self.assertTrue(conn['is_valid'])
        self.assertNotIn(token, r.content.decode())
        self.assertNotIn('token', conn)

    def test_get_nur_verbindungen_kein_pin(self):
        self.connect()
        data = self.get(f'{self.base}/token', user=self.leiter).json()
        self.assertIsNone(data['pin'])
        self.assertEqual(len(data['connections']), 1)

    def test_get_404_ohne_pin_und_verbindung(self):
        self.assertEqual(self.get(f'{self.base}/token', user=self.leiter).status_code, 404)

    def test_einzeln_trennen_macht_token_sofort_ungueltig(self):
        t1, t2 = self.connect(), self.connect()
        conn = WettkampftagToken.objects.get(token=t1)
        r = self.delete(f'{self.base}/verbindungen/{conn.id}', user=self.leiter)
        self.assertEqual(r.status_code, 204)
        self.assertEqual(self.client.get('/api/extern/wettkampftag', **self.bearer(t1)).status_code, 401)
        self.assertEqual(self.client.get('/api/extern/wettkampftag', **self.bearer(t2)).status_code, 200)

    def test_alle_trennen(self):
        t1, t2 = self.connect(), self.connect()
        pin = self.new_pin()
        self.assertEqual(self.delete(f'{self.base}/verbindungen', user=self.leiter).status_code, 204)
        for t in (t1, t2):
            self.assertEqual(self.client.get('/api/extern/wettkampftag', **self.bearer(t)).status_code, 401)
        # offener PIN bleibt
        self.assertEqual(WettkampftagPin.objects.get(wettkampftag=self.wtag).code, pin)

    def test_trennen_unbekannte_verbindung_404(self):
        self.assertEqual(self.delete(f'{self.base}/verbindungen/999999', user=self.leiter).status_code, 404)

    def test_idor_fremde_verbindung_404(self):
        other = Wettkampftag.objects.create(veranstaltung=self.v, tag=2, datum=datetime.date.today())
        foreign = WettkampftagToken.create_for(other, None)
        foreign.save()
        r = self.delete(f'{self.base}/verbindungen/{foreign.id}', user=self.leiter)
        self.assertEqual(r.status_code, 404)
        self.assertTrue(WettkampftagToken.objects.filter(pk=foreign.pk).exists())

    def test_fremder_ligaleiter_403(self):
        fremd = self.grant(self.make_user('fremd'), 'change_liga', 'view_wettkampftag', 'change_wettkampftag')
        conn = WettkampftagToken.create_for(self.wtag, None)
        conn.save()
        self.assertEqual(self.delete(f'{self.base}/verbindungen/{conn.id}', user=fremd).status_code, 403)
        self.assertEqual(self.delete(f'{self.base}/verbindungen', user=fremd).status_code, 403)
        self.assertTrue(WettkampftagToken.objects.filter(pk=conn.pk).exists())

    def test_unauthentifiziert_401(self):
        self.assertEqual(self.client.delete(f'{self.base}/verbindungen').status_code, 401)
        self.assertEqual(self.client.delete(f'{self.base}/verbindungen/1').status_code, 401)

    def test_unbekannter_wettkampftag_404(self):
        self.assertEqual(self.delete('/api/wettkampftage/999999/verbindungen', user=self.staff).status_code, 404)

    def test_app_link_ueberlebt_neuen_pin_und_trennen(self):
        token = self.connect()
        r = self.client.patch(
            '/api/extern/app-link', data=json.dumps({'app_link': 'https://x.example/{match_id}'}),
            content_type='application/json', **self.bearer(token),
        )
        self.assertEqual(r.status_code, 200)
        self.new_pin()
        self.delete(f'{self.base}/verbindungen', user=self.leiter)
        data = self.get(f'{self.base}/token', user=self.leiter).json()
        self.assertEqual(data['app_link'], 'https://x.example/{match_id}')

    def test_app_link_validierung(self):
        token = self.connect()
        ungueltig = [
            'http://x.example/{match_id}',
            'javascript:alert(1)//{match_id}',
            'https://x.example/match',
            'https://x.example/a b/{match_id}',
            'https://' + 'a' * 500 + '/{match_id}',
            'https://',
        ]
        for wert in ungueltig:
            r = self.client.patch(
                '/api/extern/app-link', data=json.dumps({'app_link': wert}),
                content_type='application/json', **self.bearer(token),
            )
            self.assertEqual(r.status_code, 422, wert[:40])
        self.wtag.refresh_from_db()
        self.assertIsNone(self.wtag.app_link)

    def test_app_link_leer_und_null_entfernen(self):
        token = self.connect()
        for wert in ('', None):
            self.wtag.app_link = 'https://x.example/{match_id}'
            self.wtag.save()
            r = self.client.patch(
                '/api/extern/app-link', data=json.dumps({'app_link': wert}),
                content_type='application/json', **self.bearer(token),
            )
            self.assertEqual(r.status_code, 200)
            self.assertIsNone(r.json()['app_link'])

    def test_last_active_gedrosselt(self):
        token = self.connect()
        conn = WettkampftagToken.objects.get(token=token)
        self.assertIsNone(conn.last_active)
        self.client.get('/api/extern/wettkampftag', **self.bearer(token))
        conn.refresh_from_db()
        first = conn.last_active
        self.assertIsNotNone(first)
        self.client.get('/api/extern/wettkampftag', **self.bearer(token))
        conn.refresh_from_db()
        self.assertEqual(conn.last_active, first)  # < 60 s → kein erneuter Write
        WettkampftagToken.objects.filter(pk=conn.pk).update(last_active=first - datetime.timedelta(seconds=120))
        self.client.get('/api/extern/wettkampftag', **self.bearer(token))
        conn.refresh_from_db()
        self.assertGreater(conn.last_active, first - datetime.timedelta(seconds=1))

    def test_abgelaufene_verbindung_401(self):
        token = self.connect()
        WettkampftagToken.objects.update(expires_at=timezone.now() - datetime.timedelta(seconds=1))
        self.assertEqual(self.client.get('/api/extern/wettkampftag', **self.bearer(token)).status_code, 401)
