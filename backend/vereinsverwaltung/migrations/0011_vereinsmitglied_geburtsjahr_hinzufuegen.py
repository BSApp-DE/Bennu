# Issue #91 (Datensparsamkeit): Schritt 1/3 — neues Feld `geburtsjahr` zunächst nullable anlegen und
# `geburtsdatum` nullable machen (damit 0013 rückwärts das Feld ohne Default wiederherstellen kann).
# Die Migration ist vorsorglich in drei Dateien (= drei Transaktionen) geteilt: PostgreSQL kann ein
# ALTER TABLE in derselben Transaktion, in der zuvor Zeilen geändert wurden, mit "pending trigger
# events" ablehnen. Die Kette ist gegen PostgreSQL 17 vorwärts/rückwärts mit Daten geprüft.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('vereinsverwaltung', '0010_vereinsmitglied_bio_foto'),
    ]

    operations = [
        migrations.AddField(
            model_name='vereinsmitglied',
            name='geburtsjahr',
            field=models.PositiveSmallIntegerField(null=True),
        ),
        migrations.AlterField(
            model_name='vereinsmitglied',
            name='geburtsdatum',
            field=models.DateField(null=True),
        ),
    ]
