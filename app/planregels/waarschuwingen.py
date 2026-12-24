"""De waarschuwingen W1 tot en met W8 (ADR-016): één activiteit getoetst aan de rest van de planning.

Een waarschuwing houdt niemand tegen. Een cursus of training wordt per les getoetst, een activiteit van
meer dagen per dag; `Waarschuwing.dag` zegt dan welke dag het is en is anders leeg. Rijen met herkomst
`verwijderd` zijn de zorg van de aanroeper: ze horen niet in de `Context`.
"""

from dataclasses import dataclass
from datetime import date, time, timedelta
from functools import cache, cached_property

from .kalender import VR, Periode, lange_weekenden
from .lessen import LESSOORTEN, lessen
from .tochten import tocht_datums

TRAININGEN = frozenset({"training", "techniektraining"})
CURSUSSEN = frozenset({"cursus_beginners", "cursus_gevorderden"})


@dataclass(frozen=True)
class Plan:
    """Eén activiteit voor de toets. `w6` is False bij een idee van een vaste activiteit die bewust niet
    overslaat; de aanroeper beslist dat (ADR-016). Bij een cursus of training is `datum` de eerste les."""

    id: int | None
    naam: str
    soort: str
    datum: date
    einddatum: date
    begin: time | None = None
    eind: time | None = None
    variant: str | None = None
    w6: bool = True

    @cached_property
    def dagen(self) -> tuple[date, ...]:
        """De lesdatums of de dagen van `datum` tot en met `einddatum`."""
        if self.soort in LESSOORTEN and self.variant:
            return tuple(lessen(self.datum, self.variant))
        return tuple(
            self.datum + timedelta(i) for i in range((self.einddatum - self.datum).days + 1)
        )

    @property
    def hele_dag(self) -> bool:
        return self.begin is None or self.einddatum > self.datum


@dataclass(frozen=True)
class Evenement:
    naam: str
    van: date
    tot: date
    zeker: bool = True


@dataclass(frozen=True)
class Tocht:
    naam: str
    weekdag: int
    begin: time
    eind: time
    periode: str  # hele_jaar of zomertijd


@dataclass(frozen=True)
class Context:
    """Wat de planning verder weet. `anderen` mag de te toetsen activiteit zelf bevatten: W2 en W3 vergelijken
    verschillende soorten, dus een activiteit botst nooit met zichzelf."""

    vakanties: tuple[Periode, ...] = ()
    evenementen: tuple[Evenement, ...] = ()
    tochten: tuple[Tocht, ...] = ()
    anderen: tuple[Plan, ...] = ()

    @cached_property
    def per_dag(self) -> dict[date, list[Plan]]:
        uit: dict[date, list[Plan]] = {}
        for p in self.anderen:
            for dag in p.dagen:
                uit.setdefault(dag, []).append(p)
        return uit

    @cached_property
    def laatste_vakantie(self) -> date | None:
        return max((v.tot for v in self.vakanties), default=None)


@dataclass(frozen=True)
class Waarschuwing:
    code: str  # W1 tot en met W8
    tekst: str
    dag: date | None = None  # alleen bij een les of een activiteit van meer dagen


@cache
def _lange(jaar: int) -> tuple[Periode, ...]:
    return tuple(lange_weekenden(jaar))


def _vrij(dag: date, context: Context) -> list[str]:
    """De vakanties en lange weekenden die `dag` bevatten, als tekst."""
    return [f"de vakantie {v.naam}" for v in context.vakanties if v.bevat(dag)] + [
        f"het lange weekend {p.naam}" for p in _lange(dag.year) if p.bevat(dag)
    ]


def _namen(plannen) -> str:
    return ", ".join(sorted({p.naam for p in plannen}))


def _op_dag(context: Context, dag: date, soorten) -> list[Plan]:
    return [p for p in context.per_dag.get(dag, ()) if p.soort in soorten]


def _dag(plan: Plan, dag: date, context: Context) -> list[tuple[str, str]]:
    uit = []
    vrij = _vrij(dag, context)
    if plan.soort == "open_dag":
        evenementen = [
            f"het evenement {e.naam}" + ("" if e.zeker else " (geschat)")
            for e in context.evenementen
            if e.van <= dag <= e.tot
        ]
        if evenementen or vrij:
            uit.append(("W1", "Open dag tijdens " + " en ".join(evenementen + vrij) + "."))
    maandag = dag - timedelta(dag.weekday())
    if plan.soort == "cursus_gevorderden" or plan.soort in TRAININGEN:
        doel = TRAININGEN if plan.soort == "cursus_gevorderden" else {"cursus_gevorderden"}
        buren = [p for i in range(7) for p in _op_dag(context, maandag + timedelta(i), doel)]
        if buren:
            wat = {"cursus_gevorderden": "Gevorderdencursus", "training": "Training"}.get(
                plan.soort, "Techniektraining"
            )
            uit.append(("W2", f"{wat} in dezelfde week als {_namen(buren)}."))
    if plan.soort in CURSUSSEN | {"open_dag"}:
        doel = {"open_dag"} if plan.soort in CURSUSSEN else CURSUSSEN
        buren = _op_dag(context, dag, doel)
        if buren:
            uit.append(("W3", f"Cursus en open dag op dezelfde dag: {_namen(buren)}."))
    if dag.month == 12 and dag.day >= 24 or dag.month == 1 and dag.day == 1:
        uit.append(("W4", "In de week van Kerst (24 december tot en met 1 januari)."))
    if plan.soort == "techniektraining" and dag.weekday() == VR:
        uit.append(("W5", "Techniektraining op vrijdag: dan zijn de clubavonden."))
    if plan.w6 and vrij:
        uit.append(("W6", "Datum in " + " en ".join(vrij) + "."))
    if context.laatste_vakantie is None:
        uit.append(("W7", "Er zijn nog geen vakanties bekend."))
    elif dag > context.laatste_vakantie:
        uit.append(("W7", "Vakanties zijn nog niet bekend voor deze datum."))
    botsend = [
        t.naam
        for t in context.tochten
        if t.weekdag == dag.weekday()
        and tocht_datums(t.weekdag, t.periode, dag, dag)
        and (plan.hele_dag or (plan.begin < t.eind and t.begin < plan.eind))
    ]
    if botsend:
        uit.append(("W8", f"Op dezelfde dag en tijd als de wekelijkse tocht {', '.join(botsend)}."))
    return uit


def waarschuwingen_van(plan: Plan, context: Context) -> list[Waarschuwing]:
    """De waarschuwingen van `plan`, per dag en dan op code. Een lege lijst betekent geen botsing."""
    meer = len(plan.dagen) > 1
    return [
        Waarschuwing(code, tekst, dag if meer else None)
        for dag in plan.dagen
        for code, tekst in _dag(plan, dag, context)
    ]
