"""Toegangslog van Gunicorn zonder querystring en zonder codes (ADR-013, #11)."""

import re
from datetime import timedelta
from types import SimpleNamespace

import pytest
from gunicorn.config import Config
from gunicorn.http.errors import InvalidRequestLine

from app.toegangslog import Toegangslog

REGEL = re.compile(
    r'^(\S+) \[\d\d/\w{3}/\d{4}:\d\d:\d\d:\d\d [+-]\d{4}\] "(\w+) (\S+)" (\d{3}) (\d+)$'
)


def log(capsys, raw_uri, xff=True, methode="GET"):
    cfg = Config()
    cfg.set("accesslog", "-")
    environ = {"RAW_URI": raw_uri, "REQUEST_METHOD": methode, "REMOTE_ADDR": "10.0.0.5"}
    if xff:
        environ["HTTP_X_FORWARDED_FOR"] = "10.0.0.5"
    Toegangslog(cfg).access(
        SimpleNamespace(status="200 OK", sent=42), None, environ, timedelta(milliseconds=3)
    )
    return capsys.readouterr().out.splitlines()


@pytest.mark.parametrize(
    "raw_uri,pad",
    [
        ("/planning?zoek=Proefles", "/planning"),
        ("/uitnodiging/GEHEIMECODE", "/uitnodiging/..."),
        ("/uitnodiging/GEHEIMECODE/passkey?x=1", "/uitnodiging/..."),
        ("/herstel/GEHEIMECODE", "/herstel/..."),
        ("/herstel/GEHEIMECODE?x=1", "/herstel/..."),
        ("//uitnodiging/GEHEIMECODE", "//uitnodiging/..."),
        ("/a/../herstel/GEHEIMECODE", "/a/../herstel/..."),
        ("http://h/uitnodiging/GEHEIMECODE", "http://h/uitnodiging/..."),
        ("/herstel/x/uitnodiging/GEHEIMECODE", "/herstel/..."),
        ("/activiteiten/%0a12", "/activiteiten/..."),
        ("/%2Fuitnodiging/GEHEIMECODE", "/..."),
        ("/uit%6Eodiging/GEHEIMECODE", "/uit..."),
        ("/gebruikers/3/herstellen", "/gebruikers/3/herstellen"),
        ("/health/live", "/health/live"),
    ],
)
def test_een_regel_zonder_querystring_en_code(capsys, raw_uri, pad):
    regels = log(capsys, raw_uri)
    assert len(regels) == 1
    assert REGEL.match(regels[0]).groups() == ("10.0.0.5", "GET", pad, "200", "42")
    assert "Proefles" not in regels[0] and "GEHEIM" not in regels[0] and "x=1" not in regels[0]


def test_eigen_healthcheck_niet_in_de_log(capsys):
    """De healthcheck van Docker komt zonder proxy en dus zonder X-Forwarded-For."""
    assert log(capsys, "/health/live", xff=False) == []
    assert len(log(capsys, "/planning", xff=False)) == 1


def test_zonder_accesslog_geen_regels(capsys):
    environ = {"RAW_URI": "/planning", "REQUEST_METHOD": "GET"}
    Toegangslog(Config()).access(
        SimpleNamespace(status="200 OK", sent=1), None, environ, timedelta(0)
    )
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "uri",
    [
        "/uitnodiging/GEHEIMECODE",
        "/herstel/GEHEIMECODE",
        "/uit%6Eodiging/GEHEIMECODE",
        "/planning?q=GEHEIM",
        "//herstel/GEHEIMECODE",
        "http://h/uitnodiging/GEHEIMECODE",
    ],
)
def test_foutlog_zonder_code(capsys, uri):
    """Bij een fout buiten Flask logt Gunicorn het pad in gunicorn.error."""
    logger = Toegangslog(Config())
    try:
        raise RuntimeError("proef-fout")
    except RuntimeError:
        logger.exception("Error handling request %s %s", "GET", uri)
    # Dezelfde opmaak als gunicorn/workers/base.py bij een ongeldige verzoekregel.
    fout = InvalidRequestLine(f"GET {uri} HTTP/1.1")
    logger.warning("Invalid request from ip={ip}: {error}".format(ip="10.0.0.1", error=str(fout)))
    uit = capsys.readouterr().err
    assert "Error handling request GET " in uit and "proef-fout" in uit
    assert "Invalid HTTP request line: 'GET " in uit and "GEHEIM" not in uit


def test_foutlog_met_verkeerde_argumenten_valt_niet(capsys):
    """Een logaanroep met te weinig argumenten geeft geen uitzondering aan de aanroeper."""
    Toegangslog(Config()).error_log.warning("pad %s %s", "/uitnodiging/GEHEIMECODE")
    uit = capsys.readouterr().err
    assert "pad %s %s" in uit and "GEHEIM" not in uit
