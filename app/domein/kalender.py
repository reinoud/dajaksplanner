"""De kalender (M2-08, ADR-002, ADR-016): 18 maanden als lijst per week.

`bouw` is zuiver: regels in, weken uit. `laad` haalt de regels uit de database en geeft ze aan
`bouw`. Evenementen staan er niet in; rijen met herkomst `verwijderd` tellen niet mee. Een cursus of
training is vier lessen op vier weken die elk dezelfde activiteit openen.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select

from app.domein import ideeen
from app.domein.waarschuwingen import laad_context
from app.models import Feestdag, Vakantie, WekelijkseTocht, db
from app.planregels import AANTAL_LESSEN, lange_weekenden, lessen, tocht_datums, waarschuwingen_van

MAANDEN_VOORUIT = ideeen.VOORUIT_MAANDEN
STATUSSEN = {"idee": "Idee", "klaar": "Klaar", "concept": "Concept", "op_de_site": "Op de site"}
# De volgorde binnen een dag: eerst wat de dag bepaalt, dan de activiteiten, dan de achtergrond.
VOLGORDE = {"feestdag": 0, "lang_weekend": 1, "vakantie": 2, "activiteit": 3, "tocht": 4}
DAGEN = ("ma", "di", "wo", "do", "vr", "za", "zo")
MAANDNAMEN = (
    "januari", "februari", "maart", "april", "mei", "juni",
    "juli", "augustus", "september", "oktober", "november", "december",
)  # fmt: skip


@dataclass(frozen=True)
class Regel:
    """Eén regel in de kalender; `van` en `tot` zijn inclusief."""

    soort: str  # feestdag, lang_weekend, vakantie, activiteit of tocht
    van: date
    tot: date
    tekst: str
    tijd: str = ""
    activiteit_id: int | None = None
    status: str | None = None
    les: int | None = None  # nummer van de les, bij een cursus of training
    waarschuwingen: tuple = ()  # W1 tot en met W8 van deze regel (M2-09)


@dataclass
class Week:
    maandag: date
    regels: list = field(default_factory=list)
    maand: date | None = None  # de eerste van de maand die in deze week begint

    @property
    def nummer(self):
        return self.maandag.isocalendar().week


def dag_tekst(dag):
    """Bijvoorbeeld 'di 16 mrt'."""
    return f"{DAGEN[dag.weekday()]} {dag.day} {MAANDNAMEN[dag.month - 1][:3]}"


def maand_tekst(dag):
    """Bijvoorbeeld 'maart 2027'."""
    return f"{MAANDNAMEN[dag.month - 1]} {dag.year}"


def venster(dag):
    """Van de eerste van de maand van `dag` tot de laatste dag van de 18e maand, beide inclusief."""
    eerste = dag.replace(day=1)
    maand = eerste.month - 1 + MAANDEN_VOORUIT
    volgende = date(eerste.year + maand // 12, maand % 12 + 1, 1)
    return eerste, volgende - timedelta(days=1)


def maanden(van, tot):
    """De eerste van elke maand in het venster."""
    uit, dag = [], van
    while dag <= tot:
        uit.append(dag)
        dag = (dag + timedelta(days=32)).replace(day=1)
    return uit


def _tijd(begin, eind):
    return f"{begin:%H:%M} tot {eind:%H:%M}" if begin else ""


def activiteit_regels(a, waarschuwingen=()):
    """De regels van een activiteit: één, of vier lessen bij een cursus of training. Een les krijgt de
    waarschuwingen van haar eigen dag."""
    tijd = _tijd(a.begin, a.eind)
    if a.soort in ideeen.LESSOORTEN and a.variant:
        return [
            Regel(
                "activiteit",
                d,
                d,
                a.naam,
                tijd,
                a.id,
                a.status,
                nummer,
                tuple(w for w in waarschuwingen if w.dag == d),
            )
            for nummer, d in enumerate(lessen(a.datum, a.variant), 1)
        ]
    return [
        Regel(
            "activiteit",
            a.datum,
            a.einddatum,
            a.naam,
            tijd,
            a.id,
            a.status,
            waarschuwingen=tuple(waarschuwingen),
        )
    ]


def bouw(van, tot, regels):
    """De weken van `van` tot en met `tot` (maandag tot zondag), met de regels die erin vallen.

    Een regel van meer dagen staat in elke week die hij raakt; regels buiten het venster vallen af.
    """
    maandag = van - timedelta(days=van.weekday())
    weken = []
    while maandag <= tot:
        week = Week(maandag)
        zondag = maandag + timedelta(days=6)
        week.regels = sorted(
            (r for r in regels if r.van <= min(zondag, tot) and r.tot >= max(maandag, van)),
            key=lambda r: (max(r.van, maandag), VOLGORDE[r.soort], r.tijd, r.tekst, r.les or 0),
        )
        week.maand = next((m for m in maanden(van, tot) if maandag <= m <= zondag), None)
        weken.append(week)
        maandag += timedelta(days=7)
    return weken


def laad(van, tot):
    """Alle regels van `van` tot en met `tot` uit de database."""
    regels = []
    context, plannen = laad_context(van, tot)
    for a, plan in plannen:
        # Een cursus begint ten hoogste drie weken eerder dan zijn laatste les.
        if a.datum <= tot and a.einddatum >= van - timedelta(days=7 * AANTAL_LESSEN):
            regels += activiteit_regels(a, waarschuwingen_van(plan, context))
    for v in db.session.scalars(
        select(Vakantie).where(
            Vakantie.herkomst != "verwijderd", Vakantie.van <= tot, Vakantie.tot >= van
        )
    ):
        regels.append(Regel("vakantie", v.van, v.tot, v.naam))
    for f in db.session.scalars(
        select(Feestdag).where(
            Feestdag.herkomst != "verwijderd", Feestdag.datum >= van, Feestdag.datum <= tot
        )
    ):
        regels.append(Regel("feestdag", f.datum, f.datum, f.naam))
    for jaar in range(van.year, tot.year + 1):
        regels += [Regel("lang_weekend", p.van, p.tot, p.naam) for p in lange_weekenden(jaar)]
    for t in db.session.scalars(select(WekelijkseTocht)):
        tijd = _tijd(t.begin, t.eind)
        regels += [
            Regel("tocht", d, d, t.naam, tijd) for d in tocht_datums(t.weekdag, t.periode, van, tot)
        ]
    return regels


def kalender(dag):
    """De kalender vanaf de eerste van de maand van `dag`: de maanden en de weken."""
    van, tot = venster(dag)
    return maanden(van, tot), bouw(van, tot, laad(van, tot))
