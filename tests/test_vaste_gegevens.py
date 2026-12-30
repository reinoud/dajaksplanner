"""Vakanties, evenementen, feestdagen en wekelijkse tochten (M2-06, ADR-015, ADR-016, ADR-017).

Namen zijn verzonnen: beheerder Bram, bewerker Wies, kijker Kees. Alle routes draaien als databaserol
planner_web (`web_rol`), zodat een ontbrekend recht in de suite opvalt.
"""

import re
from datetime import date, time

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import ProgrammingError

from app.domein import feestdagen
from app.domein.vaste_gegevens import ACTIES, SOORTEN
from app.models import Evenement, Feestdag, Logregel, Vakantie, WekelijkseTocht, db
from tests.hulp import csrf, post
from tests.test_gebruikers import regels
from tests.test_rollen import ingelogd

GROOT = [str(2**31), str(2**63), str(2**63 + 1), "9" * 30]


@pytest.fixture
def wies(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Wies", "bewerker")


@pytest.fixture
def bram(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Bram", "beheerder")


@pytest.fixture
def kees(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Kees", "kijker")


def rijen(web_rol, model):
    with web_rol.app_context():
        return db.session.scalars(select(model).order_by(model.id)).all()


def voeg_toe(web_rol, model, **velden):
    """Zet een rij klaar, zoals de import van milestone 3 hem zou achterlaten; geeft het id."""
    with web_rol.app_context():
        db.session.execute(text("RESET ROLE"))  # de import schrijft bron_sleutel, planner_web niet
        rij = model(**velden)
        db.session.add(rij)
        db.session.flush()
        db.session.execute(text("SET ROLE planner_web"))
        db.session.commit()
        return rij.id


VAKANTIE = {"naam": "Testvakantie", "van": "2027-07-03", "tot": "2027-07-11"}
EVENEMENT = {"naam": "Teststadsfeest", "van": "2027-09-04", "tot": "2027-09-05", "zeker": "zeker"}
TOCHT = {
    "naam": "Testtocht",
    "weekdag": "6",
    "begin": "09:30",
    "eind": "12:00",
    "periode": "zomertijd",
}
IMPORT = {"herkomst": "import", "van": date(2027, 7, 3), "tot": date(2027, 7, 11)}

# Vakanties en evenementen delen alles behalve het veld `zeker`.
PERIODE_SOORTEN = [
    pytest.param("/vakanties", VAKANTIE, Vakantie, "vakantie", id="vakantie"),
    pytest.param("/evenementen", EVENEMENT, Evenement, "evenement", id="evenement"),
]


# Criterium 2: toevoegen met de hand


def test_wies_voegt_een_vakantie_toe_met_herkomst_hand_en_een_logregel(web_rol, wies):
    antwoord = post(wies, "/vakanties", VAKANTIE)

    assert antwoord.status_code == 302
    (rij,) = rijen(web_rol, Vakantie)
    assert (rij.naam, rij.van, rij.tot) == ("Testvakantie", date(2027, 7, 3), date(2027, 7, 11))
    assert (rij.herkomst, rij.bron_sleutel) == ("hand", None)
    (regel,) = regels(web_rol, "vakantie.toegevoegd")
    assert regel.actor == "Wies"
    assert regel.verwijzingen == [f"vakantie:{rij.id}"]
    assert regel.gegevens["van"] == {"oud": None, "nieuw": "2027-07-03"}
    lijst = wies.get("/vakanties").text
    assert (
        "Testvakantie" in lijst and "03-07-2027" in lijst and "De vakantie is toegevoegd." in lijst
    )


def test_wies_voegt_een_evenement_toe_dat_geschat_kan_zijn(web_rol, wies):
    post(wies, "/evenementen", {**EVENEMENT, "zeker": "geschat"})

    (rij,) = rijen(web_rol, Evenement)
    assert (rij.zeker, rij.herkomst) == (False, "hand")
    assert regels(web_rol, "evenement.toegevoegd")[0].gegevens["zeker"]["nieuw"] is False
    assert "Geschat" in wies.get("/evenementen").text


# Criterium 3: ongeldige invoer, uitleg bij het veld


@pytest.mark.parametrize(("pad", "invoer", "model", "actie"), PERIODE_SOORTEN)
def test_van_na_tot_wordt_geweigerd_met_uitleg_bij_het_veld(
    web_rol, wies, pad, invoer, model, actie
):
    antwoord = post(wies, pad, {**invoer, "van": "2027-07-12", "tot": "2027-07-11"})

    assert antwoord.status_code == 422
    assert 'id="nieuw-tot-fout"' in antwoord.text
    assert 'aria-describedby="nieuw-tot-fout"' in antwoord.text
    assert "De einddatum ligt voor de begindatum." in antwoord.text
    assert 'value="2027-07-12"' in antwoord.text  # de invoer blijft staan
    assert rijen(web_rol, model) == []
    assert regels(web_rol, f"{actie}.toegevoegd") == []


@pytest.mark.parametrize(
    ("wijziging", "veld", "uitleg"),
    [
        ({"naam": ""}, "naam", "Vul een naam in."),
        ({"naam": "   "}, "naam", "Vul een naam in."),
        ({"naam": "x" * 101}, "naam", "hooguit 100 tekens"),
        ({"naam": "Test\x07vakantie"}, "naam", "alleen letters"),
        ({"naam": "Test\nvakantie"}, "naam", "alleen letters"),
        ({"van": ""}, "van", "Kies een datum."),
        ({"van": "2027-02-30"}, "van", "bestaat niet"),
        ({"van": "3-7-2027"}, "van", "Kies een datum."),
        ({"van": "20270703"}, "van", "Kies een datum."),
        ({"van": "２０２７-07-03"}, "van", "Kies een datum."),  # cijfers uit een ander schrift
        ({"van": "1999-12-31"}, "van", "Kies een jaar"),
        ({"tot": "2101-01-01"}, "tot", "Kies een jaar"),
        ({"tot": "morgen"}, "tot", "Kies een datum."),
    ],
)
def test_ongeldige_invoer_geeft_een_uitleg_bij_het_juiste_veld(
    web_rol, wies, wijziging, veld, uitleg
):
    antwoord = post(wies, "/vakanties", {**VAKANTIE, **wijziging})

    assert antwoord.status_code == 422
    assert f'id="nieuw-{veld}-fout"' in antwoord.text
    assert uitleg in antwoord.text
    assert rijen(web_rol, Vakantie) == []


@pytest.mark.parametrize(
    ("van", "tot"),
    [("2027-09-04", "2027-09-04"), ("2000-01-01", "2000-01-01"), ("2100-12-31", "2100-12-31")],
)
def test_een_evenement_van_een_dag_en_de_grenzen_van_het_jaar_zijn_geldig(web_rol, wies, van, tot):
    assert post(wies, "/evenementen", {**EVENEMENT, "van": van, "tot": tot}).status_code == 302
    assert (rijen(web_rol, Evenement)[0].van, rijen(web_rol, Evenement)[0].tot) == (
        date.fromisoformat(van),
        date.fromisoformat(tot),
    )


def test_ontbrekende_velden_geven_een_uitleg_per_veld(web_rol, wies):
    antwoord = post(wies, "/evenementen", {}, "/evenementen")

    assert antwoord.status_code == 422
    for veld in ("naam", "van", "tot", "zeker"):
        assert f'id="nieuw-{veld}-fout"' in antwoord.text
    assert rijen(web_rol, Evenement) == []


def test_een_onbekende_keuze_bij_een_evenement_wordt_geweigerd(web_rol, wies):
    antwoord = post(wies, "/evenementen", {**EVENEMENT, "zeker": "misschien"})

    assert antwoord.status_code == 422
    assert 'id="nieuw-zeker-fout"' in antwoord.text
    assert rijen(web_rol, Evenement) == []


def test_een_naam_met_html_wordt_gecodeerd_getoond(web_rol, wies):
    post(wies, "/vakanties", {**VAKANTIE, "naam": "<script>alert(1)</script>"})

    lijst = wies.get("/vakanties").text
    assert "<script>alert(1)" not in lijst
    assert "&lt;script&gt;" in lijst


def test_een_post_zonder_csrf_token_wordt_geweigerd(web_rol, wies):
    assert wies.post("/vakanties", data=VAKANTIE).status_code == 400
    assert rijen(web_rol, Vakantie) == []


# Wijzigen en verwijderen van vakanties en evenementen


@pytest.mark.parametrize(("pad", "invoer", "model", "actie"), PERIODE_SOORTEN)
def test_een_rij_van_de_hand_wijzigen_houdt_herkomst_hand_en_logt_oud_en_nieuw(
    web_rol, wies, pad, invoer, model, actie
):
    post(wies, pad, invoer)
    (rij,) = rijen(web_rol, model)

    antwoord = post(wies, f"{pad}/{rij.id}", {**invoer, "naam": "Nieuwe naam"}, pad)

    assert antwoord.status_code == 302
    (rij,) = rijen(web_rol, model)
    assert (rij.naam, rij.herkomst) == ("Nieuwe naam", "hand")
    (regel,) = regels(web_rol, f"{actie}.gewijzigd")
    assert regel.gegevens == {"naam": {"oud": invoer["naam"], "nieuw": "Nieuwe naam"}}


@pytest.mark.parametrize(("pad", "invoer", "model", "actie"), PERIODE_SOORTEN)
def test_het_wijzigscherm_toont_de_huidige_waarden(web_rol, wies, pad, invoer, model, actie):
    post(wies, pad, invoer)
    (rij,) = rijen(web_rol, model)

    scherm = wies.get(f"{pad}/{rij.id}").text

    assert f'value="{invoer["naam"]}"' in scherm
    assert 'value="2027-07-03"' in scherm or 'value="2027-09-04"' in scherm


def test_een_gelezen_vakantie_wijzigen_maakt_hem_aangepast(web_rol, wies):
    rij_id = voeg_toe(web_rol, Vakantie, naam="Gelezen", bron_sleutel="2026-2027:gelezen", **IMPORT)

    post(wies, f"/vakanties/{rij_id}", {**VAKANTIE, "naam": "Gelezen en gewijzigd"}, "/vakanties")

    (rij,) = rijen(web_rol, Vakantie)
    assert (rij.herkomst, rij.bron_sleutel) == ("aangepast", "2026-2027:gelezen")
    (regel,) = regels(web_rol, "vakantie.gewijzigd")
    assert regel.gegevens["herkomst"] == {"oud": "import", "nieuw": "aangepast"}
    assert "Aangepast" in wies.get("/vakanties").text


def test_opnieuw_wijzigen_houdt_een_aangepaste_rij_aangepast(web_rol, wies):
    rij_id = voeg_toe(
        web_rol, Vakantie, naam="Gelezen", bron_sleutel="s", **{**IMPORT, "herkomst": "aangepast"}
    )

    post(wies, f"/vakanties/{rij_id}", {**VAKANTIE, "naam": "Nog een keer"}, "/vakanties")

    assert rijen(web_rol, Vakantie)[0].herkomst == "aangepast"
    assert "herkomst" not in regels(web_rol, "vakantie.gewijzigd")[0].gegevens


def test_opslaan_zonder_wijziging_laat_herkomst_en_log_ongemoeid(web_rol, wies):
    rij_id = voeg_toe(web_rol, Vakantie, naam="Gelezen", bron_sleutel="s", **IMPORT)

    antwoord = post(wies, f"/vakanties/{rij_id}", {**VAKANTIE, "naam": "Gelezen"}, "/vakanties")

    assert antwoord.status_code == 302
    assert rijen(web_rol, Vakantie)[0].herkomst == "import"
    assert regels(web_rol, "vakantie.gewijzigd") == []


def test_ongeldig_wijzigen_geeft_een_uitleg_en_wijzigt_niets(web_rol, wies):
    rij_id = voeg_toe(web_rol, Vakantie, naam="Gelezen", bron_sleutel="s", **IMPORT)

    antwoord = post(wies, f"/vakanties/{rij_id}", {**VAKANTIE, "tot": "2027-06-01"}, "/vakanties")

    assert antwoord.status_code == 422
    assert 'id="wijzig-tot-fout"' in antwoord.text
    (rij,) = rijen(web_rol, Vakantie)
    assert (rij.tot, rij.herkomst) == (date(2027, 7, 11), "import")


def test_een_vakantie_van_de_hand_verwijderen_haalt_de_rij_weg(web_rol, wies):
    post(wies, "/vakanties", VAKANTIE)
    (rij,) = rijen(web_rol, Vakantie)

    antwoord = post(wies, f"/vakanties/{rij.id}/verwijderen", {}, "/vakanties")

    assert antwoord.status_code == 302
    assert rijen(web_rol, Vakantie) == []
    (regel,) = regels(web_rol, "vakantie.verwijderd")
    assert regel.gegevens["naam"] == {"oud": "Testvakantie", "nieuw": None}


@pytest.mark.parametrize("herkomst", ["import", "aangepast"])
def test_een_gelezen_rij_verwijderen_zet_verwijderd_en_verbergt_hem(web_rol, wies, herkomst):
    rij_id = voeg_toe(
        web_rol, Evenement, naam="Gelezen", bron_sleutel="s", **{**IMPORT, "herkomst": herkomst}
    )

    post(wies, f"/evenementen/{rij_id}/verwijderen", {}, "/evenementen")

    (rij,) = rijen(web_rol, Evenement)
    assert (rij.herkomst, rij.bron_sleutel) == ("verwijderd", "s")  # de sleutel houdt de import weg
    assert regels(web_rol, "evenement.verwijderd")[0].gegevens == {
        "naam": "Gelezen",
        "herkomst": {"oud": herkomst, "nieuw": "verwijderd"},
    }
    assert "Gelezen" not in wies.get("/evenementen").text
    # Een verwijderde rij bestaat voor de schermen niet meer.
    assert wies.get(f"/evenementen/{rij_id}").status_code == 404
    assert post(wies, f"/evenementen/{rij_id}", EVENEMENT, "/evenementen").status_code == 404
    assert post(wies, f"/evenementen/{rij_id}/verwijderen", {}, "/evenementen").status_code == 404


# Onbekende en te grote id's


@pytest.mark.parametrize("pad", ["/vakanties", "/evenementen", "/feestdagen"])
@pytest.mark.parametrize("rij_id", ["12345", "0", *GROOT])
def test_een_onbekend_of_te_groot_id_geeft_404(web_rol, wies, pad, rij_id):
    assert wies.get(f"{pad}/{rij_id}").status_code == 404
    assert post(wies, f"{pad}/{rij_id}", VAKANTIE, pad).status_code == 404
    assert post(wies, f"{pad}/{rij_id}/verwijderen", {}, pad).status_code == 404


@pytest.mark.parametrize("rij_id", ["12345", "0", *GROOT])
def test_de_beheerder_krijgt_404_bij_een_onbekende_tocht(web_rol, bram, rij_id):
    assert bram.get(f"/wekelijkse-tochten/{rij_id}").status_code == 404
    assert (
        post(bram, f"/wekelijkse-tochten/{rij_id}", TOCHT, "/wekelijkse-tochten").status_code == 404
    )
    assert (
        post(
            bram, f"/wekelijkse-tochten/{rij_id}/verwijderen", {}, "/wekelijkse-tochten"
        ).status_code
        == 404
    )


def test_een_negatief_of_geen_getal_in_het_adres_geeft_404(web_rol, wies):
    for rij_id in ("-1", "abc", "1.5"):
        assert wies.get(f"/vakanties/{rij_id}").status_code == 404


# Lijst: alleen vanaf dit jaar


def test_de_lijst_toont_geen_rijen_van_voor_dit_jaar_en_sorteert_op_datum(web_rol, wies):
    voeg_toe(
        web_rol,
        Vakantie,
        naam="Zomer van vorig schooljaar",
        herkomst="hand",
        van=date(2025, 7, 1),
        tot=date(2025, 7, 9),
    )
    voeg_toe(
        web_rol, Vakantie, naam="Later", herkomst="hand", van=date(2027, 7, 1), tot=date(2027, 7, 9)
    )
    voeg_toe(
        web_rol,
        Vakantie,
        naam="Eerder",
        herkomst="hand",
        van=date(2026, 12, 20),
        tot=date(2027, 1, 2),
    )

    lijst = wies.get("/vakanties").text

    assert "Zomer van vorig schooljaar" not in lijst
    assert lijst.index("Eerder") < lijst.index("Later")


# Criterium 4: een berekende feestdag wijzigen


def vul_feestdagen(worker_app, nu):
    """Draait de aanvulling zoals de worker; de eigenaar volstaat, de rechten staan in test_taken."""
    with worker_app.app_context():
        aantallen = feestdagen.vul_aan(nu)
        db.session.commit()
    return aantallen


def feestdag(web_rol, jaar, soort):
    return next(r for r in rijen(web_rol, Feestdag) if (r.jaar, r.soort) == (jaar, soort))


def test_wies_wijzigt_een_berekende_feestdag_en_de_worker_overschrijft_hem_niet(
    web_rol, worker_app, wies, klok
):
    vul_feestdagen(worker_app, klok.tijd)
    koningsdag = feestdag(web_rol, 2027, "koningsdag")  # 27 april 2027 is een dinsdag

    antwoord = post(
        wies,
        f"/feestdagen/{koningsdag.id}",
        {"naam": "Koningsdag (bij ons)", "datum": "2027-04-26"},
        "/feestdagen",
    )

    assert antwoord.status_code == 302
    rij = feestdag(web_rol, 2027, "koningsdag")
    assert (rij.naam, rij.datum, rij.herkomst) == (
        "Koningsdag (bij ons)",
        date(2027, 4, 26),
        "aangepast",
    )
    (regel,) = regels(web_rol, "feestdag.gewijzigd")
    assert regel.verwijzingen == [f"feestdag:{rij.id}"]
    assert regel.gegevens["datum"] == {"oud": "2027-04-27", "nieuw": "2027-04-26"}
    assert regel.gegevens["herkomst"] == {"oud": "berekend", "nieuw": "aangepast"}

    assert vul_feestdagen(worker_app, klok.tijd) == {"feestdagen": 0}
    assert feestdag(web_rol, 2027, "koningsdag").datum == date(2027, 4, 26)


def test_een_feestdag_moet_in_zijn_eigen_jaar_blijven(web_rol, worker_app, wies, klok):
    vul_feestdagen(worker_app, klok.tijd)
    rij = feestdag(web_rol, 2027, "koningsdag")

    antwoord = post(
        wies, f"/feestdagen/{rij.id}", {"naam": rij.naam, "datum": "2028-04-27"}, "/feestdagen"
    )

    assert antwoord.status_code == 422
    assert 'id="wijzig-datum-fout"' in antwoord.text
    assert "De datum moet in 2027 liggen." in antwoord.text
    assert feestdag(web_rol, 2027, "koningsdag").herkomst == "berekend"


def test_een_verwijderde_feestdag_verdwijnt_en_komt_niet_terug(web_rol, worker_app, wies, klok):
    vul_feestdagen(worker_app, klok.tijd)
    rij = feestdag(web_rol, 2027, "tweede_kerstdag")

    post(wies, f"/feestdagen/{rij.id}/verwijderen", {}, "/feestdagen")

    assert feestdag(web_rol, 2027, "tweede_kerstdag").herkomst == "verwijderd"
    assert "Tweede kerstdag" in wies.get("/feestdagen").text  # die van 2026 staat er nog
    assert regels(web_rol, "feestdag.verwijderd")[0].gegevens["herkomst"]["nieuw"] == "verwijderd"
    assert vul_feestdagen(worker_app, klok.tijd) == {"feestdagen": 0}
    assert feestdag(web_rol, 2027, "tweede_kerstdag").herkomst == "verwijderd"
    assert wies.get(f"/feestdagen/{rij.id}").status_code == 404


def test_een_feestdag_toevoegen_met_de_hand_bestaat_niet(web_rol, wies):
    assert (
        post(wies, "/feestdagen", {"naam": "Eigen dag", "datum": "2027-03-03"}).status_code == 405
    )
    assert rijen(web_rol, Feestdag) == []


def test_de_lege_feestdagenlijst_zegt_dat_de_worker_ze_aanvult(web_rol, wies):
    assert "de worker vult ze elke nacht aan" in wies.get("/feestdagen").text


# Criteria 5 en 6: wekelijkse tochten alleen voor de beheerder


def test_bram_stelt_een_wekelijkse_tocht_in_en_wies_krijgt_403(web_rol, bram, wies):
    assert post(bram, "/wekelijkse-tochten", TOCHT).status_code == 302

    (rij,) = rijen(web_rol, WekelijkseTocht)
    assert (rij.naam, rij.weekdag, rij.begin, rij.eind, rij.periode) == (
        "Testtocht", 6, time(9, 30), time(12, 0), "zomertijd",
    )  # fmt: skip
    (regel,) = regels(web_rol, "tocht.toegevoegd")
    assert (regel.actor, regel.gegevens["begin"]["nieuw"]) == ("Bram", "09:30")
    lijst = bram.get("/wekelijkse-tochten").text
    assert "Testtocht" in lijst and "Zondag" in lijst and "09:30" in lijst

    for methode, pad in (
        ("GET", "/wekelijkse-tochten"),
        ("POST", "/wekelijkse-tochten"),
        ("GET", f"/wekelijkse-tochten/{rij.id}"),
        ("POST", f"/wekelijkse-tochten/{rij.id}"),
        ("POST", f"/wekelijkse-tochten/{rij.id}/verwijderen"),
    ):
        token = csrf(wies, "/vakanties")
        antwoord = wies.open(pad, method=methode, data={**TOCHT, "csrf_token": token})
        assert antwoord.status_code == 403, (methode, pad)
    assert [r.naam for r in rijen(web_rol, WekelijkseTocht)] == ["Testtocht"]  # niets gewijzigd
    assert len(regels(web_rol, "tocht.toegevoegd")) == 1


def test_kees_krijgt_op_elke_route_403_ook_voor_het_lezen(web_rol, kees):
    voeg_toe(
        web_rol, Vakantie, naam="X", herkomst="hand", van=date(2027, 7, 1), tot=date(2027, 7, 9)
    )
    token = csrf(kees, "/")
    for soort in SOORTEN:
        for methode, pad in (
            ("GET", f"/{soort.pad}"),
            ("POST", f"/{soort.pad}"),  # een feestdag toevoegen kan niet: 405
            ("GET", f"/{soort.pad}/1"),
            ("POST", f"/{soort.pad}/1"),
            ("POST", f"/{soort.pad}/1/verwijderen"),
        ):
            antwoord = kees.open(pad, method=methode, data={**VAKANTIE, "csrf_token": token})
            verwacht = 405 if (methode, pad) == ("POST", "/feestdagen") else 403
            assert antwoord.status_code == verwacht, (methode, pad)
    assert len(rijen(web_rol, Vakantie)) == 1
    assert db_is_leeg_van_logregels(web_rol, "vakantie.")


def db_is_leeg_van_logregels(web_rol, voorvoegsel):
    with web_rol.app_context():
        return not db.session.scalar(
            select(func.count()).where(Logregel.actie.startswith(voorvoegsel))
        )


@pytest.mark.parametrize(
    ("wijziging", "veld", "uitleg"),
    [
        ({"begin": "12:00", "eind": "09:30"}, "eind", "Het eind ligt niet na het begin."),
        ({"begin": "09:30", "eind": "09:30"}, "eind", "Het eind ligt niet na het begin."),
        ({"begin": "25:00"}, "begin", "uu:mm"),
        ({"begin": "9:30"}, "begin", "uu:mm"),
        ({"eind": ""}, "eind", "uu:mm"),
        ({"weekdag": "7"}, "weekdag", "Kies een van de mogelijkheden."),
        ({"weekdag": "-1"}, "weekdag", "Kies een van de mogelijkheden."),
        ({"weekdag": "x"}, "weekdag", "Kies een van de mogelijkheden."),
        ({"periode": "altijd"}, "periode", "Kies een van de mogelijkheden."),
        ({"naam": ""}, "naam", "Vul een naam in."),
    ],
)
def test_een_ongeldige_tocht_geeft_een_uitleg_bij_het_veld(web_rol, bram, wijziging, veld, uitleg):
    antwoord = post(bram, "/wekelijkse-tochten", {**TOCHT, **wijziging})

    assert antwoord.status_code == 422
    assert f'id="nieuw-{veld}-fout"' in antwoord.text
    assert uitleg in antwoord.text
    assert rijen(web_rol, WekelijkseTocht) == []


def test_bram_wijzigt_en_verwijdert_een_tocht(web_rol, bram):
    post(bram, "/wekelijkse-tochten", TOCHT)
    (rij,) = rijen(web_rol, WekelijkseTocht)

    scherm = bram.get(f"/wekelijkse-tochten/{rij.id}").text
    assert 'value="09:30"' in scherm and '<option value="6" selected>' in scherm

    post(
        bram,
        f"/wekelijkse-tochten/{rij.id}",
        {**TOCHT, "eind": "12:30", "periode": "hele_jaar"},
        "/wekelijkse-tochten",
    )
    assert rijen(web_rol, WekelijkseTocht)[0].eind == time(12, 30)
    assert regels(web_rol, "tocht.gewijzigd")[0].gegevens == {
        "eind": {"oud": "12:00", "nieuw": "12:30"},
        "periode": {"oud": "zomertijd", "nieuw": "hele_jaar"},
    }

    post(bram, f"/wekelijkse-tochten/{rij.id}/verwijderen", {}, "/wekelijkse-tochten")
    assert rijen(web_rol, WekelijkseTocht) == []
    assert regels(web_rol, "tocht.verwijderd")[0].gegevens["naam"] == {
        "oud": "Testtocht",
        "nieuw": None,
    }


def test_het_menu_toont_de_tochten_alleen_aan_de_beheerder(web_rol, bram, wies):
    assert "/wekelijkse-tochten" in bram.get("/vakanties").text
    scherm = wies.get("/vakanties").text
    assert "/wekelijkse-tochten" not in scherm
    assert all(f"/{pad}" in scherm for pad in ("vakanties", "evenementen", "feestdagen"))


# Databaserechten van planner_web en planner_taken


def test_web_mag_de_vaste_gegevens_beheren_maar_geen_sleutel_of_feestdag_toevoegen(als_rol):
    vakantie = "INSERT INTO vakantie (naam, van, tot) VALUES ('Test', '2027-07-01', '2027-07-02')"
    assert als_rol("planner_web", vakantie) == 1
    assert als_rol("planner_web", "UPDATE vakantie SET naam = 'x', herkomst = 'aangepast'") == 0
    assert als_rol("planner_web", "DELETE FROM vakantie") == 0
    assert als_rol("planner_web", "UPDATE evenement SET zeker = false") == 0
    assert als_rol("planner_web", "UPDATE feestdag SET naam = 'x', datum = datum") == 0
    for sql in (
        "UPDATE vakantie SET bron_sleutel = 'x'",
        "UPDATE evenement SET bron_sleutel = 'x'",
        "UPDATE feestdag SET jaar = 2030",
        "UPDATE feestdag SET soort = 'x'",
        "INSERT INTO feestdag (jaar, soort, naam, datum) VALUES (2027, 'x', 'X', '2027-01-01')",
        "DELETE FROM feestdag",
        "TRUNCATE feestdag",
    ):
        with pytest.raises(ProgrammingError, match="permission denied"):
            als_rol("planner_web", sql)


def test_taken_mag_de_vaste_gegevens_lezen_en_alleen_feestdagen_toevoegen(als_rol):
    for tabel in ("vakantie", "evenement", "feestdag", "wekelijkse_tocht"):
        assert als_rol("planner_taken", f"SELECT * FROM {tabel}") == 0
    nieuw = "INSERT INTO feestdag (jaar, soort, naam, datum) VALUES (2027, 'x', 'X', '2027-01-01')"
    assert als_rol("planner_taken", nieuw) == 1
    for sql in (
        "UPDATE feestdag SET naam = 'x'",
        "DELETE FROM feestdag",
        "INSERT INTO vakantie (naam, van, tot) VALUES ('T', '2027-07-01', '2027-07-02')",
        "UPDATE vakantie SET naam = 'x'",
        "DELETE FROM evenement",
        (
            "INSERT INTO wekelijkse_tocht (naam, weekdag, begin, eind, periode)"
            " VALUES ('T', 1, '09:00', '10:00', 'hele_jaar')"
        ),
    ):
        with pytest.raises(ProgrammingError, match="permission denied"):
            als_rol("planner_taken", sql)


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO vakantie (naam, van, tot) VALUES ('T', '2027-07-02', '2027-07-01')",
        "INSERT INTO vakantie (naam, van, tot, herkomst) VALUES ('T', '2027-07-01', '2027-07-02', 'import')",
        "INSERT INTO vakantie (naam, van, tot, bron_sleutel) VALUES ('T', '2027-07-01', '2027-07-02', 's')",
        "INSERT INTO evenement (naam, van, tot, herkomst) VALUES ('T', '2027-07-01', '2027-07-02', 'x')",
        "INSERT INTO wekelijkse_tocht (naam, weekdag, begin, eind, periode) VALUES ('T', 7, '09:00', '10:00', 'hele_jaar')",
        "INSERT INTO wekelijkse_tocht (naam, weekdag, begin, eind, periode) VALUES ('T', 1, '10:00', '10:00', 'hele_jaar')",
        "INSERT INTO wekelijkse_tocht (naam, weekdag, begin, eind, periode) VALUES ('T', 1, '09:00', '10:00', 'soms')",
    ],
)
def test_de_database_dwingt_de_regels_zelf_af(gemigreerde_db, sql):
    engine = create_engine(gemigreerde_db)
    with engine.connect() as c, pytest.raises(Exception, match="violates check constraint"):
        c.execute(text(sql))
    engine.dispose()


def test_elke_soort_heeft_acties_en_een_feestdag_geen_toevoegen():
    assert {s.sleutel for s in SOORTEN} == set(ACTIES)
    assert ACTIES["feestdag"][0] is None
    assert all(f is not None for s in ("vakantie", "evenement", "tocht") for f in ACTIES[s])
    assert not re.search(r"[^a-z]", "".join(s.sleutel for s in SOORTEN))  # geschikt als endpoint
