"""Tests für die Nachrichten-Berechtigungsmatrix (Issue #98)."""
from nachrichten.models import Nachricht
from nachrichten.utils import (
    benachrichtige_ligaleiter_nachmeldung, kann_nachricht_senden_an, ligaleiter_optionen_fuer,
    sportleiter_der_veranstaltung,
)
from tests_base import BaseAPITestCase


class KannNachrichtSendenAnTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.region_a = self.make_region('Region A')
        self.region_b = self.make_region('Region B')
        self.liga_a = self.make_liga(name='Liga A', region=self.region_a)
        self.liga_b = self.make_liga(name='Liga B', region=self.region_b)

        self.ligaleiter_a = self.grant(self.make_user('ligaleiter_a'), 'change_liga')
        self.liga_a.verantwortlicher = self.ligaleiter_a
        self.liga_a.save()

        self.ligaleiter_b = self.grant(self.make_user('ligaleiter_b'), 'change_liga')
        self.liga_b.verantwortlicher = self.ligaleiter_b
        self.liga_b.save()

        self.verein_a = self.make_verein(name='Verein A', region=self.region_a)
        self.sportleiter_a = self.grant(self.make_user('sportleiter_a'), 'manage_own_verein')
        self.verein_a.mitarbeiter.add(self.sportleiter_a)

        self.ausrichter_a = self.grant(self.make_user('ausrichter_a'), 'run_wettkampftag')
        self.verein_a.mitarbeiter.add(self.ausrichter_a)

        self.staff = self.make_staff()
        self.normal_user = self.make_user('normal')

    def test_jeder_darf_admin_anschreiben(self):
        self.assertTrue(kann_nachricht_senden_an(self.normal_user, self.staff))

    def test_admin_darf_jeden_anschreiben(self):
        self.assertTrue(kann_nachricht_senden_an(self.staff, self.normal_user))

    def test_ligaleiter_darf_sportleiter_in_eigener_region_anschreiben(self):
        self.assertTrue(kann_nachricht_senden_an(self.ligaleiter_a, self.sportleiter_a))

    def test_ligaleiter_darf_sportleiter_ausserhalb_eigener_region_nicht_anschreiben(self):
        self.assertFalse(kann_nachricht_senden_an(self.ligaleiter_b, self.sportleiter_a))

    def test_sportleiter_darf_eigenen_ligaleiter_anschreiben(self):
        self.assertTrue(kann_nachricht_senden_an(self.sportleiter_a, self.ligaleiter_a))

    def test_ausrichter_darf_eigenen_ligaleiter_anschreiben(self):
        self.assertTrue(kann_nachricht_senden_an(self.ausrichter_a, self.ligaleiter_a))

    def test_sportleiter_darf_fremden_ligaleiter_nicht_anschreiben(self):
        self.assertFalse(kann_nachricht_senden_an(self.sportleiter_a, self.ligaleiter_b))

    def test_sportleiter_darf_sportleiter_nicht_anschreiben(self):
        anderer_sportleiter = self.grant(self.make_user('anderer_sportleiter'), 'manage_own_verein')
        self.assertFalse(kann_nachricht_senden_an(self.sportleiter_a, anderer_sportleiter))

    def test_sportleiter_darf_ausrichter_nicht_anschreiben(self):
        self.assertFalse(kann_nachricht_senden_an(self.sportleiter_a, self.ausrichter_a))

    def test_ligaleiter_darf_ligaleiter_nicht_anschreiben(self):
        self.assertFalse(kann_nachricht_senden_an(self.ligaleiter_a, self.ligaleiter_b))

    def test_niemand_darf_sich_selbst_anschreiben(self):
        self.assertFalse(kann_nachricht_senden_an(self.sportleiter_a, self.sportleiter_a))


class SportleiterDerVeranstaltungTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.veranstaltung = self.make_veranstaltung(ligaleiter=self.staff)
        self.andere_veranstaltung = self.make_veranstaltung(
            liga=self.make_liga(name='Andere Liga'), ligaleiter=self.staff,
        )

        self.verein_a = self.make_verein(name='Verein A')
        self.verein_b = self.make_verein(name='Verein B')
        self.verein_c = self.make_verein(name='Verein C')

        self.sportleiter_a = self.make_user('sportleiter_a')
        self.grant(self.sportleiter_a, 'manage_own_verein')
        self.verein_a.mitarbeiter.add(self.sportleiter_a)

        self.sportleiter_b = self.make_user('sportleiter_b')
        self.grant(self.sportleiter_b, 'manage_own_verein')
        self.verein_b.mitarbeiter.add(self.sportleiter_b)

        self.sportleiter_c = self.make_user('sportleiter_c')
        self.grant(self.sportleiter_c, 'manage_own_verein')
        self.verein_c.mitarbeiter.add(self.sportleiter_c)

        self.make_mannschaft(verein=self.verein_a, veranstaltung=self.veranstaltung)
        self.make_mannschaft(verein=self.verein_b, veranstaltung=self.veranstaltung, nummer=2)
        self.make_mannschaft(verein=self.verein_c, veranstaltung=self.andere_veranstaltung)

    def test_liefert_nur_sportleiter_der_gegebenen_veranstaltung(self):
        result = set(sportleiter_der_veranstaltung(self.veranstaltung).values_list('username', flat=True))
        self.assertEqual(result, {'sportleiter_a', 'sportleiter_b'})

    def test_schliesst_sportleiter_anderer_veranstaltung_aus(self):
        result = set(sportleiter_der_veranstaltung(self.veranstaltung).values_list('username', flat=True))
        self.assertNotIn('sportleiter_c', result)


class LigaleiterOptionenFuerTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.liga = self.make_liga(name='Liga A')
        self.ligaleiter = self.make_user('ligaleiter')
        self.grant(self.ligaleiter, 'change_liga')
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        self.verein = self.make_verein(name='Verein A')
        self.sportleiter = self.make_user('sportleiter')
        self.grant(self.sportleiter, 'manage_own_verein')
        self.verein.mitarbeiter.add(self.sportleiter)
        self.make_mannschaft(verein=self.verein, veranstaltung=self.veranstaltung)

    def test_liefert_ligaleiter_der_liga_mit_eigener_mannschaft(self):
        result = set(ligaleiter_optionen_fuer(self.sportleiter).values_list('username', flat=True))
        self.assertEqual(result, {'ligaleiter'})

    def test_ohne_mannschaft_leere_menge(self):
        anderer_sportleiter = self.make_user('sportleiter_ohne_team')
        self.grant(anderer_sportleiter, 'manage_own_verein')
        result = set(ligaleiter_optionen_fuer(anderer_sportleiter).values_list('username', flat=True))
        self.assertEqual(result, set())


class BenachrichtigeLigaleiterNachmeldungTests(BaseAPITestCase):
    """Issue #34 — automatische Ligaleiter-Benachrichtigung bei Nachmeldung während Laufend."""

    def setUp(self):
        super().setUp()
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)
        self.verein = self.make_verein(region=self.region)
        self.veranstaltung = self.make_veranstaltung(liga=self.liga)
        self.mannschaft = self.make_mannschaft(verein=self.verein, veranstaltung=self.veranstaltung)
        self.vereinsmitglied = self.make_mitglied(verein=self.verein, vorname='Neu', nachname='Geschuetze')
        self.akteur = self.make_user('nachmelder')

    def test_erstellt_nachricht_fuer_verantwortlichen(self):
        verantwortlicher = self.grant(self.make_user('ligaleiter_v'), 'change_liga')
        self.liga.verantwortlicher = verantwortlicher
        self.liga.save()

        benachrichtige_ligaleiter_nachmeldung(self.mannschaft, self.vereinsmitglied, self.akteur)

        nachrichten = Nachricht.objects.filter(empfaenger=verantwortlicher)
        self.assertEqual(nachrichten.count(), 1)
        n = nachrichten.first()
        self.assertIsNone(n.sender)
        self.assertIn('Neu Geschuetze', n.text)
        self.assertIn(self.verein.name, n.betreff)
        self.assertIsNone(n.broadcast_gruppe)

    def test_erstellt_nachrichten_fuer_verantwortlichen_und_co_verantwortliche(self):
        verantwortlicher = self.grant(self.make_user('ligaleiter_v2'), 'change_liga')
        co1 = self.grant(self.make_user('ligaleiter_co1'), 'change_liga')
        co2 = self.grant(self.make_user('ligaleiter_co2'), 'change_liga')
        self.liga.verantwortlicher = verantwortlicher
        self.liga.save()
        self.liga.co_verantwortliche.add(co1, co2)

        benachrichtige_ligaleiter_nachmeldung(self.mannschaft, self.vereinsmitglied, self.akteur)

        self.assertEqual(Nachricht.objects.filter(empfaenger=verantwortlicher).count(), 1)
        self.assertEqual(Nachricht.objects.filter(empfaenger=co1).count(), 1)
        self.assertEqual(Nachricht.objects.filter(empfaenger=co2).count(), 1)
        gruppen = set(Nachricht.objects.filter(
            empfaenger__in=[verantwortlicher, co1, co2],
        ).values_list('broadcast_gruppe', flat=True))
        self.assertEqual(len(gruppen), 1)
        self.assertIsNotNone(next(iter(gruppen)))

    def test_schliesst_akteur_aus_wenn_selbst_ligaleiter(self):
        ligaleiter_akteur = self.grant(self.make_user('ligaleiter_akteur'), 'change_liga')
        self.liga.verantwortlicher = ligaleiter_akteur
        self.liga.save()

        benachrichtige_ligaleiter_nachmeldung(self.mannschaft, self.vereinsmitglied, ligaleiter_akteur)

        self.assertEqual(Nachricht.objects.count(), 0)

    def test_kein_empfaenger_kein_fehler(self):
        # Liga ohne verantwortlicher und ohne co_verantwortliche — stiller No-Op.
        benachrichtige_ligaleiter_nachmeldung(self.mannschaft, self.vereinsmitglied, self.akteur)
        self.assertEqual(Nachricht.objects.count(), 0)

    def test_verantwortlicher_gleich_co_verantwortlicher_kein_duplikat(self):
        verantwortlicher = self.grant(self.make_user('ligaleiter_v3'), 'change_liga')
        self.liga.verantwortlicher = verantwortlicher
        self.liga.save()
        self.liga.co_verantwortliche.add(verantwortlicher)

        benachrichtige_ligaleiter_nachmeldung(self.mannschaft, self.vereinsmitglied, self.akteur)

        self.assertEqual(Nachricht.objects.filter(empfaenger=verantwortlicher).count(), 1)
