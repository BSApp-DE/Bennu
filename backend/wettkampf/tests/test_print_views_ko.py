"""Tests für KO-spezifische Schusszettel-Merge-Daten (Issue #81, WP8): Platzhalter
"Sieger aus Runde X, Begegnung Y" für leere Bracket-Slots und Stechen-Hinweis bei
ausstehendem Stechen. Ersetzt die alten Tests gegen `print_views.build_schusszettel`
(entfernt, migriert auf `_schusszettel_druckdaten`, PDFme-Vorlagen-Engine)."""
from tests_base import BaseAPITestCase
from wettkampf.api.druckvorlage import _schusszettel_druckdaten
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
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)

    def _alle_haelften(self) -> list[dict]:
        """Flache Liste aller Zettel-Hälften (erste_/zweite_-Präfix entfernt) über alle Seiten."""
        haelften = []
        for seite in _schusszettel_druckdaten(self.wettkampftag):
            for prefix in ('erste_', 'zweite_'):
                haelften.append({k[len(prefix):]: v for k, v in seite.items() if k.startswith(prefix)})
        return haelften

    def test_empty_bracket_slot_shows_winner_placeholder(self):
        haelften = self._alle_haelften()
        # Finale (Runde 2) hat leere Mannschaftsslots, deren Parents aus Runde 1, Begegnung 1/2 kommen
        namen = [h['heim_name'] for h in haelften] + [h['gast_name'] for h in haelften]
        self.assertTrue(any('Sieger aus Runde 1, Begegnung' in n for n in namen))

    def test_stechen_ausstehend_highlighted(self):
        # Runde 1, Begegnung 1: 5:5-Satzgleichstand ohne Stechen-Ergebnis
        for m in Match.objects.filter(wettkampftag=self.wettkampftag, nr=1, begegnung=1):
            m.satzpunkte = 5
            m.save()

        haelften = self._alle_haelften()
        hinweise = [h['stechen_hinweis'] for h in haelften if h['stechen_hinweis']]
        self.assertTrue(hinweise)
        self.assertIn('Stechen ausstehend bei 5:5-Satzgleichstand', hinweise[0])

    def test_no_stechen_hint_when_not_pending(self):
        haelften = self._alle_haelften()
        self.assertTrue(all(h['stechen_hinweis'] == '' for h in haelften))


class SchusszettelPairingTests(BaseAPITestCase):
    """Paarungslogik: zwei Zettel-Hälften (Heim+Gast derselben Begegnung) auf einer Seite."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff, sportjahr=2025)
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025,
                                           nummer=2)
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_a, scheibennummer=1)
        Match.objects.create(wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_b, scheibennummer=2)

    def test_one_begegnung_gives_one_page_both_haelften_populated(self):
        data = _schusszettel_druckdaten(self.wtag)
        self.assertEqual(len(data), 1)
        seite = data[0]
        self.assertEqual(seite['erste_heim_name'], 'Aachener SV 1')
        self.assertEqual(seite['erste_gast_name'], 'Bonner BSV 2')
        self.assertEqual(seite['erste_scheibennummer'], '1')
        self.assertEqual(seite['zweite_scheibennummer'], '2')
        self.assertEqual(seite['zweite_heim_name'], 'Aachener SV 1')

    def test_leere_haelfte_wenn_keine_begegnungen(self):
        Match.objects.filter(wettkampftag=self.wtag).delete()
        data = _schusszettel_druckdaten(self.wtag)
        self.assertEqual(data, [])
