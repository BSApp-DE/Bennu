"""Gemeinsame Basisklasse und Fixtures für alle API-Tests."""
import datetime
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, Client
from ninja_jwt.tokens import RefreshToken

from vereinsverwaltung.models import Region, Verein, Vereinsmitglied
from wettkampf.models import Disziplin, Liga, Veranstaltung, Wettkampftag, Mannschaft

User = get_user_model()


class BaseAPITestCase(TestCase):
    """Basisklasse mit Hilfsmethoden für API-Tests."""

    def setUp(self):
        self.client = Client()

    # ── User-Helpers ──────────────────────────────────────────────────────────

    def make_user(self, username='user', password='Testpass123!', email='', **kwargs):
        return User.objects.create_user(
            username=username, password=password,
            email=email or f'{username}@test.de', **kwargs,
        )

    def make_staff(self, username='staff'):
        return self.make_user(username=username, is_staff=True)

    def auth(self, user):
        """Gibt HTTP-Header-Dict für JWT-Authentifizierung zurück."""
        token = RefreshToken.for_user(user)
        return {'HTTP_AUTHORIZATION': f'Bearer {token.access_token}'}

    def grant(self, user, *codenames):
        """Vergibt Berechtigungen an einen User."""
        for codename in codenames:
            perm = Permission.objects.get(codename=codename)
            user.user_permissions.add(perm)
        # Permissions-Cache leeren
        user._perm_cache = set()
        user._user_perm_cache = set()
        user = User.objects.get(pk=user.pk)
        return user

    def post_json(self, url, data, user=None):
        headers = self.auth(user) if user else {}
        return self.client.post(
            url, data=json.dumps(data),
            content_type='application/json', **headers,
        )

    def patch_json(self, url, data, user=None):
        headers = self.auth(user) if user else {}
        return self.client.patch(
            url, data=json.dumps(data),
            content_type='application/json', **headers,
        )

    def get(self, url, user=None, **params):
        headers = self.auth(user) if user else {}
        return self.client.get(url, data=params, **headers)

    def delete(self, url, user=None, data=None):
        headers = self.auth(user) if user else {}
        if data is not None:
            return self.client.delete(
                url, data=json.dumps(data), content_type='application/json', **headers,
            )
        return self.client.delete(url, **headers)

    # ── Fixture-Helpers ───────────────────────────────────────────────────────

    def make_region(self, name='Testregion'):
        return Region.objects.create(
            region_name=name,
            region_kuerzel='TR',
            region_typ='Landesverband',
        )

    def make_verein(self, name='TV Test', region=None, identifier=None):
        if region is None:
            region = self.make_region()
        if identifier is None:
            identifier = name.replace(' ', '').lower()[:10]
        return Verein.objects.create(name=name, identifier=identifier, region=region)

    def make_mitglied(self, verein=None, vorname='Max', nachname='Mustermann', nr=None):
        if verein is None:
            verein = self.make_verein()
        nr = nr or f'MN{Vereinsmitglied.objects.count() + 1:04d}'
        return Vereinsmitglied.objects.create(
            vorname=vorname,
            nachname=nachname,
            geburtsdatum=datetime.date(1990, 1, 1),
            nationalitaet='DE',
            mitgliedsnummer=nr,
            verein=verein,
            beitrittsdatum=datetime.date(2020, 1, 1),
        )

    def make_disziplin(self, name='Recurve'):
        d, _ = Disziplin.objects.get_or_create(name=name)
        return d

    def make_liga(self, name='Testliga', region=None, disziplin=None, modus=None):
        region = region or self.make_region()
        disziplin = disziplin or self.make_disziplin()
        kwargs = {'name': name, 'region': region, 'disziplin': disziplin}
        if modus is not None:
            kwargs['modus'] = modus
        return Liga.objects.create(**kwargs)

    def make_veranstaltung(self, name='Testveranstaltung', liga=None, ligaleiter=None, groesse=4, sportjahr=2025,
                           phase=None):
        """`ligaleiter` bleibt als Parameter erhalten (Abwärtskompatibilität für alle
        aufrufenden Testdateien), wird aber seit Issue #8 nicht mehr durchgereicht —
        Veranstaltung.ligaleiter existiert nicht mehr, Zuständigkeit läuft nur noch über
        Liga.verantwortlicher/co_verantwortliche."""
        liga = liga or self.make_liga()
        kwargs = {
            'name': name,
            'sportjahr': sportjahr,
            'liga': liga,
            'meldedeadline': datetime.date(2025, 6, 1),
            'groesse': groesse,
        }
        if phase is not None:
            kwargs['phase'] = phase
        return Veranstaltung.objects.create(**kwargs)

    def make_wettkampftag(self, veranstaltung=None, tag=1):
        veranstaltung = veranstaltung or self.make_veranstaltung()
        return Wettkampftag.objects.create(
            veranstaltung=veranstaltung,
            tag=tag,
            datum=datetime.date(2025, 9, 1),
        )

    def make_mannschaft(
        self, verein=None, veranstaltung=None, sportjahr=2025, nummer=1, startposition=None, disziplin=None
    ):
        verein = verein or self.make_verein()
        kwargs = {
            'verein': verein,
            'sportjahr': sportjahr,
            'nummer': nummer,
        }
        if veranstaltung is not None:
            kwargs['veranstaltung'] = veranstaltung
        if startposition is not None:
            kwargs['startposition'] = startposition
        if disziplin is not None:
            kwargs['disziplin'] = disziplin
        return Mannschaft.objects.create(**kwargs)
