"""Auf- und Abstiegsplätze je Veranstaltung (Issue #195): anlegen, ändern, validieren, Rechte."""
import datetime

from tests_base import BaseAPITestCase


class AufAbstiegTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.make_staff()
        self.liga = self.make_liga()
        self.ev = self.make_veranstaltung(liga=self.liga)
        self.url = f'/api/veranstaltungen/{self.ev.id}'

    def create_payload(self, **extra):
        return {
            'name': 'Saison', 'sport_year': 2031, 'league_id': self.liga.id, 'size': 8,
            'registration_deadline': datetime.date(2031, 1, 1).isoformat(), **extra,
        }

    def test_default_is_zero(self):
        r = self.get(self.url, user=self.admin)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['promotion_places'], 0)
        self.assertEqual(r.json()['relegation_places'], 0)

    def test_create_with_places(self):
        r = self.post_json('/api/veranstaltungen',
                           self.create_payload(promotion_places=1, relegation_places=2), self.admin)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual((r.json()['promotion_places'], r.json()['relegation_places']), (1, 2))

    def test_update_places_persists(self):
        r = self.patch_json(self.url, {'promotion_places': 2, 'relegation_places': 1}, self.admin)
        self.assertEqual(r.status_code, 200, r.content)
        self.ev.refresh_from_db()
        self.assertEqual((self.ev.aufstiegsplaetze, self.ev.abstiegsplaetze), (2, 1))
        # Teil-Update lässt den anderen Wert unangetastet
        self.patch_json(self.url, {'promotion_places': 3}, self.admin)
        self.ev.refresh_from_db()
        self.assertEqual((self.ev.aufstiegsplaetze, self.ev.abstiegsplaetze), (3, 1))

    def test_sum_must_not_exceed_size(self):
        self.ev.groesse = 4
        self.ev.save()
        r = self.patch_json(self.url, {'promotion_places': 3, 'relegation_places': 2}, self.admin)
        self.assertEqual(r.status_code, 400)
        self.ev.refresh_from_db()
        self.assertEqual((self.ev.aufstiegsplaetze, self.ev.abstiegsplaetze), (0, 0))

    def test_shrinking_size_checks_existing_places(self):
        self.ev.groesse = 8
        self.ev.save()
        self.patch_json(self.url, {'promotion_places': 3, 'relegation_places': 3}, self.admin)
        r = self.patch_json(self.url, {'size': 4}, self.admin)
        self.assertEqual(r.status_code, 400)

    def test_negative_values_rejected(self):
        r = self.patch_json(self.url, {'promotion_places': -1}, self.admin)
        self.assertEqual(r.status_code, 422)

    def test_create_rejects_too_many_places(self):
        r = self.post_json('/api/veranstaltungen',
                           self.create_payload(promotion_places=5, relegation_places=4), self.admin)
        self.assertEqual(r.status_code, 400)

    def test_unauthenticated_and_forbidden(self):
        r = self.client.patch(self.url, data='{"promotion_places": 1}', content_type='application/json')
        self.assertEqual(r.status_code, 401)
        other = self.make_user('niemand', 'pw12345678')
        r = self.patch_json(self.url, {'promotion_places': 1}, other)
        self.assertEqual(r.status_code, 403)
