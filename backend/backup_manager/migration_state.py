"""
Migrationsstand-Aufzeichnung und -Wiederherstellung für Backups aus
älteren App-Versionen (Issue #151).

Ablauf beim Restore: flush() -> Validierung des aufgezeichneten Migrationsstands
gegen den aktuellen Migrationsgraphen -> migrate_to_latest() -> loaddata().

Vormals wurde die DB zwischen Validierung und loaddata() zusätzlich rückwärts auf
den im Backup aufgezeichneten Schema-Stand gebracht, danach wieder vorwärts. Das
brach aber bei jedem seit dem Backup per AddField() hinzugekommenen Feld (Issue
#58): Djangos loaddata() schreibt beim Speichern IMMER alle Felder der aktuell
geladenen Model-Klasse — auch den Python-seitigen Default für ein in der Fixture
fehlendes Feld — unabhängig vom tatsächlichen Spaltenbestand der Ziel-DB. Bei
absichtlich zurückmigrierter Ziel-DB existiert die neue Spalte dort aber noch
nicht -> UndefinedColumn, kompletter Restore-Abbruch. Die Zielspalte muss vor dem
Laden also existieren, nicht erst danach — daher jetzt direkt auf den aktuellen
Stand migrieren. Die Validierung (lehnt Backups ab, deren aufgezeichnete
Migrationen inzwischen gesquasht/gelöscht wurden) bleibt unverändert bestehen,
ihr Ergebnis wird nur nicht mehr für eine Rückwärtsmigration verwendet.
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


def migrate_to_latest() -> None:
    """Migriert die DB auf den aktuellen/neuesten Stand aller Apps."""
    call_command("migrate", verbosity=0)


def restore_database_with_migration_state(source_dir: Path, recorded_migrations: list) -> None:
    """Restore für ein Backup aus einer älteren App-Version (Issue #151):
    aufgezeichneten Migrationsstand gegen den aktuellen Migrationsgraphen
    validieren, DB auf aktuellen Stand migrieren, dann Altdaten laden.

    `leaf_targets_for()` dient hier ausschließlich der Validierung (wirft
    `MigrationStateError`, falls eine im Backup aufgezeichnete Migration im
    aktuellen Graphen nicht mehr existiert, z.B. gesquasht/gelöscht) — das
    Ergebnis wird bewusst nicht für eine Rückwärtsmigration verwendet, siehe
    Modul-Docstring (Issue #58).

    Kann NICHT komplett in einer Transaktion laufen: SQLite verweigert
    Schema-Änderungen (schema_editor) innerhalb eines bereits offenen
    transaction.atomic()-Blocks, da FK-Checks dort nicht mehr abgeschaltet
    werden können ("SQLite schema editor cannot be used while foreign key
    constraint checks are enabled"). migrate_to_latest() läuft daher außerhalb
    jeder atomic()-Klammer und verlässt sich auf Djangos migrationsinterne
    Atomarität je Migration - dieselbe Garantie, die auch ein manueller
    `manage.py migrate` hat. Nur loaddata() (reines DML) läuft noch in einer
    eigenen Transaktion. Ein Fehlschlag beim Migrieren selbst (z.B.
    IrreversibleError) kann die Zielinstanz daher in einem Zwischenstand
    zurücklassen - das ist eine Django/SQLite-Grenze, kein Defizit dieser
    Implementierung.
    """
    flush_database()
    leaf_targets_for(recorded_migrations)
    migrate_to_latest()
    with transaction.atomic():
        load_database_json(source_dir)
