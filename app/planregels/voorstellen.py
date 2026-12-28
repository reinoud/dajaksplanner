"""Voorstellen voor een andere datum (ADR-016): drie datums zonder botsing, met een reden."""

from dataclasses import dataclass, replace
from datetime import date, timedelta

from .lessen import LESSOORTEN, VARIANTEN
from .waarschuwingen import Context, Plan, waarschuwingen_van

VENSTER_DAGEN = 42  # zes weken voor en na de oude datum
AANTAL_VOORSTELLEN = 3
_WEEKDAGEN = ("maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag")
_WEKEN = {
    1: "een week",
    2: "twee weken",
    3: "drie weken",
    4: "vier weken",
    5: "vijf weken",
    6: "zes weken",
}


@dataclass(frozen=True)
class Voorstel:
    datum: date
    reden: str


def _reden(plan: Plan, kandidaat: Plan, verschil: int) -> str:
    n = abs(verschil)
    afstand = _WEKEN[n // 7] if n % 7 == 0 else "een dag" if n == 1 else f"{n} dagen"
    dag = "zelfde weekdag" if verschil % 7 == 0 else f"op {_WEEKDAGEN[kandidaat.datum.weekday()]}"
    botsing = "alle vier lessen zonder botsing" if plan.soort in LESSOORTEN else "geen botsing"
    return f"{dag}, {afstand} {'later' if verschil > 0 else 'eerder'}, {botsing}"


def vrij(plan: Plan, context: Context, vanaf: date) -> bool:
    """Of `plan` aan de voorwaarden van een voorstel voldoet: niet vóór `vanaf`, niet in een vakantie of
    lang weekend (ook niet als `plan.w6` uit staat) en zonder waarschuwing."""
    return plan.datum >= vanaf and not waarschuwingen_van(replace(plan, w6=True), context)


def voorstellen(plan: Plan, context: Context, vanaf: date) -> list[Voorstel]:
    """Hooguit drie andere begindatums van `plan`, vanaf `vanaf`, binnen zes weken van de oude datum.

    Een kandidaat valt niet in een vakantie of lang weekend (ook niet als `plan.w6` uit staat) en
    geeft geen enkele waarschuwing; bij een cursus of training gelden die voor alle vier de lessen.
    Volgorde: dezelfde weekdag eerst, dan de kleinste afstand, bij gelijke afstand de latere datum.
    Een cursus of training blijft op de weekdag van zijn variant. Minder dan drie is mogelijk.
    """
    dagen = plan.einddatum - plan.datum
    gekozen = []
    for verschil in range(-VENSTER_DAGEN, VENSTER_DAGEN + 1):
        datum = plan.datum + timedelta(verschil)
        if verschil == 0 or datum < vanaf:
            continue
        if plan.soort in LESSOORTEN and datum.weekday() != VARIANTEN.get(plan.variant):
            continue
        kandidaat = replace(plan, datum=datum, einddatum=datum + dagen)
        if vrij(kandidaat, context, vanaf):
            gekozen.append((verschil % 7 != 0, abs(verschil), -verschil, kandidaat, verschil))
    gekozen.sort(key=lambda g: g[:3])
    return [Voorstel(k.datum, _reden(plan, k, v)) for *_, k, v in gekozen[:AANTAL_VOORSTELLEN]]
