"""Waarschuwing tijdens het invullen in een echte browser (M3-08, ADR-002, ADR-013): Wies wijzigt de datum en ziet
de tekst zonder te verzenden; zonder script blijft het zoals nu; de CSP met `script-src 'self'` geeft geen
fout. Alle namen zijn verzonnen; de datums volgen de dag van vandaag.

De proef draait zonder Traefik; de test zet daarom de CSP van de Traefik-labels in `docker-compose.yml`
zelf op elk antwoord (`zet_csp`), zodat het script onder dezelfde regels draait als in productie.
"""

import re
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import expect

from app.models import Vakantie, db
from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm
from tests.e2e.test_waarschuwingen_e2e import rustige_dag, voeg_toe

COMPOSE = Path(__file__).parents[2] / "docker-compose.yml"
VELD = "#wijzig-datum-waarschuwing"


def csp_van_de_labels():
    """De CSP uit de Traefik-labels van het productiebestand."""
    return re.search(r"contentSecurityPolicy=([^\"\n]+)\"", COMPOSE.read_text()).group(1)


def zet_csp(app):
    csp = csp_van_de_labels()
    assert "script-src 'self'" in csp
    app.after_request(
        lambda antwoord: (antwoord.headers.setdefault("Content-Security-Policy", csp), antwoord)[1]
    )
    return csp


def klaarzetten(live, page, browser):
    """Een vakantie van drie dagen, een verre vakantie tegen W7 en Wies als bewerker. Geeft Wies, de
    vakantiedag, een rustige dag en de CSP."""
    app, _ = live
    csp = zet_csp(app)
    pauze_dag = date.today() + timedelta(days=60)
    pauze = (pauze_dag - timedelta(days=1), pauze_dag + timedelta(days=1))
    verre = (pauze_dag + timedelta(days=400), pauze_dag + timedelta(days=407))
    with app.app_context():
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
    return wies, pauze_dag, rustig, csp


def fouten_van(pagina):
    """Verzamelt console- en paginafouten (ook CSP-overtredingen) van een pagina."""
    fouten = []
    pagina.on("console", lambda m: fouten.append(m.text) if m.type == "error" else None)
    pagina.on("pageerror", lambda e: fouten.append(str(e)))
    return fouten


def vul_datum_in(pagina, dag):
    """Vult het datumveld in en wacht op het antwoord van de route (zonder te verzenden)."""
    with pagina.expect_response(re.compile(r"/activiteiten/waarschuwingen\?")) as antwoord:
        pagina.get_by_label("Datum", exact=True).fill(dag.isoformat())
    assert antwoord.value.status == 200
    return antwoord.value


def test_wies_ziet_de_waarschuwing_tijdens_het_invullen_onder_de_csp(live, page, browser):
    wies, pauze_dag, rustig, csp = klaarzetten(live, page, browser)
    fouten = fouten_van(wies)

    # Happy flow: een activiteit op een rustige dag; de datum naar de vakantie zetten toont W6 zonder verzenden.
    kalender = wies.get_by_role("navigation", name="Planning").get_by_role("link", name="Kalender")
    kalender.click()
    voeg_toe(wies, "Proefles vlakwater", "overig", rustig)
    pagina_url = wies.url
    assert csp in wies.request.get(pagina_url).headers["content-security-policy"]
    expect(wies.locator(VELD)).to_have_attribute("role", "status")
    expect(wies.locator(VELD)).to_be_empty()
    vul_datum_in(wies, pauze_dag)
    expect(wies.locator(VELD)).to_contain_text("Waarschuwing W6")
    expect(wies.locator(VELD)).to_contain_text("de vakantie Proefpauze")
    # De tekst is niet opgeslagen: de pagina opnieuw laden toont de oude, rustige datum zonder waarschuwing.
    wies.goto(pagina_url)
    expect(wies.locator(VELD)).to_be_empty()

    # Terug naar een rustige dag: de tekst verdwijnt weer.
    vul_datum_in(wies, pauze_dag)
    expect(wies.locator(VELD)).to_contain_text("Waarschuwing W6")
    vul_datum_in(wies, rustig)
    expect(wies.locator(VELD)).to_be_empty()

    # Ook het formulier voor een nieuwe activiteit.
    wies.get_by_role("link", name="Terug naar de kalender").click()
    wies.get_by_role("link", name="Activiteit toevoegen").click()
    wies.get_by_label("Soort", exact=True).select_option("overig")
    with wies.expect_response(re.compile(r"/activiteiten/waarschuwingen\?")):
        wies.get_by_label("Datum", exact=True).fill(pauze_dag.isoformat())
    expect(wies.locator("#nieuw-datum-waarschuwing")).to_contain_text("Waarschuwing W6")

    # Criterium 5: geen CSP-fout en geen andere fout in de console, en geen inline script op de pagina.
    assert fouten == []
    assert wies.locator("script:not([src])").count() == 0


def test_een_fout_bij_het_ophalen_laat_de_tekst_staan_en_zonder_script_werkt_verzenden(
    live, page, browser
):
    wies, pauze_dag, rustig, _ = klaarzetten(live, page, browser)
    wies.get_by_role("navigation", name="Planning").get_by_role("link", name="Kalender").click()
    voeg_toe(wies, "Proefles vlakwater", "overig", pauze_dag)
    pagina_url = wies.url
    expect(wies.locator(VELD)).to_contain_text("Waarschuwing W6")  # van na het verzenden

    # Unhappy flow: de route geeft een fout; de bestaande tekst blijft staan, zonder melding.
    wies.route(
        re.compile(r"/activiteiten/waarschuwingen\?"), lambda route: route.fulfill(status=503)
    )
    with wies.expect_response(re.compile(r"/activiteiten/waarschuwingen\?")) as antwoord:
        wies.get_by_label("Datum", exact=True).fill(rustig.isoformat())
    assert antwoord.value.status == 503
    expect(wies.locator(VELD)).to_contain_text("Waarschuwing W6")
    expect(wies.get_by_role("alert")).to_have_count(0)

    cookies = wies.context.cookies()
    # Een verlopen sessie: de route stuurt naar het inlogscherm; dat komt niet in het veld.
    wies.unroute(re.compile(r"/activiteiten/waarschuwingen\?"))
    wies.context.clear_cookies()
    with (
        wies.expect_response(re.compile(r"/inloggen")),  # fetch volgt de redirect
        wies.expect_response(re.compile(r"/activiteiten/waarschuwingen\?")) as antwoord,
    ):
        wies.get_by_label("Datum", exact=True).fill(pauze_dag.isoformat())
    assert antwoord.value.status == 302
    wies.wait_for_timeout(200)  # het script heeft het antwoord dan verwerkt
    expect(wies.locator(VELD)).to_contain_text("Waarschuwing W6")
    expect(wies.locator(VELD).get_by_text("Inloggen")).to_have_count(0)
    expect(wies.locator(VELD).locator("form")).to_have_count(0)
    wies.context.add_cookies(cookies)

    # Criterium 2: zonder script blijft verzenden werken, met de waarschuwingen van na het verzenden.
    zonder_script = browser.new_context(
        storage_state=wies.context.storage_state(), java_script_enabled=False
    ).new_page()
    zonder_script.goto(pagina_url)
    expect(zonder_script.locator(VELD)).to_contain_text("Waarschuwing W6")
    zonder_script.get_by_label("Datum", exact=True).fill(rustig.isoformat())
    expect(zonder_script.locator(VELD)).to_contain_text(
        "Waarschuwing W6"
    )  # niets ververst zonder script
    zonder_script.get_by_role("button", name="Opslaan").click()
    expect(zonder_script.get_by_text("De activiteit is opgeslagen.")).to_be_visible()
    expect(zonder_script.locator(VELD)).to_be_empty()  # de rustige dag botst niet
    zonder_script.get_by_label("Datum", exact=True).fill(pauze_dag.isoformat())
    zonder_script.get_by_role("button", name="Opslaan").click()
    expect(zonder_script.locator(VELD)).to_contain_text("Waarschuwing W6")


def test_het_script_stuurt_het_id_mee_zodat_een_activiteit_niet_tegen_zichzelf_waarschuwt(
    live, page, browser
):
    wies, _, rustig, _ = klaarzetten(live, page, browser)
    zaterdag = rustig + timedelta(days=(5 - rustig.weekday()) % 7)
    wies.get_by_role("navigation", name="Planning").get_by_role("link", name="Kalender").click()
    wies.get_by_role("link", name="Activiteit toevoegen").click()
    wies.get_by_label("Naam", exact=True).fill("Proefcursus")
    wies.get_by_label("Commissie", exact=True).fill("Opleidingen")
    wies.get_by_label("Soort", exact=True).select_option("cursus_gevorderden")
    wies.get_by_label("Variant van de cursus", exact=True).select_option("zaterdag")
    wies.get_by_label("Datum", exact=True).fill(zaterdag.isoformat())
    wies.get_by_role("button", name="Toevoegen").click()
    expect(wies.get_by_text("De activiteit is toegevoegd.")).to_be_visible()

    # Als training in dezelfde weken botst de opgeslagen gevorderdencursus (W2) alleen als het id ontbreekt.
    with wies.expect_response(re.compile(r"/activiteiten/waarschuwingen\?")) as antwoord:
        wies.get_by_label("Soort", exact=True).select_option("training")
    assert re.search(r"[?&]id=[0-9]+", antwoord.value.url)
    expect(wies.locator(VELD).get_by_text("Waarschuwing W2")).to_have_count(0)
