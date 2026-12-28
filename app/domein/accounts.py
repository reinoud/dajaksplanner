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
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.domein import log
from app.models import Gebruiker, Passkey, Uitnodiging, db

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


def aantal_onleesbare_totp_geheimen():
    """Aantal accounts waarvan het TOTP-geheim niet met TOTP_SLEUTEL te ontsleutelen is (ADR-010).

    shortcut: een lus over alle geheimen, goed voor enkele tientallen accounts; bij veel meer
    accounts is een opgeslagen toestand nodig.
    """
    fernet = _fernet()
    aantal = 0
    for geheim in db.session.scalars(
        select(Gebruiker.totp_geheim).where(Gebruiker.totp_geheim.is_not(None))
    ):
        try:
            fernet.decrypt(geheim)
        except InvalidToken:
            aantal += 1
    return aantal


def _met_naam(naam):
    return func.lower(Gebruiker.naam) == naam.strip().lower()


def heeft_methode(gebruiker):
    """Of het account kan inloggen: een wachtwoord met TOTP of minstens één passkey."""
    return gebruiker.wachtwoordhash is not None or bool(gebruiker.passkeys)


def actor_van(gebruiker):
    """Het account als actor voor het log."""
    return log.Actor("account", gebruiker.id, gebruiker.naam, gebruiker.rol)


# Uitnodigen


def _nieuwe_code(gebruiker):
    """Zet een nieuwe eenmalige code voor dit account (een oude vervalt) en geeft de code terug."""
    code = secrets.token_urlsafe(32)
    uitnodiging = db.session.get(Uitnodiging, gebruiker.id)
    if uitnodiging is None:
        uitnodiging = Uitnodiging(gebruiker_id=gebruiker.id)
        db.session.add(uitnodiging)
    uitnodiging.code_hash = hash_code(code)
    uitnodiging.verloopt_op = nu() + UITNODIGING_GELDIG
    return code


def uitnodigen(naam, rol, actor):
    """Maakt een account zonder inlogmethode en geeft de eenmalige code terug.

    Bestaat de naam al zonder ingestelde methode, dan vervangt de nieuwe code de oude. Een account
    met een methode weigert: daarvoor is herstellen. Een geblokkeerd account weigert ook, en een
    andere rol dan die van het account ook: de rol wijzigt alleen via `rol_wijzigen` (ADR-015).
    """
    naam = naam.strip()
    if rol not in ROLLEN:
        raise AccountFout("Kies een rol: beheerder, bewerker of kijker.")
    if not 2 <= len(naam) <= 100 or not naam.isprintable():
        raise AccountFout("De naam is 2 tot 100 tekens lang en bevat geen stuurtekens.")
    gebruiker = db.session.scalar(select(Gebruiker).where(_met_naam(naam)).with_for_update())
    if gebruiker and heeft_methode(gebruiker):
        raise AccountFout(
            "Deze naam heeft al een account met een inlogmethode. Gebruik Herstellen."
        )
    if gebruiker and not gebruiker.actief:
        raise AccountFout("Dit account is geblokkeerd. Deblokkeer het eerst.")
    if gebruiker and gebruiker.rol != rol:
        raise AccountFout(
            f"Dit account heeft al de rol {gebruiker.rol}. Nodig opnieuw uit met die rol en "
            "wijzig de rol daarna bij Alle accounts."
        )
    try:
        if not gebruiker:
            gebruiker = Gebruiker(naam=naam, rol=rol)
            db.session.add(gebruiker)
            db.session.flush()
        code = _nieuwe_code(gebruiker)
        log.schrijf(actor, "gebruiker.uitgenodigd", [f"gebruiker:{gebruiker.id}"], {"rol": rol})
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
        actor_van(gebruiker),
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
    if not gebruiker.actief or (gebruiker.geblokkeerd_tot and gebruiker.geblokkeerd_tot > nu()):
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
        actor_van(gebruiker),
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
            actor_van(gebruiker),
            "gebruiker.vergrendeld",
            [f"gebruiker:{gebruiker.id}"],
            {"minuten": int(VERGRENDELTIJD.total_seconds() // 60)},
        )
    db.session.commit()


def gebruiker_voor_sessie(gebruiker_id, sessieversie):
    """Het account bij een sessie, of None als het weg of geblokkeerd is of de sessieversie niet klopt."""
    gebruiker = db.session.get(Gebruiker, gebruiker_id)
    if gebruiker is None or not gebruiker.actief or gebruiker.sessieversie != sessieversie:
        return None
    return gebruiker


# Accounts beheren (ADR-001, ADR-015). Elke functie hieronder vergrendelt eerst alle accounts en
# controleert onder dat slot dat de actor nog een actieve beheerder is.


def _kan_beheren(gebruiker):
    """Een actieve beheerder die kan inloggen, met een wachtwoord of een passkey."""
    return gebruiker.actief and gebruiker.rol == "beheerder" and heeft_methode(gebruiker)


def _weiger(tekst):
    db.session.rollback()
    raise AccountFout(tekst)


def _vergrendel(actor, doel_id):
    """Alle accounts op volgorde van id onder FOR UPDATE; geeft ze en het doelaccount.

    Dezelfde volgorde voor elke aanroeper voorkomt een deadlock. Een tweede beheerder wacht tot de
    eerste klaar is en ziet dan de nieuwe stand (populate_existing ververst al geladen objecten).
    """
    vraag = (
        select(Gebruiker)
        .options(selectinload(Gebruiker.passkeys))  # één extra query voor alle accounts
        .order_by(Gebruiker.id)
        .with_for_update()
    )
    alle = {g.id: g for g in db.session.scalars(vraag.execution_options(populate_existing=True))}
    # De CLI (iemand met servertoegang) is geen account en hoeft geen beheerder te zijn.
    if actor.soort == "account" and not (actor.id in alle and _kan_beheren(alle[actor.id])):
        _weiger("Je bent geen actieve beheerder meer.")
    if doel_id not in alle:
        _weiger("Dit account bestaat niet meer.")
    return alle, alle[doel_id]


def rol_wijzigen(gebruiker_id, rol, actor):
    """Zet de rol. Er blijft minstens één actieve beheerder die kan inloggen."""
    if rol not in ROLLEN:
        raise AccountFout("Kies een rol: beheerder, bewerker of kijker.")
    alle, doel = _vergrendel(actor, gebruiker_id)
    if doel.rol == rol:
        _weiger(f"{doel.naam} heeft al deze rol.")
    oud, doel.rol = doel.rol, rol
    if not any(_kan_beheren(g) for g in alle.values()):
        _weiger("Er moet minstens één actieve beheerder blijven. Maak eerst een andere beheerder.")
    log.schrijf(actor, "gebruiker.rol_gewijzigd", [f"gebruiker:{doel.id}"], {"rol": [oud, rol]})
    db.session.commit()


def _niet_zelf(doel, actor, wat):
    if doel.id == actor.id:
        _weiger(f"Je kunt je eigen account niet {wat}. Vraag een andere beheerder.")


def blokkeren(gebruiker_id, actor):
    """Blokkeert het account: geen inlog, sessies eindigen, een open uitnodiging vervalt."""
    _, doel = _vergrendel(actor, gebruiker_id)
    _niet_zelf(doel, actor, "blokkeren")
    if not doel.actief:
        _weiger(f"{doel.naam} is al geblokkeerd.")
    doel.actief = False
    doel.sessieversie += 1
    uitnodiging = db.session.get(Uitnodiging, doel.id)
    if uitnodiging:
        db.session.delete(uitnodiging)
    log.schrijf(actor, "gebruiker.geblokkeerd", [f"gebruiker:{doel.id}"])
    db.session.commit()


def deblokkeren(gebruiker_id, actor):
    """Heft een blokkade op; het account heeft zijn inlogmethode nog."""
    _, doel = _vergrendel(actor, gebruiker_id)
    if doel.actief:
        _weiger(f"{doel.naam} is niet geblokkeerd.")
    doel.actief = True
    log.schrijf(actor, "gebruiker.gedeblokkeerd", [f"gebruiker:{doel.id}"])
    db.session.commit()


def verwijderen(gebruiker_id, actor):
    """Verwijdert het account echt. Zijn naam blijft in het log via `actor_naam` en `gegevens`."""
    _, doel = _vergrendel(actor, gebruiker_id)
    _niet_zelf(doel, actor, "verwijderen")
    log.schrijf(
        actor,
        "gebruiker.verwijderd",
        [f"gebruiker:{doel.id}"],
        {"naam": doel.naam, "rol": doel.rol},
    )
    db.session.delete(doel)  # een open uitnodiging gaat mee (ON DELETE CASCADE)
    db.session.commit()


def herstellen(gebruiker_id, actor):
    """Trekt de inlogmethodes (wachtwoord, TOTP en passkeys) en sessies in en geeft een eenmalige
    link, zoals een uitnodiging."""
    _, doel = _vergrendel(actor, gebruiker_id)
    _niet_zelf(doel, actor, "herstellen")
    if not doel.actief:
        _weiger(f"{doel.naam} is geblokkeerd. Deblokkeer het eerst.")
    _wachtwoord_weg(doel)
    db.session.execute(delete(Passkey).where(Passkey.gebruiker_id == doel.id))
    doel.sessieversie += 1
    code = _nieuwe_code(doel)
    log.schrijf(actor, "gebruiker.hersteld", [f"gebruiker:{doel.id}"])
    db.session.commit()
    return code


def _wachtwoord_weg(gebruiker):
    gebruiker.wachtwoordhash = None
    gebruiker.totp_geheim = None
    gebruiker.laatste_totp_stap = None
    gebruiker.mislukte_pogingen = 0
    gebruiker.geblokkeerd_tot = None


# Eigen inlogmethodes in Profiel (ADR-001). Elke functie vergrendelt eerst het eigen account en
# controleert onder dat slot dat de sessie nog geldt.


def eigen_account(gebruiker_id, sessieversie):
    """Het eigen account onder FOR UPDATE, vers uit de database; AccountFout als de sessie niet meer
    geldt (geblokkeerd, hersteld of ingetrokken terwijl dit verzoek wachtte)."""
    vraag = select(Gebruiker).where(Gebruiker.id == gebruiker_id).with_for_update()
    gebruiker = db.session.scalar(vraag.execution_options(populate_existing=True))
    if gebruiker is None or not gebruiker.actief or gebruiker.sessieversie != sessieversie:
        _weiger("Je sessie is niet meer geldig. Log opnieuw in.")
    return gebruiker


def _passkeys_van(gebruiker):
    return list(
        db.session.scalars(
            select(Passkey).where(Passkey.gebruiker_id == gebruiker.id).order_by(Passkey.id)
        )
    )


def wachtwoord_toevoegen(gebruiker_id, sessieversie, wachtwoord, herhaling, totp_code, geheim):
    """Voegt wachtwoord met TOTP toe naast de passkey. `geheim` is het TOTP-geheim dat de pagina toonde.

    Pas na een juiste code uit de authenticator-app slaat het op. Gooit AccountFout met de tekst
    per veld.
    """
    gebruiker = eigen_account(gebruiker_id, sessieversie)
    if gebruiker.wachtwoordhash is not None:
        _weiger("Je hebt al een wachtwoord met authenticator-app.")
    velden = controleer_wachtwoord(gebruiker, wachtwoord, herhaling)
    stap = totp_stap(geheim, totp_code, None)
    if not velden and stap is None:
        velden = {"code": "Deze code klopt niet. Probeer de volgende code uit de app."}
    if velden:
        db.session.rollback()
        raise AccountFout("Controleer de gemarkeerde velden.", velden)
    gebruiker.wachtwoordhash = _hasher.hash(wachtwoord)
    gebruiker.totp_geheim = _fernet().encrypt(geheim.encode())
    gebruiker.laatste_totp_stap = stap
    log.schrijf(
        actor_van(gebruiker),
        "gebruiker.methode_toegevoegd",
        [f"gebruiker:{gebruiker.id}"],
        {"methode": "wachtwoord"},
    )
    db.session.commit()


def methode_intrekken(gebruiker_id, sessieversie, passkey_id):
    """Trekt een passkey in, of (passkey_id None) het wachtwoord met TOTP.

    Er blijft minstens één volledige methode. Alle sessies van het account eindigen: de sessieversie
    gaat omhoog; de aanroeper zet de nieuwe versie in de eigen sessie. Geeft de nieuwe versie.
    """
    gebruiker = eigen_account(gebruiker_id, sessieversie)
    passkeys = _passkeys_van(gebruiker)
    if len(passkeys) + (gebruiker.wachtwoordhash is not None) < 2:
        _weiger("Dit is je enige inlogmethode. Voeg eerst een andere toe.")
    if passkey_id is None:
        if gebruiker.wachtwoordhash is None:
            _weiger("Je hebt geen wachtwoord met authenticator-app.")
        _wachtwoord_weg(gebruiker)
        soort = "wachtwoord"
    else:
        passkey = next((p for p in passkeys if p.id == passkey_id), None)
        if passkey is None:
            _weiger("Deze passkey bestaat niet.")
        db.session.delete(passkey)
        soort = "passkey"
    gebruiker.sessieversie += 1
    nieuw = gebruiker.sessieversie
    log.schrijf(
        actor_van(gebruiker),
        "gebruiker.methode_ingetrokken",
        [f"gebruiker:{gebruiker.id}"],
        {"methode": soort},
    )
    db.session.commit()
    return nieuw
