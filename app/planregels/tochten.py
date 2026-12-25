"""Wekelijkse tochten: elke week dezelfde weekdag, het hele jaar of in de zomertijd."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

PERIODEN = ("hele_jaar", "zomertijd")
TIJDWISSELS = ("zomertijd", "wintertijd")


def is_zomertijd(dag: date) -> bool:
    """Geldt op die dag in Europe/Amsterdam de zomertijd? Gemeten om 12:00, na de omschakeling om 02:00 of 03:00."""
    # De zone wordt hier opgezocht en niet bij het importeren, zodat een ontbrekende tzdata alleen hier faalt.
    return datetime.combine(dag, time(12), ZoneInfo("Europe/Amsterdam")).dst() != timedelta(0)


def tijdwissel(jaar: int, wissel: str) -> date:
    """De eerste dag van de zomertijd (laatste zondag van maart) of de wintertijd (laatste zondag van
    oktober) in `jaar`, uit de tijdzone zoals `is_zomertijd`."""
    if wissel not in TIJDWISSELS:
        raise ValueError(f"wissel moet {' of '.join(TIJDWISSELS)} zijn")
    zomer = wissel == "zomertijd"
    dag = date(jaar, 3 if zomer else 10, 1)
    while is_zomertijd(dag) != zomer:
        dag += timedelta(1)
    return dag


def tocht_datums(weekdag: int, periode: str, van: date, tot: date) -> list[date]:
    """Alle datums van `van` tot en met `tot` op `weekdag`, bij `zomertijd` alleen in de zomertijd."""
    if periode not in PERIODEN:
        raise ValueError(f"periode moet {' of '.join(PERIODEN)} zijn")
    if weekdag not in range(7):
        raise ValueError("weekdag moet 0 (maandag) tot en met 6 (zondag) zijn")
    eerste = van + timedelta((weekdag - van.weekday()) % 7)
    dagen = (
        eerste + timedelta(7 * i)
        for i in range(((tot - eerste).days // 7 + 1) if tot >= eerste else 0)
    )
    return [d for d in dagen if periode == "hele_jaar" or is_zomertijd(d)]
