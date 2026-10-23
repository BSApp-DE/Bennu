"""Nachmeldung (`POST /api/mannschaften/{id}/mitglieder`) für User mit mehreren Rollen:
Rollen-Scopes sind additiv (ODER), analog zu `create_mitglied` (Issue #136)."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Veranstaltung, Wettkampftag


class NachmeldungDoppelrolleTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        region = self.make_region('Region')
        self.eigen = self.make_verein(region=region, name='Eigen', identifier='eigen1')
        self.fremd = self.make_verein(region=region, name='Fremd', identifier='fremd1')
        self.veranstaltung = self.make_veranstaltung(
            liga=self.make_liga(), phase=Veranstaltung.Phase.LAUFEND,
        )
        self.m_eigen = Mannschaft.objects.create(
            verein=self.eigen, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=1,
        )
        self.m_fremd = Mannschaft.objects.create(
            verein=self.fremd, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=1,
        )
        self.vm_eigen = self.make_mitglied(self.eigen, 'Eva', 'Eigen')
        self.vm_fremd = self.make_mitglied(self.fremd, 'Franz', 'Fremd')
        self.user = self.grant(
            self.make_user('doppelrolle'),
            'manage_own_verein', 'run_wettkampftag', 'view_mannschaft',
            'add_mannschaftsmitglied', 'change_mannschaftsmitglied',
        )
        self.user.zugeordnete_vereine.add(self.eigen)

    def _tag(self, datum):
        Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=1, datum=datum, ausrichter=self.eigen,
        )

    def _nachmelden(self, mannschaft, vm):
        return self.post_json(
            f'/api/mannschaften/{mannschaft.id}/mitglieder',
            {'vereinsmitglied_id': vm.id, 'rueckennummer': 1}, user=self.user,
        )

    def test_sportleiter_ausrichter_eigene_mannschaft_ausserhalb_fenster(self):
        self._tag(datetime.date.today() + datetime.timedelta(days=30))
        self.assertEqual(self._nachmelden(self.m_eigen, self.vm_eigen).status_code, 200)

    def test_sportleiter_ausrichter_fremde_mannschaft_ausserhalb_fenster(self):
        self._tag(datetime.date.today() + datetime.timedelta(days=30))
        resp = self._nachmelden(self.m_fremd, self.vm_fremd)
        self.assertEqual(resp.status_code, 403)

    def test_sportleiter_ausrichter_fremde_mannschaft_im_fenster(self):
        self._tag(datetime.date.today())
        self.assertEqual(self._nachmelden(self.m_fremd, self.vm_fremd).status_code, 200)
