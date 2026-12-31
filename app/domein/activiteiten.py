"""Activiteiten in de kalender (M2-08, ADR-016, ADR-006): een eigen activiteit toevoegen, een idee
met de hand wijzigen, op klaar zetten en terug, verwijderen, en een idee voor dit jaar laten vallen en
terughalen (M3-07).

Elke functie die schrijft, commit zelf met haar logregel (acties als letterlijke tekst, zie
tests/test_log.py). Alleen een activiteit met status `idee` is te wijzigen; `klaar` is alleen te lezen.
Elke wijziging met de hand aan een idee van een vaste activiteit zet `eigen_datum`, ook als de datum
gelijk blijft: `app.domein.ideeen` laat zo'n idee dan staan. De fouten van het formulier staan per
veld in `Ongeldig`.
"""

import re
from datetime import timedelta

from sqlalchemy import any_, exists, select

from app.domein import accounts, ideeen, keuzes, log, verzetten
from app.domein.kalender import STATUSSEN
from app.domein.vaste_activiteiten import (
    MAX_DAGEN,
    NIVEAUS,
    SOORTEN,
    VARIANT_LABELS,
    WEEKDAGEN,
    Geweigerd,
    Veld,
    _keuze,
    _niveau,
    _tekst,
)
from app.domein.vaste_gegevens import MAX_ID, Onbekend, Ongeldig, _datum, _json, _tijd
from app.domein.waarschuwingen import van_plan
from app.models import Activiteit, Logregel, Opdracht, db
from app.planregels import CURSUSTIJDEN, VARIANTEN, Plan

LESSOORTEN = ideeen.LESSOORTEN
VELDEN = (
    Veld("naam", "Naam", "text", verplicht=True),
    Veld("commissie", "Commissie", "text", verplicht=True),
    Veld("soort", "Soort", "select", SOORTEN, verplicht=True),
    Veld("datum", "Datum", "date", verplicht=True,
         hulp="Bij een cursus of training: de datum van de eerste les, op de weekdag van de variant."),
    Veld("einddatum", "Tot en met", "date",
         hulp="Alleen bij een activiteit van meer dagen; laat leeg voor één dag."),
    Veld("begin", "Begintijd", "time", hulp="Laat begin en eind leeg voor een hele dag."),
    Veld("eind", "Eindtijd", "time", hulp="Bij meer dagen: de tijd op de laatste dag."),
    Veld("variant", "Variant van de cursus", "select", VARIANT_LABELS,
         hulp="Alleen bij een cursus; de tijden volgen de variant. Een training is altijd op zaterdag."),
    Veld("niveau", "Niveau", "select", NIVEAUS, hulp="Het aantal kano-tekens op de site; 0 is geen teken."),
    Veld("beschrijving", "Beschrijving", "textarea"),
)  # fmt: skip
# De kolommen die in het log staan; de keuzes voor WordPress staan er niet in `VELDEN` maar wel in het log.
LOG_KOLOMMEN = (*(v.naam for v in VELDEN), *keuzes.KEUZES)


def lees(invoer, oud=None):
    """De waarden voor `Activiteit`, of `Ongeldig` met een uitleg per veld.

    `oud` is de opgeslagen activiteit bij een wijziging: haar keuzes voor WordPress mogen blijven staan.
    """
    fouten = {}

    def veld(naam, functie, *args):
        try:
            return functie(invoer.get(naam, "").strip(), *args)
        except ValueError as fout:
            fouten[naam] = str(fout)

    waarden = {
        "naam": veld("naam", _tekst, 100, True),
        "commissie": veld("commissie", _tekst, 100, True),
        "soort": veld("soort", _keuze, SOORTEN),
        "datum": veld("datum", _datum),
        "beschrijving": veld("beschrijving", _tekst, 2000, False, True),
        "niveau": veld("niveau", _niveau),
        "variant": None,
        "begin": None,
        "eind": None,
        **keuzes.lees(invoer, oud, fouten),
    }
    datum = waarden["datum"]
    einddatum = datum
    if invoer.get("einddatum", "").strip():
        einddatum = veld("einddatum", _datum)
    les = waarden["soort"] in LESSOORTEN
    if les:
        waarden["variant"] = (
            "zaterdag" if waarden["soort"] == "training" else veld("variant", _keuze, VARIANTEN)
        )
        if einddatum not in (datum, None):
            fouten["einddatum"] = "Een cursus of training begint op één datum: laat dit veld leeg."
        einddatum = datum
        variant = waarden["variant"]
        if datum and variant and datum.weekday() != VARIANTEN[variant]:
            fouten["datum"] = (
                f"Deze datum is een {WEEKDAGEN[str(datum.weekday())]}; de variant {variant} "
                f"begint op een {WEEKDAGEN[str(VARIANTEN[variant])]}."
            )
    if datum and einddatum:
        if einddatum < datum:
            fouten["einddatum"] = "De einddatum ligt voor de datum."
        elif einddatum - datum >= timedelta(days=MAX_DAGEN):
            fouten["einddatum"] = f"Een activiteit duurt hooguit {MAX_DAGEN} dagen."
    waarden["einddatum"] = einddatum

    if les and waarden["soort"] != "training" and waarden["variant"]:
        waarden["begin"], waarden["eind"] = CURSUSTIJDEN[waarden["variant"]]
    else:
        begin, eind = invoer.get("begin", "").strip(), invoer.get("eind", "").strip()
        if bool(begin) != bool(eind):
            fouten["eind" if begin else "begin"] = "Vul begin en eind in, of laat beide leeg."
        elif begin:
            waarden["begin"], waarden["eind"] = veld("begin", _tijd), veld("eind", _tijd)
            if (
                waarden["begin"]
                and waarden["eind"]
                and einddatum == datum
                and waarden["begin"] >= waarden["eind"]
            ):
                fouten["eind"] = "Het eind ligt niet na het begin."
    if fouten:
        raise Ongeldig(fouten)
    return waarden


# Lezen


def vind(activiteit_id, vergrendel=False):
    """De activiteit met dit id, of `Onbekend`; met `vergrendel` tot de commit."""
    a = (
        db.session.get(Activiteit, activiteit_id, with_for_update=vergrendel)
        if 0 < activiteit_id <= MAX_ID
        else None
    )
    if a is None:
        raise Onbekend
    return a


def waarschuwingen_bij(invoer):
    """De waarschuwingen van wat het formulier nu toont, zoals ze na het opslaan zouden zijn (M3-08).

    Leeg zolang de invoer niet compleet of niet te plannen is: dan meldt het formulier de fout pas bij het
    verzenden. `ValueError` bij een waarde die geen keuze, datum, tijd of id is: de route antwoordt 422.
    """
    for naam, lees_waarde, opties in (
        ("soort", _keuze, SOORTEN), ("variant", _keuze, VARIANTEN),
        ("datum", _datum, None), ("einddatum", _datum, None),
        ("begin", _tijd, None), ("eind", _tijd, None),
    ):  # fmt: skip
        waarde = invoer.get(naam, "").strip()
        if waarde:
            lees_waarde(waarde, *([opties] if opties else []))
    activiteit_id = invoer.get("id", "").strip()
    if activiteit_id and not (
        re.fullmatch("[0-9]{1,10}", activiteit_id) and 0 < int(activiteit_id) <= MAX_ID
    ):
        raise ValueError("Onbekend id.")
    try:
        w = lees({**invoer, "naam": "-", "commissie": "-"})
    except Ongeldig:
        return []
    plan = Plan(int(activiteit_id) if activiteit_id else None, "", w["soort"], w["datum"],
                w["einddatum"], w["begin"], w["eind"], w["variant"])  # fmt: skip
    return van_plan(plan)


def invoer_van(a):
    """De formulierwaarden van een opgeslagen activiteit."""
    uit = {}
    for v in VELDEN:
        waarde = getattr(a, v.naam)
        if waarde is None or (v.naam == "einddatum" and waarde == a.datum):  # leeg is één dag
            uit[v.naam] = ""
        elif v.type == "time":
            uit[v.naam] = waarde.strftime("%H:%M")
        elif v.type == "date":
            uit[v.naam] = waarde.isoformat()
        else:
            uit[v.naam] = str(waarde)
    return uit | keuzes.van(a)


def is_eigen(a):
    """Een activiteit zonder vaste activiteit: de bewerker voegde haar zelf toe."""
    return a.vaste_activiteit_id is None


def verwijzing(a):
    return [f"activiteit:{a.id}"]


def log_van(a, limiet=50):
    """De nieuwste logregels over deze activiteit, op verwijzing."""
    return db.session.scalars(
        select(Logregel)
        .where(any_(Logregel.verwijzingen) == f"activiteit:{a.id}")
        .order_by(Logregel.tijdstip.desc(), Logregel.id.desc())
        .limit(limiet)
    ).all()


# Schrijven


def _alleen_idee(a, wat):
    """`Geweigerd` als de activiteit niet de status idee heeft; `wat` is de handeling in de uitleg."""
    if a.status == "idee":
        _niet_dit_jaar(a, wat)
        return
    status = STATUSSEN[a.status].lower()
    if a.status == "klaar":
        raise Geweigerd(
            f"{a.naam} heeft de status {status} en is alleen te lezen. "
            f"Zet haar eerst terug naar idee om {wat}."
        )
    raise Geweigerd(f"{a.naam} heeft de status {status} en is alleen te lezen: de site is leidend.")


def _niet_dit_jaar(a, wat):
    """`Geweigerd` als het idee dit jaar niet staat: dan is er eerst toch plannen nodig."""
    if a.niet_dit_jaar_op:
        raise Geweigerd(f"{a.naam} staat op dit jaar niet. Kies eerst Toch plannen om {wat}.")


def toevoegen(actor, invoer):
    """Slaat een eigen activiteit op, met status idee. Geeft de rij."""
    waarden = lees(invoer)
    a = Activiteit(**waarden, jaar=waarden["datum"].year, status="idee", vaste_activiteit_id=None)
    db.session.add(a)
    db.session.flush()
    gegevens = {
        n: {"oud": None, "nieuw": _json(w)} for n, w in waarden.items() if w not in (None, [])
    }
    log.schrijf(actor, "activiteit.toegevoegd", verwijzing(a), gegevens)
    db.session.commit()
    return a


def wijzigen(actor, activiteit_id, invoer, meeschuiven=False):
    """Wijzigt een idee met de hand. Bij een idee van een vaste activiteit komt `eigen_datum` aan.

    Met `meeschuiven` schuiven de ideeën die via `relatief` afhangen evenveel dagen mee, in dezelfde
    transactie (`verzetten.schuif_mee`). Geeft de rij en de verschuivingen.
    """
    ideeen.slot()
    a = vind(activiteit_id, vergrendel=True)
    _alleen_idee(a, "haar te wijzigen")
    waarden = lees(invoer, a)
    oude_datum = a.datum
    gegevens = {
        n: {"oud": _json(getattr(a, n)), "nieuw": _json(w)}
        for n, w in waarden.items()
        if getattr(a, n) != w
    }
    for n in gegevens:
        setattr(a, n, waarden[n])
    if is_eigen(a):
        a.jaar = (
            a.datum.year
        )  # bij een idee van een vaste activiteit blijft het jaar van de sleutel
    elif not a.eigen_datum:
        a.eigen_datum = True
        gegevens["eigen_datum"] = {"oud": False, "nieuw": True}
    if gegevens:
        log.schrijf(actor, "activiteit.gewijzigd", verwijzing(a), gegevens)
    verschoven = (
        verzetten.schuif_mee(actor, a, oude_datum) if meeschuiven and a.datum != oude_datum else []
    )
    db.session.commit()
    return a, verschoven


def meeschuivers_bij(a, datum):
    """Wat meeschuift als het idee `a` naar `datum` (tekst uit het formulier) gaat; leeg als de datum
    ongeldig of gelijk is of `a` geen idee is. De route vraagt dan eerst om een keuze."""
    try:
        nieuw = _datum(datum.strip())
    except ValueError:
        return []
    if a.status != "idee" or nieuw == a.datum:
        return []
    return verzetten.meeschuivers(a, nieuw)


def andere_datum(activiteit_id):
    """De voorstellen voor een andere datum van een idee: `(activiteit, [(Voorstel, [Verschuiving])])`."""
    a = vind(activiteit_id)
    _alleen_idee(a, "een andere datum te kiezen")
    return a, verzetten.voorstellen_voor(a)


def verzet(actor, activiteit_id, datum, meeschuiven=False):
    """Zet een idee op `datum` (tekst uit een voorstel); de rest van het formulier blijft gelijk.
    Een activiteit van meer dagen schuift in zijn geheel. Verder als `wijzigen`."""
    ideeen.slot()  # het formulier komt uit de stand na het slot
    invoer = invoer_van(vind(activiteit_id))
    try:
        eerst, laatst = _datum(datum), _datum(invoer["einddatum"] or invoer["datum"])
        oud = _datum(invoer["datum"])
        invoer["einddatum"] = (eerst + (laatst - oud)).isoformat() if laatst > oud else ""
    except ValueError:
        pass  # `lees` meldt de fout bij het veld
    return wijzigen(actor, activiteit_id, {**invoer, "datum": datum}, meeschuiven)


def zet_status(actor, activiteit_id, nieuw):
    """Zet een idee op klaar of een activiteit die klaar is terug op idee."""
    ideeen.slot()
    a = vind(activiteit_id, vergrendel=True)
    if nieuw == "klaar":
        _niet_dit_jaar(a, "haar op klaar te zetten")
    if (a.status, nieuw) not in {("idee", "klaar"), ("klaar", "idee")}:
        raise Geweigerd(
            f"{a.naam} heeft de status {STATUSSEN[a.status].lower()}: "
            f"die kan niet naar {STATUSSEN.get(nieuw, nieuw).lower()}."
        )
    if nieuw == "idee" and db.session.scalar(
        select(exists().where(Opdracht.activiteit_id == a.id))
    ):
        # Een concept in WordPress hoort bij haar opdracht; wijzigen zou het kenmerk en de datums laten verschillen.
        raise Geweigerd(
            f"Voor {a.naam} staat al een concept in WordPress of een opdracht daarvoor. "
            "Ze blijft klaar; WordPress is leidend."
        )
    log.schrijf(
        actor,
        "activiteit.status_gewijzigd",
        verwijzing(a),
        {"status": {"oud": a.status, "nieuw": nieuw}},
    )
    a.status = nieuw
    db.session.commit()


def verwijderen(actor, activiteit_id):
    """Verwijdert een eigen activiteit met status idee; een idee van een vaste activiteit kan niet weg."""
    a = vind(activiteit_id, vergrendel=True)
    _alleen_idee(a, "haar te verwijderen")
    if not is_eigen(a):
        raise Geweigerd(
            f"{a.naam} is een idee van een vaste activiteit en kan niet weg: de planner stelt haar elk "
            "jaar voor. Wijzig of verwijder de vaste activiteit als ze niet terugkomt."
        )
    gegevens = {
        n: {"oud": _json(getattr(a, n)), "nieuw": None}
        for n in LOG_KOLOMMEN
        if getattr(a, n) not in (None, "", [])
    }
    log.schrijf(actor, "activiteit.verwijderd", verwijzing(a), gegevens)
    db.session.delete(a)
    db.session.commit()


def dit_jaar_niet(actor, activiteit_id, reden):
    """Laat het idee van een vaste activiteit voor dit jaar vallen: weg uit de kalender, met wie, wanneer
    en een eventuele reden (hooguit 200 tekens) in de kolommen `niet_dit_jaar_*`. Een eigen activiteit
    kan weg met verwijderen. Het idee houdt zijn sleutel, dus de taak `ideeen` zet er geen tweede naast."""
    ideeen.slot()
    a = vind(activiteit_id, vergrendel=True)
    _alleen_idee(a, "haar te wijzigen")
    if is_eigen(a):
        raise Geweigerd(f"{a.naam} is een eigen activiteit: verwijder haar als ze niet doorgaat.")
    try:
        reden = _tekst(reden, 200, False)
    except ValueError as fout:
        raise Ongeldig({"reden": f"De reden is niet bruikbaar: {fout}"}) from None
    a.niet_dit_jaar_op = accounts.nu()
    a.niet_dit_jaar_door = actor.id
    a.niet_dit_jaar_reden = reden or None
    log.schrijf(actor, "activiteit.dit_jaar_niet", verwijzing(a), {"reden": reden})
    db.session.commit()
    return a


def toch_plannen(actor, activiteit_id):
    """Haalt een idee dat dit jaar niet staat terug: op de oude datum als die nog vrij is, anders op het
    eerste voorstel van M3-06 (dan telt het als wijziging met de hand). Zonder voorstel is er `Geweigerd`
    en verandert er niets. Geeft de rij."""
    ideeen.slot()
    a = vind(activiteit_id, vergrendel=True)
    if a.status != "idee" or not a.niet_dit_jaar_op:
        raise Geweigerd(f"{a.naam} staat niet op dit jaar niet.")
    datum = verzetten.datum_voor_terugkeer(a)
    if datum is None:
        raise Geweigerd(
            "Er is geen datum binnen zes weken zonder vakantie, lang weekend of waarschuwing: "
            f"{a.naam} blijft op dit jaar niet."
        )
    gegevens = {"niet_dit_jaar": {"oud": True, "nieuw": False}}
    if datum != a.datum:
        lengte = a.einddatum - a.datum
        gegevens |= {
            "datum": {"oud": _json(a.datum), "nieuw": _json(datum)},
            "einddatum": {"oud": _json(a.einddatum), "nieuw": _json(datum + lengte)},
        }
        a.datum, a.einddatum = datum, datum + lengte
        if not a.eigen_datum:
            a.eigen_datum = True
            gegevens["eigen_datum"] = {"oud": False, "nieuw": True}
    a.niet_dit_jaar_op = a.niet_dit_jaar_door = a.niet_dit_jaar_reden = None
    log.schrijf(actor, "activiteit.toch_gepland", verwijzing(a), gegevens)
    db.session.commit()
    return a
