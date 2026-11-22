"""Issue #166: GET /api/homepage/naechste-termine — Termine nach Datum gruppiert."""
import datetime

from django.test import override_settings
from django.utils import timezone

from homepage.api import _TERMINE_PRO_TAG_MAX
from tests_base import BaseAPITestCase
from wettkampf.models import Veranstaltung, Wettkampftag

URL = '/api/homepage/naechste-termine'
ALT_URL = '/api/homepage/naechste-wettkampftage'


def _tag(offset: int) -> datetime.date:
    return timezone.localdate() + datetime.timedelta(days=offset)


class NaechsteTermineTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self._liga_zaehler = 0

    def liga(self, name):
        self._liga_zaehler += 1
        return self.make_liga(name)

    def termin(self, liga, datum, tag=1, phase=Veranstaltung.Phase.LAUFEND, **kw):
        va = Veranstaltung.objects.filter(liga=liga, sportjahr=2025).first() or Veranstaltung.objects.create(
            name=f'{liga.name} 2025', sportjahr=2025, liga=liga, meldedeadline=datetime.date(2025, 6, 1),
            groesse=4, phase=phase,
        )
        return Wettkampftag.objects.create(veranstaltung=va, tag=tag, datum=datum, **kw)

    def get_tage(self, **params):
        r = self.client.get(URL, params)
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    # ── Grundverhalten ───────────────────────────────────────────────────────

    def test_oeffentlich_ohne_login_und_leer(self):
        self.assertEqual(self.get_tage(), [])

    def test_nur_kuenftige_termine_ab_heute_alle_phasen(self):
        a, b, c = self.liga('A'), self.liga('B'), self.liga('C')
        self.termin(a, _tag(-1))  # gestern → nicht enthalten
        self.termin(b, _tag(0), phase=Veranstaltung.Phase.GEPLANT)  # heute, geplant → enthalten
        self.termin(c, _tag(3), phase=Veranstaltung.Phase.ABGESCHLOSSEN)
        daten = [g['date'] for g in self.get_tage()]
        self.assertEqual(daten, [_tag(0).isoformat(), _tag(3).isoformat()])

    def test_gruppiert_nach_datum_mit_anzahl_ligen_und_terminen(self):
        a, b = self.liga('Alpha-Liga'), self.liga('Beta-Liga')
        t1 = self.termin(a, _tag(2), tag=1)
        t2 = self.termin(b, _tag(2), tag=1)
        t3 = self.termin(a, _tag(9), tag=2)
        gruppen = self.get_tage()
        self.assertEqual(len(gruppen), 2)
        erste, zweite = gruppen
        self.assertEqual((erste['date'], erste['count']), (_tag(2).isoformat(), 2))
        self.assertEqual([t['id'] for t in erste['appointments']], [t1.id, t2.id])
        self.assertEqual([l['name'] for l in erste['leagues']], ['Alpha-Liga', 'Beta-Liga'])
        self.assertEqual((zweite['date'], zweite['count']), (_tag(9).isoformat(), 1))
        self.assertEqual([t['id'] for t in zweite['appointments']], [t3.id])
        self.assertEqual([l['id'] for l in zweite['leagues']], [a.id])

    def test_termin_enthaelt_dieselben_felder_wie_der_bisherige_endpoint(self):
        liga = self.liga('Feldtest')
        verein = self.make_verein('SV Ausrichter')
        self.termin(liga, _tag(4), ortsname='Ditzingen', ortsinfo='Halle', beginn='14:00', ausrichter=verein)
        neu = self.get_tage()[0]['appointments'][0]
        alt = self.client.get(ALT_URL).json()[0]
        self.assertEqual(neu, alt)
        self.assertEqual(neu['host_name'], 'SV Ausrichter')

    def test_ligen_sind_je_tag_eindeutig_und_nach_name_sortiert(self):
        zett, anton = self.liga('Zett-Liga'), self.liga('anton-Liga')
        self.termin(zett, _tag(1), tag=1)
        self.termin(zett, _tag(1), tag=2)  # zweite Veranstaltung derselben Liga am selben Tag
        self.termin(anton, _tag(1), tag=1)
        gruppe = self.get_tage()[0]
        self.assertEqual(gruppe['count'], 3)
        self.assertEqual([l['name'] for l in gruppe['leagues']], ['anton-Liga', 'Zett-Liga'])  # ohne Groß-/Kleinschreibung

    def test_termine_je_tag_nach_liga_name_dann_tag_sortiert(self):
        b, a = self.liga('Bravo'), self.liga('Alpha')
        t_b = self.termin(b, _tag(1), tag=1)
        t_a2 = self.termin(a, _tag(1), tag=2)
        t_a1 = self.termin(a, _tag(1), tag=1)
        ids = [t['id'] for t in self.get_tage()[0]['appointments']]
        self.assertEqual(ids, [t_a1.id, t_a2.id, t_b.id])

    # ── Kernpunkt: `tage` begrenzt Datums-Gruppen, nicht Termine ─────────────

    def test_tage_begrenzt_die_zahl_der_termintage_nicht_der_termine(self):
        ligen = [self.liga(f'Liga {i}') for i in range(8)]
        for liga in ligen:  # 8 Termine am selben Datum (mehr als der Default 5)
            self.termin(liga, _tag(2))
        self.termin(ligen[0], _tag(10), tag=2)
        self.termin(ligen[1], _tag(20), tag=2)
        gruppen = self.get_tage(days=2)
        self.assertEqual([g['count'] for g in gruppen], [8, 1])
        self.assertEqual(len(gruppen[0]['appointments']), 8)
        # mit Default 5 sieht man auch die späteren Tage
        self.assertEqual(len(self.get_tage()), 3)

    def test_tage_default_ist_fuenf(self):
        liga = self.liga('Viele Tage')
        for i in range(8):
            self.termin(liga, _tag(i + 1), tag=i + 1)
        self.assertEqual(len(self.get_tage()), 5)

    def test_tage_validierung(self):
        for wert in ('0', '51', '-1', 'abc', ''):
            with self.subTest(wert):
                self.assertEqual(self.client.get(URL, {'days': wert}).status_code, 422, wert)
        self.assertEqual(self.client.get(URL, {'days': 50}).status_code, 200)
        self.assertEqual(self.client.get(URL, {'days': 1}).status_code, 200)

    # ── Sicherheitsgrenze und Performance ────────────────────────────────────

    def test_termine_je_tag_sind_gekappt_anzahl_bleibt_echt(self):
        liga = self.liga('Kappung')
        va = Veranstaltung.objects.create(
            name='V', sportjahr=2025, liga=liga, meldedeadline=datetime.date(2025, 6, 1), groesse=4,
            phase=Veranstaltung.Phase.LAUFEND,
        )
        Wettkampftag.objects.bulk_create([
            Wettkampftag(veranstaltung=va, tag=i + 1, datum=_tag(1)) for i in range(_TERMINE_PRO_TAG_MAX + 5)
        ])
        gruppe = self.get_tage()[0]
        self.assertEqual(gruppe['count'], _TERMINE_PRO_TAG_MAX + 5)
        self.assertEqual(len(gruppe['appointments']), _TERMINE_PRO_TAG_MAX)

    def test_anzahl_der_abfragen_ist_konstant(self):
        ligen = [self.liga(f'Perf {i}') for i in range(6)]
        for i, liga in enumerate(ligen):
            self.termin(liga, _tag(1 + i % 3), tag=1 + i)
        with self.assertNumQueries(2):
            r = self.client.get(URL, {'days': 5})
        self.assertEqual(r.status_code, 200)

    def test_leere_antwort_braucht_nur_eine_abfrage(self):
        with self.assertNumQueries(1):
            self.assertEqual(self.client.get(URL).json(), [])

    # ── Abgrenzung ───────────────────────────────────────────────────────────

    def test_alter_endpoint_bleibt_unveraendert(self):
        liga = self.liga('Alt')
        for i in range(3):
            self.termin(liga, _tag(1), tag=i + 1)
        alt = self.client.get(ALT_URL, {'count': 2}).json()
        self.assertEqual(len(alt), 2)  # flach, begrenzt nach Einträgen
        self.assertEqual(len(self.get_tage()[0]['appointments']), 3)

    @override_settings(PUBLIC_RATE_LIMIT=2, PUBLIC_RATE_LIMIT_WINDOW=60, PUBLIC_RATE_LIMIT_WHITELIST=[])
    def test_unterliegt_dem_rate_limit_der_oeffentlichen_api(self):
        from django.core.cache import cache, caches
        cache.clear()
        caches['ratelimit'].clear()
        for _ in range(2):
            self.assertEqual(self.client.get(URL, REMOTE_ADDR='10.9.9.9').status_code, 200)
        self.assertEqual(self.client.get(URL, REMOTE_ADDR='10.9.9.9').status_code, 429)
