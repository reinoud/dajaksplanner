"""De Dajaks jaarplanner: één Flask-applicatie voor de containers web en worker."""

import logging
import sys

from flask import Flask

from app.config import ConfigFout, laad
from app.models import db
from app.taken import groep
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
        app.register_blueprint(web)
    return app
