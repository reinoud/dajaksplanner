"""Concepten klaarzetten in WordPress (ADR-012, Concepten, en Contract van de concepten; M4-07).

`controleer` toetst een opdracht van de planner aan het contract. `verwerk` doet stap 1 (zoeken op slug) en stap 2
(één `POST` met `status: draft`) en geeft terug wat de planner te horen krijgt:

- `("gelukt", wp_id)`, `("mislukt", reden)` of `("onzeker", reden)`;
- `None`: niets melden, de opdracht blijft open en de ronde stopt.

Een opdracht krijgt hooguit `MAX_POGINGEN` `POST`'s, wat de site ook antwoordt: de teller loopt vlak vóór elke `POST`.
Is de grens bereikt en vindt stap 1 niets, dan wordt het `("onzeker", "site_onleesbaar")` en volgt geen `POST` meer;
faalt stap 1, dan wordt er niets gemeld. De teller gaat weg als de planner het resultaat met 200 aannam of de opdracht niet meer open staat.

Dit is de enige code van de container die in WordPress schrijft: één `POST` naar `SCHRIJF_PAD`. `tests/test_integratie_concepten.py`
bewaakt dat. Niets uit een antwoord van WordPress gaat in een log; de aanroeper logt alleen het `id` van de opdracht.
"""

import html
import json
import re
import unicodedata
from datetime import datetime
from urllib.parse import urlencode

from integratie.verkeer import Onbereikbaar, TeGroot, vraag
from integratie.wordpress import KANO, MAX_BESCHRIJVING, MAX_KEUZES

MAX_OPDRACHTEN = 100  # gelijk aan de API (ADR-012, Contract van de concepten)
MAX_TITEL = 120
MAX_ID = 2**63 - 1  # de grootste waarde die de planner bewaart
SCHRIJF_PAD = "/wp-json/tribe/events/v1/events"
ZOEK_PAD = "/wp-json/wp/v2/tribe_events"  # het slugfilter van The Events Calendar doet niets (P3)
KENMERK = re.compile(r"[0-9a-f]{16}")
TIJD = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", re.ASCII)
MAX_POGINGEN = 3  # `POST`'s per opdracht, daarna `onzeker` (besluit #206)
# shortcut: de teller staat in het geheugen en begint na een herstart opnieuw (hooguit 3 extra concepten); opwaarderen
# naar de planner als dat vaker gebeurt dan een enkele keer.
POGINGEN = {}  # id van de opdracht -> aantal `POST`'s; `maak_concepten` haalt ids weg na een 200-melding of als ze niet meer open staan
ONBEKEND = object()  # stap 1 gaf geen bruikbaar antwoord: niets melden


def _geheel(waarde, laag=1, hoog=MAX_ID):
    if type(waarde) is not int or not laag <= waarde <= hoog:
        raise ValueError
    return waarde


def _tekst(waarde, laag, hoog):
    if type(waarde) is not str or not laag <= len(waarde) <= hoog:
        raise ValueError
    return waarde


def _titel(waarde):
    """1 tot MAX_TITEL tekens, allemaal afdrukbaar: de API weigert een stuurteken, en een regeleinde hoort niet in een titel."""
    if not _tekst(waarde, 1, MAX_TITEL).isprintable():
        raise ValueError
    return waarde


def _beschrijving(waarde):
    """0 tot MAX_BESCHRIJVING tekens zonder stuurtekens, behalve het regeleinde `\\n`."""
    if any(
        unicodedata.category(t) == "Cc" and t != "\n" for t in _tekst(waarde, 0, MAX_BESCHRIJVING)
    ):
        raise ValueError
    return waarde


def _tijd(waarde):
    if type(waarde) is not str or not TIJD.fullmatch(waarde):
        raise ValueError
    datetime.strptime(waarde, "%Y-%m-%dT%H:%M")  # ValueError bij 31 februari of 25:00
    return waarde


def _kenmerk(waarde):
    if type(waarde) is not str or not KENMERK.fullmatch(waarde):
        raise ValueError
    return waarde


def _bool(waarde):
    if type(waarde) is not bool:
        raise ValueError
    return waarde


def _ids(waarde):
    if type(waarde) is not list or len(waarde) > MAX_KEUZES:
        raise ValueError
    return [_geheel(w) for w in waarde]


def _of_null(waarde):
    return None if waarde is None else _geheel(waarde)


def controleer(opdracht):
    """De opdracht als hij het contract haalt, anders ValueError. Een veld dat het contract niet kent, doet niet mee."""
    try:
        return {
            "id": _geheel(opdracht["id"]),
            "kenmerk": _kenmerk(opdracht["kenmerk"]),
            "titel": _titel(opdracht["titel"]),
            "niveau": _geheel(opdracht["niveau"], 0, 3),
            "beschrijving": _beschrijving(opdracht["beschrijving"]),
            "start": _tijd(opdracht["start"]),
            "eind": _tijd(opdracht["eind"]),
            "hele_dag": _bool(opdracht["hele_dag"]),
            "categorieen": _ids(opdracht["categorieen"]),
            "tags": _ids(opdracht["tags"]),
            "locatie": _of_null(opdracht["locatie"]),
            "organisator": _of_null(opdracht["organisator"]),
        }
    except KeyError, TypeError:  # een veld ontbreekt, of de opdracht is geen object
        raise ValueError from None


def _codeer(tekst):
    """HTML-gecodeerd; `[` ook, anders voert WordPress een shortcode uit (#207). `html.unescape` geeft de tekst terug."""
    return html.escape(tekst, quote=False).replace("[", "&#91;")


def _body(opdracht):
    """De body voor het nieuwe concept: titel en omschrijving HTML-gecodeerd, keuzes als gehele getallen (M4-01, P1)."""
    titel = _codeer(opdracht["titel"])
    if opdracht["niveau"]:
        titel = " ".join([KANO] * opdracht["niveau"]) + " " + titel
    body = {
        "title": titel,
        "description": _codeer(opdracht["beschrijving"]),
        "status": "draft",
        "slug": f"planner-{opdracht['kenmerk']}",
        "start_date": opdracht["start"].replace("T", " ") + ":00",
        "end_date": opdracht["eind"].replace("T", " ") + ":00",
        "all_day": opdracht["hele_dag"],
        "categories": opdracht["categorieen"],
        "tags": opdracht["tags"],
    }
    if opdracht["locatie"] is not None:
        body["venue"] = opdracht["locatie"]
    if opdracht["organisator"] is not None:
        body["organizer"] = [opdracht["organisator"]]
    return json.dumps(body).encode()


def _id(data):
    """Het id uit een antwoord van WordPress (een object met `id`), of None."""
    try:
        return _geheel(json.loads(data)["id"])
    except ValueError, KeyError, TypeError, RecursionError:
        return None


def _zoek(url, koppen, kenmerk):
    """Stap 1. ("gelukt", wp_id), ("onzeker", reden), None (niet gevonden: stap 2) of ONBEKEND (niets melden)."""
    slug = f"planner-{kenmerk}"
    zoek = urlencode({"slug": slug, "status": "any", "context": "edit", "_fields": "id,slug"})
    try:
        status, data = vraag(f"{url}{ZOEK_PAD}?{zoek}", "GET", koppen)
        lijst = json.loads(data) if status == 200 else None
    except Onbereikbaar, TeGroot, ValueError, RecursionError:
        return ONBEKEND
    if type(lijst) is not list:
        return ONBEKEND
    if not lijst:
        return None
    if len(lijst) > 1:
        return "onzeker", "site_onleesbaar"
    try:
        # een filter dat niets doet, zou het verkeerde concept koppelen
        if lijst[0].get("slug") != slug:
            return "onzeker", "site_onleesbaar"
        return "gelukt", _geheel(lijst[0]["id"])
    except KeyError, TypeError, ValueError, AttributeError:
        return ONBEKEND


def _nog_open(opdracht):
    """De opdracht heeft na een `POST` geen definitief antwoord: `onzeker` bij de grens, anders `None` (volgende ronde)."""
    return ("onzeker", "site_onleesbaar") if POGINGEN[opdracht["id"]] >= MAX_POGINGEN else None


def verwerk(url, autorisatie, opdracht):
    """Stap 1 en 2 voor één geldige opdracht (uit `controleer`); zie de module voor wat het teruggeeft."""
    koppen = {"Authorization": autorisatie}
    gevonden = _zoek(url, koppen, opdracht["kenmerk"])
    if gevonden is ONBEKEND:
        return None
    if gevonden:
        return gevonden
    if POGINGEN.get(opdracht["id"], 0) >= MAX_POGINGEN:  # de grens is bereikt: geen nieuwe `POST`
        return "onzeker", "site_onleesbaar"
    POGINGEN[opdracht["id"]] = (
        POGINGEN.get(opdracht["id"], 0) + 1
    )  # vlak vóór de aanroep, ook bij een fout
    try:
        status, data = vraag(
            f"{url}{SCHRIJF_PAD}",
            "POST",
            {**koppen, "Content-Type": "application/json"},
            _body(opdracht),
        )
    except TeGroot:
        return "onzeker", "site_onleesbaar"
    except Onbereikbaar:
        return _nog_open(opdracht)
    if 200 <= status < 300:
        wp_id = _id(data)
        return ("gelukt", wp_id) if wp_id else ("onzeker", "site_onleesbaar")
    if status in (401, 403):
        return "mislukt", "site_geweigerd"
    if status in (408, 429):  # tijdelijk: de volgende ronde zoekt eerst op slug (besluit F3)
        return _nog_open(opdracht)
    if 300 <= status < 500:
        return "mislukt", "site_onleesbaar"
    return _nog_open(opdracht)
