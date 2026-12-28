"""Start de integratiecontainer: `python -m integratie`. Zie `integratie/__init__.py` en ADR-017."""

import json
import logging
import os
import signal
import sys
import time
from datetime import datetime
from types import SimpleNamespace

from integratie import rijksoverheid
from integratie.rijksoverheid import AMSTERDAM, Mislukt
from integratie.verkeer import vraag

BRONNEN = {"rijksoverheid": rijksoverheid}  # M3-05 voegt `uitdordrecht` toe
logger = logging.getLogger("integratie")


def instellingen(omgeving):
    """De instellingen uit de omgeving (ADR-009), of SystemExit met een vaste melding."""
    try:
        bron, url = omgeving["BRON"], omgeving["BRON_URL"].rstrip("/")
        interval = int(omgeving.get("LEES_INTERVAL", "60"))
    except KeyError, ValueError:
        raise SystemExit("BRON en BRON_URL ontbreken, of LEES_INTERVAL is geen getal") from None
    if bron not in BRONNEN or interval < 1:
        raise SystemExit("BRON is onbekend of LEES_INTERVAL is kleiner dan 1")
    return SimpleNamespace(
        bron=bron,
        url=url,
        interval=interval,
        api_url=omgeving.get("API_URL", "http://traefik:8081/api/v1").rstrip("/"),
        tokenbestand=omgeving.get("API_TOKEN_FILE", "/run/secrets/api_token"),
    )


def roep_api(config, methode, pad, invoer):
    """Een aanroep naar de planner met het token uit het bestand (elke keer opnieuw gelezen).

    Geeft de status. Een fout in de verbinding of een onleesbaar tokenbestand komt als uitzondering.
    """
    with open(config.tokenbestand, encoding="ascii") as bestand:
        token = bestand.read().strip()
    koppen = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    return vraag(config.api_url + pad, methode, koppen, json.dumps(invoer).encode())[0]


def lees_en_stuur(config, vandaag):
    """Eén lezing: eerst alles lezen, dan pas doorgeven; een storing laat de planner ongemoeid."""
    try:
        aanroepen, leeg = BRONNEN[config.bron].lees(config.url, vandaag)
    except Mislukt as fout:
        aanroepen, leeg, reden = [], False, fout.reden
        logger.warning("Lezen mislukt: %s", reden)
    else:
        reden = "site_leeg" if leeg else None
    try:
        for pad, invoer in aanroepen:
            status = roep_api(config, "PUT", pad, invoer)
            logger.info("Doorgegeven aan de planner: %s, status %s", pad, status)
        if reden:
            status = roep_api(
                config, "POST", f"/bronnen/{config.bron}/lezen-mislukt", {"reden": reden}
            )
            logger.info("Mislukte lezing gemeld: %s, status %s", reden, status)
    except Exception as fout:  # noqa: BLE001 - ook een onleesbaar tokenbestand; nooit de tekst loggen
        logger.error("De planner is niet bereikt (%s)", type(fout).__name__)


def main():
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(asctime)s %(message)s")
    config = instellingen(os.environ)
    signal.signal(
        signal.SIGTERM, lambda *_: sys.exit(0)
    )  # als PID 1 stopt de container anders niet
    while True:
        lees_en_stuur(config, datetime.now(AMSTERDAM).date())
        time.sleep(config.interval * 60)


if __name__ == "__main__":
    main()
