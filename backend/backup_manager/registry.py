"""
Registry für Backup-Quellen.

Jede "Quelle" ist ein benannter Block, der weiß, wie er seine Daten in ein
Zielverzeichnis dumpt und von dort wiederherstellt. Damit kann jede App im
Projekt eigene Daten zum Backup beisteuern, ohne dass backup_manager davon
wissen muss.

Verwendung in einer beliebigen App, z.B. myapp/apps.py:

    from django.apps import AppConfig

    class MyAppConfig(AppConfig):
        name = "myapp"

        def ready(self):
            from backup_manager.registry import registry
            from .backup import dump_myapp_extra, restore_myapp_extra

            registry.register(
                name="myapp_extra",
                dump=dump_myapp_extra,
                restore=restore_myapp_extra,
                required=False,  # optional: Backup läuft trotz Fehler hier weiter
            )

dump(target_dir: Path) und restore(source_dir: Path) sind die einzigen
Verträge, die eine Quelle erfüllen muss.
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List


@dataclass
class BackupSource:
    name: str
    dump: Callable[[Path], None]
    restore: Callable[[Path], None]
    required: bool = True  # False = Fehler hier bricht das Gesamtbackup nicht ab


class BackupRegistry:
    def __init__(self):
        self._sources: List[BackupSource] = []

    def register(self, name: str, dump: Callable, restore: Callable, required: bool = True):
        if any(s.name == name for s in self._sources):
            raise ValueError(f"Backup-Quelle '{name}' ist bereits registriert.")
        self._sources.append(BackupSource(name, dump, restore, required))

    def all(self) -> List[BackupSource]:
        return list(self._sources)


# Ein einziges, globales Registry-Objekt für das ganze Projekt
registry = BackupRegistry()
