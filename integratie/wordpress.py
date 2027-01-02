"""De evenementen en keuzelijsten van dajaks.nl (ADR-012): The Events Calendar, zonder inlog.

`lees` vraagt de gepubliceerde evenementen op van 1 januari van het vorige jaar tot 18 maanden vooruit, plus de
categorieën, tags, locaties en organisatoren (ook de lege), pagina voor pagina. Het geeft één aanroep voor de API
terug, `PUT /site/activiteiten`. Het schrijft niets en logt geen tekst van de site. Een storing, een omleiding of een
bron die groter is dan de grens geeft Mislukt: nooit een halve lijst. Geen evenementen in het venster is `site_leeg`
en dan gaat er niets door. Eén evenement dat niet om te zetten is, gaat mee met wat er wel is; de API telt het als ongeldig.
"""

import html
import json
import re
from datetime import date, datetime
from html.parser import HTMLParser
from urllib.parse import urlencode

from integratie.rijksoverheid import AMSTERDAM, Mislukt
from integratie.uitdordrecht import MAX_NAAM, PER_PAGINA, VOORUIT
from integratie.verkeer import Onbereikbaar, TeGroot, vraag

MAX_ACTIVITEITEN = 2000  # gelijk aan de API (ADR-012, Grens van de lezing)
MAX_BESCHRIJVING = 2000
MAX_KEUZES = 1000  # per keuzelijst, de grens van de API
# bytes voor alle pagina's van één lezing samen (ADR-012, Grens van de lezing)
MAX_LEZING = 32 * 1024 * 1024
MAX_LINK = 500
MAX_PAGINAS = (
    MAX_ACTIVITEITEN // PER_PAGINA + 2
)  # genoeg om de grens te zien overschreden, niet eindeloos
KANO = "\U0001f6f6"
NIVEAU = re.compile(rf"(?:{KANO}\s*)+")
BLOK = {"p", "br", "li", "div", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "blockquote"}
KEUZELIJSTEN = (  # (naam in de invoer van de API, pad bij de site, veld met de naam)
    ("categorieen", "categories", "name"),
    ("tags", "tags", "name"),
    ("locaties", "venues", "venue"),
    ("organisatoren", "organizers", "organizer"),
)


def venster(vandaag):
    """(van, tot): 1 januari van het vorige jaar tot 18 maanden vooruit, beide als datum."""
    return date(vandaag.year - 1, 1, 1), vandaag + VOORUIT


def _korten(tekst, grens):
    return tekst if len(tekst) <= grens else tekst[: grens - 1] + "\u2026"


def _afdrukbaar(tekst):
    """Zonder tekens die de API als niet-afdrukbaar weigert (zoals ZWJ in een emoji of `&shy;`); witruimte blijft."""
    return "".join(teken for teken in tekst if teken.isprintable() or teken.isspace())


def _titel(tekst):
    """De titel als platte tekst met enkele spaties, hooguit MAX_NAAM tekens (ingekort met `…`)."""
    return _korten(" ".join(_afdrukbaar(html.unescape(tekst)).split()), MAX_NAAM)


class _Tekst(HTMLParser):
    """Haalt de tags uit HTML; een blokelement geeft een regeleinde."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.delen = []

    def handle_starttag(self, tag, attrs):
        if tag in BLOK:
            self.delen.append("\n")

    def handle_endtag(self, tag):
        self.handle_starttag(tag, ())

    def handle_data(self, data):
        self.delen.append(data)


def _beschrijving(tekst):
    """De beschrijving als platte tekst: zonder tags, HTML gedecodeerd, per regel enkele spaties, hooguit MAX_BESCHRIJVING."""
    ontleder = _Tekst()
    ontleder.feed(tekst)
    ontleder.close()
    regels = (" ".join(regel.split()) for regel in _afdrukbaar("".join(ontleder.delen)).split("\n"))
    return _korten("\n".join(regel for regel in regels if regel), MAX_BESCHRIJVING)


def _tijd(tekst):
    """`JJJJ-MM-DDTHH:MM` in Amsterdam van een tijdstip in UTC zonder zone (`utc_start_date`)."""
    return datetime.fromisoformat(tekst + "+00:00").astimezone(AMSTERDAM).strftime("%Y-%m-%dT%H:%M")


def _id(waarde):
    """Een geheel getal vanaf 1 (geen bool), of ValueError."""
    if type(waarde) is not int or waarde < 1:
        raise ValueError
    return waarde


def _eerste_id(waarde):
    """Het id van een locatie of organisator: `[]` of niets is `None`, een object of een lijst met objecten geeft het eerste id."""
    if isinstance(waarde, list):
        waarde = waarde[0] if waarde else None
    return None if waarde is None else _id(waarde["id"])


def _titel_en_niveau(tekst):
    """(titel, niveau): de kano-tekens vooraan (met spaties ertussen) gaan uit de titel en tellen als niveau, hooguit 3."""
    tekst = " ".join(_afdrukbaar(html.unescape(tekst)).split())
    voorloop = NIVEAU.match(tekst)
    titel = _korten(tekst[voorloop.end() :] if voorloop else tekst, MAX_NAAM).strip()
    if not titel:
        raise ValueError
    return titel, min(voorloop[0].count(KANO), 3) if voorloop else 0


def _bool(waarde):
    if type(waarde) is not bool:
        raise ValueError
    return waarde


VELDEN = {  # veld van de API: hoe het uit een evenement van de site komt
    "wp_id": lambda e: _id(e["id"]),
    "titel": lambda e: _titel_en_niveau(e["title"])[0],
    "niveau": lambda e: _titel_en_niveau(e["title"])[1],
    "start": lambda e: _tijd(e["utc_start_date"]),
    "eind": lambda e: _tijd(e["utc_end_date"]),
    "hele_dag": lambda e: _bool(e["all_day"]),
    "beschrijving": lambda e: _beschrijving(e["description"]),
    "locatie": lambda e: _eerste_id(e["venue"]),
    "organisator": lambda e: _eerste_id(e["organizer"]),
    "categorieen": lambda e: [_id(c["id"]) for c in e["categories"]],
    "tags": lambda e: [_id(t["id"]) for t in e["tags"]],
    "link": lambda e: _link(e["url"]),
}


def _activiteit(evenement):
    """De activiteit voor de API. Een veld dat niet om te zetten is, ontbreekt; de API telt haar dan als ongeldig."""
    uit = {}
    for naam, maak in VELDEN.items():
        try:
            uit[naam] = maak(evenement)
        except KeyError, ValueError, TypeError, IndexError, AttributeError, OverflowError:
            pass
    return uit


def _link(url):
    """De url als hij met `https://` begint en niet te lang is, anders `None` (ook `http://`, `javascript:` en `data:`)."""
    if type(url) is not str:
        raise ValueError
    # `isprintable`: een losse surrogaat laat zich niet als UTF-8 schrijven; de API weigert hem toch al
    return (
        url if url.startswith("https://") and len(url) <= MAX_LINK and url.isprintable() else None
    )


def _buiten(evenement, van, tot):
    """Een evenement dat niet in het venster valt, ook al gaf de site het (de API vergelijkt alleen binnen het venster)."""
    try:
        begin = datetime.fromisoformat(evenement["utc_start_date"] + "+00:00").astimezone(AMSTERDAM)
        eind = datetime.fromisoformat(evenement["utc_end_date"] + "+00:00").astimezone(AMSTERDAM)
    except KeyError, ValueError, TypeError, OverflowError:
        return False  # niet te beoordelen: het gaat mee en de API telt het als ongeldig
    return begin.date() > tot or eind.date() < van


class _Begroting:
    """Het aantal bytes dat een lezing nog mag ophalen."""

    def __init__(self, bytes_):
        self.over = bytes_

    def gebruik(self, bytes_):
        self.over -= bytes_
        if self.over < 0:
            raise Mislukt("site_onleesbaar")


def _pagina(url, pad, zoek, nummer, begroting):
    """Eén antwoord van de site als dict, of Mislukt met de reden."""
    query = urlencode({**zoek, "per_page": PER_PAGINA, "page": nummer})
    try:
        status, data = vraag(f"{url}/wp-json/tribe/events/v1/{pad}?{query}")
    except Onbereikbaar:
        raise Mislukt("site_onbereikbaar") from None
    except TeGroot:
        raise Mislukt("site_onleesbaar") from None
    if status in (401, 403):
        raise Mislukt("site_geweigerd")
    if status >= 500:
        raise Mislukt("site_onbereikbaar")
    if status != 200:  # ook een omleiding: die volgt de container niet
        raise Mislukt("site_onleesbaar")
    # vóór het omzetten: een dict van JSON is vele malen groter dan de bytes
    begroting.gebruik(len(data))
    try:
        inhoud = json.loads(data)
        if type(inhoud["total_pages"]) is not int:
            raise TypeError
    except ValueError, KeyError, TypeError, RecursionError:
        raise Mislukt("site_onleesbaar") from None
    return inhoud


def _lees_alles(url, pad, zoek, grens, begroting):
    """Alle items onder de sleutel `pad`, pagina voor pagina. Meer dan `grens` items of MAX_PAGINAS pagina's: Mislukt.

    De grens geldt per pagina, zodat een site die blijft leveren het geheugen niet vult; `begroting` telt de bytes van alle
    pagina's van de lezing samen.
    """
    uit = []
    for nummer in range(1, MAX_PAGINAS + 1):
        inhoud = _pagina(url, pad, zoek, nummer, begroting)
        lijst = inhoud.get(pad)
        if not isinstance(lijst, list):
            raise Mislukt("site_onleesbaar")
        uit += lijst
        if len(uit) > grens:
            raise Mislukt("site_onleesbaar")
        if nummer >= inhoud["total_pages"]:
            return uit
    raise Mislukt("site_onleesbaar")  # de site blijft een volgende pagina melden


def _keuzelijst(items, veld):
    """[{wp_id, naam}] uit de items van de site. Een item zonder naam is niet te kiezen en vervalt; een dubbel id telt één keer."""
    uit = {}
    try:
        for item in items:
            naam = _titel(item[veld])
            if naam:  # `_titel` haalt de niet-afdrukbare tekens er al uit
                uit.setdefault(_id(item["id"]), naam)
    except KeyError, ValueError, TypeError, AttributeError:
        raise Mislukt("site_onleesbaar") from None
    return [{"wp_id": wp_id, "naam": naam} for wp_id, naam in uit.items()]


def lees(url, vandaag):
    """Geeft ([("/site/activiteiten", invoer voor de API)], leeg). `leeg` is True zonder evenementen in het venster.

    Een storing geeft Mislukt, zonder dat er iets is doorgegeven.
    """
    van, tot = venster(vandaag)
    zoek = {"start_date": van.isoformat(), "end_date": tot.isoformat()}
    begroting = _Begroting(MAX_LEZING)
    evenementen = _lees_alles(url, "events", zoek, MAX_ACTIVITEITEN, begroting)
    keuzelijsten = {
        naam: _keuzelijst(_lees_alles(url, pad, {"hide_empty": 0}, MAX_KEUZES, begroting), veld)
        for naam, pad, veld in KEUZELIJSTEN
    }
    activiteiten = [_activiteit(e) for e in evenementen if not _buiten(e, van, tot)]
    if not activiteiten:
        return [], True
    invoer = {
        "van": van.isoformat(),
        "tot": tot.isoformat(),
        "activiteiten": activiteiten,
        "keuzelijsten": keuzelijsten,
    }
    return [("/site/activiteiten", invoer)], False
