"""De startpagina: bereikbaar en zonder inline script of style (ADR-002, CSP)."""

import re

from app import create_app


def test_startpagina_is_leeg_maar_bereikbaar(omgeving):
    antwoord = create_app().test_client().get("/")
    assert antwoord.status_code == 200
    assert "Dajaks jaarplanner" in antwoord.text


def test_startpagina_heeft_geen_inline_script_of_style(omgeving):
    html = create_app().test_client().get("/").text
    assert not re.search(r"<script(?![^>]*\ssrc=)", html)
    assert "<style" not in html
    assert not re.search(r"\sstyle\s*=", html)
    assert not re.search(r"\son[a-z]+\s*=", html)
