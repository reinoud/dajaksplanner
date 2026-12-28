"""Instellingen uit de omgeving (ADR-009). Eén keer gelezen bij het starten.

Een ontbrekende of ongeldige waarde geeft een ConfigFout die de variabele noemt, nooit de waarde.
"""

import logging
import os
from datetime import datetime, timedelta
from ipaddress import ip_network
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cryptography.fernet import Fernet


class ConfigFout(RuntimeError):
    pass


DIENSTEN = ("web", "api", "worker")
OMGEVINGEN = ("productie", "ontwikkeling", "test")


def _lees(naam, standaard=None):
    """Leest NAAM, of het bestand uit NAAM_FILE (Docker secret)."""
    pad = os.environ.get(f"{naam}_FILE")
    if pad:
        try:
            with open(pad) as f:
                return f.read().strip()
        except OSError:
            raise ConfigFout(
                f"{naam}_FILE verwijst naar een bestand dat niet te lezen is"
            ) from None
    return os.environ.get(naam, standaard)


def _verplicht(naam):
    waarde = _lees(naam)
    if not waarde:
        raise ConfigFout(f"{naam} ontbreekt in de omgeving")
    return waarde


def laad():
    """Geeft de Flask-instellingen voor de dienst uit DIENST, of gooit ConfigFout."""
    omgeving = _lees("APP_OMGEVING", "productie")
    if omgeving not in OMGEVINGEN:
        raise ConfigFout(f"APP_OMGEVING moet een van {', '.join(OMGEVINGEN)} zijn")
    dienst = _lees("DIENST", "web")
    if dienst not in DIENSTEN:
        raise ConfigFout(f"DIENST moet een van {', '.join(DIENSTEN)} zijn")
    log_niveau = _lees("LOG_NIVEAU", "INFO")
    if log_niveau not in logging.getLevelNamesMapping():
        raise ConfigFout("LOG_NIVEAU moet een logniveau zijn zoals INFO")

    instellingen = {
        "APP_OMGEVING": omgeving,
        "DIENST": dienst,
        "LOG_NIVEAU": log_niveau,
        "APP_VERSIE": _lees("APP_VERSIE", "ontwikkeling"),
        "SQLALCHEMY_DATABASE_URI": _verplicht("DATABASE_URL"),
        # Geen parameters in een SQL-fout en een korte time-out, zodat /health/ready niet blijft hangen.
        "SQLALCHEMY_ENGINE_OPTIONS": {
            "hide_parameters": True,
            "connect_args": {"connect_timeout": 3},
        },
    }
    tz = _lees("TZ", "Europe/Amsterdam")
    try:
        instellingen["TZ"] = ZoneInfo(tz)
        if dienst == "worker":
            instellingen["OPSCHOON_TIJDSTIP"] = datetime.strptime(
                _lees("OPSCHOON_TIJDSTIP", "04:00"), "%H:%M"
            ).time()
    except ZoneInfoNotFoundError, ValueError:
        raise ConfigFout(
            "TZ moet een tijdzone zijn en OPSCHOON_TIJDSTIP een tijd als 04:00"
        ) from None
    if dienst == "worker":
        return instellingen

    try:
        proxy_hops = int(_lees("PROXY_HOPS", "1"))
    except ValueError:
        proxy_hops = -1
    if proxy_hops < 0:  # negatief laat ProxyFix een adres kiezen dat de client meestuurt
        raise ConfigFout("PROXY_HOPS moet een geheel getal van 0 of hoger zijn")
    instellingen["PROXY_HOPS"] = proxy_hops

    if dienst == "api":
        # Traefik zet dit als kop X-Planner-Proxy; zonder de waarde antwoordt de API 404 (ADR-013).
        proxy_geheim = _verplicht("API_PROXY_GEHEIM")
        if len(proxy_geheim) < 32:
            raise ConfigFout("API_PROXY_GEHEIM moet minstens 32 tekens lang zijn")
        instellingen["API_PROXY_GEHEIM"] = proxy_geheim
        return instellingen

    basis_url = _verplicht("BASIS_URL").rstrip("/")
    if omgeving == "productie" and not basis_url.startswith("https://"):
        raise ConfigFout("BASIS_URL moet in productie met https:// beginnen")
    # De routers van Traefik gebruiken DOMEIN; de applicatie BASIS_URL (ADR-013).
    if _verplicht("DOMEIN") != urlsplit(basis_url).hostname:
        raise ConfigFout("DOMEIN moet gelijk zijn aan de host uit BASIS_URL")
    if omgeving == "productie" and not _lees("TRAEFIK_CERTRESOLVER"):
        raise ConfigFout("TRAEFIK_CERTRESOLVER ontbreekt in de omgeving (verplicht in productie)")

    host = urlsplit(basis_url).hostname
    rp_id = _lees("WEBAUTHN_RP_ID") or host
    # Een passkey hoort bij de host of een domein daarboven (WebAuthn); een ander domein werkt niet.
    # Een domein erboven heeft minstens één punt; een losse topdomeinnaam weigert de browser.
    if rp_id != host and ("." not in rp_id or not host.endswith(f".{rp_id}")):
        raise ConfigFout("WEBAUTHN_RP_ID moet de host uit BASIS_URL zijn of een domein daarvan")

    try:
        koppelnet = ip_network(_lees("KOPPELNET", "10.207.0.0/24"))
    except ValueError:
        raise ConfigFout("KOPPELNET moet een netwerk in CIDR zijn, zoals 10.207.0.0/24") from None

    totp_sleutel = _verplicht("TOTP_SLEUTEL")
    try:
        Fernet(totp_sleutel)
    except ValueError:
        raise ConfigFout("TOTP_SLEUTEL is geen geldige Fernet-sleutel") from None
    secret_key = _verplicht("SECRET_KEY")
    if len(secret_key) < 32:
        raise ConfigFout("SECRET_KEY moet minstens 32 tekens lang zijn")

    conceptenschakelaar = _lees("CONCEPTEN_INGESCHAKELD", "uit")
    if conceptenschakelaar not in ("aan", "uit"):
        raise ConfigFout("CONCEPTEN_INGESCHAKELD moet aan of uit zijn")

    instellingen.update(
        CONCEPTEN_INGESCHAKELD=conceptenschakelaar,
        BASIS_URL=basis_url,
        WEBAUTHN_RP_ID=rp_id,
        KOPPELNET=koppelnet,
        SECRET_KEY=secret_key,
        TOTP_SLEUTEL=totp_sleutel,
        SESSION_COOKIE_SECURE=basis_url.startswith("https://"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    )
    return instellingen
