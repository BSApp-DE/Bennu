"""
Guard-Test: Feldnamen in Pydantic-Schemas müssen Englisch sein (Issue #202, CLAUDE.md
„Schema-Feldnamen Englisch“, Glossar: docs/schema-glossar.md).

Geprüft werden alle Pydantic-Modelle (``pydantic.BaseModel`` inkl. ``ninja.Schema``) der
Projekt-Apps: Feldnamen und Aliase werden an ``_`` zerlegt und gegen ``GERMAN_TOKENS``
abgeglichen.

* Ausgenommen: Schemas der Externen API (``wettkampf.extern_api``) — gesondert betrachtet.
* Seit 2026-11-19 gilt die Regel auch für **Query-Parameter** (``test_query_parameter_are_english``;
  ``PENDING_QUERY_PARAMS``, gleiche Mechanik). Pfadparameter sind kein Teil der Wire-Kontur.
* ``PENDING_CLASSES`` listet Klassen, die noch auf ihre Umstellung warten (Issues #203–#208).
  Jedes Modul-Issue entfernt seine Klassen aus der Liste. Ein Eintrag ohne Verstoß lässt den
  Test ebenfalls fehlschlagen (die Liste kann nicht veralten). Nach Abschluss von #208 muss
  ``PENDING_CLASSES`` leer sein.
* Die Denylist erkennt nur bekannte deutsche Wörter. Neue deutsche Begriffe: ins Glossar
  aufnehmen und hier ergänzen — die eigentliche Absicherung bleibt die Regel in CLAUDE.md.
"""
import importlib
import inspect
import pkgutil
import re
import sys

from django.test import SimpleTestCase
from pydantic import BaseModel

APPS = [
    'accounts', 'backend', 'einstellungen', 'homepage', 'kiassistent',
    'nachrichten', 'user_management', 'vereinsverwaltung', 'wettkampf',
]

# Gesondert betrachtet (Externe App-API): nicht Teil der Regel-Umsetzung.
EXCLUDED_MODULES = {'wettkampf.extern_api'}

# Bekannte deutsche Wort-Tokens (siehe docs/schema-glossar.md). Zahlen werden vor dem
# Vergleich entfernt (satz1 → satz). Wörter, die in beiden Sprachen gleich sind
# (name, status, phase, region, position, text, tag …), stehen bewusst NICHT hier.
GERMAN_TOKENS = frozenset("""
akteur aktion aktualisiert aktuell aktuelle aktuelles am anonymisiert anzahl archiv ausrichter
ausstehend auszug autor bearbeitet beg begegnung beginn beitrittsdatum benachrichtigungsintervall
benutzer berechtigt beschreibung betreff bezeichnung bild darueber darunter dateien datum doppelt
dsgvo eigene einheit einsaetze empfaenger ende erstellt fixiert foto gast geburtsjahr gegner
gegruendet gelesen geloescht gesamt gleiche groesse grund gruppe hat heim hinweise ist kuerzel
letzte lfd liga ligaleiter ligen mannschaft mannschaften mannschaftsmitglied matchpunkte
meldedeadline mitglieder mitgliedsnummer modus nachname nachricht nachrichten nationalitaet netto
neue nr nummer nur ortsinfo ortsname passen periode pfeil platz plz punkte quelle ringzahl rolle
rollen runde runden rueckennummer saetze saison satz satzpunkte scheibe scheibennummer schnitt
schnitte schuetzen serien sichtbarkeit sieger spielplan sportjahr sportjahre startgeld
startposition statistiken stechen stil stilbeispiele stile strafpunkte strasse telefon termine
titel titelbild typ uebergeordnet uebergeordnete umfaenge umfang veranstaltung veranstaltungen
verantwortliche verantwortlicher verbraucht verein vereine vereinsmitglied veroeffentlicht
vollstaendig volles von vorlage vorlagen vorname vorteil wettkampftag wettkampftage zeitpunkt
zuletzt suche gleiches jahr tage abgeschlossen
""".split())

# Noch nicht umgestellte Klassen ("modul.Klasse"). Siehe Modul-Docstring.
PENDING_CLASSES: set[str] = {
    # #205 homepage, nachrichten, kiassistent
    'homepage.schemas.LigaBerichtAdminSchema',
    'homepage.schemas.LigaBerichtDetailSchema',
    'homepage.schemas.LigaBerichtIn',
    'homepage.schemas.LigaBerichtListSchema',
    'homepage.schemas.LigaBerichtPatch',
    'homepage.schemas.NaechsterTerminTagSchema',
    'homepage.schemas.NaechsterWettkampftagSchema',
    'homepage.schemas.NewsBeitragAdminSchema',
    'homepage.schemas.NewsBeitragDetailSchema',
    'homepage.schemas.NewsBeitragIn',
    'homepage.schemas.NewsBeitragListSchema',
    'homepage.schemas.NewsBeitragPatch',
    'homepage.schemas.NewsBildSchema',
    'homepage.schemas.WidgetTitelbildSchema',
    'kiassistent.schemas.KiEntwurfIn',
    'kiassistent.schemas.KiEntwurfOut',
    'kiassistent.schemas.KiLimitOut',
    'kiassistent.schemas.KiStatusSchema',
    'nachrichten.schemas.BroadcastCreateSchema',
    'nachrichten.schemas.BroadcastResponseSchema',
    'nachrichten.schemas.EmpfaengerOptionSchema',
    'nachrichten.schemas.NachrichtCreateSchema',
    'nachrichten.schemas.NachrichtDetailSchema',
    'nachrichten.schemas.NachrichtSchema',
    'nachrichten.schemas.UngelesenAnzahlSchema',
    'nachrichten.schemas.ZugangAnfrageSchema',
    # #208 wettkampf öffentliche API
    'wettkampf.public_api.BegegnungErgebnisSchema',
    'wettkampf.public_api.BracketMatchSchema',
    'wettkampf.public_api.BracketRundSchema',
    'wettkampf.public_api.BracketTeamSchema',
    'wettkampf.public_api.MatchSchuetzeSchema',
    'wettkampf.public_api.MatchTeamSchema',
    'wettkampf.public_api.PfeilwertSatzSchema',
    'wettkampf.public_api.PublicBracketSchema',
    'wettkampf.public_api.PublicLigaDetailSchema',
    'wettkampf.public_api.PublicLigaSchema',
    'wettkampf.public_api.PublicMannschaftDetailSchema',
    'wettkampf.public_api.PublicMannschaftMitgliedSchema',
    'wettkampf.public_api.PublicMannschaftVeranstaltungSchema',
    'wettkampf.public_api.PublicMatchDetailSchema',
    'wettkampf.public_api.PublicRegionSchema',
    'wettkampf.public_api.PublicSchuetzeDetailSchema',
    'wettkampf.public_api.PublicSchuetzeStatistikSchema',
    'wettkampf.public_api.PublicVeranstaltungDetailSchema',
    'wettkampf.public_api.PublicVeranstaltungSchema',
    'wettkampf.public_api.PublicVereinDetailSchema',
    'wettkampf.public_api.PublicVereinMannschaftSchema',
    'wettkampf.public_api.PublicVereinMannschaftVaSchema',
    'wettkampf.public_api.PublicWettkampftagDetailSchema',
    'wettkampf.public_api.PublicWettkampftagSchema',
    'wettkampf.public_api.SchuetzePfeilwerteMatchSchema',
    'wettkampf.public_api.SchuetzeSchnittAlleSchema',
    'wettkampf.public_api.SchuetzeSchnittSchema',
    'wettkampf.public_api.VereinSchuetzeSchnittSchema',
    'wettkampf.public_api.VereinSchuetzenSchnittResponseSchema',
    'wettkampf.public_api.VereinTabellenverlaufLigaSchema',
    'wettkampf.public_api.VereinTabellenverlaufPunktSchema',
    'wettkampf.public_api.VereinTabellenverlaufSerieSchema',
    # #206/#207 wettkampf Stammdaten / Durchführung
    'wettkampf.schemas.AssignMannschaftSchema',
    'wettkampf.schemas.BegegnungSchema',
    'wettkampf.schemas.CreateDruckVorlageSchema',
    'wettkampf.schemas.CreateLigaSchema',
    'wettkampf.schemas.CreateMannschaftSchema',
    'wettkampf.schemas.CreateMannschaftsmitgliedSchema',
    'wettkampf.schemas.CreateVeranstaltungSchema',
    'wettkampf.schemas.CreateWettkampftagSchema',
    'wettkampf.schemas.DruckVorlageSchema',
    'wettkampf.schemas.EinsatzMitgliedSchema',
    'wettkampf.schemas.EinsatzVeranstaltungSchema',
    'wettkampf.schemas.LigaSchema',
    'wettkampf.schemas.MannschaftSchema',
    'wettkampf.schemas.MannschaftsmitgliedSchema',
    'wettkampf.schemas.MatchInputSchema',
    'wettkampf.schemas.MatchSchema',
    'wettkampf.schemas.PasseInputSchema',
    'wettkampf.schemas.PasseSchema',
    'wettkampf.schemas.SpielplanTemplateRow',
    'wettkampf.schemas.StandardVorlageSchema',
    'wettkampf.schemas.StartaufstellungSchema',
    'wettkampf.schemas.TabellenEintragSchema',
    'wettkampf.schemas.UebernehmeSchuetzenSchema',
    'wettkampf.schemas.UpdateDruckVorlageSchema',
    'wettkampf.schemas.UpdateLigaSchema',
    'wettkampf.schemas.UpdateMannschaftSchema',
    'wettkampf.schemas.UpdateMannschaftsmitgliedSchema',
    'wettkampf.schemas.UpdateVeranstaltungSchema',
    'wettkampf.schemas.UpdateWettkampftagSchema',
    'wettkampf.schemas.VeranstaltungSchema',
    'wettkampf.schemas.VorjahresLigaSection',
    'wettkampf.schemas.VorjahresMannschaftInfo',
    'wettkampf.schemas.VorjahresMannschaftenResponse',
    'wettkampf.schemas.VorteilCreateSchema',
    'wettkampf.schemas.WettkampftagSchema',
}


def _iter_models():
    for app in APPS:
        pkg = importlib.import_module(app)
        for mod in pkgutil.walk_packages(pkg.__path__, app + '.'):
            if any(p in mod.name for p in ('.tests', 'migrations', 'management')):
                continue
            try:
                importlib.import_module(mod.name)
            except Exception:  # pragma: no cover — nicht importierbare Module sind kein Thema des Tests
                pass
    import backend.api  # noqa: F401  (registriert alle Controller → importiert alle Schemas)
    seen = set()
    for name, mod in sorted(sys.modules.items()):
        if not mod or name.split('.')[0] not in APPS or name in EXCLUDED_MODULES:
            continue
        if '.tests' in name:
            continue
        for _, cls in vars(mod).items():
            if (inspect.isclass(cls) and issubclass(cls, BaseModel)
                    and cls.__module__ == name and cls not in seen):
                seen.add(cls)
                yield cls


def _names(cls):
    for field, info in cls.model_fields.items():
        yield field
        for alias in (info.alias, info.validation_alias, info.serialization_alias):
            if isinstance(alias, str):
                yield alias


def _german_names(cls) -> list[str]:
    bad = []
    for name in _names(cls):
        tokens = {re.sub(r'\d+', '', t) for t in name.lower().split('_')}
        if tokens & GERMAN_TOKENS:
            bad.append(name)
    return sorted(set(bad))


class SchemaFieldNamesEnglishTests(SimpleTestCase):

    def test_schema_field_names_are_english(self):
        violations = {}
        for cls in _iter_models():
            bad = _german_names(cls)
            if bad:
                violations[f'{cls.__module__}.{cls.__name__}'] = bad
        new = {k: v for k, v in violations.items() if k not in PENDING_CLASSES}
        self.assertEqual(
            new, {},
            'Deutsche Schema-Feldnamen gefunden — Feldnamen müssen Englisch sein '
            '(docs/schema-glossar.md, CLAUDE.md „Schema-Feldnamen Englisch“).',
        )
        stale = sorted(PENDING_CLASSES - set(violations))
        self.assertEqual(
            stale, [],
            'In PENDING_CLASSES stehen Klassen ohne deutsche Feldnamen — bitte aus der Liste entfernen.',
        )

    def test_extern_api_ist_ausgenommen(self):
        self.assertIn('wettkampf.extern_api', EXCLUDED_MODULES)

    def test_pruefung_erkennt_deutsche_namen(self):
        class Probe(BaseModel):
            club_name: str
            mannschaft_id: int
            satz1: int
        self.assertEqual(_german_names(Probe), ['mannschaft_id', 'satz1'])


# Noch nicht umgestellte Query-Parameter ("METHOD /pfad param"). Extern-API ausgenommen.
PENDING_QUERY_PARAMS: set[str] = {
    'GET /api/druckvorlagen dokument_typ',
    'GET /api/homepage/liga-berichte liga_id',
    'GET /api/homepage/liga-berichte/alle liga_id',
    'GET /api/homepage/naechste-termine tage',
    'GET /api/mannschaften sportjahr',
    'GET /api/mannschaften veranstaltung_id',
    'GET /api/mannschaften verein_id',
    'GET /api/nachrichten/verein-empfaenger rolle',
    'GET /api/nachrichten/verein-empfaenger verein_id',
    'GET /api/public/ligen/{liga_id}/bracket veranstaltung_id',
    'GET /api/public/mannschaften veranstaltung_id',
    'GET /api/public/regionen nur_unterste',
    'GET /api/public/statistik/pfeilwerte mannschaft_id',
    'GET /api/public/statistik/pfeilwerte veranstaltung_id',
    'GET /api/public/statistik/pfeilwerte wettkampftag_id',
    'GET /api/public/statistik/schnitte mannschaft_id',
    'GET /api/public/statistik/schnitte veranstaltung_id',
    'GET /api/public/statistik/schnitte/alle veranstaltung_id',
    'GET /api/public/veranstaltungen liga_id',
    'GET /api/public/wettkampftage veranstaltung_id',
    'GET /api/veranstaltungen include_abgeschlossen',
    'GET /api/veranstaltungen sportjahr',
    'GET /api/veranstaltungen/sportjahre include_abgeschlossen',
    'GET /api/veranstaltungen/{veranstaltung_id}/tabelle wettkampftag_id',
    'GET /api/veranstaltungen/{veranstaltung_id}/vorjahres-mannschaften gleiches_jahr',
    'GET /api/wettkampftage veranstaltung_id',
}


def _german_query_params() -> set[str]:
    import backend.api as backend_api
    found = set()
    schema = backend_api.api.get_openapi_schema()
    for path, operations in schema['paths'].items():
        if path.startswith('/api/extern'):
            continue
        for method, operation in operations.items():
            for param in operation.get('parameters', []):
                if param['in'] != 'query':
                    continue
                tokens = {re.sub(r'\d+', '', t) for t in param['name'].lower().split('_')}
                if tokens & GERMAN_TOKENS:
                    found.add(f"{method.upper()} {path} {param['name']}")
    return found


class QueryParamNamesEnglishTests(SimpleTestCase):

    def test_query_parameter_are_english(self):
        found = _german_query_params()
        self.assertEqual(
            sorted(found - PENDING_QUERY_PARAMS), [],
            'Deutsche Query-Parameter gefunden — müssen Englisch sein (docs/schema-glossar.md).',
        )
        self.assertEqual(
            sorted(PENDING_QUERY_PARAMS - found), [],
            'In PENDING_QUERY_PARAMS stehen Parameter ohne deutschen Namen — bitte entfernen.',
        )
