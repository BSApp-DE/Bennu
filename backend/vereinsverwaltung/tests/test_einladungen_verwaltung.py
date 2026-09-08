"""Tests für Issue #51: Liste + Widerruf offener Vereinseinladungen, E-Mail-Validierung."""
from django.test import override_settings

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import VereinsEinladung

EINLADEN_URL = '/api/vereine/{}/einladen'
EINLADUNGEN_URL = '/api/vereine/{}/einladungen'
EINLADUNG_DETAIL_URL = '/api/vereine/{}/einladungen/{}'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class ListVereinEinladungenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='TV Test', identifier='tvtest99')
        self.ligaleiter = self._make_ligaleiter()
        self.einladung = VereinsEinladung.objects.create(
            verein=self.verein, email='offen@example.de',
            rolle='Sportleiter', eingeladen_von=self.staff,
        )

    def _make_ligaleiter(self):
        from wettkampf.models import Liga
        user = self.make_user('ligaleiter')
        user = self.grant(user, 'change_liga', 'add_verein', 'change_verein')
        Liga.objects.create(
            name='Testliga', region=self.region,
            disziplin=self.make_disziplin(), verantwortlicher=user,
        )
        return user

    def test_list_happy_path(self):
        r = self.get(EINLADUNGEN_URL.format(self.verein.id), user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['email'], 'offen@example.de')
        self.assertEqual(data[0]['rolle'], 'Sportleiter')
        self.assertIn('erstellt_am', data[0])

    def test_list_ligaleiter_in_region_ok(self):
        r = self.get(EINLADUNGEN_URL.format(self.verein.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_list_ligaleiter_outside_region_forbidden(self):
        other_region = self.make_region('Andere Region')
        fremder_verein = self.make_verein(region=other_region, name='TV Fremd', identifier='tvfrmdlg')
        r = self.get(EINLADUNGEN_URL.format(fremder_verein.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_list_regular_user_forbidden(self):
        other = self.make_user('nobody')
        r = self.get(EINLADUNGEN_URL.format(self.verein.id), user=other)
        self.assertEqual(r.status_code, 403)

    def test_list_unauthenticated_rejected(self):
        r = self.get(EINLADUNGEN_URL.format(self.verein.id))
        self.assertEqual(r.status_code, 401)

    def test_list_verein_not_found(self):
        r = self.get(EINLADUNGEN_URL.format(999999), user=self.staff)
        self.assertEqual(r.status_code, 404)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class WiderrufeEinladungTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='TV Test', identifier='tvtest98')
        self.einladung = VereinsEinladung.objects.create(
            verein=self.verein, email='widerruf@example.de',
            rolle='Sportleiter', eingeladen_von=self.staff,
        )

    def test_widerrufen_happy_path(self):
        r = self.delete(EINLADUNG_DETAIL_URL.format(self.verein.id, self.einladung.id), user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(VereinsEinladung.objects.filter(pk=self.einladung.id).exists())

    def test_widerrufen_regular_user_forbidden(self):
        other = self.make_user('nobody')
        r = self.delete(EINLADUNG_DETAIL_URL.format(self.verein.id, self.einladung.id), user=other)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(VereinsEinladung.objects.filter(pk=self.einladung.id).exists())

    def test_widerrufen_unauthenticated_rejected(self):
        r = self.delete(EINLADUNG_DETAIL_URL.format(self.verein.id, self.einladung.id))
        self.assertEqual(r.status_code, 401)

    def test_widerrufen_verein_not_found(self):
        r = self.delete(EINLADUNG_DETAIL_URL.format(999999, self.einladung.id), user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_widerrufen_einladung_not_found(self):
        r = self.delete(EINLADUNG_DETAIL_URL.format(self.verein.id, 999999), user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_widerrufen_idor_andere_einladung_anderer_verein(self):
        """Einladung existiert, gehört aber zu einem anderen Verein — muss 404 liefern,
        nicht die fremde Einladung löschen (IDOR-Schutz)."""
        anderer_verein = self.make_verein(region=self.region, name='TV Anders', identifier='tvidor1')
        fremde_einladung = VereinsEinladung.objects.create(
            verein=anderer_verein, email='fremd@example.de',
            rolle='Sportleiter', eingeladen_von=self.staff,
        )
        r = self.delete(EINLADUNG_DETAIL_URL.format(self.verein.id, fremde_einladung.id), user=self.staff)
        self.assertEqual(r.status_code, 404)
        self.assertTrue(VereinsEinladung.objects.filter(pk=fremde_einladung.id).exists())


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class EinladenEmailValidierungTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.verein = self.make_verein(region=self.region, name='TV Test', identifier='tvtest97')

    def _einladen(self, email, rolle='Sportleiter'):
        return self.post_json(
            EINLADEN_URL.format(self.verein.id),
            {'email': email, 'rolle': rolle},
            user=self.staff,
        )

    def test_email_mit_leerzeichen_am_anfang_abgelehnt(self):
        r = self._einladen(' leer@example.de')
        self.assertEqual(r.status_code, 422)

    def test_email_mit_leerzeichen_am_ende_abgelehnt(self):
        r = self._einladen('leer@example.de ')
        self.assertEqual(r.status_code, 422)

    def test_ungueltiges_email_format_abgelehnt(self):
        r = self._einladen('keine-email')
        self.assertEqual(r.status_code, 422)

    def test_gueltige_email_akzeptiert(self):
        r = self._einladen('gueltig@example.de')
        self.assertEqual(r.status_code, 200)
