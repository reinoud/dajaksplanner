"""Klaar voor de site in een echte browser (M4-06, #164): Bram kiest een cursus en een thema-avond, opent een
mislukte opdracht opnieuw, zet een concept terug op klaar en vraagt een lezing aan; met de knop uit is de knop weg
en krijgt Wies 403. Alle namen zijn verzonnen.
"""

import re

from playwright.sync_api import expect
from sqlalchemy import create_engine, text

from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm

ACTIVITEIT = (
    "INSERT INTO activiteit (jaar, naam, commissie, soort, status, datum, einddatum, begin, eind, variant) "
    "VALUES (2027, :naam, 'Testcommissie', :soort, 'klaar', :datum, :datum, :begin, :eind, :variant)"
)


def zet_klaar(db_url):
    engine = create_engine(db_url)
    with engine.begin() as c:
        c.execute(
            text(ACTIVITEIT),
            {"naam": "Kennismakingscursus", "soort": "cursus_beginners", "datum": "2027-02-06",
             "begin": "09:00", "eind": "12:00", "variant": "zaterdag"},
        )  # fmt: skip
        c.execute(
            text(ACTIVITEIT),
            {"naam": "Thema-avond veiligheid", "soort": "thema_avond", "datum": "2027-03-10",
             "begin": "19:30", "eind": "21:30", "variant": None},
        )  # fmt: skip
    engine.dispose()


def rij(page, naam):
    return page.locator("tr", has=page.get_by_role("rowheader", name=naam))


def test_bram_kiest_opent_opnieuw_zet_terug_en_vraagt_een_lezing_aan(
    live, page, browser, gemigreerde_db
):
    app, base = live
    app.config["CONCEPTEN_INGESCHAKELD"] = "aan"
    zet_klaar(gemigreerde_db)
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies = browser.new_context().new_page()
    stel_in(wies, nodig_uit_in_scherm(page, "Wies", "bewerker"), "Wies")

    # Unhappy flow 1: zonder keuze komt er een uitleg en geen opdracht.
    page.get_by_role("link", name="Klaar voor de site").click()
    expect(page.get_by_role("heading", name="Klaar voor de site", exact=True)).to_be_visible()
    expect(rij(page, "Kennismakingscursus")).to_contain_text("4")
    expect(rij(page, "Thema-avond veiligheid")).to_contain_text("1")
    page.get_by_role("button", name="Zet de gekozen activiteiten klaar als concept").click()
    expect(page.get_by_role("alert")).to_contain_text("Kies minstens één activiteit")
    expect(page.get_by_text("Open, de container pakt haar op")).to_have_count(0)

    # Happy flow 1: beide kiezen geeft vijf opdrachten met een kenmerk en de status concept.
    page.get_by_label("Kies Kennismakingscursus").check()
    page.get_by_label("Kies Thema-avond veiligheid").check()
    page.get_by_role("button", name="Zet de gekozen activiteiten klaar als concept").click()
    expect(page.get_by_text("2 activiteit(en) klaargezet: 5 nieuwe")).to_be_visible()
    expect(page.get_by_text("Open, de container pakt haar op")).to_have_count(5)
    kenmerken = page.locator("td code").all_inner_texts()
    assert len(kenmerken) == 5 and all(re.fullmatch(r"[0-9a-f]{16}", k) for k in kenmerken)
    expect(page.get_by_text("Er zijn geen activiteiten met status klaar.")).to_be_visible()

    # Een mislukte opdracht gaat opnieuw open, met hetzelfde kenmerk.
    engine = create_engine(gemigreerde_db)
    with engine.begin() as c:
        c.execute(
            text("UPDATE opdracht SET uitkomst = 'mislukt', reden = 'site_geweigerd' WHERE les = 0")
        )
    page.reload()
    avond = rij(page, "Thema-avond veiligheid")
    expect(avond).to_contain_text("Mislukt: de site weigerde de inlog of het recht")
    kenmerk = avond.locator("code").inner_text()
    avond.get_by_role("button", name="Opnieuw openen").click()
    expect(page.get_by_text("De opdracht staat weer open, met hetzelfde kenmerk.")).to_be_visible()
    expect(rij(page, "Thema-avond veiligheid")).to_contain_text("Open, de container pakt haar op")
    assert rij(page, "Thema-avond veiligheid").locator("code").inner_text() == kenmerk

    # De container zette het concept klaar (gelukt); het blijft liggen.
    with engine.begin() as c:
        c.execute(text("UPDATE opdracht SET uitkomst = 'gelukt', wp_id = 5 WHERE les = 0"))

    # Happy flow 2: een concept dat blijft liggen gaat met de hand terug op klaar en opnieuw met hetzelfde kenmerk.
    page.get_by_role("link", name="Thema-avond veiligheid").click()
    expect(page.get_by_role("heading", name="Terug op klaar")).to_be_visible()
    page.get_by_role("button", name="Zet terug op klaar").click()
    expect(page.get_by_text("De activiteit staat weer op klaar.")).to_be_visible()
    expect(page.get_by_role("button", name="Zet terug op klaar")).to_have_count(0)
    expect(page.get_by_role("button", name="Terug naar idee")).to_have_count(
        0
    )  # WordPress is leidend
    page.get_by_role("link", name="Klaar voor de site").click()
    expect(rij(page, "Thema-avond veiligheid")).to_contain_text("opnieuw sturen, zelfde kenmerk")
    page.get_by_label("Kies Thema-avond veiligheid").check()
    page.get_by_role("button", name="Zet de gekozen activiteiten klaar als concept").click()
    expect(page.get_by_text("1 activiteit(en) klaargezet: 0 nieuwe en 1 heropende")).to_be_visible()
    assert rij(page, "Thema-avond veiligheid").locator("code").inner_text() == kenmerk

    # Een lezing aanvragen kan één keer tegelijk.
    page.get_by_role("button", name="Lees de site nu").click()
    expect(page.get_by_text("De lezing is aangevraagd.")).to_be_visible()
    page.get_by_role("button", name="Lees de site nu").click()
    expect(page.get_by_text("Er staat al een leesverzoek klaar.")).to_be_visible()

    # Unhappy flow 2: Wies (bewerker) krijgt 403 op de pagina en de knop is weg uit haar menu.
    assert wies.goto(f"{base}/klaar-voor-de-site").status == 403
    expect(wies.get_by_text("Je hebt hier geen rechten voor.")).to_be_visible()
    wies.goto(f"{base}/")
    expect(wies.get_by_role("link", name="Klaar voor de site")).to_have_count(0)

    # Unhappy flow 3: met de knop uit is de knop weg en blijft de lijst te lezen.
    app.config["CONCEPTEN_INGESCHAKELD"] = "uit"
    page.goto(f"{base}/klaar-voor-de-site")
    expect(page.get_by_text("Concepten klaarzetten staat uit")).to_be_visible()
    expect(
        page.get_by_role("button", name="Zet de gekozen activiteiten klaar als concept")
    ).to_have_count(0)
    expect(page.get_by_role("button", name="Lees de site nu")).to_be_visible()
    engine.dispose()
