"""De API `/api/v1` voor de integratiecontainers (ADR-005, ADR-012, ADR-013), in de container `api`.

De container bereikt alleen Traefik via het entrypoint `intern`; Traefik zet de kop `X-Planner-Proxy`.
Elke aanroep gaat in deze volgorde (ADR-005): kop `X-Planner-Proxy` (anders 404, behalve op `/health/`),
grootte (413), token, recht. Er is geen sessie en geen rol van een account: de API staat buiten
`app/rollen.py` en `web` kent deze routes niet. Het contract staat in `openapi.yaml`.
"""

import hmac
from functools import wraps

from flask import Blueprint, abort, g, request
from sqlalchemy import update
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app.domein import accounts, log, tokens
from app.models import Robottoken, db

MAX_BODY = 2 * 1024 * 1024  # 2 MB; Traefik buffert tot 3 MB (ADR-013)
# Zoveel van een te grote body lezen we leeg voor het 413 vertrekt; Traefik laat niet meer dan 3 MB door.
LEEGLEZEN = 3 * 1024 * 1024
GEEN_PROXYKOP = frozenset({"health.live", "health.ready"})

bp = Blueprint("api", __name__, url_prefix="/api/v1")
# Een naam met een spatie is geen geldige tokennaam, dus dit botst nooit met een echt token.
ONBEKEND = log.Actor("token", None, "onbekend token")


def registreer(app):
    """Zet de API op in de app van de container `api`: koppen, foutantwoorden en de blueprint."""
    # Traefik is de enige vertrouwde proxy en zet het clientadres in X-Forwarded-For (ADR-013).
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=app.config["PROXY_HOPS"])
    # Een body zonder Content-Length (chunked; Gunicorn zet wsgi.input_terminated) kapt Werkzeug 3.1 hiermee stil
    # af op 2 MiB: `request.get_data()` geeft dan een afgekapte body zonder fout. Lees een body dus met
    # `lees_body()`, dat 413 geeft zodra zo'n body de grens haalt.
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY

    @app.before_request
    def alleen_traefik():
        # Het geheim eerst: wie de kop niet heeft, ziet alleen een 404, ook bij een te grote body.
        if request.endpoint in GEEN_PROXYKOP:
            return
        gegeven = request.headers.get("X-Planner-Proxy", "").encode()
        if not hmac.compare_digest(gegeven, app.config["API_PROXY_GEHEIM"].encode()):
            abort(404)
        # Flask leest een body pas als een route hem vraagt, dus de kop beslist hier.
        # shortcut: een body zonder Content-Length (chunked) telt hier niet, want de lengte is niet bekend. `lees_body()`
        # vangt hem in de route; een route die de body op een andere manier leest, ziet een afgekapte body. Traefik
        # buffert elke body en zet naar verwachting de lengte (niet in tests/proxy getoetst).
        if request.content_length is not None and request.content_length > MAX_BODY:
            te_groot()

    @app.after_request
    def niet_bewaren(antwoord):
        antwoord.headers["Cache-Control"] = "no-store"
        return antwoord

    @app.errorhandler(HTTPException)
    def als_json(fout):
        koppen = {k: v for k, v in fout.get_headers() if k != "Content-Type"}
        if fout.code == 401:
            koppen["WWW-Authenticate"] = "Bearer"
        return {"fout": fout.name}, fout.code, koppen

    app.register_blueprint(bp)


def te_groot():
    """413, nadat de rest van de body (hooguit LEEGLEZEN) is gelezen.

    Antwoordt en sluit `api` voordat Traefik de body kwijt is, dan ziet Traefik een afgebroken verbinding
    en geeft 502 in plaats van 413 (#127). De grens voorkomt dat een client die `api:8000` rechtstreeks
    aanspreekt de worker laat lezen zonder einde;
    in tijd begrenst alleen de timeout van gunicorn (AEG-14).
    """
    over = LEEGLEZEN
    while over > 0 and (stuk := request.environ["wsgi.input"].read(min(65536, over))):
        over -= len(stuk)
    abort(413)


def lees_body():
    """De body van het verzoek als bytes, of 413 als hij groter is dan MAX_BODY.

    Met een Content-Length begrenst `registreer` hem al. Zonder (chunked) kapt Werkzeug hem stil af op MAX_BODY; een
    body die de grens haalt, is dan te groot of precies even groot, en dat is niet te onderscheiden: 413.
    """
    data = request.get_data()
    if request.content_length is None and len(data) >= MAX_BODY:
        te_groot()
    return data


def token_vereist(recht=None):
    """Decorator: een geldig robottoken, met `recht` als het endpoint er een vraagt (ADR-005).

    `recht` mag ook een functie van de padargumenten zijn die het recht geeft (of None: elk geldig token), voor
    een route als `/bronnen/<bron>/lezen-mislukt` waar het recht bij de bron hoort.

    Een weigering geeft 401 (onbekend, verlopen, ingetrokken of een adres buiten de whitelist) of 403
    (het recht ontbreekt), zonder de reden, en een logregel `api.geweigerd`. Een geldig token zet
    `laatst_gebruikt_op` en komt in `g.token`; een geslaagde aanroep geeft geen logregel.
    """

    def decorator(functie):
        @wraps(functie)
        def binnen(*args, **kwargs):
            kop = request.headers.get("Authorization", "")
            waarde = kop[7:] if kop[:7].lower() == "bearer " else ""
            nu = accounts.nu()
            token, reden = tokens.controleer(
                waarde, request.remote_addr, recht(**kwargs) if callable(recht) else recht, nu
            )
            if reden:
                actor = log.Actor("token", token.id, token.naam) if token else ONBEKEND
                log.schrijf(
                    actor, "api.geweigerd", [f"token:{token.id}"] if token else [], {"reden": reden}
                )
                db.session.commit()
                abort(403 if reden == "recht" else 401)
            db.session.execute(
                update(Robottoken).where(Robottoken.id == token.id).values(laatst_gebruikt_op=nu)
            )
            db.session.commit()
            g.token = token
            return functie(*args, **kwargs)

        return binnen

    return decorator


@bp.get("/ik")
@token_vereist()
def ik():
    """Wie roept aan: de naam van het token, zijn rechten en wanneer het verloopt."""
    token = g.token
    return {
        "token": token.naam,
        "rechten": token.rechten,
        "verloopt_op": token.verloopt_op.isoformat(),
    }


# De routes van de kalenderbronnen horen bij deze blueprint; onderaan, want ze importeren `bp` en `token_vereist`.
from app.api import bronnen, site  # noqa: F401
