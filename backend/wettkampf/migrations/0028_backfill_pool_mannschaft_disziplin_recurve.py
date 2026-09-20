from django.db import migrations


def backfill_recurve(apps, schema_editor):
    Disziplin = apps.get_model('wettkampf', 'Disziplin')
    Mannschaft = apps.get_model('wettkampf', 'Mannschaft')
    recurve, _ = Disziplin.objects.get_or_create(name='Recurve')
    Mannschaft.objects.filter(veranstaltung__isnull=True, disziplin__isnull=True).update(disziplin=recurve)


class Migration(migrations.Migration):

    dependencies = [
        ('wettkampf', '0027_mannschaft_disziplin'),
    ]

    operations = [
        migrations.RunPython(backfill_recurve, migrations.RunPython.noop),
    ]
