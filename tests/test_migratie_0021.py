"""Migratie 0021 (M4-08, #166): `opdracht.geopend_op` en `activiteit.concept_sinds`, vulling, rechten en downgrade.

Namen zijn verzonnen. De rechten zijn getoetst met `has_column_privilege`.
"""

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import ProgrammingError

KOLOM = "SELECT has_column_privilege(:rol, :tabel, :kolom, :recht)"
KOLOMMEN = (("opdracht", "geopend_op"), ("activiteit", "concept_sinds"))
ACTIVITEITEN = (
    "INSERT INTO activiteit (id, jaar, status, naam, commissie, soort, datum, einddatum) VALUES "
    "(1, 2027, 'concept', 'Proefles vlakwater', 'Testcommissie', 'overig', '2027-03-06', '2027-03-06'), "
    "(2, 2027, 'klaar', 'Proefles kajak', 'Testcommissie', 'overig', '2027-03-13', '2027-03-13'), "
    "(3, 2027, 'concept', 'Proefles zonder opdracht', 'Testcommissie', 'overig', '2027-03-20', '2027-03-20')"
)
OPDRACHTEN = (
    "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum, aangemaakt_op) VALUES "
    "(1, 1, '0000000000000001', '2027-03-06', '2027-03-06', '2026-12-01 10:00+00'), "
    "(1, 2, '0000000000000002', '2027-03-13', '2027-03-13', '2026-11-20 10:00+00'), "
    "(2, 0, '0000000000000003', '2027-03-13', '2027-03-13', '2026-12-05 10:00+00')"
)


@pytest.fixture
def engine(alembic_config):
    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    yield engine
    engine.dispose()


def heeft(c, rol, tabel, kolom, recht):
    return c.scalar(text(KOLOM), {"rol": rol, "tabel": tabel, "kolom": kolom, "recht": recht})


def test_de_upgrade_vult_de_bestaande_rijen(alembic_config, engine):
    command.upgrade(alembic_config, "0020")
    with engine.begin() as c:
        c.execute(text(ACTIVITEITEN))
        c.execute(text(OPDRACHTEN))

    command.upgrade(alembic_config, "0021")

    with engine.connect() as c:
        # geopend_op is aangemaakt_op, en niet leeg.
        assert c.scalar(text("SELECT count(*) FROM opdracht WHERE geopend_op = aangemaakt_op")) == 3
        assert {k["name"]: k["nullable"] for k in inspect(c).get_columns("opdracht")}[
            "geopend_op"
        ] is False
        # concept_sinds: het vroegste aangemaakt_op van de opdrachten, alleen bij status concept.
        sinds = {
            r.id: r.concept_sinds
            for r in c.execute(text("SELECT id, concept_sinds FROM activiteit"))
        }
        assert str(sinds[1]) == "2026-11-20 10:00:00+00:00"
        assert sinds[2] is None  # status klaar, ook met een opdracht
        assert sinds[3] is None  # op concept zonder opdracht: geen waarschuwing
        # Een nieuwe opdracht krijgt de standaardwaarde zonder dat een rol de kolom zet.
        c.execute(
            text(
                "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum) "
                "VALUES (3, 0, '0000000000000004', '2027-03-20', '2027-03-20')"
            )
        )
        assert c.scalar(
            text(
                "SELECT geopend_op > now() - interval '1 minute' FROM opdracht WHERE les = 0 AND activiteit_id = 3"
            )
        )


def test_de_rechten_per_kolom_op_head(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    with engine.connect() as c:
        # opdracht.geopend_op: alleen web schrijft, met UPDATE; bij het maken zet de standaardwaarde het tijdstip.
        assert heeft(c, "planner_web", "opdracht", "geopend_op", "UPDATE")
        assert heeft(c, "planner_web", "opdracht", "geopend_op", "SELECT")
        assert not heeft(c, "planner_web", "opdracht", "geopend_op", "INSERT")
        for rol in ("planner_api", "planner_taken"):
            assert not heeft(c, rol, "opdracht", "geopend_op", "UPDATE"), rol
            assert not heeft(c, rol, "opdracht", "geopend_op", "INSERT"), rol
        # activiteit.concept_sinds: web heeft de hele tabel (0009); de API en de taak schrijven hem niet.
        assert heeft(c, "planner_web", "activiteit", "concept_sinds", "UPDATE")
        for rol in ("planner_api", "planner_taken"):
            assert not heeft(c, rol, "activiteit", "concept_sinds", "UPDATE"), rol
            assert not heeft(c, rol, "activiteit", "concept_sinds", "SELECT"), rol
        assert not heeft(c, "planner_api", "activiteit", "concept_sinds", "INSERT")


def test_de_downgrade_neemt_kolommen_en_rechten_terug_en_upgraden_kan_opnieuw(
    alembic_config, engine
):
    command.upgrade(alembic_config, "head")
    with engine.begin() as c:
        c.execute(text(ACTIVITEITEN))
        c.execute(text(OPDRACHTEN))

    command.downgrade(alembic_config, "0020")

    with engine.connect() as c:
        for tabel, kolom in KOLOMMEN:
            assert kolom not in {k["name"] for k in inspect(c).get_columns(tabel)}
            # Het recht is weg met de kolom: PostgreSQL kent de kolom niet meer (en `opdracht.geopend_op` is eerst ingetrokken).
            with pytest.raises(ProgrammingError, match="does not exist"):
                heeft(c, "planner_web", tabel, kolom, "UPDATE")
            c.rollback()
        # De rechten van 0020 blijven.
        assert heeft(c, "planner_web", "opdracht", "uitkomst", "UPDATE")
        assert c.scalar(text("SELECT count(*) FROM opdracht")) == 3  # de opdrachten blijven

    command.upgrade(alembic_config, "head")
    with engine.connect() as c:
        assert heeft(c, "planner_web", "opdracht", "geopend_op", "UPDATE")
        assert heeft(c, "planner_web", "activiteit", "concept_sinds", "UPDATE")
