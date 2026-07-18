"""Tests für Issue #122: Mehrfachempfänger-API (`empfaenger_ids`) + Vereinsrollen-Preset
(`GET /nachrichten/verein-empfaenger`)."""
from django.core.cache import cache

from nachrichten.models import Nachricht
from tests_base import BaseAPITestCase

NACHRICHTEN_URL = '/api/nachrichten'
VEREIN_EMPFAENGER_URL = '/api/nachrichten/verein-empfaenger'


class MultiRecipientTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)
        self.ligaleiter = self.grant(self.make_user('ligaleiter'), 'change_liga')
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

        self.verein = self.make_verein(region=self.region)
        self.sportleiter1 = self.grant(self.make_user('sportleiter1'), 'manage_own_verein')
        self.sportleiter2 = self.grant(self.make_user('sportleiter2'), 'manage_own_verein')
        self.verein.mitarbeiter.add(self.sportleiter1, self.sportleiter2)

        self.andere_region = self.make_region('Andere Region')
        self.anderer_verein = self.make_verein(name='Anderer Verein', region=self.andere_region)
        self.fremder_sportleiter = self.grant(self.make_user('fremder_sportleiter'), 'manage_own_verein')
        self.anderer_verein.mitarbeiter.add(self.fremder_sportleiter)

    # ── empfaenger_ids: Erfolg ───────────────────────────────────────────────

    def test_staff_kann_mehrfachempfaenger_senden(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [self.sportleiter1.id, self.sportleiter2.id],
            'betreff': 'Info', 'text': 'x',
        }, user=self.staff)
        self.assertEqual(r.status_code, 200)
        nachrichten = Nachricht.objects.filter(betreff='Info')
        self.assertEqual(nachrichten.count(), 2)
        gruppen = set(nachrichten.values_list('broadcast_gruppe', flat=True))
        self.assertEqual(len(gruppen), 1)
        self.assertIsNotNone(list(gruppen)[0])

    def test_ligaleiter_kann_mehrfachempfaenger_in_eigener_region_senden(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [self.sportleiter1.id, self.sportleiter2.id],
            'betreff': 'Info', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Nachricht.objects.filter(betreff='Info').count(), 2)

    def test_einzelner_empfaenger_ohne_gruppe(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [self.sportleiter1.id],
            'betreff': 'Einzel', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        n = Nachricht.objects.get(betreff='Einzel')
        self.assertIsNone(n.broadcast_gruppe)

    def test_duplikate_werden_dedupliziert(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [self.sportleiter1.id, self.sportleiter1.id, self.sportleiter2.id],
            'betreff': 'Dedupe', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Nachricht.objects.filter(betreff='Dedupe').count(), 2)

    # ── empfaenger_ids: Ablehnung ────────────────────────────────────────────

    def test_sportleiter_darf_empfaenger_ids_nicht_nutzen(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [self.ligaleiter.id],
            'betreff': 'X', 'text': 'x',
        }, user=self.sportleiter1)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Nachricht.objects.filter(betreff='X').count(), 0)

    def test_leere_liste_wird_abgelehnt(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [], 'betreff': 'X', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 422)

    def test_beide_empfaengerfelder_gesetzt_wird_abgelehnt(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.sportleiter1.id, 'empfaenger_ids': [self.sportleiter2.id],
            'betreff': 'X', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 422)

    def test_nicht_existierende_id_ergibt_404_und_erstellt_nichts(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [self.sportleiter1.id, 999999],
            'betreff': 'X', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 404)
        self.assertEqual(Nachricht.objects.filter(betreff='X').count(), 0)

    def test_teilweise_unerlaubter_empfaenger_erstellt_nichts(self):
        """Alles-oder-Nichts: ligaleiter darf sportleiter1 (eigene Region) anschreiben, aber
        nicht fremder_sportleiter (andere Region) — der gesamte Request muss scheitern,
        keine der beiden Nachrichten darf erstellt werden."""
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [self.sportleiter1.id, self.fremder_sportleiter.id],
            'betreff': 'X', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Nachricht.objects.filter(betreff='X').count(), 0)

    def test_unauthenticated(self):
        r = self.client.post(
            NACHRICHTEN_URL, data='{"empfaenger_ids": [1], "betreff": "x", "text": "x"}',
            content_type='application/json',
        )
        self.assertEqual(r.status_code, 401)

    def test_parent_id_ignoriert_empfaenger_ids(self):
        original = Nachricht.objects.create(
            sender=self.sportleiter1, empfaenger=self.ligaleiter, betreff='Frage', text='Hallo',
        )
        r = self.post_json(NACHRICHTEN_URL, {
            'parent_id': original.id,
            'empfaenger_ids': [self.sportleiter2.id, self.fremder_sportleiter.id],
            'betreff': 'Re: Frage', 'text': 'Antwort',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        antwort = Nachricht.objects.get(betreff='Re: Frage')
        # Empfänger ist der serverseitig bestimmte Gegenpart (sportleiter1), nicht einer der
        # in empfaenger_ids übergebenen User.
        self.assertEqual(antwort.empfaenger_id, self.sportleiter1.id)

    # ── Rate-Limiting: N Einheiten statt 1 ───────────────────────────────────

    def test_rate_limit_zaehlt_n_empfaenger(self):
        from nachrichten.api import _NACHRICHT_RATE_LIMIT

        viele_ids = []
        for i in range(_NACHRICHT_RATE_LIMIT - 1):
            u = self.grant(self.make_user(f'sl_{i}'), 'manage_own_verein')
            self.verein.mitarbeiter.add(u)
            viele_ids.append(u.id)

        # Kontingent fast ausgeschöpft (29 von 30), 2 weitere Empfänger würden es überschreiten.
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': viele_ids, 'betreff': 'Batch', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Nachricht.objects.filter(betreff='Batch').count(), len(viele_ids))

        r2 = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_ids': [self.sportleiter1.id, self.sportleiter2.id],
            'betreff': 'Zu viel', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r2.status_code, 429)
        self.assertEqual(Nachricht.objects.filter(betreff='Zu viel').count(), 0)


class VereinEmpfaengerTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)
        self.ligaleiter = self.grant(self.make_user('ligaleiter'), 'change_liga')
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

        self.verein = self.make_verein(region=self.region)
        self.sportleiter = self.grant(self.make_user('sportleiter'), 'manage_own_verein')
        self.ausrichter = self.grant(self.make_user('ausrichter'), 'run_wettkampftag')
        self.verein.mitarbeiter.add(self.sportleiter, self.ausrichter)

        self.andere_region = self.make_region('Andere Region')
        self.anderer_verein = self.make_verein(name='Anderer Verein', region=self.andere_region)

    def _url(self, verein_id, rolle):
        return f'{VEREIN_EMPFAENGER_URL}?verein_id={verein_id}&rolle={rolle}'

    def test_staff_bekommt_sportleiter_des_vereins(self):
        r = self.get(self._url(self.verein.id, 'sportleiter'), user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual({u['id'] for u in data}, {self.sportleiter.id})

    def test_staff_bekommt_ausrichter_des_vereins(self):
        r = self.get(self._url(self.verein.id, 'ausrichter'), user=self.staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual({u['id'] for u in data}, {self.ausrichter.id})

    def test_ligaleiter_in_eigener_region_erlaubt(self):
        r = self.get(self._url(self.verein.id, 'sportleiter'), user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual({u['id'] for u in r.json()}, {self.sportleiter.id})

    def test_ligaleiter_ausserhalb_region_verboten(self):
        r = self.get(self._url(self.anderer_verein.id, 'sportleiter'), user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_leeres_ergebnis_ohne_passende_rolle(self):
        leerer_verein = self.make_verein(name='Leerer Verein', region=self.region)
        r = self.get(self._url(leerer_verein.id, 'ausrichter'), user=self.staff)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    def test_schliesst_anfragenden_selbst_aus(self):
        # staff ist selbst mit manage_own_verein-Recht im Verein Mitarbeiter (Edge-Case:
        # Anfragender ist gleichzeitig Träger der abgefragten Rolle) — darf sich nicht selbst
        # in der Ergebnisliste sehen.
        staff_als_sportleiter = self.grant(self.staff, 'manage_own_verein')
        self.verein.mitarbeiter.add(staff_als_sportleiter)
        r = self.get(self._url(self.verein.id, 'sportleiter'), user=staff_als_sportleiter)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(staff_als_sportleiter.id, [u['id'] for u in r.json()])
        self.assertIn(self.sportleiter.id, [u['id'] for u in r.json()])

    def test_sportleiter_ohne_ligaleiter_rechte_verboten(self):
        r = self.get(self._url(self.verein.id, 'sportleiter'), user=self.sportleiter)
        self.assertEqual(r.status_code, 403)

    def test_unauthenticated(self):
        r = self.client.get(self._url(self.verein.id, 'sportleiter'))
        self.assertEqual(r.status_code, 401)
