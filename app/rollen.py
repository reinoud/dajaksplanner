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
BEWERKER_TOEGESTAAN = KIJKER_TOEGESTAAN | frozenset()  # eigen endpoints volgen met de planning


def mag(rol, endpoint):
    """Of een account met deze rol dit endpoint mag openen. Een onbekende rol mag niets."""
    if rol == "beheerder":
        return True
    if rol == "bewerker":
        return endpoint in BEWERKER_TOEGESTAAN
    if rol == "kijker":
        return endpoint in KIJKER_TOEGESTAAN
    return False
