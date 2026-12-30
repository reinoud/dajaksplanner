"""Een nepbron voor de proef van de integratiecontainers in tests/proxy/draai.sh (rijksoverheid: M3-03, #91;
Uit Dordrecht: M3-05, #92; dajaks.nl: M4-03, #161).

Draait in het app-image (`python -I`), op poort 8000, en schrijft elk verzoek naar stdout. `GEDRAG`:
- `goed`: levert de eerste twee schooljaren die de container vraagt (verzonnen vakanties voor midden en heel
  Nederland), daarna 404. Op het pad van The Events Calendar verzonnen evenementen per categorie: `festival`
  twee, `dorpsfeest` één nieuw en één dat ook in `festival` staat, de andere categorieën geen. Op `search=Big Rivers
  Festival` het festival zelf en "Big Rivers presents: Proefband" (dat de container moet weglaten);
  Op de paden van The Events Calendar zonder `categories` of `search` (dajaks.nl) twee evenementen in het venster
  (over 30 en 60 dagen, het tweede met kano-tekens en HTML) en de vier keuzelijsten, met een lege categorie;
- `druppel`: antwoordt met 200 en `Content-Length: 1000000`, en stuurt daarna om de 5 seconden één byte
  (een bron die de container laat hangen als de totale tijdgrens ontbreekt);
- `omleiding`: antwoordt op het eerste verzoek (schooljaar, evenementen of dajaks.nl) met een 302 naar /elders. Het log laat zien of de container
  die omleiding volgde.
"""

import json
import os
import re
import time
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote_plus

GEDRAG = os.environ.get("GEDRAG", "goed")
GELEVERD = []  # de schooljaren die al zijn geleverd
PAD = re.compile(r"/v1/infotypes/schoolholidays/schoolyear/(\d{4})-(\d{4})\?output=json")
EVENEMENTEN = re.compile(r"/wp-json/tribe/events/v1/events\?.*\b(categories|search)=([^&]+).*")
WORDPRESS = re.compile(r"/wp-json/tribe/events/v1/(events|categories|tags|venues|organizers)\?.*")


def evenement(bron_id, titel, dag):
    """Een evenement van de hele dag `dag` (JJJJ-MM-DD), zoals The Events Calendar het geeft: `utc_*` zonder zone."""
    begin = date.fromisoformat(dag) - timedelta(
        days=1
    )  # middernacht in de zomer is 22:00 UTC de dag ervoor
    return {
        "id": bron_id,
        "title": titel,
        "utc_start_date": f"{begin} 22:00:00",
        "utc_end_date": f"{dag} 21:59:59",
    }


def wp_evenement(wp_id, titel, dagen, beschrijving=""):
    """Een evenement van dajaks.nl, `dagen` vanaf vandaag, van 10:00 tot 12:00 UTC."""
    dag = date.today() + timedelta(days=dagen)
    return evenement(wp_id, titel, str(dag)) | {
        "utc_start_date": f"{dag} 10:00:00",
        "utc_end_date": f"{dag} 12:00:00",
        "description": beschrijving,
        "url": f"https://dajaks.invalid/event/{wp_id}/",
        "all_day": False,
        "categories": [{"id": 1}],
        "tags": [],
        "venue": [],
        "organizer": [],
    }


WORDPRESS_LIJSTEN = {
    "events": [
        wp_evenement(7001, "Proeftocht", 30),
        wp_evenement(
            7002, "\U0001f6f6 \U0001f6f6 Proef &amp; tocht", 60, "<p>Een <b>proef</b></p>"
        ),
    ],
    "categories": [{"id": 1, "name": "Clubtochten"}, {"id": 2, "name": "Lege proefcategorie"}],
    "tags": [{"id": 3, "name": "Testtag"}],
    "venues": [{"id": 4, "venue": "Testlocatie"}],
    "organizers": [{"id": 5, "organizer": "Testorganisator"}],
}

CATEGORIE = {
    "festival": [
        evenement(9001, "Proeffestival &amp; markt", "2027-06-05"),
        evenement(9002, "Proefpop", "2027-07-10"),
    ],
    "dorpsfeest": [
        evenement(9002, "Proefpop", "2027-07-10"),
        evenement(9003, "Proefdorp", "2027-08-21"),
    ],
}

# Een zoekvraag geeft ook de evenementen die de titel alleen bevatten, zoals de echte site.
ZOEK = {
    "Big Rivers Festival": [
        evenement(9004, "Big Rivers Festival", "2027-07-09"),
        evenement(9005, "Big Rivers presents: Proefband", "2027-03-12"),
    ]
}


def schooljaar(jaar):
    vakantie = [
        ("Proefherfst", "midden", f"{jaar}-10-17T00:00:00.000Z", f"{jaar}-10-25T22:59:00.000Z"),
        (
            "Proefkerst",
            "heel Nederland",
            f"{jaar}-12-19T00:00:00.000Z",
            f"{jaar + 1}-01-03T22:59:00.000Z",
        ),
    ]
    return json.dumps(
        {
            "content": [
                {
                    "schoolyear": f"\n   {jaar}-{jaar + 1} \n  ",
                    "vacations": [
                        {
                            "type": f"\n   {naam} \n ",
                            "regions": [{"region": r, "startdate": s, "enddate": e}],
                        }
                        for naam, r, s, e in vakantie
                    ],
                }
            ]
        }
    ).encode()


class Verzoek(BaseHTTPRequestHandler):
    def do_GET(self):
        print("GET", self.path, flush=True)
        gevonden = (
            PAD.fullmatch(self.path)
            or EVENEMENTEN.fullmatch(self.path)
            or WORDPRESS.fullmatch(self.path)
        )
        if gevonden and GEDRAG == "druppel":
            self.send_response(200)
            self.send_header("Content-Length", "1000000")
            self.end_headers()
            try:
                while True:
                    time.sleep(5)
                    self.wfile.write(b"a")
                    self.wfile.flush()
            except OSError:  # de container gaf het op, zoals bedoeld
                return
        elif gevonden and GEDRAG == "omleiding" and not GELEVERD:
            GELEVERD.append("omleiding")
            self.send_response(302)
            self.send_header("Location", "/elders")
            self.end_headers()
        elif gevonden and gevonden.re is WORDPRESS:
            naam = gevonden[1]
            data = json.dumps(
                {naam: WORDPRESS_LIJSTEN[naam], "total": 1, "total_pages": 1}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif gevonden and gevonden.re is EVENEMENTEN:
            waarde = unquote_plus(gevonden[2])
            lijst = (ZOEK if gevonden[1] == "search" else CATEGORIE).get(waarde, [])
            data = json.dumps(
                {"events": lijst, "total": len(lijst), "total_pages": 1 if lijst else 0}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif gevonden and (gevonden[1] in GELEVERD or len(GELEVERD) < 2):
            GELEVERD.append(gevonden[1])
            data = schooljaar(int(gevonden[1]))
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("0.0.0.0", 8000), Verzoek).serve_forever()
