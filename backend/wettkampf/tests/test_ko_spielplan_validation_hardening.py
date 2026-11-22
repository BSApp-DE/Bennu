"""Tests für die vervollständigte Validierung des KO-Custom-Spielplans (Issue #69).

_validate_ko_spielplan_template (Issue #66) prüfte ursprünglich nur die (nr, beg)-Struktur
als Set (Duplikate kollabierten unbemerkt), die Runde-1-Positionen und die Eltern-Referenzen.
Dieses Modul deckt die nachgezogenen Lücken ab: doppelte (nr, beg)-Zeilen, home/away-Werte
ungleich 0 in Runden > 1 (sonst IndexError/500 in _create_ko_spielplan), Scheibennummern
außerhalb des gültigen Bereichs und doppelt vergebene Scheiben innerhalb einer Runde (sonst
ungefangener IntegrityError/500 beim Match.objects.create()).
"""
from tests_base import BaseAPITestCase
from wettkampf.api._constants import _KO_SPIELPLAN_8
from wettkampf.models import Liga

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


class KOSpielplanValidationHardeningTests(BaseAPITestCase):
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

    def _patch(self, rows):
        return self.patch_json(
            f'{VERANSTALTUNGEN_URL}/{self.veranstaltung.id}/spielplan-template',
            {'rows': rows},
            user=self.staff,
        )

    def test_valid_default_ko_template_still_accepted(self):
        """Regressionscheck: das legitime Standard-Template darf durch die verschärfte
        Validierung nicht fälschlich abgelehnt werden (insbesondere der abgeleitete
        Scheiben-Grenzwert)."""
        r = self._patch(_default_ko_rows())
        self.assertEqual(r.status_code, 200)

    def test_duplicate_row_rejected(self):
        rows = _default_ko_rows()
        rows.append(dict(rows[0]))  # (nr=1, beg=1) doppelt — given_pairs-Set würde das verschlucken
        r = self._patch(rows)
        self.assertEqual(r.status_code, 400)
        self.assertIn('doppelt', r.json()['detail'])

    def test_direct_home_position_in_later_round_rejected(self):
        rows = _default_ko_rows()
        for row in rows:
            if row['number'] == 2 and row['pair'] == 1:
                row['home'] = 99  # würde in _create_ko_spielplan einen IndexError auslösen
        r = self._patch(rows)
        self.assertEqual(r.status_code, 400)
        self.assertIn('home/away müssen 0 sein', r.json()['detail'])

    def test_direct_home_position_within_range_in_later_round_also_rejected(self):
        rows = _default_ko_rows()
        for row in rows:
            if row['number'] == 2 and row['pair'] == 1:
                row['home'] = 1  # gültige Position, aber umgeht die Bracket-Eltern-Logik
        r = self._patch(rows)
        self.assertEqual(r.status_code, 400)

    def test_scheibe_out_of_range_rejected(self):
        rows = _default_ko_rows()
        rows[0]['target_home'] = 999
        r = self._patch(rows)
        self.assertEqual(r.status_code, 400)
        self.assertIn('Scheibennummer', r.json()['detail'])

    def test_scheibe_negative_rejected(self):
        rows = _default_ko_rows()
        rows[0]['target_home'] = -1
        r = self._patch(rows)
        self.assertEqual(r.status_code, 400)

    def test_duplicate_scheibe_within_round_rejected(self):
        rows = _default_ko_rows()
        for row in rows:
            if row['number'] == 1 and row['pair'] == 2:
                row['target_home'] = 1  # kollidiert mit Begegnung 1 (Scheibe 1) in Runde 1
        r = self._patch(rows)
        self.assertEqual(r.status_code, 400)
        self.assertIn('nur einmal vorkommen', r.json()['detail'])
