"""Tests für import_altdaten Management-Command."""
import os
import tempfile
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from vereinsverwaltung.models import Region, Verein, Vereinsmitglied
from wettkampf.models import (
    AltdatenMapping,
    Disziplin,
    Liga,
    Mannschaft,
    Mannschaftsmitglied,
    Veranstaltung,
    Wettkampftag,
)

User = get_user_model()

# Minimal SQL dump for testing
_TEST_SQL = """-- MySQL dump
/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;

CREATE TABLE `liga` (
  `id` int(11) NOT NULL,
  `name` varchar(200) DEFAULT NULL,
  `subdom` varchar(50) DEFAULT NULL,
  `id_nextLiga` int(11) DEFAULT NULL
) ENGINE=InnoDB;

CREATE TABLE `saison` (
  `id` int(11) NOT NULL,
  `name` varchar(100) DEFAULT NULL,
  `aktuell` int(1) DEFAULT 0
) ENGINE=InnoDB;

CREATE TABLE `mannschaft` (
  `id` int(11) NOT NULL,
  `name` varchar(200) DEFAULT NULL,
  `ligaID` int(11) DEFAULT NULL,
  `saisonID` int(11) DEFAULT NULL,
  `manNr` int(11) DEFAULT NULL
) ENGINE=InnoDB;

CREATE TABLE `schuetze` (
  `id` int(11) NOT NULL,
  `name` varchar(200) DEFAULT NULL,
  `mannschaftID` int(11) DEFAULT NULL,
  `rueckNR` int(11) DEFAULT NULL
) ENGINE=InnoDB;

INSERT INTO `liga` VALUES (1,'Landesliga Nord','nord',NULL);
INSERT INTO `liga` VALUES (2,'Compound Landesliga','comp',NULL);

INSERT INTO `saison` VALUES (1,'2024 - 2025',1);

INSERT INTO `mannschaft` VALUES (1,'NBAV Neuenstadt 1',1,1,1);
INSERT INTO `mannschaft` VALUES (2,'SV Mietraching 1',1,1,1);
INSERT INTO `mannschaft` VALUES (3,'NBAV Neuenstadt 2',2,1,1);

INSERT INTO `schuetze` VALUES (1,'Müller, Max',1,1);
INSERT INTO `schuetze` VALUES (2,'Schmidt, Anna',1,2);
INSERT INTO `schuetze` VALUES (3,'Weber, Peter',2,1);
INSERT INTO `schuetze` VALUES (4,'Fischer, Lisa',3,1);
"""


def _write_sql_file(content=_TEST_SQL):
    """Write a temporary SQL file and return its path."""
    fd, path = tempfile.mkstemp(suffix=".sql", prefix="test_altdaten_")
    with os.fdopen(fd, "w") as f:
        f.write(content)
    return path


class ImportAltdatenParserTests(TestCase):
    """Tests for the SQL parser alone (no DB writes)."""

    def test_parse_tables_and_rows(self):
        path = _write_sql_file()
        try:
            from wettkampf.management.commands.import_altdaten import _parse_sql_dump

            tables = _parse_sql_dump(path)
            self.assertIn("liga", tables)
            self.assertIn("saison", tables)
            self.assertIn("mannschaft", tables)
            self.assertIn("schuetze", tables)
            self.assertEqual(len(tables["liga"]), 2)
            self.assertEqual(len(tables["saison"]), 1)
            self.assertEqual(len(tables["mannschaft"]), 3)
            self.assertEqual(len(tables["schuetze"]), 4)
        finally:
            os.unlink(path)

    def test_parse_liga_rows(self):
        path = _write_sql_file()
        try:
            from wettkampf.management.commands.import_altdaten import _parse_sql_dump

            tables = _parse_sql_dump(path)
            self.assertEqual(tables["liga"][0]["name"], "Landesliga Nord")
            self.assertEqual(tables["liga"][0]["subdom"], "nord")
            self.assertIsNone(tables["liga"][0]["id_nextLiga"])
        finally:
            os.unlink(path)

    def test_parse_schuetze_rows(self):
        path = _write_sql_file()
        try:
            from wettkampf.management.commands.import_altdaten import _parse_sql_dump

            tables = _parse_sql_dump(path)
            self.assertEqual(tables["schuetze"][0]["name"], "Müller, Max")
            self.assertEqual(tables["schuetze"][0]["rueckNR"], 1)
        finally:
            os.unlink(path)


class ImportAltdatenDryRunTests(TestCase):
    """Tests for the --dry-run mode."""

    def setUp(self):
        self.user = User.objects.create_user(username="staff", password="test", is_staff=True)

    def test_dry_run_prints_stats(self):
        path = _write_sql_file()
        try:
            out = StringIO()
            call_command("import_altdaten", path, "--dry-run", stdout=out)
            output = out.getvalue()

            self.assertIn("DRY-RUN", output)
            self.assertIn("Ligen:", output)
            self.assertIn("Mannschaften:", output)
            self.assertIn("Vereine (gesamt):", output)
            self.assertIn("Keine Daten in die DB geschrieben", output)

            # No DB objects should be created
            self.assertEqual(Liga.objects.count(), 0)
            self.assertEqual(Veranstaltung.objects.count(), 0)
        finally:
            os.unlink(path)

    def test_dry_run_shows_correct_counts(self):
        path = _write_sql_file()
        try:
            out = StringIO()
            call_command("import_altdaten", path, "--dry-run", stdout=out)
            output = out.getvalue()

            self.assertIn("Ligen:               2", output)
            self.assertIn("Recurve: 1", output)
            self.assertIn("Compound: 1", output)
            self.assertIn("Mannschaften:        3", output)
            self.assertIn("Schützen:            4", output)
            self.assertIn("Vereine (gesamt):    2", output)
        finally:
            os.unlink(path)


class ImportAltdatenFullImportTests(TestCase):
    """Tests for the full import pipeline."""

    def setUp(self):
        self.user = User.objects.create_user(username="staff", password="test", is_staff=True)

    def _run_import(self, path, **kwargs):
        out = StringIO()
        call_command("import_altdaten", path, stdout=out, **kwargs)
        return out.getvalue()

    def test_full_import_creates_all_objects(self):
        path = _write_sql_file()
        try:
            self._run_import(path)

            # Region
            self.assertTrue(Region.objects.filter(region_kuerzel="WSV").exists())

            # Disziplinen
            self.assertTrue(Disziplin.objects.filter(name="Recurve").exists())
            self.assertTrue(Disziplin.objects.filter(name="Compound").exists())

            # Vereine (2 unique clubs)
            self.assertEqual(Verein.objects.count(), 2)
            self.assertTrue(Verein.objects.filter(name="NBAV Neuenstadt").exists())
            self.assertTrue(Verein.objects.filter(name="SV Mietraching").exists())

            # Ligen (2)
            self.assertEqual(Liga.objects.count(), 2)
            self.assertTrue(Liga.objects.filter(name="Landesliga Nord").exists())
            self.assertTrue(Liga.objects.filter(name="Compound Landesliga").exists())

            # Disziplin detection
            liga_compound = Liga.objects.get(name="Compound Landesliga")
            self.assertEqual(liga_compound.disziplin.name, "Compound")
            liga_recurve = Liga.objects.get(name="Landesliga Nord")
            self.assertEqual(liga_recurve.disziplin.name, "Recurve")

            # Veranstaltungen (2 active combos)
            self.assertEqual(Veranstaltung.objects.count(), 2)
            self.assertTrue(
                Veranstaltung.objects.filter(name__startswith="Landesliga Nord").exists()
            )
            self.assertTrue(
                Veranstaltung.objects.filter(name__startswith="Compound Landesliga").exists()
            )

            # Wettkampftage (1 per Veranstaltung)
            self.assertEqual(Wettkampftag.objects.count(), 2)
            for wt in Wettkampftag.objects.all():
                self.assertEqual(wt.tag, 1)
                self.assertEqual(wt.ortsname, "Historisch (Altsystem)")

            # Mannschaften (3)
            self.assertEqual(Mannschaft.objects.count(), 3)

            # Vereinsmitglieder (4)
            self.assertEqual(Vereinsmitglied.objects.count(), 4)
            self.assertTrue(
                Vereinsmitglied.objects.filter(vorname="Max", nachname="Müller").exists()
            )

            # Mannschaftsmitglieder (4)
            self.assertEqual(Mannschaftsmitglied.objects.count(), 4)
        finally:
            os.unlink(path)

    def test_events_are_abgeschlossen(self):
        path = _write_sql_file()
        try:
            self._run_import(path)
            for v in Veranstaltung.objects.all():
                self.assertEqual(v.phase, Veranstaltung.Phase.ABGESCHLOSSEN)
        finally:
            os.unlink(path)

    def test_liga_beschreibung_contains_altdata_info(self):
        path = _write_sql_file()
        try:
            self._run_import(path)
            liga = Liga.objects.get(name="Landesliga Nord")
            self.assertIn("Altsystem-Liga", liga.beschreibung)
            self.assertIn("Subdomain: nord", liga.beschreibung)
        finally:
            os.unlink(path)

    def test_vereinsmitglieder_have_dummy_data(self):
        path = _write_sql_file()
        try:
            self._run_import(path)
            vm = Vereinsmitglied.objects.get(vorname="Max", nachname="Müller")
            self.assertEqual(vm.nationalitaet, "DE")
            self.assertEqual(vm.geburtsdatum.year, 1900)
            self.assertEqual(vm.beitrittsdatum.year, 1900)
            self.assertTrue(vm.mitgliedsnummer.startswith("ALT-"))
        finally:
            os.unlink(path)


class ImportAltdatenIdempotencyTests(TestCase):
    """Tests for idempotent re-imports."""

    def setUp(self):
        self.user = User.objects.create_user(username="staff", password="test", is_staff=True)

    def _run_import(self, path, **kwargs):
        out = StringIO()
        call_command("import_altdaten", path, stdout=out, **kwargs)
        return out.getvalue()

    def test_second_import_creates_no_new_objects(self):
        path = _write_sql_file()
        try:
            # First import
            self._run_import(path)
            liga_count = Liga.objects.count()
            verein_count = Verein.objects.count()
            v_count = Veranstaltung.objects.count()
            wtag_count = Wettkampftag.objects.count()
            m_count = Mannschaft.objects.count()
            vm_count = Vereinsmitglied.objects.count()
            mm_count = Mannschaftsmitglied.objects.count()

            # Second import (same file)
            self._run_import(path)

            self.assertEqual(Liga.objects.count(), liga_count)
            self.assertEqual(Verein.objects.count(), verein_count)
            self.assertEqual(Veranstaltung.objects.count(), v_count)
            self.assertEqual(Wettkampftag.objects.count(), wtag_count)
            self.assertEqual(Mannschaft.objects.count(), m_count)
            self.assertEqual(Vereinsmitglied.objects.count(), vm_count)
            self.assertEqual(Mannschaftsmitglied.objects.count(), mm_count)
        finally:
            os.unlink(path)

    def test_second_import_shows_all_skipped(self):
        path = _write_sql_file()
        try:
            self._run_import(path)
            output = self._run_import(path, verbose=True)
            self.assertIn("0 erstellt", output)
            self.assertIn("übersprungen", output)
        finally:
            os.unlink(path)

    def test_altdaten_mapping_created(self):
        path = _write_sql_file()
        try:
            self._run_import(path)
            self.assertGreater(AltdatenMapping.objects.count(), 0)
            # Should have mappings for region, liga, veranstaltung, etc.
            self.assertTrue(
                AltdatenMapping.objects.filter(tabelle="liga").exists()
            )
            self.assertTrue(
                AltdatenMapping.objects.filter(tabelle="veranstaltung").exists()
            )
            self.assertTrue(
                AltdatenMapping.objects.filter(tabelle="mannschaft").exists()
            )
        finally:
            os.unlink(path)


class ImportAltdatenEdgeCaseTests(TestCase):
    """Tests for edge cases and error handling."""

    def setUp(self):
        self.user = User.objects.create_user(username="staff", password="test", is_staff=True)

    def _run_import(self, path, **kwargs):
        out = StringIO()
        call_command("import_altdaten", path, stdout=out, **kwargs)
        return out.getvalue()

    def test_empty_file_reports_nothing(self):
        path = _write_sql_file("-- empty\n")
        try:
            output = self._run_import(path)
            self.assertIn("Keine 'liga'-Daten gefunden", output)
        finally:
            os.unlink(path)

    def test_missing_file_raises_error(self):
        with self.assertRaises(Exception):
            out = StringIO()
            err = StringIO()
            call_command("import_altdaten", "/nonexistent/file.sql", stdout=out, stderr=err)

    def test_club_name_extraction(self):
        from wettkampf.management.commands.import_altdaten import _extract_club_name

        self.assertEqual(_extract_club_name("NBAV Neuenstadt 1"), "NBAV Neuenstadt")
        self.assertEqual(_extract_club_name("SV Mietraching 2"), "SV Mietraching")
        self.assertEqual(_extract_club_name("SGi Welzheim "), "SGi Welzheim")
        self.assertEqual(_extract_club_name("SG Biberach"), "SG Biberach")

    def test_identifier_generation(self):
        from wettkampf.management.commands.import_altdaten import _generate_identifier

        existing = set()
        ident = _generate_identifier("NBAV Neuenstadt", existing)
        self.assertEqual(ident, "NN")
        existing.add(ident)

        ident2 = _generate_identifier("SV Mietraching", existing)
        self.assertEqual(ident2, "SM")

    def test_compound_detection(self):
        from wettkampf.management.commands.import_altdaten import _parse_sql_dump

        sql = _TEST_SQL + "INSERT INTO `liga` VALUES (3,'Comp Testliga','comp',NULL);\n"
        path = _write_sql_file(sql)
        try:
            tables = _parse_sql_dump(path)
            comp_names = [r["name"] for r in tables["liga"] if "comp" in r["name"].lower()]
            self.assertEqual(len(comp_names), 2)  # "Compound Landesliga" + "Comp Testliga"
        finally:
            os.unlink(path)

    def test_parse_value_tuple(self):
        from wettkampf.management.commands.import_altdaten import _parse_value_tuple

        vals = _parse_value_tuple("1,'Hello World',NULL,42")
        self.assertEqual(vals, [1, "Hello World", None, 42])

        vals = _parse_value_tuple("1,'O\\'Brien',NULL,2")
        self.assertEqual(vals, [1, "O\\'Brien", None, 2])

        vals = _parse_value_tuple("1,'Say ''hello''',NULL")
        self.assertEqual(vals, [1, "Say 'hello'", None])

    def test_vereinsmitglied_name_parsing(self):
        path = _write_sql_file()
        try:
            out = StringIO()
            call_command("import_altdaten", path, stdout=out)

            vm = Vereinsmitglied.objects.get(mitgliedsnummer="ALT-1")
            self.assertEqual(vm.vorname, "Max")
            self.assertEqual(vm.nachname, "Müller")
        finally:
            os.unlink(path)

    def test_region_exists_after_import(self):
        path = _write_sql_file()
        try:
            self._run_import(path)
            region = Region.objects.get(region_kuerzel="WSV")
            self.assertEqual(region.region_name, "WSV")
            self.assertEqual(region.region_typ, "Landesverband")
            self.assertIsNone(region.region_uebergeordnet)
        finally:
            os.unlink(path)
