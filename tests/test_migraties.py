"""Elke migratie moet heen, terug en weer heen kunnen, en er is één head."""

from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text


def test_er_is_een_head(alembic_config):
    assert len(ScriptDirectory.from_config(alembic_config).get_heads()) == 1


def test_downgrade_haalt_de_tabellen_weg(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "0001")
    engine = create_engine(url)
    assert not {"logregel", "taakrun", "gebruiker", "uitnodiging"} & set(
        inspect(engine).get_table_names()
    )
    engine.dispose()


def test_downgrade_naar_0003_haalt_alleen_de_accounttabellen_weg(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "0003")
    engine = create_engine(url)
    tabellen = set(inspect(engine).get_table_names())
    assert {"logregel", "taakrun", "gebruikte_challenge"} <= tabellen
    assert not {"gebruiker", "uitnodiging"} & tabellen
    engine.dispose()


def test_upgrade_downgrade_upgrade(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    engine = create_engine(url)
    tabellen = inspect(engine).get_table_names()
    assert {"alembic_version", "logregel", "taakrun", "gebruiker", "uitnodiging"} <= set(tabellen)
    engine.dispose()


def test_downgrade_naar_0002_haalt_challenges_en_hartslag_weg(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "0002")
    engine = create_engine(url)
    assert "gebruikte_challenge" not in inspect(engine).get_table_names()
    assert "bijgewerkt_op" not in {k["name"] for k in inspect(engine).get_columns("taakrun")}
    with engine.connect() as c:
        recht = "SELECT has_column_privilege('planner_taken', 'taakrun', 'status', 'UPDATE')"
        assert c.scalar(text(recht)) is False
    engine.dispose()


def test_downgrade_naar_0004_haalt_actief_en_het_verwijderrecht_weg(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    recht = "SELECT has_table_privilege('planner_web', 'gebruiker', :recht)"
    command.upgrade(alembic_config, "head")
    engine = create_engine(url)
    with engine.connect() as c:
        assert c.scalar(text(recht), {"recht": "DELETE"}) is True
        assert "actief" in {k["name"] for k in inspect(engine).get_columns("gebruiker")}

    command.downgrade(alembic_config, "0004")

    with engine.connect() as c:
        assert c.scalar(text(recht), {"recht": "DELETE"}) is False
        assert c.scalar(text(recht), {"recht": "UPDATE"}) is True  # het recht van 0004 blijft
        assert "actief" not in {k["name"] for k in inspect(engine).get_columns("gebruiker")}
    engine.dispose()
