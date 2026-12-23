"""De worker (ADR-007): `flask taken draai`. De taken zelf komen met latere stories."""

import signal
import threading
import time
from pathlib import Path

import click
from flask.cli import AppGroup

groep = AppGroup("taken", help="Achtergrondtaken.")

# In /tmp (tmpfs). Met de tabel taakrun (ADR-007) verhuist de hartslag naar de database.
HARTSLAG = Path("/tmp/worker-hartslag")
RONDE_SECONDEN = 15
MAX_LEEFTIJD_SECONDEN = 120  # ADR-010: hartslag jonger dan 2 minuten


@groep.command("draai")
def draai():
    """Elke ronde de hartslag bijwerken; stopt netjes bij SIGTERM."""
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    while not stop.is_set():
        HARTSLAG.touch()
        stop.wait(RONDE_SECONDEN)


@groep.command("gezond")
def gezond():
    """Healthcheck: afsluitcode 0 als de hartslag jonger is dan 2 minuten."""
    try:
        leeftijd = time.time() - HARTSLAG.stat().st_mtime
    except OSError:
        raise click.exceptions.Exit(1) from None
    raise click.exceptions.Exit(0 if leeftijd < MAX_LEEFTIJD_SECONDEN else 1)
