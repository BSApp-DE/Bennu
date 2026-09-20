"""Tests für Issue #59: Finalbaum-Druck-Merge-Daten-Endpoint (KO-System-Turnierbaum)."""
from django.core.management import call_command

from tests_base import BaseAPITestCase
from wettkampf.models import DruckVorlage, Liga, Mannschaft, Match, Veranstaltung

VERANSTALTUNGEN_URL = '/api/veranstaltungen'


class FinalbaumSeedTests(BaseAPITestCase):

    def test_seed_druckvorlagen_legt_finalbaum_idempotent_an(self):
        call_command('seed_druckvorlagen')
        vorlage = DruckVorlage.objects.get(dokument_typ='finalbaum', ist_standard=True)
        self.assertEqual(vorlage.template_json['basePdf']['width'], 297)
        self.assertEqual(vorlage.template_json['basePdf']['height'], 210)

        # Zweiter Aufruf legt keine weitere Zeile an (get_or_create)
        call_command('seed_druckvorlagen')
        self.assertEqual(
            DruckVorlage.objects.filter(dokument_typ='finalbaum', ist_standard=True).count(), 1
        )


class FinalbaumDruckdatenTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region('TestRegion')
        self.disziplin = self.make_disziplin('Testdisziplin')

    def _setup_ko_veranstaltung(self, groesse=8, modus=Liga.Modus.KOSYSTEM):
        liga = self.make_liga(
            'KO-Liga', region=self.region, disziplin=self.disziplin, modus=modus
        )
        veranstaltung = self.make_veranstaltung(
            'KO-Veranstaltung', liga=liga, ligaleiter=self.staff, groesse=groesse,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        wettkampftag = self.make_wettkampftag(veranstaltung, tag=1)
        for i in range(groesse):
            v = self.make_verein(f'Verein {i + 1}', region=self.region)
            self.make_mannschaft(v, veranstaltung, startposition=i + 1)
        r = self.post_json(f'/api/wettkampftage/{wettkampftag.id}/spielplan', {}, user=self.staff)
        self.assertEqual(r.status_code, 200)
        return liga, veranstaltung, wettkampftag

    def _url(self, veranstaltung_id):
        return f'{VERANSTALTUNGEN_URL}/{veranstaltung_id}/druckdaten/finalbaum'

    def test_happy_path_8er_bekannte_und_unbekannte_slots(self):
        liga, v, wtag = self._setup_ko_veranstaltung(groesse=8)
        vf_paar = list(Match.objects.filter(wettkampftag=wtag, nr=1, begegnung=1))
        self.assertEqual(len(vf_paar), 2)
        Match.objects.filter(id=vf_paar[0].id).update(satzpunkte=6, matchpunkte=2)
        Match.objects.filter(id=vf_paar[1].id).update(satzpunkte=2, matchpunkte=0)

        r = self.get(self._url(v.id), user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        row = data[0]

        # VF1: bekannte Mannschaften, bereits erfasste Satzpunkte
        self.assertTrue(row['vf1_heim_name'])
        self.assertTrue(row['vf1_gast_name'])
        self.assertIn(row['vf1_heim_satzpunkte'], ('6', '2'))
        self.assertIn(row['vf1_gast_satzpunkte'], ('6', '2'))
        # Weitere VF-Begegnungen: bekannte Mannschaften, aber noch keine Satzpunkte erfasst
        self.assertTrue(row['vf2_heim_name'])
        self.assertEqual(row['vf2_heim_satzpunkte'], '')
        # HF: Sieger aus VF steht noch nicht fest -> leer statt Platzhaltertext
        self.assertEqual(row['hf1_heim_name'], '')
        self.assertEqual(row['hf1_heim_satzpunkte'], '')
        # Finale/Platz3: ebenfalls unbekannt
        self.assertEqual(row['finale_heim_name'], '')
        self.assertEqual(row['finale_gast_name'], '')
        self.assertEqual(row['platz3_heim_name'], '')
        self.assertEqual(row['platz3_gast_name'], '')

    def test_409_fuer_satzsystem_liga(self):
        liga = self.make_liga(
            'Satz-Liga', region=self.region, disziplin=self.disziplin, modus=Liga.Modus.SATZSYSTEM
        )
        v = self.make_veranstaltung(
            'Satz-V', liga=liga, ligaleiter=self.staff, groesse=8, phase=Veranstaltung.Phase.LAUFEND
        )
        r = self.get(self._url(v.id), user=self.staff)
        self.assertEqual(r.status_code, 409)

    def test_403_fuer_fremde_rolle(self):
        liga, v, wtag = self._setup_ko_veranstaltung(groesse=8)
        fremder = self.make_user('fremd')
        r = self.get(self._url(v.id), user=fremder)
        self.assertEqual(r.status_code, 403)

    def test_404_fuer_unbekannte_veranstaltung(self):
        r = self.get(self._url(999999), user=self.staff)
        self.assertEqual(r.status_code, 404)

    def test_ligaleiter_hat_zugriff(self):
        liga, v, wtag = self._setup_ko_veranstaltung(groesse=8)
        r = self.get(self._url(v.id), user=self.staff)
        self.assertEqual(r.status_code, 200)

    def test_ausrichter_des_wettkampftags_hat_zugriff(self):
        liga, v, wtag = self._setup_ko_veranstaltung(groesse=8)
        ausrichter_verein = self.make_verein('Ausrichter-Verein', region=self.region)
        ausrichter = self.make_user('ausrichter1')
        ausrichter = self.grant(ausrichter, 'run_wettkampftag')
        ausrichter.zugeordnete_vereine.add(ausrichter_verein)
        wtag.ausrichter = ausrichter_verein
        wtag.save()
        r = self.get(self._url(v.id), user=ausrichter)
        self.assertEqual(r.status_code, 200)

    def test_ausrichter_ohne_bezug_bleibt_forbidden(self):
        liga, v, wtag = self._setup_ko_veranstaltung(groesse=8)
        fremder_verein = self.make_verein('Fremder Ausrichter', region=self.region)
        ausrichter = self.make_user('ausrichter2')
        ausrichter = self.grant(ausrichter, 'run_wettkampftag')
        ausrichter.zugeordnete_vereine.add(fremder_verein)
        r = self.get(self._url(v.id), user=ausrichter)
        self.assertEqual(r.status_code, 403)

    def test_sportleiter_mit_eigener_mannschaft_hat_zugriff(self):
        liga, v, wtag = self._setup_ko_veranstaltung(groesse=8)
        eigener_verein = Mannschaft.objects.filter(veranstaltung=v).first().verein
        sportleiter = self.make_user('sportleiter1')
        sportleiter = self.grant(sportleiter, 'manage_own_verein')
        sportleiter.zugeordnete_vereine.add(eigener_verein)
        r = self.get(self._url(v.id), user=sportleiter)
        self.assertEqual(r.status_code, 200)

    def test_sportleiter_ohne_mannschaft_bleibt_forbidden(self):
        liga, v, wtag = self._setup_ko_veranstaltung(groesse=8)
        fremder_verein = self.make_verein('Fremder Sportleiter-Verein', region=self.region)
        sportleiter = self.make_user('sportleiter2')
        sportleiter = self.grant(sportleiter, 'manage_own_verein')
        sportleiter.zugeordnete_vereine.add(fremder_verein)
        r = self.get(self._url(v.id), user=sportleiter)
        self.assertEqual(r.status_code, 403)
