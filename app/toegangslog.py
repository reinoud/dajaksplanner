"""Toegangslog van Gunicorn zonder querystring en zonder codes (ADR-013, #11).

Eén regel per verzoek: adres, tijd, methode, pad, status en bytes. Het pad staat er zonder
querystring (geen zoektermen). Wat na `/uitnodiging/` of `/herstel/` komt, is een code en
wordt weggelaten; een pad met procentcodering staat er tot het eerste `%`, zodat ook
`/%2Fuitnodiging/<code>` geen code toont. De healthcheck van Docker zelf (zonder proxy, dus
zonder `X-Forwarded-For`) komt er niet in. Het adres is dat van ProxyFix, dus van de client achter Traefik.
De foutlog van Gunicorn (`gunicorn.error`) krijgt hetzelfde masker op elk pad in het bericht,
want Gunicorn logt bij een fout buiten Flask de hele URI.
"""

import logging
import re

from gunicorn import glogging

_CODEPADEN = ("/uitnodiging/", "/herstel/")


def _zonder_code(pad):
    """Maskeert de code na een van de _CODEPADEN, ook na `//` of in een absolute URI."""
    for deel in _CODEPADEN:
        if deel in pad:
            pad = pad[: pad.index(deel)] + deel + "..."
    if "%" in pad:
        pad = pad[: pad.index("%")] + "..."
    return pad


class _Masker(logging.Filter):
    def filter(self, record):
        try:
            bericht = record.getMessage()
        except Exception:  # noqa: BLE001  een verkeerde logaanroep mag de aanroeper niet laten vallen
            bericht = str(record.msg)
        record.msg = re.sub(r"/\S*", lambda m: _zonder_code(m.group().split("?", 1)[0]), bericht)
        record.args = None
        return True


_MASKER = _Masker()  # één object: addFilter voegt het bij een herstart van setup niet dubbel toe


class Toegangslog(glogging.Logger):
    def setup(self, cfg):
        super().setup(cfg)
        self.error_log.addFilter(_MASKER)

    def access(self, resp, req, environ, request_time):
        if not self.access_log_enabled:
            return
        # Ruw pad, niet PATH_INFO: gedecodeerde tekens als %0a kunnen geen eigen regel maken.
        pad = environ.get("RAW_URI", "").split("?", 1)[0]
        if pad.startswith("/health/") and "HTTP_X_FORWARDED_FOR" not in environ:
            return
        status = str(resp.status).split(None, 1)[0]
        self.access_log.info(
            '%s %s "%s %s" %s %s',
            environ.get("REMOTE_ADDR", "-"),
            self.now(),
            environ.get("REQUEST_METHOD", "-"),
            _zonder_code(pad),
            status,
            resp.sent or 0,
        )
