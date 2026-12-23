"""Inloggen, uitloggen en de uitnodigingspagina (ADR-001), en de poort voor de rest van de site.

Zonder inlog zijn alleen deze routes, de health-endpoints en de statische bestanden open; elke
andere route stuurt door naar /inloggen. De rol staat nooit in de cookie (ADR-015): de cookie bevat
het account-id, de sessieversie en het tijdstip van de inlog. Na het laden van het account volgt de
rolcontrole (`app/rollen.py`).
"""

import segno
from flask import (
    Blueprint,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFError

from app import rollen
from app.domein import accounts

bp = Blueprint("inloggen", __name__)

SESSIE_GELDIG = 12 * 3600  # seconden (ADR-001)
# Deze endpoints laden geen account: ze mogen werken zonder sessie en zonder database.
ZONDER_SESSIE = frozenset({"static", "web.live", "web.ready"})
OPEN = frozenset({"inloggen.inloggen", "inloggen.uitnodiging"})

MISLUKT = (
    "Inloggen is mislukt. Controleer je naam, wachtwoord en code. "
    "Na vijf fouten is inloggen 15 minuten geblokkeerd."
)


def _sessie_gebruiker():
    """Het account van de lopende sessie, of None als die ontbreekt, verlopen of ingetrokken is."""
    gid, versie, sinds = session.get("gid"), session.get("sv"), session.get("t")
    if not all(isinstance(x, int) for x in (gid, versie, sinds)):
        return None
    if not 0 <= accounts.nu().timestamp() - sinds < SESSIE_GELDIG:
        return None
    return accounts.gebruiker_voor_sessie(gid, versie)


def _start_sessie(gebruiker):
    session.clear()  # een nieuwe sessie na de inlog, geen overname van een oude
    session.permanent = True
    session.update(gid=gebruiker.id, sv=gebruiker.sessieversie, t=int(accounts.nu().timestamp()))


@bp.before_app_request
def laad_gebruiker():
    g.gebruiker = None
    if request.endpoint in ZONDER_SESSIE:
        return None
    g.gebruiker = _sessie_gebruiker()
    if request.endpoint in OPEN or request.endpoint is None:  # een onbekend pad blijft 404
        return None
    if g.gebruiker is None:
        session.clear()
        return redirect(url_for("inloggen.inloggen"))
    if not rollen.mag(g.gebruiker.rol, request.endpoint):  # ADR-015: standaard geweigerd
        return render_template("melding.html", melding="Je hebt hier geen rechten voor."), 403
    return None


@bp.after_app_request
def niet_bewaren(antwoord):
    """Een pagina met een uitnodiging, een geheim of een ingelogde gebruiker hoort niet in de cache."""
    if request.endpoint != "static":
        antwoord.headers.setdefault("Cache-Control", "no-store")
    return antwoord


@bp.app_context_processor
def sjabloongegevens():
    return {"gebruiker": g.get("gebruiker")}


@bp.app_errorhandler(CSRFError)
def formulier_verlopen(_fout):
    melding = "Het formulier was te lang open of de sessie is verlopen. Probeer het opnieuw."
    return render_template("melding.html", melding=melding), 400


@bp.route("/inloggen", methods=["GET", "POST"])
def inloggen():
    wacht = session.get("wacht")  # een handeling die op een nieuwe inlog wacht (app/gebruikers.py)
    if g.gebruiker and not wacht:
        return redirect(url_for("web.start"))
    fout = None
    if request.method == "POST":
        gebruiker = accounts.inloggen(
            request.form.get("naam", ""),
            request.form.get("wachtwoord", ""),
            request.form.get("code", ""),
        )
        if gebruiker:
            _start_sessie(gebruiker)
            if wacht and wacht.get("gid") == gebruiker.id:  # een ander account erft niets
                session["wacht"] = wacht
                return redirect(url_for("gebruikers.hervat"))
            return redirect(url_for("web.start"))
        fout = MISLUKT
    return render_template(
        "inloggen.html", fout=fout, naam=request.form.get("naam", ""), opnieuw=bool(wacht)
    ), (401 if fout else 200)


@bp.post("/uitloggen")
def uitloggen():
    session.clear()
    return redirect(url_for("inloggen.inloggen"))


@bp.route("/uitnodiging/<code>", methods=["GET", "POST"])
def uitnodiging(code):
    try:
        account = accounts.uitnodiging_gebruiker(code)
        velden = {}
        if request.method == "POST":
            try:
                nieuw = accounts.instellen(
                    code,
                    request.form.get("wachtwoord", ""),
                    request.form.get("herhaling", ""),
                    request.form.get("code", ""),
                )
            except accounts.LinkOngeldig:
                raise
            except accounts.AccountFout as fout:
                velden = fout.velden
            else:
                _start_sessie(nieuw)
                return redirect(url_for("web.start"))
    except accounts.LinkOngeldig as fout:
        return render_template("melding.html", melding=str(fout)), 404
    geheim = accounts.totp_geheim_voor(code)
    qr = segno.make(accounts.totp_uri(geheim, account.naam)).svg_data_uri(scale=5)
    return render_template(
        "uitnodiging.html", account=account, geheim=geheim, qr=qr, velden=velden
    ), (422 if velden else 200)
