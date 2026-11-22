"""Lädt aus einem Produktiv-Backup (backup_manager-ZIP) NUR Wettkampf-/Stammdaten.

Datenschutz: Die ZIP selbst darf nie ins Repo (siehe .gitignore). Dieser Command
- überspringt Benutzer, Auth, Tokens, Nachrichten, KI-Nutzung, Einstellungen,
- entfernt alle Verweise auf Benutzer (FK -> NULL, M2M -> leer),
- übernimmt Schützen-/Vereinsdaten unverändert (nur lokal verwenden, nie committen!),
- kopiert die Medien nach MEDIA_ROOT.

--replace ersetzt vorhandene Wettkampf-/Stammdaten (Benutzer bleiben erhalten).
"""

import json
import shutil
import zipfile
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core import serializers
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import ProtectedError
from django.db.utils import IntegrityError

ALLOWED_MODELS = {
    'homepage.homepageconfig',
    'homepage.homepagewidgetbild',
    'homepage.ligabericht',
    'homepage.newsbeitrag',
    'vereinsverwaltung.region',
    'vereinsverwaltung.verein',
    'vereinsverwaltung.vereinsmitglied',
    'wettkampf.disziplin',
    'wettkampf.druckvorlage',
    'wettkampf.liga',
    'wettkampf.ligadatei',
    'wettkampf.mannschaft',
    'wettkampf.mannschaftsmitglied',
    'wettkampf.mannschaftvorteil',
    'wettkampf.match',
    'wettkampf.passe',
    'wettkampf.veranstaltung',
    'wettkampf.veranstaltungdruckvorlage',
    'wettkampf.wettkampftag',
}


def _user_relation_fields(model):
    user_model = apps.get_model(settings.AUTH_USER_MODEL)
    fk, m2m = [], []
    for f in model._meta.get_fields():
        if getattr(f, 'related_model', None) is user_model and not f.auto_created:
            (m2m if f.many_to_many else fk).append(f.name)
    return fk, m2m


class Command(BaseCommand):
    help = 'Lädt Wettkampfdaten (ohne Benutzer/Personendaten) aus einem Produktiv-Backup.'

    def add_arguments(self, parser):
        parser.add_argument('zip_path')
        parser.add_argument('--no-migrate', action='store_true')
        parser.add_argument('--replace', action='store_true',
                            help='Vorhandene Wettkampf-/Stammdaten vorher löschen (Benutzer bleiben).')

    def handle(self, *args, **opts):
        zip_path = Path(opts['zip_path'])
        if not zip_path.is_file():
            raise CommandError(f'{zip_path} nicht gefunden')
        if not opts['no_migrate']:
            call_command('migrate', verbosity=0)

        Verein = apps.get_model('vereinsverwaltung', 'Verein')
        if Verein.objects.exists():
            if not opts['replace']:
                raise CommandError('Ziel-DB enthält bereits Vereine. --replace verwenden (Backup der DB empfohlen).')
            self._wipe()

        with zipfile.ZipFile(zip_path) as z:
            data = json.loads(z.read('database/db.json'))
            objs = self._filter(data)
            self._load(objs)
            self._copy_media(z)
        self.stdout.write(self.style.SUCCESS(f'{len(objs)} Datensätze geladen .'))

    def _wipe(self):
        models = [apps.get_model(label) for label in ALLOWED_MODELS]
        for _ in range(len(models) + 2):
            pending = []
            for m in models:
                try:
                    with transaction.atomic():
                        m.objects.all().delete()
                except (ProtectedError, IntegrityError):
                    pending.append(m)
            models = pending
            if not models:
                return
        raise CommandError(f'Konnte nicht leeren: {models}')

    def _filter(self, data):
        out = []
        cache = {}
        for o in data:
            label = o['model']
            if label not in ALLOWED_MODELS:
                continue
            if label not in cache:
                cache[label] = _user_relation_fields(apps.get_model(label))
            fk, m2m = cache[label]
            fields = o['fields']
            for n in fk:
                fields[n] = None
            for n in m2m:
                fields[n] = []
            out.append(o)
        return out

    def _load(self, objs):
        with transaction.atomic(), connection.constraint_checks_disabled():
            for d in serializers.deserialize('python', objs, ignorenonexistent=True):
                d.save()
        connection.check_constraints()

    def _copy_media(self, z):
        root = Path(settings.MEDIA_ROOT)
        n = 0
        for name in z.namelist():
            if not name.startswith('media/media/') or name.endswith('/'):
                continue
            rel = name[len('media/media/'):]
            target = (root / rel).resolve()
            if root.resolve() not in target.parents:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as src, open(target, 'wb') as dst:
                shutil.copyfileobj(src, dst)
            n += 1
        self.stdout.write(f'{n} Logo-/Bilddateien kopiert.')
