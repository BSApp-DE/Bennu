# Issue #92: Statusfelder für die zweistufige DSGVO-Löschung von Vereinsmitgliedern.
# Altfälle (Mitglieder, die bereits per Löschen anonymisiert wurden) erkennt man an der
# Mitgliedsnummer `DSGVO-<pk>`; sie bekommen `dsgvo_geloescht_am` (Zeitpunkt dieser Migration,
# das tatsächliche Löschdatum wurde bisher nicht protokolliert).

from django.db import migrations, models
from django.utils import timezone


def altfaelle_markieren(apps, schema_editor):
    Vereinsmitglied = apps.get_model('vereinsverwaltung', 'Vereinsmitglied')
    Vereinsmitglied.objects.filter(mitgliedsnummer__startswith='DSGVO-').update(
        dsgvo_geloescht_am=timezone.now()
    )


class Migration(migrations.Migration):
    dependencies = [
        ('vereinsverwaltung', '0013_vereinsmitglied_geburtsdatum_entfernen'),
    ]

    operations = [
        migrations.AddField(
            model_name='vereinsmitglied',
            name='dsgvo_geloescht_am',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='vereinsmitglied',
            name='vollstaendig_anonymisiert_am',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(altfaelle_markieren, migrations.RunPython.noop),
    ]
