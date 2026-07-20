"""Regression-Test für Issue #136: Sportleiter+Ausrichter gleichzeitig durfte

keinen Schützen für einen fremden (teilnehmenden) Verein nachmelden, weil die
Scoping-Checks in create_mitglied kumulativ (AND) statt additiv (OR) waren.
"""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Wettkampftag

MITGLIEDER_URL = '/api/mitglieder'


class DoppelrolleSportleiterAusrichterTests(BaseAPITestCase):
    """User ist gleichzeitig Sportleiter (eigener Verein) und Ausrichter (hostet
    den Wettkampftag) und meldet einen Schützen für den GEGNERISCHEN Verein nach."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region('Region')
        self.eigener_verein = self.make_verein(region=self.region, name='Heim-Verein', identifier='heim1')
        self.gegner_verein = self.make_verein(region=self.region, name='Gast-Verein', identifier='gast1')

        self.user = self.make_user('doppelrolle')
        self.user = self.grant(
            self.user,
            'manage_own_verein', 'run_wettkampftag', 'add_vereinsmitglied',
        )
        # zugeordnete_vereine ist die gemeinsame Grundlage für sportleiter_verein_ids
        # UND ausrichter_verein_ids (vereinsverwaltung/utils.py) — der User ist nur
        # dem eigenen (Heim-)Verein zugeordnet.
        self.user.zugeordnete_vereine.add(self.eigener_verein)

        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.make_staff())
        Mannschaft.objects.create(
            verein=self.gegner_verein, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=1,
        )
        Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=1,
            datum=datetime.date.today(), ausrichter=self.eigener_verein,
        )

    def _mitglied_data(self, verein_id, nr='DR001'):
        return {
            'vorname': 'Neu', 'nachname': 'Schütze',
            'geburtsdatum': '1999-01-01', 'nationalitaet': 'DE',
            'mitgliedsnummer': nr, 'verein_id': verein_id,
            'beitrittsdatum': '2020-01-01',
        }

    def test_nachmeldung_fuer_gegner_verein_am_wettkampftag_ok(self):
        r = self.post_json(MITGLIEDER_URL, self._mitglied_data(self.gegner_verein.id), user=self.user)
        self.assertEqual(r.status_code, 200)

    def test_nachmeldung_fuer_eigenen_verein_weiterhin_ok(self):
        r = self.post_json(
            MITGLIEDER_URL, self._mitglied_data(self.eigener_verein.id, 'DR002'), user=self.user
        )
        self.assertEqual(r.status_code, 200)

    def test_nachmeldung_fuer_unbeteiligten_verein_weiterhin_forbidden(self):
        unbeteiligter_verein = self.make_verein(region=self.region, name='Dritter Verein', identifier='dritt1')
        r = self.post_json(
            MITGLIEDER_URL, self._mitglied_data(unbeteiligter_verein.id, 'DR003'), user=self.user
        )
        self.assertEqual(r.status_code, 403)

    def test_reiner_sportleiter_fuer_fremden_verein_weiterhin_forbidden(self):
        """Kein Ausrichter-Recht -> alter, restriktiver Sportleiter-Check bleibt unverändert."""
        nur_sportleiter = self.make_user('nur_sportleiter')
        nur_sportleiter = self.grant(nur_sportleiter, 'manage_own_verein', 'add_vereinsmitglied')
        nur_sportleiter.zugeordnete_vereine.add(self.eigener_verein)
        r = self.post_json(
            MITGLIEDER_URL, self._mitglied_data(self.gegner_verein.id, 'DR004'), user=nur_sportleiter
        )
        self.assertEqual(r.status_code, 403)
