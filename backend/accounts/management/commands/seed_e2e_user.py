"""
Management-Command: python manage.py seed_e2e_user

Legt einen dedizierten Superuser für Playwright-E2E-Tests an (Issue #21).
Bewusst OHNE E-Mail-Adresse, damit der Login-Flow keinen Mail-OTP-MFA-Schritt
auslöst (accounts/api.py:login — `if user.email: ...`) und E2E-Specs den reinen
Username/Passwort-Login testen können. Der MFA-Flow selbst ist ein eigenes,
zurückgestelltes Folge-Issue.

Getrennt von `seed_testdata --admin-username`, damit ein bereits vorhandener
echter 'admin'-Account (mit eigenem Passwort) in lokalen Dev-Datenbanken nicht
angefasst wird.

Idempotent: bestehender User wird nicht überschrieben.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

User = get_user_model()

E2E_USERNAME = 'e2e_user'
E2E_PASSWORD = 'e2e-test-password'


class Command(BaseCommand):
    help = 'Legt einen E-Mail-losen Superuser für Playwright-E2E-Tests an (idempotent).'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                'seed_e2e_user darf nur im DEBUG-Modus ausgeführt werden (DEBUG=True).'
            )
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
