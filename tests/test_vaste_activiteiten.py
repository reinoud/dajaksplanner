"""Vaste activiteiten en de taak `ideeen` (M2-07, ADR-015, ADR-016, ADR-007).

Namen zijn verzonnen: beheerder Bram, bewerker Wies, kijker Kees. De routes draaien als databaserol
planner_web (`web_rol`) en de taak als planner_taken (`worker`), zodat een ontbrekend recht opvalt.
De klok van de web-tests staat op 2026-12-01, die van de taak op 2026-12-23 (`NU`).
"""

from datetime import date, time
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select, text

from app import taken
from app.domein import ideeen
from app.domein import vaste_activiteiten as domein
from app.models import Activiteit, Logregel, VasteActiviteit, VasteActiviteitDatum, db
from app.planregels import DI, WO, ZA, ZO, Periode, lange_weekenden
from tests.hulp import csrf, post
from tests.test_gebruikers import regels
from tests.test_rollen import ingelogd
from tests.test_taken import NU, worker  # noqa: F401 - fixture, via usefixtures

GROOT = ["9" * 30, str(2**63), str(2**31)]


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
    """Een verbinding als eigenaar: zet gegevens klaar die een rol zelf niet mag zetten."""
    engine = create_engine(gemigreerde_db)
    yield lambda sql, **p: _voer_uit(engine, sql, p)
    engine.dispose()


def _voer_uit(engine, sql, parameters):
    with engine.begin() as c:
        resultaat = c.execute(text(sql), parameters)
        return resultaat.all() if resultaat.returns_rows else None


# Formulieren en rijen

DERDE_DINSDAG = {  # 2027-03-16 en 2028-03-21 liggen in het venster van de web-tests
    "naam": "Proefles vlakwater",
    "commissie": "Opleidingen",
    "soort": "overig",
    "vorm": "maanddag",
    "dagen": "1",
    "begin": "10:00",
    "eind": "12:00",
    "maand": "3",
    "weekdag": "1",
    "n": "3",
}
LAATSTE_ZONDAGEN = {  # vier zondagen vanaf de laatste zondag van januari
    "naam": "Zondagtocht",
    "commissie": "Tochten",
    "soort": "overig",
    "vorm": "reeks",
    "dagen": "1",
    "maand": "1",
    "weekdag": "6",
    "n": "-1",
    "aantal": "4",
    "stap": "1",
}
EERSTE_ZATERDAG = {
    "naam": "Open dag",
    "commissie": "Bestuur",
    "soort": "open_dag",
    "vorm": "maanddag",
    "dagen": "1",
    "maand": "9",
    "weekdag": "5",
    "n": "1",
}


def rijen(web_rol, model, *voorwaarden):
    with web_rol.app_context():
        return db.session.scalars(select(model).where(*voorwaarden).order_by(model.id)).all()


def ideeen_van(web_rol, naam):
    """De (jaar, volgnummer, datum)-rijen van de activiteiten met deze naam."""
    return [
        (a.jaar, a.volgnummer, a.datum) for a in rijen(web_rol, Activiteit, Activiteit.naam == naam)
    ]


def maak(client, **wijziging):
    """Slaat een vaste activiteit op en geeft haar id."""
    antwoord = post(client, "/vaste-activiteiten", {**DERDE_DINSDAG, **wijziging})
    assert antwoord.status_code == 302, antwoord.text
    return int(antwoord.headers["Location"].rsplit("/", 1)[1])


def va_rij(web_rol, va_id):
    with web_rol.app_context():
        return db.session.get(VasteActiviteit, va_id)


# De berekening zelf, zonder database


def va(id_=1, **kw):
    gegevens = {
        "id": id_, "soort": "overig", "vorm": "maanddag", "dagen": 1, "overslaan": False,
        "variant": None, "maand": None, "weekdag": None, "n": None, "aantal": None, "stap": None,
        "basis_id": None, "basis_wissel": None, "verschil": None, "begin": None, "eind": None, "naam": f"va{id_}",
        "commissie": "c", "beschrijving": "", "niveau": 0,
        "categorieen": [], "tags": [], "locatie": None, "organisator": None,
    }  # fmt: skip
    return SimpleNamespace(**{**gegevens, **kw})


def gegevens(*vaste, datums=None, dicht=()):
    return ideeen.Gegevens({v.id: v for v in vaste}, datums or {}, list(dicht))


ZOMER_2027 = Periode("Zomer", date(2027, 7, 3), date(2027, 9, 5))


def dagen(v, jaar, g):
    return [d.isoformat() for d in ideeen.datums(v, jaar, g)]


def test_een_maanddag_zonder_overslaan_blijft_in_de_vakantie():
    v = va(maand=9, weekdag=ZA, n=1)  # 4 september 2027 valt in de zomervakantie
    assert dagen(v, 2027, gegevens(v, dicht=[ZOMER_2027])) == ["2027-09-04"]


def test_een_maanddag_met_overslaan_schuift_per_week_uit_de_vakantie():
    v = va(maand=9, weekdag=ZA, n=1, overslaan=True)
    assert dagen(v, 2027, gegevens(v, dicht=[ZOMER_2027])) == ["2027-09-11"]


def test_overslaan_gebruikt_ook_de_lange_weekenden():
    v = va(maand=5, weekdag=DI, n=-1, overslaan=True)  # laatste dinsdag van mei 2027: 25 mei
    pinksteren = Periode("Pinksteren", date(2027, 5, 22), date(2027, 5, 24))
    assert dagen(v, 2027, gegevens(v, dicht=[pinksteren])) == ["2027-05-25"]
    dicht = [p for p in lange_weekenden(2027) if p.naam != "Pinksteren"]
    assert dagen(va(maand=5, weekdag=ZA, n=4, overslaan=True), 2027, gegevens(dicht=dicht))


def test_een_reeks_geeft_een_datum_per_keer_en_overslaan_geldt_per_datum():
    v = va(vorm="reeks", maand=1, weekdag=ZO, n=-1, aantal=4, stap=1)
    assert dagen(v, 2027, gegevens(v)) == ["2027-01-31", "2027-02-07", "2027-02-14", "2027-02-21"]
    carnaval = Periode("Voorjaar", date(2027, 2, 6), date(2027, 2, 8))
    v = va(vorm="reeks", maand=1, weekdag=ZO, n=-1, aantal=3, stap=1, overslaan=True)
    assert dagen(v, 2027, gegevens(v, dicht=[carnaval])) == [
        "2027-01-31",
        "2027-02-14",
        "2027-02-21",
    ]


def test_relatief_na_een_reeks_rekent_vanaf_de_eerste_datum_van_de_reeks():
    reeks = va(1, vorm="reeks", maand=1, weekdag=ZO, n=-1, aantal=4, stap=1)
    na = va(2, vorm="relatief", basis_id=1, verschil=3, weekdag=WO)
    assert dagen(na, 2027, gegevens(reeks, na)) == ["2027-02-03"]  # woensdag op of na 3 februari


def test_relatief_rekent_vanaf_de_berekende_datum_en_niet_vanaf_een_verzet_idee():
    # Het idee van de open dag staat in de database ergens anders; de berekening kijkt er niet naar.
    open_dag = va(1, maand=9, weekdag=ZA, n=1)
    cursus = va(2, soort="cursus_beginners", vorm="relatief", basis_id=1, verschil=1, weekdag=WO,
                variant="woensdag")  # fmt: skip
    assert dagen(cursus, 2027, gegevens(open_dag, cursus)) == ["2027-09-08"]


def test_relatief_volgt_ook_de_verschoven_datum_van_een_basis_met_overslaan():
    open_dag = va(1, maand=9, weekdag=ZA, n=1, overslaan=True)
    na = va(2, vorm="relatief", basis_id=1, verschil=2)
    assert dagen(na, 2027, gegevens(open_dag, na, dicht=[ZOMER_2027])) == ["2027-09-13"]


@pytest.mark.parametrize(
    ("wissel", "verschil", "verwacht"),
    [
        ("zomertijd", -1, ["2028-03-25", "2029-03-24", "2035-03-24"]),
        ("wintertijd", -1, ["2028-10-28", "2029-10-27", "2035-10-27"]),
        ("zomertijd", 1, ["2028-03-27", "2029-03-26", "2035-03-26"]),
    ],
)
def test_relatief_vanaf_een_tijdwissel_rekent_vanaf_het_begin_van_de_tijd(
    wissel, verschil, verwacht
):
    zaterdag = va(1, vorm="relatief", basis_wissel=wissel, verschil=verschil)
    g = gegevens(zaterdag)  # geen andere vaste activiteit nodig
    assert [dagen(zaterdag, j, g)[0] for j in (2028, 2029, 2035)] == verwacht


def test_relatief_vanaf_een_tijdwissel_met_weekdag_en_overslaan_en_een_les():
    zondag = va(1, vorm="relatief", basis_wissel="wintertijd", verschil=1, weekdag=ZO)
    assert dagen(zondag, 2027, gegevens(zondag)) == ["2027-11-07"]
    # Overslaan schuift per week op, zoals bij elke andere basis.
    zaterdag = va(2, vorm="relatief", basis_wissel="zomertijd", verschil=-1, overslaan=True)
    dicht = Periode("Proef", date(2027, 3, 20), date(2027, 3, 28))
    assert dagen(zaterdag, 2027, gegevens(zaterdag, dicht=[dicht])) == ["2027-04-03"]


def test_relatief_ervoor_en_zonder_basisdatum_en_met_een_kring():
    basis = va(1, vorm="datum")
    ervoor = va(2, vorm="relatief", basis_id=1, verschil=-10)
    g = gegevens(basis, ervoor, datums={1: {2027: date(2027, 5, 1)}})
    assert dagen(ervoor, 2027, g) == ["2027-04-21"]
    assert dagen(ervoor, 2028, g) == []  # de basis heeft dat jaar geen datum
    een, twee = (
        va(1, vorm="relatief", basis_id=2, verschil=1),
        va(2, vorm="relatief", basis_id=1, verschil=1),
    )
    assert dagen(een, 2027, gegevens(een, twee)) == []  # een kring geeft niets en loopt niet vast


def test_een_cursus_geeft_een_idee_per_jaar_op_de_dag_van_de_variant_en_schuift_niet():
    cursus = va(
        soort="cursus_gevorderden", maand=9, weekdag=WO, n=2, overslaan=True, variant="zaterdag"
    )
    # tweede woensdag van september 2027 is 8 september; de variant zaterdag maakt er 11 september van
    assert dagen(cursus, 2027, gegevens(cursus, dicht=[ZOMER_2027])) == ["2027-09-11"]
    # een cursus slaat niets over, ook niet als `overslaan` in de database nog staat
    cursus = va(soort="training", maand=7, weekdag=ZA, n=1, overslaan=True, variant="zaterdag")
    assert dagen(cursus, 2027, gegevens(cursus, dicht=[ZOMER_2027])) == ["2027-07-03"]


def test_een_datum_geeft_alleen_een_idee_in_het_jaar_van_de_datum():
    v = va(vorm="datum", overslaan=True)
    g = gegevens(v, datums={1: {2027: date(2027, 7, 10)}}, dicht=[ZOMER_2027])
    assert dagen(v, 2027, g) == ["2027-07-10"]  # een ingevoerde datum schuift niet
    assert dagen(v, 2026, g) == dagen(v, 2028, g) == []


def test_het_idee_krijgt_een_einddatum_volgens_de_duur_en_alleen_binnen_het_venster():
    v = va(maand=7, weekdag=ZA, n=1, dagen=7)
    rijen_ = ideeen.gewenst(v, gegevens(v), date(2026, 12, 23), date(2028, 6, 23))
    assert [(r["jaar"], r["volgnummer"], r["datum"], r["einddatum"]) for r in rijen_] == [
        (2027, 1, date(2027, 7, 3), date(2027, 7, 9)),
    ]  # 1 juli 2028 valt buiten het venster
    assert ideeen.gewenst(v, gegevens(v), date(2027, 7, 4), date(2028, 6, 23)) == []


@pytest.mark.parametrize(
    ("dag", "tot"),
    [
        (date(2026, 12, 23), date(2028, 6, 23)),
        (date(2026, 8, 31), date(2028, 2, 29)),  # de dag die niet bestaat, schuift naar de laatste
        (date(2027, 8, 31), date(2029, 2, 28)),
        (date(2026, 12, 31), date(2028, 6, 30)),
    ],
)
def test_het_venster_loopt_18_maanden_vooruit(dag, tot):
    assert ideeen.venster(dag) == (dag, tot)


def test_afhankelijk_volgt_relatief_ook_via_een_tussenstap():
    a, b, c, d = va(1), va(2, basis_id=1), va(3, basis_id=2), va(4)
    vaste = {v.id: v for v in (a, b, c, d)}
    assert ideeen.afhankelijk([1], vaste) == {1, 2, 3}
    assert ideeen.afhankelijk([3], vaste) == {3}


# Criterium 1: opslaan


def test_wies_voegt_een_vaste_activiteit_toe_met_een_logregel_en_de_ideeen(web_rol, wies):
    va_id = maak(wies)

    rij = va_rij(web_rol, va_id)
    assert (rij.naam, rij.vorm, rij.dagen, rij.begin, rij.eind) == (
        "Proefles vlakwater", "maanddag", 1, time(10), time(12),
    )  # fmt: skip
    (regel,) = regels(web_rol, "vaste_activiteit.toegevoegd")
    assert (regel.actor, regel.verwijzingen) == ("Wies", [f"vaste_activiteit:{va_id}"])
    assert regel.gegevens["naam"] == {"oud": None, "nieuw": "Proefles vlakwater"}
    assert regel.gegevens["begin"] == {"oud": None, "nieuw": "10:00"}
    assert ideeen_van(web_rol, "Proefles vlakwater") == [
        (2027, 1, date(2027, 3, 16)),
        (2028, 1, date(2028, 3, 21)),
    ]
    (idee, _) = rijen(web_rol, Activiteit)
    assert (idee.status, idee.eigen_datum, idee.vaste_activiteit_id) == ("idee", False, va_id)
    assert (idee.einddatum, idee.commissie, idee.begin) == (
        date(2027, 3, 16),
        "Opleidingen",
        time(10),
    )
    (regel,) = regels(web_rol, "idee.aangevuld")
    assert regel.gegevens == {"toegevoegd": 2, "bijgewerkt": 0, "verwijderd": 0}
    assert "Proefles vlakwater" in wies.get("/vaste-activiteiten").text


def test_het_niveau_van_een_vaste_activiteit_gaat_als_getal_naar_elk_idee(web_rol, wies):
    va_id = maak(wies, niveau="2")

    assert va_rij(web_rol, va_id).niveau == 2
    assert {a.niveau for a in rijen(web_rol, Activiteit)} == {2}
    assert "Niveau" in wies.get(f"/vaste-activiteiten/{va_id}").text


def test_wijzigen_logt_oud_en_nieuw_en_zonder_wijziging_geen_logregel(web_rol, wies):
    va_id = maak(wies)
    pad = f"/vaste-activiteiten/{va_id}"

    assert post(wies, pad, {**DERDE_DINSDAG, "naam": "Proefles diep water"}).status_code == 302
    (regel,) = regels(web_rol, "vaste_activiteit.gewijzigd")
    assert regel.gegevens == {"naam": {"oud": "Proefles vlakwater", "nieuw": "Proefles diep water"}}
    assert va_rij(web_rol, va_id).naam == "Proefles diep water"
    assert {a.naam for a in rijen(web_rol, Activiteit)} == {
        "Proefles diep water"
    }  # ideeën bijgewerkt

    post(wies, pad, {**DERDE_DINSDAG, "naam": "Proefles diep water"})  # niets veranderd
    assert len(regels(web_rol, "vaste_activiteit.gewijzigd")) == 1
    assert [r.gegevens for r in regels(web_rol, "idee.aangevuld")] == [
        {"toegevoegd": 2, "bijgewerkt": 0, "verwijderd": 0},
        {"toegevoegd": 0, "bijgewerkt": 2, "verwijderd": 0},
    ]  # de derde opslag veranderde niets en zwijgt


def test_het_wijzigscherm_toont_de_waarden_en_de_komende_ideeen(web_rol, wies):
    va_id = maak(wies)

    scherm = wies.get(f"/vaste-activiteiten/{va_id}").text
    assert 'value="Proefles vlakwater"' in scherm and 'value="10:00"' in scherm
    assert "16-03-2027" in scherm and "21-03-2028" in scherm and "Komende ideeën" in scherm
    assert wies.get("/vaste-activiteiten/99999").status_code == 404


def test_bram_de_beheerder_mag_ook_vaste_activiteiten_beheren(web_rol, bram):
    assert maak(bram) > 0
    assert regels(web_rol, "vaste_activiteit.toegevoegd")[0].actor == "Bram"


def test_een_meerdaagse_activiteit_heeft_een_einddatum_en_de_tijden_gelden_per_dag(web_rol, wies):
    maak(wies, naam="Kajakweek", dagen="7", maand="7", weekdag="5", n="1", begin="", eind="")

    (idee,) = rijen(web_rol, Activiteit)
    assert (idee.datum, idee.einddatum, idee.begin, idee.eind) == (
        date(2027, 7, 3), date(2027, 7, 9), None, None,
    )  # fmt: skip
    # Bij meer dagen is een eind voor het begin geen fout: het begin is de eerste, het eind de laatste dag.
    assert maak(wies, naam="Weekend", dagen="2", begin="18:00", eind="11:00") > 0


def test_vakanties_tellen_mee_bij_overslaan_maar_een_verwijderde_vakantie_niet(
    web_rol, wies, eigenaar
):
    eigenaar(
        "INSERT INTO vakantie (naam, van, tot) VALUES ('Testzomer', '2027-07-01', '2027-09-05')"
    )
    eigenaar(
        "INSERT INTO vakantie (naam, van, tot, herkomst, bron_sleutel)"
        " VALUES ('Weg', '2027-09-06', '2027-09-30', 'verwijderd', 'x')"
    )
    maak(wies, **EERSTE_ZATERDAG, overslaan="ja")

    assert [d for _, _, d in ideeen_van(web_rol, "Open dag")] == [date(2027, 9, 11)]


def test_cursus_krijgt_de_tijden_van_de_variant_en_een_training_is_altijd_op_zaterdag(
    web_rol, wies
):
    maak(wies, naam="Cursus beginners", soort="cursus_beginners", variant="woensdag", begin="",
         eind="", maand="9", weekdag="2", n="2")  # fmt: skip
    maak(wies, naam="Zwemtraining", soort="training", variant="", begin="20:00", eind="21:00",
         maand="9", weekdag="1", n="2")  # fmt: skip

    cursus, training = (va_rij(web_rol, i) for i in (1, 2))
    assert (cursus.variant, cursus.begin, cursus.eind) == ("woensdag", time(18, 30), time(21, 30))
    assert (training.variant, training.begin, training.eind) == ("zaterdag", time(20), time(21))
    assert ideeen_van(web_rol, "Cursus beginners") == [(2027, 1, date(2027, 9, 8))]
    assert ideeen_van(web_rol, "Zwemtraining") == [
        (2027, 1, date(2027, 9, 18))
    ]  # zaterdag na dinsdag 14 september


def test_vorm_datum_bewaart_overslaan_niet_en_schuift_niet(web_rol, wies):
    va_id = maak(wies, naam="Tochtweekend", vorm="datum", datums="2027-06-12", overslaan="ja")
    assert va_rij(web_rol, va_id).overslaan is False


def test_vorm_datum_bewaart_de_datums_en_rekent_het_jaar_uit_de_datum(web_rol, wies):
    va_id = maak(wies, naam="Tochtweekend", vorm="datum", datums="2027-06-12\n\n 2028-05-13 \n")

    with web_rol.app_context():
        rijen_ = db.session.scalars(
            select(VasteActiviteitDatum).order_by(VasteActiviteitDatum.jaar)
        )
        assert [(r.jaar, r.datum) for r in rijen_] == [
            (2027, date(2027, 6, 12)),
            (2028, date(2028, 5, 13)),
        ]
    assert [d for _, _, d in ideeen_van(web_rol, "Tochtweekend")] == [
        date(2027, 6, 12),
        date(2028, 5, 13),
    ]
    assert regels(web_rol, "vaste_activiteit.toegevoegd")[0].gegevens["datums"]["nieuw"] == [
        "2027-06-12", "2028-05-13",
    ]  # fmt: skip

    post(
        wies,
        f"/vaste-activiteiten/{va_id}",
        {**DERDE_DINSDAG, "vorm": "datum", "datums": "2027-06-19"},
    )
    assert [d for _, _, d in ideeen_van(web_rol, "Proefles vlakwater")] == [date(2027, 6, 19)]
    assert regels(web_rol, "vaste_activiteit.gewijzigd")[0].gegevens["datums"] == {
        "oud": ["2027-06-12", "2028-05-13"], "nieuw": ["2027-06-19"],
    }  # fmt: skip


# Criterium 3: wijzigen laat eigen datums, klaar en het verleden staan


def test_wijzigen_laat_een_eigen_datum_klaar_en_het_verleden_staan_en_rekent_de_rest_opnieuw(
    web_rol, wies, eigenaar
):
    va_id = maak(wies, **LAATSTE_ZONDAGEN)
    assert len(ideeen_van(web_rol, "Zondagtocht")) == 8
    eigenaar(  # Wies koos zelf een andere datum, een ander zette een idee op klaar
        "UPDATE activiteit SET datum = '2027-02-02', einddatum = '2027-02-02', eigen_datum = true"
        " WHERE jaar = 2027 AND volgnummer = 1"
    )
    eigenaar("UPDATE activiteit SET status = 'klaar' WHERE jaar = 2027 AND volgnummer = 2")
    eigenaar(  # een idee van vorige maand
        "INSERT INTO activiteit (vaste_activiteit_id, jaar, volgnummer, naam, commissie, soort,"
        " datum, einddatum) VALUES (:v, 2026, 1, 'Zondagtocht', 'Tochten', 'overig',"
        " '2026-11-01', '2026-11-01')", v=va_id,
    )  # fmt: skip

    post(
        wies,
        f"/vaste-activiteiten/{va_id}",
        {**LAATSTE_ZONDAGEN, "stap": "2", "naam": "Zondagtocht nieuw"},
    )

    per_sleutel = {(a.jaar, a.volgnummer): a for a in rijen(web_rol, Activiteit)}
    assert {k: (a.naam, a.datum) for k, a in per_sleutel.items() if a.eigen_datum or a.status == "klaar"
            or a.jaar == 2026} == {
        (2027, 1): ("Zondagtocht", date(2027, 2, 2)),
        (2027, 2): ("Zondagtocht", date(2027, 2, 7)),
        (2026, 1): ("Zondagtocht", date(2026, 11, 1)),
    }  # fmt: skip
    nieuw = {k: (a.naam, a.datum) for k, a in per_sleutel.items() if a.naam == "Zondagtocht nieuw"}
    assert nieuw == {  # om de week vanaf 2027-01-31 en 2028-01-30; volgnummer 1 en 2 zijn bezet
        (2027, 3): ("Zondagtocht nieuw", date(2027, 2, 28)),
        (2027, 4): ("Zondagtocht nieuw", date(2027, 3, 14)),
        (2028, 1): ("Zondagtocht nieuw", date(2028, 1, 30)),
        (2028, 2): ("Zondagtocht nieuw", date(2028, 2, 13)),
        (2028, 3): ("Zondagtocht nieuw", date(2028, 2, 27)),
        (2028, 4): ("Zondagtocht nieuw", date(2028, 3, 12)),
    }  # fmt: skip
    assert len(per_sleutel) == 9
    assert regels(web_rol, "idee.aangevuld")[-1].gegevens == {
        "toegevoegd": 0, "bijgewerkt": 6, "verwijderd": 0,
    }  # fmt: skip


def test_een_kortere_reeks_haalt_de_ideeen_van_de_vervallen_keren_weg(web_rol, wies):
    va_id = maak(wies, **LAATSTE_ZONDAGEN)

    post(wies, f"/vaste-activiteiten/{va_id}", {**LAATSTE_ZONDAGEN, "aantal": "2"})

    assert len(ideeen_van(web_rol, "Zondagtocht")) == 4
    assert regels(web_rol, "idee.aangevuld")[-1].gegevens["verwijderd"] == 4


def test_een_wijziging_rekent_alleen_ideeen_vanaf_vandaag_opnieuw(web_rol, wies, eigenaar):
    va_id = maak(wies)
    eigenaar(
        "UPDATE activiteit SET datum = '2026-11-15', einddatum = '2026-11-15' WHERE jaar = 2027"
    )

    post(wies, f"/vaste-activiteiten/{va_id}", {**DERDE_DINSDAG, "naam": "Anders"})

    verleden = [a for a in rijen(web_rol, Activiteit) if a.jaar == 2027]
    assert [(a.naam, a.datum) for a in verleden] == [("Proefles vlakwater", date(2026, 11, 15))]


# Criterium 7: verwijderen


def test_verwijderen_neemt_de_toekomstige_ideeen_zonder_eigen_datum_mee(web_rol, wies, eigenaar):
    va_id = maak(wies, **LAATSTE_ZONDAGEN)
    eigenaar("UPDATE activiteit SET status = 'klaar' WHERE jaar = 2027 AND volgnummer = 2")
    eigenaar("UPDATE activiteit SET eigen_datum = true WHERE jaar = 2028 AND volgnummer = 1")
    eigenaar(
        "INSERT INTO activiteit (vaste_activiteit_id, jaar, volgnummer, naam, commissie, soort,"
        " datum, einddatum) VALUES (:v, 2026, 1, 'Zondagtocht', 'Tochten', 'overig',"
        " '2026-11-01', '2026-11-01')", v=va_id,
    )  # fmt: skip

    antwoord = post(wies, f"/vaste-activiteiten/{va_id}/verwijderen", {}, "/vaste-activiteiten")

    assert antwoord.status_code == 302
    assert rijen(web_rol, VasteActiviteit) == []
    over = {(a.jaar, a.volgnummer): a for a in rijen(web_rol, Activiteit)}
    assert set(over) == {(2027, 2), (2028, 1), (2026, 1)}  # klaar, eigen datum, verleden
    assert {a.vaste_activiteit_id for a in over.values()} == {None}  # zonder koppeling
    (regel,) = regels(web_rol, "vaste_activiteit.verwijderd")
    assert regel.verwijzingen == [f"vaste_activiteit:{va_id}"]
    assert regel.gegevens["naam"] == {"oud": "Zondagtocht", "nieuw": None}
    assert regel.gegevens["ideeen_verwijderd"] == 6
    assert "De vaste activiteit is verwijderd." in wies.get("/vaste-activiteiten").text


def test_verwijderen_wordt_geweigerd_zolang_een_relatief_ervan_afhangt(web_rol, wies):
    basis = maak(wies, **EERSTE_ZATERDAG)
    cursus = maak(
        wies, naam="Cursus beginners", soort="cursus_beginners", variant="zaterdag", begin="",
        eind="", vorm="relatief", basis_id=str(basis), verschil="7", weekdag="5", maand="", n="",
    )  # fmt: skip
    ideeen_voor = len(rijen(web_rol, Activiteit))

    antwoord = post(wies, f"/vaste-activiteiten/{basis}/verwijderen", {}, "/vaste-activiteiten")

    assert antwoord.status_code == 409
    assert "Open dag kan niet weg: Cursus beginners rekent vanaf deze activiteit." in antwoord.text
    assert len(rijen(web_rol, VasteActiviteit)) == 2
    assert len(rijen(web_rol, Activiteit)) == ideeen_voor
    assert regels(web_rol, "vaste_activiteit.verwijderd") == []
    # Eerst de cursus, dan de open dag.
    assert (
        post(
            wies, f"/vaste-activiteiten/{cursus}/verwijderen", {}, "/vaste-activiteiten"
        ).status_code
        == 302
    )
    assert (
        post(
            wies, f"/vaste-activiteiten/{basis}/verwijderen", {}, "/vaste-activiteiten"
        ).status_code
        == 302
    )
    assert rijen(web_rol, VasteActiviteit) == []


def test_verwijderen_van_een_onbekende_vaste_activiteit_geeft_404(wies):
    assert (
        post(wies, "/vaste-activiteiten/9999/verwijderen", {}, "/vaste-activiteiten").status_code
        == 404
    )


# Relatief: kringen en opslaan met een andere vaste activiteit


def test_een_kring_wordt_geweigerd_met_uitleg_bij_het_veld(web_rol, wies):
    a = maak(wies, **EERSTE_ZATERDAG)
    b = maak(
        wies, naam="B", vorm="relatief", basis_id=str(a), verschil="1", maand="", n="", weekdag=""
    )
    c = maak(
        wies, naam="C", vorm="relatief", basis_id=str(b), verschil="1", maand="", n="", weekdag=""
    )
    for basis in (a, b, c):  # zichzelf, rechtstreeks en via een tussenstap
        pad = f"/vaste-activiteiten/{a}"
        antwoord = post(
            wies, pad,
            {**EERSTE_ZATERDAG, "vorm": "relatief", "basis_id": str(basis), "verschil": "1", "maand": "", "n": ""},
        )  # fmt: skip
        assert antwoord.status_code == 422, basis
        assert 'id="wijzig-basis_id-fout"' in antwoord.text and "Een kring" in antwoord.text
    assert va_rij(web_rol, a).vorm == "maanddag"
    assert len(regels(web_rol, "vaste_activiteit.gewijzigd")) == 0


def test_een_wijziging_van_de_basis_rekent_de_ideeen_van_het_relatief_opnieuw(web_rol, wies):
    a = maak(wies, **EERSTE_ZATERDAG)
    maak(
        wies,
        naam="Ná de open dag",
        vorm="relatief",
        basis_id=str(a),
        verschil="1",
        maand="",
        n="",
        weekdag="",
    )
    assert ideeen_van(web_rol, "Ná de open dag") == [(2027, 1, date(2027, 9, 5))]

    post(wies, f"/vaste-activiteiten/{a}", {**EERSTE_ZATERDAG, "n": "2"})

    assert ideeen_van(web_rol, "Ná de open dag") == [(2027, 1, date(2027, 9, 12))]
    assert regels(web_rol, "idee.aangevuld")[-1].gegevens["bijgewerkt"] == 2
    assert regels(web_rol, "idee.aangevuld")[-1].verwijzingen == [
        f"vaste_activiteit:{a}", f"vaste_activiteit:{a + 1}",
    ]  # fmt: skip


# Criterium 5 en de rollen


@pytest.mark.parametrize("methode", ["get", "post"])
def test_kees_krijgt_403_op_elke_route_van_de_vaste_activiteiten(web_rol, wies, kees, methode):
    va_id = maak(wies)
    token = csrf(kees, "/")
    for pad in (
        "/vaste-activiteiten",
        f"/vaste-activiteiten/{va_id}",
        f"/vaste-activiteiten/{va_id}/verwijderen",
    ):
        if methode == "get" and pad.endswith("verwijderen"):
            continue
        antwoord = getattr(kees, methode)(
            pad, **({"data": {**DERDE_DINSDAG, "csrf_token": token}} if methode == "post" else {})
        )
        assert antwoord.status_code == 403, (methode, pad)
    assert len(rijen(web_rol, VasteActiviteit)) == 1
    assert rijen(web_rol, Logregel, Logregel.actie == "vaste_activiteit.gewijzigd") == []


# Ongeldige invoer: uitleg bij het veld, niets opgeslagen


@pytest.mark.parametrize(
    ("wijziging", "veld", "uitleg"),
    [
        ({"naam": ""}, "naam", "Vul dit veld in."),
        ({"naam": "x" * 101}, "naam", "hooguit 100 tekens"),
        ({"naam": "Test\x07"}, "naam", "alleen letters"),
        ({"commissie": " "}, "commissie", "Vul dit veld in."),
        ({"soort": "onzin"}, "soort", "Kies een van de mogelijkheden."),
        ({"soort": ""}, "soort", "Kies een van de mogelijkheden."),
        ({"vorm": "onzin"}, "vorm", "Kies een van de mogelijkheden."),
        ({"dagen": "0"}, "dagen", "van 1 tot en met 60"),
        ({"dagen": "-1"}, "dagen", "van 1 tot en met 60"),
        ({"dagen": "twee"}, "dagen", "heel getal"),
        ({"dagen": GROOT[0]}, "dagen", "heel getal"),
        ({"dagen": GROOT[1]}, "dagen", "heel getal"),
        ({"dagen": "٣"}, "dagen", "heel getal"),  # cijfer uit een ander schrift
        ({"begin": "10:00", "eind": ""}, "eind", "beide leeg"),
        ({"begin": "", "eind": "12:00"}, "begin", "beide leeg"),
        ({"begin": "12:00", "eind": "10:00"}, "eind", "niet na het begin"),
        ({"begin": "25:00", "eind": "26:00"}, "begin", "uu:mm"),
        ({"beschrijving": "x" * 2001}, "beschrijving", "hooguit 2000"),
        ({"niveau": "4"}, "niveau", "Kies een van de mogelijkheden."),
        ({"niveau": "x"}, "niveau", "Kies een van de mogelijkheden."),
        ({"maand": ""}, "maand", "Vul dit veld in voor de vorm maanddag."),
        ({"maand": "13"}, "maand", "Kies een van de mogelijkheden."),
        ({"weekdag": ""}, "weekdag", "Vul dit veld in voor de vorm maanddag."),
        ({"weekdag": "7"}, "weekdag", "Kies een van de mogelijkheden."),
        ({"n": ""}, "n", "Vul dit veld in voor de vorm maanddag."),
        ({"n": "5"}, "n", "Kies een van de mogelijkheden."),
        ({"vorm": "reeks", "aantal": "", "stap": "1"}, "aantal", "voor de vorm reeks"),
        ({"vorm": "reeks", "aantal": "27", "stap": "1"}, "aantal", "van 1 tot en met 26"),
        ({"vorm": "reeks", "aantal": "3", "stap": "0"}, "stap", "van 1 tot en met 26"),
        ({"vorm": "relatief", "verschil": ""}, "verschil", "voor de vorm relatief"),
        ({"vorm": "relatief", "verschil": "367", "basis_id": "1"}, "verschil", "-366 tot en met 366"),
        ({"vorm": "relatief", "verschil": "1", "basis_id": ""}, "basis_id", "bestaande vaste activiteit"),
        ({"vorm": "relatief", "verschil": "1", "basis_id": "9999"}, "basis_id", "bestaande vaste activiteit"),
        ({"vorm": "relatief", "verschil": "1", "basis_id": GROOT[0]}, "basis_id", "bestaande vaste activiteit"),
        ({"vorm": "relatief", "verschil": "1", "basis_id": GROOT[1]}, "basis_id", "bestaande vaste activiteit"),
        ({"vorm": "relatief", "verschil": "1", "basis_id": "x", "weekdag": "9"}, "weekdag", "Kies een van"),
        ({"vorm": "datum", "datums": "morgen"}, "datums", "Regel 1"),
        ({"vorm": "datum", "datums": "2027-06-12\n2027-02-30"}, "datums", "Regel 2"),
        ({"vorm": "datum", "datums": "2027-06-12\n2027-07-01"}, "datums", "Regel 2: er staat al een datum in 2027"),
        ({"vorm": "datum", "datums": "\n".join(f"{2000 + i}-01-01" for i in range(51))}, "datums", "hooguit 50"),
        ({"soort": "cursus_beginners", "vorm": "reeks", "aantal": "4", "stap": "1", "variant": "zaterdag"}, "vorm", "geen reeks"),
        ({"soort": "cursus_beginners", "variant": "zaterdag", "dagen": "2"}, "dagen", "duurt één dag"),
        ({"soort": "cursus_beginners", "variant": ""}, "variant", "Kies een van de mogelijkheden."),
        ({"soort": "cursus_gevorderden", "variant": "zondag"}, "variant", "Kies een van de mogelijkheden."),
    ],
)  # fmt: skip
def test_ongeldige_invoer_geeft_een_uitleg_bij_het_juiste_veld(
    web_rol, wies, wijziging, veld, uitleg
):
    antwoord = post(wies, "/vaste-activiteiten", {**DERDE_DINSDAG, **wijziging})

    assert antwoord.status_code == 422
    assert f'id="nieuw-{veld}-fout"' in antwoord.text
    assert (
        f'aria-describedby="nieuw-{veld}-fout"' in antwoord.text
        or f"nieuw-{veld}-fout" in antwoord.text
    )
    assert uitleg in antwoord.text
    assert rijen(web_rol, VasteActiviteit) == []
    assert rijen(web_rol, Activiteit) == []
    assert regels(web_rol, "vaste_activiteit.toegevoegd") == []


def test_de_ingevoerde_waarden_blijven_staan_bij_een_fout(wies):
    antwoord = post(
        wies, "/vaste-activiteiten", {**DERDE_DINSDAG, "naam": "Eigen naam", "dagen": "0"}
    )

    assert antwoord.status_code == 422
    assert 'value="Eigen naam"' in antwoord.text and 'value="0"' in antwoord.text


def test_ontbrekende_velden_geven_een_uitleg_per_veld(web_rol, wies):
    antwoord = post(wies, "/vaste-activiteiten", {}, "/vaste-activiteiten")

    assert antwoord.status_code == 422
    for veld in ("naam", "commissie", "soort", "vorm", "dagen"):
        assert f'id="nieuw-{veld}-fout"' in antwoord.text
    assert rijen(web_rol, VasteActiviteit) == []


def test_een_fout_bij_wijzigen_bewaart_niets_en_toont_het_wijzigscherm(web_rol, wies):
    va_id = maak(wies)

    antwoord = post(
        wies, f"/vaste-activiteiten/{va_id}", {**DERDE_DINSDAG, "naam": "Nieuw", "maand": ""}
    )

    assert antwoord.status_code == 422 and 'id="wijzig-maand-fout"' in antwoord.text
    assert va_rij(web_rol, va_id).naam == "Proefles vlakwater"
    assert regels(web_rol, "vaste_activiteit.gewijzigd") == []


def test_een_naam_met_html_wordt_gecodeerd_getoond(wies):
    maak(wies, naam="<script>alert(1)</script>")

    lijst = wies.get("/vaste-activiteiten").text
    assert "<script>alert(1)" not in lijst and "&lt;script&gt;" in lijst


def test_een_post_zonder_csrf_token_wordt_geweigerd(web_rol, wies):
    assert wies.post("/vaste-activiteiten", data=DERDE_DINSDAG).status_code == 400
    assert rijen(web_rol, VasteActiviteit) == []


@pytest.mark.parametrize("groot", GROOT)
def test_een_id_buiten_het_bereik_geeft_404_en_geen_500(wies, groot):
    assert wies.get(f"/vaste-activiteiten/{groot}").status_code == 404
    assert (
        post(wies, f"/vaste-activiteiten/{groot}", DERDE_DINSDAG, "/vaste-activiteiten").status_code
        == 404
    )
    assert (
        post(
            wies, f"/vaste-activiteiten/{groot}/verwijderen", {}, "/vaste-activiteiten"
        ).status_code
        == 404
    )


def test_domein_weigert_een_kring_ook_zonder_scherm(web_rol, wies):
    a = maak(wies, **EERSTE_ZATERDAG)
    with web_rol.app_context(), pytest.raises(domein.Ongeldig) as fout:
        domein.lees({**EERSTE_ZATERDAG, "vorm": "relatief", "basis_id": str(a), "verschil": "1"}, a)
    assert set(fout.value.fouten) == {"basis_id"}


# De taak ideeen (criteria 2, 4 en 6), als planner_taken


def zet_va(eigenaar, naam="Proefles vlakwater", **kolommen):
    """Een vaste activiteit rechtstreeks in de database; geeft haar id."""
    waarden = {"commissie": "Opleidingen", "soort": "overig", "vorm": "maanddag", "maand": 3,
               "weekdag": 1, "n": 3, **kolommen}  # fmt: skip
    kolom_lijst = ", ".join(["naam", *waarden])
    parameters = ", ".join(f":{k}" for k in ["naam", *waarden])
    (rij,) = eigenaar(
        f"INSERT INTO vaste_activiteit ({kolom_lijst}) VALUES ({parameters}) RETURNING id",
        naam=naam, **waarden,
    )  # fmt: skip
    return rij[0]


def draai():
    return taken.draai_taak("ideeen", taken.SLEUTEL_IDEEEN, taken.vul_aan, lambda: NU)


def activiteiten(eigenaar, naam=None):
    return eigenaar(
        "SELECT jaar, volgnummer, datum, einddatum, status FROM activiteit"
        " WHERE (CAST(:n AS text) IS NULL OR naam = :n) ORDER BY datum, id", n=naam,
    )  # fmt: skip


@pytest.mark.usefixtures("worker")
def test_de_taak_maakt_een_idee_per_datum_tot_18_maanden_en_een_tweede_run_voegt_niets_toe(
    eigenaar,
):
    zet_va(eigenaar)
    zet_va(eigenaar, naam="Zondagtocht", vorm="reeks", maand=1, weekdag=6, n=-1, aantal=4, stap=1)

    eerste = draai()

    assert (eerste.status, eerste.aantallen["ideeen"]) == ("geslaagd", 2 + 8)
    assert [r[2] for r in activiteiten(eigenaar, "Proefles vlakwater")] == [
        date(2027, 3, 16), date(2028, 3, 21),
    ]  # fmt: skip
    assert activiteiten(eigenaar, "Zondagtocht")[-1][2] == date(2028, 2, 20)
    tweede = draai()
    assert tweede.aantallen["ideeen"] == 0
    assert len(activiteiten(eigenaar)) == 10  # de unieke sleutel houdt dubbele ideeën tegen
    (regel,) = eigenaar(
        "SELECT actor_soort, actor_naam, verwijzingen, gegevens FROM logregel WHERE actie = 'idee.aangevuld'"
    )
    assert tuple(regel) == ("taak", "ideeen", [], {"toegevoegd": 10})


@pytest.mark.usefixtures("worker")
def test_de_taak_laat_een_verzet_idee_een_klaar_idee_en_het_verleden_staan(eigenaar):
    va_id = zet_va(eigenaar)
    draai()
    eigenaar(
        "UPDATE activiteit SET datum = '2027-03-18', einddatum = '2027-03-18', eigen_datum = true"
        " WHERE jaar = 2027"
    )
    eigenaar("UPDATE activiteit SET status = 'klaar', naam = 'Anders' WHERE jaar = 2028")
    eigenaar("DELETE FROM logregel")

    run = draai()

    assert run.aantallen["ideeen"] == 0
    assert [(r[0], r[2], r[4]) for r in activiteiten(eigenaar)] == [
        (2027, date(2027, 3, 18), "idee"), (2028, date(2028, 3, 21), "klaar"),
    ]  # fmt: skip
    assert eigenaar("SELECT count(*) FROM logregel WHERE actie = 'idee.aangevuld'") == [
        (0,)
    ]  # geen nieuws
    assert va_id


@pytest.mark.usefixtures("worker")
def test_vorm_datum_zonder_datum_voor_een_jaar_geeft_geen_idee_voor_dat_jaar(eigenaar):
    va_id = zet_va(eigenaar, naam="Tochtweekend", vorm="datum", maand=None, weekdag=None, n=None)
    eigenaar(
        "INSERT INTO vaste_activiteit_datum (vaste_activiteit_id, jaar, datum) VALUES (:v, 2027, '2027-06-12')",
        v=va_id,
    )

    draai()

    assert [(r[0], r[2]) for r in activiteiten(eigenaar)] == [
        (2027, date(2027, 6, 12))
    ]  # niet 2026 of 2028


@pytest.mark.usefixtures("worker")
def test_een_relatief_volgt_de_berekende_datum_van_de_andere_en_niet_haar_verzette_idee(eigenaar):
    open_dag = zet_va(eigenaar, naam="Open dag", soort="open_dag", maand=9, weekdag=5, n=1)
    zet_va(
        eigenaar, naam="Cursus", soort="cursus_beginners", vorm="relatief", maand=None,
        weekdag=2, n=None, basis_id=open_dag, verschil=1, variant="woensdag",
    )  # fmt: skip
    eigenaar(  # Wies verzette het idee van de open dag met de hand
        "INSERT INTO activiteit (vaste_activiteit_id, jaar, volgnummer, naam, commissie, soort,"
        " datum, einddatum, eigen_datum) VALUES (:v, 2027, 1, 'Open dag', 'Bestuur', 'open_dag',"
        " '2027-09-18', '2027-09-18', true)", v=open_dag,
    )  # fmt: skip

    draai()

    assert [r[2] for r in activiteiten(eigenaar, "Cursus")] == [
        date(2027, 9, 8)
    ]  # niet 22 september
    assert [r[2] for r in activiteiten(eigenaar, "Open dag")] == [date(2027, 9, 18)]  # bleef staan


@pytest.mark.usefixtures("worker")
def test_de_taak_gebruikt_vakanties_en_lange_weekenden_van_de_geraakte_jaren(eigenaar):
    eigenaar(
        "INSERT INTO vakantie (naam, van, tot) VALUES ('Testzomer', '2027-07-01', '2027-09-05')"
    )
    zet_va(eigenaar, naam="Open dag", overslaan=True, maand=9, weekdag=5, n=1)
    # De derde zaterdag van april 2028 (15 april) valt in het paasweekend (14 tot en met 17 april).
    zet_va(eigenaar, naam="Paasactiviteit", overslaan=True, maand=4, weekdag=5, n=3)

    draai()

    assert [r[2] for r in activiteiten(eigenaar, "Open dag")] == [date(2027, 9, 11)]
    assert [r[2] for r in activiteiten(eigenaar, "Paasactiviteit")] == [
        date(2027, 4, 17), date(2028, 4, 22),
    ]  # fmt: skip


@pytest.mark.usefixtures("worker")
def test_de_taak_telt_een_mislukte_berekening_niet_als_geslaagd(eigenaar, monkeypatch):
    zet_va(eigenaar)
    monkeypatch.setattr(ideeen, "gewenst", lambda *a: 1 / 0)

    run = draai()

    assert run.status == "mislukt"
    assert activiteiten(eigenaar) == []
    assert eigenaar("SELECT count(*) FROM logregel WHERE actie = 'idee.aangevuld'") == [(0,)]


@pytest.mark.parametrize(
    "kolommen",
    [
        {"maand": None},  # maanddag zonder maand
        {"vorm": "reeks"},  # reeks zonder aantal en stap
        {"vorm": "relatief", "maand": None},  # relatief zonder basis
        {"soort": "cursus_beginners"},  # cursus zonder variant
        {"dagen": 0},
        {"vorm": "onzin"},
    ],
)
def test_de_database_weigert_een_rij_zonder_de_parameters_die_de_worker_nodig_heeft(
    eigenaar, kolommen
):
    with pytest.raises(Exception, match="check constraint"):
        zet_va(eigenaar, **kolommen)


# Relatief vanaf het begin van de zomertijd of de wintertijd (#72)

ZATERDAG_VOOR_ZOMERTIJD = {
    "naam": "Zaterdag voor de zomertijd",
    "commissie": "Bestuur",
    "soort": "overig",
    "vorm": "relatief",
    "dagen": "1",
    "basis_id": "zomertijd",
    "verschil": "-1",
    "begin": "",
    "eind": "",
    "maand": "",
    "weekdag": "",
    "n": "",
}


def test_wies_legt_de_zaterdag_voor_de_zomertijd_vast_en_ziet_hem_terug_in_het_scherm(
    web_rol, wies
):
    va_id = maak(wies, **ZATERDAG_VOOR_ZOMERTIJD)

    rij = va_rij(web_rol, va_id)
    assert (rij.basis_wissel, rij.basis_id, rij.verschil) == ("zomertijd", None, -1)
    assert [d for _, _, d in ideeen_van(web_rol, "Zaterdag voor de zomertijd")] == [
        date(2027, 3, 27), date(2028, 3, 25),
    ]  # fmt: skip
    (regel,) = regels(web_rol, "vaste_activiteit.toegevoegd")
    assert regel.gegevens["basis_wissel"] == {"oud": None, "nieuw": "zomertijd"}
    pagina = wies.get(f"/vaste-activiteiten/{va_id}").text
    assert '<option value="zomertijd" selected>Begin zomertijd</option>' in pagina


def test_de_keuzelijst_heeft_beide_tijdwissels_en_de_andere_vaste_activiteiten(wies):
    maak(wies, **EERSTE_ZATERDAG)

    lijst = wies.get("/vaste-activiteiten").text

    for optie in ("Begin zomertijd", "Begin wintertijd", "Open dag"):
        assert f">{optie}</option>" in lijst


def test_wijzigen_van_een_andere_vaste_activiteit_naar_een_tijdwissel_en_terug(web_rol, wies):
    basis = maak(wies, **EERSTE_ZATERDAG)
    va_id = maak(wies, **{**ZATERDAG_VOOR_ZOMERTIJD, "basis_id": str(basis)})
    assert (va_rij(web_rol, va_id).basis_id, va_rij(web_rol, va_id).basis_wissel) == (basis, None)

    antwoord = post(
        wies, f"/vaste-activiteiten/{va_id}", {**ZATERDAG_VOOR_ZOMERTIJD, "basis_id": "wintertijd"}
    )

    assert antwoord.status_code == 302
    rij = va_rij(web_rol, va_id)
    assert (rij.basis_id, rij.basis_wissel) == (None, "wintertijd")
    assert [d for _, _, d in ideeen_van(web_rol, "Zaterdag voor de zomertijd")] == [
        date(2027, 10, 30),
    ]  # het venster van de klok eindigt op 2028-06-01  # fmt: skip
    antwoord = post(
        wies, f"/vaste-activiteiten/{va_id}", {**ZATERDAG_VOOR_ZOMERTIJD, "basis_id": str(basis)}
    )
    assert antwoord.status_code == 302
    rij = va_rij(web_rol, va_id)
    assert (rij.basis_id, rij.basis_wissel) == (basis, None)  # nooit twee bases tegelijk


def test_een_tijdwissel_hangt_van_geen_andere_vaste_activiteit_af(web_rol, wies):
    basis = maak(wies, **EERSTE_ZATERDAG)
    va_id = maak(wies, **ZATERDAG_VOOR_ZOMERTIJD)

    antwoord = post(wies, f"/vaste-activiteiten/{basis}/verwijderen", {}, "/vaste-activiteiten")

    assert antwoord.status_code == 302  # niet geweigerd (409)
    assert va_rij(web_rol, va_id) is not None


@pytest.mark.parametrize("basis", ["", "lente", "Zomertijd", "9999", GROOT[0]])
def test_een_ongeldige_of_ontbrekende_basis_geeft_422_bij_het_veld(web_rol, wies, basis):
    antwoord = post(wies, "/vaste-activiteiten", {**ZATERDAG_VOOR_ZOMERTIJD, "basis_id": basis})

    assert antwoord.status_code == 422
    assert 'id="nieuw-basis_id-fout"' in antwoord.text
    assert (
        "Kies het begin van de zomertijd of wintertijd, of een bestaande vaste activiteit."
        in antwoord.text
    )
    assert rijen(web_rol, VasteActiviteit) == []


@pytest.mark.usefixtures("worker")
def test_de_taak_ideeen_maakt_ideeen_voor_een_activiteit_met_basis_zomertijd(eigenaar):
    va_id = zet_va(
        eigenaar, naam="Zaterdag voor de zomertijd", vorm="relatief", basis_wissel="zomertijd",
        verschil=-1, maand=None, weekdag=None, n=None,
    )  # fmt: skip

    run = draai()

    assert (run.status, run.aantallen["ideeen"]) == ("geslaagd", 2)
    assert [r[2] for r in activiteiten(eigenaar, "Zaterdag voor de zomertijd")] == [
        date(2027, 3, 27), date(2028, 3, 25),
    ]  # NU is 2026-12-23: het venster loopt tot 2028-06-23  # fmt: skip
    assert va_id
