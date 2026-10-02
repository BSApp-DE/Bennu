"""Issue #72 — Wettkampftag.ausrichter_berechtigt: Ausrichter-Verein eintragen, ohne dass seine
Benutzer den Tag durchführen dürfen (die Durchführung übernimmt dann der Ligaleiter)."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Match, Veranstaltung, Wettkampftag

TAGE_URL = '/api/wettkampftage'
HEUTE = datetime.date.today()


class AusrichterBerechtigtBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region('Region')
        self.heim = self.make_verein(region=self.region, name='Heim-Verein', identifier='heim1')
        self.gast = self.make_verein(region=self.region, name='Gast-Verein', identifier='gast1')
        self.liga = self.make_liga()
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, phase=Veranstaltung.Phase.LAUFEND)
        self.m_heim = Mannschaft.objects.create(
            verein=self.heim, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=1,
        )
        self.m_gast = Mannschaft.objects.create(
            verein=self.gast, veranstaltung=self.veranstaltung, sportjahr=2025, nummer=1,
        )
        self.tag1 = Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=1, datum=HEUTE, ausrichter=self.heim,
        )
        self.tag2 = Wettkampftag.objects.create(
            veranstaltung=self.veranstaltung, tag=2, datum=HEUTE, ausrichter=self.heim,
        )
        self.match_home = Match.objects.create(
            wettkampftag=self.tag1, nr=1, begegnung=1, mannschaft=self.m_heim, scheibennummer=1,
        )
        self.match_away = Match.objects.create(
            wettkampftag=self.tag1, nr=1, begegnung=1, mannschaft=self.m_gast, scheibennummer=2,
        )
        self.vm_gast = self.make_mitglied(self.gast, 'Gerda', 'Gast')

        self.staff = self.make_staff()
        # Realistische Ligaleiter-Rechte (vgl. seed_roles.py): Wettkampftage/Matches lesen und ändern.
        self.ligaleiter = self.grant(
            self.make_user('ligaleiter'),
            'change_liga', 'view_wettkampftag', 'change_wettkampftag', 'view_match', 'change_match',
        )
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

        # Realistische Ausrichter-Rechte (vgl. seed_roles.py), nicht nur run_wettkampftag.
        self.ausrichter = self.grant(
            self.make_user('ausrichter'),
            'run_wettkampftag', 'view_verein', 'view_vereinsmitglied', 'add_vereinsmitglied',
            'view_liga', 'view_veranstaltung', 'view_wettkampftag', 'view_mannschaft',
            'view_mannschaftsmitglied', 'add_mannschaftsmitglied', 'change_mannschaftsmitglied',
            'view_match', 'change_match', 'view_passe', 'add_passe', 'change_passe',
            'view_druckvorlage',
        )
        self.ausrichter.zugeordnete_vereine.add(self.heim)

    def sperre(self, *tage):
        for tag in tage or (self.tag1, self.tag2):
            tag.ausrichter_berechtigt = False
            tag.save()


class AusrichterBerechtigtFeldTests(AusrichterBerechtigtBase):

    def test_default_ist_berechtigt(self):
        self.assertTrue(self.tag1.ausrichter_berechtigt)

    def test_create_default_true_und_false_wird_gespeichert(self):
        base = {'veranstaltung_id': self.veranstaltung.id, 'datum': '2025-09-01', 'ausrichter_id': self.heim.id}
        r = self.post_json(TAGE_URL, {**base, 'tag': 3}, user=self.staff)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()['ausrichter_berechtigt'])
        r = self.post_json(TAGE_URL, {**base, 'tag': 4, 'ausrichter_berechtigt': False}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(r.json()['ausrichter_berechtigt'])
        self.assertFalse(Wettkampftag.objects.get(id=r.json()['id']).ausrichter_berechtigt)

    def test_patch_setzt_und_laesst_unveraendert(self):
        r = self.patch_json(f'{TAGE_URL}/{self.tag1.id}', {'ausrichter_berechtigt': False}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(r.json()['ausrichter_berechtigt'])
        r = self.patch_json(f'{TAGE_URL}/{self.tag1.id}', {'ortsname': 'Halle'}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['ausrichter_berechtigt'])
        r = self.patch_json(f'{TAGE_URL}/{self.tag1.id}', {'ausrichter_berechtigt': True}, user=self.staff)
        self.assertTrue(r.json()['ausrichter_berechtigt'])

    def test_ausrichter_kann_das_flag_nicht_aendern(self):
        self.sperre(self.tag1)
        r = self.patch_json(f'{TAGE_URL}/{self.tag1.id}', {'ausrichter_berechtigt': True}, user=self.ausrichter)
        self.assertEqual(r.status_code, 403)
        self.tag1.refresh_from_db()
        self.assertFalse(self.tag1.ausrichter_berechtigt)

    def test_unauthentifiziert_401(self):
        r = self.client.patch(
            f'{TAGE_URL}/{self.tag1.id}', data='{"ausrichter_berechtigt": false}', content_type='application/json',
        )
        self.assertEqual(r.status_code, 401)

    def test_oeffentliche_daten_zeigen_den_ausrichter_weiterhin(self):
        self.sperre()
        self.veranstaltung.sportjahr = HEUTE.year
        self.veranstaltung.save()
        r = self.client.get(f'/api/public/ligen/{self.liga.id}')
        self.assertEqual(r.status_code, 200, r.content)
        tage = r.json()['aktuelle_veranstaltung']['wettkampftage']
        self.assertTrue(tage)
        self.assertTrue(all(t['ausrichter_name'] == 'Heim-Verein' for t in tage))


class AusrichterBerechtigtZugriffTests(AusrichterBerechtigtBase):

    def test_liste_und_detail(self):
        ids = {t['id'] for t in self.get(TAGE_URL, user=self.ausrichter).json()}
        self.assertEqual(ids, {self.tag1.id, self.tag2.id})
        self.assertEqual(self.get(f'{TAGE_URL}/{self.tag1.id}', user=self.ausrichter).status_code, 200)

        self.sperre(self.tag1)
        ids = {t['id'] for t in self.get(TAGE_URL, user=self.ausrichter).json()}
        self.assertEqual(ids, {self.tag2.id})  # der andere Tag desselben Vereins bleibt zugänglich
        self.assertEqual(self.get(f'{TAGE_URL}/{self.tag1.id}', user=self.ausrichter).status_code, 404)
        self.assertEqual(self.get(f'{TAGE_URL}/{self.tag2.id}', user=self.ausrichter).status_code, 200)

    def test_advance_bracket(self):
        url = f'{TAGE_URL}/{self.tag1.id}/advance-bracket'
        # Berechtigung passiert (dann scheitert es erst am KO-Modus → 400), trotz change_match.
        self.assertEqual(self.post_json(url, {}, user=self.ausrichter).status_code, 400)
        self.sperre(self.tag1)
        self.assertEqual(self.post_json(url, {}, user=self.ausrichter).status_code, 403)

    def test_advance_bracket_ausrichter_mit_change_match_ausserhalb_zeitfenster_403(self):
        """Der Ausrichter-Check darf nicht über das (Rollen-)Recht change_match umgangen werden."""
        self.tag1.datum = HEUTE + datetime.timedelta(days=10)
        self.tag1.save()
        r = self.post_json(f'{TAGE_URL}/{self.tag1.id}/advance-bracket', {}, user=self.ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_advance_bracket_fremder_ausrichter_mit_change_match_403(self):
        fremd = self.make_verein(region=self.region, name='Fremd', identifier='fremd1')
        anderer = self.grant(self.make_user('anderer_ausrichter'), 'run_wettkampftag', 'change_match')
        anderer.zugeordnete_vereine.add(fremd)
        r = self.post_json(f'{TAGE_URL}/{self.tag1.id}/advance-bracket', {}, user=anderer)
        self.assertEqual(r.status_code, 403)

    def test_vorteil(self):
        url = f'{TAGE_URL}/{self.tag1.id}/vorteil'
        self.assertEqual(self.post_json(url, {'mannschaft_id': self.m_heim.id}, user=self.ausrichter).status_code, 204)
        self.sperre(self.tag1)
        self.assertEqual(self.post_json(url, {'mannschaft_id': self.m_gast.id}, user=self.ausrichter).status_code, 403)

    def test_schusszettel_speichern(self):
        payload = {'match_home': {'id': self.match_home.id}, 'match_away': {'id': self.match_away.id}}
        self.assertEqual(self.post_json('/api/schusszettel', payload, user=self.ausrichter).status_code, 200)
        self.sperre(self.tag1)
        self.assertEqual(self.post_json('/api/schusszettel', payload, user=self.ausrichter).status_code, 403)

    def test_druckdaten_mannschaftsschild(self):
        url = f'/api/veranstaltungen/{self.veranstaltung.id}/druckdaten/mannschaftsschild'
        self.assertEqual(self.get(url, user=self.ausrichter).status_code, 200)
        self.sperre(self.tag1)  # tag2 desselben Vereins berechtigt weiterhin → Zugriff bleibt
        self.assertEqual(self.get(url, user=self.ausrichter).status_code, 200)
        self.sperre(self.tag2)
        self.assertEqual(self.get(url, user=self.ausrichter).status_code, 403)

    def test_nachmeldung_add_mitglied(self):
        url = f'/api/mannschaften/{self.m_gast.id}/mitglieder'
        data = {'vereinsmitglied_id': self.vm_gast.id, 'rueckennummer': 1}
        self.sperre()
        self.assertEqual(self.post_json(url, data, user=self.ausrichter).status_code, 403)
        self.tag1.ausrichter_berechtigt = True
        self.tag1.save()
        self.assertEqual(self.post_json(url, data, user=self.ausrichter).status_code, 200)

    def test_create_mitglied(self):
        data = {
            'vorname': 'Neu', 'nachname': 'Schütze', 'geburtsdatum': '1999-01-01', 'nationalitaet': 'DE',
            'mitgliedsnummer': 'AB001', 'verein_id': self.gast.id, 'beitrittsdatum': '2020-01-01',
        }
        self.sperre()
        self.assertEqual(self.post_json('/api/mitglieder', data, user=self.ausrichter).status_code, 403)
        self.tag1.ausrichter_berechtigt = True
        self.tag1.save()
        self.assertEqual(self.post_json('/api/mitglieder', data, user=self.ausrichter).status_code, 200)

    def test_mitglieder_sichtbarkeit_issue_83(self):
        def ids():
            return {m['id'] for m in self.get('/api/mitglieder', user=self.ausrichter).json()}
        self.assertIn(self.vm_gast.id, ids())
        self.sperre(self.tag1)
        self.assertIn(self.vm_gast.id, ids())  # tag2 begründet die Sicht weiterhin
        self.sperre(self.tag2)
        self.assertEqual(ids(), set())
        self.assertEqual(self.get(f'/api/mitglieder/{self.vm_gast.id}', user=self.ausrichter).status_code, 403)

    def test_ligaleiter_und_staff_bleiben_unbeeinflusst(self):
        self.sperre()
        for user in (self.ligaleiter, self.staff):
            ids = {t['id'] for t in self.get(TAGE_URL, user=user).json()}
            self.assertEqual(ids, {self.tag1.id, self.tag2.id})
            self.assertEqual(self.get(f'{TAGE_URL}/{self.tag1.id}', user=user).status_code, 200)
            payload = {'match_home': {'id': self.match_home.id}, 'match_away': {'id': self.match_away.id}}
            self.assertEqual(self.post_json('/api/schusszettel', payload, user=user).status_code, 200)
        self.assertEqual(self.post_json(
            f'{TAGE_URL}/{self.tag1.id}/vorteil', {'mannschaft_id': self.m_heim.id}, user=self.ligaleiter,
        ).status_code, 204)
        self.assertEqual(self.get(
            f'/api/veranstaltungen/{self.veranstaltung.id}/druckdaten/mannschaftsschild', user=self.ligaleiter,
        ).status_code, 200)
