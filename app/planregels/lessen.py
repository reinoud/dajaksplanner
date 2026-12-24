"""Cursus en training: vier lessen op vier opvolgende weken die nooit schuiven."""

from datetime import date, time, timedelta

from .kalender import WO, ZA

AANTAL_LESSEN = 4
# Een cursus of training is vier lessen en één activiteit; hij schuift nooit en slaat niets over.
LESSOORTEN = frozenset({"cursus_beginners", "cursus_gevorderden", "training"})
VARIANTEN = {"zaterdag": ZA, "woensdag": WO}
# Tijden van een cursus per variant; een training heeft een eigen tijd en staat hier niet.
CURSUSTIJDEN = {"zaterdag": (time(9, 0), time(12, 0)), "woensdag": (time(18, 30), time(21, 30))}


def lessen(begin: date, variant: str) -> list[date]:
    """De lesdatums: de eerste is de eerstvolgende dag van de variant op of na `begin`."""
    if variant not in VARIANTEN:
        raise ValueError(f"variant moet {' of '.join(VARIANTEN)} zijn")
    eerste = begin + timedelta((VARIANTEN[variant] - begin.weekday()) % 7)
    return [eerste + timedelta(7 * i) for i in range(AANTAL_LESSEN)]
