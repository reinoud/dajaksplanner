"""De worker (ADR-007): `flask taken draai`. De taak `ideeen` vult feestdagen en ideeën aan."""

import logging
import signal
import threading
from datetime import datetime, time, timedelta

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert

from app.domein.ideeen import SLEUTEL as SLEUTEL_IDEEEN
from app.domein.ideeen import vul_aan
from app.domein.opschoning import schoon_op
from app.models import Taakrun, db

groep = AppGroup("taken", help="Achtergrondtaken.")
logger = logging.getLogger(__name__)

RONDE_SECONDEN = 15
MAX_LEEFTIJD = timedelta(minutes=2)  # ADR-010: hartslag jonger dan 2 minuten
SLEUTEL_OPSCHONING = 1  # advisory lock (ADR-007); SLEUTEL_IDEEEN is 2, ook het slot van web
# Vaste omschrijving: nooit de tekst van de uitzondering (ADR-010).
FOUT = "Taak mislukt, zie het containerlog"


def hartslag(nu):
    """Werkt de ene hartslagrij in taakrun bij, of maakt hem de eerste keer aan."""
    db.session.execute(
        insert(Taakrun)
        .values(taak="hartslag", status="bezig", gestart_op=nu, bijgewerkt_op=nu)
        .on_conflict_do_update(
            index_elements=["taak"],
            index_where=text("taak = 'hartslag'"),
            set_={"bijgewerkt_op": nu},
        )
    )
    db.session.commit()


def draai_taak(naam, sleutel, werk, klok, aan_de_beurt=lambda: True):
    """Draait `werk(nu)` als één run, tenzij een andere worker de lock voor `sleutel` heeft.

    `aan_de_beurt` wordt binnen de lock gecontroleerd, zodat een tweede worker die net na de
    eerste de lock krijgt, de taak niet nog eens draait.

    De run staat eerst als `bezig` in taakrun en wordt `geslaagd` of `mislukt`. Een fout stopt de
    lus niet; de wijzigingen van `werk` worden dan teruggedraaid. Geeft None zonder lock.
    """
    # Een eigen verbinding voor de lock: die vervalt vanzelf als de worker stopt.
    with db.engine.connect() as slot:
        if not slot.scalar(text("SELECT pg_try_advisory_lock(:k)"), {"k": sleutel}):
            return None
        try:
            if not aan_de_beurt():
                return None
            run = Taakrun(taak=naam, status="bezig", gestart_op=klok())
            db.session.add(run)
            db.session.commit()
            try:
                run.aantallen = werk(klok())
                run.status = "geslaagd"
            except Exception as fout:  # noqa: BLE001 - de lus mag door geen enkele fout stoppen
                db.session.rollback()
                logger.error("Taak %s mislukt (%s)", naam, type(fout).__name__)
                run.status = "mislukt"
                run.foutmelding = FOUT
            run.beeindigd_op = klok()
            db.session.commit()
            return run
        finally:
            slot.scalar(text("SELECT pg_advisory_unlock(:k)"), {"k": sleutel})


def taak_aan_de_beurt(taak, nu, tijdstip):
    """Na het tijdstip, en vandaag nog geen run van deze taak; een mislukte run telt mee (ADR-007)."""
    if nu.time() < tijdstip:
        return False
    begin = datetime.combine(nu.date(), time.min, tzinfo=nu.tzinfo)
    return not db.session.scalar(
        select(func.count()).where(Taakrun.taak == taak, Taakrun.gestart_op >= begin)
    )


def ronde(klok, tijdstip):
    """Eén ronde: hartslag en, als het tijd is, de opschoning en daarna `ideeen`. Een fout houdt de
    lus niet tegen."""
    try:
        hartslag(klok())
        for naam, sleutel, werk in (
            ("opschoning", SLEUTEL_OPSCHONING, schoon_op),
            ("ideeen", SLEUTEL_IDEEEN, vul_aan),
        ):
            draai_taak(
                naam, sleutel, werk, klok, lambda n=naam: taak_aan_de_beurt(n, klok(), tijdstip)
            )
    except Exception as fout:  # noqa: BLE001 - de lus mag door geen enkele fout stoppen
        db.session.rollback()
        logger.error("Ronde van de worker mislukt (%s)", type(fout).__name__)


@groep.command("draai")
def draai():
    """De lus van de worker; stopt netjes bij SIGTERM, na de lopende taak."""
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    zone = current_app.config["TZ"]
    tijdstip = current_app.config["OPSCHOON_TIJDSTIP"]
    while not stop.is_set():
        ronde(lambda: datetime.now(zone), tijdstip)
        stop.wait(RONDE_SECONDEN)


@groep.command("gezond")
def gezond():
    """Healthcheck: afsluitcode 0 als de hartslag in taakrun jonger is dan 2 minuten."""
    try:
        vers = db.session.scalar(
            select(Taakrun.id).where(
                Taakrun.taak == "hartslag", Taakrun.bijgewerkt_op > func.now() - MAX_LEEFTIJD
            )
        )
    except Exception:  # noqa: BLE001 - elke fout betekent: niet gezond
        vers = None
    raise click.exceptions.Exit(0 if vers else 1)
