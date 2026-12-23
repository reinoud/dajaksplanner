"""Een echte server voor de browsertests: de planner op een vrije poort, met de testdatabase."""

import socket
import threading

import pytest
from werkzeug.serving import make_server

from app import create_app


@pytest.fixture
def live(omgeving, gemigreerde_db):
    """Start de web-app in een thread en geeft haar app en basis-URL."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        poort = s.getsockname()[1]
    omgeving.setenv("DATABASE_URL", gemigreerde_db)
    omgeving.setenv("BASIS_URL", f"http://127.0.0.1:{poort}")
    omgeving.setenv("DOMEIN", "127.0.0.1")
    app = create_app()
    server = make_server("127.0.0.1", poort, app, threaded=True)
    draad = threading.Thread(target=server.serve_forever, daemon=True)
    draad.start()
    yield app, f"http://127.0.0.1:{poort}"
    server.shutdown()
    draad.join(timeout=5)
