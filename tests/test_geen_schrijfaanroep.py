"""WordPress leidend (overlay §5): de integratiecontainer kent geen schrijfaanroep behalve het aanmaken van een concept.

`schendingen` leest de bron van `integratie/` als syntaxisboom. Alle verkeer loopt via `verkeer.vraag`; die mag:

- in elke module alleen met een letterlijk `"GET"` (of zonder methode) vragen;
- in `concepten.py` één keer `"POST"` doen, naar `f"{url}{SCHRIJF_PAD}"` met `SCHRIJF_PAD` gelijk aan het pad van
  The Events Calendar om een evenement aan te maken;
- in `__main__.py` alleen de aanroep naar de planner doen (`config.api_url + pad`, met `methode` van de aanroeper).

Een schending is ook: een import van een netwerkmodule uit de lijst hieronder, een alias van `vraag`, `*` of `**` in een aanroep van `vraag`,
`getattr`, `vars`, `globals`, `eval` en `exec` (`getattr` alleen op `MIN_INTERVAL`), de teksten `_method` en
`method-override` (de omweg om met een `GET` toch te schrijven), een import van een naam met `_` uit `verkeer`, een
tweede `Request` of `_OPENER.open` in `verkeer.py`, en een aanroep van `roep_api` met iets anders dan `config`.

De grens: dit is een statische controle van de broncode, met een mutant per vorm hieronder. Ze vangt geen code die
haar aanroep pas tijdens het draaien samenstelt of opzettelijk verbergt (zoals `urllib` via `verkeer`, `os` of een
opgeknipte of gecodeerde tekst); daarvoor kijkt de test in
`tests/test_integratie_concepten.py` naar wat WordPress werkelijk ontvangt, en de reviewer naar de diff.
"""

import ast
from pathlib import Path

import pytest

import integratie

MAP = Path(integratie.__file__).parent
BRONNEN = {p.name: p.read_text() for p in sorted(MAP.glob("*.py"))}
SCHRIJF_PAD = "/wp-json/tribe/events/v1/events"
TOEGESTANE_METHODEN = {"GET", "POST"}
VERBODEN_MODULES = {
    "urllib.request",
    "urllib3",
    "http.client",
    "http.server",
    "socket",
    "ssl",
    "requests",
    "httpx",
    "aiohttp",
    "subprocess",
    "ftplib",
    "smtplib",
    "xmlrpc",
    "asyncio",
    "importlib",
}
VERBODEN_NAMEN = {"__import__", "eval", "exec", "importlib", "vars", "globals", "locals"}
VERBODEN_TEKST = ("_method", "method-override")  # de omweg om met een GET toch te schrijven
TOEGESTANE_GETATTR = {"MIN_INTERVAL"}
POST_URL = ast.dump(ast.parse('f"{url}{SCHRIJF_PAD}"', mode="eval").body)
API_URL = ast.dump(ast.parse("config.api_url + pad", mode="eval").body)


def _argument(aanroep, plaats, naam):
    """Het argument op positie `plaats` of met trefwoord `naam`, of None."""
    if len(aanroep.args) > plaats:
        return aanroep.args[plaats]
    return next((k.value for k in aanroep.keywords if k.arg == naam), None)


def _is_vraag(knoop):
    return (isinstance(knoop, ast.Name) and knoop.id == "vraag") or (
        isinstance(knoop, ast.Attribute) and knoop.attr == "vraag"
    )


def _modules(knoop):
    """De volledige namen die een import binnenhaalt, ook als `from urllib import request`."""
    if isinstance(knoop, ast.Import):
        return [a.name for a in knoop.names]
    basis = ("." * knoop.level) + (knoop.module or "")
    return [basis] + [f"{basis}.{a.name}" for a in knoop.names]


def _boom(naam, tekst):
    try:
        return ast.parse(tekst, naam)
    except SyntaxError as fout:  # een mutant die geen Python meer is, telt als schending
        return fout


def _schendingen_van_een_module(naam, boom):
    gevonden = []
    functie_van = {}
    for functie in ast.walk(boom):
        if isinstance(functie, ast.FunctionDef):
            functie_van |= {id(k): functie.name for k in ast.walk(functie)}
    aanroepen = {id(a.func) for a in ast.walk(boom) if isinstance(a, ast.Call)}
    for knoop in ast.walk(boom):
        if isinstance(knoop, (ast.Import, ast.ImportFrom)) and naam != "verkeer.py":
            for module in _modules(knoop):
                if module.lstrip(".") in ("urllib", "http") or any(
                    module.lstrip(".") == v or module.lstrip(".").startswith(v + ".")
                    for v in VERBODEN_MODULES
                ):
                    gevonden.append(f"{naam}: import van {module}")
        if isinstance(knoop, ast.alias) and knoop.name == "vraag" and knoop.asname:
            gevonden.append(f"{naam}: vraag onder een andere naam")
        if isinstance(knoop, ast.Name) and knoop.id in VERBODEN_NAMEN:
            gevonden.append(f"{naam}: {knoop.id}")
        if _is_vraag(knoop) and id(knoop) not in aanroepen and naam != "verkeer.py":
            gevonden.append(f"{naam}: vraag zonder aanroep (een alias of doorgegeven)")
        if isinstance(knoop, ast.Call) and _is_vraag(knoop.func) and naam != "verkeer.py":
            gevonden += _schendingen_van_een_aanroep(naam, knoop, functie_van.get(id(knoop)))
    return gevonden


def _schendingen_van_een_aanroep(naam, aanroep, functie):
    methode = _argument(aanroep, 1, "methode")
    url = _argument(aanroep, 0, "url")
    if url is None:
        return [f"{naam}: vraag zonder url"]
    if naam == "__main__.py":
        if functie != "roep_api_met_antwoord" or ast.dump(url) != API_URL:
            return [f"{naam}: vraag buiten de aanroep naar de planner"]
        return (
            []
            if isinstance(methode, ast.Name) and methode.id == "methode"
            else [f"{naam}: methode"]
        )
    if methode is None:
        return []
    if not (isinstance(methode, ast.Constant) and methode.value in TOEGESTANE_METHODEN):
        return [f"{naam}: methode is geen letterlijk GET of POST"]
    if methode.value == "POST" and (naam != "concepten.py" or ast.dump(url) != POST_URL):
        return [f"{naam}: POST naar een ander pad of in een andere module"]
    return []


def _aanvullende_schendingen(naam, boom):
    """De omwegen buiten `vraag` zelf: uitpakken, reflectie, methode-override, `_`-namen, tweede deur, andere config."""
    gevonden = []
    aanroepen = {id(a.func) for a in ast.walk(boom) if isinstance(a, ast.Call)}
    for k in ast.walk(boom):
        if (
            isinstance(k, ast.Call)
            and _is_vraag(k.func)
            and (
                any(isinstance(a, ast.Starred) for a in k.args)
                or any(w.arg is None for w in k.keywords)
            )
        ):
            gevonden.append(f"{naam}: * of ** in een aanroep van vraag")
        if isinstance(k, ast.Call) and isinstance(k.func, ast.Name) and k.func.id == "getattr":
            tweede = k.args[1] if len(k.args) > 1 else None
            if not (isinstance(tweede, ast.Constant) and tweede.value in TOEGESTANE_GETATTR):
                gevonden.append(f"{naam}: getattr op iets anders dan MIN_INTERVAL")
        elif isinstance(k, ast.Name) and k.id == "getattr" and id(k) not in aanroepen:
            gevonden.append(f"{naam}: getattr doorgegeven")
        if (
            isinstance(k, ast.Constant)
            and isinstance(k.value, str)
            and any(t in k.value.lower() for t in VERBODEN_TEKST)
        ):
            gevonden.append(f"{naam}: tekst voor een methode-override")
        if naam != "verkeer.py":
            if isinstance(k, ast.ImportFrom) and (k.module or "").endswith("verkeer"):
                gevonden += [
                    f"{naam}: import van {a.name}" for a in k.names if a.name.startswith("_")
                ]
            if (
                isinstance(k, ast.Attribute)
                and k.attr.startswith("_")
                and isinstance(k.value, ast.Name)
                and k.value.id == "verkeer"
            ):
                gevonden.append(f"{naam}: verkeer.{k.attr}")
        if naam == "__main__.py":
            if (
                isinstance(k, ast.Call)
                and isinstance(k.func, ast.Name)
                and k.func.id in ("roep_api", "roep_api_met_antwoord")
            ) and not (k.args and isinstance(k.args[0], ast.Name) and k.args[0].id == "config"):
                gevonden.append(f"{naam}: {k.func.id} met een andere config")
            if (
                isinstance(k, ast.Attribute)
                and k.attr == "api_url"
                and isinstance(k.ctx, ast.Store)
            ):
                gevonden.append(f"{naam}: api_url wordt gezet")
    if naam == "__main__.py":
        namespaces = [
            k
            for k in ast.walk(boom)
            if isinstance(k, ast.Call)
            and isinstance(k.func, ast.Name)
            and k.func.id == "SimpleNamespace"
        ]
        if len(namespaces) != 1:
            gevonden.append(
                f"{naam}: {len(namespaces)} SimpleNamespace-aanroepen in plaats van één (de config)"
            )
    if naam == "verkeer.py":
        verzoeken = [
            k
            for k in ast.walk(boom)
            if isinstance(k, ast.Call)
            and isinstance(k.func, ast.Attribute)
            and k.func.attr == "Request"
        ]
        deuren = [
            (f.name, k)
            for f in ast.walk(boom)
            if isinstance(f, ast.FunctionDef)
            for k in ast.walk(f)
            if isinstance(k, ast.Call)
            and isinstance(k.func, ast.Attribute)
            and k.func.attr == "open"
            and isinstance(k.func.value, ast.Name)
            and k.func.value.id == "_OPENER"
        ]
        alle_deuren = [
            k
            for k in ast.walk(boom)
            if isinstance(k, ast.Call)
            and isinstance(k.func, ast.Attribute)
            and k.func.attr == "open"
        ]
        if len(verzoeken) != 1:
            gevonden.append(f"verkeer.py: {len(verzoeken)} Request-aanroepen in plaats van één")
        if len(alle_deuren) != 1 or [n for n, _ in deuren] != ["vraag"]:
            gevonden.append("verkeer.py: _OPENER.open staat niet precies één keer, in vraag")
    return gevonden


def _schrijf_pad_klopt(boom):
    """Staat `SCHRIJF_PAD = "<pad van The Events Calendar>"` in concepten.py?"""
    return any(
        isinstance(k, ast.Assign)
        and [t.id for t in k.targets if isinstance(t, ast.Name)] == ["SCHRIJF_PAD"]
        and isinstance(k.value, ast.Constant)
        and k.value.value == SCHRIJF_PAD
        for k in boom.body
    )


def schendingen(bronnen):
    """Alles in `bronnen` ({bestandsnaam: tekst}) dat een schrijfaanroep naar WordPress mogelijk maakt."""
    bomen = {naam: _boom(naam, tekst) for naam, tekst in bronnen.items()}
    gevonden = [f"{n}: geen Python" for n, b in bomen.items() if isinstance(b, SyntaxError)]
    bomen = {n: b for n, b in bomen.items() if not isinstance(b, SyntaxError)}
    for naam, boom in bomen.items():
        gevonden += _schendingen_van_een_module(naam, boom)
        gevonden += _aanvullende_schendingen(naam, boom)
    posts = sum(
        isinstance(k, ast.Call)
        and _is_vraag(k.func)
        and isinstance(_argument(k, 1, "methode"), ast.Constant)
        and _argument(k, 1, "methode").value == "POST"
        for boom in bomen.values()
        for k in ast.walk(boom)
    )
    if posts != 1:
        gevonden.append(f"{posts} aanroepen met POST in plaats van precies één")
    if "concepten.py" not in bomen or not _schrijf_pad_klopt(bomen["concepten.py"]):
        gevonden.append("SCHRIJF_PAD in concepten.py is niet het pad om een evenement aan te maken")
    verkeer = bomen.get("verkeer.py")
    if verkeer is None or not any(
        isinstance(k, ast.keyword)
        and k.arg == "method"
        and ast.dump(k.value) == ast.dump(ast.Name("methode", ast.Load()))
        for k in ast.walk(verkeer)
    ):
        gevonden.append("verkeer.py: het Request neemt zijn methode niet van de aanroeper")
    return gevonden


def test_de_code_van_de_container_kent_geen_schrijfaanroep_behalve_het_aanmaken_van_een_concept():
    assert {
        "concepten.py",
        "wordpress.py",
        "uitdordrecht.py",
        "rijksoverheid.py",
        "verkeer.py",
        "__main__.py",
    } <= set(BRONNEN)

    assert schendingen(BRONNEN) == []


def met(bestand, *wijzigingen, toevoegen=""):
    """De bronnen met elke (oud, nieuw) vervangen, precies één keer gevonden, en `toevoegen` achteraan `bestand`."""
    bronnen = dict(BRONNEN)
    for oud, nieuw in wijzigingen:
        assert bronnen[bestand].count(oud) == 1, (
            f"{oud!r} komt niet precies één keer voor in {bestand}"
        )
        bronnen[bestand] = bronnen[bestand].replace(oud, nieuw)
    bronnen[bestand] += toevoegen
    return bronnen


ANKER = 'f"{url}{SCHRIJF_PAD}",\n            "POST",'
LEES = 'vraag(f"{url}/wp-json/tribe/events/v1/{pad}?{query}")'
CATEGORIE = 'vraag(f"{url}/wp-json/tribe/events/v1/events?{query}")'
PLANNER = "return vraag(config.api_url + pad, methode, koppen, body)"


def functie(tekst):
    """Een functie `extra` achteraan een module, met deze regels (gescheiden door `\\n    `) als inhoud."""
    return "\n\ndef extra(url):\n    " + tekst + "\n"


def post_met(methode):
    return (ANKER, ANKER.replace('"POST"', methode))


MUTANTEN = {
    # een andere methode op de aanroep van het concept
    "PUT": met("concepten.py", post_met('"PUT"')),
    "DELETE": met("concepten.py", post_met('"DELETE"')),
    "PATCH": met("concepten.py", post_met('"PATCH"')),
    "put in kleine letters": met("concepten.py", post_met('"put"')),
    "HEAD": met("concepten.py", post_met('"HEAD"')),
    # dezelfde methode, maar via een variabele of een trefwoord
    "variabele": met(
        "concepten.py", post_met("METHODE"), ("MAX_TITEL = 120", 'MAX_TITEL = 120\nMETHODE = "PUT"')
    ),
    "variabele die POST heet": met(
        "concepten.py",
        post_met("METHODE"),
        ("MAX_TITEL = 120", 'MAX_TITEL = 120\nMETHODE = "POST"'),
    ),
    "uitdrukking": met("concepten.py", post_met('"PO" + "ST"')),
    "trefwoord": met(
        "concepten.py",
        toevoegen=functie('return vraag(url, methode="PUT")'),
    ),
    "trefwoord met een variabele": met(
        "concepten.py",
        toevoegen=functie('methode = "DELETE"\n    return vraag(url, methode=methode)'),
    ),
    "variabele voor een tweede aanroep": met(
        "concepten.py", toevoegen=functie('m = "PUT"\n    return vraag(url, m, {})')
    ),
    "positioneel met een variabele": met(
        "concepten.py", toevoegen=functie('m = "PATCH"\n    return vraag(url, m)')
    ),
    # een ander pad bij POST
    "POST naar het zoekpad": met(
        "concepten.py", (ANKER, 'f"{url}{ZOEK_PAD}",\n            "POST",')
    ),
    "POST naar een evenement": met(
        "concepten.py", (ANKER, 'f"{url}{SCHRIJF_PAD}/5",\n            "POST",')
    ),
    "POST naar een ander pad in een tekst": met(
        "concepten.py", (ANKER, 'f"{url}/wp-json/wp/v2/posts/5",\n            "POST",')
    ),
    "POST met het pad uit een variabele": met(
        "concepten.py", (ANKER, 'f"{url}{pad}",\n            "POST",')
    ),
    "SCHRIJF_PAD verwijst elders": met(
        "concepten.py",
        (
            'SCHRIJF_PAD = "/wp-json/tribe/events/v1/events"',
            'SCHRIJF_PAD = "/wp-json/wp/v2/posts/5"',
        ),
    ),
    "SCHRIJF_PAD wordt een uitdrukking": met(
        "concepten.py",
        (
            'SCHRIJF_PAD = "/wp-json/tribe/events/v1/events"',
            'SCHRIJF_PAD = "/wp-json/tribe/events/v1/" + "events/5"',
        ),
    ),
    # een tweede POST, ook naar hetzelfde pad
    "tweede POST naar hetzelfde pad": met(
        "concepten.py",
        toevoegen=functie('return vraag(f"{url}{SCHRIJF_PAD}", "POST", {})'),
    ),
    "geen POST meer": met("concepten.py", post_met('"GET"')),
    # in een andere module
    "POST bij het lezen": met("wordpress.py", (LEES, LEES[:-1] + ', "POST")')),
    "PUT bij het lezen": met("wordpress.py", (LEES, LEES[:-1] + ', "PUT")')),
    "DELETE bij Uit Dordrecht": met("uitdordrecht.py", (CATEGORIE, CATEGORIE[:-1] + ', "DELETE")')),
    "POST bij Uit Dordrecht": met("uitdordrecht.py", (CATEGORIE, CATEGORIE[:-1] + ', "POST")')),
    "variabele bij het lezen": met(
        "wordpress.py", (LEES, LEES[:-1] + ", m)"), toevoegen='\nm = "PATCH"\n'
    ),
    "POST naar het schrijfpad vanuit het lezen": met(
        "wordpress.py",
        toevoegen='\n\ndef extra(url):\n    return vraag(f"{url}{SCHRIJF_PAD}", "POST")\n',
    ),
    "PUT in de hoofdmodule": met(
        "__main__.py",
        toevoegen='\n\ndef extra(config):\n    return vraag(config.url + "/x", "PUT")\n',
    ),
    "de planner-aanroep naar WordPress": met(
        "__main__.py", (PLANNER, "return vraag(config.url + pad, methode, koppen, body)")
    ),
    "de planner-aanroep met een vaste methode": met(
        "__main__.py", (PLANNER, 'return vraag(config.api_url + pad, "PUT", koppen, body)')
    ),
    "de planner-aanroep buiten zijn functie": met(
        "__main__.py",
        toevoegen='\n\ndef extra(config, pad):\n    return vraag(config.api_url + pad, "GET")\n',
    ),
    # een alias of een omweg
    "alias": met(
        "concepten.py",
        ("import Onbereikbaar, TeGroot, vraag", "import Onbereikbaar, TeGroot, vraag as stuur"),
        toevoegen=functie('return stuur(url, "PUT")'),
    ),
    "vraag doorgegeven": met("concepten.py", toevoegen="\nstuur = vraag\n"),
    "vraag als argument": met("concepten.py", toevoegen=functie("return map(vraag, [url])")),
    "via de module": met(
        "concepten.py",
        (
            "from integratie.verkeer import Onbereikbaar",
            "from integratie import verkeer\nfrom integratie.verkeer import Onbereikbaar",
        ),
        toevoegen=functie('return verkeer.vraag(url, "DELETE")'),
    ),
    "via een relatieve import": met(
        "concepten.py",
        (
            "from integratie.verkeer import Onbereikbaar",
            "from . import verkeer\nfrom integratie.verkeer import Onbereikbaar",
        ),
        toevoegen=functie('return verkeer.vraag(url, "PUT")'),
    ),
    # een andere weg naar het netwerk
    "urllib.request": met("concepten.py", ("import html", "import html\nimport urllib.request")),
    "from urllib import request": met(
        "concepten.py", ("import html", "import html\nfrom urllib import request")
    ),
    "from urllib.request import urlopen": met(
        "wordpress.py", ("import html", "import html\nfrom urllib.request import urlopen")
    ),
    "import urllib": met("concepten.py", ("import html", "import html\nimport urllib")),
    "http.client": met("concepten.py", ("import html", "import html\nimport http.client")),
    "from http import client": met(
        "concepten.py", ("import html", "import html\nfrom http import client")
    ),
    "socket": met("concepten.py", ("import html", "import html\nimport socket")),
    "requests": met("uitdordrecht.py", ("import html", "import html\nimport requests")),
    "httpx": met("rijksoverheid.py", ("import json", "import json\nimport httpx")),
    "subprocess": met("__main__.py", ("import json", "import json\nimport subprocess")),
    "importlib": met("concepten.py", ("import html", "import html\nimport importlib")),
    "__import__": met("concepten.py", toevoegen='\nnet = __import__("urllib.request")\n'),
    "exec": met("concepten.py", toevoegen='\nexec("import socket")\n'),
    "relatieve import van een bibliotheek": met(
        "concepten.py", ("import html", "import html\nfrom .. import socket")
    ),
    # verkeer.py zelf
    "het Request met een vaste methode": met("verkeer.py", ("method=methode", 'method="PUT"')),
    "geen Python meer": met("concepten.py", toevoegen="\ndef kapot(:\n"),
}


IMPORT_VERKEER = (
    "from integratie.verkeer import Onbereikbaar",
    "from integratie import verkeer\nfrom integratie.verkeer import Onbereikbaar",
)
ONTSNAPPINGEN = {  # SEN-02 en AEG-01
    "vraag(*lijst)": met("concepten.py", toevoegen=functie('return vraag(*[url, "PUT"])')),
    "vraag(**dict)": met(
        "concepten.py", toevoegen=functie('return vraag(url, **{"methode": "PUT"})')
    ),
    "vraag(*lijst) met POST naar het schrijfpad": met(
        "concepten.py", toevoegen=functie('return vraag(*[f"{url}{SCHRIJF_PAD}", "POST"])')
    ),
    "_OPENER.open met data": met(
        "concepten.py",
        (
            "from integratie.verkeer import Onbereikbaar",
            "from integratie.verkeer import _OPENER\nfrom integratie.verkeer import Onbereikbaar",
        ),
        toevoegen=functie('return _OPENER.open(url, data=b"{}")'),
    ),
    "verkeer._OPENER": met(
        "concepten.py",
        IMPORT_VERKEER,
        toevoegen=functie('return verkeer._OPENER.open(url, data=b"{}")'),
    ),
    "getattr(verkeer, 'vraag')": met(
        "concepten.py",
        IMPORT_VERKEER,
        toevoegen=functie('return getattr(verkeer, "vraag")(url, "PUT")'),
    ),
    "getattr met een samengestelde naam": met(
        "concepten.py",
        IMPORT_VERKEER,
        toevoegen=functie('return getattr(verkeer, "vr" + "aag")(url, "PUT")'),
    ),
    "getattr doorgegeven": met("concepten.py", toevoegen="\nhaal = getattr\n"),
    "vars": met(
        "concepten.py",
        IMPORT_VERKEER,
        toevoegen=functie('return vars(verkeer)["vraag"](url, "PUT")'),
    ),
    "globals": met("concepten.py", toevoegen=functie('return globals()["vraag"](url, "PUT")')),
    "?_method=DELETE": met(
        "concepten.py",
        toevoegen=functie('return vraag(f"{url}/wp-json/wp/v2/tribe_events/5?_method=DELETE")'),
    ),
    "?_METHOD in hoofdletters": met(
        "concepten.py", toevoegen=functie('return vraag(f"{url}/x?_METHOD=DELETE")')
    ),
    "X-HTTP-Method-Override": met(
        "concepten.py",
        toevoegen=functie('return vraag(url, "GET", {"X-HTTP-Method-Override": "DELETE"})'),
    ),
    "x-http-method-override in kleine letters": met(
        "wordpress.py",
        toevoegen=functie('return vraag(url, "GET", {"x-http-method-override": "PUT"})'),
    ),
    "tweede Request in verkeer.py": met(
        "verkeer.py",
        toevoegen='\n\ndef wis(url):\n    return urllib.request.Request(url, method="DELETE")\n',
    ),
    "tweede _OPENER.open in verkeer.py": met(
        "verkeer.py", toevoegen='\n\ndef wis(url):\n    return _OPENER.open(url, data=b"{}")\n'
    ),
    "roep_api met een andere config": met(
        "__main__.py",
        toevoegen='\n\ndef extra(config):\n    return roep_api(SimpleNamespace(api_url=config.url, tokenbestand=config.tokenbestand), "DELETE", "/x", None)\n',
    ),
    "roep_api met een andere naam voor config": met(
        "__main__.py",
        toevoegen='\n\ndef extra(andere):\n    return roep_api(andere, "DELETE", "/x", None)\n',
    ),
    "api_url wordt de WordPress-url": met(
        "__main__.py", toevoegen="\n\ndef extra(config):\n    config.api_url = config.url\n"
    ),
}


@pytest.mark.parametrize("bronnen", MUTANTEN.values(), ids=MUTANTEN.keys())
def test_een_schrijfaanroep_in_elke_vorm_wordt_gevangen(bronnen):
    assert schendingen(bronnen) != []


def test_elke_mutant_is_geldige_python_behalve_de_ene_die_dat_niet_hoort_te_zijn():
    """Anders vangt de controle een mutant alleen omdat hij niet meer te lezen is."""
    onleesbaar = [
        naam
        for naam, bronnen in MUTANTEN.items()
        if any(isinstance(_boom(n, t), SyntaxError) for n, t in bronnen.items())
    ]
    assert onleesbaar == ["geen Python meer"]


def test_de_mutanten_zijn_geen_kopie_van_de_echte_code():
    assert all(bronnen != BRONNEN for bronnen in MUTANTEN.values())
    assert len(MUTANTEN) >= 40


def test_de_ontsnappingen_van_de_review_zijn_elk_een_schending():
    assert len(ONTSNAPPINGEN) >= 12
    for naam, bronnen in ONTSNAPPINGEN.items():
        assert schendingen(bronnen) != [], naam


def test_een_leesaanroep_met_trefwoord_en_een_letterlijke_get_blijft_geldig():
    bronnen = met(
        "concepten.py",
        toevoegen=functie('return vraag(url, methode="GET")')
        + functie('return vraag(url, "GET", {})').replace("extra", "nog"),
    )

    assert schendingen(bronnen) == []
