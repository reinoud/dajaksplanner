"""De kant van de planner bij het lezen van dajaks.nl (M4-02, #160, ADR-012), per acceptatiecriterium.

De API draait als `planner_api` (fixture `api`), dus een ontbrekend kolomrecht valt hier op. Gegevens die een
rol zelf niet mag zetten, zet de eigenaar van de database klaar. Namen zijn verzonnen. De klok van `api` staat op
di 2026-12-01, dus `van_site_weg_op` krijgt die datum; het venster van de tests loopt van 2026-01-01 tot en met
2028-06-30. De standaardactiviteit begint op za 2027-03-06 en valt in elk venster van de tests.
De rechten en de migratie (`0018`) staan onderaan en in `tests/test_migraties.py`.
"""

import io
import json
from datetime import date, time
from pathlib import Path

import pytest
import yaml
from sqlalchemy import select, text

from app.api import MAX_BODY, site
from app.domein import dashboard
from app.domein import kalender as kal
from app.models import Logregel, Taakrun, db
from tests.hulp import maak_token, roep

PAD = "/api/v1/site/activiteiten"
LEES = "/api/v1/site/leesverzoek"
MISLUKT = "/api/v1/bronnen/wordpress/lezen-mislukt"
RECHT = "site:importeren"
TAAK = "lezen_wordpress"
VANDAAG = date(2026, 12, 1)
VAN, TOT = "2026-01-01", "2028-06-30"
AANTALLEN = ("ontvangen", "nieuw", "bijgewerkt", "gepubliceerd", "verdwenen", "ongeldig")


def act(wp_id=1, /, **kw):
    """Een geldige activiteit zoals de container hem doorgeeft."""
    return {
        "wp_id": wp_id,
        "titel": "Proefles vlakwater",
        "niveau": 1,
        "start": "2027-03-06T10:00",
        "eind": "2027-03-06T12:00",
        "hele_dag": False,
        "beschrijving": "Een verzonnen proefles.",
        "locatie": 11,
        "organisator": 21,
        "categorieen": [31],
        "tags": [41],
        "link": "https://example.test/proefles",
        **kw,
    }


def lijsten(**kw):
    """De keuzelijsten van de site; `categorieen` kent testcategorie (31) en clubtochten (32)."""
    return {
        "categorieen": [
            {"wp_id": 31, "naam": "testcategorie"},
            {"wp_id": 32, "naam": "Clubtochten"},
        ],
        "tags": [{"wp_id": 41, "naam": "testtag"}],
        "locaties": [{"wp_id": 11, "naam": "Testlocatie"}],
        "organisatoren": [{"wp_id": 21, "naam": "Testorganisator A"}],
        **kw,
    }


def token(api):
    if not hasattr(api, "testtoken"):  # één token per test, want de naam moet uniek zijn
        api.testtoken = maak_token(api, "test-wordpress", rechten=(RECHT,))
    return api.testtoken


def body_van(activiteiten, keuzelijsten=None, van=VAN, tot=TOT):
    return json.dumps(
        {
            "van": van,
            "tot": tot,
            "activiteiten": activiteiten,
            "keuzelijsten": lijsten() if keuzelijsten is None else keuzelijsten,
        }
    )


def zet(api, activiteiten, **kw):
    return roep(api, PAD, token=token(api), methode="PUT", data=body_van(activiteiten, **kw))


def tellers(antwoord):
    assert antwoord.status_code == 200, antwoord.get_data(as_text=True)[:200]
    json_ = antwoord.get_json()
    assert set(json_) == set(AANTALLEN)
    return tuple(json_[k] for k in AANTALLEN)


def sql(api, vraag, **p):
    """SQL als eigenaar; geeft de rijen als dicts, of None bij een opdracht zonder rijen."""
    with api.web.app_context():
        r = db.session.execute(text(vraag), p)
        db.session.commit()
        return [dict(x) for x in r.mappings()] if r.returns_rows else None


def activiteiten(api):
    return sql(api, "SELECT * FROM activiteit ORDER BY wp_id NULLS FIRST, id")


def een(api, wp_id=1):
    (rij,) = sql(api, "SELECT * FROM activiteit WHERE wp_id = :w", w=wp_id)
    return rij


def keuzes(api):
    return sql(api, "SELECT soort, wp_id, naam FROM keuze ORDER BY soort, wp_id")


def runs(api):
    with api.web.app_context():
        vraag = select(Taakrun).where(Taakrun.taak == TAAK).order_by(Taakrun.id)
        return [(r.status, r.aantallen, r.foutmelding) for r in db.session.scalars(vraag)]


def zet_bekend(api, wp_id, status="op_de_site", datum="2027-03-06", **kw):
    """Een bekende activiteit met dit wp_id, als de eigenaar; `kw` overschrijft kolommen."""
    waarden = {
        "wp_id": wp_id,
        "status": status,
        "datum": datum,
        "einddatum": datum,
        "naam": f"Oude naam {wp_id}",
        "commissie": "",
        "soort": "overig",
        "jaar": int(datum[:4]),
        **kw,
    }
    sql(
        api,
        f"INSERT INTO activiteit ({', '.join(waarden)}) VALUES ({', '.join(':' + k for k in waarden)})",
        **waarden,
    )


def test_het_antwoord_heeft_de_velden_uit_de_specificatie(api):
    schema = yaml.safe_load(Path("app/api/openapi.yaml").read_text(encoding="utf-8"))["components"][
        "schemas"
    ]
    antwoord = zet(api, [act()]).get_json()
    assert (
        set(antwoord)
        == set(schema["SiteAantallen"]["properties"])
        == set(schema["SiteAantallen"]["required"])
    )
    assert set(antwoord) == set(AANTALLEN)
    assert (
        roep(api, LEES, token=token(api)).get_json().keys()
        == schema["Leesverzoek"]["properties"].keys()
    )


# Criterium 1: bekend bijwerken, onbekend nieuw, keuzelijsten en aantallen


def test_een_onbekende_activiteit_wordt_nieuw_op_de_site_met_soort_overig_en_een_lege_commissie(
    api,
):
    antwoord = zet(api, [act(7, titel="Proefles vlakwater", niveau=2)])

    assert tellers(antwoord) == (1, 1, 0, 0, 0, 0)
    (rij,) = activiteiten(api)
    assert (rij["wp_id"], rij["naam"], rij["status"], rij["soort"], rij["commissie"]) == (
        7, "Proefles vlakwater", "op_de_site", "overig", "",
    )  # fmt: skip
    assert (rij["datum"], rij["einddatum"], rij["begin"], rij["eind"]) == (
        date(2027, 3, 6), date(2027, 3, 6), time(10, 0), time(12, 0),
    )  # fmt: skip
    assert (rij["jaar"], rij["volgnummer"], rij["niveau"], rij["wekelijks"]) == (2027, 1, 2, False)
    assert (rij["vaste_activiteit_id"], rij["van_site_weg_op"], rij["eigen_datum"]) == (
        None,
        None,
        False,
    )
    assert rij["beschrijving"] == "Een verzonnen proefles."


def test_een_hele_dag_bewaart_geen_tijden_en_een_activiteit_van_meer_dagen_haar_einddatum(api):
    zet(api, [act(1, hele_dag=True, start="2027-03-06T00:00", eind="2027-03-08T00:00")])

    rij = een(api)
    assert (rij["datum"], rij["einddatum"], rij["begin"], rij["eind"]) == (
        date(2027, 3, 6), date(2027, 3, 8), None, None,
    )  # fmt: skip


def test_een_bekende_activiteit_wordt_bijgewerkt_en_een_concept_telt_als_gepubliceerd(api):
    zet_bekend(
        api, 7, status="concept", commissie="Opleidingen", soort="training", volgnummer=3, jaar=2026
    )
    antwoord = zet(
        api,
        [act(7, titel="Nieuwe naam", niveau=3, start="2027-04-03T09:30", eind="2027-04-03T11:00")],
    )

    assert tellers(antwoord) == (1, 0, 1, 1, 0, 0)
    rij = een(api, 7)
    assert (rij["naam"], rij["status"], rij["niveau"], rij["datum"], rij["begin"]) == (
        "Nieuwe naam", "op_de_site", 3, date(2027, 4, 3), time(9, 30),
    )  # fmt: skip
    # Wat de site niet kent, blijft: commissie en soort van de planner, en de sleutel van het idee.
    assert (rij["commissie"], rij["soort"], rij["jaar"], rij["volgnummer"]) == (
        "Opleidingen", "training", 2026, 3,
    )  # fmt: skip
    assert len(activiteiten(api)) == 1


def test_een_tweede_lezing_zonder_verschil_wijzigt_niets_en_telt_niet_als_bijgewerkt(api):
    zet(api, [act(1), act(2, titel="Proeftocht")])
    voor = activiteiten(api)

    assert tellers(zet(api, [act(1), act(2, titel="Proeftocht")])) == (2, 0, 0, 0, 0, 0)
    assert activiteiten(api) == voor


@pytest.mark.parametrize(
    "nieuw",
    [
        {"titel": "Andere naam"},
        {"niveau": 0},
        {"start": "2027-03-06T09:00"},
        {"eind": "2027-03-07T12:00"},
        {"hele_dag": True},
        {"beschrijving": ""},
        {"categorieen": [32]},
    ],
    ids=["titel", "niveau", "start", "eind", "hele dag", "beschrijving", "wekelijks"],
)
def test_elk_verschil_met_de_site_telt_als_bijgewerkt(api, nieuw):
    zet(api, [act(1)])

    assert tellers(zet(api, [act(1, **nieuw)])) == (1, 0, 1, 0, 0, 0)


# Criterium M4-04: de keuzes van een activiteit van de site worden bewaard


def keuzes_van(api, wp_id=1):
    rij = een(api, wp_id)
    return {k: rij[k] for k in ("categorieen", "tags", "locatie", "organisator")}


def test_de_lezing_bewaart_de_keuzes_van_een_nieuwe_en_een_bekende_activiteit(api):
    zet(api, [act(1, categorieen=[32, 31, 31], tags=[], locatie=None)])

    assert keuzes_van(api) == {
        "categorieen": [31, 32],
        "tags": [],
        "locatie": None,
        "organisator": 21,
    }
    assert tellers(zet(api, [act(1, categorieen=[31], tags=[41], locatie=11, organisator=None)])) == (
        1, 0, 1, 0, 0, 0,
    )  # fmt: skip
    assert keuzes_van(api) == {
        "categorieen": [31],
        "tags": [41],
        "locatie": 11,
        "organisator": None,
    }


def test_de_lezing_bewaart_ook_een_id_dat_niet_in_de_keuzelijsten_staat(api):
    zet(api, [act(1, categorieen=[999], tags=[998], locatie=997, organisator=996)])

    assert keuzes_van(api) == {
        "categorieen": [999],
        "tags": [998],
        "locatie": 997,
        "organisator": 996,
    }


def test_een_andere_volgorde_of_een_dubbel_id_telt_niet_als_verschil(api):
    zet(api, [act(1, categorieen=[31, 32])])

    assert tellers(zet(api, [act(1, categorieen=[32, 31, 32])])) == (1, 0, 0, 0, 0, 0)


def test_de_lezing_laat_de_keuzes_van_een_ongeldige_activiteit_staan(api):
    zet(api, [act(1)])

    assert tellers(zet(api, [act(1, categorieen=["x"], tags=[1])])) == (1, 0, 0, 0, 0, 1)
    assert keuzes_van(api)["tags"] == [41]


def test_een_op_de_site_activiteit_wordt_niet_nog_eens_gepubliceerd(api):
    zet_bekend(api, 7, status="op_de_site", naam="Proefles vlakwater", datum="2027-03-06")

    antwoord = zet(api, [act(7, beschrijving="Anders")])

    assert tellers(antwoord) == (1, 0, 1, 0, 0, 0)


def test_de_keuzelijsten_worden_vervangen_door_wat_de_site_geeft(api):
    zet(api, [], keuzelijsten=lijsten())
    assert {(k["soort"], k["wp_id"], k["naam"]) for k in keuzes(api)} == {
        ("categorie", 31, "testcategorie"), ("categorie", 32, "Clubtochten"), ("tag", 41, "testtag"),
        ("locatie", 11, "Testlocatie"), ("organisator", 21, "Testorganisator A"),
    }  # fmt: skip

    zet(
        api,
        [],
        keuzelijsten=lijsten(
            categorieen=[],
            tags=[{"wp_id": 42, "naam": "andere tag"}],
            organisatoren=[{"wp_id": 22, "naam": "Testorganisator B"}],
        ),
    )

    assert [(k["soort"], k["wp_id"], k["naam"]) for k in keuzes(api)] == [
        ("locatie", 11, "Testlocatie"), ("organisator", 22, "Testorganisator B"), ("tag", 42, "andere tag"),
    ]  # fmt: skip


def test_de_aantallen_staan_als_run_in_taakrun_en_er_komt_geen_logregel(api):
    zet_bekend(api, 7, status="concept")
    zet_bekend(api, 8)
    zet(
        api, [act(1), act(7), act(5, wp_id="x")]
    )  # nieuw, bijgewerkt en gepubliceerd; 8 verdwijnt; 1 ongeldig

    assert runs(api) == [("geslaagd", dict(zip(AANTALLEN, (3, 1, 1, 1, 1, 1), strict=True)), None)]
    with api.web.app_context():
        assert db.session.scalars(select(Logregel.actie)).all() == ["token.aangemaakt"]


# Criterium 2: alleen de categorie clubtochten is een wekelijkse tocht


@pytest.mark.parametrize(
    "categorieen, wekelijks",
    [
        ([32], True),
        ([32, 32], True),
        ([31, 32], False),
        ([31], False),
        ([], False),
        ([999], False),  # staat niet in de keuzelijst
        ([32, 999], False),
    ],
    ids=[
        "alleen clubtochten",
        "tweemaal",
        "met een andere",
        "andere",
        "geen",
        "onbekend",
        "met onbekend",
    ],
)
def test_alleen_de_categorie_clubtochten_maakt_een_wekelijkse_tocht(api, categorieen, wekelijks):
    zet(api, [act(1, categorieen=categorieen)])

    assert een(api)["wekelijks"] is wekelijks


def test_de_naam_clubtochten_wordt_in_kleine_letters_vergeleken(api):
    for naam in ("clubtochten", "CLUBTOCHTEN", "Clubtochten"):
        zet(
            api,
            [act(1, categorieen=[32])],
            keuzelijsten=lijsten(categorieen=[{"wp_id": 32, "naam": naam}]),
        )
        assert een(api)["wekelijks"] is True, naam
    zet(
        api,
        [act(1, categorieen=[32])],
        keuzelijsten=lijsten(categorieen=[{"wp_id": 32, "naam": "clubtocht"}]),
    )
    assert een(api)["wekelijks"] is False


def test_een_wekelijkse_tocht_staat_niet_in_kalender_dashboard_en_waarschuwingen(api):
    zet(
        api,
        [act(1, titel="Clubtocht dinsdag", categorieen=[32]), act(2, titel="Proefles vlakwater")],
    )
    assert [a["wekelijks"] for a in activiteiten(api)] == [True, False]

    with api.web.app_context():
        # `api` heeft de klok al gezet; `dashboard` en `kalender` lezen als eigenaar van de database.
        regels = kal.laad(date(2027, 1, 1), date(2027, 12, 31))
        assert [r.tekst for r in regels if r.soort == "activiteit"] == ["Proefles vlakwater"]
        assert [r.tekst for r in dashboard.komende_waarschuwingen(VANDAAG)] == [
            "Proefles vlakwater"
        ]
        maart = dict(dashboard.aantallen(VANDAAG))[date(2027, 3, 1)]
        assert sum(maart) == 1  # de tocht niet; de proefles als `op_de_site`


def test_een_gewone_activiteit_van_de_site_telt_wel_mee_in_de_waarschuwingen(api):
    zet(api, [act(1)])  # zonder vakanties in de database geeft elke dag W7

    with api.web.app_context():
        uit = dashboard.komende_waarschuwingen(VANDAAG)
    assert [(r.tekst, r.status) for r in uit] == [("Proefles vlakwater", "op_de_site")]


# Criterium 3: een activiteit die de site niet meer geeft


def test_een_ontbrekende_activiteit_krijgt_van_site_weg_op_en_blijft_bestaan(api):
    zet(api, [act(1), act(2, titel="Proeftocht")])

    antwoord = zet(api, [act(1)])  # bekend 2, ontvangen 1: precies de helft

    assert tellers(antwoord) == (1, 0, 0, 0, 1, 0)
    assert een(api, 2)["van_site_weg_op"] == VANDAAG
    assert een(api, 2)["naam"] == "Proeftocht"
    assert een(api, 1)["van_site_weg_op"] is None


def test_een_activiteit_die_terugkomt_krijgt_haar_datum_weer_leeg_en_telt_als_bijgewerkt(api):
    zet(api, [act(1), act(2)])
    zet(api, [act(1)])

    assert tellers(zet(api, [act(1), act(2)])) == (2, 0, 1, 0, 0, 0)
    assert een(api, 2)["van_site_weg_op"] is None


def test_een_activiteit_die_al_weg_is_telt_niet_nog_eens_als_verdwenen(api):
    zet(api, [act(1), act(2)])
    zet(api, [act(1)])

    assert tellers(zet(api, [act(1)])) == (1, 0, 0, 0, 0, 0)
    assert een(api, 2)["van_site_weg_op"] == VANDAAG


def test_alleen_een_begindatum_in_het_venster_telt_voor_verdwenen(api):
    zet_bekend(api, 1, datum="2027-03-06")
    zet_bekend(api, 2, datum="2027-03-07")
    zet_bekend(api, 3, datum="2026-12-31")  # de dag voor het venster
    zet_bekend(api, 4, datum="2027-07-01")  # de dag erna
    zet_bekend(api, 5, datum="2027-01-01")  # eerste dag
    zet_bekend(api, 6, datum="2027-06-30")  # laatste dag

    antwoord = zet(
        api, [act(1), act(2)], van="2027-01-01", tot="2027-06-30"
    )  # 4 bekend, 2 ontvangen

    assert tellers(antwoord) == (2, 0, 2, 0, 2, 0)  # 5 en 6 verdwijnen; 3 en 4 horen er niet bij
    assert {a["wp_id"]: a["van_site_weg_op"] for a in activiteiten(api)} == {
        1: None, 2: None, 3: None, 4: None, 5: VANDAAG, 6: VANDAAG,
    }  # fmt: skip


def test_een_ongeldige_activiteit_met_een_geldig_wp_id_telt_niet_als_verdwenen(api):
    zet(api, [act(1), act(2)])

    antwoord = zet(api, [act(1), act(2, niveau=4)])

    assert tellers(antwoord) == (2, 0, 0, 0, 0, 1)
    assert een(api, 2)["van_site_weg_op"] is None
    assert een(api, 2)["niveau"] == 1  # de ongeldige wijzigt niets


# Criterium 4: de veiligheidsgrens


def test_precies_de_helft_van_de_bekende_mag_en_een_minder_niet(api):
    zet(api, [act(n) for n in (1, 2, 3, 4)])

    assert tellers(zet(api, [act(1), act(2)])) == (2, 0, 0, 0, 2, 0)  # 4 bekend, 2 ontvangen
    # Nu zijn 1 en 2 bekend (3 en 4 zijn weg): de helft is 1.
    assert zet(api, [act(1)]).status_code == 200
    assert een(api, 2)["van_site_weg_op"] == VANDAAG


def test_minder_dan_de_helft_geeft_409_zonder_enige_verandering_en_een_run_met_de_reden(api):
    zet(api, [act(n, titel=f"Proef {n}") for n in (1, 2, 3, 4)])
    voor = (activiteiten(api), keuzes(api))

    antwoord = zet(
        api,
        [act(1, titel="Gewijzigd"), act(50)],
        keuzelijsten=lijsten(tags=[{"wp_id": 42, "naam": "x"}]),
    )

    assert (antwoord.status_code, antwoord.get_json()) == (409, {"fout": "Conflict"})
    assert (activiteiten(api), keuzes(api)) == voor
    assert runs(api)[-1] == ("mislukt", {}, "veiligheidsgrens")
    assert [r[0] for r in runs(api)] == ["geslaagd", "mislukt"]


@pytest.mark.parametrize(
    "bekend, ontvangen, mag",
    [
        (1, 0, False),
        (2, 1, True),
        (3, 1, False),
        (3, 2, True),
        (5, 2, False),
        (5, 3, True),
        (100, 49, False),
        (100, 50, True),
    ],
)
def test_de_veiligheidsgrens_op_elke_rand(api, bekend, ontvangen, mag):
    for n in range(1, bekend + 1):
        zet_bekend(api, n)

    antwoord = zet(api, [act(n) for n in range(1, ontvangen + 1)])

    assert (antwoord.status_code == 200) is mag


def test_zonder_bekende_activiteiten_in_het_venster_geldt_de_grens_niet(api):
    zet_bekend(api, 1, datum="2029-01-01")  # buiten het venster
    zet_bekend(api, 2, van_site_weg_op="2026-11-01")  # al weg

    assert tellers(zet(api, [])) == (0, 0, 0, 0, 0, 0)  # een lege lijst met lege keuzelijsten
    assert runs(api)[-1][0] == "geslaagd"


def test_alleen_wat_de_planner_al_kende_telt_voor_de_grens(api):
    zet(api, [act(n) for n in (1, 2, 3, 4)])

    antwoord = zet(
        api, [act(n) for n in (10, 11, 12, 13)]
    )  # allemaal nieuw: van de bekende kwam er geen

    assert antwoord.status_code == 409
    assert len(activiteiten(api)) == 4


def test_een_ongeldige_activiteit_met_een_geldig_wp_id_telt_mee_voor_de_grens(api):
    for n in (1, 2):
        zet_bekend(api, n)

    antwoord = zet(api, [act(1, titel="")])  # ongeldig, maar de site gaf haar wel

    assert tellers(antwoord) == (1, 0, 0, 0, 1, 1)


def test_de_grens_telt_ook_een_wekelijkse_tocht_mee(api):
    zet(api, [act(1, categorieen=[32]), act(2, categorieen=[32]), act(3)])

    assert zet(api, [act(3)]).status_code == 409  # 1 van de 3


# Criterium 5: 413 en 422, nooit 500


def test_een_body_boven_2_mib_geeft_413_en_wijzigt_niets(api):
    kern = body_van([act()]).encode()
    body = kern + b" " * (MAX_BODY + 1 - len(kern))

    antwoord = roep(api, PAD, token=token(api), methode="PUT", data=body)

    assert (antwoord.status_code, antwoord.get_json()) == (
        413,
        {"fout": "Request Entity Too Large"},
    )
    assert (activiteiten(api), keuzes(api), runs(api)) == ([], [], [])


def test_een_chunked_body_van_2_mib_geeft_413_en_wijzigt_niets(api):
    kern = body_van([act()]).encode()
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
    assert (activiteiten(api), keuzes(api), runs(api)) == ([], [], [])


def test_een_body_van_precies_2_mib_met_lengte_wordt_gelezen(api):
    kern = body_van([act()]).encode()
    body = kern + b" " * (MAX_BODY - len(kern))

    assert roep(api, PAD, token=token(api), methode="PUT", data=body).status_code == 200


def test_de_ergste_body_met_het_maximum_aantal_activiteiten_is_te_groot_en_geeft_413(api):
    """De 413 is het vangnet voor de grootte (ADR-012, Grens van de lezing): het maximum van 2000 activiteiten
    past niet onder 2 MiB als titel, beschrijving en link vol zijn en elk teken 2 bytes kost (UTF-8)."""

    def vol(n):
        return act(
            9000000000000000000 + n,
            titel="é" * 100,
            beschrijving="é" * 2000,
            link="https://dajaks.example/" + "é" * 477,
            locatie=123456,
            organisator=654321,
            categorieen=[101, 102, 103],
            tags=[201, 202, 203, 204, 205],
        )

    groot = {
        k: [{"wp_id": 1000 + i, "naam": "é" * 30} for i in range(aantal)]
        for k, aantal in (
            ("categorieen", 20),
            ("tags", 50),
            ("locaties", 20),
            ("organisatoren", 30),
        )
    }

    def body(n):
        return utf8(body_van([vol(i) for i in range(n)], keuzelijsten=groot))

    assert len(body(site.MAX_ACTIVITEITEN)) > MAX_BODY > len(body(1))

    antwoord = roep(api, PAD, token=token(api), methode="PUT", data=body(site.MAX_ACTIVITEITEN))

    assert antwoord.status_code == 413
    assert (activiteiten(api), runs(api)) == ([], [])


def utf8(tekst_json):
    """De body zoals de container hem schrijft: `json.dumps(..., ensure_ascii=False)` als UTF-8."""
    return json.dumps(json.loads(tekst_json), ensure_ascii=False).encode()


def test_een_utf8_body_met_letters_buiten_ascii_wordt_gelezen_en_bewaard(api):
    rij = act(1, titel="Café à la crème \U0001f6f6", beschrijving="Zoë, naïef en één dag")
    data = utf8(body_van([rij]))

    assert b"\\u" not in data and "é".encode() in data
    antwoord = roep(api, PAD, token=token(api), methode="PUT", data=data)

    assert tellers(antwoord)[:2] == (1, 1)
    assert [a["naam"] for a in activiteiten(api)] == ["Café à la crème \U0001f6f6"]


@pytest.mark.parametrize("veld", ["categorieen", "tags"])
def test_een_lijst_van_meer_dan_het_maximum_aantal_keuzes_maakt_de_activiteit_ongeldig(api, veld):
    ids = list(range(1, site.MAX_KEUZES + 1))

    antwoord = zet(api, [act(1, **{veld: ids}), act(2, **{veld: ids + [site.MAX_KEUZES + 1]})])

    assert tellers(antwoord)[:2] == (
        2,
        1,
    )  # ontvangen, nieuw: precies het maximum mag, één meer niet
    assert [a["wp_id"] for a in activiteiten(api)] == [1]


def test_precies_het_maximum_aantal_activiteiten_mag_en_een_meer_niet(api):
    def kort(n):
        return act(n, beschrijving="", link=None)

    assert zet(api, [kort(n) for n in range(1, site.MAX_ACTIVITEITEN + 2)]).status_code == 422
    assert (activiteiten(api), runs(api)) == ([], [])
    antwoord = zet(api, [kort(n) for n in range(1, site.MAX_ACTIVITEITEN + 1)])
    assert tellers(antwoord)[:2] == (site.MAX_ACTIVITEITEN, site.MAX_ACTIVITEITEN)


GOED = {"van": VAN, "tot": TOT, "activiteiten": [], "keuzelijsten": lijsten()}


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"geen json", id="geen JSON"),
        pytest.param(b"\xff\xfe", id="geen UTF-8"),
        pytest.param(b"[" * 100000, id="te diep genest"),
        pytest.param(b"[]", id="een lijst"),
        pytest.param(b"{}", id="leeg object"),
        pytest.param(json.dumps({**GOED, "extra": 1}).encode(), id="extra veld"),
        pytest.param(
            json.dumps({k: v for k, v in GOED.items() if k != "van"}).encode(), id="van ontbreekt"
        ),
        pytest.param(json.dumps({**GOED, "van": "2028-07-01"}).encode(), id="van na tot"),
        pytest.param(json.dumps({**GOED, "van": "2026-02-30"}).encode(), id="van is geen datum"),
        pytest.param(json.dumps({**GOED, "van": "0000-01-01"}).encode(), id="van in jaar 0000"),
        pytest.param(json.dumps({**GOED, "tot": "2027-01-01T00:00"}).encode(), id="tot met tijd"),
        pytest.param(json.dumps({**GOED, "tot": 20270101}).encode(), id="tot is een getal"),
        pytest.param(
            json.dumps({**GOED, "activiteiten": {}}).encode(), id="activiteiten is een object"
        ),
        pytest.param(
            json.dumps({**GOED, "activiteiten": None}).encode(), id="activiteiten is null"
        ),
        pytest.param(
            json.dumps({**GOED, "keuzelijsten": []}).encode(), id="keuzelijsten is een lijst"
        ),
        pytest.param(
            json.dumps({**GOED, "keuzelijsten": {"tags": []}}).encode(),
            id="een keuzelijst ontbreekt",
        ),
    ],
)
def test_een_ongeldige_vorm_van_het_geheel_geeft_422_zonder_wijziging(api, body):
    antwoord = roep(api, PAD, token=token(api), methode="PUT", data=body)

    assert (antwoord.status_code, antwoord.get_json()) == (422, {"fout": "Unprocessable Entity"})
    assert (activiteiten(api), keuzes(api), runs(api)) == ([], [], [])


KEUZE = {"wp_id": 31, "naam": "testcategorie"}
ONGELDIGE_LIJSTEN = [
    pytest.param(lijsten(extra=[]), id="extra lijst"),
    pytest.param(lijsten(tags={}), id="lijst is een object"),
    pytest.param(lijsten(tags=["x"]), id="keuze is tekst"),
    pytest.param(lijsten(tags=[{**KEUZE, "extra": 1}]), id="extra veld in een keuze"),
    pytest.param(lijsten(tags=[{"wp_id": 31}]), id="naam ontbreekt"),
    pytest.param(lijsten(tags=[{**KEUZE, "wp_id": 0}]), id="wp_id 0"),
    pytest.param(lijsten(tags=[{**KEUZE, "wp_id": 2**63}]), id="wp_id 2^63"),
    pytest.param(lijsten(tags=[{**KEUZE, "wp_id": "31"}]), id="wp_id is tekst"),
    pytest.param(lijsten(tags=[{**KEUZE, "wp_id": True}]), id="wp_id is een bool"),
    pytest.param(lijsten(tags=[{**KEUZE, "naam": ""}]), id="lege naam"),
    pytest.param(lijsten(tags=[{**KEUZE, "naam": " "}]), id="naam van spaties"),
    pytest.param(lijsten(tags=[{**KEUZE, "naam": "x" * 101}]), id="naam van 101 tekens"),
    pytest.param(lijsten(tags=[{**KEUZE, "naam": "a\nb"}]), id="regeleinde in de naam"),
    pytest.param(lijsten(tags=[{**KEUZE, "naam": "\ud800"}]), id="losse surrogaat in de naam"),
    pytest.param(lijsten(tags=[{**KEUZE, "naam": 5}]), id="naam is een getal"),
    pytest.param(lijsten(tags=[KEUZE, KEUZE]), id="dubbele wp_id in een lijst"),
    pytest.param(
        lijsten(tags=[{"wp_id": n, "naam": "x"} for n in range(1, 1002)]),
        id="1001 keuzes in een lijst",
    ),
]


@pytest.mark.parametrize("keuzelijsten", ONGELDIGE_LIJSTEN)
def test_een_ongeldige_keuzelijst_geeft_422_zonder_wijziging(api, keuzelijsten):
    antwoord = zet(api, [act()], keuzelijsten=keuzelijsten)

    assert (antwoord.status_code, antwoord.get_json()) == (422, {"fout": "Unprocessable Entity"})
    assert (activiteiten(api), keuzes(api), runs(api)) == ([], [], [])


def test_dezelfde_wp_id_in_twee_lijsten_mag_en_1000_keuzes_ook(api):
    lijst = [{"wp_id": n, "naam": "x"} for n in range(1, 1001)]

    antwoord = zet(api, [], keuzelijsten=lijsten(tags=lijst, categorieen=lijst[:1]))

    assert antwoord.status_code == 200
    assert len(keuzes(api)) == 1000 + 1 + 1 + 1


ONGELDIG = [
    pytest.param({"wp_id": 0}, id="wp_id 0"),
    pytest.param({"wp_id": -1}, id="wp_id negatief"),
    pytest.param({"wp_id": 2**63}, id="wp_id 2^63"),
    pytest.param({"wp_id": 10**30}, id="wp_id veel te groot"),
    pytest.param({"wp_id": "1"}, id="wp_id is tekst"),
    pytest.param({"wp_id": 1.0}, id="wp_id is een kommagetal"),
    pytest.param({"wp_id": True}, id="wp_id is een bool"),
    pytest.param({"wp_id": None}, id="wp_id is null"),
    pytest.param({"titel": ""}, id="lege titel"),
    pytest.param({"titel": "   "}, id="titel van spaties"),
    pytest.param({"titel": "x" * 101}, id="titel van 101 tekens"),
    pytest.param({"titel": 5}, id="titel is geen tekst"),
    pytest.param({"titel": "Proef\nles"}, id="regeleinde in de titel"),
    pytest.param({"titel": "Proef\x00les"}, id="nulteken in de titel"),
    pytest.param({"titel": "\ud800"}, id="losse surrogaat in de titel"),
    pytest.param({"niveau": 4}, id="niveau 4"),
    pytest.param({"niveau": -1}, id="niveau -1"),
    pytest.param({"niveau": "2"}, id="niveau is tekst"),
    pytest.param({"niveau": 2.0}, id="niveau is een kommagetal"),
    pytest.param({"niveau": True}, id="niveau is een bool"),
    pytest.param({"niveau": None}, id="niveau is null"),
    pytest.param({"start": "0000-01-01T00:00"}, id="jaar 0000"),
    pytest.param({"start": "2027-02-30T10:00"}, id="30 februari"),
    pytest.param({"start": "2027-03-06T24:00"}, id="uur 24"),
    pytest.param({"start": "2027-03-06T10:60"}, id="minuut 60"),
    pytest.param({"start": "2027-03-06T10:00:00"}, id="met seconden"),
    pytest.param({"start": "2027-03-06"}, id="alleen een datum"),
    pytest.param({"start": "2027-03-06 10:00"}, id="spatie in plaats van T"),
    pytest.param({"start": "2027-03-06T10:00Z"}, id="met tijdzone"),
    pytest.param({"start": 5}, id="start is een getal"),
    pytest.param({"eind": "2027-03-06T09:59"}, id="eind voor start"),
    pytest.param({"eind": "9999-12-31T24:00"}, id="uur 24 in jaar 9999"),
    pytest.param({"hele_dag": "ja"}, id="hele_dag is tekst"),
    pytest.param({"hele_dag": 1}, id="hele_dag is een getal"),
    pytest.param({"beschrijving": "x" * 2001}, id="beschrijving van 2001 tekens"),
    pytest.param({"beschrijving": None}, id="beschrijving is null"),
    pytest.param({"beschrijving": "a\x00b"}, id="nulteken in de beschrijving"),
    pytest.param({"locatie": 0}, id="locatie 0"),
    pytest.param({"locatie": "11"}, id="locatie is tekst"),
    pytest.param({"organisator": 2**63}, id="organisator 2^63"),
    pytest.param({"categorieen": [0]}, id="categorie 0"),
    pytest.param({"categorieen": "31"}, id="categorieen is tekst"),
    pytest.param({"categorieen": [[31]]}, id="categorieen met een lijst"),
    pytest.param({"tags": None}, id="tags is null"),
    pytest.param({"tags": [True]}, id="tag is een bool"),
    pytest.param({"link": "http://example.test/proefles"}, id="link zonder https"),
    pytest.param({"link": "https:/example.test"}, id="link met een enkele schuine streep"),
    pytest.param({"link": "https://" + "x" * 493}, id="link van 501 tekens"),
    pytest.param({"link": " https://example.test"}, id="link met spatie ervoor"),
    pytest.param({"link": 5}, id="link is een getal"),
    pytest.param({"extra": 1}, id="extra veld"),
]


@pytest.mark.parametrize("slecht", ONGELDIG)
def test_een_ongeldige_activiteit_telt_als_ongeldig_en_de_rest_gaat_door(api, slecht):
    rij = act(2, **slecht)

    antwoord = zet(api, [act(1), rij, act(3, titel="Proeftocht")])

    assert tellers(antwoord) == (3, 2, 0, 0, 0, 1)
    assert [a["wp_id"] for a in activiteiten(api)] == [1, 3]


@pytest.mark.parametrize(
    "ontbreekt", ["wp_id", "titel", "niveau", "start", "eind", "hele_dag", "beschrijving", "locatie",
                  "organisator", "categorieen", "tags", "link"],
)  # fmt: skip
def test_een_activiteit_zonder_een_van_de_velden_is_ongeldig(api, ontbreekt):
    rij = {k: v for k, v in act(2).items() if k != ontbreekt}

    assert tellers(zet(api, [act(1), rij]))[-1] == 1


@pytest.mark.parametrize(
    "rij",
    ["Proefles", None, 5, [], [act()]],
    ids=["tekst", "null", "getal", "lijst", "lijst met rij"],
)
def test_een_rij_die_geen_object_is_telt_als_ongeldig(api, rij):
    assert tellers(zet(api, [act(1), rij])) == (2, 1, 0, 0, 0, 1)


def test_dezelfde_wp_id_twee_keer_in_een_aanroep_de_eerste_telt_de_tweede_is_ongeldig(api):
    antwoord = zet(api, [act(1), act(1, titel="Anders")])

    assert tellers(antwoord) == (2, 1, 0, 0, 0, 1)
    assert een(api)["naam"] == "Proefles vlakwater"


def test_een_ongeldige_activiteit_met_een_geldig_wp_id_voor_de_geldige_met_hetzelfde_wp_id_blokkeert_beide(
    api,
):
    antwoord = zet(api, [act(1, niveau=9), act(1)])

    assert tellers(antwoord) == (2, 0, 0, 0, 0, 2)
    assert activiteiten(api) == []


def test_een_ongeldige_activiteit_wijzigt_een_bekende_niet(api):
    zet_bekend(api, 1, status="concept", naam="Oude naam")

    antwoord = zet(api, [act(1, niveau=4, titel="Nieuwe naam")])

    assert tellers(antwoord) == (1, 0, 0, 0, 0, 1)
    assert (een(api)["naam"], een(api)["status"]) == ("Oude naam", "concept")


def test_de_uiterste_geldige_waarden_worden_bewaard(api):
    zet(
        api,
        [
            act(2**63 - 1, titel="x" * 100, beschrijving="y" * 2000, start="2100-12-31T23:59",
                eind="2100-12-31T23:59", niveau=3, link="https://" + "z" * 492),
            act(1, start="2000-01-01T00:00", eind="2000-01-01T00:00", niveau=0, beschrijving="", link=None),
        ],
        van="2000-01-01",
        tot="2100-12-31",
    )  # fmt: skip

    eerste, tweede = activiteiten(api)
    assert (eerste["wp_id"], eerste["datum"], eerste["jaar"], eerste["niveau"]) == (
        1,
        date(2000, 1, 1),
        2000,
        0,
    )
    assert (tweede["wp_id"], tweede["datum"], tweede["jaar"], len(tweede["beschrijving"])) == (
        2**63 - 1, date(2100, 12, 31), 2100, 2000,
    )  # fmt: skip


@pytest.mark.parametrize(
    "start", ["1999-12-31T23:59", "2101-01-01T00:00", "0001-01-01T00:00", "9999-12-31T23:59"]
)
def test_een_jaar_buiten_het_webformulier_is_ongeldig(api, start):
    antwoord = zet(api, [act(1, start=start, eind=start)], van="0001-01-01", tot="9999-12-31")

    assert tellers(antwoord) == (1, 0, 0, 0, 0, 1)
    assert activiteiten(api) == []


def test_een_activiteit_buiten_het_venster_is_ongeldig_en_niet_verdwenen(api):
    zet_bekend(api, 3, datum="2025-12-31")

    antwoord = zet(
        api,
        [
            act(1, start="2025-12-31T10:00", eind="2025-12-31T12:00"),  # de dag vóór VAN
            act(2, start="2028-07-01T10:00", eind="2028-07-01T12:00"),  # de dag na TOT
            act(3, start="2025-12-31T10:00", eind="2025-12-31T12:00"),
        ],
    )

    assert tellers(antwoord) == (3, 0, 0, 0, 0, 3)
    assert [(a["wp_id"], a["van_site_weg_op"]) for a in activiteiten(api)] == [(3, None)]


def test_een_beschrijving_met_regeleinden_en_markup_wordt_als_platte_tekst_bewaard(api):
    tekst = "<b>Proef</b> & 'les'\r\nTweede regel\tmet tab"

    zet(api, [act(1, beschrijving=tekst, titel="<i>Proef</i> & 'les'")])

    assert (een(api)["beschrijving"], een(api)["naam"]) == (tekst, "<i>Proef</i> & 'les'")


def test_een_titel_en_beschrijving_worden_gestript(api):
    zet(api, [act(1, titel="  Proefles  ", beschrijving=" tekst \n")])

    assert (een(api)["naam"], een(api)["beschrijving"]) == ("Proefles", "tekst")


def test_een_activiteit_zonder_link_mag_en_locatie_en_organisator_mogen_null_zijn(api):
    assert tellers(zet(api, [act(1, link=None, locatie=None, organisator=None)])) == (
        1,
        1,
        0,
        0,
        0,
        0,
    )


def test_een_lopende_lezing_geeft_409_zonder_run_en_zonder_wijziging(api):
    with api.web.app_context(), db.engine.connect() as verbinding:
        verbinding.execute(text("SELECT pg_advisory_lock(:k)"), {"k": site.SLEUTEL_LEZEN})
        try:
            antwoord = zet(api, [act(1)])
        finally:
            verbinding.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": site.SLEUTEL_LEZEN})

    assert (antwoord.status_code, antwoord.get_json()) == (409, {"fout": "Conflict"})
    assert (activiteiten(api), keuzes(api), runs(api)) == ([], [], [])
    assert zet(api, [act(1)]).status_code == 200  # het slot is vrij


# Criterium 6: het leesverzoek


def test_een_leesverzoek_geeft_true_en_daarna_false(api):
    sql(api, "INSERT INTO leesverzoek DEFAULT VALUES")

    eerste = roep(api, LEES, token=token(api))
    tweede = roep(api, LEES, token=token(api))

    assert (eerste.status_code, eerste.get_json()) == (200, {"aangevraagd": True})
    assert (tweede.status_code, tweede.get_json()) == (200, {"aangevraagd": False})
    assert sql(api, "SELECT count(*) AS n FROM leesverzoek") == [{"n": 0}]


def test_zonder_leesverzoek_geeft_de_aanroep_false(api):
    assert roep(api, LEES, token=token(api)).get_json() == {"aangevraagd": False}


def test_meer_verzoeken_tegelijk_zijn_met_een_aanroep_opgehaald(api):
    sql(api, "INSERT INTO leesverzoek DEFAULT VALUES")
    sql(api, "INSERT INTO leesverzoek DEFAULT VALUES")

    assert roep(api, LEES, token=token(api)).get_json() == {"aangevraagd": True}
    assert roep(api, LEES, token=token(api)).get_json() == {"aangevraagd": False}


def test_het_leesverzoek_is_alleen_met_get(api):
    for methode in ("POST", "PUT", "DELETE"):
        assert roep(api, LEES, token=token(api), methode=methode).status_code == 405


# Rechten: 401 en 403, en de route lezen-mislukt voor wordpress


@pytest.mark.parametrize("methode, pad", [("PUT", PAD), ("GET", LEES)])
def test_zonder_token_401_en_met_een_ander_recht_403(api, methode, pad):
    ander = maak_token(
        api, "ander-token", rechten=("vakanties:importeren", "evenementen:importeren")
    )
    body = body_van([act()])
    sql(api, "INSERT INTO leesverzoek DEFAULT VALUES")

    assert roep(api, pad, methode=methode, data=body).status_code == 401
    assert roep(api, pad, token=ander, methode=methode, data=body).status_code == 403
    assert (activiteiten(api), keuzes(api), runs(api)) == ([], [], [])
    assert sql(api, "SELECT count(*) AS n FROM leesverzoek") == [{"n": 1}]  # niet opgehaald


def test_het_recht_concepten_verwerken_geeft_geen_toegang_tot_het_lezen(api):
    concepten = maak_token(api, "concepten-token", rechten=("concepten:verwerken",))

    assert roep(api, PAD, token=concepten, methode="PUT", data=body_van([])).status_code == 403
    assert roep(api, LEES, token=concepten).status_code == 403


def test_een_mislukte_lezing_van_wordpress_wordt_een_eigen_run(api):
    antwoord = roep(
        api, MISLUKT, token=token(api), methode="POST", data=json.dumps({"reden": "site_leeg"})
    )

    assert antwoord.status_code == 201
    assert runs(api) == [("mislukt", {}, "site_leeg")]


def test_lezen_mislukt_van_wordpress_vraagt_het_recht_site_importeren_en_kent_alleen_de_vaste_redenen(
    api,
):
    vakanties = maak_token(api, "vakanties-token", rechten=("vakanties:importeren",))
    body = json.dumps({"reden": "site_leeg"})

    assert roep(api, MISLUKT, token=vakanties, methode="POST", data=body).status_code == 403
    assert (
        roep(
            api, MISLUKT, token=token(api), methode="POST", data=json.dumps({"reden": "x"})
        ).status_code
        == 422
    )
    # Het recht van de site geeft geen toegang tot de andere bronnen.
    rijksoverheid = "/api/v1/bronnen/rijksoverheid/lezen-mislukt"
    assert roep(api, rijksoverheid, token=token(api), methode="POST", data=body).status_code == 403
    assert runs(api) == []
