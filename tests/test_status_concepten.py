"""Status en dashboard voor concepten (M4-08, #166, ADR-010, ADR-012, ADR-016), per acceptatiecriterium.

De statusfunctie draait met een vaste klok; de pagina's draaien als databaserol planner_web. Namen zijn verzonnen.
De tijdstippen zijn ten opzichte van `NU`, met de grens aan beide kanten: precies 10 minuten en precies 30 dagen
geven geen waarschuwing ("langer dan"), een seconde meer wel.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import create_engine, text

from app import taken
from app.domein import dashboard
from app.domein.status import lees_status
from app.models import Taakrun
from tests.test_beheer import inloggen_als, zet_run
from tests.test_concepten import maak, maak_cursus
from tests.test_rollen import ingelogd

NU = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
TIJD = "TIMESTAMPTZ '2026-12-23 12:00+00'"


@pytest.fixture
def eigenaar(gemigreerde_db):
    """Een verbinding als eigenaar: zet gegevens klaar die een rol zelf niet mag zetten."""
    engine = create_engine(gemigreerde_db)

    def voer_uit(sql, **p):
        with engine.begin() as c:
            r = c.execute(text(sql), p)
            return [dict(x) for x in r.mappings()] if r.returns_rows else None

    yield voer_uit
    engine.dispose()


def zet_opdracht(
    eigenaar, activiteit_id, les=0, open_sinds=None, uitkomst=None, reden=None, wp_id=None
):
    """Een opdracht met `geopend_op` `open_sinds` voor `NU`; `aangemaakt_op` ligt bewust een jaar eerder."""
    eigenaar(
        "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum, uitkomst, reden, wp_id, "
        f"geopend_op, aangemaakt_op) VALUES (:a, :l, :k, '2027-03-06', '2027-03-06', :u, :r, :w, {TIJD} - :s, "
        f"{TIJD} - interval '365 days')",
        a=activiteit_id, l=les, k=f"{activiteit_id:08d}{les:08d}", u=uitkomst, r=reden, w=wp_id,
        s=open_sinds or timedelta(0),
    )  # fmt: skip


def zet_concept_sinds(eigenaar, activiteit_id, sinds):
    eigenaar(
        f"UPDATE activiteit SET concept_sinds = {TIJD} - :s WHERE id = :a", a=activiteit_id, s=sinds
    )


def teksten(db_sessie):
    taken.hartslag(NU)
    return [w["tekst"] for w in lees_status(NU)["waarschuwingen"]]


# Criterium 1: een open opdracht langer dan 10 minuten, een mislukte en een onzekere


@pytest.mark.parametrize(
    ("open_sinds", "waarschuwing"),
    [
        (timedelta(minutes=9, seconds=59), False),
        (timedelta(minutes=10), False),
        (timedelta(minutes=10, seconds=1), True),
        (timedelta(minutes=11), True),
    ],
)
def test_een_open_opdracht_langer_dan_10_minuten_geeft_een_waarschuwing(
    db_sessie,
    eigenaar,
    open_sinds,
    waarschuwing,
):
    zet_opdracht(eigenaar, maak(eigenaar, status="concept"), open_sinds=open_sinds)

    assert teksten(db_sessie) == (
        ["1 opdracht voor een concept is al langer dan 10 minuten open."] if waarschuwing else []
    )


def test_de_termijn_van_een_open_opdracht_loopt_vanaf_geopend_op_en_niet_vanaf_aangemaakt_op(
    db_sessie,
    eigenaar,
):
    """Een heropende opdracht heeft een oude `aangemaakt_op` en een verse `geopend_op`: nog geen waarschuwing."""
    zet_opdracht(eigenaar, maak(eigenaar, status="concept"), open_sinds=timedelta(minutes=1))

    assert teksten(db_sessie) == []


def test_een_open_een_mislukte_en_een_onzekere_geven_elk_een_eigen_waarschuwing(
    db_sessie,
    eigenaar,
):
    a = maak(eigenaar, status="concept")
    zet_opdracht(eigenaar, a, les=1, open_sinds=timedelta(minutes=11))
    zet_opdracht(eigenaar, a, les=2, uitkomst="mislukt", reden="site_onbereikbaar")
    zet_opdracht(eigenaar, a, les=3, uitkomst="onzeker", reden="site_onleesbaar")
    zet_opdracht(eigenaar, a, les=4, uitkomst="gelukt", wp_id=7)  # geen waarschuwing

    assert teksten(db_sessie) == [
        "1 opdracht voor een concept is al langer dan 10 minuten open.",
        "1 opdracht voor een concept is mislukt.",
        "1 opdracht voor een concept is onzeker.",
    ]
    concepten = lees_status(NU)["concepten"]
    assert concepten == {
        "open": 1, "mislukt": 1, "onzeker": 1, "open_te_lang": 1, "te_lang_op_concept": 0,
    }  # fmt: skip


def test_een_mislukte_opdracht_geeft_een_waarschuwing_zodra_ze_mislukt_is_ook_zonder_wachttijd(
    db_sessie,
    eigenaar,
):
    a = maak(eigenaar, status="concept")
    zet_opdracht(eigenaar, a, les=1, uitkomst="mislukt", reden="site_geweigerd")
    zet_opdracht(eigenaar, a, les=2, uitkomst="mislukt", reden="site_geweigerd")

    assert teksten(db_sessie) == ["2 opdrachten voor een concept zijn mislukt."]


def test_een_open_opdracht_die_nog_geen_10_minuten_open_is_telt_wel_mee_in_de_aantallen(
    db_sessie,
    eigenaar,
):
    zet_opdracht(eigenaar, maak(eigenaar, status="concept"), open_sinds=timedelta(minutes=2))

    status = lees_status(NU)

    assert status["concepten"]["open"] == 1
    assert status["concepten"]["open_te_lang"] == 0


def test_opdrachten_van_een_activiteit_die_niet_op_concept_staat_geven_geen_waarschuwing(
    db_sessie,
    eigenaar,
):
    """Teruggezet op klaar: een mislukte opdracht van toen vraagt niets meer van de beheerder."""
    a = maak(eigenaar, status="klaar")
    zet_opdracht(eigenaar, a, les=1, uitkomst="mislukt", reden="site_geweigerd")
    zet_opdracht(eigenaar, a, les=2, open_sinds=timedelta(hours=1))

    assert teksten(db_sessie) == []
    assert lees_status(NU)["concepten"]["open"] == 0


# Criterium 2: een activiteit langer dan 30 dagen op concept


@pytest.mark.parametrize(
    ("sinds", "waarschuwing"),
    [
        (timedelta(days=29, hours=23), False),
        (timedelta(days=30), False),
        (timedelta(days=30, seconds=1), True),
        (timedelta(days=31), True),
    ],
)
def test_een_activiteit_langer_dan_30_dagen_op_concept_geeft_een_waarschuwing(
    db_sessie,
    eigenaar,
    sinds,
    waarschuwing,
):
    a = maak(eigenaar, status="concept")
    zet_concept_sinds(eigenaar, a, sinds)

    assert teksten(db_sessie) == (
        ["1 activiteit staat al langer dan 30 dagen op concept."] if waarschuwing else []
    )


def test_meer_activiteiten_te_lang_op_concept_staan_in_een_waarschuwing_en_de_rest_telt_niet(
    db_sessie,
    eigenaar,
):
    for naam in ("Proefles vlakwater", "Proefles kajak"):
        zet_concept_sinds(eigenaar, maak(eigenaar, naam, status="concept"), timedelta(days=40))
    zet_concept_sinds(
        eigenaar, maak(eigenaar, "Proefles roeien", status="klaar"), timedelta(days=40)
    )
    maak(
        eigenaar, "Proefles zonder datum", status="concept"
    )  # concept_sinds leeg: geen waarschuwing

    assert teksten(db_sessie) == ["2 activiteiten staan al langer dan 30 dagen op concept."]


# Criterium 3: de stand van CONCEPTEN_INGESCHAKELD


@pytest.mark.parametrize("stand", ["aan", "uit"])
def test_de_stand_van_conceptenschakelaar_staat_op_de_statuspagina(
    web_rol, maak_account, klok, stand
):
    web_rol.config["CONCEPTEN_INGESCHAKELD"] = stand
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")

    html = client.get("/status").text

    assert f"Concepten naar WordPress</th><td>{stand}</td>" in html
    assert client.get("/status.json").get_json()["concepten_ingeschakeld"] == stand


def test_de_statuspagina_toont_de_opdrachten_en_de_waarschuwingen_als_planner_web(
    web_rol,
    maak_account,
    klok,
    eigenaar,
):
    a = maak(eigenaar, status="concept")
    zet_opdracht(eigenaar, a, les=1, uitkomst="mislukt", reden="site_geweigerd")
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")

    html = client.get("/status").text

    assert "Opdrachten voor concepten</th><td>0 open, 1 mislukt, 0 onzeker</td>" in html
    assert "1 opdracht voor een concept is mislukt." in html


# Aanvulling: de laatste lezing van WordPress


def zet_lezing(db_sessie, status, leeftijd, **kwargs):
    taken.hartslag(NU)
    db_sessie.add(
        Taakrun(taak="lezen_wordpress", status=status, gestart_op=NU - leeftijd, **kwargs)
    )
    db_sessie.commit()


def test_zonder_lezing_van_de_site_geen_waarschuwing(db_sessie):
    taken.hartslag(NU)

    status = lees_status(NU)

    assert status["laatste_lezing_site"] is None
    assert status["waarschuwingen"] == []


def test_een_mislukte_lezing_van_de_site_geeft_een_waarschuwing_met_de_reden(db_sessie):
    zet_lezing(db_sessie, "mislukt", timedelta(minutes=5), foutmelding="site_onbereikbaar")

    status = lees_status(NU)

    assert [w["tekst"] for w in status["waarschuwingen"]] == [
        "De laatste lezing van de site is mislukt (site_onbereikbaar)."
    ]
    assert status["laatste_lezing_site"]["reden"] == "site_onbereikbaar"


@pytest.mark.parametrize(
    ("leeftijd", "waarschuwing"),
    [
        (timedelta(minutes=5), False),
        (timedelta(hours=3), False),
        (timedelta(hours=3, seconds=1), True),
    ],
)
def test_een_geslaagde_lezing_van_de_site_van_meer_dan_3_uur_geleden_geeft_een_waarschuwing(
    db_sessie, leeftijd, waarschuwing
):
    zet_lezing(db_sessie, "geslaagd", leeftijd, aantallen={"nieuw": 2, "gepubliceerd": 1})

    status = lees_status(NU)

    assert [w["tekst"] for w in status["waarschuwingen"]] == (
        ["De site is langer dan 3 uur niet gelezen."] if waarschuwing else []
    )
    assert status["laatste_lezing_site"]["aantallen"] == {"nieuw": 2, "gepubliceerd": 1}


def test_de_statuspagina_toont_de_lezing_van_de_site_met_de_aantallen(
    web_rol, worker_app, maak_account, klok
):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_run(
        worker_app, "lezen_wordpress", "geslaagd", klok.tijd,
        aantallen={"ontvangen": 5, "nieuw": 2, "gepubliceerd": 1},
    )  # fmt: skip

    html = client.get("/status").text

    assert "Laatste lezing site" in html
    # De database bewaart de aantallen als jsonb, dus de volgorde is die van de database.
    assert all(t in html for t in ("geslaagd", ", 5 ontvangen", ", 2 nieuw", ", 1 gepubliceerd"))


def test_de_statuspagina_toont_een_mislukte_lezing_van_de_site_met_de_waarschuwing(
    web_rol, worker_app, maak_account, klok
):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_run(worker_app, "lezen_wordpress", "mislukt", klok.tijd, foutmelding="site_geweigerd")

    html = client.get("/status").text

    assert "reden site_geweigerd" in html
    assert "De laatste lezing van de site is mislukt (site_geweigerd)." in html


# Criterium 4: het dashboard


VANDAAG = date(2027, 1, 15)


def zet_les(eigenaar, activiteit_id, les, wp_id=None):
    eigenaar(
        "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum, wp_id) "
        "VALUES (:a, :l, :k, :d, :d, :w)",
        a=activiteit_id, l=les, k=f"{activiteit_id:08d}{les:08d}", d=date(2027, 2, 6) + timedelta(weeks=les - 1), w=wp_id,
    )  # fmt: skip


def test_een_cursus_met_twee_lessen_met_wp_id_staat_als_2_van_4_op_het_dashboard(
    db_sessie,
    eigenaar,
):
    cursus = maak_cursus(eigenaar, status="concept")
    for les, wp_id in ((1, 10), (2, 11), (3, None), (4, None)):
        zet_les(eigenaar, cursus, les, wp_id)

    gevonden = dashboard.cursussen_op_de_site(VANDAAG)

    assert [(a.id, n) for a, n in gevonden] == [(cursus, 2)]


def test_het_dashboard_toont_2_van_4_lessen_op_de_site_aan_elke_rol(
    web_rol,
    maak_account,
    klok,
    eigenaar,
):
    """De pagina rekent met de klok van de test (1 december 2026): de cursus begint morgen."""
    morgen = klok.tijd.date() + timedelta(days=1)
    cursus = maak(
        eigenaar, "Kennismakingscursus", status="concept", soort="cursus_beginners",
        variant="zaterdag", datum=morgen, einddatum=morgen,
    )  # fmt: skip
    for les, wp_id in ((1, 10), (2, 11), (3, None), (4, None)):
        eigenaar(
            "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum, wp_id) "
            "VALUES (:a, :l, :k, :d, :d, :w)",
            a=cursus, l=les, k=f"{cursus:08d}{les:08d}", d=morgen + timedelta(weeks=les - 1), w=wp_id,
        )  # fmt: skip
    client = ingelogd(web_rol, maak_account, klok, "Kees", "kijker")

    html = client.get("/").text

    assert "Cursussen en trainingen op de site" in html
    assert "2 van 4 lessen op de site" in html
    assert f'href="/activiteiten/{cursus}"' in html


@pytest.mark.parametrize(
    "wp_ids",
    [(None, None, None, None), (10, 11, 12, 13)],
    ids=["geen les op de site", "alle lessen"],
)
def test_een_cursus_zonder_les_op_de_site_staat_er_niet_en_met_alle_vier_staat_er_4_van_4(
    db_sessie,
    eigenaar,
    wp_ids,
):
    cursus = maak_cursus(eigenaar, status="concept")
    for les, wp_id in enumerate(wp_ids, 1):
        zet_les(eigenaar, cursus, les, wp_id)

    gevonden = [n for _, n in dashboard.cursussen_op_de_site(VANDAAG)]

    assert gevonden == ([] if wp_ids[0] is None else [4])


def test_een_cursus_die_voorbij_is_en_een_gewone_activiteit_staan_er_niet(db_sessie, eigenaar):
    cursus = maak_cursus(eigenaar, status="concept")
    for les in (1, 2, 3, 4):
        zet_les(eigenaar, cursus, les, 10 + les)
    gewone = maak(eigenaar, status="concept")
    eigenaar(
        "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum, wp_id) "
        "VALUES (:a, 0, 'ffffffffffffffff', '2027-03-06', '2027-03-06', 99)",
        a=gewone,
    )

    # De laatste les is 27 februari 2027: een dag later is de cursus voorbij.
    assert [a.id for a, _ in dashboard.cursussen_op_de_site(date(2027, 2, 27))] == [cursus]
    assert dashboard.cursussen_op_de_site(date(2027, 2, 28)) == []
