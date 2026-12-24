"""Technisch log en status, alleen voor de beheerder (ADR-006, ADR-010, ADR-015).

Geen endpoint staat in KIJKER_TOEGESTAAN of BEWERKER_TOEGESTAAN: standaard geweigerd.
"""

from datetime import UTC, datetime

from flask import Blueprint, current_app, render_template, request
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.domein import log
from app.domein.status import lees_status
from app.models import Logregel, db

bp = Blueprint("beheer", __name__)

PER_PAGINA = 50


@bp.app_template_filter("lokaal")
def lokaal(tijdstip):
    """Een tijdstip (datetime of ISO-tekst) in de tijdzone van de installatie."""
    if isinstance(tijdstip, str):
        tijdstip = datetime.fromisoformat(tijdstip)
    return tijdstip.astimezone(current_app.config["TZ"]).strftime("%d-%m-%Y %H:%M:%S")


def lees_pagina():
    """Het paginanummer uit de query; alles wat geen getal van 1 tot 999999 is, geeft pagina 1.
    De grens houdt de offset binnen bigint."""
    tekst = request.args.get("pagina", "")
    geldig = tekst.isascii() and tekst.isdecimal() and len(tekst) <= 6 and int(tekst) >= 1
    return int(tekst) if geldig else 1


@bp.get("/log")
def technisch_log():
    pagina = lees_pagina()
    # Eén regel extra: zo weten we of er een volgende pagina is. Stabiel: tijdstip, dan id.
    regels = db.session.scalars(
        select(Logregel)
        .where(Logregel.actie.in_(log.TECHNISCH))
        .order_by(Logregel.tijdstip.desc(), Logregel.id.desc())
        .limit(PER_PAGINA + 1)
        .offset((pagina - 1) * PER_PAGINA)
    ).all()
    return render_template(
        "log.html",
        regels=regels[:PER_PAGINA],
        pagina=pagina,
        volgende=len(regels) > PER_PAGINA,
    )


def _status():
    try:
        return lees_status(datetime.now(UTC))
    except SQLAlchemyError as fout:
        # Alleen de foutklasse: een ontbrekend recht en een storing zien er op de pagina gelijk uit.
        current_app.logger.error("status niet te lezen: %s", type(fout).__name__)
        db.session.rollback()
        return None


@bp.get("/status")
def status():
    return render_template("status.html", status=_status())


@bp.get("/status.json")
def status_json():
    gegevens = _status()
    return (gegevens, 200) if gegevens else ({"status": "database niet bereikbaar"}, 503)
