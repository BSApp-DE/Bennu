from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


def copy_app_link(apps, schema_editor):
    """app_link vom (bisher einzigen) Token auf den Wettkampftag übernehmen. Idempotent."""
    Token = apps.get_model('wettkampf', 'WettkampftagToken')
    Wettkampftag = apps.get_model('wettkampf', 'Wettkampftag')
    for token in Token.objects.exclude(app_link__isnull=True).exclude(app_link=''):
        Wettkampftag.objects.filter(pk=token.wettkampftag_id, app_link__isnull=True).update(
            app_link=token.app_link
        )


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('wettkampf', '0031_aushang_dokument_typ'),
    ]

    operations = [
        migrations.AddField(
            model_name='wettkampftag',
            name='app_link',
            field=models.URLField(blank=True, max_length=500, null=True),
        ),
        migrations.CreateModel(
            name='WettkampftagPin',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=8, unique=True)),
                ('valid_until', models.DateTimeField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
                ('wettkampftag', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='pin', to='wettkampf.wettkampftag')),
            ],
        ),
        migrations.AddField(
            model_name='wettkampftagtoken',
            name='geraetename',
            field=models.CharField(blank=True, default='', max_length=80),
        ),
        migrations.AddField(
            model_name='wettkampftagtoken',
            name='connected_since',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AddField(
            model_name='wettkampftagtoken',
            name='last_active',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='wettkampftagtoken',
            name='wettkampftag',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='access_tokens', to='wettkampf.wettkampftag'),
        ),
        migrations.RunPython(copy_app_link, reverse_code=migrations.RunPython.noop),
        migrations.RemoveField(model_name='wettkampftagtoken', name='app_link'),
        migrations.RemoveField(model_name='wettkampftagtoken', name='code'),
    ]
