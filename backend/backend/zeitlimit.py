"""Harte Zeitlimits für CPU-/IO-lastige Aufrufe im Request (Security-Review M2/M4).

`SIGALRM` unterbricht auch reine Python-/C-Schleifen (z. B. cairosvg) und blockierende Lesevorgänge.
Funktioniert nur im Haupt-Thread (Gunicorn-Sync-Worker, Test-Runner); in anderen Threads (z. B.
`runserver` mit Threading) ist der Kontext ein No-Op — dort bleiben die Bibliotheks-Timeouts."""
import contextlib
import signal
import threading


class ZeitlimitUeberschritten(Exception):
    pass


@contextlib.contextmanager
def zeitlimit(sekunden: float):
    if (
        sekunden <= 0
        or not hasattr(signal, 'setitimer')
        or threading.current_thread() is not threading.main_thread()
    ):
        yield
        return

    def _abbruch(signum, frame):
        raise ZeitlimitUeberschritten()

    alt = signal.signal(signal.SIGALRM, _abbruch)
    signal.setitimer(signal.ITIMER_REAL, sekunden)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, alt)
