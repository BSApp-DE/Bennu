"""
Management-Command: python manage.py resize_existing_logos

Skaliert bereits gespeicherte Verein-, Region- und Liga-Logos nachträglich auf
max. 1000px längste Seite herunter und reduziert animierte GIFs auf ihr erstes
Frame — dieselbe Regel, die seit Issue #24 für neue Uploads gilt (_verify_raster_image
in wettkampf/api/_helpers.py). Einmaliger, manuell auszuführender Wartungs-Command
(kein Seed-Script), gedacht für die Docker-Konsole:

    docker exec -it <container> python manage.py resize_existing_logos

Idempotent: bereits konforme Bilder (schon <= 1000px, nicht animiert) werden nicht
neu geschrieben. Nutzt dieselbe Resize-Logik wie der Live-Upload-Pfad (kein
Duplikat der Algorithmus-Implementierung).
"""
import mimetypes

from django.core.management.base import BaseCommand

from vereinsverwaltung.models import Region, Verein
from wettkampf.api._helpers import _verify_raster_image
from wettkampf.models import Liga


class _StoredFileAdapter:
    """Lässt eine bereits gespeicherte ImageField-Datei wie einen Live-Upload
    (UploadedFile) aussehen, damit _verify_raster_image() unverändert wiederverwendet
    werden kann."""

    def __init__(self, field_file):
        self.file = field_file
        self.name = field_file.name.rsplit('/', 1)[-1]
        content_type, _ = mimetypes.guess_type(self.name)
        self.content_type = content_type or 'application/octet-stream'


def _process(model, label, stdout) -> None:
    inspected = resized = skipped = errors = 0
    qs = model.objects.exclude(logo='').exclude(logo__isnull=True)
    for obj in qs.iterator():
        inspected += 1
        logo_field = obj.logo
        try:
            logo_field.open('rb')
            adapter = _StoredFileAdapter(logo_field)
            result = _verify_raster_image(adapter)
        except Exception as exc:
            errors += 1
            stdout.write(f'  [FEHLER] {label} #{obj.pk} ({logo_field.name}): {exc}')
            continue
        finally:
            logo_field.close()

        if result is adapter:
            skipped += 1
            continue

        obj.logo.delete(save=False)
        obj.logo = result
        obj.save(update_fields=['logo'])
        resized += 1

    stdout.write(
        f'{label}: {inspected} geprüft, {resized} verkleinert, '
        f'{skipped} übersprungen, {errors} Fehler.'
    )


class Command(BaseCommand):
    help = (
        'Skaliert bestehende Verein-/Region-/Liga-Logos auf max. 1000px längste Seite '
        'herunter und reduziert animierte GIFs auf ihr erstes Frame (Issue #24, nachträglich '
        'für vor der Umstellung hochgeladene Bilder). Idempotent. In der Docker-Konsole via '
        '"python manage.py resize_existing_logos" auszuführen.'
    )

    def handle(self, *args, **options):
        self.stdout.write('Verkleinere bestehende Logos (Issue #24) ...')
        _process(Verein, 'Verein', self.stdout)
        _process(Region, 'Region', self.stdout)
        _process(Liga, 'Liga', self.stdout)
        self.stdout.write(self.style.SUCCESS('Fertig.'))
