"""De integratiecontainer voor de schoolvakanties (M3-03, #91, ADR-011, ADR-012, ADR-017).

Eerst de container zelf tegen een nepbron en een nepplanner (criteria 1, 3, 4 en 6 voor zover de code ze bepaalt),
daarna de hele keten: container, de echte API als `planner_api`, de database en `/status` (criteria 1, 2, 4 en 5).
De proef van criterium 6 met een draaiende container (geen root, alleen-lezen, geen omleiding) staat in
`tests/proxy/draai.sh`. De nepbron levert verzonnen vakanties; de klok staat vast (1 december 2026).
"""

import json
import logging
import os
import re
import signal
import socket
import threading
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from werkzeug.serving import make_server

from app.api.bronnen import REDENEN
from app.domein.status import lees_status
from app.models import db
from integratie import __main__ as hoofd
from integratie import rijksoverheid, verkeer
from integratie.rijksoverheid import Mislukt
from integratie.verkeer import Onbereikbaar, TeGroot, vraag
from tests.hulp import GEHEIM, KOPPELING, NAAM, maak_token
from tests.test_vakanties import rijen, runs, zet_rij

VANDAAG = date(2026, 12, 1)
TOKEN = "djp_NEPTOKEN-niet-in-het-log"
NEPGEHEIM = "nepgeheim-7q2x-niet-tonen"
NEPBRONTEKST = "interne-foutmelding-van-de-bron-niet-tonen"


# Een nepserver op 127.0.0.1: de bron van de rijksoverheid en de planner


class Nep:
    """`antwoord(methode, pad)` geeft (status, bytes of iterator van bytes, koppen); alles wordt bijgehouden."""

    def __init__(self, antwoord):
        self.verzoeken = []
        nep = self

        class Handler(BaseHTTPRequestHandler):
            def _doe(self):
                lengte = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(lengte)
                nep.verzoeken.append(
                    SimpleNamespace(
                        methode=self.command, pad=self.path, koppen=dict(self.headers), body=body
                    )
                )
                status, data, koppen = antwoord(self.command, self.path)
                try:
                    self.send_response(status)
                    for naam, waarde in koppen.items():
                        self.send_header(naam, waarde)
                    if isinstance(data, bytes):
                        self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    for deel in [data] if isinstance(data, bytes) else data:
                        self.wfile.write(deel)
                        self.wfile.flush()
                except OSError:  # de client gaf het op (time-out); dat is de bedoeling van de proef
                    pass

            do_GET = do_PUT = do_POST = _doe

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        ).start()  # afsluiten duurt zo geen halve seconde

    def paden(self):
        return [v.pad for v in self.verzoeken]


@pytest.fixture
def nep():
    gestart = []

    def maak(antwoord):
        gestart.append(Nep(antwoord))
        return gestart[-1]

    yield maak
    for server in gestart:
        server.server.shutdown()
        server.server.server_close()


def regio(naam, start, eind):
    return {"region": naam, "startdate": start, "enddate": eind}


def schooljaar(jaar, *vakanties):
    """Een antwoord zoals de rijksoverheid het geeft, met veel witruimte in `type` en `schoolyear`."""
    inhoud = {
        "title": "Schoolvakanties",
        "schoolyear": f"\n              {jaar} \n            ",
        "vacations": [
            {"type": f"\n      {naam} \n          ", "regions": regios}
            for naam, regios in vakanties
        ],
    }
    return json.dumps({"id": "x", "content": [inhoud]}).encode()


JAAR_1 = schooljaar(
    "2026-2027",
    (
        "Testvakantie",
        [
            regio("noord", "2026-10-10T00:00:00.000Z", "2026-10-18T21:59:00.000Z"),
            regio("midden", "2026-10-17T00:00:00.000Z", "2026-10-25T22:59:00.000Z"),
            regio("zuid", "2026-10-17T00:00:00.000Z", "2026-10-25T22:59:00.000Z"),
        ],
    ),
    (
        "Proefvakantie",
        [regio("heel Nederland", "2026-12-19T00:00:00.000Z", "2027-01-03T22:59:00.000Z")],
    ),
    ("Zuidvakantie", [regio("zuid", "2027-02-13T00:00:00.000Z", "2027-02-21T22:59:00.000Z")]),
)
JAAR_2 = schooljaar(
    "2027-2028",
    ("Testvakantie", [regio("midden", "2027-10-16T00:00:00.000Z", "2027-10-24T21:59:00.000Z")]),
)
VAKANTIES_1 = [
    {"naam": "Testvakantie", "van": "2026-10-17", "tot": "2026-10-25"},
    {"naam": "Proefvakantie", "van": "2026-12-19", "tot": "2027-01-03"},
]
VAKANTIES_2 = [{"naam": "Testvakantie", "van": "2027-10-16", "tot": "2027-10-24"}]
BRONPAD = re.compile(r"/v1/infotypes/schoolholidays/schoolyear/(\d{4}-\d{4})\?output=json")


def bron(jaren=None, **uitzonderingen):
    """De antwoordfunctie van een nepbron: elk schooljaar in `jaren`, daarna 404."""
    jaren = {"2026-2027": JAAR_1, "2027-2028": JAAR_2} if jaren is None else jaren

    def antwoord(methode, pad):
        gevonden = BRONPAD.fullmatch(pad)
        if gevonden and gevonden[1] in uitzonderingen:
            return uitzonderingen[gevonden[1]]
        if gevonden and gevonden[1] in jaren:
            return 200, jaren[gevonden[1]], {"Content-Type": "text/plain"}
        return 404, b"Not found", {}

    return antwoord


def planner_antwoord(methode, pad):
    return (200 if methode == "PUT" else 201), b"{}", {"Content-Type": "application/json"}


def instelling(bron_url, api_url, tokenbestand, **extra):
    return hoofd.instellingen(
        {
            "BRON": "rijksoverheid",
            "BRON_URL": bron_url,
            "API_URL": api_url + "/api/v1",
            "API_TOKEN_FILE": str(tokenbestand),
            **extra,
        }
    )


@pytest.fixture
def tokenbestand(tmp_path):
    bestand = tmp_path / "api_token"
    bestand.write_text(TOKEN + "\n")
    return bestand


# Criterium 1: twee schooljaren en daarna 404


def test_de_container_vraagt_elk_schooljaar_tot_de_404_en_geeft_per_jaar_een_aanroep(nep):
    server = nep(bron())

    aanroepen, leeg = rijksoverheid.lees(server.url, VANDAAG)

    assert [BRONPAD.fullmatch(p)[1] for p in server.paden()] == [
        "2026-2027",
        "2027-2028",
        "2028-2029",
    ]
    assert aanroepen == [
        ("/bronnen/vakanties", {"schooljaar": "2026-2027", "vakanties": VAKANTIES_1}),
        ("/bronnen/vakanties", {"schooljaar": "2027-2028", "vakanties": VAKANTIES_2}),
    ]
    assert leeg is False


@pytest.mark.parametrize(
    ("vandaag", "eerste"),
    [
        (date(2026, 7, 31), "2025-2026"),  # nog de zomervakantie van het vorige schooljaar
        (date(2026, 8, 1), "2026-2027"),
        (date(2027, 1, 1), "2026-2027"),
        (date(2027, 7, 31), "2026-2027"),
        (date(2027, 8, 1), "2027-2028"),
    ],
)
def test_het_eerste_schooljaar_is_dat_van_vandaag(nep, vandaag, eerste):
    server = nep(bron({}))

    rijksoverheid.lees(server.url, vandaag)

    assert BRONPAD.fullmatch(server.paden()[0])[1] == eerste


def test_alleen_midden_en_heel_nederland_komen_mee_en_de_witruimte_is_weg(nep):
    server = nep(bron())

    (eerste, _tweede), _ = rijksoverheid.lees(server.url, VANDAAG)

    assert [v["naam"] for v in eerste[1]["vakanties"]] == [
        "Testvakantie",
        "Proefvakantie",
    ]  # geen Zuidvakantie
    assert eerste[1]["schooljaar"] == "2026-2027"


@pytest.mark.parametrize(
    ("utc", "dag"),
    [
        ("2027-01-03T22:59:00.000Z", "2027-01-03"),  # het voorbeeld uit ADR-017 en het issue
        ("2027-01-03T23:00:00.000Z", "2027-01-04"),  # middernacht in Nederland
        ("2026-10-17T00:00:00.000Z", "2026-10-17"),
        ("2027-07-16T22:00:00.000Z", "2027-07-17"),  # zomertijd: 00:00 in Nederland
        ("2027-07-16T21:59:00.000Z", "2027-07-16"),
        ("2026-10-25T22:59:00.000Z", "2026-10-25"),  # de dag dat de zomertijd eindigt
        ("2027-03-28T22:59:00.000Z", "2027-03-29"),  # de dag dat de zomertijd begint (00:59 CEST)
        (" 2027-01-03T22:59:00.000Z ", "2027-01-03"),
    ],
)
def test_een_tijdstip_in_utc_wordt_de_datum_in_nederland(utc, dag):
    assert rijksoverheid._dag(utc) == dag


# Criterium 4: time-out, 5xx en de andere storingen


@pytest.mark.parametrize(
    ("status", "reden"),
    [
        (500, "site_onbereikbaar"),
        (502, "site_onbereikbaar"),
        (503, "site_onbereikbaar"),
        (599, "site_onbereikbaar"),
        (400, "site_geweigerd"),
        (401, "site_geweigerd"),
        (403, "site_geweigerd"),
        (410, "site_geweigerd"),
        (429, "site_geweigerd"),
        (204, "site_geweigerd"),
        (302, "site_geweigerd"),
        (308, "site_geweigerd"),
    ],
)
def test_een_status_van_de_bron_geeft_de_reden_uit_de_lijst(nep, status, reden):
    server = nep(bron(**{"2026-2027": (status, NEPBRONTEKST.encode(), {})}))

    with pytest.raises(Mislukt) as fout:
        rijksoverheid.lees(server.url, VANDAAG)

    assert fout.value.reden == reden
    assert NEPBRONTEKST not in repr(fout.value)


def test_een_fout_in_het_tweede_schooljaar_geeft_geen_aanroepen(nep):
    server = nep(bron(**{"2027-2028": (500, b"", {})}))

    with pytest.raises(Mislukt):
        rijksoverheid.lees(
            server.url, VANDAAG
        )  # er is niets doorgegeven: lees geeft geen halve uitkomst


def test_een_omleiding_wordt_niet_gevolgd(nep):
    doel = nep(planner_antwoord)
    server = nep(bron(**{"2026-2027": (302, b"", {"Location": doel.url + "/elders"})}))

    with pytest.raises(Mislukt) as fout:
        rijksoverheid.lees(server.url, VANDAAG)

    assert fout.value.reden == "site_geweigerd"
    assert doel.verzoeken == []  # het adres uit Location is nooit aangeroepen


def test_een_time_out_geeft_site_onbereikbaar(nep, monkeypatch):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)
    server = nep(lambda methode, pad: (time.sleep(1.5), (200, JAAR_1, {}))[1])

    with pytest.raises(Mislukt) as fout:
        rijksoverheid.lees(server.url, VANDAAG)

    assert fout.value.reden == "site_onbereikbaar"


def test_een_body_die_druppelt_stopt_na_de_totale_tijd(nep, monkeypatch):
    """Elke byte komt binnen de socket-time-out, maar het antwoord duurt te lang: ook dat is een time-out."""
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.5)

    def langzaam():
        for _ in range(100):
            time.sleep(0.1)
            yield b"a"

    server = nep(lambda methode, pad: (200, langzaam(), {}))
    begin = time.monotonic()

    with pytest.raises(Onbereikbaar):
        vraag(server.url + "/x")

    assert time.monotonic() - begin < 1.5


def test_koppen_die_druppelen_stoppen_na_de_totale_tijd(monkeypatch):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.5)
    luister = socket.create_server(("127.0.0.1", 0))

    def druppel():
        verbinding, _ = luister.accept()
        verbinding.recv(4096)
        try:
            verbinding.sendall(b"HTTP/1.1 200 OK\r\nX-Druppel: ")
            for _ in range(100):
                time.sleep(0.1)
                verbinding.sendall(b"a")
        except OSError:  # de client gaf het op, zoals bedoeld
            pass
        finally:
            verbinding.close()

    threading.Thread(target=druppel, daemon=True).start()
    begin = time.monotonic()

    with pytest.raises(Onbereikbaar):
        vraag(f"http://127.0.0.1:{luister.getsockname()[1]}/x")

    luister.close()
    assert time.monotonic() - begin < 1.5


def test_na_een_verzoek_staat_de_wekker_uit_en_is_de_oude_afhandeling_terug(nep):
    oud = signal.getsignal(signal.SIGALRM)

    vraag(nep(lambda methode, pad: (200, b"x", {})).url + "/x")

    assert signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0)
    assert signal.getsignal(signal.SIGALRM) == oud


def wekker_gaat_af():
    """Wat de wekker doet: de afhandeling van `vraag` loopt, ook midden in de afhandeling van een fout."""
    afhandeling = signal.getsignal(signal.SIGALRM)
    if callable(afhandeling):  # buiten `vraag` is het SIG_DFL en gebeurt er niets
        afhandeling(signal.SIGALRM, None)


class _GeenVerbinding:
    """Een opener die direct een socketfout geeft."""

    def open(self, *args, **kwargs):
        raise OSError("socket")


def test_een_wekker_die_afgaat_in_de_afhandeling_van_de_socketfout_geeft_onbereikbaar(monkeypatch):
    """#187: de socket gaat eerst af en de wekker net daarna, binnen `except`; dat blijft Onbereikbaar."""

    class Naam(type):
        __name__ = property(lambda klasse: wekker_gaat_af() or "OSError")

    class Fout(OSError, metaclass=Naam):
        pass

    class Opener:
        def open(self, *args, **kwargs):
            raise Fout

    monkeypatch.setattr(verkeer, "_OPENER", Opener())
    oud = signal.getsignal(signal.SIGALRM)

    with pytest.raises(Onbereikbaar):
        vraag("http://127.0.0.1:9/x")

    assert signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0)
    assert signal.getsignal(signal.SIGALRM) == oud


def test_een_wekker_die_afgaat_vlak_voor_het_uitzetten_geeft_onbereikbaar(monkeypatch):
    """#187: de wekker gaat af in de `finally`, vóór `setitimer(0)` klaar is; de oude afhandeling komt toch terug."""
    monkeypatch.setattr(verkeer, "_OPENER", _GeenVerbinding())
    echt = signal.setitimer

    def uitzetten(welke, tijd, *rest):
        echt(welke, tijd, *rest)
        if tijd == 0:
            wekker_gaat_af()

    monkeypatch.setattr(verkeer.signal, "setitimer", uitzetten)
    oud = signal.getsignal(signal.SIGALRM)

    with pytest.raises(Onbereikbaar):
        vraag("http://127.0.0.1:9/x")

    monkeypatch.undo()
    assert signal.getsignal(signal.SIGALRM) == oud


def test_een_geweigerde_verbinding_geeft_site_onbereikbaar(nep):
    gestopt = nep(bron())
    gestopt.server.shutdown()
    gestopt.server.server_close()  # de poort bestaat nog als adres, maar niemand luistert

    with pytest.raises(Mislukt) as fout:
        rijksoverheid.lees(gestopt.url, VANDAAG)

    assert fout.value.reden == "site_onbereikbaar"


def test_een_antwoord_van_precies_de_grens_wordt_gelezen_en_een_byte_meer_niet(nep, monkeypatch):
    monkeypatch.setattr(verkeer, "MAX_ANTWOORD", 3000)
    precies = JAAR_1 + b" " * (3000 - len(JAAR_1))
    server = nep(bron({"2026-2027": precies}))

    aanroepen, _ = rijksoverheid.lees(server.url, VANDAAG)
    assert aanroepen[0][1]["schooljaar"] == "2026-2027"

    een_meer = nep(bron({"2026-2027": precies + b" "}))
    with pytest.raises(Mislukt) as fout:
        rijksoverheid.lees(een_meer.url, VANDAAG)
    assert fout.value.reden == "site_onleesbaar"
    with pytest.raises(TeGroot):
        vraag(een_meer.url + "/v1/infotypes/schoolholidays/schoolyear/2026-2027?output=json")


def test_de_omgeving_bepaalt_geen_route_naar_buiten(nep, monkeypatch):
    server = nep(bron())
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")  # een proxy waar niemand luistert
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")

    assert rijksoverheid.lees(server.url, VANDAAG)[0]


@pytest.mark.parametrize(
    "antwoord",
    [
        pytest.param(b"geen json", id="geen JSON"),
        pytest.param(b"\xff\xfe", id="geen UTF-8"),
        pytest.param(b"[" * 200_000, id="te diep genest"),
        pytest.param(b"{}", id="geen content"),
        pytest.param(b'{"content": []}', id="lege content"),
        pytest.param(b'{"content": "x"}', id="content is tekst"),
        pytest.param(b'{"content": [{"schoolyear": "2026-2027"}]}', id="geen vacations"),
        pytest.param(
            json.dumps({"content": [{"schoolyear": "2027-2028", "vacations": []}]}).encode(),
            id="een ander schooljaar dan gevraagd",
        ),
        pytest.param(
            json.dumps({"content": [{"schoolyear": 2026, "vacations": []}]}).encode(),
            id="schooljaar is een getal",
        ),
        pytest.param(
            json.dumps(
                {
                    "content": [
                        {"schoolyear": "2026-2027", "vacations": [{"type": "x", "regions": [{}]}]}
                    ]
                }
            ).encode(),
            id="regio zonder velden",
        ),
        pytest.param(
            schooljaar(
                "2026-2027",
                ("Testvakantie", [regio("midden", "2026-10-17T00:00:00", "2026-10-25T22:59:00Z")]),
            ),
            id="tijdstip zonder tijdzone",
        ),
        pytest.param(
            schooljaar(
                "2026-2027",
                ("Testvakantie", [regio("midden", "geen datum", "2026-10-25T22:59:00Z")]),
            ),
            id="geen tijdstip",
        ),
        pytest.param(
            schooljaar(
                "2026-2027", ("Testvakantie", [regio("midden", None, "2026-10-25T22:59:00Z")])
            ),
            id="tijdstip is null",
        ),
        pytest.param(
            json.dumps(
                {
                    "content": [
                        {
                            "schoolyear": "2026-2027",
                            "vacations": [
                                {
                                    "type": None,
                                    "regions": [
                                        regio(
                                            "midden",
                                            "2026-10-17T00:00:00.000Z",
                                            "2026-10-25T22:59:00.000Z",
                                        )
                                    ],
                                }
                            ],
                        }
                    ]
                }
            ).encode(),
            id="type is null",
        ),
    ],
)
def test_een_antwoord_dat_niet_klopt_geeft_site_onleesbaar(nep, antwoord):
    server = nep(bron({"2026-2027": antwoord}))

    with pytest.raises(Mislukt) as fout:
        rijksoverheid.lees(server.url, VANDAAG)

    assert fout.value.reden == "site_onleesbaar"


def test_een_schooljaar_zonder_vakantie_voor_midden_telt_als_leeg_en_de_rest_gaat_door(nep):
    zonder = schooljaar(
        "2026-2027",
        ("Zuidvakantie", [regio("zuid", "2027-02-13T00:00:00.000Z", "2027-02-21T22:59:00.000Z")]),
    )
    server = nep(bron({"2026-2027": zonder, "2027-2028": JAAR_2}))

    aanroepen, leeg = rijksoverheid.lees(server.url, VANDAAG)

    assert [a[1]["schooljaar"] for a in aanroepen] == ["2027-2028"]
    assert leeg is True


def test_een_eerste_schooljaar_dat_al_404_geeft_telt_als_leeg(nep):
    server = nep(bron({}))

    assert rijksoverheid.lees(server.url, VANDAAG) == ([], True)


def test_een_bron_die_nooit_404_geeft_houdt_de_lezing_niet_eindeloos_bezig(nep):
    server = nep(
        lambda methode, pad: (
            200,
            schooljaar(
                BRONPAD.fullmatch(pad)[1],
                (
                    "Testvakantie",
                    [regio("midden", "2026-10-17T00:00:00.000Z", "2026-10-25T22:59:00.000Z")],
                ),
            ),
            {},
        )
    )

    aanroepen, _ = rijksoverheid.lees(server.url, VANDAAG)

    assert len(server.verzoeken) == len(aanroepen) == rijksoverheid.MAX_JAREN


# De container: lezen en doorgeven


def test_een_lezing_geeft_elk_schooljaar_door_met_het_token_uit_het_bestand(nep, tokenbestand):
    planner = nep(planner_antwoord)
    config = instelling(nep(bron()).url, planner.url, tokenbestand)

    hoofd.lees_en_stuur(config, VANDAAG)

    assert [(v.methode, v.pad) for v in planner.verzoeken] == [
        ("PUT", "/api/v1/bronnen/vakanties")
    ] * 2
    assert [json.loads(v.body) for v in planner.verzoeken] == [
        {"schooljaar": "2026-2027", "vakanties": VAKANTIES_1},
        {"schooljaar": "2027-2028", "vakanties": VAKANTIES_2},
    ]
    assert {v.koppen["Authorization"] for v in planner.verzoeken} == {f"Bearer {TOKEN}"}


def test_het_tokenbestand_wordt_bij_elke_aanroep_opnieuw_gelezen(nep, tokenbestand):
    planner = nep(planner_antwoord)
    config = instelling(nep(bron()).url, planner.url, tokenbestand)

    hoofd.lees_en_stuur(config, VANDAAG)
    tokenbestand.write_text("djp_NIEUW")
    hoofd.lees_en_stuur(config, VANDAAG)

    assert [v.koppen["Authorization"] for v in planner.verzoeken] == [f"Bearer {TOKEN}"] * 2 + [
        "Bearer djp_NIEUW"
    ] * 2


@pytest.mark.parametrize(
    ("status", "reden"),
    [(500, "site_onbereikbaar"), (403, "site_geweigerd"), (200, "site_onleesbaar")],
)
def test_een_storing_geeft_niets_door_en_meldt_de_reden(nep, tokenbestand, status, reden):
    antwoord = b"geen json" if reden == "site_onleesbaar" else NEPBRONTEKST.encode()
    planner = nep(planner_antwoord)
    config = instelling(
        nep(bron({}, **{"2026-2027": (status, antwoord, {})})).url, planner.url, tokenbestand
    )

    hoofd.lees_en_stuur(config, VANDAAG)

    assert [(v.methode, v.pad) for v in planner.verzoeken] == [
        ("POST", "/api/v1/bronnen/rijksoverheid/lezen-mislukt")
    ]
    assert json.loads(planner.verzoeken[0].body) == {"reden": reden}
    assert reden in REDENEN


def test_een_leeg_schooljaar_geeft_de_andere_door_en_meldt_daarna_site_leeg(nep, tokenbestand):
    leeg = schooljaar(
        "2026-2027",
        ("Zuidvakantie", [regio("zuid", "2027-02-13T00:00:00.000Z", "2027-02-21T22:59:00.000Z")]),
    )
    planner = nep(planner_antwoord)
    config = instelling(
        nep(bron({"2026-2027": leeg, "2027-2028": JAAR_2})).url, planner.url, tokenbestand
    )

    hoofd.lees_en_stuur(config, VANDAAG)

    assert [(v.methode, v.pad) for v in planner.verzoeken] == [
        ("PUT", "/api/v1/bronnen/vakanties"),
        ("POST", "/api/v1/bronnen/rijksoverheid/lezen-mislukt"),
    ]
    assert json.loads(planner.verzoeken[1].body) == {"reden": "site_leeg"}


def test_een_losse_surrogaat_in_een_naam_gaat_als_escape_mee_en_stopt_de_lezing_niet(
    nep, tokenbestand
):
    jaar = schooljaar(
        "2026-2027",
        ("Zomer \ud800", [regio("midden", "2026-10-17T00:00:00.000Z", "2026-10-25T22:59:00.000Z")]),
    )
    planner = nep(planner_antwoord)
    config = instelling(nep(bron({"2026-2027": jaar})).url, planner.url, tokenbestand)

    hoofd.lees_en_stuur(config, VANDAAG)  # geen UnicodeEncodeError; de API beoordeelt de naam

    (verzoek,) = planner.verzoeken
    assert verzoek.pad == "/api/v1/bronnen/vakanties"
    assert b"\\ud800" in verzoek.body


def test_een_invoer_die_niet_te_coderen_is_meldt_site_onleesbaar_en_stuurt_niets_door(
    nep, tokenbestand, monkeypatch
):
    echt = hoofd.codeer

    def kapot(invoer):
        if "vakanties" in invoer:
            raise ValueError("niet te coderen")
        return echt(invoer)

    monkeypatch.setattr(hoofd, "codeer", kapot)
    planner = nep(planner_antwoord)
    config = instelling(nep(bron()).url, planner.url, tokenbestand)

    hoofd.lees_en_stuur(config, VANDAAG)

    assert [(v.pad, json.loads(v.body)) for v in planner.verzoeken] == [
        ("/api/v1/bronnen/rijksoverheid/lezen-mislukt", {"reden": "site_onleesbaar"})
    ]


def test_een_bron_zonder_schooljaren_meldt_site_leeg(nep, tokenbestand):
    planner = nep(planner_antwoord)
    config = instelling(nep(bron({})).url, planner.url, tokenbestand)

    hoofd.lees_en_stuur(config, VANDAAG)

    assert [json.loads(v.body) for v in planner.verzoeken] == [{"reden": "site_leeg"}]


def test_een_planner_die_niet_antwoordt_stopt_de_container_niet_en_het_log_noemt_alleen_de_soort(
    nep, tokenbestand, caplog
):
    gestopt = nep(planner_antwoord)
    gestopt.server.shutdown()
    gestopt.server.server_close()
    config = instelling(nep(bron()).url, gestopt.url, tokenbestand)

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.lees_en_stuur(config, VANDAAG)

    assert "De planner is niet bereikt (Onbereikbaar)" in caplog.text
    assert TOKEN not in caplog.text
    assert gestopt.url not in caplog.text


def test_een_ontbrekend_tokenbestand_stopt_de_container_niet_en_het_pad_staat_niet_in_het_log(
    nep, tmp_path, caplog
):
    planner = nep(planner_antwoord)
    config = instelling(nep(bron()).url, planner.url, tmp_path / "bestaat-niet-geheim")

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.lees_en_stuur(config, VANDAAG)

    assert "De planner is niet bereikt (FileNotFoundError)" in caplog.text
    assert "bestaat-niet-geheim" not in caplog.text
    assert planner.verzoeken == []


@pytest.mark.parametrize("status", [401, 403, 422, 500])
def test_een_afwijzing_door_de_planner_wordt_gelogd_en_de_rest_gaat_door(
    nep, tokenbestand, caplog, status
):
    planner = nep(lambda methode, pad: (status, b"geheime-uitleg-van-de-planner", {}))
    config = instelling(nep(bron()).url, planner.url, tokenbestand)

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.lees_en_stuur(config, VANDAAG)

    assert len(planner.verzoeken) == 2
    assert caplog.text.count(f"status {status}") == 2
    assert "geheime-uitleg" not in caplog.text


@pytest.mark.parametrize(
    "status, niveau, tekst",
    [
        (200, logging.INFO, "Doorgegeven aan de planner: /bronnen/vakanties, status 200"),
        (
            401,
            logging.WARNING,
            "De planner weigerde de aanroep: /bronnen/vakanties, status 401; controleer het token op /tokens",
        ),
        (
            403,
            logging.WARNING,
            "De planner weigerde de aanroep: /bronnen/vakanties, status 403; controleer het token op /tokens",
        ),
        (422, logging.WARNING, "De planner wees de invoer af: /bronnen/vakanties, status 422"),
        (500, logging.WARNING, "De planner gaf een fout: /bronnen/vakanties, status 500"),
    ],
)
def test_alleen_een_2xx_logt_doorgegeven(nep, tokenbestand, caplog, status, niveau, tekst):
    planner = nep(lambda methode, pad: (status, b"geheime-uitleg-van-de-planner", {}))
    config = instelling(nep(bron()).url, planner.url, tokenbestand)

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.lees_en_stuur(config, VANDAAG)

    regels = [(r.levelno, r.getMessage()) for r in caplog.records]
    assert (niveau, tekst) in regels
    assert ("Doorgegeven" in caplog.text) == (status == 200)
    assert TOKEN not in caplog.text
    assert "geheime-uitleg" not in caplog.text


def test_een_geweigerde_melding_van_een_mislukte_lezing_logt_geen_gemeld(nep, tokenbestand, caplog):
    planner = nep(lambda methode, pad: (401, b"", {}))
    config = instelling(nep(bron({})).url, planner.url, tokenbestand)

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.lees_en_stuur(config, VANDAAG)

    assert "Mislukte lezing gemeld" not in caplog.text
    assert "De planner weigerde de aanroep: site_leeg, status 401" in caplog.text


# De instellingen (ADR-009)


def test_de_standaardinstellingen_zijn_die_van_adr_009():
    config = hoofd.instellingen({"BRON": "rijksoverheid", "BRON_URL": "https://bron.invalid/"})

    assert (config.bron, config.url, config.interval) == (
        "rijksoverheid",
        "https://bron.invalid",
        60,
    )
    assert config.api_url == "http://traefik:8081/api/v1"
    assert config.tokenbestand == "/run/secrets/api_token"


@pytest.mark.parametrize(
    "omgeving",
    [
        pytest.param({}, id="niets"),
        pytest.param({"BRON": "rijksoverheid"}, id="BRON_URL ontbreekt"),
        pytest.param({"BRON_URL": "https://x.invalid"}, id="BRON ontbreekt"),
        pytest.param({"BRON": NEPGEHEIM, "BRON_URL": "https://x.invalid"}, id="onbekende bron"),
        pytest.param(
            {"BRON": "rijksoverheid", "BRON_URL": "https://x.invalid", "LEES_INTERVAL": NEPGEHEIM},
            id="geen getal",
        ),
        pytest.param(
            {"BRON": "rijksoverheid", "BRON_URL": "https://x.invalid", "LEES_INTERVAL": "0"},
            id="nul",
        ),
        pytest.param(
            {"BRON": "rijksoverheid", "BRON_URL": "https://x.invalid", "LEES_INTERVAL": "-5"},
            id="negatief",
        ),
    ],
)
def test_een_ongeldige_instelling_stopt_met_een_vaste_melding_zonder_de_waarde(omgeving):
    with pytest.raises(SystemExit) as fout:
        hoofd.instellingen(omgeving)

    assert NEPGEHEIM not in str(fout.value)
    assert len(str(fout.value)) < 100


def test_main_leest_direct_en_wacht_dan_het_interval_en_stopt_op_sigterm(
    monkeypatch, nep, tokenbestand
):
    planner = nep(planner_antwoord)
    bronserver = nep(bron())
    for naam, waarde in {
        "BRON": "rijksoverheid",
        "BRON_URL": bronserver.url,
        "API_URL": planner.url + "/api/v1",
        "API_TOKEN_FILE": str(tokenbestand),
        "LEES_INTERVAL": "1440",
    }.items():
        monkeypatch.setenv(naam, waarde)
    geregistreerd, geslapen = {}, []
    monkeypatch.setattr(
        hoofd.signal, "signal", lambda nummer, functie: geregistreerd.update({nummer: functie})
    )

    def slaap(seconden):
        geslapen.append(seconden)
        raise KeyboardInterrupt  # stopt de eindeloze lus na één ronde

    monkeypatch.setattr(hoofd.time, "sleep", slaap)

    with pytest.raises(KeyboardInterrupt):
        hoofd.main()

    assert geslapen == [1440 * 60]
    assert len(planner.verzoeken) == 2  # de eerste lezing is direct, niet pas na het interval
    with pytest.raises(SystemExit) as stop:
        geregistreerd[hoofd.signal.SIGTERM](hoofd.signal.SIGTERM, None)
    assert stop.value.code == 0


# De hele keten: container, API als planner_api, database en /status


@pytest.fixture
def keten(api, tmp_path, nep, klok):
    """De echte API achter een nepproxy die doet wat Traefik doet (proxykop en clientadres)."""

    def traefik(environ, start_response):
        environ["HTTP_X_PLANNER_PROXY"] = GEHEIM
        environ["HTTP_X_FORWARDED_FOR"] = KOPPELING
        return api.wsgi_app(environ, start_response)

    server = make_server("127.0.0.1", 0, traefik, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    bestand = tmp_path / "api_token"
    bestand.write_text(maak_token(api, NAAM))

    def leest(antwoord):
        """Laat de container één keer lezen van een nepbron met dit antwoord."""
        bronserver = nep(antwoord)
        config = instelling(bronserver.url, f"http://127.0.0.1:{server.server_port}", bestand)
        hoofd.lees_en_stuur(config, VANDAAG)
        return bronserver

    leest.token = bestand
    yield leest
    server.shutdown()
    server.server_close()


def status(api, klok):
    with api.web.app_context():
        return lees_status(klok.tijd)


def test_een_lezing_zet_de_vakanties_in_de_database_en_de_aantallen_in_taakrun(api, keten):
    bronserver = keten(bron())

    assert len(bronserver.verzoeken) == 3  # twee schooljaren en de 404
    assert rijen(api) == [
        (
            "Proefvakantie",
            date(2026, 12, 19),
            date(2027, 1, 3),
            "import",
            "2026-2027:proefvakantie",
        ),
        (
            "Testvakantie",
            date(2026, 10, 17),
            date(2026, 10, 25),
            "import",
            "2026-2027:testvakantie",
        ),
        (
            "Testvakantie",
            date(2027, 10, 16),
            date(2027, 10, 24),
            "import",
            "2027-2028:testvakantie",
        ),
    ]
    assert [(s, a["ontvangen"], a["nieuw"]) for s, a, _ in runs(api)] == [
        ("geslaagd", 2, 2),
        ("geslaagd", 1, 1),
    ]


def test_een_tweede_lezing_verandert_niets_en_de_vakanties_staan_in_de_status(api, keten, klok):
    keten(bron())
    voor = rijen(api)

    keten(bron())

    assert rijen(api) == voor
    assert [a["overgeslagen"] for _, a, _ in runs(api)[2:]] == [2, 1]
    lezing = status(api, klok)["laatste_lezing_vakanties"]
    assert (lezing["status"], lezing["reden"]) == ("geslaagd", None)
    assert (
        lezing["aantallen"]["overgeslagen"] == 1
    )  # van de laatste aanroep (het laatste schooljaar)


def test_een_aangepaste_of_verwijderde_vakantie_blijft_bij_de_volgende_lezing_ongewijzigd(
    api, keten
):
    zet_rij(api, "aangepast", "Testvakantie", "2026-10-18", "2026-10-19")
    zet_rij(api, "verwijderd", "Proefvakantie", "2026-12-20", "2026-12-21")
    voor = rijen(api)

    keten(bron())

    assert [r for r in rijen(api) if r[4].startswith("2026-")] == voor
    assert [(a["nieuw"], a["bijgewerkt"], a["overgeslagen"]) for _, a, _ in runs(api)[:1]] == [
        (0, 0, 2)
    ]


def test_een_naam_boven_100_tekens_is_ongeldig_en_de_rest_gaat_door(api, keten):
    lang = schooljaar(
        "2026-2027",
        ("x" * 101, [regio("midden", "2026-10-17T00:00:00.000Z", "2026-10-25T22:59:00.000Z")]),
        ("Testvakantie", [regio("midden", "2026-10-17T00:00:00.000Z", "2026-10-25T22:59:00.000Z")]),
    )

    keten(bron({"2026-2027": lang}, **{"2027-2028": (404, b"", {})}))

    assert [r[0] for r in rijen(api)] == ["Testvakantie"]
    assert runs(api)[0][1] == {
        "ontvangen": 2,
        "nieuw": 1,
        "bijgewerkt": 0,
        "overgeslagen": 0,
        "ongeldig": 1,
    }


@pytest.mark.parametrize(
    ("antwoord", "reden"),
    [
        ((500, NEPBRONTEKST.encode(), {}), "site_onbereikbaar"),
        ((403, NEPBRONTEKST.encode(), {}), "site_geweigerd"),
        ((200, NEPBRONTEKST.encode(), {}), "site_onleesbaar"),
    ],
)
def test_een_storing_laat_de_vakanties_ongemoeid_en_de_status_toont_de_reden(
    api, keten, klok, antwoord, reden
):
    keten(bron())
    voor, aantal_runs = rijen(api), len(runs(api))
    klok.vooruit(hours=1)

    keten(bron(**{"2026-2027": antwoord}))

    assert rijen(api) == voor  # er verandert niets
    assert runs(api)[aantal_runs:] == [("mislukt", {}, reden)]
    gegevens = status(api, klok)
    assert gegevens["laatste_lezing_vakanties"]["reden"] == reden
    assert f"De laatste lezing van de vakanties is mislukt ({reden})." in [
        w["tekst"] for w in gegevens["waarschuwingen"]
    ]


def test_een_bron_zonder_schooljaren_geeft_site_leeg_in_de_status(api, keten, klok):
    keten(bron({}))

    assert runs(api) == [("mislukt", {}, "site_leeg")]
    assert status(api, klok)["laatste_lezing_vakanties"]["reden"] == "site_leeg"


def test_een_time_out_van_de_bron_geeft_site_onbereikbaar_in_de_status(
    api, keten, klok, monkeypatch
):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)

    keten(lambda methode, pad: (time.sleep(1.5), (200, JAAR_1, {}))[1])

    assert runs(api) == [("mislukt", {}, "site_onbereikbaar")]
    assert rijen(api) == []
    assert status(api, klok)["laatste_lezing_vakanties"]["reden"] == "site_onbereikbaar"


# Criterium 5: een herkenbaar nepgeheim in de omgeving van de container komt nergens terecht


def alle_tekst(api, klok):
    """Alles wat de planner bewaart of toont: elke kolom van taakrun, logregel en vakantie, en /status."""
    with api.web.app_context():
        regels = [
            str(r)
            for tabel in ("taakrun", "logregel", "vakantie")
            for r in db.session.execute(text(f"SELECT * FROM {tabel}"))
        ]
        return "\n".join(regels) + json.dumps(lees_status(klok.tijd), default=str)


@pytest.mark.parametrize("status_van_de_bron", [500, 403, 200])
def test_een_nepgeheim_in_de_omgeving_komt_na_een_storing_niet_in_taakrun_status_of_log(
    api, keten, klok, monkeypatch, caplog, status_van_de_bron
):
    for naam in ("WP_APP_WACHTWOORD", "WP_GEBRUIKER", "DB_API_WACHTWOORD", "API_TOKEN"):
        monkeypatch.setenv(naam, NEPGEHEIM)
    assert NEPGEHEIM in os.environ.values()  # de controle zelf: het geheim is er

    with caplog.at_level(logging.DEBUG):
        keten(
            bron(**{"2026-2027": (status_van_de_bron, f"{NEPBRONTEKST} {NEPGEHEIM}".encode(), {})})
        )

    bewaard = alle_tekst(api, klok)
    assert "mislukt" in bewaard  # er is een storing gemeld, dus de controle hieronder zegt iets
    token = keten.token.read_text()
    assert token.startswith("djp_")  # de controle zelf: dit is de echte tokenwaarde van de keten
    for geheim in (NEPGEHEIM, NEPBRONTEKST, TOKEN, token):
        assert geheim not in bewaard
        assert geheim not in caplog.text


def test_een_tokenbestand_met_twee_regels_geeft_geen_uitzondering_en_geen_token_in_het_log(
    nep, tmp_path, caplog
):
    bestand = tmp_path / "api_token"
    bestand.write_text(f"{TOKEN}\n{NEPGEHEIM}\n")
    planner = nep(planner_antwoord)
    config = instelling(nep(bron()).url, planner.url, bestand)

    with caplog.at_level(logging.DEBUG):
        hoofd.lees_en_stuur(config, VANDAAG)  # geen uitzondering naar buiten

    assert planner.verzoeken == []
    assert "De planner is niet bereikt (ValueError)" in caplog.text
    assert TOKEN not in caplog.text
    assert NEPGEHEIM not in caplog.text
