"""De status van de installatie (ADR-010): één functie voor /status en /status.json.

Alleen wat ADR-010 noemt. Geen omgevingswaarden behalve de stand van CONCEPTEN_INGESCHAKELD.
De onderdelen voor site en concepten komen met hun eigen story; de vakanties (M3-03) en de evenementen
(M3-05) zijn er.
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
# Per kalenderbron: de taak in `taakrun`, het woord in de tekst en hoe oud de laatste geslaagde lezing mag zijn.
# ADR-010 noemt 3 dagen; Uit Dordrecht leest eens per week (ADR-017, die voorgaat), dus daar 8 dagen.
LEZINGEN = {
    "vakanties": ("lezen_rijksoverheid", timedelta(days=3)),
    "evenementen": ("lezen_uitdordrecht", timedelta(days=8)),
}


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

    lezingen = {}
    for soort, (taak, leeftijd) in LEZINGEN.items():
        lezing = lezingen[soort] = _laatste_run(taak)
        if lezing is not None and lezing.status == "mislukt":
            # De reden komt uit de vaste lijst van de API (ADR-012), nooit uit de bron of de omgeving.
            tekst = f"De laatste lezing van de {soort} is mislukt ({lezing.foutmelding})."
        elif lezing is not None and nu - lezing.gestart_op > leeftijd:
            tekst = f"De {soort} zijn langer dan {leeftijd.days} dagen niet gelezen."
        else:
            continue
        waarschuwingen.append({"niveau": "waarschuwing", "tekst": tekst})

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
        **{
            f"laatste_lezing_{soort}": lezing
            and {
                "gestart_op": lezing.gestart_op.isoformat(),
                "status": lezing.status,
                "aantallen": lezing.aantallen,
                "reden": lezing.foutmelding,
            }
            for soort, lezing in lezingen.items()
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
