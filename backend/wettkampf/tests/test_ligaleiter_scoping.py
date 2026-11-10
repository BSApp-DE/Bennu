"""Issues #115/#116 — Ligaleiter dürfen nur Objekte ihrer eigenen Liga(en) schreiben.
Eine reine Modell-Permission (change_liga usw.) ersetzt nie die Liga-Zuständigkeit."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Liga, Match, Veranstaltung, Wettkampftag

LIGA_PERMS = (
    'change_liga', 'delete_liga', 'view_liga',
    'change_veranstaltung', 'delete_veranstaltung', 'view_veranstaltung',
    'add_wettkampftag', 'change_wettkampftag', 'delete_wettkampftag', 'view_wettkampftag',
)


class LigaleiterScopingBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region_a = self.make_region('Region A')
        self.region_b = self.make_region('Region B')
        self.liga_a = self.make_liga('Liga A', region=self.region_a)
        self.liga_b = self.make_liga('Liga B', region=self.region_b)
        # Bug #133: Ligen von Ligaleitern haben eine übergeordnete Liga.
        wurzel = self.make_liga('Wurzel', region=self.region_a)
        for liga in (self.liga_a, self.liga_b):
            liga.uebergeordnete_liga = wurzel
            liga.save()
        self.ligaleiter_a = self.grant(self.make_user('lla'), *LIGA_PERMS)
        self.liga_a.verantwortlicher = self.ligaleiter_a
        self.liga_a.save()
        self.ligaleiter_b = self.make_user('llb')
        self.liga_b.verantwortlicher = self.ligaleiter_b
        self.liga_b.save()
        self.v_b = self.make_veranstaltung('Veranstaltung B', liga=self.liga_b)
        self.v_a = self.make_veranstaltung('Veranstaltung A', liga=self.liga_a)
        self.tag_b = self.make_wettkampftag(self.v_b)
        self.staff = self.make_staff()


class LigaScopingTests(LigaleiterScopingBase):
    def test_fremder_ligaleiter_kann_liga_nicht_uebernehmen(self):
        r = self.patch_json(
            f'/api/ligen/{self.liga_b.id}', {'verantwortlicher_id': self.ligaleiter_a.id},
            user=self.ligaleiter_a,
        )
        self.assertEqual(r.status_code, 403)
        self.liga_b.refresh_from_db()
        self.assertEqual(self.liga_b.verantwortlicher_id, self.ligaleiter_b.id)

    def test_fremder_ligaleiter_kann_liga_nicht_aendern_oder_loeschen(self):
        self.assertEqual(
            self.patch_json(f'/api/ligen/{self.liga_b.id}', {'name': 'Hack'}, user=self.ligaleiter_a).status_code,
            403,
        )
        self.assertEqual(self.delete(f'/api/ligen/{self.liga_b.id}', user=self.ligaleiter_a).status_code, 403)
        self.liga_b.refresh_from_db()
        self.assertEqual(self.liga_b.name, 'Liga B')

    def test_eigene_liga_und_staff_funktionieren(self):
        self.assertEqual(
            self.patch_json(f'/api/ligen/{self.liga_a.id}', {'name': 'Neu'}, user=self.ligaleiter_a).status_code,
            200,
        )
        self.assertEqual(
            self.patch_json(f'/api/ligen/{self.liga_b.id}', {'name': 'Staff'}, user=self.staff).status_code, 200,
        )

    def test_co_ligaleiter_darf_aendern(self):
        co = self.grant(self.make_user('co'), *LIGA_PERMS)
        self.liga_b.co_verantwortliche.add(co)
        self.assertEqual(
            self.patch_json(f'/api/ligen/{self.liga_b.id}', {'name': 'Co'}, user=co).status_code, 200,
        )

    def test_unauthentifiziert_401(self):
        self.assertEqual(self.patch_json(f'/api/ligen/{self.liga_b.id}', {'name': 'x'}).status_code, 401)


class VeranstaltungScopingTests(LigaleiterScopingBase):
    def test_fremde_veranstaltung_aendern_loeschen(self):
        url = f'/api/veranstaltungen/{self.v_b.id}'
        self.assertEqual(self.patch_json(url, {'name': 'Hack'}, user=self.ligaleiter_a).status_code, 403)
        self.assertEqual(self.delete(url, user=self.ligaleiter_a).status_code, 403)
        self.v_b.refresh_from_db()
        self.assertEqual(self.v_b.name, 'Veranstaltung B')

    def test_veranstaltung_nicht_in_fremde_liga_verschieben(self):
        r = self.patch_json(
            f'/api/veranstaltungen/{self.v_a.id}', {'liga_id': self.liga_b.id}, user=self.ligaleiter_a,
        )
        self.assertEqual(r.status_code, 403)
        self.v_a.refresh_from_db()
        self.assertEqual(self.v_a.liga_id, self.liga_a.id)

    def test_fremde_spielplan_vorlage_und_platzhalter(self):
        base = f'/api/veranstaltungen/{self.v_b.id}'
        self.assertEqual(self.delete(f'{base}/spielplan-template', user=self.ligaleiter_a).status_code, 403)
        self.assertEqual(self.post_json(f'{base}/platzhalter', {}, user=self.ligaleiter_a).status_code, 403)

    def test_eigene_veranstaltung_loeschen_und_staff(self):
        self.assertEqual(self.delete(f'/api/veranstaltungen/{self.v_a.id}', user=self.ligaleiter_a).status_code, 204)
        self.assertEqual(self.delete(f'/api/veranstaltungen/{self.v_b.id}', user=self.staff).status_code, 204)

    def test_abgeschlossene_veranstaltung_nicht_loeschbar_fuer_ligaleiter(self):
        self.v_a.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.v_a.save()
        self.assertEqual(self.delete(f'/api/veranstaltungen/{self.v_a.id}', user=self.ligaleiter_a).status_code, 409)
        self.assertTrue(Veranstaltung.objects.filter(id=self.v_a.id).exists())


class WettkampftagScopingTests(LigaleiterScopingBase):
    def test_fremder_wettkampftag_aendern_loeschen_token(self):
        url = f'/api/wettkampftage/{self.tag_b.id}'
        self.assertEqual(self.patch_json(url, {'ortsname': 'Hack'}, user=self.ligaleiter_a).status_code, 403)
        self.assertEqual(self.delete(url, user=self.ligaleiter_a).status_code, 403)
        self.assertEqual(self.post_json(f'{url}/token', {}, user=self.ligaleiter_a).status_code, 403)
        self.assertTrue(Wettkampftag.objects.filter(id=self.tag_b.id).exists())

    def test_wettkampftag_in_fremder_veranstaltung_anlegen(self):
        r = self.post_json('/api/wettkampftage', {
            'veranstaltung_id': self.v_b.id, 'tag': 2, 'datum': str(datetime.date(2025, 9, 2)),
        }, user=self.ligaleiter_a)
        self.assertEqual(r.status_code, 403)

    def test_fremden_spielplan_loeschen(self):
        Match.objects.create(
            wettkampftag=self.tag_b, nr=1, begegnung=1,
            mannschaft=self.make_mannschaft(veranstaltung=self.v_b), scheibennummer=1,
        )
        r = self.delete(f'/api/wettkampftage/{self.tag_b.id}/spielplan', user=self.ligaleiter_a)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Match.objects.filter(wettkampftag=self.tag_b).count(), 1)

    def test_spielplan_loeschen_abgeschlossen_gesperrt(self):
        tag_a = self.make_wettkampftag(self.v_a)
        self.v_a.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.v_a.save()
        r = self.delete(f'/api/wettkampftage/{tag_a.id}/spielplan', user=self.ligaleiter_a)
        self.assertEqual(r.status_code, 409)
