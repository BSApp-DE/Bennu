"""Tauscht nr-Werte von Gold- und Bronze-Finale in bestehenden KO-Spielplänen.

Bisher: niedrigere nr = Gold-Finale (Gewinner), höhere nr = Bronze-Finale (Verlierer).
Neu:    niedrigere nr = Bronze-Finale (Verlierer, zuerst gespielt), höhere nr = Gold-Finale.

Betrifft nur Wettkampftage im KO-System mit genau 2 Matches in jeder der beiden letzten Runden.
"""
from django.db import migrations


def swap_finale_rounds(apps, schema_editor):
    Wettkampftag = apps.get_model('wettkampf', 'Wettkampftag')
    Match = apps.get_model('wettkampf', 'Match')

    KOSYSTEM = 2
    TEMP_NR = 30000  # muss < 32767 (SmallIntegerField-Max) und weit weg von echten nr-Werten sein

    wtage = (
        Wettkampftag.objects
        .select_related('veranstaltung__liga')
        .filter(veranstaltung__liga__modus=KOSYSTEM)
    )

    for wtag in wtage:
        nrs = sorted(
            Match.objects.filter(wettkampftag=wtag)
            .values_list('nr', flat=True)
            .distinct()
        )
        if len(nrs) < 2:
            continue

        bronze_nr = nrs[-2]   # bisher: Gold-Finale (niedrigere nr)
        gold_nr = nrs[-1]     # bisher: Bronze-Finale (höhere nr)

        # Nur echte Finale-Runden tauschen: je genau 2 Matches (1 Begegnung × Heim+Gast)
        bronze_count = Match.objects.filter(wettkampftag=wtag, nr=bronze_nr).count()
        gold_count = Match.objects.filter(wettkampftag=wtag, nr=gold_nr).count()
        if bronze_count != 2 or gold_count != 2:
            continue

        # Dreistufiger Tausch wegen UniqueConstraint(wettkampftag, nr, scheibennummer)
        Match.objects.filter(wettkampftag=wtag, nr=bronze_nr).update(nr=TEMP_NR)
        Match.objects.filter(wettkampftag=wtag, nr=gold_nr).update(nr=bronze_nr)
        Match.objects.filter(wettkampftag=wtag, nr=TEMP_NR).update(nr=gold_nr)


def reverse_swap(apps, schema_editor):
    swap_finale_rounds(apps, schema_editor)  # Tausch ist selbstinvers


class Migration(migrations.Migration):

    dependencies = [
        ('wettkampf', '0016_altdatenmapping'),
    ]

    operations = [
        migrations.RunPython(swap_finale_rounds, reverse_code=reverse_swap),
    ]
