"""Schermen voor vaste activiteiten (ADR-015, ADR-016): een lijst met formulier, een wijzigscherm met de
komende ideeën ter controle, en verwijderen. Bewerker en beheerder; de kijker krijgt overal 403
(`VASTE_ACTIVITEITEN` in app/rollen.py). De logica staat in `app/domein/vaste_activiteiten.py`.
"""

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    get_flashed_messages,
    redirect,
    render_template,
    request,
    url_for,
)

from app.domein import accounts
from app.domein import vaste_activiteiten as domein
from app.domein.vaste_activiteiten import Geweigerd, Onbekend, Ongeldig
from app.models import db
from app.web import vang_tegelijk

bp = Blueprint("vaste_activiteiten", __name__)
vang_tegelijk(bp)


def _actor():
    return accounts.actor_van(g.gebruiker)


def _basis_opties(zelf_id=None):
    """De keuzelijst voor `relatief`: de twee tijdwissels en elke andere vaste activiteit."""
    return {
        "zomertijd": "Begin zomertijd",
        "wintertijd": "Begin wintertijd",
        **{str(v.id): v.naam for v in domein.lijst() if v.id != zelf_id},
    }


def _lijst(fouten=None, invoer=None, fout=None):
    return render_template(
        "vaste_activiteiten.html",
        rijen=domein.lijst(),
        velden=domein.VELDEN,
        soorten=domein.SOORTEN,
        vormen=domein.VORMEN,
        basis_opties=_basis_opties(),
        fouten=fouten or {},
        invoer=invoer or {"dagen": "1"},
        meldingen=get_flashed_messages(),
        fout=fout,
    )


def _wijzig_scherm(va, fouten=None, invoer=None):
    return render_template(
        "vaste_activiteit_wijzig.html",
        va=va,
        velden=domein.VELDEN,
        basis_opties=_basis_opties(va.id),
        fouten=fouten or {},
        invoer=invoer or domein.invoer_van(va),
        ideeen=domein.komende_ideeen(va.id),
        meldingen=get_flashed_messages(),
    )


@bp.get("/vaste-activiteiten")
def lijst():
    return _lijst()


@bp.post("/vaste-activiteiten")
def toevoegen():
    try:
        va = domein.toevoegen(_actor(), request.form)
    except Ongeldig as fout:
        db.session.rollback()
        return _lijst(fout.fouten, request.form), 422
    flash("De vaste activiteit is toegevoegd.")
    return redirect(url_for("vaste_activiteiten.wijzigen", va_id=va.id))


@bp.route("/vaste-activiteiten/<int:va_id>", methods=["GET", "POST"])
def wijzigen(va_id):
    try:
        va = domein.vind(va_id)
        if request.method == "POST":
            domein.wijzigen(_actor(), va_id, request.form)
            flash("De vaste activiteit is opgeslagen.")
            return redirect(url_for("vaste_activiteiten.wijzigen", va_id=va_id))
    except Onbekend:
        abort(404)
    except Ongeldig as fout:
        db.session.rollback()
        return _wijzig_scherm(va, fout.fouten, request.form), 422
    return _wijzig_scherm(va)


@bp.post("/vaste-activiteiten/<int:va_id>/verwijderen")
def verwijderen(va_id):
    try:
        domein.verwijderen(_actor(), va_id)
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _lijst(fout=fout.uitleg), 409
    flash("De vaste activiteit is verwijderd.")
    return redirect(url_for("vaste_activiteiten.lijst"))
