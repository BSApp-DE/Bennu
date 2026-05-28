from django.db import models


class HomepageConfig(models.Model):
    widgets = models.JSONField(default=list)

    class Meta:
        verbose_name = 'Homepage-Konfiguration'

    @classmethod
    def get_singleton(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={'widgets': []})
        return obj
