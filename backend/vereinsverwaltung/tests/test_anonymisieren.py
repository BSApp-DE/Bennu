"""Tests für die zweistufige DSGVO-Löschung von Vereinsmitgliedern (Issue #92):
Schritt 1 = DELETE (anonymisiert Personendaten, Name bleibt), Schritt 2 = POST .../anonymisieren
(überschreibt Vor-/Nachname)."""
import datetime

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart
from django.utils import timezone

from nachrichten.models import Nachricht
from nachrichten.utils import anonymisiere_namen_in_nachmeldungen
from tests_base import BaseAPITestCase
from vereinsverwaltung.models import ANONYM_NACHNAME, ANONYM_VORNAME, Vereinsmitglied
from wettkampf.models import Liga, Mannschaftsmitglied

MITGLIEDER_URL = '/api/mitglieder'


class AnonymisierenBase(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('Eigene Region')
        self.fremde_region = self.make_region('Fremde Region')
        self.verein = self.make_verein(region=self.region, name='TV Eigen', identifier='tvein1')
        self.fremder_verein = self.make_verein(region=self.fremde_region, name='TV Fremd', identifier='tvfrmd1')
        self.ligaleiter = self.grant(
            self.make_user('llx'), 'change_liga', 'view_vereinsmitglied', 'delete_vereinsmitglied',
        )
        Liga.objects.create(
            name='Liga LLX', region=self.region, disziplin=self.make_disziplin(), verantwortlicher=self.ligaleiter,
        )
        self.sportleiter = self.grant(
            self.make_user('slx'), 'manage_own_verein', 'view_vereinsmitglied', 'delete_vereinsmitglied',
        )
        self.verein.mitarbeiter.add(self.sportleiter)
        self.ohne_recht = self.grant(self.make_user('ohnerecht'), 'view_vereinsmitglied')

    def _in_mannschaft(self, mitglied):
        mannschaft = self.make_mannschaft(verein=mitglied.verein, veranstaltung=self.make_veranstaltung())
        Mannschaftsmitglied.objects.create(mannschaft=mannschaft, vereinsmitglied=mitglied, rueckennummer=1)
        return mannschaft

    def _schritt1(self, vorname='Hans', nachname='Muster', verein=None, nr='ANON001'):
        """Mitglied mit Mannschaftseinsatz anlegen und per DELETE DSGVO-anonymisieren (Schritt 1)."""
        mitglied = self.make_mitglied(verein=verein or self.verein, vorname=vorname, nachname=nachname, nr=nr)
        mannschaft = self._in_mannschaft(mitglied)
        r = self.delete(f'{MITGLIEDER_URL}/{mitglied.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        mitglied.refresh_from_db()
        return mitglied, mannschaft

    def _url(self, mitglied):
        return f'{MITGLIEDER_URL}/{mitglied.id}/anonymisieren'


class ErsterSchrittTests(AnonymisierenBase):

    def test_delete_setzt_dsgvo_geloescht_am_und_name_bleibt(self):
        vorher = timezone.now()
        mitglied, _ = self._schritt1()
        self.assertIsNotNone(mitglied.dsgvo_geloescht_am)
        self.assertGreaterEqual(mitglied.dsgvo_geloescht_am, vorher)
        self.assertIsNone(mitglied.vollstaendig_anonymisiert_am)
        self.assertEqual((mitglied.vorname, mitglied.nachname), ('Hans', 'Muster'))

    def test_delete_ohne_mannschaftseinsatz_loescht_normal(self):
        mitglied = self.make_mitglied(verein=self.verein, nr='FREI1')
        r = self.delete(f'{MITGLIEDER_URL}/{mitglied.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)

    def test_status_felder_im_response(self):
        mitglied, _ = self._schritt1()
        body = self.get(f'{MITGLIEDER_URL}/{mitglied.id}', user=self.staff).json()
        self.assertIsNotNone(body['dsgvo_geloescht_am'])
        self.assertIsNone(body['vollstaendig_anonymisiert_am'])
        normal = self.make_mitglied(verein=self.verein, nr='NORM1')
        body = self.get(f'{MITGLIEDER_URL}/{normal.id}', user=self.staff).json()
        self.assertIsNone(body['dsgvo_geloescht_am'])
        self.assertIsNone(body['vollstaendig_anonymisiert_am'])


class AnonymisierenTests(AnonymisierenBase):

    def test_admin_happy_path(self):
        mitglied, _ = self._schritt1()
        r = self.post_json(self._url(mitglied), {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body['vorname'], ANONYM_VORNAME)
        self.assertEqual(body['nachname'], ANONYM_NACHNAME)
        self.assertIsNotNone(body['vollstaendig_anonymisiert_am'])
        mitglied.refresh_from_db()
        self.assertEqual((mitglied.vorname, mitglied.nachname), ('Anonym', '[DSGVO-gelöscht]'))
        # Die Daten des ersten Schritts bleiben anonymisiert
        self.assertEqual(mitglied.geburtsjahr, 1900)
        self.assertEqual(mitglied.mitgliedsnummer, f'DSGVO-{mitglied.pk}')

    def test_ligaleiter_eigene_region_ok(self):
        mitglied, _ = self._schritt1()
        r = self.post_json(self._url(mitglied), {}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_ligaleiter_fremde_region_403_und_nichts_geaendert(self):
        mitglied, _ = self._schritt1(verein=self.fremder_verein, nr='ANON002')
        r = self.post_json(self._url(mitglied), {}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)
        mitglied.refresh_from_db()
        self.assertEqual(mitglied.vorname, 'Hans')
        self.assertIsNone(mitglied.vollstaendig_anonymisiert_am)

    def test_sportleiter_eigener_verein_ok(self):
        mitglied, _ = self._schritt1()
        r = self.post_json(self._url(mitglied), {}, user=self.sportleiter)
        self.assertEqual(r.status_code, 200)

    def test_sportleiter_fremder_verein_403(self):
        mitglied, _ = self._schritt1(verein=self.fremder_verein, nr='ANON003')
        r = self.post_json(self._url(mitglied), {}, user=self.sportleiter)
        self.assertEqual(r.status_code, 403)
        mitglied.refresh_from_db()
        self.assertIsNone(mitglied.vollstaendig_anonymisiert_am)

    def test_ohne_berechtigung_403(self):
        mitglied, _ = self._schritt1()
        r = self.post_json(self._url(mitglied), {}, user=self.ohne_recht)
        self.assertEqual(r.status_code, 403)

    def test_unauthenticated_401(self):
        mitglied, _ = self._schritt1()
        self.assertEqual(self.post_json(self._url(mitglied), {}).status_code, 401)

    def test_unbekanntes_mitglied_404(self):
        r = self.post_json(f'{MITGLIEDER_URL}/999999/anonymisieren', {}, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_ohne_ersten_schritt_409_und_nichts_geaendert(self):
        mitglied = self.make_mitglied(verein=self.verein, vorname='Eva', nachname='Normal', nr='NORM2')
        r = self.post_json(self._url(mitglied), {}, user=self.staff)
        self.assertEqual(r.status_code, 409)
        mitglied.refresh_from_db()
        self.assertEqual((mitglied.vorname, mitglied.nachname), ('Eva', 'Normal'))
        self.assertIsNone(mitglied.vollstaendig_anonymisiert_am)

    def test_idempotent_zweiter_aufruf_aendert_nichts(self):
        mitglied, _ = self._schritt1()
        erster = self.post_json(self._url(mitglied), {}, user=self.staff).json()
        zweiter = self.post_json(self._url(mitglied), {}, user=self.staff)
        self.assertEqual(zweiter.status_code, 200)
        self.assertEqual(zweiter.json()['vollstaendig_anonymisiert_am'], erster['vollstaendig_anonymisiert_am'])
        self.assertEqual(zweiter.json()['nachname'], ANONYM_NACHNAME)

    def test_anonymisierter_name_in_public_api_und_mannschaft(self):
        mitglied, mannschaft = self._schritt1()
        self.post_json(self._url(mitglied), {}, user=self.staff)
        r = self.client.get(f'/api/public/schuetzen/{mitglied.id}')
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()['vorname'], r.json()['nachname']), ('Anonym', '[DSGVO-gelöscht]'))
        r = self.client.get(f'/api/public/mannschaften/{mannschaft.id}')
        namen = [(m['vorname'], m['nachname']) for m in r.json()['mitglieder']]
        self.assertIn(('Anonym', '[DSGVO-gelöscht]'), namen)
        self.assertNotIn(('Hans', 'Muster'), namen)


class BearbeitungGesperrtTests(AnonymisierenBase):
    """Ein DSGVO-gelöschtes Mitglied darf nicht mehr bearbeitet werden (409), damit Personendaten
    nicht über die API zurückgeschrieben werden können."""

    def test_patch_gesperrt_auch_nach_schritt_1(self):
        mitglied, _ = self._schritt1()
        for payload in ({'vorname': 'Hans'}, {'geburtsjahr': 1980}, {'bio': 'x'}):
            r = self.patch_json(f'{MITGLIEDER_URL}/{mitglied.id}', payload, user=self.staff)
            self.assertEqual(r.status_code, 409, payload)
        mitglied.refresh_from_db()
        self.assertEqual(mitglied.geburtsjahr, 1900)
        self.assertEqual(mitglied.bio, '')

    def test_patch_gesperrt_nach_vollstaendiger_anonymisierung(self):
        mitglied, _ = self._schritt1()
        self.post_json(self._url(mitglied), {}, user=self.staff)
        r = self.patch_json(f'{MITGLIEDER_URL}/{mitglied.id}', {'vorname': 'Hans'}, user=self.staff)
        self.assertEqual(r.status_code, 409)
        mitglied.refresh_from_db()
        self.assertEqual(mitglied.vorname, ANONYM_VORNAME)

    def test_foto_upload_gesperrt(self):
        mitglied, _ = self._schritt1()
        upload = SimpleUploadedFile('foto.png', b'\x89PNG\r\n\x1a\n' + b'0' * 20, content_type='image/png')
        r = self.client.patch(
            f'{MITGLIEDER_URL}/{mitglied.id}/foto', data=encode_multipart(BOUNDARY, {'foto': upload}),
            content_type=MULTIPART_CONTENT, **self.auth(self.staff),
        )
        self.assertEqual(r.status_code, 409)
        mitglied.refresh_from_db()
        self.assertFalse(mitglied.foto)

    def test_normales_mitglied_weiter_bearbeitbar(self):
        mitglied = self.make_mitglied(verein=self.verein, nr='NORM3')
        r = self.patch_json(f'{MITGLIEDER_URL}/{mitglied.id}', {'vorname': 'Neu'}, user=self.staff)
        self.assertEqual(r.status_code, 200)


class NachmeldeNachrichtenTests(AnonymisierenBase):
    """Die automatischen Nachmelde-Nachrichten enthalten den Klartext-Namen (nachrichten/utils.py)."""

    def _nachmeldung(self, name, empfaenger, betreff='Nachmeldung: TV Eigen (Mannschaft 1)'):
        return Nachricht.objects.create(
            sender=None, empfaenger=empfaenger, betreff=betreff,
            text=f'{name} wurde während der laufenden Saison in Mannschaft 1 von TV Eigen '
                 f'(Testveranstaltung, Liga Testliga) nachgemeldet.',
        )

    def test_name_wird_in_system_nachmeldungen_ersetzt(self):
        mitglied, _ = self._schritt1()
        n1 = self._nachmeldung('Hans Muster', self.ligaleiter)
        n2 = self._nachmeldung('Hans Muster', self.staff)
        self.post_json(self._url(mitglied), {}, user=self.staff)
        for n in (n1, n2):
            n.refresh_from_db()
            self.assertNotIn('Hans', n.text)
            self.assertNotIn('Muster', n.text)
            self.assertTrue(n.text.startswith('Anonym [DSGVO-gelöscht] wurde während der laufenden Saison'))
            self.assertIn('nachgemeldet.', n.text)

    def test_andere_namen_und_nutzer_nachrichten_bleiben_unberuehrt(self):
        mitglied, _ = self._schritt1()
        anderer = self._nachmeldung('Eva Anders', self.ligaleiter)
        von_nutzer = Nachricht.objects.create(
            sender=self.staff, empfaenger=self.ligaleiter, betreff='Nachmeldung: privat',
            text='Hans Muster wurde während der laufenden Saison nachgemeldet.',
        )
        fremder_betreff = self._nachmeldung('Hans Muster', self.ligaleiter, betreff='Etwas anderes')
        self.post_json(self._url(mitglied), {}, user=self.staff)
        for n, erwartet in ((anderer, 'Eva Anders'), (von_nutzer, 'Hans Muster'), (fremder_betreff, 'Hans Muster')):
            n.refresh_from_db()
            self.assertTrue(n.text.startswith(erwartet), n.betreff)

    def test_helper_gibt_anzahl_zurueck_und_ist_wiederholbar(self):
        self._nachmeldung('Max Mustermann', self.staff)
        self._nachmeldung('Max Mustermann', self.ligaleiter)
        self.assertEqual(anonymisiere_namen_in_nachmeldungen('Max', 'Mustermann'), 2)
        self.assertEqual(anonymisiere_namen_in_nachmeldungen('Max', 'Mustermann'), 0)

    def test_name_mit_like_sonderzeichen_trifft_nur_exakten_text(self):
        n = self._nachmeldung('Anna 100%_Test', self.staff)
        andere = self._nachmeldung('Anna 100xyTest', self.staff)
        anonymisiere_namen_in_nachmeldungen('Anna', '100%_Test')
        n.refresh_from_db(), andere.refresh_from_db()
        self.assertTrue(n.text.startswith('Anonym [DSGVO-gelöscht] wurde'))
        self.assertTrue(andere.text.startswith('Anna 100xyTest'))


class DsgvoStatusMigrationTests(TransactionTestCase):
    """Migration 0014: Altfälle mit Mitgliedsnummer `DSGVO-…` bekommen `dsgvo_geloescht_am`."""

    VOR = [('vereinsverwaltung', '0013_vereinsmitglied_geburtsdatum_entfernen')]
    NACH = [('vereinsverwaltung', '0014_vereinsmitglied_dsgvo_status')]

    def _migrate(self, ziel):
        executor = MigrationExecutor(connection)
        executor.migrate(ziel)
        return executor.loader.project_state(ziel).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_altfaelle_werden_markiert(self):
        alte_apps = self._migrate(self.VOR)
        Region = alte_apps.get_model('vereinsverwaltung', 'Region')
        Verein = alte_apps.get_model('vereinsverwaltung', 'Verein')
        Mitglied = alte_apps.get_model('vereinsverwaltung', 'Vereinsmitglied')
        region = Region.objects.create(region_name='R', region_kuerzel='R', region_typ='Bezirk')
        verein = Verein.objects.create(name='V', identifier='RV9', region=region)
        for nr in ('DSGVO-7', 'M-NORMAL'):
            Mitglied.objects.create(
                vorname='A', nachname='B', geburtsjahr=1990, nationalitaet='DE', mitgliedsnummer=nr,
                verein=verein, beitrittsdatum=datetime.date(2020, 1, 1),
            )
        neue_apps = self._migrate(self.NACH)
        Neu = neue_apps.get_model('vereinsverwaltung', 'Vereinsmitglied')
        self.assertIsNotNone(Neu.objects.get(mitgliedsnummer='DSGVO-7').dsgvo_geloescht_am)
        self.assertIsNone(Neu.objects.get(mitgliedsnummer='DSGVO-7').vollstaendig_anonymisiert_am)
        self.assertIsNone(Neu.objects.get(mitgliedsnummer='M-NORMAL').dsgvo_geloescht_am)
