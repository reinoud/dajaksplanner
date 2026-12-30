"""De routes voor het lezen van dajaks.nl (ADR-012, M4-02): het leesverzoek en de lezing zelf.

Staat buiten `app/domein`, zoals `bronnen.py`: de lezing schrijft geen logregel per rij (ADR-006, besluit van de
regie); wat ze verandert, staat als aantallen in `taakrun`. Alles komt van buiten en is niet te vertrouwen:
de vorm, de lengtes en de datums worden gecontroleerd. Een activiteit met een ongeldige vorm telt als ongeldig
en de rest gaat door; een ongeldige vorm van het geheel of van een keuzelijst geeft 422. `planner_api` leest
en schrijft alleen de kolommen uit migratie 0018 en 0019.
"""

import re
from datetime import datetime

from flask import abort
from sqlalchemy import delete, select, text, update
from sqlalchemy.dialects.postgresql import insert

from app.api import bp, token_vereist
from app.api.bronnen import MAX_BRON_ID, MAX_NAAM, _datum, _json, _taakrun
from app.domein import ideeen
from app.domein.vaste_gegevens import JAAR_TOT, JAAR_VAN
from app.models import Activiteit, Keuze, Leesverzoek, db

TAAK = "lezen_wordpress"
# Tijdelijk, tot foundation het getal in ADR-012 vastlegt (F3): zoveel activiteiten met een beschrijving van 2000
# tekens, een titel van 100 en een link van 500 tekens, alle als \uXXXX geschreven (de ergste vorm van
# `json.dumps`), passen onder 2 MiB. Met gewone letters passen er 726 (gemeten in M4-02). Een body boven 2 MiB
# geeft 413, ook als hij minder activiteiten heeft.
MAX_ACTIVITEITEN = 131
MAX_KEUZES = 1000  # per keuzelijst; een insert met meer rijen kan de grens van de database halen
SLEUTEL_LEZEN = 3  # advisory lock; 1 is de opschoning en 2 de ideeën (app/taken.py)
CLUBTOCHTEN = "clubtochten"
TIJDSTIP = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2})")
LIJSTEN = {  # sleutel in de aanroep: soort in `keuze`
    "categorieen": "categorie",
    "tags": "tag",
    "locaties": "locatie",
    "organisatoren": "organisator",
}
VELDEN = frozenset(
    ("wp_id", "titel", "niveau", "start", "eind", "hele_dag")
    + ("beschrijving", "locatie", "organisator", "categorieen", "tags", "link")
)


def _wp_id(waarde):
    """Een id van WordPress: een geheel getal van 1 tot en met 2^63 - 1 (geen bool, geen tekst)."""
    return type(waarde) is int and 1 <= waarde <= MAX_BRON_ID


def _tekst(waarde, laag, hoog, meerregelig=False):
    """De platte tekst, gestript, of None. Een besturingsteken of een losse surrogaat (niet te bewaren) valt af."""
    if not isinstance(waarde, str):
        return None
    waarde = waarde.strip()
    if not laag <= len(waarde) <= hoog:
        return None
    if not all(c.isprintable() or (meerregelig and c in "\r\n\t") for c in waarde):
        return None
    return waarde


def _tijdstip(waarde):
    """Een tijdstip `JJJJ-MM-DDTHH:MM` in de jaren van het webformulier, of None.

    `fromisoformat` laat ook `24:00` toe; dit niet. Een jaar bij 1 of 9999 geeft elders een 500 in de datumrekening.
    """
    gelezen = TIJDSTIP.fullmatch(waarde) if isinstance(waarde, str) else None
    try:
        tijdstip = datetime(*map(int, gelezen.groups())) if gelezen else None
    except ValueError:
        return None
    return tijdstip if tijdstip and JAAR_VAN <= tijdstip.year <= JAAR_TOT else None


def _keuzelijsten(waarde):
    """De rijen voor `keuze`, of None bij een ongeldige vorm."""
    if not isinstance(waarde, dict) or set(waarde) != set(LIJSTEN):
        return None
    rijen = []
    for sleutel, soort in LIJSTEN.items():
        lijst = waarde[sleutel]
        if not isinstance(lijst, list) or len(lijst) > MAX_KEUZES:
            return None
        ids = set()
        for rij in lijst:
            if (
                not isinstance(rij, dict)
                or set(rij) != {"wp_id", "naam"}
                or not _wp_id(rij["wp_id"])
            ):
                return None
            naam = _tekst(rij["naam"], 1, MAX_NAAM)
            if naam is None or rij["wp_id"] in ids:
                return None
            ids.add(rij["wp_id"])
            rijen.append({"soort": soort, "wp_id": rij["wp_id"], "naam": naam})
    return rijen


def _activiteit(rij, categorieen):
    """De waarden voor `activiteit` van een geldige rij, anders None.

    `categorieen` is `{wp_id: naam}` uit de keuzelijst van dezelfde aanroep. Alleen de categorie `clubtochten`
    (in kleine letters) maakt de activiteit wekelijks (ADR-012). Categorieën, tags, locatie en organisator
    worden bewaard als `wp_id` (categorieën en tags gesorteerd en zonder dubbelen), ook als het id niet in de
    keuzelijsten staat: het formulier toont zo'n id als "niet meer op de site" (M4-04). De link wordt gecontroleerd
    en niet bewaard.
    """
    if not isinstance(rij, dict) or set(rij) != VELDEN:
        return None
    titel = _tekst(rij["titel"], 1, MAX_NAAM)
    beschrijving = _tekst(rij["beschrijving"], 0, 2000, meerregelig=True)
    start, eind = _tijdstip(rij["start"]), _tijdstip(rij["eind"])
    niveau, hele_dag = rij["niveau"], rij["hele_dag"]
    if (
        None in (titel, beschrijving, start, eind)
        or eind < start
        or type(niveau) is not int
        or not 0 <= niveau <= 3
        or type(hele_dag) is not bool
    ):
        return None
    if not all(rij[k] is None or _wp_id(rij[k]) for k in ("locatie", "organisator")):
        return None
    if not all(
        isinstance(rij[k], list) and all(map(_wp_id, rij[k])) for k in ("categorieen", "tags")
    ):
        return None
    link = rij[
        "link"
    ]  # shortcut: null is toegestaan voor een activiteit zonder link; het contract zwijgt hierover
    if link is not None and (_tekst(link, 8, 500) != link or not link.startswith("https://")):
        return None
    namen = {categorieen.get(c, "").lower() for c in rij["categorieen"]}
    return {
        "naam": titel,
        "datum": start.date(),
        "einddatum": eind.date(),
        "begin": None if hele_dag else start.time(),
        "eind": None if hele_dag else eind.time(),
        "beschrijving": beschrijving,
        "niveau": niveau,
        "wekelijks": namen == {CLUBTOCHTEN},
        "categorieen": sorted(set(rij["categorieen"])),
        "tags": sorted(set(rij["tags"])),
        "locatie": rij["locatie"],
        "organisator": rij["organisator"],
    }


@bp.get("/site/leesverzoek")
@token_vereist("site:importeren")
def leesverzoek():
    """Haalt het leesverzoek van een beheerder op en verwijdert het: `{"aangevraagd": true}` of `false`."""
    opgehaald = db.session.execute(delete(Leesverzoek).returning(Leesverzoek.id)).all()
    db.session.commit()
    return {"aangevraagd": bool(opgehaald)}


@bp.put("/site/activiteiten")
@token_vereist("site:importeren")
def activiteiten_lezen():
    """Neemt de gepubliceerde evenementen van dajaks.nl over in het venster `van` tot en met `tot`.

    WordPress is leidend: een bekend `wp_id` wordt bijgewerkt (en een concept wordt `op_de_site`), een onbekend
    `wp_id` wordt een nieuwe activiteit met soort `overig` en een lege commissie. Een bekende activiteit in het
    venster die de site niet meer geeft, krijgt `van_site_weg_op`. Ontvangt de API minder dan de helft van de
    bekende activiteiten, dan verandert er niets: 409 en een mislukte run met reden `veiligheidsgrens`. De vier
    keuzelijsten worden in dezelfde transactie vervangen. Eén lezing tegelijk: een tweede geeft 409.
    """
    invoer = _json()
    if not isinstance(invoer, dict) or set(invoer) != {
        "van",
        "tot",
        "activiteiten",
        "keuzelijsten",
    }:
        abort(422)
    van, tot, lijst = _datum(invoer["van"]), _datum(invoer["tot"]), invoer["activiteiten"]
    keuzes = _keuzelijsten(invoer["keuzelijsten"])
    if (
        not van
        or not tot
        or van > tot
        or not isinstance(lijst, list)
        or len(lijst) > MAX_ACTIVITEITEN
        or keuzes is None
    ):
        abort(422)

    categorieen = {k["wp_id"]: k["naam"] for k in keuzes if k["soort"] == "categorie"}
    geldig, gezien = {}, set()  # `gezien`: elk geldig wp_id, ook van een ongeldige activiteit
    for rij in lijst:
        wp_id = rij.get("wp_id") if isinstance(rij, dict) else None
        if not _wp_id(wp_id) or wp_id in gezien:  # een tweede met hetzelfde wp_id is ongeldig
            continue
        gezien.add(wp_id)
        waarden = _activiteit(rij, categorieen)
        # buiten het venster komt ze nooit meer in de vergelijking en de opschoning (ADR-006): ongeldig
        if waarden is not None and van <= waarden["datum"] <= tot:
            geldig[wp_id] = waarden

    if not db.session.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": SLEUTEL_LEZEN}):
        abort(409)
    bekend = set(
        db.session.scalars(
            select(Activiteit.wp_id).where(
                Activiteit.wp_id.is_not(None),
                Activiteit.van_site_weg_op.is_(None),
                Activiteit.datum >= van,
                Activiteit.datum <= tot,
            )
        )
    )
    if bekend and 2 * len(bekend & gezien) < len(bekend):
        _taakrun(TAAK, "mislukt", foutmelding="veiligheidsgrens")
        db.session.commit()
        abort(409)

    tellers = {
        "ontvangen": len(lijst),
        "nieuw": 0,
        "bijgewerkt": 0,
        "gepubliceerd": 0,
        "verdwenen": 0,
        "ongeldig": len(lijst) - len(geldig),
    }
    db.session.execute(delete(Keuze))
    if keuzes:
        db.session.execute(insert(Keuze).values(keuzes))

    oud = {r.wp_id: r for r in db.session.execute(_bestaande(geldig))}
    nieuw = []
    for wp_id, w in geldig.items():
        r = oud.get(wp_id)
        if r is None:
            nieuw.append(
                {
                    **w,
                    "wp_id": wp_id,
                    "jaar": w["datum"].year,
                    "commissie": "",
                    "soort": "overig",
                    "status": "op_de_site",
                }
            )
        elif r.status != "op_de_site" or r.van_site_weg_op or any(getattr(r, k) != w[k] for k in w):
            db.session.execute(
                update(Activiteit)
                .where(Activiteit.id == r.id)
                .values(**w, status="op_de_site", van_site_weg_op=None)
            )
            tellers["bijgewerkt"] += 1
            if r.status == "concept":
                tellers["gepubliceerd"] += 1
    if nieuw:
        tellers["nieuw"] = len(
            db.session.execute(
                insert(Activiteit)
                .values(nieuw)
                .on_conflict_do_nothing(index_elements=["wp_id"])
                .returning(Activiteit.wp_id)
            ).all()
        )
    weg = bekend - gezien
    if weg:
        vandaag = ideeen.vandaag()
        tellers["verdwenen"] = len(
            db.session.execute(
                update(Activiteit)
                .where(Activiteit.wp_id.in_(weg), Activiteit.van_site_weg_op.is_(None))
                .values(van_site_weg_op=vandaag)
                .returning(Activiteit.wp_id)
            ).all()
        )

    _taakrun(TAAK, "geslaagd", tellers)
    db.session.commit()
    return tellers


def _bestaande(geldig):
    """De rijen van `activiteit` met een van deze `wp_id`, met wat de vergelijking nodig heeft."""
    return select(
        Activiteit.id,
        Activiteit.wp_id,
        Activiteit.status,
        Activiteit.naam,
        Activiteit.datum,
        Activiteit.einddatum,
        Activiteit.begin,
        Activiteit.eind,
        Activiteit.beschrijving,
        Activiteit.niveau,
        Activiteit.wekelijks,
        Activiteit.van_site_weg_op,
        Activiteit.categorieen,
        Activiteit.tags,
        Activiteit.locatie,
        Activiteit.organisator,
    ).where(Activiteit.wp_id.in_(list(geldig)))
