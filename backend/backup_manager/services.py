"""
Kernlogik des Backup-Systems: Erstellen, Wiederherstellen, Rotieren.
Backend-agnostisch (local/S3) durch storage.get_storage_backend().
"""
import json
import shutil
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path

from django.utils import timezone

from .conf import get_setting
from .migration_state import recorded_migration_state, restore_database_with_migration_state
from .models import BackupRecord
from .registry import registry
from .storage import get_storage_backend


def _make_filename() -> str:
    # Mikrosekunden-Auflösung, damit mehrere Backups innerhalb derselben
    # Sekunde (z.B. in schneller Folge per CLI/Test) keinen Dateinamens-
    # konflikt verursachen (BackupRecord.filename ist unique=True).
    return f"backup_{timezone.now().strftime('%Y%m%d_%H%M%S_%f')}.zip"


def create_backup(note: str = "") -> BackupRecord:
    """
    Ruft dump() aller registrierten Quellen auf, packt alles in ein einziges
    .zip, lädt es zum konfigurierten Storage hoch und legt einen
    BackupRecord-Eintrag an. Führt danach automatisch rotate_backups() aus.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        content_dir = tmp_path / "content"
        content_dir.mkdir()

        included = []
        for source in registry.all():
            source_dir = content_dir / source.name
            source_dir.mkdir()
            try:
                source.dump(source_dir)
                included.append(source.name)
            except Exception as exc:
                if source.required:
                    raise
                # Optionale Quelle: Fehler protokollieren, Backup läuft weiter
                (source_dir / "ERROR.txt").write_text(str(exc))

        manifest = {
            "created_at": timezone.now().isoformat(),
            "sources": included,
            "migrations": recorded_migration_state(),
        }
        (content_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))

        filename = _make_filename()
        archive_path = tmp_path / filename
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file in content_dir.rglob("*"):
                if file.is_file():
                    zf.write(file, file.relative_to(content_dir))

        backend = get_storage_backend()
        backend.upload(archive_path, filename)

        record = BackupRecord.objects.create(
            filename=filename,
            size_bytes=archive_path.stat().st_size,
            location=get_setting("STORAGE_BACKEND", "local"),
            sources=included,
            note=note,
        )

    rotate_backups()
    return record


def restore_backup(filename: str = None, uploaded_file=None, local_path=None):
    """
    Stellt ein Backup wieder her. Entweder per `filename` (wird aus dem
    konfigurierten Storage geladen), per `uploaded_file` (z.B. direkt aus
    einem Django-Upload-Formular, unabhängig vom Storage) oder per
    `local_path` (bereits auf dem gemeinsamen Backup-Volume abgelegte Datei,
    z.B. für den asynchronen Huey-Restore-Task, siehe tasks.py).
    """
    if not filename and not uploaded_file and not local_path:
        raise ValueError("Entweder 'filename', 'uploaded_file' oder 'local_path' angeben.")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        archive_path = tmp_path / "restore.zip"

        if uploaded_file is not None:
            with open(archive_path, "wb") as fh:
                for chunk in uploaded_file.chunks():
                    fh.write(chunk)
        elif local_path is not None:
            shutil.copyfile(local_path, archive_path)
        else:
            backend = get_storage_backend()
            backend.download(filename, archive_path)

        extract_dir = tmp_path / "content"
        with zipfile.ZipFile(archive_path, "r") as zf:
            max_bytes = get_setting("MAX_RESTORE_UNCOMPRESSED_MB", 10240) * 1024 * 1024
            total_uncompressed = sum(zi.file_size for zi in zf.infolist())
            if total_uncompressed > max_bytes:
                raise ValueError(
                    f"Archiv zu groß nach Entpacken ({total_uncompressed} Bytes, "
                    f"Limit {max_bytes} Bytes) — abgelehnt (Zip-Bomben-Schutz)."
                )
            zf.extractall(extract_dir)

        manifest_path = extract_dir / "manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text())
            included = manifest.get("sources", [])
            recorded_migrations = manifest.get("migrations")
        else:
            included = [source.name for source in registry.all()]
            recorded_migrations = None

        for source in registry.all():
            if source.name not in included:
                continue
            source_dir = extract_dir / source.name
            if not source_dir.exists():
                continue
            # Backup aus einer älteren App-Version (Migrationen liegen dazwischen):
            # DB rückwärts auf den Backup-Stand, laden, wieder vorwärts (Issue #151).
            # Nur für die dumpdata-Methode relevant - pg_dump/pg_restore bringt
            # Schema+Daten immer schon konsistent zusammen mit.
            if (
                source.name == "database"
                and recorded_migrations
                and get_setting("DB_DUMP_METHOD", "dumpdata") != "pg_dump"
            ):
                restore_database_with_migration_state(source_dir, recorded_migrations)
            else:
                source.restore(source_dir)


def rotate_backups():
    """
    Löscht alte Backups gemäß RETENTION_COUNT / RETENTION_DAYS.
    Beide Regeln werden angewendet, falls gesetzt (Backup gilt als "alt",
    sobald EINE der beiden Regeln zutrifft).
    """
    retention_count = get_setting("RETENTION_COUNT")
    retention_days = get_setting("RETENTION_DAYS")

    records = list(BackupRecord.objects.all())  # bereits nach -created_at sortiert
    backend = get_storage_backend()

    to_delete = set()
    if retention_count:
        for record in records[retention_count:]:
            to_delete.add(record.id)
    if retention_days:
        cutoff = timezone.now() - timedelta(days=retention_days)
        for record in records:
            if record.created_at < cutoff:
                to_delete.add(record.id)

    for record in BackupRecord.objects.filter(id__in=to_delete):
        backend.delete(record.filename)
        record.delete()
