"""Tests für Issue #56: IDOR-Fix — Ownership-Scoping für add_mitglied/update_mitglied/
remove_mitglied in wettkampf/api/mannschaft.py."""
import datetime

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied
from wettkampf.models import Mannschaft, Mannschaftsmitglied

MANNSCHAFTEN_URL = '/api/mannschaften'
MITGLIEDER_URL = '/api/mannschaftsmitglieder'


class MannschaftsmitgliedScopingTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region_eigen = self.make_region('Eigene Region')
        self.region_fremd = self.make_region('Fremde Region')
        self.verein_eigen = self.make_verein(region=self.region_eigen, name='TV Eigen', identifier='tveigsc')
        self.verein_fremd = self.make_verein(region=self.region_fremd, name='TV Fremd', identifier='tvfrmsc')

        # Fremde Mannschaft — Ziel der IDOR-Versuche
        self.mannschaft_fremd = self.make_mannschaft(verein=self.verein_fremd, sportjahr=2025)
        self.vm_fremd = Vereinsmitglied.objects.create(
            vorname='Fremd', nachname='Schuetze',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='FR001', verein=self.verein_fremd, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        self.mm_fremd = Mannschaftsmitglied.objects.create(
            mannschaft=self.mannschaft_fremd, vereinsmitglied=self.vm_fremd, rueckennummer=1,
        )

        self.liga = self.make_liga(region=self.region_eigen)

    def _make_sportleiter(self):
        u = self.grant(
            self.make_user('sportleiter_scope'),
            'manage_own_verein', 'change_mannschaft', 'add_mannschaftsmitglied',
        )
        self.verein_eigen.mitarbeiter.add(u)
        return u

    def _make_ligaleiter(self):
        u = self.grant(self.make_user('ligaleiter_scope'), 'change_liga', 'add_mannschaftsmitglied')
        self.liga.verantwortlicher = u
        self.liga.save()
        return u

    # ── add_mitglied ─────────────────────────────────────────────────────────

    def test_add_mitglied_sportleiter_fremder_verein_forbidden(self):
        sportleiter = self._make_sportleiter()
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.mannschaft_fremd.id}/mitglieder',
            {'vereinsmitglied_id': self.vm_fremd.id, 'rueckennummer': 5},
            user=sportleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_add_mitglied_ligaleiter_fremder_region_forbidden(self):
        ligaleiter = self._make_ligaleiter()
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.mannschaft_fremd.id}/mitglieder',
            {'vereinsmitglied_id': self.vm_fremd.id, 'rueckennummer': 5},
            user=ligaleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_add_mitglied_staff_erlaubt(self):
        vm2 = Vereinsmitglied.objects.create(
            vorname='Zweiter', nachname='Fremd',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='FR002', verein=self.verein_fremd, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.mannschaft_fremd.id}/mitglieder',
            {'vereinsmitglied_id': vm2.id, 'rueckennummer': 9},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)

    # ── update_mitglied ──────────────────────────────────────────────────────

    def test_update_mitglied_sportleiter_fremder_verein_forbidden(self):
        sportleiter = self._make_sportleiter()
        r = self.patch_json(
            f'{MITGLIEDER_URL}/{self.mm_fremd.id}',
            {'rueckennummer': 42},
            user=sportleiter,
        )
        self.assertEqual(r.status_code, 403)
        self.mm_fremd.refresh_from_db()
        self.assertEqual(self.mm_fremd.rueckennummer, 1)

    def test_update_mitglied_ligaleiter_fremder_region_forbidden(self):
        ligaleiter = self._make_ligaleiter()
        r = self.patch_json(
            f'{MITGLIEDER_URL}/{self.mm_fremd.id}',
            {'rueckennummer': 42},
            user=ligaleiter,
        )
        self.assertEqual(r.status_code, 403)

    def test_update_mitglied_staff_erlaubt(self):
        r = self.patch_json(
            f'{MITGLIEDER_URL}/{self.mm_fremd.id}',
            {'rueckennummer': 42},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)

    # ── remove_mitglied ──────────────────────────────────────────────────────

    def test_remove_mitglied_sportleiter_fremder_verein_forbidden(self):
        sportleiter = self._make_sportleiter()
        r = self.delete(f'{MITGLIEDER_URL}/{self.mm_fremd.id}', user=sportleiter)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Mannschaftsmitglied.objects.filter(id=self.mm_fremd.id).exists())

    def test_remove_mitglied_ligaleiter_fremder_region_forbidden(self):
        ligaleiter = self._make_ligaleiter()
        r = self.delete(f'{MITGLIEDER_URL}/{self.mm_fremd.id}', user=ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_remove_mitglied_staff_erlaubt(self):
        r = self.delete(f'{MITGLIEDER_URL}/{self.mm_fremd.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Mannschaftsmitglied.objects.filter(id=self.mm_fremd.id).exists())

    # ── Eigener Verein/Region bleibt erlaubt (Regressionsschutz) ────────────────

    def test_add_mitglied_sportleiter_eigener_verein_erlaubt(self):
        sportleiter = self._make_sportleiter()
        vm_eigen = Vereinsmitglied.objects.create(
            vorname='Eigen', nachname='Schuetze',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='EI001', verein=self.verein_eigen, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        mannschaft_eigen = self.make_mannschaft(verein=self.verein_eigen, sportjahr=2025)
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{mannschaft_eigen.id}/mitglieder',
            {'vereinsmitglied_id': vm_eigen.id, 'rueckennummer': 3},
            user=sportleiter,
        )
        self.assertEqual(r.status_code, 200)
