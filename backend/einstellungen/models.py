from django.db import models


class AppSetting(models.Model):
    """Key-Value-Store für globale App-Einstellungen."""
    key = models.CharField(max_length=100, unique=True, verbose_name='Schlüssel')
    value = models.CharField(max_length=500, blank=True, verbose_name='Wert')
    is_secret = models.BooleanField(
        default=False,
        verbose_name='Geheimnis',
        help_text='Wert wird in API-Antworten nie zurückgegeben.',
    )

    class Meta:
        verbose_name = 'App-Einstellung'
        verbose_name_plural = 'App-Einstellungen'
        ordering = ['key']

    def __str__(self):
        return f'{self.key} = {"***" if self.is_secret else self.value}'

    @classmethod
    def get(cls, key: str, default: str = '') -> str:
        try:
            return cls.objects.get(key=key).value
        except cls.DoesNotExist:
            return default

    @classmethod
    def set(cls, key: str, value: str, is_secret: bool = False) -> None:
        cls.objects.update_or_create(key=key, defaults={'value': value, 'is_secret': is_secret})
