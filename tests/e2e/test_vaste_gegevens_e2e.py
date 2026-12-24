"""Vaste gegevens in een echte browser (M2-06, ADR-015, ADR-016): Wies voegt een vakantie toe, een
evenement met `van` na `tot` geeft een melding bij het veld, en de wekelijkse tochten zijn dicht voor
haar en open voor Bram. Alle namen zijn verzonnen.
"""

from playwright.sync_api import expect

from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm


def naar(page, onderdeel):
    """Opent een lijst via het menu bovenaan."""
    page.get_by_role("navigation", name="Vaste gegevens").get_by_role(
        "link", name=onderdeel
    ).click()
    expect(page.get_by_role("heading", name=onderdeel, exact=True)).to_be_visible()


def test_wies_voegt_een_vakantie_toe_en_een_evenement_met_van_na_tot_wordt_geweigerd(
    live, page, browser
):
    app, base = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies_link = nodig_uit_in_scherm(page, "Wies", "bewerker")
    wies = browser.new_context().new_page()
    stel_in(wies, wies_link, "Wies")

    # Happy flow: een vakantie toevoegen.
    naar(wies, "Vakanties")
    wies.get_by_label("Naam", exact=True).fill("Testvakantie")
    wies.get_by_label("Van", exact=True).fill("2027-07-03")
    wies.get_by_label("Tot en met", exact=True).fill("2027-07-11")
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.get_by_text("De vakantie is toegevoegd.")).to_be_visible()
    rij = wies.locator("tr", has=wies.get_by_role("cell", name="Testvakantie"))
    expect(rij).to_contain_text("03-07-2027")
    expect(rij).to_contain_text("11-07-2027")
    expect(rij).to_contain_text("Hand")

    # Unhappy flow: een evenement met van na tot geeft de uitleg bij het veld.
    naar(wies, "Evenementen")
    wies.get_by_label("Naam", exact=True).fill("Teststadsfeest")
    wies.get_by_label("Van", exact=True).fill("2027-09-05")
    wies.get_by_label("Tot en met", exact=True).fill("2027-09-04")
    wies.get_by_label("Zeker of geschat").select_option("zeker")
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.locator("#nieuw-tot-fout")).to_have_text("De einddatum ligt voor de begindatum.")
    expect(wies.get_by_label("Tot en met", exact=True)).to_have_attribute("aria-invalid", "true")
    expect(wies.get_by_label("Tot en met", exact=True)).to_have_value("2027-09-04")
    expect(wies.get_by_text("Teststadsfeest", exact=True)).to_have_count(0)  # niets opgeslagen

    # Wies mag de wekelijkse tochten niet openen en ziet er geen link naar.
    expect(wies.get_by_role("link", name="Tochten")).to_have_count(0)
    antwoord = wies.goto(f"{base}/wekelijkse-tochten")
    assert antwoord.status == 403
    expect(wies.get_by_text("Je hebt hier geen rechten voor.")).to_be_visible()

    # Bram stelt wel een tocht in.
    page.get_by_role("link", name="Tochten").click()
    page.get_by_label("Naam", exact=True).fill("Testtocht")
    page.get_by_label("Weekdag").select_option("6")
    page.get_by_label("Begin").fill("09:30")
    page.get_by_label("Eind").fill("12:00")
    page.get_by_label("Periode").select_option("zomertijd")
    page.get_by_role("button", name="Toevoegen").click()
    expect(page.get_by_text("De wekelijkse tocht is toegevoegd.")).to_be_visible()
    expect(page.locator("tr", has=page.get_by_role("cell", name="Testtocht"))).to_contain_text(
        "Alleen in de zomertijd"
    )
