"""Robottokens (M3-01, ADR-005), per acceptatiecriterium van #89.

Namen en wachtwoorden zijn verzonnen. De klok staat vast (1 december 2026, 10:00 UTC); de tokennaam
is `test-rijksoverheid`. Scherm en CLI draaien als `planner_web` (fixture `web_rol`), zoals in productie.
"""

import hashlib
import re
from datetime import timedelta
from types import SimpleNamespace

import pytest
from alembic import command
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from app import beheer, create_app
from app.domein import log, tokens
from app.domein.status import lees_status
from app.models import Logregel, Robottoken, db
from tests.hulp import csrf, log_in, post

NAAM = "test-rijksoverheid"
RECHT = "vakanties:importeren"
WAARDE = re.compile(r"djp_[A-Z2-7]{60}")


def cli(web, *argumenten):
    """Draait `flask token ...` en geeft het resultaat."""
    return web.test_cli_runner().invoke(args=["token", *argumenten])


def maak_via_cli(web, naam=NAAM, *extra):
    uitvoer = cli(web, "robot", naam, "--recht", RECHT, *extra)
    assert uitvoer.exit_code == 0, uitvoer.output
    return WAARDE.search(uitvoer.output).group(0)


def rij(web, naam=NAAM):
    with web.app_context():
        r = db.session.scalar(select(Robottoken).where(Robottoken.naam == naam))
        return r and SimpleNamespace(
            id=r.id,
            prefix=r.prefix,
            tokenhash=r.tokenhash,
            rechten=list(r.rechten),
            whitelist=[str(w) for w in r.whitelist],
            aangemaakt_op=r.aangemaakt_op,
            verloopt_op=r.verloopt_op,
            ingetrokken_op=r.ingetrokken_op,
        )


def regels(web, actie):
    with web.app_context():
        vraag = select(Logregel).where(Logregel.actie == actie).order_by(Logregel.id)
        return [
            SimpleNamespace(
                soort=r.actor_soort,
                naam=r.actor_naam,
                verwijzingen=r.verwijzingen,
                gegevens=r.gegevens,
            )
            for r in db.session.scalars(vraag)
        ]


def inloggen_als(web, maak_account, klok, naam, rol):
    account = maak_account(naam, rol)
    klok.vooruit(seconds=60)
    client = web.test_client()
    log_in(client, account, klok)
    return SimpleNamespace(client=client, account=account)


# 1. Maken met de CLI: de waarde één keer, de database bewaart prefix en SHA-256


def test_cli_toont_de_waarde_een_keer_en_bewaart_prefix_en_hash(web_rol, klok):
    uitvoer = cli(web_rol, "robot", NAAM, "--recht", RECHT)

    assert uitvoer.exit_code == 0, uitvoer.output
    waarden = WAARDE.findall(uitvoer.output)
    assert len(waarden) == 1  # eenmalig getoond
    waarde = waarden[0]
    token = rij(web_rol)
    assert token.prefix == waarde[4:12]
    assert token.tokenhash == hashlib.sha256(waarde.encode()).hexdigest()
    with web_rol.app_context():  # nergens in de tabel staat de waarde zelf
        alles = " ".join(
            str(v) for r in db.session.execute(text("SELECT * FROM robottoken")) for v in r
        )
        assert waarde not in alles
        assert waarde[12:] not in alles


def test_standaard_365_dagen_koppelnet_en_een_logregel_zonder_waarde(web_rol, klok):
    waarde = maak_via_cli(web_rol)

    token = rij(web_rol)
    assert token.rechten == [RECHT]
    assert token.whitelist == ["10.207.0.0/24"]  # KOPPELNET
    assert token.aangemaakt_op == klok.tijd
    assert token.verloopt_op == klok.tijd + timedelta(days=365)
    [regel] = regels(web_rol, "token.aangemaakt")
    assert (regel.soort, regel.naam) == ("cli", "cli")
    assert regel.verwijzingen == [f"token:{token.id}"]
    assert regel.gegevens["naam"] == NAAM
    tekst = str(regel.gegevens)
    assert waarde not in tekst and waarde[12:] not in tekst and token.tokenhash not in tekst


def test_cli_neemt_meer_rechten_een_whitelist_en_dagen_aan(web_rol, klok):
    uitvoer = cli(
        web_rol, "robot", NAAM, "--recht", "site:importeren", "--recht", RECHT,
        "--whitelist", "10.207.0.0/24", "--whitelist", "192.168.5.7", "--dagen", "30",
    )  # fmt: skip

    assert uitvoer.exit_code == 0, uitvoer.output
    token = rij(web_rol)
    assert token.rechten == ["site:importeren", RECHT]  # gesorteerd opgeslagen
    assert token.whitelist == ["10.207.0.0/24", "192.168.5.7/32"]
    assert token.verloopt_op == klok.tijd + timedelta(days=30)


def test_koppelnet_uit_de_omgeving_is_de_standaardwhitelist(web_rol, monkeypatch):
    monkeypatch.setenv("KOPPELNET", "172.20.0.0/16")

    app = create_app()
    uitvoer = cli(app, "robot", NAAM, "--recht", RECHT)

    assert uitvoer.exit_code == 0, uitvoer.output
    assert rij(app).whitelist == ["172.20.0.0/16"]


# 3. Geweigerd met uitleg


@pytest.mark.parametrize(
    ("argumenten", "uitleg"),
    [
        ([], "Kies minstens één recht"),
        (["--recht", "alles:doen"], "Onbekend recht: alles:doen"),
        (["--recht", RECHT, "--dagen", "1200"], "1 tot en met 1095"),
        (["--recht", RECHT, "--dagen", "1096"], "1 tot en met 1095"),
        (["--recht", RECHT, "--dagen", "0"], "1 tot en met 1095"),
        (["--recht", RECHT, "--dagen", "-5"], "1 tot en met 1095"),
        (["--recht", RECHT, "--whitelist", "0.0.0.0/0"], "te breed"),
        (["--recht", RECHT, "--whitelist", "::/0"], "te breed"),
        (["--recht", RECHT, "--whitelist", "10.0.0.0/7"], "te breed"),
        (["--recht", RECHT, "--whitelist", "2001:db8::/31"], "te breed"),
        (["--recht", RECHT, "--whitelist", "::ffff:0.0.0.0/96"], "IPv4-adressen in IPv6-vorm"),
        (["--recht", RECHT, "--whitelist", "::ffff:10.0.0.0/104"], "IPv4-adressen in IPv6-vorm"),
        (["--recht", RECHT, "--whitelist", "::/32"], "IPv4-adressen in IPv6-vorm"),
        (
            ["--recht", RECHT, "--whitelist", "10.207.0.0/24", "--whitelist", "0.0.0.0/0"],
            "te breed",
        ),
        (["--recht", RECHT, "--whitelist", "geen-netwerk"], "geen geldige reeks"),
        (["--recht", RECHT, "--whitelist", "10.207.0.5/24"], "geen geldige reeks"),  # bits rechts
    ],
)
def test_ongeldige_invoer_wordt_geweigerd_met_uitleg_en_maakt_niets(web_rol, argumenten, uitleg):
    uitvoer = cli(web_rol, "robot", NAAM, *argumenten)

    assert uitvoer.exit_code != 0
    assert uitleg in uitvoer.output
    assert "djp_" not in uitvoer.output.replace("djp_waarde", "")
    assert rij(web_rol) is None
    assert regels(web_rol, "token.aangemaakt") == []


@pytest.mark.parametrize(
    ("argumenten", "gelukt"),
    [
        (["--dagen", "1095"], True),
        (["--whitelist", "10.0.0.0/8"], True),
        (["--whitelist", "2001:db8::/32"], True),
        (["--whitelist", "10.207.0.0/24", "--whitelist", "::1"], True),
    ],
)
def test_de_grenzen_zelf_zijn_toegestaan(web_rol, argumenten, gelukt):
    uitvoer = cli(web_rol, "robot", NAAM, "--recht", RECHT, *argumenten)

    assert (uitvoer.exit_code == 0) is gelukt, uitvoer.output


@pytest.mark.parametrize("naam", ["", "a", "met spatie", "met/slash", "x" * 101, "<b>", "naam\n2"])
def test_een_ongeldige_naam_wordt_geweigerd(web_rol, naam):
    uitvoer = cli(web_rol, "robot", naam, "--recht", RECHT)

    assert uitvoer.exit_code != 0
    assert "De naam is 2 tot 100 tekens" in uitvoer.output


def test_een_tweede_token_met_dezelfde_naam_wordt_geweigerd_ook_na_intrekken(web_rol):
    maak_via_cli(web_rol)

    assert (
        "al een token met deze naam" in cli(web_rol, "robot", NAAM.upper(), "--recht", RECHT).output
    )
    assert cli(web_rol, "intrekken", NAAM).exit_code == 0
    tweede = cli(web_rol, "robot", NAAM, "--recht", RECHT)
    assert tweede.exit_code != 0
    assert "al een token met deze naam" in tweede.output


def test_een_naam_met_een_underscore_botst_niet_met_een_andere_naam(web_rol):
    maak_via_cli(web_rol, "robot_een")

    assert cli(web_rol, "robot", "robotxeen", "--recht", RECHT).exit_code == 0


# CLI intrekken


def test_cli_intrekt_op_naam_en_logt(web_rol, klok):
    maak_via_cli(web_rol)
    klok.vooruit(days=2)

    uitvoer = cli(web_rol, "intrekken", NAAM)

    assert uitvoer.exit_code == 0, uitvoer.output
    assert rij(web_rol).ingetrokken_op == klok.tijd
    [regel] = regels(web_rol, "token.ingetrokken")
    assert (regel.soort, regel.gegevens) == ("cli", {"naam": NAAM})


def test_cli_intrekken_weigert_een_onbekende_naam_en_een_tweede_keer(web_rol):
    assert "bestaat niet" in cli(web_rol, "intrekken", "bestaat-niet").output
    maak_via_cli(web_rol)
    assert cli(web_rol, "intrekken", NAAM).exit_code == 0

    tweede = cli(web_rol, "intrekken", NAAM)

    assert tweede.exit_code != 0
    assert "al ingetrokken" in tweede.output
    assert len(regels(web_rol, "token.ingetrokken")) == 1


# 2. Het scherm /tokens: alleen de beheerder, nooit waarde of hash


def test_bram_ziet_de_gegevens_maar_nooit_waarde_hash_of_prefix(web_rol, maak_account, klok):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    waarde = maak_via_cli(
        web_rol,
        NAAM,
        "--whitelist",
        "10.207.0.0/24",
        "--whitelist",
        "192.168.5.0/24",
        "--dagen",
        "30",
    )
    token = rij(web_rol)

    antwoord = bram.client.get("/tokens")

    assert antwoord.status_code == 200
    html = antwoord.text
    for gegeven in (
        NAAM,
        RECHT,
        "10.207.0.0/24, 192.168.5.0/24",
        "31-12-2026 11:01",
        "Nog niet gebruikt",
        "Actief",
    ):
        assert gegeven in html, gegeven
    assert waarde not in html and waarde[4:] not in html and token.tokenhash not in html
    assert token.prefix not in html
    assert "csrf_token" in html  # een knop met formulier om in te trekken


def test_het_scherm_toont_laatst_gebruikt_ingetrokken_en_verlopen(web_rol, maak_account, klok):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    for naam in ("een-token", "twee-token", "drie-token"):
        maak_via_cli(web_rol, naam)
    klok.vooruit(minutes=1)
    assert cli(web_rol, "intrekken", "twee-token").exit_code == 0
    klok.vooruit(days=366)  # alles is verlopen, wat niet is ingetrokken
    log_in(bram.client, bram.account, klok)  # de sessie is dan ook verlopen

    html = bram.client.get("/tokens").text

    assert html.count("Verlopen") == 2
    assert "Ingetrokken op 01-12-2026 11:02" in html  # het moment van intrekken, in lokale tijd
    assert html.count("intrekken</button>") == 2  # een ingetrokken token heeft geen knop meer


def test_zonder_tokens_staat_er_een_lege_staat(web_rol, maak_account, klok):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")

    assert "Er zijn nog geen robottokens." in bram.client.get("/tokens").text


@pytest.mark.parametrize(("naam", "rol"), [("Wies", "bewerker"), ("Kees", "kijker")])
def test_bewerker_en_kijker_krijgen_403_op_scherm_en_intrekken(
    web_rol, maak_account, klok, naam, rol
):
    maak_via_cli(web_rol)
    client = inloggen_als(web_rol, maak_account, klok, naam, rol).client
    token = csrf(client, "/")

    assert client.get("/tokens").status_code == 403
    antwoord = client.post(f"/tokens/{rij(web_rol).id}/intrekken", headers={"X-CSRFToken": token})
    assert antwoord.status_code == 403
    assert rij(web_rol).ingetrokken_op is None


def test_zonder_inlog_gaat_tokens_naar_het_inlogscherm(web_rol):
    antwoord = web_rol.test_client().get("/tokens")

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith("/inloggen")


# 4. Intrekken: recente inlog, CSRF, logregel


def intrek(client, token_id):
    return post(client, f"/tokens/{token_id}/intrekken", {}, "/tokens")


def test_bij_een_recente_inlog_trekt_bram_in_en_logt_hij_token_ingetrokken(
    web_rol, maak_account, klok
):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    waarde = maak_via_cli(web_rol)
    token = rij(web_rol)
    klok.vooruit(minutes=9, seconds=59)

    antwoord = intrek(bram.client, token.id)

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith("/tokens")
    assert rij(web_rol).ingetrokken_op == klok.tijd
    [regel] = regels(web_rol, "token.ingetrokken")
    assert (regel.soort, regel.naam) == ("account", "Bram")
    assert regel.verwijzingen == [f"token:{token.id}"]
    assert regel.gegevens == {"naam": NAAM}
    na = bram.client.get("/tokens").text
    assert f"Het token {NAAM} is ingetrokken." in na and "Ingetrokken op" in na
    assert waarde not in na


def test_zonder_recente_inlog_volgt_eerst_een_nieuwe_inlog_en_dan_gaat_het_door(
    web_rol, maak_account, klok
):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    maak_via_cli(web_rol)
    token = rij(web_rol)
    klok.vooruit(minutes=11)

    antwoord = intrek(bram.client, token.id)

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith("/inloggen")
    assert rij(web_rol).ingetrokken_op is None  # nog niets gebeurd
    assert regels(web_rol, "token.ingetrokken") == []

    log_in(bram.client, bram.account, klok)
    terug = bram.client.get("/tokens")
    assert terug.status_code == 200
    assert "Je bent opnieuw ingelogd" in terug.text
    assert rij(web_rol).ingetrokken_op is None  # de nieuwe inlog trekt niets in

    assert intrek(bram.client, token.id).status_code == 302
    assert rij(web_rol).ingetrokken_op is not None
    assert len(regels(web_rol, "token.ingetrokken")) == 1


def test_intrekken_zonder_csrf_token_geeft_400(web_rol, maak_account, klok):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    maak_via_cli(web_rol)

    assert bram.client.post(f"/tokens/{rij(web_rol).id}/intrekken").status_code == 400
    assert bram.client.get(f"/tokens/{rij(web_rol).id}/intrekken").status_code == 405
    assert rij(web_rol).ingetrokken_op is None


@pytest.mark.parametrize("token_id", [0, 999, 2**31, 2**63, 2**70])
def test_een_onbekend_of_te_groot_id_geeft_422_en_geen_500(web_rol, maak_account, klok, token_id):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")

    antwoord = intrek(bram.client, token_id)

    assert antwoord.status_code == 422
    assert "bestaat niet of is al ingetrokken" in antwoord.text
    assert regels(web_rol, "token.ingetrokken") == []


def test_een_tweede_keer_intrekken_geeft_422_en_geen_tweede_logregel(web_rol, maak_account, klok):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    maak_via_cli(web_rol)
    token_id = rij(web_rol).id
    assert intrek(bram.client, token_id).status_code == 302
    eerste = rij(web_rol).ingetrokken_op
    klok.vooruit(minutes=1)

    antwoord = intrek(bram.client, token_id)

    assert antwoord.status_code == 422
    assert rij(web_rol).ingetrokken_op == eerste  # het eerste moment blijft staan
    assert len(regels(web_rol, "token.ingetrokken")) == 1


def test_de_logregels_staan_in_het_technische_log(web_rol, maak_account, klok):
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    waarde = maak_via_cli(web_rol)
    intrek(bram.client, rij(web_rol).id)

    html = bram.client.get("/log").text

    assert "token.aangemaakt" in html and "token.ingetrokken" in html
    assert waarde not in html and rij(web_rol).tokenhash not in html


# 5. Status: waarschuwing 31 dagen vóór het verlopen, zonder waarde


def token_met_looptijd(db_sessie, klok, dagen, naam=NAAM, **kwargs):
    with_dagen = timedelta(days=dagen) if isinstance(dagen, (int, float)) else dagen
    waarde = tokens.maak(naam, [RECHT], [], None, log.CLI, klok.tijd)
    db_sessie.flush()
    token = db_sessie.scalar(select(Robottoken).where(Robottoken.naam == naam))
    token.aangemaakt_op = klok.tijd - timedelta(
        days=400
    )  # de database eist verloopt_op > aangemaakt_op
    token.verloopt_op = klok.tijd + with_dagen
    for sleutel, w in kwargs.items():
        setattr(token, sleutel, w)
    db_sessie.flush()
    return waarde


def waarschuwingen(klok):
    return [
        w["tekst"] for w in lees_status(klok.tijd)["waarschuwingen"] if "robottoken" in w["tekst"]
    ]


def test_een_token_dat_over_30_dagen_verloopt_geeft_een_waarschuwing_zonder_waarde(db_sessie, klok):
    waarde = token_met_looptijd(db_sessie, klok, 30)

    status = lees_status(klok.tijd)

    assert waarschuwingen(klok) == [f"Het robottoken {NAAM} verloopt binnen 31 dagen."]
    assert waarde not in str(status) and waarde[4:] not in str(status)
    assert tokens.lijst()[0].tokenhash not in str(status)
    assert [t["naam"] for t in status["robottokens"]] == [NAAM]


@pytest.mark.parametrize(
    ("looptijd", "waarschuwing"),
    [
        (timedelta(days=31), True),
        (timedelta(days=31, seconds=1), False),
        (timedelta(days=200), False),
        (timedelta(seconds=1), True),
        (timedelta(0), True),  # nu verlopen
        (timedelta(days=-3), True),
    ],
)
def test_grens_van_31_dagen(db_sessie, klok, looptijd, waarschuwing):
    token_met_looptijd(db_sessie, klok, looptijd)

    assert bool(waarschuwingen(klok)) is waarschuwing


def test_een_verlopen_token_zegt_dat_het_verlopen_is(db_sessie, klok):
    token_met_looptijd(db_sessie, klok, -1)

    assert waarschuwingen(klok) == [f"Het robottoken {NAAM} is verlopen."]


def test_een_ingetrokken_token_geeft_geen_waarschuwing_en_staat_niet_in_de_status(db_sessie, klok):
    token_met_looptijd(db_sessie, klok, 3, ingetrokken_op=klok.tijd)

    assert waarschuwingen(klok) == []
    assert lees_status(klok.tijd)["robottokens"] == []


def test_status_toont_laatst_gebruikt_en_werkt_als_planner_web(
    web_rol, maak_account, klok, monkeypatch
):
    echt = beheer.lees_status  # de route leest de echte klok; de test zet de vaste klok
    monkeypatch.setattr(beheer, "lees_status", lambda _nu: echt(klok.tijd))
    bram = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    waarde = maak_via_cli(web_rol, NAAM, "--dagen", "20")
    maak_via_cli(web_rol, "tweede-token", "--dagen", "300")

    html = bram.client.get("/status").text
    gegevens = bram.client.get("/status.json").get_json()

    assert f"Het robottoken {NAAM} verloopt binnen 31 dagen." in html
    assert "tweede-token verloopt" not in html
    assert "Nog niet gebruikt" in html
    assert [t["naam"] for t in gegevens["robottokens"]] == [NAAM, "tweede-token"]
    assert gegevens["robottokens"][0]["laatst_gebruikt_op"] is None
    assert waarde not in html + str(gegevens) and rij(web_rol).tokenhash not in html + str(gegevens)


# De controle per aanroep (ADR-005), zonder route


@pytest.fixture
def token(db_sessie, klok):
    """Een token met recht `vakanties:importeren` en whitelist 10.207.0.0/24 en 192.168.5.0/24."""
    waarde = tokens.maak(
        NAAM, [RECHT], ["10.207.0.0/24", "192.168.5.0/24"], None, log.CLI, klok.tijd
    )
    db_sessie.commit()
    return waarde


def test_een_geldig_token_van_een_toegestaan_adres_met_het_recht_slaagt(db_sessie, klok, token):
    gevonden, reden = tokens.controleer(token, "192.168.5.9", RECHT, klok.tijd)

    assert reden is None
    assert gevonden.naam == NAAM


@pytest.mark.parametrize(
    "waarde",
    ["", "djp_", "geen-token", "x" * 64, "djp_" + "A" * 60, "djp_" + "A" * 61],
)
def test_een_onbekende_of_misvormde_waarde_is_onbekend(db_sessie, klok, token, waarde):
    assert tokens.controleer(waarde, "10.207.0.5", RECHT, klok.tijd) == (None, "onbekend")


def test_een_goede_prefix_met_een_fout_geheim_is_onbekend(db_sessie, klok, token):
    fout = token[:-1] + ("A" if token[-1] != "A" else "B")

    assert tokens.controleer(fout, "10.207.0.5", RECHT, klok.tijd) == (None, "onbekend")


def test_de_volgorde_is_ingetrokken_dan_verlopen_dan_adres_dan_recht(db_sessie, klok, token):
    adres, recht = "8.8.8.8", "site:importeren"  # beide fout
    assert tokens.controleer(token, adres, recht, klok.tijd)[1] == "ip"
    assert tokens.controleer(token, "10.207.0.5", recht, klok.tijd)[1] == "recht"

    klok.vooruit(days=365)  # precies op het moment van verlopen is het token verlopen
    assert tokens.controleer(token, adres, recht, klok.tijd)[1] == "verlopen"
    assert tokens.controleer(token, adres, recht, klok.tijd - timedelta(seconds=1))[1] == "ip"

    tokens.trek_in(tokens.lijst()[0].id, log.CLI, klok.tijd)
    assert tokens.controleer(token, adres, recht, klok.tijd)[1] == "ingetrokken"


@pytest.mark.parametrize(
    "adres", ["10.207.1.1", "192.168.6.1", "::1", "geen-adres", "", "10.207.0.0/24"]
)
def test_een_adres_buiten_de_whitelist_of_geen_adres_is_ip(db_sessie, klok, token, adres):
    assert tokens.controleer(token, adres, RECHT, klok.tijd)[1] == "ip"


def test_controleer_schrijft_niets(db_sessie, klok, token):
    voor = db_sessie.scalar(select(Robottoken.laatst_gebruikt_op))

    tokens.controleer(token, "10.207.0.5", RECHT, klok.tijd)

    assert db_sessie.scalar(select(Robottoken.laatst_gebruikt_op)) == voor is None
    assert db_sessie.scalar(text("SELECT count(*) FROM logregel WHERE actie LIKE 'api.%'")) == 0


# Rechten per databaserol en de migratie


def recht(c, rol, tabel, soort, kolom=None):
    if kolom:
        return c.scalar(
            text("SELECT has_column_privilege(:r, :t, :k, :s)"),
            {"r": rol, "t": tabel, "k": kolom, "s": soort},
        )
    return c.scalar(
        text("SELECT has_table_privilege(:r, :t, :s)"), {"r": rol, "t": tabel, "s": soort}
    )


def test_planner_web_leest_voegt_toe_en_trekt_in_maar_wijzigt_niets_anders(gemigreerde_db):
    engine = create_engine(gemigreerde_db)
    with engine.connect() as c:
        assert recht(c, "planner_web", "robottoken", "SELECT") is True
        assert (
            recht(c, "planner_web", "robottoken", "INSERT") is True
        )  # voor `flask token robot` in web
        assert recht(c, "planner_web", "robottoken", "DELETE") is False
        assert recht(c, "planner_web", "robottoken", "UPDATE") is False  # niet op de hele tabel
        for kolom in (
            "id", "naam", "prefix", "tokenhash", "rechten", "whitelist", "aangemaakt_op",
            "verloopt_op", "laatst_gebruikt_op",
        ):  # fmt: skip
            assert recht(c, "planner_web", "robottoken", "UPDATE", kolom) is False, kolom
        assert recht(c, "planner_web", "robottoken", "UPDATE", "ingetrokken_op") is True
    engine.dispose()


def test_planner_taken_heeft_geen_enkel_recht_op_robottoken(gemigreerde_db):
    engine = create_engine(gemigreerde_db)
    with engine.connect() as c:
        for soort in ("SELECT", "INSERT", "UPDATE", "DELETE"):
            assert recht(c, "planner_taken", "robottoken", soort) is False, soort
    engine.dispose()


def test_planner_web_krijgt_een_fout_bij_wijzigen_buiten_ingetrokken_op_en_bij_verwijderen(als_rol):
    maak = (
        "INSERT INTO robottoken (naam, prefix, tokenhash, rechten, whitelist, verloopt_op) VALUES "
        "('x-token', 'ABCDEFGH', 'h', ARRAY['site:importeren'], ARRAY['10.0.0.0/8']::cidr[], now() + interval '1 day')"
    )
    assert als_rol("planner_web", maak) == 1
    assert als_rol("planner_web", "UPDATE robottoken SET ingetrokken_op = now()") == 0
    for sql in (
        "UPDATE robottoken SET naam = 'y'",
        "UPDATE robottoken SET whitelist = ARRAY['0.0.0.0/0']::cidr[]",
        "UPDATE robottoken SET laatst_gebruikt_op = now()",
        "DELETE FROM robottoken",
    ):
        with pytest.raises(ProgrammingError):
            als_rol("planner_web", sql)
    with pytest.raises(ProgrammingError):
        als_rol("planner_taken", "SELECT * FROM robottoken")


@pytest.mark.parametrize(
    ("kolommen", "fout"),
    [
        ("ARRAY[]::text[], ARRAY['10.0.0.0/8']::cidr[], now() + interval '1 day'", "niet_leeg"),
        ("ARRAY['site:importeren'], ARRAY[]::cidr[], now() + interval '1 day'", "niet_leeg"),
        (
            "ARRAY['site:importeren'], ARRAY['10.0.0.0/8']::cidr[], now() - interval '1 day'",
            "geldigheid",
        ),
    ],
)
def test_de_database_weigert_een_token_zonder_recht_zonder_whitelist_of_al_verlopen(
    als_rol, kolommen, fout
):
    sql = (
        "INSERT INTO robottoken (naam, prefix, tokenhash, rechten, whitelist, verloopt_op) "
        f"VALUES ('x-token', 'ABCDEFGH', 'h', {kolommen})"
    )
    with pytest.raises(IntegrityError, match=fout):
        als_rol("planner_web", sql)


def test_naam_en_prefix_zijn_uniek_zonder_onderscheid_in_hoofdletters(als_rol):
    rij = (
        "INSERT INTO robottoken (naam, prefix, tokenhash, rechten, whitelist, verloopt_op) VALUES "
        "('{naam}', '{prefix}', 'h', ARRAY['site:importeren'], ARRAY['10.0.0.0/8']::cidr[], now() + interval '1 day')"
    )
    # Eén transactie per aanroep van `als_rol`: twee rijen in één opdracht.
    for paar in (
        (("Aap", "AAAAAAAA"), ("aap", "BBBBBBBB")),
        (("a", "CCCCCCCC"), ("b", "CCCCCCCC")),
    ):
        with pytest.raises(IntegrityError):
            als_rol("planner_web", ";".join(rij.format(naam=n, prefix=p) for n, p in paar))


def test_downgrade_haalt_de_tabel_en_haar_rechten_weg_en_upgrade_zet_ze_terug(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    engine = create_engine(url)
    command.upgrade(alembic_config, "head")
    with engine.connect() as c:
        assert c.scalar(text("SELECT to_regclass('robottoken')")) is not None

    command.downgrade(alembic_config, "0011")
    with engine.connect() as c:
        assert (
            c.scalar(text("SELECT to_regclass('robottoken')")) is None
        )  # geen tabel, dus geen recht
        assert c.scalar(text("SELECT version_num FROM alembic_version")) == "0011"

    command.upgrade(alembic_config, "head")
    with engine.connect() as c:
        assert recht(c, "planner_web", "robottoken", "UPDATE", "ingetrokken_op") is True
        assert recht(c, "planner_web", "robottoken", "UPDATE", "naam") is False
        assert recht(c, "planner_web", "robottoken", "DELETE") is False
    engine.dispose()


def test_de_downgrade_werkt_met_tokens_in_de_tabel(alembic_config):
    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    command.upgrade(alembic_config, "head")
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO robottoken (naam, prefix, tokenhash, rechten, whitelist, verloopt_op) VALUES "
                "('x-token', 'ABCDEFGH', 'h', ARRAY['site:importeren'], ARRAY['10.0.0.0/8']::cidr[], now() + interval '1 day')"
            )
        )

    command.downgrade(alembic_config, "0011")

    with engine.connect() as c:
        assert c.scalar(text("SELECT to_regclass('robottoken')")) is None
    engine.dispose()


def test_de_actiecodes_zijn_technisch():
    assert {"token.aangemaakt", "token.ingetrokken"} <= log.TECHNISCH


@pytest.mark.parametrize("waarde", [None, "", " ", "djp_", 12, b"djp_"])
def test_controleer_geeft_onbekend_bij_een_ontbrekende_of_lege_waarde(web, klok, waarde):
    with web.app_context():
        assert tokens.controleer(waarde, "10.207.0.9", RECHT, klok.tijd) == (None, "onbekend")


def test_controleer_zonder_recht_vraagt_geen_recht(web, klok):
    waarde = maak_via_cli(web)
    with web.app_context():
        assert tokens.controleer(waarde, "10.207.0.9", None, klok.tijd)[1] is None
        assert tokens.controleer(waarde, "10.207.0.9", "site:importeren", klok.tijd)[1] == "recht"
