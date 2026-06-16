"""Tests für seed_ko_testdata Management-Command."""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings

from vereinsverwaltung.models import Region, Verein
from wettkampf.models import Disziplin, Liga, Match, Mannschaft, Veranstaltung, Wettkampftag

User = get_user_model()


def _create_vereine(n):
    region = Region.objects.create(region_name='Seed-Region', region_kuerzel='SR', region_typ='Landesverband')
    Disziplin.objects.get_or_create(name='Recurve')
    for i in range(n):
        Verein.objects.create(name=f'Seed-Verein-{i+1}', identifier=f'sv{i+1}', region=region)


@override_settings(DEBUG=True)
class SeedKoTestdataTests(TestCase):
    def _run(self, **kwargs):
        out = StringIO()
        call_command('seed_ko_testdata', stdout=out, **kwargs)
        return out.getvalue()

    def test_creates_4er_liga_with_3_seasons(self):
        _create_vereine(4)
        self._run()
        self.assertTrue(Liga.objects.filter(name='KO-Test-Liga').exists())
        self.assertEqual(Veranstaltung.objects.filter(liga__name='KO-Test-Liga').count(), 3)

    def test_creates_laufend_and_abgeschlossen_seasons(self):
        _create_vereine(4)
        self._run()
        qs = Veranstaltung.objects.filter(liga__name='KO-Test-Liga').order_by('sportjahr')
        phases = list(qs.values_list('sportjahr', 'phase'))
        self.assertEqual(phases, [
            (2023, Veranstaltung.Phase.ABGESCHLOSSEN),
            (2024, Veranstaltung.Phase.ABGESCHLOSSEN),
            (2025, Veranstaltung.Phase.LAUFEND),
        ])

    def test_abgeschlossene_saison_has_full_results(self):
        _create_vereine(4)
        self._run()
        v = Veranstaltung.objects.get(liga__name='KO-Test-Liga', sportjahr=2023)
        wtag = Wettkampftag.objects.get(veranstaltung=v)
        # Alle 8 Match-Zeilen sollten Ergebnisse haben (matchpunkte gesetzt)
        matches = Match.objects.filter(wettkampftag=wtag)
        self.assertEqual(matches.count(), 8)
        self.assertTrue(all(m.matchpunkte is not None for m in matches))

    def test_laufend_saison_has_partial_results(self):
        _create_vereine(4)
        self._run()
        v = Veranstaltung.objects.get(liga__name='KO-Test-Liga', sportjahr=2025)
        wtag = Wettkampftag.objects.get(veranstaltung=v)
        # Nur R1/Beg1 hat Satzpunkte (5:5), Rest leer
        matches = Match.objects.filter(wettkampftag=wtag, nr=1, begegnung=1)
        self.assertTrue(all(m.satzpunkte == 5 for m in matches))

    def test_creates_8er_liga_when_enough_vereine(self):
        _create_vereine(8)
        self._run()
        self.assertTrue(Liga.objects.filter(name='KO-Test-Liga-8').exists())
        self.assertEqual(Veranstaltung.objects.filter(liga__name='KO-Test-Liga-8').count(), 3)
        # Laufende Saison: 16 Matches (8 Begegnungen × 2 Seiten)
        v = Veranstaltung.objects.get(liga__name='KO-Test-Liga-8', sportjahr=2025)
        wtag = Wettkampftag.objects.get(veranstaltung=v)
        self.assertEqual(Match.objects.filter(wettkampftag=wtag).count(), 16)

    def test_skips_8er_liga_when_too_few_vereine(self):
        _create_vereine(4)
        output = self._run()
        self.assertFalse(Liga.objects.filter(name='KO-Test-Liga-8').exists())
        self.assertIn('übersprungen', output)

    def test_idempotent_4er(self):
        _create_vereine(4)
        self._run()
        self._run()
        self.assertEqual(Liga.objects.filter(name='KO-Test-Liga').count(), 1)
        self.assertEqual(Veranstaltung.objects.filter(liga__name='KO-Test-Liga').count(), 3)

    def test_idempotent_8er(self):
        _create_vereine(8)
        self._run()
        self._run()
        self.assertEqual(Liga.objects.filter(name='KO-Test-Liga-8').count(), 1)
        self.assertEqual(Veranstaltung.objects.filter(liga__name='KO-Test-Liga-8').count(), 3)

    def test_errors_when_too_few_vereine(self):
        _create_vereine(2)
        out = StringIO()
        call_command('seed_ko_testdata', stdout=out)
        self.assertIn('Mindestens 4', out.getvalue())
        self.assertFalse(Liga.objects.filter(name='KO-Test-Liga').exists())

    @override_settings(DEBUG=False)
    def test_raises_in_non_debug(self):
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command('seed_ko_testdata', stdout=StringIO())
