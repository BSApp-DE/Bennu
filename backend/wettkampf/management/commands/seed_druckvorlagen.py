"""Management-Command: python manage.py seed_druckvorlagen

Seedet System-Standard-Druckvorlagen (ist_standard=True, sichtbarkeit=oeffentlich).
Idempotent: kann beliebig oft ausgeführt werden.

Scaffold in WP1 (#74): DOKUMENTE ist noch leer. Jedes folgende WP (#75-#82)
ergänzt einen Eintrag `dokument_typ -> Callable[[], dict]`, der das pdfme-Template-JSON
für die jeweilige Standard-Vorlage konstruiert.
"""
from typing import Callable

from django.core.management.base import BaseCommand

from wettkampf.models import DruckVorlage

DOKUMENTE: dict[str, Callable[[], dict]] = {}


class Command(BaseCommand):
    help = 'Seed System-Standard-Druckvorlagen (idempotent).'

    def handle(self, *args, **kwargs):
        created = 0
        for dokument_typ, build_template in DOKUMENTE.items():
            _, was_created = DruckVorlage.objects.get_or_create(
                dokument_typ=dokument_typ,
                ist_standard=True,
                defaults={
                    'name': f'Standard-{dokument_typ}',
                    'sichtbarkeit': DruckVorlage.Sichtbarkeit.OEFFENTLICH,
                    'template_json': build_template(),
                },
            )
            if was_created:
                created += 1
        self.stdout.write(
            self.style.SUCCESS(f'{created} Standard-Druckvorlagen angelegt, {len(DOKUMENTE) - created} bereits vorhanden.')
        )
