"""Klaar voor de site (M4-06, #164, ADR-012, ADR-016): de opdrachten voor concepten in WordPress.

De beheerder kiest klare activiteiten: per activiteit komt één opdracht, bij een cursus of training één per les,
met een vast kenmerk uit `secrets`, en de status wordt concept. De container haalt de open opdrachten op en meldt
de uitkomst (`app/api/site.py`). Een tweede opdracht voor dezelfde activiteit of les bestaat niet: de unieke
sleutel van de tabel en het slot op de activiteitrij zorgen daarvoor, ook bij twee beheerders tegelijk.

Web schrijft alleen de kolommen die migratie 0020 toestaat; de ORM zet ongezette kolommen op NULL, dus een rij
komt er met een core-`insert` in. Elke functie die schrijft, commit zelf met haar logregel, zonder titel,
beschrijving of organisator.
"""

import secrets

from sqlalchemy import exists, func, insert, select

from app.domein import ideeen, log
from app.domein.activiteiten import vind
from app.domein.vaste_activiteiten import Geweigerd
from app.domein.vaste_gegevens import MAX_ID, Onbekend
from app.models import Activiteit, Leesverzoek, Opdracht, db
from app.planregels import lessen

MAX_KEUZE = 200  # activiteiten per keuze; het formulier toont er niet meer dan een paar tientallen
MAX_RIJEN = 500  # opdrachten op de pagina
REDENEN = {
    "site_onbereikbaar": "de site was niet bereikbaar",
    "site_geweigerd": "de site weigerde de inlog of het recht",
    "site_onleesbaar": "het antwoord van de site was onbruikbaar",
}


def _verwijzing(a, opdracht_id=None):
    return [f"activiteit:{a.id}"] + ([f"opdracht:{opdracht_id}"] if opdracht_id else [])


def _lessen(a):
    """De lessen van een activiteit als `(les, datum, einddatum)`: vier bij een cursus of training, anders één
    met les 0. Dezelfde regel en dezelfde lesdatums als de pagina van de activiteit (`app/planning.py`)."""
    if a.soort in ideeen.LESSOORTEN and a.variant:
        return [(n, d, d) for n, d in enumerate(lessen(a.datum, a.variant), 1)]
    return [(0, a.datum, a.einddatum)]


def _maak(a):
    """Maakt de opdrachten van een activiteit en geeft hun kenmerken; de aanroeper zet de status en logt."""
    rijen = [
        {
            "activiteit_id": a.id,
            "les": les,
            "kenmerk": secrets.token_hex(8),  # 16 tekens 0-9a-f
            "datum": datum,
            "einddatum": einddatum,
            "begin": a.begin,
            "eind": a.eind,
        }
        for les, datum, einddatum in _lessen(a)
    ]
    db.session.execute(insert(Opdracht).values(rijen))
    return [r["kenmerk"] for r in rijen]


def heeft_opdracht(activiteit_id):
    """Of er al een opdracht voor deze activiteit is: dan staat haar concept al of nog in WordPress."""
    return db.session.scalar(select(exists().where(Opdracht.activiteit_id == activiteit_id)))


def _open_opnieuw(activiteit_id):
    """Opent de afgesloten opdrachten van een activiteit die nog niet gepubliceerd zijn, met hetzelfde kenmerk.
    Een open opdracht blijft zoals ze is. Geeft het aantal."""
    gesloten = db.session.scalars(
        select(Opdracht)
        .where(
            Opdracht.activiteit_id == activiteit_id,
            Opdracht.uitkomst.is_not(None),
            Opdracht.gepubliceerd.is_(False),
        )
        .with_for_update()
    ).all()
    for o in gesloten:
        o.uitkomst = o.reden = None
        o.geopend_op = func.now()
    return len(gesloten)


def kies(actor, activiteit_ids):
    """Zet de gekozen klare activiteiten als concept klaar.

    Een activiteit zonder opdrachten krijgt er nieuwe; een die ze al heeft (ze stond op concept en is
    teruggezet op klaar) opent haar afgesloten opdrachten opnieuw met hetzelfde kenmerk, zonder die van een
    les die al op de site staat. Een activiteit die niet meer klaar is (bijvoorbeeld al concept) of niet
    meer bestaat, krijgt niets. Geeft de aantallen `activiteiten`, `opdrachten`, `heropend` en `overgeslagen`.
    """
    ids = sorted(set(activiteit_ids))
    aantallen = {"activiteiten": 0, "opdrachten": 0, "heropend": 0, "overgeslagen": 0}
    # Op volgorde van id vergrendeld: twee beheerders met dezelfde keuze wachten op elkaar en de tweede ziet
    # de status concept.
    gevonden = db.session.scalars(
        select(Activiteit)
        .where(Activiteit.id.in_(ids))
        .order_by(Activiteit.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    aantallen["overgeslagen"] = len(ids) - len(gevonden)
    for a in gevonden:
        if a.status != "klaar":
            aantallen["overgeslagen"] += 1
            continue
        if heeft_opdracht(a.id):
            gemaakt, heropend = 0, _open_opnieuw(a.id)
        else:
            gemaakt, heropend = len(_maak(a)), 0
        a.status = "concept"
        a.concept_sinds = func.now()
        log.schrijf(
            actor,
            "concept.klaargezet",
            _verwijzing(a),
            {
                "status": {"oud": "klaar", "nieuw": "concept"},
                "opdrachten": gemaakt,
                "heropend": heropend,
            },
        )
        aantallen["activiteiten"] += 1
        aantallen["opdrachten"] += gemaakt
        aantallen["heropend"] += heropend
    db.session.commit()
    return aantallen


def heropen(actor, opdracht_id):
    """Opent een mislukte of onzekere opdracht opnieuw, met hetzelfde kenmerk. `Onbekend` bij een onbekend id,
    `Geweigerd` bij een opdracht die open of gelukt is."""
    o = (
        db.session.get(Opdracht, opdracht_id, with_for_update=True, populate_existing=True)
        if 0 < opdracht_id <= MAX_ID
        else None
    )
    if o is None:
        raise Onbekend
    if o.uitkomst not in ("mislukt", "onzeker"):
        raise Geweigerd(
            "Deze opdracht is al open of gelukt. Alleen een mislukte of onzekere opdracht gaat opnieuw open."
        )
    gegevens = {"les": o.les, "uitkomst": {"oud": o.uitkomst, "nieuw": None}, "reden": o.reden}
    # Pas na het slot op de opdracht lezen: `terugzetten` kan er net tussendoor zijn geweest.
    a = db.session.get(Activiteit, o.activiteit_id, populate_existing=True)
    if a.status != "concept":
        raise Geweigerd(
            f"{a.naam} staat niet op concept. Kies haar eerst opnieuw op Klaar voor de site."
        )
    o.uitkomst = o.reden = None
    o.geopend_op = func.now()
    log.schrijf(actor, "concept.heropend", _verwijzing(a, o.id), gegevens)
    db.session.commit()
    return o


def terugzetten(actor, activiteit_id):
    """Zet een activiteit die op concept staat terug op klaar (Concept dat blijft liggen, ADR-012). De opdrachten
    blijven zoals ze zijn; opnieuw kiezen opent ze met hetzelfde kenmerk. `Geweigerd` als ze niet op concept staat
    of nog een open opdracht heeft."""
    a = vind(activiteit_id, vergrendel=True)
    if a.status != "concept":
        raise Geweigerd(f"{a.naam} staat niet op concept en kan niet terug op klaar.")
    # Slot op alle opdrachten (volgorde activiteit, opdracht, zoals `kies`): een gelijktijdige `heropen` zet
    # een opdracht open of wacht tot wij klaar zijn en ziet dan de status klaar.
    if None in db.session.scalars(
        select(Opdracht.uitkomst).where(Opdracht.activiteit_id == a.id).with_for_update()
    ):
        raise Geweigerd(
            f"{a.naam} heeft nog een open opdracht: de container pakt die op. Wacht op het resultaat."
        )
    a.status = "klaar"
    a.concept_sinds = None
    log.schrijf(
        actor,
        "concept.terug_op_klaar",
        _verwijzing(a),
        {"status": {"oud": "concept", "nieuw": "klaar"}},
    )
    db.session.commit()
    return a


def proef(actor, activiteit_id):
    """Het proefconcept (V6, `flask concepten proef`): één opdracht voor één klare activiteit die geen cursus of
    training is, ook met de knop uit. `Onbekend` of `Geweigerd` met de reden. Geeft het kenmerk."""
    a = vind(activiteit_id, vergrendel=True)
    if a.status != "klaar":
        raise Geweigerd(f"{a.naam} heeft niet de status klaar.")
    if a.soort in ideeen.LESSOORTEN:
        raise Geweigerd(f"{a.naam} is een cursus of training: het proefconcept is één activiteit.")
    if heeft_opdracht(a.id):
        raise Geweigerd(f"Voor {a.naam} bestaat al een opdracht.")
    (kenmerk,) = _maak(a)
    a.status = "concept"
    a.concept_sinds = func.now()
    log.schrijf(
        actor, "concept.proef", _verwijzing(a), {"status": {"oud": "klaar", "nieuw": "concept"}}
    )
    db.session.commit()
    return kenmerk


def vraag_lezen_aan(actor):
    """Vraagt een lezing van de site aan (V7): één rij in `leesverzoek`, die `GET /site/leesverzoek` ophaalt.
    Staat er al een verzoek, dan komt er geen tweede. Geeft of er een verzoek is bijgekomen."""
    if db.session.scalar(select(exists().select_from(Leesverzoek))):
        return False
    db.session.execute(insert(Leesverzoek).values({}))
    log.schrijf(actor, "site.lezen_aangevraagd", [])
    db.session.commit()
    return True


# Lezen voor de pagina


def _rijen(zoek):
    return db.session.execute(zoek).all()


def klare_activiteiten():
    """De activiteiten met status klaar, op datum, met het aantal opdrachten dat erbij komt (vier bij een
    cursus of training) en of ze al opdrachten hebben (teruggezet vanuit concept)."""
    rijen = _rijen(
        select(
            Activiteit.id, Activiteit.naam, Activiteit.soort, Activiteit.datum, Activiteit.variant
        )
        .where(Activiteit.status == "klaar")
        .order_by(Activiteit.datum, Activiteit.id)
        .limit(MAX_RIJEN)
    )
    heeft = set(
        db.session.scalars(
            select(Opdracht.activiteit_id).where(Opdracht.activiteit_id.in_([r.id for r in rijen]))
        )
    )
    return [
        {
            "id": r.id,
            "naam": r.naam,
            "datum": r.datum,
            "opdrachten": 4 if r.soort in ideeen.LESSOORTEN and r.variant else 1,
            "opnieuw": r.id in heeft,
        }
        for r in rijen
    ]


def status_tekst(o):
    """Wat er met een opdracht is, voor de pagina."""
    if o.gepubliceerd:
        return "Gepubliceerd op de site"
    if o.uitkomst is None:
        return "Open, de container pakt haar op"
    if o.uitkomst == "gelukt":
        return "Concept staat in WordPress"
    soort = "Mislukt" if o.uitkomst == "mislukt" else "Onzeker"
    return f"{soort}: {REDENEN[o.reden]}"


def opdrachten():
    """De opdrachten van activiteiten die op concept staan, op datum en les."""
    return _rijen(
        select(
            Opdracht.id,
            Opdracht.les,
            Opdracht.kenmerk,
            Opdracht.uitkomst,
            Opdracht.reden,
            Opdracht.gepubliceerd,
            Opdracht.datum,
            Activiteit.id.label("activiteit_id"),
            Activiteit.naam,
        )
        .join(Activiteit, Activiteit.id == Opdracht.activiteit_id)
        .where(Activiteit.status == "concept")
        .order_by(Opdracht.datum, Opdracht.activiteit_id, Opdracht.les)
        .limit(MAX_RIJEN)
    )
