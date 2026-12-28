"""Waarschuwingen in een echte browser (M2-09, ADR-016): Wies plant een open dag in een vakantie en ziet
W1 en W6 bij het datumveld, opslaan gaat door; een activiteit zonder botsing heeft geen waarschuwing;
Kees ziet de waarschuwing als tekst in de kalender en op de pagina, zonder formulier. Alle namen zijn
verzonnen; de datums volgen de dag van vandaag.
"""

from datetime import date, timedelta

from playwright.sync_api import expect

from app.models import Vakantie, db
from app.planregels import lange_weekenden
from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm


def rustige_dag(vanaf, vakanties):
    """De eerste dag op of na `vanaf` buiten elke vakantie, elk lang weekend en de week van Kerst."""
    dag = vanaf
    while (
        any(v <= dag <= t for v, t in vakanties)
        or any(p.bevat(dag) for j in (dag.year,) for p in lange_weekenden(j))
        or (dag.month == 12 and dag.day >= 24)
        or (dag.month == 1 and dag.day == 1)
    ):
        dag += timedelta(days=1)
    return dag


def voeg_toe(pagina, naam, soort, dag):
    pagina.get_by_role("link", name="Activiteit toevoegen").click()
    pagina.get_by_label("Naam", exact=True).fill(naam)
    pagina.get_by_label("Commissie", exact=True).fill("Opleidingen")
    pagina.get_by_label("Soort", exact=True).select_option(soort)
    pagina.get_by_label("Datum", exact=True).fill(dag.isoformat())
    pagina.get_by_role("button", name="Toevoegen").click()
    expect(pagina.get_by_text("De activiteit is toegevoegd.")).to_be_visible()


def test_wies_ziet_waarschuwingen_bij_het_datumveld_en_kees_in_de_kalender(live, page, browser):
    app, _ = live
    pauze_dag = date.today() + timedelta(days=60)
    pauze = (pauze_dag - timedelta(days=1), pauze_dag + timedelta(days=1))
    verre = (pauze_dag + timedelta(days=400), pauze_dag + timedelta(days=407))
    with app.app_context():  # de verre vakantie houdt W7 uit de proef
        db.session.add_all(
            [Vakantie(naam="Proefpauze", van=pauze[0], tot=pauze[1]),
             Vakantie(naam="Verre pauze", van=verre[0], tot=verre[1])]
        )  # fmt: skip
        db.session.commit()
    rustig = rustige_dag(pauze_dag + timedelta(days=14), [pauze, verre])

    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies = browser.new_context().new_page()
    stel_in(wies, nodig_uit_in_scherm(page, "Wies", "bewerker"), "Wies")
    kees = browser.new_context().new_page()
    stel_in(kees, nodig_uit_in_scherm(page, "Kees", "kijker"), "Kees")

    # Happy flow: een open dag in een vakantie wordt opgeslagen, met W1 en W6 als tekst bij het veld.
    wies.get_by_role("navigation", name="Planning").get_by_role("link", name="Kalender").click()
    voeg_toe(wies, "Open haven", "open_dag", pauze_dag)
    expect(wies.get_by_role("heading", name="Open haven")).to_be_visible()
    veld = wies.locator("#wijzig-datum-waarschuwing")
    expect(veld).to_contain_text("Waarschuwing W1")
    expect(veld).to_contain_text("Waarschuwing W6")
    expect(veld).to_contain_text("de vakantie Proefpauze")

    # Unhappy flow: een datum zonder botsing geeft geen waarschuwing; opslaan werkt hier ook.
    wies.get_by_role("link", name="Terug naar de kalender").click()
    voeg_toe(wies, "Rustige proef", "overig", rustig)
    expect(wies.get_by_role("heading", name="Rustige proef")).to_be_visible()
    expect(
        wies.locator("#wijzig-datum-waarschuwing")
    ).to_be_empty()  # het veld staat er voor het script (M3-08)
    expect(wies.get_by_text("Waarschuwing")).to_have_count(0)

    # Kees leest de waarschuwing in de kalender en op de pagina, als tekst, zonder formulier.
    kees.get_by_role("navigation", name="Planning").get_by_role("link", name="Kalender").click()
    botsend = kees.locator("li.pl-kal__regel", has=kees.get_by_role("link", name="Open haven"))
    expect(botsend).to_contain_text("Waarschuwing W1")
    expect(botsend).to_contain_text("Waarschuwing W6")
    rustig_regel = kees.locator(
        "li.pl-kal__regel", has=kees.get_by_role("link", name="Rustige proef")
    )
    expect(rustig_regel).not_to_contain_text("Waarschuwing W1")
    expect(rustig_regel).not_to_contain_text("Waarschuwing W6")
    botsend.get_by_role("link", name="Open haven").click()
    expect(kees.get_by_text("Waarschuwing W1")).to_be_visible()
    expect(kees.get_by_role("button", name="Opslaan")).to_have_count(0)
