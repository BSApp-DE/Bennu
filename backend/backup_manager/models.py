from django.db import models


class BackupRecord(models.Model):
    LOCATION_CHOICES = [("local", "Lokal"), ("s3", "S3")]
    STATUS_CHOICES = [("ok", "OK"), ("failed", "Fehlgeschlagen")]

    filename = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    size_bytes = models.BigIntegerField(default=0)
    location = models.CharField(max_length=10, choices=LOCATION_CHOICES, default="local")
    sources = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="ok")
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Backup"
        verbose_name_plural = "Backups"

    def __str__(self):
        return self.filename

    @property
    def size_mb(self):
        return round(self.size_bytes / (1024 * 1024), 2)
