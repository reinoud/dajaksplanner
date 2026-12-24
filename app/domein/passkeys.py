"""Passkeys (WebAuthn, ADR-001): opties, controle van het antwoord en de challenge die één keer geldt.

Een passkey is een discoverable credential met user verification (beide verplicht). De challenge
staat in de ondertekende sessiecookie en geldt 5 minuten; elk gebruik staat als SHA-256 in
`gebruikte_challenge`, zodat een bewaarde kopie van de cookie niet nog eens werkt. Elke mislukking
bij het inloggen is voor de aanroeper hetzelfde: None.
"""

import hashlib
from datetime import timedelta
from urllib.parse import urlsplit

from flask import current_app
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.domein import accounts, log
from app.models import Gebruiker, GebruikteChallenge, Passkey, Uitnodiging, db

CHALLENGE_GELDIG = timedelta(minutes=5)
MAX_PER_ACCOUNT = 20  # een grens op het aantal rijen dat één account kan aanmaken
REGISTREREN_MISLUKT = "De passkey kon niet worden geregistreerd. Probeer het opnieuw."


def _weiger(tekst):
    db.session.rollback()
    raise accounts.AccountFout(tekst)


def _rp():
    """(rp_id, origin) voor WebAuthn."""
    basis = urlsplit(current_app.config["BASIS_URL"])
    return current_app.config["WEBAUTHN_RP_ID"], f"{basis.scheme}://{basis.netloc}"


def challenge_gebruiken(challenge):
    """Legt de challenge vast en commit; False als hij al gebruikt is. Aanroeper weigert eerst te oude."""
    digest = hashlib.sha256(challenge).digest()
    nieuw = db.session.scalar(
        insert(GebruikteChallenge)
        .values(challenge=digest, gebruikt_op=accounts.nu())
        .on_conflict_do_nothing()
        .returning(GebruikteChallenge.challenge)
    )
    db.session.commit()
    return nieuw is not None


def challenge_tekst(challenge):
    return bytes_to_base64url(challenge)


def challenge_bytes(tekst):
    """De bytes van een challenge uit de sessie, of None als de tekst geen base64url is."""
    try:
        return base64url_to_bytes(tekst)
    except ValueError, TypeError:
        return None


# Inloggen


def inlogopties():
    """(options-JSON, challenge). Geen account bekend: de authenticator kiest de passkey."""
    rp_id, _ = _rp()
    opties = generate_authentication_options(
        rp_id=rp_id, user_verification=UserVerificationRequirement.REQUIRED
    )
    return options_to_json(opties), opties.challenge


def inloggen(credential, challenge):
    """Het account bij een geldig antwoord, anders None (onbekende passkey, geblokkeerd, fout).

    De wachtwoordblokkade (`geblokkeerd_tot`) speelt hier geen rol; een geblokkeerd account
    (`actief` false) logt niet in. Een passkey met een teller die niet oploopt wordt geweigerd.
    """
    try:
        credential_id = base64url_to_bytes(credential["rawId"])
    except KeyError, TypeError, ValueError:
        return None
    passkey = db.session.scalar(
        select(Passkey).where(Passkey.credential_id == credential_id).with_for_update()
    )
    gebruiker = db.session.get(Gebruiker, passkey.gebruiker_id) if passkey else None
    if gebruiker is None or not gebruiker.actief:
        db.session.rollback()
        return None
    rp_id, origin = _rp()
    try:
        r = verify_authentication_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=rp_id,
            expected_origin=origin,
            credential_public_key=passkey.publieke_sleutel,
            credential_current_sign_count=passkey.teller,
            require_user_verification=True,
        )
    except WebAuthnException:
        db.session.rollback()
        return None
    passkey.teller = r.new_sign_count
    passkey.laatst_gebruikt_op = accounts.nu()
    log.schrijf(
        accounts.actor_van(gebruiker),
        "gebruiker.ingelogd",
        [f"gebruiker:{gebruiker.id}"],
        {"methode": "passkey"},
    )
    db.session.commit()
    return gebruiker


# Registreren


def registratieopties(gebruiker):
    """(options-JSON, challenge) voor een nieuwe passkey van dit account."""
    rp_id, _ = _rp()
    opties = generate_registration_options(
        rp_id=rp_id,
        rp_name="Dajaks jaarplanner",
        user_name=gebruiker.naam,
        user_id=str(gebruiker.id).encode(),
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=p.credential_id) for p in gebruiker.passkeys
        ],
    )
    return options_to_json(opties), opties.challenge


def _voeg_toe(gebruiker, credential, challenge):
    """Controleert de registratie en zet de passkey in de sessie; de aanroeper logt en commit.

    Gooit AccountFout bij een antwoord dat niet klopt, een authenticator zonder user verification of
    een passkey die al bestaat.
    """
    namen = set(
        db.session.scalars(select(Passkey.naam).where(Passkey.gebruiker_id == gebruiker.id))
    )
    if len(namen) >= MAX_PER_ACCOUNT:
        _weiger("Je hebt het maximum aantal passkeys. Trek er eerst een in.")
    rp_id, origin = _rp()
    try:
        r = verify_registration_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=rp_id,
            expected_origin=origin,
            require_user_verification=True,
        )
    except WebAuthnException:
        _weiger(REGISTREREN_MISLUKT)
    db.session.add(
        Passkey(
            gebruiker_id=gebruiker.id,
            credential_id=r.credential_id,
            publieke_sleutel=r.credential_public_key,
            teller=r.sign_count,
            # Een vrij nummer: na intrekken mag een naam niet dubbel worden.
            naam=next(
                f"Passkey {n}" for n in range(1, MAX_PER_ACCOUNT + 2) if f"Passkey {n}" not in namen
            ),
        )
    )
    try:
        db.session.flush()
    except IntegrityError:  # dezelfde passkey bestaat al, bij dit of een ander account
        _weiger(REGISTREREN_MISLUKT)


def toevoegen(gebruiker_id, sessieversie, credential, challenge):
    """Een extra passkey voor het eigen account; lopende sessies blijven (ADR-001)."""
    gebruiker = accounts.eigen_account(gebruiker_id, sessieversie)
    _voeg_toe(gebruiker, credential, challenge)
    log.schrijf(
        accounts.actor_van(gebruiker),
        "gebruiker.methode_toegevoegd",
        [f"gebruiker:{gebruiker.id}"],
        {"methode": "passkey"},
    )
    db.session.commit()


def instellen(code, credential, challenge):
    """Stelt het account in met een passkey via een uitnodiging en verbruikt de link."""
    gebruiker = accounts.uitnodiging_gebruiker(code, vergrendelen=True)
    _voeg_toe(gebruiker, credential, challenge)
    db.session.delete(db.session.get(Uitnodiging, gebruiker.id))
    log.schrijf(
        accounts.actor_van(gebruiker),
        "gebruiker.ingelogd",
        [f"gebruiker:{gebruiker.id}"],
        {"methode": "uitnodiging", "ingesteld": "passkey"},
    )
    db.session.commit()
    return gebruiker
