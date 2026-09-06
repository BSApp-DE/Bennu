"""Tests für Schusszettel-API, Mannschaftsmitglieder und Scoring-Integration."""
import datetime

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied
from wettkampf.models import (
    Veranstaltung, Mannschaft, Mannschaftsmitglied, Match, Passe,
)

MANNSCHAFTEN_URL = '/api/mannschaften'
MITGLIEDER_URL = '/api/mannschaftsmitglieder'
SCHUSSZETTEL_URL = '/api/schusszettel'


class FullMatchSetup(BaseAPITestCase):
    """Vollständige Fixture: 2 Mannschaften, 2 Mitglieder, 1 Match-Paar."""

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        region = self.make_region()
        self.v1 = self.make_verein(region=region, name='Heim', identifier='heim')
        self.v2 = self.make_verein(region=region, name='Gast', identifier='gast')
        self.veranstaltung = self.make_veranstaltung(
            ligaleiter=self.staff, groesse=4,
        )
        self.veranstaltung.phase = Veranstaltung.Phase.LAUFEND
        self.veranstaltung.save()
        self.wtag = self.make_wettkampftag(veranstaltung=self.veranstaltung)
        self.m_home = Mannschaft.objects.create(
            verein=self.v1, sportjahr=2025, nummer=1, veranstaltung=self.veranstaltung,
        )
        self.m_away = Mannschaft.objects.create(
            verein=self.v2, sportjahr=2025, nummer=1, veranstaltung=self.veranstaltung,
        )
        self.vm_home = Vereinsmitglied.objects.create(
            vorname='Hans', nachname='Heim',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='H001', verein=self.v1, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        self.vm_away = Vereinsmitglied.objects.create(
            vorname='Gerd', nachname='Gast',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='G001', verein=self.v2, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        self.mm_home = Mannschaftsmitglied.objects.create(
            mannschaft=self.m_home, vereinsmitglied=self.vm_home, rueckennummer=1,
        )
        self.mm_away = Mannschaftsmitglied.objects.create(
            mannschaft=self.m_away, vereinsmitglied=self.vm_away, rueckennummer=1,
        )
        self.match_home = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=self.m_home, scheibennummer=1,
        )
        self.match_away = Match.objects.create(
            wettkampftag=self.wtag, nr=1, begegnung=1,
            mannschaft=self.m_away, scheibennummer=2,
        )


class MannschaftsmitgliedAPITests(FullMatchSetup):
    """Tests für Mitglieder einer Mannschaft."""

    def test_list_mitglieder(self):
        r = self.get(f'{MANNSCHAFTEN_URL}/{self.m_home.id}/mitglieder', user=self.staff)
        self.assertEqual(r.status_code, 200)
        names = [m['vereinsmitglied_name'] for m in r.json()]
        self.assertIn('Hans Heim', names)

    def test_list_mitglieder_not_found(self):
        r = self.get(f'{MANNSCHAFTEN_URL}/999999/mitglieder', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_add_mitglied(self):
        vm2 = Vereinsmitglied.objects.create(
            vorname='Eva', nachname='Extra',
            geburtsdatum=datetime.date(1995, 3, 3), nationalitaet='DE',
            mitgliedsnummer='E001', verein=self.v1, beitrittsdatum=datetime.date(2021, 1, 1),
        )
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.m_home.id}/mitglieder',
            {'vereinsmitglied_id': vm2.id, 'rueckennummer': 2},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Mannschaftsmitglied.objects.filter(mannschaft=self.m_home, vereinsmitglied=vm2).exists())

    def test_add_mitglied_duplicate_rejected(self):
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.m_home.id}/mitglieder',
            {'vereinsmitglied_id': self.vm_home.id, 'rueckennummer': 99},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 409)

    def test_add_mitglied_in_abgeschlossener_veranstaltung_rejected(self):
        self.veranstaltung.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.veranstaltung.save()
        vm_new = Vereinsmitglied.objects.create(
            vorname='Max', nachname='Neu',
            geburtsdatum=datetime.date(1998, 1, 1), nationalitaet='DE',
            mitgliedsnummer='N001', verein=self.v1, beitrittsdatum=datetime.date(2022, 1, 1),
        )
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.m_home.id}/mitglieder',
            {'vereinsmitglied_id': vm_new.id, 'rueckennummer': 5},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 409)

    def test_add_mitglied_in_laufend_benachrichtigt_ligaleiter(self):
        # Issue #34 — Nachmeldung während Laufend löst automatische Ligaleiter-Nachricht aus.
        from nachrichten.models import Nachricht
        ligaleiter = self.grant(self.make_user('ll_nachmeldung'), 'change_liga')
        self.veranstaltung.liga.verantwortlicher = ligaleiter
        self.veranstaltung.liga.save()
        vm_new = Vereinsmitglied.objects.create(
            vorname='Nachmelde', nachname='Schuetze',
            geburtsdatum=datetime.date(1999, 1, 1), nationalitaet='DE',
            mitgliedsnummer='NM001', verein=self.v1, beitrittsdatum=datetime.date(2023, 1, 1),
        )
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.m_home.id}/mitglieder',
            {'vereinsmitglied_id': vm_new.id, 'rueckennummer': 9},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Nachricht.objects.filter(empfaenger=ligaleiter).count(), 1)
        self.assertIn('Nachmelde Schuetze', Nachricht.objects.get(empfaenger=ligaleiter).text)

    def test_add_mitglied_in_geplant_keine_benachrichtigung(self):
        from nachrichten.models import Nachricht
        ligaleiter = self.grant(self.make_user('ll_geplant'), 'change_liga')
        self.veranstaltung.liga.verantwortlicher = ligaleiter
        self.veranstaltung.liga.save()
        self.veranstaltung.phase = Veranstaltung.Phase.GEPLANT
        self.veranstaltung.save()
        vm_new = Vereinsmitglied.objects.create(
            vorname='Geplant', nachname='Schuetze',
            geburtsdatum=datetime.date(1999, 1, 1), nationalitaet='DE',
            mitgliedsnummer='GP001', verein=self.v1, beitrittsdatum=datetime.date(2023, 1, 1),
        )
        r = self.post_json(
            f'{MANNSCHAFTEN_URL}/{self.m_home.id}/mitglieder',
            {'vereinsmitglied_id': vm_new.id, 'rueckennummer': 9},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Nachricht.objects.filter(empfaenger=ligaleiter).count(), 0)

    def test_add_mitglied_benachrichtigung_fehler_bricht_response_nicht(self):
        # Best-effort: ein Fehler beim Erstellen der Nachricht darf die Nachmeldung nicht scheitern lassen.
        from unittest.mock import patch
        ligaleiter = self.grant(self.make_user('ll_fehler'), 'change_liga')
        self.veranstaltung.liga.verantwortlicher = ligaleiter
        self.veranstaltung.liga.save()
        vm_new = Vereinsmitglied.objects.create(
            vorname='Fehler', nachname='Schuetze',
            geburtsdatum=datetime.date(1999, 1, 1), nationalitaet='DE',
            mitgliedsnummer='FE001', verein=self.v1, beitrittsdatum=datetime.date(2023, 1, 1),
        )
        with patch(
            'wettkampf.api.mannschaft.benachrichtige_ligaleiter_nachmeldung',
            side_effect=RuntimeError('boom'),
        ):
            r = self.post_json(
                f'{MANNSCHAFTEN_URL}/{self.m_home.id}/mitglieder',
                {'vereinsmitglied_id': vm_new.id, 'rueckennummer': 9},
                user=self.staff,
            )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Mannschaftsmitglied.objects.filter(mannschaft=self.m_home, vereinsmitglied=vm_new).exists())

    def test_update_rueckennummer_in_laufend_rejected(self):
        # Veranstaltung ist in Phase LAUFEND → Rückennummern gesperrt
        r = self.patch_json(
            f'{MITGLIEDER_URL}/{self.mm_home.id}',
            {'rueckennummer': 99},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 409)

    def test_update_rueckennummer_in_geplant_allowed(self):
        self.veranstaltung.phase = Veranstaltung.Phase.GEPLANT
        self.veranstaltung.save()
        r = self.patch_json(
            f'{MITGLIEDER_URL}/{self.mm_home.id}',
            {'rueckennummer': 7},
            user=self.staff,
        )
        self.assertEqual(r.status_code, 200)

    def test_remove_mitglied(self):
        self.veranstaltung.phase = Veranstaltung.Phase.GEPLANT
        self.veranstaltung.save()
        r = self.delete(f'{MITGLIEDER_URL}/{self.mm_home.id}', user=self.staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Mannschaftsmitglied.objects.filter(pk=self.mm_home.pk).exists())

    def test_remove_mitglied_in_laufend_rejected(self):
        r = self.delete(f'{MITGLIEDER_URL}/{self.mm_home.id}', user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_remove_mitglied_not_found(self):
        r = self.delete(f'{MITGLIEDER_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_mannschaft_mitglieder_forbidden(self):
        user = self.make_user('noright')
        r = self.get(f'{MANNSCHAFTEN_URL}/{self.m_home.id}/mitglieder', user=user)
        self.assertEqual(r.status_code, 403)


class SchusszettelGetTests(FullMatchSetup):

    def test_get_begegnung(self):
        r = self.get(f'{SCHUSSZETTEL_URL}/{self.match_home.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data['nr'], 1)
        self.assertEqual(data['begegnung'], 1)
        self.assertIn('match_home', data)
        self.assertIn('match_away', data)

    def test_get_begegnung_not_found(self):
        r = self.get(f'{SCHUSSZETTEL_URL}/999999', user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_get_begegnung_forbidden(self):
        user = self.make_user('noright')
        r = self.get(f'{SCHUSSZETTEL_URL}/{self.match_home.id}', user=user)
        self.assertEqual(r.status_code, 403)


class SchusszettelLigaleiterScopingUndPhaseTests(FullMatchSetup):
    """Issue #27 — Ligaleiter-Scoping auf save_schusszettel (analog Schwester-Controllern)
    + Phase-Freeze: Speichern nur in Phase Laufend möglich (weder Geplant noch Abgeschlossen)."""

    def _save_payload(self):
        return {
            'match_home': {
                'id': self.match_home.id,
                'strafpunkte_satz1': 0, 'strafpunkte_satz2': 0,
                'strafpunkte_satz3': 0, 'strafpunkte_satz4': 0,
                'strafpunkte_satz5': 0,
                'passen': [],
            },
            'match_away': {
                'id': self.match_away.id,
                'strafpunkte_satz1': 0, 'strafpunkte_satz2': 0,
                'strafpunkte_satz3': 0, 'strafpunkte_satz4': 0,
                'strafpunkte_satz5': 0,
                'passen': [],
            },
        }

    def test_ligaleiter_fremder_liga_forbidden(self):
        fremder_ligaleiter = self.make_user('fremder_ll')
        fremder_ligaleiter = self.grant(fremder_ligaleiter, 'change_liga', 'change_match')
        andere_liga = self.make_liga(name='Andere Liga')
        andere_liga.verantwortlicher = fremder_ligaleiter
        andere_liga.save()
        r = self.post_json(SCHUSSZETTEL_URL, self._save_payload(), user=fremder_ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_ligaleiter_eigener_liga_ok(self):
        ligaleiter = self.make_user('eigener_ll')
        ligaleiter = self.grant(ligaleiter, 'change_liga', 'change_match')
        self.veranstaltung.liga.verantwortlicher = ligaleiter
        self.veranstaltung.liga.save()
        r = self.post_json(SCHUSSZETTEL_URL, self._save_payload(), user=ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_speichern_in_phase_geplant_rejected(self):
        self.veranstaltung.phase = Veranstaltung.Phase.GEPLANT
        self.veranstaltung.save()
        r = self.post_json(SCHUSSZETTEL_URL, self._save_payload(), user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_speichern_in_phase_abgeschlossen_rejected(self):
        self.veranstaltung.phase = Veranstaltung.Phase.ABGESCHLOSSEN
        self.veranstaltung.save()
        r = self.post_json(SCHUSSZETTEL_URL, self._save_payload(), user=self.staff)
        self.assertEqual(r.status_code, 409)


class SchusszettelSaveTests(FullMatchSetup):

    def _passe_data(self, mm_id, lfd_nr, p1=9, p2=8):
        return {
            'mannschaftsmitglied_id': mm_id,
            'lfd_nr': lfd_nr,
            'ringzahl_pfeil1': p1,
            'ringzahl_pfeil2': p2,
        }

    def _save_payload(self, home_passen=None, away_passen=None):
        return {
            'match_home': {
                'id': self.match_home.id,
                'strafpunkte_satz1': 0, 'strafpunkte_satz2': 0,
                'strafpunkte_satz3': 0, 'strafpunkte_satz4': 0,
                'strafpunkte_satz5': 0,
                'passen': home_passen or [],
            },
            'match_away': {
                'id': self.match_away.id,
                'strafpunkte_satz1': 0, 'strafpunkte_satz2': 0,
                'strafpunkte_satz3': 0, 'strafpunkte_satz4': 0,
                'strafpunkte_satz5': 0,
                'passen': away_passen or [],
            },
        }

    def test_save_schusszettel_empty(self):
        r = self.post_json(SCHUSSZETTEL_URL, self._save_payload(), user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.match_home.refresh_from_db()
        self.assertIsNone(self.match_home.matchpunkte)  # keine Passen → keine Wertung

    def test_save_schusszettel_with_passen(self):
        passen_home = [self._passe_data(self.mm_home.id, i, 10, 10) for i in range(1, 6)]
        passen_away = [self._passe_data(self.mm_away.id, i, 5, 5) for i in range(1, 6)]
        r = self.post_json(SCHUSSZETTEL_URL, self._save_payload(passen_home, passen_away), user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.match_home.refresh_from_db()
        self.assertEqual(self.match_home.matchpunkte, 2)
        self.assertEqual(self.match_away.refresh_from_db() or self.match_away.matchpunkte, 0)

    def test_save_schusszettel_replaces_passen(self):
        # Erste Speicherung
        passen_home = [self._passe_data(self.mm_home.id, 1, 8, 8)]
        self.post_json(SCHUSSZETTEL_URL, self._save_payload(passen_home, []), user=self.staff)
        self.assertEqual(Passe.objects.filter(match=self.match_home).count(), 1)
        # Zweite Speicherung mit anderen Werten
        passen_home_new = [self._passe_data(self.mm_home.id, 1, 10, 10)]
        self.post_json(SCHUSSZETTEL_URL, self._save_payload(passen_home_new, []), user=self.staff)
        # Alte Passen sollen ersetzt sein → immer noch 1
        self.assertEqual(Passe.objects.filter(match=self.match_home).count(), 1)
        self.assertEqual(Passe.objects.get(match=self.match_home).ringzahl_pfeil1, 10)

    def test_save_schusszettel_with_strafpunkte(self):
        passen_home = [self._passe_data(self.mm_home.id, 1, 10, 10)]
        passen_away = [self._passe_data(self.mm_away.id, 1, 8, 8)]
        payload = self._save_payload(passen_home, passen_away)
        payload['match_home']['strafpunkte_satz1'] = 5  # 20 - 5 = 15 < 16 → Away gewinnt
        r = self.post_json(SCHUSSZETTEL_URL, payload, user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.match_away.refresh_from_db()
        self.assertEqual(self.match_away.satzpunkte, 2)

    def test_save_schusszettel_forbidden(self):
        user = self.make_user('noright')
        r = self.post_json(SCHUSSZETTEL_URL, self._save_payload(), user=user)
        self.assertEqual(r.status_code, 403)

    def test_save_schusszettel_match_not_found(self):
        payload = {
            'match_home': {
                'id': 999999,
                'strafpunkte_satz1': 0, 'strafpunkte_satz2': 0,
                'strafpunkte_satz3': 0, 'strafpunkte_satz4': 0,
                'strafpunkte_satz5': 0,
                'passen': [],
            },
            'match_away': {
                'id': self.match_away.id,
                'strafpunkte_satz1': 0, 'strafpunkte_satz2': 0,
                'strafpunkte_satz3': 0, 'strafpunkte_satz4': 0,
                'strafpunkte_satz5': 0,
                'passen': [],
            },
        }
        r = self.post_json(SCHUSSZETTEL_URL, payload, user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_save_schusszettel_mismatched_matches_rejected(self):
        # Zweite Begegnung erstellen (nr=2)
        other_home = Match.objects.create(
            wettkampftag=self.wtag, nr=2, begegnung=2,
            mannschaft=self.m_home, scheibennummer=3,
        )
        other_away = Match.objects.create(
            wettkampftag=self.wtag, nr=2, begegnung=2,
            mannschaft=self.m_away, scheibennummer=4,
        )
        payload = {
            'match_home': {
                'id': self.match_home.id,  # Begegnung 1
                'strafpunkte_satz1': 0, 'strafpunkte_satz2': 0,
                'strafpunkte_satz3': 0, 'strafpunkte_satz4': 0,
                'strafpunkte_satz5': 0, 'passen': [],
            },
            'match_away': {
                'id': other_away.id,  # Begegnung 2 → mismatch
                'strafpunkte_satz1': 0, 'strafpunkte_satz2': 0,
                'strafpunkte_satz3': 0, 'strafpunkte_satz4': 0,
                'strafpunkte_satz5': 0, 'passen': [],
            },
        }
        r = self.post_json(SCHUSSZETTEL_URL, payload, user=self.staff)
        self.assertEqual(r.status_code, 400)
