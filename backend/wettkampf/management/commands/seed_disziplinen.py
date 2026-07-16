from django.core.management.base import BaseCommand

from wettkampf.models import Disziplin

DISZIPLINEN = [
    'Recurve',
    'Recurve Sommer',
    'Compound',
    'Blankbogen',
    'Instinktivbogen',
    'Langbogen',
]


class Command(BaseCommand):
    help = 'Seed initial Disziplinen'

    def handle(self, *args, **kwargs):
        created = 0
        for name in DISZIPLINEN:
            _, was_created = Disziplin.objects.get_or_create(name=name)
            if was_created:
                created += 1
        self.stdout.write(
            self.style.SUCCESS(f'{created} Disziplinen angelegt, {len(DISZIPLINEN) - created} bereits vorhanden.'))
