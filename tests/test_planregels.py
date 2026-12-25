"""Unittests op de planregels (ADR-016): geen database, geen app. Namen en gegevens zijn verzonnen."""

import ast
import calendar
import itertools
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from app import planregels
from app.planregels import (
    DI,
    DO,
    MA,
    VR,
    WO,
    ZA,
    ZO,
    Periode,
    eerste_vrije_dag,
    eigen_datum,
    feestdagen,
    is_zomertijd,
    koningsdag,
    lange_weekenden,
    lessen,
    maanddag,
    pasen,
    reeks,
    relatief,
    tijdwissel,
    tocht_datums,
)

JAREN = range(2025, 2036)
d = date.fromisoformat

# Tweede bron voor Pasen: de officiële data uit gedrukte kalenders (Gregoriaans).
PASEN = {
    2025: "2025-04-20", 2026: "2026-04-05", 2027: "2027-03-28", 2028: "2028-04-16",
    2029: "2029-04-01", 2030: "2030-04-21", 2031: "2031-04-13", 2032: "2032-03-28",
    2033: "2033-04-17", 2034: "2034-04-09", 2035: "2035-03-25",
}  # fmt: skip


def pasen_gauss(jaar):
    """Tweede, onafhankelijke formule (Gauss, geldig 1900 tot 2099) als controle op `pasen`."""
    a, b, c = jaar % 19, jaar % 4, jaar % 7
    k = (19 * a + 24) % 30
    dagen = (2 * b + 4 * c + 6 * k + 5) % 7 + k  # dagen na 22 maart
    uit = date(jaar, 3, 22) + timedelta(dagen)
    if uit == date(jaar, 4, 26) or (uit == date(jaar, 4, 25) and k == 28 and a > 10):
        uit -= timedelta(7)  # de twee uitzonderingen van Gauss
    return uit


# --- Feestdagen en lange weekenden -------------------------------------------------------------


@pytest.mark.parametrize("jaar", JAREN)
def test_pasen_klopt_met_lijst_en_tweede_formule(jaar):
    assert pasen(jaar) == d(PASEN[jaar]) == pasen_gauss(jaar)
    assert pasen(jaar).weekday() == ZO


@pytest.mark.parametrize("jaar", JAREN)
def test_feestdagen_van_het_jaar(jaar):
    p = pasen(jaar)
    dagen = {f.naam: f.datum for f in feestdagen(jaar)}
    assert dagen["Goede Vrijdag"] == p - timedelta(2) and dagen["Goede Vrijdag"].weekday() == VR
    assert dagen["Tweede paasdag"].weekday() == MA
    assert dagen["Hemelvaartsdag"].weekday() == DO and dagen["Hemelvaartsdag"] - p == timedelta(39)
    assert dagen["Eerste pinksterdag"].weekday() == ZO and dagen[
        "Eerste pinksterdag"
    ] - p == timedelta(49)
    assert dagen["Tweede pinksterdag"].weekday() == MA
    assert dagen["Bevrijdingsdag"] == date(jaar, 5, 5)
    assert dagen["Eerste kerstdag"] == date(jaar, 12, 25) and dagen["Tweede kerstdag"] == date(
        jaar, 12, 26
    )
    assert dagen["Nieuwjaarsdag"] == date(jaar, 1, 1)
    assert len(dagen) == 11
    datums = [f.datum for f in feestdagen(jaar)]
    assert datums == sorted(datums)


def test_hemelvaart_en_pinksteren_in_bekende_jaren():
    # Uit gedrukte kalenders, onafhankelijk van de rekenregel.
    hemelvaart = {2025: "2025-05-29", 2026: "2026-05-14", 2027: "2027-05-06", 2028: "2028-05-25"}
    pinksteren = {2025: "2025-06-08", 2026: "2026-05-24", 2027: "2027-05-16", 2028: "2028-06-04"}
    for jaar, verwacht in hemelvaart.items():
        dagen = {f.naam: f.datum for f in feestdagen(jaar)}
        assert dagen["Hemelvaartsdag"] == d(verwacht)
        assert dagen["Eerste pinksterdag"] == d(pinksteren[jaar])


@pytest.mark.parametrize(
    ("jaar", "verwacht"),
    [(2025, "2025-04-26"), (2026, "2026-04-27"), (2027, "2027-04-27"), (2028, "2028-04-27"),
     (2029, "2029-04-27"), (2030, "2030-04-27"), (2031, "2031-04-26"), (2032, "2032-04-27"),
     (2033, "2033-04-27"), (2034, "2034-04-27"), (2035, "2035-04-27")],
)  # fmt: skip
def test_koningsdag_op_zondag_naar_zaterdag(jaar, verwacht):
    assert koningsdag(jaar) == d(verwacht)
    assert koningsdag(jaar).weekday() != ZO


@pytest.mark.parametrize("jaar", JAREN)
def test_lange_weekenden_volgen_uit_de_feestdagen(jaar):
    p, k = pasen(jaar), koningsdag(jaar)
    weekenden = {w.naam: w for w in lange_weekenden(jaar)}
    assert set(weekenden) == {"Pasen", "Koningsdag", "Hemelvaart", "Pinksteren"}
    assert (weekenden["Pasen"].van.weekday(), weekenden["Pasen"].tot.weekday()) == (VR, MA)
    assert (weekenden["Hemelvaart"].van.weekday(), weekenden["Hemelvaart"].tot.weekday()) == (
        DO,
        ZO,
    )
    assert (weekenden["Pinksteren"].van.weekday(), weekenden["Pinksteren"].tot.weekday()) == (
        ZA,
        MA,
    )
    assert weekenden["Pasen"].bevat(p) and weekenden["Pinksteren"].bevat(p + timedelta(49))
    assert weekenden["Koningsdag"].bevat(k)


@pytest.mark.parametrize(
    ("jaar", "van", "tot"),
    [(2025, "2025-04-26", "2025-04-27"),  # zaterdag: dat weekend
     (2026, "2026-04-25", "2026-04-27"),  # maandag: zaterdag tot maandag
     (2027, "2027-04-27", "2027-04-27"),  # dinsdag: alleen de dag
     (2029, "2029-04-27", "2029-04-29")],  # vrijdag: vrijdag tot zondag
)  # fmt: skip
def test_lang_weekend_koningsdag_verlengd_naar_het_weekend(jaar, van, tot):
    w = next(w for w in lange_weekenden(jaar) if w.naam == "Koningsdag")
    assert (w.van, w.tot) == (d(van), d(tot))


def test_periode_met_van_na_tot_wordt_geweigerd():
    with pytest.raises(ValueError):
        Periode("Testvakantie", d("2027-07-11"), d("2027-07-03"))


# --- Maanddag ----------------------------------------------------------------------------------


def maanddag_tweede_bron(jaar, maand, weekdag, n):
    dagen = [w[weekdag] for w in calendar.Calendar().monthdayscalendar(jaar, maand) if w[weekdag]]
    return date(jaar, maand, dagen[n - 1] if n > 0 else dagen[-1])


@pytest.mark.parametrize("jaar", JAREN)
@pytest.mark.parametrize("maand", range(1, 13))
@pytest.mark.parametrize("n", [1, 2, 3, 4, -1])
def test_maanddag_klopt_met_kalender(jaar, maand, n):
    for weekdag in range(7):
        assert maanddag(jaar, maand, weekdag, n) == maanddag_tweede_bron(jaar, maand, weekdag, n)


@pytest.mark.parametrize("jaar", JAREN)
def test_laatste_zondag_van_januari(jaar):
    dag = maanddag(jaar, 1, ZO, -1)
    assert dag.weekday() == ZO and dag.month == 1 and (dag + timedelta(7)).month == 2


def test_laatste_weekdag_in_een_maand_met_vijf_van_die_weekdagen():
    # Januari 2027 heeft vijf zondagen (3, 10, 17, 24, 31); december 2027 heeft vijf vrijdagen.
    assert maanddag(2027, 1, ZO, -1) == d("2027-01-31")
    assert maanddag(2027, 1, ZO, 4) == d("2027-01-24")
    assert maanddag(2027, 12, VR, -1) == d("2027-12-31")  # de maand loopt over in het nieuwe jaar


def test_maanddag_weigert_ongeldige_invoer():
    for n in (0, 5, -2):
        with pytest.raises(ValueError):
            maanddag(2027, 1, ZO, n)
    with pytest.raises(ValueError):
        maanddag(2027, 1, 7, 1)


# --- Relatief ----------------------------------------------------------------------------------


def test_woensdag_na_de_open_dag():
    zaterdag = d("2027-05-29")
    assert relatief(zaterdag, 1, WO) == d("2027-06-02")
    # Valt de basis zelf op de weekdag, dan is het de week erna.
    assert relatief(d("2027-06-02"), 1, WO) == d("2027-06-09")


def test_relatief_weigert_een_ongeldige_weekdag():
    with pytest.raises(ValueError):
        relatief(d("2027-05-29"), 3, 7)


def test_relatief_zonder_weekdag_en_naar_voren():
    assert relatief(d("2027-05-29"), 10) == d("2027-06-08")
    assert relatief(d("2027-05-29"), -10) == d("2027-05-19")
    # Ook voor de basis: de eerstvolgende vrijdag op of na 10 dagen eerder (een woensdag).
    assert relatief(d("2027-05-29"), -10, VR) == d("2027-05-21")


@pytest.mark.parametrize("jaar", JAREN)
def test_relatief_geeft_altijd_de_gevraagde_weekdag_binnen_een_week(jaar):
    basis = maanddag(jaar, 5, ZA, -1)
    na = relatief(basis, 1, WO)
    assert na.weekday() == WO and timedelta(1) <= na - basis <= timedelta(7)
    voor = relatief(basis, -1, WO)
    assert voor.weekday() == WO and timedelta(0) <= voor - (basis - timedelta(1)) < timedelta(7)


# --- Overslaan en reeks ------------------------------------------------------------------------

TESTVAKANTIE = Periode("Testvakantie", d("2027-07-03"), d("2027-07-11"))


def test_datum_in_vakantie_schuift_per_week_tot_een_vrije_dag():
    assert eerste_vrije_dag(d("2027-07-03"), [TESTVAKANTIE]) == d("2027-07-17")  # 3, 10 en dan 17
    assert eerste_vrije_dag(d("2027-07-04"), [TESTVAKANTIE]) == d("2027-07-18")


def test_datum_buiten_vakantie_en_zonder_dicht_blijft_staan():
    assert eerste_vrije_dag(d("2027-07-12"), [TESTVAKANTIE]) == d("2027-07-12")
    assert eerste_vrije_dag(d("2027-07-04"), []) == d("2027-07-04")


def test_datum_in_een_lang_weekend_schuift_ook():
    paasweekend = next(w for w in lange_weekenden(2027) if w.naam == "Pasen")  # 26 tot 29 maart
    assert eerste_vrije_dag(d("2027-03-27"), [paasweekend]) == d("2027-04-03")


def test_reeks_zonder_overslaan():
    assert reeks(d("2027-01-25"), ZO, 4) == [
        d("2027-01-31"),
        d("2027-02-07"),
        d("2027-02-14"),
        d("2027-02-21"),
    ]
    assert reeks(d("2027-01-31"), ZO, 3, stap_weken=2) == [
        d("2027-01-31"),
        d("2027-02-14"),
        d("2027-02-28"),
    ]


def test_reeks_met_overslaan_schuift_de_datum_in_de_vakantie():
    uit = reeks(d("2027-06-27"), ZO, 3, dicht=[TESTVAKANTIE])
    # 27 juni vrij, 4 juli in de vakantie wordt 18 juli, 11 juli in de vakantie wordt 25 juli.
    assert uit == [d("2027-06-27"), d("2027-07-18"), d("2027-07-25")]


def test_reeks_met_overslaan_geeft_nooit_twee_dezelfde_datums():
    lang = Periode("Testvakantie", d("2027-07-01"), d("2027-08-15"))
    uit = reeks(d("2027-06-27"), ZO, 5, dicht=[lang])
    assert len(set(uit)) == 5 and uit == sorted(uit)
    assert all(not lang.bevat(x) for x in uit)
    assert uit[1:] == [d("2027-08-22"), d("2027-08-29"), d("2027-09-05"), d("2027-09-12")]


def test_reeks_begint_op_de_eerstvolgende_weekdag():
    assert reeks(d("2027-01-25"), ZO, 1) == [d("2027-01-31")]
    assert reeks(d("2027-01-31"), ZO, 1) == [d("2027-01-31")]


def test_reeks_weigert_ongeldige_invoer():
    for kwargs in ({"aantal": 0}, {"aantal": 1, "stap_weken": 0}, {"aantal": 1, "weekdag": 9}):
        with pytest.raises(ValueError):
            reeks(**{"begin": d("2027-01-25"), "weekdag": ZO, **kwargs})


def test_eigen_datum():
    assert eigen_datum(2027, {2027: d("2027-09-04")}) == d("2027-09-04")
    assert eigen_datum(2028, {2027: d("2027-09-04")}) is None


# --- Cursus en training ------------------------------------------------------------------------


def test_cursus_woensdag_met_begin_op_een_zaterdag_begint_de_woensdag_erna():
    uit = lessen(d("2027-05-29"), "woensdag")  # een zaterdag
    assert uit == [d("2027-06-02"), d("2027-06-09"), d("2027-06-16"), d("2027-06-23")]


def test_cursus_zaterdag_en_begin_op_de_juiste_dag_blijft_staan():
    assert lessen(d("2027-05-29"), "zaterdag") == [
        d("2027-05-29"), d("2027-06-05"), d("2027-06-12"), d("2027-06-19")
    ]  # fmt: skip
    assert lessen(d("2027-05-24"), "zaterdag")[0] == d("2027-05-29")


def test_lessen_schuiven_nooit_ook_niet_in_een_vakantie():
    uit = lessen(d("2027-06-30"), "woensdag")
    assert [x for x in uit if TESTVAKANTIE.bevat(x)] == [d("2027-07-07")]
    assert len(uit) == 4 and all(x.weekday() == WO for x in uit)


@pytest.mark.parametrize("variant", ["zaterdag", "woensdag"])
@pytest.mark.parametrize("begin", [date(2027, 1, 1) + timedelta(i) for i in range(14)])
def test_lessen_zijn_vier_opvolgende_weken_op_de_weekdag_van_de_variant(variant, begin):
    uit = lessen(begin, variant)
    assert [b - a for a, b in itertools.pairwise(uit)] == [timedelta(7)] * 3
    assert uit[0] >= begin and uit[0] - begin < timedelta(7)


def test_lessen_weigert_onbekende_variant():
    with pytest.raises(ValueError):
        lessen(d("2027-05-29"), "zondag")


# --- Wekelijkse tochten en zomertijd -----------------------------------------------------------


def test_zomertijd_rond_de_overgang():
    # 2027: zomertijd begint zondag 28 maart en eindigt zondag 31 oktober.
    assert not is_zomertijd(d("2027-03-27")) and is_zomertijd(d("2027-03-28"))
    assert is_zomertijd(d("2027-10-30")) and not is_zomertijd(d("2027-10-31"))
    # 2028: 26 maart en 29 oktober.
    assert not is_zomertijd(d("2028-03-25")) and is_zomertijd(d("2028-03-26"))
    assert is_zomertijd(d("2028-10-28")) and not is_zomertijd(d("2028-10-29"))


def test_tocht_hele_jaar_geeft_elke_week():
    uit = tocht_datums(ZO, "hele_jaar", d("2027-01-01"), d("2027-12-31"))
    assert len(uit) == 52 and uit[0] == d("2027-01-03") and uit[-1] == d("2027-12-26")


def test_tocht_zomertijd_alleen_tussen_de_overgangen():
    uit = tocht_datums(ZO, "zomertijd", d("2027-01-01"), d("2027-12-31"))
    assert uit[0] == d("2027-03-28") and uit[-1] == d("2027-10-24")  # 31 oktober is al wintertijd
    assert all(is_zomertijd(x) and x.weekday() == ZO for x in uit)
    assert len(uit) == 31


def test_tocht_op_dinsdag_in_zomertijd_rond_de_overgang():
    uit = tocht_datums(DI, "zomertijd", d("2027-03-01"), d("2027-11-30"))
    assert uit[0] == d("2027-03-30") and uit[-1] == d("2027-10-26")


def test_tocht_met_een_lege_periode_of_ongeldige_invoer():
    assert tocht_datums(ZO, "hele_jaar", d("2027-01-04"), d("2027-01-09")) == []
    assert tocht_datums(ZO, "zomertijd", d("2027-01-01"), d("2027-02-28")) == []
    with pytest.raises(ValueError):
        tocht_datums(ZO, "winter", d("2027-01-01"), d("2027-02-28"))
    with pytest.raises(ValueError):
        tocht_datums(8, "hele_jaar", d("2027-01-01"), d("2027-02-28"))


# --- De laag blijft zuiver ---------------------------------------------------------------------


def buitenlandse_imports(bron: str) -> list[str]:
    """Modules die niet uit de standaardbibliotheek of uit `app.planregels` zelf komen."""
    fout = []
    for knoop in ast.walk(ast.parse(bron)):
        if isinstance(knoop, ast.Import):
            namen = [a.name for a in knoop.names]
        elif isinstance(knoop, ast.ImportFrom):
            if knoop.level == 1:  # binnen app.planregels
                continue
            # level 0 is absoluut; level > 1 is een andere module van app en telt als vreemd
            namen = ["." * knoop.level + (knoop.module or "")]
        else:
            continue
        fout += [n for n in namen if n.split(".")[0] not in sys.stdlib_module_names]
    return fout


def test_planregels_importeert_alleen_de_standaardbibliotheek():
    bestanden = sorted(Path(planregels.__file__).parent.glob("*.py"))
    assert len(bestanden) >= 5
    for bestand in bestanden:
        assert buitenlandse_imports(bestand.read_text()) == [], bestand.name


@pytest.mark.parametrize(
    "regel", ["import flask", "from flask import Flask", "import sqlalchemy.orm", "from app import models", "import app.web", "from ..models import db", "from .. import models", "from ..domein import log"]
)  # fmt: skip
def test_importtest_faalt_bij_flask_sqlalchemy_of_een_andere_module_van_app(regel):
    assert buitenlandse_imports(regel) != []


# --- Begin van de zomertijd en de wintertijd (#72) ---------------------------------------------------

# Bron los van de code: de laatste zondag van maart en van oktober, uit een kalender.
TIJDWISSELS = {
    2026: ("2026-03-29", "2026-10-25"),
    2027: ("2027-03-28", "2027-10-31"),
    2028: ("2028-03-26", "2028-10-29"),
    2029: ("2029-03-25", "2029-10-28"),
    2030: ("2030-03-31", "2030-10-27"),
    2031: ("2031-03-30", "2031-10-26"),
    2032: ("2032-03-28", "2032-10-31"),
    2033: ("2033-03-27", "2033-10-30"),
    2034: ("2034-03-26", "2034-10-29"),
    2035: ("2035-03-25", "2035-10-28"),
    2036: ("2036-03-30", "2036-10-26"),
    2037: ("2037-03-29", "2037-10-25"),
    2038: ("2038-03-28", "2038-10-31"),
    2039: ("2039-03-27", "2039-10-30"),
    2040: ("2040-03-25", "2040-10-28"),
}


@pytest.mark.parametrize("jaar", TIJDWISSELS)
def test_tijdwissel_is_de_laatste_zondag_van_maart_en_van_oktober(jaar):
    zomer, winter = TIJDWISSELS[jaar]
    assert tijdwissel(jaar, "zomertijd") == d(zomer)
    assert tijdwissel(jaar, "wintertijd") == d(winter)


@pytest.mark.parametrize("jaar", TIJDWISSELS)
def test_de_zaterdag_voor_de_tijdwissel_is_relatief_min_een(jaar):
    for wissel, zaterdag in zip(("zomertijd", "wintertijd"), _zaterdagen[jaar]):
        dag = relatief(tijdwissel(jaar, wissel), -1)
        assert (dag.weekday(), dag) == (ZA, d(zaterdag))


# De zaterdag ervoor, ook uit een kalender: de randgevallen zijn 2029 en 2035 (24 en niet 31 maart).
_zaterdagen = {j: tuple(str(d(x) - timedelta(1)) for x in w) for j, w in TIJDWISSELS.items()}


def test_de_zaterdag_voor_de_zomertijd_is_in_2029_en_2035_niet_de_laatste_zaterdag_van_maart():
    for jaar in (2029, 2035):
        assert relatief(tijdwissel(jaar, "zomertijd"), -1) == d(f"{jaar}-03-24")
        assert maanddag(jaar, 3, ZA, -1) == d(f"{jaar}-03-31")
    assert relatief(tijdwissel(2028, "zomertijd"), -1) == maanddag(2028, 3, ZA, -1)


def test_de_zondag_na_het_begin_van_de_wintertijd_en_met_een_weekdag():
    assert relatief(tijdwissel(2027, "wintertijd"), 1) == d("2027-11-01")
    assert relatief(tijdwissel(2027, "wintertijd"), 1, ZO) == d("2027-11-07")


def test_tijdwissel_weigert_een_onbekende_wissel():
    with pytest.raises(ValueError):
        tijdwissel(2027, "lente")
