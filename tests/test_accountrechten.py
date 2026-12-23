"""De tabellen gebruiker en uitnodigen: de rol-check en de rechten per databaserol (ADR-007, ADR-015)."""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

NIEUW = "INSERT INTO gebruiker (naam, rol) VALUES ('Bram', 'beheerder')"


@pytest.fixture
def als_eigenaar(gemigreerde_db):
    """Voert SQL uit als de verbindingsgebruiker, zonder terugdraaien: meerdere opdrachten per test."""
    engine = create_engine(gemigreerde_db)

    def voer_uit(*opdrachten):
        with engine.begin() as c:
            for sql in opdrachten:
                c.execute(text(sql))

    yield voer_uit
    engine.dispose()


@pytest.mark.parametrize("rol", ["beheerder", "bewerker", "kijker"])
def test_de_drie_rollen_zijn_toegestaan(als_eigenaar, rol):
    als_eigenaar(f"INSERT INTO gebruiker (naam, rol) VALUES ('Wies', '{rol}')")


@pytest.mark.parametrize("rol", ["'admin'", "'Beheerder'", "''"])
def test_een_andere_rol_wordt_door_de_database_geweigerd(als_eigenaar, rol):
    with pytest.raises(IntegrityError, match='check constraint "rol"'):
        als_eigenaar(f"INSERT INTO gebruiker (naam, rol) VALUES ('Wies', {rol})")


def test_rol_heeft_geen_standaardwaarde(als_eigenaar):
    with pytest.raises(IntegrityError, match='null value in column "rol"'):
        als_eigenaar("INSERT INTO gebruiker (naam) VALUES ('Wies')")


def test_naam_is_uniek_ongeacht_hoofdletters(als_eigenaar):
    with pytest.raises(IntegrityError, match="ux_gebruiker_naam"):
        als_eigenaar(NIEUW, "INSERT INTO gebruiker (naam, rol) VALUES ('BRAM', 'kijker')")


def test_web_mag_accounts_lezen_toevoegen_en_wijzigen(als_rol):
    assert als_rol("planner_web", NIEUW) == 1
    assert als_rol("planner_web", "UPDATE gebruiker SET sessieversie = 1") == 0
    assert als_rol("planner_web", "SELECT * FROM gebruiker") == 0


def test_web_mag_geen_account_verwijderen_voor_m1_05(als_rol):
    with pytest.raises(ProgrammingError, match="permission denied for table gebruiker"):
        als_rol("planner_web", "DELETE FROM gebruiker")


def test_web_beheert_uitnodigingen(als_rol):
    for sql in (
        "SELECT * FROM uitnodiging",
        "UPDATE uitnodiging SET verloopt_op = now()",
        "DELETE FROM uitnodiging",
    ):
        assert als_rol("planner_web", sql) == 0


@pytest.mark.parametrize("tabel", ["gebruiker", "uitnodiging"])
@pytest.mark.parametrize("opdracht", ["SELECT * FROM", "DELETE FROM"])
def test_taken_heeft_geen_toegang_tot_accounts(als_rol, tabel, opdracht):
    with pytest.raises(ProgrammingError, match=f"permission denied for table {tabel}"):
        als_rol("planner_taken", f"{opdracht} {tabel}")
