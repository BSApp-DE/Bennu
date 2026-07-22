"""
Eingebaute Backup-Quellen: Datenbank und Media-Verzeichnis.
Werden automatisch in BackupManagerConfig.ready() registriert.
"""
import os
import shutil
import subprocess
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import transaction

from .conf import get_setting
from .registry import registry


def dump_database(target_dir: Path):
    method = get_setting("DB_DUMP_METHOD", "dumpdata")
    if method == "pg_dump":
        _pg_dump(target_dir / "db.dump")
    else:
        out_file = target_dir / "db.json"
        with open(out_file, "w", encoding="utf-8") as fh:
            call_command(
                "dumpdata",
                exclude=get_setting("DUMPDATA_EXCLUDE"),
                natural_foreign=True,
                natural_primary=True,
                stdout=fh,
            )


def restore_database(source_dir: Path):
    method = get_setting("DB_DUMP_METHOD", "dumpdata")
    if method == "pg_dump":
        _pg_restore(source_dir / "db.dump")
    else:
        # Kein Modell hier definiert natural_key()/get_by_natural_key(), daher
        # sind natural_foreign/natural_primary beim Dump wirkungslos - jedes
        # Objekt trägt weiterhin seinen rohen Primary Key aus der Quell-
        # Instanz. Ohne flush() würde loaddata() nur mergen (nicht ersetzen)
        # und kollidiert auf einer bereits befüllten Zielinstanz zwangsläufig
        # mit vorhandenen PKs (Issue #145). exclude=backup_manager, falls das
        # Backup noch aus einer Zeit vor dem DUMPDATA_EXCLUDE-Eintrag stammt.
        #
        # Transaktion: schlägt loaddata mittendrin fehl (z.B. Schema-Drift -
        # ein Feld existiert im Backup nicht mehr, oder ein seit dem Backup
        # neu hinzugekommenes Pflichtfeld hat keinen Wert), bleibt die
        # Zielinstanz sonst leer stehen (flush() lief ja schon durch). Mit
        # atomic() rollt ein Fehlschlag komplett zurück - Zielinstanz behält
        # ihren Vor-Restore-Zustand.
        #
        # ignorenonexistent: Felder, die seit dem Backup aus dem Model entfernt
        # wurden, werden übersprungen statt hart abzubrechen. Deckt NICHT den
        # umgekehrten Fall ab (seither neu hinzugekommenes Pflichtfeld ohne
        # Default) - echte automatische Altdaten-Migration über Modell-
        # Versionen hinweg ist damit nicht möglich, dafür bräuchte es
        # migrationsspezifische Datentransformationen (eigenes Ticket).
        with transaction.atomic():
            call_command("flush", interactive=False, verbosity=0)
            call_command(
                "loaddata",
                str(source_dir / "db.json"),
                exclude=["backup_manager"],
                ignorenonexistent=True,
            )


def _pg_dump(target_file: Path):
    db = settings.DATABASES["default"]
    env = os.environ.copy()
    if db.get("PASSWORD"):
        env["PGPASSWORD"] = db["PASSWORD"]
    cmd = [
        "pg_dump",
        "-h", db.get("HOST") or "localhost",
        "-p", str(db.get("PORT") or 5432),
        "-U", db.get("USER") or "postgres",
        "-F", "c",  # Custom-Format: komprimiert, für pg_restore geeignet
        "-f", str(target_file),
        db["NAME"],
    ]
    subprocess.run(cmd, check=True, env=env)


def _pg_restore(source_file: Path):
    db = settings.DATABASES["default"]
    env = os.environ.copy()
    if db.get("PASSWORD"):
        env["PGPASSWORD"] = db["PASSWORD"]
    cmd = [
        "pg_restore",
        "-h", db.get("HOST") or "localhost",
        "-p", str(db.get("PORT") or 5432),
        "-U", db.get("USER") or "postgres",
        "-d", db["NAME"],
        "--clean", "--if-exists",
        str(source_file),
    ]
    subprocess.run(cmd, check=True, env=env)


def dump_media(target_dir: Path):
    media_root = Path(settings.MEDIA_ROOT)
    if not media_root.exists():
        return
    shutil.copytree(media_root, target_dir / "media", dirs_exist_ok=True)


def restore_media(source_dir: Path):
    media_src = source_dir / "media"
    if not media_src.exists():
        return
    media_root = Path(settings.MEDIA_ROOT)
    if media_root.exists():
        shutil.rmtree(media_root)
    media_root.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(media_src, media_root)


registry.register("database", dump_database, restore_database, required=True)

if get_setting("INCLUDE_MEDIA", True):
    registry.register("media", dump_media, restore_media, required=False)
