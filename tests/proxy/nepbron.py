"""Een nepbron voor de proef van de integratiecontainer rijksoverheid in tests/proxy/draai.sh (M3-03, #91).

Draait in het app-image (`python -I`), op poort 8000, en schrijft elk verzoek naar stdout. `GEDRAG`:
- `goed`: levert de eerste twee schooljaren die de container vraagt (verzonnen vakanties voor midden en heel
  Nederland), daarna 404;
- `druppel`: antwoordt met 200 en `Content-Length: 1000000`, en stuurt daarna om de 5 seconden één byte
  (een bron die de container laat hangen als de totale tijdgrens ontbreekt);
- `omleiding`: antwoordt op het eerste verzoek met een 302 naar /elders. Het log laat zien of de container
  die omleiding volgde.
"""

import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

GEDRAG = os.environ.get("GEDRAG", "goed")
GELEVERD = []  # de schooljaren die al zijn geleverd
PAD = re.compile(r"/v1/infotypes/schoolholidays/schoolyear/(\d{4})-(\d{4})\?output=json")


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
        gevonden = PAD.fullmatch(self.path)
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
