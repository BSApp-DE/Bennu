"""`GET /api/public/mannschaften/{id}` liefert `event.league_id` (Issue #178, Match-Link)."""
from tests_base import BaseAPITestCase


class TeamDetailLeagueIdTests(BaseAPITestCase):
    def test_event_contains_league_id(self):
        ev = self.make_veranstaltung()
        team = self.make_mannschaft(self.make_verein(), ev)
        r = self.client.get(f'/api/public/mannschaften/{team.id}')
        self.assertEqual(r.status_code, 200)
        event = r.json()['event']
        self.assertEqual(event['league_id'], ev.liga_id)
        self.assertEqual(event['id'], ev.id)

    def test_no_event(self):
        team = self.make_mannschaft(self.make_verein())
        self.assertIsNone(self.client.get(f'/api/public/mannschaften/{team.id}').json()['event'])
