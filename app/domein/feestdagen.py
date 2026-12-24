"""Feestdagen aanvullen (ADR-007, ADR-016): de worker voegt alleen ontbrekende toe.

De berekening zelf staat in `app.planregels`. Een rij die een bewerker wijzigde of verwijderde,
blijft staan: de sleutel (jaar, soort) bestaat dan al en de worker raakt hem niet aan.
"""

from sqlalchemy.dialects.postgresql import insert

from app.domein import log
from app.models import Feestdag, db
from app.planregels import feestdagen

VOORUIT_MAANDEN = 18
ACTOR = log.Actor("taak", None, "ideeen")


def soort(naam):
    """De sleutel van een feestdag: de naam in kleine letters, zoals `eerste_paasdag`."""
    return naam.lower().replace(" ", "_")


def jaren(nu):
    """De jaren van vandaag tot 18 maanden vooruit, beide inclusief."""
    laatste = nu.year + (nu.month - 1 + VOORUIT_MAANDEN) // 12
    return range(nu.year, laatste + 1)


def vul_aan(nu):
    """Voegt de ontbrekende feestdagen toe en geeft de aantallen; de aanroeper commit."""
    rijen = [
        {"jaar": jaar, "soort": soort(f.naam), "naam": f.naam, "datum": f.datum}
        for jaar in jaren(nu)
        for f in feestdagen(jaar)
    ]
    # RETURNING telt de nieuwe rijen: `rowcount` is bij een insert met meerdere rijen altijd -1.
    nieuw = db.session.execute(
        insert(Feestdag)
        .values(rijen)
        .on_conflict_do_nothing(index_elements=["jaar", "soort"])
        .returning(Feestdag.id)
    ).all()
    aantallen = {"feestdagen": len(nieuw)}
    if nieuw:  # één regel per run met aantallen, geen regel per rij; een run zonder nieuws zwijgt
        log.schrijf(ACTOR, "feestdag.aangevuld", [], aantallen)
    return aantallen
