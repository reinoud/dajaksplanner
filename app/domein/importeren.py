"""De eenmalige import van de bestaande planning (M4-05, ADR-016, ADR-006), vanaf de server met
`flask planning importeren <bestand>`.

Het bestand is JSON: een lijst van records met `title`, `start`, `end`, `t1`, `t2`, `allday`, `desc`, `level`,
`cats`, `tags`, `venue`, `org` en `status` (`idee` of `site`). Alleen een record met status `idee` wordt een
activiteit (soort `overig`, lege commissie, zoals een activiteit van de site); de rest telt als overgeslagen.
Het bestand is externe invoer: één ongeldig record laat de hele import mislukken, zonder iets op te slaan en
met een melding die het recordnummer en het veld noemt, nooit de inhoud. Het log krijgt één regel met
alleen aantallen.
"""

import json

from sqlalchemy import select

from app.domein import ideeen, keuzes, log
from app.domein.vaste_activiteiten import MAX_DAGEN, _tekst
from app.domein.vaste_gegevens import _datum, _tijd
from app.models import Activiteit, Keuze, Logregel, Taakrun, db

MAX_BYTES = 2 * 1024 * 1024
MAX_RECORDS = 1000
MAX_NAMEN = 50  # per lijst bij één record
VELDEN = (
    "title",
    "start",
    "end",
    "t1",
    "t2",
    "allday",
    "desc",
    "level",
    "cats",
    "tags",
    "venue",
    "org",
    "status",
)


class ImportFout(Exception):
    """De import draait niet of mislukt; de tekst bevat nooit de inhoud van het bestand."""


def _naam(tekst):
    # Zonder onderscheid in hoofdletters en spaties: de namen komen uit een oud bestand en van mensen,
    # de site schrijft ze anders (de lezing vergelijkt `clubtochten` ook zo). Dubbelzinnig blijft leeg.
    return " ".join(tekst.split()).casefold()


def _opzoeker():
    """Per soort `{naam: wp_id}`; een naam die in de lijst twee keer voorkomt (ook na hoofdletters) ontbreekt."""
    gevonden = {soort: {} for soort in keuzes.LIJSTEN.values()}
    for rij in db.session.scalars(select(Keuze)):
        gevonden[rij.soort].setdefault(_naam(rij.naam), set()).add(rij.wp_id)
    return {
        soort: {n: next(iter(ids)) for n, ids in namen.items() if len(ids) == 1}
        for soort, namen in gevonden.items()
    }


def _veld(nr, naam, bron):
    try:
        return bron()
    except ValueError, TypeError, KeyError, AttributeError:
        raise ImportFout(f"Record {nr}: het veld {naam} is ongeldig.") from None


def _tijden(rij):
    """`(begin, eind)`; leeg bij een hele dag of zonder tijden. Eén tijd zonder de andere is ongeldig."""
    if type(rij["allday"]) is not bool:
        raise ValueError
    if rij["allday"]:
        return None, None
    t1, t2 = rij["t1"] or "", rij["t2"] or ""
    if not isinstance(t1, str) or not isinstance(t2, str) or bool(t1) != bool(t2):
        raise ValueError
    return (_tijd(t1), _tijd(t2)) if t1 else (None, None)


def _namen(waarde, soort, opzoek, onbekend):
    """De `wp_id`'s van een lijst namen, gesorteerd en zonder dubbelen; onbekende namen tellen mee."""
    if (
        not isinstance(waarde, list)
        or len(waarde) > MAX_NAMEN
        or not all(isinstance(n, str) for n in waarde)
    ):
        raise ValueError
    ids = {opzoek[soort].get(_naam(n)) for n in waarde}
    onbekend[soort] += sum(opzoek[soort].get(_naam(n)) is None for n in waarde)
    return sorted(ids - {None})


def _een_naam(waarde, soort, opzoek, onbekend):
    """Het `wp_id` van één naam; een lege naam is geen keuze en telt niet als onbekend."""
    if waarde is None or waarde == "":
        return None
    if not isinstance(waarde, str):
        raise TypeError
    wp_id = opzoek[soort].get(_naam(waarde))
    onbekend[soort] += wp_id is None
    return wp_id


def _activiteit(nr, rij, opzoek, onbekend):
    """De waarden voor `Activiteit` van een record met status `idee`, of `ImportFout`."""
    titel = _veld(nr, "title", lambda: _tekst(rij["title"], 100, True))
    begin_datum = _veld(nr, "start", lambda: _datum(rij["start"]))
    eind_datum = _veld(nr, "end", lambda: _datum(rij["end"]))
    if not 0 <= (eind_datum - begin_datum).days < MAX_DAGEN:
        raise ImportFout(f"Record {nr}: het veld end is ongeldig.")
    begin, eind = _veld(nr, "t1 of t2 of allday", lambda: _tijden(rij))
    if begin and eind_datum == begin_datum and begin >= eind:
        raise ImportFout(f"Record {nr}: het veld t2 is ongeldig.")
    beschrijving = _veld(nr, "desc", lambda: _tekst(rij["desc"], 2000, False, True))
    niveau = rij["level"]
    if type(niveau) is not int or not 0 <= niveau <= 3:
        raise ImportFout(f"Record {nr}: het veld level is ongeldig.")
    return {
        "naam": titel,
        "commissie": "",
        "soort": "overig",
        "status": "idee",
        "vaste_activiteit_id": None,
        "jaar": begin_datum.year,
        "datum": begin_datum,
        "einddatum": eind_datum,
        "begin": begin,
        "eind": eind,
        "beschrijving": beschrijving,
        "niveau": niveau,
        "categorieen": _veld(
            nr, "cats", lambda: _namen(rij["cats"], "categorie", opzoek, onbekend)
        ),
        "tags": _veld(nr, "tags", lambda: _namen(rij["tags"], "tag", opzoek, onbekend)),
        "locatie": _veld(nr, "venue", lambda: _een_naam(rij["venue"], "locatie", opzoek, onbekend)),
        "organisator": _veld(
            nr, "org", lambda: _een_naam(rij["org"], "organisator", opzoek, onbekend)
        ),
    }


def _lees(inhoud):
    try:
        records = json.loads(inhoud)
    except ValueError, RecursionError:  # ook ongeldig UTF-8 en een te diep geneste lijst
        raise ImportFout("Het bestand is geen geldige JSON.") from None
    if not isinstance(records, list) or len(records) > MAX_RECORDS:
        raise ImportFout(f"Het bestand moet een lijst zijn van hooguit {MAX_RECORDS} records.")
    return records


def importeer(inhoud, actor):
    """Importeert het bestand (bytes) in één transactie en geeft de aantallen.

    Weigert zonder geslaagde lezing van WordPress (de keuzelijsten zijn dan leeg) en na een eerdere import.
    Beide controles staan onder het slot voor ideeën, dus twee imports tegelijk kunnen niet allebei slagen.
    De transactie blijft open tot de commit aan het eind; bij een fout rolt de aanroeper terug.
    """
    try:
        ideeen.slot()
    except ideeen.Bezet:
        raise ImportFout(
            "De planner werkt op dit moment de ideeën bij. Probeer het zo opnieuw."
        ) from None
    if not db.session.scalar(
        select(Taakrun.id)
        .where(Taakrun.taak == "lezen_wordpress", Taakrun.status == "geslaagd")
        .limit(1)
    ):
        raise ImportFout(
            "Er is nog geen geslaagde lezing van WordPress. Importeer na de eerste lezing."
        )
    if db.session.scalar(
        select(Logregel.id).where(Logregel.actie == "planning.geimporteerd").limit(1)
    ):
        raise ImportFout("De planning is al geïmporteerd. Een tweede import bestaat niet.")

    records = _lees(inhoud)
    opzoek = _opzoeker()
    onbekend = dict.fromkeys(keuzes.LIJSTEN.values(), 0)
    nieuw = []
    for nr, rij in enumerate(records, start=1):
        if not isinstance(rij, dict) or not set(VELDEN) <= set(rij):
            raise ImportFout(f"Record {nr}: de vorm klopt niet.")
        if rij["status"] not in ("idee", "site"):
            raise ImportFout(f"Record {nr}: het veld status is ongeldig.")
        if rij["status"] == "idee":
            nieuw.append(Activiteit(**_activiteit(nr, rij, opzoek, onbekend)))

    db.session.add_all(nieuw)
    aantallen = {
        "geimporteerd": len(nieuw),
        "overgeslagen": len(records) - len(nieuw),
        # Meervoud: het log vervangt de waarde van elk veld `organisator` door "gewijzigd" (log.VERBODEN).
        "onbekend": {
            "categorieen": onbekend["categorie"],
            "tags": onbekend["tag"],
            "locaties": onbekend["locatie"],
            "organisatoren": onbekend["organisator"],
        },
    }
    log.schrijf(actor, "planning.geimporteerd", [], aantallen)
    db.session.commit()
    return aantallen
