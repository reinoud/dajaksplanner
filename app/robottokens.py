"""Het scherm Tokens: de robottokens bekijken en intrekken (ADR-005, ADR-015).

Alleen de beheerder komt hier: geen endpoint staat in een lijst van `app/rollen.py`. Maken kan alleen
met `flask token robot` in `web`; het scherm toont nooit de waarde of de hash. Intrekken vraagt een
inlog van hooguit 10 minuten (ADR-001): is hij ouder, dan onthoudt de sessie dat (zoals bij Profiel,
`gebruikers.wacht_op_inlog`), volgt een nieuwe inlog en komt de beheerder terug op dit scherm om
opnieuw op Intrekken te klikken.
"""

from flask import (
    Blueprint,
    flash,
    g,
    get_flashed_messages,
    redirect,
    render_template,
    session,
    url_for,
)

from app.domein import accounts, tokens
from app.gebruikers import recent, wacht_op_inlog
from app.models import db

bp = Blueprint("tokens", __name__, url_prefix="/tokens")


def _pagina(fout=None):
    return render_template(
        "tokens.html",
        tokens=tokens.lijst(),
        nu=accounts.nu(),
        fout=fout,
        meldingen=get_flashed_messages(),
        rechten=tokens.RECHTEN,
    ), (422 if fout else 200)


@bp.get("")
def lijst():
    if session.pop("wacht", None):  # terug van een nieuwe inlog, of een handeling die we loslaten
        flash("Je bent opnieuw ingelogd. Kies Intrekken nog een keer.")
    return _pagina()


@bp.post("/<int:token_id>/intrekken")
def intrekken(token_id):
    if not recent():
        return wacht_op_inlog("token", terug="tokens.lijst")
    try:
        naam = tokens.trek_in(token_id, accounts.actor_van(g.gebruiker), accounts.nu())
    except tokens.TokenFout as fout:
        return _pagina(fout=str(fout))
    db.session.commit()
    flash(f"Het token {naam} is ingetrokken.")
    return redirect(url_for("tokens.lijst"))
