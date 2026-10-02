"""Scoping-Tests für POST /wettkampftage/{id}/advance-bracket (Issue #87).

`wettkampf.change_match` allein (z. B. Rolle Ligaleiter) berechtigt nicht zur Fortschaltung —
Zuständigkeit ergibt sich ausschließlich über die Liga (`verwaltete_liga_ids`).
"""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Match, Veranstaltung


class AdvanceBracketScopingTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')
        self.liga = self.make_liga(
            'Test Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.KOSYSTEM
        )
        self.veranstaltung = self.make_veranstaltung(
            'Test Veranstaltung', liga=self.liga, groesse=4, phase=Veranstaltung.Phase.LAUFEND
        )
        self.wettkampftag = self.make_wettkampftag(self.veranstaltung, tag=1)
        self.wettkampftag.datum = datetime.date.today()
        self.wettkampftag.save()
        for i in range(4):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, self.veranstaltung, startposition=i + 1)
        r = self.post_json(f'/api/wettkampftage/{self.wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        # Runde 1 (Halbfinale) komplett scoren
        for m in Match.objects.filter(wettkampftag=self.wettkampftag, nr=1):
            gewinner = m.scheibennummer in (3, 5)
            m.satzpunkte = 6 if gewinner else 4
            m.matchpunkte = 2 if gewinner else 0
            m.save()
        self.url = f'/api/wettkampftage/{self.wettkampftag.id}/advance-bracket'

    def _ligaleiter(self, username):
        user = self.make_user(username)
        self.grant(user, 'change_liga', 'change_match')
        return user

    def _runde2_belegt(self):
        return Match.objects.filter(
            wettkampftag=self.wettkampftag, nr=2, mannschaft__isnull=False
        ).exists()

    def test_ligaleiter_fremder_liga_403_und_bracket_unveraendert(self):
        fremd = self._ligaleiter('fremder_ligaleiter')
        # Sicherstellen, dass der Test nicht leer läuft: change_match ist tatsächlich vergeben.
        self.assertTrue(type(fremd).objects.get(pk=fremd.pk).has_perm('wettkampf.change_match'))

        r = self.post_json(self.url, {}, user=fremd)

        self.assertEqual(r.status_code, 403)
        self.assertFalse(self._runde2_belegt())

    def test_ligaleiter_fremder_liga_dry_run_403(self):
        fremd = self._ligaleiter('fremder_ligaleiter')
        r = self.post_json(f'{self.url}?dry_run=true', {}, user=fremd)
        self.assertEqual(r.status_code, 403)

    def test_nutzer_mit_change_match_ohne_liga_zustaendigkeit_403(self):
        user = self.make_user('nur_change_match')
        self.grant(user, 'change_match')
        r = self.post_json(self.url, {}, user=user)
        self.assertEqual(r.status_code, 403)

    def test_co_verantwortlicher_eigener_liga_darf(self):
        co = self._ligaleiter('co_ligaleiter')
        self.liga.co_verantwortliche.add(co)

        r = self.post_json(self.url, {}, user=co)

        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['advanced_rounds'], 2)

    def test_unauthenticated_401(self):
        r = self.client.post(self.url, data='{}', content_type='application/json')
        self.assertEqual(r.status_code, 401)
