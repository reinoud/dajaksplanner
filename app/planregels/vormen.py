"""De vormen waarmee een vaste activiteit een datum krijgt, en het overslaan van vrije dagen."""

from collections.abc import Collection, Iterable, Mapping
from datetime import date, timedelta

from .kalender import Periode


def _weekdag(weekdag: int) -> int:
    if weekdag not in range(7):
        raise ValueError("weekdag moet 0 (maandag) tot en met 6 (zondag) zijn")
    return weekdag


def maanddag(jaar: int, maand: int, weekdag: int, n: int) -> date:
    """De n-de weekdag van een maand (n is 1 tot en met 4) of de laatste (n is -1)."""
    _weekdag(weekdag)
    if n not in (1, 2, 3, 4, -1):
        raise ValueError("n moet 1 tot en met 4 of -1 (de laatste) zijn")
    if n > 0:
        eerste = date(jaar, maand, 1)
        return eerste + timedelta((weekdag - eerste.weekday()) % 7 + 7 * (n - 1))
    laatste = date(jaar + maand // 12, maand % 12 + 1, 1) - timedelta(1)
    return laatste - timedelta((laatste.weekday() - weekdag) % 7)


def relatief(basis: date, dagen: int, weekdag: int | None = None) -> date:
    """`dagen` na (positief) of voor (negatief) de basis; met `weekdag` daarna naar de eerstvolgende
    dag van die weekdag, op of na de berekende dag, ook bij een negatief aantal (besluit stakeholder
    2026-12-24, ADR-016)."""
    dag = basis + timedelta(dagen)
    if weekdag is None:
        return dag
    return dag + timedelta((_weekdag(weekdag) - dag.weekday()) % 7)


def eerste_vrije_dag(dag: date, dicht: Iterable[Periode], bezet: Collection[date] = ()) -> date:
    """De dag zelf of, per week opschuivend, de eerste dag die in geen periode valt en niet bezet is."""
    dicht = tuple(dicht)
    while dag in bezet or any(p.bevat(dag) for p in dicht):
        dag += timedelta(7)
    return dag


def reeks(
    begin: date,
    weekdag: int,
    aantal: int,
    stap_weken: int = 1,
    dicht: Iterable[Periode] = (),
) -> list[date]:
    """`aantal` keer `weekdag`, de eerste op of na `begin`, elke `stap_weken` weken. Met `dicht` schuift
    elke datum voor zich per week op tot een vrije dag; een datum die zo op een eerdere valt, schuift
    nog een week door, zodat alle datums verschillen."""
    _weekdag(weekdag)
    if aantal < 1 or stap_weken < 1:
        raise ValueError("aantal en stap_weken moeten minstens 1 zijn")
    eerste = begin + timedelta((weekdag - begin.weekday()) % 7)
    dicht, uit = tuple(dicht), []
    for i in range(aantal):
        uit.append(eerste_vrije_dag(eerste + timedelta(7 * stap_weken * i), dicht, uit))
    return uit


def eigen_datum(jaar: int, datums: Mapping[int, date]) -> date | None:
    """De vorm `datum`: de ingevoerde datum van het jaar, of None (dan komt er geen idee)."""
    return datums.get(jaar)
