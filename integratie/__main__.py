"""Start de integratiecontainer: `python -m integratie`. Zie `integratie/__init__.py` en ADR-017."""

import base64
import json
import logging
import os
import re
import signal
import sys
import time
import unicodedata
from datetime import datetime
from types import SimpleNamespace

from integratie import concepten, rijksoverheid, uitdordrecht, wordpress
from integratie.rijksoverheid import AMSTERDAM, Mislukt
from integratie.verkeer import vraag

BRONNEN = {"rijksoverheid": rijksoverheid, "uitdordrecht": uitdordrecht, "wordpress": wordpress}
MAX_BODY = (
    2 * 1024 * 1024
)  # gelijk aan `MAX_BODY` van de API; een grotere body krijgt daar 413 (ADR-012)
LEESVERZOEK = 60  # seconden tussen twee keer vragen om een leesverzoek (ADR-012, Lezen)
CATEGORIE = re.compile(r"[a-z0-9-]{1,100}")  # een slug van The Events Calendar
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
    gebruiker = omgeving.get("WP_GEBRUIKER", "")
    if ":" in gebruiker or not gebruiker.isprintable():  # een dubbele punt breekt de inlogkop
        raise SystemExit("WP_GEBRUIKER bevat een dubbele punt of een stuurteken")
    opties = {}
    if bron == "uitdordrecht":
        categorieen = omgeving.get("BRON_CATEGORIEEN", uitdordrecht.CATEGORIEEN).split(",")
        if not all(CATEGORIE.fullmatch(c) for c in categorieen):
            raise SystemExit("BRON_CATEGORIEEN is geen lijst van slugs, gescheiden door komma's")
        opties["categorieen"] = categorieen
        # Puntkomma's, want een titel kan een komma bevatten; leeg betekent niet zoeken.
        titels = [
            " ".join(t.split()) for t in omgeving.get("BRON_TITELS", uitdordrecht.TITELS).split(";")
        ]
        titels = [t for t in titels if t]  # `split()` maakt van een harde spatie of tab een spatie
        if any(
            len(t) > uitdordrecht.MAX_NAAM
            or any(unicodedata.category(c) in ("Cc", "Cf") for c in t)
            for t in titels
        ):
            raise SystemExit("BRON_TITELS bevat een te lange titel of een stuurteken")
        opties["titels"] = titels
    minimum = getattr(
        BRONNEN[bron], "MIN_INTERVAL", None
    )  # ADR-017: Uit Dordrecht hooguit eens per week
    return SimpleNamespace(
        bron=bron,
        url=url,
        interval=max(interval, minimum or 1),
        eerst_wachten=minimum is not None,
        opties=opties,
        api_url=omgeving.get("API_URL", "http://traefik:8081/api/v1").rstrip("/"),
        tokenbestand=omgeving.get("API_TOKEN_FILE", "/run/secrets/api_token"),
        wp_gebruiker=gebruiker,
        wp_wachtwoordbestand=omgeving.get(
            "WP_APP_WACHTWOORD_FILE", "/run/secrets/wp_app_wachtwoord"
        ),
    )


def codeer(invoer):
    """De body voor de planner: JSON als UTF-8 (een letter met accent kost 2 bytes, niet 6 als `\\uXXXX`).

    Een losse surrogaat is geen UTF-8; die gaat als JSON-escape mee, en de API beoordeelt hem zelf.
    """
    return json.dumps(invoer, ensure_ascii=False).encode(errors="backslashreplace")


def roep_api_met_antwoord(config, methode, pad, invoer=None):
    """Een aanroep naar de planner met het token uit het bestand (elke keer opnieuw gelezen).

    Geeft (status, antwoord als bytes). Een fout in de verbinding of een onleesbaar tokenbestand komt als uitzondering.
    """
    with open(config.tokenbestand, encoding="ascii") as bestand:
        token = bestand.read().strip()
    koppen = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    body = None if invoer is None else codeer(invoer)
    return vraag(config.api_url + pad, methode, koppen, body)


def roep_api(config, methode, pad, invoer):
    """Zoals `roep_api_met_antwoord`, maar geeft alleen de status."""
    return roep_api_met_antwoord(config, methode, pad, invoer)[0]


def meld_antwoord(gelukt, wat, status):
    """Logt het antwoord van de planner; alleen een 2xx telt als gelukt (#146). Nooit token of antwoordtekst."""
    if 200 <= status < 300:
        logger.info("%s: %s, status %s", gelukt, wat, status)
    elif status in (401, 403):
        logger.warning(
            "De planner weigerde de aanroep: %s, status %s; controleer het token op /tokens",
            wat,
            status,
        )
    elif status == 422:
        logger.warning("De planner wees de invoer af: %s, status %s", wat, status)
    else:
        logger.warning("De planner gaf een fout: %s, status %s", wat, status)


def lees_en_stuur(config, vandaag):
    """Eén lezing: eerst alles lezen, dan pas doorgeven; een storing laat de planner ongemoeid."""
    try:
        aanroepen, leeg = BRONNEN[config.bron].lees(config.url, vandaag, **config.opties)
    except Mislukt as fout:
        aanroepen, leeg, reden = [], False, fout.reden
        logger.warning("Lezen mislukt: %s", reden)
    except Exception as fout:  # noqa: BLE001 - een fout die de bron niet voorzag; nooit de tekst loggen
        aanroepen, leeg, reden = [], False, "site_onleesbaar"
        logger.warning("Lezen mislukt: site_onleesbaar (%s)", type(fout).__name__)
    else:
        reden = "site_leeg" if leeg else None
    try:
        te_groot = any(len(codeer(invoer)) > MAX_BODY for _, invoer in aanroepen)
    except Exception as fout:  # noqa: BLE001 - een invoer die niet te coderen is; nooit de tekst loggen
        aanroepen, reden = [], "site_onleesbaar"
        logger.warning("Lezen mislukt: site_onleesbaar (%s bij coderen)", type(fout).__name__)
    else:
        if te_groot:
            aanroepen, reden = (
                [],
                "site_onleesbaar",
            )  # zichtbaar in taakrun, en niets gaat half door
            logger.warning("Lezen mislukt: site_onleesbaar (body groter dan %s bytes)", MAX_BODY)
    try:
        for pad, invoer in aanroepen:
            status = roep_api(config, "PUT", pad, invoer)
            meld_antwoord("Doorgegeven aan de planner", pad, status)
        if reden:
            status = roep_api(
                config, "POST", f"/bronnen/{config.bron}/lezen-mislukt", {"reden": reden}
            )
            meld_antwoord("Mislukte lezing gemeld", reden, status)
    except Exception as fout:  # noqa: BLE001 - ook een onleesbaar tokenbestand; nooit de tekst loggen
        logger.error("De planner is niet bereikt (%s)", type(fout).__name__)


def leesverzoek(config):
    """Is er een leesverzoek? Dat is dan opgehaald en weg bij de planner. Een andere status dan 200 is geen verzoek."""
    status, data = roep_api_met_antwoord(config, "GET", "/site/leesverzoek")
    if status != 200:
        meld_antwoord("Leesverzoek", "GET /site/leesverzoek", status)
        return False
    return json.loads(data)["aangevraagd"] is True


def maak_concepten(config):
    """Eén ronde voor de concepten (ADR-012, Concepten); zonder `WP_GEBRUIKER` of zonder wachtwoord gebeurt er niets.

    De ronde stopt bij de eerste opdracht die niet `gelukt` wordt, bij een ongeldige opdracht en bij een antwoord van de
    planner dat geen 200 is. Een fout stopt alleen de ronde en logt het type; nooit het wachtwoord of de inlogkop.
    """
    if not config.wp_gebruiker:
        return
    try:
        with open(config.wp_wachtwoordbestand, encoding="utf-8") as bestand:
            wachtwoord = bestand.read().strip()  # elke ronde opnieuw
        if not wachtwoord:
            return
        if not (wachtwoord.isascii() and wachtwoord.isprintable()):  # ook een tweede regel
            logger.warning("Het wachtwoordbestand is onbruikbaar: het hoort één regel te zijn")
            return
        status, data = roep_api_met_antwoord(config, "GET", "/site/concepten")
        if status != 200:
            meld_antwoord("Concepten", "GET /site/concepten", status)
            return
        opdrachten = json.loads(data)
        if type(opdrachten) is not list or len(opdrachten) > concepten.MAX_OPDRACHTEN:
            logger.error("De lijst met concepten is onbruikbaar (%s)", type(opdrachten).__name__)
            return
        open_ids = {
            o.get("id") for o in opdrachten if isinstance(o, dict) and type(o.get("id")) is int
        }
        for weg in concepten.POGINGEN.keys() - open_ids:  # niet meer open: de teller begint opnieuw
            del concepten.POGINGEN[weg]
        sleutel = base64.b64encode(f"{config.wp_gebruiker}:{wachtwoord}".encode()).decode()
        for opdracht in opdrachten:
            try:
                opdracht = concepten.controleer(opdracht)
            except ValueError:
                id_ = opdracht.get("id") if isinstance(opdracht, dict) else None
                logger.error(
                    "Opdracht %s heeft een ongeldige vorm",
                    id_ if type(id_) is int and 1 <= id_ <= concepten.MAX_ID else "zonder id",
                )
                return
            uitkomst = concepten.verwerk(config.url, f"Basic {sleutel}", opdracht)
            if uitkomst is None:
                logger.warning("Opdracht %s: WordPress gaf geen bruikbaar antwoord", opdracht["id"])
                return
            soort, waarde = uitkomst
            invoer = {"uitkomst": soort, "wp_id" if soort == "gelukt" else "reden": waarde}
            status = roep_api(config, "POST", f"/site/concepten/{opdracht['id']}/resultaat", invoer)
            meld_antwoord("Resultaat doorgegeven", f"opdracht {opdracht['id']} {soort}", status)
            if status == 200:
                concepten.POGINGEN.pop(
                    opdracht["id"], None
                )  # aan de planner gemeld: de teller is klaar
            if status != 200 or soort != "gelukt":
                return
    except Exception as fout:  # noqa: BLE001 - ook een onleesbaar bestand of antwoord; nooit de tekst loggen
        logger.error("De ronde voor concepten is gestopt (%s)", type(fout).__name__)


def lees_op_verzoek(config):
    """De lus van `BRON=wordpress`: direct lezen, daarna elke minuut het leesverzoek ophalen en de concepten doen.

    Er wordt gelezen bij een verzoek en als LEES_INTERVAL minuten na de vorige lezing om zijn. Een fout bij het
    ophalen van het verzoek logt alleen het type; dan volgt geen lezing tot de volgende minuut. De ronde voor de
    concepten volgt altijd na het leesverzoek (ADR-012).
    """
    lees_en_stuur(config, datetime.now(AMSTERDAM).date())
    laatste = time.monotonic()
    while True:
        time.sleep(LEESVERZOEK)
        try:
            aangevraagd = leesverzoek(config)
        except Exception as fout:  # noqa: BLE001 - ook een onleesbaar antwoord of tokenbestand; nooit de tekst loggen
            logger.error("Het leesverzoek is niet opgehaald (%s)", type(fout).__name__)
        else:
            if aangevraagd or time.monotonic() - laatste >= config.interval * 60:
                lees_en_stuur(config, datetime.now(AMSTERDAM).date())
                laatste = time.monotonic()
        maak_concepten(config)


def main():
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(asctime)s %(message)s")
    config = instellingen(os.environ)
    signal.signal(
        signal.SIGTERM, lambda *_: sys.exit(0)
    )  # als PID 1 stopt de container anders niet
    if config.bron == "wordpress":
        lees_op_verzoek(config)
    if config.eerst_wachten:  # ADR-017: na een start eerst een volle week, ook na een herstart
        logger.info("De eerste lezing volgt over %s minuten", config.interval)
        time.sleep(config.interval * 60)
    while True:
        lees_en_stuur(config, datetime.now(AMSTERDAM).date())
        time.sleep(config.interval * 60)


if __name__ == "__main__":
    main()
