"""De Dajaks jaarplanner: één Flask-applicatie voor de containers web, api en worker."""

import logging
import sys

from flask import Flask, abort, request
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from app import api
from app.beheer import bp as beheer_bp
from app.cli import concepten_cli, gebruiker, token
from app.cli import planning as planning_cli
from app.concepten import bp as concepten
from app.config import ConfigFout, laad
from app.gebruikers import bp as gebruikers
from app.inloggen import bp as inloggen
from app.models import db
from app.planning import bp as planning
from app.profiel import bp as profiel
from app.robottokens import bp as robottokens
from app.taken import groep
from app.toegangslog import _MASKER
from app.vaste_activiteiten import bp as vaste_activiteiten
from app.vaste_gegevens import bp as vaste_gegevens
from app.web import health, web


def create_app():
    try:
        instellingen = laad()
    except ConfigFout as fout:
        # Eén duidelijke regel in plaats van een traceback; de container stopt.
        sys.exit(f"Configuratiefout: {fout}")
    logging.basicConfig(level=instellingen["LOG_NIVEAU"])
    # Alleen web serveert bestanden uit app/static; de API en de worker niet.
    app = Flask(__name__, static_folder="static" if instellingen["DIENST"] == "web" else None)
    app.config.update(instellingen)
    db.init_app(app)
    app.cli.add_command(groep)
    if instellingen["DIENST"] == "web":
        # Traefik is de enige vertrouwde proxy en overschrijft X-Forwarded-For (ADR-013). Met het schema
        # https uit X-Forwarded-Proto controleert Flask-WTF ook de Referer; PROXY_HOPS=0 vertrouwt geen kop.
        hops = instellingen["PROXY_HOPS"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=min(hops, 1))
        CSRFProtect(app)
        # Flask logt bij een 500 het pad; ook daar geen code of querystring (ADR-013).
        app.logger.addFilter(_MASKER)

        @app.before_request
        def gecodeerd_pad_weigeren():
            # Traefik kiest de router op het gecodeerde pad (%2F blijft staan), Werkzeug decodeert het.
            # Geen route heeft procentcodering of `//` nodig; zo omzeilt niemand de rem op inloggen (ADR-013).
            # shortcut: RAW_URI zet alleen Gunicorn (en de tests); een andere server laat alles door,
            # de applicatie draait alleen achter Gunicorn.
            pad = request.environ.get("RAW_URI", "").split("?", 1)[0]
            if "%" in pad or "//" in pad:
                abort(400)

        app.register_blueprint(health)
        app.register_blueprint(inloggen)
        app.register_blueprint(gebruikers)
        app.register_blueprint(profiel)
        app.register_blueprint(web)
        app.register_blueprint(beheer_bp)
        app.register_blueprint(vaste_gegevens)
        app.register_blueprint(vaste_activiteiten)
        app.register_blueprint(planning)
        app.register_blueprint(robottokens)
        app.register_blueprint(concepten)
        app.cli.add_command(gebruiker)
        app.cli.add_command(token)
        app.cli.add_command(planning_cli)
        app.cli.add_command(concepten_cli)
    elif instellingen["DIENST"] == "api":
        app.register_blueprint(health)
        api.registreer(app)
    return app
