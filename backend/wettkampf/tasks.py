"""Huey-Tasks des Saison-Simulators (Issue #196). Läuft im 'worker'-Service (`manage.py run_huey`),
wird per autodiscover entdeckt. In Dev/Tests (`HUEY['immediate']`) läuft der Task synchron."""
import logging
import sys

from django.conf import settings
from django.core.cache import cache
from huey.contrib.djhuey import db_task

from .saison_simulation import berechne_saison_simulation

logger = logging.getLogger(__name__)

SAISONSIM_DEBOUNCE_SECONDS = 60


@db_task()
def simuliere_saison(veranstaltung_id: int):
    berechne_saison_simulation(veranstaltung_id)


def _triggers_enabled() -> bool:
    """In der Test-Suite sind die Auslöser aus (sonst liefen sie in jedem Schusszettel-Test mit);
    Tests des Features schalten sie per `override_settings(SAISON_SIMULATION_TRIGGERS=True)` ein."""
    explicit = getattr(settings, 'SAISON_SIMULATION_TRIGGERS', None)
    return explicit if explicit is not None else 'test' not in sys.argv


def plane_saison_simulation(veranstaltung_id: int) -> None:
    """Entprellter Auslöser nach Ergebnis- oder Phasenänderungen: höchstens ein Lauf je
    Veranstaltung und Minute (Cache-Lock `saisonsim:{id}`, geteilter Cache über Gunicorn-Worker).

    Mit Huey `immediate` (Dev) gibt es kein Debounce — der Task läuft sofort, damit das Ergebnis
    nicht veraltet. Wirft nie: ein Fehler hier darf Schusszettel/Extern-API/Phasenwechsel nicht
    scheitern lassen; geloggt wird ohne personenbezogene Daten (nur die Veranstaltungs-ID).
    """
    if not _triggers_enabled():
        return
    try:
        if settings.HUEY.get('immediate'):
            simuliere_saison(veranstaltung_id)
        elif cache.add(f'saisonsim:{veranstaltung_id}', 1, SAISONSIM_DEBOUNCE_SECONDS):
            simuliere_saison.schedule(args=(veranstaltung_id,), delay=SAISONSIM_DEBOUNCE_SECONDS)
    except Exception:  # noqa: BLE001 — Auslöser dürfen den Request nie scheitern lassen
        logger.exception('Saison-Simulation für Veranstaltung %s konnte nicht geplant werden', veranstaltung_id)
