"""
Zentrale Settings-Verwaltung für backup_manager.

Alle Optionen werden aus dem BACKUP_MANAGER-Dict in settings.py gelesen
(dort wiederum vollständig aus ENV-Variablen befüllt, siehe settings.py).
Nicht gesetzte Keys fallen auf DEFAULTS zurück.
"""
from django.conf import settings

DEFAULTS = {
    # "local" oder "s3"
    "STORAGE_BACKEND": "local",
    # Nur relevant für STORAGE_BACKEND="local". Relativer Pfad wird unter
    # MEDIA_ROOT gehängt, absoluter Pfad wird direkt verwendet.
    "LOCAL_DIR": "backups",
    # "dumpdata" (DB-agnostisch, über Django ORM) oder "pg_dump" (nur Postgres,
    # aber schneller/kompakter bei großen DBs, inkl. binärem Custom-Format)
    "DB_DUMP_METHOD": "dumpdata",
    "INCLUDE_MEDIA": True,
    "DUMPDATA_EXCLUDE": [
        "contenttypes",
        "auth.permission",
        "admin.logentry",
        "sessions.session",
        # Instanz-lokal: beschreibt, welche Backups AUF DIESER Instanz im
        # konfigurierten Storage liegen. Darf nie mitrestauriert werden, sonst
        # zeigt die Zielinstanz nach einem Restore Backup-Einträge an, deren
        # ZIP-Dateien dort gar nicht existieren (nur auf der Quellinstanz).
        "backup_manager",
    ],
    # Rotation: beide Regeln gelten kombiniert - ein Backup gilt als "alt",
    # sobald EINE der beiden Regeln zutrifft.
    "RETENTION_COUNT": 10,  # z.B. die letzten 10 Backups behalten
    "RETENTION_DAYS": None,  # z.B. 30 -> alles älter als 30 Tage löschen
    # Schutz vor Zip-Bomben beim Restore (Issue #97): Obergrenze für die Summe
    # der laut Zip-Metadaten entpackten Größe (vor dem eigentlichen Entpacken
    # geprüft, ZipInfo.file_size erfordert keine Dekompression).
    "MAX_RESTORE_UNCOMPRESSED_MB": 10240,  # 10 GB
    # Obergrenze für die komprimierte Upload-Datei im Admin-Restore-Formular.
    "MAX_RESTORE_UPLOAD_MB": 2048,  # 2 GB
    # S3 / S3-kompatibel (MinIO, Wasabi, ...)
    "S3_BUCKET": None,
    "S3_PREFIX": "backups/",
    "S3_ACCESS_KEY": None,
    "S3_SECRET_KEY": None,
    "S3_ENDPOINT_URL": None,  # z.B. für MinIO/andere S3-kompatible Anbieter
    "S3_REGION": None,
}


def get_setting(key, default=None):
    conf = getattr(settings, "BACKUP_MANAGER", {})
    if key in conf:
        return conf[key]
    if key in DEFAULTS:
        return DEFAULTS[key]
    return default
