"""
Tests für seed_roles: prüft die tatsächliche Gruppen-Zuweisung (nicht nur
isolierte Permission-Grants), damit Regressionen in der Rollen-Definition
selbst auffallen, nicht nur in den Endpoint-Berechtigungsprüfungen.
"""
from django.contrib.auth.models import Group
from django.core.management import call_command

from tests_base import BaseAPITestCase


class SportleiterDruckvorlageTests(BaseAPITestCase):
    """Issue #94: Sportleiter konnte mangels 'wettkampf.view_druckvorlage'
    nicht einmal die Druckvorlagen-Liste abrufen (Vorbedingung für jeden
    Druckvorgang, auch für Lizenzen/Rückennummern)."""

    def setUp(self):
        super().setUp()
        call_command('seed_roles')
        self.sportleiter = self.make_user(username='sportleiter')
        self.sportleiter.groups.add(Group.objects.get(name='Sportleiter'))

    def test_sportleiter_kann_druckvorlagen_liste_abrufen(self):
        resp = self.get('/api/druckvorlagen', user=self.sportleiter)
        self.assertEqual(resp.status_code, 200)

    def test_sportleiter_kann_lizenzen_druckdaten_abrufen(self):
        wtag = self.make_wettkampftag()
        resp = self.get(f'/api/wettkampftage/{wtag.id}/druckdaten/lizenzen', user=self.sportleiter)
        self.assertEqual(resp.status_code, 200)

    def test_sportleiter_kann_rueckennummern_druckdaten_abrufen(self):
        wtag = self.make_wettkampftag()
        resp = self.get(f'/api/wettkampftage/{wtag.id}/druckdaten/rueckennummern', user=self.sportleiter)
        self.assertEqual(resp.status_code, 200)

    def test_sportleiter_kann_jetzt_auch_urkunde_abrufen(self):
        """
        Dokumentiert einen bewusst akzeptierten Nebeneffekt (siehe Issue #94-
        Diskussion): 'view_druckvorlage' gated in druckvorlage.py auch den
        Urkunde-Dispatch-Zweig, der in Issue #82 absichtlich NICHT für
        Sportleiter gedacht war. Der einfache Fix für #94 nimmt das in Kauf,
        statt eine separate Permission für Urkunde einzuführen. Sollte sich
        das künftig ändern, muss dieser Test bewusst angepasst werden.
        """
        wtag = self.make_wettkampftag()
        resp = self.get(f'/api/wettkampftage/{wtag.id}/druckdaten/urkunde', user=self.sportleiter)
        self.assertEqual(resp.status_code, 200)
