"""Elke migratie moet heen, terug en weer heen kunnen, en er is één head."""

import pytest
from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import ProgrammingError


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


def test_passkey_rechten_van_web_en_taken_en_de_downgrade_naar_0006(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    tabel = "SELECT has_table_privilege(:rol, 'passkey', :recht)"
    kolom = "SELECT has_column_privilege(:rol, 'passkey', :kolom, 'UPDATE')"
    command.upgrade(alembic_config, "head")
    engine = create_engine(url)
    with engine.connect() as c:
        for recht in ("SELECT", "INSERT", "DELETE"):
            assert c.scalar(text(tabel), {"rol": "planner_web", "recht": recht}) is True, recht
        assert c.scalar(text(tabel), {"rol": "planner_web", "recht": "UPDATE"}) is False
        for kol in ("teller", "laatst_gebruikt_op"):
            assert c.scalar(text(kolom), {"rol": "planner_web", "kolom": kol}) is True, kol
        for kol in ("credential_id", "publieke_sleutel", "gebruiker_id", "naam"):
            assert c.scalar(text(kolom), {"rol": "planner_web", "kolom": kol}) is False, kol
        for recht in ("SELECT", "INSERT", "UPDATE", "DELETE"):
            assert c.scalar(text(tabel), {"rol": "planner_taken", "recht": recht}) is False, recht

    command.downgrade(alembic_config, "0006")

    with engine.connect() as c:
        assert "passkey" not in inspect(c).get_table_names()
        # Zonder tabel bestaat er geen recht meer: PostgreSQL meldt dat de relatie ontbreekt.
        with pytest.raises(ProgrammingError, match='relation "passkey" does not exist'):
            c.scalar(text(tabel), {"rol": "planner_web", "recht": "SELECT"})
    with engine.connect() as c:  # de rechten van eerdere migraties blijven
        assert c.scalar(text("SELECT has_table_privilege('planner_web', 'gebruiker', 'DELETE')"))
        assert c.scalar(
            text("SELECT has_table_privilege('planner_web', 'gebruikte_challenge', 'INSERT')")
        )
    engine.dispose()


def test_een_account_verwijderen_neemt_de_passkeys_mee_op_databaseniveau(gemigreerde_db):
    engine = create_engine(gemigreerde_db)
    with engine.begin() as c:
        c.execute(text("INSERT INTO gebruiker (naam, rol) VALUES ('Bram', 'kijker')"))
        c.execute(
            text(
                "INSERT INTO passkey (gebruiker_id, credential_id, publieke_sleutel, teller, naam)"
                " SELECT id, '\\x01', '\\x02', 0, 'Passkey 1' FROM gebruiker"
            )
        )
        c.execute(text("DELETE FROM gebruiker"))
        assert c.scalar(text("SELECT count(*) FROM passkey")) == 0
    engine.dispose()
