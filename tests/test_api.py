"""De container `api` (M3-02, #90, ADR-005 en ADR-013), per acceptatiecriterium.

Criterium 3 (`http://api:8000` zonder kop) en de criteria 4 en 5 voor zover Traefik ze bepaalt,
staan in `tests/proxy/draai.sh`; hier staat wat de applicatie zelf doet. Namen zijn verzonnen, de
klok staat vast (1 december 2026, 10:00 UTC), het token heet `test-rijksoverheid`.
De API draait als `planner_api` (fixture `api`), zoals in productie; tokens maakt een `web`-app.
"""

import ast
import io
import re
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from openapi_spec_validator import validate
from sqlalchemy import select
from sqlalchemy.exc import ProgrammingError

from app.api import LEEGLEZEN, MAX_BODY, bronnen, site, token_vereist
from app.domein import accounts, log, tokens
from app.models import Logregel, Robottoken, db
from tests.hulp import GEHEIM, KOPPELING, NAAM, RECHT, maak_token, roep

SPEC = Path("app/api/openapi.yaml")


def weigeringen(api):
    with api.web.app_context():
        vraag = select(Logregel).where(Logregel.actie == "api.geweigerd").order_by(Logregel.id)
        return [
            SimpleNamespace(
                soort=r.actor_soort,
                id=r.actor_id,
                naam=r.actor_naam,
                verwijzingen=r.verwijzingen,
                gegevens=r.gegevens,
            )
            for r in db.session.scalars(vraag)
        ]


def token_rij(api, naam=NAAM):
    with api.web.app_context():
        return db.session.scalar(select(Robottoken).where(Robottoken.naam == naam))


# Criterium 1: een geldig token via intern


def test_een_geldig_token_krijgt_naam_rechten_en_verloopt_op_en_geen_logregel(api, klok):
    waarde = maak_token(api, rechten=("site:importeren", RECHT))
    klok.vooruit(minutes=5)

    antwoord = roep(api, token=waarde)

    assert antwoord.status_code == 200
    antwoord_json = antwoord.get_json()
    verloopt_op = datetime.fromisoformat(antwoord_json.pop("verloopt_op"))
    assert antwoord_json == {"token": NAAM, "rechten": ["site:importeren", RECHT]}
    assert verloopt_op == token_rij(api).aangemaakt_op + timedelta(days=365)
    assert token_rij(api).laatst_gebruikt_op == klok.tijd
    assert weigeringen(api) == []
    with api.web.app_context():  # ook geen andere regel dan die van het maken
        assert db.session.scalars(select(Logregel.actie)).all() == ["token.aangemaakt"]


def test_laatst_gebruikt_op_loopt_mee_met_elke_aanroep(api, klok):
    waarde = maak_token(api)
    roep(api, token=waarde)
    klok.vooruit(hours=2)
    roep(api, token=waarde)
    assert token_rij(api).laatst_gebruikt_op == klok.tijd


def test_het_antwoord_wordt_niet_bewaard_en_het_token_blijft_buiten_de_bodytekst(api):
    waarde = maak_token(api)
    antwoord = roep(api, token=waarde)
    assert antwoord.headers["Cache-Control"] == "no-store"
    assert waarde not in antwoord.text


def test_bearer_mag_met_een_andere_schrijfwijze(api):
    waarde = maak_token(api)
    assert roep(api, headers={"Authorization": f"bearer {waarde}"}).status_code == 200


def test_het_clientadres_komt_uit_de_laatste_x_forwarded_for_van_traefik(api):
    waarde = maak_token(api)
    # Een vervalst adres staat links; Traefik voegt het echte adres achteraan toe (PROXY_HOPS=1).
    goed = roep(api, token=waarde, adres=f"203.0.113.7, {KOPPELING}")
    fout = roep(api, token=waarde, adres=f"{KOPPELING}, 203.0.113.7")
    assert (goed.status_code, fout.status_code) == (200, 401)


# Criterium 2: weigeringen, 401 of 403 zonder reden, logregel api.geweigerd


@pytest.mark.parametrize(
    ("situatie", "reden", "status"),
    [("verlopen", "verlopen", 401), ("ingetrokken", "ingetrokken", 401), ("ip", "ip", 401)],
)
def test_een_geweigerd_token_geeft_401_zonder_reden_en_een_logregel_met_naam_en_reden(
    api, klok, situatie, reden, status
):
    waarde = maak_token(api, dagen=1)
    adres = KOPPELING
    if situatie == "verlopen":
        klok.vooruit(days=2)
    elif situatie == "ingetrokken":
        with api.web.app_context():
            tokens.trek_in_op_naam(NAAM, log.CLI, accounts.nu())
            db.session.commit()
    else:
        adres = "10.208.0.9"

    antwoord = roep(api, token=waarde, adres=adres)

    assert antwoord.status_code == status
    assert antwoord.headers["WWW-Authenticate"] == "Bearer"
    assert antwoord.get_json() == {"fout": "Unauthorized"}  # geen reden, geen naam
    [regel] = weigeringen(api)
    assert (regel.soort, regel.naam, regel.gegevens) == ("token", NAAM, {"reden": reden})
    assert regel.verwijzingen == [f"token:{regel.id}"]
    assert token_rij(api).laatst_gebruikt_op is None  # een weigering telt niet als gebruik


def test_een_ip_in_ipv4_vorm_binnen_ipv6_valt_buiten_de_whitelist(api):
    waarde = maak_token(api)
    antwoord = roep(api, token=waarde, adres=f"::ffff:{KOPPELING}")
    assert antwoord.status_code == 401
    assert weigeringen(api)[0].gegevens == {"reden": "ip"}


def test_een_token_zonder_het_recht_van_het_endpoint_geeft_403_en_een_logregel(api):
    # /ik vraagt geen recht; de decorator wordt op een proefroute met een recht getoetst.
    api.add_url_rule("/api/v1/proef", "proef", token_vereist(RECHT)(lambda: {"ok": True}))
    zonder = maak_token(api, naam="test-zonder", rechten=("site:importeren",))
    met = maak_token(api, naam="test-met")

    geweigerd = roep(api, "/api/v1/proef", token=zonder)
    toegestaan = roep(api, "/api/v1/proef", token=met)

    assert geweigerd.status_code == 403
    assert geweigerd.get_json() == {"fout": "Forbidden"}
    assert toegestaan.status_code == 200
    [regel] = weigeringen(api)
    assert (regel.naam, regel.gegevens) == ("test-zonder", {"reden": "recht"})


@pytest.mark.parametrize(
    "koppen",
    [
        {},  # kop ontbreekt: stond eerst als TypeError in tokens.controleer(None, ...)
        {"Authorization": ""},
        {"Authorization": "Bearer "},
        {"Authorization": "Bearer"},
        {"Authorization": "Basic dXNlcjpwdw=="},
        {"Authorization": "Bearer geen-token"},
        {"Authorization": "Bearer djp_" + "A" * 60},  # juiste vorm, onbekende prefix
        {"Authorization": "Bearer djp_" + "\u00e9" * 60},
    ],
)
def test_een_ontbrekend_leeg_of_onbekend_token_geeft_401_en_een_logregel_onbekend(api, koppen):
    maak_token(api)

    antwoord = roep(api, headers=koppen)

    assert antwoord.status_code == 401
    [regel] = weigeringen(api)
    assert (regel.soort, regel.id, regel.naam) == ("token", None, "onbekend token")
    assert (regel.verwijzingen, regel.gegevens) == ([], {"reden": "onbekend"})


def test_een_token_met_een_goede_prefix_maar_een_verkeerd_geheim_is_onbekend(api):
    waarde = maak_token(api)
    antwoord = roep(api, token=waarde[:-1] + ("A" if waarde[-1] != "A" else "B"))
    assert antwoord.status_code == 401
    assert weigeringen(api)[0].naam == "onbekend token"  # de naam van een bestaand token lekt niet


def test_een_database_storing_geeft_een_500_als_json_zonder_details(api, monkeypatch):
    def stuk(*_):
        raise RuntimeError("wachtwoord=geheim")

    monkeypatch.setattr(tokens, "controleer", stuk)
    antwoord = roep(api, token="x")
    assert antwoord.status_code == 500
    assert antwoord.get_json() == {"fout": "Internal Server Error"}
    assert "geheim" not in antwoord.text


# Criterium 3: zonder geldige X-Planner-Proxy is alleen /health/ bereikbaar


@pytest.mark.parametrize("proxy", [None, "", "fout", GEHEIM + "x", GEHEIM[:-1], "\u00e9" * 40])
def test_zonder_geldige_proxykop_geeft_elk_pad_404_ook_met_een_geldig_token(api, proxy):
    waarde = maak_token(api)

    for pad in ("/api/v1/ik", "/api/v1/bestaat-niet", "/", "/tokens"):
        antwoord = roep(api, pad, token=waarde, proxy=proxy)
        assert antwoord.status_code == 404, (pad, proxy)
        assert antwoord.get_json() == {"fout": "Not Found"}, pad
    assert weigeringen(api) == []  # een aanroep buiten Traefik laat geen sporen in het log
    assert token_rij(api).laatst_gebruikt_op is None


def test_health_blijft_bereikbaar_zonder_proxykop(api):
    live = roep(api, "/health/live", proxy=None)
    ready = roep(api, "/health/ready", proxy=None)
    assert (live.status_code, live.get_json()) == (200, {"status": "ok"})
    # planner_api leest alembic_version: gereed betekent dat dat recht werkt.
    assert (ready.status_code, ready.get_json()) == (200, {"status": "ok"})


def test_een_pad_dat_op_health_lijkt_valt_onder_de_proxykop(api):
    for pad in ("/health/", "/health/live/", "/health/live/../ik", "/api/v1/../health/live"):
        assert roep(api, pad, proxy=None).status_code == 404, pad


def test_de_uitzondering_voor_health_geldt_alleen_voor_live_en_ready(api):
    api.add_url_rule("/health/proef", "gezondheidsproef", lambda: {"ok": True})
    assert roep(api, "/health/proef", proxy=None).status_code == 404
    assert roep(api, "/health/proef").status_code == 200


def test_de_container_api_kent_alleen_health_en_de_api(api):
    endpoints = {regel.endpoint for regel in api.url_map.iter_rules()}
    assert endpoints == {
        "health.live",
        "health.ready",
        "api.ik",
        "api.vakanties_importeren",
        "api.activiteiten_lezen",
        "api.leesverzoek",
        "api.evenementen_importeren",
        "api.lezen_mislukt",
        "api.concepten",
        "api.concept_resultaat",
    }  # geen static, geen schermen
    assert roep(api, "/static/ds/tokens/dajaks.css").status_code == 404
    assert roep(api, "/inloggen").status_code == 404


def test_de_api_zet_geen_sessiecookie(api):
    waarde = maak_token(api)
    antwoord = roep(api, token=waarde)
    assert "Set-Cookie" not in antwoord.headers
    assert api.config["SECRET_KEY"] is None  # geen sleutel voor sessies in deze container


# Criterium 5: de grootte (de rem van Traefik staat in tests/proxy/draai.sh)


def test_een_body_van_2_1_mb_geeft_413_als_json(api):
    waarde = maak_token(api)
    antwoord = roep(api, token=waarde, methode="POST", data=b"x" * 2_100_000)
    assert antwoord.status_code == 413
    assert antwoord.get_json() == {"fout": "Request Entity Too Large"}


class TelStroom(io.BytesIO):
    """Een invoerstroom die telt hoeveel bytes de applicatie leest."""

    gelezen = 0

    def read(self, n=-1):
        stuk = super().read(n)
        self.gelezen += len(stuk)
        return stuk

    def readinto(self, b):  # Werkzeug leest een chunked body met readinto
        n = super().readinto(b)
        self.gelezen += n
        return n


def test_een_te_grote_body_wordt_leeggelezen_voor_de_413_maar_begrensd(api):
    # Zonder het leeglezen ziet Traefik een afgebroken verbinding en geeft hij 502 (#127).
    waarde = maak_token(api)
    for grootte, verwacht in ((2_100_000, 2_100_000), (LEEGLEZEN + 1_000_000, LEEGLEZEN)):
        stroom = TelStroom(b"x" * grootte)
        antwoord = roep(
            api, token=waarde, methode="POST", input_stream=stroom, content_length=grootte
        )
        assert antwoord.status_code == 413
        assert stroom.gelezen == verwacht


def test_een_te_grote_chunked_body_wordt_ook_leeggelezen(api):
    # lees_body (chunked, zonder Content-Length) roept dezelfde te_groot aan als registreer (#127).
    stroom = TelStroom(b"x" * 2_100_000)
    antwoord = roep(
        api,
        "/api/v1/bronnen/vakanties",
        token=maak_token(api, rechten=["vakanties:importeren"]),
        methode="PUT",
        input_stream=stroom,
        headers={"Transfer-Encoding": "chunked"},
        environ_overrides={"wsgi.input_terminated": True},
    )
    assert antwoord.status_code == 413
    assert stroom.gelezen == 2_100_000


def test_de_grens_is_precies_2_mb_en_de_grootte_gaat_voor_het_token(api):
    waarde = maak_token(api)
    precies = roep(api, token=waarde, data=b"x" * MAX_BODY)  # GET zonder gebruik van de body
    een_te_veel = roep(api, token=waarde, data=b"x" * (MAX_BODY + 1))
    zonder_token = roep(api, data=b"x" * (MAX_BODY + 1))
    assert precies.status_code == 200
    assert (een_te_veel.status_code, zonder_token.status_code) == (413, 413)
    assert len(weigeringen(api)) == 0  # een te grote body wordt niet eens als token beoordeeld


def test_max_content_length_staat_op_2_mb(api):
    # Alleen de instelling. Wat een route met een chunked body (zonder Content-Length) doet, staat in
    # tests/test_vakanties.py (`lees_body` geeft 413); de proef met Traefik staat in tests/proxy/klant.py, api_groot.
    assert api.config["MAX_CONTENT_LENGTH"] == MAX_BODY


def test_een_methode_die_het_endpoint_niet_kent_geeft_405_als_json_met_allow(api):
    waarde = maak_token(api)
    antwoord = roep(api, token=waarde, methode="POST")
    assert antwoord.status_code == 405
    assert antwoord.get_json() == {"fout": "Method Not Allowed"}
    assert "GET" in antwoord.headers["Allow"]


# Rechten van de databaserol


def test_planner_api_mag_precies_wat_de_api_gebruikt(als_rol):
    assert als_rol("planner_api", "SELECT * FROM robottoken") == 0
    assert als_rol("planner_api", "UPDATE robottoken SET laatst_gebruikt_op = now()") == 0
    assert als_rol("planner_api", "SELECT version_num FROM alembic_version") == 1
    insert = (
        "INSERT INTO logregel (actor_soort, actor_naam, actie) "
        "VALUES ('token', 'x', 'api.geweigerd')"
    )
    assert als_rol("planner_api", insert + " RETURNING id, tijdstip") == 1
    assert als_rol("planner_api", "SELECT id, tijdstip FROM logregel") == 0


@pytest.mark.parametrize(
    ("sql", "tabel"),
    [
        ("UPDATE robottoken SET tokenhash = 'x'", "robottoken"),
        ("UPDATE robottoken SET ingetrokken_op = now()", "robottoken"),
        ("UPDATE robottoken SET rechten = '{}'", "robottoken"),
        ("DELETE FROM robottoken", "robottoken"),
        ("SELECT gegevens FROM logregel", "logregel"),
        ("SELECT * FROM logregel", "logregel"),
        ("UPDATE logregel SET actie = 'x'", "logregel"),
        ("DELETE FROM logregel", "logregel"),
        ("SELECT * FROM gebruiker", "gebruiker"),
        ("SELECT * FROM taakrun", "taakrun"),
        ("SELECT * FROM activiteit", "activiteit"),
        ("SELECT * FROM vakantie", "vakantie"),
        ("SELECT * FROM evenement", "evenement"),
    ],
)
def test_planner_api_krijgt_niets_anders(als_rol, sql, tabel):
    with pytest.raises(ProgrammingError, match=f"permission denied for table {tabel}"):
        als_rol("planner_api", sql)


def test_planner_api_maakt_geen_tokens(als_rol):
    insert = (
        "INSERT INTO robottoken (naam, prefix, tokenhash, rechten, whitelist, verloopt_op) "
        "VALUES ('x', 'AAAAAAAA', 'h', '{a}', '{10.0.0.0/8}', now() + interval '1 day')"
    )
    with pytest.raises(ProgrammingError, match="permission denied for table robottoken"):
        als_rol("planner_api", insert)


# Het contract: openapi.yaml


def spec():
    return yaml.safe_load(SPEC.read_text(encoding="utf-8"))


def test_openapi_yaml_is_een_geldige_specificatie():
    validate(spec())


def test_openapi_yaml_en_de_routes_van_de_api_komen_overeen(api):
    gedaan = {
        (re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", regel.rule.removeprefix("/api/v1")), methode.lower())
        for regel in api.url_map.iter_rules()
        if regel.endpoint.startswith("api.")
        for methode in regel.methods - {"HEAD", "OPTIONS"}
    }
    beschreven = {
        (pad, methode)
        for pad, acties in spec()["paths"].items()
        for methode in acties
        if methode in {"get", "post", "put", "patch", "delete"}
    }
    assert gedaan == beschreven
    assert spec()["servers"] == [{"url": "/api/v1"}]


def test_de_grenzen_in_openapi_yaml_zijn_gelijk_aan_die_van_de_code():
    """F2 en F3 (ADR-012): de grens van de body, het maximum aantal activiteiten en de bronnen."""
    schemas = spec()["components"]["schemas"]
    invoer = schemas["SiteActiviteiten"]["properties"]
    assert invoer["activiteiten"]["maxItems"] == site.MAX_ACTIVITEITEN
    assert {l["maxItems"] for l in invoer["keuzelijsten"]["properties"].values()} == {
        site.MAX_KEUZES
    }
    assert str(MAX_BODY) in spec()["components"]["responses"]["TeGroot"]["description"]
    activiteit = schemas["SiteActiviteit"]["properties"]
    assert {activiteit[k]["maxItems"] for k in ("categorieen", "tags")} == {site.MAX_KEUZES}
    bron = next(p for p in spec()["paths"]["/bronnen/{bron}/lezen-mislukt"]["post"]["parameters"])
    assert set(bron["schema"]["enum"]) == set(bronnen.BRONNEN)
    assert set(schemas["LezenMislukt"]["properties"]["reden"]["enum"]) == set(bronnen.REDENEN)
    assert (
        set(schemas["SiteActiviteit"]["required"])
        == site.VELDEN
        == set(schemas["SiteActiviteit"]["properties"])
    )


def test_elke_beschreven_route_noemt_de_weigeringen_en_de_beveiliging():
    for pad, acties in spec()["paths"].items():
        for methode, beschrijving in acties.items():
            assert {"401", "403", "404", "413", "429"} <= set(beschrijving["responses"]), (
                pad,
                methode,
            )
            assert beschrijving["security"] == [{"robottoken": []}], (pad, methode)


def test_het_antwoord_van_ik_heeft_de_velden_uit_de_specificatie(api):
    schema = spec()["components"]["schemas"]["Ik"]
    antwoord = roep(api, token=maak_token(api))
    assert set(antwoord.get_json()) == set(schema["properties"]) == set(schema["required"])
    assert re.fullmatch(r"[a-z]+:[a-z]+", antwoord.get_json()["rechten"][0])


def test_alleen_lees_body_leest_de_body_van_een_verzoek():
    """Werkzeug kapt een chunked body stil af op MAX_BODY (zie `lees_body`); elke andere leesroute mist de 413."""
    verboden_methodes = {"get_json", "get_data"}
    verboden_van_request = {"data", "form", "stream", "files", "values", "json"}
    gevonden = []
    for bestand in sorted(Path("app/api").glob("*.py")):
        boom = ast.parse(bestand.read_text())
        toegestaan = {
            n.lineno
            for f in ast.walk(boom)
            if isinstance(f, ast.FunctionDef) and f.name == "lees_body"
            for n in ast.walk(f)
            if hasattr(n, "lineno")
        }
        for n in ast.walk(boom):
            if not isinstance(n, ast.Attribute) or n.lineno in toegestaan:
                continue
            op_request = isinstance(n.value, ast.Name) and n.value.id == "request"
            if n.attr in verboden_methodes or (op_request and n.attr in verboden_van_request):
                gevonden.append(f"{bestand}:{n.lineno} {n.attr}")
    assert gevonden == [], "gebruik lees_body() in app/api/__init__.py"


def test_de_controle_op_bodyroutes_ziet_een_overtreding(tmp_path, monkeypatch):
    """De scanner hierboven mag niet stil niets vinden: hij ziet `request.get_json()` buiten `lees_body`."""
    (tmp_path / "app/api").mkdir(parents=True)
    (tmp_path / "app/api/fout.py").write_text(
        "from flask import request\n\ndef f():\n    return request.get_json()\n"
    )
    monkeypatch.chdir(tmp_path)

    with pytest.raises(AssertionError, match="fout.py:4 get_json"):
        test_alleen_lees_body_leest_de_body_van_een_verzoek()
