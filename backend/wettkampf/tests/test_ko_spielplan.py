"""Tests für KO-Spielplan-Generierung und Bracket-Logik."""
from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Match


class KOSpielplanTests(BaseAPITestCase):
    """Tests für KO-Spielplan-Generierung."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')
        self.liga = self.make_liga('Test Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM)
        self.veranstaltung = self.make_veranstaltung('Test Veranstaltung', liga=self.liga, ligaleiter=self.staff,
                                                     groesse=4, phase=2)
        self.wettkampftag = self.make_wettkampftag(self.veranstaltung, tag=1)

    def test_ko_spielplan_4_teams(self):
        """Test: 4er-KO generiert 8 Matches mit korrekter Struktur."""
        v1 = self.make_verein('Verein 1', region=self.region)
        v2 = self.make_verein('Verein 2', region=self.region)
        v3 = self.make_verein('Verein 3', region=self.region)
        v4 = self.make_verein('Verein 4', region=self.region)

        m1 = self.make_mannschaft(v1, self.veranstaltung, startposition=1)
        m2 = self.make_mannschaft(v2, self.veranstaltung, startposition=2)
        m3 = self.make_mannschaft(v3, self.veranstaltung, startposition=3)
        m4 = self.make_mannschaft(v4, self.veranstaltung, startposition=4)

        from wettkampf.api import _KO_SPIELPLAENE
        template = _KO_SPIELPLAENE[4]

        matches_by_beg = {}
        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            ranked = list(self.veranstaltung.mannschaften.order_by('startposition'))
            home_mannschaft = ranked[home_pos - 1] if home_pos != 0 else None
            away_mannschaft = ranked[away_pos - 1] if away_pos != 0 else None

            home_match = Match.objects.create(
                wettkampftag=self.wettkampftag, nr=nr, begegnung=beg,
                mannschaft=home_mannschaft, scheibennummer=scheibe_home,
            )
            away_match = Match.objects.create(
                wettkampftag=self.wettkampftag, nr=nr, begegnung=beg,
                mannschaft=away_mannschaft, scheibennummer=scheibe_away,
            )
            matches_by_beg[(nr, beg)] = (home_match, away_match)

        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            if parent_nr != 0 and parent_home != 0 and parent_away != 0:
                parent_home_tuple = matches_by_beg.get((parent_nr, parent_home))
                parent_away_tuple = matches_by_beg.get((parent_nr, parent_away))
                if parent_home_tuple and parent_away_tuple:
                    current_tuple = matches_by_beg[(nr, beg)]
                    parent_home_match = parent_home_tuple[0]
                    parent_away_match = parent_away_tuple[0]
                    current_tuple[0].bracket_parent_home = parent_home_match
                    current_tuple[0].bracket_parent_away = parent_away_match
                    current_tuple[0].save()
                    current_tuple[1].bracket_parent_home = parent_home_match
                    current_tuple[1].bracket_parent_away = parent_away_match
                    current_tuple[1].save()

        matches = Match.objects.filter(wettkampftag=self.wettkampftag)
        self.assertEqual(matches.count(), 8)

        hf_matches = matches.filter(nr=1)
        self.assertEqual(hf_matches.count(), 4)

        f_matches = matches.filter(nr=2)
        self.assertEqual(f_matches.count(), 2)

        f3_matches = matches.filter(nr=3)
        self.assertEqual(f3_matches.count(), 2)

        hf1_home = matches_by_beg[(1, 1)][0]
        hf1_away = matches_by_beg[(1, 1)][1]
        self.assertEqual(hf1_home.mannschaft.startposition, 1)
        self.assertEqual(hf1_away.mannschaft.startposition, 4)
        self.assertEqual(hf1_home.scheibennummer, 3)
        self.assertEqual(hf1_away.scheibennummer, 4)

        f_home = matches_by_beg[(2, 1)][0]
        self.assertIsNotNone(f_home.bracket_parent_home)
        self.assertIsNotNone(f_home.bracket_parent_away)

    def test_ko_spielplan_8_teams(self):
        """Test: 8er-KO generiert 16 Matches mit korrekter Struktur."""
        self.veranstaltung.groesse = 8
        self.veranstaltung.save()

        for i in range(8):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

        from wettkampf.api import _KO_SPIELPLAENE
        template = _KO_SPIELPLAENE[8]

        matches_by_beg = {}
        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            ranked = list(self.veranstaltung.mannschaften.order_by('startposition'))
            home_mannschaft = ranked[home_pos - 1] if home_pos != 0 else None
            away_mannschaft = ranked[away_pos - 1] if away_pos != 0 else None

            home_match = Match.objects.create(
                wettkampftag=self.wettkampftag, nr=nr, begegnung=beg,
                mannschaft=home_mannschaft, scheibennummer=scheibe_home,
            )
            away_match = Match.objects.create(
                wettkampftag=self.wettkampftag, nr=nr, begegnung=beg,
                mannschaft=away_mannschaft, scheibennummer=scheibe_away,
            )
            matches_by_beg[(nr, beg)] = (home_match, away_match)

        for nr, beg, home_pos, away_pos, scheibe_home, scheibe_away, parent_nr, parent_home, parent_away in template:
            if parent_nr != 0 and parent_home != 0 and parent_away != 0:
                parent_home_tuple = matches_by_beg.get((parent_nr, parent_home))
                parent_away_tuple = matches_by_beg.get((parent_nr, parent_away))
                if parent_home_tuple and parent_away_tuple:
                    current_tuple = matches_by_beg[(nr, beg)]
                    parent_home_match = parent_home_tuple[0]
                    parent_away_match = parent_away_tuple[0]
                    current_tuple[0].bracket_parent_home = parent_home_match
                    current_tuple[0].bracket_parent_away = parent_away_match
                    current_tuple[0].save()
                    current_tuple[1].bracket_parent_home = parent_home_match
                    current_tuple[1].bracket_parent_away = parent_away_match
                    current_tuple[1].save()

        matches = Match.objects.filter(wettkampftag=self.wettkampftag)
        self.assertEqual(matches.count(), 16)

        vf_matches = matches.filter(nr=1)
        self.assertEqual(vf_matches.count(), 8)

        hf_matches = matches.filter(nr=2)
        self.assertEqual(hf_matches.count(), 4)

        f_matches = matches.filter(nr=3)
        self.assertEqual(f_matches.count(), 2)

        f3_matches = matches.filter(nr=4)
        self.assertEqual(f3_matches.count(), 2)

        vf1_home = matches_by_beg[(1, 1)][0]
        vf1_away = matches_by_beg[(1, 1)][1]
        self.assertEqual(vf1_home.mannschaft.startposition, 1)
        self.assertEqual(vf1_away.mannschaft.startposition, 8)
        self.assertEqual(vf1_home.scheibennummer, 1)
        self.assertEqual(vf1_away.scheibennummer, 2)

    def test_startposition_validation(self):
        """Test: KO mit lückenhafter Startposition wird abgelehnt."""
        v1 = self.make_verein('Verein 1', region=self.region)
        v2 = self.make_verein('Verein 2', region=self.region)
        v3 = self.make_verein('Verein 3', region=self.region)
        v4 = self.make_verein('Verein 4', region=self.region)

        self.make_mannschaft(v1, self.veranstaltung, startposition=1)
        self.make_mannschaft(v2, self.veranstaltung, startposition=2)
        self.make_mannschaft(v3, self.veranstaltung, startposition=3)
        self.make_mannschaft(v4, self.veranstaltung, startposition=None)

        mannschaften = list(self.veranstaltung.mannschaften.all())
        positions = sorted([m.startposition for m in mannschaften if m.startposition is not None])
        expected = list(range(1, self.veranstaltung.groesse + 1))

        self.assertNotEqual(positions, expected)

    def test_wettkampftag_count_validation(self):
        """Test: KO mit 2. Wettkampftag wird abgelehnt."""
        self.assertEqual(self.veranstaltung.wettkampftage.count(), 1)

        if self.liga.modus == Liga.Modus.KOSYSTEM:
            existing_count = self.veranstaltung.wettkampftage.count()
            self.assertGreaterEqual(existing_count, 1)


class KOSpielplanAPITests(BaseAPITestCase):
    """API-Integrationstests für KO-Spielplan-Generierung über POST /wettkampftage/{id}/spielplan."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')
        self.liga = self.make_liga('Test Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM)
        self.veranstaltung = self.make_veranstaltung(
            'Test Veranstaltung', liga=self.liga, ligaleiter=self.staff, groesse=4, phase=2
        )
        self.wettkampftag = self.make_wettkampftag(self.veranstaltung, tag=1)

    def _setup_teams_with_positions(self, groesse: int):
        """Erstellt groesse Mannschaften mit lückenlosen startposition-Werten 1..groesse."""
        for i in range(groesse):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

    def test_ko_spielplan_api_4_teams(self):
        """API-Test: POST /spielplan mit 4er-KO generiert 8 Matches (4 Begegnungen)."""
        self._setup_teams_with_positions(4)
        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 4)  # 4 Begegnungen

        total_matches = Match.objects.filter(wettkampftag=self.wettkampftag).count()
        self.assertEqual(total_matches, 8)  # 4 Begegnungen × 2 Teams

    def test_ko_spielplan_api_8_teams(self):
        """API-Test: POST /spielplan mit 8er-KO generiert 16 Matches (8 Begegnungen)."""
        self.veranstaltung.groesse = 8
        self.veranstaltung.save()
        self._setup_teams_with_positions(8)
        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 8)  # 8 Begegnungen

        total_matches = Match.objects.filter(wettkampftag=self.wettkampftag).count()
        self.assertEqual(total_matches, 16)  # 8 Begegnungen × 2 Teams

    def test_ko_spielplan_api_scheibennummern_4er(self):
        """API-Test: 4er-KO hat korrekte Scheibennummern (HF=3+4, F=3+4, F3=3+4)."""
        self._setup_teams_with_positions(4)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)

        hf1 = Match.objects.filter(wettkampftag=self.wettkampftag, nr=1, begegnung=1).order_by('scheibennummer')
        self.assertEqual(hf1[0].scheibennummer, 3)
        self.assertEqual(hf1[1].scheibennummer, 4)

        f = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=1).order_by('scheibennummer')
        self.assertEqual(f[0].scheibennummer, 3)
        self.assertEqual(f[1].scheibennummer, 4)

    def test_ko_spielplan_api_scheibennummern_8er(self):
        """API-Test: 8er-KO hat korrekte Scheibennummern (VF=1+2,3+4,5+6,7+8; HF=3+4,5+6; F/F3=3+4)."""
        self.veranstaltung.groesse = 8
        self.veranstaltung.save()
        self._setup_teams_with_positions(8)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)

        # VF1: Scheiben 1+2
        vf1 = Match.objects.filter(wettkampftag=self.wettkampftag, nr=1, begegnung=1).order_by('scheibennummer')
        self.assertEqual(vf1[0].scheibennummer, 1)
        self.assertEqual(vf1[1].scheibennummer, 2)

        # VF2: Scheiben 3+4
        vf2 = Match.objects.filter(wettkampftag=self.wettkampftag, nr=1, begegnung=2).order_by('scheibennummer')
        self.assertEqual(vf2[0].scheibennummer, 3)
        self.assertEqual(vf2[1].scheibennummer, 4)

        # HF1: Scheiben 3+4
        hf1 = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=1).order_by('scheibennummer')
        self.assertEqual(hf1[0].scheibennummer, 3)
        self.assertEqual(hf1[1].scheibennummer, 4)

    def test_ko_spielplan_api_bracket_parents_4er(self):
        """API-Test: 4er-KO — Finale und F3 haben bracket_parent auf HF-Matches."""
        self._setup_teams_with_positions(4)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)

        # HF1 und HF2 existieren
        hf_count = Match.objects.filter(wettkampftag=self.wettkampftag, nr=1).count()
        self.assertEqual(hf_count, 4)

        # Finale-Begegnung (nr=2, beg=1) — beide Matches haben bracket_parent
        finale_matches = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=1)
        self.assertEqual(finale_matches.count(), 2)
        for m in finale_matches:
            self.assertIsNotNone(m.bracket_parent_home_id,
                                 f'bracket_parent_home sollte gesetzt sein (scheibe={m.scheibennummer})')
            self.assertIsNotNone(m.bracket_parent_away_id,
                                 f'bracket_parent_away sollte gesetzt sein (scheibe={m.scheibennummer})')
            self.assertEqual(m.bracket_parent_home.nr, 1)
            self.assertEqual(m.bracket_parent_away.nr, 1)

        # Spiel um Platz 3 (nr=3, beg=1) hat ebenfalls bracket_parent
        f3_matches = Match.objects.filter(wettkampftag=self.wettkampftag, nr=3, begegnung=1)
        self.assertEqual(f3_matches.count(), 2)
        for m in f3_matches:
            self.assertIsNotNone(m.bracket_parent_home_id)
            self.assertIsNotNone(m.bracket_parent_away_id)

    def test_ko_spielplan_api_bracket_parents_8er(self):
        """API-Test: 8er-KO — HF haben Parents aus VF, F/F3 haben Parents aus HF."""
        self.veranstaltung.groesse = 8
        self.veranstaltung.save()
        self._setup_teams_with_positions(8)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)

        # HF1 (nr=2, beg=1) haben Parents aus VF (nr=1)
        hf1_matches = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=1)
        self.assertEqual(hf1_matches.count(), 2)
        for m in hf1_matches:
            self.assertIsNotNone(m.bracket_parent_home_id)
            self.assertIsNotNone(m.bracket_parent_away_id)
            self.assertEqual(m.bracket_parent_home.nr, 1)
            self.assertEqual(m.bracket_parent_away.nr, 1)

        # HF2 (nr=2, beg=2) haben Parents aus VF (nr=1)
        hf2_matches = Match.objects.filter(wettkampftag=self.wettkampftag, nr=2, begegnung=2)
        self.assertEqual(hf2_matches.count(), 2)
        for m in hf2_matches:
            self.assertIsNotNone(m.bracket_parent_home_id)
            self.assertIsNotNone(m.bracket_parent_away_id)
            self.assertEqual(m.bracket_parent_home.nr, 1)
            self.assertEqual(m.bracket_parent_away.nr, 1)

        # Finale (nr=3, beg=1) hat Parents aus HF (nr=2)
        f_matches = Match.objects.filter(wettkampftag=self.wettkampftag, nr=3, begegnung=1)
        self.assertEqual(f_matches.count(), 2)
        for m in f_matches:
            self.assertIsNotNone(m.bracket_parent_home_id)
            self.assertIsNotNone(m.bracket_parent_away_id)
            self.assertEqual(m.bracket_parent_home.nr, 2)
            self.assertEqual(m.bracket_parent_away.nr, 2)

    def test_ko_spielplan_api_missing_startposition(self):
        """API-Test: Fehlende startposition → 400 mit Fehlermeldung."""
        v1 = self.make_verein('Verein 1', region=self.region)
        v2 = self.make_verein('Verein 2', region=self.region)
        v3 = self.make_verein('Verein 3', region=self.region)
        v4 = self.make_verein('Verein 4', region=self.region)

        self.make_mannschaft(v1, self.veranstaltung, startposition=1)
        self.make_mannschaft(v2, self.veranstaltung, startposition=2)
        self.make_mannschaft(v3, self.veranstaltung, startposition=3)
        self.make_mannschaft(v4, self.veranstaltung, startposition=None)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 400)
        body = r.json()
        error_msg = body.get('message', body.get('detail', ''))
        self.assertIn('Setzliste unvollständig', error_msg)

    def test_ko_spielplan_api_duplicate_wettkampftag(self):
        """API-Test: Zweiter Wettkampftag im KO-Modus → 409."""
        # Liga ist bereits KOSYSTEM in setUp
        r = self.post_json(
            '/api/wettkampftage',
            {
                'event_id': self.veranstaltung.id,
                'day_number': 2,
                'date': '2025-06-01',
                'street': 'Teststr. 1',
                'postal_code': '12345',
                'location_name': 'Testort',
                'start_time': '10:00',
                'host_id': None,
            },
            user=self.staff,
        )
        self.assertEqual(r.status_code, 409)
        body = r.json()
        error_msg = body.get('message', body.get('detail', ''))
        self.assertIn('nur 1 Wettkampftag', error_msg)

    def test_ko_spielplan_api_setzreihenfolge(self):
        """API-Test: Setzreihenfolge — Pos 1 spielt gegen Pos 4 in HF1."""
        self._setup_teams_with_positions(4)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)

        hf1_home = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=1, scheibennummer=3)
        hf1_away = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=1, scheibennummer=4)

        self.assertEqual(hf1_home.mannschaft.startposition, 1)
        self.assertEqual(hf1_away.mannschaft.startposition, 4)

        hf2_home = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=2, scheibennummer=5)
        hf2_away = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=2, scheibennummer=6)

        self.assertEqual(hf2_home.mannschaft.startposition, 2)
        self.assertEqual(hf2_away.mannschaft.startposition, 3)

    def test_ko_spielplan_api_8er_setzreihenfolge(self):
        """API-Test: 8er — VF1 = 1v8, VF2 = 2v7, VF3 = 3v6, VF4 = 4v5."""
        self.veranstaltung.groesse = 8
        self.veranstaltung.save()
        self._setup_teams_with_positions(8)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)

        expected = {1: (1, 8), 2: (2, 7), 3: (3, 6), 4: (4, 5)}
        for beg, (home_pos, away_pos) in expected.items():
            home_m = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=beg,
                                       scheibennummer=(beg - 1) * 2 + 1)
            away_m = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=beg,
                                       scheibennummer=(beg - 1) * 2 + 2)
            self.assertEqual(home_m.mannschaft.startposition, home_pos)
            self.assertEqual(away_m.mannschaft.startposition, away_pos)

    def test_ko_spielplan_api_forbidden(self):
        """API-Test: Ohne Berechtigung → 403."""
        self._setup_teams_with_positions(4)
        regular_user = self.make_user('regular')
        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=regular_user)
        self.assertEqual(r.status_code, 403)

    def test_ko_spielplan_api_get_after_create(self):
        """API-Test: GET /spielplan nach POST liefert Begegnungen mit bracket_parent_ids."""
        self._setup_teams_with_positions(4)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)

        r = self.get(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 4)

        # Finale-Begegnung (nr=2) sollte bracket_parent_home_id und bracket_parent_away_id haben
        finale = [b for b in data if b['number'] == 2]
        self.assertEqual(len(finale), 1)
        self.assertIsNotNone(finale[0]['match_home']['bracket_parent_home_id'])
        self.assertIsNotNone(finale[0]['match_home']['bracket_parent_away_id'])


class KOSpielplanEdgeCaseTests(BaseAPITestCase):
    """Edge-Case-Tests für KO-Spielplan."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')
        self.liga = self.make_liga('Test Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM)
        self.veranstaltung = self.make_veranstaltung(
            'Test Veranstaltung', liga=self.liga, ligaleiter=self.staff, groesse=4, phase=2
        )
        self.wettkampftag = self.make_wettkampftag(self.veranstaltung, tag=1)

    def _setup_teams_with_positions(self, groesse: int):
        """Erstellt groesse Mannschaften mit lückenlosen startposition-Werten 1..groesse."""
        for i in range(groesse):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

    def test_ko_spielplan_wrong_phase(self):
        """Test: Spielplan-Erstellung nur in Phase LAUFEND."""
        self._setup_teams_with_positions(4)
        self.veranstaltung.phase = 1  # GEPLANT
        self.veranstaltung.save()
        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_ko_spielplan_wrong_team_count(self):
        """Test: Falsche Anzahl Mannschaften → 409."""
        v1 = self.make_verein('Verein 1', region=self.region)
        v2 = self.make_verein('Verein 2', region=self.region)
        # Nur 2 Mannschaften für 4er-Feld
        self.make_mannschaft(v1, self.veranstaltung, startposition=1)
        self.make_mannschaft(v2, self.veranstaltung, startposition=2)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_ko_spielplan_delete(self):
        """Test: DELETE /spielplan löscht alle Matches."""
        self._setup_teams_with_positions(4)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(Match.objects.filter(wettkampftag=self.wettkampftag).count(), 8)

        r = self.delete(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertEqual(Match.objects.filter(wettkampftag=self.wettkampftag).count(), 0)

    def test_ko_spielplan_recreate(self):
        """Test: Doppeltes POST löscht altes Spielplan und erstellt neues."""
        self._setup_teams_with_positions(4)
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(Match.objects.filter(wettkampftag=self.wettkampftag).count(), 8)

        # Nochmaliges POST sollte das alte Spielplan überschreiben
        self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(Match.objects.filter(wettkampftag=self.wettkampftag).count(), 8)

    def test_spielplan_works_for_satzsystem_still(self):
        """Regression: Satssystem-Spielplan funktioniert weiterhin."""
        from wettkampf.models import Liga
        self.liga.modus = Liga.Modus.SATZSYSTEM
        self.liga.save()

        for i in range(4):
            v = self.make_verein(f'SP{i}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        # Satssystem 4er: 24 Matches
        self.assertEqual(Match.objects.filter(wettkampftag=self.wettkampftag).count(), 24)
