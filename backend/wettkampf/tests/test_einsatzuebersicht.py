"""Tests für GET /veranstaltungen/{id}/einsatzuebersicht (Issue #31)."""
import datetime

from django.contrib.auth.models import Group

from tests_base import BaseAPITestCase
from vereinsverwaltung.models import Vereinsmitglied
from wettkampf.models import Mannschaft, Mannschaftsmitglied, Match, Passe


class EinsatzuebersichtSetup(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.disziplin_recurve = self.make_disziplin('Recurve')
        self.disziplin_compound = self.make_disziplin('Compound')

        Group.objects.get_or_create(name='Ligaleiter')
        self.ligaleiter = self.make_user('ligaleiter')
        self.grant(self.ligaleiter, 'change_liga')

        self.other_ligaleiter = self.make_user('other_ligaleiter')
        self.grant(self.other_ligaleiter, 'change_liga')

        self.liga = self.make_liga(name='Liga A', region=self.region, disziplin=self.disziplin_recurve)
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

        self.liga_compound = self.make_liga(name='Liga Compound', region=self.region, disziplin=self.disziplin_compound)

        self.va = self.make_veranstaltung(
            name='Veranstaltung A', liga=self.liga, ligaleiter=self.staff, sportjahr=2026,
        )
        self.va_zweite = self.make_veranstaltung(
            name='Veranstaltung B (Compound)', liga=self.liga_compound, ligaleiter=self.staff, sportjahr=2026,
        )

        self.verein = self.make_verein(name='Verein A', region=self.region, identifier='va')
        self.mannschaft = Mannschaft.objects.create(
            verein=self.verein, sportjahr=2026, nummer=1, veranstaltung=self.va,
        )
        self.mannschaft_zweite = Mannschaft.objects.create(
            verein=self.verein, sportjahr=2026, nummer=1, veranstaltung=self.va_zweite,
        )

        self.vm = Vereinsmitglied.objects.create(
            vorname='Max', nachname='Mustermann',
            geburtsdatum=datetime.date(1990, 1, 1), nationalitaet='DE',
            mitgliedsnummer='M001', verein=self.verein, beitrittsdatum=datetime.date(2020, 1, 1),
        )
        self.mm = Mannschaftsmitglied.objects.create(
            mannschaft=self.mannschaft, vereinsmitglied=self.vm, rueckennummer=1,
        )
        self.mm_zweite = Mannschaftsmitglied.objects.create(
            mannschaft=self.mannschaft_zweite, vereinsmitglied=self.vm, rueckennummer=1,
        )

        self.wtag1 = self.make_wettkampftag(veranstaltung=self.va, tag=1)
        self.match1 = Match.objects.create(
            wettkampftag=self.wtag1, nr=1, begegnung=1, mannschaft=self.mannschaft, scheibennummer=1,
        )

    def _url(self, va_id):
        return f'/api/veranstaltungen/{va_id}/einsatzuebersicht'


class EinsatzuebersichtPermissionTests(EinsatzuebersichtSetup):

    def test_unauthenticated_401(self):
        r = self.get(self._url(self.va.id))
        self.assertEqual(r.status_code, 401)

    def test_fremder_ligaleiter_403(self):
        r = self.get(self._url(self.va.id), user=self.other_ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_normaler_user_403(self):
        normal = self.make_user('normal')
        r = self.get(self._url(self.va.id), user=normal)
        self.assertEqual(r.status_code, 403)

    def test_staff_200(self):
        r = self.get(self._url(self.va.id), user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_eigener_ligaleiter_200(self):
        r = self.get(self._url(self.va.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)


class EinsatzuebersichtDataTests(EinsatzuebersichtSetup):

    def test_einsatz_wird_korrekt_ermittelt(self):
        Passe.objects.create(match=self.match1, mannschaftsmitglied=self.mm, lfd_nr=1, ringzahl_pfeil1=9,
                             ringzahl_pfeil2=9)

        r = self.get(self._url(self.va.id), user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        mitglied = data[0]
        self.assertEqual(mitglied['nachname'], 'Mustermann')
        self.assertEqual(mitglied['mannschaften_aktuell'], ['Verein A 1'])

        veranstaltungen = {v['veranstaltung_id']: v for v in mitglied['veranstaltungen']}
        self.assertEqual(veranstaltungen[self.va.id]['einsaetze'], [1])
        self.assertTrue(veranstaltungen[self.va.id]['gleiche_disziplin'])

        self.assertEqual(veranstaltungen[self.va_zweite.id]['einsaetze'], [])
        self.assertFalse(veranstaltungen[self.va_zweite.id]['gleiche_disziplin'])
        self.assertEqual(veranstaltungen[self.va_zweite.id]['disziplin'], 'Compound')

    def test_andere_veranstaltung_ohne_einsatz_zeigt_leere_liste(self):
        r = self.get(self._url(self.va.id), user=self.ligaleiter)
        data = r.json()
        veranstaltungen = {v['veranstaltung_id']: v for v in data[0]['veranstaltungen']}
        self.assertEqual(veranstaltungen[self.va_zweite.id]['einsaetze'], [])

    def test_anderes_sportjahr_wird_nicht_beruecksichtigt(self):
        liga_alt = self.make_liga(name='Liga Alt', region=self.region, disziplin=self.disziplin_recurve)
        va_alt = self.make_veranstaltung(
            name='Veranstaltung Alt', liga=liga_alt, ligaleiter=self.staff, sportjahr=2020,
        )
        mannschaft_alt = Mannschaft.objects.create(
            verein=self.verein, sportjahr=2020, nummer=1, veranstaltung=va_alt,
        )
        Mannschaftsmitglied.objects.create(mannschaft=mannschaft_alt, vereinsmitglied=self.vm, rueckennummer=1)

        r = self.get(self._url(self.va.id), user=self.ligaleiter)
        data = r.json()
        veranstaltungs_ids = {v['veranstaltung_id'] for v in data[0]['veranstaltungen']}
        self.assertNotIn(va_alt.id, veranstaltungs_ids)
