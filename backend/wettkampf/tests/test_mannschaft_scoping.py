"""Issues #117/#119 — Vereins-/Ausrichter-Scoping bei Mannschaften (anlegen, zuordnen, abmelden,
Kaderübernahme, Pool-Nachmeldung)."""
import datetime

from tests_base import BaseAPITestCase
from wettkampf.models import Mannschaft, Mannschaftsmitglied, Veranstaltung, Wettkampftag

URL = '/api/mannschaften'
SPORTLEITER_PERMS = (
    'manage_own_verein', 'view_mannschaft', 'add_mannschaft', 'change_mannschaft', 'delete_mannschaft',
    'add_mannschaftsmitglied', 'change_mannschaftsmitglied',
)
AUSRICHTER_PERMS = (
    'run_wettkampftag', 'view_mannschaft', 'add_mannschaftsmitglied', 'change_mannschaftsmitglied',
)


class MannschaftScopingBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.verein_a = self.make_verein('Verein A', region=self.region, identifier='ma')
        self.verein_b = self.make_verein('Verein B', region=self.region, identifier='mb')
        self.liga = self.make_liga(region=self.region)
        self.v_geplant = self.make_veranstaltung(liga=self.liga, phase=Veranstaltung.Phase.GEPLANT)
        self.v_laufend = self.make_veranstaltung(
            'Laufend', liga=self.make_liga('L2', region=self.region), phase=Veranstaltung.Phase.LAUFEND,
        )
        self.sportleiter = self.grant(self.make_user('sl'), *SPORTLEITER_PERMS)
        self.sportleiter.zugeordnete_vereine.add(self.verein_a)
        self.staff = self.make_staff()


class SportleiterMannschaftScopingTests(MannschaftScopingBase):
    def test_fremde_mannschaft_anlegen_verboten(self):
        disziplin = self.make_disziplin()
        r = self.post_json(URL, {'verein_id': self.verein_b.id, 'sportjahr': 2025, 'disziplin_id': disziplin.id},
                           user=self.sportleiter)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Mannschaft.objects.filter(verein=self.verein_b).exists())

    def test_eigene_mannschaft_anlegen_erlaubt(self):
        disziplin = self.make_disziplin()
        r = self.post_json(URL, {'verein_id': self.verein_a.id, 'sportjahr': 2025, 'disziplin_id': disziplin.id},
                           user=self.sportleiter)
        self.assertEqual(r.status_code, 200)

    def test_fremde_mannschaft_zuordnen_und_abmelden_verboten(self):
        fremd = self.make_mannschaft(verein=self.verein_b, sportjahr=2025)
        r = self.post_json(f'{URL}/{fremd.id}/assign', {'veranstaltung_id': self.v_geplant.id}, user=self.sportleiter)
        self.assertEqual(r.status_code, 403)
        fremd.veranstaltung = self.v_geplant
        fremd.save()
        r = self.post_json(f'{URL}/{fremd.id}/unassign', {}, user=self.sportleiter)
        self.assertEqual(r.status_code, 403)
        fremd.refresh_from_db()
        self.assertEqual(fremd.veranstaltung_id, self.v_geplant.id)

    def test_fremde_pool_mannschaft_abmelden_verboten(self):
        fremd = self.make_mannschaft(verein=self.verein_b, sportjahr=2025)
        r = self.post_json(f'{URL}/{fremd.id}/unassign', {}, user=self.sportleiter)
        self.assertEqual(r.status_code, 403)

    def test_eigene_mannschaft_zuordnen_erlaubt_wechsel_aus_laufender_gesperrt(self):
        eigen = self.make_mannschaft(verein=self.verein_a, sportjahr=2025)
        r = self.post_json(f'{URL}/{eigen.id}/assign', {'veranstaltung_id': self.v_geplant.id}, user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        laufend = self.make_mannschaft(verein=self.verein_a, sportjahr=2025, nummer=2, veranstaltung=self.v_laufend)
        r = self.post_json(f'{URL}/{laufend.id}/assign', {'veranstaltung_id': self.v_geplant.id},
                           user=self.sportleiter)
        self.assertEqual(r.status_code, 409)
        laufend.refresh_from_db()
        self.assertEqual(laufend.veranstaltung_id, self.v_laufend.id)

    def test_unauthentifiziert_401(self):
        eigen = self.make_mannschaft(verein=self.verein_a, sportjahr=2025)
        self.assertEqual(self.post_json(f'{URL}/{eigen.id}/unassign', {}).status_code, 401)


class AusrichterKaderTests(MannschaftScopingBase):
    def setUp(self):
        super().setUp()
        self.ausrichter = self.grant(self.make_user('aus'), *AUSRICHTER_PERMS)
        self.ausrichter.zugeordnete_vereine.add(self.verein_a)
        self.quelle = self.make_mannschaft(verein=self.verein_b, sportjahr=2025, nummer=1)
        self.ziel = self.make_mannschaft(verein=self.verein_b, sportjahr=2025, nummer=2)
        self.vm = self.make_mitglied(self.verein_b, 'Bea', 'Bogen')
        Mannschaftsmitglied.objects.create(mannschaft=self.quelle, vereinsmitglied=self.vm, rueckennummer=1)

    def _uebernehmen(self, user):
        return self.post_json(
            f'{URL}/{self.ziel.id}/uebernehme-schuetzen', {'quelle_mannschaft_id': self.quelle.id}, user=user,
        )

    def test_reiner_ausrichter_darf_kader_nicht_ersetzen(self):
        self.assertEqual(self._uebernehmen(self.ausrichter).status_code, 403)
        self.assertFalse(Mannschaftsmitglied.objects.filter(mannschaft=self.ziel).exists())

    def test_staff_und_sportleiter_des_vereins_duerfen(self):
        self.assertEqual(self._uebernehmen(self.staff).status_code, 200)
        sl = self.grant(self.make_user('slb'), *SPORTLEITER_PERMS)
        sl.zugeordnete_vereine.add(self.verein_b)
        self.assertEqual(self._uebernehmen(sl).status_code, 200)

    def test_doppelrolle_sportleiter_ausrichter_eigener_verein(self):
        doppel = self.grant(self.make_user('doppel'), *SPORTLEITER_PERMS, 'run_wettkampftag')
        doppel.zugeordnete_vereine.add(self.verein_b)
        self.assertEqual(self._uebernehmen(doppel).status_code, 200)

    def test_abgeschlossene_zielveranstaltung_gesperrt(self):
        abgeschlossen = self.make_veranstaltung(
            'Fertig', liga=self.make_liga('L3', region=self.region), phase=Veranstaltung.Phase.ABGESCHLOSSEN,
        )
        self.ziel.veranstaltung = abgeschlossen
        self.ziel.save()
        self.assertEqual(self._uebernehmen(self.staff).status_code, 409)

    def test_pool_nachmeldung_reiner_ausrichter_abgelehnt(self):
        pool = self.make_mannschaft(verein=self.verein_b, sportjahr=2025, nummer=3)
        Wettkampftag.objects.create(
            veranstaltung=self.v_geplant, tag=1, datum=datetime.date.today(), ausrichter=self.verein_a,
        )
        vm2 = self.make_mitglied(self.verein_b, 'Carl', 'Pfeil', nr='X99')
        r = self.post_json(f'{URL}/{pool.id}/mitglieder', {'vereinsmitglied_id': vm2.id, 'rueckennummer': 2},
                           user=self.ausrichter)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Mannschaftsmitglied.objects.filter(mannschaft=pool).exists())

    def test_pool_nachmeldung_doppelrolle_eigener_verein_bleibt_erlaubt(self):
        doppel = self.grant(self.make_user('doppel2'), *SPORTLEITER_PERMS, 'run_wettkampftag')
        doppel.zugeordnete_vereine.add(self.verein_b)
        pool = self.make_mannschaft(verein=self.verein_b, sportjahr=2025, nummer=3)
        vm2 = self.make_mitglied(self.verein_b, 'Dora', 'Pfeil', nr='X98')
        r = self.post_json(f'{URL}/{pool.id}/mitglieder', {'vereinsmitglied_id': vm2.id, 'rueckennummer': 2},
                           user=doppel)
        self.assertEqual(r.status_code, 200)
