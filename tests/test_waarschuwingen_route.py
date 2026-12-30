"""Waarschuwing tijdens het invullen (M3-08, ADR-002, ADR-015, ADR-016), per acceptatiecriterium van #95.

Verzonnen namen: beheerder Bram, bewerker Wies, kijker Kees. De routes draaien als planner_web
(`web_rol`). Klok web 2026-12-01. Verwachte datums (gerekend met `app.planregels`): za 10 juli 2027 ligt
in de zomerpauze die de test zet en valt samen met het geschatte evenement (W1 en W6); di 16 maart 2027
is vrij; Pasen is vr 26 tot en met ma 29 maart 2027, dus za 27 maart is een lang weekend; za 6 februari
2027 is een zaterdag, ma 8 februari een maandag. `zet_laatste_vakantie` houdt W7 weg.
"""

import pytest
from sqlalchemy import create_engine, func, select, text

from app.models import Logregel, db
from tests.hulp import csrf, post
from tests.test_activiteiten import CURSUS, voeg_toe, zet_laatste_vakantie, zet_vakantie
from tests.test_rollen import ingelogd

PAD = "/activiteiten/waarschuwingen"
OPEN_DAG = {"soort": "open_dag", "datum": "2027-07-10"}


@pytest.fixture
def wies(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Wies", "bewerker")


@pytest.fixture
def bram(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Bram", "beheerder")


@pytest.fixture
def kees(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Kees", "kijker")


@pytest.fixture
def eigenaar(gemigreerde_db):
    engine = create_engine(gemigreerde_db)

    def voer_uit(sql, **p):
        with engine.begin() as c:
            return c.execute(text(sql), p)

    yield voer_uit
    engine.dispose()


@pytest.fixture
def zomer(eigenaar):
    """Een zomerpauze en een geschat evenement rond za 10 juli 2027."""
    zet_laatste_vakantie(eigenaar)
    zet_vakantie(eigenaar, "Zomerpauze", "2027-07-03", "2027-09-05")
    eigenaar(
        "INSERT INTO evenement (naam, van, tot, zeker) VALUES ('Havenfeest', '2027-07-10', '2027-07-11', false)"
    )


def vraag(client, **velden):
    return client.get(PAD, query_string=velden)


def veld_van(html):
    """De inhoud van het veld bij het datumveld op de pagina van een activiteit."""
    return html.split('id="wijzig-datum-waarschuwing"', 1)[1].split("</div>", 1)[0].split(">", 1)[1]


# 1. Wies wijzigt de datum: dezelfde tekst als na verzenden


def test_de_route_geeft_dezelfde_tekst_als_het_formulier_na_het_verzenden(wies, zomer):
    activiteit_id = voeg_toe(wies, **OPEN_DAG, begin="", eind="")
    na_verzenden = veld_van(wies.get(f"/activiteiten/{activiteit_id}").text)

    zonder_id = vraag(wies, **OPEN_DAG)
    met_id = vraag(wies, **OPEN_DAG, id=activiteit_id)

    assert zonder_id.status_code == met_id.status_code == 200
    assert zonder_id.text.strip() == met_id.text.strip() == na_verzenden.strip()
    assert (
        "Waarschuwing W1" in na_verzenden and "het evenement Havenfeest (geschat)" in na_verzenden
    )
    assert "Waarschuwing W6" in na_verzenden and "de vakantie Zomerpauze" in na_verzenden


def test_een_lang_weekend_en_een_cursus_met_een_les_in_een_lang_weekend(wies, eigenaar):
    zet_laatste_vakantie(eigenaar)

    weekend = vraag(wies, soort="open_dag", datum="2027-03-27").text
    # Cursus: de vier lessen vanaf za 20 maart; alleen de les van za 27 maart valt in Pasen.
    cursus = vraag(wies, soort="cursus_beginners", variant="zaterdag", datum="2027-03-20").text

    assert "Waarschuwing W1" in weekend and "het lange weekend Pasen" in weekend
    assert cursus.count("Waarschuwing W6") == 1 and "Waarschuwing W1" not in cursus


def test_zonder_botsing_en_bij_een_onvolledige_invoer_is_de_tekst_leeg(wies, eigenaar):
    zet_laatste_vakantie(eigenaar)
    leeg = [
        {},  # niets ingevuld
        {"datum": "2027-03-16"},  # nog geen soort
        {"soort": "open_dag"},  # nog geen datum
        {"soort": "open_dag", "datum": "2027-03-16"},  # een vrije dinsdag
        {"soort": "open_dag", "datum": "2027-03-27", "begin": "10:00"},  # begin zonder eind
        {"soort": "open_dag", "datum": "2027-03-27", "einddatum": "2027-03-20"},  # eind voor begin
        {"soort": "cursus_beginners", "datum": "2027-03-27"},  # cursus zonder variant
        {"soort": "cursus_beginners", "variant": "woensdag", "datum": "2027-03-27"},  # zaterdag
    ]
    for velden in leeg:
        antwoord = vraag(wies, **velden)
        assert antwoord.status_code == 200, velden
        assert antwoord.text.strip() == "", velden
        assert antwoord.mimetype == "text/html", velden


# 1 (vervolg). Een bestaande activiteit waarschuwt niet tegen zichzelf


def test_een_bestaande_activiteit_waarschuwt_niet_tegen_haar_oude_plaats(wies, eigenaar):
    zet_laatste_vakantie(eigenaar)
    # Een gevorderdencursus op zaterdag 6 februari 2027; Wies zet haar om in een training in dezelfde week.
    activiteit_id = voeg_toe(wies, **{**CURSUS, "soort": "cursus_gevorderden"})
    omgezet = {"soort": "training", "datum": "2027-02-06"}

    zonder = vraag(wies, **omgezet).text
    met = vraag(wies, **omgezet, id=activiteit_id).text

    assert "Waarschuwing W2" in zonder and "Kennismakingscursus" in zonder
    assert met.strip() == ""


# 3. Onbekende soort, ongeldige datum of te groot getal: 422, nooit 500


@pytest.mark.parametrize(
    "velden",
    [
        {"soort": "onbekend", "datum": "2027-03-16"},
        {"soort": "open_dag", "variant": "maandag", "datum": "2027-03-16"},
        {"soort": "open_dag", "datum": "2027-02-30"},
        {"soort": "open_dag", "datum": "morgen"},
        {"soort": "open_dag", "datum": "1999-01-01"},
        {"soort": "open_dag", "datum": "9999-12-31"},
        {"soort": "open_dag", "datum": "2027-03-16", "einddatum": "2027-13-01"},
        {"soort": "open_dag", "datum": "2027-03-16", "begin": "25:00", "eind": "26:00"},
        {"soort": "open_dag", "datum": "2027-03-16", "begin": "10:00", "eind": "tien"},
        {"soort": "open_dag", "datum": "2027-03-16", "id": "0"},
        {"soort": "open_dag", "datum": "2027-03-16", "id": "-1"},
        {"soort": "open_dag", "datum": "2027-03-16", "id": "abc"},
        {"soort": "open_dag", "datum": "2027-03-16", "id": str(2**31)},
        {"soort": "open_dag", "datum": "2027-03-16", "id": str(2**63)},
        {"soort": "open_dag", "datum": "2027-03-16", "id": str(2**63 + 1)},
        {"soort": "open_dag", "datum": "2027-03-16", "id": "9" * 400},
        {"datum": "2027-03-16", "id": str(2**63)},  # ook zonder soort
    ],
    ids=lambda v: str(v)[:60],
)
def test_een_onbekende_waarde_geeft_422(wies, velden):
    assert vraag(wies, **velden).status_code == 422


def test_het_hoogste_id_en_een_onbekend_id_geven_200_en_kloppen_met_de_grens(wies, eigenaar):
    zet_laatste_vakantie(eigenaar)
    for activiteit_id in (str(2**31 - 1), "999999"):
        antwoord = vraag(wies, soort="open_dag", datum="2027-03-27", id=activiteit_id)
        assert antwoord.status_code == 200
        assert "Waarschuwing W1" in antwoord.text


def test_de_route_schrijft_niets_in_het_log(wies, web_rol, zomer):
    def aantal():
        with web_rol.app_context():
            return db.session.scalar(select(func.count()).select_from(Logregel))

    voor = aantal()
    vraag(wies, **OPEN_DAG)
    vraag(wies, soort="onbekend", datum="2027-03-16")

    assert aantal() == voor


# 4. Kees


def test_kees_krijgt_403_en_wies_en_bram_mogen_het(wies, bram, kees, web_rol, eigenaar):
    zet_laatste_vakantie(eigenaar)

    assert vraag(kees, soort="open_dag", datum="2027-03-27").status_code == 403
    assert vraag(kees, soort="onbekend").status_code == 403  # de rolcontrole gaat voor de invoer
    assert vraag(wies, soort="open_dag", datum="2027-03-27").status_code == 200
    assert vraag(bram, soort="open_dag", datum="2027-03-27").status_code == 200
    assert web_rol.test_client().get(PAD).status_code in (302, 401, 403)  # zonder inlog dicht


# 2 en 5. De pagina's: het veld staat ook zonder script, het script komt van het eigen domein


def test_het_veld_en_het_script_staan_op_de_formulieren_zonder_inline_script(wies, kees, zomer):
    activiteit_id = voeg_toe(wies, **OPEN_DAG)
    paden = ["/activiteiten/nieuw", f"/activiteiten/{activiteit_id}"]

    for pad in paden:
        html = wies.get(pad).text
        assert 'role="status" data-waarschuwingen data-url="/activiteiten/waarschuwingen"' in html
        assert '<script src="/static/js/waarschuwing.js" defer></script>' in html
        # Alleen `src`-scripts, geen inline script: het formulier van een nieuwe activiteit heeft ook `keuzes.js`.
        assert (
            html.count("<script")
            == html.count("<script src=")
            == (2 if pad.endswith("nieuw") else 1)
        )
        assert "onclick" not in html and "oninput" not in html
        voorvoegsel = "nieuw" if pad.endswith("nieuw") else "wijzig"
        assert (
            f'aria-describedby="{voorvoegsel}-datum-hulp {voorvoegsel}-datum-waarschuwing"' in html
        )
    assert 'data-id="' + str(activiteit_id) + '"' in wies.get(paden[1]).text
    assert 'data-id=""' in wies.get(paden[0]).text
    assert wies.get("/static/js/waarschuwing.js").status_code == 200
    # Zonder script (of zonder het veld te wijzigen) staat de tekst van na het verzenden er al.
    assert "Waarschuwing W1" in veld_van(wies.get(paden[1]).text)
    # De kijker heeft geen formulier en dus geen veld.
    assert "data-waarschuwingen" not in kees.get(paden[1]).text


def test_het_veld_staat_ook_op_het_formulier_na_een_fout(wies, zomer):
    activiteit_id = voeg_toe(wies, **OPEN_DAG)
    pad = f"/activiteiten/{activiteit_id}"

    antwoord = post(
        wies, f"{pad}/opslaan", {**OPEN_DAG, "naam": "", "commissie": "Opleidingen"}, pad
    )

    assert antwoord.status_code == 422
    assert 'id="wijzig-datum-waarschuwing" role="status"' in antwoord.text
    assert "Waarschuwing W1" not in antwoord.text  # bij foute invoer past ze niet bij het formulier
    assert csrf(wies, pad)  # de pagina blijft bruikbaar
