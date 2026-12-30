"""De keuzes voor WordPress bij een activiteit en een vaste activiteit (M4-04, ADR-012, ADR-016).

Categorieën, tags, locatie en organisator zijn `wp_id`'s uit de keuzelijsten van de site (tabel `keuze`, die
elke lezing vervangt). Opslaan accepteert alleen een `wp_id` die nu in de lijst staat, of die al bij de
activiteit stond: een `wp_id` die van de site verdween, blijft staan tot de bewerker hem weghaalt, en het
formulier toont hem als "niet meer op de site". Alles uit het formulier is externe invoer.
"""

import re

from sqlalchemy import select

from app.models import Keuze, db

# Sleutel in het formulier en in de database: soort in `keuze`.
LIJSTEN = {
    "categorieen": "categorie",
    "tags": "tag",
    "locatie": "locatie",
    "organisator": "organisator",
}
LABELS = {
    "categorieen": "Categorieën",
    "tags": "Tags",
    "locatie": "Locatie",
    "organisator": "Organisator",
}
MEERDERE = ("categorieen", "tags")
KEUZES = tuple(LIJSTEN)
MAX_WP_ID = 2**63 - 1  # gelijk aan wat de lezing accepteert (app/api/site.py)
STANDAARD_CATEGORIE = "opleidingen"  # de categorie van een cursus of training (ADR-016)


def lijsten():
    """De keuzelijsten: `{sleutel: {wp_id: naam}}`, op naam."""
    uit = {sleutel: {} for sleutel in LIJSTEN}
    soorten = {soort: sleutel for sleutel, soort in LIJSTEN.items()}
    for rij in db.session.scalars(select(Keuze).order_by(Keuze.naam, Keuze.wp_id)):
        uit[soorten[rij.soort]][rij.wp_id] = rij.naam
    return uit


def standaard_categorie():
    """Het `wp_id` (als tekst) van de categorie `opleidingen`, of "" als die niet in de lijst staat."""
    for wp_id, naam in lijsten()["categorieen"].items():
        if naam.lower() == STANDAARD_CATEGORIE:
            return str(wp_id)
    return ""


def uit_invoer(invoer):
    """De gekozen waarden uit een formulier (`request.form`) of een dict als tekst: lijsten voor categorieën
    en tags, één tekst voor locatie en organisator."""
    uit = {}
    for sleutel in KEUZES:
        if sleutel in MEERDERE:
            waarde = (
                invoer.getlist(sleutel) if hasattr(invoer, "getlist") else invoer.get(sleutel, [])
            )
            uit[sleutel] = [
                str(w).strip() for w in ([waarde] if isinstance(waarde, str) else waarde)
            ]
        else:
            uit[sleutel] = str(invoer.get(sleutel) or "").strip()
    return uit


def van(obj):
    """De opgeslagen keuzes van een (vaste) activiteit, in de vorm van `uit_invoer`."""
    return {
        sleutel: [str(i) for i in getattr(obj, sleutel)]
        if sleutel in MEERDERE
        else str(getattr(obj, sleutel) or "")
        for sleutel in KEUZES
    }


def _wp_id(tekst):
    if not re.fullmatch(r"[0-9]{1,19}", tekst) or not 1 <= int(tekst) <= MAX_WP_ID:
        raise ValueError
    return int(tekst)


def lees(invoer, oud, fouten):
    """De waarden voor de vier kolommen; een fout komt per veld in `fouten`.

    `oud` is de opgeslagen (vaste) activiteit of None: wat daar al staat, mag blijven ook als het niet meer in
    de lijst staat. Categorieën en tags komen gesorteerd en zonder dubbelen terug.
    """
    gekozen, lijst, waarden = uit_invoer(invoer), lijsten(), {}
    for sleutel in KEUZES:
        meer = sleutel in MEERDERE
        invoer_waarde = (
            gekozen[sleutel] if meer else ([gekozen[sleutel]] if gekozen[sleutel] else [])
        )
        try:
            ids = sorted({_wp_id(w) for w in invoer_waarde})
        except ValueError:
            fouten[sleutel] = "Kies uit de lijst."
            continue
        bewaard = set(getattr(oud, sleutel, None) or ()) if meer else {getattr(oud, sleutel, None)}
        if not set(ids) <= lijst[sleutel].keys() | bewaard:
            fouten[sleutel] = "Kies uit de lijst."
        waarden[sleutel] = ids if meer else (ids[0] if ids else None)
    return waarden


def als_tekst(obj):
    """`[(label, tekst)]` van de opgeslagen keuzes, voor een scherm dat ze niet wijzigt."""
    lijst = lijsten()

    def naam(sleutel, wp_id):
        return lijst[sleutel].get(wp_id, f"niet meer op de site (nr. {wp_id})")

    uit = []
    for sleutel in KEUZES:
        waarde = getattr(obj, sleutel)
        ids = waarde if sleutel in MEERDERE else ([waarde] if waarde else [])
        uit.append((LABELS[sleutel], ", ".join(naam(sleutel, i) for i in ids) or "Geen"))
    return uit
