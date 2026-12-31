"""Migratie 0018 (M4-02, #160): het niveau als getal, de kolommen voor de site, de tabellen `keuze` en
`leesverzoek` en de rechten van `planner_api`, met de downgrade naar 0017.

De rechten zijn getoetst met `has_column_privilege` en als de rol zelf (SET ROLE), niet alleen als eigenaar.
"""

import logging

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

VASTE = (
    "INSERT INTO vaste_activiteit (naam, commissie, soort, vorm, maand, weekdag, n, niveau, beschrijving) "
    "VALUES (:naam, 'Testcommissie', 'overig', 'maanddag', 3, 5, 1, :niveau, :beschrijving)"
)
ACTIVITEIT = (
    "INSERT INTO activiteit (naam, commissie, soort, datum, einddatum, jaar, niveau, beschrijving) "
    "VALUES (:naam, 'Testcommissie', 'overig', '2027-03-06', '2027-03-06', 2027, :niveau, :beschrijving)"
)
LEZEN = [
    "id",
    "wp_id",
    "status",
    "naam",
    "datum",
    "einddatum",
    "begin",
    "eind",
    "beschrijving",
    "niveau",
    "wekelijks",
    "van_site_weg_op",
]
TOEVOEGEN = [
    "naam",
    "commissie",
    "soort",
    "datum",
    "einddatum",
    "begin",
    "eind",
    "beschrijving",
    "niveau",
    "status",
    "jaar",
    "wp_id",
    "wekelijks",
]
BIJWERKEN = [
    "naam",
    "datum",
    "einddatum",
    "begin",
    "eind",
    "beschrijving",
    "niveau",
    "status",
    "wekelijks",
    "van_site_weg_op",
]
NIEUW = ("wp_id", "van_site_weg_op", "wekelijks")


@pytest.fixture
def engine(alembic_config):
    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    yield engine
    engine.dispose()


def zet_niveaus(engine, rijen):
    """Zet op 0017 per tabel rijen `(naam, niveau, beschrijving)` klaar, als eigenaar."""
    with engine.begin() as c:
        for tabel, sql in (("vaste_activiteit", VASTE), ("activiteit", ACTIVITEIT)):
            for naam, niveau, beschrijving in rijen:
                c.execute(text(sql), {"naam": naam, "niveau": niveau, "beschrijving": beschrijving})


def lees(engine, tabel):
    with engine.connect() as c:
        rijen = c.execute(text(f"SELECT naam, niveau, beschrijving FROM {tabel} ORDER BY id"))
        return [tuple(r) for r in rijen]


# Het niveau


def test_het_niveau_wordt_een_getal_en_andere_tekst_wordt_een_regel_in_de_beschrijving(
    alembic_config, engine, caplog
):
    command.upgrade(alembic_config, "0017")
    zet_niveaus(
        engine,
        [
            ("leeg", "", "Tekst"),
            ("twee", "2", ""),
            ("drie met spaties", " 3 ", "Tekst"),
            ("nul", "0", ""),
            ("woord", "beginners", "Tekst"),
            ("woord zonder beschrijving", "gevorderden", ""),
            ("vier", "4", ""),
            ("met nul ervoor", "03", ""),
        ],
    )
    verwacht = [
        ("leeg", 0, "Tekst"),
        ("twee", 2, ""),
        ("drie met spaties", 3, "Tekst"),
        ("nul", 0, ""),
        ("woord", 0, "Tekst\nNiveau: beginners"),
        ("woord zonder beschrijving", 0, "Niveau: gevorderden"),
        ("vier", 0, "Niveau: 4"),
        ("met nul ervoor", 0, "Niveau: 03"),
    ]

    with caplog.at_level(logging.INFO, logger="alembic.runtime.migration"):
        command.upgrade(alembic_config, "0018")

    assert lees(engine, "vaste_activiteit") == verwacht
    assert lees(engine, "activiteit") == verwacht
    assert (
        "{'activiteit': 4, 'vaste_activiteit': 4}" in caplog.text
    )  # de melding noemt de aantallen
    with engine.connect() as c:
        soort = "SELECT data_type, column_default, is_nullable FROM information_schema.columns "
        for tabel in ("activiteit", "vaste_activiteit"):
            assert c.execute(
                text(soort + "WHERE table_name = :t AND column_name = 'niveau'"), {"t": tabel}
            ).one() == ("smallint", "0", "NO")


def test_een_niveautekst_die_niet_in_de_beschrijving_past_stopt_de_migratie_zonder_wijziging(
    alembic_config, engine
):
    command.upgrade(alembic_config, "0017")
    # De regel `Niveau: beginners` is 17 tekens, plus een regeleinde: 1982 tekens past precies, 1983 niet.
    zet_niveaus(
        engine, [("net te lang", "beginners", "x" * 1983), ("past", "gevorderden", "x" * 10)]
    )

    with pytest.raises(RuntimeError, match=r"1 rij\(en\) in activiteit"):
        command.upgrade(alembic_config, "0018")

    with engine.connect() as c:
        assert c.scalar(text("SELECT version_num FROM alembic_version")) == "0017"
        assert [r[1] for r in lees(engine, "activiteit")] == ["beginners", "gevorderden"]
        assert [r[1] for r in lees(engine, "vaste_activiteit")] == ["beginners", "gevorderden"]
        assert c.scalar(text("SELECT max(char_length(beschrijving)) FROM activiteit")) == 1983


def test_een_beschrijving_waar_de_regel_precies_in_past_blijft_binnen_2000_tekens(
    alembic_config, engine
):
    command.upgrade(alembic_config, "0017")
    zet_niveaus(engine, [("precies", "beginners", "x" * 1982)])

    command.upgrade(alembic_config, "0018")

    assert len(lees(engine, "activiteit")[0][2]) == 2000
    assert len(lees(engine, "vaste_activiteit")[0][2]) == 2000


def test_de_downgrade_zet_het_niveau_terug_als_tekst_en_laat_de_regel_in_de_beschrijving(
    alembic_config, engine
):
    command.upgrade(alembic_config, "0017")
    zet_niveaus(engine, [("woord", "beginners", "Tekst"), ("twee", "2", "")])
    command.upgrade(alembic_config, "0018")

    command.downgrade(alembic_config, "0017")

    for tabel in ("activiteit", "vaste_activiteit"):
        assert lees(engine, tabel) == [
            ("woord", "0", "Tekst\nNiveau: beginners"),
            ("twee", "2", ""),
        ]
    with engine.connect() as c:
        for tabel in ("activiteit", "vaste_activiteit"):
            assert c.execute(
                text(
                    "SELECT data_type, character_maximum_length, column_default, is_nullable "
                    "FROM information_schema.columns WHERE table_name = :t AND column_name = 'niveau'"
                ),
                {"t": tabel},
            ).one() == ("character varying", 100, "''::character varying", "NO")


def test_de_database_weigert_een_niveau_buiten_0_tot_3_en_een_dubbele_wp_id(gemigreerde_db):
    engine = create_engine(gemigreerde_db)
    with engine.connect() as c:
        for sql in (ACTIVITEIT, VASTE):
            with pytest.raises(IntegrityError):
                c.execute(text(sql), {"naam": "x", "niveau": 4, "beschrijving": ""})
            c.rollback()
        eerste = (
            "INSERT INTO activiteit (naam, commissie, soort, datum, einddatum, jaar, wp_id) "
            "VALUES (:naam, '', 'overig', '2027-03-06', '2027-03-06', 2027, 7)"
        )
        c.execute(text(eerste), {"naam": "x"})
        with pytest.raises(IntegrityError):
            c.execute(text(eerste), {"naam": "y"})
        c.rollback()
        with pytest.raises(IntegrityError):
            c.execute(text("INSERT INTO keuze (soort, wp_id, naam) VALUES ('onbekend', 1, 'x')"))
    engine.dispose()


# De rechten van planner_api


def als_api(c, sql, **p):
    """Voert sql uit als planner_api; geeft True als het mocht."""
    c.execute(text("SAVEPOINT s"))
    c.execute(text("SET LOCAL ROLE planner_api"))
    try:
        c.execute(text(sql), p)
        return True
    except ProgrammingError:
        return False
    finally:
        c.execute(text("ROLLBACK TO SAVEPOINT s"))


def kolomrechten(c, recht, kolommen):
    return {
        k: c.scalar(
            text("SELECT has_column_privilege('planner_api', 'activiteit', :k, :r)"),
            {"k": k, "r": recht},
        )
        for k in kolommen
    }


def tabelrecht(c, tabel, recht):
    return c.scalar(
        text("SELECT has_table_privilege('planner_api', :t, :r)"), {"t": tabel, "r": recht}
    )


def test_planner_api_krijgt_per_kolom_wat_de_lezing_gebruikt_en_niets_meer(gemigreerde_db):
    engine = create_engine(gemigreerde_db)
    alle = [
        "id",
        "naam",
        "commissie",
        "soort",
        "datum",
        "einddatum",
        "begin",
        "eind",
        "variant",
        "beschrijving",
        "niveau",
        "status",
        "jaar",
        "volgnummer",
        "vaste_activiteit_id",
        "eigen_datum",
        "niet_dit_jaar_op",
        "niet_dit_jaar_door",
        "niet_dit_jaar_reden",
        "wp_id",
        "van_site_weg_op",
        "wekelijks",
    ]
    with engine.connect() as c:
        for recht, kolommen in (("SELECT", LEZEN), ("INSERT", TOEVOEGEN), ("UPDATE", BIJWERKEN)):
            assert kolomrechten(c, recht, alle) == {k: k in kolommen for k in alle}, recht
        assert not tabelrecht(c, "activiteit", "DELETE")
        assert (tabelrecht(c, "keuze", "INSERT"), tabelrecht(c, "keuze", "DELETE")) == (True, True)
        # SELECT op `keuze` komt sinds 0020 (M4-06): `GET /site/concepten` laat een keuze weg die niet meer bestaat.
        assert (tabelrecht(c, "keuze", "SELECT"), tabelrecht(c, "keuze", "UPDATE")) == (
            True,
            False,
        )
        assert (tabelrecht(c, "leesverzoek", "SELECT"), tabelrecht(c, "leesverzoek", "DELETE")) == (
            True,
            True,
        )
        assert (tabelrecht(c, "leesverzoek", "INSERT"), tabelrecht(c, "leesverzoek", "UPDATE")) == (
            False,
            False,
        )
    engine.dispose()


def test_planner_api_doet_als_rol_wat_de_lezing_doet_en_niets_anders(gemigreerde_db):
    engine = create_engine(gemigreerde_db)
    nieuw = (
        "INSERT INTO activiteit (naam, commissie, soort, datum, einddatum, beschrijving, niveau, status, "
        "jaar, wp_id, wekelijks) VALUES ('Proef', '', 'overig', '2027-03-06', '2027-03-06', '', 1, "
        "'op_de_site', 2027, :w, false) ON CONFLICT (wp_id) DO NOTHING RETURNING wp_id"
    )
    with engine.connect() as c:
        c.execute(text(nieuw), {"w": 1})  # als eigenaar, voor de UPDATE's
        assert als_api(c, nieuw, w=2)
        assert als_api(
            c,
            "UPDATE activiteit SET naam = 'x', status = 'op_de_site', van_site_weg_op = NULL, wekelijks = true "
            "WHERE id = 1 RETURNING wp_id",
        )
        assert als_api(c, "SELECT id, wp_id, status FROM activiteit WHERE wp_id IN (1, 2)")
        assert als_api(c, "INSERT INTO keuze (soort, wp_id, naam) VALUES ('tag', 1, 'x')")
        assert als_api(c, "DELETE FROM keuze")
        assert als_api(c, "DELETE FROM leesverzoek RETURNING id")
        for verboden in (
            "DELETE FROM activiteit",
            "UPDATE activiteit SET wp_id = 9",
            "UPDATE activiteit SET commissie = 'x'",
            "UPDATE activiteit SET soort = 'x'",
            "UPDATE activiteit SET jaar = 1",
            "UPDATE activiteit SET volgnummer = 2",
            "UPDATE activiteit SET vaste_activiteit_id = NULL",
            "SELECT commissie FROM activiteit",
            "SELECT * FROM activiteit",
            "SELECT jaar FROM activiteit",
            "UPDATE keuze SET naam = 'x'",
            "INSERT INTO leesverzoek DEFAULT VALUES",
            "UPDATE leesverzoek SET aangevraagd_op = now()",
            "SELECT id FROM vaste_activiteit",
            "SELECT id FROM gebruiker",
        ):
            assert not als_api(c, verboden), verboden
    engine.dispose()


def test_de_downgrade_neemt_de_rechten_en_de_nieuwe_onderdelen_terug_en_de_oudere_blijven(
    alembic_config, engine
):
    command.upgrade(alembic_config, "0018")

    command.downgrade(alembic_config, "0017")

    with engine.connect() as c:
        for kolom in NIEUW:  # de kolommen zijn weg
            assert not c.scalar(
                text(
                    "SELECT count(*) FROM information_schema.columns "
                    "WHERE table_name = 'activiteit' AND column_name = :k"
                ),
                {"k": kolom},
            )
        for tabel in ("keuze", "leesverzoek"):
            assert c.scalar(text("SELECT to_regclass(:t)"), {"t": tabel}) is None
        # De kolommen die er nog zijn, zijn voor planner_api weer dicht.
        for recht, kolommen in (("SELECT", LEZEN), ("INSERT", TOEVOEGEN), ("UPDATE", BIJWERKEN)):
            gebleven = [k for k in kolommen if k not in NIEUW]
            assert not any(kolomrechten(c, recht, gebleven).values()), recht
        # De rechten van een eerdere migratie blijven: 0014 (robottoken, logregel) en 0017 (taken).
        assert c.scalar(text("SELECT has_table_privilege('planner_api', 'robottoken', 'SELECT')"))
        assert c.scalar(
            text("SELECT has_column_privilege('planner_taken', 'activiteit', 'datum', 'UPDATE')")
        )

    command.upgrade(alembic_config, "head")  # en weer omhoog
    with engine.connect() as c:
        assert all(kolomrechten(c, "SELECT", LEZEN).values())
        assert tabelrecht(c, "leesverzoek", "DELETE")


def test_planner_web_en_planner_taken_dekken_de_nieuwe_kolommen_met_hun_rechten_van_de_hele_tabel(
    gemigreerde_db,
):
    engine = create_engine(gemigreerde_db)
    vraag = "SELECT has_column_privilege(:rol, 'activiteit', :k, :r)"
    with engine.connect() as c:
        for kolom in NIEUW + ("niveau",):
            assert c.scalar(text(vraag), {"rol": "planner_web", "k": kolom, "r": "UPDATE"}), kolom
            assert c.scalar(text(vraag), {"rol": "planner_taken", "k": kolom, "r": "INSERT"}), kolom
            assert not c.scalar(text(vraag), {"rol": "planner_taken", "k": kolom, "r": "UPDATE"}), (
                kolom
            )
        # De webrol leest en voegt `leesverzoek` toe sinds 0020 (M4-06); op `keuze` leest ze sinds 0019 (M4-04).
        assert c.scalar(text("SELECT has_table_privilege('planner_web', 'leesverzoek', 'SELECT')"))
        assert not c.scalar(
            text("SELECT has_table_privilege('planner_taken', 'leesverzoek', 'SELECT')")
        )
        assert not c.scalar(text("SELECT has_table_privilege('planner_taken', 'keuze', 'SELECT')"))
    engine.dispose()
