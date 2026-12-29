"""De navigatie op een smal scherm en de kleur van links (#110, #116): geen horizontale scroll op 360 px, voor elke rol,
en links halen hun kleur uit de tokens. Alle namen zijn verzonnen.
"""

import pytest
from playwright.sync_api import expect

from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm

ACCENT = "rgb(33, 83, 135)"  # --accent, #215387 in app/static/ds/tokens/dajaks.css
SMAL = {"width": 360, "height": 800}


@pytest.mark.parametrize("rol", ["beheerder", "bewerker", "kijker"])
def test_navigatie_past_op_360_px_voor_elke_rol(live, page, browser, rol):
    app, basis = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    if rol == "beheerder":
        pagina = page
    else:
        page.get_by_role("link", name="Accounts").click()
        pagina = browser.new_context().new_page()
        stel_in(pagina, nodig_uit_in_scherm(page, "Kees", rol), "Kees")
    pagina.set_viewport_size(SMAL)
    for pad in ("/", "/kalender", "/mogelijkheden"):
        pagina.goto(basis + pad)
        assert pagina.evaluate("document.documentElement.scrollWidth") <= 360, (rol, pad)
        for link in pagina.locator("header a").all():
            box = link.bounding_box()
            assert box["x"] >= 0 and box["x"] + box["width"] <= 360, (rol, link.inner_text())
    # Links hebben de kleur uit de tokens, niet die van de browser.
    expect(pagina.locator("header").get_by_role("link", name="Kalender", exact=True)).to_have_css(
        "color", ACCENT
    )


@pytest.mark.parametrize(
    ("selector", "staat"),
    [
        (".ds-btn--primary", ["visited"]),
        (".dj-skip", ["focus", "focus-visible", "visited", "hover"]),
    ],
)
def test_een_link_met_een_eigen_klasse_houdt_zijn_kleur(live, page, selector, staat):
    """Links met een klasse uit ds/dj houden hun eigen kleur, ook bezocht of bij hover (#116).

    Headless Chromium houdt geen geschiedenis bij en getComputedStyle verbergt :visited; daarom forceert de test de
    pseudoklassen via CDP en vergelijkt hij de pixels met alleen de staat die de link zichtbaar maakt.
    """
    app, basis = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.goto(basis + "/kalender")
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    wortel = cdp.send("DOM.getDocument")["root"]["nodeId"]
    knoop = cdp.send("DOM.querySelector", {"nodeId": wortel, "selector": selector})["nodeId"]

    def forceer(klassen):
        cdp.send("CSS.forcePseudoState", {"nodeId": knoop, "forcedPseudoClasses": klassen})

    rust = [k for k in staat if k.startswith("focus")]
    forceer(rust)
    voor = page.locator(selector).screenshot()
    forceer(staat)
    assert page.locator(selector).screenshot() == voor


def test_tekst_buiten_de_componenten_gebruikt_de_letters_van_de_huisstijl(live, page):
    """Navigatie en losse koppen erven PT Sans en Rubik uit de tokens, niet de browserletter (#150)."""
    app, basis = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.goto(basis + "/status")
    familie = "el => getComputedStyle(el).fontFamily"
    link = page.locator("header").get_by_role("link", name="Kalender", exact=True)
    assert link.evaluate(familie).startswith('"PT Sans"')
    kop = page.get_by_role("heading", name="Robottokens", exact=True)
    assert kop.evaluate(familie).startswith("Rubik")
    page.goto(basis + "/tokens")
    code = page.locator("code").first  # #154: de monospace-token, ook in grootte
    assert code.evaluate(familie).startswith("ui-monospace")
    assert code.evaluate("el => getComputedStyle(el).fontSize") == "14px"
