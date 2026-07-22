"""
Migrationsstand-Aufzeichnung und -Wiederherstellung für Backups aus
älteren App-Versionen (Issue #151).

Ablauf beim Restore: flush() -> migrate_to_recorded_state() (rückwärts auf
den Backup-Stand) -> loaddata() -> migrate_to_latest() (wieder vorwärts).
"""
from collections import defaultdict
from pathlib import Path

from django.core.management import call_command
from django.db import connection, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder

from .builtin_sources import flush_database, load_database_json


def recorded_migration_state() -> list[list[str]]:
    """Liste von [app_label, migration_name] für alle aktuell angewendeten
    Migrationen - wird beim Backup ins manifest.json geschrieben."""
    applied = MigrationRecorder(connection).applied_migrations()
    return sorted([app, name] for (app, name) in applied.keys())


class MigrationStateError(Exception):
    """Der im Backup aufgezeichnete Migrationsstand kann im aktuellen
    Migrationsgraphen nicht eindeutig aufgelöst werden (z.B. gesquashte
    oder gelöschte Migration, oder mehrdeutige Blattmigration)."""


def _leaf_target_for_app(app: str, names: set[str], graph) -> str:
    existing = {n for n in names if (app, n) in graph.node_map}
    missing = names - existing
    if missing:
        raise MigrationStateError(
            f"App '{app}': im Backup aufgezeichnete Migration(en) {sorted(missing)} "
            f"existieren im aktuellen Migrationsgraphen nicht mehr (gesquasht/gelöscht?)."
        )

    leaves = []
    for name in existing:
        key = (app, name)
        is_ancestor_of_another = any(
            other != name and key in graph.forwards_plan((app, other))[:-1]
            for other in existing
        )
        if not is_ancestor_of_another:
            leaves.append(name)

    if len(leaves) != 1:
        raise MigrationStateError(
            f"App '{app}': aufgezeichneter Migrationsstand hat {len(leaves)} Blätter "
            f"({sorted(leaves)}) statt genau einem - mehrdeutiger Zielpunkt fürs "
            f"Zurückmigrieren, Restore abgebrochen."
        )
    return leaves[0]


def leaf_targets_for(recorded_pairs: list[list[str]]) -> dict[str, str]:
    """Bestimmt pro App den blattseitigen Migrationsnamen einer aufgezeichneten
    Menge angewendeter Migrationen, bezogen auf den AKTUELLEN Migrationsgraphen
    (falls seither neue Migrationen für dieselbe App dazukamen)."""
    loader = MigrationLoader(connection, load=True)
    by_app: dict[str, set] = defaultdict(set)
    for app, name in recorded_pairs:
        by_app[app].add(name)

    return {
        app: _leaf_target_for_app(app, names, loader.graph)
        for app, names in by_app.items()
    }


def migrate_to_recorded_state(recorded_pairs: list[list[str]]) -> None:
    """Migriert die DB (pro betroffener App) rückwärts/vorwärts auf genau den
    im Backup aufgezeichneten Stand."""
    targets = leaf_targets_for(recorded_pairs)
    for app, migration_name in sorted(targets.items()):
        call_command("migrate", app, migration_name, verbosity=0)


def migrate_to_latest() -> None:
    """Migriert die DB wieder auf den aktuellen/neuesten Stand aller Apps."""
    call_command("migrate", verbosity=0)


def restore_database_with_migration_state(source_dir: Path, recorded_migrations: list) -> None:
    """Restore für ein Backup aus einer älteren App-Version: DB rückwärts auf
    den aufgezeichneten Schema-Stand bringen, Altdaten laden, dann wieder auf
    den aktuellen Stand vorwärts migrieren (Issue #151).

    Kann NICHT komplett in einer Transaktion laufen: SQLite verweigert
    Schema-Änderungen (schema_editor) innerhalb eines bereits offenen
    transaction.atomic()-Blocks, da FK-Checks dort nicht mehr abgeschaltet
    werden können ("SQLite schema editor cannot be used while foreign key
    constraint checks are enabled"). Die beiden migrate()-Aufrufe laufen
    daher außerhalb jeder atomic()-Klammer und verlassen sich auf Djangos
    migrationsinterne Atomarität je Migration - dieselbe Garantie, die auch
    ein manueller `manage.py migrate` hat. Nur loaddata() (reines DML) läuft
    noch in einer eigenen Transaktion. Ein Fehlschlag beim Migrieren selbst
    (z.B. IrreversibleError) kann die Zielinstanz daher in einem
    Zwischenstand zurücklassen - das ist eine Django/SQLite-Grenze, kein
    Defizit dieser Implementierung.
    """
    # flush() zuerst (statt erst rückwärts zu migrieren): die Ziel-DB ist beim
    # Zurückmigrieren dadurch bereits leer, wodurch etwaige RunPython-Reverse-
    # Funktionen nicht auf fremde, unzusammenhängende Bestandsdaten der
    # Zielinstanz angewendet werden.
    flush_database()
    migrate_to_recorded_state(recorded_migrations)
    with transaction.atomic():
        load_database_json(source_dir)
    migrate_to_latest()
