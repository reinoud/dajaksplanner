"""Rollen en standaard geweigerd (ADR-015).

Een nieuwe route is dicht voor bewerker en kijker tot zijn endpoint hier bewust in een lijst staat.
De beheerder mag alles. De open endpoints (inloggen, uitnodiging, health, static) vallen buiten
deze controle: zie `app/inloggen.py`.
"""

KIJKER_TOEGESTAAN = frozenset({"web.start", "inloggen.uitloggen"})  # Profiel volgt met M1-06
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
