"""Schermen voor vakanties, evenementen, feestdagen en wekelijkse tochten (ADR-015, ADR-016).

Per soort een lijst (met formulier om toe te voegen), een wijzigscherm en een verwijderroute. Bewerker
en beheerder mogen vakanties, evenementen en feestdagen; wekelijkse tochten alleen de beheerder:
hun endpoints staan niet in `BEWERKER_TOEGESTAAN` (app/rollen.py). De logica staat in
`app/domein/vaste_gegevens.py`.
"""

from datetime import date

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
from sqlalchemy import select

from app.domein import accounts
from app.domein.vaste_gegevens import ACTIES, SOORTEN, Onbekend, Ongeldig, vind
from app.models import db
from app.web import vang_tegelijk

bp = Blueprint("gegevens", __name__)
vang_tegelijk(bp)


def _eerste_dag():
    """1 januari van het huidige jaar: oudere rijen staan niet meer in de lijst."""
    return date(accounts.nu().year, 1, 1)


def _lijst(soort, fouten=None, invoer=None):
    kolom = getattr(soort.model, soort.vanaf) if soort.vanaf else None
    zoek = select(soort.model)
    if soort.herkomst:
        zoek = zoek.where(soort.model.herkomst != "verwijderd")
    if kolom is not None:
        zoek = zoek.where(kolom >= _eerste_dag()).order_by(kolom)
    else:
        zoek = zoek.order_by(soort.model.weekdag, soort.model.begin)
    rijen = db.session.scalars(zoek.order_by(soort.model.id)).all()
    return render_template(
        "vaste_lijst.html",
        soort=soort,
        rijen=rijen,
        fouten=fouten or {},
        invoer=invoer or {},
        meldingen=get_flashed_messages(),
        kan_toevoegen=ACTIES[soort.sleutel][0] is not None,
    )


def _wijzig_scherm(soort, rij, fouten=None, invoer=None):
    invoer = invoer or {v.naam: v.tekst(getattr(rij, v.naam)) for v in soort.velden}
    return render_template(
        "vaste_wijzig.html", soort=soort, rij=rij, fouten=fouten or {}, invoer=invoer
    )


def _maak_views(soort):
    toevoegen, wijzigen, verwijderen = ACTIES[soort.sleutel]
    actor = lambda: accounts.actor_van(g.gebruiker)

    def lijst():
        return _lijst(soort)

    def nieuw():
        try:
            toevoegen(actor(), request.form)
        except Ongeldig as fout:
            db.session.rollback()
            return _lijst(soort, fout.fouten, request.form), 422
        flash(f"De {soort.enkel} is toegevoegd.")
        return redirect(url_for(f"gegevens.{soort.sleutel}_lijst"))

    def wijzig(rij_id):
        try:
            rij = vind(soort, rij_id)
            if request.method == "POST":
                wijzigen(actor(), rij_id, request.form)
                flash(f"De {soort.enkel} is opgeslagen.")
                return redirect(url_for(f"gegevens.{soort.sleutel}_lijst"))
        except Onbekend:
            abort(404)
        except Ongeldig as fout:
            db.session.rollback()
            return _wijzig_scherm(soort, rij, fout.fouten, request.form), 422
        return _wijzig_scherm(soort, rij)

    def verwijder(rij_id):
        try:
            verwijderen(actor(), rij_id)
        except Onbekend:
            abort(404)
        flash(f"De {soort.enkel} is verwijderd.")
        return redirect(url_for(f"gegevens.{soort.sleutel}_lijst"))

    return lijst, nieuw, wijzig, verwijder


def _registreer(soort):
    lijst, nieuw, wijzig, verwijder = _maak_views(soort)
    pad, rij_pad = f"/{soort.pad}", f"/{soort.pad}/<int:rij_id>"
    bp.add_url_rule(pad, f"{soort.sleutel}_lijst", lijst)
    if ACTIES[soort.sleutel][0]:
        bp.add_url_rule(pad, f"{soort.sleutel}_toevoegen", nieuw, methods=["POST"])
    bp.add_url_rule(rij_pad, f"{soort.sleutel}_wijzigen", wijzig, methods=["GET", "POST"])
    bp.add_url_rule(
        f"{rij_pad}/verwijderen", f"{soort.sleutel}_verwijderen", verwijder, methods=["POST"]
    )


for _soort in SOORTEN:
    _registreer(_soort)
