import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.utils import timezone

from kiassistent import budget
from kiassistent.config import get_config
from kiassistent.models import KiNutzung
from kiassistent.tests.helpers import ki_settings
from tests_base import BaseAPITestCase

BERLIN = ZoneInfo('Europe/Berlin')


def _dt(*args):
    return datetime.datetime(*args, tzinfo=BERLIN)


class PeriodeTests(BaseAPITestCase):

    def test_tag(self):
        start, ende = budget.periode_grenzen('tag', _dt(2026, 11, 14, 23, 59))
        self.assertEqual((start, ende), (_dt(2026, 11, 14), _dt(2026, 11, 15)))

    def test_woche_beginnt_montag(self):
        # 2026-11-14 ist ein Samstag, Montag davor ist der 09.11.
        start, ende = budget.periode_grenzen('woche', _dt(2026, 11, 14, 10))
        self.assertEqual((start, ende), (_dt(2026, 11, 9), _dt(2026, 11, 16)))
        start, _ = budget.periode_grenzen('woche', _dt(2026, 11, 9, 0, 0))
        self.assertEqual(start, _dt(2026, 11, 9))

    def test_monat_inkl_jahreswechsel(self):
        self.assertEqual(budget.periode_grenzen('monat', _dt(2026, 11, 30, 23, 59)),
                         (_dt(2026, 11, 1), _dt(2026, 12, 1)))
        self.assertEqual(budget.periode_grenzen('monat', _dt(2026, 12, 31, 23, 59)),
                         (_dt(2026, 12, 1), _dt(2027, 1, 1)))

    def test_grenzen_in_berliner_zeit_nicht_utc(self):
        # 23:30 UTC am 30.11. ist in Berlin bereits der 01.12.
        utc = datetime.datetime(2026, 11, 30, 23, 30, tzinfo=datetime.timezone.utc)
        start, _ = budget.periode_grenzen('monat', utc)
        self.assertEqual(start, _dt(2026, 12, 1))

    def test_sommerzeitwechsel_tag_hat_gueltige_grenzen(self):
        start, ende = budget.periode_grenzen('tag', _dt(2026, 3, 29, 12))
        self.assertEqual(start.date(), datetime.date(2026, 3, 29))
        self.assertEqual(ende.date(), datetime.date(2026, 3, 30))
        utc = datetime.timezone.utc
        self.assertEqual((ende.astimezone(utc) - start.astimezone(utc)).total_seconds(), 23 * 3600)


class VerbrauchTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self.make_user('budget_u')
        self.other = self.make_user('budget_o')

    def _nutzung(self, user, status='ok', i=100, o=50, kosten='0.10', zeitpunkt=None):
        n = KiNutzung.objects.create(user=user, status=status, input_tokens=i, output_tokens=o,
                                     kosten_eur=Decimal(kosten))
        if zeitpunkt:
            KiNutzung.objects.filter(pk=n.pk).update(zeitpunkt=zeitpunkt)
        return n

    @ki_settings()
    def test_kosten_aus_echten_tokens_und_preisen(self):
        cfg = get_config()
        # 1000 in * 1 EUR/Mio + 500 out * 2 EUR/Mio = 0.002
        self.assertEqual(budget.berechne_kosten(cfg, 1000, 500), Decimal('0.002000'))

    @ki_settings()
    def test_nur_eigene_erfolgreiche_aufrufe_der_periode_zaehlen(self):
        self._nutzung(self.user, kosten='0.30')
        self._nutzung(self.user, kosten='0.20')
        self._nutzung(self.user, status='fehler', kosten='5')
        self._nutzung(self.other, kosten='0.50')
        self._nutzung(self.user, kosten='9', zeitpunkt=timezone.now() - datetime.timedelta(days=62))
        stand = budget.budget_stand(self.user, get_config())
        self.assertEqual(stand.verbraucht, Decimal('0.50'))
        self.assertEqual(stand.rest, Decimal('0.50'))

    @ki_settings(KI_BUDGET_EUR='', KI_BUDGET_TOKENS='1000')
    def test_token_modus_summiert_input_und_output(self):
        self._nutzung(self.user, i=300, o=200)
        self._nutzung(self.user, i=100, o=50)
        stand = budget.budget_stand(self.user, get_config())
        self.assertEqual(stand.verbraucht, Decimal(650))
        self.assertEqual(stand.rest, Decimal(350))

    @ki_settings()
    def test_rest_wird_nie_negativ(self):
        self._nutzung(self.user, kosten='5')
        self.assertEqual(budget.budget_stand(self.user, get_config()).rest, Decimal(0))

    @ki_settings()
    def test_reserviere_legt_fehlerzeile_an_und_schliesse_ab_zaehlt(self):
        cfg = get_config()
        n = budget.reserviere(self.user, None, cfg)
        self.assertEqual(n.status, 'fehler')
        self.assertEqual(budget.budget_stand(self.user, cfg).verbraucht, 0)
        budget.schliesse_ab(n, cfg, 2000, 1000)
        n.refresh_from_db()
        self.assertEqual((n.status, n.input_tokens, n.output_tokens), ('ok', 2000, 1000))
        self.assertEqual(n.kosten_eur, Decimal('0.004000'))
        self.assertEqual(budget.budget_stand(self.user, cfg).verbraucht, Decimal('0.004000'))

    @ki_settings()
    def test_reserviere_lehnt_bei_aufgebrauchtem_budget_ab(self):
        self._nutzung(self.user, kosten='1.00')
        with self.assertRaises(budget.LimitFehler) as ctx:
            budget.reserviere(self.user, None, get_config())
        self.assertEqual(ctx.exception.grund, 'budget')
        self.assertIsNotNone(ctx.exception.periode_ende)
        self.assertEqual(KiNutzung.objects.filter(user=self.user, status='fehler').count(), 0)

    @ki_settings()
    def test_naechste_periode_gibt_budget_wieder_frei(self):
        self._nutzung(self.user, kosten='1.00', zeitpunkt=timezone.now() - datetime.timedelta(days=40))
        n = budget.reserviere(self.user, None, get_config())
        self.assertEqual(n.status, 'fehler')

    @ki_settings(KI_COOLDOWN_SECONDS='30')
    def test_lock_verhindert_parallele_aufrufe_und_cooldown_greift(self):
        cfg = get_config()
        budget.hole_lock(self.user, cfg)
        with self.assertRaises(budget.LimitFehler) as ctx:
            budget.hole_lock(self.user, cfg)
        self.assertEqual(ctx.exception.grund, 'parallel')
        budget.gib_lock_frei(self.user)
        budget.starte_cooldown(self.user, cfg)
        with self.assertRaises(budget.LimitFehler) as ctx:
            budget.hole_lock(self.user, cfg)
        self.assertEqual(ctx.exception.grund, 'cooldown')
        self.assertGreater(ctx.exception.retry_after, 0)
        # Nach dem Cooldown-Fehler ist der Lock wieder frei (kein Dauer-Lock)
        cache.delete(f'ki:cooldown:{self.user.pk}')
        budget.hole_lock(self.user, cfg)

    @ki_settings(KI_COOLDOWN_SECONDS='0')
    def test_cooldown_null_ist_aus(self):
        cfg = get_config()
        budget.starte_cooldown(self.user, cfg)
        budget.hole_lock(self.user, cfg)
