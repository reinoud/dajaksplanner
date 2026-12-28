"""De status van de installatie (ADR-010): één functie voor /status en /status.json.

Alleen wat ADR-010 noemt. Geen omgevingswaarden behalve de stand van CONCEPTEN_INGESCHAKELD.
De onderdelen voor site en concepten komen met hun eigen story; de vakanties zijn er (M3-03), de
evenementen volgen met M3-05.
"""

from datetime import timedelta

from flask import current_app
from sqlalchemy import select, text

from app.domein.accounts import aantal_onleesbare_totp_geheimen
from app.domein.tokens import niet_ingetrokken
from app.models import Taakrun, db
from app.taken import MAX_LEEFTIJD
from app.web import HEAD

WAARSCHUWING = timedelta(days=31)  # ADR-005, ADR-010
MAX_LEEFTIJD_LEZING = timedelta(days=3)  # ADR-010: een kalenderbron die langer niet slaagde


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

    lezing = _laatste_run("lezen_rijksoverheid")
    if lezing is not None and lezing.status == "mislukt":
        # De reden komt uit de vaste lijst van de API (ADR-012), nooit uit de bron of de omgeving.
        waarschuwingen.append(
            {
                "niveau": "waarschuwing",
                "tekst": f"De laatste lezing van de vakanties is mislukt ({lezing.foutmelding}).",
            }
        )
    elif lezing is not None and nu - lezing.gestart_op > MAX_LEEFTIJD_LEZING:
        waarschuwingen.append(
            {
                "niveau": "waarschuwing",
                "tekst": "De vakanties zijn langer dan 3 dagen niet gelezen.",
            }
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

    tokens = niet_ingetrokken()
    for t in tokens:
        if t.verloopt_op <= nu:
            tekst = f"Het robottoken {t.naam} is verlopen."
        elif t.verloopt_op <= nu + WAARSCHUWING:
            tekst = f"Het robottoken {t.naam} verloopt binnen 31 dagen."
        else:
            continue
        waarschuwingen.append({"niveau": "waarschuwing", "tekst": tekst})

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
        "laatste_lezing_vakanties": lezing
        and {
            "gestart_op": lezing.gestart_op.isoformat(),
            "status": lezing.status,
            "aantallen": lezing.aantallen,
            "reden": lezing.foutmelding,
        },
        "concepten_ingeschakeld": current_app.config["CONCEPTEN_INGESCHAKELD"],
        "robottokens": [
            {
                "naam": t.naam,
                "verloopt_op": t.verloopt_op.isoformat(),
                "laatst_gebruikt_op": t.laatst_gebruikt_op and t.laatst_gebruikt_op.isoformat(),
            }
            for t in tokens
        ],
        "waarschuwingen": waarschuwingen,
    }
