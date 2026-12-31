"""Rollen en standaard geweigerd (M1-04, ADR-015), per acceptatiecriterium.

Namen en wachtwoorden zijn verzonnen. De klok staat vast; `klok.vooruit` schuift hem op.
"""

import re
from types import SimpleNamespace

from sqlalchemy import select

from app import create_app, rollen
from app.domein import accounts
from app.inloggen import OPEN, ZONDER_SESSIE
from app.models import Gebruiker, db
from tests.hulp import csrf, log_in

METHODEN = ("GET", "POST", "PUT", "PATCH", "DELETE")
# Het testpad: er is nog geen route alleen voor beheerders, dus de test registreert er zelf een.
TESTPAD = "/alleen-beheerder"


def voeg_testroute_toe(web):
    web.add_url_rule(TESTPAD, "alleen_beheerder", lambda: "ok", methods=METHODEN)


def ingelogd(web, maak_account, klok, naam, rol):
    """Een testclient die als dit nieuwe account is ingelogd."""
    account = maak_account(naam, rol)
    klok.vooruit(seconds=60)  # de code van het instellen is gebruikt; een nieuwe tijdstap is nodig
    client = web.test_client()
    log_in(client, account, klok)
    return client


def zet_rol(web, naam, rol):
    """Wijzigt de rol in de database, zoals een beheerder zou doen."""
    with web.app_context():
        db.session.scalar(select(Gebruiker).filter_by(naam=naam)).rol = rol
        db.session.commit()


# 1. Elke route buiten de lijsten is dicht voor kijker en bewerker, voor elke methode


def test_route_buiten_de_lijsten_geeft_403_voor_kijker_en_bewerker(web, maak_account, klok):
    voeg_testroute_toe(web)
    clients = {
        rol: ingelogd(web, maak_account, klok, naam, rol)
        for naam, rol in (("Kees", "kijker"), ("Wies", "bewerker"))
    }
    # De CSRF-controle draait vóór de rolcontrole; zonder token zou een POST 400 geven en 403 maskeren.
    tokens = {rol: csrf(client, "/") for rol, client in clients.items()}
    eigen = {"kijker": rollen.KIJKER_TOEGESTAAN, "bewerker": rollen.BEWERKER_TOEGESTAAN}
    # Per rol de eigen lijst uitsluiten: een route alleen voor de bewerker moet de kijker weigeren.
    buiten_per_rol = {
        rol: [
            regel
            for regel in web.url_map.iter_rules()
            if regel.endpoint not in ZONDER_SESSIE | OPEN | eigen[rol]
        ]
        for rol in clients
    }
    buiten = buiten_per_rol["kijker"]

    # Niet leeg: het testpad en de accountroutes (M1-05) staan erin. Een vaste lijst zou bij elke
    # nieuwe beheerdersroute breken; de dichtheid van elke route in `buiten` wordt hieronder bewezen.
    assert TESTPAD in [regel.rule for regel in buiten]
    assert any(regel.endpoint.startswith("gebruikers.") for regel in buiten)
    assert {"/log", "/status", "/status.json"} <= {regel.rule for regel in buiten}
    # Profiel en de passkeyroutes zijn bewust open (M1-06) en staan dus niet in de gesloten lijst.
    assert not {r.rule for r in buiten} & {"/profiel", "/profiel/intrekken", "/inloggen/passkey"}
    # De vaste gegevens (M2-06): voor de bewerker open behalve de tochten; de kijker mag niets.
    regels_per_rol = {rol: {r.rule for r in lijst} for rol, lijst in buiten_per_rol.items()}
    assert {"/vakanties", "/evenementen", "/feestdagen", "/wekelijkse-tochten"} <= regels_per_rol[
        "kijker"
    ]
    assert "/vakanties" not in regels_per_rol["bewerker"]
    # De vaste activiteiten (M2-07): voor de bewerker open, voor de kijker dicht.
    paden = {
        "/vaste-activiteiten",
        "/vaste-activiteiten/<int:va_id>",
        "/vaste-activiteiten/<int:va_id>/verwijderen",
    }
    assert paden <= regels_per_rol["kijker"]
    assert not paden & regels_per_rol["bewerker"]
    assert {"/wekelijkse-tochten", "/wekelijkse-tochten/<int:rij_id>"} <= regels_per_rol["bewerker"]
    # De kalender (M2-08): lezen mag de kijker ook; wijzigen en het planningslog niet.
    wijzigen = {
        "/activiteiten/nieuw",
        "/activiteiten/toevoegen",
        "/activiteiten/<int:activiteit_id>/opslaan",
        "/activiteiten/<int:activiteit_id>/andere-datum",  # M3-06: voorstellen lezen
        "/activiteiten/<int:activiteit_id>/verzetten",  # M3-06: een datum kiezen
        "/activiteiten/<int:activiteit_id>/dit-jaar-niet",  # M3-07
        "/activiteiten/<int:activiteit_id>/toch-plannen",  # M3-07
        "/activiteiten/waarschuwingen",  # M3-08: lezen, maar alleen voor wie het formulier heeft
        "/activiteiten/<int:activiteit_id>/status",
        "/activiteiten/<int:activiteit_id>/verwijderen",
        "/planningslog",
    }
    assert wijzigen <= regels_per_rol["kijker"]
    assert not wijzigen & regels_per_rol["bewerker"]
    assert (
        not {"/kalender", "/activiteiten/<int:activiteit_id>", "/mogelijkheden"}
        & regels_per_rol["kijker"]
    )  # de lijst met mogelijkheden (M3-07) is te lezen voor elke rol
    # De robottokens (M3-01): alleen de beheerder, ook voor lezen.
    token_paden = {"/tokens", "/tokens/<int:token_id>/intrekken"}
    assert token_paden <= regels_per_rol["kijker"]
    assert token_paden <= regels_per_rol["bewerker"]
    # Klaar voor de site (M4-06): alleen de beheerder, ook voor lezen en voor terugzetten op klaar.
    concept_paden = {
        "/klaar-voor-de-site",
        "/klaar-voor-de-site/kiezen",
        "/klaar-voor-de-site/opdrachten/<int:opdracht_id>/opnieuw",
        "/klaar-voor-de-site/lezen",
        "/activiteiten/<int:activiteit_id>/terugzetten",
    }
    assert concept_paden <= regels_per_rol["kijker"]
    assert concept_paden <= regels_per_rol["bewerker"]
    for rol, client in clients.items():
        for regel in buiten_per_rol[rol]:
            for methode in sorted(regel.methods):  # ook HEAD en OPTIONS
                pad = re.sub(
                    r"<[^>]+>", "1", regel.rule
                )  # een route met een id, zoals /gebruikers/1/rol
                antwoord = client.open(pad, method=methode, headers={"X-CSRFToken": tokens[rol]})
                assert antwoord.status_code == 403, (rol, methode, regel.rule)


def test_beheerder_mag_de_testroute_en_de_lijsten_werken(web, maak_account, klok):
    voeg_testroute_toe(web)
    beheerder = ingelogd(web, maak_account, klok, "Bram", "beheerder")
    kijker = ingelogd(web, maak_account, klok, "Kees", "kijker")

    assert beheerder.get(TESTPAD).status_code == 200
    assert kijker.get("/").status_code == 200
    uitloggen = kijker.post("/uitloggen", data={"csrf_token": csrf(kijker, "/")})
    assert uitloggen.status_code == 302


# 2. De lijsten kloppen met de routes


def test_elk_endpoint_in_de_lijsten_bestaat(omgeving):
    endpoints = {regel.endpoint for regel in create_app().url_map.iter_rules()}

    assert rollen.BEWERKER_TOEGESTAAN | rollen.KIJKER_TOEGESTAAN <= endpoints
    assert OPEN | ZONDER_SESSIE <= endpoints  # ook de open routes (inloggen, passkeys) bestaan
    assert rollen.KIJKER_TOEGESTAAN <= rollen.BEWERKER_TOEGESTAAN


def test_de_bewerker_mag_de_vaste_gegevens_maar_geen_wekelijkse_tochten(omgeving):
    endpoints = {r.endpoint for r in create_app().url_map.iter_rules()}
    gegevens = {e for e in endpoints if e.startswith("gegevens.")}

    assert {e for e in gegevens if "tocht" in e} == {
        f"gegevens.tocht_{a}" for a in ("lijst", "toevoegen", "wijzigen", "verwijderen")
    }
    assert rollen.VASTE_GEGEVENS == {e for e in gegevens if "tocht" not in e}
    assert rollen.VASTE_GEGEVENS <= rollen.BEWERKER_TOEGESTAAN
    assert not rollen.VASTE_GEGEVENS & rollen.KIJKER_TOEGESTAAN
    for e in gegevens:
        assert rollen.mag("beheerder", e)
        assert not rollen.mag("kijker", e)
        assert rollen.mag("bewerker", e) == ("tocht" not in e)


def test_mag_per_rol():
    assert rollen.mag("beheerder", "elk.endpoint")
    assert rollen.mag("kijker", "web.start")
    assert not rollen.mag("kijker", "elk.endpoint")
    assert not rollen.mag("bewerker", "elk.endpoint")


# 3. Een onbekende rol


def test_onbekende_rol_geeft_403(web, maak_account, klok, monkeypatch):
    client = ingelogd(web, maak_account, klok, "Kees", "kijker")
    echt = accounts.gebruiker_voor_sessie
    # De databasecheck laat geen onbekende rol toe; de test zet de rol daarom op een kopie van het account.
    monkeypatch.setattr(
        accounts,
        "gebruiker_voor_sessie",
        lambda *args: SimpleNamespace(naam="Kees", rol="gast") if echt(*args) else None,
    )

    assert client.get("/").status_code == 403
    assert not rollen.mag("gast", "web.start")


# 4. Een rolwijziging geldt zonder nieuwe inlog


def test_rolwijziging_geldt_bij_het_volgende_verzoek_zonder_nieuwe_inlog(web, maak_account, klok):
    voeg_testroute_toe(web)
    client = ingelogd(web, maak_account, klok, "Kees", "kijker")
    with client.session_transaction() as sessie:
        assert "rol" not in sessie  # de cookie bevat de rol niet
        assert "kijker" not in str(dict(sessie))
    assert client.get(TESTPAD).status_code == 403

    zet_rol(web, "Kees", "beheerder")
    assert client.get(TESTPAD).status_code == 200

    zet_rol(web, "Kees", "kijker")
    assert client.get(TESTPAD).status_code == 403


# 5. Zonder inlog


def test_zonder_inlog_gaat_een_beschermde_route_naar_inloggen(web):
    voeg_testroute_toe(web)
    client = web.test_client()

    for pad in ("/", TESTPAD):
        antwoord = client.get(pad)
        assert antwoord.status_code == 302, pad
        assert antwoord.headers["Location"].endswith("/inloggen"), pad


def test_een_onbekend_pad_blijft_404_ook_voor_een_kijker(web, maak_account, klok):
    client = ingelogd(web, maak_account, klok, "Kees", "kijker")

    assert client.get("/bestaat-niet").status_code == 404


# Seed


def test_seed_maakt_drie_accounts_met_een_link_elk(web):
    uitvoer = web.test_cli_runner().invoke(args=["gebruiker", "seed"])

    assert uitvoer.exit_code == 0, uitvoer.output
    assert len(re.findall(r"/uitnodiging/\S+", uitvoer.output)) == 3
    with web.app_context():
        rollen_per_naam = {g.naam: g.rol for g in db.session.scalars(select(Gebruiker))}
    assert rollen_per_naam == {"Bram": "beheerder", "Wies": "bewerker", "Kees": "kijker"}


def test_seed_meldt_een_bestaand_account_en_gaat_door(web, maak_account):
    maak_account("Bram", "beheerder")

    uitvoer = web.test_cli_runner().invoke(args=["gebruiker", "seed"])

    assert uitvoer.exit_code == 0, uitvoer.output
    assert "Bram (beheerder): overgeslagen" in uitvoer.output
    assert len(re.findall(r"/uitnodiging/\S+", uitvoer.output)) == 2
    assert uitvoer.exception is None  # geen traceback


def test_seed_weigert_in_productie(web):
    web.config["APP_OMGEVING"] = "productie"

    uitvoer = web.test_cli_runner().invoke(args=["gebruiker", "seed"])

    assert uitvoer.exit_code != 0
    assert "productie" in uitvoer.output
    with web.app_context():
        assert db.session.scalars(select(Gebruiker)).all() == []


def test_de_bewerker_mag_de_vaste_activiteiten_en_de_kijker_niet(omgeving):
    endpoints = {r.endpoint for r in create_app().url_map.iter_rules()}

    assert rollen.VASTE_ACTIVITEITEN == {
        e for e in endpoints if e.startswith("vaste_activiteiten.")
    }
    assert len(rollen.VASTE_ACTIVITEITEN) == 4
    assert rollen.VASTE_ACTIVITEITEN <= rollen.BEWERKER_TOEGESTAAN
    assert not rollen.VASTE_ACTIVITEITEN & rollen.KIJKER_TOEGESTAAN
    assert all(
        rollen.mag("bewerker", e) and not rollen.mag("kijker", e) for e in rollen.VASTE_ACTIVITEITEN
    )


def test_de_webapp_kent_de_api_niet_en_de_lijsten_noemen_geen_api_endpoint(web, maak_account, klok):
    # De API heeft geen sessierol (M3-02): ze draait in een eigen container en staat in geen lijst.
    assert not [r.rule for r in web.url_map.iter_rules() if r.rule.startswith("/api/")]
    assert not {e for e in rollen.BEWERKER_TOEGESTAAN if e.startswith("api.")}
    client = ingelogd(web, maak_account, klok, "Bram", "beheerder")  # zelfs de beheerder
    assert client.get("/api/v1/ik").status_code == 404
    assert web.test_client().get("/api/v1/ik").status_code == 404


def test_een_route_met_alleen_post_geeft_een_kijker_met_get_405_en_met_post_403(
    web, maak_account, klok
):
    # De rolcontrole werkt per endpoint; zonder passende methode is er geen endpoint (M4-06, #94).
    client = ingelogd(web, maak_account, klok, "Kees", "kijker")
    pad = "/klaar-voor-de-site/kiezen"

    assert client.get(pad).status_code == 405
    assert client.post(pad, data={"csrf_token": csrf(client, "/")}).status_code == 403
