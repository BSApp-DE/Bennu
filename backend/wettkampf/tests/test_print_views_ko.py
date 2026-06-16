"""Tests für KO-spezifische Schusszettel-Erweiterungen (Issue #9):
Platzhalter "Sieger aus Runde X, Begegnung Y" für leere Bracket-Slots
und Hervorhebung bei ausstehendem Stechen."""
from unittest.mock import patch

from tests_base import BaseAPITestCase
from wettkampf import print_views
from wettkampf.models import Liga, Match, Veranstaltung


class SchusszettelKOPlaceholderTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')
        self.liga = self.make_liga(
            'Test Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM
        )
        self.veranstaltung = self.make_veranstaltung(
            'Test Veranstaltung', liga=self.liga, ligaleiter=self.staff, groesse=4, phase=Veranstaltung.Phase.LAUFEND
        )
        self.wettkampftag = self.make_wettkampftag(self.veranstaltung, tag=1)

        for i in range(4):
            v = self.make_verein(f'Verein {i+1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def _render_html(self) -> str:
        captured = {}
        real_render = print_views.render_to_string

        def fake_render(template_name, context):
            html = real_render(template_name, context)
            captured['html'] = html
            return html

        with patch('wettkampf.print_views.HTML') as mock_html:
            mock_html.return_value.write_pdf.return_value = b'%PDF-1.4'
            with patch('wettkampf.print_views.render_to_string', side_effect=fake_render):
                print_views.build_schusszettel(self.wettkampftag, base_url='http://test')
        return captured['html']

    def test_empty_bracket_slot_shows_winner_placeholder(self):
        html = self._render_html()
        # Finale (Runde 2) hat leere Mannschaftsslots, deren Parents aus Runde 1, Begegnung 1/2 kommen
        self.assertIn('Sieger aus Runde 1, Begegnung', html)

    def test_stechen_ausstehend_highlighted(self):
        # Runde 1, Begegnung 1: 5:5-Satzgleichstand ohne Stechen-Ergebnis
        for m in Match.objects.filter(wettkampftag=self.wettkampftag, nr=1, begegnung=1):
            m.satzpunkte = 5
            m.save()

        html = self._render_html()
        self.assertIn('sz-box stechen-pending', html)
        self.assertIn('Stechen ausstehend bei 5:5-Satzgleichstand', html)

    def test_no_stechen_hint_when_not_pending(self):
        html = self._render_html()
        self.assertNotIn('sz-box stechen-pending', html)
        self.assertNotIn('Stechen ausstehend bei 5:5-Satzgleichstand', html)
