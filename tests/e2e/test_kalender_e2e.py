"""De kalender en activiteiten in een echte browser (M2-08, ADR-002, ADR-015, ADR-016): Wies voegt een
activiteit toe, zet haar op klaar en terug, verwijdert haar en leest het planningslog; een cursus op de
verkeerde weekdag geeft een melding bij het veld; Kees leest de kalender maar mag niets wijzigen.
Alle namen zijn verzonnen.
"""

from datetime import date, time, timedelta

from playwright.sync_api import expect

from app.models import WekelijkseTocht, db
from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm


def volgende(weekdag, vanaf):
    """De eerste datum met deze weekdag (0 maandag) op of na `vanaf`."""
    return vanaf + timedelta(days=(weekdag - vanaf.weekday()) % 7)


def test_wies_plant_een_activiteit_en_kees_leest_alleen(live, page, browser):
    app, base = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies_link = nodig_uit_in_scherm(page, "Wies", "bewerker")
    kees_link = nodig_uit_in_scherm(page, "Kees", "kijker")
    wies = browser.new_context().new_page()
    stel_in(wies, wies_link, "Wies")
    kees = browser.new_context().new_page()
    stel_in(kees, kees_link, "Kees")
    zaterdag = volgende(5, date.today() + timedelta(days=45))

    # Unhappy flow: een cursus op een zondag geeft de melding bij het veld en bewaart niets.
    wies.get_by_role("navigation", name="Planning").get_by_role("link", name="Kalender").click()
    expect(wies.get_by_role("heading", name="Kalender", exact=True)).to_be_visible()
    wies.get_by_role("link", name="Activiteit toevoegen").click()
    wies.get_by_label("Naam", exact=True).fill("Kennismakingscursus")
    wies.get_by_label("Commissie", exact=True).fill("Opleidingen")
    wies.get_by_label("Soort", exact=True).select_option("cursus_beginners")
    wies.get_by_label("Variant van de cursus").select_option("zaterdag")
    wies.get_by_label("Datum", exact=True).fill((zaterdag + timedelta(days=1)).isoformat())
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.locator("#nieuw-datum-fout")).to_contain_text(
        "Deze datum is een zondag; de variant zaterdag begint op een zaterdag."
    )
    expect(wies.get_by_label("Datum", exact=True)).to_have_attribute("aria-invalid", "true")
    expect(wies.get_by_label("Naam", exact=True)).to_have_value("Kennismakingscursus")

    # Happy flow: de juiste zaterdag. De kalender toont vier lessen die dezelfde activiteit openen.
    wies.get_by_label("Datum", exact=True).fill(zaterdag.isoformat())
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.get_by_text("De activiteit is toegevoegd.")).to_be_visible()
    expect(wies.get_by_role("heading", name="Kennismakingscursus")).to_be_visible()
    expect(wies.locator("#lessen-kop + ol li")).to_have_count(4)
    wies.get_by_role("link", name="Terug naar de kalender").click()
    lessen = wies.get_by_role("link", name="Kennismakingscursus", exact=False)
    expect(lessen).to_have_count(4)
    expect(lessen.first).to_contain_text("les 1 van 4")
    expect(wies.locator(".pl-status--idee").first).to_have_text("Idee")

    # Klaar zetten: alleen te lezen, daarna terug naar idee.
    lessen.nth(1).click()
    wies.get_by_role("button", name="Zet op klaar").click()
    expect(wies.get_by_text("De activiteit staat nu op klaar.")).to_be_visible()
    expect(wies.get_by_text("Deze activiteit is klaar en alleen te lezen.")).to_be_visible()
    expect(wies.get_by_role("button", name="Opslaan")).to_have_count(0)
    wies.get_by_role("button", name="Terug naar idee").click()
    expect(wies.get_by_text("De activiteit is terug op idee.")).to_be_visible()

    # Wijzigen en verwijderen van de cursus (een eigen activiteit met status idee).
    wies.get_by_label("Niveau", exact=True).select_option("2")
    wies.get_by_role("button", name="Opslaan").click()
    expect(wies.get_by_text("De activiteit is opgeslagen.")).to_be_visible()
    wies.locator("summary", has_text="Verwijderen").click()
    wies.get_by_role("button", name="Kennismakingscursus verwijderen").click()
    expect(wies.get_by_text("De activiteit is verwijderd.")).to_be_visible()
    expect(wies.get_by_role("link", name="Kennismakingscursus")).to_have_count(0)

    # Het planningslog: de regels van de cursus, en het filter van de vaste gegevens toont ze niet.
    wies.get_by_role("link", name="Planningslog").click()
    for actie in ("activiteit.toegevoegd", "activiteit.status_gewijzigd", "activiteit.verwijderd"):
        expect(wies.get_by_role("cell", name=actie, exact=True).first).to_be_visible()
    wies.get_by_role("link", name="Vaste gegevens door bewerkers").click()
    expect(wies.get_by_text("Er zijn geen logregels")).to_be_visible()

    # Kees leest de kalender; wijzigen en het planningslog zijn dicht (403).
    kees.get_by_role("navigation", name="Planning").get_by_role("link", name="Kalender").click()
    expect(kees.get_by_role("heading", name="Kalender", exact=True)).to_be_visible()
    expect(kees.get_by_role("link", name="Activiteit toevoegen")).to_have_count(0)
    expect(kees.get_by_role("link", name="Planningslog")).to_have_count(0)
    assert kees.goto(f"{base}/planningslog").status == 403
    assert kees.goto(f"{base}/activiteiten/nieuw").status == 403


def test_het_raster_is_een_tabel_met_kolomkoppen_vandaag_en_verborgen_tekst(live, page):
    app, base = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    with app.app_context():
        db.session.add(
            WekelijkseTocht(
                naam="Dinsdagtocht", weekdag=1, begin=time(19), eind=time(21), periode="hele_jaar"
            )
        )
        db.session.commit()
    page.goto(f"{base}/kalender")
    expect(page.locator("table.pl-raster")).to_have_count(18)
    expect(page.locator("table.pl-raster").first.locator('th[scope="col"]')).to_have_count(7)
    expect(page.locator('td[aria-current="date"]')).to_have_count(1)
    expect(page.locator("td.pl-dag--tocht").first.locator(".dj-sr-only")).to_contain_text(
        "wekelijkse tocht: Dinsdagtocht, 19:00 tot 21:00"
    )
    # variant F (#84): een tocht is een lichtblauw vlak, de legenda toont de vormen
    kleur = page.locator("td.pl-dag--tocht").first.evaluate(
        "e => getComputedStyle(e).backgroundColor"
    )
    assert kleur == "rgb(207, 227, 247)"
    expect(page.locator(".pl-legenda li")).to_have_count(11)
