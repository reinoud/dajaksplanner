"""Gedeelde fixtures. De databasetests draaien tegen een eigen database die op _test eindigt."""

import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app import create_app
from app.models import db

# Fernet-sleutel en geheim alleen voor de tests; geen echte waarden.
GELDIGE_OMGEVING = {
    "APP_OMGEVING": "ontwikkeling",
    "DIENST": "web",
    "BASIS_URL": "http://localhost:8080",
    "DOMEIN": "localhost",
    "SECRET_KEY": "x" * 32,
    "TOTP_SLEUTEL": "MDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTIzNDU2Nzg5MDE=",
    "DATABASE_URL": "postgresql+psycopg://niemand:geen@127.0.0.1:1/geen",
}


@pytest.fixture
def omgeving(monkeypatch):
    """Een volledige, geldige omgeving; tests passen er één waarde van aan."""
    for naam in list(os.environ):
        if naam in GELDIGE_OMGEVING or naam.endswith("_FILE") or naam == "TRAEFIK_CERTRESOLVER":
            monkeypatch.delenv(naam)
    for naam, waarde in GELDIGE_OMGEVING.items():
        monkeypatch.setenv(naam, waarde)
    return monkeypatch


@pytest.fixture(scope="session")
def test_db_url():
    """URL van een lege testdatabase; maakt die aan als ze ontbreekt."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.fail("TEST_DATABASE_URL ontbreekt; zie documentatie/beheer/lokaal-starten.md")
    doel = make_url(url)
    # Het schema wordt leeggemaakt: nooit op een database die geen testdatabase is.
    assert doel.database.endswith("_test"), "TEST_DATABASE_URL moet naar een database *_test wijzen"
    beheer = create_engine(doel.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with beheer.connect() as c:
        if not c.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": doel.database}):
            c.execute(text(f'CREATE DATABASE "{doel.database}"'))
        # Rollen zijn clusterbreed. docker/db-init.sh maakt ze met een wachtwoord; de tests loggen niet
        # in als deze rollen maar gebruiken SET ROLE, dus een rol zonder wachtwoord volstaat.
        for rol in ("planner_web", "planner_taken"):
            if not c.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": rol}):
                c.execute(text(f"CREATE ROLE {rol}"))
    beheer.dispose()
    return url


@pytest.fixture
def lege_db(test_db_url):
    """De testdatabase zonder tabellen."""
    engine = create_engine(test_db_url)
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    return test_db_url


@pytest.fixture
def alembic_config(lege_db):
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", lege_db)
    return config


@pytest.fixture
def gemigreerde_db(alembic_config):
    """De testdatabase op de nieuwste migratie."""
    command.upgrade(alembic_config, "head")
    return alembic_config.get_main_option("sqlalchemy.url")


@pytest.fixture
def als_rol(gemigreerde_db):
    """Voert SQL uit als een databaserol, in een eigen transactie die altijd terugdraait.

    Geeft het aantal rijen terug; een geweigerd recht geeft ProgrammingError.
    """
    engine = create_engine(gemigreerde_db)

    def voer_uit(rol, sql):
        with engine.connect() as c:
            c.execute(text(f"SET LOCAL ROLE {rol}"))
            try:
                return c.execute(text(sql)).rowcount
            finally:
                c.rollback()

    yield voer_uit
    engine.dispose()


@pytest.fixture
def app(omgeving, lege_db):
    omgeving.setenv("DATABASE_URL", lege_db)
    return create_app()


@pytest.fixture
def db_sessie(omgeving, gemigreerde_db):
    """De Flask-sessie op de gemigreerde testdatabase, binnen een app-context."""
    omgeving.setenv("DATABASE_URL", gemigreerde_db)
    with create_app().app_context():
        yield db.session
        db.session.rollback()
