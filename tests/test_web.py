"""Open pagina's: bereikbaar zonder inlog en zonder inline script of style (ADR-002, CSP)."""

import re

from flask import request

from app import create_app
from tests.hulp import log_in


def zonder_inline(html):
    return (
        not re.search(r"<script(?![^>]*\ssrc=)", html)
        and "<style" not in html
        and not re.search(r"\sstyle\s*=", html)
        and not re.search(r"\son[a-z]+\s*=", html)
    )


def test_inlogpagina_heeft_geen_inline_script_of_style(web):
    html = web.test_client().get("/inloggen").text
    assert "Inloggen" in html
    assert zonder_inline(html)


def test_startpagina_na_inloggen_is_bereikbaar_zonder_inline_script_of_style(
    web, maak_account, klok
):
    account = maak_account()
    client = web.test_client()
    klok.vooruit(seconds=60)
    log_in(client, account, klok)
    antwoord = client.get("/")
    assert antwoord.status_code == 200
    assert "Dajaks jaarplanner" in antwoord.text
    assert zonder_inline(antwoord.text)


def test_gecodeerd_pad_geeft_400(web):
    """Traefik kiest de router op het gecodeerde pad; de applicatie weigert zo'n pad (ADR-013)."""
    client = web.test_client()
    for pad in (
        "/%2Finloggen",
        "/%2finloggen/x",
        "/%5Cinloggen",
        "/%00inloggen",
        "/%252Finloggen",
        "//inloggen",
        "/x//inloggen",
    ):
        # Gunicorn zet RAW_URI; de testclient niet, dus de test geeft hem mee zoals Gunicorn.
        antwoord = client.get(pad, environ_overrides={"RAW_URI": pad})
        assert antwoord.status_code == 400, pad


def test_procentcodering_in_de_querystring_mag(web):
    antwoord = web.test_client().get(
        "/inloggen?volgende=%2Fplanning",
        environ_overrides={"RAW_URI": "/inloggen?volgende=%2Fplanning"},
    )
    assert antwoord.status_code == 200


def test_proxyfix_vertrouwt_alleen_de_eerste_proxy(web):
    """Traefik voegt het clientadres rechts toe; een adres links in de kop is van de client (ADR-013)."""

    def proef():
        return f"{request.remote_addr} {request.scheme}"

    web.before_request_funcs[None].insert(0, proef)  # vóór de inlogcontrole

    antwoord = web.test_client().get(
        "/proef-proxy",
        headers={"X-Forwarded-For": "6.6.6.6, 9.9.9.9", "X-Forwarded-Proto": "https"},
    )
    assert antwoord.text == "9.9.9.9 https"


def test_proxy_hops_nul_negeert_de_koppen(omgeving, gemigreerde_db):
    omgeving.setenv("DATABASE_URL", gemigreerde_db)
    omgeving.setenv("PROXY_HOPS", "0")
    app = create_app()

    def proef():
        return f"{request.remote_addr} {request.scheme}"

    app.before_request_funcs[None].insert(0, proef)

    antwoord = app.test_client().get(
        "/proef-proxy", headers={"X-Forwarded-For": "9.9.9.9", "X-Forwarded-Proto": "https"}
    )
    assert antwoord.text == "127.0.0.1 http"


def test_flasklog_zonder_code(web, caplog):
    """Flask logt bij een 500 het pad; het masker van het toegangslog geldt ook daar (ADR-013)."""
    web.logger.error("Exception on %s [%s]", "/uitnodiging/GEHEIMECODE?x=GEHEIM", "GET")
    assert "Exception on /uitnodiging/... [GET]" in caplog.text
    assert "GEHEIM" not in caplog.text
