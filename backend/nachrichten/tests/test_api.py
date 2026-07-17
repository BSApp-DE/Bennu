"""Tests für NachrichtController (Issue #99)."""
from django.core.cache import cache

from nachrichten.models import Nachricht
from tests_base import BaseAPITestCase

NACHRICHTEN_URL = '/api/nachrichten'


class NachrichtenAPITests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff()
        self.region = self.make_region()
        self.liga = self.make_liga(region=self.region)
        self.ligaleiter = self.grant(self.make_user('ligaleiter'), 'change_liga')
        self.liga.verantwortlicher = self.ligaleiter
        self.liga.save()

        self.verein = self.make_verein(region=self.region)
        self.sportleiter = self.grant(self.make_user('sportleiter'), 'manage_own_verein')
        self.verein.mitarbeiter.add(self.sportleiter)

        self.anderer_verein = self.make_verein(name='Anderer Verein', region=self.region)
        self.anderer_sportleiter = self.grant(self.make_user('anderer_sportleiter'), 'manage_own_verein')
        self.anderer_verein.mitarbeiter.add(self.anderer_sportleiter)

        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        self.make_mannschaft(verein=self.verein, veranstaltung=self.veranstaltung)

    # ── Senden ────────────────────────────────────────────────────────────────

    def test_sportleiter_kann_eigenen_ligaleiter_anschreiben(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.ligaleiter.id, 'betreff': 'Frage', 'text': '<p>Hallo</p>',
        }, user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Nachricht.objects.filter(betreff='Frage').exists())

    def test_sportleiter_kann_sportleiter_nicht_anschreiben(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.anderer_sportleiter.id, 'betreff': 'Frage', 'text': 'Hallo',
        }, user=self.sportleiter)
        self.assertEqual(r.status_code, 403)

    def test_html_wird_sanitized(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.ligaleiter.id, 'betreff': 'Frage',
            'text': '<p>Text</p><script>alert(1)</script>',
        }, user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        n = Nachricht.objects.get(betreff='Frage')
        self.assertNotIn('<script>', n.text)
        self.assertIn('<p>Text</p>', n.text)

    def test_unauthenticated(self):
        r = self.client.post(NACHRICHTEN_URL, data='{}', content_type='application/json')
        self.assertEqual(r.status_code, 401)

    def test_an_admins_fan_out(self):
        anderer_staff = self.make_staff('staff2')
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': 'admins', 'betreff': 'Problem', 'text': 'Hilfe',
        }, user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        nachrichten = Nachricht.objects.filter(betreff='Problem')
        self.assertEqual(nachrichten.count(), 2)
        gruppen = set(nachrichten.values_list('broadcast_gruppe', flat=True))
        self.assertEqual(len(gruppen), 1)
        self.assertEqual(
            set(nachrichten.values_list('empfaenger_id', flat=True)),
            {self.staff.id, anderer_staff.id},
        )

    # ── Threading ─────────────────────────────────────────────────────────────

    def test_antwort_referenziert_parent(self):
        original = Nachricht.objects.create(
            sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='Frage', text='Hallo',
        )
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.sportleiter.id, 'betreff': 'Re: Frage', 'text': 'Antwort',
            'parent_id': original.id,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        antwort = Nachricht.objects.get(betreff='Re: Frage')
        self.assertEqual(antwort.parent_id, original.id)

    def test_detail_liefert_kompletten_thread(self):
        original = Nachricht.objects.create(
            sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='Frage', text='Hallo',
        )
        antwort = Nachricht.objects.create(
            sender=self.ligaleiter, empfaenger=self.sportleiter, betreff='Re: Frage', text='Antwort',
            parent=original,
        )
        r = self.get(f'{NACHRICHTEN_URL}/{original.id}', user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        thread_ids = {t['id'] for t in r.json()['thread']}
        self.assertEqual(thread_ids, {original.id, antwort.id})

    def test_detail_idor_forbidden(self):
        original = Nachricht.objects.create(
            sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='Frage', text='Hallo',
        )
        r = self.get(f'{NACHRICHTEN_URL}/{original.id}', user=self.anderer_sportleiter)
        self.assertEqual(r.status_code, 403)

    def test_detail_broadcast_anzahl(self):
        import uuid
        gruppe = uuid.uuid4()
        n1 = Nachricht.objects.create(
            sender=self.ligaleiter, empfaenger=self.sportleiter, betreff='Sitzung', text='x',
            broadcast_gruppe=gruppe,
        )
        Nachricht.objects.create(
            sender=self.ligaleiter, empfaenger=self.anderer_sportleiter, betreff='Sitzung', text='x',
            broadcast_gruppe=gruppe,
        )
        r = self.get(f'{NACHRICHTEN_URL}/{n1.id}', user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['broadcast_anzahl'], 1)

    def test_detail_broadcast_anzahl_null_ohne_broadcast(self):
        n = Nachricht.objects.create(sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='A', text='x')
        r = self.get(f'{NACHRICHTEN_URL}/{n.id}', user=self.sportleiter)
        self.assertEqual(r.json()['broadcast_anzahl'], 0)

    def test_detail_staff_darf_immer_lesen(self):
        original = Nachricht.objects.create(
            sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='Frage', text='Hallo',
        )
        r = self.get(f'{NACHRICHTEN_URL}/{original.id}', user=self.staff)
        self.assertEqual(r.status_code, 200)

    # ── Posteingang ───────────────────────────────────────────────────────────

    def test_list_zeigt_gesendete_und_empfangene(self):
        Nachricht.objects.create(sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='A', text='x')
        Nachricht.objects.create(sender=self.ligaleiter, empfaenger=self.sportleiter, betreff='B', text='x')
        Nachricht.objects.create(
            sender=self.anderer_sportleiter, empfaenger=self.staff, betreff='C', text='x',
        )
        r = self.get(NACHRICHTEN_URL, user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        betreffs = {n['betreff'] for n in r.json()}
        self.assertEqual(betreffs, {'A', 'B'})

    # ── Gelesen markieren ─────────────────────────────────────────────────────

    def test_markiere_gelesen_nur_eigener_empfaenger(self):
        n = Nachricht.objects.create(sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='A', text='x')
        r = self.patch_json(f'{NACHRICHTEN_URL}/{n.id}/gelesen', {}, user=self.anderer_sportleiter)
        self.assertEqual(r.status_code, 403)
        n.refresh_from_db()
        self.assertIsNone(n.gelesen_am)

    def test_markiere_gelesen_erfolgreich(self):
        n = Nachricht.objects.create(sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='A', text='x')
        r = self.patch_json(f'{NACHRICHTEN_URL}/{n.id}/gelesen', {}, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        n.refresh_from_db()
        self.assertIsNotNone(n.gelesen_am)

    def test_ungelesen_anzahl(self):
        Nachricht.objects.create(sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='A', text='x')
        Nachricht.objects.create(sender=self.sportleiter, empfaenger=self.ligaleiter, betreff='B', text='x')
        r = self.get(f'{NACHRICHTEN_URL}/ungelesen-anzahl', user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['anzahl'], 2)

    # ── Empfänger-Optionen ────────────────────────────────────────────────────

    def test_empfaenger_optionen_sportleiter_sieht_eigenen_ligaleiter(self):
        r = self.get(f'{NACHRICHTEN_URL}/empfaenger-optionen', user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        usernames = {o['username'] for o in r.json()}
        self.assertEqual(usernames, {'ligaleiter'})

    def test_empfaenger_optionen_ligaleiter_sieht_eigene_sportleiter(self):
        r = self.get(f'{NACHRICHTEN_URL}/empfaenger-optionen', user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        usernames = {o['username'] for o in r.json()}
        self.assertIn('sportleiter', usernames)
        self.assertIn('anderer_sportleiter', usernames)

    # ── Broadcast ─────────────────────────────────────────────────────────────

    def test_broadcast_erzeugt_n_nachrichten(self):
        anderer_verein_mit_team = self.make_verein(name='Team 2 Verein', region=self.region)
        sportleiter_2 = self.grant(self.make_user('sportleiter_2'), 'manage_own_verein')
        anderer_verein_mit_team.mitarbeiter.add(sportleiter_2)
        self.make_mannschaft(verein=anderer_verein_mit_team, veranstaltung=self.veranstaltung, nummer=2)

        r = self.post_json(f'{NACHRICHTEN_URL}/broadcast', {
            'veranstaltung_id': self.veranstaltung.id, 'betreff': 'Sitzung', 'text': 'Einladung',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['anzahl'], 2)
        nachrichten = Nachricht.objects.filter(betreff='Sitzung')
        self.assertEqual(nachrichten.count(), 2)
        gruppen = set(nachrichten.values_list('broadcast_gruppe', flat=True))
        self.assertEqual(len(gruppen), 1)

    def test_broadcast_forbidden_fuer_fremde_liga(self):
        andere_liga = self.make_liga(name='Andere Liga', region=self.region)
        andere_veranstaltung = self.make_veranstaltung(liga=andere_liga, ligaleiter=self.staff)
        r = self.post_json(f'{NACHRICHTEN_URL}/broadcast', {
            'veranstaltung_id': andere_veranstaltung.id, 'betreff': 'Sitzung', 'text': 'Einladung',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 403)

    def test_broadcast_forbidden_fuer_sportleiter(self):
        r = self.post_json(f'{NACHRICHTEN_URL}/broadcast', {
            'veranstaltung_id': self.veranstaltung.id, 'betreff': 'Sitzung', 'text': 'Einladung',
        }, user=self.sportleiter)
        self.assertEqual(r.status_code, 403)


class NachrichtReplySecurityTests(BaseAPITestCase):
    """Security-Fix (Review-Fund #1): Eine 'Antwort' darf keinen Dritten in einen bestehenden
    Thread einschleusen — der Empfänger wird serverseitig auf den Gegenpart der
    Ursprungsnachricht erzwungen, data.empfaenger_id wird bei gesetztem parent_id ignoriert."""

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
        self.verein.mitarbeiter.add(self.sportleiter)

        # Dritter Sportleiter, den der Ligaleiter nach der Berechtigungsmatrix eigentlich
        # legitim anschreiben dürfte (gleiche Region) — genau deshalb ist er als "Einschleus-
        # Ziel" für den Hijack-Versuch realistisch (kein ohnehin schon verbotener Empfänger).
        self.dritter_verein = self.make_verein(name='Dritter Verein', region=self.region)
        self.dritter_sportleiter = self.grant(self.make_user('dritter_sportleiter'), 'manage_own_verein')
        self.dritter_verein.mitarbeiter.add(self.dritter_sportleiter)

        self.original = Nachricht.objects.create(
            sender=self.ligaleiter, empfaenger=self.sportleiter, betreff='Frage', text='Hallo',
        )

    def test_manipulierter_empfaenger_in_antwort_wird_ignoriert(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.dritter_sportleiter.id, 'betreff': 'Re: Frage', 'text': 'Hallo Dritter',
            'parent_id': self.original.id,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        antwort = Nachricht.objects.get(betreff='Re: Frage')
        self.assertEqual(antwort.empfaenger_id, self.sportleiter.id)
        self.assertNotEqual(antwort.empfaenger_id, self.dritter_sportleiter.id)

    def test_admins_wert_in_antwort_faechert_nicht_auf(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': 'admins', 'betreff': 'Re: Frage', 'text': 'Antwort',
            'parent_id': self.original.id,
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)
        antworten = Nachricht.objects.filter(betreff='Re: Frage')
        self.assertEqual(antworten.count(), 1)
        self.assertEqual(antworten.first().empfaenger_id, self.sportleiter.id)

    def test_antwort_vom_empfaenger_geht_zurueck_an_sender(self):
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.dritter_sportleiter.id, 'betreff': 'Re: Frage', 'text': 'Antwort',
            'parent_id': self.original.id,
        }, user=self.sportleiter)
        self.assertEqual(r.status_code, 200)
        antwort = Nachricht.objects.get(betreff='Re: Frage')
        self.assertEqual(antwort.empfaenger_id, self.ligaleiter.id)


class NachrichtRateLimitTests(BaseAPITestCase):
    """Security-Fix (Review-Fund #2): unbegrenzte Nachrichtenerstellung."""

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
        self.verein.mitarbeiter.add(self.sportleiter)
        self.veranstaltung = self.make_veranstaltung(liga=self.liga, ligaleiter=self.staff)
        self.make_mannschaft(verein=self.verein, veranstaltung=self.veranstaltung)

    def test_nachricht_senden_wird_nach_limit_blockiert(self):
        from nachrichten.api import _NACHRICHT_RATE_LIMIT

        for i in range(_NACHRICHT_RATE_LIMIT):
            r = self.post_json(NACHRICHTEN_URL, {
                'empfaenger_id': self.ligaleiter.id, 'betreff': f'Frage {i}', 'text': 'x',
            }, user=self.sportleiter)
            self.assertEqual(r.status_code, 200)

        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.ligaleiter.id, 'betreff': 'Zu viel', 'text': 'x',
        }, user=self.sportleiter)
        self.assertEqual(r.status_code, 429)

    def test_andere_user_haben_eigenes_kontingent(self):
        from nachrichten.api import _NACHRICHT_RATE_LIMIT

        for i in range(_NACHRICHT_RATE_LIMIT):
            r = self.post_json(NACHRICHTEN_URL, {
                'empfaenger_id': self.ligaleiter.id, 'betreff': f'Frage {i}', 'text': 'x',
            }, user=self.sportleiter)
            self.assertEqual(r.status_code, 200)

        # ligaleiter hat ein eigenes Kontingent, unabhängig vom sportleiter
        r = self.post_json(NACHRICHTEN_URL, {
            'empfaenger_id': self.sportleiter.id, 'betreff': 'Antwort', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 200)

    def test_broadcast_wird_nach_limit_blockiert(self):
        from nachrichten.api import _BROADCAST_RATE_LIMIT

        for i in range(_BROADCAST_RATE_LIMIT):
            r = self.post_json(f'{NACHRICHTEN_URL}/broadcast', {
                'veranstaltung_id': self.veranstaltung.id, 'betreff': f'Sitzung {i}', 'text': 'x',
            }, user=self.ligaleiter)
            self.assertEqual(r.status_code, 200)

        r = self.post_json(f'{NACHRICHTEN_URL}/broadcast', {
            'veranstaltung_id': self.veranstaltung.id, 'betreff': 'Zu viel', 'text': 'x',
        }, user=self.ligaleiter)
        self.assertEqual(r.status_code, 429)
