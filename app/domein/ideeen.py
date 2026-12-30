"""Ideeën uit vaste activiteiten (ADR-016, ADR-007).

De datums rekent `app.planregels`; deze module haalt de gegevens uit de database, zet de uitkomst om
in rijen van `activiteit` en voegt ze toe. Twee aanroepers:

- de taak `ideeen` (`vul_aan`, als planner_taken) voegt ontbrekende ideeën toe en schuift daarna de
  ideeën met overslaan, zonder iets te verwijderen;
- opslaan of verwijderen in web (`herreken`) rekent de vaste activiteit en alles wat er via `relatief`
  van afhangt opnieuw uit, alleen voor ideeën vanaf vandaag met status idee en zonder eigen datum. Na
  een wijziging van een vakantie doet web dat voor elke vaste activiteit met overslaan
  (`herreken_overslaan`).

Elke wijziging in web neemt eerst het slot (`slot`, ADR-016), zodat web en de taak na elkaar lopen.

Een idee dat een bewerker met de hand wijzigde (`eigen_datum`, ook als de datum gelijk bleef), een idee dat
dit jaar niet staat (`niet_dit_jaar_op`), een activiteit vanaf klaar en een idee uit het verleden
blijven staan. Hun sleutel (vaste activiteit, jaar, volgnummer) bezet de plaats: de planner maakt er
geen tweede idee naast.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from flask import current_app
from psycopg.errors import LockNotAvailable
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError

from app.domein import accounts, feestdagen, keuzes, log
from app.models import Activiteit, Vakantie, VasteActiviteit, VasteActiviteitDatum, db
from app.planregels import (
    LESSOORTEN,
    Periode,
    eerste_vrije_dag,
    eigen_datum,
    lange_weekenden,
    lessen,
    maanddag,
    reeks,
    relatief,
    tijdwissel,
)

VOORUIT_MAANDEN = feestdagen.VOORUIT_MAANDEN
ACTOR = feestdagen.ACTOR
# De kolommen van de vaste activiteit die in elk idee worden overgenomen.
KOPIE = ("naam", "commissie", "soort", "begin", "eind", "variant", "beschrijving", "niveau")
# De standaardkeuzes voor WordPress (M4-04): alleen een nieuw idee neemt ze over; het herrekenen van een
# bestaand idee laat ze staan, ook omdat `planner_taken` de organisator van een activiteit niet leest (#48).
KEUZES = keuzes.KEUZES
SLEUTEL = 2  # advisory lock van de taak `ideeen` en het slot van web (ADR-007, ADR-016)
SLOT_WACHTEN = "10s"


class Bezet(Exception):
    """Het slot voor ideeën kwam niet vrij binnen `SLOT_WACHTEN`; de route geeft 409."""


def slot():
    """Neemt het slot voor ideeën tot de commit (ADR-016, "Eén slot voor ideeën"), of `Bezet`.

    Elke transactie in web die een vaste activiteit, een vakantie of een idee wijzigt, roept dit als
    eerste aan. Zo lopen web en de taak `ideeen` na elkaar. Wat de sessie al geladen had, wordt na
    het slot opnieuw gelezen.
    """
    db.session.scalar(text("SELECT set_config('lock_timeout', :t, true)"), {"t": SLOT_WACHTEN})
    try:
        db.session.scalar(text("SELECT pg_advisory_xact_lock(:k)"), {"k": SLEUTEL})
    except OperationalError as fout:
        if isinstance(fout.orig, LockNotAvailable):
            raise Bezet from None
        raise
    db.session.expire_all()


def vandaag():
    """De datum van vandaag in de tijdzone van de applicatie."""
    return accounts.nu().astimezone(current_app.config["TZ"]).date()


def plus_maanden(dag, aantal):
    """Dezelfde dag van de maand `aantal` maanden later; bestaat die niet, dan de laatste dag."""
    maand = dag.month - 1 + aantal
    jaar, maand = dag.year + maand // 12, maand % 12 + 1
    return date(jaar, maand, min(dag.day, calendar.monthrange(jaar, maand)[1]))


def venster(dag):
    """De datum van `dag` tot 18 maanden vooruit, beide inclusief."""
    return dag, plus_maanden(dag, VOORUIT_MAANDEN)


def _jaren(dag, tot):
    # Een regel van het jaar ervoor of erna kan door `relatief` in het venster vallen.
    return range(dag.year - 1, tot.year + 2)


@dataclass
class Gegevens:
    """Wat de berekening uit de database nodig heeft."""

    vaste: dict  # id -> VasteActiviteit
    datums: dict  # id -> {jaar: datum} voor de vorm `datum`
    dicht: list  # vakanties en lange weekenden als Periode


def _laad(jaren):
    vakanties = db.session.execute(
        select(Vakantie.naam, Vakantie.van, Vakantie.tot).where(Vakantie.herkomst != "verwijderd")
    ).all()
    dicht = [Periode(*v) for v in vakanties] + [p for j in jaren for p in lange_weekenden(j)]
    datums = {}
    for rij in db.session.scalars(select(VasteActiviteitDatum)):
        datums.setdefault(rij.vaste_activiteit_id, {})[rij.jaar] = rij.datum
    vaste = {v.id: v for v in db.session.scalars(select(VasteActiviteit))}
    return Gegevens(vaste, datums, dicht)


def datums(va, jaar, gegevens, pad=()):
    """De eerste dag van elke keer dat `va` in `jaar` plaatsvindt, in volgorde; leeg als er geen is.

    Een `relatief` naar een andere vaste activiteit rekent vanaf haar eerste berekende datum, niet
    vanaf haar idee (besluit stakeholder 2026-12-24). `pad` houdt een kring tegen, die het opslaan
    al weigert.
    """
    les = va.soort in LESSOORTEN
    dicht = gegevens.dicht if va.overslaan else ()
    if va.vorm == "reeks":
        return reeks(
            maanddag(jaar, va.maand, va.weekdag, va.n), va.weekdag, va.aantal, va.stap, dicht
        )
    if va.vorm == "datum":
        dag = eigen_datum(jaar, gegevens.datums.get(va.id, {}))
        dicht = ()  # een ingevoerde datum schuift niet; waarschuwing W6 meldt een botsing (M2-09)
    elif va.vorm == "maanddag":
        dag = maanddag(jaar, va.maand, va.weekdag, va.n)
    elif va.basis_wissel:
        dag = relatief(tijdwissel(jaar, va.basis_wissel), va.verschil, va.weekdag)
    else:
        basis = gegevens.vaste.get(va.basis_id)
        if basis is None or va.id in pad:
            return []
        eerste = datums(basis, jaar, gegevens, (*pad, va.id))
        dag = relatief(eerste[0], va.verschil, va.weekdag) if eerste else None
    if dag is None:
        return []
    if les:
        return [lessen(dag, va.variant)[0]]
    return [eerste_vrije_dag(dag, dicht)]


def gewenst(va, gegevens, dag, tot):
    """De rijen van `activiteit` die `va` tussen `dag` en `tot` hoort te hebben."""
    rijen = []
    for jaar in _jaren(dag, tot):
        for nummer, begin in enumerate(datums(va, jaar, gegevens), 1):
            if dag <= begin <= tot:
                rijen.append(
                    {
                        "vaste_activiteit_id": va.id,
                        "jaar": jaar,
                        "volgnummer": nummer,
                        "datum": begin,
                        "einddatum": begin + timedelta(va.dagen - 1),
                        **{k: getattr(va, k) for k in KOPIE + KEUZES},
                    }
                )
    return rijen


def _voeg_toe(rijen):
    """Voegt de ontbrekende rijen toe en telt ze met RETURNING; `rowcount` telt hier niet."""
    if not rijen:
        return 0
    stelling = (
        insert(Activiteit)
        .values(rijen)
        .on_conflict_do_nothing(index_elements=["vaste_activiteit_id", "jaar", "volgnummer"])
        .returning(Activiteit.id)
    )
    return len(db.session.execute(stelling).all())


def vul_aan(nu):
    """De taak `ideeen`: feestdagen, de ontbrekende ideeën en daarna het herrekenen van de ideeën met
    overslaan; geeft de aantallen.

    De aanroeper commit. Een logregel `idee.aangevuld` als er ideeën bijkwamen, en een tweede (van
    `herreken`, met de vaste activiteiten) als er ideeën schoven.
    """
    aantallen = feestdagen.vul_aan(nu)
    dag, tot = venster(nu.date())
    gegevens = _laad(_jaren(dag, tot))
    rijen = [r for va in gegevens.vaste.values() for r in gewenst(va, gegevens, dag, tot)]
    aantallen["ideeen"] = _voeg_toe(rijen)
    if aantallen["ideeen"]:
        log.schrijf(ACTOR, "idee.aangevuld", [], {"toegevoegd": aantallen["ideeen"]})
    # Een geïmporteerde vakantie werkt zo door, zonder dat er een idee verdwijnt (M3-04, ADR-016).
    aantallen["herrekend"] = herreken_overslaan(ACTOR, dag, door_taak=True)["bijgewerkt"]
    return aantallen


def afhankelijk(ids, vaste):
    """`ids` en elke vaste activiteit die er direct of via een tussenstap met `relatief` van afhangt."""
    uit, nieuw = set(ids), set(ids)
    while nieuw:
        nieuw = {v.id for v in vaste.values() if v.basis_id in nieuw} - uit
        uit |= nieuw
    return uit


def herreken(actor, ids, dag, door_taak=False):
    """Rekent de ideeën van `ids` en van wat via `relatief` van ze afhangt opnieuw uit.

    Alleen ideeën vanaf `dag` met status idee en zonder eigen datum veranderen: ze worden bijgewerkt,
    verwijderd of aangevuld. Met `door_taak` (de taak `ideeen`, ADR-016) verandert alleen de datum en
    blijft een idee dat er niet meer hoort staan: planner_taken mag alleen `datum` en `einddatum`
    bijwerken (migratie 0017). Geeft de aantallen. Is er iets veranderd, dan komt er één logregel
    `idee.aangevuld`. De aanroeper commit.
    """
    dag, tot = venster(dag)
    gegevens = _laad(_jaren(dag, tot))
    ids = afhankelijk(ids, gegevens.vaste)
    bestaand = {}
    for a in db.session.scalars(
        select(Activiteit).where(Activiteit.vaste_activiteit_id.in_(list(ids)))
    ):
        bestaand[a.vaste_activiteit_id, a.jaar, a.volgnummer] = a
    nieuw = {}
    for id_ in ids:
        for rij in gewenst(gegevens.vaste[id_], gegevens, dag, tot):
            nieuw[id_, rij["jaar"], rij["volgnummer"]] = rij
    aantallen = {"toegevoegd": 0, "bijgewerkt": 0, "verwijderd": 0}
    for sleutel, a in bestaand.items():
        # Een idee dat dit jaar niet staat is beschermd en houdt zijn sleutel bezet (M3-07).
        if a.status != "idee" or a.eigen_datum or a.niet_dit_jaar_op or a.datum < dag:
            continue
        if sleutel not in nieuw:
            if door_taak:
                continue
            db.session.delete(a)
            aantallen["verwijderd"] += 1
            continue
        wijziging = {
            k: w for k, w in nieuw[sleutel].items() if k not in KEUZES and getattr(a, k) != w
        }
        if door_taak:
            wijziging = {k: w for k, w in wijziging.items() if k in ("datum", "einddatum")}
        if wijziging:
            for k, w in wijziging.items():
                setattr(a, k, w)
            aantallen["bijgewerkt"] += 1
    db.session.flush()
    aantallen["toegevoegd"] = _voeg_toe([r for s, r in nieuw.items() if s not in bestaand])
    if any(aantallen.values()):
        log.schrijf(
            actor, "idee.aangevuld", [f"vaste_activiteit:{i}" for i in sorted(ids)], aantallen
        )
    return aantallen


def herreken_overslaan(actor, dag, door_taak=False):
    """`herreken` voor elke vaste activiteit met overslaan, na een wijziging van de vakanties (M3-04)."""
    ids = db.session.scalars(select(VasteActiviteit.id).where(VasteActiviteit.overslaan)).all()
    return herreken(actor, ids, dag, door_taak)
