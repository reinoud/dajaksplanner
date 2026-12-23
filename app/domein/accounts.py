"""Accounts: uitnodigen, het eerste wachtwoord met TOTP instellen en inloggen (ADR-001, ADR-015).

Elke fout die de gebruiker mag zien, is een AccountFout met een vaste tekst. Bij inloggen is er
maar één uitkomst voor een mislukking (None), zodat de aanroeper niets kan verraden.
"""

import base64
import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken
from flask import current_app
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.domein import log
from app.models import Gebruiker, Uitnodiging, db

ROLLEN = ("beheerder", "bewerker", "kijker")
UITNODIGING_GELDIG = timedelta(hours=24)
MAX_POGINGEN = 5
VERGRENDELTIJD = timedelta(minutes=15)
TOTP_INTERVAL = 30

_hasher = PasswordHasher()
# Bij een onbekende naam rekenen we deze hash door, zodat de duur niets verraadt.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


class AccountFout(Exception):
    """Een geweigerde handeling. `velden` koppelt een tekst aan een formulierveld."""

    def __init__(self, tekst, velden=None):
        super().__init__(tekst)
        self.velden = velden or {}


class LinkOngeldig(AccountFout):
    """Onbekend, gebruikt en verlopen zijn voor de bezoeker niet te onderscheiden."""


def nu():
    """De klok van dit hoofdstuk; tests zetten hem vast."""
    return datetime.now(UTC)


def hash_code(code):
    return hashlib.sha256(code.encode()).hexdigest()


def _fernet():
    return Fernet(current_app.config["TOTP_SLEUTEL"])


def _met_naam(naam):
    return func.lower(Gebruiker.naam) == naam.strip().lower()


def _actor(gebruiker):
    return log.Actor("account", gebruiker.id, gebruiker.naam)


# Uitnodigen


def uitnodigen(naam, rol, actor):
    """Maakt een account zonder inlogmethode en geeft de eenmalige code terug.

    Bestaat de naam al zonder ingestelde methode, dan vervangt de nieuwe code de oude. Een account
    met een methode weigert: herstel komt met M1-05.
    """
    naam = naam.strip()
    if rol not in ROLLEN:
        raise AccountFout("Kies een rol: beheerder, bewerker of kijker.")
    if not 2 <= len(naam) <= 100 or not naam.isprintable():
        raise AccountFout("De naam is 2 tot 100 tekens lang en bevat geen stuurtekens.")
    gebruiker = db.session.scalar(select(Gebruiker).where(_met_naam(naam)).with_for_update())
    if gebruiker and gebruiker.wachtwoordhash:
        raise AccountFout("Deze naam heeft al een account met een inlogmethode.")
    if gebruiker:
        gebruiker.rol = rol
    else:
        gebruiker = Gebruiker(naam=naam, rol=rol)
        db.session.add(gebruiker)
        db.session.flush()
    code = secrets.token_urlsafe(32)
    uitnodiging = db.session.get(Uitnodiging, gebruiker.id)
    if uitnodiging is None:
        uitnodiging = Uitnodiging(gebruiker_id=gebruiker.id)
        db.session.add(uitnodiging)
    uitnodiging.code_hash = hash_code(code)
    uitnodiging.verloopt_op = nu() + UITNODIGING_GELDIG
    log.schrijf(actor, "gebruiker.uitgenodigd", [f"gebruiker:{gebruiker.id}"], {"rol": rol})
    try:
        db.session.commit()
    except IntegrityError:  # twee uitnodigingen voor dezelfde nieuwe naam tegelijk
        db.session.rollback()
        raise AccountFout("Deze naam bestaat al.") from None
    return code


def uitnodiging_gebruiker(code, vergrendelen=False):
    """Het account bij een geldige, ongebruikte code, of LinkOngeldig."""
    vraag = select(Uitnodiging).where(Uitnodiging.code_hash == hash_code(code))
    uitnodiging = db.session.scalar(vraag.with_for_update() if vergrendelen else vraag)
    if uitnodiging is None or uitnodiging.verloopt_op <= nu():
        db.session.rollback()
        raise LinkOngeldig("Deze link is ongeldig, verlopen of al gebruikt.")
    return db.session.get(Gebruiker, uitnodiging.gebruiker_id)


# Wachtwoord en TOTP


def totp_geheim_voor(code):
    """Het TOTP-geheim dat bij deze uitnodiging hoort.

    Afgeleid met HMAC uit TOTP_SLEUTEL en de hash van de code, zodat GET en POST hetzelfde geheim
    zien zonder dat de browser of de database er iets van bewaart. Zonder de sleutel is het niet
    te raden. 20 bytes geven 32 tekens base32.
    """
    sleutel = current_app.config["TOTP_SLEUTEL"].encode()
    # Vaste context: dezelfde sleutel dient ook als Fernet-sleutel.
    bericht = b"totp-uitnodiging:" + hash_code(code).encode()
    digest = hmac.new(sleutel, bericht, hashlib.sha256).digest()[:20]
    return base64.b32encode(digest).decode()


def totp_uri(geheim, naam):
    return pyotp.TOTP(geheim).provisioning_uri(name=naam, issuer_name="Dajaks jaarplanner")


def totp_stap(geheim, code, laatste_stap):
    """De tijdstap waarbij de code hoort (één stap marge), of None.

    Een stap telt maar één keer: alleen stappen na de laatst gebruikte. Alleen zes ASCII-cijfers
    worden vergeleken.
    """
    code = code.strip()
    if not re.fullmatch(r"\d{6}", code, re.ASCII):
        return None
    totp = pyotp.TOTP(geheim, interval=TOTP_INTERVAL)
    huidig = int(nu().timestamp()) // TOTP_INTERVAL
    for stap in (huidig - 1, huidig, huidig + 1):
        if laatste_stap is not None and stap <= laatste_stap:
            continue
        if hmac.compare_digest(totp.at(stap * TOTP_INTERVAL), code):
            return stap
    return None


def controleer_wachtwoord(gebruiker, wachtwoord, herhaling):
    """Geeft de tekst bij het veld waar het misgaat, of een leeg woordenboek."""
    if not 12 <= len(wachtwoord) <= 128:
        return {"wachtwoord": "Het wachtwoord is 12 tot 128 tekens lang."}
    if wachtwoord.casefold() == gebruiker.naam.casefold():
        return {"wachtwoord": "Het wachtwoord mag niet gelijk zijn aan je naam."}
    if wachtwoord != herhaling:
        return {"herhaling": "De twee wachtwoorden zijn niet gelijk."}
    return {}


def instellen(code, wachtwoord, herhaling, totp_code):
    """Stelt wachtwoord en TOTP in via een uitnodiging en verbruikt de link.

    Pas na een juiste TOTP-code uit de authenticator-app slaat het account op. Geeft het account,
    of gooit AccountFout met de tekst per veld, of LinkOngeldig.
    """
    gebruiker = uitnodiging_gebruiker(code, vergrendelen=True)
    velden = controleer_wachtwoord(gebruiker, wachtwoord, herhaling)
    geheim = totp_geheim_voor(code)
    stap = totp_stap(geheim, totp_code, None)
    if not velden and stap is None:
        velden = {"code": "Deze code klopt niet. Probeer de volgende code uit de app."}
    if velden:
        db.session.rollback()
        raise AccountFout("Controleer de gemarkeerde velden.", velden)
    gebruiker.wachtwoordhash = _hasher.hash(wachtwoord)
    gebruiker.totp_geheim = _fernet().encrypt(geheim.encode())
    gebruiker.laatste_totp_stap = stap
    db.session.delete(db.session.get(Uitnodiging, gebruiker.id))
    log.schrijf(
        _actor(gebruiker),
        "gebruiker.ingelogd",
        [f"gebruiker:{gebruiker.id}"],
        {"methode": "uitnodiging"},
    )
    db.session.commit()
    return gebruiker


# Inloggen


def inloggen(naam, wachtwoord, code):
    """Geeft het account als naam, wachtwoord en TOTP-code kloppen, anders None.

    Er is één mislukking voor alle oorzaken: onbekende naam, fout wachtwoord, foute of
    hergebruikte code en een vergrendeld account. Bij een onbekende naam rekent de functie toch
    een hash door. Een mislukte poging van een bekend account telt; de vijfde vergrendelt het
    voor 15 minuten, ook voor de juiste combinatie.
    """
    gebruiker = db.session.scalar(select(Gebruiker).where(_met_naam(naam)).with_for_update())
    bekend = gebruiker is not None and gebruiker.wachtwoordhash is not None
    try:
        wachtwoord_juist = _hasher.verify(
            gebruiker.wachtwoordhash if bekend else _DUMMY_HASH, wachtwoord
        )
    except VerificationError, InvalidHashError:
        wachtwoord_juist = False
    if not bekend:
        db.session.rollback()
        return None
    if gebruiker.geblokkeerd_tot is not None and gebruiker.geblokkeerd_tot > nu():
        db.session.rollback()
        return None
    stap = None
    if wachtwoord_juist:
        try:
            geheim = _fernet().decrypt(gebruiker.totp_geheim).decode()
            stap = totp_stap(geheim, code, gebruiker.laatste_totp_stap)
        except InvalidToken:  # TOTP_SLEUTEL gewijzigd: gewone melding, geen serverfout
            pass
    if stap is None:
        _mislukt(gebruiker)
        return None
    if _hasher.check_needs_rehash(gebruiker.wachtwoordhash):
        gebruiker.wachtwoordhash = _hasher.hash(wachtwoord)
    gebruiker.laatste_totp_stap = stap
    gebruiker.mislukte_pogingen = 0
    log.schrijf(
        _actor(gebruiker),
        "gebruiker.ingelogd",
        [f"gebruiker:{gebruiker.id}"],
        {"methode": "wachtwoord"},
    )
    db.session.commit()
    return gebruiker


def _mislukt(gebruiker):
    gebruiker.mislukte_pogingen += 1
    if gebruiker.mislukte_pogingen >= MAX_POGINGEN:
        gebruiker.mislukte_pogingen = 0
        gebruiker.geblokkeerd_tot = nu() + VERGRENDELTIJD
        log.schrijf(
            _actor(gebruiker),
            "gebruiker.vergrendeld",
            [f"gebruiker:{gebruiker.id}"],
            {"minuten": int(VERGRENDELTIJD.total_seconds() // 60)},
        )
    db.session.commit()


def gebruiker_voor_sessie(gebruiker_id, sessieversie):
    """Het account bij een sessie, of None als het weg is of de sessieversie niet meer klopt."""
    gebruiker = db.session.get(Gebruiker, gebruiker_id)
    if gebruiker is None or gebruiker.sessieversie != sessieversie:
        return None
    return gebruiker
