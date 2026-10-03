"""Issue #79 — Selbstregistrierung mit Vereinsanlage, Regionsprüfung, Ligaleiter-Benachrichtigung
und öffentliche Unterste-Regionen-Liste."""
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import override_settings

from nachrichten.models import Nachricht
from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Region, Verein

User = get_user_model()

REGISTER_URL = '/api/auth/register'
PUBLIC_REGIONEN_URL = '/api/public/regionen'


@override_settings(ALLOW_REGISTRATION=True)
@override_settings(REGISTER_CAPTCHA_ENABLED=False)
class RegisterVereinBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        Group.objects.get_or_create(name='Sportleiter')
        # Hierarchie: Verband (DSB) → Land (WT) → Bezirk (ST); Bezirk ist die unterste Region.
        self.verband = Region.objects.create(region_name='Verband', region_kuerzel='D', region_typ='Bundesverband')
        self.land = Region.objects.create(
            region_name='Land', region_kuerzel='WT', region_typ='Landesverband',
            region_uebergeordnet=self.verband,
        )
        self.bezirk = Region.objects.create(
            region_name='Bezirk', region_kuerzel='ST', region_typ='Bezirk', region_uebergeordnet=self.land,
        )

    def payload(self, **overrides):
        data = {
            'username': 'neuer_sportleiter',
            'email': 'sl@test.de',
            'password': 'ValidPass123!',
            'password_confirm': 'ValidPass123!',
            'verein_name': 'TV Neu',
            'verein_nummer': '001',
            'region_id': self.bezirk.id,
        }
        data.update(overrides)
        return data

    def register(self, **overrides):
        return self.post_json(REGISTER_URL, self.payload(**overrides))


class RegisterVereinTests(RegisterVereinBase):

    def test_happy_path_legt_benutzer_und_verein_an(self):
        r = self.register()
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['groups'], ['Sportleiter'])
        user = User.objects.get(username='neuer_sportleiter')
        verein = Verein.objects.get(name='TV Neu')
        self.assertEqual(verein.identifier, 'DWTST001')
        self.assertEqual(verein.region, self.bezirk)
        self.assertIn(user, verein.mitarbeiter.all())
        self.assertTrue(user.groups.filter(name='Sportleiter').exists())

    def test_fehlende_pflichtfelder_422(self):
        for feld in ('verein_name', 'verein_nummer', 'region_id'):
            data = self.payload()
            del data[feld]
            r = self.post_json(REGISTER_URL, data)
            self.assertEqual(r.status_code, 422, feld)
        self.assertFalse(User.objects.filter(username='neuer_sportleiter').exists())

    def test_leerer_vereinsname_und_leere_nummer_422(self):
        self.assertEqual(self.register(verein_name='   ').status_code, 422)
        self.assertEqual(self.register(verein_nummer='  ').status_code, 422)
        self.assertEqual(self.register(verein_name='x' * 51).status_code, 422)

    def test_vereinsname_und_nummer_werden_getrimmt(self):
        r = self.register(verein_name='  TV Getrimmt  ', verein_nummer=' 042 ')
        self.assertEqual(r.status_code, 200, r.content)
        verein = Verein.objects.get(name='TV Getrimmt')
        self.assertEqual(verein.identifier, 'DWTST042')

    def test_unbekannte_region_404(self):
        self.assertEqual(self.register(region_id=99999).status_code, 404)
        self.assertFalse(User.objects.filter(username='neuer_sportleiter').exists())

    def test_region_mit_unterregionen_400(self):
        r = self.register(region_id=self.land.id)
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Verein.objects.filter(name='TV Neu').exists())
        self.assertFalse(User.objects.filter(username='neuer_sportleiter').exists())

    def test_identifier_zu_lang_400(self):
        r = self.register(verein_nummer='9' * 20)
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Verein.objects.exists())

    def test_identifier_genau_20_zeichen_ok(self):
        r = self.register(verein_nummer='9' * 12)  # 'DWTST' (5) + 12 = 17 → noch erlaubt
        self.assertEqual(r.status_code, 200, r.content)
        r = self.register(username='zweiter', email='z@test.de', verein_name='Anderer',
                          verein_nummer='9' * 15)  # 5 + 15 = 20
        self.assertEqual(r.status_code, 200, r.content)

    def test_identifier_bereits_vergeben_409(self):
        Verein.objects.create(name='Alt', identifier='DWTST001', region=self.bezirk)
        r = self.register(verein_name='Ganz anders')
        self.assertEqual(r.status_code, 409)
        self.assertFalse(User.objects.filter(username='neuer_sportleiter').exists())

    def test_gleichnamiger_verein_in_derselben_region_409_case_insensitive(self):
        Verein.objects.create(name='tv neu', identifier='DWTST999', region=self.bezirk)
        r = self.register(verein_nummer='002')
        self.assertEqual(r.status_code, 409)
        self.assertIn('Einladung', r.json()['detail'])
        self.assertFalse(User.objects.filter(username='neuer_sportleiter').exists())

    def test_gleicher_name_in_anderer_region_erlaubt(self):
        anderer_bezirk = Region.objects.create(
            region_name='Bezirk 2', region_kuerzel='TU', region_typ='Bezirk', region_uebergeordnet=self.land,
        )
        Verein.objects.create(name='TV Neu', identifier='DWTTU001', region=anderer_bezirk)
        self.assertEqual(self.register().status_code, 200)

    def test_bestehende_pruefungen_bleiben_erhalten(self):
        self.make_user('vergeben', email='frei@test.de')
        self.assertEqual(self.register(username='vergeben').status_code, 400)
        self.assertEqual(self.register(email='frei@test.de').status_code, 400)
        self.assertEqual(self.register(password='123', password_confirm='123').status_code, 400)
        self.assertFalse(Verein.objects.exists())

    @override_settings(ALLOW_REGISTRATION=False)
    def test_registrierung_deaktiviert_403(self):
        self.assertEqual(self.register().status_code, 403)
        self.assertFalse(Verein.objects.exists())

    def test_ohne_gruppe_sportleiter_wird_trotzdem_registriert(self):
        Group.objects.filter(name='Sportleiter').delete()
        r = self.register()
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['groups'], [])
        self.assertTrue(Verein.objects.filter(name='TV Neu').exists())

    def test_atomizitaet_fehler_bei_verein_anlage_legt_nichts_an(self):
        with mock.patch('vereinsverwaltung.models.Verein.objects.create', side_effect=RuntimeError('boom')):
            with self.assertRaises(RuntimeError):
                self.register()
        self.assertFalse(User.objects.filter(username='neuer_sportleiter').exists())
        self.assertFalse(Verein.objects.filter(name='TV Neu').exists())


class RegisterBenachrichtigungTests(RegisterVereinBase):

    def _ligaleiter(self, name, region, co=False, liga_name=None):
        user = self.grant(self.make_user(name), 'change_liga')
        liga = self.make_liga(name=liga_name or f'Liga {name}', region=region)
        if co:
            liga.co_verantwortliche.add(user)
        else:
            liga.verantwortlicher = user
            liga.save()
        return user

    def test_ligaleiter_der_region_und_uebergeordneter_regionen_erhalten_genau_eine_nachricht(self):
        l_bezirk = self._ligaleiter('l_bezirk', self.bezirk)
        l_land = self._ligaleiter('l_land', self.land)
        l_verband_co = self._ligaleiter('l_verband_co', self.verband, co=True)
        anderer_bezirk = Region.objects.create(
            region_name='Bezirk 2', region_kuerzel='TU', region_typ='Bezirk', region_uebergeordnet=self.land,
        )
        l_fremd = self._ligaleiter('l_fremd', anderer_bezirk)

        r = self.register()
        self.assertEqual(r.status_code, 200, r.content)

        for ll in (l_bezirk, l_land, l_verband_co):
            self.assertEqual(Nachricht.objects.filter(empfaenger=ll).count(), 1, ll.username)
        self.assertEqual(Nachricht.objects.filter(empfaenger=l_fremd).count(), 0)
        n = Nachricht.objects.filter(empfaenger=l_bezirk).get()
        self.assertIsNone(n.sender)
        self.assertEqual(n.betreff, 'Neuer Verein registriert: TV Neu')
        self.assertIn('TV Neu', n.text)
        self.assertIn('DWTST001', n.text)
        self.assertIn('Bezirk', n.text)
        self.assertIn('neuer_sportleiter', n.text)
        self.assertNotIn('sl@test.de', n.text)
        # mehrere Empfänger → gemeinsame broadcast_gruppe
        gruppen = set(Nachricht.objects.values_list('broadcast_gruppe', flat=True))
        self.assertEqual(len(gruppen), 1)
        self.assertIsNotNone(gruppen.pop())

    def test_ligaleiter_mit_mehreren_ligen_wird_dedupliziert(self):
        ll = self._ligaleiter('doppelt', self.bezirk)
        liga2 = self.make_liga(name='Zweite Liga', region=self.land)
        liga2.verantwortlicher = ll
        liga2.save()
        self.register()
        self.assertEqual(Nachricht.objects.filter(empfaenger=ll).count(), 1)
        self.assertIsNone(Nachricht.objects.get().broadcast_gruppe)

    def test_kein_empfaenger_ist_kein_fehler(self):
        r = self.register()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Nachricht.objects.count(), 0)

    def test_fehler_bei_benachrichtigung_laesst_registrierung_nicht_scheitern(self):
        with mock.patch(
            'nachrichten.utils.benachrichtige_ligaleiter_neuer_verein', side_effect=RuntimeError('mail down'),
        ):
            r = self.register()
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(Verein.objects.filter(name='TV Neu').exists())
        self.assertTrue(User.objects.filter(username='neuer_sportleiter').exists())


class PublicRegionenTests(RegisterVereinBase):

    def test_default_liefert_alle_regionen_mit_kuerzel_volles(self):
        r = self.client.get(PUBLIC_REGIONEN_URL)
        self.assertEqual(r.status_code, 200)
        data = {x['id']: x for x in r.json()}
        self.assertEqual(set(data), {self.verband.id, self.land.id, self.bezirk.id})
        self.assertEqual(data[self.verband.id]['kuerzel_volles'], 'D')
        self.assertEqual(data[self.land.id]['kuerzel_volles'], 'DWT')
        self.assertEqual(data[self.bezirk.id]['kuerzel_volles'], 'DWTST')
        self.assertEqual(data[self.bezirk.id]['kuerzel'], 'ST')
        self.assertEqual(data[self.bezirk.id]['parent_id'], self.land.id)

    def test_nur_unterste_filtert_regionen_mit_unterregionen(self):
        r = self.client.get(PUBLIC_REGIONEN_URL, {'nur_unterste': 'true'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual([x['id'] for x in r.json()], [self.bezirk.id])

    def test_nur_unterste_false_unveraendert(self):
        r = self.client.get(PUBLIC_REGIONEN_URL, {'nur_unterste': 'false'})
        self.assertEqual(len(r.json()), 3)
