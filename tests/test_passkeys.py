"""Passkeys en eigen inlogmethodes in Profiel (M1-06, ADR-001, ADR-015), per acceptatiecriterium.

Namen zijn verzonnen. De klok staat vast; `klok.vooruit` schuift hem op. De passkey komt van een
software-authenticator (`tests/passkey_hulp.py`); de browsertests staan in `tests/e2e/`.
"""

import hashlib
import json
import re
import threading
from types import SimpleNamespace

import pyotp
import pytest
from sqlalchemy import func, select

from app import rollen
from app.domein import accounts, log
from app.models import Gebruiker, GebruikteChallenge, Logregel, Passkey, db
from tests.hulp import csrf, log_in, post
from tests.passkey_hulp import (
    Authenticator,
    b64,
    kop,
    log_in_met_passkey,
    met,
    opties,
    registreer,
    stuur,
    unb64,
)

WACHTWOORD = "een-lang-wachtwoord"
GEHEIM = re.compile(r'<code id="totp-geheim">(\w+)</code>')


def met_wachtwoord(web, maak_account, klok, naam="Bram", rol="beheerder"):
    """Een account met wachtwoord en TOTP, ingelogd met een eigen client."""
    account = maak_account(naam, rol)
    klok.vooruit(seconds=60)  # de code van het instellen is gebruikt
    client = web.test_client()
    log_in(client, account, klok)
    return SimpleNamespace(client=client, account=account, auth=Authenticator())


def met_beide(web, maak_account, klok, naam="Bram", rol="beheerder"):
    """Een account met wachtwoord en een passkey, ingelogd met een eigen client."""
    gebruiker = met_wachtwoord(web, maak_account, klok, naam, rol)
    assert registreer(gebruiker.client, gebruiker.auth).status_code == 200
    return gebruiker


def alleen_passkey(web, naam="Wies", rol="bewerker"):
    """Een account dat alleen een passkey heeft, via de uitnodiging, ingelogd."""
    with web.app_context():
        code = accounts.uitnodigen(naam, rol, log.CLI)
    client, auth = web.test_client(), Authenticator()
    antwoord = registreer(client, auth, f"/uitnodiging/{code}/passkey", f"/uitnodiging/{code}")
    assert antwoord.status_code == 200, antwoord.text
    return SimpleNamespace(client=client, auth=auth, code=code)


def account_rij(web, naam):
    with web.app_context():
        a = db.session.scalar(select(Gebruiker).filter_by(naam=naam))
        return SimpleNamespace(
            id=a.id,
            sessieversie=a.sessieversie,
            wachtwoord=a.wachtwoordhash,
            totp=a.totp_geheim,
            geblokkeerd_tot=a.geblokkeerd_tot,
        )


def passkeys_van(web, naam):
    with web.app_context():
        vraag = select(Passkey).join(Gebruiker).where(Gebruiker.naam == naam).order_by(Passkey.id)
        return [
            SimpleNamespace(
                id=p.id,
                credential_id=p.credential_id,
                teller=p.teller,
                naam=p.naam,
                gebruikt=p.laatst_gebruikt_op,
            )
            for p in db.session.scalars(vraag)
        ]


def regels(web, actie):
    with web.app_context():
        vraag = select(Logregel).where(Logregel.actie == actie).order_by(Logregel.id)
        return [
            SimpleNamespace(actor=r.actor_naam, verwijzingen=r.verwijzingen, gegevens=r.gegevens)
            for r in db.session.scalars(vraag)
        ]


def passkey_login(web, auth):
    """Een nieuwe client die inlogt met de passkey; geeft client en antwoord."""
    client = web.test_client()
    return client, log_in_met_passkey(client, auth)


# 1. Een passkey bij de uitnodiging


def test_passkey_bij_de_uitnodiging_registreert_en_logt_in(web):
    with web.app_context():
        code = accounts.uitnodigen("Wies", "bewerker", log.CLI)
    client, auth = web.test_client(), Authenticator()

    antwoord = registreer(client, auth, f"/uitnodiging/{code}/passkey", f"/uitnodiging/{code}")

    assert antwoord.status_code == 200
    assert antwoord.get_json() == {"url": "/"}
    assert client.get("/").status_code == 200  # ingelogd
    [passkey] = passkeys_van(web, "Wies")
    assert passkey.credential_id == auth.id
    with web.app_context():
        with pytest.raises(accounts.LinkOngeldig):  # de link is verbruikt
            accounts.uitnodiging_gebruiker(code)
        db.session.rollback()
    [regel] = regels(web, "gebruiker.ingelogd")
    assert regel.gegevens == {"methode": "uitnodiging", "ingesteld": "passkey"}
    assert b64(auth.id) not in json.dumps(regel.gegevens)


def test_de_opties_vragen_een_discoverable_credential_met_user_verification_op_de_rp_id(web):
    with web.app_context():
        code = accounts.uitnodigen("Wies", "kijker", log.CLI)
    client = web.test_client()

    registratie = json.loads(
        opties(client, f"/uitnodiging/{code}/passkey/opties", f"/uitnodiging/{code}")
    )
    inloggen = json.loads(opties(client, "/inloggen/passkey/opties", "/inloggen"))

    assert registratie["rp"]["id"] == "localhost"
    assert registratie["authenticatorSelection"]["residentKey"] == "required"
    assert registratie["authenticatorSelection"]["userVerification"] == "required"
    assert (inloggen["rpId"], inloggen["userVerification"]) == ("localhost", "required")
    assert "allowCredentials" not in inloggen or not inloggen["allowCredentials"]  # geen naam nodig


def test_een_ongeldige_of_gebruikte_link_geeft_404_bij_de_passkeyroutes(web):
    client = web.test_client()
    pad = "/uitnodiging/bestaat-niet/passkey"

    assert client.post(f"{pad}/opties", headers=kop(client, "/inloggen")).status_code == 404
    antwoord = client.post(pad, json={}, headers=kop(client, "/inloggen"))
    assert antwoord.status_code == 404
    assert "ongeldig, verlopen of al gebruikt" in antwoord.get_json()["fout"]


def test_een_passkey_account_telt_als_ingesteld_en_wordt_niet_opnieuw_uitgenodigd(web):
    alleen_passkey(web, "Wies")

    with web.app_context(), pytest.raises(accounts.AccountFout, match="Gebruik Herstellen"):
        accounts.uitnodigen("Wies", "kijker", log.CLI)


# 2. Inloggen met een passkey


def test_inloggen_met_een_passkey_werkt_zonder_naam_en_werkt_teller_en_gebruik_bij(
    web, maak_account, klok
):
    gebruiker = met_beide(web, maak_account, klok)
    [voor] = passkeys_van(web, "Bram")
    assert voor.gebruikt is None
    klok.vooruit(minutes=3)

    client, antwoord = passkey_login(web, gebruiker.auth)

    assert (antwoord.status_code, antwoord.get_json()) == (200, {"url": "/"})
    assert client.get("/").status_code == 200
    [na] = passkeys_van(web, "Bram")
    assert na.teller == voor.teller + 1
    assert na.gebruikt == klok.tijd
    laatste = regels(web, "gebruiker.ingelogd")[-1]
    assert (laatste.actor, laatste.gegevens) == ("Bram", {"methode": "passkey"})


def test_een_passkey_logt_in_terwijl_de_wachtwoordinlog_geblokkeerd_is(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    anoniem = web.test_client()
    for _ in range(5):
        klok.vooruit(seconds=1)
        log_in(anoniem, gebruiker.account, klok, code="000000")
    assert account_rij(web, "Bram").geblokkeerd_tot > klok.tijd
    klok.vooruit(seconds=60)
    assert log_in(anoniem, gebruiker.account, klok).status_code == 401  # wachtwoord geblokkeerd

    client, antwoord = passkey_login(web, gebruiker.auth)

    assert antwoord.status_code == 200
    assert client.get("/").status_code == 200


def test_een_geblokkeerd_account_logt_ook_met_een_passkey_niet_in(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    with web.app_context():
        db.session.scalar(select(Gebruiker).filter_by(naam="Bram")).actief = False
        db.session.commit()

    client, antwoord = passkey_login(web, gebruiker.auth)

    assert antwoord.status_code == 400
    assert "Inloggen met een passkey is mislukt" in antwoord.get_json()["fout"]
    assert client.get("/").status_code == 302
    assert passkeys_van(web, "Bram")[0].teller == 0  # niets bijgewerkt


def test_een_onbekende_passkey_geeft_dezelfde_melding_als_een_geblokkeerd_account(
    web, maak_account, klok
):
    gebruiker = met_beide(web, maak_account, klok)
    with web.app_context():
        db.session.scalar(select(Gebruiker).filter_by(naam="Bram")).actief = False
        db.session.commit()
    _, geblokkeerd = passkey_login(web, gebruiker.auth)

    _, onbekend = passkey_login(web, Authenticator())

    assert (onbekend.status_code, onbekend.get_json()) == (400, geblokkeerd.get_json())


@pytest.mark.parametrize("lichaam", [None, [], "tekst", {}, {"rawId": 5}, {"rawId": "***"}])
def test_een_vreemd_lichaam_bij_het_inloggen_geeft_de_gewone_melding(web, lichaam):
    client = web.test_client()
    opties(client, "/inloggen/passkey/opties", "/inloggen")

    antwoord = client.post("/inloggen/passkey", json=lichaam, headers=kop(client, "/inloggen"))

    assert antwoord.status_code == 400
    assert "mislukt" in antwoord.get_json()["fout"]


def test_een_afgeknepen_antwoord_geeft_de_gewone_melding(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    client = web.test_client()
    credential = gebruiker.auth.haal(opties(client, "/inloggen/passkey/opties", "/inloggen"))
    credential["response"]["signature"] = b64(b"geen handtekening")

    antwoord = stuur(client, "/inloggen/passkey", credential, "/inloggen")

    assert antwoord.status_code == 400
    assert client.get("/").status_code == 302


def test_een_teller_die_niet_oploopt_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    passkey_login(web, gebruiker.auth)  # teller 1
    client = web.test_client()
    credential = gebruiker.auth.haal(
        opties(client, "/inloggen/passkey/opties", "/inloggen"), teller=1
    )

    antwoord = stuur(client, "/inloggen/passkey", credential, "/inloggen")

    assert antwoord.status_code == 400  # een gekloonde authenticator


def test_een_teller_van_nul_blijft_werken_voor_gesynchroniseerde_passkeys(web, maak_account, klok):
    gebruiker = met_wachtwoord(web, maak_account, klok)
    registreer(gebruiker.client, gebruiker.auth)
    client = web.test_client()
    credential = gebruiker.auth.haal(
        opties(client, "/inloggen/passkey/opties", "/inloggen"), teller=0
    )

    assert stuur(client, "/inloggen/passkey", credential, "/inloggen").status_code == 200


# 3. Challenge: één keer en 5 minuten


def test_een_bewaarde_kopie_van_de_sessiecookie_werkt_niet_nog_eens(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    client = web.test_client()
    credential = gebruiker.auth.haal(opties(client, "/inloggen/passkey/opties", "/inloggen"))
    kopie = client.get_cookie("session")  # de cookie met de challenge, voor het antwoord
    assert stuur(client, "/inloggen/passkey", credential, "/inloggen").status_code == 200

    aanvaller = web.test_client()
    aanvaller.set_cookie("session", kopie.value, domain="localhost")
    herhaling = aanvaller.post(
        "/inloggen/passkey", json=credential, headers={"X-CSRFToken": _token(kopie.value, web)}
    )

    assert herhaling.status_code == 400
    assert aanvaller.get("/").status_code == 302


def _token(cookie, web):
    """Het CSRF-token uit een sessiecookie, zoals Flask-WTF het tekent."""
    from flask_wtf.csrf import generate_csrf

    with web.test_request_context("/", headers={"Cookie": f"session={cookie}"}):
        return generate_csrf()


def test_elke_challenge_staat_als_sha256_in_gebruikte_challenge(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    client = web.test_client()
    tekst = opties(client, "/inloggen/passkey/opties", "/inloggen")
    challenge = unb64(json.loads(tekst)["challenge"])

    stuur(client, "/inloggen/passkey", gebruiker.auth.haal(tekst), "/inloggen")

    with web.app_context():
        digests = set(db.session.scalars(select(GebruikteChallenge.challenge)))
    assert hashlib.sha256(challenge).digest() in digests
    assert challenge not in digests  # niet de challenge zelf
    assert len(digests) == 2  # de registratie en de inlog


@pytest.mark.parametrize(("seconden", "toegestaan"), [(299, True), (300, True), (301, False)])
def test_een_challenge_geldt_vijf_minuten(web, maak_account, klok, seconden, toegestaan):
    gebruiker = met_beide(web, maak_account, klok)
    client = web.test_client()
    tekst = opties(client, "/inloggen/passkey/opties", "/inloggen")
    credential = gebruiker.auth.haal(tekst)
    klok.vooruit(seconds=seconden)

    antwoord = stuur(client, "/inloggen/passkey", credential, "/inloggen")

    assert (antwoord.status_code == 200) is toegestaan


def test_een_te_oude_registratiechallenge_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_wachtwoord(web, maak_account, klok)
    tekst = opties(gebruiker.client, "/profiel/passkey/opties", "/profiel")
    credential = gebruiker.auth.maak(tekst)
    klok.vooruit(seconds=301)
    # De inlog is ouder dan 10 minuten niet; alleen de challenge is te oud.

    antwoord = stuur(gebruiker.client, "/profiel/passkey", credential, "/profiel")

    assert antwoord.status_code == 400
    assert passkeys_van(web, "Bram") == []


def test_een_challenge_voor_registreren_werkt_niet_om_in_te_loggen(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    registratie = opties(gebruiker.client, "/profiel/passkey/opties", "/profiel")
    credential = gebruiker.auth.haal(  # een geldige handtekening over de registratiechallenge
        registratie, challenge=json.loads(registratie)["challenge"]
    )

    antwoord = stuur(gebruiker.client, "/inloggen/passkey", credential, "/profiel")

    assert antwoord.status_code == 400
    assert passkeys_van(web, "Bram")[0].teller == 0  # geen inlog


def test_een_challenge_die_voor_een_ander_account_bedoeld_is_wordt_geweigerd(
    web, maak_account, klok
):
    met_beide(web, maak_account, klok, "Bram", "beheerder")
    kees = met_wachtwoord(web, maak_account, klok, "Kees", "kijker")
    tekst = opties(kees.client, "/profiel/passkey/opties", "/profiel")
    with kees.client.session_transaction() as sessie:
        sessie["wc"][3] = account_rij(web, "Bram").id  # de challenge hoort nu bij Bram

    antwoord = stuur(kees.client, "/profiel/passkey", kees.auth.maak(tekst), "/profiel")

    assert antwoord.status_code == 400
    assert passkeys_van(web, "Kees") == []


def test_een_antwoord_met_een_andere_challenge_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    client = web.test_client()
    tekst = opties(client, "/inloggen/passkey/opties", "/inloggen")
    credential = gebruiker.auth.haal(tekst, challenge=b64(b"een-andere-challenge-van-aanvaller"))

    assert stuur(client, "/inloggen/passkey", credential, "/inloggen").status_code == 400


def test_een_antwoord_voor_een_andere_origin_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    gebruiker.auth.origin = "https://phishing.example"
    client = web.test_client()
    credential = gebruiker.auth.haal(opties(client, "/inloggen/passkey/opties", "/inloggen"))

    assert stuur(client, "/inloggen/passkey", credential, "/inloggen").status_code == 400


# 4. Zonder user verification


def test_registreren_zonder_user_verification_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_wachtwoord(web, maak_account, klok)
    gebruiker.auth.uv = False

    antwoord = registreer(gebruiker.client, gebruiker.auth)

    assert antwoord.status_code == 400
    assert "niet worden geregistreerd" in antwoord.get_json()["fout"]
    assert passkeys_van(web, "Bram") == []
    assert regels(web, "gebruiker.methode_toegevoegd") == []


def test_registreren_bij_een_uitnodiging_zonder_user_verification_laat_de_link_staan(web):
    with web.app_context():
        code = accounts.uitnodigen("Wies", "kijker", log.CLI)
    auth = Authenticator(uv=False)

    antwoord = registreer(
        web.test_client(), auth, f"/uitnodiging/{code}/passkey", f"/uitnodiging/{code}"
    )

    assert antwoord.status_code == 400
    assert passkeys_van(web, "Wies") == []
    with web.app_context():
        assert accounts.uitnodiging_gebruiker(code).naam == "Wies"  # de link werkt nog
        db.session.rollback()


def test_inloggen_zonder_user_verification_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    gebruiker.auth.uv = False  # dezelfde sleutel, maar het antwoord mist de vlag

    client, antwoord = passkey_login(web, gebruiker.auth)

    assert antwoord.status_code == 400
    assert client.get("/").status_code == 302


# 5. Toevoegen in Profiel binnen 10 minuten


def test_een_passkey_toevoegen_logt_een_regel_en_laat_de_sessies_staan(web, maak_account, klok):
    gebruiker = met_wachtwoord(web, maak_account, klok)
    voor = account_rij(web, "Bram")

    antwoord = registreer(gebruiker.client, gebruiker.auth)

    assert (antwoord.status_code, antwoord.get_json()) == (200, {"url": "/profiel"})
    assert account_rij(web, "Bram").sessieversie == voor.sessieversie
    pagina = gebruiker.client.get("/profiel").text
    assert "De passkey is toegevoegd." in pagina
    assert "Passkey 1" in pagina
    [regel] = regels(web, "gebruiker.methode_toegevoegd")
    assert (regel.actor, regel.gegevens) == ("Bram", {"methode": "passkey"})
    assert regel.verwijzingen == [f"gebruiker:{voor.id}"]


def test_dezelfde_passkey_twee_keer_toevoegen_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)

    antwoord = registreer(gebruiker.client, gebruiker.auth)

    assert antwoord.status_code == 400
    assert len(passkeys_van(web, "Bram")) == 1
    assert len(regels(web, "gebruiker.methode_toegevoegd")) == 1


def test_een_passkey_van_een_ander_account_wordt_niet_overgenomen(web, maak_account, klok):
    bram = met_beide(web, maak_account, klok, "Bram", "beheerder")
    kees = met_wachtwoord(web, maak_account, klok, "Kees", "kijker")

    antwoord = registreer(kees.client, bram.auth)  # dezelfde authenticator, andere gebruiker

    assert antwoord.status_code == 400
    assert passkeys_van(web, "Kees") == []
    assert len(passkeys_van(web, "Bram")) == 1


def test_het_aantal_passkeys_per_account_is_begrensd(web, maak_account, klok, monkeypatch):
    from app.domein import passkeys

    monkeypatch.setattr(passkeys, "MAX_PER_ACCOUNT", 1)
    gebruiker = met_beide(web, maak_account, klok)

    antwoord = registreer(gebruiker.client, Authenticator())

    assert antwoord.status_code == 400
    assert "maximum" in antwoord.get_json()["fout"]


def toon_formulier(gebruiker):
    return GEHEIM.search(gebruiker.client.get("/profiel").text)


def voeg_wachtwoord_toe(gebruiker, klok, wachtwoord=WACHTWOORD, herhaling=None, code=None):
    treffer = toon_formulier(gebruiker)
    return post(
        gebruiker.client,
        "/profiel/wachtwoord",
        {
            "wachtwoord": wachtwoord,
            "herhaling": wachtwoord if herhaling is None else herhaling,
            "code": code or pyotp.TOTP(treffer.group(1)).at(klok.tijd),
        },
        "/profiel",
    )


def test_wachtwoord_met_totp_toevoegen_naast_een_passkey(web, klok):
    gebruiker = alleen_passkey(web, "Wies", "kijker")
    voor = account_rij(web, "Wies")
    assert voor.wachtwoord is None

    antwoord = voeg_wachtwoord_toe(gebruiker, klok)

    assert antwoord.status_code == 302
    na = account_rij(web, "Wies")
    assert na.wachtwoord.startswith("$argon2id$") and na.totp is not None
    assert na.sessieversie == voor.sessieversie
    assert (
        "Je wachtwoord met authenticator-app is toegevoegd."
        in gebruiker.client.get("/profiel").text
    )
    [regel] = regels(web, "gebruiker.methode_toegevoegd")
    assert (regel.actor, regel.gegevens) == ("Wies", {"methode": "wachtwoord"})
    # En het werkt: inloggen met wachtwoord en een code van een volgende tijdstap.
    klok.vooruit(seconds=60)
    account = SimpleNamespace(naam="Wies", wachtwoord=WACHTWOORD, geheim=_geheim_van(web, "Wies"))
    assert log_in(web.test_client(), account, klok).status_code == 302


def _geheim_van(web, naam):
    """Het TOTP-geheim in de database, ontsleuteld, alleen om in de test een code te maken."""
    with web.app_context():
        gebruiker = db.session.scalar(select(Gebruiker).filter_by(naam=naam))
        return accounts._fernet().decrypt(gebruiker.totp_geheim).decode()


def test_wachtwoord_toevoegen_met_een_foute_code_slaat_niets_op(web, klok):
    gebruiker = alleen_passkey(web, "Wies", "kijker")

    antwoord = voeg_wachtwoord_toe(gebruiker, klok, code="000000")

    assert antwoord.status_code == 422
    assert "Deze code klopt niet" in antwoord.text
    assert account_rij(web, "Wies").wachtwoord is None
    assert regels(web, "gebruiker.methode_toegevoegd") == []


@pytest.mark.parametrize(
    ("wachtwoord", "herhaling", "tekst"),
    [
        ("kort", None, "12 tot 128 tekens"),
        ("x" * 129, None, "12 tot 128 tekens"),
        ("een-ander-wachtwoord", "nog-een-ander-wachtwoord", "niet gelijk"),
        ("Wiesje Kanovaarder", None, "niet gelijk zijn aan je naam"),
    ],
)
def test_wachtwoord_toevoegen_controleert_het_wachtwoord(web, klok, wachtwoord, herhaling, tekst):
    gebruiker = alleen_passkey(web, "Wiesje Kanovaarder", "kijker")

    antwoord = voeg_wachtwoord_toe(gebruiker, klok, wachtwoord, herhaling)

    assert antwoord.status_code == 422
    assert tekst in antwoord.text
    assert account_rij(web, "Wiesje Kanovaarder").wachtwoord is None


def test_een_tweede_wachtwoord_toevoegen_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    antwoord = post(
        gebruiker.client,
        "/profiel/wachtwoord",
        {
            "wachtwoord": "een-ander-wachtwoord",
            "herhaling": "een-ander-wachtwoord",
            "code": "123456",
        },
        "/profiel",
    )

    assert antwoord.status_code == 422
    assert "al een wachtwoord" in antwoord.text
    assert regels(web, "gebruiker.methode_toegevoegd")[-1].gegevens == {"methode": "passkey"}


def test_het_toevoegen_vraagt_een_inlog_van_hooguit_tien_minuten(web, maak_account, klok):
    gebruiker = met_wachtwoord(web, maak_account, klok)
    klok.vooruit(seconds=600)  # precies 10 minuten na de inlog is nog recent
    assert registreer(gebruiker.client, gebruiker.auth).status_code == 200

    klok.vooruit(seconds=1)  # 601 seconden
    opties_antwoord = gebruiker.client.post(
        "/profiel/passkey/opties", headers=kop(gebruiker.client, "/profiel")
    )

    assert opties_antwoord.status_code == 401
    assert opties_antwoord.get_json()["url"] == "/inloggen"
    assert len(passkeys_van(web, "Bram")) == 1


def test_te_oud_voor_een_passkey_toevoegen_stuurt_naar_inloggen_en_terug_naar_profiel(
    web, maak_account, klok
):
    gebruiker = met_beide(web, maak_account, klok)
    klok.vooruit(minutes=11)
    pagina = gebruiker.client.get("/profiel").text
    assert "Opnieuw inloggen" in pagina  # het scherm vraagt eerst een nieuwe inlog
    assert (
        'name="methode"' not in pagina and "passkey-registreren" not in pagina
    )  # geen formulieren

    opnieuw = post(gebruiker.client, "/profiel/opnieuw", {}, "/profiel")
    assert (opnieuw.status_code, opnieuw.headers["Location"]) == (302, "/inloggen")
    assert "Je inlog is ouder dan 10 minuten" in gebruiker.client.get("/inloggen").text
    antwoord = log_in_met_passkey(gebruiker.client, gebruiker.auth)

    assert antwoord.get_json() == {"url": "/profiel"}
    assert "Passkey toevoegen" in gebruiker.client.get("/profiel").text


def test_te_oud_voor_wachtwoord_toevoegen_en_intrekken_stuurt_naar_inloggen(web, klok):
    gebruiker = alleen_passkey(web, "Wies", "kijker")
    klok.vooruit(minutes=11)

    for pad, formulier in (
        ("/profiel/wachtwoord", {"wachtwoord": WACHTWOORD, "herhaling": WACHTWOORD, "code": "1"}),
        ("/profiel/intrekken", {"methode": "wachtwoord"}),
    ):
        antwoord = gebruiker.client.post(
            pad, data={**formulier, "csrf_token": csrf(gebruiker.client, "/profiel")}
        )
        assert (antwoord.status_code, antwoord.headers["Location"]) == (302, "/inloggen"), pad
    assert account_rij(web, "Wies").wachtwoord is None


def test_opnieuw_inloggen_met_wachtwoord_gaat_terug_naar_profiel(web, maak_account, klok):
    gebruiker = met_wachtwoord(web, maak_account, klok)
    klok.vooruit(minutes=11)
    post(gebruiker.client, "/profiel/opnieuw", {}, "/profiel")

    antwoord = log_in(gebruiker.client, gebruiker.account, klok)

    assert (antwoord.status_code, antwoord.headers["Location"]) == (302, "/profiel")


def test_een_ander_account_erft_de_wens_om_terug_te_gaan_niet(web, maak_account, klok):
    bram = met_wachtwoord(web, maak_account, klok, "Bram", "beheerder")
    kees = maak_account("Kees", "kijker")
    klok.vooruit(minutes=11)
    post(bram.client, "/profiel/opnieuw", {}, "/profiel")
    klok.vooruit(seconds=60)

    antwoord = log_in(bram.client, kees, klok)

    assert (antwoord.status_code, antwoord.headers["Location"]) == (302, "/")


# 6. Een enige methode intrekken


def test_de_enige_passkey_intrekken_wordt_geweigerd_met_uitleg(web):
    gebruiker = alleen_passkey(web, "Wies", "bewerker")
    [passkey] = passkeys_van(web, "Wies")
    voor = account_rij(web, "Wies")

    antwoord = post(
        gebruiker.client, "/profiel/intrekken", {"methode": str(passkey.id)}, "/profiel"
    )

    assert antwoord.status_code == 422
    assert "enige inlogmethode" in antwoord.text
    assert len(passkeys_van(web, "Wies")) == 1
    assert account_rij(web, "Wies").sessieversie == voor.sessieversie
    assert regels(web, "gebruiker.methode_ingetrokken") == []
    assert "Passkey 1 intrekken" not in gebruiker.client.get("/profiel").text  # geen knop


def test_het_enige_wachtwoord_intrekken_wordt_geweigerd(web, maak_account, klok):
    gebruiker = met_wachtwoord(web, maak_account, klok)

    antwoord = post(gebruiker.client, "/profiel/intrekken", {"methode": "wachtwoord"}, "/profiel")

    assert antwoord.status_code == 422
    assert "enige inlogmethode" in antwoord.text
    assert account_rij(web, "Bram").wachtwoord is not None


def test_wachtwoord_intrekken_zonder_wachtwoord_wordt_geweigerd(web):
    gebruiker = alleen_passkey(web, "Wies", "bewerker")
    assert registreer(gebruiker.client, Authenticator()).status_code == 200
    voor = account_rij(web, "Wies")

    antwoord = post(gebruiker.client, "/profiel/intrekken", {"methode": "wachtwoord"}, "/profiel")

    assert antwoord.status_code == 422
    assert "geen wachtwoord" in antwoord.text
    assert len(passkeys_van(web, "Wies")) == 2
    assert account_rij(web, "Wies").sessieversie == voor.sessieversie
    assert regels(web, "gebruiker.methode_ingetrokken") == []


def test_een_nieuwe_passkey_na_intrekken_krijgt_geen_dubbele_naam(web):
    gebruiker = alleen_passkey(web, "Wies", "bewerker")
    assert registreer(gebruiker.client, Authenticator()).status_code == 200
    eerste = passkeys_van(web, "Wies")[0]
    post(gebruiker.client, "/profiel/intrekken", {"methode": str(eerste.id)}, "/profiel")

    assert registreer(gebruiker.client, Authenticator()).status_code == 200

    namen = [p.naam for p in passkeys_van(web, "Wies")]
    assert len(namen) == len(set(namen)) == 2


# 7. Intrekken met twee methodes


def test_een_passkey_intrekken_hoogt_de_sessieversie_op_en_beeindigt_andere_sessies(
    web, maak_account, klok
):
    eerste = met_beide(web, maak_account, klok)
    tweede, antwoord = passkey_login(web, eerste.auth)  # een tweede sessie van hetzelfde account
    assert antwoord.status_code == 200 and tweede.get("/").status_code == 200
    voor = account_rij(web, "Bram")
    [passkey] = passkeys_van(web, "Bram")

    antwoord = post(eerste.client, "/profiel/intrekken", {"methode": str(passkey.id)}, "/profiel")

    assert antwoord.status_code == 302
    assert passkeys_van(web, "Bram") == []
    assert account_rij(web, "Bram").sessieversie == voor.sessieversie + 1
    assert eerste.client.get("/profiel").status_code == 200  # de eigen sessie blijft geldig
    verzoek = tweede.get("/")
    assert (verzoek.status_code, verzoek.headers["Location"]) == (302, "/inloggen")
    [regel] = regels(web, "gebruiker.methode_ingetrokken")
    assert (regel.actor, regel.gegevens) == ("Bram", {"methode": "passkey"})
    # De ingetrokken passkey logt niet meer in.
    assert passkey_login(web, eerste.auth)[1].status_code == 400


def test_het_wachtwoord_intrekken_naast_een_passkey(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    anoniem = web.test_client()
    voor = account_rij(web, "Bram")

    antwoord = post(gebruiker.client, "/profiel/intrekken", {"methode": "wachtwoord"}, "/profiel")

    assert antwoord.status_code == 302
    na = account_rij(web, "Bram")
    assert (na.wachtwoord, na.totp) == (None, None)
    assert na.sessieversie == voor.sessieversie + 1
    assert gebruiker.client.get("/").status_code == 200
    klok.vooruit(seconds=60)
    assert log_in(anoniem, gebruiker.account, klok).status_code == 401
    [regel] = regels(web, "gebruiker.methode_ingetrokken")
    assert regel.gegevens == {"methode": "wachtwoord"}
    assert "gewijzigd" not in json.dumps(regel.gegevens)


def test_een_passkey_van_een_ander_account_intrekken_kan_niet(web, maak_account, klok):
    bram = met_beide(web, maak_account, klok, "Bram", "beheerder")
    kees = met_beide(web, maak_account, klok, "Kees", "kijker")
    [van_bram] = passkeys_van(web, "Bram")

    antwoord = post(kees.client, "/profiel/intrekken", {"methode": str(van_bram.id)}, "/profiel")

    assert antwoord.status_code == 422
    assert "bestaat niet" in antwoord.text
    assert len(passkeys_van(web, "Bram")) == 1 and len(passkeys_van(web, "Kees")) == 1
    assert bram.client.get("/profiel").status_code == 200


@pytest.mark.parametrize("keuze", ["", "x", "-1", "1e3", "9" * 25, str(2**63), "1 OR 1=1", "1.5"])
def test_een_ongeldige_keuze_bij_intrekken_wordt_geweigerd(web, maak_account, klok, keuze):
    gebruiker = met_beide(web, maak_account, klok)

    antwoord = post(gebruiker.client, "/profiel/intrekken", {"methode": keuze}, "/profiel")

    assert antwoord.status_code == 422
    assert len(passkeys_van(web, "Bram")) == 1 and account_rij(web, "Bram").wachtwoord


def test_een_bestaand_nummer_dat_niet_van_jou_is_geeft_dezelfde_uitleg_als_een_onbestaand(
    web, maak_account, klok
):
    gebruiker = met_beide(web, maak_account, klok)

    antwoord = post(gebruiker.client, "/profiel/intrekken", {"methode": "999999"}, "/profiel")

    assert antwoord.status_code == 422 and "bestaat niet" in antwoord.text


def test_twee_gelijktijdige_intrekkingen_laten_een_methode_over(
    web, maak_account, klok, monkeypatch
):
    """Thread A houdt het slot vast tot B erop wacht; zonder FOR UPDATE op het account zien beide een
    account met twee methodes en blijft er geen over."""
    met_beide(web, maak_account, klok)
    [passkey] = passkeys_van(web, "Bram")
    rij = account_rij(web, "Bram")
    a_heeft_slot, a_mag_door = threading.Event(), threading.Event()
    uitkomst = {}
    echt = log.schrijf

    def schrijf(actor, *args, **kwargs):
        if threading.current_thread().name == "A":
            a_heeft_slot.set()  # de eerste methode is weg maar nog niet bevestigd
            assert a_mag_door.wait(timeout=10)
        return echt(actor, *args, **kwargs)

    monkeypatch.setattr(log, "schrijf", schrijf)

    def trek_in(naam, passkey_id):
        with web.app_context():  # een eigen verbinding
            try:
                accounts.methode_intrekken(rij.id, rij.sessieversie, passkey_id)
                uitkomst[naam] = "gelukt"
            except accounts.AccountFout as fout:
                uitkomst[naam] = str(fout)

    a = threading.Thread(target=trek_in, args=("A", None), name="A")
    b = threading.Thread(target=trek_in, args=("B", passkey.id), name="B")
    a.start()
    assert a_heeft_slot.wait(timeout=10)
    b.start()
    b.join(timeout=1)
    assert b.is_alive(), "B wacht op het slot van A"
    a_mag_door.set()
    a.join(timeout=10)
    b.join(timeout=10)

    assert uitkomst["A"] == "gelukt"
    assert uitkomst["B"] != "gelukt"
    assert len(passkeys_van(web, "Bram")) == 1  # de passkey is over


def test_twee_intrekkingen_na_elkaar_met_de_bijgewerkte_sessie_laten_er_een_over(
    web, maak_account, klok
):
    """Als de tweede de nieuwe sessieversie kent (een tweede verzoek van de eigen, bijgewerkte
    sessie), beslist alleen het aantal methodes: de laatste wordt geweigerd."""
    met_beide(web, maak_account, klok)
    [passkey] = passkeys_van(web, "Bram")
    rij = account_rij(web, "Bram")

    with web.app_context():
        nieuw = accounts.methode_intrekken(rij.id, rij.sessieversie, None)
    with web.app_context(), pytest.raises(accounts.AccountFout, match="enige inlogmethode"):
        accounts.methode_intrekken(rij.id, nieuw, passkey.id)
    assert len(passkeys_van(web, "Bram")) == 1


def test_een_sessie_die_intussen_is_ingetrokken_mag_niets_meer_wijzigen(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    rij = account_rij(web, "Bram")
    with web.app_context():
        db.session.scalar(select(Gebruiker).filter_by(naam="Bram")).sessieversie += 1
        db.session.commit()

    with web.app_context(), pytest.raises(accounts.AccountFout, match="sessie is niet meer geldig"):
        accounts.methode_intrekken(rij.id, rij.sessieversie, None)
    assert gebruiker.client.get("/profiel").status_code == 302  # de sessie zelf is ook weg


# 8. Rollen


@pytest.mark.parametrize("rol", ["kijker", "bewerker"])
def test_kijker_en_bewerker_openen_profiel_en_voegen_een_methode_toe(web, klok, rol):
    gebruiker = alleen_passkey(web, "Wies", rol)
    assert gebruiker.client.get("/profiel").status_code == 200

    assert voeg_wachtwoord_toe(gebruiker, klok).status_code == 302
    assert registreer(gebruiker.client, Authenticator()).status_code == 200
    [eerste, *_] = passkeys_van(web, "Wies")
    assert (
        post(
            gebruiker.client, "/profiel/intrekken", {"methode": str(eerste.id)}, "/profiel"
        ).status_code
        == 302
    )


def test_de_profielroutes_staan_in_de_lijst_van_de_kijker_en_de_bewerker():
    assert rollen.PROFIEL <= rollen.KIJKER_TOEGESTAAN <= rollen.BEWERKER_TOEGESTAAN
    assert all(rollen.mag(rol, "profiel.profiel") for rol in ("kijker", "bewerker", "beheerder"))


def test_zonder_inlog_zijn_de_profielroutes_dicht(web):
    client = web.test_client()

    for methode, pad in (
        ("get", "/profiel"),
        ("post", "/profiel/passkey/opties"),
        ("post", "/profiel/passkey"),
        ("post", "/profiel/wachtwoord"),
        ("post", "/profiel/intrekken"),
        ("post", "/profiel/opnieuw"),
    ):
        antwoord = getattr(client, methode)(pad, headers={"X-CSRFToken": csrf(client, "/inloggen")})
        assert (antwoord.status_code, antwoord.headers["Location"]) == (302, "/inloggen"), pad


def test_een_post_zonder_csrf_token_naar_een_profielroute_geeft_400(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    [passkey] = passkeys_van(web, "Bram")

    for pad, lichaam in (
        ("/profiel/intrekken", {"data": {"methode": str(passkey.id)}}),
        ("/profiel/passkey/opties", {}),
        ("/profiel/passkey", {"json": {}}),
    ):
        assert gebruiker.client.post(pad, **lichaam).status_code == 400, pad
    assert len(passkeys_van(web, "Bram")) == 1


# Herstellen, beheerders en verwijderen


def test_herstellen_trekt_ook_de_passkeys_in(web, maak_account, klok):
    beheerder = met_beide(web, maak_account, klok, "Bram", "beheerder")
    wies = met_beide(web, maak_account, klok, "Wies", "bewerker")
    voor = account_rij(web, "Wies")

    antwoord = post(beheerder.client, f"/gebruikers/{voor.id}/herstellen", {}, "/gebruikers")

    assert antwoord.status_code == 200
    assert passkeys_van(web, "Wies") == []
    assert account_rij(web, "Wies").sessieversie == voor.sessieversie + 1
    assert wies.client.get("/").status_code == 302
    assert passkey_login(web, wies.auth)[1].status_code == 400  # de passkey is weg
    assert len(passkeys_van(web, "Bram")) == 1  # alleen dat account
    [regel] = regels(web, "gebruiker.hersteld")
    assert regel.gegevens == {}  # geen sleutels in het log


def test_een_beheerder_met_alleen_een_passkey_telt_mee_als_actieve_beheerder(
    web, maak_account, klok
):
    bram = met_wachtwoord(web, maak_account, klok, "Bram", "beheerder")
    kees = alleen_passkey(web, "Kees", "beheerder")
    bram_id = account_rij(web, "Bram").id

    antwoord = post(bram.client, f"/gebruikers/{bram_id}/rol", {"rol": "bewerker"}, "/gebruikers")

    assert antwoord.status_code == 302  # Kees kan inloggen en blijft beheerder
    assert kees.client.get("/gebruikers").status_code == 200


def test_een_actor_met_alleen_een_passkey_is_een_actieve_beheerder(web, maak_account, klok):
    maak_account("Bram", "beheerder")
    kees = alleen_passkey(web, "Kees", "beheerder")
    bram_id = account_rij(web, "Bram").id

    antwoord = post(kees.client, f"/gebruikers/{bram_id}/blokkeren", {}, "/gebruikers")

    assert antwoord.status_code == 302


def test_het_accountscherm_toont_een_passkey_account_als_actief(web):
    bram = alleen_passkey(web, "Bram", "beheerder")
    with web.app_context():
        accounts.uitnodigen("Kees", "kijker", log.CLI)

    pagina = bram.client.get("/gebruikers").text

    assert re.search(r"Kees.*?Wacht op instellen", pagina, re.DOTALL)
    assert re.search(r"Bram.*?Actief", pagina, re.DOTALL)


def test_een_account_verwijderen_neemt_zijn_passkeys_mee(web, maak_account, klok):
    beheerder = met_wachtwoord(web, maak_account, klok, "Bram", "beheerder")
    met_beide(web, maak_account, klok, "Wies", "kijker")
    wies = account_rij(web, "Wies")

    antwoord = post(beheerder.client, f"/gebruikers/{wies.id}/verwijderen", {}, "/gebruikers")

    assert antwoord.status_code == 302
    with web.app_context():
        assert db.session.scalar(select(func.count()).select_from(Passkey)) == 0


# Logboek en geheimen


def test_het_log_bevat_geen_sleutels_of_credential_ids(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)
    passkey_login(web, gebruiker.auth)

    with web.app_context():
        alles = json.dumps(
            [r.gegevens for r in db.session.scalars(select(Logregel))]
            + [r.verwijzingen for r in db.session.scalars(select(Logregel))]
        )
    assert b64(gebruiker.auth.id) not in alles
    assert "publieke" not in alles and "sleutel" not in alles


def test_de_profielpagina_toont_geen_credential_id_of_sleutel(web, maak_account, klok):
    gebruiker = met_beide(web, maak_account, klok)

    pagina = gebruiker.client.get("/profiel").text

    assert b64(gebruiker.auth.id) not in pagina
    assert "Toegevoegd op" in pagina and "nog niet gebruikt om in te loggen" in pagina


# Rechten van planner_web


def test_de_hele_route_werkt_met_alleen_de_rechten_van_planner_web(web_rol, klok):
    """Uitnodiging met passkey, inloggen, wachtwoord en tweede passkey toevoegen, intrekken,
    herstellen en verwijderen, allemaal als planner_web: een ontbrekend recht geeft hier een fout."""
    web = web_rol
    bram = alleen_passkey(web, "Bram", "beheerder")
    alleen_passkey(web, "Wies", "bewerker")
    alleen_passkey(web, "Kees", "kijker")

    client, antwoord = passkey_login(web, bram.auth)  # teller en laatst gebruikt bijwerken
    assert antwoord.status_code == 200
    assert voeg_wachtwoord_toe(met(client=client), klok).status_code == 302
    tweede = Authenticator()
    assert registreer(client, tweede).status_code == 200
    [eerste, _] = passkeys_van(web, "Bram")
    assert (
        post(client, "/profiel/intrekken", {"methode": str(eerste.id)}, "/profiel").status_code
        == 302
    )
    assert (
        post(client, "/profiel/intrekken", {"methode": "wachtwoord"}, "/profiel").status_code == 302
    )

    assert (
        post(
            client, f"/gebruikers/{account_rij(web, 'Wies').id}/herstellen", {}, "/gebruikers"
        ).status_code
        == 200
    )
    assert (
        post(
            client, f"/gebruikers/{account_rij(web, 'Kees').id}/verwijderen", {}, "/gebruikers"
        ).status_code
        == 302
    )
    assert passkeys_van(web, "Wies") == [] and passkeys_van(web, "Kees") == []


def test_web_mag_van_een_passkey_alleen_teller_en_gebruik_bijwerken(als_rol):
    """Direct op de database, als planner_web: wat de code nodig heeft mag, de rest niet."""
    from sqlalchemy.exc import ProgrammingError

    als_rol("planner_web", "SELECT * FROM passkey")
    als_rol("planner_web", "UPDATE passkey SET teller = 1, laatst_gebruikt_op = now()")
    als_rol("planner_web", "DELETE FROM passkey")
    for sql in (
        "UPDATE passkey SET credential_id = '\\x00'",
        "UPDATE passkey SET publieke_sleutel = '\\x00'",
        "UPDATE passkey SET gebruiker_id = 1",
    ):
        with pytest.raises(ProgrammingError, match="permission denied for table passkey"):
            als_rol("planner_web", sql)
    with pytest.raises(ProgrammingError, match="permission denied for table passkey"):
        als_rol("planner_taken", "SELECT * FROM passkey")


# Foute of ontbrekende challenge in de sessie


@pytest.mark.parametrize(
    "waarde",
    [
        "tekst",
        [],
        ["a", 1, "inloggen"],
        ["***!", 0, "inloggen", None],  # geen base64url
        [5, 0, "inloggen", None],
        ["AAAA", "nu", "inloggen", None],
        ["AAAA", 10**12, "inloggen", None],  # uit de toekomst
        ["AAAA", -5, "inloggen", None],
    ],
)
def test_een_kapotte_challenge_in_de_sessie_geeft_de_gewone_melding(web, waarde):
    client = web.test_client()
    credential = Authenticator().haal(opties(client, "/inloggen/passkey/opties", "/inloggen"))
    with client.session_transaction() as sessie:
        sessie["wc"] = waarde

    antwoord = stuur(client, "/inloggen/passkey", credential, "/inloggen")

    assert antwoord.status_code == 400
    assert "mislukt" in antwoord.get_json()["fout"]


def test_een_antwoord_zonder_opties_vragen_geeft_een_vraag_om_opnieuw_te_beginnen(
    web, maak_account, klok
):
    gebruiker = met_wachtwoord(web, maak_account, klok)
    credential = gebruiker.auth.maak(
        opties(gebruiker.client, "/profiel/passkey/opties", "/profiel")
    )
    with gebruiker.client.session_transaction() as sessie:
        sessie.pop("wc")  # de challenge is weg

    antwoord = stuur(gebruiker.client, "/profiel/passkey", credential, "/profiel")

    assert antwoord.status_code == 400
    assert "opnieuw" in antwoord.get_json()["fout"]
    assert passkeys_van(web, "Bram") == []


def test_een_antwoord_zonder_opties_bij_de_uitnodiging_vraagt_om_opnieuw_te_beginnen(web):
    with web.app_context():
        code = accounts.uitnodigen("Wies", "kijker", log.CLI)
    client = web.test_client()

    antwoord = stuur(client, f"/uitnodiging/{code}/passkey", {"id": "x"}, f"/uitnodiging/{code}")

    assert antwoord.status_code == 400
    assert "opnieuw" in antwoord.get_json()["fout"]


def test_passkey_pagina_s_hebben_geen_inline_script_of_style(web, maak_account, klok):
    from tests.test_web import zonder_inline

    gebruiker = met_beide(web, maak_account, klok)
    with web.app_context():
        code = accounts.uitnodigen("Wies", "kijker", log.CLI)

    for pagina in (
        gebruiker.client.get("/profiel").text,
        web.test_client().get("/inloggen").text,
        web.test_client().get(f"/uitnodiging/{code}").text,
    ):
        assert zonder_inline(pagina)
        assert 'src="/static/js/passkey.js"' in pagina
