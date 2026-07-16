import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('wettkampf', '0007_liga_logo'),
    ]

    operations = [
        migrations.AlterField(
            model_name='liga',
            name='beschreibung',
            field=models.TextField(blank=True, default=''),
        ),
        migrations.CreateModel(
            name='LigaDatei',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=200)),
                ('datei', models.FileField(upload_to='liga_dateien/')),
                ('uploaded_at', models.DateTimeField(auto_now_add=True)),
                ('liga', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='dateien',
                                           to='wettkampf.liga')),
            ],
            options={
                'ordering': ['name'],
            },
        ),
    ]
