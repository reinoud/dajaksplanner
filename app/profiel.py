"""Profiel: eigen inlogmethodes bekijken, toevoegen en intrekken (ADR-001, ADR-015).

Elke rol mag hier komen (`PROFIEL` in `app/rollen.py`), maar alleen voor het eigen account: het account
komt uit de sessie, nooit uit het verzoek. Toevoegen en intrekken vragen een inlog van hooguit 10
minuten; is die ouder, dan onthoudt de sessie dat (zoals bij Accounts, `gebruikers.wacht_op_inlog`)
en volgt eerst een nieuwe inlog, daarna gaat de gebruiker terug naar Profiel.
"""

import re
import secrets

import segno
from flask import (
    Blueprint,
    flash,
    g,
    get_flashed_messages,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import select

from app.domein import accounts, passkeys
from app.gebruikers import recent, wacht_op_inlog
from app.inloggen import json_antwoord, neem_challenge, opties_antwoord
from app.models import Passkey, db

bp = Blueprint("profiel", __name__, url_prefix="/profiel")

TE_OUD = "Je inlog is ouder dan 10 minuten. Log opnieuw in en probeer het dan nog eens."


def _geheim():
    """Het TOTP-geheim voor een nieuw wachtwoord: afgeleid van een eenmalig getal in de sessie, zodat
    pagina en formulier hetzelfde geheim zien zonder dat de database er iets van bewaart."""
    sleutel = session.setdefault("pw", secrets.token_urlsafe(16))
    return accounts.totp_geheim_voor(f"profiel:{g.gebruiker.id}:{sleutel}")


def _pagina(velden=None, fout=None):
    gebruiker = g.gebruiker
    passkeys_ = db.session.scalars(
        select(Passkey).where(Passkey.gebruiker_id == gebruiker.id).order_by(Passkey.id)
    ).all()
    heeft_wachtwoord = gebruiker.wachtwoordhash is not None
    geheim = qr = None
    if not heeft_wachtwoord:
        geheim = _geheim()
        qr = segno.make(accounts.totp_uri(geheim, gebruiker.naam)).svg_data_uri(scale=5)
    return render_template(
        "profiel.html",
        passkeys=passkeys_,
        heeft_wachtwoord=heeft_wachtwoord,
        kan_intrekken=len(passkeys_) + heeft_wachtwoord >= 2,
        recent=recent(),
        geheim=geheim,
        qr=qr,
        velden=velden or {},
        fout=fout,
        meldingen=get_flashed_messages(),
    ), (422 if velden or fout else 200)


@bp.get("")
def profiel():
    session.pop("wacht", None)  # wie hier terugkomt, heeft de inlog afgerond of laat hem los
    return _pagina()


@bp.post("/opnieuw")
def opnieuw():
    """Vraagt een nieuwe inlog; daarna terug naar Profiel."""
    return wacht_op_inlog("profiel", terug="profiel.profiel")


def _te_oud(json=False):
    """Onthoudt de wens en stuurt naar een nieuwe inlog: een adres voor het script, of een omleiding."""
    antwoord = wacht_op_inlog("profiel", terug="profiel.profiel")
    if json:
        return jsonify(fout=TE_OUD, url=url_for("inloggen.inloggen")), 401
    return antwoord


@bp.post("/passkey/opties")
def passkey_opties():
    if not recent():
        return _te_oud(json=True)
    return opties_antwoord(*passkeys.registratieopties(g.gebruiker), "registratie", g.gebruiker.id)


@bp.post("/passkey")
def passkey():
    if not recent():
        return _te_oud(json=True)
    challenge = neem_challenge("registratie", g.gebruiker.id)
    credential = json_antwoord()
    if not challenge or not credential:
        return jsonify(fout="Start het toevoegen opnieuw."), 400
    try:
        passkeys.toevoegen(g.gebruiker.id, session["sv"], credential, challenge)
    except accounts.AccountFout as fout:
        return jsonify(fout=str(fout)), 400
    flash("De passkey is toegevoegd.")
    return jsonify(url=url_for("profiel.profiel"))


@bp.post("/wachtwoord")
def wachtwoord():
    if not recent():
        return _te_oud()
    try:
        accounts.wachtwoord_toevoegen(
            g.gebruiker.id,
            session["sv"],
            request.form.get("wachtwoord", ""),
            request.form.get("herhaling", ""),
            request.form.get("code", ""),
            _geheim(),
        )
    except accounts.AccountFout as fout:
        return _pagina(velden=fout.velden, fout=None if fout.velden else str(fout))
    session.pop("pw", None)
    flash("Je wachtwoord met authenticator-app is toegevoegd.")
    return redirect(url_for("profiel.profiel"))


@bp.post("/intrekken")
def intrekken():
    if not recent():
        return _te_oud()
    keuze = request.form.get("methode", "")
    if keuze != "wachtwoord" and not re.fullmatch(r"\d{1,9}", keuze):
        return _pagina(fout="Kies een methode om in te trekken.")
    try:
        nieuw = accounts.methode_intrekken(
            g.gebruiker.id, session["sv"], None if keuze == "wachtwoord" else int(keuze)
        )
    except accounts.AccountFout as fout:
        return _pagina(fout=str(fout))
    session["sv"] = nieuw  # andere sessies eindigen, deze blijft geldig
    flash("De inlogmethode is ingetrokken. Andere sessies van dit account zijn beëindigd.")
    return redirect(url_for("profiel.profiel"))
