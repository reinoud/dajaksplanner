"""Keuzes voor WordPress bij een activiteit (M4-04, #162 en #48, ADR-012, ADR-016, ADR-006), per criterium.

Namen zijn verzonnen: beheerder Bram, bewerker Wies, kijker Kees, categorie `testcategorie`, organisator
"Testorganisator A". De routes draaien als `planner_web`, de taken als `planner_taken`, zodat een ontbrekend
recht opvalt. De klok van de web-tests staat op 2026-12-01, die van de taak op 2026-12-23 (`NU`). De
migratie en de lezing van de site (rechten van `planner_api`) staan in `tests/test_migratie_0019.py` en
`tests/test_site.py`.
"""

from datetime import timedelta

import pytest
from sqlalchemy import create_engine, select, text

from app import taken
from app.domein import keuzes
from app.domein.opschoning import grens, schoon_op
from app.models import Activiteit, Logregel, VasteActiviteit, db
from tests.hulp import csrf, post
from tests.test_rollen import ingelogd
from tests.test_taken import NU, worker  # noqa: F401 - fixture, via usefixtures
from tests.test_vaste_activiteiten import DERDE_DINSDAG, draai, maak, zet_va

LIJSTEN = (
    ("categorie", 31, "testcategorie"),
    ("categorie", 32, "Opleidingen"),
    ("tag", 41, "testtag"),
    ("locatie", 11, "Testlocatie"),
    ("organisator", 21, "Testorganisator A"),
    ("organisator", 22, "Testorganisator B"),
)
KEUZES = {"categorieen": ["31", "32"], "tags": ["41"], "locatie": "11", "organisator": "21"}
LEEG = {"categorieen": [], "tags": [], "locatie": None, "organisator": None}
GEKOZEN = {"categorieen": [31, 32], "tags": [41], "locatie": 11, "organisator": 21}
EIGEN = {
    "naam": "Proefles vlakwater",
    "commissie": "Opleidingen",
    "soort": "overig",
    "datum": "2027-03-16",
    "begin": "10:00",
    "eind": "12:00",
}


@pytest.fixture
def wies(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Wies", "bewerker")


@pytest.fixture
def kees(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Kees", "kijker")


@pytest.fixture
def eigenaar(gemigreerde_db):
    """Een verbinding als eigenaar: zet gegevens klaar die een rol zelf niet mag zetten."""
    engine = create_engine(gemigreerde_db)

    def voer_uit(sql, **p):
        with engine.begin() as c:
            r = c.execute(text(sql), p)
            return r.all() if r.returns_rows else None

    yield voer_uit
    engine.dispose()


@pytest.fixture
def lijsten(eigenaar):
    """De keuzelijsten zoals een lezing ze zet."""
    for soort, wp_id, naam in LIJSTEN:
        eigenaar("INSERT INTO keuze VALUES (:s, :w, :n)", s=soort, w=wp_id, n=naam)


def keuzes_van(web_rol, model, id_):
    """De vier keuzekolommen van een rij."""
    with web_rol.app_context():
        rij = db.session.get(model, id_)
        return {k: getattr(rij, k) for k in keuzes.KEUZES}


def voeg_toe(client, **wijziging):
    antwoord = post(
        client, "/activiteiten/toevoegen", {**EIGEN, **wijziging}, "/activiteiten/nieuw"
    )
    assert antwoord.status_code == 302, antwoord.text
    return int(antwoord.headers["Location"].rsplit("/", 1)[1])


def opslaan(client, activiteit_id, **wijziging):
    return post(
        client,
        f"/activiteiten/{activiteit_id}/opslaan",
        {**EIGEN, **wijziging},
        f"/activiteiten/{activiteit_id}",
    )


def regels(web_rol, actie):
    with web_rol.app_context():
        return db.session.scalars(select(Logregel).where(Logregel.actie == actie)).all()


# Criterium 1: een idee van de taak `ideeen` krijgt de standaardkeuzes van de vaste activiteit


@pytest.mark.usefixtures("worker")
def test_de_taak_geeft_een_nieuw_idee_de_standaardkeuzes_en_een_bestaand_idee_blijft_leeg(eigenaar):
    eerder = zet_va(eigenaar, naam="Eerder")
    draai()  # de ideeën van `Eerder` bestaan nu, zonder keuzes
    eigenaar(
        "UPDATE vaste_activiteit SET categorieen = '{31}', organisator = 21 WHERE id = :i", i=eerder
    )
    # Een tweede vaste activiteit met overslaan: de taak herrekent haar ideeën zonder de organisator te lezen.
    zet_va(
        eigenaar, naam="Nieuw", overslaan=True, categorieen=[31, 32], tags=[41], locatie=11,
        organisator=21,
    )  # fmt: skip

    run = draai()

    assert run.status == "geslaagd"
    rijen = eigenaar("SELECT naam, categorieen, tags, locatie, organisator FROM activiteit")
    assert [tuple(r)[1:] for r in rijen if r[0] == "Nieuw"] == [([31, 32], [41], 11, 21)] * 2
    assert [tuple(r)[1:] for r in rijen if r[0] == "Eerder"] == [([], [], None, None)] * 2


def test_een_nieuw_idee_via_web_neemt_de_standaardkeuzes_over_en_wijzigen_laat_bestaande_staan(
    wies, web_rol, lijsten
):
    va_id = maak(wies, **KEUZES)
    ideeen = [a.id for a in _ideeen(web_rol, va_id)]
    assert len(ideeen) == 2 and all(keuzes_van(web_rol, Activiteit, i) == GEKOZEN for i in ideeen)

    post(wies, f"/vaste-activiteiten/{va_id}", {**DERDE_DINSDAG, "categorieen": ["31"]})

    assert keuzes_van(web_rol, VasteActiviteit, va_id)["categorieen"] == [31]
    assert all(
        keuzes_van(web_rol, Activiteit, i) == GEKOZEN for i in ideeen
    )  # het idee houdt de zijne


def _ideeen(web_rol, va_id):
    with web_rol.app_context():
        return db.session.scalars(
            select(Activiteit).where(Activiteit.vaste_activiteit_id == va_id)
        ).all()


def test_een_vaste_activiteit_bewaart_alleen_keuzes_uit_de_lijsten(wies, web_rol, lijsten):
    antwoord = post(wies, "/vaste-activiteiten", {**DERDE_DINSDAG, "categorieen": ["999"]})

    assert antwoord.status_code == 422
    assert "Kies uit de lijst." in antwoord.text
    with web_rol.app_context():
        assert db.session.scalars(select(VasteActiviteit)).all() == []


def test_het_formulier_van_een_cursus_krijgt_de_categorie_opleidingen_als_voorkeuze(wies, lijsten):
    html = wies.get("/vaste-activiteiten").text

    assert 'data-opleidingen="32"' in html  # keuzes.js selecteert hem bij een cursus of training
    assert "Opleidingen</option>" in html and "Testorganisator A</option>" in html


def test_zonder_categorie_opleidingen_in_de_lijst_is_er_geen_voorkeuze(wies, eigenaar):
    eigenaar("INSERT INTO keuze VALUES ('categorie', 31, 'testcategorie')")

    assert "data-opleidingen" not in wies.get("/vaste-activiteiten").text


# Criterium 2: Wies wijzigt de keuzes van een idee; alleen waarden uit de lijsten, het log zonder naam


def test_wies_kiest_keuzes_uit_de_lijsten_en_het_log_noemt_de_organisator_niet(
    wies, web_rol, lijsten
):
    activiteit = voeg_toe(wies)
    assert keuzes_van(web_rol, Activiteit, activiteit) == LEEG

    antwoord = opslaan(wies, activiteit, **KEUZES)

    assert antwoord.status_code == 302
    assert keuzes_van(web_rol, Activiteit, activiteit) == GEKOZEN
    (regel,) = regels(web_rol, "activiteit.gewijzigd")
    assert regel.gegevens["categorieen"] == {"oud": [], "nieuw": [31, 32]}
    assert regel.gegevens["tags"] == {"oud": [], "nieuw": [41]}
    assert regel.gegevens["locatie"] == {"oud": None, "nieuw": 11}
    assert regel.gegevens["organisator"] == "gewijzigd"  # alleen dat: geen id, geen naam (ADR-006)
    assert "Testorganisator" not in str(regel.gegevens)


def test_een_nieuwe_activiteit_met_keuzes_logt_de_organisator_niet(wies, web_rol, lijsten):
    activiteit = voeg_toe(wies, **KEUZES)

    assert keuzes_van(web_rol, Activiteit, activiteit) == GEKOZEN
    (regel,) = regels(web_rol, "activiteit.toegevoegd")
    assert regel.gegevens["organisator"] == "gewijzigd"
    assert regel.gegevens["categorieen"] == {"oud": None, "nieuw": [31, 32]}


@pytest.mark.parametrize(
    ("veld", "waarde"),
    [
        ("categorieen", ["999"]),
        ("categorieen", ["31", "41x"]),
        ("tags", ["31"]),  # het id van een categorie is geen tag
        ("locatie", "21"),  # het id van een organisator is geen locatie
        ("organisator", "0"),
        ("organisator", "9" * 20),
        ("organisator", "-1"),
    ],
)
def test_een_keuze_buiten_de_lijst_of_geen_getal_wordt_geweigerd_en_er_verandert_niets(
    wies, web_rol, lijsten, veld, waarde
):
    activiteit = voeg_toe(wies)

    antwoord = opslaan(wies, activiteit, **{veld: waarde})

    assert antwoord.status_code == 422
    assert keuzes_van(web_rol, Activiteit, activiteit) == LEEG
    assert regels(web_rol, "activiteit.gewijzigd") == []


def test_dubbele_keuzes_worden_een_keer_bewaard_en_gesorteerd(wies, web_rol, lijsten):
    activiteit = voeg_toe(wies, categorieen=["32", "31", "32"])

    assert keuzes_van(web_rol, Activiteit, activiteit)["categorieen"] == [31, 32]


def test_een_keuze_die_van_de_site_verdween_blijft_staan_en_het_formulier_meldt_het(
    wies, web_rol, lijsten, eigenaar
):
    activiteit = voeg_toe(wies)
    eigenaar(
        "UPDATE activiteit SET categorieen = '{55}', organisator = 66 WHERE id = :i", i=activiteit
    )

    html = wies.get(f"/activiteiten/{activiteit}").text
    assert "Niet meer op de site (nr. 55)" in html and "Niet meer op de site (nr. 66)" in html

    # Het formulier stuurt ze terug: ze blijven, naast een nieuwe keuze.
    assert opslaan(wies, activiteit, categorieen=["55", "31"], organisator="66").status_code == 302
    assert keuzes_van(web_rol, Activiteit, activiteit)["categorieen"] == [31, 55]
    assert keuzes_van(web_rol, Activiteit, activiteit)["organisator"] == 66
    # Een ander id dat niet in de lijst staat, mag niet; wegstrepen mag wel.
    assert opslaan(wies, activiteit, categorieen=["77"]).status_code == 422
    assert opslaan(wies, activiteit, categorieen=[], organisator="").status_code == 302
    assert keuzes_van(web_rol, Activiteit, activiteit) == LEEG


def test_ook_een_wijziging_van_alleen_de_keuzes_zet_het_idee_vast_tegen_herrekenen(
    wies, web_rol, lijsten
):
    va_id = maak(wies)
    idee = _ideeen(web_rol, va_id)[0].id
    formulier = _formulier(web_rol, idee)

    assert opslaan(wies, idee, **formulier, **KEUZES).status_code == 302
    with web_rol.app_context():
        assert db.session.get(Activiteit, idee).eigen_datum is True
    (regel,) = regels(web_rol, "activiteit.gewijzigd")
    assert regel.gegevens["eigen_datum"] == {"oud": False, "nieuw": True}


def _formulier(web_rol, activiteit_id):
    from app.domein import activiteiten

    with web_rol.app_context():
        invoer = activiteiten.invoer_van(db.session.get(Activiteit, activiteit_id))
    return {k: v for k, v in invoer.items() if k not in keuzes.KEUZES}


def test_een_activiteit_vanaf_klaar_is_alleen_te_lezen_ook_voor_de_keuzes(
    wies, web_rol, lijsten, eigenaar
):
    activiteit = voeg_toe(wies, **KEUZES)
    klaar = post(
        wies,
        f"/activiteiten/{activiteit}/status",
        {"status": "klaar"},
        f"/activiteiten/{activiteit}",
    )
    assert klaar.status_code == 302

    antwoord = opslaan(wies, activiteit, categorieen=[], tags=[], locatie="", organisator="")

    assert antwoord.status_code == 409
    assert keuzes_van(web_rol, Activiteit, activiteit) == GEKOZEN
    html = wies.get(f"/activiteiten/{activiteit}").text
    assert "<select" not in html
    assert "testcategorie, Opleidingen" in html and "Testorganisator A" in html


def test_een_activiteit_van_de_site_toont_haar_keuzes_als_tekst(wies, web_rol, lijsten, eigenaar):
    (rij,) = eigenaar(
        "INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum, status, wp_id, categorieen, "
        "organisator) VALUES (2027, 'Van de site', '', 'overig', '2027-03-16', '2027-03-16', 'op_de_site', "
        "5, '{31}', 21) RETURNING id"
    )  # fmt: skip

    antwoord = opslaan(wies, rij[0], categorieen=[])

    assert antwoord.status_code == 409
    assert keuzes_van(web_rol, Activiteit, rij[0])["categorieen"] == [31]
    assert "testcategorie" in wies.get(f"/activiteiten/{rij[0]}").text


def test_een_keuze_die_van_de_site_verdween_staat_op_het_alleen_lezen_scherm_als_niet_meer_op_de_site(
    wies, lijsten, eigenaar
):
    (rij,) = eigenaar(
        "INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum, status, wp_id, categorieen, "
        "organisator) VALUES (2027, 'Van de site', '', 'overig', '2027-03-16', '2027-03-16', 'op_de_site', "
        "5, '{55}', 66) RETURNING id"
    )  # fmt: skip

    html = wies.get(f"/activiteiten/{rij[0]}").text

    assert "niet meer op de site (nr. 55)" in html and "niet meer op de site (nr. 66)" in html


# Criterium 5: Kees


def test_kees_mag_de_keuzes_niet_wijzigen(wies, kees, web_rol, lijsten):
    activiteit = voeg_toe(wies)
    va_id = maak(wies)
    token = csrf(kees, "/")

    for pad in (
        f"/activiteiten/{activiteit}/opslaan",
        "/activiteiten/toevoegen",
        f"/vaste-activiteiten/{va_id}",
        "/vaste-activiteiten",
    ):
        antwoord = kees.post(pad, data={**EIGEN, **DERDE_DINSDAG, **KEUZES, "csrf_token": token})
        assert antwoord.status_code == 403, pad

    assert keuzes_van(web_rol, Activiteit, activiteit) == LEEG
    assert keuzes_van(web_rol, VasteActiviteit, va_id) == LEEG
    assert kees.get(f"/vaste-activiteiten/{va_id}").status_code == 403


# Criterium 3: de opschoning maakt de organisator leeg


@pytest.mark.usefixtures("worker")
def test_de_opschoning_maakt_de_organisator_leeg_5_jaar_na_de_einddatum_zonder_hem_te_lezen(
    eigenaar,
):
    grens_dag = grens(NU).date()
    for naam, einddatum in (
        ("Te oud", grens_dag - timedelta(1)),
        ("Net goed", grens_dag),  # precies 5 jaar geleden blijft staan
        ("Recent", NU.date()),
    ):
        eigenaar(
            "INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum, organisator, locatie, "
            "categorieen) VALUES (2021, :n, 'Opleidingen', 'overig', :d, :d, 21, 11, '{31}')",
            n=naam, d=einddatum,
        )  # fmt: skip

    run = taken.draai_taak("opschoning", taken.SLEUTEL_OPSCHONING, schoon_op, lambda: NU)

    assert run.status == "geslaagd"
    rijen = {
        r[0]: tuple(r)[1:]
        for r in eigenaar("SELECT naam, organisator, locatie, categorieen FROM activiteit")
    }
    assert rijen["Te oud"] == (None, 11, [31])  # alleen de organisator gaat weg
    assert rijen["Net goed"] == (21, 11, [31])
    assert rijen["Recent"] == (21, 11, [31])
