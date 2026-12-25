"""Vaste activiteiten in een echte browser (M2-07, ADR-015, ADR-016): Wies legt een vaste activiteit vast
en ziet de komende ideeën, een reeks zonder aantal geeft een melding bij het veld, en een vaste
activiteit waar een andere vanaf rekent kan niet weg. Alle namen zijn verzonnen.
"""

from datetime import date

from playwright.sync_api import expect

from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm


def vul_in(page, naam, commissie, vorm):
    page.get_by_label("Naam", exact=True).fill(naam)
    page.get_by_label("Commissie", exact=True).fill(commissie)
    page.get_by_label("Soort", exact=True).select_option("overig")
    page.get_by_label("Vorm", exact=True).select_option(vorm)


def test_wies_legt_een_vaste_activiteit_vast_en_een_reeks_zonder_aantal_wordt_geweigerd(
    live, page, browser
):
    app, _ = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies_link = nodig_uit_in_scherm(page, "Wies", "bewerker")
    wies = browser.new_context().new_page()
    stel_in(wies, wies_link, "Wies")

    # Happy flow: de derde dinsdag van maart, met de komende ideeën ter controle.
    wies.get_by_role("navigation", name="Planning").get_by_role(
        "link", name="Vaste activiteiten"
    ).click()
    expect(wies.get_by_role("heading", name="Vaste activiteiten", exact=True)).to_be_visible()
    vul_in(wies, "Proefles vlakwater", "Opleidingen", "maanddag")
    wies.get_by_label("Maand", exact=True).select_option("3")
    wies.get_by_label("Weekdag", exact=True).select_option("1")
    wies.get_by_label("Welke keer in de maand").select_option("3")
    wies.get_by_label("Begintijd").fill("10:00")
    wies.get_by_label("Eindtijd").fill("12:00")
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.get_by_text("De vaste activiteit is toegevoegd.")).to_be_visible()
    expect(wies.get_by_role("heading", name="Komende ideeën")).to_be_visible()
    ideeen = wies.locator("table tbody tr")
    expect(ideeen.first).to_contain_text("Idee")  # de datum hangt van vandaag af, het bestaan niet
    assert ideeen.count() >= 1

    # Unhappy flow: een reeks zonder aantal en stap geeft de uitleg bij het veld en bewaart niets.
    wies.get_by_role("link", name="Terug naar de lijst").click()
    vul_in(wies, "Zondagtocht", "Tochten", "reeks")
    wies.get_by_label("Maand", exact=True).select_option("1")
    wies.get_by_label("Weekdag", exact=True).select_option("6")
    wies.get_by_label("Welke keer in de maand").select_option("-1")
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.locator("#nieuw-aantal-fout")).to_have_text("Vul dit veld in voor de vorm reeks.")
    expect(wies.get_by_label("Aantal keer")).to_have_attribute("aria-invalid", "true")
    expect(wies.get_by_label("Naam", exact=True)).to_have_value(
        "Zondagtocht"
    )  # invoer blijft staan
    expect(wies.get_by_role("cell", name="Zondagtocht", exact=True)).to_have_count(0)

    # Relatief vanaf het begin van de zomertijd: zonder basis volgt de uitleg bij het veld, met basis
    # staat elk idee op de zaterdag van 24 tot en met 30 maart (de zaterdag voor de laatste zondag).
    vul_in(wies, "Zaterdag voor de zomertijd", "Bestuur", "relatief")
    wies.get_by_label("Weekdag", exact=True).select_option(
        ""
    )  # de mislukte reeks liet zondag staan
    wies.get_by_label("Dagen erna").fill("-1")
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.locator("#nieuw-basis_id-fout")).to_have_text(
        "Kies het begin van de zomertijd of wintertijd, of een bestaande vaste activiteit."
    )
    expect(wies.get_by_label("Rekent vanaf")).to_have_attribute("aria-invalid", "true")
    wies.get_by_label("Rekent vanaf").select_option(label="Begin zomertijd")
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.get_by_text("De vaste activiteit is toegevoegd.")).to_be_visible()
    expect(wies.get_by_label("Rekent vanaf")).to_have_value("zomertijd")
    datums = wies.locator("table tbody tr td:first-child").all_inner_texts()
    assert datums
    for tekst in datums:
        dag, maand, jaar = (int(x) for x in tekst.split("-"))
        assert (maand, 24 <= dag <= 30, date(jaar, maand, dag).weekday()) == (3, True, 5), tekst
    wies.get_by_role("link", name="Terug naar de lijst").click()
    rij = wies.locator(
        "tr", has=wies.get_by_role("cell", name="Zaterdag voor de zomertijd", exact=True)
    )
    rij.locator("summary").click()
    rij.get_by_role("button", name="Zaterdag voor de zomertijd verwijderen").click()
    expect(wies.get_by_text("De vaste activiteit is verwijderd.")).to_be_visible()

    # Een andere vaste activiteit rekent vanaf de eerste: die kan dan niet weg.
    vul_in(wies, "Cursus na de proefles", "Opleidingen", "relatief")
    wies.get_by_label("Rekent vanaf").select_option(label="Proefles vlakwater")
    wies.get_by_label("Dagen erna").fill("7")
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.get_by_text("De vaste activiteit is toegevoegd.")).to_be_visible()
    wies.get_by_role("link", name="Terug naar de lijst").click()
    eerste = wies.locator("tr", has=wies.get_by_role("cell", name="Proefles vlakwater", exact=True))
    eerste.locator("summary").click()
    eerste.get_by_role("button", name="Proefles vlakwater verwijderen").click()
    expect(wies.get_by_role("alert")).to_contain_text(
        "Proefles vlakwater kan niet weg: Cursus na de proefles rekent vanaf deze activiteit."
    )
    expect(wies.get_by_role("cell", name="Proefles vlakwater", exact=True)).to_have_count(1)

    # Eerst de cursus weg, dan de proefles.
    for naam in ("Cursus na de proefles", "Proefles vlakwater"):
        rij = wies.locator("tr", has=wies.get_by_role("cell", name=naam, exact=True))
        rij.locator("summary").click()
        rij.get_by_role("button", name=f"{naam} verwijderen").click()
        expect(wies.get_by_text("De vaste activiteit is verwijderd.")).to_be_visible()
    expect(wies.get_by_text("Er zijn nog geen vaste activiteiten.")).to_be_visible()
