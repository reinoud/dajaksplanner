"""Vakanties, evenementen, feestdagen en wekelijkse tochten wijzigen (ADR-016, ADR-017, ADR-015).

Elke soort is een `Soort`: het model, de velden met hun controle en of de rij een `herkomst` heeft.
Wat alle soorten delen (lezen, toevoegen, wijzigen, verwijderen) staat in de functies met een
streepje; de functies per soort onderaan schrijven de logregel, want een actiecode moet in de code
als letterlijke tekst staan (tests/test_log.py). Elke functie commit zelf, samen met haar logregel.

Herkomst (ADR-017): wijzigen van een rij met `import` of `berekend` maakt hem `aangepast`;
verwijderen van `hand` verwijdert de rij, van een andere herkomst zet `verwijderd`. Een rij met
herkomst `verwijderd` bestaat voor de schermen niet meer.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, time

from sqlalchemy import insert

from app.domein import ideeen, log
from app.models import Evenement, Feestdag, Vakantie, WekelijkseTocht, db
from app.planregels import PERIODEN

MAX_ID = 2**31 - 1  # de id-kolommen zijn integer; een groter getal uit het adres bestaat niet
JAAR_VAN, JAAR_TOT = 2000, 2100
AANGEPAST_VAN = frozenset({"import", "berekend"})
WEEKDAGEN = ("maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag")


class Ongeldig(Exception):
    """De invoer klopt niet: `fouten` heeft per veld de uitleg."""

    def __init__(self, fouten):
        super().__init__(fouten)
        self.fouten = fouten


class Onbekend(LookupError):
    """Een id dat niet bestaat, buiten bereik valt of een verwijderde rij is."""


# Het lezen van een veld: tekst uit het formulier naar een waarde, of een ValueError met uitleg.


def _tekst(invoer):
    waarde = invoer.strip()
    if not waarde:
        raise ValueError("Vul een naam in.")
    if len(waarde) > 100:
        raise ValueError("Gebruik hooguit 100 tekens.")
    if not waarde.isprintable():
        raise ValueError("Gebruik alleen letters, cijfers en leestekens.")
    return waarde


def _datum(invoer):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", invoer):
        raise ValueError("Kies een datum.")
    try:
        dag = date.fromisoformat(invoer)
    except ValueError:
        raise ValueError("Deze datum bestaat niet.") from None
    if not JAAR_VAN <= dag.year <= JAAR_TOT:
        raise ValueError(f"Kies een jaar van {JAAR_VAN} tot en met {JAAR_TOT}.")
    return dag


def _tijd(invoer):
    gevonden = re.fullmatch(r"([0-9]{2}):([0-9]{2})", invoer)
    try:
        return time(int(gevonden[1]), int(gevonden[2]))
    except TypeError, ValueError:
        raise ValueError("Vul een tijd in als uu:mm.") from None


def _uit(opties, omzetten=str):
    """Leest een keuze uit `opties` (formulierwaarde naar label) en zet haar om naar een waarde."""

    def lees(invoer):
        if invoer not in opties:
            raise ValueError("Kies een van de mogelijkheden.")
        return omzetten(invoer)

    return lees


@dataclass(frozen=True)
class Veld:
    naam: str
    label: str
    type: str  # text, date, time of select: bepaalt de invoer in het formulier
    lees: Callable
    tekst: Callable  # opgeslagen waarde naar de tekst in het formulier
    opties: dict | None = None  # bij een keuzelijst: formulierwaarde naar label

    def toon(self, waarde):
        """De waarde zoals de lijst haar toont."""
        if self.type == "date":
            return waarde.strftime("%d-%m-%Y")
        return self.opties[self.tekst(waarde)] if self.opties else self.tekst(waarde)


def _naam():
    return Veld("naam", "Naam", "text", _tekst, str)


def _van_tot():
    iso = date.isoformat
    return (Veld("van", "Van", "date", _datum, iso), Veld("tot", "Tot en met", "date", _datum, iso))


def _controle_periode(waarden, fouten, rij):
    if "van" in waarden and "tot" in waarden and waarden["van"] > waarden["tot"]:
        fouten["tot"] = "De einddatum ligt voor de begindatum."


def _controle_feestdag(waarden, fouten, rij):
    if "datum" in waarden and waarden["datum"].year != rij.jaar:
        fouten["datum"] = f"De datum moet in {rij.jaar} liggen."


def _controle_tocht(waarden, fouten, rij):
    if "begin" in waarden and "eind" in waarden and waarden["begin"] >= waarden["eind"]:
        fouten["eind"] = "Het eind ligt niet na het begin."


ZEKER = {"zeker": "Zeker", "geschat": "Geschat"}
PERIODE_LABELS = {"hele_jaar": "Het hele jaar", "zomertijd": "Alleen in de zomertijd"}
WEEKDAG_OPTIES = {str(i): naam.capitalize() for i, naam in enumerate(WEEKDAGEN)}
assert tuple(PERIODE_LABELS) == PERIODEN  # de keuzes van de planregels


@dataclass(frozen=True)
class Soort:
    pad: str  # het deel van het adres, ook de naam van de endpoints
    enkel: str  # voor teksten: "vakantie"
    titel: str
    model: type
    velden: tuple
    controle: Callable
    herkomst: bool  # heeft de rij een herkomst (ADR-017)
    sleutel: str  # voorvoegsel van de verwijzing in het log
    vanaf: str | None = None  # kolom die bepaalt of de lijst een rij nog toont (einde of datum)


VAKANTIE = Soort(
    "vakanties", "vakantie", "Vakanties", Vakantie, (_naam(), *_van_tot()), _controle_periode,
    True, "vakantie", "tot",
)  # fmt: skip
EVENEMENT = Soort(
    "evenementen", "evenement", "Evenementen", Evenement,
    (
        _naam(),
        *_van_tot(),
        Veld("zeker", "Zeker of geschat", "select", _uit(ZEKER, lambda t: t == "zeker"),
             lambda z: "zeker" if z else "geschat", ZEKER),
    ),
    _controle_periode, True, "evenement", "tot",
)  # fmt: skip
FEESTDAG = Soort(
    "feestdagen", "feestdag", "Feestdagen", Feestdag,
    (_naam(), Veld("datum", "Datum", "date", _datum, date.isoformat)),
    _controle_feestdag, True, "feestdag", "datum",
)  # fmt: skip
TOCHT = Soort(
    "wekelijkse-tochten", "wekelijkse tocht", "Wekelijkse tochten", WekelijkseTocht,
    (
        _naam(),
        Veld("weekdag", "Weekdag", "select", _uit(WEEKDAG_OPTIES, int), str, WEEKDAG_OPTIES),
        Veld("begin", "Begin", "time", _tijd, lambda t: t.strftime("%H:%M")),
        Veld("eind", "Eind", "time", _tijd, lambda t: t.strftime("%H:%M")),
        Veld("periode", "Periode", "select", _uit(PERIODE_LABELS), str, PERIODE_LABELS),
    ),
    _controle_tocht, False, "tocht",
)  # fmt: skip
SOORTEN = (VAKANTIE, EVENEMENT, FEESTDAG, TOCHT)


# Gemeenschappelijk


def _json(waarde):
    if isinstance(waarde, time):
        return waarde.strftime("%H:%M")
    return waarde.isoformat() if isinstance(waarde, date) else waarde


def _lees(soort, invoer, rij=None):
    """De waarden uit het formulier, of `Ongeldig` met een uitleg per veld."""
    waarden, fouten = {}, {}
    for veld in soort.velden:
        try:
            waarden[veld.naam] = veld.lees(invoer.get(veld.naam, ""))
        except ValueError as fout:
            fouten[veld.naam] = str(fout)
    soort.controle(waarden, fouten, rij)
    if fouten:
        raise Ongeldig(fouten)
    return waarden


def vind(soort, rij_id):
    """De rij met dit id, vergrendeld tot de commit, of `Onbekend`."""
    rij = (
        db.session.get(soort.model, rij_id, with_for_update=True) if 0 < rij_id <= MAX_ID else None
    )
    if rij is None or getattr(rij, "herkomst", None) == "verwijderd":
        raise Onbekend
    return rij


def _toevoegen(soort, invoer):
    waarden = _lees(soort, invoer)
    # Core-insert: de ORM zet ook bron_sleutel in de INSERT, en daarop heeft planner_web geen recht.
    stelling = insert(soort.model).values(
        **waarden, **({"herkomst": "hand"} if soort.herkomst else {})
    )
    rij = db.session.get(soort.model, db.session.scalar(stelling.returning(soort.model.id)))
    return rij, {naam: {"oud": None, "nieuw": _json(w)} for naam, w in waarden.items()}


def _wijzigen(soort, rij, invoer):
    """Past de rij aan. Geeft de wijzigingen voor het log, of None als er niets veranderde."""
    waarden = _lees(soort, invoer, rij)
    gegevens = {
        naam: {"oud": _json(getattr(rij, naam)), "nieuw": _json(nieuw)}
        for naam, nieuw in waarden.items()
        if getattr(rij, naam) != nieuw
    }
    if not gegevens:
        return None
    for naam in gegevens:
        setattr(rij, naam, waarden[naam])
    if soort.herkomst and rij.herkomst in AANGEPAST_VAN:
        gegevens["herkomst"] = {"oud": rij.herkomst, "nieuw": "aangepast"}
        rij.herkomst = "aangepast"
    return gegevens


def _verwijderen(soort, rij):
    """Verwijdert de rij, of zet hem op `verwijderd` als hij van buiten kwam. Geeft de logregel."""
    if soort.herkomst and rij.herkomst != "hand":
        gegevens = {"naam": rij.naam, "herkomst": {"oud": rij.herkomst, "nieuw": "verwijderd"}}
        rij.herkomst = "verwijderd"
        return gegevens
    gegevens = {
        veld.naam: {"oud": _json(getattr(rij, veld.naam)), "nieuw": None} for veld in soort.velden
    }
    db.session.delete(rij)
    return gegevens


def _verwijzing(soort, rij):
    return [f"{soort.sleutel}:{rij.id}"]


# Per soort: de logregel met een letterlijke actiecode


# Een vakantie verschuift ideeën met overslaan: web herrekent direct, onder het slot (M3-04, ADR-016).


def vakantie_toevoegen(actor, invoer):
    ideeen.slot()
    rij, gegevens = _toevoegen(VAKANTIE, invoer)
    log.schrijf(actor, "vakantie.toegevoegd", _verwijzing(VAKANTIE, rij), gegevens)
    ideeen.herreken_overslaan(actor, ideeen.vandaag())
    db.session.commit()


def vakantie_wijzigen(actor, rij_id, invoer):
    ideeen.slot()
    rij = vind(VAKANTIE, rij_id)
    if gegevens := _wijzigen(VAKANTIE, rij, invoer):
        log.schrijf(actor, "vakantie.gewijzigd", _verwijzing(VAKANTIE, rij), gegevens)
        ideeen.herreken_overslaan(actor, ideeen.vandaag())
    db.session.commit()


def vakantie_verwijderen(actor, rij_id):
    ideeen.slot()
    rij = vind(VAKANTIE, rij_id)
    log.schrijf(
        actor, "vakantie.verwijderd", _verwijzing(VAKANTIE, rij), _verwijderen(VAKANTIE, rij)
    )
    ideeen.herreken_overslaan(actor, ideeen.vandaag())
    db.session.commit()


def evenement_toevoegen(actor, invoer):
    rij, gegevens = _toevoegen(EVENEMENT, invoer)
    log.schrijf(actor, "evenement.toegevoegd", _verwijzing(EVENEMENT, rij), gegevens)
    db.session.commit()


def evenement_wijzigen(actor, rij_id, invoer):
    rij = vind(EVENEMENT, rij_id)
    if gegevens := _wijzigen(EVENEMENT, rij, invoer):
        log.schrijf(actor, "evenement.gewijzigd", _verwijzing(EVENEMENT, rij), gegevens)
    db.session.commit()


def evenement_verwijderen(actor, rij_id):
    rij = vind(EVENEMENT, rij_id)
    log.schrijf(
        actor, "evenement.verwijderd", _verwijzing(EVENEMENT, rij), _verwijderen(EVENEMENT, rij)
    )
    db.session.commit()


def feestdag_wijzigen(actor, rij_id, invoer):
    rij = vind(FEESTDAG, rij_id)
    if gegevens := _wijzigen(FEESTDAG, rij, invoer):
        log.schrijf(actor, "feestdag.gewijzigd", _verwijzing(FEESTDAG, rij), gegevens)
    db.session.commit()


def feestdag_verwijderen(actor, rij_id):
    rij = vind(FEESTDAG, rij_id)
    log.schrijf(
        actor, "feestdag.verwijderd", _verwijzing(FEESTDAG, rij), _verwijderen(FEESTDAG, rij)
    )
    db.session.commit()


def tocht_toevoegen(actor, invoer):
    rij, gegevens = _toevoegen(TOCHT, invoer)
    log.schrijf(actor, "tocht.toegevoegd", _verwijzing(TOCHT, rij), gegevens)
    db.session.commit()


def tocht_wijzigen(actor, rij_id, invoer):
    rij = vind(TOCHT, rij_id)
    if gegevens := _wijzigen(TOCHT, rij, invoer):
        log.schrijf(actor, "tocht.gewijzigd", _verwijzing(TOCHT, rij), gegevens)
    db.session.commit()


def tocht_verwijderen(actor, rij_id):
    rij = vind(TOCHT, rij_id)
    log.schrijf(actor, "tocht.verwijderd", _verwijzing(TOCHT, rij), _verwijderen(TOCHT, rij))
    db.session.commit()


# soort.sleutel -> (toevoegen, wijzigen, verwijderen); een feestdag voegt alleen de worker toe
ACTIES = {
    "vakantie": (vakantie_toevoegen, vakantie_wijzigen, vakantie_verwijderen),
    "evenement": (evenement_toevoegen, evenement_wijzigen, evenement_verwijderen),
    "feestdag": (None, feestdag_wijzigen, feestdag_verwijderen),
    "tocht": (tocht_toevoegen, tocht_wijzigen, tocht_verwijderen),
}
