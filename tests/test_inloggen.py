"""Eerste beheerder en inloggen met wachtwoord en TOTP (M1-03, ADR-001), per acceptatiecriterium.

Namen en wachtwoorden zijn verzonnen. De klok staat vast; `klok.vooruit` schuift hem op.
"""

import hashlib
import re
from types import SimpleNamespace

import pyotp
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from app import create_app
from app.domein import accounts
from app.inloggen import MISLUKT
from app.models import Gebruiker, Logregel, Uitnodiging, db
from tests.hulp import csrf, log_in, post

WACHTWOORD = "een-lang-wachtwoord"


def nodig_uit(web, naam="Bram"):
    """Voert de CLI uit en geeft de code uit de link."""
    uitvoer = web.test_cli_runner().invoke(args=["gebruiker", "uitnodigen", naam])
    assert uitvoer.exit_code == 0, uitvoer.output
    return re.search(r"/uitnodiging/(\S+)", uitvoer.output).group(1)


def geheim_op_pagina(html):
    return re.search(r'id="totp-geheim">([A-Z2-7]+)<', html).group(1)


def stel_in(client, code, klok, wachtwoord=WACHTWOORD, herhaling=None, totp=None):
    pad = f"/uitnodiging/{code}"
    geheim = geheim_op_pagina(client.get(pad).text)
    return post(
        client,
        pad,
        {
            "wachtwoord": wachtwoord,
            "herhaling": wachtwoord if herhaling is None else herhaling,
            "code": totp or pyotp.TOTP(geheim).at(klok.tijd),
        },
    )


def uit_db(web, model, **filters):
    with web.app_context():
        return db.session.scalars(select(model).filter_by(**filters)).all()


def acties(web):
    return [regel.actie for regel in sorted(uit_db(web, Logregel), key=lambda regel: regel.id)]


# 1. Een lege database: de CLI maakt een beheerder en één link


def test_cli_maakt_beheerder_met_een_link_en_bewaart_alleen_de_hash(web):
    code = nodig_uit(web)

    gebruiker = uit_db(web, Gebruiker)[0]
    assert (gebruiker.naam, gebruiker.rol) == ("Bram", "beheerder")
    assert gebruiker.wachtwoordhash is None
    uitnodiging = uit_db(web, Uitnodiging)[0]
    assert uitnodiging.code_hash == hashlib.sha256(code.encode()).hexdigest()
    assert code not in str(uitnodiging.__dict__)
    assert acties(web) == ["gebruiker.uitgenodigd"]
    regel = uit_db(web, Logregel)[0]
    assert (regel.actor_soort, regel.gegevens) == ("cli", {"rol": "beheerder"})


def test_cli_weigert_een_naam_met_een_ingesteld_account(web, maak_account):
    maak_account("Bram")
    uitvoer = web.test_cli_runner().invoke(args=["gebruiker", "uitnodigen", "bram"])
    assert uitvoer.exit_code != 0
    assert "al een account" in uitvoer.output


def test_nieuwe_uitnodiging_vervangt_de_oude_hash(web):
    oud = nodig_uit(web)
    nieuw = nodig_uit(web)

    assert oud != nieuw
    assert len(uit_db(web, Uitnodiging)) == 1
    client = web.test_client()
    assert client.get(f"/uitnodiging/{oud}").status_code == 404
    assert client.get(f"/uitnodiging/{nieuw}").status_code == 200


# 2. Een geldige link: wachtwoord en TOTP instellen


def test_geldige_link_stelt_methode_in_verbruikt_de_link_en_logt_in(web, klok):
    code = nodig_uit(web)
    client = web.test_client()

    antwoord = stel_in(client, code, klok)

    assert antwoord.status_code == 302
    assert "Bram" in client.get("/").text
    gebruiker = uit_db(web, Gebruiker)[0]
    assert gebruiker.wachtwoordhash.startswith("$argon2id$")
    assert uit_db(web, Uitnodiging) == []
    assert acties(web) == ["gebruiker.uitgenodigd", "gebruiker.ingelogd"]
    assert web.test_client().get(f"/uitnodiging/{code}").status_code == 404


def test_totp_geheim_staat_versleuteld_in_de_database(web, klok):
    code = nodig_uit(web)
    stel_in(web.test_client(), code, klok)

    opgeslagen = uit_db(web, Gebruiker)[0].totp_geheim
    with web.app_context():
        geheim = accounts.totp_geheim_voor(code)
    assert geheim.encode() not in opgeslagen
    assert Fernet(web.config["TOTP_SLEUTEL"]).decrypt(opgeslagen).decode() == geheim


def test_geheim_hoort_bij_de_uitnodiging_en_blijft_gelijk(web):
    een, twee = nodig_uit(web, "Bram"), nodig_uit(web, "Wies")
    client = web.test_client()
    assert geheim_op_pagina(client.get(f"/uitnodiging/{een}").text) == geheim_op_pagina(
        client.get(f"/uitnodiging/{een}").text
    )
    assert geheim_op_pagina(client.get(f"/uitnodiging/{een}").text) != geheim_op_pagina(
        client.get(f"/uitnodiging/{twee}").text
    )


def test_foute_totp_code_bij_de_uitnodiging_slaat_niets_op(web, klok):
    code = nodig_uit(web)
    antwoord = stel_in(web.test_client(), code, klok, totp="000000")
    assert antwoord.status_code == 422
    assert uit_db(web, Gebruiker)[0].wachtwoordhash is None
    assert len(uit_db(web, Uitnodiging)) == 1


# 3. Een gebruikte, verlopen of onbekende link


def test_gebruikte_verlopen_en_onbekende_link_geven_dezelfde_melding(web, klok):
    gebruikt = nodig_uit(web, "Bram")
    stel_in(web.test_client(), gebruikt, klok)
    verlopen = nodig_uit(web, "Wies")
    klok.vooruit(hours=24, seconds=1)

    antwoorden = [
        web.test_client().get(f"/uitnodiging/{code}") for code in (gebruikt, verlopen, "onbekend")
    ]

    assert {a.status_code for a in antwoorden} == {404}
    assert len({a.text for a in antwoorden}) == 1
    assert "ongeldig, verlopen of al gebruikt" in antwoorden[0].text


def test_link_is_nog_geldig_net_voor_24_uur(web, klok):
    code = nodig_uit(web)
    klok.vooruit(hours=23, minutes=59)
    assert web.test_client().get(f"/uitnodiging/{code}").status_code == 200


def test_verlopen_link_kan_ook_niet_meer_worden_verzonden(web, klok):
    code = nodig_uit(web)
    client = web.test_client()
    geheim = geheim_op_pagina(client.get(f"/uitnodiging/{code}").text)
    token = csrf(client, f"/uitnodiging/{code}")
    klok.vooruit(hours=25)
    antwoord = client.post(
        f"/uitnodiging/{code}",
        data={
            "csrf_token": token,
            "wachtwoord": WACHTWOORD,
            "herhaling": WACHTWOORD,
            "code": pyotp.TOTP(geheim).at(klok.tijd),
        },
    )
    assert antwoord.status_code == 404
    assert uit_db(web, Gebruiker)[0].wachtwoordhash is None


# 4. Wachtwoordregels


@pytest.mark.parametrize(
    ("wachtwoord", "veld"),
    [
        ("elf-tekens!", "wachtwoord"),
        ("x" * 129, "wachtwoord"),
        ("bram", "wachtwoord"),
        ("BRAM", "wachtwoord"),
    ],
)
def test_zwak_wachtwoord_wordt_geweigerd_met_uitleg_bij_het_veld(web, klok, wachtwoord, veld):
    code = nodig_uit(web)
    antwoord = stel_in(web.test_client(), code, klok, wachtwoord=wachtwoord)
    assert antwoord.status_code == 422
    assert f'id="{veld}-fout"' in antwoord.text
    assert 'aria-invalid="true"' in antwoord.text
    assert uit_db(web, Gebruiker)[0].wachtwoordhash is None


def test_wachtwoord_van_twaalf_tekens_mag_en_gelijke_naam_niet(web, klok):
    code = nodig_uit(web, "Bram Bram Bram")
    antwoord = stel_in(web.test_client(), code, klok, wachtwoord="bram bram bram")
    assert antwoord.status_code == 422
    assert stel_in(web.test_client(), code, klok, wachtwoord="123456789012").status_code == 302


def test_twee_verschillende_wachtwoorden_worden_geweigerd(web, klok):
    code = nodig_uit(web)
    antwoord = stel_in(web.test_client(), code, klok, herhaling="een-ander-wachtwoord")
    assert antwoord.status_code == 422
    assert 'id="herhaling-fout"' in antwoord.text


# 5. Vijf mislukte pogingen


def probeer(client, account, klok, wachtwoord=None, code=None):
    return post(
        client,
        "/inloggen",
        {
            "naam": account.naam,
            "wachtwoord": wachtwoord or account.wachtwoord,
            "code": code or pyotp.TOTP(account.geheim).at(klok.tijd),
        },
    )


def test_gewijzigde_totp_sleutel_geeft_de_gewone_melding(web, maak_account, klok):
    account = maak_account()
    web.config["TOTP_SLEUTEL"] = Fernet.generate_key().decode()

    antwoord = probeer(web.test_client(), account, klok)

    assert antwoord.status_code == 401
    assert MISLUKT in antwoord.text


def test_na_vijf_mislukte_pogingen_weigert_de_zesde_ook_de_juiste(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    for _ in range(5):
        assert probeer(client, account, klok, wachtwoord="een-fout-wachtwoord").status_code == 401

    zesde = probeer(client, account, klok)

    assert zesde.status_code == 401
    assert MISLUKT in zesde.text
    assert client.get("/").status_code == 302


def test_na_vijftien_minuten_kan_het_weer(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    for _ in range(5):
        probeer(client, account, klok, wachtwoord="een-fout-wachtwoord")

    klok.vooruit(minutes=14, seconds=59)
    assert probeer(client, account, klok).status_code == 401
    klok.vooruit(seconds=2)
    assert probeer(client, account, klok).status_code == 302
    assert client.get("/").status_code == 200


def test_foute_codes_tellen_ook_mee_en_een_geslaagde_inlog_zet_de_teller_terug(
    web, maak_account, klok
):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    for _ in range(4):
        probeer(client, account, klok, code="000000")
    assert probeer(client, account, klok).status_code == 302  # teller terug op nul
    client.post("/uitloggen", data={"csrf_token": csrf(client, "/")})

    klok.vooruit(seconds=30)
    for _ in range(4):
        probeer(client, account, klok, code="000000")
    assert probeer(client, account, klok).status_code == 302  # nog geen vergrendeling


def test_log_heeft_alleen_de_vergrendeling_en_de_geslaagde_inlog(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    for _ in range(6):
        probeer(client, account, klok, wachtwoord="een-fout-wachtwoord")
    klok.vooruit(minutes=16)
    probeer(client, account, klok)

    assert acties(web) == [
        "gebruiker.uitgenodigd",
        "gebruiker.ingelogd",  # de uitnodiging
        "gebruiker.vergrendeld",
        "gebruiker.ingelogd",
    ]
    assert uit_db(web, Logregel, actie="gebruiker.vergrendeld")[0].gegevens == {"minuten": 15}


# 6. Een onbekende naam


def test_onbekende_naam_geeft_dezelfde_melding_en_rekent_een_hash_door(
    web, maak_account, klok, monkeypatch
):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    aanroepen = []
    echt = accounts._hasher

    class Spion:
        """PasswordHasher staat geen vervanging van een methode toe; deze geeft alles door."""

        def verify(self, hash_, wachtwoord):
            aanroepen.append(hash_)
            return echt.verify(hash_, wachtwoord)

        def __getattr__(self, naam):
            return getattr(echt, naam)

    monkeypatch.setattr(accounts, "_hasher", Spion())

    onbekend = post(client, "/inloggen", {"naam": "Kees", "wachtwoord": "x" * 14, "code": "123456"})
    fout_wachtwoord = probeer(client, account, klok, wachtwoord="een-fout-wachtwoord")

    assert onbekend.status_code == fout_wachtwoord.status_code == 401
    assert MISLUKT in onbekend.text
    assert MISLUKT in fout_wachtwoord.text
    # Beide keren is een argon2-hash doorgerekend: bij Kees de dummyhash.
    assert len(aanroepen) == 2
    assert aanroepen[0] != aanroepen[1]
    assert all(hash_.startswith("$argon2id$") for hash_ in aanroepen)


def test_account_zonder_ingestelde_methode_kan_niet_inloggen(web):
    nodig_uit(web)
    antwoord = post(
        web.test_client(), "/inloggen", {"naam": "Bram", "wachtwoord": "x" * 14, "code": "123456"}
    )
    assert antwoord.status_code == 401
    assert MISLUKT in antwoord.text


def test_naam_is_niet_hoofdlettergevoelig(web, maak_account, klok):
    account = maak_account("Bram")
    klok.vooruit(minutes=1)
    account.naam = "bRAM"
    assert log_in(web.test_client(), account, klok).status_code == 302


# 7. Een TOTP-code uit de laatst gebruikte tijdstap


def test_code_uit_de_laatst_gebruikte_tijdstap_wordt_geweigerd(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    code = pyotp.TOTP(account.geheim).at(klok.tijd)
    assert log_in(client, account, code=code).status_code == 302
    client.post("/uitloggen", data={"csrf_token": csrf(client, "/")})

    opnieuw = log_in(client, account, code=code)

    assert opnieuw.status_code == 401
    assert client.get("/").status_code == 302


def test_code_van_de_volgende_tijdstap_werkt_wel(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    log_in(client, account, klok)
    client.post("/uitloggen", data={"csrf_token": csrf(client, "/")})

    klok.vooruit(seconds=30)
    assert log_in(client, account, klok).status_code == 302


def test_code_van_de_uitnodiging_geldt_niet_nog_een_keer_bij_het_inloggen(web, klok):
    code = nodig_uit(web)
    client = web.test_client()
    geheim = geheim_op_pagina(client.get(f"/uitnodiging/{code}").text)
    gebruikte = pyotp.TOTP(geheim).at(klok.tijd)
    stel_in(client, code, klok, totp=gebruikte)
    client.post("/uitloggen", data={"csrf_token": csrf(client, "/")})

    antwoord = post(
        client, "/inloggen", {"naam": "Bram", "wachtwoord": WACHTWOORD, "code": gebruikte}
    )
    assert antwoord.status_code == 401


@pytest.mark.parametrize("code", ["12345", "1234567", "abcdef", "١٢٣٤٥٦", ""])
def test_een_code_die_geen_zes_cijfers_is_wordt_geweigerd(web, maak_account, klok, code):
    account = maak_account()
    klok.vooruit(minutes=5)
    assert log_in(web.test_client(), account, code=code).status_code == 401


# 8. Uitloggen


def test_uitloggen_met_post_wist_de_cookie_en_vraagt_opnieuw_inlog(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    log_in(client, account, klok)
    assert client.get("/").status_code == 200

    antwoord = client.post("/uitloggen", data={"csrf_token": csrf(client, "/")})

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith("/inloggen")
    volgende = client.get("/")
    assert volgende.status_code == 302
    assert volgende.headers["Location"].endswith("/inloggen")


def test_uitloggen_kan_alleen_met_post_en_csrf_token(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    log_in(client, account, klok)

    assert client.get("/uitloggen").status_code == 405
    assert client.post("/uitloggen").status_code == 400
    assert client.get("/").status_code == 200


# 9. Een sessie van 12 uur


def test_sessie_van_twaalf_uur_vraagt_opnieuw_inlog(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    log_in(client, account, klok)

    klok.vooruit(hours=11, minutes=59)
    assert client.get("/").status_code == 200
    klok.vooruit(minutes=1)
    antwoord = client.get("/")

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith("/inloggen")


def test_sessie_met_een_oudere_sessieversie_geldt_niet_meer(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    log_in(client, account, klok)
    with web.app_context():
        db.session.execute(Gebruiker.__table__.update().values(sessieversie=1))
        db.session.commit()
    assert client.get("/").status_code == 302


def test_sessie_van_een_verwijderd_account_geldt_niet_meer(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    log_in(client, account, klok)
    with web.app_context():
        db.session.execute(Gebruiker.__table__.delete())
        db.session.commit()
    assert client.get("/").status_code == 302


# Poort en cookie


def test_zonder_inlog_zijn_alleen_inloggen_uitnodiging_health_en_static_open(web):
    client = web.test_client()
    open_ = {"inloggen.inloggen", "inloggen.uitnodiging", "health.live", "health.ready", "static"}
    for regel in web.url_map.iter_rules():
        if regel.endpoint in open_ or "GET" not in regel.methods or regel.arguments:
            continue
        antwoord = client.get(regel.rule)
        assert antwoord.status_code == 302, regel.rule
        assert antwoord.headers["Location"].endswith("/inloggen"), regel.rule
    assert client.get("/inloggen").status_code == 200
    assert client.get("/health/live").status_code == 200
    assert client.get("/static/ds/tokens/dajaks.css").status_code == 200


def test_inloggen_zonder_csrf_token_wordt_geweigerd(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    antwoord = web.test_client().post(
        "/inloggen",
        data={
            "naam": account.naam,
            "wachtwoord": account.wachtwoord,
            "code": pyotp.TOTP(account.geheim).at(klok.tijd),
        },
    )
    assert antwoord.status_code == 400
    assert uit_db(web, Gebruiker)[0].laatste_totp_stap is not None
    assert acties(web).count("gebruiker.ingelogd") == 1  # alleen de uitnodiging


def test_cookie_is_httponly_samesite_lax_en_secure_onder_https(omgeving, gemigreerde_db, klok):
    omgeving.setenv("DATABASE_URL", gemigreerde_db)
    omgeving.setenv("BASIS_URL", "https://localhost")
    app = create_app()
    antwoord = app.test_client().get("/inloggen", base_url="https://localhost")
    cookie = antwoord.headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Secure" in cookie


def test_cookie_bevat_geen_rol_en_geen_wachtwoord(web, maak_account, klok):
    account = maak_account()
    klok.vooruit(minutes=5)
    client = web.test_client()
    antwoord = log_in(client, account, klok)
    cookie = antwoord.headers["Set-Cookie"]
    sessie = web.session_interface.get_signing_serializer(web).loads(
        re.search(r"session=([^;]+)", cookie).group(1)
    )
    assert set(sessie) <= {"gid", "sv", "t", "csrf_token", "_permanent"}
    assert account.wachtwoord not in str(sessie)


def test_hele_stroom_werkt_met_alleen_de_rechten_van_planner_web(omgeving, gemigreerde_db, klok):
    """Uitnodigen via de CLI, instellen, inloggen en uitloggen als de databaserol van de dienst."""
    omgeving.setenv("DATABASE_URL", f"{gemigreerde_db}?options=-c%20role%3Dplanner_web")
    web = create_app()
    code = nodig_uit(web)
    client = web.test_client()
    stel_in(client, code, klok)
    client.post("/uitloggen", data={"csrf_token": csrf(client, "/")})
    klok.vooruit(seconds=30)
    with web.app_context():
        assert db.session.scalar(select(db.func.current_user())) == "planner_web"
        account = SimpleNamespace(
            naam="Bram", wachtwoord=WACHTWOORD, geheim=accounts.totp_geheim_voor(code)
        )

    assert log_in(client, account, klok).status_code == 302
    assert client.get("/").status_code == 200
