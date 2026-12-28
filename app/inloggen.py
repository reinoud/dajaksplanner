"""Inloggen, uitloggen en de uitnodigingspagina (ADR-001), en de poort voor de rest van de site.

Zonder inlog zijn alleen deze routes, de health-endpoints en de statische bestanden open; elke
andere route stuurt door naar /inloggen. De rol staat nooit in de cookie (ADR-015): de cookie bevat
het account-id, de sessieversie en het tijdstip van de inlog. Na het laden van het account volgt de
rolcontrole (`app/rollen.py`).
"""

import segno
from flask import (
    Blueprint,
    current_app,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFError

from app import rollen
from app.domein import accounts, passkeys

bp = Blueprint("inloggen", __name__)

SESSIE_GELDIG = 12 * 3600  # seconden (ADR-001)
# Deze endpoints laden geen account: ze mogen werken zonder sessie en zonder database.
ZONDER_SESSIE = frozenset({"static", "health.live", "health.ready"})
OPEN = frozenset(
    {
        "inloggen.inloggen",
        "inloggen.uitnodiging",
        "inloggen.passkey_inloggen_opties",
        "inloggen.passkey_inloggen",
        "inloggen.passkey_uitnodiging_opties",
        "inloggen.passkey_uitnodiging",
    }
)

MISLUKT = (
    "Inloggen is mislukt. Controleer je naam, wachtwoord en code. "
    "Na vijf fouten is inloggen 15 minuten geblokkeerd."
)
# Eén tekst voor elke mislukking met een passkey, ook een geblokkeerd account.
PASSKEY_MISLUKT = (
    "Inloggen met een passkey is mislukt. Probeer het opnieuw of log in met wachtwoord en code."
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


def _na_inlog(gebruiker, wacht):
    """Start de sessie en geeft het adres waar de gebruiker heen gaat.

    Een handeling die op een nieuwe inlog wachtte, gaat verder voor hetzelfde account; een ander
    account erft niets.
    """
    _start_sessie(gebruiker)
    if wacht and wacht.get("gid") == gebruiker.id:
        session["wacht"] = wacht
        return url_for(wacht.get("terug", "gebruikers.hervat"))
    return url_for("web.start")


# De challenge van een passkey staat in de sessiecookie: [challenge, tijdstip, soort, account-id].


def bewaar_challenge(challenge, soort, gid=None):
    session["wc"] = [
        passkeys.challenge_tekst(challenge),
        int(accounts.nu().timestamp()),
        soort,
        gid,
    ]


def neem_challenge(soort, gid=None):
    """De challenge uit de sessie, alleen als hij van deze soort en dit account is, hooguit 5 minuten
    oud en nog niet gebruikt. Hij verdwijnt uit de sessie, ook als hij niet klopt."""
    waarde = session.pop("wc", None)
    if not (isinstance(waarde, list) and len(waarde) == 4):
        return None
    tekst, gemaakt, waarde_soort, waarde_gid = waarde
    if not (isinstance(tekst, str) and isinstance(gemaakt, int)):
        return None
    if (waarde_soort, waarde_gid) != (soort, gid):
        return None
    if not 0 <= accounts.nu().timestamp() - gemaakt <= passkeys.CHALLENGE_GELDIG.total_seconds():
        return None
    challenge = passkeys.challenge_bytes(tekst)
    if challenge is None or not passkeys.challenge_gebruiken(challenge):
        return None
    return challenge


def opties_antwoord(opties_json, challenge, soort, gid=None):
    bewaar_challenge(challenge, soort, gid)
    return current_app.response_class(opties_json, mimetype="application/json")


def json_antwoord():
    """Het JSON-lichaam van een passkey-verzoek, of None als het geen object is."""
    waarde = request.get_json(silent=True)
    return waarde if isinstance(waarde, dict) else None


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
            return redirect(_na_inlog(gebruiker, wacht))
        fout = MISLUKT
    return render_template(
        "inloggen.html", fout=fout, naam=request.form.get("naam", ""), opnieuw=bool(wacht)
    ), (401 if fout else 200)


@bp.post("/inloggen/passkey/opties")
def passkey_inloggen_opties():
    return opties_antwoord(*passkeys.inlogopties(), "inloggen")


@bp.post("/inloggen/passkey")
def passkey_inloggen():
    wacht = session.get("wacht")
    challenge = neem_challenge("inloggen")
    credential = json_antwoord()
    gebruiker = passkeys.inloggen(credential, challenge) if challenge and credential else None
    if gebruiker is None:
        return jsonify(fout=PASSKEY_MISLUKT), 400
    return jsonify(url=_na_inlog(gebruiker, wacht))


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
        "uitnodiging.html", account=account, code=code, geheim=geheim, qr=qr, velden=velden
    ), (422 if velden else 200)


@bp.post("/uitnodiging/<code>/passkey/opties")
def passkey_uitnodiging_opties(code):
    try:
        account = accounts.uitnodiging_gebruiker(code)
    except accounts.LinkOngeldig as fout:
        return jsonify(fout=str(fout)), 404
    return opties_antwoord(*passkeys.registratieopties(account), "registratie", account.id)


@bp.post("/uitnodiging/<code>/passkey")
def passkey_uitnodiging(code):
    try:
        account = accounts.uitnodiging_gebruiker(code)
        challenge = neem_challenge("registratie", account.id)
        credential = json_antwoord()
        if not challenge or not credential:
            return jsonify(fout="Start het registreren opnieuw."), 400
        nieuw = passkeys.instellen(code, credential, challenge)
    except accounts.LinkOngeldig as fout:
        return jsonify(fout=str(fout)), 404
    except accounts.AccountFout as fout:
        return jsonify(fout=str(fout)), 400
    return jsonify(url=_na_inlog(nieuw, None))
