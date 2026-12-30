"""M4-05 (#163): de eenmalige import `flask planning importeren <bestand>` (ADR-016).

Alle namen en titels zijn verzonnen. Elk criterium van het issue heeft een test; de ongeldige records staan
als lijst van gevallen, elk met het recordnummer in de melding en zonder inhoud.
"""

import copy
import json

import pytest
from sqlalchemy import create_engine, select, text

from app.domein import ideeen, log
from app.models import Activiteit, Logregel, db
from tests import test_keuzes

eigenaar, lijsten = test_keuzes.eigenaar, test_keuzes.lijsten  # fixtures van test_keuzes

IDEE = {
    "title": "Proefles vlakwater",
    "start": "2027-03-16",
    "end": "2027-03-16",
    "t1": "10:00",
    "t2": "12:30",
    "allday": False,
    "desc": "Een proefles voor beginners.\nNeem een handdoek mee.",
    "level": 2,
    "cats": ["testcategorie"],
    "tags": ["testtag"],
    "venue": "Testlocatie",
    "org": "Testorganisator A",
    "status": "idee",
}
SITE = {**IDEE, "title": "Al op de site", "status": "site"}


@pytest.fixture
def na_lezing(eigenaar, lijsten):
    """De stand na een geslaagde lezing: een run in `taakrun` en de keuzelijsten."""
    eigenaar("INSERT INTO taakrun (taak, status) VALUES ('lezen_wordpress', 'geslaagd')")


def importeer(web, tmp_path, records, inhoud=None):
    bestand = tmp_path / "planning.json"
    bestand.write_bytes(inhoud if inhoud is not None else json.dumps(records).encode())
    return web.test_cli_runner().invoke(args=["planning", "importeren", str(bestand)])


def activiteiten(web):
    with web.app_context():
        return db.session.scalars(select(Activiteit).order_by(Activiteit.id)).all()


def logregels(web):
    with web.app_context():
        return db.session.scalars(
            select(Logregel).where(Logregel.actie == "planning.geimporteerd")
        ).all()


# Criterium 1: alleen ideeën worden activiteiten; keuzes op naam, onbekend blijft leeg


def test_alleen_ideeen_worden_activiteiten_met_soort_overig_en_lege_commissie(
    web_rol, tmp_path, na_lezing
):
    uitvoer = importeer(web_rol, tmp_path, [IDEE, SITE, {**IDEE, "title": "Tweede"}])

    assert uitvoer.exit_code == 0, uitvoer.output
    assert "Geïmporteerd: 2, overgeslagen: 1" in uitvoer.output
    eerste, tweede = activiteiten(web_rol)
    assert (eerste.naam, tweede.naam) == ("Proefles vlakwater", "Tweede")
    assert (eerste.status, eerste.soort, eerste.commissie) == ("idee", "overig", "")
    assert (eerste.datum.isoformat(), eerste.einddatum.isoformat(), eerste.jaar) == (
        "2027-03-16",
        "2027-03-16",
        2027,
    )
    assert (eerste.begin.isoformat(), eerste.eind.isoformat()) == ("10:00:00", "12:30:00")
    assert eerste.beschrijving == IDEE["desc"] and eerste.niveau == 2
    assert (eerste.vaste_activiteit_id, eerste.wp_id, eerste.eigen_datum) == (None, None, False)


def test_categorie_tags_locatie_en_organisator_worden_op_naam_gekoppeld(
    web_rol, tmp_path, na_lezing
):
    rij = {**IDEE, "cats": ["TestCategorie", " opleidingen "], "tags": ["testtag", "TESTTAG"]}

    uitvoer = importeer(web_rol, tmp_path, [rij])

    assert uitvoer.exit_code == 0, uitvoer.output
    [a] = activiteiten(web_rol)
    with web_rol.app_context():
        organisator = db.session.scalar(select(Activiteit.organisator))
    assert (a.categorieen, a.tags, a.locatie, organisator) == ([31, 32], [41], 11, 21)


def test_een_onbekende_naam_blijft_leeg_en_wordt_geteld(web_rol, tmp_path, na_lezing):
    rij = {
        **IDEE,
        "cats": ["testcategorie", "bestaat niet", ""],
        "tags": ["geen"],
        "venue": "Nergens",
    }
    rij["org"] = "Onbekende organisator"

    uitvoer = importeer(web_rol, tmp_path, [rij])

    assert uitvoer.exit_code == 0, uitvoer.output
    [a] = activiteiten(web_rol)
    with web_rol.app_context():
        organisator = db.session.scalar(select(Activiteit.organisator))
    assert (a.categorieen, a.tags, a.locatie, organisator) == ([31], [], None, None)
    assert "categorieën 2, tags 1, locaties 1, organisatoren 1" in uitvoer.output


def test_een_lege_locatie_of_organisator_telt_niet_als_onbekend(web_rol, tmp_path, na_lezing):
    uitvoer = importeer(web_rol, tmp_path, [{**IDEE, "venue": "", "org": None}])

    assert uitvoer.exit_code == 0, uitvoer.output
    assert "categorieën 0, tags 0, locaties 0, organisatoren 0" in uitvoer.output


def test_een_naam_die_in_de_lijst_dubbelzinnig_is_blijft_leeg(
    web_rol,
    tmp_path,
    na_lezing,
    eigenaar,
):
    eigenaar("INSERT INTO keuze VALUES ('locatie', 12, 'TESTLOCATIE')")

    importeer(web_rol, tmp_path, [IDEE])

    assert activiteiten(web_rol)[0].locatie is None


def test_een_hele_dag_en_een_record_zonder_tijden_krijgen_geen_tijden(web_rol, tmp_path, na_lezing):
    hele_dag = {**IDEE, "allday": True, "t1": "10:00", "t2": "11:00"}
    zonder = {**IDEE, "t1": "", "t2": None}

    uitvoer = importeer(web_rol, tmp_path, [hele_dag, zonder])

    assert uitvoer.exit_code == 0, uitvoer.output
    assert [(a.begin, a.eind) for a in activiteiten(web_rol)] == [(None, None)] * 2


def test_een_activiteit_van_meer_dagen_komt_over(web_rol, tmp_path, na_lezing):
    importeer(web_rol, tmp_path, [{**IDEE, "end": "2027-03-18", "t1": "10:00", "t2": "09:00"}])

    [a] = activiteiten(web_rol)
    assert a.einddatum.isoformat() == "2027-03-18"


# Criterium 2: nog geen geslaagde lezing


@pytest.mark.parametrize("run", [None, "mislukt", "bezig"])
def test_zonder_geslaagde_lezing_weigert_de_cli_met_uitleg_en_slaat_niets_op(
    web_rol,
    tmp_path,
    eigenaar,
    lijsten,
    run,
):
    if run:
        eigenaar("INSERT INTO taakrun (taak, status) VALUES ('lezen_wordpress', :s)", s=run)
    eigenaar("INSERT INTO taakrun (taak, status) VALUES ('ideeen', 'geslaagd')")

    uitvoer = importeer(web_rol, tmp_path, [IDEE])

    assert uitvoer.exit_code != 0
    assert "nog geen geslaagde lezing" in uitvoer.output
    assert activiteiten(web_rol) == [] and logregels(web_rol) == []


# Criterium 3: een tweede import


def test_een_tweede_import_wordt_geweigerd(web_rol, tmp_path, na_lezing):
    eerste = importeer(web_rol, tmp_path, [IDEE])

    tweede = importeer(web_rol, tmp_path, [{**IDEE, "title": "Andere"}])

    assert eerste.exit_code == 0, eerste.output
    assert tweede.exit_code != 0
    assert "al geïmporteerd" in tweede.output
    assert [a.naam for a in activiteiten(web_rol)] == ["Proefles vlakwater"]
    assert len(logregels(web_rol)) == 1


def test_een_mislukte_import_telt_niet_als_eerste_import(web_rol, tmp_path, na_lezing):
    mislukt = importeer(web_rol, tmp_path, [{**IDEE, "level": 9}])

    gelukt = importeer(web_rol, tmp_path, [IDEE])

    assert mislukt.exit_code != 0 and gelukt.exit_code == 0, gelukt.output


def test_de_controles_staan_onder_het_slot_voor_ideeen(web_rol, tmp_path, na_lezing, monkeypatch):
    """Een import die tegelijk loopt, ziet de logregel van de ander pas na de commit; het slot
    zorgt dat hij erop wacht, of met een melding stopt."""
    monkeypatch.setattr(ideeen, "SLOT_WACHTEN", "200ms")
    engine = create_engine(web_rol.config["SQLALCHEMY_DATABASE_URI"])
    with engine.connect() as c:
        c.execute(text("SELECT pg_advisory_lock(:k)"), {"k": ideeen.SLEUTEL})
        uitvoer = importeer(web_rol, tmp_path, [IDEE])
        c.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": ideeen.SLEUTEL})
    engine.dispose()

    assert uitvoer.exit_code != 0
    assert "werkt op dit moment de ideeën bij" in uitvoer.output
    assert activiteiten(web_rol) == []


# Criterium 4: één logregel met aantallen, zonder inhoud


def test_de_import_schrijft_een_logregel_met_alleen_aantallen(web_rol, tmp_path, na_lezing):
    rij = {**IDEE, "cats": ["bestaat niet"], "org": "Onbekende organisator"}

    uitvoer = importeer(web_rol, tmp_path, [rij, SITE, IDEE])

    [regel] = logregels(web_rol)
    assert (regel.actor_soort, regel.actor_naam, regel.verwijzingen) == ("cli", "cli", [])
    assert regel.gegevens == {
        "geimporteerd": 2,
        "overgeslagen": 1,
        "onbekend": {"categorieen": 1, "tags": 0, "locaties": 0, "organisatoren": 1},
    }
    tekst = json.dumps(regel.gegevens) + regel.actie + uitvoer.output
    for inhoud in ("Proefles", "Testorganisator", "Testlocatie", "testcategorie", "handdoek"):
        assert inhoud not in tekst


def test_lukt_het_loggen_niet_dan_blijft_er_niets_staan(web_rol, tmp_path, na_lezing, monkeypatch):
    """Activiteiten en logregel gaan in één transactie, anders kon een tweede import slagen."""

    def stuk(*_):
        raise RuntimeError

    monkeypatch.setattr(log, "schrijf", stuk)

    uitvoer = importeer(web_rol, tmp_path, [IDEE])

    assert uitvoer.exit_code != 0
    assert activiteiten(web_rol) == []


# Een ongeldig record laat alles mislukken


def _met(**wijziging):
    return {**IDEE, **wijziging}


def _zonder(veld):
    return {k: v for k, v in IDEE.items() if k != veld}


ONGELDIG = {
    "titel leeg": _met(title="  "),
    "titel te lang": _met(title="T" * 101),
    "titel met stuurteken": _met(title="Proef\x00les"),
    "titel geen tekst": _met(title=7),
    "datum bestaat niet": _met(start="2027-02-30"),
    "datum in andere vorm": _met(start="16-03-2027"),
    "einddatum voor begin": _met(end="2027-03-15"),
    "te lang": _met(end="2027-06-01"),
    "een tijd": _met(t2=""),
    "tijd bestaat niet": _met(t1="25:00"),
    "eind voor begin": _met(t1="12:00", t2="10:00"),
    "allday geen bool": _met(allday="ja"),
    "beschrijving te lang": _met(desc="x" * 2001),
    "niveau 4": _met(level=4),
    "niveau -1": _met(level=-1),
    "niveau bool": _met(level=True),
    "niveau tekst": _met(level="2"),
    "cats geen lijst": _met(cats="testcategorie"),
    "cats met getal": _met(cats=[31]),
    "tags te veel": _met(tags=["t"] * 51),
    "venue getal": _met(venue=11),
    "org getal": _met(org=21),
    "status onbekend": _met(status="klaar"),
    "veld ontbreekt": _zonder("desc"),
    "geen object": "Proefles",
}


@pytest.mark.parametrize("fout", ONGELDIG.values(), ids=ONGELDIG)
def test_een_ongeldig_record_laat_alles_mislukken_met_het_nummer_en_zonder_inhoud(
    web_rol, tmp_path, na_lezing, fout
):
    records = [IDEE, fout, {**IDEE, "title": "Derde"}]

    uitvoer = importeer(web_rol, tmp_path, records)

    assert uitvoer.exit_code != 0
    assert "Record 2:" in uitvoer.output
    for inhoud in ("Proefles", "Proef", "xxx", "testcategorie", "2027-02-30", "klaar", "Derde"):
        assert inhoud not in uitvoer.output
    assert activiteiten(web_rol) == [] and logregels(web_rol) == []


def test_een_ongeldig_record_van_een_site_status_telt_ook(web_rol, tmp_path, na_lezing):
    uitvoer = importeer(web_rol, tmp_path, [IDEE, {**SITE, "status": "weg"}])

    assert uitvoer.exit_code != 0 and "Record 2:" in uitvoer.output


def test_een_record_van_de_site_wordt_niet_op_de_rest_gecontroleerd(web_rol, tmp_path, na_lezing):
    uitvoer = importeer(web_rol, tmp_path, [{**SITE, "level": 9, "start": "onzin"}, IDEE])

    assert uitvoer.exit_code == 0, uitvoer.output
    assert "Geïmporteerd: 1, overgeslagen: 1" in uitvoer.output


@pytest.mark.parametrize(
    "inhoud",
    [b"geen json", b'{"title": "x"}', b"\xff\xfe", b"[" * 100000, b"[]" + b" " * (2 * 1024 * 1024)],
    ids=["tekst", "object", "geen utf-8", "te diep", "te groot"],
)
def test_een_bestand_dat_geen_lijst_van_records_is_laat_de_import_mislukken(
    web_rol, tmp_path, na_lezing, inhoud
):
    uitvoer = importeer(web_rol, tmp_path, None, inhoud=inhoud)

    assert uitvoer.exit_code != 0
    assert uitvoer.exception is None or isinstance(uitvoer.exception, SystemExit), uitvoer.exception
    assert activiteiten(web_rol) == [] and logregels(web_rol) == []


def test_te_veel_records_laat_de_import_mislukken(web_rol, tmp_path, na_lezing):
    uitvoer = importeer(web_rol, tmp_path, [copy.deepcopy(SITE)] * 1001)

    assert uitvoer.exit_code != 0 and "hooguit 1000" in uitvoer.output


def test_een_onbekend_bestand_wordt_door_de_cli_geweigerd(web_rol, tmp_path, na_lezing):
    uitvoer = web_rol.test_cli_runner().invoke(
        args=["planning", "importeren", str(tmp_path / "ontbreekt.json")]
    )

    assert uitvoer.exit_code != 0 and activiteiten(web_rol) == []


def test_een_lijst_zonder_ideeen_is_een_import_die_niets_toevoegt(web_rol, tmp_path, na_lezing):
    uitvoer = importeer(web_rol, tmp_path, [SITE])

    assert uitvoer.exit_code == 0, uitvoer.output
    assert [r.gegevens["geimporteerd"] for r in logregels(web_rol)] == [0]
