"""HTTP voor de integratiecontainer, met de grenzen van ADR-012: geen omleidingen, 20 seconden, 20 MB.

Een HTTP-status is geen fout: `vraag` geeft hem terug. Een fout is wat nooit een antwoord werd
(verbinding, time-out, een te groot antwoord). Geen van de fouten bevat tekst van de bron of uit de
omgeving; de aanroeper kiest zelf wat hij logt.
"""

import http.client
import signal
import urllib.error
import urllib.request

TIMEOUT = 20  # seconden, voor het hele verzoek: verbinden, koppen en body samen
MAX_ANTWOORD = 20 * 1024 * 1024
DEEL = 64 * 1024


class Onbereikbaar(Exception):
    """Geen antwoord: verbinding geweigerd of verbroken, of de tijd is om."""


class TeGroot(Exception):
    """Het antwoord is groter dan MAX_ANTWOORD."""


class _GeenOmleiding(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # urllib geeft dan de 3xx zelf als HTTPError


# Zonder ProxyHandler: de omgeving bepaalt geen route naar buiten.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _GeenOmleiding)


def _tijd_om(*_):
    raise Onbereikbaar(
        "TimeoutError"
    )  # ook als de wekker afgaat in de afhandeling van een socketfout (#187)


def vraag(url, methode="GET", koppen=None, body=None):
    """Geeft (status, bytes van het antwoord). Een 3xx, 4xx of 5xx geeft een lege body.

    De grens van TIMEOUT seconden geldt voor het hele verzoek, ook voor een bron die druppelt: een
    wekker (SIGALRM) breekt het af. De container is één thread; `vraag` hoort in de hoofdthread.
    """
    verzoek = urllib.request.Request(url, data=body, method=methode, headers=koppen or {})
    oud = signal.signal(signal.SIGALRM, _tijd_om)
    signal.setitimer(signal.ITIMER_REAL, TIMEOUT)
    try:
        with _OPENER.open(verzoek, timeout=TIMEOUT) as antwoord:
            data = bytearray()
            while len(data) <= MAX_ANTWOORD:
                deel = antwoord.read(DEEL)
                if not deel:
                    return antwoord.status, bytes(data)
                data += deel
    except urllib.error.HTTPError as fout:
        return fout.code, b""
    except (OSError, http.client.HTTPException) as fout:
        raise Onbereikbaar(type(fout).__name__) from None
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        finally:  # ook als de wekker nog net afgaat
            signal.signal(signal.SIGALRM, oud)
    raise TeGroot
