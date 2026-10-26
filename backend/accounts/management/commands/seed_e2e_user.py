"""
Management-Command: python manage.py seed_e2e_user

Legt dedizierte Superuser für Playwright-E2E-Tests an (Issue #21, Issue #1).

`e2e_user` bewusst OHNE E-Mail-Adresse, damit der Login-Flow keinen Mail-OTP-MFA-Schritt
auslöst (accounts/api.py:login — `if user.email: ...`) und die meisten E2E-Specs den reinen
Username/Passwort-Login testen können, ohne den MFA-Schritt mit abzudecken.

`e2e_user_totp`/`e2e_user_mail` decken den MFA-Login-Flow ab (Issue #1):
- `e2e_user_totp` hat ein aktives TOTP mit festem, deterministischem Secret — der aktuell
  gültige Code wird im Test über `GET /api/auth/mfa/debug-code` (DEBUG-gated, siehe
  accounts/api.py) live via `pyotp` berechnet, kein hartcodierter Code im Test nötig.
- `e2e_user_mail` hat eine E-Mail-Adresse und kein TOTP → Login löst den Mail-OTP-Pfad aus,
  Code kommt ebenfalls über den Debug-Endpoint (dort aus dem Cache gelesen).

`e2e_user_rollen` (Issue #113) gehört allein dem Rollenwechsel-Spec: Der Spec ändert die serverseitig
gespeicherte aktive Rolle des Users. Mit dem gemeinsamen `e2e_user` würden parallel laufende
Specs die geänderte Rolle sehen und flackern.

Getrennt von `seed_testdata --admin-username`, damit ein bereits vorhandener
echter 'admin'-Account (mit eigenem Passwort) in lokalen Dev-Datenbanken nicht
angefasst wird.

Idempotent: bestehende User/TOTP-Einträge werden nicht überschrieben.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from accounts.models import UserTOTP

User = get_user_model()

E2E_USERNAME = 'e2e_user'
E2E_PASSWORD = 'e2e-test-password'

E2E_TOTP_USERNAME = 'e2e_user_totp'
E2E_TOTP_PASSWORD = 'e2e-test-password'
# Fest codiertes Base32-Secret — reiner Test-User in DEBUG-only-Umgebungen, kein
# Sicherheitsrisiko. Deterministisch, damit sich der aktuelle Code jederzeit reproduzierbar
# berechnen lässt (Test nutzt dafür allerdings den Debug-Endpoint, nicht dieses Secret direkt).
E2E_TOTP_SECRET = 'JMXBZ66V5MKK4OMRJZKWDOZKDU6MELZD'

E2E_ROLLEN_USERNAME = 'e2e_user_rollen'
E2E_ROLLEN_PASSWORD = 'e2e-test-password'

E2E_MAIL_USERNAME = 'e2e_user_mail'
E2E_MAIL_PASSWORD = 'e2e-test-password'
E2E_MAIL_EMAIL = 'e2e-mail@example.test'


class Command(BaseCommand):
    help = 'Legt Superuser für Playwright-E2E-Tests an, inkl. MFA-Varianten (idempotent).'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                'seed_e2e_user darf nur im DEBUG-Modus ausgeführt werden (DEBUG=True).'
            )
        self._seed_plain_user()
        self._seed_totp_user()
        self._seed_mail_user()
        self._seed_rollen_user()

    def _seed_plain_user(self):
        _, created = User.objects.get_or_create(
            username=E2E_USERNAME,
            defaults={'email': '', 'is_staff': True, 'is_superuser': True},
        )
        if created:
            user = User.objects.get(username=E2E_USERNAME)
            user.set_password(E2E_PASSWORD)
            user.save(update_fields=['password'])
            self.stdout.write(self.style.SUCCESS(f'+ Superuser "{E2E_USERNAME}" angelegt.'))
        else:
            self.stdout.write(f'  Superuser "{E2E_USERNAME}" bereits vorhanden.')

    def _seed_totp_user(self):
        user, created = User.objects.get_or_create(
            username=E2E_TOTP_USERNAME,
            defaults={'email': '', 'is_staff': True, 'is_superuser': True},
        )
        if created:
            user.set_password(E2E_TOTP_PASSWORD)
            user.save(update_fields=['password'])
        UserTOTP.objects.get_or_create(
            user=user, defaults={'secret': E2E_TOTP_SECRET, 'is_active': True},
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f'+ Superuser "{E2E_TOTP_USERNAME}" (TOTP) angelegt.'))
        else:
            self.stdout.write(f'  Superuser "{E2E_TOTP_USERNAME}" bereits vorhanden.')

    def _seed_mail_user(self):
        _, created = User.objects.get_or_create(
            username=E2E_MAIL_USERNAME,
            defaults={'email': E2E_MAIL_EMAIL, 'is_staff': True, 'is_superuser': True},
        )
        if created:
            user = User.objects.get(username=E2E_MAIL_USERNAME)
            user.set_password(E2E_MAIL_PASSWORD)
            user.save(update_fields=['password'])
            self.stdout.write(self.style.SUCCESS(f'+ Superuser "{E2E_MAIL_USERNAME}" (Mail-OTP) angelegt.'))
        else:
            self.stdout.write(f'  Superuser "{E2E_MAIL_USERNAME}" bereits vorhanden.')

    def _seed_rollen_user(self):
        _, created = User.objects.get_or_create(
            username=E2E_ROLLEN_USERNAME,
            defaults={'email': '', 'is_staff': True, 'is_superuser': True},
        )
        if created:
            user = User.objects.get(username=E2E_ROLLEN_USERNAME)
            user.set_password(E2E_ROLLEN_PASSWORD)
            user.save(update_fields=['password'])
            self.stdout.write(self.style.SUCCESS(f'+ Superuser "{E2E_ROLLEN_USERNAME}" (Rollenwechsel) angelegt.'))
        else:
            self.stdout.write(f'  Superuser "{E2E_ROLLEN_USERNAME}" bereits vorhanden.')
