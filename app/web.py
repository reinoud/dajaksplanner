"""Dashboard (startpagina) en health endpoints, zonder inloggen en zonder details (ADR-010).

De health endpoints staan in een eigen blueprint: `web` en `api` registreren ze allebei."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from flask import Blueprint, current_app, render_template, request
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError

from app.domein import dashboard, ideeen
from app.domein import kalender as kal
from app.models import db
from app.planregels import AANTAL_LESSEN

web = Blueprint("web", __name__)
health = Blueprint("health", __name__)

_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
HEAD = ScriptDirectory.from_config(Config(str(_INI))).get_current_head()


TEGELIJK = {
    ideeen.Bezet: "De planner werkt op dit moment de ideeën bij. Er is niets opgeslagen. "
    "Probeer het over een minuut opnieuw.",
    IntegrityError: "Iemand anders wijzigde dit tegelijk. Er is niets opgeslagen. "
    "Open de pagina opnieuw en sla nog eens op.",
}
TEGELIJK[StaleDataError] = TEGELIJK[IntegrityError]


def vang_tegelijk(bp):
    """Geeft op de routes van `bp` een 409 met uitleg bij het slot voor ideeën of een gelijktijdige
    wijziging, nooit een 500 (ADR-016, #47)."""

    def tegelijk(fout):
        db.session.rollback()
        # Alleen route en soort fout: zo valt een programmeerfout op zonder SQL of gegevens in het log.
        current_app.logger.warning("409 op %s (%s)", request.endpoint, type(fout).__name__)
        melding = next(m for soort, m in TEGELIJK.items() if isinstance(fout, soort))
        return render_template("melding.html", melding=melding), 409

    for soort in TEGELIJK:
        bp.register_error_handler(soort, tegelijk)


@web.get("/")
def start():
    """Het dashboard (M3-09): leest alleen, voor elke rol."""
    vandaag = ideeen.vandaag()
    return render_template(
        "start.html",
        ideeen=dashboard.komende_ideeen(vandaag),
        regels=dashboard.komende_waarschuwingen(vandaag),
        cursussen=dashboard.cursussen_op_de_site(vandaag),
        aantallen=dashboard.aantallen(vandaag),
        statussen=kal.STATUSSEN,
        aantal_lessen=AANTAL_LESSEN,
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
