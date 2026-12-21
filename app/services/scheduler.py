"""Optionaler Hintergrund-Scan: alle N Stunden automatisch neu einlesen."""
import logging
import threading
import time

from .. import config
from . import sync as sync_service

logger = logging.getLogger("selfmediahub.scheduler")

_thread = None


def _loop() -> None:
    interval = max(300, int(config.SCAN_INTERVAL_HOURS * 3600))
    while True:
        time.sleep(interval)
        # start_background() statt run_sync(): nur so greift der Guard in sync.py
        # und ein Timer-Lauf kann nicht gleichzeitig mit einem manuell gestarteten
        # Sync dieselben Items anreichern und parallel in die SQLite schreiben.
        started = sync_service.start_background()
        if not started.get("started"):
            logger.info("Geplanter Scan uebersprungen - laeuft bereits einer.")
            continue
        # Warten, bis der Lauf fertig ist, damit der naechste Turn nicht ins
        # laufendefahren reingeredet. Fehler sind im Sync-State gemeldet.
        try:
            _wait_until_idle(interval)
        except Exception:  # noqa: BLE001 - Hintergrundlauf darf nie crashen
            logger.exception("Geplanter Scan fehlgeschlagen.")


def _wait_until_idle(interval: float, poll: float = 5.0) -> None:
    """Bis der laufende Sync beendet ist warten (hoechstens die halbe Intervalldauer)."""
    deadline = time.monotonic() + max(poll, interval / 2)
    while sync_service.get_state().get("running") and time.monotonic() < deadline:
        time.sleep(poll)
    state = sync_service.get_state()
    if state.get("error"):
        logger.warning("Letzter Sync endete mit Fehler: %s", state["error"])


def start() -> None:
    global _thread
    if config.SCAN_INTERVAL_HOURS <= 0:
        return
    if _thread and _thread.is_alive():
        return
    _thread = threading.Thread(target=_loop, name="smh-scan", daemon=True)
    _thread.start()
