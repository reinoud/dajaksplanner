"""Andere datum in een echte browser (M3-06, ADR-016): Wies kiest een voorstel en schuift de tocht mee die
van de activiteit afhangt; bij te weinig kandidaten staat er wat er is met uitleg; Kees heeft geen knop en
krijgt 403. Alle namen zijn verzonnen; de datums volgen de dag van vandaag.
"""

import re
from datetime import date, timedelta

from playwright.sync_api import expect
from sqlalchemy import select

from app.domein import accounts, ideeen
from app.models import Activiteit, Vakantie, VasteActiviteit, db
from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm
from tests.e2e.test_waarschuwingen_e2e import rustige_dag, voeg_toe

MAANDEN = {"jan": 1, "feb": 2, "maa": 3, "apr": 4, "mei": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "okt": 10, "nov": 11, "dec": 12}  # fmt: skip


def lees_datum(tekst):
    """'za 3 apr 2027' wordt een datum."""
    _, dag, maand, jaar = tekst.split()
    return date(int(jaar), MAANDEN[maand], int(dag))


def zet_ketting_klaar(app, vandaag):
    """X (tweede dinsdag van een maand over ongeveer 40 dagen) en Y (X plus 3 dagen). Geeft het id van X' idee."""
    with app.app_context():
        maand = (vandaag + timedelta(40)).month
        x = VasteActiviteit(naam="Proefles vlakwater", commissie="Opleidingen", soort="overig",
                            vorm="maanddag", maand=maand, weekdag=1, n=2)  # fmt: skip
        db.session.add(x)
        db.session.flush()
        db.session.add(VasteActiviteit(naam="Proeftocht", commissie="Tochten", soort="overig",
                                       vorm="relatief", basis_id=x.id, verschil=3))  # fmt: skip
        db.session.commit()
        ideeen.vul_aan(accounts.nu())
        db.session.commit()
        return db.session.scalars(
            select(Activiteit.id)
            .where(Activiteit.naam == "Proefles vlakwater")
            .order_by(Activiteit.datum)
        ).first()


def datum_van(app, naam, jaar):
    with app.app_context():
        return db.session.scalars(
            select(Activiteit.datum).where(Activiteit.naam == naam, Activiteit.jaar == jaar)
        ).one()


def test_wies_kiest_een_voorstel_en_schuift_mee_en_kees_heeft_geen_knop(live, page, browser):
    app, basis = live
    vandaag = date.today()
    x_id = zet_ketting_klaar(app, vandaag)
    with app.app_context():
        oud_x = db.session.get(Activiteit, x_id)
        jaar, oud_x = oud_x.jaar, oud_x.datum
        db.session.add(
            Vakantie(naam="Verre pauze", van=vandaag + timedelta(900), tot=vandaag + timedelta(907))
        )
        db.session.commit()
    oud_y = datum_van(app, "Proeftocht", jaar)

    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies = browser.new_context().new_page()
    stel_in(wies, nodig_uit_in_scherm(page, "Wies", "bewerker"), "Wies")
    kees = browser.new_context().new_page()
    stel_in(kees, nodig_uit_in_scherm(page, "Kees", "kijker"), "Kees")

    # Happy flow: Andere datum, een voorstel kiezen met het vinkje aan; de tocht schuift evenveel dagen mee.
    wies.goto(f"{basis}/activiteiten/{x_id}")
    wies.get_by_role("link", name="Andere datum").click()
    expect(wies.get_by_role("heading", name="Andere datum voor Proefles vlakwater")).to_be_visible()
    voorstel = wies.locator("ol.pl-voorstellen > li").first
    nieuw_x = lees_datum(voorstel.locator("strong").inner_text())
    expect(voorstel).to_contain_text("geen botsing")
    expect(
        voorstel.get_by_label("Schuif de ideeën mee die van deze activiteit afhangen")
    ).not_to_be_checked()
    expect(voorstel).to_contain_text("Proeftocht")
    voorstel.get_by_label("Schuif de ideeën mee die van deze activiteit afhangen").check()
    voorstel.get_by_role("button", name=re.compile("^Kies ")).click()
    expect(wies.get_by_text("De activiteit staat op de nieuwe datum.")).to_be_visible()
    expect(wies.get_by_text("Meegeschoven: Proeftocht naar")).to_be_visible()
    assert datum_van(app, "Proefles vlakwater", jaar) == nieuw_x != oud_x
    assert datum_van(app, "Proeftocht", jaar) == oud_y + (nieuw_x - oud_x)
    wies.get_by_role("link", name="Terug naar de kalender").click()

    # Unhappy flow 1: Kees ziet geen knop en krijgt 403 op het adres.
    kees.goto(f"{basis}/activiteiten/{x_id}")
    expect(kees.get_by_role("heading", name="Proefles vlakwater")).to_be_visible()
    expect(kees.get_by_role("link", name="Andere datum")).to_have_count(0)
    assert kees.goto(f"{basis}/activiteiten/{x_id}/andere-datum").status == 403


def test_met_minder_dan_drie_kandidaten_staat_er_wat_er_is_met_uitleg(live, page, browser):
    app, _ = live
    vandaag = date.today()
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies = browser.new_context().new_page()
    stel_in(wies, nodig_uit_in_scherm(page, "Wies", "bewerker"), "Wies")

    # Alles rond de activiteit is vakantie, op één rustige zaterdag na.
    kandidaat = rustige_dag(vandaag + timedelta(207), [])
    dag = kandidaat - timedelta(7)
    with app.app_context():
        db.session.add_all(
            [Vakantie(naam="Eerste pauze", van=dag - timedelta(60), tot=kandidaat - timedelta(1)),
             Vakantie(naam="Tweede pauze", van=kandidaat + timedelta(1), tot=kandidaat + timedelta(60)),
             Vakantie(naam="Verre pauze", van=vandaag + timedelta(900), tot=vandaag + timedelta(907))]
        )  # fmt: skip
        db.session.commit()
    wies.get_by_role("navigation", name="Planning").get_by_role("link", name="Kalender").click()
    voeg_toe(wies, "Rustige proef", "overig", dag)
    wies.get_by_role("link", name="Andere datum").click()

    expect(wies.locator("ol.pl-voorstellen > li")).to_have_count(1)
    expect(wies.get_by_text("Meer datums voldoen niet aan de voorwaarden.")).to_be_visible()
    assert lees_datum(wies.locator("ol.pl-voorstellen strong").inner_text()) == kandidaat


def test_wies_wijzigt_de_datum_in_het_formulier_en_bevestigt_het_meeschuiven(live, page, browser):
    app, basis = live
    vandaag = date.today()
    x_id = zet_ketting_klaar(app, vandaag)
    with app.app_context():
        jaar = db.session.get(Activiteit, x_id).jaar
        oud_x = db.session.get(Activiteit, x_id).datum
    oud_y = datum_van(app, "Proeftocht", jaar)
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies = browser.new_context().new_page()
    stel_in(wies, nodig_uit_in_scherm(page, "Wies", "bewerker"), "Wies")

    # Happy flow: de eerste keer Opslaan toont de nieuwe datums en slaat niets op; de tweede keer slaat op.
    wies.goto(f"{basis}/activiteiten/{x_id}")
    nieuw_x = oud_x + timedelta(7)
    wies.get_by_label("Datum", exact=True).fill(nieuw_x.isoformat())
    wies.get_by_role("button", name="Opslaan").click()
    expect(wies.get_by_text("Er is nog niets opgeslagen.")).to_be_visible()
    expect(wies.get_by_text("Proeftocht:")).to_contain_text("wordt")
    assert datum_van(app, "Proefles vlakwater", jaar) == oud_x
    vinkje = wies.get_by_label("Schuif de ideeën mee die van deze activiteit afhangen")
    expect(vinkje).not_to_be_checked()
    vinkje.check()
    wies.get_by_role("button", name="Opslaan").click()
    expect(wies.get_by_text("Meegeschoven: Proeftocht naar")).to_be_visible()
    assert datum_van(app, "Proefles vlakwater", jaar) == nieuw_x
    assert datum_van(app, "Proeftocht", jaar) == oud_y + timedelta(7)

    # Unhappy flow: een wijziging zonder datum of zonder afhankelijk idee is één stap.
    wies.get_by_label("Beschrijving").fill("Een tekst")
    wies.get_by_role("button", name="Opslaan").click()
    expect(wies.get_by_text("De activiteit is opgeslagen.")).to_be_visible()
    expect(wies.get_by_text("Er is nog niets opgeslagen.")).to_have_count(0)
