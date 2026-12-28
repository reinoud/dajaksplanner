"""Het dashboard in een echte browser (M3-09, ADR-002, ADR-015, ADR-016): Kees opent de startpagina zonder planning en
leest twee lege blokken met een zin; daarna staat er een idee met een waarschuwing, en Kees volgt de link naar de
activiteit zonder iets te kunnen wijzigen. Alle namen zijn verzonnen; de datum volgt de dag van vandaag.
"""

from datetime import date, timedelta

from playwright.sync_api import expect

from app.models import Activiteit, db
from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm


def test_kees_leest_het_dashboard_leeg_en_gevuld_en_volgt_de_link(live, page, browser):
    app, basis = live
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    page.get_by_role("link", name="Accounts").click()
    kees = browser.new_context().new_page()
    stel_in(kees, nodig_uit_in_scherm(page, "Kees", "kijker"), "Kees")

    # Unhappy flow: zonder planning twee zinnen, geen lege blokken, en de tabel met 18 maanden blijft.
    kees.goto(basis)
    expect(kees.get_by_role("heading", name="Ideeën in de komende 8 weken")).to_be_visible()
    expect(kees.get_by_text("Er staan geen ideeën in de komende 8 weken.")).to_be_visible()
    expect(kees.get_by_text("Er zijn geen waarschuwingen in de komende 6 maanden.")).to_be_visible()
    expect(kees.get_by_role("table").locator("tbody tr")).to_have_count(18)

    # Happy flow: een idee over tien dagen; zonder vakanties in de database geeft het W7.
    with app.app_context():
        dag = date.today() + timedelta(days=10)
        a = Activiteit(
            jaar=dag.year, status="idee", naam="Proefles vlakwater", commissie="Opleidingen",
            soort="overig", datum=dag, einddatum=dag,
        )  # fmt: skip
        db.session.add(a)
        db.session.commit()
        activiteit_id = a.id
    kees.reload()
    expect(kees.get_by_text("Er staan geen ideeën")).to_have_count(0)
    expect(kees.get_by_text("Waarschuwing W7")).to_be_visible()
    expect(kees.get_by_role("link", name="Proefles vlakwater")).to_have_count(
        2
    )  # idee en waarschuwing

    # Een kijker heeft geen knop om te wijzigen; de link opent de activiteit, ook voor hem.
    expect(kees.get_by_role("main").get_by_role("button")).to_have_count(0)
    kees.get_by_role("link", name="Proefles vlakwater").first.click()
    expect(kees).to_have_url(f"{basis}/activiteiten/{activiteit_id}")
    expect(kees.get_by_role("heading", name="Proefles vlakwater")).to_be_visible()
    expect(kees.get_by_role("main").get_by_role("button")).to_have_count(0)
