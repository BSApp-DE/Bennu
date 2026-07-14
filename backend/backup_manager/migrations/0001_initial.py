from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="BackupRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("filename", models.CharField(max_length=255, unique=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("size_bytes", models.BigIntegerField(default=0)),
                (
                    "location",
                    models.CharField(
                        choices=[("local", "Lokal"), ("s3", "S3")], default="local", max_length=10
                    ),
                ),
                ("sources", models.JSONField(blank=True, default=list)),
                (
                    "status",
                    models.CharField(
                        choices=[("ok", "OK"), ("failed", "Fehlgeschlagen")], default="ok", max_length=10
                    ),
                ),
                ("note", models.CharField(blank=True, max_length=255)),
            ],
            options={
                "verbose_name": "Backup",
                "verbose_name_plural": "Backups",
                "ordering": ["-created_at"],
            },
        ),
    ]
