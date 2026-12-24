"""Passkeys in een echte browser met de virtuele authenticator van Chromium (M1-06, ADR-001):
instellen bij de uitnodiging, inloggen met één knop, de route uit het issue en user verification uit.
"""

from playwright.sync_api import expect

from tests.e2e.hulp import nodig_uit, stel_in, voeg_authenticator_toe


def uitloggen(page):
    page.get_by_role("button", name="Uitloggen").click()
    expect(page.get_by_role("heading", name="Inloggen", exact=True)).to_be_visible()


def inloggen_met_passkey(page, base):
    page.goto(f"{base}/inloggen")
    page.get_by_role("button", name="Inloggen met passkey").click()


def test_passkey_bij_de_uitnodiging_en_inloggen_met_een_knop(live, page, authenticator):
    app, base = live
    page.goto(nodig_uit(app, "Bram"))

    page.get_by_role("button", name="Passkey instellen").click()

    expect(page.get_by_role("button", name="Uitloggen")).to_be_visible()
    expect(page.get_by_text("Bram", exact=True)).to_be_visible()
    uitloggen(page)
    inloggen_met_passkey(page, base)  # geen naam, geen wachtwoord, geen code
    expect(page.get_by_role("button", name="Uitloggen")).to_be_visible()


def test_route_uit_het_issue_passkey_toevoegen_inloggen_en_wachtwoord_intrekken(
    live, page, authenticator
):
    app, base = live
    stel_in(page, nodig_uit(app, "Kees"), "Kees")  # wachtwoord met authenticator-app

    page.get_by_role("link", name="Kees", exact=True).click()
    expect(page.get_by_role("heading", name="Profiel van Kees")).to_be_visible()
    page.get_by_role("button", name="Passkey toevoegen").click()
    expect(page.get_by_text("De passkey is toegevoegd.")).to_be_visible()
    expect(page.get_by_text("Passkey 1", exact=True)).to_be_visible()

    uitloggen(page)
    inloggen_met_passkey(page, base)
    expect(page.get_by_role("button", name="Uitloggen")).to_be_visible()
    page.get_by_role("link", name="Kees", exact=True).click()
    page.get_by_role("button", name="Wachtwoord intrekken").click()

    expect(page.get_by_text("De inlogmethode is ingetrokken.")).to_be_visible()
    expect(page.get_by_role("button", name="Wachtwoord intrekken")).to_have_count(0)
    expect(
        page.get_by_role("heading", name="Wachtwoord met authenticator-app toevoegen")
    ).to_be_visible()
    # De enige overgebleven methode kan niet meer weg: geen knop.
    expect(page.get_by_role("button", name="Passkey 1 intrekken")).to_have_count(0)
    expect(page.get_by_text("Dit is je enige inlogmethode")).to_be_visible()


def test_een_tweede_passkey_en_intrekken_laat_de_eigen_sessie_staan(live, page, authenticator):
    app, base = live
    page.goto(nodig_uit(app, "Wies"))
    page.get_by_role("button", name="Passkey instellen").click()
    expect(page.get_by_role("button", name="Uitloggen")).to_be_visible()
    page.get_by_role("link", name="Wies", exact=True).click()
    page.get_by_role("button", name="Passkey toevoegen").click()
    # Dezelfde authenticator kan zich niet twee keer registreren (exclude_credentials).
    expect(page.get_by_role("alert")).to_contain_text("already registered")
    cdp, id_ = authenticator
    cdp.send("WebAuthn.removeVirtualAuthenticator", {"authenticatorId": id_})
    voeg_authenticator_toe(cdp)  # een tweede apparaat
    page.get_by_role("button", name="Passkey toevoegen").click()
    expect(page.get_by_text("Passkey 2", exact=True)).to_be_visible()

    page.get_by_role("button", name="Passkey 1 intrekken").click()

    expect(page.get_by_text("De inlogmethode is ingetrokken.")).to_be_visible()
    expect(page.get_by_text("Passkey 1", exact=True)).to_have_count(0)
    page.goto(base)  # de eigen sessie blijft geldig
    expect(page.get_by_role("button", name="Uitloggen")).to_be_visible()


def test_zonder_user_verification_wordt_registreren_en_inloggen_geweigerd(
    live, page, authenticator
):
    app, base = live
    cdp, id_ = authenticator
    link = nodig_uit(app, "Bram")
    cdp.send("WebAuthn.setUserVerified", {"authenticatorId": id_, "isUserVerified": False})
    page.goto(link)

    page.get_by_role("button", name="Passkey instellen").click()

    expect(page.get_by_role("alert")).to_contain_text("Afgebroken of niet toegestaan")
    expect(page.get_by_role("button", name="Uitloggen")).to_have_count(0)
    # De link is niet verbruikt: met user verification aan lukt het alsnog.
    cdp.send("WebAuthn.setUserVerified", {"authenticatorId": id_, "isUserVerified": True})
    page.get_by_role("button", name="Passkey instellen").click()
    expect(page.get_by_role("button", name="Uitloggen")).to_be_visible()
    uitloggen(page)

    cdp.send("WebAuthn.setUserVerified", {"authenticatorId": id_, "isUserVerified": False})
    inloggen_met_passkey(page, base)

    expect(page.get_by_role("alert")).to_contain_text("Afgebroken of niet toegestaan")
    expect(page.get_by_role("button", name="Uitloggen")).to_have_count(0)


def test_zonder_script_blijft_wachtwoord_met_code_werken(live, browser):
    app, base = live
    link = nodig_uit(app, "Bram")
    context = browser.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(link)

    expect(page.get_by_role("button", name="Passkey instellen")).to_have_count(
        0
    )  # blok blijft verborgen
    expect(page.get_by_role("button", name="Account instellen")).to_be_visible()
    page.goto(f"{base}/inloggen")
    expect(page.get_by_role("button", name="Inloggen met passkey")).to_have_count(0)
    expect(page.get_by_role("button", name="Inloggen", exact=True)).to_be_visible()
    context.close()
