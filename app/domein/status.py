"""De status van de installatie (ADR-010): één functie voor /status en /status.json.

Alleen wat ADR-010 noemt. Geen omgevingswaarden behalve de stand van CONCEPTEN_INGESCHAKELD.
De lezingen van de vakanties (M3-03), de evenementen (M3-05) en de site (M4-08), en de opdrachten en activiteiten
voor concepten (M4-08) staan erin.
"""

from datetime import timedelta

from flask import current_app
from sqlalchemy import func, select, text

from app.domein.accounts import aantal_onleesbare_totp_geheimen
from app.domein.tokens import niet_ingetrokken
from app.models import Activiteit, Opdracht, Taakrun, db
from app.taken import MAX_LEEFTIJD
from app.web import HEAD

WAARSCHUWING = timedelta(days=31)  # ADR-005, ADR-010
OPDRACHT_OPEN = timedelta(minutes=10)  # ADR-010: een open opdracht langer dan dit is vastgelopen
OP_CONCEPT = timedelta(days=30)  # ADR-010, ADR-012: Concept dat blijft liggen
# Per bron: de taak in `taakrun`, het woord in de tekst, hoe oud de laatste geslaagde lezing mag zijn en die
# termijn in woorden. ADR-010 noemt 3 dagen voor de vakanties; Uit Dordrecht leest eens per week (ADR-017, die
# voorgaat), dus daar 8 dagen. De site leest elk uur (`LEES_INTERVAL` 60 in de compose-bestanden): 3 uur is 3 keer
# dat interval. De planner kent `LEES_INTERVAL` van de container niet; de grens blijft vast, ook bij een ander
# interval (besluit van de stakeholder, ADR-010 v1.5.1, #204).
LEZINGEN = {
    "vakanties": ("lezen_rijksoverheid", timedelta(days=3), "3 dagen"),
    "evenementen": ("lezen_uitdordrecht", timedelta(days=8), "8 dagen"),
    "site": ("lezen_wordpress", timedelta(hours=3), "3 uur"),
}


def _laatste_run(taak):
    return db.session.scalar(
        select(Taakrun)
        .where(Taakrun.taak == taak)
        .order_by(Taakrun.gestart_op.desc(), Taakrun.id.desc())
        .limit(1)
    )


def _concepten(nu):
    """De opdrachten van activiteiten die op concept staan, geteld per soort, en hoeveel er te lang liggen.
    Een opdracht van een activiteit die is teruggezet op klaar telt niet meer mee: die vraagt niets van de beheerder."""
    op_concept = Activiteit.status == "concept"
    soort = func.coalesce(Opdracht.uitkomst, "open")
    per_soort = dict(
        db.session.execute(
            select(soort, func.count())
            .join(Activiteit, Activiteit.id == Opdracht.activiteit_id)
            .where(op_concept)
            .group_by(soort)
        ).all()
    )
    return {
        "open": per_soort.get("open", 0),
        "mislukt": per_soort.get("mislukt", 0),
        "onzeker": per_soort.get("onzeker", 0),
        "open_te_lang": db.session.scalar(
            select(func.count())
            .select_from(Opdracht)
            .join(Activiteit, Activiteit.id == Opdracht.activiteit_id)
            .where(
                op_concept, Opdracht.uitkomst.is_(None), Opdracht.geopend_op < nu - OPDRACHT_OPEN
            )
        ),
        "te_lang_op_concept": db.session.scalar(
            select(func.count()).where(op_concept, Activiteit.concept_sinds < nu - OP_CONCEPT)
        ),
    }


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
    for soort, (taak, leeftijd, termijn) in LEZINGEN.items():
        lezing = lezingen[soort] = _laatste_run(taak)
        if lezing is not None and lezing.status == "mislukt":
            # De reden komt uit de vaste lijst van de API (ADR-012), nooit uit de bron of de omgeving.
            tekst = f"De laatste lezing van de {soort} is mislukt ({lezing.foutmelding})."
        elif lezing is not None and nu - lezing.gestart_op > leeftijd:
            tekst = f"{'De site is' if soort == 'site' else f'De {soort} zijn'} langer dan {termijn} niet gelezen."
        else:
            continue
        waarschuwingen.append({"niveau": "waarschuwing", "tekst": tekst})

    concepten = _concepten(nu)
    for aantal, een, meer in (
        (
            concepten["open_te_lang"],
            "is al langer dan 10 minuten open",
            "zijn al langer dan 10 minuten open",
        ),
        (concepten["mislukt"], "is mislukt", "zijn mislukt"),
        (concepten["onzeker"], "is onzeker", "zijn onzeker"),
    ):
        if aantal:
            zin = (
                f"1 opdracht voor een concept {een}."
                if aantal == 1
                else f"{aantal} opdrachten voor een concept {meer}."
            )
            waarschuwingen.append({"niveau": "waarschuwing", "tekst": zin})
    if concepten["te_lang_op_concept"]:
        n = concepten["te_lang_op_concept"]
        waarschuwingen.append(
            {
                "niveau": "waarschuwing",
                "tekst": ("1 activiteit staat" if n == 1 else f"{n} activiteiten staan")
                + " al langer dan 30 dagen op concept.",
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
        "concepten": concepten,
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
