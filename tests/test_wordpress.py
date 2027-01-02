"""De integratiecontainer die dajaks.nl leest (M4-03, #161, ADR-012, ADR-009).

De container zelf tegen een nepbron in de vorm van The Events Calendar 6.18 en een nepplanner; de routes in de
planner komen met M4-02. De proef met een draaiende container (omleiding, zonder `WP_GEBRUIKER`) staat in
`tests/proxy/draai.sh`, het lezen van een echte WordPress in `testopstelling/wordpress/`. Alleen verzonnen gegevens.
De klok is een argument van `lees`: `VANDAAG` is 15 december 2026.
"""

import builtins
import json
import logging
import time
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from integratie import __main__ as hoofd
from integratie import verkeer, wordpress
from integratie.rijksoverheid import Mislukt
from tests import test_integratie
from tests.test_integratie import NEPBRONTEKST, NEPGEHEIM, TOKEN, planner_antwoord

nep, tokenbestand = test_integratie.nep, test_integratie.tokenbestand  # fixtures
VANDAAG = date(2026, 12, 15)
VAN, TOT = date(2025, 1, 1), VANDAAG + timedelta(days=18 * 31)  # 2025-01-01 en 2028-06-25
PAD = "/wp-json/tribe/events/v1/"
JSON = {"Content-Type": "application/json"}


def evenement(
    wp_id=101, titel="Proeftocht", start="2027-06-04 08:00:00", eind="2027-06-04 10:00:00", **velden
):
    """Een evenement zoals The Events Calendar het geeft: `utc_*` zonder zone, titel en beschrijving als HTML."""
    return {
        "id": wp_id,
        "title": titel,
        "description": "",
        "url": "https://voorbeeld.invalid/event/proeftocht/",
        "all_day": False,
        "utc_start_date": start,
        "utc_end_date": eind,
        "categories": [],
        "tags": [],
        "venue": [],
        "organizer": [],
        **velden,
    }


def keuze(wp_id, naam, veld="name"):
    return {"id": wp_id, veld: naam, "count": 0}


def bron(evenementen=(), keuzes=None, per_pagina=None, **uitzonderingen):
    """De antwoordfunctie van een nepbron: de vijf lijsten in pagina's van `per_page`.

    `evenementen` komt altijd terug, ook buiten het gevraagde venster: de container moet zelf weglaten wat buiten valt.
    Een pad in `uitzonderingen` (`events`, `categories`, ...) geeft dat antwoord, als (status, body, koppen).
    """
    lijsten = {"events": list(evenementen)} | {
        "categories": [keuze(1, "Clubtochten"), keuze(2, "Leeg")],
        "tags": [keuze(3, "Testtag")],
        "venues": [keuze(4, "Testlocatie", "venue")],
        "organizers": [keuze(5, "Testorganisator", "organizer")],
    }
    lijsten.update(keuzes or {})

    def antwoord(methode, pad):
        deel = urlsplit(pad)
        naam = deel.path.removeprefix(PAD)
        if not deel.path.startswith(PAD) or naam not in lijsten:
            return 404, b"", {}
        if naam in uitzonderingen:
            return uitzonderingen[naam]
        query = {k: v[0] for k, v in parse_qs(deel.query).items()}
        per, nummer = (
            int(query["per_page"]) if per_pagina is None else per_pagina,
            int(query["page"]),
        )
        lijst = lijsten[naam]
        inhoud = {
            naam: lijst[(nummer - 1) * per : nummer * per],
            "total": len(lijst),
            "total_pages": max(-(-len(lijst) // per), 1),
        }
        return 200, json.dumps(inhoud).encode(), JSON

    return antwoord


def lees(server, vandaag=VANDAAG):
    return wordpress.lees(server.url, vandaag)


def activiteiten(server, vandaag=VANDAAG):
    aanroepen, leeg = lees(server, vandaag)
    assert not leeg
    return aanroepen[0][1]["activiteiten"]


def een(**velden):
    """De activiteit van één evenement met deze velden, via een nepbron."""
    return activiteit(evenement(**velden))


@pytest.fixture
def activiteit(nep):
    return lambda e: activiteiten(nep(bron([e])))[0]


def gevraagd(server):
    """Per verzoek aan de bron: (pad na de API, query)."""
    return [
        (
            urlsplit(pad).path.removeprefix(PAD),
            {k: v[0] for k, v in parse_qs(urlsplit(pad).query).items()},
        )
        for pad in server.paden()
    ]


# Criterium 1: het venster en de omzetting


@pytest.mark.parametrize(
    ("vandaag", "van"),
    [
        (
            date(2026, 12, 31),
            date(2025, 1, 1),
        ),  # de laatste dag van het jaar: het venster van het jaar ervoor
        (date(2027, 1, 1), date(2026, 1, 1)),  # de eerste dag van het nieuwe jaar: een jaar verder
        (date(2028, 2, 29), date(2027, 1, 1)),
    ],
)
def test_het_venster_begint_op_1_januari_van_het_vorige_jaar_en_loopt_18_maanden_vooruit(
    nep, vandaag, van
):
    server = nep(bron([evenement()]))

    aanroepen, _ = lees(server, vandaag)

    invoer = aanroepen[0][1]
    assert (invoer["van"], invoer["tot"]) == (
        van.isoformat(),
        (vandaag + timedelta(days=558)).isoformat(),
    )
    assert (aanroepen[0][0], list(invoer)) == (
        "/site/activiteiten",
        ["van", "tot", "activiteiten", "keuzelijsten"],
    )
    assert gevraagd(server)[0][1]["start_date"] == van.isoformat()
    assert gevraagd(server)[0][1]["end_date"] == invoer["tot"]


def test_het_venster_is_ten_minste_18_maanden():
    assert wordpress.venster(date(2026, 8, 31))[1] >= date(2028, 2, 29)


def test_een_evenement_buiten_het_venster_gaat_niet_mee_ook_als_de_site_het_geeft(nep):
    """De nepbron geeft elk evenement terug; alleen wat het venster raakt, blijft over (randen in Amsterdamse tijd)."""
    evenementen = [
        evenement(
            1, "vóór", "2024-12-31 20:00:00", "2024-12-31 22:59:59"
        ),  # eindigt 31 december 23:59 Amsterdam
        evenement(
            2, "raakt de rand", "2024-12-31 22:00:00", "2024-12-31 23:00:00"
        ),  # eindigt 1 januari 00:00
        evenement(
            3, "laatste dag", "2028-06-24 22:00:00", "2028-06-25 05:00:00"
        ),  # begint 25 juni 00:00
        evenement(4, "erna", "2028-06-25 22:00:00", "2028-06-25 23:00:00"),  # begint 26 juni 00:00
    ]

    assert [a["titel"] for a in activiteiten(nep(bron(evenementen)))] == [
        "raakt de rand",
        "laatste dag",
    ]


def test_titel_en_beschrijving_zijn_platte_tekst_zonder_html_codering(activiteit):
    gelezen = activiteit(
        evenement(
            titel="Proeftocht &#038; pauze &amp; &lt;b&gt;",
            description='<p>Een <strong>proef</strong>   met &amp; en <a href="https://x.invalid/">een link</a>.</p><p>Tweede<br/>regel &lt;i&gt;</p>',
        )
    )

    assert gelezen["titel"] == "Proeftocht & pauze & <b>"
    assert gelezen["beschrijving"] == "Een proef met & en een link.\nTweede\nregel <i>"


@pytest.mark.parametrize(
    ("titel", "niveau", "schoon"),
    [
        ("Proeftocht", 0, "Proeftocht"),
        ("\U0001f6f6 Proeftocht", 1, "Proeftocht"),
        ("\U0001f6f6\U0001f6f6Proeftocht", 2, "Proeftocht"),
        ("\U0001f6f6 \U0001f6f6  \U0001f6f6 Proeftocht", 3, "Proeftocht"),
        (
            "\U0001f6f6 \U0001f6f6 \U0001f6f6 \U0001f6f6 Proeftocht",
            3,
            "Proeftocht",
        ),  # meer dan drie telt als drie
        ("Proeftocht \U0001f6f6", 0, "Proeftocht \U0001f6f6"),  # alleen vooraan
        ("\U0001f6f6 Proeftocht \U0001f6f6", 1, "Proeftocht \U0001f6f6"),
    ],
)
def test_het_niveau_is_het_aantal_kano_tekens_vooraan_en_ze_gaan_uit_de_titel(
    activiteit, titel, niveau, schoon
):
    gelezen = activiteit(evenement(titel=titel))

    assert (gelezen["niveau"], gelezen["titel"]) == (niveau, schoon)


def test_een_titel_van_alleen_kano_tekens_laat_titel_weg_en_de_rest_gaat_mee(activiteit):
    gelezen = activiteit(evenement(titel="\U0001f6f6\U0001f6f6"))

    assert "titel" not in gelezen
    assert gelezen["wp_id"] == 101


def test_niet_afdrukbare_tekens_gaan_eruit_want_de_api_weigert_ze(nep):
    zwj, prive = "\u200d", "\ue000"
    gezin = f"\U0001f468{zwj}\U0001f469{zwj}\U0001f467"
    server = nep(
        bron(
            [evenement(titel=f"\U0001f6f6 Gezinstocht {gezin} op&shy;stap{prive}",
                       description=f"<p>Een{zwj} regel</p><p>op&shy;stap{prive}</p>")],
            {"categories": [keuze(1, f"Clubtochten{prive}")]},
        )
    )  # fmt: skip

    invoer = lees(server)[0][0][1]
    activiteit = invoer["activiteiten"][0]

    assert (activiteit["titel"], activiteit["niveau"]) == (
        "Gezinstocht \U0001f468\U0001f469\U0001f467 opstap",
        1,
    )
    assert activiteit["beschrijving"] == "Een regel\nopstap"
    assert invoer["keuzelijsten"]["categorieen"] == [{"wp_id": 1, "naam": "Clubtochten"}]


def test_titel_en_beschrijving_worden_ingekort_tot_100_en_2000_tekens(activiteit):
    gelezen = activiteit(evenement(titel="t" * 150, description="b" * 2500))

    assert gelezen["titel"] == "t" * 99 + "\u2026"
    assert gelezen["beschrijving"] == "b" * 1999 + "\u2026"
    assert len(gelezen["titel"]) == 100


def test_een_titel_van_precies_100_en_een_beschrijving_van_precies_2000_blijven_heel(activiteit):
    gelezen = activiteit(evenement(titel="t" * 100, description="b" * 2000))

    assert (gelezen["titel"], gelezen["beschrijving"]) == ("t" * 100, "b" * 2000)


@pytest.mark.parametrize(
    ("start", "eind", "lokaal"),
    [
        (
            "2027-01-29 19:00:00",
            "2027-01-29 21:30:00",
            ("2027-01-29T20:00", "2027-01-29T22:30"),
        ),  # winter, UTC+1
        (
            "2027-07-18 08:00:00",
            "2027-07-18 10:30:00",
            ("2027-07-18T10:00", "2027-07-18T12:30"),
        ),  # zomer, UTC+2
        (
            "2027-02-27 23:00:00",
            "2027-02-28 22:59:59",
            ("2027-02-28T00:00", "2027-02-28T23:59"),
        ),  # hele dag
    ],
)
def test_start_en_eind_zijn_de_tijd_van_amsterdam(activiteit, start, eind, lokaal):
    gelezen = activiteit(evenement(start=start, eind=eind))

    assert (gelezen["start"], gelezen["eind"]) == lokaal


def test_hele_dag_locatie_organisator_categorieen_en_tags_komen_als_id_s(activiteit):
    gelezen = activiteit(
        evenement(
            all_day=True,
            venue={"id": 9, "venue": "Testlocatie"},
            organizer=[{"id": 10}, {"id": 11}],
            categories=[{"id": 8, "name": "x"}, {"id": 9, "name": "y"}],
            tags=[{"id": 7}],
        )
    )

    assert gelezen == {
        "wp_id": 101,
        "titel": "Proeftocht",
        "niveau": 0,
        "start": "2027-06-04T10:00",
        "eind": "2027-06-04T12:00",
        "hele_dag": True,
        "beschrijving": "",
        "locatie": 9,
        "organisator": 10,  # de eerste
        "categorieen": [8, 9],
        "tags": [7],
        "link": "https://voorbeeld.invalid/event/proeftocht/",
    }


def test_zonder_locatie_en_organisator_zijn_ze_null(activiteit):
    gelezen = activiteit(evenement(venue=[], organizer=[]))

    assert (gelezen["locatie"], gelezen["organisator"]) == (None, None)


@pytest.mark.parametrize(
    ("url", "link"),
    [
        ("https://dajaks.invalid/event/x/", "https://dajaks.invalid/event/x/"),
        ("http://127.0.0.1:8090/event/x/", None),  # de testopstelling draait op http
        ("javascript:alert(1)", None),
        ("data:text/html,x", None),
        ("https://x.invalid/" + "a" * 500, None),
        ("https://x.invalid/" + "a" * 482, "https://x.invalid/" + "a" * 482),  # precies 500
        ("", None),
        (
            "https://x.invalid/\ud800",
            None,
        ),  # een losse surrogaat laat zich niet als UTF-8 schrijven
    ],
)
def test_de_link_is_alleen_een_https_adres_van_hooguit_500_tekens(activiteit, url, link):
    assert activiteit(evenement(url=url))["link"] == link


@pytest.mark.parametrize(
    ("wijziging", "ontbreekt"),
    [
        ({"id": "101"}, "wp_id"),
        ({"id": True}, "wp_id"),
        ({"id": 0}, "wp_id"),
        ({"title": None}, "titel"),
        ({"utc_start_date": "geen datum"}, "start"),
        (
            {"utc_end_date": "9999-12-31 23:30:00"},
            "eind",
        ),  # de Amsterdamse tijd valt buiten het jaar 9999
        ({"all_day": "ja"}, "hele_dag"),
        ({"description": 7}, "beschrijving"),
        ({"categories": "x"}, "categorieen"),
        ({"categories": [{"naam": "x"}]}, "categorieen"),
        ({"venue": {"id": "x"}}, "locatie"),
        ({"organizer": [{}]}, "organisator"),
        ({"url": 5}, "link"),
    ],
)
def test_een_veld_dat_niet_om_te_zetten_ontbreekt_en_de_rest_gaat_mee(
    activiteit, wijziging, ontbreekt
):
    gelezen = activiteit(evenement(**wijziging))

    assert ontbreekt not in gelezen
    assert len(gelezen) == len(wordpress.VELDEN) - 1 - (
        ontbreekt == "titel"
    )  # `niveau` hangt aan de titel


def test_een_veld_dat_de_site_niet_geeft_ontbreekt_en_het_evenement_gaat_toch_mee(nep):
    kaal = {"id": 5, "utc_start_date": "2027-06-04 08:00:00", "utc_end_date": "2027-06-04 10:00:00"}

    assert activiteiten(nep(bron([kaal]))) == [
        {"wp_id": 5, "start": "2027-06-04T10:00", "eind": "2027-06-04T12:00"}
    ]


def test_een_evenement_zonder_id_gaat_mee_zonder_wp_id(nep):
    zonder = evenement()
    del zonder["id"]

    gelezen = activiteiten(nep(bron([zonder])))

    assert "wp_id" not in gelezen[0]
    assert gelezen[0]["titel"] == "Proeftocht"


def test_een_item_dat_geen_object_is_gaat_mee_als_leeg_en_de_rest_ook(nep):
    assert activiteiten(nep(bron(["tekst", evenement()]))) == [
        {},
        activiteiten(nep(bron([evenement()])))[0],
    ]


# Criterium 2: de keuzelijsten


def test_de_keuzelijsten_komen_mee_ook_een_categorie_zonder_evenementen(nep):
    server = nep(bron([evenement()]))

    keuzelijsten = lees(server)[0][0][1]["keuzelijsten"]

    assert keuzelijsten == {
        "categorieen": [{"wp_id": 1, "naam": "Clubtochten"}, {"wp_id": 2, "naam": "Leeg"}],
        "tags": [{"wp_id": 3, "naam": "Testtag"}],
        "locaties": [{"wp_id": 4, "naam": "Testlocatie"}],
        "organisatoren": [{"wp_id": 5, "naam": "Testorganisator"}],
    }
    gevraagde_lijsten = {pad: query for pad, query in gevraagd(server)}
    assert list(gevraagde_lijsten) == ["events", "categories", "tags", "venues", "organizers"]
    assert (
        gevraagde_lijsten["categories"]["hide_empty"]
        == gevraagde_lijsten["tags"]["hide_empty"]
        == "0"
    )


def test_een_keuzelijst_zonder_items_is_een_lege_lijst_en_geen_storing(nep):
    keuzes = {"tags": [], "venues": [], "organizers": []}

    keuzelijsten = lees(nep(bron([evenement()], keuzes)))[0][0][1]["keuzelijsten"]

    assert (keuzelijsten["tags"], keuzelijsten["locaties"], keuzelijsten["organisatoren"]) == (
        [],
        [],
        [],
    )


def test_een_naam_is_platte_tekst_van_hooguit_100_tekens_en_een_leeg_item_vervalt(nep):
    keuzes = {
        "categories": [
            keuze(1, "Tochten &amp; reizen"),
            keuze(2, "  "),
            keuze(3, "&#8217;t Lange " + "x" * 120),
            keuze(1, "Dubbel id"),  # het eerste wint
            keuze(4, "Stuur\x00teken"),  # het stuurteken gaat eruit, het item blijft
        ]
    }

    namen = lees(nep(bron([evenement()], keuzes)))[0][0][1]["keuzelijsten"]["categorieen"]

    assert namen == [
        {"wp_id": 1, "naam": "Tochten & reizen"},
        {"wp_id": 3, "naam": "\u2019t Lange " + "x" * 90 + "\u2026"},
        {"wp_id": 4, "naam": "Stuurteken"},
    ]


def test_alle_paginas_van_evenementen_en_keuzelijsten_worden_gelezen(nep):
    server = nep(
        bron(
            [evenement(i, f"tocht {i}") for i in range(1, 6)],
            {"tags": [keuze(i, f"tag {i}") for i in range(1, 6)]},
            per_pagina=2,
        )
    )

    aanroepen, _ = lees(server)

    assert [a["wp_id"] for a in aanroepen[0][1]["activiteiten"]] == [1, 2, 3, 4, 5]
    assert len(aanroepen[0][1]["keuzelijsten"]["tags"]) == 5
    assert [(pad, q["page"]) for pad, q in gevraagd(server) if pad in ("events", "tags")] == [
        ("events", "1"), ("events", "2"), ("events", "3"), ("tags", "1"), ("tags", "2"), ("tags", "3"),
    ]  # fmt: skip


@pytest.mark.parametrize(
    "keuzes",
    [
        {"tags": [{"naam": "x"}]},
        {"tags": [{"id": "3", "name": "x"}]},
        {"tags": ["x"]},
        {"tags": [{"id": 3, "name": 5}]},
    ],
)
def test_een_keuzelijst_die_niet_klopt_geeft_site_onleesbaar_en_er_gaat_niets_door(nep, keuzes):
    with pytest.raises(Mislukt) as fout:
        lees(nep(bron([evenement()], keuzes)))

    assert fout.value.reden == "site_onleesbaar"


# Criterium 3: lege lezing, geweigerd, onbereikbaar, onleesbaar; nooit een halve lijst


def test_geen_evenementen_in_het_venster_is_leeg_en_er_gaat_niets_door(nep):
    assert lees(nep(bron([]))) == ([], True)


def test_alleen_evenementen_buiten_het_venster_is_leeg(nep):
    assert lees(
        nep(bron([evenement(1, "ver weg", "2031-06-04 08:00:00", "2031-06-04 10:00:00")]))
    ) == ([], True)


def instelling(bron_url, api_url, tokenbestand, **extra):
    return hoofd.instellingen(
        {
            "BRON": "wordpress",
            "BRON_URL": bron_url,
            "API_URL": api_url + "/api/v1",
            "API_TOKEN_FILE": str(tokenbestand),
            **extra,
        }
    )


def test_een_lege_lezing_meldt_site_leeg_en_stuurt_niets_door(nep, tokenbestand):
    planner = nep(planner_antwoord)

    hoofd.lees_en_stuur(instelling(nep(bron([])).url, planner.url, tokenbestand), VANDAAG)

    assert [(v.methode, v.pad, json.loads(v.body)) for v in planner.verzoeken] == [
        ("POST", "/api/v1/bronnen/wordpress/lezen-mislukt", {"reden": "site_leeg"})
    ]


def test_een_losse_surrogaat_in_een_titel_of_naam_stopt_de_lezing_niet(nep, tokenbestand):
    planner = nep(planner_antwoord)
    server = nep(bron([evenement(titel="Tocht \ud800")], {"categories": [keuze(1, "Club \ud800")]}))

    hoofd.lees_en_stuur(instelling(server.url, planner.url, tokenbestand), VANDAAG)

    (verzoek,) = planner.verzoeken
    assert verzoek.pad == "/api/v1/site/activiteiten"
    assert (
        b"\\ud800" not in verzoek.body
    )  # de container laat hem al vallen: nooit een UnicodeEncodeError


def test_een_lezing_geeft_een_put_met_het_token_uit_het_bestand(nep, tokenbestand, caplog):
    planner = nep(planner_antwoord)
    config = instelling(nep(bron([evenement()])).url, planner.url, tokenbestand)

    with caplog.at_level(logging.INFO, logger="integratie"):
        hoofd.lees_en_stuur(config, VANDAAG)

    (verzoek,) = planner.verzoeken
    assert (verzoek.methode, verzoek.pad) == ("PUT", "/api/v1/site/activiteiten")
    assert verzoek.koppen["Authorization"] == f"Bearer {TOKEN}"
    assert [a["wp_id"] for a in json.loads(verzoek.body)["activiteiten"]] == [101]
    assert "Doorgegeven aan de planner: /site/activiteiten, status 200" in caplog.text
    assert TOKEN not in caplog.text


@pytest.mark.parametrize(
    ("status", "reden"),
    [
        (401, "site_geweigerd"),
        (403, "site_geweigerd"),
        (500, "site_onbereikbaar"),
        (503, "site_onbereikbaar"),
        (302, "site_onleesbaar"),
        (301, "site_onleesbaar"),
        (400, "site_onleesbaar"),
        (404, "site_onleesbaar"),
        (429, "site_onleesbaar"),
    ],
)
@pytest.mark.parametrize("waar", ["events", "tags", "organizers"])
def test_een_status_van_de_bron_geeft_de_reden_uit_de_lijst_en_er_gaat_niets_door(
    nep, status, reden, waar
):
    omleiding = nep(planner_antwoord)
    server = nep(
        bron(
            [evenement()],
            **{waar: (status, NEPBRONTEKST.encode(), {"Location": omleiding.url + "/elders"})},
        )
    )

    with pytest.raises(Mislukt) as fout:
        lees(server)

    assert fout.value.reden == reden
    assert NEPBRONTEKST not in repr(fout.value)
    assert omleiding.verzoeken == []  # een omleiding is niet gevolgd


def test_een_omleiding_wordt_niet_gevolgd_en_geeft_site_onleesbaar_via_de_planner(
    nep, tokenbestand
):
    elders = nep(bron([evenement()]))
    server = nep(lambda methode, pad: (302, b"", {"Location": elders.url + pad}))
    planner = nep(planner_antwoord)

    hoofd.lees_en_stuur(instelling(server.url, planner.url, tokenbestand), VANDAAG)

    assert elders.verzoeken == []
    assert [json.loads(v.body) for v in planner.verzoeken] == [{"reden": "site_onleesbaar"}]


def test_een_time_out_geeft_site_onbereikbaar(nep, monkeypatch):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)
    server = nep(lambda methode, pad: (time.sleep(1.5), (200, b"{}", {}))[1])

    with pytest.raises(Mislukt) as fout:
        lees(server)

    assert fout.value.reden == "site_onbereikbaar"


def test_een_time_out_bij_een_keuzelijst_geeft_niets_door(nep, monkeypatch, tokenbestand):
    monkeypatch.setattr(verkeer, "TIMEOUT", 0.3)
    gewoon = bron([evenement()])
    server = nep(
        lambda methode, pad: (
            (time.sleep(1.5), (200, b"{}", {}))[1] if "/venues" in pad else gewoon(methode, pad)
        )
    )
    planner = nep(planner_antwoord)

    hoofd.lees_en_stuur(instelling(server.url, planner.url, tokenbestand), VANDAAG)

    assert [(v.methode, json.loads(v.body)) for v in planner.verzoeken] == [
        ("POST", {"reden": "site_onbereikbaar"})
    ]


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
        lees(nep(bron([evenement(1), evenement(2)])))

    assert fout.value.reden == "site_onleesbaar"


@pytest.mark.parametrize(
    "antwoord",
    [
        b"geen json",
        b"",
        b"[]",
        b'"tekst"',
        b'{"events": []}',  # zonder total_pages
        b'{"events": [], "total_pages": "1"}',
        b'{"events": [], "total_pages": true}',
        b'{"events": {}, "total_pages": 1}',
        b'{"total_pages": 1}',
        b"[" * 100000,  # te diep genest
    ],
)
def test_een_antwoord_dat_niet_klopt_geeft_site_onleesbaar(nep, antwoord):
    with pytest.raises(Mislukt) as fout:
        lees(nep(bron([evenement()], events=(200, antwoord, {}))))

    assert fout.value.reden == "site_onleesbaar"


def test_een_bron_die_steeds_een_volgende_pagina_meldt_geeft_site_onleesbaar(nep):
    server = nep(lambda methode, pad: (200, b'{"events": [], "total_pages": 999}', {}))

    with pytest.raises(Mislukt) as fout:
        lees(server)

    assert fout.value.reden == "site_onleesbaar"
    assert len(server.verzoeken) == wordpress.MAX_PAGINAS


def test_meer_dan_het_maximum_aantal_evenementen_geeft_site_onleesbaar_en_precies_het_maximum_niet(
    nep, monkeypatch
):
    monkeypatch.setattr(wordpress, "MAX_ACTIVITEITEN", 3)

    assert len(activiteiten(nep(bron([evenement(i) for i in range(1, 4)])))) == 3
    with pytest.raises(Mislukt) as fout:
        lees(nep(bron([evenement(i) for i in range(1, 5)])))
    assert fout.value.reden == "site_onleesbaar"


def test_de_grenzen_van_de_lezing_zijn_gelijk_in_api_en_container():
    from app.api import MAX_BODY, site

    assert wordpress.MAX_ACTIVITEITEN == site.MAX_ACTIVITEITEN == 2000
    assert wordpress.MAX_KEUZES == site.MAX_KEUZES == 1000
    assert hoofd.MAX_BODY == MAX_BODY == 2097152
    assert wordpress.MAX_PAGINAS == 42
    assert wordpress.MAX_LEZING == 32 * 1024 * 1024


def test_de_container_stuurt_utf8_en_geen_uxxxx(nep, tokenbestand):
    planner = nep(planner_antwoord)
    config = instelling(
        nep(bron([evenement(titel="Café \U0001f6f6")])).url, planner.url, tokenbestand
    )

    hoofd.lees_en_stuur(config, VANDAAG)

    (verzoek,) = planner.verzoeken
    assert "Café".encode() in verzoek.body and b"\\u" not in verzoek.body


def test_een_body_boven_de_grens_geeft_site_onleesbaar_en_er_gaat_niets_door(
    nep, tokenbestand, monkeypatch
):
    bronserver = nep(bron([evenement(titel="Café")]))
    planner = nep(planner_antwoord)
    config = instelling(bronserver.url, planner.url, tokenbestand)
    hoofd.lees_en_stuur(config, VANDAAG)
    (verzoek,) = planner.verzoeken
    grootte = len(verzoek.body)
    planner.verzoeken.clear()

    monkeypatch.setattr(hoofd, "MAX_BODY", grootte)  # precies de grens: mag
    hoofd.lees_en_stuur(config, VANDAAG)
    assert [(v.methode, v.pad) for v in planner.verzoeken] == [("PUT", "/api/v1/site/activiteiten")]
    planner.verzoeken.clear()

    monkeypatch.setattr(hoofd, "MAX_BODY", grootte - 1)  # één byte te veel
    hoofd.lees_en_stuur(config, VANDAAG)
    assert [(v.methode, v.pad, json.loads(v.body)) for v in planner.verzoeken] == [
        ("POST", "/api/v1/bronnen/wordpress/lezen-mislukt", {"reden": "site_onleesbaar"})
    ]


def test_een_pagina_boven_het_maximum_stopt_de_lezing_meteen(nep, monkeypatch):
    monkeypatch.setattr(wordpress, "MAX_ACTIVITEITEN", 3)
    pagina = json.dumps(
        {"events": [evenement(i) for i in range(1, 5)], "total_pages": 999}
    ).encode()
    server = nep(lambda methode, pad: (200, pagina, JSON))

    with pytest.raises(Mislukt) as fout:
        lees(server)

    assert fout.value.reden == "site_onleesbaar"
    assert len(server.verzoeken) == 1  # niet eerst alle pagina's in het geheugen


def _bytes_van_een_lezing(nep, **bron_args):
    """Het totaal aantal bytes dat een lezing van deze nepbron ophaalt, over alle pagina's en lijsten."""
    binnen = bron(**bron_args)
    totaal = []

    def antwoord(methode, pad):
        status, data, koppen = binnen(methode, pad)
        totaal.append(len(data))
        return status, data, koppen

    lees(nep(antwoord))
    return sum(totaal)


def test_de_bytes_van_alle_paginas_en_lijsten_samen_hebben_een_grens(nep, monkeypatch):
    opzet = {"evenementen": [evenement(i) for i in range(1, 6)], "per_pagina": 2}
    totaal = _bytes_van_een_lezing(nep, **opzet)

    monkeypatch.setattr(wordpress, "MAX_LEZING", totaal)  # precies de grens: mag
    assert len(activiteiten(nep(bron(**opzet)))) == 5
    monkeypatch.setattr(wordpress, "MAX_LEZING", totaal - 1)  # één byte te veel
    with pytest.raises(Mislukt) as fout:
        lees(nep(bron(**opzet)))
    assert fout.value.reden == "site_onleesbaar"


def test_een_lezing_boven_de_bytegrens_stuurt_niets_door_en_meldt_site_onleesbaar(
    nep, tokenbestand, monkeypatch
):
    monkeypatch.setattr(wordpress, "MAX_LEZING", 1000)
    planner = nep(planner_antwoord)
    config = instelling(
        nep(bron([evenement(i) for i in range(1, 9)])).url, planner.url, tokenbestand
    )

    hoofd.lees_en_stuur(config, VANDAAG)

    assert [(v.methode, v.pad, json.loads(v.body)) for v in planner.verzoeken] == [
        ("POST", "/api/v1/bronnen/wordpress/lezen-mislukt", {"reden": "site_onleesbaar"})
    ]


def test_een_keuzelijst_boven_het_maximum_geeft_site_onleesbaar(nep, monkeypatch):
    monkeypatch.setattr(wordpress, "MAX_KEUZES", 2)

    with pytest.raises(Mislukt) as fout:
        lees(nep(bron([evenement()], {"tags": [keuze(i, f"Tag {i}") for i in (3, 6, 7)]})))
    assert fout.value.reden == "site_onleesbaar"


def test_een_onverwachte_fout_wordt_site_onleesbaar_zonder_tekst_in_het_log(
    nep, tokenbestand, monkeypatch, caplog
):
    def kapot(*args, **kwargs):
        raise RuntimeError(NEPBRONTEKST)

    monkeypatch.setattr(wordpress, "lees", kapot)
    planner = nep(planner_antwoord)
    config = instelling("http://127.0.0.1:9", planner.url, tokenbestand)

    with caplog.at_level(logging.DEBUG):
        hoofd.lees_en_stuur(config, VANDAAG)

    assert [(v.methode, v.pad, json.loads(v.body)) for v in planner.verzoeken] == [
        ("POST", "/api/v1/bronnen/wordpress/lezen-mislukt", {"reden": "site_onleesbaar"})
    ]
    assert "Lezen mislukt: site_onleesbaar (RuntimeError)" in caplog.text
    assert NEPBRONTEKST not in caplog.text


def test_een_tokenbestand_met_twee_regels_geeft_geen_uitzondering_en_geen_token_in_het_log(
    nep, tmp_path, caplog
):
    bestand = tmp_path / "api_token"
    bestand.write_text(f"{TOKEN}\n{NEPGEHEIM}\n")
    planner = nep(planner_antwoord)
    config = instelling(nep(bron([evenement()])).url, planner.url, bestand)

    with caplog.at_level(logging.DEBUG):
        hoofd.lees_en_stuur(config, VANDAAG)  # geen uitzondering naar buiten

    assert planner.verzoeken == []
    assert "De planner is niet bereikt (ValueError)" in caplog.text
    assert TOKEN not in caplog.text
    assert NEPGEHEIM not in caplog.text


# Criterium 5: zonder WP_GEBRUIKER


def test_de_instellingen_van_wordpress_lezen_direct_en_hebben_het_standaardinterval():
    config = hoofd.instellingen({"BRON": "wordpress", "BRON_URL": "https://dajaks.invalid/"})

    assert (config.bron, config.url, config.interval, config.eerst_wachten, config.opties) == (
        "wordpress",
        "https://dajaks.invalid",
        60,
        False,
        {},
    )


@pytest.mark.parametrize("gebruiker", [None, "", "planner-test"])
def test_het_lezen_opent_het_wachtwoordbestand_nooit(
    nep, tokenbestand, tmp_path, monkeypatch, gebruiker
):
    """Het lezen gebruikt geen inlog, ook niet met een gebruiker; alleen de ronde voor de concepten opent het bestand (M4-07)."""
    wachtwoord = tmp_path / "wp_app_wachtwoord"
    wachtwoord.write_text("nepwachtwoord-niet-tonen\n")
    geopend = []
    echte_open = builtins.open
    monkeypatch.setattr(
        builtins,
        "open",
        lambda bestand, *a, **k: (geopend.append(str(bestand)), echte_open(bestand, *a, **k))[1],
    )
    omgeving = {"WP_APP_WACHTWOORD_FILE": str(wachtwoord)} | (
        {} if gebruiker is None else {"WP_GEBRUIKER": gebruiker}
    )
    planner = nep(planner_antwoord)
    config = instelling(nep(bron([evenement()])).url, planner.url, tokenbestand, **omgeving)

    hoofd.lees_en_stuur(config, VANDAAG)

    assert len(planner.verzoeken) == 1
    assert str(wachtwoord) not in geopend
    assert str(tokenbestand) in geopend  # positieve controle: de spy ziet wel een open()


# De hoofdlus: direct lezen, elke minuut het leesverzoek, en na LEES_INTERVAL vanzelf


class Klok:
    """Een klok en een slaap die samen lopen: elke `sleep` zet de klok door; na `rondes` rondes stopt de lus."""

    def __init__(self, monkeypatch, rondes):
        self.nu, self.geslapen, self.rondes = 1000.0, [], rondes
        monkeypatch.setattr(hoofd.time, "sleep", self.slaap)
        monkeypatch.setattr(hoofd.time, "monotonic", lambda: self.nu)

    def slaap(self, seconden):
        if len(self.geslapen) >= self.rondes:
            raise KeyboardInterrupt
        self.geslapen.append(seconden)
        self.nu += seconden


def verzoeken_van(antwoorden):
    """Een nepplanner die per ronde het volgende antwoord op `GET /site/leesverzoek` geeft (een status of een body)."""
    rij = iter(antwoorden)

    def antwoord(methode, pad):
        if pad.endswith("/site/leesverzoek"):
            volgende = next(rij)
            return (volgende, b"{}", {}) if isinstance(volgende, int) else (200, volgende, JSON)
        return planner_antwoord(methode, pad)

    return antwoord


def draai(nep, tokenbestand, monkeypatch, antwoorden, rondes, interval="60", **extra):
    klok = Klok(monkeypatch, rondes)
    planner = nep(verzoeken_van(antwoorden))
    bronserver = nep(bron([evenement()]))
    config = instelling(bronserver.url, planner.url, tokenbestand, LEES_INTERVAL=interval, **extra)
    with pytest.raises(KeyboardInterrupt):
        hoofd.lees_op_verzoek(config)
    return klok, planner, bronserver


def lezingen(bronserver):
    return bronserver.paden().count(bronserver.paden()[0]) if bronserver.verzoeken else 0


def puts(planner):
    return [v for v in planner.verzoeken if v.methode == "PUT"]


def vragen(planner):
    return [v for v in planner.verzoeken if v.methode == "GET"]


def test_direct_na_de_start_een_lezing_en_daarna_elke_minuut_een_vraag_om_een_leesverzoek(
    nep, tokenbestand, monkeypatch
):
    nee = b'{"aangevraagd": false}'
    klok, planner, bronserver = draai(nep, tokenbestand, monkeypatch, [nee, nee, nee], rondes=3)

    assert klok.geslapen == [60, 60, 60]
    assert len(puts(planner)) == 1  # alleen de lezing direct na de start
    assert [v.pad for v in vragen(planner)] == ["/api/v1/site/leesverzoek"] * 3
    assert vragen(planner)[0].koppen["Authorization"] == f"Bearer {TOKEN}"
    assert lezingen(bronserver) == 1


def test_een_leesverzoek_geeft_in_die_minuut_een_lezing(nep, tokenbestand, monkeypatch):
    nee, ja = b'{"aangevraagd": false}', b'{"aangevraagd": true}'

    _, planner, bronserver = draai(nep, tokenbestand, monkeypatch, [nee, ja, nee], rondes=3)

    assert len(puts(planner)) == 2
    assert lezingen(bronserver) == 2
    assert [v.methode for v in planner.verzoeken] == ["PUT", "GET", "GET", "PUT", "GET"]


def test_zonder_verzoek_volgt_een_lezing_na_het_interval_en_wordt_een_oud_verzoek_ook_opgehaald(
    nep, tokenbestand, monkeypatch
):
    nee, ja = b'{"aangevraagd": false}', b'{"aangevraagd": true}'

    _, planner, _ = draai(
        nep, tokenbestand, monkeypatch, [nee, nee, ja, nee], rondes=4, interval="3"
    )

    # De lezing na 3 minuten komt van het interval; het verzoek in die minuut is toch opgehaald, dus er volgt er geen extra
    assert [v.methode for v in planner.verzoeken] == ["PUT", "GET", "GET", "GET", "PUT", "GET"]


def test_zonder_enig_verzoek_volgt_de_lezing_na_het_interval(nep, tokenbestand, monkeypatch):
    nee = b'{"aangevraagd": false}'

    _, planner, _ = draai(nep, tokenbestand, monkeypatch, [nee] * 4, rondes=4, interval="3")

    assert [v.methode for v in planner.verzoeken] == ["PUT", "GET", "GET", "GET", "PUT", "GET"]


@pytest.mark.parametrize(
    "volgende",
    [b'{"aangevraagd": false}', b'{"aangevraagd": "ja"}', b'{"aangevraagd": 1}', b"{}", b"[]"],
)
def test_alleen_aangevraagd_true_telt_als_verzoek(nep, tokenbestand, monkeypatch, volgende, caplog):
    _, planner, _ = draai(nep, tokenbestand, monkeypatch, [volgende], rondes=1)

    assert len(puts(planner)) == 1 and len(vragen(planner)) == 1
    assert NEPGEHEIM not in caplog.text


@pytest.mark.parametrize(
    ("status", "tekst"),
    [
        (401, "weigerde de aanroep"),
        (403, "weigerde de aanroep"),
        (404, "gaf een fout"),
        (500, "gaf een fout"),
    ],
)
def test_een_afwijzing_van_de_planner_bij_het_leesverzoek_geeft_geen_lezing_en_wordt_gelogd(
    nep, tokenbestand, monkeypatch, caplog, status, tekst
):
    with caplog.at_level(logging.INFO, logger="integratie"):
        _, planner, _ = draai(nep, tokenbestand, monkeypatch, [status, status], rondes=2)

    assert len(puts(planner)) == 1
    assert caplog.text.count(f"{tekst}: GET /site/leesverzoek, status {status}") == 2


def test_een_fout_bij_het_leesverzoek_logt_alleen_het_type_en_wacht_op_de_volgende_minuut(
    nep, tokenbestand, monkeypatch, caplog
):
    ja = b'{"aangevraagd": true}'
    onleesbaar = b"<html>" + NEPBRONTEKST.encode()

    with caplog.at_level(logging.INFO, logger="integratie"):
        klok, planner, _ = draai(nep, tokenbestand, monkeypatch, [onleesbaar, ja], rondes=2)

    assert "Het leesverzoek is niet opgehaald (JSONDecodeError)" in caplog.text
    assert NEPBRONTEKST not in caplog.text
    assert klok.geslapen == [60, 60]
    assert [v.methode for v in planner.verzoeken] == [
        "PUT",
        "GET",
        "GET",
        "PUT",
    ]  # de volgende minuut las hij wel


def test_een_planner_die_niet_antwoordt_stopt_de_lus_niet(nep, tokenbestand, monkeypatch, caplog):
    klok = Klok(monkeypatch, 2)
    gestopt = nep(planner_antwoord)
    gestopt.server.shutdown()
    gestopt.server.server_close()
    config = instelling(nep(bron([evenement()])).url, gestopt.url, tokenbestand)

    with caplog.at_level(logging.INFO, logger="integratie"), pytest.raises(KeyboardInterrupt):
        hoofd.lees_op_verzoek(config)

    assert caplog.text.count("Het leesverzoek is niet opgehaald (Onbereikbaar)") == 2
    assert gestopt.url not in caplog.text and TOKEN not in caplog.text
    assert klok.geslapen == [60, 60]


def test_een_mislukte_lezing_stopt_de_lus_niet_en_de_volgende_vraag_volgt(
    nep, tokenbestand, monkeypatch
):
    klok = Klok(monkeypatch, 1)
    planner = nep(verzoeken_van([b'{"aangevraagd": false}']))
    config = instelling(
        nep(bron([evenement()], events=(500, b"", {}))).url, planner.url, tokenbestand
    )

    with pytest.raises(KeyboardInterrupt):
        hoofd.lees_op_verzoek(config)

    assert [(v.methode, v.pad) for v in planner.verzoeken][:2] == [
        ("POST", "/api/v1/bronnen/wordpress/lezen-mislukt"),
        ("GET", "/api/v1/site/leesverzoek"),
    ]
    assert klok.geslapen == [60]


def test_main_kiest_de_lus_van_wordpress_en_de_andere_bronnen_houden_hun_lus(
    nep, tokenbestand, monkeypatch
):
    gekozen = []
    monkeypatch.setattr(
        hoofd,
        "lees_op_verzoek",
        lambda config: gekozen.append(config.bron) or (_ for _ in ()).throw(KeyboardInterrupt),
    )
    monkeypatch.setattr(hoofd.signal, "signal", lambda *a: None)
    for naam, waarde in {
        "BRON": "wordpress",
        "BRON_URL": "http://127.0.0.1:9",
        "API_TOKEN_FILE": str(tokenbestand),
    }.items():
        monkeypatch.setenv(naam, waarde)

    with pytest.raises(KeyboardInterrupt):
        hoofd.main()

    assert gekozen == ["wordpress"]
