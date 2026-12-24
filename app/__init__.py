"""De Dajaks jaarplanner: één Flask-applicatie voor de containers web en worker."""

import logging
import sys

from flask import Flask, abort, request
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from app.beheer import bp as beheer_bp
from app.cli import gebruiker
from app.config import ConfigFout, laad
from app.gebruikers import bp as gebruikers
from app.inloggen import bp as inloggen
from app.models import db
from app.planning import bp as planning
from app.profiel import bp as profiel
from app.taken import groep
from app.vaste_activiteiten import bp as vaste_activiteiten
from app.vaste_gegevens import bp as vaste_gegevens
from app.web import web


def create_app():
    try:
        instellingen = laad()
    except ConfigFout as fout:
        # Eén duidelijke regel in plaats van een traceback; de container stopt.
        sys.exit(f"Configuratiefout: {fout}")
    logging.basicConfig(level=instellingen["LOG_NIVEAU"])
    app = Flask(__name__)
    app.config.update(instellingen)
    db.init_app(app)
    app.cli.add_command(groep)
    if instellingen["DIENST"] == "web":
        # Traefik is de enige vertrouwde proxy en overschrijft X-Forwarded-For (ADR-013); zonder
        # x_proto is het schema http en weigert Flask-WTF een https-Referer.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=instellingen["PROXY_HOPS"], x_proto=1)
        CSRFProtect(app)

        @app.before_request
        def gecodeerd_pad_weigeren():
            # Traefik kiest de router op het gecodeerde pad (%2F blijft staan), Werkzeug decodeert het.
            # Geen route heeft procentcodering nodig; zo omzeilt niemand de rem op inloggen (ADR-013).
            # shortcut: RAW_URI zet alleen Gunicorn (en de tests); een andere server laat alles door,
            # de applicatie draait alleen achter Gunicorn.
            if "%" in request.environ.get("RAW_URI", "").split("?", 1)[0]:
                abort(400)

        app.register_blueprint(inloggen)
        app.register_blueprint(gebruikers)
        app.register_blueprint(profiel)
        app.register_blueprint(web)
        app.register_blueprint(beheer_bp)
        app.register_blueprint(vaste_gegevens)
        app.register_blueprint(vaste_activiteiten)
        app.register_blueprint(planning)
        app.cli.add_command(gebruiker)
    return app
