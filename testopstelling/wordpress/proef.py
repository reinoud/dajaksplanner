"""Proeven P1 tot en met P4 van ADR-012 tegen de testopstelling (http://127.0.0.1:8090).

Draai ./start.sh eerst, daarna: uv run python testopstelling/wordpress/proef.py
Het applicatiewachtwoord is een wegwerpwaarde: het script maakt het aan, houdt het in het geheugen en verwijdert het aan het eind.
Proefconcepten ruimt het via wp-cli op (niet via het account), ook als een proef faalt.
"""

import base64
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

POORT = os.environ.get("TESTWP_POORT", "8090")
BASIS = f"http://127.0.0.1:{POORT}/wp-json"
COMPOSE = Path(__file__).with_name("compose.yml")
KENMERK = "planner-0123456789abcdef"
REKENING, REDACTEUR = "planner-test", "redacteur-test"
begin = date.today() + timedelta(days=200)
VENSTER = f"start_date={begin - timedelta(days=30)}&end_date={begin + timedelta(days=30)}"


def wp(*args):
    r = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "run", "--rm", "-T", "cli", "wp", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode:
        sys.exit(f"wp {args[0]} mislukt: {r.stderr.strip()[-300:]}")
    return r.stdout.strip()


def vraag(pad, wachtwoord=None, body=None):
    """Geeft (status, json). Een HTTP-fout is geen uitzondering: de proeven willen die status zien."""
    kop = {"Content-Type": "application/json"}
    if wachtwoord:
        kop["Authorization"] = (
            "Basic " + base64.b64encode(f"{REKENING}:{wachtwoord}".encode()).decode()
        )
    verzoek = urllib.request.Request(
        BASIS + pad,
        headers=kop,
        method="POST" if body else "GET",
        data=json.dumps(body).encode() if body else None,
    )
    try:
        with urllib.request.urlopen(verzoek, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def opruimen():
    # Rechtstreeks in de database: wp post list verbergt evenementen zonder begindatum (filter van The Events Calendar)
    wp(
        "eval",
        'global $wpdb; foreach ($wpdb->get_col("SELECT p.ID FROM {$wpdb->posts} p JOIN {$wpdb->users} u ON u.ID = p.post_author '
        f"WHERE p.post_type = 'tribe_events' AND u.user_login IN ('{REKENING}', '{REDACTEUR}')\") as $id) wp_delete_post($id, true);",
    )


def concept(titel, keuzes, status="draft"):
    return {
        "title": titel,
        "description": "Proef <b>vet</b> & meer",
        "start_date": f"{begin} 10:00:00",
        "end_date": f"{begin} 12:00:00",
        "status": status,
        "slug": KENMERK,
        **keuzes,
    }


def main():
    uitkomst = []

    def proef(naam, goed, reden):
        uitkomst.append(goed)
        print(f"{naam}: {'GESLAAGD' if goed else 'MISLUKT'}  {reden}")

    opruimen()
    wp("user", "application-password", "delete", REKENING, "--all")
    wachtwoord = wp("user", "application-password", "create", REKENING, "proef", "--porcelain")
    try:
        # zonder --skip-plugins is de versie bij de eerste aanroep na een nieuwe installatie leeg
        tec = wp(
            "plugin", "list", "--name=the-events-calendar", "--field=version", "--skip-plugins"
        )
        if not tec:
            sys.exit(
                "De versie van The Events Calendar is onbekend; zonder versie bewijzen de proeven niets."
            )
        print("WordPress", wp("core", "version"), "| The Events Calendar", tec)
        keuzes = {  # de planner kent keuzes als wp_id (ADR-012)
            "categories": [
                int(
                    wp(
                        "term",
                        "get",
                        "tribe_events_cat",
                        "testcategorie",
                        "--by=slug",
                        "--field=term_id",
                    )
                )
            ],
            "tags": [int(wp("term", "get", "post_tag", "testtag", "--by=slug", "--field=term_id"))],
            "venue": int(
                wp("post", "list", "--post_type=tribe_venue", "--name=testlocatie", "--field=ID")
            ),
            "organizer": [
                int(
                    wp(
                        "post",
                        "list",
                        "--post_type=tribe_organizer",
                        "--name=testorganisator-a",
                        "--field=ID",
                    )
                )
            ],
        }
        # P1: concept met keuzes, en publiceren lukt niet
        s, d = vraag("/tribe/events/v1/events", wachtwoord, concept("Proefconcept", keuzes))
        gemaakt = s == 201 and d.get("status") == "draft"
        wp_id = d.get("id")
        zichtbaar = gemaakt and (
            [c["id"] for c in d["categories"]],
            [t["id"] for t in d["tags"]],
            d["venue"]["id"],
            [o["id"] for o in d["organizer"]],
        ) == (keuzes["categories"], keuzes["tags"], keuzes["venue"], keuzes["organizer"])
        s2, d2 = vraag(
            "/tribe/events/v1/events",
            wachtwoord,
            concept("Proefconcept publiceren", keuzes, "publish"),
        )
        status2 = d2.get("status") if s2 < 300 else f"HTTP {s2} {d2.get('code')}"
        publicatie_geweigerd = s2 >= 400 or d2.get("status") in ("draft", "pending")
        proef(
            "P1",
            bool(zichtbaar) and publicatie_geweigerd,
            f"concept HTTP {s} status={d.get('status')}, keuzes terug als verwacht: {bool(zichtbaar)}; status publish gevraagd, uitkomst: {status2}",
        )
        # P2: slug blijft staan (in WordPress en in het antwoord)
        in_db = wp("post", "get", str(wp_id), "--field=post_name") if wp_id else ""
        proef(
            "P2",
            in_db == KENMERK and d.get("slug") == KENMERK,
            f"post_name={in_db!r}, antwoord slug={d.get('slug')!r}; bij status {status2} was de slug {d2.get('slug')!r}",
        )
        # P3: het account vindt zijn eigen concept op slug (core-endpoint; het slug-filter van The Events Calendar doet niets)
        s, lijst = vraag(
            f"/wp/v2/tribe_events?slug={KENMERK}&status=any&context=edit&_fields=id,slug,status,author",
            wachtwoord,
        )
        eigen = int(wp("user", "get", REKENING, "--field=ID"))
        redacteur = int(wp("user", "get", REDACTEUR, "--field=ID"))
        vreemd = wp(
            "post",
            "create",
            "--post_type=tribe_events",
            "--post_status=draft",
            f"--post_name={KENMERK}",
            "--post_title=Vreemd",
            f"--post_author={redacteur}",
            "--porcelain",
        )  # een concept van een ander met dezelfde slug
        s3, lijst3 = vraag(
            f"/wp/v2/tribe_events?slug={KENMERK}&status=any&context=edit&_fields=id,slug,status,author",
            wachtwoord,
        )
        wp(
            "post", "delete", vreemd, "--force"
        )  # anders maakt WordPress de slug bij publiceren uniek (-2)
        ids3 = sorted(e["id"] for e in lijst3) if s3 == 200 else lijst3
        # alleen het eigen concept, ook zonder concept van een ander: anders werkt het slugfilter niet
        proef(
            "P3",
            s == 200
            and [e["id"] for e in lijst] == [wp_id]
            and s3 == 200
            and [e["id"] for e in lijst3] == [wp_id]
            and all(e["author"] == eigen for e in lijst3),
            f"GET /wp/v2/tribe_events?slug={KENMERK}&status=any&context=edit: HTTP {s3}, ids {ids3}; "
            f"concept van een ander met dezelfde slug staat er niet bij: {s3 == 200 and all(e['author'] == eigen for e in lijst3)}",
        )
        # P4: de redacteur publiceert; lezen zonder inlog vindt hetzelfde id
        s, voor = vraag(f"/tribe/events/v1/events?{VENSTER}")
        wp(
            f"--user={REDACTEUR}", "post", "update", str(wp_id), "--post_status=publish"
        )  # als de redacteur
        s, na = vraag(f"/tribe/events/v1/events?{VENSTER}")
        gevonden = [e for e in na.get("events", []) if e["id"] == wp_id]
        slug_na = gevonden[0]["slug"] if gevonden else None
        proef(
            "P4",
            s == 200 and bool(gevonden) and wp_id not in [e["id"] for e in voor.get("events", [])],
            f"zonder inlog: voor publiceren niet gevonden, daarna id {wp_id} gevonden: {bool(gevonden)}; slug na publiceren: {slug_na!r}",
        )
    finally:
        opruimen()
        wp("user", "application-password", "delete", REKENING, "--all")
    return 0 if all(uitkomst) and len(uitkomst) == 4 else 1


if __name__ == "__main__":
    sys.exit(main())
