"""Een idee op een andere datum (M3-06, ADR-016): voorstellen en het meeschuiven van wat via `relatief` afhangt.

Dit module leest de planning en schrijft alleen in `schuif_mee`; de aanroeper (`activiteiten.wijzigen`)
commit in dezelfde transactie als de wijziging van het idee zelf.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select

from app.domein import ideeen, log
from app.domein.vaste_gegevens import _json
from app.domein.waarschuwingen import laad_context, plan_van
from app.models import Activiteit, VasteActiviteit, db
from app.planregels import AANTAL_LESSEN, LESSOORTEN, VENSTER_DAGEN, lessen, voorstellen, vrij

# Open punt A (ADR-016 v1.12.0): of het vinkje "meeschuiven" standaard aan staat. Eén plek; nu uit.
MEESCHUIVEN_STANDAARD = False


@dataclass(frozen=True)
class Verschuiving:
    """Een idee dat meeschuift en waar het naartoe gaat."""

    idee: Activiteit
    datum: date
    einddatum: date


def _verschoven(idee, dagen):
    datum = idee.datum + timedelta(dagen)
    # Open punt B (ADR-016 v1.12.0): een cursus of training begint daarna op de eerstvolgende dag van de variant.
    if idee.soort in LESSOORTEN and idee.variant:
        datum = lessen(datum, idee.variant)[0]
    return datum, datum + (idee.einddatum - idee.datum)


def afhankelijke_ideeen(a, vergrendel=False):
    """De ideeën die met `a` mee kunnen schuiven (ADR-016, "Meeschuiven bij `relatief`").

    Alleen bij het idee van een vaste activiteit met volgnummer 1. Van elke vaste activiteit die direct of
    via `relatief` van de vaste activiteit van `a` afhangt, met hetzelfde jaar, status idee, zonder eigen
    datum en met een datum vanaf vandaag.
    """
    if a.vaste_activiteit_id is None or a.volgnummer != 1:
        return []
    ids = ideeen.afhankelijk(
        {a.vaste_activiteit_id}, {v.id: v for v in db.session.scalars(select(VasteActiviteit))}
    ) - {a.vaste_activiteit_id}
    zoek = (
        select(Activiteit)
        .where(
            Activiteit.vaste_activiteit_id.in_(ids),
            Activiteit.jaar == a.jaar,
            Activiteit.status == "idee",
            Activiteit.eigen_datum.is_(False),
            Activiteit.niet_dit_jaar_op.is_(None),
            Activiteit.datum >= ideeen.vandaag(),
        )
        .order_by(Activiteit.datum, Activiteit.id)
    )
    return list(db.session.scalars(zoek.with_for_update() if vergrendel else zoek))


def meeschuivers(a, nieuwe_datum):
    """Wat er meeschuift als `a` naar `nieuwe_datum` gaat, voor de voorvertoning; een idee dat op zijn plek blijft telt niet."""
    dagen = (nieuwe_datum - a.datum).days
    uit = [Verschuiving(i, *_verschoven(i, dagen)) for i in afhankelijke_ideeen(a)]
    return [v for v in uit if v.datum != v.idee.datum]


def schuif_mee(actor, a, oude_datum):
    """Schuift de afhankelijke ideeën evenveel dagen als `a` verschoof (van `oude_datum` naar `a.datum`).

    Elk idee wordt beschermd (`eigen_datum`) en krijgt een logregel `activiteit.meegeschoven`. Geeft de
    verschuivingen. De aanroeper commit.
    """
    dagen = (a.datum - oude_datum).days
    uit = []
    for idee in afhankelijke_ideeen(a, vergrendel=True):
        datum, einddatum = _verschoven(idee, dagen)
        if datum == idee.datum:
            continue
        log.schrijf(
            actor,
            "activiteit.meegeschoven",
            [f"activiteit:{idee.id}", f"activiteit:{a.id}"],
            {
                "datum": {"oud": _json(idee.datum), "nieuw": _json(datum)},
                "einddatum": {"oud": _json(idee.einddatum), "nieuw": _json(einddatum)},
                "eigen_datum": {"oud": False, "nieuw": True},
            },
        )
        uit.append(Verschuiving(idee, datum, einddatum))
        idee.datum, idee.einddatum, idee.eigen_datum = datum, einddatum, True
    return uit


def _plan_en_context(a):
    plan = plan_van(a)
    ruimte = timedelta(VENSTER_DAGEN)
    context, _ = laad_context(a.datum - ruimte, a.einddatum + ruimte + timedelta(7 * AANTAL_LESSEN))
    return plan, context


def voorstellen_voor(a):
    """De voorstellen voor een andere datum van `a`, elk met wat er dan meeschuift: `[(Voorstel, [Verschuiving])]`."""
    plan, context = _plan_en_context(a)
    return [(v, meeschuivers(a, v.datum)) for v in voorstellen(plan, context, ideeen.vandaag())]


def datum_voor_terugkeer(a):
    """De datum waarop een idee dat dit jaar niet staat terugkomt: de oude datum als die vrij is (zelfde
    voorwaarden als een voorstel), anders het eerste voorstel; `None` als er geen is."""
    plan, context = _plan_en_context(a)
    if vrij(plan, context, ideeen.vandaag()):
        return a.datum
    eerste = voorstellen(plan, context, ideeen.vandaag())[:1]
    return eerste[0].datum if eerste else None
