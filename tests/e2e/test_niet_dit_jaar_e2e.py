"""Dit jaar niet en toch plannen in een echte browser (M3-07, ADR-016): Wies laat een idee vallen en haalt het
terug, op de oude datum als die vrij is en anders op een andere; zonder enige vrije datum blijft het idee grijs
met een melding; Kees ziet het grijze idee in de lijst, heeft geen knop en krijgt 403. Alle namen zijn
verzonnen; de datums volgen de dag van vandaag.
"""

import re
from datetime import date, timedelta

from playwright.sync_api import expect
from sqlalchemy import select

from app.domein import accounts, ideeen
from app.models import Activiteit, Vakantie, VasteActiviteit, VasteActiviteitDatum, db
from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm
from tests.e2e.test_andere_datum_e2e import lees_datum
from tests.e2e.test_waarschuwingen_e2e import rustige_dag


def zet_idee_klaar(app, dag):
    """Een vaste activiteit met één datum (`dag`) en haar idee, en een vakantie ver weg tegen W7. Geeft het id van het idee."""
    with app.app_context():
        va = VasteActiviteit(
            naam="Proefles vlakwater", commissie="Opleidingen", soort="overig", vorm="datum"
        )
        db.session.add_all(
            [va, Vakantie(naam="Verre pauze", van=dag + timedelta(900), tot=dag + timedelta(907))]
        )
        db.session.flush()
        db.session.add(VasteActiviteitDatum(vaste_activiteit_id=va.id, jaar=dag.year, datum=dag))
        db.session.commit()
        ideeen.vul_aan(accounts.nu())
        db.session.commit()
        return db.session.scalars(
            select(Activiteit.id).where(Activiteit.naam == "Proefles vlakwater")
        ).one()


def datum_van(app, activiteit_id):
    with app.app_context():
        return db.session.get(Activiteit, activiteit_id).datum


def inloggen(app, page, browser):
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    wies = browser.new_context().new_page()
    stel_in(wies, nodig_uit_in_scherm(page, "Wies", "bewerker"), "Wies")
    kees = browser.new_context().new_page()
    stel_in(kees, nodig_uit_in_scherm(page, "Kees", "kijker"), "Kees")
    return wies, kees


def in_de_kalender(pagina, basis, activiteit_id):
    pagina.goto(f"{basis}/kalender")
    return pagina.locator(f'a[href="/activiteiten/{activiteit_id}"]').count() > 0


def test_wies_laat_een_idee_vallen_en_haalt_het_terug_en_kees_heeft_geen_knop(live, page, browser):
    app, basis = live
    oud = rustige_dag(date.today() + timedelta(60), [])
    idee_id = zet_idee_klaar(app, oud)
    wies, kees = inloggen(app, page, browser)

    # Happy flow 1: dit jaar niet met een reden; weg uit de kalender, grijs in de lijst met wie en reden.
    assert in_de_kalender(wies, basis, idee_id)
    wies.goto(f"{basis}/activiteiten/{idee_id}")
    wies.get_by_label("Reden").fill("Geen trainer beschikbaar")
    wies.get_by_role("button", name="Dit jaar niet", exact=True).click()
    expect(wies.get_by_text("Het idee staat voor dit jaar niet in de kalender.")).to_be_visible()
    expect(wies.get_by_text("Dit jaar niet, gekozen door Wies op")).to_be_visible()
    assert not in_de_kalender(wies, basis, idee_id)
    wies.get_by_role("navigation", name="Planning").get_by_role(
        "link", name="Mogelijkheden"
    ).click()
    regel = wies.locator("li.pl-mogelijk--niet")
    expect(regel).to_have_count(1)
    expect(regel).to_contain_text("Proefles vlakwater")
    expect(regel).to_contain_text("Reden: Geen trainer beschikbaar")

    # Kees ziet dezelfde regel, heeft geen knop op de pagina en krijgt 403 op het adres.
    kees.goto(f"{basis}/mogelijkheden")
    expect(kees.locator("li.pl-mogelijk--niet")).to_contain_text("gekozen door Wies")
    kees.get_by_role("link", name="Proefles vlakwater").click()
    expect(kees.get_by_role("heading", name="Dit jaar niet")).to_be_visible()
    expect(kees.get_by_role("button", name="Toch plannen")).to_have_count(0)
    token = kees.locator('input[name="csrf_token"]').first.get_attribute(
        "value"
    )  # van het formulier Uitloggen
    for pad in ("toch-plannen", "dit-jaar-niet"):
        assert (
            kees.request.post(
                f"{basis}/activiteiten/{idee_id}/{pad}", form={"csrf_token": token}
            ).status
            == 403
        )

    # Happy flow 2: de oude datum is nog vrij, dus Toch plannen zet het idee daar terug.
    wies.goto(f"{basis}/activiteiten/{idee_id}")
    wies.get_by_role("button", name="Toch plannen").click()
    expect(wies.get_by_text("Het idee staat weer in de kalender, op")).to_be_visible()
    assert datum_van(app, idee_id) == oud
    assert in_de_kalender(wies, basis, idee_id)

    # Happy flow 3: een vakantie over de oude datum; Toch plannen kiest een andere, vrije datum.
    wies.goto(f"{basis}/activiteiten/{idee_id}")
    wies.get_by_role("button", name="Dit jaar niet", exact=True).click()
    expect(wies.get_by_text("Het idee staat voor dit jaar niet in de kalender.")).to_be_visible()
    with app.app_context():
        db.session.add(
            Vakantie(naam="Voorjaarspauze", van=oud - timedelta(2), tot=oud + timedelta(2))
        )
        db.session.commit()
    wies.get_by_role("button", name="Toch plannen").click()
    melding = wies.get_by_text(re.compile("Het idee staat weer in de kalender, op")).inner_text()
    nieuw = lees_datum(re.search(r"op (\w+ \d+ \w+ \d{4})\.", melding).group(1))
    assert nieuw == datum_van(app, idee_id) != oud
    assert abs((nieuw - oud).days) <= 42 and not oud - timedelta(2) <= nieuw <= oud + timedelta(2)
    assert in_de_kalender(wies, basis, idee_id)

    # Unhappy flow: zonder enige vrije datum (geen vakanties bekend, dus W7 overal) blijft het idee grijs.
    wies.goto(f"{basis}/activiteiten/{idee_id}")
    wies.get_by_role("button", name="Dit jaar niet", exact=True).click()
    with app.app_context():
        db.session.execute(Vakantie.__table__.delete())
        db.session.commit()
    wies.get_by_role("button", name="Toch plannen").click()
    expect(wies.get_by_role("alert")).to_contain_text("Er is geen datum binnen zes weken")
    expect(wies.get_by_text("Dit jaar niet, gekozen door Wies op")).to_be_visible()
    assert not in_de_kalender(wies, basis, idee_id)
    assert datum_van(app, idee_id) == nieuw
