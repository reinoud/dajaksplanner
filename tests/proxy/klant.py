"""Client voor tests/proxy/draai.sh: draait in een container met een vast adres en roept web aan
via de losse Traefik. Elke functie is een proef en geeft exitcode 1 als een uitkomst afwijkt.

    klant.py wacht                          wacht tot Traefik de router van web kent
    klant.py pad <METHODE> <PAD> <code[,code]> <traefik|app>   een aanroep; de laag die antwoordt telt mee
    klant.py koppen <PAD>                   de beveiligingskoppen op een 200
    klant.py rem <METHODE> <PAD> <ja|nee>   25 aanroepen over één verbinding: ja is een 429 van
                                            Traefik vanaf de 21e, nee is geen enkele 429
    klant.py health                         100 aanroepen op /health/live en /health/ready
    klant.py groot                          een body van 0,9 MB gaat door, een van 1,1 MB krijgt 413
    klant.py http                           poort 80 verwijst door naar https
    klant.py api_wacht                      wacht tot Traefik de router van api kent
    klant.py ik <naam>                      GET /api/v1/ik met TOKEN: 200 met naam, rechten en verloopt_op
    klant.py api_groot                      POST op /api/v1/ik: 2,1 MB geeft 413 als JSON van de applicatie,
                                            3,5 MB een 413 van Traefik
    klant.py api_groot20                    20 keer 2,1 MB achter elkaar op /api/v1/ik: steeds 413 als JSON van de
                                            applicatie, nooit 502 van Traefik (#127)
    klant.py api_rem                        12 aanroepen met TOKEN in een seconde: 429 met Retry-After van Traefik

Omgeving: DOEL (adres:poort van Traefik), SCHEMA (https of http), DOMEIN (Host-kop), PROXY (voor
http: adres:poort van het entrypoint web), KOP (extra kop "Naam: waarde"), TOKEN (een robottoken,
meegestuurd als Authorization: Bearer).
"""

import http.client
import json
import os
import socket
import ssl
import sys
import time

DOEL, SCHEMA, DOMEIN = os.environ["DOEL"], os.environ["SCHEMA"], os.environ["DOMEIN"]
# Het standaardcertificaat van een losse Traefik is zelf ondertekend.
CONTEXT = ssl._create_unverified_context()
# Platte tekst die Traefik zelf geeft; de applicatie antwoordt met HTML of JSON.
VEILIGHEID = (
    "content-security-policy",
    "x-content-type-options",
    "referrer-policy",
    "permissions-policy",
    "strict-transport-security",
)


def verbind(doel=DOEL, schema=SCHEMA):
    host, poort = doel.split(":")
    sock = socket.create_connection((host, int(poort)), timeout=10)
    if schema == "https":
        sock = CONTEXT.wrap_socket(sock, server_hostname=DOMEIN)
    verbinding = http.client.HTTPConnection(host, int(poort), timeout=10)
    verbinding.sock = sock
    return verbinding


def aanroep(methode, pad, verbinding=None, lichaam=None, lengte=None):
    """lengte: de Content-Length in de kop, ook als de body ontbreekt (Traefik antwoordt op de kop)."""
    eigen = verbinding is None
    verbinding = verbinding or verbind()
    # skip_host: met een eigen Host-kop naast die van http.client geeft Traefik 400.
    verbinding.putrequest(methode, pad, skip_host=True)
    verbinding.putheader("Host", DOMEIN)
    verbinding.putheader("Content-Length", str(len(lichaam or b"") if lengte is None else lengte))
    if os.environ.get("KOP"):
        naam, waarde = os.environ["KOP"].split(":", 1)
        verbinding.putheader(naam.strip(), waarde.strip())
    if os.environ.get("TOKEN"):
        verbinding.putheader("Authorization", f"Bearer {os.environ['TOKEN']}")
    verbinding.endheaders(lichaam)
    antwoord = verbinding.getresponse()
    inhoud = antwoord.read()
    if eigen:
        verbinding.close()
    return antwoord, inhoud


def laag(antwoord):
    soort = antwoord.getheader("Content-Type") or ""
    return "traefik" if soort.startswith("text/plain") or not soort else "app"


def meld(ok, tekst):
    print(f"{'OK ' if ok else 'FOUT'} {tekst}")
    return ok


def wacht():
    # Traefik kent de router pas als web gezond is en het event verwerkt is; tot dan 404 van Traefik.
    # Een nieuwe Traefik luistert soms nog niet: een geweigerde verbinding telt als niet klaar.
    for _ in range(60):
        try:
            antwoord, _inhoud = aanroep("GET", "/health/live")
            if antwoord.status == 200:
                return meld(True, "web bereikbaar via Traefik")
        except ConnectionError, OSError:
            pass
        time.sleep(0.5)
    return meld(False, "web niet bereikbaar via Traefik binnen 30 s")


def pad(methode, pad_, code, verwacht):
    antwoord, _inhoud = aanroep(methode, pad_)
    ok = str(antwoord.status) in code.split(",") and laag(antwoord) == verwacht
    return meld(
        ok,
        f"{methode} {pad_}: verwacht {code} van {verwacht}, kreeg {antwoord.status} "
        f"van {laag(antwoord)}",
    )


def koppen(pad_):
    antwoord, _inhoud = aanroep("GET", pad_)
    ontbreekt = [k for k in VEILIGHEID if not antwoord.getheader(k)]
    csp = antwoord.getheader("content-security-policy") or ""
    ok = (
        not ontbreekt
        and "script-src 'self'" in csp
        and antwoord.getheader("x-content-type-options") == "nosniff"
        and antwoord.getheader("server") is None
    )
    return meld(
        ok,
        f"koppen op {pad_} ({antwoord.status}): ontbreekt {ontbreekt}, "
        f"Server-kop: {antwoord.getheader('server')}",
    )


def rem(methode, pad_, verwacht):
    """25 aanroepen over één keep-alive verbinding (een TLS-handdruk per aanroep zou de grens laten
    bijvullen). Op een verse Traefik is de burst 20: de 21e is de eerste 429. Een 429 draagt
    Retry-After en de beveiligingskoppen (de middleware kop staat vóór de rem)."""
    verbinding = verbind()
    antwoorden = [aanroep(methode, pad_, verbinding)[0] for _ in range(25)]
    verbinding.close()
    codes = [a.status for a in antwoorden]
    if verwacht == "nee":
        return meld(429 not in codes, f"{methode} {pad_}: geen rem; {sorted(set(codes))}")
    eerste = codes.index(429) if 429 in codes else None
    remmen = [a for a in antwoorden if a.status == 429]
    ok = eerste == 20 and all(
        laag(a) == "traefik"
        and a.getheader("Retry-After")
        and a.getheader("strict-transport-security")
        for a in remmen
    )
    return meld(
        ok,
        f"{methode} {pad_}: eerste 429 op aanroep {None if eerste is None else eerste + 1} "
        f"(verwacht 21); codes {sorted(set(codes))}",
    )


def health():
    verbinding = verbind()
    codes = {
        p: [aanroep("GET", p, verbinding)[0].status for _ in range(100)]
        for p in ("/health/live", "/health/ready")
    }
    verbinding.close()
    ok = all(429 not in c for c in codes.values()) and set(codes["/health/live"]) == {200}
    return meld(
        ok,
        "100 keer /health/live en /health/ready: "
        f"{ {p: sorted(set(c)) for p, c in codes.items()} }",
    )


def groot():
    # /proef-groot bestaat niet: de applicatie antwoordt 404 op wat Traefik doorlaat. Traefik weigert
    # op de Content-Length in de kop; een body van 1,1 MB sturen geeft een verbroken verbinding.
    klein, _ = aanroep("POST", "/proef-groot", lichaam=b"x" * 900_000)
    groot_, _ = aanroep("POST", "/proef-groot", lengte=1_100_000)
    ok = klein.status != 413 and groot_.status == 413 and laag(groot_) == "traefik"
    return meld(
        ok, f"0,9 MB: {klein.status} van {laag(klein)}; 1,1 MB: {groot_.status} van {laag(groot_)}"
    )


def http_():
    verbinding = verbind(os.environ["PROXY"], "http")
    antwoord, _inhoud = aanroep("GET", "/inloggen", verbinding)
    plek = antwoord.getheader("Location") or ""
    ok = antwoord.status in (301, 308) and plek == f"https://{DOMEIN}/inloggen"
    return meld(ok, f"http naar https: {antwoord.status} naar {plek}")


def api_wacht():
    # Traefik kent de router van api pas als api gezond is; tot dan 404 van Traefik. Zonder token geeft
    # de applicatie 401: dat is het teken dat de router bestaat.
    for _ in range(60):
        try:
            antwoord, _inhoud = aanroep("GET", "/api/v1/ik")
            if antwoord.status != 404:
                return meld(True, f"api bereikbaar via intern ({antwoord.status} zonder token)")
        except ConnectionError, OSError:
            pass
        time.sleep(0.5)
    return meld(False, "api niet bereikbaar via intern binnen 30 s")


def ik(naam):
    antwoord, inhoud = aanroep("GET", "/api/v1/ik")
    try:
        gegevens = json.loads(inhoud)
    except ValueError:
        gegevens = {}
    ok = (
        antwoord.status == 200
        and laag(antwoord) == "app"
        and gegevens.get("token") == naam
        and gegevens.get("rechten") == ["site:importeren"]
        and bool(gegevens.get("verloopt_op"))
        and antwoord.getheader("X-Content-Type-Options") == "nosniff"
    )
    return meld(
        ok, f"GET /api/v1/ik: {antwoord.status} van {laag(antwoord)}, velden {sorted(gegevens)}"
    )


def api_groot():
    # De applicatie weigert vanaf 2 MB (2 MiB) met JSON; Traefik vanaf 3 MB (3 MiB) op de Content-Length.
    middel, inhoud = aanroep("POST", "/api/v1/ik", lichaam=b"x" * 2_100_000)
    groot_, _ = aanroep("POST", "/api/v1/ik", lengte=3_500_000)
    # Chunked, zonder Content-Length: Traefik buffert en zet de lengte, dus de app weigert ook hier.
    verbinding = verbind()
    kop = {"Host": DOMEIN, "Authorization": f"Bearer {os.environ['TOKEN']}"}
    stukken = (b"x" * 100_000 for _ in range(25))
    verbinding.request("POST", "/api/v1/ik", body=stukken, headers=kop, encode_chunked=True)
    chunked = verbinding.getresponse()
    chunked_inhoud = chunked.read()
    verbinding.close()
    ok = (
        chunked.status == 413
        and laag(chunked) == "app"
        and json.loads(chunked_inhoud) == {"fout": "Request Entity Too Large"}
        and middel.status == 413
        and laag(middel) == "app"
        and json.loads(inhoud) == {"fout": "Request Entity Too Large"}
        and groot_.status == 413
        and laag(groot_) == "traefik"
    )
    return meld(
        ok,
        f"2,1 MB: {middel.status} van {laag(middel)}; 3,5 MB: {groot_.status} van {laag(groot_)}; "
        f"2,5 MB chunked: {chunked.status} van {laag(chunked)}",
    )


def api_groot20():
    # Zonder dat api de body leegleest, brak de verbinding soms af en gaf Traefik 502 (#127): 8 pogingen gaven 2 keer 502.
    # Een pauze van 1,2 s per aanroep houdt de tokenrem (60 per minuut, burst 10) vol, zodat een 429 de uitkomst niet vertroebelt.
    antwoorden = []
    for _ in range(20):
        antwoorden.append(aanroep("POST", "/api/v1/ik", lichaam=b"x" * 2_100_000)[0])
        time.sleep(1.2)
    codes = [a.status for a in antwoorden]
    ok = codes == [413] * 20 and all(laag(a) == "app" for a in antwoorden)
    return meld(
        ok, f"20 keer 2,1 MB: {sorted(set(codes))}, {sum(c == 413 for c in codes)} keer 413"
    )


def api_rem():
    """12 aanroepen over één verbinding op een verse Traefik: burst 10, dus de 11e of 12e is een 429."""
    verbinding = verbind()
    antwoorden = [aanroep("GET", "/api/v1/ik", verbinding)[0] for _ in range(12)]
    verbinding.close()
    codes = [a.status for a in antwoorden]
    remmen = [a for a in antwoorden if a.status == 429]
    ok = (
        codes[:10] == [200] * 10
        and bool(remmen)
        and all(laag(a) == "traefik" and a.getheader("Retry-After") for a in remmen)
    )
    return meld(ok, f"12 aanroepen in een seconde: {codes}")


if __name__ == "__main__":
    proeven = {
        "wacht": wacht,
        "pad": pad,
        "koppen": koppen,
        "rem": rem,
        "health": health,
        "groot": groot,
        "http": http_,
        "api_wacht": api_wacht,
        "ik": ik,
        "api_groot": api_groot,
        "api_groot20": api_groot20,
        "api_rem": api_rem,
    }
    sys.exit(0 if proeven[sys.argv[1]](*sys.argv[2:]) else 1)
