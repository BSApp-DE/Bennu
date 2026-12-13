import copy

from django.core.management import call_command

from tests_base import BaseAPITestCase
from wettkampf.management.commands import seed_druckvorlagen as seed
from wettkampf.models import DruckVorlage


class SchusszettelErgebnistabelleVorlageTests(BaseAPITestCase):
    """Umbruch-Fix: lange Mannschaftsnamen sprengten die Mini-Ergebnistabelle (31 statt 28 Seiten)."""

    def _vorlage(self):
        return DruckVorlage.objects.get(dokument_typ='schusszettel', ist_standard=True)

    def _tabellen(self, vorlage):
        return [
            f
            for seite in vorlage.template_json['schemas']
            for f in seite
            if f['name'].endswith('score_summary_tabelle')
        ]

    def _setze_alten_stand(self, vorlage):
        for t in self._tabellen(vorlage):
            t['headWidthPercentages'] = list(seed._SCORE_TABLE_OLD_HEAD_PCT)
            t['position']['x'] = 105
            t['width'] = 93
        vorlage.save()

    def test_neue_standardvorlage_hat_breite_namensspalte(self):
        call_command('seed_druckvorlagen')
        tabellen = self._tabellen(self._vorlage())
        self.assertEqual(len(tabellen), 2)
        for t in tabellen:
            self.assertEqual(t['headWidthPercentages'], seed._SCORE_TABLE_HEAD_PCT)
            self.assertEqual(t['width'], seed._SCORE_TABLE_W)
            # Namensspalte (mm) größer als vorher (28 % von 93 mm)
            self.assertGreater(t['width'] * t['headWidthPercentages'][0] / 100, 0.28 * 93)

    def test_unveraenderte_alte_vorlage_wird_migriert_idempotent(self):
        call_command('seed_druckvorlagen')
        v = self._vorlage()
        self._setze_alten_stand(v)
        call_command('seed_druckvorlagen')
        nach_erstem = copy.deepcopy(self._vorlage().template_json)
        call_command('seed_druckvorlagen')
        self.assertEqual(self._vorlage().template_json, nach_erstem)
        for t in self._tabellen(self._vorlage()):
            self.assertEqual(t['headWidthPercentages'], seed._SCORE_TABLE_HEAD_PCT)
            self.assertEqual(t['width'], seed._SCORE_TABLE_W)
            self.assertEqual(t['position']['x'], seed._SCHUSSZETTEL_BOX_X + seed._SCORE_TABLE_DX)

    def test_angepasste_vorlage_bleibt_unangetastet(self):
        call_command('seed_druckvorlagen')
        v = self._vorlage()
        self._setze_alten_stand(v)
        for t in self._tabellen(v):
            t['headWidthPercentages'] = [30, 9, 9, 9, 9, 9, 12.5, 12.5]  # vom Ligaleiter geändert
        v.save()
        vorher = copy.deepcopy(self._vorlage().template_json)
        call_command('seed_druckvorlagen')
        self.assertEqual(self._vorlage().template_json, vorher)
