"""De kant van de planner bij de concepten (M4-06, #164, ADR-012, Contract van de concepten): de open opdrachten,
het resultaat van de container en het lezen dat het `wp_id` van een opdracht kent.

De API draait als `planner_api` (fixture `api`); gegevens die een rol zelf niet mag zetten, zet de eigenaar klaar.
De klok van `api` staat op di 2026-12-01 en het venster van het lezen loopt van 2026-01-01 tot en met 2028-06-30.
De cursus begint op za 2027-02-06 (lessen op 6, 13, 20 en 27 februari). Namen zijn verzonnen.
"""

import json
import re
import threading
from pathlib import Path

import pytest
import yaml
from sqlalchemy import create_engine, text

from app.api import site
from app.models import Logregel
from tests.hulp import maak_token, roep
from tests.test_site import AANTALLEN, PAD, VANDAAG, act, sql, tellers, zet

LIJST = "/api/v1/site/concepten"
RECHT = "concepten:verwerken"
RECHTEN = ("site:importeren", RECHT)
MAX_WP = 2**63 - 1


def spec():
    return yaml.safe_load(Path("app/api/openapi.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def token(api):
    """Een token met beide rechten, zoals de integratiecontainer; ook voor `zet` uit tests/test_site.py."""
    api.testtoken = maak_token(api, "test-wordpress", rechten=RECHTEN)
    return api.testtoken


def activiteit(api, naam="Proefles vlakwater", status="concept", **kw):
    waarden = {
        "naam": naam,
        "commissie": "Testcommissie",
        "soort": "overig",
        "status": status,
        "jaar": 2027,
        "datum": "2027-03-06",
        "einddatum": "2027-03-06",
        "begin": "10:00",
        "eind": "12:00",
        "beschrijving": "Een verzonnen proefles.",
        "niveau": 1,
        "categorieen": [31, 99],
        "tags": [41],
        "locatie": 11,
        "organisator": 21,
        **kw,
    }
    namen = ", ".join(waarden)
    return sql(
        api,
        f"INSERT INTO activiteit ({namen}) VALUES ({', '.join(':' + k for k in waarden)}) RETURNING id",
        **waarden,
    )[0]["id"]


def opdracht(api, activiteit_id, les=0, kenmerk=None, datum="2027-03-06", **kw):
    waarden = {
        "activiteit_id": activiteit_id,
        "les": les,
        "kenmerk": kenmerk or f"{activiteit_id:08x}{les:08x}",
        "datum": datum,
        "einddatum": datum,
        "begin": "10:00",
        "eind": "12:00",
        **kw,
    }
    namen = ", ".join(waarden)
    return sql(
        api,
        f"INSERT INTO opdracht ({namen}) VALUES ({', '.join(':' + k for k in waarden)}) RETURNING id",
        **waarden,
    )[0]["id"]


def keuzelijst(api, *rijen):
    for soort, wp_id in rijen:
        sql(api, "INSERT INTO keuze VALUES (:s, :w, 'naam')", s=soort, w=wp_id)


def alle_keuzes(api):
    keuzelijst(api, ("categorie", 31), ("tag", 41), ("locatie", 11), ("organisator", 21))


def lees(api, token):
    antwoord = roep(api, LIJST, token=token)
    assert antwoord.status_code == 200, antwoord.get_data(as_text=True)[:200]
    return antwoord.get_json()


def resultaat(api, token, opdracht_id, body):
    data = body if isinstance(body, str) else json.dumps(body)
    return roep(
        api,
        f"{LIJST}/{opdracht_id}/resultaat",
        token=token,
        methode="POST",
        data=data,
        content_type="application/json",
    )


def rij(api, opdracht_id):
    return sql(api, "SELECT * FROM opdracht WHERE id = :i", i=opdracht_id)[0]


def regels(api, actie):
    with api.web.app_context():
        from app.models import db

        return list(db.session.scalars(db.select(Logregel).where(Logregel.actie == actie)))


def cursus(api, status="concept", uitkomst="gelukt", gepubliceerd=0, **kw):
    """Een cursus met vier opdrachten (wp_id 501 tot en met 504); de eerste `gepubliceerd` zijn gepubliceerd."""
    a = activiteit(
        api,
        "Kennismakingscursus",
        status=status,
        soort="cursus_beginners",
        variant="zaterdag",
        datum="2027-02-06",
        einddatum="2027-02-06",
        begin="09:00",
        eind="12:00",
        **kw,
    )
    ids = []
    for les, datum in enumerate(("2027-02-06", "2027-02-13", "2027-02-20", "2027-02-27"), 1):
        extra = {}
        if uitkomst == "gelukt":
            extra = {"uitkomst": "gelukt", "wp_id": 500 + les, "gepubliceerd": les <= gepubliceerd}
        ids.append(opdracht(api, a, les, datum=datum, begin="09:00", eind="12:00", **extra))
    return a, ids


def les(wp_id, datum, begin="09:00", eind="12:00", **kw):
    return act(wp_id, start=f"{datum}T{begin}", eind=f"{datum}T{eind}", **kw)


# GET /site/concepten


def test_zonder_token_en_zonder_het_recht_is_er_geen_toegang(api, token):
    assert roep(api, LIJST).status_code == 401
    alleen_lezen = maak_token(api, "test-lezen", rechten=("site:importeren",))
    assert roep(api, LIJST, token=alleen_lezen).status_code == 403
    antwoord = resultaat(api, alleen_lezen, 1, {"uitkomst": "gelukt", "wp_id": 5})
    assert antwoord.status_code == 403


def test_zonder_opdrachten_is_de_lijst_leeg(api, token):
    assert lees(api, token) == []


def test_de_lijst_heeft_alleen_open_opdrachten_met_de_velden_van_het_contract(api, token):
    alle_keuzes(api)
    a = activiteit(api, beschrijving="Eerste regel.\r\nTweede regel.\rDerde regel.")
    open_ = opdracht(api, a)
    gesloten = opdracht(api, a, 1, uitkomst="gelukt", wp_id=7)
    mislukt = opdracht(api, a, 2, uitkomst="mislukt", reden="site_geweigerd")

    (concept,) = lees(api, token)

    assert concept == {
        "id": open_,
        "kenmerk": f"{a:08x}{0:08x}",
        "titel": "Proefles vlakwater",
        "niveau": 1,
        "beschrijving": "Eerste regel.\nTweede regel.\nDerde regel.",
        "start": "2027-03-06T10:00",
        "eind": "2027-03-06T12:00",
        "hele_dag": False,
        "categorieen": [31],  # 99 staat niet in de keuzelijst
        "tags": [41],
        "locatie": 11,
        "organisator": 21,
    }
    assert gesloten != open_ != mislukt
    schema = spec()["components"]["schemas"]["Concept"]
    assert set(concept) == set(schema["properties"]) == set(schema["required"])
    assert re.fullmatch(schema["properties"]["kenmerk"]["pattern"], concept["kenmerk"])
    assert re.fullmatch(schema["properties"]["start"]["pattern"], concept["start"])


def test_een_hele_dag_loopt_van_00_00_tot_23_59_ook_over_meer_dagen(api, token):
    a = activiteit(api, "Weekend op het water", begin=None, eind=None, einddatum="2027-03-08")
    opdracht(api, a, einddatum="2027-03-08", begin=None, eind=None)

    (concept,) = lees(api, token)

    assert (concept["start"], concept["eind"], concept["hele_dag"]) == (
        "2027-03-06T00:00",
        "2027-03-08T23:59",
        True,
    )


def test_een_les_krijgt_les_n_van_4_in_de_titel_en_haar_eigen_datum_en_tijden(api, token):
    _a, ids = cursus(api, uitkomst=None)

    concepten = lees(api, token)

    assert [c["id"] for c in concepten] == ids  # oudste id eerst
    assert [c["titel"] for c in concepten] == [
        f"Kennismakingscursus, les {n} van 4" for n in (1, 2, 3, 4)
    ]
    assert [(c["start"], c["eind"]) for c in concepten] == [
        (f"2027-02-{d}T09:00", f"2027-02-{d}T12:00") for d in ("06", "13", "20", "27")
    ]
    assert len({c["kenmerk"] for c in concepten}) == 4


def test_een_keuze_die_niet_meer_in_de_keuzelijst_staat_valt_weg(api, token):
    keuzelijst(api, ("categorie", 31), ("locatie", 11))  # geen tag, geen organisator
    a = activiteit(api, categorieen=[31, 32, 31], tags=[41], locatie=12)
    opdracht(api, a)

    (concept,) = lees(api, token)

    assert (concept["categorieen"], concept["tags"]) == ([31], [])
    assert (concept["locatie"], concept["organisator"]) == (None, None)  # 12 en 21 staan er niet in


def test_een_soort_keuze_telt_alleen_in_zijn_eigen_lijst(api, token):
    keuzelijst(api, ("tag", 31), ("categorie", 11))  # dezelfde ids, andere soort
    a = activiteit(api, categorieen=[31], tags=[], locatie=11, organisator=None)
    opdracht(api, a)

    (concept,) = lees(api, token)

    assert (concept["categorieen"], concept["locatie"]) == ([], None)


@pytest.mark.parametrize(
    "naam,titel",
    [
        ("\U0001f6f6\U0001f6f6 Proefles", "Proefles"),
        ("Proefles \U0001f6f6", "Proefles"),
        ("\U0001f6f6", "Activiteit"),
    ],
)
def test_de_titel_heeft_nooit_een_kano_teken(api, token, naam, titel):
    opdracht(api, activiteit(api, naam))

    assert lees(api, token)[0]["titel"] == titel


def test_de_lijst_heeft_hooguit_100_opdrachten_en_de_oudste_eerst(api, token):
    assert (
        site.MAX_OPDRACHTEN
        == 100
        == spec()["paths"]["/site/concepten"]["get"]["responses"]["200"]["content"][
            "application/json"
        ]["schema"]["maxItems"]
    )
    # Een activiteit heeft per les één opdracht: 101 activiteiten dus.
    for i in range(101):
        opdracht(api, activiteit(api, f"Proefles {i}"), kenmerk=f"{i + 1:016x}")

    eerste = lees(api, token)

    assert len(eerste) == 100
    assert [c["id"] for c in eerste] == sorted(c["id"] for c in eerste)
    # Na een resultaat komt de rest in de volgende ronde.
    assert (
        resultaat(api, token, eerste[0]["id"], {"uitkomst": "gelukt", "wp_id": 9}).status_code
        == 200
    )
    assert len(lees(api, token)) == 100
    assert lees(api, token)[-1]["id"] > eerste[-1]["id"]


def test_de_organisator_staat_niet_in_de_opdracht_en_niet_in_het_log(api, token):
    alle_keuzes(api)
    a = activiteit(api)
    o = opdracht(api, a)
    kolommen = {
        r["column_name"]
        for r in sql(
            api, "SELECT column_name FROM information_schema.columns WHERE table_name = 'opdracht'"
        )
    }
    assert not kolommen & {"organisator", "naam", "titel", "beschrijving"}

    assert resultaat(api, token, o, {"uitkomst": "gelukt", "wp_id": 5}).status_code == 200

    gelogd = str([(r.gegevens, r.verwijzingen) for r in regels(api, "concept.gelukt")])
    assert (
        "Proefles" not in gelogd
        and "verzonnen" not in gelogd
        and "21" not in gelogd.replace("2027", "")
    )


# POST /site/concepten/<id>/resultaat


def test_gelukt_bewaart_het_wp_id_sluit_de_opdracht_en_logt(api, token):
    alle_keuzes(api)
    a = activiteit(api)
    o = opdracht(api, a)

    antwoord = resultaat(api, token, o, {"uitkomst": "gelukt", "wp_id": 4321})

    assert (antwoord.status_code, antwoord.get_json()) == (200, {})
    r = rij(api, o)
    assert (r["uitkomst"], r["reden"], r["wp_id"], r["gepubliceerd"]) == (
        "gelukt",
        None,
        4321,
        False,
    )
    assert lees(api, token) == []  # niet meer open
    assert sql(api, "SELECT status FROM activiteit WHERE id = :i", i=a)[0]["status"] == "concept"
    (regel,) = regels(api, "concept.gelukt")
    assert (regel.actor_soort, regel.actor_naam) == ("token", "test-wordpress")
    assert regel.verwijzingen == [f"activiteit:{a}", f"opdracht:{o}"]
    assert regel.gegevens == {
        "uitkomst": "gelukt",
        "wp_id": 4321,
        "les": 0,
        "kenmerk": r["kenmerk"],
    }


@pytest.mark.parametrize("uitkomst", ["mislukt", "onzeker"])
@pytest.mark.parametrize("reden", ["site_onbereikbaar", "site_geweigerd", "site_onleesbaar"])
def test_mislukt_en_onzeker_bewaren_uitkomst_en_reden(api, token, uitkomst, reden):
    a = activiteit(api)
    o = opdracht(api, a)

    antwoord = resultaat(api, token, o, {"uitkomst": uitkomst, "reden": reden})

    assert antwoord.status_code == 200
    r = rij(api, o)
    assert (r["uitkomst"], r["reden"], r["wp_id"]) == (uitkomst, reden, None)
    (regel,) = regels(api, f"concept.{uitkomst}")
    assert regel.gegevens["reden"] == reden and "wp_id" not in regel.gegevens
    assert lees(api, token) == []


def test_het_grootste_wp_id_wordt_bewaard(api, token):
    o = opdracht(api, activiteit(api))

    assert resultaat(api, token, o, {"uitkomst": "gelukt", "wp_id": MAX_WP}).status_code == 200
    assert rij(api, o)["wp_id"] == MAX_WP


@pytest.mark.parametrize("opdracht_id", [999999, 0, 2**31, 2**63 - 1, 2**63, 2**70])
def test_een_onbekende_opdracht_geeft_404(api, token, opdracht_id):
    antwoord = resultaat(api, token, opdracht_id, {"uitkomst": "gelukt", "wp_id": 5})

    assert antwoord.status_code == 404
    assert antwoord.get_json() == {"fout": "Not Found"}


def test_een_opdracht_die_niet_open_is_geeft_404_en_verandert_niets(api, token):
    o = opdracht(api, activiteit(api))
    assert resultaat(api, token, o, {"uitkomst": "gelukt", "wp_id": 5}).status_code == 200
    voor = rij(api, o)

    for body in (
        {"uitkomst": "gelukt", "wp_id": 6},
        {"uitkomst": "mislukt", "reden": "site_geweigerd"},
    ):
        assert resultaat(api, token, o, body).status_code == 404

    assert rij(api, o) == voor
    assert len(regels(api, "concept.gelukt")) == 1
    assert regels(api, "concept.mislukt") == []


@pytest.mark.parametrize(
    "body",
    [
        "geen json",
        "[]",
        "null",
        "{}",
        {"uitkomst": "gelukt"},
        {"uitkomst": "gelukt", "wp_id": 5, "reden": "site_geweigerd"},
        {"uitkomst": "gelukt", "wp_id": 5, "extra": 1},
        {"uitkomst": "gelukt", "wp_id": 0},
        {"uitkomst": "gelukt", "wp_id": -1},
        {"uitkomst": "gelukt", "wp_id": 2**63},
        {"uitkomst": "gelukt", "wp_id": "5"},
        {"uitkomst": "gelukt", "wp_id": True},
        {"uitkomst": "gelukt", "wp_id": 5.0},
        {"uitkomst": "gelukt", "wp_id": None},
        {"uitkomst": "mislukt"},
        {"uitkomst": "mislukt", "reden": "site_leeg"},
        {"uitkomst": "mislukt", "reden": "iets anders"},
        {"uitkomst": "mislukt", "reden": ["site_geweigerd"]},
        {"uitkomst": "onzeker", "reden": "site_geweigerd", "wp_id": 5},
        {"uitkomst": "open", "reden": "site_geweigerd"},
        {"uitkomst": ["gelukt"], "wp_id": 5},
        {"uitkomst": {"a": 1}, "reden": "site_geweigerd"},
        {"reden": "site_geweigerd"},
    ],
)
def test_een_andere_vorm_geeft_422_en_de_opdracht_blijft_open(api, token, body):
    o = opdracht(api, activiteit(api))

    antwoord = resultaat(api, token, o, body)

    assert antwoord.status_code == 422
    assert rij(api, o)["uitkomst"] is None
    assert len(lees(api, token)) == 1
    assert regels(api, "concept.gelukt") + regels(api, "concept.mislukt") == []


def test_een_wp_id_van_een_andere_opdracht_sluit_de_opdracht_als_onzeker_zonder_wp_id(api, token):
    eerste, tweede = (
        opdracht(api, activiteit(api, "Eerste")),
        opdracht(api, activiteit(api, "Tweede")),
    )
    assert resultaat(api, token, eerste, {"uitkomst": "gelukt", "wp_id": 77}).status_code == 200

    antwoord = resultaat(api, token, tweede, {"uitkomst": "gelukt", "wp_id": 77})

    assert antwoord.status_code == 200
    r = rij(api, tweede)
    assert (r["uitkomst"], r["reden"], r["wp_id"]) == ("onzeker", "site_onleesbaar", None)
    assert rij(api, eerste)["wp_id"] == 77
    assert lees(api, token) == []
    (regel,) = regels(api, "concept.onzeker")
    assert regel.gegevens["reden"] == "site_onleesbaar" and "wp_id" not in regel.gegevens
    assert len(regels(api, "concept.gelukt")) == 1


def test_een_wp_id_van_een_activiteit_sluit_de_opdracht_als_onzeker_zonder_wp_id(api, token):
    activiteit(api, "Van de site", status="op_de_site", wp_id=88)
    o = opdracht(api, activiteit(api))

    antwoord = resultaat(api, token, o, {"uitkomst": "gelukt", "wp_id": 88})

    assert antwoord.status_code == 200
    r = rij(api, o)
    assert (r["uitkomst"], r["reden"], r["wp_id"]) == ("onzeker", "site_onleesbaar", None)
    assert regels(api, "concept.gelukt") == [] and len(regels(api, "concept.onzeker")) == 1


def test_een_lezing_die_nog_niet_gecommit_is_geeft_geen_dubbel_wp_id(api, token, gemigreerde_db):
    """De lezing heeft de activiteit met `wp_id` 88 ingevoegd en houdt het slot; het resultaat moet wachten.
    Zonder het slot ziet het resultaat de activiteit niet en krijgen activiteit en opdracht beide 88."""
    o = opdracht(api, activiteit(api))
    engine = create_engine(gemigreerde_db)
    uit = {}

    def melden():
        uit["code"] = resultaat(api, token, o, {"uitkomst": "gelukt", "wp_id": 88}).status_code

    with engine.connect() as c:
        c.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": site.SLEUTEL_LEZEN})
        c.execute(
            text(
                "INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum, status, wp_id) "
                "VALUES (2027, 'Van de site', '', 'overig', '2027-03-06', '2027-03-06', 'op_de_site', 88)"
            )
        )
        t = threading.Thread(target=melden)
        t.start()
        t.join(1.0)
        assert t.is_alive(), "het resultaat wacht niet op het slot van de lezing"
        c.commit()
    t.join(10)
    engine.dispose()

    assert uit["code"] == 200
    r = rij(api, o)
    assert (r["uitkomst"], r["wp_id"]) == ("onzeker", None)


def test_een_heropende_opdracht_mag_haar_eigen_wp_id_opnieuw_melden(api, token):
    o = opdracht(api, activiteit(api), wp_id=5)  # open, met het wp_id van een eerder resultaat

    assert resultaat(api, token, o, {"uitkomst": "gelukt", "wp_id": 5}).status_code == 200
    assert rij(api, o)["uitkomst"] == "gelukt"


def test_een_heropende_opdracht_mag_een_nieuw_wp_id_melden(api, token):
    o = opdracht(api, activiteit(api), wp_id=5)

    assert resultaat(api, token, o, {"uitkomst": "gelukt", "wp_id": 6}).status_code == 200
    assert rij(api, o)["wp_id"] == 6


def test_het_antwoord_en_de_routes_staan_in_de_specificatie(api, token):
    paden = spec()["paths"]
    assert {"/site/concepten", "/site/concepten/{opdracht_id}/resultaat"} <= set(paden)
    een_van = spec()["components"]["schemas"]["ConceptResultaat"]["oneOf"]
    assert {frozenset(v["properties"]) for v in een_van} == {
        frozenset({"uitkomst", "wp_id"}),
        frozenset({"uitkomst", "reden"}),
    }
    assert set(een_van[1]["properties"]["reden"]["enum"]) == set(site.CONCEPT_REDENEN)


# Het lezen kent het wp_id van een opdracht


def test_een_gepubliceerde_activiteit_zonder_lessen_geeft_geen_nieuwe_activiteit(api, token):
    a = activiteit(api, "Thema-avond veiligheid")
    o = opdracht(api, a, uitkomst="gelukt", wp_id=500)

    uitkomst = tellers(
        zet(
            api,
            [
                act(
                    500,
                    titel="Thema-avond veiligheid",
                    start="2027-04-10T19:00",
                    eind="2027-04-10T21:00",
                )
            ],
        )
    )

    assert uitkomst == (
        1,
        0,
        1,
        1,
        0,
        0,
    )  # ontvangen, nieuw, bijgewerkt, gepubliceerd, verdwenen, ongeldig
    assert sql(api, "SELECT count(*) AS n FROM activiteit")[0]["n"] == 1
    r = rij(api, o)
    assert (str(r["datum"]), str(r["begin"]), str(r["eind"]), r["gepubliceerd"]) == (
        "2027-04-10", "19:00:00", "21:00:00", True,
    )  # fmt: skip
    (rij_a,) = sql(api, "SELECT * FROM activiteit")
    # Zonder lessen neemt ook de activiteit de stand van de site over; haar naam en wp_id blijven.
    assert (rij_a["status"], str(rij_a["datum"]), str(rij_a["begin"]), rij_a["wp_id"]) == (
        "op_de_site", "2027-04-10", "19:00:00", None,
    )  # fmt: skip
    # Nog een keer dezelfde lezing: niets verandert.
    assert tellers(zet(api, [act(500, start="2027-04-10T19:00", eind="2027-04-10T21:00")])) == (
        1,
        0,
        0,
        0,
        0,
        0,
    )


def test_een_hele_dag_op_de_site_wordt_een_hele_dag_in_de_opdracht(api, token):
    a = activiteit(api)
    o = opdracht(api, a, uitkomst="gelukt", wp_id=500)

    zet(api, [act(500, start="2027-03-06T00:00", eind="2027-03-08T23:59", hele_dag=True)])

    r = rij(api, o)
    assert (str(r["einddatum"]), r["begin"], r["eind"]) == ("2027-03-08", None, None)


def test_een_cursus_wordt_pas_op_de_site_als_alle_lessen_gepubliceerd_zijn(api, token):
    _a, ids = cursus(api)
    eerste = [les(501, "2027-02-06"), les(502, "2027-02-13")]

    assert tellers(zet(api, eerste)) == (2, 0, 2, 0, 0, 0)

    assert [rij(api, i)["gepubliceerd"] for i in ids] == [True, True, False, False]
    (rij_a,) = sql(api, "SELECT * FROM activiteit")
    assert (rij_a["status"], str(rij_a["datum"]), rij_a["naam"]) == (
        "concept",
        "2027-02-06",
        "Kennismakingscursus",
    )

    # Les 3 verschuift een dag op de site; de laatste les volgt: nu is de cursus op de site.
    rest = [les(503, "2027-02-21"), les(504, "2027-02-27")]
    assert tellers(zet(api, eerste + rest)) == (4, 0, 2, 1, 0, 0)

    assert [rij(api, i)["gepubliceerd"] for i in ids] == [True] * 4
    assert str(rij(api, ids[2])["datum"]) == "2027-02-21"
    (rij_a,) = sql(api, "SELECT * FROM activiteit")
    assert (rij_a["status"], str(rij_a["datum"])) == (
        "op_de_site",
        "2027-02-06",
    )  # de begindatum blijft vast
    assert sql(api, "SELECT count(*) AS n FROM activiteit")[0]["n"] == 1


def test_een_les_met_andere_tijden_op_de_site_werkt_de_tijden_van_haar_opdracht_bij(api, token):
    _a, ids = cursus(api, gepubliceerd=4, status="op_de_site")

    assert tellers(
        zet(
            api,
            [
                les(501, "2027-02-06", "09:30", "12:30"),
                *[
                    les(500 + n, d)
                    for n, d in ((2, "2027-02-13"), (3, "2027-02-20"), (4, "2027-02-27"))
                ],
            ],
        )
    ) == (4, 0, 1, 0, 0, 0)

    assert (str(rij(api, ids[0])["begin"]), str(rij(api, ids[0])["eind"])) == (
        "09:30:00",
        "12:30:00",
    )
    assert (
        sql(api, "SELECT begin FROM activiteit")[0]["begin"].isoformat() == "09:00:00"
    )  # de cursus zelf niet


def test_een_opdracht_zonder_wp_id_of_een_les_buiten_het_venster_blijft_zoals_ze_is(api, token):
    a = activiteit(api)
    open_ = opdracht(api, a)  # nog geen wp_id: de container heeft haar niet opgepakt

    # Een onbekend wp_id is gewoon een nieuwe activiteit van de site.
    assert tellers(zet(api, [act(900)])) == (1, 1, 0, 0, 0, 0)
    assert rij(api, open_)["gepubliceerd"] is False
    # Een les buiten het venster telt als ongeldig (ADR-012) en wordt niet bijgewerkt.
    b = activiteit(api, "Later", datum="2029-03-06", einddatum="2029-03-06")
    later = opdracht(api, b, uitkomst="gelukt", wp_id=910, datum="2029-03-06")
    buiten = act(910, start="2029-03-06T10:00", eind="2029-03-06T12:00")
    assert tellers(zet(api, [act(900), buiten])) == (2, 0, 0, 0, 0, 1)
    assert rij(api, later)["gepubliceerd"] is False


def test_een_gepubliceerde_les_telt_mee_voor_de_veiligheidsgrens(api, token):
    _a, ids = cursus(api, gepubliceerd=4, status="op_de_site")
    voor = [rij(api, i) for i in ids]

    antwoord = zet(api, [les(501, "2027-02-06")])  # 1 van 4 bekende: minder dan de helft

    assert antwoord.status_code == 409
    assert [rij(api, i) for i in ids] == voor
    assert sql(api, "SELECT van_site_weg_op FROM activiteit")[0]["van_site_weg_op"] is None
    # Precies de helft is genoeg.
    assert zet(api, [les(501, "2027-02-06"), les(502, "2027-02-13")]).status_code == 200


def test_een_les_die_van_de_site_verdwijnt_geeft_de_activiteit_van_site_weg_op_en_komt_terug(
    api, token
):
    _a, ids = cursus(api, gepubliceerd=4, status="op_de_site")
    drie = [les(500 + n, d) for n, d in ((1, "2027-02-06"), (2, "2027-02-13"), (3, "2027-02-20"))]

    assert tellers(zet(api, drie)) == (3, 0, 0, 0, 1, 0)

    (rij_a,) = sql(api, "SELECT van_site_weg_op, status FROM activiteit")
    assert (rij_a["van_site_weg_op"], rij_a["status"]) == (VANDAAG, "op_de_site")
    assert [rij(api, i)["gepubliceerd"] for i in ids] == [True] * 4  # de opdracht blijft staan
    # Dezelfde lezing nog eens telt haar niet nog eens als verdwenen.
    assert tellers(zet(api, drie)) == (3, 0, 0, 0, 0, 0)
    # De site geeft alle lessen weer: ze is er weer.
    vier = [*drie, les(504, "2027-02-27")]
    zet(api, vier)
    assert sql(api, "SELECT van_site_weg_op FROM activiteit")[0]["van_site_weg_op"] is None


def test_een_les_met_een_ongeldige_vorm_telt_niet_als_verdwenen(api, token):
    _a, ids = cursus(api, gepubliceerd=4, status="op_de_site")
    lijst = [les(500 + n, d) for n, d in ((1, "2027-02-06"), (2, "2027-02-13"), (3, "2027-02-20"))]
    lijst.append(act(504, start="geen tijdstip"))  # geldig wp_id, ongeldige vorm

    assert tellers(zet(api, lijst)) == (4, 0, 0, 0, 0, 1)

    assert sql(api, "SELECT van_site_weg_op FROM activiteit")[0]["van_site_weg_op"] is None
    assert rij(api, ids[3])["gepubliceerd"] is True


def test_een_gepubliceerde_les_buiten_het_venster_telt_niet_mee_voor_de_grens_en_niet_als_verdwenen(
    api, token
):
    b = activiteit(api, "Later", status="op_de_site", datum="2029-03-06", einddatum="2029-03-06")
    later = opdracht(api, b, uitkomst="gelukt", wp_id=910, gepubliceerd=True, datum="2029-03-06")

    assert tellers(zet(api, [])) == (0, 0, 0, 0, 0, 0)

    assert rij(api, later)["gepubliceerd"] is True
    assert sql(api, "SELECT van_site_weg_op FROM activiteit")[0]["van_site_weg_op"] is None


def test_het_lezen_blijft_een_wp_id_van_een_activiteit_bijwerken_zoals_voorheen(api, token):
    a = activiteit(api, "Van de site", status="op_de_site", wp_id=700)
    opdracht(api, activiteit(api), uitkomst="gelukt", wp_id=701)

    assert tellers(zet(api, [act(700, titel="Nieuwe naam")])) == (1, 0, 1, 0, 0, 0)

    assert sql(api, "SELECT naam FROM activiteit WHERE id = :i", i=a)[0]["naam"] == "Nieuwe naam"


def test_de_aantallen_van_het_lezen_blijven_de_zes_van_het_contract(api, token):
    assert tellers(zet(api, [])) == (0,) * len(AANTALLEN)
    assert PAD.endswith("/site/activiteiten")
