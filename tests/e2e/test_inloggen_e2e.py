"""Inloggen in een echte browser (ADR-001): uitnodiging, inloggen, foute code, blokkade, uitloggen.

De echte klok loopt. De code van de volgende tijdstap (`at(nu + 30)`) valt binnen de marge van één
stap en is dus geldig, zodat een tweede inlog niet 30 seconden hoeft te wachten.
"""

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
    page.get_by_role("button", name="Inloggen").click()


def test_uitnodiging_inloggen_foute_code_en_uitloggen(live, page):
    app, base = live
    link = nodig_uit(app, "Bram")

    geheim = stel_in(page, link, "Bram")
    page.get_by_role("button", name="Uitloggen").click()
    expect(page.get_by_role("heading", name="Inloggen", exact=True)).to_be_visible()

    page.goto(base)  # de startpagina vraagt inlog
    expect(page).to_have_url(f"{base}/inloggen")

    log_in(page, base, "Bram", geheim, code="000000")
    expect(page.get_by_role("alert")).to_contain_text("Inloggen is mislukt")

    log_in(page, base, "Bram", geheim)
    expect(page.get_by_role("button", name="Uitloggen")).to_be_visible()

    page.get_by_role("button", name="Uitloggen").click()
    page.goto(base)
    expect(page).to_have_url(f"{base}/inloggen")


def test_gebruikte_link_toont_een_melding(live, page):
    app, _ = live
    link = nodig_uit(app, "Bram")
    stel_in(page, link, "Bram")
    page.get_by_role("button", name="Uitloggen").click()

    page.goto(link)

    expect(page.get_by_role("alert")).to_contain_text("ongeldig, verlopen of al gebruikt")


def test_ongelijke_wachtwoorden_geven_uitleg_bij_het_veld(live, page):
    app, _ = live
    page.goto(nodig_uit(app, "Wies"))
    page.get_by_label("Wachtwoord (12 tot 128 tekens)").fill(WACHTWOORD)
    page.get_by_label("Wachtwoord nog een keer").fill(WACHTWOORD + "x")
    page.get_by_label("Code van zes cijfers uit de app").fill("123456")

    page.get_by_role("button", name="Account instellen").click()

    expect(page.get_by_text("De twee wachtwoorden zijn niet gelijk.")).to_be_visible()
    expect(page.get_by_label("Wachtwoord nog een keer")).to_have_attribute("aria-invalid", "true")


def test_blokkade_na_vijf_pogingen(live, page):
    app, base = live
    geheim = stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("button", name="Uitloggen").click()

    for _ in range(5):
        log_in(page, base, "Bram", geheim, code="000000")
        expect(page.get_by_role("alert")).to_contain_text("Inloggen is mislukt")

    log_in(page, base, "Bram", geheim)  # juist wachtwoord en juiste code

    expect(page.get_by_role("alert")).to_contain_text("Na vijf fouten is inloggen 15 minuten")
    expect(page.get_by_role("button", name="Uitloggen")).to_have_count(0)
