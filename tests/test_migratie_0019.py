"""Migratie 0019 (M4-04, #162 en #48): de kolommen voor de keuzes en de rechten per rol, met de downgrade naar 0018.

De rechten zijn getoetst met `has_column_privilege` en als de rol zelf (SET ROLE), niet alleen als eigenaar.
`test_de_rechten_op_de_keuzekolommen_per_rol` legt de grens vast: wie de nieuwe kolommen mag lezen en schrijven.
"""

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import ProgrammingError

KOLOMMEN = ("categorieen", "tags", "locatie", "organisator")
RECHTEN = ("SELECT", "INSERT", "UPDATE")
KOLOM = "SELECT has_column_privilege(:rol, :tabel, :kolom, :recht)"
# De rechten die elke rol op elke keuzekolom heeft: (rol, tabel, kolom) -> rechten.
VERWACHT = {
    **{("planner_web", t, k): {"SELECT", "INSERT", "UPDATE"} for t in ("activiteit", "vaste_activiteit") for k in KOLOMMEN},
    **{("planner_taken", "activiteit", k): {"SELECT", "INSERT"} for k in KOLOMMEN[:3]},
    ("planner_taken", "activiteit", "organisator"): {"INSERT", "UPDATE"},  # schrijven mag, lezen niet (#48)
    **{("planner_taken", "vaste_activiteit", k): {"SELECT"} for k in KOLOMMEN},
    **{("planner_api", "activiteit", k): {"SELECT", "INSERT", "UPDATE"} for k in KOLOMMEN},
    **{("planner_api", "vaste_activiteit", k): set() for k in KOLOMMEN},
}  # fmt: skip
ACTIVITEIT = (
    "INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum, organisator) "
    "VALUES (2027, 'Proefles', 'Testcommissie', 'overig', '2027-03-06', '2027-03-06', 21)"
)


@pytest.fixture
def engine(alembic_config):
    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    yield engine
    engine.dispose()


def heeft(c, rol, tabel, kolom, recht):
    return c.scalar(text(KOLOM), {"rol": rol, "tabel": tabel, "kolom": kolom, "recht": recht})


def als_rol(engine, rol, sql):
    """Voert SQL uit als `rol`, in een transactie die terugdraait; geeft de rijen."""
    with engine.connect() as c:
        c.execute(text(f"SET LOCAL ROLE {rol}"))
        try:
            r = c.execute(text(sql))
            return r.all() if r.returns_rows else r.rowcount
        finally:
            c.rollback()


def test_de_rechten_op_de_keuzekolommen_per_rol(alembic_config, engine):
    command.upgrade(alembic_config, "0019")

    with engine.connect() as c:
        for (rol, tabel, kolom), recht in VERWACHT.items():
            gekregen = {r for r in RECHTEN if heeft(c, rol, tabel, kolom, r)}
            assert gekregen == recht, (rol, tabel, kolom)
        assert c.scalar(text("SELECT has_table_privilege('planner_web', 'keuze', 'SELECT')"))
        for recht in (
            "INSERT",
            "UPDATE",
            "DELETE",
        ):  # alleen de lezing (planner_api) vervangt de lijsten
            assert not c.scalar(
                text("SELECT has_table_privilege('planner_web', 'keuze', :r)"), {"r": recht}
            )
        assert not c.scalar(text("SELECT has_table_privilege('planner_taken', 'keuze', 'SELECT')"))


# #48: planner_taken leest de organisator van een activiteit niet


def test_planner_taken_leest_de_organisator_niet_en_elke_andere_kolom_wel(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    with engine.connect() as c:
        kolommen = [k["name"] for k in inspect(c).get_columns("activiteit")]
        assert "organisator" in kolommen
        assert not heeft(c, "planner_taken", "activiteit", "organisator", "SELECT")
        # Op `head`: een kolom die later bijkomt en het leesrecht mist, laat deze test falen tot iemand bewust kiest.
        assert [
            k for k in kolommen if not heeft(c, "planner_taken", "activiteit", k, "SELECT")
        ] == ["organisator", "concept_sinds"]  # concept_sinds (0021) is uitgesteld in het model
        assert not c.scalar(
            text("SELECT has_table_privilege('planner_taken', 'activiteit', 'SELECT')")
        )
    for sql in ("SELECT organisator FROM activiteit", "SELECT * FROM activiteit",
                "SELECT id FROM activiteit WHERE organisator IS NOT NULL"):  # fmt: skip
        with pytest.raises(ProgrammingError, match="permission denied for table activiteit"):
            als_rol(engine, "planner_taken", sql)
    assert (
        als_rol(
            engine,
            "planner_taken",
            f"SELECT {', '.join(k for k in kolommen if k not in ('organisator', 'concept_sinds'))} FROM activiteit",
        )
        == []
    )


def test_de_taak_kan_een_idee_toevoegen_met_een_organisator_en_hem_leegmaken_zonder_hem_te_lezen(
    alembic_config, engine
):
    command.upgrade(alembic_config, "0019")
    with engine.begin() as c:
        c.execute(text(ACTIVITEIT))

    # Wat de taak `ideeen` doet: toevoegen met ON CONFLICT en RETURNING, en de opschoning: leegmaken.
    toevoegen = (
        "INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum, vaste_activiteit_id, volgnummer, organisator) "
        "VALUES (2027, 'Idee', 'Testcommissie', 'overig', '2027-04-06', '2027-04-06', NULL, 1, 22) "
        "ON CONFLICT (vaste_activiteit_id, jaar, volgnummer) DO NOTHING RETURNING id"
    )
    assert len(als_rol(engine, "planner_taken", toevoegen)) == 1
    assert (
        als_rol(
            engine,
            "planner_taken",
            "UPDATE activiteit SET organisator = NULL WHERE einddatum < '2030-01-01'",
        )
        == 1
    )
    with pytest.raises(ProgrammingError, match="permission denied for table activiteit"):
        als_rol(
            engine,
            "planner_taken",
            "UPDATE activiteit SET organisator = NULL WHERE organisator IS NOT NULL",
        )
    with pytest.raises(ProgrammingError, match="permission denied for table activiteit"):
        als_rol(
            engine, "planner_taken", "UPDATE activiteit SET categorieen = '{1}'"
        )  # alleen de organisator


def test_na_een_downgrade_en_opnieuw_upgraden_leest_planner_taken_de_organisator_nog_niet(
    alembic_config, engine
):
    command.upgrade(alembic_config, "0019")
    command.downgrade(alembic_config, "0018")

    with engine.connect() as c:
        kolommen = {k["name"] for k in inspect(c).get_columns("activiteit")}
        assert not kolommen & set(KOLOMMEN)
        assert not {k["name"] for k in inspect(c).get_columns("vaste_activiteit")} & set(KOLOMMEN)
        # Zoals na 0018: het tabelrecht SELECT, en geen overgebleven kolomrecht.
        assert c.scalar(text("SELECT has_table_privilege('planner_taken', 'activiteit', 'SELECT')"))
        assert not c.scalar(text("SELECT has_table_privilege('planner_web', 'keuze', 'SELECT')"))
        assert not c.scalar(
            text("SELECT has_table_privilege('planner_taken', 'activiteit', 'UPDATE')")
        )
        assert heeft(
            c, "planner_api", "activiteit", "naam", "INSERT"
        )  # de rechten van 0018 blijven
        assert heeft(c, "planner_taken", "activiteit", "datum", "UPDATE")  # en die van 0013 en 0017
        assert not heeft(c, "planner_taken", "activiteit", "naam", "UPDATE")

    command.upgrade(alembic_config, "head")

    with engine.connect() as c:
        assert not heeft(c, "planner_taken", "activiteit", "organisator", "SELECT")
        assert not c.scalar(
            text("SELECT has_table_privilege('planner_taken', 'activiteit', 'SELECT')")
        )
        assert heeft(c, "planner_taken", "activiteit", "naam", "SELECT")
        for (rol, tabel, kolom), recht in VERWACHT.items():
            assert {r for r in RECHTEN if heeft(c, rol, tabel, kolom, r)} == recht, (
                rol,
                tabel,
                kolom,
            )


def test_de_migratie_geeft_bestaande_rijen_lege_keuzes_en_de_downgrade_laat_ze_staan(
    alembic_config, engine
):
    command.upgrade(alembic_config, "0018")
    with engine.begin() as c:
        c.execute(text(ACTIVITEIT.replace(", organisator)", ")").replace(", 21)", ")")))
        c.execute(text("INSERT INTO vaste_activiteit (naam, commissie, soort, vorm, maand, weekdag, n) "
                       "VALUES ('Proefles', 'Testcommissie', 'overig', 'maanddag', 3, 1, 3)"))  # fmt: skip

    command.upgrade(alembic_config, "0019")
    with engine.connect() as c:
        for tabel in ("activiteit", "vaste_activiteit"):
            assert tuple(
                c.execute(
                    text(f"SELECT categorieen, tags, locatie, organisator FROM {tabel}")
                ).one()
            ) == ([], [], None, None)

    command.downgrade(alembic_config, "0018")
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM activiteit")) == 1
        assert c.scalar(text("SELECT count(*) FROM vaste_activiteit")) == 1
