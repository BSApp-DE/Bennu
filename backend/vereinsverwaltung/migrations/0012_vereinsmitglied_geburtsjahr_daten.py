# Issue #91 (Datensparsamkeit): Schritt 2/3 — Jahr aus dem bisherigen Geburtsdatum übernehmen.
# Ein einziges UPDATE auf Datenbankebene (ExtractYear); Monat/Tag gehen bewusst verloren.
# Rückwärts: 1. Januar des Jahres (das ursprüngliche Datum ist nicht rekonstruierbar).

import datetime

from django.db import migrations
from django.db.models.functions import ExtractYear


def datum_zu_jahr(apps, schema_editor):
    Vereinsmitglied = apps.get_model('vereinsverwaltung', 'Vereinsmitglied')
    Vereinsmitglied.objects.update(geburtsjahr=ExtractYear('geburtsdatum'))


def jahr_zu_datum(apps, schema_editor):
    Vereinsmitglied = apps.get_model('vereinsverwaltung', 'Vereinsmitglied')
    for m in Vereinsmitglied.objects.exclude(geburtsjahr__isnull=True).only('id', 'geburtsjahr'):
        Vereinsmitglied.objects.filter(pk=m.pk).update(geburtsdatum=datetime.date(m.geburtsjahr, 1, 1))


class Migration(migrations.Migration):
    dependencies = [
        ('vereinsverwaltung', '0011_vereinsmitglied_geburtsjahr_hinzufuegen'),
    ]

    operations = [
        migrations.RunPython(datum_zu_jahr, jahr_zu_datum),
    ]
