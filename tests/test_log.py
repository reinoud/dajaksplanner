"""Het log en de databaserechten (ADR-006, ADR-007): schrijven, rollback, verboden velden,
afscherming per rol en de indeling van actiecodes in twee logs."""

import ast
import re
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import ProgrammingError

from app.domein import log
from app.models import Logregel, Taakrun, db

BRAM = log.Actor("account", 1, "Bram")


def aantal(sessie, model):
    return sessie.scalar(select(func.count()).select_from(model))


def test_geslaagde_wijziging_geeft_precies_een_logregel(db_sessie):
    log.schrijf(
        BRAM,
        "gebruiker.rol_gewijzigd",
        ["gebruiker:2"],
        {"rol": {"oud": "kijker", "nieuw": "bewerker"}},
    )
    db_sessie.commit()

    regel = db_sessie.scalars(select(Logregel)).one()
    assert (regel.actor_soort, regel.actor_id, regel.actor_naam) == ("account", 1, "Bram")
    assert regel.actie == "gebruiker.rol_gewijzigd"
    assert regel.verwijzingen == ["gebruiker:2"]
    assert regel.gegevens == {"rol": {"oud": "kijker", "nieuw": "bewerker"}}
    assert regel.tijdstip.tzinfo is not None


def test_rollback_haalt_wijziging_en_logregel_samen_weg(db_sessie):
    # Taakrun staat hier voor "de wijziging": er is nog geen domeinfunctie die iets wijzigt.
    db_sessie.add(Taakrun(taak="opschoning", status="bezig"))
    log.schrijf(log.CLI, "opschoning.uitgevoerd", [], {"logregels": 3})
    db_sessie.flush()
    assert aantal(db_sessie, Logregel) == 1
    db_sessie.rollback()

    assert aantal(db_sessie, Logregel) == 0
    assert aantal(db_sessie, Taakrun) == 0


@pytest.mark.parametrize("veld", sorted(log.VERBODEN))
def test_verboden_veld_komt_als_gewijzigd_in_het_log(db_sessie, veld):
    log.schrijf(
        log.CLI,
        "gebruiker.uitgenodigd",
        ["gebruiker:3"],
        {veld: {"oud": "Zeer-Oud-1", "nieuw": "Zeer-Nieuw-2"}, "rol": "kijker"},
    )
    db_sessie.commit()

    regel = db_sessie.scalars(select(Logregel)).one()
    assert regel.gegevens == {veld: "gewijzigd", "rol": "kijker"}
    assert "Zeer" not in str(regel.gegevens)


def test_verboden_veld_genest_of_met_hoofdletters_komt_als_gewijzigd_in_het_log(db_sessie):
    log.schrijf(
        log.CLI,
        "gebruiker.uitgenodigd",
        ["gebruiker:3"],
        {"activiteit": {"Organisator": "Zeer-Geheim"}, "lijst": [{"WACHTWOORD": "Zeer-Geheim"}]},
    )
    db_sessie.commit()

    regel = db_sessie.scalars(select(Logregel)).one()
    assert regel.gegevens == {
        "activiteit": {"Organisator": "gewijzigd"},
        "lijst": [{"WACHTWOORD": "gewijzigd"}],
    }


def test_onbekende_actiecode_wordt_geweigerd(db_sessie):
    with pytest.raises(ValueError, match="onbekende actiecode"):
        log.schrijf(BRAM, "gebruiker.verzonnen", [])
    assert aantal(db_sessie, Logregel) == 0


def test_onbekende_actor_soort_wordt_door_de_database_geweigerd(db_sessie):
    log.schrijf(log.Actor("robot", None, "R2"), "gebruiker.ingelogd", [])
    with pytest.raises(Exception, match="actor_soort"):
        db_sessie.flush()


INSERT_LOG = "INSERT INTO logregel (actor_soort, actor_naam, actie) VALUES ('cli', 'cli', 'x.y')"
INSERT_RUN = "INSERT INTO taakrun (taak, status) VALUES ('opschoning', 'geslaagd')"


def test_web_mag_log_lezen_en_aanvullen(als_rol):
    assert als_rol("planner_web", INSERT_LOG) == 1
    assert als_rol("planner_web", "SELECT * FROM logregel") == 0  # de insert is teruggedraaid


@pytest.mark.parametrize(
    "sql", ["UPDATE logregel SET actie = 'x.z'", "DELETE FROM logregel", "TRUNCATE logregel"]
)
def test_web_mag_log_niet_wijzigen_of_verwijderen(als_rol, sql):
    with pytest.raises(ProgrammingError, match="permission denied for table logregel"):
        als_rol("planner_web", sql)


def test_web_mag_taakrun_alleen_lezen(als_rol):
    assert als_rol("planner_web", "SELECT * FROM taakrun") == 0  # voor de statuspagina (M1-08)
    for sql in (INSERT_RUN, "UPDATE taakrun SET status = 'mislukt'", "DELETE FROM taakrun"):
        with pytest.raises(ProgrammingError, match="permission denied for table taakrun"):
            als_rol("planner_web", sql)


@pytest.mark.parametrize("tabel,insert", [("logregel", INSERT_LOG), ("taakrun", INSERT_RUN)])
def test_taken_mag_lezen_aanmaken_en_verwijderen(als_rol, tabel, insert):
    assert als_rol("planner_taken", insert) == 1
    assert als_rol("planner_taken", f"SELECT * FROM {tabel}") == 0
    assert als_rol("planner_taken", f"DELETE FROM {tabel}") == 0


def test_taken_mag_het_log_niet_bijwerken(als_rol):
    with pytest.raises(ProgrammingError, match="permission denied for table logregel"):
        als_rol("planner_taken", "UPDATE logregel SET actie = 'x.z'")


def test_taken_mag_een_run_bijwerken_maar_niet_zijn_taak_of_start(als_rol):
    als_rol("planner_taken", INSERT_RUN)  # alleen om te laten zien dat het kan; draait terug
    assert als_rol("planner_taken", "UPDATE taakrun SET status = 'mislukt', aantallen = '{}'") == 0
    for kolom in ("taak = 'x'", "gestart_op = now()"):
        with pytest.raises(ProgrammingError, match="permission denied for table taakrun"):
            als_rol("planner_taken", f"UPDATE taakrun SET {kolom}")


INSERT_CHALLENGE = "INSERT INTO gebruikte_challenge (challenge) VALUES ('\\x00'::bytea)"


def test_web_mag_challenges_lezen_en_toevoegen_maar_niet_verwijderen(als_rol):
    assert als_rol("planner_web", INSERT_CHALLENGE) == 1
    assert als_rol("planner_web", "SELECT * FROM gebruikte_challenge") == 0
    for sql in (
        "DELETE FROM gebruikte_challenge",
        "UPDATE gebruikte_challenge SET gebruikt_op = now()",
    ):
        with pytest.raises(
            ProgrammingError, match="permission denied for table gebruikte_challenge"
        ):
            als_rol("planner_web", sql)


def test_taken_mag_challenges_lezen_en_verwijderen_maar_niet_toevoegen(als_rol):
    assert als_rol("planner_taken", "SELECT * FROM gebruikte_challenge") == 0
    assert als_rol("planner_taken", "DELETE FROM gebruikte_challenge") == 0
    with pytest.raises(ProgrammingError, match="permission denied for table gebruikte_challenge"):
        als_rol("planner_taken", INSERT_CHALLENGE)


def test_web_leest_de_migratieversie(als_rol):
    # /health/ready leest alembic_version als planner_web.
    assert als_rol("planner_web", "SELECT version_num FROM alembic_version") == 1


def test_modellen_komen_overeen_met_de_migraties(gemigreerde_db):
    engine = create_engine(gemigreerde_db)
    with engine.connect() as c:
        verschillen = compare_metadata(MigrationContext.configure(c), db.metadata)
    engine.dispose()
    assert verschillen == []


# Actiecodes (acceptatiecriterium 5)


def test_elke_actiecode_hoort_bij_precies_een_log():
    assert log.TECHNISCH, "het technische log is leeg"
    assert not log.PLANNING & log.TECHNISCH, "een code staat in beide logs"
    for code in log.PLANNING | log.TECHNISCH:
        assert re.fullmatch(r"[a-z_]+\.[a-z_]+", code), code


def gelogde_acties(bron):
    """De actiecodes uit elke aanroep van log.schrijf; een code die geen letterlijke tekst is, faalt."""
    acties = set()
    for knoop in ast.walk(ast.parse(bron)):
        if _is_aanroep(knoop, "log", "schrijf"):
            assert isinstance(knoop.args[1], ast.Constant), "actiecode is geen letterlijke tekst"
            acties.add(knoop.args[1].value)
    return acties


def test_elke_gelogde_actie_staat_in_een_log():
    code = "def f():\n    log.schrijf(actor, 'gebruiker.ingelogd', [])\n"
    assert gelogde_acties(code) == {"gebruiker.ingelogd"}  # de scan werkt
    for pad in Path("app").rglob("*.py"):
        assert gelogde_acties(pad.read_text(encoding="utf-8")) <= log.PLANNING | log.TECHNISCH, pad
    # Omgekeerd (een code die nergens wordt geschreven) kan pas als de domeinfuncties er zijn.


# Vangnet: elke wijzigende domeinfunctie schrijft een logregel


def _is_aanroep(knoop, object_naam, attribuut):
    return (
        isinstance(knoop, ast.Call)
        and isinstance(knoop.func, ast.Attribute)
        and knoop.func.attr == attribuut
        and getattr(knoop.func.value, "id", "") == object_naam
    )


def functies_zonder_log(bron):
    """Publieke functies die via db.session schrijven maar log.schrijf niet aanroepen.

    shortcut: ziet alleen db.session.add, add_all, delete, merge en execute; een wijziging door een
    attribuut te zetten op een geladen object ziet de scan niet. Leest een domeinfunctie, gebruik
    dan db.session.scalars of get, niet execute. Verfijnen als de eerste domeinfunctie dat vraagt.
    """
    fout = []
    for functie in ast.walk(ast.parse(bron)):
        if not isinstance(functie, ast.FunctionDef) or functie.name.startswith("_"):
            continue
        knopen = list(ast.walk(functie))
        schrijft = any(
            isinstance(k, ast.Attribute)
            and k.attr in {"add", "add_all", "delete", "merge", "execute"}
            and isinstance(k.value, ast.Attribute)
            and k.value.attr == "session"
            for k in knopen
        )
        if schrijft and not any(_is_aanroep(k, "log", "schrijf") for k in knopen):
            fout.append(functie.name)
    return fout


def test_vangnet_herkent_een_functie_zonder_logregel():
    bron = (
        "def wijzig(x):\n    db.session.add(x)\n"
        "def wijzig_gelogd(x):\n    db.session.add(x)\n    log.schrijf(a, 'gebruiker.ingelogd', [])\n"
        "def _helper(x):\n    db.session.add(x)\n"
        "def lees(i):\n    return db.session.get(M, i)\n"
    )
    assert functies_zonder_log(bron) == ["wijzig"]


def test_elke_wijzigende_domeinfunctie_schrijft_een_logregel():
    # Slaagt nu zonder domeinfuncties: ze komen met M1-03. Vanaf dan faalt deze test voor elke
    # domeinfunctie die db.session wijzigt zonder log.schrijf.
    for pad in Path("app/domein").glob("*.py"):
        if pad.name != "log.py":
            assert functies_zonder_log(pad.read_text(encoding="utf-8")) == [], pad
