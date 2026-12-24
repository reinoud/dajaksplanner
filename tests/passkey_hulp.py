"""Een software-authenticator voor de tests van passkeys: maakt registraties en assertions zoals
`navigator.credentials.create` en `.get`, zonder browser. De sleutel is een verse P-256-sleutel per
authenticator; er staat niets echts in."""

import base64
import hashlib
import json
import os
from types import SimpleNamespace

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from webauthn.helpers import encode_cbor

from tests.hulp import csrf

RP_ID = "localhost"  # de host van BASIS_URL in de tests
ORIGIN = "http://localhost:8080"


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(tekst):
    return base64.urlsafe_b64decode(tekst + "=" * (-len(tekst) % 4))


class Authenticator:
    """`uv` zet de vlag user verification in elk antwoord."""

    def __init__(self, uv=True, origin=ORIGIN):
        self.sleutel = ec.generate_private_key(ec.SECP256R1())
        self.id = os.urandom(32)
        self.uv = uv
        self.origin = origin
        self.teller = 0
        self.gebruiker = b""

    def _vlaggen(self, extra=0):
        return bytes([0x01 | (0x04 if self.uv else 0) | extra])

    def _client_data(self, soort, challenge):
        return json.dumps({"type": soort, "challenge": challenge, "origin": self.origin}).encode()

    def maak(self, opties_json, challenge=None):
        """Het antwoord op de registratieopties (zoals `PublicKeyCredential.toJSON()`)."""
        opties = json.loads(opties_json)
        self.gebruiker = unb64(opties["user"]["id"])
        getal = self.sleutel.public_key().public_numbers()
        cose = encode_cbor(
            {
                1: 2,
                3: -7,
                -1: 1,
                -2: getal.x.to_bytes(32, "big"),
                -3: getal.y.to_bytes(32, "big"),
            }
        )
        auth_data = (
            hashlib.sha256(opties["rp"]["id"].encode()).digest()
            + self._vlaggen(0x40)
            + self.teller.to_bytes(4, "big")
            + bytes(16)
            + len(self.id).to_bytes(2, "big")
            + self.id
            + cose
        )
        client_data = self._client_data("webauthn.create", challenge or opties["challenge"])
        return {
            "id": b64(self.id),
            "rawId": b64(self.id),
            "type": "public-key",
            "response": {
                "clientDataJSON": b64(client_data),
                "attestationObject": b64(
                    encode_cbor({"fmt": "none", "attStmt": {}, "authData": auth_data})
                ),
                "transports": ["internal"],
            },
            "clientExtensionResults": {},
            "authenticatorAttachment": "platform",
        }

    def haal(self, opties_json, challenge=None, teller=None):
        """Het antwoord op de inlogopties."""
        opties = json.loads(opties_json)
        self.teller = self.teller + 1 if teller is None else teller
        auth_data = (
            hashlib.sha256(opties.get("rpId", RP_ID).encode()).digest()
            + self._vlaggen()
            + self.teller.to_bytes(4, "big")
        )
        client_data = self._client_data("webauthn.get", challenge or opties["challenge"])
        handtekening = self.sleutel.sign(
            auth_data + hashlib.sha256(client_data).digest(), ec.ECDSA(hashes.SHA256())
        )
        return {
            "id": b64(self.id),
            "rawId": b64(self.id),
            "type": "public-key",
            "response": {
                "authenticatorData": b64(auth_data),
                "clientDataJSON": b64(client_data),
                "signature": b64(handtekening),
                "userHandle": b64(self.gebruiker),
            },
            "clientExtensionResults": {},
            "authenticatorAttachment": "platform",
        }


def kop(client, formpad):
    """De CSRF-kop van het script, met het token van een pagina met een formulier."""
    return {"X-CSRFToken": csrf(client, formpad)}


def opties(client, pad, formpad):
    antwoord = client.post(pad, headers=kop(client, formpad))
    assert antwoord.status_code == 200, antwoord.text
    return antwoord.text


def stuur(client, pad, credential, formpad):
    return client.post(pad, json=credential, headers=kop(client, formpad))


def registreer(client, auth, begin="/profiel/passkey", formpad="/profiel"):
    """Registreert de authenticator via Profiel (of een uitnodiging); geeft het antwoord."""
    credential = auth.maak(opties(client, f"{begin}/opties", formpad))
    return stuur(client, begin, credential, formpad)


def log_in_met_passkey(client, auth, formpad="/inloggen"):
    """Doorloopt opties en antwoord van het inloggen met een passkey; geeft het antwoord."""
    credential = auth.haal(opties(client, "/inloggen/passkey/opties", formpad))
    return stuur(client, "/inloggen/passkey", credential, formpad)


def met(**velden):
    return SimpleNamespace(**velden)
