from django.core.management import call_command

from tests_base import BaseAPITestCase
from wettkampf.models import DruckVorlage


class RueckennummernMannschaftsnameVorlageTests(BaseAPITestCase):
    """Issue #149: Standardvorlage druckt Mannschaftsname statt Vereinsname."""

    def _felder(self):
        v = DruckVorlage.objects.get(dokument_typ='rueckennummern', ist_standard=True)
        return [f for seite in v.template_json['schemas'] for f in seite]

    def test_neue_standardvorlage_nutzt_mannschaft_name(self):
        call_command('seed_druckvorlagen')
        inhalte = [f.get('content') for f in self._felder()]
        self.assertIn('{mannschaft_name}', inhalte)
        self.assertNotIn('{verein_name}', inhalte)

    def test_bestehende_standardvorlage_wird_migriert_idempotent(self):
        call_command('seed_druckvorlagen')
        v = DruckVorlage.objects.get(dokument_typ='rueckennummern', ist_standard=True)
        for seite in v.template_json['schemas']:
            for f in seite:
                if f.get('content') == '{mannschaft_name}':
                    f['name'], f['content'] = 'verein_name', '{verein_name}'
        v.save()
        call_command('seed_druckvorlagen')
        call_command('seed_druckvorlagen')
        inhalte = [f.get('content') for f in self._felder()]
        self.assertIn('{mannschaft_name}', inhalte)
        self.assertNotIn('{verein_name}', inhalte)
