"""Open pagina's: bereikbaar zonder inlog en zonder inline script of style (ADR-002, CSP)."""

import re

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
