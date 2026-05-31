from django.conf import settings
from django.db import models


class UserTOTP(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='totp',
    )
    secret = models.CharField(max_length=64)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'TOTP {self.user.username} ({"aktiv" if self.is_active else "ausstehend"})'
