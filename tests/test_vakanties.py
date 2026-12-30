"""De import van vakanties door de API (M3-03, #91, ADR-017), per acceptatiecriterium.

Criterium 3 en de extra criteria over een chunked body (L1 en L4 uit de review van M3-02) staan hier; de
criteria 1, 2, 4 en 5 voor de hele keten (container, API, database en `/status`) staan in
`tests/test_integratie.py`. Namen zijn verzonnen, de klok staat vast (1 december 2026).
De API draait als `planner_api` (fixture `api`), dus een ontbrekend kolomrecht valt hier op.
"""

import io
import json
from datetime import date

import pytest
from sqlalchemy import select, text

from app.api import MAX_BODY, bronnen
from app.models import Logregel, Taakrun, Vakantie, db
from tests.hulp import RECHT, maak_token, roep

PAD = "/api/v1/bronnen/vakanties"
MISLUKT = "/api/v1/bronnen/rijksoverheid/lezen-mislukt"
JAAR = "2026-2027"
TAAK = "lezen_rijksoverheid"


def rij(naam="Testvakantie", van="2026-10-17", tot="2026-10-25"):
    return {"naam": naam, "van": van, "tot": tot}


def zet(api, vakanties, schooljaar=JAAR, token=None, **kw):
    """PUT met een JSON-body; zonder token maakt de helper er een met het recht van de import."""
    if token is None:  # één token per test, want de naam moet uniek zijn
        if not hasattr(api, "testtoken"):
            api.testtoken = maak_token(api, "test-token")
        token = api.testtoken
    body = json.dumps({"schooljaar": schooljaar, "vakanties": vakanties})
    return roep(api, PAD, token=token, methode="PUT", data=body, **kw)


def rijen(api):
    with api.web.app_context():
        vraag = select(Vakantie).order_by(Vakantie.bron_sleutel, Vakantie.id)
        return [
            (v.naam, v.van, v.tot, v.herkomst, v.bron_sleutel) for v in db.session.scalars(vraag)
        ]


def runs(api):
    with api.web.app_context():
        vraag = select(Taakrun).where(Taakrun.taak == TAAK).order_by(Taakrun.id)
        return [(r.status, r.aantallen, r.foutmelding) for r in db.session.scalars(vraag)]


def zet_rij(api, herkomst, naam="Testvakantie", van="2026-10-17", tot="2026-10-25"):
    """Een bestaande vakantie met deze herkomst, als de eigenaar van de database."""
    sleutel = None if herkomst == "hand" else f"{JAAR}:{naam.lower()}"
    with api.web.app_context():
        db.session.execute(
            text(
                "INSERT INTO vakantie (naam, van, tot, herkomst, bron_sleutel) "
                "VALUES (:naam, :van, :tot, :herkomst, :sleutel)"
            ),
            {"naam": naam, "van": van, "tot": tot, "herkomst": herkomst, "sleutel": sleutel},
        )
        db.session.commit()


AANTALLEN = ("ontvangen", "nieuw", "bijgewerkt", "overgeslagen", "ongeldig")


def tellers(antwoord):
    json_ = antwoord.get_json()
    assert set(json_) == set(AANTALLEN)
    return tuple(json_[k] for k in AANTALLEN)


# Nieuw, bijwerken en overslaan (criterium 2)


def test_nieuwe_vakanties_komen_erin_met_herkomst_import_en_een_sleutel_en_een_run(api):
    antwoord = zet(api, [rij(), rij("Proefvakantie", "2026-12-19", "2027-01-03")])

    assert antwoord.status_code == 200
    assert tellers(antwoord) == (2, 2, 0, 0, 0)
    assert rijen(api) == [
        (
            "Proefvakantie",
            date(2026, 12, 19),
            date(2027, 1, 3),
            "import",
            "2026-2027:proefvakantie",
        ),
        (
            "Testvakantie",
            date(2026, 10, 17),
            date(2026, 10, 25),
            "import",
            "2026-2027:testvakantie",
        ),
    ]
    assert runs(api) == [("geslaagd", dict(zip(AANTALLEN, (2, 2, 0, 0, 0), strict=True)), None)]


def test_een_tweede_lezing_zonder_verschil_telt_als_overgeslagen_en_wijzigt_niets(api):
    zet(api, [rij()])
    voor = rijen(api)

    antwoord = zet(api, [rij()])

    assert tellers(antwoord) == (1, 0, 0, 1, 0)
    assert rijen(api) == voor
    assert len(runs(api)) == 2  # elke aanroep is een run


def test_een_gelezen_vakantie_met_een_nieuwe_datum_of_naam_wordt_bijgewerkt(api):
    zet(api, [rij(), rij("Proefvakantie", "2026-12-19", "2027-01-03")])

    antwoord = zet(api, [rij(tot="2026-10-26"), rij("PROEFVAKANTIE", "2026-12-19", "2027-01-03")])

    assert tellers(antwoord) == (
        2,
        0,
        2,
        0,
        0,
    )  # dezelfde sleutel, ook als de hoofdletters verschillen
    assert rijen(api) == [
        (
            "PROEFVAKANTIE",
            date(2026, 12, 19),
            date(2027, 1, 3),
            "import",
            "2026-2027:proefvakantie",
        ),
        (
            "Testvakantie",
            date(2026, 10, 17),
            date(2026, 10, 26),
            "import",
            "2026-2027:testvakantie",
        ),
    ]


@pytest.mark.parametrize("herkomst", ["aangepast", "verwijderd"])
def test_een_aangepaste_of_verwijderde_vakantie_blijft_ongewijzigd_en_telt_als_overgeslagen(
    api, herkomst
):
    zet_rij(api, herkomst, van="2026-10-18", tot="2026-10-19")
    voor = rijen(api)

    antwoord = zet(api, [rij()])  # de bron geeft andere datums

    assert tellers(antwoord) == (1, 0, 0, 1, 0)
    assert rijen(api) == voor
    assert voor[0][3] == herkomst


def test_een_vakantie_met_de_hand_blijft_buiten_de_import_ook_met_dezelfde_naam(api):
    zet_rij(api, "hand", van="2026-10-18", tot="2026-10-19")

    antwoord = zet(api, [rij()])

    assert tellers(antwoord) == (
        1,
        1,
        0,
        0,
        0,
    )  # een eigen sleutel: de rij met de hand bestaat ernaast
    assert sorted(r[3] for r in rijen(api)) == ["hand", "import"]
    assert next(r for r in rijen(api) if r[3] == "hand")[1:3] == (
        date(2026, 10, 18),
        date(2026, 10, 19),
    )


def test_een_bewerker_die_tussen_lezen_en_schrijven_wijzigt_wint_van_de_import(api, monkeypatch):
    """De import zag herkomst `import`, maar de rij is inmiddels `aangepast`: het WHERE van de UPDATE vangt dat."""
    zet(api, [rij()])
    with api.web.app_context():
        oud = bronnen._bestaand(Vakantie, ["2026-2027:testvakantie"])
    zet_rij_aangepast = text("UPDATE vakantie SET herkomst = 'aangepast', naam = 'Door bewerker'")
    with api.web.app_context():
        db.session.execute(zet_rij_aangepast)
        db.session.commit()
    monkeypatch.setattr(
        bronnen, "_bestaand", lambda model, sleutels: oud
    )  # de stand van vóór de wijziging

    antwoord = zet(api, [rij(tot="2026-10-30")])

    assert tellers(antwoord) == (1, 0, 0, 1, 0)
    assert rijen(api)[0][0] == "Door bewerker"


def test_een_rij_die_tussen_lezen_en_schrijven_is_bijgekomen_telt_als_overgeslagen(
    api, monkeypatch
):
    """Twee imports tegelijk: de tweede INSERT botst op de sleutel en voegt niets toe."""
    zet(api, [rij()])
    monkeypatch.setattr(
        bronnen, "_bestaand", lambda model, sleutels: {}
    )  # de eerste zag de rij nog niet

    antwoord = zet(api, [rij(tot="2026-10-30")])

    assert tellers(antwoord) == (1, 0, 0, 1, 0)
    assert rijen(api)[0][2] == date(2026, 10, 25)


# Ongeldige rijen (criterium 3)

ONGELDIG = [
    pytest.param(rij(van="2026-10-26", tot="2026-10-25"), id="van na tot"),
    pytest.param(rij(naam="x" * 101), id="naam van 101 tekens"),
    pytest.param(rij(naam=""), id="lege naam"),
    pytest.param(rij(naam="  \t "), id="alleen witruimte"),
    pytest.param(rij(naam="Test\nvakantie"), id="regeleinde in de naam"),
    pytest.param(rij(naam="Test\x00vakantie"), id="nulteken in de naam"),
    pytest.param(rij(naam=123), id="naam is geen tekst"),
    pytest.param(rij(naam=None), id="naam is null"),
    pytest.param(rij(van="20261017"), id="datum zonder streepjes"),
    pytest.param(rij(van="2026-10-17T00:00:00Z"), id="datum met tijd"),
    pytest.param(rij(van="2026-13-01"), id="maand 13"),
    pytest.param(rij(tot="2026-02-30"), id="30 februari"),
    pytest.param(rij(van="\uff12\uff10\uff12\uff16-10-17"), id="datum met breedcijfers"),
    pytest.param(rij(van=20261017), id="datum is een getal"),
    pytest.param(rij(van=None), id="datum is null"),
    pytest.param({"naam": "Testvakantie", "van": "2026-10-17"}, id="tot ontbreekt"),
    pytest.param({**rij(), "extra": "x"}, id="extra veld"),
    pytest.param("Testvakantie", id="rij is tekst"),
    pytest.param(None, id="rij is null"),
    pytest.param([rij()], id="rij is een lijst"),
    pytest.param(rij(naam="\u0130" * 100), id="sleutel boven 200 tekens"),
]


@pytest.mark.parametrize("slecht", ONGELDIG)
def test_een_ongeldige_rij_telt_als_ongeldig_en_de_rest_gaat_door(api, slecht):
    antwoord = zet(api, [rij("Proefvakantie", "2026-12-19", "2027-01-03"), slecht, rij()])

    assert antwoord.status_code == 200
    assert tellers(antwoord) == (3, 2, 0, 0, 1)
    assert [r[0] for r in rijen(api)] == ["Proefvakantie", "Testvakantie"]


# Het venster van het schooljaar: `van` vanaf 1 juli, `tot` tot en met 30 september (#118)

VENSTER = [
    pytest.param(rij(van="2026-07-01", tot="2026-07-10"), 1, id="van op de eerste dag"),
    pytest.param(rij(van="2026-06-30", tot="2026-07-10"), 0, id="van een dag te vroeg"),
    pytest.param(rij(van="2027-09-01", tot="2027-09-30"), 1, id="tot op de laatste dag"),
    pytest.param(rij(van="2027-09-01", tot="2027-10-01"), 0, id="tot een dag te laat"),
]


@pytest.mark.parametrize(("slecht_of_goed", "nieuw"), VENSTER)
def test_een_vakantie_telt_alleen_binnen_het_venster_van_haar_schooljaar(
    api, slecht_of_goed, nieuw
):
    antwoord = zet(api, [slecht_of_goed, rij("Proefvakantie", "2026-12-19", "2027-01-03")])

    assert tellers(antwoord) == (2, 1 + nieuw, 0, 0, 1 - nieuw)
    assert len(rijen(api)) == 1 + nieuw


def test_een_naam_van_precies_100_tekens_en_met_witruimte_eromheen_is_geldig_en_wordt_gestript(api):
    antwoord = zet(api, [rij(naam="  " + "x" * 100 + " \t")])

    assert tellers(antwoord) == (1, 1, 0, 0, 0)
    assert rijen(api)[0][0] == "x" * 100


def test_een_naam_met_markup_wordt_als_platte_tekst_bewaard(api):
    zet(api, [rij(naam="<b>Test</b> & 'vakantie'")])

    assert rijen(api)[0][0] == "<b>Test</b> & 'vakantie'"  # de sjablonen coderen hem bij het tonen


def test_dezelfde_naam_twee_keer_in_een_aanroep_telt_de_tweede_als_ongeldig(api):
    antwoord = zet(api, [rij(), rij("TESTVAKANTIE", "2026-11-01", "2026-11-02")])

    assert tellers(antwoord) == (2, 1, 0, 0, 1)
    assert rijen(api)[0][1:3] == (date(2026, 10, 17), date(2026, 10, 25))  # de eerste wint


def test_alleen_ongeldige_rijen_geven_toch_200_en_een_run_zonder_wijziging(api):
    antwoord = zet(api, [rij(naam="")])

    assert tellers(antwoord) == (1, 0, 0, 0, 1)
    assert rijen(api) == []
    assert len(runs(api)) == 1


# Een ongeldige vorm: 422, zonder wijziging


def zonder_wijziging(api):
    assert rijen(api) == []
    assert runs(api) == []


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"", id="leeg"),
        pytest.param(b"geen json", id="geen JSON"),
        pytest.param(b"\xff\xfe{}", id="geen UTF-8"),
        pytest.param(b"[1, 2]", id="een lijst"),
        pytest.param(b'"tekst"', id="een tekst"),
        pytest.param(b"null", id="null"),
        pytest.param(b"{}", id="leeg object"),
        pytest.param(b'{"schooljaar": "2026-2027"}', id="vakanties ontbreken"),
        pytest.param(b'{"vakanties": []}', id="schooljaar ontbreekt"),
        pytest.param(b'{"schooljaar": "2026-2027", "vakanties": [], "extra": 1}', id="extra veld"),
        pytest.param(b'{"schooljaar": "2026-2027", "vakanties": []}', id="geen vakanties"),
        pytest.param(b'{"schooljaar": "2026-2027", "vakanties": {}}', id="vakanties is een object"),
        pytest.param(b'{"schooljaar": "2026-2027", "vakanties": "x"}', id="vakanties is tekst"),
        pytest.param(b"[" * 200_000, id="te diep genest"),
        pytest.param(b'{"schooljaar": 20262027, "vakanties": [{}]}', id="schooljaar is een getal"),
        pytest.param(
            b'{"schooljaar": "2026-2027", "vakanties": [' + b"1," * 99 + b"1,1]}",
            id="101 vakanties",
        ),
        pytest.param(
            b'{"schooljaar": "2026-2027", "vakanties": [' + b"1" * 5000 + b"]}",
            id="getal met 5000 cijfers",
        ),
    ],
)
def test_een_ongeldige_vorm_geeft_422_zonder_wijziging(api, body):
    waarde = maak_token(api)

    antwoord = roep(api, PAD, token=waarde, methode="PUT", data=body)

    assert (antwoord.status_code, antwoord.get_json()) == (422, {"fout": "Unprocessable Entity"})
    zonder_wijziging(api)


@pytest.mark.parametrize(
    "schooljaar",
    ["2026-2028", "2026-2026", "2027-2026", "26-27", "2026-2027 ", " 2026-2027", "2026/2027",
     "\uff12\uff10\uff12\uff16-\uff12\uff10\uff12\uff17", "2026-20277", "", "0000-0001"],
)  # fmt: skip
def test_een_ongeldig_schooljaar_geeft_422(api, schooljaar):
    assert zet(api, [rij()], schooljaar=schooljaar).status_code == 422
    zonder_wijziging(api)


def test_precies_100_vakanties_mag_en_101_niet(api):
    def namen(aantal):
        return [rij(naam=f"Testvakantie {n:03d}") for n in range(aantal)]

    assert zet(api, namen(101)).status_code == 422
    zonder_wijziging(api)
    assert tellers(zet(api, namen(100))) == (100, 100, 0, 0, 0)


# Rechten: 401 en 403, en de rest van de aanroep komt pas daarna


def test_zonder_token_401_en_met_een_ander_recht_403_en_er_verandert_niets(api):
    ander = maak_token(api, "ander-token", rechten=("site:importeren",))
    body = json.dumps({"schooljaar": JAAR, "vakanties": [rij()]})

    geen = roep(api, PAD, methode="PUT", data=body)
    fout = roep(api, PAD, token=ander, methode="PUT", data=body)

    assert (geen.status_code, fout.status_code) == (401, 403)
    zonder_wijziging(api)
    with api.web.app_context():
        reden = db.session.scalars(
            select(Logregel.gegevens).where(Logregel.actie == "api.geweigerd").order_by(Logregel.id)
        ).all()
    assert reden == [{"reden": "onbekend"}, {"reden": "recht"}]


def test_het_recht_vakanties_importeren_is_genoeg_en_andere_methoden_geven_405(api):
    waarde = maak_token(api, rechten=(RECHT,))

    assert roep(api, PAD, token=waarde, methode="GET").status_code == 405
    assert roep(api, PAD, token=waarde, methode="POST", data=b"{}").status_code == 405
    assert roep(api, PAD, token=waarde, methode="DELETE").status_code == 405


def test_een_geslaagde_import_schrijft_geen_logregel(api):
    zet(api, [rij()])

    with api.web.app_context():
        assert db.session.scalars(select(Logregel.actie)).all() == ["token.aangemaakt"]


# De grootte: 2 MiB (L1 en L4 uit de review van M3-02)


def opgevuld(grootte):
    """Een geldige import met witruimte erachter tot precies `grootte` bytes."""
    kern = json.dumps({"schooljaar": JAAR, "vakanties": [rij()]}).encode()
    return kern + b" " * (grootte - len(kern))


def chunked(api, token, body):
    """Een body zonder Content-Length, zoals Gunicorn hem doorgeeft (wsgi.input_terminated)."""
    return roep(
        api,
        PAD,
        token=token,
        methode="PUT",
        input_stream=io.BytesIO(body),
        headers={"Transfer-Encoding": "chunked"},
        environ_overrides={"wsgi.input_terminated": True},
    )


def test_een_chunked_body_van_2_mib_plus_1_byte_geeft_413_als_json_en_wijzigt_niets(api):
    waarde = maak_token(api)

    antwoord = chunked(api, waarde, opgevuld(MAX_BODY + 1))

    assert (antwoord.status_code, antwoord.get_json()) == (
        413,
        {"fout": "Request Entity Too Large"},
    )
    zonder_wijziging(api)


def test_een_body_van_precies_2_mib_wordt_gelezen(api):
    antwoord = roep(api, PAD, token=maak_token(api), methode="PUT", data=opgevuld(MAX_BODY))

    assert antwoord.status_code == 200
    assert tellers(antwoord) == (1, 1, 0, 0, 0)


def test_een_body_van_2_mib_plus_1_byte_met_lengte_geeft_413_als_json(api):
    antwoord = roep(api, PAD, token=maak_token(api), methode="PUT", data=opgevuld(MAX_BODY + 1))

    assert (antwoord.status_code, antwoord.get_json()) == (
        413,
        {"fout": "Request Entity Too Large"},
    )
    zonder_wijziging(api)


def test_een_chunked_body_onder_de_grens_wordt_gelezen(api):
    antwoord = chunked(api, maak_token(api), opgevuld(MAX_BODY - 1))

    assert antwoord.status_code == 200


def test_een_chunked_body_van_precies_2_mib_geeft_413_omdat_het_einde_niet_te_zien_is(api):
    """Werkzeug kan een body van precies de grens niet van een langere onderscheiden. Streng is veilig."""
    antwoord = chunked(api, maak_token(api), opgevuld(MAX_BODY))

    assert antwoord.status_code == 413
    zonder_wijziging(api)


# lezen-mislukt


@pytest.mark.parametrize(
    "reden", ["site_onbereikbaar", "site_geweigerd", "site_onleesbaar", "site_leeg"]
)
def test_een_mislukte_lezing_wordt_een_run_met_de_reden(api, reden):
    waarde = maak_token(api)

    antwoord = roep(api, MISLUKT, token=waarde, methode="POST", data=json.dumps({"reden": reden}))

    assert (antwoord.status_code, antwoord.get_json()) == (201, {})
    assert runs(api) == [("mislukt", {}, reden)]
    assert rijen(api) == []


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b'{"reden": "veiligheidsgrens"}', id="reden van een andere taak"),
        pytest.param(
            b'{"reden": "De planner geeft een fout; wachtwoord=geheim"}', id="vrije tekst"
        ),
        pytest.param(b'{"reden": ["site_leeg"]}', id="lijst"),
        pytest.param(b'{"reden": null}', id="null"),
        pytest.param(b'{"reden": "site_leeg", "extra": 1}', id="extra veld"),
        pytest.param(b"{}", id="geen reden"),
        pytest.param(b'"site_leeg"', id="tekst"),
        pytest.param(b"geen json", id="geen JSON"),
        pytest.param(b"", id="leeg"),
    ],
)
def test_een_andere_reden_of_vorm_geeft_422_zonder_run(api, body):
    waarde = maak_token(api)

    antwoord = roep(api, MISLUKT, token=waarde, methode="POST", data=body)

    assert antwoord.status_code == 422
    assert runs(api) == []


def test_een_onbekende_bron_geeft_403_voor_elk_geldig_token(api):
    """Ook een token met het recht van een bekende bron komt niet door: geen bron, geen recht."""
    body = json.dumps({"reden": "site_leeg"})

    for rechten in (("site:importeren",), (RECHT,)):
        waarde = maak_token(api, f"token-{len(rechten[0])}", rechten=rechten)
        for bron in ("wordpress", "onbekend"):
            pad = f"/api/v1/bronnen/{bron}/lezen-mislukt"
            antwoord = roep(api, pad, token=waarde, methode="POST", data=body)
            assert antwoord.status_code == 403, (rechten, bron)
    assert runs(api) == []


def test_lezen_mislukt_vraagt_het_recht_van_de_bron_en_een_token(api):
    ander = maak_token(api, "ander-token", rechten=("site:importeren",))
    body = json.dumps({"reden": "site_leeg"})

    assert roep(api, MISLUKT, methode="POST", data=body).status_code == 401
    assert roep(api, MISLUKT, token=ander, methode="POST", data=body).status_code == 403
    assert runs(api) == []


def test_lezen_mislukt_geeft_413_bij_een_te_grote_body_ook_chunked(api):
    waarde = maak_token(api)
    groot = b'{"reden": "' + b"x" * MAX_BODY + b'"}'

    antwoord = roep(
        api,
        MISLUKT,
        token=waarde,
        methode="POST",
        input_stream=io.BytesIO(groot),
        headers={"Transfer-Encoding": "chunked"},
        environ_overrides={"wsgi.input_terminated": True},
    )

    assert antwoord.status_code == 413
    assert runs(api) == []
