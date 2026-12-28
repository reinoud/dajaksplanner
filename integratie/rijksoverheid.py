"""De schoolvakanties van de rijksoverheid (ADR-017): regio midden en heel Nederland.

`lees` vraagt vanaf het schooljaar van vandaag elk schooljaar op tot de eerste 404 en geeft de aanroepen
voor de API terug. Het schrijft niets: een mislukte lezing laat de planner ongemoeid.
"""

import json
from datetime import datetime
from zoneinfo import ZoneInfo

from integratie.verkeer import Onbereikbaar, TeGroot, vraag

AMSTERDAM = ZoneInfo("Europe/Amsterdam")
REGIOS = ("midden", "heel Nederland")
MAX_JAREN = 10  # een bron die nooit 404 geeft, houdt de lezing niet eindeloos bezig


class Mislukt(Exception):
    """Een mislukte lezing, met een reden uit de vaste lijst van ADR-012."""

    def __init__(self, reden):
        super().__init__(reden)
        self.reden = reden


def _dag(tekst):
    """De datum in Nederland van een tijdstip in UTC: `2027-01-03T22:59:00.000Z` is 3 januari."""
    tijdstip = datetime.fromisoformat(tekst.strip())
    if tijdstip.tzinfo is None:
        raise ValueError
    return tijdstip.astimezone(AMSTERDAM).date().isoformat()


def _vakanties(data, schooljaar):
    """De vakanties van midden of heel Nederland uit het antwoord van de bron, of Mislukt."""
    try:
        inhoud = json.loads(data)["content"][0]
        if " ".join(inhoud["schoolyear"].split()) != schooljaar:
            raise ValueError  # een ander schooljaar dan gevraagd: nooit onder de verkeerde sleutel
        uit = []
        for vakantie in inhoud["vacations"]:
            for regio in vakantie["regions"]:
                if regio["region"].strip() in REGIOS:
                    naam = " ".join(vakantie["type"].split())
                    uit.append(
                        {
                            "naam": naam,
                            "van": _dag(regio["startdate"]),
                            "tot": _dag(regio["enddate"]),
                        }
                    )
                    break
        return uit
    except ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError:
        raise Mislukt("site_onleesbaar") from None


def lees(url, vandaag):
    """Geeft ([(pad, invoer voor de API)], leeg). `leeg`: een schooljaar zonder vakantie voor midden,
    of geen enkel schooljaar (ADR-017). Een storing geeft Mislukt, zonder dat er iets is doorgegeven.
    """
    begin = (
        vandaag.year if vandaag.month >= 8 else vandaag.year - 1
    )  # een schooljaar begint in augustus
    aanroepen, leeg = [], False
    for jaar in range(begin, begin + MAX_JAREN):
        schooljaar = f"{jaar}-{jaar + 1}"
        try:
            status, data = vraag(
                f"{url}/v1/infotypes/schoolholidays/schoolyear/{schooljaar}?output=json"
            )
        except Onbereikbaar:
            raise Mislukt("site_onbereikbaar") from None
        except TeGroot:
            raise Mislukt("site_onleesbaar") from None
        if status == 404:  # het einde: de rijksoverheid publiceert nog niet verder
            break
        if status >= 500:
            raise Mislukt("site_onbereikbaar")
        if status != 200:  # ook een omleiding: die volgt de container niet
            raise Mislukt("site_geweigerd")
        vakanties = _vakanties(data, schooljaar)
        if vakanties:
            aanroepen.append(
                ("/bronnen/vakanties", {"schooljaar": schooljaar, "vakanties": vakanties})
            )
        else:
            leeg = True
    return aanroepen, leeg or not aanroepen
