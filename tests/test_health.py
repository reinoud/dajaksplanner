"""Health endpoints (ADR-010): live zonder database, ready alleen op de verwachte migratie."""

from alembic import command
from sqlalchemy import create_engine, text

from app import create_app


def test_live_antwoordt_ook_zonder_database(omgeving):
    # De DATABASE_URL uit de fixture wijst naar een poort waar niets luistert.
    antwoord = create_app().test_client().get("/health/live")
    assert (antwoord.status_code, antwoord.get_json()) == (200, {"status": "ok"})


def test_ready_is_503_zonder_bereikbare_database(omgeving):
    antwoord = create_app().test_client().get("/health/ready")
    assert (antwoord.status_code, antwoord.get_json()) == (503, {"status": "niet gereed"})


def test_ready_is_503_als_de_database_een_migratie_achterloopt(app):
    # Lege database: geen versietabel.
    antwoord = app.test_client().get("/health/ready")
    assert (antwoord.status_code, antwoord.get_json()) == (503, {"status": "niet gereed"})


def test_ready_is_503_bij_een_andere_migratieversie(app, alembic_config):
    command.upgrade(alembic_config, "head")
    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    with engine.begin() as c:
        c.execute(text("UPDATE alembic_version SET version_num = '0000'"))
    engine.dispose()
    antwoord = app.test_client().get("/health/ready")
    assert (antwoord.status_code, antwoord.get_json()) == (503, {"status": "niet gereed"})


def test_ready_is_200_op_de_head(app, alembic_config):
    command.upgrade(alembic_config, "head")
    antwoord = app.test_client().get("/health/ready")
    assert (antwoord.status_code, antwoord.get_json()) == (200, {"status": "ok"})
