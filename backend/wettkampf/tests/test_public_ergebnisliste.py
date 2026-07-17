"""Tests für die öffentliche Ergebnisliste-Merge-Daten-Endpoints (Issue #80, WP7)."""
import json

from tests_base import BaseAPITestCase
from wettkampf.models import DruckVorlage, Match, Passe, Mannschaftsmitglied, Veranstaltung


class ErgebnislisteDruckdatenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga(name='Testliga')
        self.veranstaltung = self.make_veranstaltung(
            liga=self.liga, ligaleiter=self.staff, sportjahr=2025, phase=Veranstaltung.Phase.LAUFEND,
        )
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)

        self.verein_a = self.make_verein(name='Aachener SV')
        self.verein_b = self.make_verein(name='Bonner BSV')
        self.mann_a = self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung, sportjahr=2025)
        self.mann_b = self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, sportjahr=2025,
                                           nummer=2)

        vm_a = self.make_mitglied(verein=self.verein_a, vorname='Anna', nachname='Adler')
        vm_b = self.make_mitglied(verein=self.verein_b, vorname='Bert', nachname='Berger')
        self.mm_a = Mannschaftsmitglied.objects.create(mannschaft=self.mann_a, vereinsmitglied=vm_a, rueckennummer=1)
        self.mm_b = Mannschaftsmitglied.objects.create(mannschaft=self.mann_b, vereinsmitglied=vm_b, rueckennummer=1)

        self.match_a = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_a, scheibennummer=1,
            satzpunkte=3, matchpunkte=2,
        )
        self.match_b = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1, mannschaft=self.mann_b, scheibennummer=2,
            satzpunkte=1, matchpunkte=0,
        )
        for lfd_nr in range(1, 4):
            Passe.objects.create(match=self.match_a, mannschaftsmitglied=self.mm_a, lfd_nr=lfd_nr, ringzahl_pfeil1=9,
                                 ringzahl_pfeil2=9)
            Passe.objects.create(match=self.match_b, mannschaftsmitglied=self.mm_b, lfd_nr=lfd_nr, ringzahl_pfeil1=8,
                                 ringzahl_pfeil2=8)

    def test_ergebnisliste_druckdaten_no_auth_required(self):
        r = self.client.get(f'/api/public/wettkampftage/{self.wtag.id}/druckdaten/ergebnisliste')
        self.assertEqual(r.status_code, 200)

    def test_ergebnisliste_druckdaten_one_record(self):
        r = self.client.get(f'/api/public/wettkampftage/{self.wtag.id}/druckdaten/ergebnisliste')
        data = r.json()
        self.assertEqual(len(data), 1)
        seite = data[0]
        for key in (
                'liga_name', 'wettkampftag_tag', 'sportjahr', 'sportjahr_ende',
                'round1_nr', 'round1_tabelle', 'standings_tabelle',
        ):
            self.assertIn(key, seite)
        self.assertEqual(seite['liga_name'], 'Testliga')
        self.assertEqual(seite['sportjahr_ende'], 2026)

    def test_ergebnisliste_druckdaten_runden_zeile(self):
        r = self.client.get(f'/api/public/wettkampftage/{self.wtag.id}/druckdaten/ergebnisliste')
        seite = r.json()[0]
        self.assertEqual(seite['round1_nr'], '1')
        rows = json.loads(seite['round1_tabelle'])
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row[0], 'Aachener SV 1')
        self.assertEqual(row[6], 'Bonner BSV 2')
        self.assertEqual(row[12], '3 : 1')
        self.assertEqual(row[13], '2 : 0')

    def test_ergebnisliste_druckdaten_unbenutzte_runden_slots_sind_leer(self):
        r = self.client.get(f'/api/public/wettkampftage/{self.wtag.id}/druckdaten/ergebnisliste')
        seite = r.json()[0]
        self.assertEqual(seite['round2_nr'], '')
        self.assertEqual(json.loads(seite['round2_tabelle']), [])
        self.assertEqual(seite['round7_nr'], '')

    def test_ergebnisliste_druckdaten_standings_zeile(self):
        r = self.client.get(f'/api/public/wettkampftage/{self.wtag.id}/druckdaten/ergebnisliste')
        rows = json.loads(r.json()[0]['standings_tabelle'])
        self.assertEqual(len(rows), 2)
        namen = [row[1] for row in rows]
        self.assertEqual(set(namen), {'Aachener SV 1', 'Bonner BSV 2'})

    def test_ergebnisliste_druckdaten_404_wenn_geplant(self):
        self.veranstaltung.phase = Veranstaltung.Phase.GEPLANT
        self.veranstaltung.save()
        r = self.client.get(f'/api/public/wettkampftage/{self.wtag.id}/druckdaten/ergebnisliste')
        self.assertEqual(r.status_code, 404)

    def test_ergebnisliste_druckdaten_200_wenn_abgeschlossen(self):
        self.veranstaltung.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.veranstaltung.save()
        r = self.client.get(f'/api/public/wettkampftage/{self.wtag.id}/druckdaten/ergebnisliste')
        self.assertEqual(r.status_code, 200)

    def test_ergebnisliste_standard_vorlage_no_auth_required(self):
        DruckVorlage.objects.create(
            dokument_typ='ergebnisliste', ist_standard=True,
            sichtbarkeit=DruckVorlage.Sichtbarkeit.OEFFENTLICH,
            name='Standard-ergebnisliste', template_json={'basePdf': 'BLANK_PDF', 'schemas': [[]]},
        )
        r = self.client.get('/api/public/druckvorlagen/ergebnisliste/standard')
        self.assertEqual(r.status_code, 200)
        self.assertIn('basePdf', r.json())
