import html

import nh3
from django.db import migrations, models

_AUSZUG_LAENGE = 200


def _auszug(text_html: str) -> str:
    """Gleiche Berechnung wie `homepage.api._auszug` (bewusst kopiert, damit die Migration
    unabhängig vom App-Code bleibt)."""
    plain = html.unescape(nh3.clean(text_html, tags=set()))
    plain = ' '.join(plain.split())
    if len(plain) <= _AUSZUG_LAENGE:
        return plain
    return plain[:_AUSZUG_LAENGE].rstrip() + '…'


def auszuege_befuellen(apps, schema_editor):
    """Idempotent: füllt nur Berichte ohne gespeicherten Auszug (Security-Review M1, Issue #158)."""
    LigaBericht = apps.get_model('homepage', 'LigaBericht')
    for b in LigaBericht.objects.filter(auszug=''):
        auszug = _auszug(b.text)
        if auszug:
            LigaBericht.objects.filter(pk=b.pk).update(auszug=auszug)


class Migration(migrations.Migration):

    dependencies = [
        ('homepage', '0006_ligabericht_autor'),
    ]

    operations = [
        migrations.AddField(
            model_name='ligabericht',
            name='auszug',
            field=models.CharField(blank=True, default='', max_length=250),
        ),
        migrations.RunPython(auszuege_befuellen, reverse_code=migrations.RunPython.noop),
    ]
