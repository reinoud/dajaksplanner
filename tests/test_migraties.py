"""Elke migratie moet heen, terug en weer heen kunnen, en er is één head."""

from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect


def test_er_is_een_head(alembic_config):
    assert len(ScriptDirectory.from_config(alembic_config).get_heads()) == 1


def test_downgrade_haalt_de_tabellen_weg(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "0001")
    engine = create_engine(url)
    assert not {"logregel", "taakrun"} & set(inspect(engine).get_table_names())
    engine.dispose()


def test_upgrade_downgrade_upgrade(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    engine = create_engine(url)
    tabellen = inspect(engine).get_table_names()
    assert {"alembic_version", "logregel", "taakrun"} <= set(tabellen)
    engine.dispose()
