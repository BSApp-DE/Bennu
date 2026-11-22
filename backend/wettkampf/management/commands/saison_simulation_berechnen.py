from django.core.management.base import BaseCommand, CommandError

from wettkampf.models import Veranstaltung
from wettkampf.saison_simulation import berechne_saison_simulation


class Command(BaseCommand):
    help = (
        'Berechnet die Saison-Prognose (Tabellenansicht) neu — für alle laufenden Veranstaltungen '
        'oder eine einzelne (--veranstaltung). Läuft synchron, ohne Huey-Worker.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--veranstaltung', type=int, help='ID einer einzelnen Veranstaltung')

    def handle(self, *args, **options):
        vid = options['veranstaltung']
        if vid is not None:
            if not Veranstaltung.objects.filter(id=vid).exists():
                raise CommandError(f'Veranstaltung {vid} existiert nicht.')
            ids = [vid]
        else:
            ids = list(
                Veranstaltung.objects.filter(phase=Veranstaltung.Phase.LAUFEND)
                .order_by('id').values_list('id', flat=True)
            )
        if not ids:
            self.stdout.write('Keine laufenden Veranstaltungen.')
            return
        for i in ids:
            row = berechne_saison_simulation(i)
            if row is None:
                status = 'keine Prognose (nicht laufend, kein Satzsystem oder zu wenig Daten)'
            else:
                status = row.ergebnis.get('reason') or f'ok ({row.anzahl_laeufe} Läufe)'
            self.stdout.write(f'Veranstaltung {i}: {status}')
