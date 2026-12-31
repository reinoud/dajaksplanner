"""Elke migratie moet heen, terug en weer heen kunnen, en er is één head."""

import pytest
from alembic import command
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, ProgrammingError

EIGENAAR = "planner_eigenaar_test"


@pytest.fixture
def alembic_config_eigenaar(alembic_config):
    """Alembic als gewone eigenaar van de testdatabase: een rol zonder superuser, zoals `planner`."""
    url = make_url(alembic_config.get_main_option("sqlalchemy.url"))
    beheer = create_engine(url, isolation_level="AUTOCOMMIT")  # de superuser van TEST_DATABASE_URL
    with beheer.connect() as c:
        if not c.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": EIGENAAR}):
            c.execute(text(f"CREATE ROLE {EIGENAAR}"))
        c.execute(
            text(
                f"ALTER ROLE {EIGENAAR} LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB"
                " PASSWORD 'alleen-voor-de-test'"
            )
        )
        c.execute(text(f'ALTER DATABASE "{url.database}" OWNER TO {EIGENAAR}'))
        c.execute(text(f"ALTER SCHEMA public OWNER TO {EIGENAAR}"))
    eigenaar_url = url.set(username=EIGENAAR, password="alleen-voor-de-test")
    alembic_config.set_main_option("sqlalchemy.url", eigenaar_url.render_as_string(False))
    yield alembic_config
    with beheer.connect() as c:
        c.execute(text(f'REASSIGN OWNED BY {EIGENAAR} TO "{url.username}"'))
        c.execute(text(f'ALTER DATABASE "{url.database}" OWNER TO "{url.username}"'))
    beheer.dispose()


def test_er_is_een_head(alembic_config):
    assert len(ScriptDirectory.from_config(alembic_config).get_heads()) == 1


def test_elke_migratie_gaat_heen_en_terug_als_gewone_eigenaar(alembic_config_eigenaar):
    url = alembic_config_eigenaar.get_main_option("sqlalchemy.url")
    command.upgrade(alembic_config_eigenaar, "head")
    command.downgrade(alembic_config_eigenaar, "base")
    command.upgrade(alembic_config_eigenaar, "head")
    engine = create_engine(url)
    with engine.connect() as c:
        rol = "SELECT rolsuper OR rolcreaterole OR rolcreatedb FROM pg_roles WHERE rolname = current_user"
        assert c.scalar(text(rol)) is False  # de test draait echt zonder die rechten
        vreemd = "SELECT count(*) FROM pg_tables WHERE schemaname = 'public' AND tableowner <> current_user"
        assert c.scalar(text(vreemd)) == 0
    engine.dispose()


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


def test_vaste_gegevens_rechten_en_de_downgrade_naar_0007(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    tabel = "SELECT has_table_privilege(:rol, :tabel, :recht)"
    kolom = "SELECT has_column_privilege(:rol, :tabel, :kolom, :recht)"
    rechten = {  # (rol, tabel) -> de rechten op de hele tabel
        ("planner_web", "vakantie"): {"SELECT", "DELETE"},
        ("planner_web", "evenement"): {"SELECT", "DELETE"},
        ("planner_web", "wekelijkse_tocht"): {"SELECT", "INSERT", "UPDATE", "DELETE"},
        ("planner_web", "feestdag"): {"SELECT"},
        ("planner_taken", "vakantie"): {"SELECT"},
        ("planner_taken", "evenement"): {"SELECT"},
        ("planner_taken", "wekelijkse_tocht"): {"SELECT"},
        ("planner_taken", "feestdag"): {"SELECT", "INSERT"},
    }
    command.upgrade(alembic_config, "0008")
    engine = create_engine(url)
    with engine.connect() as c:
        for (rol, naam), toegestaan in rechten.items():
            for recht in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                gevraagd = c.scalar(text(tabel), {"rol": rol, "tabel": naam, "recht": recht})
                assert gevraagd is (recht in toegestaan), (rol, naam, recht)
        for naam, kolommen, recht in (
            ("vakantie", ("naam", "van", "tot", "herkomst"), "UPDATE"),
            ("evenement", ("naam", "van", "tot", "zeker", "herkomst"), "UPDATE"),
            ("feestdag", ("naam", "datum", "herkomst"), "UPDATE"),
            ("vakantie", ("naam", "van", "tot", "herkomst"), "INSERT"),
            ("evenement", ("naam", "van", "tot", "zeker", "herkomst"), "INSERT"),
        ):
            for kol in kolommen:
                waarden = {"rol": "planner_web", "tabel": naam, "kolom": kol, "recht": recht}
                assert c.scalar(text(kolom), waarden), waarden
        for naam, kol, recht in (
            ("vakantie", "bron_sleutel", "UPDATE"),
            ("evenement", "bron_sleutel", "UPDATE"),
            ("vakantie", "bron_sleutel", "INSERT"),
            ("evenement", "bron_sleutel", "INSERT"),
            ("feestdag", "jaar", "UPDATE"),
            ("feestdag", "soort", "UPDATE"),
        ):
            waarden = {"rol": "planner_web", "tabel": naam, "kolom": kol, "recht": recht}
            assert not c.scalar(text(kolom), waarden), waarden

    command.downgrade(alembic_config, "0007")

    with engine.connect() as c:
        assert not {"vakantie", "evenement", "feestdag", "wekelijkse_tocht"} & set(
            inspect(c).get_table_names()
        )
        # Zonder tabel bestaat er geen recht meer: PostgreSQL meldt dat de relatie ontbreekt.
        for rol, naam in rechten:
            with pytest.raises(ProgrammingError, match=f'relation "{naam}" does not exist'):
                c.scalar(text(tabel), {"rol": rol, "tabel": naam, "recht": "SELECT"})
            c.rollback()
    with engine.connect() as c:  # de rechten van de eerdere migratie blijven
        assert c.scalar(text(tabel), {"rol": "planner_web", "tabel": "passkey", "recht": "INSERT"})
    engine.dispose()


def test_vaste_activiteiten_rechten_en_de_downgrade_naar_0008(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    tabel = "SELECT has_table_privilege(:rol, :tabel, :recht)"
    alles = {"SELECT", "INSERT", "UPDATE", "DELETE"}
    rechten = {  # (rol, tabel) -> de rechten op de hele tabel
        ("planner_web", "vaste_activiteit"): alles,
        ("planner_web", "vaste_activiteit_datum"): alles,
        ("planner_web", "activiteit"): alles,
        ("planner_taken", "vaste_activiteit"): {"SELECT"},
        ("planner_taken", "vaste_activiteit_datum"): {"SELECT"},
        ("planner_taken", "activiteit"): {"SELECT", "INSERT"},
    }
    command.upgrade(alembic_config, "0009")
    engine = create_engine(url)
    with engine.connect() as c:
        for (rol, naam), toegestaan in rechten.items():
            for recht in sorted(alles):
                gevraagd = c.scalar(text(tabel), {"rol": rol, "tabel": naam, "recht": recht})
                assert gevraagd is (recht in toegestaan), (rol, naam, recht)
        # De worker leest de vakanties sinds 0008 en houdt dat recht na deze migratie.
        assert c.scalar(
            text(tabel), {"rol": "planner_taken", "tabel": "vakantie", "recht": "SELECT"}
        )

    command.downgrade(alembic_config, "0008")

    with engine.connect() as c:
        assert not {"vaste_activiteit", "vaste_activiteit_datum", "activiteit"} & set(
            inspect(c).get_table_names()
        )
        # Zonder tabel bestaat er geen recht meer: PostgreSQL meldt dat de relatie ontbreekt.
        for rol, naam in rechten:
            with pytest.raises(ProgrammingError, match=f'relation "{naam}" does not exist'):
                c.scalar(text(tabel), {"rol": rol, "tabel": naam, "recht": "SELECT"})
            c.rollback()
    with engine.connect() as c:  # de rechten van 0008 blijven
        for rol, naam, recht in (
            ("planner_taken", "vakantie", "SELECT"),
            ("planner_taken", "feestdag", "INSERT"),
            ("planner_web", "wekelijkse_tocht", "DELETE"),
        ):
            assert c.scalar(text(tabel), {"rol": rol, "tabel": naam, "recht": recht}), (rol, naam)
    engine.dispose()


def test_actor_rol_rechten_beperking_en_de_downgrade_naar_0009(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    kolom = "SELECT has_column_privilege(:rol, 'logregel', 'actor_rol', :recht)"
    tabel = "SELECT has_table_privilege(:rol, 'logregel', :recht)"
    command.upgrade(alembic_config, "0010")
    engine = create_engine(url)
    with engine.connect() as c:
        assert "actor_rol" in {k["name"] for k in inspect(c).get_columns("logregel")}
        # Web schrijft en leest het log en wijzigt het nooit; de taken ruimen het op (ADR-006).
        for rol, recht, verwacht in (
            ("planner_web", "INSERT", True),
            ("planner_web", "SELECT", True),
            ("planner_web", "UPDATE", False),
            ("planner_taken", "INSERT", True),
        ):
            assert c.scalar(text(kolom), {"rol": rol, "recht": recht}) is verwacht, (rol, recht)
        assert c.scalar(text(tabel), {"rol": "planner_taken", "recht": "DELETE"})
        # Alleen de drie rollen en een lege waarde: de beperking houdt de kolom schoon.
        with pytest.raises(IntegrityError, match="actor_rol"):
            c.execute(
                text(
                    "INSERT INTO logregel (actor_soort, actor_naam, actor_rol, actie) "
                    "VALUES ('account', 'Wies', 'admin', 'x')"
                )
            )
        c.rollback()
        c.execute(
            text(
                "INSERT INTO logregel (actor_soort, actor_naam, actor_rol, actie) "
                "VALUES ('account', 'Wies', 'bewerker', 'x'), ('cli', 'cli', NULL, 'x')"
            )
        )
        c.commit()

    command.downgrade(alembic_config, "0009")

    with engine.connect() as c:
        assert "actor_rol" not in {k["name"] for k in inspect(c).get_columns("logregel")}
        assert c.scalar(text("SELECT count(*) FROM logregel")) == 2  # de regels blijven
        for rol, recht in (("planner_web", "INSERT"), ("planner_web", "SELECT")):
            assert c.scalar(text(tabel), {"rol": rol, "recht": recht}), (rol, recht)
        assert not c.scalar(text(tabel), {"rol": "planner_web", "recht": "UPDATE"})
    engine.dispose()


def test_basis_wissel_rechten_beperking_en_de_downgrade_naar_0010(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    kolom = "SELECT has_column_privilege(:rol, 'vaste_activiteit', 'basis_wissel', :recht)"
    rij = (
        "INSERT INTO vaste_activiteit (naam, commissie, soort, vorm, verschil, basis_wissel, basis_id)"
        " VALUES ('Proefles vlakwater', 'Opleidingen', 'overig', 'relatief', -1, {wissel}, {basis})"
    )

    def draai():
        command.upgrade(alembic_config, "0011")
        with engine.connect() as c:
            assert "basis_wissel" in {k["name"] for k in inspect(c).get_columns("vaste_activiteit")}
            # De rechten van 0009 gelden voor de hele tabel: web schrijft, taken lezen.
            for rol, recht, verwacht in (
                ("planner_web", "SELECT", True),
                ("planner_web", "INSERT", True),
                ("planner_web", "UPDATE", True),
                ("planner_taken", "SELECT", True),
                ("planner_taken", "INSERT", False),
                ("planner_taken", "UPDATE", False),
            ):
                assert c.scalar(text(kolom), {"rol": rol, "recht": recht}) is verwacht, (rol, recht)
            # Een relatief heeft precies een basis: een tijdwissel, of een andere vaste activiteit.
            c.execute(text(rij.format(wissel="'zomertijd'", basis="NULL")))
            c.commit()
            for wissel, basis in (("NULL", "NULL"), ("'zomertijd'", "1"), ("'lente'", "NULL")):
                with pytest.raises(IntegrityError):
                    c.execute(text(rij.format(wissel=wissel, basis=basis)))
                c.rollback()

    engine = create_engine(url)
    draai()
    with engine.connect() as c:  # een keten vanaf de tijdwissel en een rij die er los van staat
        wissel = c.scalar(text("SELECT id FROM vaste_activiteit WHERE basis_wissel IS NOT NULL"))
        tussen = c.scalar(text(rij.format(wissel="NULL", basis=wissel) + " RETURNING id"))
        c.execute(text(rij.format(wissel="NULL", basis=tussen)))
        c.execute(
            text(
                "INSERT INTO vaste_activiteit (naam, commissie, soort, vorm, maand, weekdag, n) "
                "VALUES ('Testtocht', 'Toertochten', 'overig', 'maanddag', 3, 1, 1)"
            )
        )
        c.commit()
    command.downgrade(alembic_config, "0010")
    with engine.connect() as c:
        assert c.scalar(text("SELECT string_agg(naam, ',') FROM vaste_activiteit")) == "Testtocht"
        c.execute(text("DELETE FROM vaste_activiteit"))
        c.commit()
        assert "basis_wissel" not in {k["name"] for k in inspect(c).get_columns("vaste_activiteit")}
        assert (
            c.scalar(text("SELECT count(*) FROM vaste_activiteit")) == 0
        )  # rij met tijdwissel weg
        with pytest.raises(IntegrityError, match="parameters"):  # de oude check eist weer een basis
            c.execute(
                text(
                    "INSERT INTO vaste_activiteit (naam, commissie, soort, vorm, verschil) "
                    "VALUES ('x', 'y', 'overig', 'relatief', 1)"
                )
            )
        c.rollback()
        for rol, recht in (("planner_web", "INSERT"), ("planner_taken", "SELECT")):
            assert c.scalar(
                text("SELECT has_table_privilege(:rol, 'vaste_activiteit', :recht)"),
                {"rol": rol, "recht": recht},
            )
        with pytest.raises(ProgrammingError, match="basis_wissel"):  # kolomrecht is mee weg
            c.scalar(text(kolom), {"rol": "planner_web", "recht": "SELECT"})
        c.rollback()
    draai()  # en weer omhoog
    engine.dispose()


def test_niet_dit_jaar_kolommen_rechten_checks_en_de_downgrade_naar_0012(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    kolom = "SELECT has_column_privilege(:rol, 'activiteit', :kolom, :recht)"
    nieuw = ("niet_dit_jaar_op", "niet_dit_jaar_door", "niet_dit_jaar_reden")
    rij = (
        "INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum{k}) "
        "VALUES (2027, 'Proefles vlakwater', 'Opleidingen', 'overig', '2027-03-16', '2027-03-16'{w})"
    )
    engine = create_engine(url)

    command.upgrade(alembic_config, "0013")
    with engine.connect() as c:
        assert set(nieuw) <= {k["name"] for k in inspect(c).get_columns("activiteit")}
        # planner_web: de rechten van 0009 gelden voor de hele tabel; planner_taken schrijft alleen wie en reden.
        verwacht = {
            ("planner_web", n, r): True for n in nieuw for r in ("SELECT", "INSERT", "UPDATE")
        }
        verwacht |= {("planner_taken", n, "SELECT"): True for n in nieuw}
        verwacht |= {
            ("planner_taken", n, "INSERT"): True for n in nieuw
        }  # de taak `ideeen` vult ze niet
        verwacht |= {
            ("planner_taken", "niet_dit_jaar_op", "UPDATE"): False,
            ("planner_taken", "niet_dit_jaar_door", "UPDATE"): True,
            ("planner_taken", "niet_dit_jaar_reden", "UPDATE"): True,
            ("planner_taken", "naam", "UPDATE"): False,  # de rest van de tabel blijft dicht
            ("planner_taken", "datum", "UPDATE"): False,
        }
        for (rol, naam, recht), waar in verwacht.items():
            assert c.scalar(text(kolom), {"rol": rol, "kolom": naam, "recht": recht}) is waar, (
                rol,
                naam,
                recht,
            )
        # Wie en reden horen bij een tijdstip; het tijdstip mag alleen staan.
        c.execute(text(rij.format(k=", niet_dit_jaar_op", w=", now()")))
        c.commit()
        with pytest.raises(IntegrityError, match="niet_dit_jaar"):
            c.execute(text(rij.format(k=", niet_dit_jaar_reden", w=", 'Geen trainer'")))
        c.rollback()
        with pytest.raises(Exception, match="value too long"):
            c.execute(
                text(
                    rij.format(
                        k=", niet_dit_jaar_op, niet_dit_jaar_reden",
                        w=", now(), '" + "x" * 201 + "'",
                    )
                )
            )
        c.rollback()

    command.downgrade(alembic_config, "0012")
    with engine.connect() as c:
        assert not set(nieuw) & {k["name"] for k in inspect(c).get_columns("activiteit")}
        assert (
            c.scalar(text("SELECT count(*) FROM activiteit")) == 1
        )  # de rij blijft, zonder de keuze
        for naam in nieuw:
            with pytest.raises(ProgrammingError, match=naam):  # kolomrecht is mee weg
                c.scalar(text(kolom), {"rol": "planner_taken", "kolom": naam, "recht": "UPDATE"})
            c.rollback()
        # De rechten van 0009 op de tabel blijven.
        assert c.scalar(text("SELECT has_table_privilege('planner_web', 'activiteit', 'UPDATE')"))
        assert c.scalar(text("SELECT has_table_privilege('planner_taken', 'activiteit', 'INSERT')"))
        assert not c.scalar(
            text("SELECT has_table_privilege('planner_taken', 'activiteit', 'UPDATE')")
        )
    command.upgrade(alembic_config, "head")  # en weer omhoog
    with engine.connect() as c:
        assert c.scalar(
            text(kolom), {"rol": "planner_taken", "kolom": "niet_dit_jaar_reden", "recht": "UPDATE"}
        )
    engine.dispose()


def test_api_rol_rechten_en_de_downgrade_naar_de_vorige_revisie(alembic_config):
    """0014 geeft planner_api alleen wat M3-02 gebruikt; de downgrade neemt het allemaal terug."""
    vorige = ScriptDirectory.from_config(alembic_config).get_revision("0014").down_revision
    tabel = "SELECT has_table_privilege('planner_api', :tabel, :recht)"
    kolom = "SELECT has_column_privilege('planner_api', :tabel, :kolom, :recht)"
    toegestaan = [
        ("robottoken", "SELECT"),
        ("logregel", "INSERT"),
        ("alembic_version", "SELECT"),
    ]
    toegestane_kolommen = [
        ("robottoken", "laatst_gebruikt_op", "UPDATE"),
        ("logregel", "id", "SELECT"),
        ("logregel", "tijdstip", "SELECT"),
    ]
    geweigerd = [
        ("robottoken", "INSERT"), ("robottoken", "UPDATE"), ("robottoken", "DELETE"),
        ("logregel", "SELECT"), ("logregel", "UPDATE"), ("logregel", "DELETE"),
        ("gebruiker", "SELECT"), ("taakrun", "SELECT"), ("vakantie", "SELECT"),
        ("evenement", "SELECT"), ("activiteit", "SELECT"),
    ]  # fmt: skip
    geweigerde_kolommen = [
        ("robottoken", "tokenhash", "UPDATE"),
        ("robottoken", "ingetrokken_op", "UPDATE"),
        ("logregel", "gegevens", "SELECT"),
    ]

    def stand(c):
        return (
            [c.scalar(text(tabel), {"tabel": t, "recht": r}) for t, r in toegestaan + geweigerd],
            [
                c.scalar(text(kolom), {"tabel": t, "kolom": k, "recht": r})
                for t, k, r in toegestane_kolommen + geweigerde_kolommen
            ],
        )

    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    command.upgrade(alembic_config, "0014")
    with engine.connect() as c:
        tabellen, kolommen = stand(c)
        assert tabellen == [True] * len(toegestaan) + [False] * len(geweigerd)
        assert kolommen == [True] * 3 + [False] * 3
        assert c.scalar(text("SELECT has_schema_privilege('planner_api', 'public', 'USAGE')"))

    command.downgrade(alembic_config, vorige)
    with engine.connect() as c:
        tabellen, kolommen = stand(c)
        assert not any(tabellen) and not any(kolommen)
        assert not c.scalar(text("SELECT has_schema_privilege('planner_api', 'public', 'USAGE')"))

    command.upgrade(alembic_config, "0014")  # en weer terug
    with engine.connect() as c:
        assert stand(c)[0][0] is True
    engine.dispose()


def test_api_rol_stopt_met_een_duidelijke_melding_als_de_rol_ontbreekt(alembic_config, monkeypatch):
    # Een rol is clusterbreed; hij verwijderen zou tests van anderen breken. Daarom een andere naam.
    migratie = ScriptDirectory.from_config(alembic_config).get_revision("0014").module
    monkeypatch.setattr(migratie, "API", "planner_bestaat_niet")
    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    with (
        engine.begin() as c,
        Operations.context(MigrationContext.configure(c)),
        pytest.raises(RuntimeError, match="planner_bestaat_niet bestaat niet.*db-init.sh"),
    ):
        migratie.upgrade()
    engine.dispose()


def test_api_rol_rechten_voor_de_import_en_de_downgrade_naar_0014(alembic_config):
    """0015 geeft planner_api per kolom wat de import van vakanties gebruikt; de downgrade neemt het terug."""
    kolom = "SELECT has_column_privilege('planner_api', :tabel, :kolom, :recht)"
    tabel = "SELECT has_table_privilege('planner_api', :tabel, :recht)"
    toegestaan = [
        *[("vakantie", k, "SELECT") for k in ("naam", "van", "tot", "herkomst", "bron_sleutel")],
        *[("vakantie", k, "INSERT") for k in ("naam", "van", "tot", "herkomst", "bron_sleutel")],
        *[("vakantie", k, "UPDATE") for k in ("naam", "van", "tot")],
        *[
            ("taakrun", k, "INSERT")
            for k in ("taak", "status", "gestart_op", "beeindigd_op", "aantallen", "foutmelding")
        ],
        ("taakrun", "id", "SELECT"),
    ]
    geweigerd = [  # herkomst en bron_sleutel zet alleen de INSERT; verwijderen en lezen van de rest niet
        ("vakantie", "herkomst", "UPDATE"), ("vakantie", "bron_sleutel", "UPDATE"),
        ("vakantie", "id", "SELECT"), ("vakantie", "id", "INSERT"), ("vakantie", "id", "UPDATE"),
        ("taakrun", "taak", "SELECT"), ("taakrun", "aantallen", "SELECT"),
        ("taakrun", "status", "UPDATE"), ("taakrun", "bijgewerkt_op", "INSERT"),
        ("evenement", "naam", "SELECT"), ("evenement", "naam", "INSERT"),  # dat komt met 0016
    ]  # fmt: skip
    geen_tabelrecht = [
        ("vakantie", "SELECT"), ("vakantie", "INSERT"), ("vakantie", "UPDATE"),
        ("vakantie", "DELETE"), ("taakrun", "SELECT"), ("taakrun", "INSERT"),
        ("taakrun", "UPDATE"), ("taakrun", "DELETE"),
    ]  # fmt: skip

    def stand(c):
        return (
            [c.scalar(text(kolom), {"tabel": t, "kolom": k, "recht": r}) for t, k, r in toegestaan],
            [c.scalar(text(kolom), {"tabel": t, "kolom": k, "recht": r}) for t, k, r in geweigerd],
            [c.scalar(text(tabel), {"tabel": t, "recht": r}) for t, r in geen_tabelrecht],
        )

    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    command.upgrade(alembic_config, "0015")
    with engine.connect() as c:
        ja, nee, tabellen = stand(c)
        assert all(ja) and not any(nee) and not any(tabellen)

    command.downgrade(alembic_config, "0014")
    with engine.connect() as c:
        ja, nee, tabellen = stand(c)
        assert not any(ja) and not any(nee) and not any(tabellen)
        # De rechten van 0014 blijven.
        assert c.scalar(text("SELECT has_table_privilege('planner_api', 'robottoken', 'SELECT')"))
        assert c.scalar(text("SELECT has_table_privilege('planner_api', 'logregel', 'INSERT')"))

    command.upgrade(alembic_config, "head")  # en weer omhoog
    with engine.connect() as c:
        assert all(stand(c)[0])
    engine.dispose()


def test_de_migraties_hebben_een_head_en_de_keten_loopt_van_0015_tot_0021(alembic_config):
    script = ScriptDirectory.from_config(alembic_config)
    assert script.get_heads() == ["0021"]
    assert script.get_revision("0015").down_revision == "0014"
    assert script.get_revision("0016").down_revision == "0015"
    assert script.get_revision("0017").down_revision == "0016"
    assert script.get_revision("0018").down_revision == "0017"
    assert script.get_revision("0019").down_revision == "0018"
    assert script.get_revision("0020").down_revision == "0019"
    assert script.get_revision("0021").down_revision == "0020"


def test_api_rol_rechten_voor_de_evenementen_en_de_downgrade_naar_0015(alembic_config):
    """0016 geeft planner_api per kolom wat de import van evenementen gebruikt; de downgrade neemt het terug.

    Getoetst als de rol zelf (SET ROLE), niet alleen met has_column_privilege: een INSERT zonder `zeker` krijgt
    de standaardwaarde, en bijwerken van `zeker`, `herkomst` of `bron_sleutel` en verwijderen mag niet.
    """
    kolom = "SELECT has_column_privilege('planner_api', 'evenement', :kolom, :recht)"
    toegestaan = [
        *[(k, "SELECT") for k in ("naam", "van", "tot", "herkomst", "bron_sleutel")],
        *[(k, "INSERT") for k in ("naam", "van", "tot", "herkomst", "bron_sleutel")],
        *[(k, "UPDATE") for k in ("naam", "van", "tot")],
    ]
    geweigerd = [
        ("id", "SELECT"), ("zeker", "SELECT"), ("id", "INSERT"), ("zeker", "INSERT"),
        ("id", "UPDATE"), ("zeker", "UPDATE"), ("herkomst", "UPDATE"), ("bron_sleutel", "UPDATE"),
    ]  # fmt: skip

    def stand(c):
        return (
            [c.scalar(text(kolom), {"kolom": k, "recht": r}) for k, r in toegestaan],
            [c.scalar(text(kolom), {"kolom": k, "recht": r}) for k, r in geweigerd],
            c.scalar(text("SELECT has_table_privilege('planner_api', 'evenement', 'DELETE')")),
        )

    def als_api(c, sql):
        """Voert sql uit als planner_api; geeft True als het mocht."""
        c.execute(text("SAVEPOINT s"))
        c.execute(text("SET LOCAL ROLE planner_api"))
        try:
            c.execute(text(sql))
            return True
        except ProgrammingError:
            return False
        finally:
            c.execute(text("ROLLBACK TO SAVEPOINT s"))

    insert = (
        "INSERT INTO evenement (naam, van, tot, herkomst, bron_sleutel) "
        "VALUES ('Testfeest', '2027-06-05', '2027-06-05', 'import', 'uitdordrecht:1') "
        "RETURNING bron_sleutel"
    )
    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    command.upgrade(alembic_config, "0016")
    with engine.connect() as c:
        ja, nee, verwijderen = stand(c)
        assert all(ja) and not any(nee) and not verwijderen
        c.execute(
            text(insert.replace("RETURNING bron_sleutel", ""))
        )  # als eigenaar, voor de UPDATE's
        assert als_api(c, insert.replace("uitdordrecht:1", "uitdordrecht:2"))
        assert als_api(
            c,
            "UPDATE evenement SET naam = 'x', van = van, tot = tot WHERE bron_sleutel = 'uitdordrecht:1'",
        )
        for verboden in (
            "UPDATE evenement SET zeker = false",
            "UPDATE evenement SET herkomst = 'hand', bron_sleutel = NULL",
            "DELETE FROM evenement",
            "SELECT id FROM evenement",
            insert.replace("herkomst,", "zeker, herkomst,").replace("'import'", "false, 'import'"),
        ):
            assert not als_api(c, verboden), verboden
        assert c.scalar(text("SELECT zeker FROM evenement WHERE bron_sleutel = 'uitdordrecht:1'"))
        c.rollback()

    command.downgrade(alembic_config, "0015")
    with engine.connect() as c:
        ja, nee, verwijderen = stand(c)
        assert not any(ja) and not any(nee) and not verwijderen
        assert not als_api(c, insert)
        # De rechten van 0015 blijven.
        assert c.scalar(
            text("SELECT has_column_privilege('planner_api', 'vakantie', 'naam', 'INSERT')")
        )
        assert c.scalar(
            text("SELECT has_column_privilege('planner_api', 'taakrun', 'taak', 'INSERT')")
        )

    command.upgrade(alembic_config, "head")  # en weer omhoog
    with engine.connect() as c:
        assert all(stand(c)[0])
    engine.dispose()
