"""Titel getrennt vom Text, Saison als 2026/27, Mannschaftsnummer 1 weglassen (Anmerkungen zum Prompt)."""
import datetime
from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase

from kiassistent.ausgabe import TITEL_MAX, bereinige_titel, trenne_kopf, verarbeite_antwort
from kiassistent.client import ChatErgebnis
from kiassistent.prompt import SYSTEM_PROMPT, baue_prompt, mannschaft_name, saison_label
from kiassistent.tests.helpers import ki_settings
from kiassistent.tests.test_api import URL, KiApiBase
from tests_base import BaseAPITestCase
from wettkampf.models import Match, Veranstaltung


class SaisonUndNummerFunktionen(SimpleTestCase):

    def test_saison_label_geht_ueber_zwei_jahre(self):
        self.assertEqual(saison_label(2026), '2026/27')
        self.assertEqual(saison_label(2025), '2025/26')
        self.assertEqual(saison_label(2099), '2099/00')
        self.assertEqual(saison_label(2008), '2008/09')

    def test_nummer_eins_entfaellt_ab_zwei_bleibt_sie(self):
        self.assertEqual(mannschaft_name('SGi Ditzingen 1'), 'SGi Ditzingen')
        self.assertEqual(mannschaft_name('SGi Ditzingen 2'), 'SGi Ditzingen 2')
        self.assertEqual(mannschaft_name('SGi Ditzingen 11'), 'SGi Ditzingen 11')
        self.assertEqual(mannschaft_name('SGi Ditzingen 21'), 'SGi Ditzingen 21')
        self.assertEqual(mannschaft_name('BSC 1847 Laupheim 1'), 'BSC 1847 Laupheim')
        self.assertEqual(mannschaft_name(None), '')
        self.assertEqual(mannschaft_name('Einzelverein'), 'Einzelverein')

    def test_system_prompt_enthaelt_die_regeln(self):
        self.assertIn('zwei Kalenderjahre', SYSTEM_PROMPT)
        self.assertIn('2026/27', SYSTEM_PROMPT)
        self.assertIn('die Nummer 1 wird nicht genannt', SYSTEM_PROMPT)
        self.assertIn('Erst ab der Nummer 2', SYSTEM_PROMPT)
        self.assertIn('`TITEL: `', SYSTEM_PROMPT)
        self.assertIn('enthält die Überschrift nicht noch einmal', SYSTEM_PROMPT)


class PromptNeueAnforderungen(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.liga = self.make_liga('Württembergliga')
        self.va = self.make_veranstaltung('VA 2026', liga=self.liga, sportjahr=2026, phase=2)
        self.tag1 = self.make_wettkampftag(self.va, tag=1)
        self.tag2 = self.make_wettkampftag(self.va, tag=2)
        self.v_a = self.make_verein('SGi Ditzingen')
        self.v_b = self.make_verein('BWT Kirchentellinsfurt')
        self.m_a = self.make_mannschaft(self.v_a, self.va, sportjahr=2026, nummer=2)
        self.m_b = self.make_mannschaft(self.v_b, self.va, sportjahr=2026, nummer=1)
        Match.objects.create(wettkampftag=self.tag1, nr=1, begegnung=1, mannschaft=self.m_a,
                             scheibennummer=1, satzpunkte=6, matchpunkte=2)
        Match.objects.create(wettkampftag=self.tag1, nr=1, begegnung=1, mannschaft=self.m_b,
                             scheibennummer=2, satzpunkte=2, matchpunkte=0)

    def user_text(self, wettkampftag='tag1', **kw):
        args = dict(liga=self.liga, veranstaltung=self.va,
                    wettkampftag=self.tag1 if wettkampftag == 'tag1' else wettkampftag,
                    stil='lebendig', umfang='mittel', hinweise=None, archiv=False,
                    stilbeispiele=False, reasoning='')
        args.update(kw)
        return baue_prompt(**args).messages[1]['content']

    def test_saison_wird_als_zwei_jahre_angegeben(self):
        text = self.user_text()
        self.assertIn('Saison: 2026/27', text)
        self.assertNotIn('Sportjahr', text)
        self.assertNotRegex(text, r'Saison:? 2026(?!/)')
        self.assertIn('zur Saison 2026/27', self.user_text(wettkampftag=None))

    def test_archiv_nennt_die_saison_mit_beiden_jahren(self):
        alt = Veranstaltung.objects.create(
            name='VA 2025', sportjahr=2025, liga=self.liga, phase=3,
            meldedeadline=datetime.date(2025, 6, 1), groesse=4,
        )
        self.make_mannschaft(self.v_a, alt, sportjahr=2025, nummer=9)
        text = self.user_text(archiv=True)
        self.assertIn('Abschlusstabelle Saison 2025/26', text)
        self.assertNotIn('Sportjahr', text)

    def test_nummer_eins_wird_in_tabelle_und_ergebnissen_weggelassen(self):
        text = self.user_text()
        # Mannschaft „BWT Kirchentellinsfurt“ hat die Nummer 1 → ohne Nummer
        self.assertIn('BWT Kirchentellinsfurt –', text)
        self.assertIn('– BWT Kirchentellinsfurt ', text)
        self.assertNotIn('BWT Kirchentellinsfurt 1', text)
        # Nummer 2 bleibt Teil des Namens
        self.assertIn('SGi Ditzingen 2', text)

    def test_zweite_mannschaft_desselben_vereins_behaelt_ihre_nummer(self):
        self.make_mannschaft(self.v_b, self.va, sportjahr=2026, nummer=3)
        text = self.user_text()
        self.assertIn('BWT Kirchentellinsfurt 3', text)
        self.assertNotIn('BWT Kirchentellinsfurt 1', text)


class AusgabeKopfTests(SimpleTestCase):

    def test_titel_und_teaser_zeilen_werden_abgetrennt(self):
        titel, teaser, artikel = trenne_kopf(
            'TITEL: Spannender Auftakt in Ditzingen\nTEASER: Zwei Teams an der Spitze.\n\nErster Absatz.'
        )
        self.assertEqual(titel, 'Spannender Auftakt in Ditzingen')
        self.assertEqual(teaser, 'Zwei Teams an der Spitze.')
        self.assertEqual(artikel, 'Erster Absatz.')

    def test_reihenfolge_egal_und_ueberschrift_als_alias(self):
        titel, teaser, artikel = trenne_kopf('Teaser: T\nÜberschrift: U\n\nText')
        self.assertEqual((titel, teaser, artikel), ('U', 'T', 'Text'))

    def test_kopf_ohne_leerzeile_vor_dem_artikel(self):
        titel, teaser, artikel = trenne_kopf('TITEL: T\nTEASER: Anreiz\n## Zwischen\n\nText')
        self.assertEqual((titel, teaser), ('T', 'Anreiz'))
        self.assertTrue(artikel.startswith('## Zwischen'))

    def test_folgezeilen_gehoeren_zum_kopfwert(self):
        titel, teaser, artikel = trenne_kopf('TITEL: T\nTEASER: Erste Zeile\nzweite Zeile\n\nText')
        self.assertEqual(teaser, 'Erste Zeile zweite Zeile')
        self.assertEqual(artikel, 'Text')

    def test_ohne_kopfzeilen_bleibt_alles_artikel(self):
        self.assertEqual(trenne_kopf('## Titel\n\nText'), ('', '', '## Titel\n\nText'))

    def test_titel_wird_zu_klartext_und_gekuerzt(self):
        self.assertEqual(bereinige_titel('**Spannend**: „Auftakt“ <b>heute</b>'), 'Spannend: „Auftakt“ heute')
        lang = bereinige_titel('wort ' * 100)
        self.assertLessEqual(len(lang), TITEL_MAX)
        self.assertFalse(lang.endswith(' '))
        self.assertEqual(bereinige_titel(''), '')

    def test_verarbeite_antwort_liefert_titel_text_ohne_ueberschrift_und_teaser(self):
        html, teaser, titel = verarbeite_antwort(
            'TITEL: Spannender Auftakt\nTEASER: Kurzer Anreiz.\n\nEin **starker** Tag.\n\n## Ausblick\n\nWeiter.'
        )
        self.assertEqual((titel, teaser), ('Spannender Auftakt', 'Kurzer Anreiz.'))
        self.assertIn('<strong>starker</strong>', html)
        self.assertIn('<h2>Ausblick</h2>', html)  # Zwischenüberschrift bleibt im Text
        self.assertNotIn('Spannender Auftakt', html)
        self.assertNotIn('TITEL', html)

    def test_fallback_erste_ueberschrift_wird_titel_und_aus_dem_text_entfernt(self):
        html, teaser, titel = verarbeite_antwort('TEASER: T\n\n# Große Überschrift\n\nText.')
        self.assertEqual(titel, 'Große Überschrift')
        self.assertNotIn('Große Überschrift', html)
        self.assertIn('Text.', html)
        html, _, titel = verarbeite_antwort('## Nur Markdown-Überschrift\n\nText.')
        self.assertEqual(titel, 'Nur Markdown-Überschrift')
        self.assertNotIn('Überschrift', html)

    def test_im_artikel_wiederholter_titel_wird_entfernt(self):
        html, _, titel = verarbeite_antwort('TITEL: Mein Titel\n\n## Mein Titel\n\nText.')
        self.assertEqual(titel, 'Mein Titel')
        self.assertNotIn('Mein Titel', html)

    def test_abweichende_erste_ueberschrift_bleibt_zwischenueberschrift(self):
        html, _, titel = verarbeite_antwort('TITEL: Titel\n\n## Etwas anderes\n\nText.')
        self.assertEqual(titel, 'Titel')
        self.assertIn('<h2>Etwas anderes</h2>', html)

    def test_ohne_titel_und_ueberschrift_ist_der_titel_leer(self):
        html, _, titel = verarbeite_antwort('TEASER: T\n\nNur Text ohne Überschrift.')
        self.assertEqual(titel, '')
        self.assertIn('Nur Text ohne Überschrift.', html)

    def test_nur_titel_ohne_artikel_ist_fehler(self):
        with self.assertRaises(ValueError):
            verarbeite_antwort('TITEL: Nur Titel\nTEASER: Nur Teaser')


@ki_settings()
class ApiTitelTests(KiApiBase):

    def setUp(self):
        super().setUp()
        cache.clear()
        patcher = mock.patch('kiassistent.api.chat_completion')
        self.chat = patcher.start()
        self.addCleanup(patcher.stop)

    def test_antwort_enthaelt_titel_und_text_ohne_ueberschrift(self):
        self.chat.return_value = ChatErgebnis(
            text='TITEL: Spannender Auftakt\nTEASER: Anreiz.\n\nErster **Absatz**.', input_tokens=10,
            output_tokens=5,
        )
        r = self.post(self.leiter_a)
        self.assertEqual(r.status_code, 200, r.content)
        data = r.json()
        self.assertEqual(data['title'], 'Spannender Auftakt')
        self.assertEqual(data['teaser'], 'Anreiz.')
        self.assertEqual(data['text_html'], '<p>Erster <strong>Absatz</strong>.</p>')

    def test_titel_ist_leer_wenn_die_ki_keinen_liefert(self):
        self.chat.return_value = ChatErgebnis(text='Nur Text.', input_tokens=1, output_tokens=1)
        data = self.post(self.admin).json()
        self.assertEqual(data['title'], '')
        self.assertIn('Nur Text.', data['text_html'])

    def test_titel_wird_bereinigt_und_ueberlange_titel_gekuerzt(self):
        self.chat.return_value = ChatErgebnis(
            text='TITEL: <script>alert(1)</script>**' + 'Wort ' * 80 + '**\n\nText.', input_tokens=1, output_tokens=1,
        )
        titel = self.post(self.admin).json()['title']
        self.assertNotIn('<', titel)
        self.assertNotIn('alert', titel)
        self.assertLessEqual(len(titel), TITEL_MAX)

    def test_prompt_an_den_client_nennt_saison_und_titelformat(self):
        self.chat.return_value = ChatErgebnis(text='TITEL: T\n\nText.', input_tokens=1, output_tokens=1)
        self.post(self.leiter_a)
        messages = self.chat.call_args.args[1]
        self.assertIn('`TITEL: `', messages[0]['content'])
        self.assertIn('Saison: 2026/27', messages[1]['content'])
