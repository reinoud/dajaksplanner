"""De integratiecontainer voor de evenementen van Uit Dordrecht (M3-05, #92, ADR-012, ADR-017).

Eerst de container zelf tegen een nepbron in de vorm van The Events Calendar en een nepplanner, daarna de hele
keten: container, de echte API als `planner_api`, de database en `/status`. De proef met een draaiende container
(geen root, alleen-lezen, geen omleiding, druppelende bron) staat in `tests/proxy/draai.sh`; criterium 1 (de
testopstelling) in `testopstelling/wordpress/`. Alleen verzonnen evenementen; de klok staat vast.
"""

import json
import logging
import math
import threading
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest
from werkzeug.serving import make_server

from app.domein.status import lees_status
from integratie import __main__ as hoofd
from integratie import uitdordrecht, verkeer
from integratie.rijksoverheid import Mislukt
from tests import test_integratie
from tests.hulp import GEHEIM, KOPPELING, NAAM, maak_token
from tests.test_evenementen import RECHT, rijen, runs, zet_rij
from tests.test_integratie import NEPBRONTEKST, NEPGEHEIM, TOKEN, planner_antwoord

nep, tokenbestand = test_integratie.nep, test_integratie.tokenbestand  # fixtures
VANDAAG = date(2026, 12, 1)
CATEGORIEEN = ("festival", "braderie-en-jaarmarkt", "dorpsfeest")
PAD = "/wp-json/tribe/events/v1/events"


def evenement(bron_id, titel="Testfeest", start="2027-06-04 22:00:00", eind="2027-06-05 21:59:59"):
    """Een evenement zoals The Events Calendar het geeft: `utc_*` zonder zone, de titel als HTML."""
    return {
        "id": bron_id,
        "title": titel,
        "start_date": "2027-06-05 00:00:00",
        "end_date": "2027-06-05 23:59:59",
        "utc_start_date": start,
        "utc_end_date": eind,
        "all_day": True,
        "timezone": "Europe/Amsterdam",
        "categories": [],
    }


def bron(categorieen=None, pool=(), **uitzonderingen):
    """De antwoordfunctie van een nepbron: per slug een lijst evenementen, in pagina's van `per_page`.

    Een slug in `uitzonderingen` geeft dat antwoord. Een onbekende slug geeft 400, zoals The Events Calendar.
    Een zoekvraag (`search`) geeft de evenementen uit `pool` waarvan de titel de zoekterm bevat, zoals de site
    ook "Big Rivers presents: ..." vindt bij "Big Rivers Festival"; een zoekterm in `uitzonderingen` geeft dat antwoord.
    """
    if categorieen is None:
        categorieen = {"festival": [evenement(101)], "dorpsfeest": [evenement(102, "Proefdorp")]}
    categorieen = {c: categorieen.get(c, []) for c in CATEGORIEEN} | categorieen

    def antwoord(methode, pad):
        deel = urlsplit(pad)
        query = {k: v[0] for k, v in parse_qs(deel.query).items()}
        slug = query.get("categories")
        if "search" in query:
            woord = (
                query["search"].casefold().split()[0]
            )  # de site zoekt vaag: één woord is genoeg voor een treffer
            gevonden = [e for e in pool if woord in e["title"].casefold()]
            if query["search"] in uitzonderingen:
                return uitzonderingen[query["search"]]
            lijst, per, pagina = gevonden, int(query["per_page"]), int(query["page"])
            inhoud = {
                "events": lijst[(pagina - 1) * per : pagina * per],
                "total": len(lijst),
                "total_pages": math.ceil(len(lijst) / per),
            }
            return 200, json.dumps(inhoud).encode(), {"Content-Type": "application/json"}
        if deel.path != PAD or slug not in categorieen | uitzonderingen:
            return 400, b'{"code": "rest_invalid_param"}', {}
        if slug in uitzonderingen:
            return uitzonderingen[slug]
        lijst, per, pagina = categorieen[slug], int(query["per_page"]), int(query["page"])
        inhoud = {
            "events": lijst[(pagina - 1) * per : pagina * per],
            "total": len(lijst),
            "total_pages": math.ceil(len(lijst) / per),
        }
        return 200, json.dumps(inhoud).encode(), {"Content-Type": "application/json"}

    return antwoord


def lees(server, categorieen=CATEGORIEEN, titels=()):
    return uitdordrecht.lees(server.url, VANDAAG, categorieen, titels)


def gevraagd(server):
    """Per verzoek aan de bron: (categorie, pagina)."""
    uit = []
    for pad in server.paden():
        query = parse_qs(urlsplit(pad).query)
        uit.append(((query.get("categories") or query["search"])[0], int(query["page"][0])))
    return uit


def instelling(bron_url, api_url, tokenbestand, **extra):
    return hoofd.instellingen(
        {
            "BRON": "uitdordrecht",
            "BRON_URL": bron_url,
            "API_URL": api_url + "/api/v1",
            "API_TOKEN_FILE": str(tokenbestand),
            **extra,
        }
    )


# Lezen: categorieën, ontdubbeling, pagina's (criterium 2)


def test_een_losse_surrogaat_in_een_titel_gaat_als_escape_mee_en_stopt_de_lezing_niet(
    nep, tokenbestand
):
    planner = nep(planner_antwoord)
    server = nep(bron({"festival": [evenement(101, "Feest \ud800"), evenement(102)]}))

    hoofd.lees_en_stuur(instelling(server.url, planner.url, tokenbestand), VANDAAG)

    (verzoek,) = planner.verzoeken
    assert verzoek.pad == "/api/v1/bronnen/evenementen"
    assert b"\\ud800" in verzoek.body


def test_een_evenement_in_twee_categorieen_gaat_een_keer_mee(nep):
    dubbel = evenement(101, "Testfeest")
    server = nep(
        bron({"festival": [dubbel], "dorpsfeest": [evenement(101, "Anders"), evenement(5)]})
    )

    aanroepen, leeg = lees(server)

    assert aanroepen == [
        (
            "/bronnen/evenementen",
            {
                "evenementen": [
                    {"bron_id": 101, "naam": "Testfeest", "van": "2027-06-05", "tot": "2027-06-05"},
                    {"bron_id": 5, "naam": "Testfeest", "van": "2027-06-05", "tot": "2027-06-05"},
                ]
            },
        )
    ]
    assert leeg is False


def test_een_titel_wordt_gezocht_en_alleen_een_gelijke_titel_komt_mee(nep):
    pool = [
        evenement(1, "Big Rivers Festival"),
        evenement(2, "Big Rivers presents: Proefband"),
        evenement(3, "Rivers Festival"),
    ]
    server = nep(bron({}, pool=pool))

    aanroepen, leeg = lees(server, (), ("Big Rivers Festival",))

    assert [e["bron_id"] for e in aanroepen[0][1]["evenementen"]] == [1]
    assert leeg is False
    assert gevraagd(server) == [("Big Rivers Festival", 1)]


def test_een_titel_met_codering_hoofdletters_of_extra_spaties_is_gelijk(nep):
    pool = [
        evenement(1, "Rivier  &amp;  Dorp  FEEST"),
        evenement(2, "Rivier &amp; Dorp feest extra"),
    ]
    server = nep(bron({}, pool=pool))

    aanroepen, _ = lees(server, (), ("rivier  &amp; Dorp  feest",))

    assert [e["bron_id"] for e in aanroepen[0][1]["evenementen"]] == [1]


def test_een_titel_wordt_niet_twee_keer_omgezet(nep):
    server = nep(
        bron({}, pool=[evenement(1, "Rivier &amp;amp; Dorp")])
    )  # de naam is "Rivier &amp; Dorp"

    aanroepen, _ = lees(server, (), ("Rivier & Dorp",))

    assert aanroepen[0][1]["evenementen"] == []


def test_een_evenement_via_categorie_en_titel_gaat_een_keer_mee(nep):
    festival = evenement(101, "Big Rivers Festival")
    server = nep(bron({"festival": [festival]}, pool=[festival]))

    aanroepen, _ = lees(server, CATEGORIEEN, ("Big Rivers Festival",))

    assert [e["bron_id"] for e in aanroepen[0][1]["evenementen"]] == [101]


def test_een_titel_buiten_de_categorieen_komt_naast_de_categorieen_mee(nep):
    server = nep(bron(pool=[evenement(7, "Big Rivers Festival")]))

    aanroepen, _ = lees(server, CATEGORIEEN, ("Big Rivers Festival",))

    assert sorted(e["bron_id"] for e in aanroepen[0][1]["evenementen"]) == [7, 101, 102]


def test_zonder_titels_wordt_er_niet_gezocht(nep):
    server = nep(bron(pool=[evenement(7, "Big Rivers Festival")]))

    lees(server, CATEGORIEEN, ())

    assert {titel for titel, _ in gevraagd(server)} == set(CATEGORIEEN)


def test_een_titel_zoekt_alle_paginas_en_hooguit_max_paginas(nep, monkeypatch):
    pool = [evenement(i, "Rivierfeest") for i in range(1, 121)]
    server = nep(bron({}, pool=pool))

    aanroepen, _ = lees(server, (), ("Rivierfeest",))

    assert len(aanroepen[0][1]["evenementen"]) == 120
    assert gevraagd(server) == [("Rivierfeest", 1), ("Rivierfeest", 2), ("Rivierfeest", 3)]

    monkeypatch.setattr(uitdordrecht, "MAX_PAGINAS", 2)
    server = nep(bron({}, pool=pool))
    aanroepen, _ = lees(server, (), ("Rivierfeest",))
    assert len(aanroepen[0][1]["evenementen"]) == 100


@pytest.mark.parametrize(
    ("antwoord", "reden"),
    [
        ((503, b"", {}), "site_onbereikbaar"),
        ((400, b"", {}), "site_geweigerd"),
        ((200, b"geen json", {}), "site_onleesbaar"),
    ],
)
def test_een_storing_bij_het_zoeken_van_een_titel_geeft_mislukt_zonder_iets_door_te_geven(
    nep, antwoord, reden
):
    server = nep(bron(pool=[], **{"Big Rivers Festival": antwoord}))

    with pytest.raises(Mislukt) as fout:
        lees(server, CATEGORIEEN, ("Big Rivers Festival",))

    assert fout.value.reden == reden


def test_elke_categorie_wordt_gevraagd_van_vandaag_tot_18_maanden_vooruit(nep):
    server = nep(bron())

    lees(server)

    assert gevraagd(server) == [(c, 1) for c in CATEGORIEEN]
    query = parse_qs(urlsplit(server.paden()[0]).query)
    assert query["start_date"] == ["2026-12-01"]
    assert date.fromisoformat(query["end_date"][0]) >= date(2028, 6, 1)
    assert query["per_page"] == ["50"]


def test_alle_paginas_van_een_categorie_worden_gelezen(nep):
    veel = [evenement(n) for n in range(1, 121)]  # 120 evenementen: drie pagina's van 50
    server = nep(bron({"festival": veel}))

    aanroepen, _ = lees(server, ("festival",))

    assert gevraagd(server) == [("festival", 1), ("festival", 2), ("festival", 3)]
    assert [e["bron_id"] for e in aanroepen[0][1]["evenementen"]] == list(range(1, 121))


def test_een_bron_die_steeds_een_volgende_pagina_meldt_houdt_de_lezing_niet_bezig(nep):
    server = nep(
        lambda methode, pad: (200, json.dumps({"events": [], "total_pages": 999}).encode(), {})
    )

    lees(server, ("festival",))

    assert len(server.verzoeken) == uitdordrecht.MAX_PAGINAS == 20


def test_meer_dan_1000_evenementen_gaan_in_aanroepen_van_hooguit_1000(nep):
    server = nep(
        bron(
            {
                "festival": [evenement(n) for n in range(1, 751)],
                "dorpsfeest": [evenement(n) for n in range(751, 1501)],
            }
        )
    )

    aanroepen, _ = lees(server, ("festival", "dorpsfeest"))

    assert [len(a[1]["evenementen"]) for a in aanroepen] == [1000, 500]
    assert aanroepen[1][1]["evenementen"][0]["bron_id"] == 1001


@pytest.mark.parametrize(
    ("utc", "dag"),
    [
        ("2027-06-04 22:00:00", "2027-06-05"),  # zomertijd: middernacht in Nederland
        ("2027-06-04 21:59:59", "2027-06-04"),
        ("2027-06-05 21:59:59", "2027-06-05"),  # het einde van een evenement van de hele dag
        ("2027-01-15 23:00:00", "2027-01-16"),  # wintertijd
        ("2027-01-15 22:59:59", "2027-01-15"),
        ("2027-03-27 23:30:00", "2027-03-28"),  # de nacht dat de zomertijd begint
        ("2027-10-30 22:30:00", "2027-10-31"),  # de nacht dat de zomertijd eindigt (00:30 CEST)
        ("2027-06-04T22:00:00+00:00", "2027-06-05"),
        ("2027-06-05T00:00:00+02:00", "2027-06-05"),
    ],
)
def test_een_tijdstip_in_utc_wordt_de_datum_in_nederland(utc, dag):
    assert uitdordrecht._dag(utc) == dag


def test_de_titel_is_platte_tekst_zonder_html_codering_en_met_enkele_spaties(nep):
    titel = "  Braderie &amp; markt &#8211; Dordt\n &lt;b&gt; "
    server = nep(bron({"festival": [evenement(1, titel)]}))

    aanroepen, _ = lees(server, ("festival",))

    assert aanroepen[0][1]["evenementen"][0]["naam"] == "Braderie & markt \u2013 Dordt <b>"


@pytest.mark.parametrize(
    ("titel", "naam"),
    [
        pytest.param("x" * 100, "x" * 100, id="100 tekens blijft"),
        pytest.param("x" * 101, "x" * 99 + "\u2026", id="101 tekens wordt 99 en een beletselteken"),
        pytest.param("&amp;" * 100, "&" * 100, id="entiteiten tellen na het decoderen"),
        pytest.param("&amp;" * 101, "&" * 99 + "\u2026", id="101 na het decoderen"),
    ],
)
def test_een_lange_naam_wordt_ingekort_tot_100_tekens(nep, titel, naam):
    """Een naam boven 100 tekens zou de API weigeren; dan viel het evenement weg en gaf het geen botsing."""
    server = nep(bron({"festival": [evenement(1, titel)]}))

    aanroepen, _ = lees(server, ("festival",))

    assert aanroepen[0][1]["evenementen"][0]["naam"] == naam


# Een categorie zonder evenementen (criterium 4)


def test_een_categorie_zonder_evenementen_is_geen_storing(nep):
    server = nep(bron({"festival": [], "dorpsfeest": [evenement(102)]}))

    aanroepen, leeg = lees(server)

    assert [e["bron_id"] for e in aanroepen[0][1]["evenementen"]] == [102]
    assert leeg is False
    assert gevraagd(server) == [
        (c, 1) for c in CATEGORIEEN
    ]  # na een lege categorie gaat de lezing door


def test_geen_enkel_evenement_in_alle_categorieen_geeft_een_lege_aanroep_en_geen_storing(nep):
    assert lees(nep(bron({}))) == ([("/bronnen/evenementen", {"evenementen": []})], False)


# Storingen


@pytest.mark.parametrize(
    ("status", "reden"),
    [
        (500, "site_onbereikbaar"),
        (503, "site_onbereikbaar"),
        (400, "site_geweigerd"),
        (403, "site_geweigerd"),
        (404, "site_geweigerd"),  # bij The Events Calendar is 404 geen einde maar een fout
        (429, "site_geweigerd"),
        (302, "site_geweigerd"),
    ],
)
def test_een_status_van_de_bron_geeft_de_reden_uit_de_lijst(nep, status, reden):
    server = nep(bron(dorpsfeest=(status, NEPBRONTEKST.encode(), {"Location": "/elders"})))

    with pytest.raises(Mislukt) as fout:
        lees(server)  # festival en braderie-en-jaarmarkt waren al gelezen: er gaat niets door

    assert fout.value.reden == reden
    assert NEPBRONTEKST not in repr(fout.value)
    assert "/elders" not in server.paden()


def test_een_onbekende_categorie_geeft_site_geweigerd(nep):
    with pytest.raises(Mislukt) as fout:
        lees(nep(bron()), ("bestaat-niet",))

    assert fout.value.reden == "site_geweigerd"


def test_een_geweigerde_verbinding_geeft_site_onbereikbaar(nep):
    gestopt = nep(bron())
    gestopt.server.shutdown()
    gestopt.server.server_close()

    with pytest.raises(Mislukt) as fout:
        lees(gestopt)

    assert fout.value.reden == "site_onbereikbaar"


def test_een_te_groot_antwoord_geeft_site_onleesbaar(nep, monkeypatch):
    monkeypatch.setattr(verkeer, "MAX_ANTWOORD", 100)

    with pytest.raises(Mislukt) as fout:
        lees(nep(bron({"festival": [evenement(1), evenement(2)]})))

    assert fout.value.reden == "site_onleesbaar"


def _met(**velden):
    return json.dumps({"events": [{**evenement(1), **velden}], "total_pages": 1}).encode()


@pytest.mark.parametrize(
    "antwoord",
    [
        pytest.param(b"geen json", id="geen JSON"),
        pytest.param(b"[" * 200_000, id="te diep genest"),
        pytest.param(b"{}", id="leeg object"),
        pytest.param(b'{"events": [], "total_pages": "1"}', id="total_pages is tekst"),
        pytest.param(b'{"events": {}, "total_pages": 1}', id="events is een object"),
        pytest.param(b'{"events": [1], "total_pages": 1}', id="evenement is een getal"),
        pytest.param(_met(id="101"), id="id is tekst"),
        pytest.param(_met(id=True), id="id is een bool"),
        pytest.param(_met(title=None), id="titel is null"),
        pytest.param(_met(utc_start_date="geen datum"), id="geen tijdstip"),
        pytest.param(_met(utc_end_date=None), id="tijdstip is null"),
        pytest.param(_met(utc_start_date="9999-12-31 23:30:00"), id="datum buiten het bereik"),
        pytest.param(_met(utc_end_date="0001-01-01 00:00:00+05:00"), id="datum voor het jaar 1"),
        pytest.param(
            json.dumps({"events": [{"id": 1, "title": "x"}], "total_pages": 1}).encode(),
            id="tijdstippen ontbreken",
        ),
    ],
)
def test_een_antwoord_dat_niet_klopt_geeft_site_onleesbaar(nep, antwoord):
    server = nep(bron(festival=(200, antwoord, {})))

    with pytest.raises(Mislukt) as fout:
        lees(server)

    assert fout.value.reden == "site_onleesbaar"


@pytest.mark.parametrize("bron_naam", ["uitdordrecht", "rijksoverheid"])
def test_een_onverwachte_fout_bij_het_lezen_wordt_site_onleesbaar_zonder_tekst_in_het_log(
    nep, tokenbestand, monkeypatch, caplog, bron_naam
):
    """Een fout buiten Mislukt stopt de container niet; hij meldt site_onleesbaar en logt alleen het type."""

    def kapot(*args, **kwargs):
        raise RuntimeError(NEPBRONTEKST)

    monkeypatch.setattr(hoofd.BRONNEN[bron_naam], "lees", kapot)
    planner = nep(planner_antwoord)
    config = hoofd.instellingen(
        {
            "BRON": bron_naam,
            "BRON_URL": "http://127.0.0.1:9",
            "API_URL": planner.url + "/api/v1",
            "API_TOKEN_FILE": str(tokenbestand),
        }
    )

    with caplog.at_level(logging.DEBUG):
        hoofd.lees_en_stuur(config, VANDAAG)  # geen uitzondering naar buiten

    assert [(v.methode, v.pad, json.loads(v.body)) for v in planner.verzoeken] == [
        ("POST", f"/api/v1/bronnen/{bron_naam}/lezen-mislukt", {"reden": "site_onleesbaar"})
    ]
    assert "Lezen mislukt: site_onleesbaar (RuntimeError)" in caplog.text
    assert NEPBRONTEKST not in caplog.text


# De instellingen: interval, eerste lezing na een week en de categorieën (criterium 3)


@pytest.mark.parametrize(
    ("waarde", "interval"),
    [("60", 10080), ("1", 10080), ("10079", 10080), ("10080", 10080), ("20160", 20160)],
)
def test_lees_interval_onder_een_week_wordt_een_week(waarde, interval):
    config = hoofd.instellingen(
        {"BRON": "uitdordrecht", "BRON_URL": "https://x.invalid", "LEES_INTERVAL": waarde}
    )

    assert (config.interval, config.eerst_wachten) == (interval, True)


def test_de_rijksoverheid_houdt_haar_interval_en_leest_direct():
    config = hoofd.instellingen(
        {"BRON": "rijksoverheid", "BRON_URL": "https://x.invalid", "LEES_INTERVAL": "60"}
    )

    assert (config.interval, config.eerst_wachten, config.opties) == (60, False, {})


def test_de_standaardcategorieen_zijn_die_van_adr_017():
    config = hoofd.instellingen({"BRON": "uitdordrecht", "BRON_URL": "https://x.invalid"})

    assert config.opties == {"categorieen": list(CATEGORIEEN), "titels": ["Big Rivers Festival"]}


def test_bron_categorieen_kiest_de_categorieen():
    config = hoofd.instellingen(
        {"BRON": "uitdordrecht", "BRON_URL": "https://x.invalid", "BRON_CATEGORIEEN": "muziek,a-1"}
    )

    assert config.opties["categorieen"] == ["muziek", "a-1"]


@pytest.mark.parametrize(
    ("waarde", "titels"),
    [
        ("Festival A; Rivier, groot ;Festival B", ["Festival A", "Rivier, groot", "Festival B"]),
        ("", []),
        (" ; ;", []),
        ("Big\u00a0Rivers \t Festival", ["Big Rivers Festival"]),
    ],
)
def test_bron_titels_zijn_gescheiden_door_puntkomma_s_en_leeg_is_niet_zoeken(waarde, titels):
    config = hoofd.instellingen(
        {"BRON": "uitdordrecht", "BRON_URL": "https://x.invalid", "BRON_TITELS": waarde}
    )

    assert config.opties["titels"] == titels


@pytest.mark.parametrize("waarde", ["x" * 101, "Feest\x00A", "Feest\u200bA", f"{NEPGEHEIM}\x00"])
def test_ongeldige_titels_stoppen_met_een_vaste_melding_zonder_de_waarde(waarde):
    with pytest.raises(SystemExit) as fout:
        hoofd.instellingen(
            {"BRON": "uitdordrecht", "BRON_URL": "https://x.invalid", "BRON_TITELS": waarde}
        )

    assert NEPGEHEIM not in str(fout.value)
    assert "BRON_TITELS" in str(fout.value)


@pytest.mark.parametrize(
    "waarde",
    ["", "festival,", "Festival", "festival dorpsfeest", "festival&page=9", f"{NEPGEHEIM}!"],
)
def test_ongeldige_categorieen_stoppen_met_een_vaste_melding_zonder_de_waarde(waarde):
    with pytest.raises(SystemExit) as fout:
        hoofd.instellingen(
            {"BRON": "uitdordrecht", "BRON_URL": "https://x.invalid", "BRON_CATEGORIEEN": waarde}
        )

    assert NEPGEHEIM not in str(fout.value)
    assert "BRON_CATEGORIEEN" in str(fout.value)


def test_main_wacht_na_de_start_eerst_een_week_en_leest_dan(monkeypatch, nep, tokenbestand):
    """Criterium 3: met LEES_INTERVAL 60 slaapt de container eerst 10080 minuten, zonder verzoek."""
    planner, bronserver = nep(planner_antwoord), nep(bron())
    for naam, waarde in {
        "BRON": "uitdordrecht",
        "BRON_URL": bronserver.url,
        "API_URL": planner.url + "/api/v1",
        "API_TOKEN_FILE": str(tokenbestand),
        "LEES_INTERVAL": "60",
    }.items():
        monkeypatch.setenv(naam, waarde)
    monkeypatch.setattr(hoofd.signal, "signal", lambda *args: None)
    geslapen = []

    def slaap(seconden):
        geslapen.append((seconden, len(bronserver.verzoeken), len(planner.verzoeken)))
        if len(geslapen) == 2:
            raise KeyboardInterrupt  # stopt de eindeloze lus na één lezing

    monkeypatch.setattr(hoofd.time, "sleep", slaap)

    with pytest.raises(KeyboardInterrupt):
        hoofd.main()

    assert geslapen == [(10080 * 60, 0, 0), (10080 * 60, 4, 1)]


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
    bestand.write_text(maak_token(api, NAAM, rechten=(RECHT,)))

    def leest(antwoord):
        config = instelling(nep(antwoord).url, f"http://127.0.0.1:{server.server_port}", bestand)
        hoofd.lees_en_stuur(config, VANDAAG)

    yield leest
    server.shutdown()
    server.server_close()


def status(api, klok):
    with api.web.app_context():
        return lees_status(klok.tijd)


def waarschuwingen(api, klok):
    """De waarschuwingen over de evenementen; de worker draait hier niet, dus die van de hartslag niet."""
    return [w["tekst"] for w in status(api, klok)["waarschuwingen"] if "evenementen" in w["tekst"]]


def test_een_evenement_in_festival_en_dorpsfeest_komt_een_keer_binnen_als_zeker(api, keten, klok):
    """Criterium 2."""
    keten(bron({"festival": [evenement(101, "Testfeest")], "dorpsfeest": [evenement(101)]}))

    assert rijen(api) == [
        ("Testfeest", date(2027, 6, 5), date(2027, 6, 5), True, "import", "uitdordrecht:101")
    ]
    assert [(s, a["ontvangen"], a["nieuw"]) for s, a, _ in runs(api)] == [("geslaagd", 1, 1)]
    lezing = status(api, klok)["laatste_lezing_evenementen"]
    assert (lezing["status"], lezing["aantallen"]["nieuw"]) == ("geslaagd", 1)


def test_een_lege_categorie_verandert_niets_en_geeft_geen_storing(api, keten, klok):
    """Criterium 4: festival is deze keer leeg; het evenement van vorige keer blijft staan."""
    keten(bron())
    voor = rijen(api)

    keten(bron({"festival": [], "dorpsfeest": [evenement(102, "Proefdorp")]}))

    assert rijen(api) == voor
    assert [s for s, _, _ in runs(api)] == ["geslaagd", "geslaagd"]
    assert runs(api)[1][1] == {
        "ontvangen": 1,
        "nieuw": 0,
        "bijgewerkt": 0,
        "overgeslagen": 1,
        "ongeldig": 0,
    }
    assert waarschuwingen(api, klok) == []


@pytest.mark.parametrize("herkomst", ["aangepast", "verwijderd"])
def test_een_aangepast_of_verwijderd_evenement_wordt_overgeslagen(api, keten, herkomst):
    """Criterium 5."""
    zet_rij(api, herkomst, bron_id=101, naam="Door bewerker", van="2027-06-01", tot="2027-06-01")
    voor = rijen(api)

    keten(bron({"festival": [evenement(101, "Testfeest")]}))

    assert rijen(api) == voor
    assert runs(api)[0][1]["overgeslagen"] == 1


def test_alle_categorieen_leeg_is_een_geslaagde_lezing_zonder_waarschuwing(api, keten, klok):
    """ADR-017: geen evenementen is geen storing; er verandert niets en de run telt als geslaagd."""
    keten(bron())
    voor = rijen(api)
    klok.vooruit(days=7)

    keten(bron({}))

    assert rijen(api) == voor
    assert runs(api)[1] == (
        "geslaagd",
        dict.fromkeys(("ontvangen", "nieuw", "bijgewerkt", "overgeslagen", "ongeldig"), 0),
        None,
    )
    assert waarschuwingen(api, klok) == []
    klok.vooruit(
        days=8
    )  # de lege lezing telt als lezing: 8 dagen na de vorige pas een waarschuwing
    assert waarschuwingen(api, klok) == []


def test_een_storing_laat_de_evenementen_ongemoeid_en_de_status_toont_de_reden(
    api, keten, klok, monkeypatch, caplog
):
    for naam in ("WP_APP_WACHTWOORD", "API_TOKEN"):
        monkeypatch.setenv(naam, NEPGEHEIM)
    keten(bron())
    voor = rijen(api)
    klok.vooruit(hours=1)

    with caplog.at_level(logging.DEBUG):
        keten(bron(dorpsfeest=(500, f"{NEPBRONTEKST} {NEPGEHEIM}".encode(), {})))

    assert rijen(api) == voor
    assert runs(api)[1:] == [("mislukt", {}, "site_onbereikbaar")]
    gegevens = status(api, klok)
    assert gegevens["laatste_lezing_evenementen"]["reden"] == "site_onbereikbaar"
    assert gegevens["laatste_lezing_vakanties"] is None  # elke bron heeft zijn eigen taak
    for geheim in (NEPGEHEIM, NEPBRONTEKST, TOKEN):
        assert geheim not in caplog.text
        assert geheim not in json.dumps(gegevens, default=str)


def test_een_geslaagde_lezing_van_meer_dan_8_dagen_geleden_geeft_een_waarschuwing(api, keten, klok):
    keten(bron())

    klok.vooruit(days=8)
    assert waarschuwingen(api, klok) == []
    klok.vooruit(seconds=1)
    assert waarschuwingen(api, klok) == ["De evenementen zijn langer dan 8 dagen niet gelezen."]
