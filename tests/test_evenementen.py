"""De import van evenementen door de API (M3-05, #92, ADR-017).

De API draait als `planner_api` (fixture `api`), dus een ontbrekend kolomrecht valt hier op. De criteria voor de
hele keten (container, API, database en `/status`) staan in `tests/test_uitdordrecht.py`. Namen zijn verzonnen.
"""

import io
import json
from datetime import date

import pytest
from sqlalchemy import select, text

from app.api import MAX_BODY, bronnen
from app.models import Evenement, Logregel, Taakrun, db
from tests.hulp import maak_token, roep
from tests.test_vakanties import tellers

PAD = "/api/v1/bronnen/evenementen"
MISLUKT = "/api/v1/bronnen/uitdordrecht/lezen-mislukt"
RECHT = "evenementen:importeren"
TAAK = "lezen_uitdordrecht"


def rij(bron_id=101, naam="Testfeest", van="2027-06-05", tot="2027-06-06"):
    return {"bron_id": bron_id, "naam": naam, "van": van, "tot": tot}


def token(api):
    if not hasattr(api, "testtoken"):  # één token per test, want de naam moet uniek zijn
        api.testtoken = maak_token(api, "test-token", rechten=(RECHT,))
    return api.testtoken


def zet(api, evenementen, **kw):
    body = json.dumps({"evenementen": evenementen})
    return roep(api, PAD, token=token(api), methode="PUT", data=body, **kw)


def rijen(api):
    with api.web.app_context():
        vraag = select(Evenement).order_by(Evenement.bron_sleutel, Evenement.id)
        return [
            (e.naam, e.van, e.tot, e.zeker, e.herkomst, e.bron_sleutel)
            for e in db.session.scalars(vraag)
        ]


def runs(api):
    with api.web.app_context():
        vraag = select(Taakrun).where(Taakrun.taak == TAAK).order_by(Taakrun.id)
        return [(r.status, r.aantallen, r.foutmelding) for r in db.session.scalars(vraag)]


def zet_rij(api, herkomst, bron_id=101, naam="Testfeest", van="2027-06-05", tot="2027-06-06"):
    """Een bestaand evenement met deze herkomst, als de eigenaar van de database."""
    sleutel = None if herkomst == "hand" else f"uitdordrecht:{bron_id}"
    with api.web.app_context():
        db.session.execute(
            text(
                "INSERT INTO evenement (naam, van, tot, zeker, herkomst, bron_sleutel) "
                "VALUES (:naam, :van, :tot, false, :herkomst, :sleutel)"
            ),
            {"naam": naam, "van": van, "tot": tot, "herkomst": herkomst, "sleutel": sleutel},
        )
        db.session.commit()


# Nieuw, bijwerken en overslaan (criteria 2 en 5)


def test_een_nieuw_evenement_komt_erin_als_zeker_met_de_sleutel_van_uitdordrecht(api):
    antwoord = zet(api, [rij(), rij(7, "Proefmarkt", "2027-09-04", "2027-09-04")])

    assert antwoord.status_code == 200
    assert tellers(antwoord) == (2, 2, 0, 0, 0)
    assert rijen(api) == [
        ("Testfeest", date(2027, 6, 5), date(2027, 6, 6), True, "import", "uitdordrecht:101"),
        ("Proefmarkt", date(2027, 9, 4), date(2027, 9, 4), True, "import", "uitdordrecht:7"),
    ]
    assert [(s, a["nieuw"]) for s, a, _ in runs(api)] == [("geslaagd", 2)]


def test_een_tweede_lezing_zonder_verschil_telt_als_overgeslagen_en_wijzigt_niets(api):
    zet(api, [rij()])
    voor = rijen(api)

    antwoord = zet(api, [rij()])

    assert tellers(antwoord) == (1, 0, 0, 1, 0)
    assert rijen(api) == voor


@pytest.mark.parametrize(
    "nieuw",
    [rij(naam="Testfeest 2027"), rij(van="2027-06-04"), rij(tot="2027-06-07")],
    ids=["naam", "van", "tot"],
)
def test_een_gelezen_evenement_met_een_verschil_wordt_bijgewerkt(api, nieuw):
    zet(api, [rij()])

    antwoord = zet(api, [nieuw])

    assert tellers(antwoord) == (1, 0, 1, 0, 0)
    naam, van, tot = rijen(api)[0][:3]
    assert (naam, van.isoformat(), tot.isoformat()) == (nieuw["naam"], nieuw["van"], nieuw["tot"])


@pytest.mark.parametrize("herkomst", ["aangepast", "verwijderd"])
def test_een_aangepast_of_verwijderd_evenement_blijft_ongewijzigd_en_telt_als_overgeslagen(
    api, herkomst
):
    zet_rij(api, herkomst, naam="Door bewerker", van="2027-06-01", tot="2027-06-02")
    voor = rijen(api)

    antwoord = zet(api, [rij()])  # de bron geeft een andere naam en andere datums

    assert tellers(antwoord) == (1, 0, 0, 1, 0)
    assert rijen(api) == voor
    assert voor[0][4] == herkomst


def test_een_evenement_met_de_hand_blijft_buiten_de_import(api):
    zet_rij(api, "hand")

    assert tellers(zet(api, [rij()])) == (1, 1, 0, 0, 0)  # een eigen sleutel: beide bestaan
    assert sorted(r[4] for r in rijen(api)) == ["hand", "import"]


def test_een_bewerker_die_tussen_lezen_en_schrijven_wijzigt_wint_van_de_import(api, monkeypatch):
    zet(api, [rij()])
    with api.web.app_context():
        oud = bronnen._bestaand(Evenement, ["uitdordrecht:101"])
        db.session.execute(
            text("UPDATE evenement SET herkomst = 'aangepast', naam = 'Door bewerker'")
        )
        db.session.commit()
    monkeypatch.setattr(bronnen, "_bestaand", lambda model, sleutels: oud)

    antwoord = zet(api, [rij(tot="2027-06-30")])

    assert tellers(antwoord) == (1, 0, 0, 1, 0)
    assert rijen(api)[0][:3] == ("Door bewerker", date(2027, 6, 5), date(2027, 6, 6))


def test_dezelfde_bron_id_twee_keer_in_een_aanroep_de_eerste_telt_de_tweede_is_ongeldig(api):
    antwoord = zet(api, [rij(), rij(naam="Anders", van="2027-07-01", tot="2027-07-01")])

    assert tellers(antwoord) == (2, 1, 0, 0, 1)
    assert rijen(api)[0][:3] == ("Testfeest", date(2027, 6, 5), date(2027, 6, 6))


def test_een_naam_met_markup_wordt_als_platte_tekst_bewaard(api):
    zet(api, [rij(naam="<b>Test</b> & 'feest'")])

    assert rijen(api)[0][0] == "<b>Test</b> & 'feest'"


def test_een_geslaagde_import_schrijft_geen_logregel(api):
    zet(api, [rij()])

    with api.web.app_context():
        assert db.session.scalars(select(Logregel.actie)).all() == ["token.aangemaakt"]


# Ongeldige rijen

ONGELDIG = [
    pytest.param(rij(bron_id=0), id="bron_id 0"),
    pytest.param(rij(bron_id=-1), id="bron_id negatief"),
    pytest.param(rij(bron_id=2**63), id="bron_id boven bigint"),
    pytest.param(rij(bron_id="101"), id="bron_id is tekst"),
    pytest.param(rij(bron_id=1.0), id="bron_id is een kommagetal"),
    pytest.param(rij(bron_id=True), id="bron_id is een bool"),
    pytest.param(rij(bron_id=None), id="bron_id is null"),
    pytest.param(rij(van="2027-06-07", tot="2027-06-06"), id="van na tot"),
    pytest.param(rij(naam="x" * 101), id="naam van 101 tekens"),
    pytest.param(rij(naam=" "), id="lege naam"),
    pytest.param(rij(naam="Test\nfeest"), id="regeleinde in de naam"),
    pytest.param(rij(naam=5), id="naam is geen tekst"),
    pytest.param(rij(van="2027-06-05T00:00:00Z"), id="datum met tijd"),
    pytest.param(rij(tot="2027-02-30"), id="30 februari"),
    pytest.param(
        {"naam": "Testfeest", "van": "2027-06-05", "tot": "2027-06-06"}, id="bron_id ontbreekt"
    ),
    pytest.param({**rij(), "extra": 1}, id="extra veld"),
    pytest.param("Testfeest", id="rij is tekst"),
    pytest.param(None, id="rij is null"),
]


@pytest.mark.parametrize("slecht", ONGELDIG)
def test_een_ongeldige_rij_telt_als_ongeldig_en_de_rest_gaat_door(api, slecht):
    antwoord = zet(api, [rij(7, "Proefmarkt"), slecht, rij()])

    assert antwoord.status_code == 200
    assert tellers(antwoord) == (3, 2, 0, 0, 1)
    assert [r[0] for r in rijen(api)] == ["Testfeest", "Proefmarkt"]


def test_de_grootste_bron_id_en_een_naam_van_100_tekens_zijn_geldig(api):
    assert tellers(zet(api, [rij(bron_id=2**63 - 1, naam="x" * 100)])) == (1, 1, 0, 0, 0)


# Een ongeldige vorm of te veel: 422, zonder wijziging


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"geen json", id="geen JSON"),
        pytest.param(b"[]", id="een lijst"),
        pytest.param(b"{}", id="leeg object"),
        pytest.param(b'{"evenementen": {}}', id="evenementen is een object"),
        pytest.param(b'{"evenementen": [1], "extra": 1}', id="extra veld"),
        pytest.param(b'{"vakanties": [1]}', id="ander veld"),
    ],
)
def test_een_ongeldige_vorm_geeft_422_zonder_wijziging(api, body):
    antwoord = roep(api, PAD, token=token(api), methode="PUT", data=body)

    assert (antwoord.status_code, antwoord.get_json()) == (422, {"fout": "Unprocessable Entity"})
    assert (rijen(api), runs(api)) == ([], [])


def test_een_lege_lijst_is_een_geslaagde_lezing_met_nul_aantallen(api):
    zet(api, [rij()])
    voor = rijen(api)

    antwoord = zet(api, [])

    assert antwoord.status_code == 200
    assert tellers(antwoord) == (0, 0, 0, 0, 0)
    assert rijen(api) == voor
    assert runs(api)[1] == (
        "geslaagd",
        dict.fromkeys(("ontvangen", "nieuw", "bijgewerkt", "overgeslagen", "ongeldig"), 0),
        None,
    )


def test_precies_1000_evenementen_mag_en_1001_niet(api):
    def lijst(aantal):
        return [rij(n, f"Testfeest {n}") for n in range(1, aantal + 1)]

    assert zet(api, lijst(1001)).status_code == 422
    assert (rijen(api), runs(api)) == ([], [])
    assert tellers(zet(api, lijst(1000))) == (1000, 1000, 0, 0, 0)


def test_een_chunked_body_van_2_mib_plus_1_byte_geeft_413_en_wijzigt_niets(api):
    kern = json.dumps({"evenementen": [rij()]}).encode()
    body = kern + b" " * (MAX_BODY + 1 - len(kern))

    antwoord = roep(
        api,
        PAD,
        token=token(api),
        methode="PUT",
        input_stream=io.BytesIO(body),
        headers={"Transfer-Encoding": "chunked"},
        environ_overrides={"wsgi.input_terminated": True},
    )

    assert (antwoord.status_code, antwoord.get_json()) == (
        413,
        {"fout": "Request Entity Too Large"},
    )
    assert (rijen(api), runs(api)) == ([], [])


# Rechten


def test_zonder_token_401_en_met_het_recht_van_de_vakanties_403(api):
    vakanties = maak_token(api, "vakanties-token", rechten=("vakanties:importeren",))
    body = json.dumps({"evenementen": [rij()]})

    assert roep(api, PAD, methode="PUT", data=body).status_code == 401
    assert roep(api, PAD, token=vakanties, methode="PUT", data=body).status_code == 403
    assert (rijen(api), runs(api)) == ([], [])


def test_het_recht_evenementen_importeren_mag_niet_bij_de_vakanties(api):
    body = json.dumps(
        {
            "schooljaar": "2026-2027",
            "vakanties": [{"naam": "x", "van": "2026-10-17", "tot": "2026-10-18"}],
        }
    )

    antwoord = roep(api, "/api/v1/bronnen/vakanties", token=token(api), methode="PUT", data=body)

    assert antwoord.status_code == 403


# lezen-mislukt voor uitdordrecht


def test_een_mislukte_lezing_van_uitdordrecht_wordt_een_eigen_run(api):
    antwoord = roep(
        api, MISLUKT, token=token(api), methode="POST", data=json.dumps({"reden": "site_geweigerd"})
    )

    assert antwoord.status_code == 201
    assert runs(api) == [("mislukt", {}, "site_geweigerd")]


def test_lezen_mislukt_van_uitdordrecht_vraagt_het_eigen_recht(api):
    vakanties = maak_token(api, "vakanties-token", rechten=("vakanties:importeren",))
    body = json.dumps({"reden": "site_leeg"})

    assert roep(api, MISLUKT, token=vakanties, methode="POST", data=body).status_code == 403
    rijksoverheid = "/api/v1/bronnen/rijksoverheid/lezen-mislukt"
    assert roep(api, rijksoverheid, token=token(api), methode="POST", data=body).status_code == 403
    assert runs(api) == []
