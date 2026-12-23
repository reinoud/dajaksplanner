"""De opschoning (ADR-006): logregels, oude runs en gebruikte challenges.

De stap voor de organisator van een activiteit komt met de activiteiten.
"""

from datetime import timedelta

from sqlalchemy import delete

from app.domein import log
from app.models import GebruikteChallenge, Logregel, Taakrun, db

BEWAARTERMIJN_JAREN = 5
CHALLENGE_GELDIG = timedelta(minutes=5)
ACTOR = log.Actor("taak", None, "opschoning")


def grens(nu):
    """Het tijdstip van precies 5 jaar geleden; wat ouder is, gaat weg, precies gelijk blijft.

    Op 29 februari valt dat op 28 februari, zoals PostgreSQL ook rekent.
    """
    try:
        return nu.replace(year=nu.year - BEWAARTERMIJN_JAREN)
    except ValueError:
        return nu.replace(year=nu.year - BEWAARTERMIJN_JAREN, day=28)


def schoon_op(nu):
    """Verwijdert wat te oud is en logt de aantallen; de aanroeper commit. Geeft de aantallen."""
    oud = grens(nu)
    aantallen = {
        "logregels": db.session.execute(delete(Logregel).where(Logregel.tijdstip < oud)).rowcount,
        # De hartslagrij is geen run: die blijft bestaan zolang de worker draait.
        "taakruns": db.session.execute(
            delete(Taakrun).where(Taakrun.gestart_op < oud, Taakrun.taak != "hartslag")
        ).rowcount,
        "challenges": db.session.execute(
            delete(GebruikteChallenge).where(GebruikteChallenge.gebruikt_op < nu - CHALLENGE_GELDIG)
        ).rowcount,
    }
    log.schrijf(ACTOR, "opschoning.uitgevoerd", [], aantallen)
    return aantallen
