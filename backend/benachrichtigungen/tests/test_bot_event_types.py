"""Standard-Ereignisse und Umschalten der Einzelbegegnungs-Hinweise je Abo."""
from benachrichtigungen.models import EventType, PublicSubscription

from .test_bot import BotBase, cb, msg


class EventTypeTests(BotBase):
    def setUp(self):
        super().setUp()
        self.post(cb(7, f'sub:liga:{self.liga.pk}'))
        self.sub = PublicSubscription.objects.get(league=self.liga)

    def test_new_subscription_excludes_single_matches(self):
        self.assertEqual(
            set(self.sub.event_types), {EventType.MATCHDAY_RESULT, EventType.MATCHDAY_REMINDER},
        )

    def test_toggle_enables_and_disables_match_final(self):
        self.post(cb(7, f'tgl:{self.sub.pk}'))
        self.sub.refresh_from_db()
        self.assertIn(EventType.MATCH_FINAL, self.sub.event_types)
        self.assertIn('inkl. einzelner Begegnungen', self.last_text())
        self.post(cb(7, f'tgl:{self.sub.pk}'))
        self.sub.refresh_from_db()
        self.assertNotIn(EventType.MATCH_FINAL, self.sub.event_types)

    def test_toggle_foreign_subscription_not_possible(self):
        self.post(cb(8, f'tgl:{self.sub.pk}'))
        self.sub.refresh_from_db()
        self.assertNotIn(EventType.MATCH_FINAL, self.sub.event_types)
        self.assertIn('gibt es nicht', self.last_text())
