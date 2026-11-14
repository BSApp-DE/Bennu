from django.test import SimpleTestCase

from kiassistent.ausgabe import (
    TEASER_MAX, bereinige_teaser, markdown_zu_html, trenne_teaser, verarbeite_antwort,
)


class TeaserTests(SimpleTestCase):

    def test_teaser_zeile_wird_abgetrennt(self):
        teaser, artikel = trenne_teaser('TEASER: Zwei Teams an der Spitze.\n\n## Titel\n\nText')
        self.assertEqual(teaser, 'Zwei Teams an der Spitze.')
        self.assertTrue(artikel.strip().startswith('## Titel'))
        self.assertNotIn('TEASER', artikel)

    def test_teaser_mit_folgezeile_und_gross_klein(self):
        teaser, artikel = trenne_teaser('Teaser:  Erste Zeile\nzweite Zeile\n\nArtikeltext')
        self.assertEqual(teaser, 'Erste Zeile zweite Zeile')
        self.assertEqual(artikel.strip(), 'Artikeltext')

    def test_fehlender_teaser_gibt_leeren_teaser_und_ganzen_artikel(self):
        teaser, artikel = trenne_teaser('## Titel\n\nText')
        self.assertEqual(teaser, '')
        self.assertEqual(artikel, '## Titel\n\nText')

    def test_codezaun_wird_entfernt(self):
        teaser, artikel = trenne_teaser('```markdown\nTEASER: T\n\nText\n```')
        self.assertEqual(teaser, 'T')
        self.assertEqual(artikel.strip(), 'Text')

    def test_teaser_ist_klartext(self):
        self.assertEqual(
            bereinige_teaser('**Fett** und [Link](http://x.de) <b>Tag</b> &amp; `Code`  \n mehr'),
            'Fett und Link Tag & Code mehr',
        )

    def test_zu_langer_teaser_wird_an_wortgrenze_gekuerzt(self):
        teaser = bereinige_teaser('wort ' * 100)
        self.assertLessEqual(len(teaser), TEASER_MAX)
        self.assertTrue(teaser.endswith('…'))
        self.assertNotIn('wor…', teaser)

    def test_leerer_teaser(self):
        self.assertEqual(bereinige_teaser(''), '')
        self.assertEqual(bereinige_teaser(None), '')


class MarkdownTests(SimpleTestCase):

    def test_erlaubte_struktur(self):
        html = markdown_zu_html('## Titel\n\nAbsatz mit **fett** und *kursiv*.\n\n- a\n- b\n\n1. x\n2. y')
        for erwartet in ('<h2>Titel</h2>', '<strong>fett</strong>', '<em>kursiv</em>',
                         '<ul>', '<li>a</li>', '<ol>'):
            self.assertIn(erwartet, html)

    def test_h1_wird_h2_und_tiefe_ueberschriften_h3(self):
        html = markdown_zu_html('# Gross\n\n#### Klein')
        self.assertIn('<h2>Gross</h2>', html)
        self.assertIn('<h3>Klein</h3>', html)
        self.assertNotIn('<h1', html)
        self.assertNotIn('<h4', html)

    def test_roh_html_script_und_ereignisattribute_fliegen_raus(self):
        html = markdown_zu_html('Text <script>alert(1)</script> <img src=x onerror=alert(2)> '
                                '<b onclick="x()">fett</b>\n\n<iframe src="http://evil"></iframe>')
        for verboten in ('<script', 'alert(1)', 'onerror', 'onclick', '<iframe', '<img', '<b '):
            self.assertNotIn(verboten, html)

    def test_links_bilder_tabellen_code_werden_zu_text(self):
        html = markdown_zu_html('[Klick](javascript:alert(1)) ![Bild](http://x/y.png)\n\n'
                                '| a | b |\n|---|---|\n| 1 | 2 |\n\n```\ncode\n```')
        for verboten in ('<a', 'href', 'javascript', '<img', 'http://x', '<table', '<pre', '<code'):
            self.assertNotIn(verboten, html)
        self.assertIn('Klick', html)

    def test_keine_attribute(self):
        self.assertNotIn(' ', markdown_zu_html('## T\n\nText').split('>')[0])

    def test_verarbeite_antwort(self):
        html, teaser, titel = verarbeite_antwort('TEASER: Kurzer Anreiz.\n\n## Titel\n\nText.')
        self.assertEqual(teaser, 'Kurzer Anreiz.')
        self.assertEqual(titel, 'Titel')  # Überschrift → Titelfeld, nicht in den Text
        self.assertNotIn('Titel', html)
        self.assertIn('Text.', html)
        self.assertNotIn('Anreiz', html)

    def test_leerer_artikel_ist_fehler(self):
        for leer in ('', '   \n  ', 'TEASER: Nur Teaser', '```\n```', '<script>x</script>'):
            with self.subTest(leer), self.assertRaises(ValueError):
                verarbeite_antwort(leer)
