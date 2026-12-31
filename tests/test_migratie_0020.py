"""Migratie 0020 (M4-06, #164): de tabel `opdracht`, de rechten per rol en de downgrade naar 0019.

De rechten zijn getoetst met `has_column_privilege` op `head` (elke kolom van de tabel, zodat een latere kolom
opvalt) en als de rol zelf (SET ROLE). Namen zijn verzonnen.
"""

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

RECHTEN = ("SELECT", "INSERT", "UPDATE")
KOLOM = "SELECT has_column_privilege(:rol, :tabel, :kolom, :recht)"
KOLOMMEN = [
    "id", "activiteit_id", "les", "kenmerk", "datum", "einddatum", "begin", "eind",
    "uitkomst", "reden", "wp_id", "gepubliceerd", "aangemaakt_op", "geopend_op",
]  # fmt: skip
WEB_INSERT = {"activiteit_id", "les", "kenmerk", "datum", "einddatum", "begin", "eind"}
API_UPDATE = {"uitkomst", "reden", "wp_id", "gepubliceerd", "datum", "einddatum", "begin", "eind"}
ACTIVITEIT = (
    "INSERT INTO activiteit (id, jaar, naam, commissie, soort, datum, einddatum) "
    "VALUES (1, 2027, 'Proefles vlakwater', 'Testcommissie', 'overig', '2027-03-06', '2027-03-06')"
)
OPDRACHT = (
    "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum) "
    "VALUES (1, 0, '0123456789abcdef', '2027-03-06', '2027-03-06')"
)


@pytest.fixture
def engine(alembic_config):
    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    yield engine
    engine.dispose()


def heeft(c, rol, tabel, kolom, recht):
    return c.scalar(text(KOLOM), {"rol": rol, "tabel": tabel, "kolom": kolom, "recht": recht})


def als_rol(engine, rol, sql):
    """Voert SQL uit als `rol`, in een transactie die terugdraait."""
    with engine.connect() as c:
        c.execute(text(f"SET LOCAL ROLE {rol}"))
        try:
            return c.execute(text(sql)).rowcount
        finally:
            c.rollback()


def zet_klaar(engine):
    with engine.begin() as c:
        c.execute(text(ACTIVITEIT))
        c.execute(text(OPDRACHT))


def test_de_rechten_per_kolom_op_head(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    with engine.connect() as c:
        kolommen = [k["name"] for k in inspect(c).get_columns("opdracht")]
        assert kolommen == KOLOMMEN  # een latere kolom laat deze test falen tot iemand bewust kiest
        for kolom in kolommen:
            web = {r for r in RECHTEN if heeft(c, "planner_web", "opdracht", kolom, r)}
            api = {r for r in RECHTEN if heeft(c, "planner_api", "opdracht", kolom, r)}
            taken = {r for r in RECHTEN if heeft(c, "planner_taken", "opdracht", kolom, r)}
            # Web zet geen wp_id, uitkomst, reden of gepubliceerd bij het maken; de API maakt niets.
            verwacht_web = {"SELECT"}
            if kolom in WEB_INSERT:
                verwacht_web.add("INSERT")
            if kolom in {"uitkomst", "reden", "geopend_op"}:  # geopend_op sinds 0021
                verwacht_web.add("UPDATE")
            assert web == verwacht_web, kolom
            assert api == ({"SELECT", "UPDATE"} if kolom in API_UPDATE else {"SELECT"}), kolom
            assert taken == set(), kolom
        for rol in ("planner_web", "planner_api"):
            assert not c.scalar(
                text("SELECT has_table_privilege(:r, 'opdracht', 'DELETE')"), {"r": rol}
            )
        assert not any(
            c.scalar(text("SELECT has_table_privilege('planner_taken', 'opdracht', :r)"), {"r": r})
            for r in ("SELECT", "INSERT", "UPDATE", "DELETE")
        )
        # De keuzelijst: de API leest hem voor de concepten, web alleen lezen, taken niets.
        assert c.scalar(text("SELECT has_table_privilege('planner_api', 'keuze', 'SELECT')"))
        for recht in ("INSERT", "UPDATE", "DELETE"):
            assert not c.scalar(
                text("SELECT has_table_privilege('planner_web', 'keuze', :r)"), {"r": recht}
            )
        for recht in ("SELECT", "INSERT"):
            assert c.scalar(
                text("SELECT has_table_privilege('planner_web', 'leesverzoek', :r)"), {"r": recht}
            )
        for recht in ("UPDATE", "DELETE"):
            assert not c.scalar(
                text("SELECT has_table_privilege('planner_web', 'leesverzoek', :r)"), {"r": recht}
            )


def test_de_rollen_doen_wat_ze_mogen_en_niets_anders(alembic_config, engine):
    command.upgrade(alembic_config, "head")
    zet_klaar(engine)

    # Web maakt een opdracht met de kolommen die het mag zetten, en opent een gesloten opdracht.
    invoegen = (
        "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum, begin, eind) "
        "VALUES (1, 1, 'fedcba9876543210', '2027-03-06', '2027-03-06', '09:00', '12:00') RETURNING id"
    )
    assert als_rol(engine, "planner_web", invoegen) == 1
    assert als_rol(engine, "planner_web", "UPDATE opdracht SET uitkomst = NULL, reden = NULL") == 1
    for sql in (
        (
            "INSERT INTO opdracht (activiteit_id, kenmerk, datum, einddatum, wp_id) "
            "VALUES (1, 'aaaaaaaaaaaaaaaa', '2027-03-06', '2027-03-06', 5)"
        ),
        (
            "INSERT INTO opdracht (activiteit_id, kenmerk, datum, einddatum, uitkomst) "
            "VALUES (1, 'aaaaaaaaaaaaaaaa', '2027-03-06', '2027-03-06', 'gelukt')"
        ),
        "UPDATE opdracht SET wp_id = 5",
        "UPDATE opdracht SET gepubliceerd = true",
        "UPDATE opdracht SET datum = '2027-03-07'",
        "DELETE FROM opdracht",
    ):
        with pytest.raises(ProgrammingError, match="permission denied for table opdracht"):
            als_rol(engine, "planner_web", sql)

    # De API schrijft het resultaat en het lezen; ze maakt en verwijdert niets.
    assert als_rol(engine, "planner_api", "SELECT id FROM opdracht") == 1
    assert (
        als_rol(
            engine,
            "planner_api",
            "UPDATE opdracht SET uitkomst = 'gelukt', wp_id = 5, gepubliceerd = true, "
            "datum = '2027-03-07', einddatum = '2027-03-07'",
        )
        == 1
    )
    for sql in (
        OPDRACHT.replace("'0123456789abcdef'", "'bbbbbbbbbbbbbbbb'"),
        "DELETE FROM opdracht",
        "UPDATE opdracht SET kenmerk = 'cccccccccccccccc'",
        "UPDATE opdracht SET activiteit_id = 1",
    ):
        with pytest.raises(ProgrammingError, match="permission denied for table opdracht"):
            als_rol(engine, "planner_api", sql)

    with pytest.raises(ProgrammingError, match="permission denied for table opdracht"):
        als_rol(engine, "planner_taken", "SELECT id FROM opdracht")


def test_de_regels_van_de_tabel(alembic_config, engine):
    command.upgrade(alembic_config, "head")
    zet_klaar(engine)

    def probeer(sql):
        with engine.connect() as c, pytest.raises(IntegrityError) as fout:
            c.execute(text(sql))
        return str(fout.value.orig)

    basis = OPDRACHT.replace("'0123456789abcdef'", "'aaaaaaaaaaaaaaaa'")
    # Dezelfde activiteit en les nog eens: de unieke sleutel; hetzelfde kenmerk: uniek.
    assert "uq_opdracht_activiteit_les" in probeer(basis)
    assert "opdracht_kenmerk_key" in probeer(OPDRACHT.replace("(1, 0,", "(1, 1,"))
    # Een kenmerk van 15 tekens, met een hoofdletter of buiten 0-9a-f.
    for kenmerk in ("0123456789abcde", "0123456789ABCDEF", "0123456789abcdeg"):
        assert 'constraint "kenmerk"' in probeer(
            OPDRACHT.replace("(1, 0,", "(1, 2,").replace("0123456789abcdef", kenmerk)
        )
    assert 'constraint "les"' in probeer(basis.replace("(1, 0,", "(1, 5,"))
    # Uitkomst en reden horen bij elkaar; gelukt vraagt een wp_id; gepubliceerd ook.
    nieuw = "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum, {}) VALUES (1, 3, 'dddddddddddddddd', '2027-03-06', '2027-03-06', {})"
    assert 'constraint "uitkomst_reden"' in probeer(nieuw.format("uitkomst", "'mislukt'"))
    assert 'constraint "uitkomst_reden"' in probeer(
        nieuw.format("uitkomst, reden, wp_id", "'gelukt', 'site_geweigerd', 9")
    )
    assert 'constraint "uitkomst_reden"' in probeer(nieuw.format("reden", "'site_geweigerd'"))
    assert 'constraint "gelukt"' in probeer(nieuw.format("uitkomst", "'gelukt'"))
    assert 'constraint "gepubliceerd"' in probeer(nieuw.format("gepubliceerd", "true"))
    assert 'constraint "wp_id"' in probeer(nieuw.format("wp_id", "0"))
    # Een activiteit met een opdracht kan niet verdwijnen.
    with engine.connect() as c, pytest.raises(IntegrityError, match="opdracht_activiteit_id_fkey"):
        c.execute(text("DELETE FROM activiteit WHERE id = 1"))


def test_de_downgrade_haalt_tabel_en_rechten_weg_en_upgraden_kan_opnieuw(alembic_config, engine):
    command.upgrade(alembic_config, "head")
    zet_klaar(engine)

    command.downgrade(alembic_config, "0019")

    with engine.connect() as c:
        assert "opdracht" not in inspect(c).get_table_names()
        assert not c.scalar(text("SELECT has_table_privilege('planner_api', 'keuze', 'SELECT')"))
        for recht in ("SELECT", "INSERT"):
            assert not c.scalar(
                text("SELECT has_table_privilege('planner_web', 'leesverzoek', :r)"), {"r": recht}
            )
        # De rechten van 0018 en 0019 blijven.
        assert c.scalar(text("SELECT has_table_privilege('planner_api', 'leesverzoek', 'DELETE')"))
        assert c.scalar(text("SELECT has_table_privilege('planner_web', 'keuze', 'SELECT')"))
        assert c.scalar(text("SELECT count(*) FROM activiteit")) == 1  # de activiteit blijft

    command.upgrade(alembic_config, "head")
    with engine.connect() as c:
        assert c.scalar(text("SELECT has_table_privilege('planner_api', 'keuze', 'SELECT')"))
        assert heeft(c, "planner_web", "opdracht", "kenmerk", "INSERT")
