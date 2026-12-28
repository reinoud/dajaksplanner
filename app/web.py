"""Dashboard (startpagina) en health endpoints, zonder inloggen en zonder details (ADR-010).

De health endpoints staan in een eigen blueprint: `web` en `api` registreren ze allebei."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from flask import Blueprint, render_template
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.domein import dashboard, ideeen
from app.domein import kalender as kal
from app.models import db

web = Blueprint("web", __name__)
health = Blueprint("health", __name__)

_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
HEAD = ScriptDirectory.from_config(Config(str(_INI))).get_current_head()


@web.get("/")
def start():
    """Het dashboard (M3-09): leest alleen, voor elke rol."""
    vandaag = ideeen.vandaag()
    return render_template(
        "start.html",
        ideeen=dashboard.komende_ideeen(vandaag),
        regels=dashboard.komende_waarschuwingen(vandaag),
        aantallen=dashboard.aantallen(vandaag),
        statussen=kal.STATUSSEN,
    )


@health.get("/health/live")
def live():
    return {"status": "ok"}


@health.get("/health/ready")
def ready():
    """Gereed als de database antwoordt en op de verwachte migratieversie staat."""
    try:
        versie = db.session.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except SQLAlchemyError:
        db.session.rollback()
        versie = None
    if versie != HEAD:
        return {"status": "niet gereed"}, 503
    return {"status": "ok"}
