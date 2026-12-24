"""Weekdagen, perioden, feestdagen en lange weekenden."""

from dataclasses import dataclass
from datetime import date, timedelta

MA, DI, WO, DO, VR, ZA, ZO = range(7)


@dataclass(frozen=True)
class Periode:
    """Een naam met een begin- en einddatum, beide inclusief."""

    naam: str
    van: date
    tot: date

    def __post_init__(self):
        if self.van > self.tot:
            raise ValueError(f"{self.naam}: van ligt na tot")

    def bevat(self, dag: date) -> bool:
        return self.van <= dag <= self.tot


@dataclass(frozen=True)
class Feestdag:
    naam: str
    datum: date


def pasen(jaar: int) -> date:
    """Eerste paasdag volgens de Gregoriaanse regel (Meeus, Jones en Butcher)."""
    a, b, c = jaar % 19, jaar // 100, jaar % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    n = h + k - 7 * m + 114
    return date(jaar, n // 31, n % 31 + 1)


def koningsdag(jaar: int) -> date:
    """27 april; valt die op zondag, dan 26 april."""
    dag = date(jaar, 4, 27)
    return dag - timedelta(1) if dag.weekday() == ZO else dag


def feestdagen(jaar: int) -> list[Feestdag]:
    """De feestdagen van het jaar, op datum."""
    p = pasen(jaar)
    dagen = [
        ("Nieuwjaarsdag", date(jaar, 1, 1)),
        ("Goede Vrijdag", p - timedelta(2)),
        ("Eerste paasdag", p),
        ("Tweede paasdag", p + timedelta(1)),
        ("Koningsdag", koningsdag(jaar)),
        ("Bevrijdingsdag", date(jaar, 5, 5)),
        ("Hemelvaartsdag", p + timedelta(39)),
        ("Eerste pinksterdag", p + timedelta(49)),
        ("Tweede pinksterdag", p + timedelta(50)),
        ("Eerste kerstdag", date(jaar, 12, 25)),
        ("Tweede kerstdag", date(jaar, 12, 26)),
    ]
    return sorted((Feestdag(n, d) for n, d in dagen), key=lambda f: f.datum)


def lange_weekenden(jaar: int) -> list[Periode]:
    """Pasen (vrijdag tot maandag), Hemelvaart (donderdag tot zondag), Pinksteren (zaterdag tot maandag)
    en Koningsdag (de dag zelf, verlengd naar het weekend als hij op vrijdag, zaterdag of maandag valt)."""
    p, k = pasen(jaar), koningsdag(jaar)
    voor, na = {VR: (0, 2), ZA: (0, 1), MA: (2, 0)}.get(k.weekday(), (0, 0))
    return [
        Periode("Koningsdag", k - timedelta(voor), k + timedelta(na)),
        Periode("Pasen", p - timedelta(2), p + timedelta(1)),
        Periode("Hemelvaart", p + timedelta(39), p + timedelta(42)),
        Periode("Pinksteren", p + timedelta(48), p + timedelta(50)),
    ]
