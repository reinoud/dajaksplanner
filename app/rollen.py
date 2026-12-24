"""Rollen en standaard geweigerd (ADR-015).

Een nieuwe route is dicht voor bewerker en kijker tot zijn endpoint hier bewust in een lijst staat.
De beheerder mag alles. De open endpoints (inloggen, uitnodiging, health, static) vallen buiten
deze controle: zie `app/inloggen.py`.
"""

# Profiel: eigen inlogmethodes beheren (ADR-015, ADR-001).
PROFIEL = frozenset(
    {
        "profiel.profiel",
        "profiel.opnieuw",
        "profiel.passkey_opties",
        "profiel.passkey",
        "profiel.wachtwoord",
        "profiel.intrekken",
    }
)
KIJKER_TOEGESTAAN = frozenset({"web.start", "inloggen.uitloggen"}) | PROFIEL
# Vakanties, evenementen en feestdagen (M2-06). De wekelijkse tochten (`gegevens.tocht_*`) staan hier
# bewust niet: alleen de beheerder, ook voor de lijst. Een feestdag voegt alleen de worker toe.
VASTE_GEGEVENS = frozenset(
    {
        f"gegevens.{soort}_{actie}"
        for soort in ("vakantie", "evenement")
        for actie in ("lijst", "toevoegen", "wijzigen", "verwijderen")
    }
    | {f"gegevens.feestdag_{actie}" for actie in ("lijst", "wijzigen", "verwijderen")}
)
# Vaste activiteiten (M2-07): bewerker en beheerder; de kijker niets.
VASTE_ACTIVITEITEN = frozenset(
    f"vaste_activiteiten.{actie}" for actie in ("lijst", "toevoegen", "wijzigen", "verwijderen")
)
BEWERKER_TOEGESTAAN = (
    KIJKER_TOEGESTAAN | VASTE_GEGEVENS | VASTE_ACTIVITEITEN
)  # meer volgt met M2-08


def mag(rol, endpoint):
    """Of een account met deze rol dit endpoint mag openen. Een onbekende rol mag niets."""
    if rol == "beheerder":
        return True
    if rol == "bewerker":
        return endpoint in BEWERKER_TOEGESTAAN
    if rol == "kijker":
        return endpoint in KIJKER_TOEGESTAAN
    return False
