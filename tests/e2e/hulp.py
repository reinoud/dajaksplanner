"""Gedeelde stappen van de browsertests: een account uitnodigen, instellen en inloggen."""

import re
import time

import pyotp
from playwright.sync_api import expect

WACHTWOORD = "een-lang-wachtwoord"


def nodig_uit(app, naam):
    uitvoer = app.test_cli_runner().invoke(args=["gebruiker", "uitnodigen", naam])
    assert uitvoer.exit_code == 0, uitvoer.output
    return re.search(r"http\S+/uitnodiging/\S+", uitvoer.output).group(0)


def stel_in(page, link, naam):
    """Doorloopt de uitnodiging en geeft het TOTP-geheim."""
    page.goto(link)
    geheim = page.locator("#totp-geheim").inner_text()
    page.get_by_label("Wachtwoord (12 tot 128 tekens)").fill(WACHTWOORD)
    page.get_by_label("Wachtwoord nog een keer").fill(WACHTWOORD)
    page.get_by_label("Code van zes cijfers uit de app").fill(pyotp.TOTP(geheim).now())
    page.get_by_role("button", name="Account instellen").click()
    expect(page.get_by_role("button", name="Uitloggen")).to_be_visible()
    expect(page.get_by_text(naam, exact=True)).to_be_visible()
    return geheim


def log_in(page, base, naam, geheim, code=None):
    page.goto(f"{base}/inloggen")
    page.get_by_label("Naam", exact=True).fill(naam)
    page.get_by_label("Wachtwoord", exact=True).fill(WACHTWOORD)
    page.get_by_label("Code van zes cijfers").fill(code or pyotp.TOTP(geheim).at(time.time() + 30))
    page.get_by_role("button", name="Inloggen", exact=True).click()


def voeg_authenticator_toe(cdp):
    """Een virtuele authenticator met user verification; geeft zijn id."""
    opties = {
        "protocol": "ctap2",
        "transport": "internal",
        "hasResidentKey": True,
        "hasUserVerification": True,
        "isUserVerified": True,
    }
    return cdp.send("WebAuthn.addVirtualAuthenticator", {"options": opties})["authenticatorId"]
