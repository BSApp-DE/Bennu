"""Tests für `seed_training_uebung` (Schulungsinstanz, Reset + Ausgangszustand je Übung)."""

import os
from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from nachrichten.models import Nachricht
from vereinsverwaltung.management.commands._training_daten import begegnung_saetze
from vereinsverwaltung.models import Verein, Vereinsmitglied
from wettkampf.models import Mannschaft, Match, Passe, Veranstaltung, Wettkampftag

User = get_user_model()


@override_settings(DEBUG=True)
@mock.patch.dict(os.environ, {'TRAINING_PASSWORD': 'x-test-pw-123'})
class SeedTrainingUebungTests(TestCase):
    def setUp(self):
        call_command('seed_roles', stdout=mock.MagicMock())

    def seed(self, n):
        call_command('seed_training_uebung', n, stdout=mock.MagicMock())

    def test_uebung_1_bis_3_basis_ohne_veranstaltung(self):
        for n in (1, 2, 3):
            self.seed(n)
            self.assertEqual(Verein.objects.count(), 7)
            self.assertEqual(Vereinsmitglied.objects.count(), 35)
            self.assertEqual(Veranstaltung.objects.count(), 0)

    def test_uebung_4_pool_mit_drei_mannschaften(self):
        self.seed(4)
        va = Veranstaltung.objects.get()
        self.assertEqual(va.phase, Veranstaltung.Phase.GEPLANT)
        self.assertEqual(va.groesse, 4)
        self.assertEqual(Wettkampftag.objects.filter(veranstaltung=va).count(), 2)
        self.assertEqual(Mannschaft.objects.count(), 3)
        self.assertFalse(Mannschaft.objects.exclude(veranstaltung=None).exists())
        self.assertFalse(Mannschaft.objects.filter(verein__identifier='TRAIN001').exists())

    def test_uebung_4b_vorjahr_mit_ober_und_unterliga(self):
        from wettkampf.api.scoring import _get_tabelle
        from wettkampf.models import Liga

        self.seed('4b')
        jahr = date.today().year
        eigene = Liga.objects.get(name='Trainingsliga Recurve')
        ober = Liga.objects.get(name='Trainings-Oberliga Recurve')
        unter = Liga.objects.get(name='Trainings-Unterliga Recurve')
        # Hierarchie: Oberliga → eigene Liga → Unterliga
        self.assertEqual(eigene.uebergeordnete_liga_id, ober.id)
        self.assertEqual(unter.uebergeordnete_liga_id, eigene.id)

        # Aktuelle Veranstaltung ist leer: keine Mannschaften, auch nicht im Pool
        aktuell = Veranstaltung.objects.get(liga=eigene, sportjahr=jahr)
        self.assertEqual(aktuell.phase, Veranstaltung.Phase.GEPLANT)
        self.assertEqual(Mannschaft.objects.filter(sportjahr=jahr).count(), 0)

        # Drei abgeschlossene Vorjahressaisons mit je 4 Mannschaften (Kader 4–5) und Endtabelle
        erwartet = {
            ober: ['Bogensportclub Musterstadt', 'TSV Schulungsfeld', 'ASV Probelauf', 'TSV Gipfelstürmer'],
            eigene: ['SC Demobogen', 'SV Trainingsheim', 'BSC Übungsplatz', 'Schützenverein Lehrgang'],
            unter: ['ASV Feldmark', 'SC Talblick', 'BSV Flussaue', 'SG Waldrand'],
        }
        for liga, namen in erwartet.items():
            vorjahr = Veranstaltung.objects.get(liga=liga, sportjahr=jahr - 1)
            self.assertEqual(vorjahr.phase, Veranstaltung.Phase.ABGESCHLOSSEN)
            mannschaften = Mannschaft.objects.filter(veranstaltung=vorjahr)
            self.assertEqual(mannschaften.count(), 4)
            for m in mannschaften:
                self.assertIn(m.mitglieder.count(), (4, 5))
            tabelle = [e['verein_name'] for e in _get_tabelle(vorjahr)]
            self.assertEqual(tabelle, namen)

    def test_uebung_4b_ist_wiederholbar_und_raeumt_auf(self):
        self.seed('4b')
        self.seed('4b')
        self.assertEqual(Veranstaltung.objects.count(), 4)  # aktuell + 3 Vorjahre
        self.seed(1)
        self.assertEqual(Veranstaltung.objects.count(), 0)
        from wettkampf.models import Liga
        self.assertEqual(Liga.objects.count(), 1)

    def test_uebung_5_vier_mannschaften_zugeordnet(self):
        self.seed(5)
        va = Veranstaltung.objects.get()
        self.assertEqual(va.phase, Veranstaltung.Phase.GEPLANT)
        self.assertEqual(Mannschaft.objects.filter(veranstaltung=va).count(), 4)
        self.assertFalse(Mannschaft.objects.exclude(startposition=None).exists())
        for m in Mannschaft.objects.all():
            self.assertIn(m.mitglieder.count(), (4, 5))
        self.assertEqual(Match.objects.count(), 0)

    def test_tag_1_liegt_im_zeitfenster_des_ausrichters(self):
        self.seed(6)
        tag1 = Wettkampftag.objects.get(tag=1)
        self.assertEqual(tag1.datum, date.today())
        ausrichter = User.objects.get(username='training_ausrichter')
        self.assertIn(tag1.ausrichter_id, ausrichter.zugeordnete_vereine.values_list('id', flat=True))

    def test_uebung_6_spielplan_ohne_ergebnisse(self):
        self.seed(6)
        va = Veranstaltung.objects.get()
        self.assertEqual(va.phase, Veranstaltung.Phase.LAUFEND)
        self.assertEqual(Match.objects.count(), 12 * 2)  # 6 Runden × 2 Begegnungen × 2 Seiten
        self.assertEqual(Passe.objects.count(), 0)
        self.assertFalse(Match.objects.exclude(matchpunkte=None).exists())

    def test_uebung_7_drei_runden_ausgewertet(self):
        self.seed(7)
        ausgewertet = Match.objects.exclude(satzpunkte=None)
        self.assertEqual({m.nr for m in ausgewertet}, {1, 2, 3})
        self.assertEqual(ausgewertet.count(), 3 * 2 * 2)
        self.assertTrue(Passe.objects.exists())

    def test_uebung_8_alle_runden_ausgewertet(self):
        self.seed(8)
        self.assertEqual(Match.objects.exclude(satzpunkte=None).count(), 24)
        # Jede Begegnung ist entschieden oder 5:5-Gleichstand (Matchpunkte vergeben).
        self.assertFalse(Match.objects.filter(matchpunkte=None).exists())

    def test_uebung_8_zwei_mannschaften_gleichauf_fuer_den_stern(self):
        from wettkampf.api.scoring import _get_tabelle

        self.seed(8)
        tabelle = _get_tabelle(Veranstaltung.objects.get())
        werte = [(e['verein_name'], e['matchpunkte'], e['satzpunkte_netto']) for e in tabelle]
        self.assertEqual(werte, [
            ('SC Demobogen', 9, 12),
            ('SV Trainingsheim', 6, -2),
            ('BSC Übungsplatz', 6, -2),
            ('Schützenverein Lehrgang', 3, -8),
        ])
        # Genau ein Gleichstand (Platz 2/3) → die App zeigt dort den Stern (manueller Vorteil)
        schluessel = [(e['matchpunkte'], e['satzpunkte_netto']) for e in tabelle]
        self.assertEqual(len(schluessel) - len(set(schluessel)), 1)
        self.assertFalse(any(e['hat_vorteil'] for e in tabelle))

    def test_uebung_6_und_7_bleiben_vom_stern_unberuehrt(self):
        # Match 1–3 (Übung 6/7) dürfen sich durch die Satz-Vorgabe für Match 4 nicht ändern.
        self.assertEqual(begegnung_saetze(1, 1)['saetze'][0]['home'], [(7, 5), (10, 5), (8, 7)])
        self.seed(7)
        self.assertEqual({m.nr for m in Match.objects.exclude(satzpunkte=None)}, {1, 2, 3})

    def test_ringabzug_aus_vorgabe_wird_gespeichert(self):
        self.seed(7)
        # Runde 1, Begegnung 2: Gast (gerade Scheibennummer) hat in Satz 2 den Ringabzug von 10 Ringen.
        away = Match.objects.get(nr=1, begegnung=2, scheibennummer=4)
        self.assertEqual(away.strafpunkte_satz2, 10)

    def test_pfeilwerte_je_schuetze_hoeher_zuerst(self):
        for runde in (1, 2, 3):
            for begegnung in (1, 2):
                for satz in begegnung_saetze(runde, begegnung)['saetze']:
                    for seite in ('home', 'away'):
                        for p1, p2 in satz[seite]:
                            self.assertGreaterEqual(p1, p2)

    def test_ergebnisse_sind_deterministisch(self):
        self.assertEqual(begegnung_saetze(1, 1), begegnung_saetze(1, 1))
        self.assertNotEqual(begegnung_saetze(1, 1)['saetze'], begegnung_saetze(1, 2)['saetze'])

    def test_reset_loescht_alte_daten_und_ist_wiederholbar(self):
        self.seed(8)
        Nachricht.objects.create(betreff='alt', text='alt')
        user_ids = set(User.objects.values_list('id', flat=True))

        self.seed(8)  # erneut: kein Duplikat, keine IntegrityError
        self.assertEqual(Veranstaltung.objects.count(), 1)
        self.assertEqual(Mannschaft.objects.count(), 4)
        self.assertEqual(Nachricht.objects.count(), 0)
        # Demo-User bleiben (gleiche IDs → laufende Browser-Sitzungen bleiben gültig)
        self.assertEqual(set(User.objects.values_list('id', flat=True)), user_ids)

        self.seed(1)  # zurück auf Basis
        self.assertEqual(Veranstaltung.objects.count(), 0)
        self.assertEqual(Mannschaft.objects.count(), 0)
        self.assertEqual(Match.objects.count(), 0)

    def test_demo_user_behalten_rollen_und_zuordnung(self):
        self.seed(6)
        verein1 = Verein.objects.get(identifier='TRAIN001')
        for username in ('training_sportleiter', 'training_ausrichter'):
            self.assertTrue(verein1.mitarbeiter.filter(username=username).exists())

    def test_aktuelles_sportjahr_wird_gesetzt(self):
        from einstellungen.models import AppSetting
        self.seed(4)
        self.assertEqual(AppSetting.get('aktuelles_sportjahr'), str(date.today().year))

    @override_settings(DEBUG=False)
    def test_nur_im_debug_modus(self):
        with self.assertRaises(CommandError):
            self.seed(1)

    def test_ungueltige_uebung_wird_abgelehnt(self):
        with self.assertRaises(CommandError):
            self.seed(9)
