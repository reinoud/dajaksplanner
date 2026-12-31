"""Proeven van M4-07 (#165) tegen de testopstelling: de integratiecontainer maakt concepten (ADR-012, Concepten).

Draai ./start.sh eerst, daarna: uv run python testopstelling/wordpress/proef_concepten.py

De echte code van de container (`integratie.__main__.maak_concepten`) draait tegen de lokale WordPress met het account
`planner-test` (Medewerker). De planner is een nepserver in dit script: hij geeft opdrachten en schrijft de resultaten
op, want de routes van M4-06 bestaan nog niet op main. Een kleine doorgeefserver tussen container en WordPress laat
een antwoord verloren gaan (proef C3) en schrijft op wat WordPress antwoordde.

C1: een open opdracht wordt een concept met slug, kano-tekens en keuzes; C2: een les heeft "les 2 van 4" in de titel;
C3: na een time-out vindt de volgende ronde het concept op slug en maakt geen tweede; C4: een 4xx van WordPress is
`mislukt` en de ronde stopt; C5: een hele dag zonder keuzes; C6: een fout wachtwoord meldt niets.

Het applicatiewachtwoord is een wegwerpwaarde. De container leest het uit een bestand: dat staat in een tijdelijke map
(mode 0700) die aan het eind verdwijnt. Het komt niet in de uitvoer. De proefconcepten ruimt het script met wp-cli op.
"""

import json
import logging
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))  # de root van de repository, voor `integratie`

import proef

from integratie import __main__ as hoofd
from integratie import verkeer, wordpress

KANO = wordpress.KANO
TIMEOUT = 3  # seconden, in plaats van 20, zodat proef C3 snel gaat


class Doorgeef(ThreadingHTTPServer):
    """Een doorgeefserver naar WordPress: schrijft elk verzoek en antwoord op, en kan een antwoord op een POST kwijtraken."""

    daemon_threads = True

    def __init__(self, doel):
        self.doel, self.gezien, self.verlies_post = doel, [], False
        super().__init__(("127.0.0.1", 0), _Doorgeef)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_port}"


class _Doorgeef(BaseHTTPRequestHandler):
    def _doe(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        koppen = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection")}
        verzoek = urllib.request.Request(
            self.server.doel + self.path, data=body or None, method=self.command, headers=koppen
        )
        try:
            with urllib.request.urlopen(verzoek, timeout=30) as r:
                status, data, antwoordkoppen = r.status, r.read(), r.headers
        except urllib.error.HTTPError as fout:
            status, data, antwoordkoppen = fout.code, fout.read(), fout.headers
        self.server.gezien.append((self.command, self.path.split("?")[0], status))
        if self.command == "POST" and self.server.verlies_post:
            time.sleep(
                TIMEOUT + 3
            )  # WordPress heeft het concept gemaakt; de container krijgt niets meer
        try:
            self.send_response(status)
            self.send_header("Content-Type", antwoordkoppen.get("Content-Type", "application/json"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except OSError:  # de container gaf het op, zoals bedoeld
            pass

    do_GET = do_POST = _doe

    def log_message(self, *args):
        pass


class Planner(ThreadingHTTPServer):
    """De nepplanner: geeft `opdrachten` op `GET /site/concepten` en schrijft de resultaten op."""

    daemon_threads = True

    def __init__(self):
        self.opdrachten, self.resultaten = [], []
        super().__init__(("127.0.0.1", 0), _Planner)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_port}/api/v1"


class _Planner(BaseHTTPRequestHandler):
    def _doe(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.command == "GET" and self.path == "/api/v1/site/concepten":
            data = json.dumps(self.server.opdrachten).encode()
        else:
            data = b"{}"
            self.server.resultaten.append((int(self.path.split("/")[-2]), json.loads(body)))
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = _doe

    def log_message(self, *args):
        pass


def opdracht(id, kenmerk, **velden):
    return {
        "id": id,
        "kenmerk": kenmerk,
        "titel": "Proefles & uitleg",
        "niveau": 2,
        "beschrijving": "Een <b>proef</b>\nTweede regel",
        "start": f"{proef.begin}T10:00",
        "eind": f"{proef.begin}T12:30",
        "hele_dag": False,
        "categorieen": [],
        "tags": [],
        "locatie": None,
        "organisator": None,
    } | velden


def post(wp_id):
    """Het concept zoals de database het bewaart: titel, slug, status."""
    return json.loads(
        proef.wp(
            "post",
            "get",
            str(wp_id),
            "--fields=post_title,post_name,post_status,post_content",
            "--format=json",
        )
    )


def aantal(slug):
    return int(
        proef.wp(
            "eval",
            f"global $wpdb; echo $wpdb->get_var(\"SELECT COUNT(*) FROM {{$wpdb->posts}} WHERE post_type = 'tribe_events' AND post_name = '{slug}'\");",
        )
    )


def main():
    uitkomst = []

    def bewijs(naam, goed, reden):
        uitkomst.append(goed)
        print(f"{naam}: {'GESLAAGD' if goed else 'MISLUKT'}  {reden}")

    proef.opruimen()
    proef.wp("user", "application-password", "delete", proef.REKENING, "--all")
    wachtwoord = proef.wp(
        "user", "application-password", "create", proef.REKENING, "proef-concepten", "--porcelain"
    )
    log = []
    handler = logging.Handler()
    handler.emit = lambda r: log.append(r.getMessage())
    logging.getLogger("integratie").addHandler(handler)
    logging.getLogger("integratie").setLevel(logging.DEBUG)
    verkeer.TIMEOUT = TIMEOUT
    planner, site = Planner(), None
    with tempfile.TemporaryDirectory() as map_:
        map_ = Path(map_)
        map_.chmod(0o700)
        (map_ / "token").write_text("djp_proef-niet-echt\n")
        (map_ / "wachtwoord").write_text(wachtwoord + "\n")
        try:
            site = Doorgeef(f"http://127.0.0.1:{proef.POORT}")
            for server in (planner, site):
                threading.Thread(
                    target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
                ).start()
            config = hoofd.instellingen(
                {
                    "BRON": "wordpress",
                    "BRON_URL": site.url,
                    "API_URL": planner.url,
                    "API_TOKEN_FILE": str(map_ / "token"),
                    "WP_GEBRUIKER": proef.REKENING,
                    "WP_APP_WACHTWOORD_FILE": str(map_ / "wachtwoord"),
                }
            )

            def ronde(opdrachten):
                planner.opdrachten, planner.resultaten, site.gezien = opdrachten, [], []
                hoofd.maak_concepten(config)
                return list(planner.resultaten), list(site.gezien)

            # De keuzes van de testopstelling, als wp_id (zoals de planner ze bewaart)
            term = lambda taxonomie, slug: int(
                proef.wp("term", "get", taxonomie, slug, "--by=slug", "--field=term_id")
            )
            post_id = lambda soort, naam: int(
                proef.wp("post", "list", f"--post_type={soort}", f"--name={naam}", "--field=ID")
            )
            keuzes = {
                "categorieen": [term("tribe_events_cat", "testcategorie")],
                "tags": [term("post_tag", "testtag")],
                "locatie": post_id("tribe_venue", "testlocatie"),
                "organisator": post_id("tribe_organizer", "testorganisator-a"),
            }
            print(
                "WordPress",
                proef.wp("core", "version"),
                "| The Events Calendar",
                proef.wp(
                    "plugin",
                    "list",
                    "--name=the-events-calendar",
                    "--field=version",
                    "--skip-plugins",
                ),
            )

            # C1: slug, kano-tekens, keuzes als getallen, status draft
            k1 = "0123456789abcdef"
            resultaten, gezien = ronde([opdracht(1, k1, **keuzes)])
            wp_id = resultaten[0][1].get("wp_id") if resultaten else None
            rij = post(wp_id) if wp_id else {}
            s, antwoord = proef.vraag(f"/tribe/events/v1/events/{wp_id}", wachtwoord)
            terug = (
                (
                    [c["id"] for c in antwoord["categories"]],
                    [t["id"] for t in antwoord["tags"]],
                    antwoord["venue"]["id"],
                    [o["id"] for o in antwoord["organizer"]],
                )
                if s == 200
                else None
            )
            bewijs(
                "C1",
                [r[0] for r in resultaten] == [1]
                and resultaten[0][1]["uitkomst"] == "gelukt"
                and rij.get("post_status") == "draft"
                and rij.get("post_name") == f"planner-{k1}"
                and rij.get("post_title") == f"{KANO} {KANO} Proefles &amp; uitleg"
                and terug
                == (
                    keuzes["categorieen"],
                    keuzes["tags"],
                    keuzes["locatie"],
                    [keuzes["organisator"]],
                )
                and [(m, p) for m, p, _ in gezien]
                == [
                    ("GET", "/wp-json/wp/v2/tribe_events"),
                    ("POST", "/wp-json/tribe/events/v1/events"),
                ],
                f"resultaat {resultaten[0][1]['uitkomst'] if resultaten else None}, status {rij.get('post_status')}, slug {rij.get('post_name')}, "
                f"titel {rij.get('post_title')!r}, keuzes terug als verstuurd: {terug == (keuzes['categorieen'], keuzes['tags'], keuzes['locatie'], [keuzes['organisator']])}, "
                f"aanroepen naar WordPress: {[f'{m} {p} {s}' for m, p, s in gezien]}",
            )

            # C2: een les heeft "les 2 van 4" in de titel; de container zet alleen de kano-tekens ervoor
            k2 = "fedcba9876543210"
            resultaten, _ = ronde([opdracht(2, k2, titel="Proefcursus, les 2 van 4", niveau=1)])
            wp_id2 = resultaten[0][1].get("wp_id") if resultaten else None
            titel = post(wp_id2).get("post_title") if wp_id2 else None
            bewijs(
                "C2",
                titel == f"{KANO} Proefcursus, les 2 van 4" and wp_id2 != wp_id,
                f"titel in WordPress {titel!r}, eigen concept (id verschilt van C1): {wp_id2 != wp_id}",
            )

            # C3: het antwoord op de POST gaat verloren; de volgende ronde vindt het concept op slug
            k3 = "00112233445566ff"
            site.verlies_post = True
            resultaten, gezien = ronde([opdracht(3, k3, titel="Proef time-out")])
            site.verlies_post = False
            na_timeout = (resultaten, aantal(f"planner-{k3}"), [f"{m} {s}" for m, _, s in gezien])
            resultaten, gezien = ronde([opdracht(3, k3, titel="Proef time-out")])
            wp_id3 = resultaten[0][1].get("wp_id") if resultaten else None
            bewijs(
                "C3",
                na_timeout[0] == []
                and na_timeout[1] == 1
                and wp_id3 is not None
                and aantal(f"planner-{k3}") == 1
                and [m for m, _, _ in gezien] == ["GET"]
                and resultaten[0][1]["uitkomst"] == "gelukt",
                f"na de time-out: niets gemeld, {na_timeout[1]} concept met die slug, aanroepen {na_timeout[2]}; "
                f"volgende ronde: {resultaten[0][1] if resultaten else None} met {[f'{m} {s}' for m, _, s in gezien]}; "
                f"concepten met die slug daarna: {aantal(f'planner-{k3}')}",
            )

            # C4: een 4xx van WordPress is mislukt en de ronde stopt (een locatie die niet bestaat)
            k4, k4b = "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb"
            resultaten, gezien = ronde([opdracht(4, k4, locatie=999999), opdracht(5, k4b)])
            bewijs(
                "C4",
                len(resultaten) == 1
                and resultaten[0][0] == 4
                and resultaten[0][1]["uitkomst"] == "mislukt"
                and aantal(f"planner-{k4}") == 0
                and aantal(f"planner-{k4b}") == 0,
                f"resultaat {resultaten}, antwoorden van WordPress {[f'{m} {s}' for m, _, s in gezien]}; opdracht 5 niet aangeraakt: {aantal(f'planner-{k4b}') == 0}",
            )

            # C5: een hele dag zonder keuzes (lege lijsten, geen locatie en organisator)
            k5 = "5555555555555555"
            resultaten, gezien = ronde(
                [
                    opdracht(
                        6,
                        k5,
                        hele_dag=True,
                        start=f"{proef.begin}T00:00",
                        eind=f"{proef.begin}T23:59",
                        niveau=0,
                        titel="Proef hele dag",
                    )
                ]
            )
            wp_id5 = resultaten[0][1].get("wp_id") if resultaten else None
            rij = post(wp_id5) if wp_id5 else {}
            s, antwoord = (
                proef.vraag(f"/tribe/events/v1/events/{wp_id5}", wachtwoord) if wp_id5 else (0, {})
            )
            bewijs(
                "C5",
                bool(wp_id5)
                and rij.get("post_title") == "Proef hele dag"
                and antwoord.get("all_day") is True,
                f"resultaat {resultaten[0][1]['uitkomst'] if resultaten else None}, titel {rij.get('post_title')!r}, all_day {antwoord.get('all_day')}",
            )

            # C6: een fout wachtwoord geeft een 401 op het zoeken: niets melden, niets maken
            (map_ / "wachtwoord").write_text("fout wacht woord niet echt\n")
            resultaten, gezien = ronde([opdracht(7, "9999999999999999")])
            (map_ / "wachtwoord").write_text(wachtwoord + "\n")
            bewijs(
                "C6",
                resultaten == [] and [(m, s) for m, _, s in gezien] == [("GET", 401)],
                f"aanroepen {[f'{m} {s}' for m, _, s in gezien]}, gemeld {resultaten}",
            )

            tekst = "\n".join(log)
            bewijs(
                "log",
                wachtwoord not in tekst and "Basic" not in tekst,
                f"{len(log)} logregels, zonder wachtwoord en inlogkop",
            )
        finally:
            for server in (planner, site):
                if server:
                    server.shutdown()
                    server.server_close()
            proef.opruimen()
            proef.wp("user", "application-password", "delete", proef.REKENING, "--all")
    return 0 if all(uitkomst) and len(uitkomst) == 7 else 1


if __name__ == "__main__":
    sys.exit(main())
