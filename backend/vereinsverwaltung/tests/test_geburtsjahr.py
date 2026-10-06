"""Tests für die Datensparsamkeit beim Geburtsdatum (Issue #91): nur noch `geburtsjahr`."""
import datetime

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied

MITGLIEDER_URL = '/api/mitglieder'


class GeburtsjahrApiTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.verein = self.make_verein()

    def _data(self, nr='GJ0001', **extra):
        data = {
            'vorname': 'Anna', 'nachname': 'Muster', 'geburtsjahr': 1995, 'nationalitaet': 'DE',
            'mitgliedsnummer': nr, 'verein_id': self.verein.id, 'beitrittsdatum': '2020-01-01',
        }
        data.update(extra)
        return data

    def test_create_speichert_und_liefert_geburtsjahr(self):
        r = self.post_json(MITGLIEDER_URL, self._data(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body['geburtsjahr'], 1995)
        self.assertNotIn('geburtsdatum', body)
        self.assertEqual(Vereinsmitglied.objects.get(pk=body['id']).geburtsjahr, 1995)

    def test_get_und_liste_enthalten_geburtsjahr(self):
        m = self.make_mitglied(verein=self.verein)
        r = self.get(f'{MITGLIEDER_URL}/{m.id}', user=self.staff)
        self.assertEqual(r.json()['geburtsjahr'], 1990)
        r = self.get(MITGLIEDER_URL, user=self.staff)
        self.assertTrue(all('geburtsjahr' in x and 'geburtsdatum' not in x for x in r.json()))

    def test_create_grenzen_gueltig(self):
        for i, jahr in enumerate((1900, timezone.localdate().year)):
            r = self.post_json(MITGLIEDER_URL, self._data(nr=f'GJG{i}', geburtsjahr=jahr), user=self.staff)
            self.assertEqual(r.status_code, 200, jahr)

    def test_create_jahr_ausserhalb_des_bereichs_422(self):
        for jahr in (1899, 0, -5, timezone.localdate().year + 1, 99999):
            r = self.post_json(MITGLIEDER_URL, self._data(nr='GJX', geburtsjahr=jahr), user=self.staff)
            self.assertEqual(r.status_code, 422, jahr)
        self.assertFalse(Vereinsmitglied.objects.filter(mitgliedsnummer='GJX').exists())

    def test_create_ohne_geburtsjahr_oder_mit_altem_feld_422(self):
        data = self._data(nr='GJ0002')
        del data['geburtsjahr']
        self.assertEqual(self.post_json(MITGLIEDER_URL, data, user=self.staff).status_code, 422)
        data['geburtsdatum'] = '1990-05-17'
        self.assertEqual(self.post_json(MITGLIEDER_URL, data, user=self.staff).status_code, 422)

    def test_create_nicht_numerisches_jahr_422(self):
        r = self.post_json(MITGLIEDER_URL, self._data(nr='GJ0003', geburtsjahr='abcd'), user=self.staff)
        self.assertEqual(r.status_code, 422)

    def test_update_geburtsjahr(self):
        m = self.make_mitglied(verein=self.verein)
        r = self.patch_json(f'{MITGLIEDER_URL}/{m.id}', {'geburtsjahr': 1988}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['geburtsjahr'], 1988)
        m.refresh_from_db()
        self.assertEqual(m.geburtsjahr, 1988)

    def test_update_ungueltiges_jahr_422_und_nichts_geaendert(self):
        m = self.make_mitglied(verein=self.verein)
        for jahr in (1899, timezone.localdate().year + 1):
            r = self.patch_json(f'{MITGLIEDER_URL}/{m.id}', {'geburtsjahr': jahr}, user=self.staff)
            self.assertEqual(r.status_code, 422, jahr)
        m.refresh_from_db()
        self.assertEqual(m.geburtsjahr, 1990)

    def test_update_ohne_geburtsjahr_laesst_wert_unveraendert(self):
        m = self.make_mitglied(verein=self.verein)
        r = self.patch_json(f'{MITGLIEDER_URL}/{m.id}', {'vorname': 'Neu'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        m.refresh_from_db()
        self.assertEqual(m.geburtsjahr, 1990)

    def test_create_unauthenticated_401(self):
        self.assertEqual(self.post_json(MITGLIEDER_URL, self._data()).status_code, 401)


class GeburtsjahrMigrationTests(TransactionTestCase):
    """Datenmigration 0011-0013: Jahr aus dem bisherigen Geburtsdatum übernehmen (Altdaten bleiben erhalten)."""

    VOR = [('vereinsverwaltung', '0010_vereinsmitglied_bio_foto')]
    NACH = [('vereinsverwaltung', '0013_vereinsmitglied_geburtsdatum_entfernen')]

    def _migrate(self, ziel):
        executor = MigrationExecutor(connection)
        executor.migrate(ziel)
        return executor.loader.project_state(ziel).apps

    def tearDown(self):
        # Datenbank für die übrigen Tests wieder auf den neuesten Stand bringen
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_vorwaerts_uebernimmt_jahr_und_rueckwaerts_setzt_1_januar(self):
        alte_apps = self._migrate(self.VOR)
        Region = alte_apps.get_model('vereinsverwaltung', 'Region')
        Verein = alte_apps.get_model('vereinsverwaltung', 'Verein')
        Mitglied = alte_apps.get_model('vereinsverwaltung', 'Vereinsmitglied')
        region = Region.objects.create(region_name='R', region_kuerzel='R', region_typ='Bezirk')
        verein = Verein.objects.create(name='V', identifier='RV1', region=region)
        daten = {
            'M1': datetime.date(1985, 7, 23),
            'M2': datetime.date(2001, 12, 31),
            'ANON': datetime.date(1900, 1, 1),  # bereits DSGVO-anonymisierte Altfälle
        }
        for nr, datum in daten.items():
            Mitglied.objects.create(
                vorname='A', nachname=nr, geburtsdatum=datum, nationalitaet='DE', mitgliedsnummer=nr,
                verein=verein, beitrittsdatum=datetime.date(2020, 1, 1),
            )

        neue_apps = self._migrate(self.NACH)
        NeuMitglied = neue_apps.get_model('vereinsverwaltung', 'Vereinsmitglied')
        self.assertEqual(NeuMitglied.objects.count(), 3)
        self.assertEqual(NeuMitglied.objects.get(mitgliedsnummer='M1').geburtsjahr, 1985)
        self.assertEqual(NeuMitglied.objects.get(mitgliedsnummer='M2').geburtsjahr, 2001)
        self.assertEqual(NeuMitglied.objects.get(mitgliedsnummer='ANON').geburtsjahr, 1900)
        self.assertFalse(any(f.name == 'geburtsdatum' for f in NeuMitglied._meta.get_fields()))

        rueck_apps = self._migrate(self.VOR)
        AltMitglied = rueck_apps.get_model('vereinsverwaltung', 'Vereinsmitglied')
        self.assertEqual(AltMitglied.objects.get(mitgliedsnummer='M1').geburtsdatum, datetime.date(1985, 1, 1))
        self.assertEqual(AltMitglied.objects.get(mitgliedsnummer='M2').geburtsdatum, datetime.date(2001, 1, 1))
