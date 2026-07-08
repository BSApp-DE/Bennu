from django.db import models


class HomepageConfig(models.Model):
    widgets = models.JSONField(default=list)

    class Meta:
        verbose_name = 'Homepage-Konfiguration'

    @classmethod
    def get_singleton(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={'widgets': []})
        return obj


class HomepageWidgetBild(models.Model):
    """Titelbild eines Textblock-Widgets. Separates Model, da Widgets nur als JSON-Blob
    in HomepageConfig.widgets liegen (keine eigenen DB-Zeilen pro Widget)."""
    widget_id = models.CharField(max_length=64, unique=True)
    bild = models.ImageField(upload_to='homepage_widgets/')

    class Meta:
        verbose_name = 'Homepage-Widget-Titelbild'
