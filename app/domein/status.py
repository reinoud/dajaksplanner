"""De status van de installatie (ADR-010): één functie voor /status en /status.json.

Alleen wat ADR-010 noemt. Geen omgevingswaarden behalve de stand van CONCEPTEN_INGESCHAKELD.
De onderdelen voor site, concepten, kalenderbronnen en tokens komen met hun eigen story.
"""

from flask import current_app
from sqlalchemy import select, text

from app.domein.accounts import aantal_onleesbare_totp_geheimen
from app.models import Taakrun, db
from app.taken import MAX_LEEFTIJD
from app.web import HEAD


def _laatste_run(taak):
    return db.session.scalar(
        select(Taakrun)
        .where(Taakrun.taak == taak)
        .order_by(Taakrun.gestart_op.desc(), Taakrun.id.desc())
        .limit(1)
    )


def lees_status(nu):
    """Geeft de status als dict met alleen JSON-waarden; `nu` is een tijdstip met tijdzone."""
    waarschuwingen = []

    migratie = db.session.scalar(text("SELECT version_num FROM alembic_version"))
    if migratie != HEAD:
        waarschuwingen.append(
            {"niveau": "fout", "tekst": f"Migratieversie {migratie}, verwacht {HEAD}."}
        )

    hartslag = db.session.scalar(select(Taakrun.bijgewerkt_op).where(Taakrun.taak == "hartslag"))
    if hartslag is None or nu - hartslag > MAX_LEEFTIJD:
        waarschuwingen.append(
            {
                "niveau": "waarschuwing",
                "tekst": "De worker heeft langer dan 2 minuten geen hartslag.",
            }
        )

    run = _laatste_run("opschoning")
    if run is not None and run.status == "mislukt":
        waarschuwingen.append(
            {"niveau": "waarschuwing", "tekst": "De laatste opschoning is mislukt."}
        )

    onleesbaar = aantal_onleesbare_totp_geheimen()
    if onleesbaar:
        waarschuwingen.append(
            {
                "niveau": "waarschuwing",
                "tekst": ("1 account heeft" if onleesbaar == 1 else f"{onleesbaar} accounts hebben")
                + " een TOTP-geheim dat niet past bij de huidige TOTP_SLEUTEL.",
            }
        )

    return {
        "applicatieversie": current_app.config["APP_VERSIE"],
        "databaseversie": db.session.scalar(text("SHOW server_version")),
        "migratieversie": migratie,
        "hartslag": hartslag and hartslag.isoformat(),
        "laatste_opschoning": run
        and {
            "gestart_op": run.gestart_op.isoformat(),
            "status": run.status,
            "aantallen": run.aantallen,
            "foutmelding": run.foutmelding,
        },
        "concepten_ingeschakeld": current_app.config["CONCEPTEN_INGESCHAKELD"],
        "waarschuwingen": waarschuwingen,
    }
