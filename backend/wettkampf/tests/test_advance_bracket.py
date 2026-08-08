"""Tests für POST /wettkampftage/{id}/advance-bracket (Issue #9)."""
import datetime

from django.contrib.auth.models import Group, Permission

from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Match, Veranstaltung


class AdvanceBracketPermissionTests(BaseAPITestCase):
    """Berechtigungstests: Ligaleiter, Staff und Ausrichter dürfen fortschalten."""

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
        self.wettkampftag.datum = datetime.date.today()
        self.wettkampftag.save()

        for i in range(4):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)

        # Runde 1 (HF) komplett scoren — kein 5:5 Stechen
        for m in Match.objects.filter(wettkampftag=self.wettkampftag, nr=1):
            if m.scheibennummer in (3, 5):
                m.satzpunkte = 6
                m.matchpunkte = 2
            else:
                m.satzpunkte = 4
                m.matchpunkte = 0
            m.save()

    def _make_ausrichter(self, username='ausrichter', verein=None):
        ausrichter = self.make_user(username)
        Group.objects.get_or_create(name='Ausrichter')
        perm = Permission.objects.get(codename='run_wettkampftag')
        ausrichter.user_permissions.add(perm)
        ausrichter._perm_cache = set()
        ausrichter._user_perm_cache = set()
        if verein:
            verein.mitarbeiter.add(ausrichter)
        return ausrichter

    def test_staff_can_advance(self):
        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['advanced_rounds'], 2)

    def test_advance_assigns_distinct_winners_and_losers(self):
        """Finale/F3-Slots dürfen nicht beide denselben Sieger/Verlierer erhalten
        (Regression: bracket_parent_home/away wurden für home- UND away-Match
        derselben Begegnung ausgewertet und überschrieben sich gegenseitig)."""
        hf1 = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=1, scheibennummer=3)
        hf2 = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=2, scheibennummer=5)
        hf1_loser = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=1, scheibennummer=4)
        hf2_loser = Match.objects.get(wettkampftag=self.wettkampftag, nr=1, begegnung=2, scheibennummer=6)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)

        finale_home = Match.objects.get(wettkampftag=self.wettkampftag, nr=2, begegnung=1, scheibennummer=3)
        finale_away = Match.objects.get(wettkampftag=self.wettkampftag, nr=2, begegnung=1, scheibennummer=4)
        f3_home = Match.objects.get(wettkampftag=self.wettkampftag, nr=3, begegnung=1, scheibennummer=3)
        f3_away = Match.objects.get(wettkampftag=self.wettkampftag, nr=3, begegnung=1, scheibennummer=4)

        # nr=2 = Bronze-Finale (Spiel um Platz 3): bekommt die Verlierer der Halbfinals
        self.assertEqual(finale_home.mannschaft_id, hf1_loser.mannschaft_id)
        self.assertEqual(finale_away.mannschaft_id, hf2_loser.mannschaft_id)
        self.assertNotEqual(finale_home.mannschaft_id, finale_away.mannschaft_id)

        # nr=3 = Gold-Finale: bekommt die Gewinner der Halbfinals
        self.assertEqual(f3_home.mannschaft_id, hf1.mannschaft_id)
        self.assertEqual(f3_away.mannschaft_id, hf2.mannschaft_id)
        self.assertNotEqual(f3_home.mannschaft_id, f3_away.mannschaft_id)

    def test_own_ligaleiter_can_advance(self):
        """Der Ligaleiter der Veranstaltung (ligaleiter_id == user.id, kein Staff) darf fortschalten."""
        ligaleiter = self.make_user('ligaleiter')
        self.grant(ligaleiter, 'change_liga')
        self.veranstaltung.liga.verantwortlicher = ligaleiter
        self.veranstaltung.liga.save()

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket', {}, user=ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['advanced_rounds'], 2)

    def test_ausrichter_assigned_within_date_window_can_advance(self):
        ausrichter_verein = self.make_verein('Ausrichter-Verein', region=self.region)
        self.wettkampftag.ausrichter = ausrichter_verein
        self.wettkampftag.save()
        ausrichter = self._make_ausrichter('ausrichter1', verein=ausrichter_verein)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket', {}, user=ausrichter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['advanced_rounds'], 2)

    def test_ausrichter_wrong_verein_forbidden(self):
        ausrichter_verein = self.make_verein('Ausrichter-Verein', region=self.region)
        other_verein = self.make_verein('Anderer Verein', region=self.region)
        self.wettkampftag.ausrichter = ausrichter_verein
        self.wettkampftag.save()
        ausrichter = self._make_ausrichter('ausrichter2', verein=other_verein)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket', {}, user=ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_ausrichter_outside_date_window_forbidden(self):
        ausrichter_verein = self.make_verein('Ausrichter-Verein', region=self.region)
        self.wettkampftag.ausrichter = ausrichter_verein
        self.wettkampftag.datum = datetime.date.today() - datetime.timedelta(days=5)
        self.wettkampftag.save()
        ausrichter = self._make_ausrichter('ausrichter3', verein=ausrichter_verein)

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket', {}, user=ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_unrelated_user_forbidden(self):
        other_user = self.make_user('niemand')
        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket', {}, user=other_user)
        self.assertEqual(r.status_code, 403)


class AdvanceBracketStechenTests(BaseAPITestCase):
    """Bei ausstehendem Stechen (5:5) darf nicht fortgeschaltet werden."""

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

    def test_stechen_ausstehend_blocks_advance(self):
        # Ein 5:5-Satzgleichstand ohne Stechen-Ergebnis (matchpunkte=None, vorteil_heim=None) gilt
        # als nicht vollständig gescort — Runde 1 kann daher nicht als "highest_scored" zählen.
        for m in Match.objects.filter(wettkampftag=self.wettkampftag, nr=1):
            m.satzpunkte = 5
            m.save()

        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket', {}, user=self.staff)
        self.assertEqual(r.status_code, 400)
        body = r.json()
        error_msg = body.get('message', body.get('detail', ''))
        self.assertIn('Keine vollständig gescorte Runde gefunden', error_msg)
