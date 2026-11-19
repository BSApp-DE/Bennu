"""Tests für Custom-Spielplan-Override im KO-System (Issue #66).

Analog zum bestehenden Satzsystem-Custom-Spielplan (`SpielplanTemplateAPITests` in
test_api.py) kann ein Ligaleiter/Admin für KO-Ligen jetzt einen eigenen Baum
(Setzliste, Scheibenverteilung, Runden-Verkettung) hinterlegen statt des starren
`_KO_SPIELPLAENE`-Standardtemplates.
"""
from tests_base import BaseAPITestCase
from wettkampf.api._constants import _KO_SPIELPLAN_8
from wettkampf.models import Liga, Match

VERANSTALTUNGEN_URL = '/api/veranstaltungen'


def _default_ko_rows():
    return [
        {
            'number': r[0], 'pair': r[1], 'home': r[2], 'away': r[3],
            'target_home': r[4], 'target_away': r[5],
            'parent_number': r[6], 'parent_home': r[7], 'parent_away': r[8],
        }
        for r in _KO_SPIELPLAN_8
    ]


class KOSpielplanTemplateAPITests(BaseAPITestCase):
    """Tests für GET/PATCH/DELETE spielplan-template bei KO-Ligen."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')
        self.liga = self.make_liga(
            'Test Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM
        )
        self.veranstaltung = self.make_veranstaltung(
            'Test Veranstaltung', liga=self.liga, ligaleiter=self.staff, groesse=8, phase=2
        )

    def test_get_default_ko_template(self):
        r = self.get(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertFalse(data['is_custom'])
        self.assertEqual(len(data['rows']), len(_KO_SPIELPLAN_8))
        self.assertIn('parent_home', data['rows'][0])

    def test_set_valid_custom_ko_template(self):
        rows = _default_ko_rows()
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', {'rows': rows}, user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['is_custom'])
        self.veranstaltung.refresh_from_db()
        self.assertIsNotNone(self.veranstaltung.custom_spielplan)

    def test_set_custom_ko_template_missing_position_rejected(self):
        rows = _default_ko_rows()
        rows[0]['home'] = rows[0]['away']  # Position 8 fehlt jetzt, Position aus away dupliziert
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', {'rows': rows}, user=self.staff,
        )
        self.assertEqual(r.status_code, 400)

    def test_set_custom_ko_template_wrong_round_count_rejected(self):
        rows = _default_ko_rows()[:4]  # nur Runde 1, Runden 2-4 fehlen
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', {'rows': rows}, user=self.staff,
        )
        self.assertEqual(r.status_code, 400)

    def test_set_custom_ko_template_cycle_rejected(self):
        rows = _default_ko_rows()
        for row in rows:
            if row['number'] == 2 and row['pair'] == 1:
                row['parent_number'] = 2  # zeigt auf die eigene Runde statt eine frühere
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', {'rows': rows}, user=self.staff,
        )
        self.assertEqual(r.status_code, 400)

    def test_set_custom_ko_template_forbidden_for_unauthorized_user(self):
        other = self.make_user('other')
        rows = _default_ko_rows()
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', {'rows': rows}, user=other,
        )
        self.assertEqual(r.status_code, 403)

    def test_reset_custom_ko_template(self):
        rows = _default_ko_rows()
        self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', {'rows': rows}, user=self.staff,
        )
        r = self.delete(f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.veranstaltung.refresh_from_db()
        self.assertIsNone(self.veranstaltung.custom_spielplan)


class KOSpielplanCreationWithCustomTemplateTests(BaseAPITestCase):
    """Prüft, dass /spielplan den hinterlegten Custom-KO-Baum statt des Standardtemplates nutzt."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')
        self.liga = self.make_liga(
            'Test Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM
        )
        self.veranstaltung = self.make_veranstaltung(
            'Test Veranstaltung', liga=self.liga, ligaleiter=self.staff, groesse=8, phase=2
        )
        self.wettkampftag = self.make_wettkampftag(self.veranstaltung, tag=1)
        for i in range(8):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

        # Custom-Template: Halbfinale per Kreuz-Setzung statt Standard-Direktsetzung (Issue #65)
        rows = _default_ko_rows()
        for row in rows:
            if row['number'] == 2 and row['pair'] == 1:
                row['parent_home'], row['parent_away'] = 1, 4
            if row['number'] == 2 and row['pair'] == 2:
                row['parent_home'], row['parent_away'] = 2, 3
        r = self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template', {'rows': rows}, user=self.staff,
        )
        self.assertEqual(r.status_code, 200)

    def test_spielplan_follows_custom_ko_template(self):
        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        hf1 = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=1).first()
        self.assertEqual(hf1.bracket_parent_home.begegnung, 1)
        self.assertEqual(hf1.bracket_parent_away.begegnung, 4)
        hf2 = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=2).first()
        self.assertEqual(hf2.bracket_parent_home.begegnung, 2)
        self.assertEqual(hf2.bracket_parent_away.begegnung, 3)
