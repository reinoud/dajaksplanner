"""Keuzes voor WordPress in een echte browser (M4-04, #162): Wies kiest bij een vaste activiteit en bij een
activiteit categorieën, tags, locatie en organisator, een keuze buiten de lijst wordt geweigerd, een activiteit
vanaf klaar is alleen te lezen en Kees krijgt 403. Alle namen zijn verzonnen.
"""

from playwright.sync_api import expect
from sqlalchemy import create_engine, text

from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm

KEUZES = (
    ("categorie", 31, "testcategorie"),
    ("categorie", 32, "Opleidingen"),
    ("tag", 41, "testtag"),
    ("locatie", 11, "Testlocatie"),
    ("organisator", 21, "Testorganisator A"),
)


def zet_keuzelijsten(db_url):
    engine = create_engine(db_url)
    with engine.begin() as c:
        for soort, wp_id, naam in KEUZES:
            c.execute(
                text("INSERT INTO keuze VALUES (:s, :w, :n)"), {"s": soort, "w": wp_id, "n": naam}
            )
    engine.dispose()


def kies_voor_wordpress(page):
    page.get_by_label("Tags").select_option("41")
    page.get_by_label("Locatie").select_option(label="Testlocatie")
    page.get_by_label("Organisator").select_option(label="Testorganisator A")


def test_wies_kiest_keuzes_voor_wordpress_een_keuze_buiten_de_lijst_wordt_geweigerd_en_kees_krijgt_403(
    live, page, browser, gemigreerde_db
):
    app, base = live
    zet_keuzelijsten(gemigreerde_db)
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies_link = nodig_uit_in_scherm(page, "Wies", "bewerker")
    kees_link = nodig_uit_in_scherm(page, "Kees", "kijker")
    wies = browser.new_context().new_page()
    stel_in(wies, wies_link, "Wies")
    kees = browser.new_context().new_page()
    stel_in(kees, kees_link, "Kees")

    # Happy flow 1: een cursus krijgt de categorie Opleidingen voorgeselecteerd; de keuzes blijven bewaard.
    wies.goto(f"{base}/vaste-activiteiten")
    categorieen = wies.get_by_label("Categorieën")
    expect(categorieen).to_have_values([])
    wies.get_by_label("Naam", exact=True).fill("Kennismakingscursus")
    wies.get_by_label("Commissie", exact=True).fill("Opleidingen")
    wies.get_by_label("Soort", exact=True).select_option("cursus_beginners")
    expect(categorieen).to_have_values(["32"])
    wies.get_by_label("Variant van de cursus").select_option("zaterdag")
    wies.get_by_label("Vorm", exact=True).select_option("maanddag")
    wies.get_by_label("Maand", exact=True).select_option("3")
    wies.get_by_label("Weekdag", exact=True).select_option("5")
    wies.get_by_label("Welke keer in de maand").select_option("1")
    kies_voor_wordpress(wies)
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.get_by_text("De vaste activiteit is toegevoegd.")).to_be_visible()
    expect(wies.get_by_label("Categorieën")).to_have_values(["32"])
    expect(wies.get_by_label("Tags")).to_have_values(["41"])
    expect(wies.get_by_label("Organisator")).to_have_value("21")

    # Unhappy flow 1: een waarde buiten de lijst (een geknoeid formulier) geeft de uitleg bij het veld.
    wies.get_by_label("Organisator").evaluate(
        "s => { const o = new Option('Onbekend', '999'); s.add(o); s.value = '999'; }"
    )
    wies.get_by_role("button", name="Opslaan").click()
    expect(wies.locator("#wijzig-organisator-fout")).to_have_text("Kies uit de lijst.")
    expect(wies.get_by_label("Organisator")).to_have_attribute("aria-invalid", "true")

    # Happy flow 2: een eigen activiteit met keuzes; vanaf klaar is ze alleen te lezen.
    wies.goto(f"{base}/activiteiten/nieuw")
    # Ook hier krijgt een cursus Opleidingen voorgeselecteerd, maar een gekozen categorie blijft staan.
    wies.get_by_label("Soort", exact=True).select_option("training")
    expect(wies.get_by_label("Categorieën")).to_have_values(["32"])
    wies.goto(f"{base}/activiteiten/nieuw")
    wies.get_by_label("Categorieën").select_option("31")
    wies.get_by_label("Soort", exact=True).select_option("training")
    expect(wies.get_by_label("Categorieën")).to_have_values(["31"])
    wies.goto(f"{base}/activiteiten/nieuw")
    wies.get_by_label("Naam", exact=True).fill("Proefles vlakwater")
    wies.get_by_label("Commissie", exact=True).fill("Opleidingen")
    wies.get_by_label("Soort", exact=True).select_option("overig")
    wies.get_by_label("Datum", exact=True).fill("2027-03-16")
    wies.get_by_label("Categorieën").select_option("31")
    kies_voor_wordpress(wies)
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.get_by_text("De activiteit is toegevoegd.")).to_be_visible()
    activiteit = wies.url
    expect(wies.get_by_label("Categorieën")).to_have_values(["31"])
    wies.get_by_label("Categorieën").select_option(["31", "32"])
    wies.get_by_role("button", name="Opslaan", exact=True).click()
    expect(wies.get_by_text("De activiteit is opgeslagen.")).to_be_visible()
    expect(wies.get_by_label("Categorieën")).to_have_values(
        ["32", "31"]
    )  # in de volgorde van de lijst (op naam)
    wies.get_by_role("button", name="Zet op klaar").click()
    expect(wies.get_by_role("term").filter(has_text="Organisator")).to_be_visible()
    expect(wies.get_by_text("Testorganisator A")).to_be_visible()
    expect(wies.get_by_label("Categorieën")).to_have_count(0)  # alleen te lezen: geen lijst meer

    # Unhappy flow 2: Kees leest de keuzes maar wijzigt niets (403).
    kees.goto(activiteit)
    expect(kees.get_by_text("Testorganisator A")).to_be_visible()
    assert kees.goto(f"{base}/vaste-activiteiten").status == 403
    assert kees.goto(f"{base}/activiteiten/nieuw").status == 403
