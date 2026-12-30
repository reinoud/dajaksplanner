"""Waarschuwingen W1 tot en met W8 uit de database (M2-09, ADR-016): rijen worden `Plan` en `Context`.

Dit module schrijft niets. De regels zelf staan in `app/planregels/waarschuwingen.py`; formulier en
kalender gebruiken dezelfde functie. Rijen met herkomst `verwijderd` en ideeën die dit jaar niet staan
tellen niet mee.
"""

from dataclasses import replace
from datetime import timedelta

from sqlalchemy import select

from app.models import Activiteit, Evenement, Vakantie, VasteActiviteit, WekelijkseTocht, db
from app.planregels import AANTAL_LESSEN, LESSOORTEN, Context, Periode, Plan, waarschuwingen_van
from app.planregels import Evenement as PlanEvenement
from app.planregels import Tocht as PlanTocht

# Een cursus begint ten hoogste drie weken eerder dan zijn laatste les; een week erbij voor W2.
RUIMTE = timedelta(days=7 * (AANTAL_LESSEN + 1))


def plan_van(a, vaste=None):
    """Het `Plan` van een activiteit; `vaste` is haar vaste activiteit, voor de uitzondering van W6."""
    # W6 vervalt alleen bij een idee van een vaste activiteit die bewust niet overslaat (besluit 2026-12-24).
    zonder_w6 = (
        vaste is not None
        and not vaste.overslaan
        and vaste.vorm != "datum"
        and not a.eigen_datum
        and a.soort not in LESSOORTEN
    )
    return Plan(
        a.id, a.naam, a.soort, a.datum, a.einddatum, a.begin, a.eind, a.variant, w6=not zonder_w6
    )


def laad_context(van, tot):
    """Alles wat de waarschuwingen nodig hebben voor de activiteiten van `van` tot en met `tot`, in
    vijf queries. Geeft de context en de activiteiten met hun plannen, `[(activiteit, plan), ...]`:
    de activiteiten rond het venster, zodat W2 en W3 ook de buren zien. De aanroeper kiest wie hij toont."""
    # `scalars` en geen `execute`: dit module leest alleen (tests/test_log.py).
    vaste = {v.id: v for v in db.session.scalars(select(VasteActiviteit))}
    activiteiten = db.session.scalars(
        select(Activiteit).where(
            Activiteit.datum <= tot + RUIMTE,
            Activiteit.einddatum >= van - RUIMTE,
            Activiteit.wekelijks.is_(False),  # een wekelijkse tocht van de site telt niet (ADR-012)
            Activiteit.niet_dit_jaar_op.is_(
                None
            ),  # dit jaar niet: weg uit kalender en buren (M3-07)
        )
    )
    plannen = [(a, plan_van(a, vaste.get(a.vaste_activiteit_id))) for a in activiteiten]
    context = Context(
        vakanties=tuple(
            Periode(v.naam, v.van, v.tot)
            for v in db.session.scalars(select(Vakantie).where(Vakantie.herkomst != "verwijderd"))
        ),
        evenementen=tuple(
            PlanEvenement(e.naam, e.van, e.tot, e.zeker)
            for e in db.session.scalars(select(Evenement).where(Evenement.herkomst != "verwijderd"))
        ),
        tochten=tuple(
            PlanTocht(t.naam, t.weekdag, t.begin, t.eind, t.periode)
            for t in db.session.scalars(select(WekelijkseTocht))
        ),
        anderen=tuple(p for _, p in plannen),
    )
    return context, plannen


def van_activiteit(a):
    """De waarschuwingen van één activiteit, voor haar pagina."""
    vaste = (
        db.session.get(VasteActiviteit, a.vaste_activiteit_id) if a.vaste_activiteit_id else None
    )
    plan = plan_van(a, vaste)
    context, _ = laad_context(plan.dagen[0], plan.dagen[-1])
    return waarschuwingen_van(plan, context)


def van_plan(plan):
    """De waarschuwingen van een `Plan` dat (nog) niet is opgeslagen, voor het formulier. De opgeslagen
    rij met hetzelfde id telt niet mee: na het opslaan neemt het plan haar plaats in."""
    context, _ = laad_context(plan.dagen[0], plan.dagen[-1])
    anderen = tuple(p for p in context.anderen if plan.id is None or p.id != plan.id)
    return waarschuwingen_van(plan, replace(context, anderen=anderen))
