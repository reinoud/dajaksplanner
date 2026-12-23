"""Hulpfuncties voor de tests van inloggen: het CSRF-token lezen en een formulier verzenden."""

import re

import pyotp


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
