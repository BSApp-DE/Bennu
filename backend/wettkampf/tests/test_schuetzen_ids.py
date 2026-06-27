"""Tests für PATCH /extern/matches/{id}: schuetzen_ids-Unterstützung (Issue #46)."""
import datetime
import json

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied
from wettkampf.models import (
    Liga, Mannschaft, Mannschaftsmitglied, Match, Passe, Wettkampftag, WettkampftagToken,
)


class ExternSchuetzenIdsTests(BaseAPITestCase):
    """PATCH /api/extern/matches/{id}: Schützenaufstellung ohne Pfeilwerte speichern."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.v1 = self.make_verein(region=self.region, name='V1', identifier='v1')
        self.v2 = self.make_verein(region=self.region, name='V2', identifier='v2')

        liga = self.make_liga(region=self.region, modus=Liga.Modus.SATZSYSTEM)
        veranstaltung = self.make_veranstaltung(liga=liga, groesse=4)
        self.wtag = Wettkampftag.objects.create(
            veranstaltung=veranstaltung, tag=1, datum=datetime.date.today(),
        )
        self.token = WettkampftagToken.create_for(self.wtag, None)
        self.token.save()

        self.m_home = Mannschaft.objects.create(
            verein=self.v1, sportjahr=2025, nummer=1, veranstaltung=veranstaltung
        )
        self.m_away = Mannschaft.objects.create(
            verein=self.v2, sportjahr=2025, nummer=1, veranstaltung=veranstaltung
        )

        self.vms_home = []
        for i in range(3):
            vm = Vereinsmitglied.objects.create(
                vorname=f'H{i}', nachname='Heim',
                geburtsdatum=datetime.date(1990, 1, 1),
                nationalitaet='DE', mitgliedsnummer=f'H00{i}',
                verein=self.v1, beitrittsdatum=datetime.date(2020, 1, 1),
            )
            self.vms_home.append(vm)
        self.mms_home = [
            Mannschaftsmitglied.objects.create(mannschaft=self.m_home, vereinsmitglied=vm, rueckennummer=i + 1)
            for i, vm in enumerate(self.vms_home)
        ]

        self.match_home = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=self.m_home, scheibennummer=1,
        )
        self.match_away = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=self.m_away, scheibennummer=2,
        )

    def _patch(self, match_id, payload):
        return self.client.patch(
            f'/api/extern/matches/{match_id}',
            data=json.dumps(payload), content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.token.token}',
        )

    def test_schuetzen_ids_creates_null_passen(self):
        """schuetzen_ids ohne passen legt 15 Null-Passen an (3 Schützen × 5 Sätze)."""
        ids = [mm.id for mm in self.mms_home]
        resp = self._patch(self.match_home.id, {'schuetzen_ids': ids})
        self.assertEqual(resp.status_code, 200)

        passen = list(Passe.objects.filter(match=self.match_home).order_by('mannschaftsmitglied_id', 'lfd_nr'))
        self.assertEqual(len(passen), 15)
        for p in passen:
            self.assertIsNone(p.ringzahl_pfeil1)
            self.assertIsNone(p.ringzahl_pfeil2)

    def test_schuetzen_ids_respects_order(self):
        """Die Reihenfolge in schuetzen_ids bestimmt die Schussposition."""
        ids = [mm.id for mm in reversed(self.mms_home)]
        self._patch(self.match_home.id, {'schuetzen_ids': ids})

        passen = list(Passe.objects.filter(match=self.match_home, lfd_nr=1).order_by('id'))
        saved_mm_ids = [p.mannschaftsmitglied_id for p in passen]
        self.assertEqual(saved_mm_ids, ids)

    def test_schuetzen_ids_404_on_foreign_member(self):
        """ID aus einer fremden Mannschaft → 404."""
        vm_away = Vereinsmitglied.objects.create(
            vorname='X', nachname='Away',
            geburtsdatum=datetime.date(1990, 1, 1),
            nationalitaet='DE', mitgliedsnummer='A001',
            verein=self.v2, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        mm_away = Mannschaftsmitglied.objects.create(
            mannschaft=self.m_away, vereinsmitglied=vm_away, rueckennummer=1
        )
        resp = self._patch(self.match_home.id, {'schuetzen_ids': [mm_away.id]})
        self.assertEqual(resp.status_code, 404)

    def test_passen_take_precedence_over_schuetzen_ids(self):
        """Wenn passen belegt ist, wird schuetzen_ids ignoriert."""
        ids = [mm.id for mm in self.mms_home]
        mm = self.mms_home[0]
        payload = {
            'schuetzen_ids': ids,
            'passen': [
                {'mannschaftsmitglied_id': mm.id, 'lfd_nr': 1,
                 'ringzahl_pfeil1': 9, 'ringzahl_pfeil2': 8},
            ],
        }
        resp = self._patch(self.match_home.id, payload)
        self.assertEqual(resp.status_code, 200)

        passen = list(Passe.objects.filter(match=self.match_home))
        self.assertEqual(len(passen), 1)
        self.assertEqual(passen[0].ringzahl_pfeil1, 9)

    def test_empty_both_clears_passen(self):
        """Weder schuetzen_ids noch passen → alle Passen werden gelöscht (Bestandsverhalten)."""
        Passe.objects.create(
            match=self.match_home, mannschaftsmitglied=self.mms_home[0],
            lfd_nr=1, ringzahl_pfeil1=9, ringzahl_pfeil2=8,
        )
        resp = self._patch(self.match_home.id, {'passen': []})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Passe.objects.filter(match=self.match_home).count(), 0)

    def test_schuetzen_ids_scoring_stays_null(self):
        """Nach schuetzen_ids-Save sind satzpunkte=0 und matchpunkte=null."""
        ids = [mm.id for mm in self.mms_home]
        self._patch(self.match_home.id, {'schuetzen_ids': ids})

        self.match_home.refresh_from_db()
        self.assertEqual(self.match_home.satzpunkte, 0)
        self.assertIsNone(self.match_home.matchpunkte)
