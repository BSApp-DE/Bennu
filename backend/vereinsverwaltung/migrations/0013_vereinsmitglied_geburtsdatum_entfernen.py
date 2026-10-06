# Issue #91 (Datensparsamkeit): Schritt 3/3 — `geburtsjahr` verpflichtend machen, `geburtsdatum` entfernen.
# Rückwärts wird `geburtsdatum` als nullable Feld wiederhergestellt (Daten füllt 0012 rückwärts).

import django.core.validators
from django.db import migrations, models

import vereinsverwaltung.models


class Migration(migrations.Migration):
    dependencies = [
        ('vereinsverwaltung', '0012_vereinsmitglied_geburtsjahr_daten'),
    ]

    operations = [
        migrations.AlterField(
            model_name='vereinsmitglied',
            name='geburtsjahr',
            field=models.PositiveSmallIntegerField(
                validators=[
                    django.core.validators.MinValueValidator(1900),
                    django.core.validators.MaxValueValidator(vereinsverwaltung.models.aktuelles_jahr),
                ],
            ),
        ),
        migrations.RemoveField(
            model_name='vereinsmitglied',
            name='geburtsdatum',
        ),
    ]
