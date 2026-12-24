"""Een echte server voor de browsertests: de planner op een vrije poort, met de testdatabase."""

import socket
import threading

import pytest
from werkzeug.serving import make_server

from app import create_app
from tests.e2e.hulp import voeg_authenticator_toe


@pytest.fixture
def live(omgeving, gemigreerde_db):
    """Start de web-app in een thread en geeft haar app en basis-URL."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        poort = s.getsockname()[1]
    omgeving.setenv("DATABASE_URL", gemigreerde_db)
    # Een passkey vraagt een domeinnaam als RP-ID, geen IP-adres; localhost is een veilige context.
    omgeving.setenv("BASIS_URL", f"http://localhost:{poort}")
    omgeving.setenv("DOMEIN", "localhost")
    app = create_app()
    server = make_server("127.0.0.1", poort, app, threaded=True)
    draad = threading.Thread(target=server.serve_forever, daemon=True)
    draad.start()
    yield app, f"http://localhost:{poort}"
    server.shutdown()
    draad.join(timeout=5)


@pytest.fixture
def authenticator(page):
    """Een virtuele authenticator van Chromium (CDP) met user verification. Geeft (cdp, id); een test
    zet `isUserVerified` uit met `cdp.send("WebAuthn.setUserVerified", ...)`."""
    cdp = page.context.new_cdp_session(page)
    cdp.send("WebAuthn.enable")
    return cdp, voeg_authenticator_toe(cdp)
