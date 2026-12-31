"""De integratiecontainer maakt concepten in WordPress (M4-07, #165, ADR-012: Contract van de concepten, Concepten).

De container tegen een nep-WordPress (zoeken op slug en één `POST`) en een nepplanner met de twee aanroepen van
M4-06 (`GET /site/concepten` en `POST /site/concepten/<id>/resultaat`); de routes zelf toetst `tests/test_site_concepten.py`. De proef
tegen de lokale WordPress staat in `testopstelling/wordpress/proef_concepten.py`. Alleen verzonnen gegevens.
"""

import base64
import builtins
import json
import logging
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

from integratie import __main__ as hoofd
from integratie import concepten, verkeer, wordpress
from integratie.verkeer import Onbereikbaar, TeGroot
from tests import test_integratie
from tests.test_integratie import NEPBRONTEKST, NEPGEHEIM, TOKEN
from tests.test_wordpress import JSON, Klok, instelling

nep, tokenbestand = test_integratie.nep, test_integratie.tokenbestand  # fixtures
GEBRUIKER = "planner-test"
NEPWACHTWOORD = "Nepw achtw oord niet tonen"  # zoals een applicatiewachtwoord: met spaties
SLEUTEL = base64.b64encode(f"{GEBRUIKER}:{NEPWACHTWOORD}".encode()).decode()
AUTORISATIE = f"Basic {SLEUTEL}"
RESULTAAT = "/api/v1/site/concepten/{}/resultaat"
KANO = wordpress.KANO


def opdracht(id=7, **velden):
    """Een opdracht zoals `GET /site/concepten` hem geeft (ADR-012, Contract van de concepten)."""
    return {
        "id": id,
        "kenmerk": f"{id:016x}",
        "titel": "Proeftocht & pauze",
        "niveau": 2,
        "beschrijving": "Een <b>proef</b>\nTweede regel",
        "start": "2027-06-04T10:00",
        "eind": "2027-06-04T12:30",
        "hele_dag": False,
        "categorieen": [6],
        "tags": [7, 8],
        "locatie": 9,
        "organisator": 10,
    } | velden


def slug(id=7):
    return f"planner-{id:016x}"


class Site:
    """Een nep-WordPress met de twee aanroepen van de container.

    Zoeken geeft de concepten die `POST` maakte, op slug, zoals het kernendpoint van WordPress (P3). `zoek` en `maak`
    vervangen het antwoord: een (status, body[, koppen]) of "time-out". Een concept ontstaat ook als het antwoord erop mislukt.
    """

    def __init__(self, zoek=None, maak=None):
        self.concepten, self.zoek, self.maak, self.server, self.volgend = {}, zoek, maak, None, 40

    def __call__(self, methode, pad):
        deel = urlsplit(pad)
        if (methode, deel.path) == ("GET", concepten.ZOEK_PAD):
            if self.zoek:
                return self._antwoord(self.zoek)
            wp_id = self.concepten.get(parse_qs(deel.query)["slug"][0])
            return (
                200,
                json.dumps(
                    [{"id": wp_id, "slug": parse_qs(deel.query)["slug"][0]}] if wp_id else []
                ).encode(),
                JSON,
            )
        if (methode, deel.path) == ("POST", concepten.SCHRIJF_PAD):
            wp_id, self.volgend = self.volgend, self.volgend + 1
            self.concepten[json.loads(self.server.verzoeken[-1].body)["slug"]] = wp_id
            return self._antwoord(self.maak or (201, json.dumps({"id": wp_id}).encode()))
        return 404, b"", {}

    @staticmethod
    def _antwoord(gedrag):
        if gedrag == "time-out":
            time.sleep(1.5)
            return 201, b"{}", JSON
        status, body, *koppen = gedrag
        return status, body, koppen[0] if koppen else JSON


def planner_van(opdrachten, concepten_status=200, resultaat_status=200):
    def antwoord(methode, pad):
        if (methode, pad) == ("GET", "/api/v1/site/concepten"):
            body = opdrachten if isinstance(opdrachten, bytes) else json.dumps(opdrachten).encode()
            return concepten_status, body, JSON
        if methode == "POST" and pad.startswith("/api/v1/site/concepten/"):
            return resultaat_status, b"{}", JSON
        return 404, b"", {}

    return antwoord


@pytest.fixture(autouse=True)
def schone_teller():
    """De teller van de pogingen staat in het geheugen van het proces; elke test begint leeg."""
    concepten.POGINGEN.clear()


@pytest.fixture
def wachtwoordbestand(tmp_path):
    bestand = tmp_path / "wp_app_wachtwoord"
    bestand.write_text(NEPWACHTWOORD + "\n")
    return bestand


@pytest.fixture
def opstelling(nep, tokenbestand, wachtwoordbestand):
    def maak(opdrachten, site=None, concepten_status=200, resultaat_status=200, **extra):
        site = site or Site()
        site.server = nep(site)
        planner = nep(planner_van(opdrachten, concepten_status, resultaat_status))
        omgeving = {"WP_GEBRUIKER": GEBRUIKER, "WP_APP_WACHTWOORD_FILE": str(wachtwoordbestand)}
        config = instelling(site.server.url, planner.url, tokenbestand, **(omgeving | extra))
        return SimpleNamespace(site=site, wp=site.server, planner=planner, config=config)

    return maak


def resultaten(planner):
    """Wat de container de planner meldde: [(id van de opdracht, invoer)]."""
    return [
        (int(v.pad.split("/")[-2]), json.loads(v.body))
        for v in planner.verzoeken
        if v.methode == "POST" and "/site/concepten/" in v.pad
    ]


def aan_wp(server):
    """[(methode, pad zonder query)] van wat WordPress kreeg."""
    return [(v.methode, urlsplit(v.pad).path) for v in server.verzoeken]


def gelukt(id, wp_id):
    return id, {"uitkomst": "gelukt", "wp_id": wp_id}


def niet_gelukt(id, uitkomst, reden):
    return id, {"uitkomst": uitkomst, "reden": reden}


def posts(server):
    return [v for v in server.verzoeken if v.methode == "POST"]


ZOEKEN, MAKEN = ("GET", concepten.ZOEK_PAD), ("POST", concepten.SCHRIJF_PAD)

# Criterium 1: een open opdracht wordt een concept


def test_een_open_opdracht_wordt_een_concept_met_slug_kano_tekens_en_keuzes_als_getallen(
    opstelling, caplog
):
    o = opstelling([opdracht()])

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp) == [ZOEKEN, MAKEN]
    assert json.loads(posts(o.wp)[0].body) == {
        "title": f"{KANO} {KANO} Proeftocht &amp; pauze",
        "description": "Een &lt;b&gt;proef&lt;/b&gt;\nTweede regel",
        "status": "draft",
        "slug": slug(),
        "start_date": "2027-06-04 10:00:00",
        "end_date": "2027-06-04 12:30:00",
        "all_day": False,
        "categories": [6],
        "tags": [7, 8],
        "venue": 9,
        "organizer": [10],
    }
    assert resultaten(o.planner) == [gelukt(7, 40)]
    assert "Resultaat doorgegeven: opdracht 7 gelukt, status 200" in caplog.text


def test_de_aanroepen_naar_wordpress_dragen_de_inlog_en_de_planner_het_token(opstelling):
    o = opstelling([opdracht()])

    hoofd.maak_concepten(o.config)

    assert [v.koppen["Authorization"] for v in o.wp.verzoeken] == [AUTORISATIE] * 2
    assert posts(o.wp)[0].koppen["Content-Type"] == "application/json"
    assert {v.koppen["Authorization"] for v in o.planner.verzoeken} == {f"Bearer {TOKEN}"}


@pytest.mark.parametrize("niveau", [0, 1, 2, 3])
def test_het_niveau_is_het_aantal_kano_tekens_met_spaties_ertussen_en_niets_bij_0(
    opstelling, niveau
):
    o = opstelling([opdracht(niveau=niveau)])

    hoofd.maak_concepten(o.config)

    titel = json.loads(posts(o.wp)[0].body)["title"]
    assert titel == " ".join([KANO] * niveau + ["Proeftocht &amp; pauze"])


def test_een_les_houdt_haar_titel_met_les_2_van_4(opstelling):
    o = opstelling([opdracht(titel="Proefcursus, les 2 van 4", niveau=1)])

    hoofd.maak_concepten(o.config)

    assert json.loads(posts(o.wp)[0].body)["title"] == f"{KANO} Proefcursus, les 2 van 4"


def test_een_hele_dag_zonder_locatie_en_organisator_laat_die_sleutels_weg(opstelling):
    o = opstelling(
        [
            opdracht(
                hele_dag=True,
                start="2027-06-04T00:00",
                eind="2027-06-05T23:59",
                categorieen=[],
                tags=[],
                locatie=None,
                organisator=None,
            )
        ]
    )

    hoofd.maak_concepten(o.config)

    body = json.loads(posts(o.wp)[0].body)
    assert (body["all_day"], body["start_date"], body["end_date"]) == (
        True,
        "2027-06-04 00:00:00",
        "2027-06-05 23:59:00",
    )
    assert (body["categories"], body["tags"]) == ([], [])
    assert "venue" not in body and "organizer" not in body


def test_het_zoeken_vraagt_de_slug_van_het_eigen_account_op_elke_status(opstelling):
    o = opstelling([opdracht()])

    hoofd.maak_concepten(o.config)

    zoek = urlsplit(o.wp.verzoeken[0].pad)
    assert zoek.path == "/wp-json/wp/v2/tribe_events"
    assert {k: v for k, v in parse_qs(zoek.query).items()} == {
        "slug": [slug()],
        "status": ["any"],
        "context": ["edit"],
        "_fields": ["id,slug"],
    }
    assert posts(o.wp)[0].pad == "/wp-json/tribe/events/v1/events"


def test_het_zoeken_filtert_op_slug_en_elke_opdracht_krijgt_zijn_eigen_concept(opstelling):
    site = Site()
    site.concepten[slug(8)] = 99  # alleen opdracht 8 heeft al een concept
    o = opstelling([opdracht(7), opdracht(8), opdracht(9)], site)

    hoofd.maak_concepten(o.config)

    assert [
        parse_qs(urlsplit(v.pad).query)["slug"][0] for v in o.wp.verzoeken if v.methode == "GET"
    ] == [
        slug(7),
        slug(8),
        slug(9),
    ]
    assert resultaten(o.planner) == [gelukt(7, 40), gelukt(8, 99), gelukt(9, 41)]
    assert [json.loads(v.body)["slug"] for v in posts(o.wp)] == [slug(7), slug(9)]


def test_een_lege_lijst_doet_niets(opstelling):
    o = opstelling([])

    hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == [] and resultaten(o.planner) == []


# Criterium 3: na een time-out of 5xx na het verzenden geen tweede concept


@pytest.mark.parametrize(
    "gedrag", ["time-out", (500, b""), (502, b"<html>"), (503, b"{}"), (504, b'{"id": 99}')]
)
def test_na_een_time_out_of_5xx_vindt_de_volgende_ronde_het_concept_en_maakt_geen_tweede(
    opstelling, monkeypatch, gedrag
):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)
    o = opstelling([opdracht()], Site(maak=gedrag))

    hoofd.maak_concepten(o.config)  # het concept ontstaat, het antwoord komt niet of is een fout

    assert resultaten(o.planner) == []
    assert o.site.concepten == {slug(): 40}
    o.site.maak = None

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [gelukt(7, 40)]
    assert len(posts(o.wp)) == 1  # geen tweede concept


def test_zo_vaak_de_ronde_ook_volgt_een_opdracht_met_een_concept_maakt_nooit_een_tweede(opstelling):
    o = opstelling([opdracht()])

    for _ in range(3):
        hoofd.maak_concepten(o.config)

    assert len(posts(o.wp)) == 1
    assert resultaten(o.planner) == [gelukt(7, 40)] * 3


# Stap 1: wat WordPress antwoordt op het zoeken


def test_stap_1_met_een_lege_lijst_gaat_door_naar_stap_2(opstelling):
    o = opstelling([opdracht()], Site(zoek=(200, b"[]")))

    hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp) == [ZOEKEN, MAKEN] and resultaten(o.planner) == [gelukt(7, 40)]


def test_stap_1_met_een_evenement_geeft_gelukt_met_dat_id_en_maakt_niets(opstelling):
    o = opstelling([opdracht()], Site(zoek=(200, f'[{{"id": 1234, "slug": "{slug()}"}}]'.encode())))

    hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp) == [ZOEKEN] and resultaten(o.planner) == [gelukt(7, 1234)]


def test_stap_1_met_meer_dan_een_evenement_geeft_onzeker_en_de_ronde_stopt(opstelling):
    twee = json.dumps([{"id": 5, "slug": slug(7)}, {"id": 6, "slug": slug(7)}]).encode()
    o = opstelling([opdracht(7), opdracht(8)], Site(zoek=(200, twee)))

    hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp) == [ZOEKEN]
    assert resultaten(o.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]


@pytest.mark.parametrize(
    "antwoord",
    [
        (401, b"{}"),
        (403, b"{}"),
        (404, b""),
        (429, b""),
        (500, b""),
        (503, b""),
        (302, b""),
        (200, b"geen json"),
        (200, b""),
        (200, b"{}"),
        (200, b'{"id": 5}'),
        (200, b'"tekst"'),
        (200, b'[{"slug": "planner-0000000000000007", "id": 0}]'),
        (200, b'[{"slug": "planner-0000000000000007", "id": "5"}]'),
        (200, b'[{"slug": "planner-0000000000000007", "id": true}]'),
        (200, b'[{"slug": "planner-0000000000000007", "id": 9223372036854775808}]'),
        (200, b"[5]"),
        (200, b"[" * 100000),  # te diep genest
    ],
)
def test_elk_ander_antwoord_op_stap_1_meldt_niets_en_stopt_de_ronde(opstelling, caplog, antwoord):
    o = opstelling([opdracht(7), opdracht(8)], Site(zoek=antwoord))

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp) == [ZOEKEN]  # geen POST en geen zoekvraag voor opdracht 8
    assert resultaten(o.planner) == []
    assert "Opdracht 7: WordPress gaf geen bruikbaar antwoord" in caplog.text


def test_een_time_out_op_stap_1_meldt_niets_en_maakt_niets(opstelling, monkeypatch):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)
    o = opstelling([opdracht()], Site(zoek="time-out"))

    hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp) == [ZOEKEN] and resultaten(o.planner) == []


def test_een_wordpress_die_niet_antwoordt_op_stap_1_meldt_niets(opstelling):
    o = opstelling([opdracht()])
    o.wp.server.shutdown()
    o.wp.server.server_close()

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == []


def test_een_te_groot_antwoord_op_stap_1_meldt_niets(opstelling, monkeypatch):
    monkeypatch.setattr(verkeer, "MAX_ANTWOORD", 2000)  # ruim genoeg voor de lijst van de planner
    o = opstelling([opdracht()], Site(zoek=(200, b"[" + b" " * 3000 + b"]")))

    hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp) == [ZOEKEN] and resultaten(o.planner) == []


# Stap 2: wat WordPress antwoordt op het maken


@pytest.mark.parametrize("status", [200, 201, 202])
def test_stap_2_met_een_2xx_en_een_id_is_gelukt_wat_de_status_van_het_concept_ook_is(
    opstelling, status
):
    o = opstelling([opdracht()], Site(maak=(status, b'{"id": 55, "status": "pending"}')))

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [gelukt(7, 55)]


@pytest.mark.parametrize(
    "body",
    [
        b"{}",
        b"[]",
        b"geen json",
        b"",
        b'{"id": 0}',
        b'{"id": -1}',
        b'{"id": "55"}',
        b'{"id": true}',
        b'{"id": 55.0}',
        b'{"id": 9223372036854775808}',
        b'{"id": null}',
        b"[55]",
        b"[" * 100000,
    ],
)
def test_stap_2_met_een_2xx_zonder_bruikbaar_id_is_onzeker_en_de_ronde_stopt(opstelling, body):
    o = opstelling([opdracht(7), opdracht(8)], Site(maak=(201, body)))

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]
    assert len(posts(o.wp)) == 1


def test_het_grootste_id_dat_de_planner_bewaart_is_gelukt(opstelling):
    o = opstelling([opdracht()], Site(maak=(201, b'{"id": 9223372036854775807}')))

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [gelukt(7, 2**63 - 1)]


def test_stap_2_met_een_antwoord_boven_de_grens_is_onzeker(opstelling, monkeypatch):
    monkeypatch.setattr(verkeer, "MAX_ANTWOORD", 2000)  # ruim genoeg voor de lijst van de planner
    o = opstelling([opdracht(7), opdracht(8)], Site(maak=(201, b'{"id": 55}' + b" " * 3000)))

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]


@pytest.mark.parametrize(
    ("status", "reden"),
    [
        (401, "site_geweigerd"),
        (403, "site_geweigerd"),
        (400, "site_onleesbaar"),
        (404, "site_onleesbaar"),
        (422, "site_onleesbaar"),
        (499, "site_onleesbaar"),
        (301, "site_onleesbaar"),
        (302, "site_onleesbaar"),
        (307, "site_onleesbaar"),
    ],
)
def test_stap_2_met_een_4xx_of_3xx_is_mislukt_en_de_ronde_stopt(opstelling, status, reden):
    o = opstelling([opdracht(7), opdracht(8)], Site(maak=(status, b'{"id": 55}')))

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [niet_gelukt(7, "mislukt", reden)]
    assert aan_wp(o.wp) == [ZOEKEN, MAKEN]  # opdracht 8 komt niet aan bod


def test_een_omleiding_op_stap_2_wordt_niet_gevolgd(nep, opstelling):
    elders = nep(lambda methode, pad: (200, b'{"id": 77}', JSON))
    o = opstelling([opdracht()], Site(maak=(302, b"", {"Location": elders.url + "/x"})))

    hoofd.maak_concepten(o.config)

    assert elders.verzoeken == []
    assert resultaten(o.planner) == [niet_gelukt(7, "mislukt", "site_onleesbaar")]


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 599])
def test_stap_2_met_een_5xx_408_of_429_meldt_niets_en_de_opdracht_blijft_open(opstelling, status):
    o = opstelling([opdracht(7), opdracht(8)], Site(maak=(status, b'{"id": 55}')))

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == []
    assert aan_wp(o.wp) == [ZOEKEN, MAKEN]


def test_een_time_out_op_stap_2_meldt_niets(opstelling, monkeypatch):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)
    o = opstelling([opdracht(7), opdracht(8)], Site(maak="time-out"))

    hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [] and aan_wp(o.wp) == [ZOEKEN, MAKEN]


# De grens van 3 pogingen per opdracht (#206)


def rondes(o, aantal):
    for _ in range(aantal):
        hoofd.maak_concepten(o.config)


def test_na_3_rondes_met_een_5xx_na_de_post_meldt_de_container_onzeker_en_stuurt_geen_post_meer(
    opstelling,
):
    o = opstelling([opdracht()], Site(zoek=(200, b"[]"), maak=(500, b"")), resultaat_status=500)

    rondes(o, 2)
    assert resultaten(o.planner) == [] and len(posts(o.wp)) == 2

    rondes(o, 1)
    assert resultaten(o.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]
    assert len(posts(o.wp)) == 3

    rondes(
        o, 1
    )  # de melding mislukte (500): de teller blijft, dezelfde melding en geen vierde POST
    assert resultaten(o.planner)[-1] == niet_gelukt(7, "onzeker", "site_onleesbaar")
    assert len(posts(o.wp)) == 3


@pytest.mark.parametrize("status", [408, 429])
def test_ook_een_408_of_429_telt_als_poging(opstelling, status):
    o = opstelling([opdracht()], Site(zoek=(200, b"[]"), maak=(status, b"")))

    rondes(o, 3)

    assert resultaten(o.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]
    assert len(posts(o.wp)) == 3


def test_ook_een_time_out_na_de_post_telt_als_poging(opstelling, monkeypatch):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)
    o = opstelling([opdracht()], Site(zoek=(200, b"[]"), maak="time-out"))

    rondes(o, 3)

    assert resultaten(o.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]
    assert len(posts(o.wp)) == 3


@pytest.mark.parametrize(
    "maak",
    [
        (201, b'{"id": 55}'),
        (201, b"{}"),
        (400, b""),
        (401, b""),
        (408, b""),
        (429, b""),
        (500, b""),
        "time-out",
    ],
)
def test_wat_de_site_ook_antwoordt_hooguit_3_posts_per_opdracht(opstelling, monkeypatch, maak):
    """AEG-01: stap 1 vindt niets en de planner neemt de melding niet aan; elke `POST` telt."""
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)
    o = opstelling([opdracht()], Site(zoek=(200, b"[]"), maak=maak), resultaat_status=500)

    rondes(o, 6)

    assert len(posts(o.wp)) == 3


@pytest.mark.parametrize("fout", [TeGroot, Onbereikbaar])
def test_een_post_die_een_uitzondering_geeft_telt_ook(opstelling, monkeypatch, fout):
    def vraag(url, methode, koppen, body=None):
        if methode == "POST":
            raise fout
        return 200, b"[]"

    monkeypatch.setattr(concepten, "vraag", vraag)
    o = opstelling([opdracht()], resultaat_status=500)

    rondes(o, 2)

    assert concepten.POGINGEN == {7: 2}


def test_na_een_200_melding_gaat_de_opdracht_uit_de_teller_en_begint_een_heropende_bij_nul(
    opstelling,
):
    o = opstelling([opdracht()], Site(zoek=(200, b"[]"), maak=(500, b"")))
    rondes(o, 3)  # derde ronde meldt `onzeker`, de planner neemt het aan (200)
    assert concepten.POGINGEN == {} and len(posts(o.wp)) == 3

    rondes(o, 1)  # direct heropend, zelfde minuut: een nieuwe reeks

    assert len(posts(o.wp)) == 4 and concepten.POGINGEN == {7: 1}


def test_de_teller_van_een_nieuwe_opdracht_staat_los_van_een_vol_getelde(opstelling):
    """SEN-02: 7 staat op 3 (melden mislukt), daarna staat 7 weer in de lijst met 8 ervoor."""
    o = opstelling([opdracht(7)], Site(zoek=(200, b"[]"), maak=(500, b"")), resultaat_status=500)
    rondes(o, 3)
    assert concepten.POGINGEN == {7: 3}

    nieuw = opstelling([opdracht(8), opdracht(7)], o.site)
    hoofd.maak_concepten(nieuw.config)

    assert concepten.POGINGEN == {7: 3, 8: 1}
    nieuwe = posts(nieuw.wp)
    assert [json.loads(p.body)["slug"] for p in nieuwe] == [slug(8)]  # een `POST` van 8, geen van 7


def test_op_stand_3_zoekt_stap_1_eerst_en_vindt_het_concept(opstelling):
    o = opstelling([opdracht()], Site(zoek=(200, b"[]"), maak=(500, b"")), resultaat_status=500)
    rondes(o, 3)
    o.site.zoek = None  # stap 1 werkt weer en vindt het laatste concept
    rondes(o, 1)
    assert len(posts(o.wp)) == 3 and resultaten(o.planner)[-1] == gelukt(7, 42)


def test_op_stand_3_meldt_een_falende_stap_1_niets_en_blijft_de_teller_staan(opstelling):
    o = opstelling([opdracht()], Site(zoek=(200, b"[]"), maak=(500, b"")), resultaat_status=500)
    rondes(o, 3)
    gemeld = len(resultaten(o.planner))
    o.site.zoek = (500, b"")
    rondes(o, 2)
    assert len(resultaten(o.planner)) == gemeld and len(posts(o.wp)) == 3
    assert concepten.POGINGEN == {7: 3}


def test_een_ronde_waarin_stap_1_faalt_telt_niet_mee(opstelling):
    o = opstelling([opdracht()], Site(zoek=(500, b"")))
    rondes(o, 5)
    assert posts(o.wp) == [] and concepten.POGINGEN == {}

    o.site.zoek, o.site.maak = (200, b"[]"), (500, b"")  # stap 1 werkt weer
    rondes(o, 2)
    assert resultaten(o.planner) == []
    rondes(o, 1)
    assert resultaten(o.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]


def test_een_opdracht_die_uit_de_lijst_verdwijnt_begint_opnieuw_bij_nul(opstelling):
    o = opstelling([opdracht()], Site(zoek=(200, b"[]"), maak=(500, b"")))
    rondes(o, 2)
    assert concepten.POGINGEN == {7: 2}

    leeg = opstelling([], o.site)  # dezelfde teller, een planner zonder deze opdracht
    hoofd.maak_concepten(leeg.config)
    assert concepten.POGINGEN == {}

    again = opstelling([opdracht()], o.site)
    for _ in range(2):
        hoofd.maak_concepten(again.config)
    assert resultaten(again.planner) == []  # opnieuw bij nul: pas de derde ronde meldt


def test_de_teller_van_de_ene_opdracht_raakt_de_andere_niet(opstelling):
    o = opstelling([opdracht(7)], Site(zoek=(200, b"[]"), maak=(500, b"")))
    rondes(o, 2)

    andere = opstelling([opdracht(7), opdracht(8)], o.site)
    hoofd.maak_concepten(andere.config)  # 7 is bij 3, 8 komt niet aan bod: de ronde stopt bij 7

    assert resultaten(andere.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]
    assert concepten.POGINGEN == {}  # gemeld met 200: weg uit de teller


# Het resultaat en de ronde


@pytest.mark.parametrize("status", [201, 400, 401, 403, 404, 422, 429, 500])
def test_een_resultaat_dat_geen_200_krijgt_stopt_de_ronde_en_logt_de_status(
    opstelling, caplog, status
):
    o = opstelling([opdracht(7), opdracht(8)], resultaat_status=status)

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [gelukt(7, 40)]  # opdracht 8 komt niet aan bod
    assert f"opdracht 7 gelukt, status {status}" in caplog.text


@pytest.mark.parametrize("status", [401, 403, 404, 500])
def test_een_planner_die_de_lijst_weigert_geeft_geen_ronde_en_logt_de_status(
    opstelling, caplog, status
):
    o = opstelling([opdracht()], concepten_status=status)

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == []
    assert f"GET /site/concepten, status {status}" in caplog.text


@pytest.mark.parametrize(
    ("antwoord", "log"),
    [
        (b"{}", "De lijst met concepten is onbruikbaar (dict)"),
        (b'"tekst"', "De lijst met concepten is onbruikbaar (str)"),
        (b"null", "De lijst met concepten is onbruikbaar (NoneType)"),
        (b"5", "De lijst met concepten is onbruikbaar (int)"),
        (b"", "De ronde voor concepten is gestopt (JSONDecodeError)"),
        (NEPBRONTEKST.encode(), "De ronde voor concepten is gestopt (JSONDecodeError)"),
        # RecursionError of JSONDecodeError, afhankelijk van de stapel van het platform (lokaal en CI verschillen)
        (b"[" * 100000, "De ronde voor concepten is gestopt ("),
    ],
)
def test_een_antwoord_dat_geen_lijst_is_geeft_geen_ronde_en_logt_alleen_het_type(
    opstelling, caplog, antwoord, log
):
    o = opstelling(antwoord)

    with caplog.at_level(logging.DEBUG):
        hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == [] and resultaten(o.planner) == []
    assert log in caplog.text and NEPBRONTEKST not in caplog.text


def test_meer_dan_het_maximum_aan_opdrachten_geeft_geen_ronde_en_precies_het_maximum_wel(
    opstelling, caplog
):
    from app.api import site  # binnen de test, zoals in test_wordpress: de container heeft geen app

    assert (
        concepten.MAX_OPDRACHTEN == site.MAX_OPDRACHTEN == 100
    )  # ADR-012, Contract van de concepten
    te_veel = opstelling([opdracht(i) for i in range(1, 102)])
    precies = opstelling([opdracht(i) for i in range(1, 101)])

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.maak_concepten(te_veel.config)
    assert (
        te_veel.wp.verzoeken == [] and "De lijst met concepten is onbruikbaar (list)" in caplog.text
    )

    hoofd.maak_concepten(precies.config)
    assert len(resultaten(precies.planner)) == 100


# Een ongeldige opdracht: de ronde stopt, de opdracht blijft open


def zonder(veld):
    return lambda o: {k: v for k, v in o.items() if k != veld}


ONGELDIG = [
    ("id", 0),
    ("id", -1),
    ("id", "7"),
    ("id", True),
    ("id", 1.0),
    ("id", 2**63),
    ("kenmerk", "0123456789abcde"),
    ("kenmerk", "0123456789abcdef0"),
    ("kenmerk", "0123456789ABCDEF"),
    ("kenmerk", "0123456789abcdeg"),
    ("kenmerk", "0123456789abcde\n"),
    ("kenmerk", 123456789012345),
    ("kenmerk", None),
    ("titel", ""),
    ("titel", "x" * 121),
    ("titel", 5),
    ("titel", "a\x00b"),
    ("titel", "a\nb"),
    ("titel", "a\tb"),
    ("titel", "a\u200db"),
    ("beschrijving", "a\x00b"),
    ("beschrijving", "a\tb"),
    ("beschrijving", "a\rb"),
    ("beschrijving", "a\x1b[0m"),
    ("niveau", -1),
    ("niveau", 4),
    ("niveau", "2"),
    ("niveau", True),
    ("niveau", 1.0),
    ("niveau", None),
    ("beschrijving", "y" * 2001),
    ("beschrijving", None),
    ("start", "2027-06-04 10:00"),
    ("start", "2027-6-4T10:00"),
    ("start", "2027-06-04T10:00:00"),
    ("start", "2027-02-30T10:00"),
    ("start", "2027-06-04T25:00"),
    ("start", "2027-06-04T10:00\n"),
    ("start", "٢٠٢٧-٠٦-٠٤T١٠:٠٠"),
    ("start", 5),
    ("eind", None),
    ("hele_dag", "ja"),
    ("hele_dag", 1),
    ("hele_dag", None),
    ("categorieen", 6),
    ("categorieen", None),
    ("categorieen", list(range(1, 1002))),
    ("categorieen", [0]),
    ("categorieen", ["6"]),
    ("categorieen", [True]),
    ("categorieen", [6.0]),
    ("categorieen", [2**63]),
    ("tags", list(range(1, 1002))),
    ("tags", [None]),
    ("locatie", 0),
    ("locatie", "9"),
    ("locatie", True),
    ("locatie", [9]),
    ("organisator", 0),
    ("organisator", [10]),
]


@pytest.mark.parametrize(
    ("veld", "waarde"), ONGELDIG, ids=[f"{v}={str(w)[:12]}" for v, w in ONGELDIG]
)
def test_een_ongeldige_opdracht_stopt_de_ronde_en_de_opdrachten_ervoor_blijven_geldig(
    opstelling, caplog, veld, waarde
):
    o = opstelling([opdracht(6), opdracht(7) | {veld: waarde}, opdracht(8)])

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.maak_concepten(o.config)

    assert resultaten(o.planner) == [gelukt(6, 40)]
    assert [json.loads(v.body)["slug"] for v in posts(o.wp)] == [slug(6)]
    verwacht = "zonder id" if veld == "id" else "7"
    assert f"Opdracht {verwacht} heeft een ongeldige vorm" in caplog.text
    assert "Proeftocht" not in caplog.text


@pytest.mark.parametrize(
    "maak",
    [zonder(v) for v in opdracht()]
    + [lambda o: [o], lambda o: None, lambda o: "tekst", lambda o: 7],
)
def test_een_opdracht_met_een_ontbrekend_veld_of_zonder_vorm_stopt_de_ronde(opstelling, maak):
    o = opstelling([maak(opdracht(7)), opdracht(8)])

    hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == [] and resultaten(o.planner) == []


def test_de_grenzen_van_het_contract_zelf_zijn_geldig(opstelling):
    grens = opdracht(
        2**63 - 1,
        titel="x" * 120,
        beschrijving="y" * 2000,
        niveau=3,
        categorieen=list(range(1, 1001)),
        tags=[2**63 - 1],
        locatie=2**63 - 1,
    )
    o = opstelling(
        [
            grens,
            opdracht(8, niveau=0, beschrijving="", organisator=None),
            opdracht(9) | {"onbekend": 1},
        ]
    )

    hoofd.maak_concepten(o.config)

    assert [r[0] for r in resultaten(o.planner)] == [
        2**63 - 1,
        8,
        9,
    ]  # ook een veld dat het contract niet kent


def test_titel_en_beschrijving_worden_html_gecodeerd_ook_bij_een_haakje_en_een_aanhalingsteken(
    opstelling,
):
    o = opstelling([opdracht(titel="<b>\"A\" & 'B'</b>", niveau=0, beschrijving="a < b & c > d")])

    hoofd.maak_concepten(o.config)

    body = json.loads(posts(o.wp)[0].body)
    assert body["title"] == "&lt;b&gt;\"A\" &amp; 'B'&lt;/b&gt;"
    assert body["description"] == "a &lt; b &amp; c &gt; d"


def test_een_haakje_open_gaat_als_html_code_naar_wordpress_en_het_lezen_geeft_de_tekst_terug(
    opstelling,
):
    o = opstelling(
        [opdracht(titel="Les [x] & [y]", niveau=0, beschrijving='[verzonnen_code optie="x"]')]
    )

    hoofd.maak_concepten(o.config)

    body = json.loads(posts(o.wp)[0].body)
    assert body["title"] == "Les &#91;x] &amp; &#91;y]"
    assert body["description"] == '&#91;verzonnen_code optie="x"]'
    # zoals het lezen in `wordpress.py` het terugkoppelt
    assert wordpress._titel_en_niveau(body["title"]) == ("Les [x] & [y]", 0)
    assert wordpress._beschrijving(body["description"]) == '[verzonnen_code optie="x"]'


# Wanneer de ronde draait


def test_zonder_wp_gebruiker_gebeurt_er_niets_en_het_wachtwoordbestand_blijft_dicht(
    opstelling, monkeypatch, wachtwoordbestand
):
    geopend = []
    echte_open = builtins.open
    monkeypatch.setattr(
        builtins,
        "open",
        lambda bestand, *a, **k: (geopend.append(str(bestand)), echte_open(bestand, *a, **k))[1],
    )
    o = opstelling([opdracht()], WP_GEBRUIKER="")

    hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == [] and o.planner.verzoeken == []
    assert str(wachtwoordbestand) not in geopend


@pytest.mark.parametrize("inhoud", ["", "\n", "  \n\t\n"])
def test_een_leeg_wachtwoordbestand_geeft_geen_ronde_en_geen_enkele_aanroep(
    opstelling, wachtwoordbestand, caplog, inhoud
):
    wachtwoordbestand.write_text(inhoud)
    o = opstelling([opdracht()])

    with caplog.at_level(logging.DEBUG):
        hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == [] and o.planner.verzoeken == []
    assert caplog.text == ""


def test_een_ontbrekend_wachtwoordbestand_stopt_alleen_de_ronde_en_logt_het_type(
    opstelling, wachtwoordbestand, caplog
):
    wachtwoordbestand.unlink()
    o = opstelling([opdracht()])

    with caplog.at_level(logging.DEBUG):
        hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == [] and o.planner.verzoeken == []
    assert "De ronde voor concepten is gestopt (FileNotFoundError)" in caplog.text
    assert str(wachtwoordbestand) not in caplog.text


def test_het_wachtwoord_en_het_token_worden_elke_ronde_opnieuw_gelezen(
    opstelling, wachtwoordbestand, tokenbestand
):
    o = opstelling([opdracht()])
    hoofd.maak_concepten(o.config)
    wachtwoordbestand.write_text("tweede wachtwoord\n")
    tokenbestand.write_text("tweede-token\n")

    hoofd.maak_concepten(o.config)

    nieuw = "Basic " + base64.b64encode(f"{GEBRUIKER}:tweede wachtwoord".encode()).decode()
    assert [v.koppen["Authorization"] for v in o.wp.verzoeken] == [AUTORISATIE, AUTORISATIE, nieuw]
    assert [v.koppen["Authorization"] for v in o.planner.verzoeken][-2:] == [
        "Bearer tweede-token"
    ] * 2


@pytest.mark.parametrize("gebruiker", ["plan:ner", "plan\nner", "planner\x00"])
def test_een_wp_gebruiker_die_de_inlogkop_breekt_stopt_de_container_bij_het_starten(gebruiker):
    with pytest.raises(SystemExit) as fout:
        hoofd.instellingen(
            {"BRON": "wordpress", "BRON_URL": "http://x.invalid", "WP_GEBRUIKER": gebruiker}
        )

    assert gebruiker not in str(fout.value)


def test_de_instellingen_kennen_gebruiker_en_wachtwoordbestand_met_hun_standaard():
    config = hoofd.instellingen({"BRON": "wordpress", "BRON_URL": "http://x.invalid"})
    assert (config.wp_gebruiker, config.wp_wachtwoordbestand) == (
        "",
        "/run/secrets/wp_app_wachtwoord",
    )
    config = hoofd.instellingen(
        {
            "BRON": "wordpress",
            "BRON_URL": "http://x.invalid",
            "WP_GEBRUIKER": "a",
            "WP_APP_WACHTWOORD_FILE": "/b",
        }
    )
    assert (config.wp_gebruiker, config.wp_wachtwoordbestand) == ("a", "/b")


# Geen wachtwoord en geen inlogkop in log, melding of resultaat


def lekken(o, caplog):
    """Alles wat de container naar buiten liet, behalve de aanroepen naar WordPress zelf: log, planner."""
    planner = "\n".join(f"{v.pad} {v.body.decode()}" for v in o.planner.verzoeken)
    return caplog.text + planner


GEHEIMEN = [NEPWACHTWOORD, SLEUTEL, AUTORISATIE, "Basic", NEPBRONTEKST]


@pytest.mark.parametrize(
    "site",
    [
        Site(),
        Site(zoek=(200, f"[{NEPBRONTEKST} {NEPWACHTWOORD} {AUTORISATIE}".encode())),
        Site(zoek=(401, f"{NEPBRONTEKST} {AUTORISATIE}".encode())),
        Site(zoek=(200, f'[{{"id": 5}}, {{"id": 6, "x": "{NEPWACHTWOORD}"}}]'.encode())),
        Site(maak=(201, f'{{"x": "{NEPBRONTEKST} {NEPWACHTWOORD}"}}'.encode())),
        Site(maak=(403, f"{NEPBRONTEKST} {NEPWACHTWOORD} {SLEUTEL}".encode())),
        Site(maak=(422, f"{NEPBRONTEKST} {AUTORISATIE}".encode())),
        Site(maak=(502, f"{NEPBRONTEKST} {NEPWACHTWOORD}".encode())),
    ],
    ids=[
        "gelukt",
        "zoek-200",
        "zoek-401",
        "zoek-meer",
        "maak-zonder-id",
        "maak-403",
        "maak-422",
        "maak-502",
    ],
)
def test_wachtwoord_en_inlogkop_staan_nooit_in_log_melding_of_resultaat(opstelling, caplog, site):
    o = opstelling([opdracht(7), opdracht(8)], site)

    with caplog.at_level(logging.DEBUG):
        hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp)  # de ronde draaide
    assert any(
        v.koppen["Authorization"] == AUTORISATIE for v in o.wp.verzoeken
    )  # positieve controle
    for geheim in GEHEIMEN:
        assert geheim not in lekken(o, caplog)
    for _, invoer in resultaten(o.planner):
        assert set(invoer) in ({"uitkomst", "wp_id"}, {"uitkomst", "reden"})


@pytest.mark.parametrize(
    "inhoud", [f"{NEPWACHTWOORD}\n{NEPGEHEIM}\n", NEPWACHTWOORD + "\u00e9", "\x00" + NEPWACHTWOORD]
)
def test_een_wachtwoordbestand_met_twee_regels_of_een_stuurteken_geeft_geen_ronde_en_geen_geheim_in_het_log(
    opstelling, wachtwoordbestand, caplog, inhoud
):
    wachtwoordbestand.write_text(inhoud, encoding="utf-8")
    o = opstelling([opdracht()])

    with caplog.at_level(logging.DEBUG):
        hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == [] and o.planner.verzoeken == []
    assert "Het wachtwoordbestand is onbruikbaar" in caplog.text
    for geheim in (NEPWACHTWOORD, NEPGEHEIM):
        assert geheim not in caplog.text


def test_een_wachtwoordbestand_dat_geen_utf8_is_logt_alleen_het_type(
    opstelling, wachtwoordbestand, caplog
):
    wachtwoordbestand.write_bytes(NEPWACHTWOORD.encode() + b"\xff\xfe")
    o = opstelling([opdracht()])

    with caplog.at_level(logging.DEBUG):
        hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == []
    assert "De ronde voor concepten is gestopt (UnicodeDecodeError)" in caplog.text
    assert NEPWACHTWOORD not in caplog.text


def test_een_tokenbestand_met_twee_regels_geeft_geen_ronde_en_geen_token_in_het_log(
    opstelling, tokenbestand, caplog
):
    tokenbestand.write_text(f"{TOKEN}\n{NEPGEHEIM}\n")
    o = opstelling([opdracht()])

    with caplog.at_level(logging.DEBUG):
        hoofd.maak_concepten(o.config)

    assert o.wp.verzoeken == [] and o.planner.verzoeken == []
    assert "De ronde voor concepten is gestopt (ValueError)" in caplog.text
    assert TOKEN not in caplog.text and NEPGEHEIM not in caplog.text
    assert NEPWACHTWOORD not in caplog.text and SLEUTEL not in caplog.text


@pytest.mark.parametrize(
    "fout",
    [
        RuntimeError(f"{NEPBRONTEKST} {AUTORISATIE}"),
        ValueError(
            f"Invalid header value {AUTORISATIE!r}"
        ),  # zo meldt http.client een kop met een regeleinde
        KeyError(NEPWACHTWOORD),
    ],
)
def test_een_onverwachte_fout_in_de_ronde_logt_alleen_het_type(
    opstelling, monkeypatch, caplog, fout
):
    def kapot(*args, **kwargs):
        raise fout

    monkeypatch.setattr(concepten, "verwerk", kapot)
    o = opstelling([opdracht()])

    with caplog.at_level(logging.DEBUG):
        hoofd.maak_concepten(o.config)

    assert f"De ronde voor concepten is gestopt ({type(fout).__name__})" in caplog.text
    for geheim in GEHEIMEN:
        assert geheim not in caplog.text


# De hoofdlus: elke minuut het leesverzoek, daarna de ronde voor de concepten


def lus_planner(opdrachten, leesverzoek=(200, b'{"aangevraagd": false}')):
    def antwoord(methode, pad):
        if pad.endswith("/site/leesverzoek"):
            volgende = leesverzoek() if callable(leesverzoek) else leesverzoek
            return volgende[0], volgende[1], JSON
        if pad.endswith(("/site/activiteiten", "/lezen-mislukt")):
            return 200, b"{}", JSON
        return planner_van(opdrachten)(methode, pad)

    return antwoord


def draai(
    nep,
    tokenbestand,
    wachtwoordbestand,
    monkeypatch,
    rondes,
    opdrachten,
    leesverzoek=None,
    site=None,
    **extra,
):
    klok = Klok(monkeypatch, rondes)
    site = site or Site()
    site.server = nep(site)
    planner = nep(lus_planner(opdrachten, leesverzoek or (200, b'{"aangevraagd": false}')))
    config = instelling(
        site.server.url,
        planner.url,
        tokenbestand,
        **({"WP_GEBRUIKER": GEBRUIKER, "WP_APP_WACHTWOORD_FILE": str(wachtwoordbestand)} | extra),
    )
    with pytest.raises(KeyboardInterrupt):
        hoofd.lees_op_verzoek(config)
    return SimpleNamespace(klok=klok, planner=planner, site=site, config=config)


def volgorde(planner):
    return [(v.methode, v.pad.removeprefix("/api/v1")) for v in planner.verzoeken]


def test_na_elk_leesverzoek_volgt_de_ronde_voor_de_concepten(
    nep, tokenbestand, wachtwoordbestand, monkeypatch
):
    o = draai(nep, tokenbestand, wachtwoordbestand, monkeypatch, 2, [])

    assert o.klok.geslapen == [60, 60]
    assert volgorde(o.planner)[-4:] == [
        ("GET", "/site/leesverzoek"),
        ("GET", "/site/concepten"),
        ("GET", "/site/leesverzoek"),
        ("GET", "/site/concepten"),
    ]


def test_de_ronde_volgt_ook_als_het_leesverzoek_mislukt_en_na_een_lezing(
    nep, tokenbestand, wachtwoordbestand, monkeypatch, caplog
):
    antwoorden = iter([(500, b""), (200, b"onzin"), (200, b'{"aangevraagd": true}')])

    with caplog.at_level(logging.INFO, logger="integratie"):
        o = draai(
            nep, tokenbestand, wachtwoordbestand, monkeypatch, 3, [], lambda: next(antwoorden)
        )

    namen = [pad for _, pad in volgorde(o.planner)]
    assert namen.count("/site/concepten") == 3 and namen[-1] == "/site/concepten"
    assert (
        "/bronnen/wordpress/lezen-mislukt" in namen[-3:]
    )  # de lezing in de derde minuut, vóór de ronde
    assert o.klok.geslapen == [60, 60, 60]


def test_een_opdracht_wordt_in_de_hoofdlus_een_concept_en_een_tweede_ronde_maakt_geen_tweede(
    nep, tokenbestand, wachtwoordbestand, monkeypatch
):
    o = draai(nep, tokenbestand, wachtwoordbestand, monkeypatch, 3, [opdracht()])

    assert len(posts(o.site.server)) == 1
    assert [r for r in resultaten(o.planner) if r[0] == 7] == [gelukt(7, 40)] * 3


@pytest.mark.parametrize("probleem", ["bestand weg", "onleesbaar antwoord", "kapotte verwerking"])
def test_een_fout_in_de_ronde_stopt_de_hoofdlus_niet_en_logt_alleen_het_type(
    nep, tokenbestand, wachtwoordbestand, monkeypatch, caplog, probleem
):
    if probleem == "bestand weg":
        wachtwoordbestand.unlink()
    if probleem == "kapotte verwerking":
        monkeypatch.setattr(
            concepten,
            "verwerk",
            lambda *a: (_ for _ in ()).throw(RuntimeError(f"{NEPBRONTEKST} {AUTORISATIE}")),
        )
    opdrachten = (
        (NEPBRONTEKST + "{").encode() if probleem == "onleesbaar antwoord" else [opdracht()]
    )

    with caplog.at_level(logging.DEBUG):
        o = draai(nep, tokenbestand, wachtwoordbestand, monkeypatch, 3, opdrachten)

    assert o.klok.geslapen == [60, 60, 60]  # de lus bleef draaien
    assert caplog.text.count("De ronde voor concepten is gestopt (") == 3
    for geheim in GEHEIMEN:
        assert geheim not in caplog.text


def test_zonder_wp_gebruiker_blijft_de_hoofdlus_bij_het_lezen(
    nep, tokenbestand, wachtwoordbestand, monkeypatch
):
    o = draai(nep, tokenbestand, wachtwoordbestand, monkeypatch, 2, [opdracht()], WP_GEBRUIKER="")

    assert "/site/concepten" not in [pad for _, pad in volgorde(o.planner)]
    assert posts(o.site.server) == []


# WordPress leidend (overlay §5): wat WordPress ook antwoordt, de container schrijft alleen met dat ene `POST`


@pytest.mark.parametrize(
    "site",
    [
        Site(),
        Site(zoek=(200, f'[{{"id": 5, "slug": "{slug(7)}"}}]'.encode())),
        Site(maak=(403, b"")),
        Site(maak=(500, b"")),
        Site(zoek=(500, b"")),
    ],
    ids=["gelukt", "gevonden", "geweigerd", "5xx", "zoeken-5xx"],
)
def test_de_container_stuurt_wordpress_alleen_een_get_om_te_zoeken_en_een_post_om_te_maken(
    opstelling, site
):
    o = opstelling([opdracht(7), opdracht(8)], site)

    hoofd.maak_concepten(o.config)

    assert set(aan_wp(o.wp)) <= {ZOEKEN, MAKEN}
    assert posts(o.wp) == [] or all(v.pad == concepten.SCHRIJF_PAD for v in posts(o.wp))


# Compose: de gebruiker en het wachtwoord zijn instelbaar, en zonder beide start de container met alleen lezen


@pytest.mark.parametrize("bestand", ["docker-compose.yml", "compose.dev.yml"])
def test_compose_laat_de_gebruiker_instellen_en_geeft_het_wachtwoord_als_secret(bestand):
    """De server heeft `secrets/wp_app_wachtwoord` nog niet: de standaard is een bestaand, leeg bestand in de repository."""
    wortel = Path(__file__).parent.parent
    compose = yaml.safe_load((wortel / bestand).read_text())
    dienst = compose["services"]["integratie-wordpress"]

    assert dienst["environment"]["WP_GEBRUIKER"] == "${WP_GEBRUIKER:-}"
    assert {"source": "wp_app_wachtwoord", "target": "wp_app_wachtwoord"} in dienst["secrets"]
    standaard = compose["secrets"]["wp_app_wachtwoord"]["file"]
    assert standaard == "${WP_WACHTWOORD_BESTAND:-./docker/geen-wachtwoord}"
    assert (wortel / "docker/geen-wachtwoord").read_bytes() == b""


@pytest.mark.parametrize(
    "lijst",
    [
        b'[{"id": 5, "slug": "planner-0000000000000008"}]',  # de slug van een andere opdracht
        b'[{"id": 5, "slug": ""}]',
        b'[{"id": 5, "slug": null}]',
        b"[{}]",
        b'[{"id": 5}]',  # zonder slug: het filter is niet te controleren
    ],
)
def test_stap_1_met_een_evenement_met_een_andere_slug_is_onzeker_en_de_ronde_stopt(
    opstelling, lijst
):
    o = opstelling([opdracht(7), opdracht(8)], Site(zoek=(200, lijst)))

    hoofd.maak_concepten(o.config)

    assert aan_wp(o.wp) == [ZOEKEN]
    assert resultaten(o.planner) == [niet_gelukt(7, "onzeker", "site_onleesbaar")]
