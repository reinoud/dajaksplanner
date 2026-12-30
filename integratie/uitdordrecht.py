"""De evenementen van Uit Dordrecht (ADR-017): The Events Calendar, zonder account, per categorie en per titel.

`lees` vraagt elke categorie op van vandaag tot 18 maanden vooruit, pagina voor pagina, en geeft de aanroepen
voor de API terug, en zoekt elke titel uit BRON_TITELS. Een evenement dat twee keer binnenkomt, gaat één keer mee. Het schrijft niets: een mislukte
lezing laat de planner ongemoeid. Een categorie zonder evenementen is geen storing, ook niet als alle
categorieën leeg zijn: dan gaat er één aanroep met een lege lijst, een geslaagde lezing met nul aantallen.
"""

import html
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from integratie.rijksoverheid import AMSTERDAM, Mislukt
from integratie.verkeer import Onbereikbaar, TeGroot, vraag

CATEGORIEEN = "festival,braderie-en-jaarmarkt,dorpsfeest"  # standaard van BRON_CATEGORIEEN
TITELS = "Big Rivers Festival"  # standaard van BRON_TITELS
MIN_INTERVAL = 10080  # minuten: hooguit één lezing per week, en na een start eerst een week wachten
VOORUIT = timedelta(days=18 * 31)  # ten minste 18 maanden
PER_PAGINA = 50  # het maximum van The Events Calendar
MAX_PAGINAS = 20  # per categorie of titel; een bron die steeds een volgende pagina meldt, houdt de lezing niet bezig
MAX_EVENEMENTEN = 1000  # per aanroep naar de planner (ADR-017)
MAX_NAAM = (
    100  # de kolom in de planner; een langere naam korten we in, zodat het evenement niet wegvalt
)


def _dag(tekst):
    """De datum in Nederland van een tijdstip in UTC: `2027-06-04 22:00:00` is 5 juni."""
    tijdstip = datetime.fromisoformat(tekst)
    if tijdstip.tzinfo is None:  # de velden `utc_*` van The Events Calendar hebben geen zone
        tijdstip = tijdstip.replace(tzinfo=UTC)
    return tijdstip.astimezone(AMSTERDAM).date().isoformat()


def _naam(titel):
    """De titel als platte tekst met enkele spaties, hooguit MAX_NAAM tekens (ingekort met `…`)."""
    naam = " ".join(html.unescape(titel).split())
    return naam if len(naam) <= MAX_NAAM else naam[: MAX_NAAM - 1] + "\u2026"


def _pagina(data):
    """(evenementen als dicts voor de API, aantal pagina's) uit één antwoord, of Mislukt."""
    try:
        inhoud = json.loads(data)
        paginas, evenementen = inhoud["total_pages"], inhoud["events"]
        if type(paginas) is not int or not isinstance(evenementen, list):
            raise TypeError
        uit = []
        for evenement in evenementen:
            bron_id = evenement["id"]
            if type(bron_id) is not int:  # ook geen bool
                raise TypeError
            uit.append(
                {
                    "bron_id": bron_id,
                    "naam": _naam(evenement["title"]),
                    "van": _dag(evenement["utc_start_date"]),
                    "tot": _dag(evenement["utc_end_date"]),
                }
            )
        return uit, paginas
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
        RecursionError,
        OverflowError,  # een datum aan de rand van het bereik, zoals 9999-12-31 23:30 UTC
    ):
        raise Mislukt("site_onleesbaar") from None


def _lees_alles(url, vandaag, zoek):
    """Alle evenementen van één zoekvraag (`categories` of `search`), pagina voor pagina, of Mislukt."""
    for nummer in range(1, MAX_PAGINAS + 1):
        query = urlencode(
            {
                **zoek,
                "start_date": vandaag.isoformat(),
                "end_date": (vandaag + VOORUIT).isoformat(),
                "per_page": PER_PAGINA,
                "page": nummer,
            }
        )
        try:
            status, data = vraag(f"{url}/wp-json/tribe/events/v1/events?{query}")
        except Onbereikbaar:
            raise Mislukt("site_onbereikbaar") from None
        except TeGroot:
            raise Mislukt("site_onleesbaar") from None
        if status >= 500:
            raise Mislukt("site_onbereikbaar")
        if status != 200:  # ook een omleiding: die volgt de container niet
            raise Mislukt("site_geweigerd")
        gelezen, paginas = _pagina(data)
        yield from gelezen
        if nummer >= paginas:
            return


def lees(url, vandaag, categorieen, titels=()):
    """Geeft ([(pad, invoer voor de API)], False) voor een lijst van slugs en een lijst van titels.

    Een titel wordt gezocht (`search`) en telt alleen bij een gelijke titel (platte tekst, enkele spaties, zonder verschil in hoofdletters): zo blijft
    "Big Rivers presents: ..." buiten "Big Rivers Festival". `leeg` is altijd False (ADR-017).
    Een storing geeft Mislukt, zonder dat er iets is doorgegeven.
    """
    evenementen = {}  # per bron_id: de eerste vondst wint
    for categorie in categorieen:
        for evenement in _lees_alles(url, vandaag, {"categories": categorie}):
            evenementen.setdefault(evenement["bron_id"], evenement)
    for titel in titels:
        gezocht = _naam(
            titel
        ).casefold()  # `naam` van een evenement is al platte tekst: niet nog eens omzetten
        for evenement in _lees_alles(url, vandaag, {"search": titel}):
            if evenement["naam"].casefold() == gezocht:
                evenementen.setdefault(evenement["bron_id"], evenement)
    lijst = list(evenementen.values())
    # Zonder evenementen één aanroep met een lege lijst: een geslaagde lezing met nul aantallen.
    aanroepen = [
        ("/bronnen/evenementen", {"evenementen": lijst[i : i + MAX_EVENEMENTEN]})
        for i in range(0, max(len(lijst), 1), MAX_EVENEMENTEN)
    ]
    return aanroepen, False
