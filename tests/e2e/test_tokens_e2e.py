"""Robottokens in een echte browser (M3-01, ADR-005): intrekken op /tokens.

Happy flow: Bram trekt een token in met een recente inlog. Unhappy flow: zijn inlog is ouder dan 10
minuten, dus de planner vraagt eerst een nieuwe inlog en trekt daarna pas in. De klok van de planner
loopt 11 minuten voor (`accounts.nu` is gepatcht); de TOTP-code van de nieuwe inlog rekent met die klok.
"""

import re
import time
from datetime import timedelta

import pyotp
from playwright.sync_api import expect

from app.domein import accounts
from tests.e2e.hulp import WACHTWOORD, nodig_uit, stel_in

NAAM = "test-rijksoverheid"


def maak_token(app, naam):
    uitvoer = app.test_cli_runner().invoke(
        args=["token", "robot", naam, "--recht", "vakanties:importeren"]
    )
    assert uitvoer.exit_code == 0, uitvoer.output
    return re.search(r"djp_[A-Z2-7]{60}", uitvoer.output).group(0)


def rij(page, naam):
    return page.locator("tr", has=page.get_by_role("rowheader", name=naam))


def intrekken(page, naam):
    rij(page, naam).get_by_text("Intrekken", exact=True).click()
    rij(page, naam).get_by_role("button", name=f"{naam} intrekken").click()


def test_bram_trekt_een_token_in_met_een_recente_inlog(live, page):
    app, _base = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    waarde = maak_token(app, NAAM)

    page.get_by_role("link", name="Tokens").click()
    expect(page.get_by_role("heading", name="Robottokens")).to_be_visible()
    expect(rij(page, NAAM)).to_contain_text("vakanties:importeren")
    expect(rij(page, NAAM)).to_contain_text("Actief")
    assert waarde[4:] not in page.content()  # de waarde staat nergens op het scherm

    intrekken(page, NAAM)

    expect(page.get_by_text(f"Het token {NAAM} is ingetrokken.")).to_be_visible()
    expect(rij(page, NAAM)).to_contain_text("Ingetrokken op")
    expect(rij(page, NAAM).get_by_text("Intrekken", exact=True)).to_have_count(0)


def test_zonder_recente_inlog_vraagt_de_planner_eerst_een_nieuwe_inlog(live, page, monkeypatch):
    app, base = live
    geheim = stel_in(page, nodig_uit(app, "Bram"), "Bram")
    maak_token(app, NAAM)
    page.get_by_role("link", name="Tokens").click()
    voor = accounts.nu
    monkeypatch.setattr(accounts, "nu", lambda: voor() + timedelta(minutes=11))

    intrekken(page, NAAM)

    expect(page).to_have_url(f"{base}/inloggen")
    expect(page.get_by_text("ouder dan 10 minuten")).to_be_visible()
    page.get_by_label("Naam", exact=True).fill("Bram")
    page.get_by_label("Wachtwoord", exact=True).fill(WACHTWOORD)
    # De klok van de planner loopt 11 minuten voor; de code van de volgende stap valt binnen de marge.
    code = pyotp.TOTP(geheim).at(time.time() + 11 * 60 + 30)
    page.get_by_label("Code van zes cijfers").fill(code)
    page.get_by_role("button", name="Inloggen", exact=True).click()

    expect(page).to_have_url(f"{base}/tokens")
    expect(page.get_by_text("Je bent opnieuw ingelogd")).to_be_visible()
    expect(rij(page, NAAM)).to_contain_text("Actief")  # de nieuwe inlog trekt niets in

    intrekken(page, NAAM)

    expect(page.get_by_text(f"Het token {NAAM} is ingetrokken.")).to_be_visible()
    expect(rij(page, NAAM)).to_contain_text("Ingetrokken op")
