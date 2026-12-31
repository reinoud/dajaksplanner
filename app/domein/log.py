"""Het log (ADR-006): `schrijf` is de enige functie die een logregel maakt."""

from typing import NamedTuple

from app.models import Logregel, db


class Actor(NamedTuple):
    """Wie handelt. De naam wordt bij het schrijven vastgelegd, ook als het account later verdwijnt."""

    soort: str  # account, token, taak of cli
    id: int | None
    naam: str
    rol: str | None = None  # de rol van een account; de aanroeper vult haar (`accounts.actor_van`)


CLI = Actor("cli", None, "cli")

# Van deze velden komt de waarde nooit in het log, alleen "gewijzigd".
VERBODEN = frozenset({"wachtwoord", "totp_geheim", "tokenwaarde", "organisator"})

# Elke actiecode staat in precies één log; tests/test_log.py bewaakt dat.
# Een feestdag voegt alleen de worker toe (`feestdag.aangevuld`: één regel per run met aantallen). Hetzelfde
# geldt voor ideeën (`idee.aangevuld`: één regel per run of opslag, alleen als er iets veranderde).
PLANNING = frozenset(
    {
        "vakantie.toegevoegd",
        "vakantie.gewijzigd",
        "vakantie.verwijderd",
        "evenement.toegevoegd",
        "evenement.gewijzigd",
        "evenement.verwijderd",
        "feestdag.aangevuld",
        "feestdag.gewijzigd",
        "feestdag.verwijderd",
        "tocht.toegevoegd",
        "tocht.gewijzigd",
        "tocht.verwijderd",
        "vaste_activiteit.toegevoegd",
        "vaste_activiteit.gewijzigd",
        "vaste_activiteit.verwijderd",
        "idee.aangevuld",
        "planning.geimporteerd",
        "activiteit.toegevoegd",
        "activiteit.gewijzigd",
        "activiteit.meegeschoven",
        "activiteit.dit_jaar_niet",
        "activiteit.toch_gepland",
        "activiteit.status_gewijzigd",
        "activiteit.verwijderd",
        "concept.klaargezet",
        "concept.heropend",
        "concept.terug_op_klaar",
        "concept.proef",
        "concept.gelukt",
        "concept.mislukt",
        "concept.onzeker",
    }
)
# Het filter "Vaste gegevens door bewerkers" van het planningslog (ADR-006): acties op vaste
# activiteiten, vakanties, evenementen en feestdagen.
VASTE_GEGEVENS = frozenset(
    a
    for a in PLANNING
    if a.split(".")[0] in {"vaste_activiteit", "vakantie", "evenement", "feestdag"}
)
TECHNISCH = frozenset(
    {
        "gebruiker.uitgenodigd",
        "gebruiker.ingelogd",
        "gebruiker.vergrendeld",
        "gebruiker.rol_gewijzigd",
        "gebruiker.geblokkeerd",
        "gebruiker.gedeblokkeerd",
        "gebruiker.verwijderd",
        "gebruiker.hersteld",
        "gebruiker.methode_toegevoegd",
        "gebruiker.methode_ingetrokken",
        "opschoning.uitgevoerd",
        "token.aangemaakt",
        "token.ingetrokken",
        "api.geweigerd",
        "site.lezen_aangevraagd",
    }
)


def _schoon(gegevens):
    """Vervangt verboden velden op elk niveau, zonder onderscheid in hoofdletters."""
    if isinstance(gegevens, dict):
        return {
            k: "gewijzigd" if str(k).lower() in VERBODEN else _schoon(v)
            for k, v in gegevens.items()
        }
    if isinstance(gegevens, list):
        return [_schoon(v) for v in gegevens]
    return gegevens


def schrijf(actor, actie, verwijzingen, gegevens=None):
    """Voegt een logregel toe aan de lopende transactie; de aanroeper commit.

    `gegevens` bevat oud en nieuw per gewijzigd veld, bijvoorbeeld
    {"rol": {"oud": "kijker", "nieuw": "bewerker"}}. Een verboden veld wordt op elk niveau
    vervangen door "gewijzigd". Een onbekende actiecode geeft ValueError.
    """
    if actie not in PLANNING | TECHNISCH:
        raise ValueError(f"onbekende actiecode: {actie}")
    gegevens = _schoon(gegevens or {})
    db.session.add(
        Logregel(
            actor_soort=actor.soort,
            actor_id=actor.id,
            actor_naam=actor.naam,
            actor_rol=actor.rol if actor.soort == "account" else None,
            actie=actie,
            verwijzingen=list(verwijzingen),
            gegevens=gegevens,
        )
    )
