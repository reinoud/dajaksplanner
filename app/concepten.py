"""De pagina Klaar voor de site (M4-06, ADR-012, ADR-015): klare activiteiten kiezen en als concept laten klaarzetten,
een lezing van de site aanvragen en een mislukte of onzekere opdracht opnieuw openen.

Alleen de beheerder komt hier: geen endpoint staat in een lijst van `app/rollen.py`. Kiezen en opnieuw openen
werken alleen met `CONCEPTEN_INGESCHAKELD=aan` (ADR-009); uit, dan is de knop weg en geeft de route 403. Een
lezing aanvragen kan altijd.
"""

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    get_flashed_messages,
    redirect,
    render_template,
    request,
    url_for,
)

from app.domein import accounts, concepten
from app.domein.vaste_activiteiten import Geweigerd
from app.domein.vaste_gegevens import MAX_ID, Onbekend
from app.models import db
from app.web import vang_tegelijk

bp = Blueprint("concepten", __name__, url_prefix="/klaar-voor-de-site")
vang_tegelijk(bp)
bp.add_app_template_global(concepten.status_tekst, "opdracht_status")


def _aan():
    return current_app.config["CONCEPTEN_INGESCHAKELD"] == "aan"


def _alleen_aan():
    if not _aan():
        abort(403)


def _pagina(fout=None, status=200):
    return render_template(
        "klaar_voor_de_site.html",
        aan=_aan(),
        klaar=concepten.klare_activiteiten(),
        opdrachten=concepten.opdrachten(),
        fout=fout,
        meldingen=get_flashed_messages(),
    ), status


def _ids(waarden):
    """De gekozen id's, of None bij een waarde die geen id is of te veel keuzes."""
    if not all(
        w.isascii() and w.isdecimal() and len(w) <= 10 and 0 < int(w) <= MAX_ID for w in waarden
    ):
        return None
    ids = {int(w) for w in waarden}
    return ids if len(ids) <= concepten.MAX_KEUZE else None


@bp.get("")
def pagina():
    return _pagina()


@bp.post("/kiezen")
def kiezen():
    _alleen_aan()
    ids = _ids(request.form.getlist("activiteit"))
    if not ids:
        return _pagina("Kies minstens één activiteit uit de lijst.", 422)
    uitkomst = concepten.kies(accounts.actor_van(g.gebruiker), ids)
    flash(
        f"{uitkomst['activiteiten']} activiteit(en) klaargezet: {uitkomst['opdrachten']} nieuwe en "
        f"{uitkomst['heropend']} heropende opdracht(en). Overgeslagen: {uitkomst['overgeslagen']}."
    )
    return redirect(url_for("concepten.pagina"))


@bp.post("/opdrachten/<int:opdracht_id>/opnieuw")
def opnieuw(opdracht_id):
    _alleen_aan()
    try:
        concepten.heropen(accounts.actor_van(g.gebruiker), opdracht_id)
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _pagina(fout.uitleg, 409)
    flash("De opdracht staat weer open, met hetzelfde kenmerk.")
    return redirect(url_for("concepten.pagina"))


@bp.post("/lezen")
def lezen():
    if concepten.vraag_lezen_aan(accounts.actor_van(g.gebruiker)):
        flash("De lezing is aangevraagd. De container leest de site binnen een minuut.")
    else:
        flash("Er staat al een leesverzoek klaar.")
    return redirect(url_for("concepten.pagina"))
