"""Robottokens (ADR-005): maken, intrekken, controleren en de verloopwaarschuwing.

De waarde van een token bestaat alleen in het antwoord van `maak`; de database bewaart de prefix en de
SHA-256 van het hele token. Elke fout die de beheerder mag zien, is een TokenFout met een vaste tekst.
`controleer` is de controle per aanroep (ADR-005); de API (`app/api`) roept hem aan en werkt daarna
`laatst_gebruikt_op` bij.
"""

import base64
import hashlib
import hmac
import ipaddress
import re
import secrets
from datetime import timedelta

from flask import current_app
from sqlalchemy import func, select, update

from app.domein import log
from app.models import Robottoken, db

RECHTEN = (
    "site:importeren",
    "concepten:verwerken",
    "vakanties:importeren",
    "evenementen:importeren",
)
STANDAARD_DAGEN = 365
MAX_DAGEN = (
    1095  # shortcut: 3 jaar als 3 x 365 dagen; een schrikkeldag telt niet mee, strenger is veilig.
)
VOORVOEGSEL = "djp_"
LENGTE = (
    len(VOORVOEGSEL) + 8 + 52
)  # prefix van 8 tekens, geheim van 32 bytes in base32 zonder opvulling
NAAM = re.compile(r"[A-Za-z0-9_-]{2,100}")
MAX_ID = 2**31 - 1  # kolomtype integer


class TokenFout(Exception):
    """Een geweigerde handeling, met een tekst voor de beheerder."""


def _hash(waarde):
    return hashlib.sha256(waarde.encode()).hexdigest()


def _netwerk(tekst):
    """Een CIDR-reeks, of TokenFout. Een reeks breder dan /8 (IPv4) of /32 (IPv6) wordt geweigerd."""
    try:
        netwerk = ipaddress.ip_network(tekst.strip(), strict=True)
    except ValueError:
        raise TokenFout(
            f"'{tekst}' is geen geldige reeks. Gebruik CIDR zonder bits rechts van het masker, "
            "zoals 10.207.0.0/24."
        ) from None
    if netwerk.prefixlen < (8 if netwerk.version == 4 else 32):
        raise TokenFout(
            f"De reeks {netwerk} is te breed. Hij mag hooguit /8 (IPv4) of /32 (IPv6) zijn."
        )
    # ::ffff:0:0/96 bevat elk IPv4-adres; een reeks die erin valt of eromheen ligt, omzeilt de /8.
    if netwerk.version == 6 and netwerk.overlaps(ipaddress.ip_network("::ffff:0:0/96")):
        raise TokenFout(
            f"De reeks {netwerk} bevat IPv4-adressen in IPv6-vorm. Geef een IPv4-reeks op."
        )
    return netwerk


def maak(naam, rechten, whitelist, dagen, actor, nu):
    """Maakt een token en geeft zijn waarde, eenmalig. De aanroeper commit.

    `whitelist` leeg: de instelling KOPPELNET. `dagen` is None voor de standaard van 365 dagen.
    """
    naam = naam.strip()
    if not NAAM.fullmatch(naam):
        raise TokenFout("De naam is 2 tot 100 tekens: letters, cijfers, streepjes en underscores.")
    onbekend = sorted(set(rechten) - set(RECHTEN))
    if onbekend:
        raise TokenFout(f"Onbekend recht: {', '.join(onbekend)}. Kies uit {', '.join(RECHTEN)}.")
    if not rechten:
        raise TokenFout(f"Kies minstens één recht met --recht. Kies uit {', '.join(RECHTEN)}.")
    dagen = STANDAARD_DAGEN if dagen is None else dagen
    if not 1 <= dagen <= MAX_DAGEN:
        raise TokenFout(f"--dagen is een getal van 1 tot en met {MAX_DAGEN} (3 jaar).")
    reeksen = [_netwerk(w) for w in whitelist or [str(current_app.config["KOPPELNET"])]]
    if db.session.scalar(select(Robottoken.id).where(func.lower(Robottoken.naam) == naam.lower())):
        raise TokenFout(
            "Er is al een token met deze naam, ook een ingetrokken. Kies een andere naam."
        )

    prefix = base64.b32encode(secrets.token_bytes(5)).decode()
    waarde = VOORVOEGSEL + prefix + base64.b32encode(secrets.token_bytes(32)).decode().rstrip("=")
    token = Robottoken(
        naam=naam,
        prefix=prefix,
        tokenhash=_hash(waarde),
        rechten=sorted(set(rechten)),
        whitelist=[str(r) for r in reeksen],
        aangemaakt_op=nu,
        verloopt_op=nu + timedelta(days=dagen),
    )
    db.session.add(token)
    db.session.flush()
    log.schrijf(
        actor,
        "token.aangemaakt",
        [f"token:{token.id}"],
        {
            "naam": naam,
            "rechten": token.rechten,
            "whitelist": token.whitelist,
            "verloopt_op": token.verloopt_op.isoformat(),
        },
    )
    return waarde


def trek_in(token_id, actor, nu):
    """Trekt een token in. De aanroeper commit. Een onbekend of al ingetrokken token geeft TokenFout."""
    # Eén UPDATE ... RETURNING: twee beheerders tegelijk trekken het token niet twee keer in.
    naam = None
    if 0 < token_id <= MAX_ID:
        naam = db.session.scalar(
            update(Robottoken)
            .where(Robottoken.id == token_id, Robottoken.ingetrokken_op.is_(None))
            .values(ingetrokken_op=nu)
            .returning(Robottoken.naam)
        )
    if naam is None:
        raise TokenFout("Dit token bestaat niet of is al ingetrokken.")
    log.schrijf(actor, "token.ingetrokken", [f"token:{token_id}"], {"naam": naam})
    return naam


def trek_in_op_naam(naam, actor, nu):
    """Voor `flask token intrekken <naam>`; TokenFout als de naam niet bestaat."""
    token_id = db.session.scalar(
        select(Robottoken.id).where(func.lower(Robottoken.naam) == naam.strip().lower())
    )
    if token_id is None:
        raise TokenFout("Dit token bestaat niet of is al ingetrokken.")
    return trek_in(token_id, actor, nu)


def lijst():
    """Alle tokens, de oudste eerst. Nooit de waarde of de hash: de aanroeper leest alleen de velden
    die het scherm toont."""
    return db.session.scalars(select(Robottoken).order_by(Robottoken.id)).all()


def controleer(waarde, adres, recht, nu):
    """Controle per aanroep in de volgorde van ADR-005. Geeft (token, None) of (token of None, reden).

    De reden is `onbekend`, `verlopen`, `ingetrokken`, `ip` of `recht`; de aanroeper toont hem nooit aan
    de client, maar logt hem. De kop `X-Planner-Proxy` controleert de API vóór deze functie. `waarde`
    is None of leeg bij een ontbrekende kop: `onbekend`. `recht` is None als een route geen recht vraagt.
    """
    if not isinstance(waarde, str) or len(waarde) != LENGTE or not waarde.startswith(VOORVOEGSEL):
        return None, "onbekend"
    prefix = waarde[len(VOORVOEGSEL) : len(VOORVOEGSEL) + 8]
    token = db.session.scalar(select(Robottoken).where(Robottoken.prefix == prefix))
    if token is None or not hmac.compare_digest(token.tokenhash, _hash(waarde)):
        return None, "onbekend"
    if token.ingetrokken_op is not None:
        return token, "ingetrokken"
    if token.verloopt_op <= nu:
        return token, "verlopen"
    try:
        client = ipaddress.ip_address(adres)
    except ValueError:
        return token, "ip"
    if not any(client in ipaddress.ip_network(str(reeks)) for reeks in token.whitelist):
        return token, "ip"
    if recht is not None and recht not in token.rechten:
        return token, "recht"
    return token, None


def niet_ingetrokken():
    """De tokens die niet zijn ingetrokken, voor de statuspagina (ook een verlopen token: dat vraagt actie)."""
    return db.session.scalars(
        select(Robottoken).where(Robottoken.ingetrokken_op.is_(None)).order_by(Robottoken.id)
    ).all()
