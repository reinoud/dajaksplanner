"""Hulpfuncties voor de tests: inloggen (CSRF-token, formulier) en de API (een token maken, een aanroep doen)."""

import re

import pyotp

from app.domein import accounts, log, tokens
from app.models import db


def csrf(client, pad):
    """Het CSRF-token van het formulier op PAD, zoals een browser het zou lezen."""
    html = client.get(pad).text
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def post(client, pad, formulier, formpad=None):
    """Verzendt een formulier met een geldig CSRF-token."""
    return client.post(pad, data={**formulier, "csrf_token": csrf(client, formpad or pad)})


def log_in(client, account, klok=None, code=None):
    """Logt in met naam, wachtwoord en de code van dit moment (of CODE)."""
    if code is None:
        code = pyotp.TOTP(account.geheim).at(klok.tijd)
    return post(
        client,
        "/inloggen",
        {"naam": account.naam, "wachtwoord": account.wachtwoord, "code": code},
    )


NAAM = "test-rijksoverheid"
RECHT = "vakanties:importeren"
GEHEIM = "geheim-van-de-proef-" + "x" * 20
KOPPELING = "10.207.0.9"  # binnen KOPPELNET
PROXY = "X-Planner-Proxy"


def maak_token(api, naam=NAAM, rechten=(RECHT,), whitelist=("10.207.0.0/24",), dagen=None):
    with api.web.app_context():
        waarde = tokens.maak(naam, list(rechten), list(whitelist), dagen, log.CLI, accounts.nu())
        db.session.commit()
    return waarde


def roep(api, pad="/api/v1/ik", token=None, adres=KOPPELING, proxy=GEHEIM, methode="GET", **kw):
    """Een aanroep zoals Traefik hem doorgeeft: de proxykop en het clientadres in X-Forwarded-For."""
    koppen = {"X-Forwarded-For": adres, **kw.pop("headers", {})}
    if proxy is not None:
        koppen[PROXY] = proxy
    if token is not None:
        koppen["Authorization"] = f"Bearer {token}"
    return api.test_client().open(pad, method=methode, headers=koppen, **kw)
