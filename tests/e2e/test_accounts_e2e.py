"""Accounts beheren in een echte browser (M1-05, ADR-001): uitnodigen, rol wijzigen, blokkeren,
herstellen en daarna opnieuw instellen. Wies zit in een tweede browsercontext, zoals in de route
van het issue.
"""

import re

from playwright.sync_api import expect

from tests.e2e.hulp import nodig_uit, stel_in


def rij(page, naam):
    return page.locator("tr", has=page.get_by_role("rowheader", name=naam))


def nodig_uit_in_scherm(page, naam, rol):
    page.get_by_label("Naam", exact=True).fill(naam)
    page.get_by_label("Rol", exact=True).select_option(rol)
    page.get_by_role("button", name="Uitnodigen", exact=True).click()
    expect(page.get_by_role("heading", name=f"Uitnodiging voor {naam}")).to_be_visible()
    link = page.locator("#link").inner_text()
    page.get_by_role("link", name="Terug naar de accounts").click()
    return link


def test_uitnodigen_rol_wijzigen_blokkeren_en_herstellen(live, page, browser):
    app, base = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    expect(page.get_by_role("heading", name="Accounts", exact=True)).to_be_visible()

    wies_link = nodig_uit_in_scherm(page, "Wies", "bewerker")
    nodig_uit_in_scherm(page, "Kees", "kijker")
    expect(rij(page, "Kees")).to_contain_text("Wacht op instellen")

    # Kees wordt bewerker.
    rij(page, "Kees").get_by_label("Rol van Kees").select_option("bewerker")
    rij(page, "Kees").get_by_role("button", name="Rol wijzigen").click()
    expect(page.get_by_text("De rol is gewijzigd.")).to_be_visible()
    expect(rij(page, "Kees")).to_contain_text("Bewerker")

    # Wies stelt haar account in, in een tweede browser, en is ingelogd.
    wies = browser.new_context().new_page()
    stel_in(wies, wies_link, "Wies")

    # Bram blokkeert haar: haar lopende sessie eindigt.
    rij(page, "Wies").get_by_role("button", name="Blokkeren").click()
    expect(rij(page, "Wies")).to_contain_text("Geblokkeerd")
    wies.goto(base)
    expect(wies).to_have_url(f"{base}/inloggen")

    # Deblokkeren en herstellen: een nieuwe link, en Wies stelt haar account opnieuw in.
    rij(page, "Wies").get_by_role("button", name="Deblokkeren").click()
    rij(page, "Wies").get_by_text("Herstellen", exact=True).click()
    rij(page, "Wies").get_by_role("button", name="Herstellink maken voor Wies").click()
    expect(page.get_by_role("heading", name="Herstellink voor Wies")).to_be_visible()
    herstel_link = page.locator("#link").inner_text()
    assert re.search(r"/uitnodiging/\S+", herstel_link)
    stel_in(wies, herstel_link, "Wies")
