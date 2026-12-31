"""Het dashboard (M3-09, ADR-016): drie blokken op de startpagina, alleen lezen.

Alle grenzen zijn inclusief en rekenen vanaf `vandaag`:
- ideeën: de begindatum ligt van vandaag tot en met 56 dagen vooruit;
- waarschuwingen: de activiteit (bij een cursus of training elke les) raakt de periode van vandaag tot
  en met dezelfde dag van de maand 6 maanden later, dus een activiteit die eerder begint en nog loopt telt mee;
- aantallen: de 18 maanden van de kalender, geteld in de maand van de begindatum.
Een idee met dit jaar niet telt nergens mee; wekelijkse tochten zijn geen activiteiten. De waarschuwingen komen uit
dezelfde functie als in het formulier en de kalender (`waarschuwingen_van`).
"""

from collections import Counter
from datetime import timedelta

from sqlalchemy import exists, select

from app.domein import ideeen
from app.domein import kalender as kal
from app.domein.waarschuwingen import laad_context
from app.models import Activiteit, Opdracht, db
from app.planregels import AANTAL_LESSEN, waarschuwingen_van

IDEEEN_DAGEN = 56
WAARSCHUWINGEN_MAANDEN = 6


def komende_ideeen(vandaag):
    """De ideeën van `vandaag` tot en met 56 dagen vooruit, op datum."""
    return db.session.scalars(
        select(Activiteit)
        .where(
            Activiteit.status == "idee",
            Activiteit.niet_dit_jaar_op.is_(None),
            Activiteit.wekelijks.is_(False),
            Activiteit.datum >= vandaag,
            Activiteit.datum <= vandaag + timedelta(days=IDEEEN_DAGEN),
        )
        .order_by(Activiteit.datum, Activiteit.id)
    ).all()


def komende_waarschuwingen(vandaag):
    """De kalenderregels (`kalender.Regel`) met minstens één waarschuwing in de komende 6 maanden,
    op datum: één per activiteit, bij een cursus of training één per les."""
    tot = ideeen.plus_maanden(vandaag, WAARSCHUWINGEN_MAANDEN)
    context, plannen = laad_context(vandaag, tot)
    regels = []
    for a, plan in plannen:
        # De eerste les ligt tot 6 dagen na `datum` (naar de dag van de variant) en de laatste 3 weken daarna: 27 dagen; 28 is ruim.
        if a.datum > tot or a.einddatum < vandaag - timedelta(days=7 * AANTAL_LESSEN):
            continue
        regels += [
            r
            for r in kal.activiteit_regels(a, waarschuwingen_van(plan, context))
            if r.waarschuwingen and r.van <= tot and r.tot >= vandaag
        ]
    return sorted(regels, key=lambda r: (r.van, r.tekst, r.les or 0, r.activiteit_id))


def cursussen_op_de_site(vandaag):
    """De cursussen en trainingen met minstens één les met een `wp_id` (het concept of de les staat op de site) die
    nog niet voorbij zijn: `[(activiteit, aantal lessen met wp_id)]`, op begindatum. M4-08."""
    per_activiteit = Counter(
        db.session.scalars(select(Opdracht.activiteit_id).where(Opdracht.wp_id.is_not(None)))
    )
    activiteiten = db.session.scalars(
        select(Activiteit)
        .where(
            Activiteit.id.in_(per_activiteit),
            Activiteit.soort.in_(ideeen.LESSOORTEN),
            Activiteit.variant.is_not(None),
            exists().where(Opdracht.activiteit_id == Activiteit.id, Opdracht.einddatum >= vandaag),
        )
        .order_by(Activiteit.datum, Activiteit.id)
    )
    return [(a, per_activiteit[a.id]) for a in activiteiten]


def aantallen(vandaag):
    """Per maand van de kalender het aantal activiteiten per status: `[(eerste van de maand, [aantal per
    status in de volgorde van `kalender.STATUSSEN`])]`, ook voor maanden zonder activiteiten."""
    van, tot = kal.venster(vandaag)
    tel = Counter(
        (a.datum.replace(day=1), a.status)
        for a in db.session.scalars(
            select(Activiteit).where(
                Activiteit.niet_dit_jaar_op.is_(None),
                Activiteit.wekelijks.is_(False),
                Activiteit.datum >= van,
                Activiteit.datum <= tot,
            )
        )
    )
    return [(m, [tel[m, s] for s in kal.STATUSSEN]) for m in kal.maanden(van, tot)]
