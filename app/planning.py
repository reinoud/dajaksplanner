"""Schermen voor de kalender, activiteiten en het planningslog (ADR-002, ADR-006, ADR-015, ADR-016).

De kijker leest de kalender en een activiteit (`KALENDER` in app/rollen.py); wijzigen, het planningslog
en het log onder een activiteit zijn voor bewerker en beheerder. De logica staat in
`app/domein/kalender.py` en `app/domein/activiteiten.py`. De paden van lezen en schrijven verschillen
bewust: de rolcontrole werkt per endpoint.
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
from sqlalchemy import select

from app.beheer import PER_PAGINA, lees_pagina
from app.domein import accounts, concepten, ideeen, keuzes, log, verzetten
from app.domein import activiteiten as domein
from app.domein import kalender as kal
from app.domein.activiteiten import Geweigerd, Onbekend, Ongeldig
from app.domein.vaste_activiteiten import SOORTEN
from app.domein.waarschuwingen import van_activiteit
from app.models import Gebruiker, Logregel, db
from app.planregels import lessen
from app.web import vang_tegelijk

bp = Blueprint("planning", __name__)
vang_tegelijk(bp)
FILTER_VASTE_GEGEVENS = "vaste-gegevens"


@bp.app_template_filter("dag")
def dag(waarde):
    return kal.dag_tekst(waarde)


@bp.app_template_filter("maand")
def maand(waarde):
    return kal.maand_tekst(waarde)


# De keuzes voor WordPress in de formulieren (M4-04): lijsten, wat gekozen is en de namen bij een opgeslagen keuze.
for _naam, _waarde in (
    ("keuzelijsten", keuzes.lijsten), ("gekozen_keuzes", keuzes.uit_invoer),
    ("keuze_teksten", keuzes.als_tekst), ("standaard_categorie", keuzes.standaard_categorie),
):  # fmt: skip
    bp.add_app_template_global(_waarde, _naam)
bp.add_app_template_global(keuzes.LABELS, "keuze_labels")


def _actor():
    return accounts.actor_van(g.gebruiker)


def _scherm(a, fouten=None, invoer=None, fout=None, status=200, verschuivingen=()):
    les = lessen(a.datum, a.variant) if a.soort in ideeen.LESSOORTEN and a.variant else []
    wijzigbaar = g.gebruiker.rol in ("bewerker", "beheerder")
    return (
        render_template(
            "activiteit.html",
            a=a,
            velden=domein.VELDEN,
            statussen=kal.STATUSSEN,
            soorten=SOORTEN,
            lesdatums=les,
            wijzigbaar=wijzigbaar,
            beheerder=g.gebruiker.rol == "beheerder",
            heeft_opdracht=a.status != "idee" and concepten.heeft_opdracht(a.id),
            niet_dit_jaar=a.niet_dit_jaar_op is not None,
            door=db.session.get(Gebruiker, a.niet_dit_jaar_door) if a.niet_dit_jaar_door else None,
            eigen=domein.is_eigen(a),
            verschuivingen=verschuivingen,
            meeschuiven_standaard=verzetten.MEESCHUIVEN_STANDAARD,
            waarschuwingen=[]
            if fouten or a.niet_dit_jaar_op
            else van_activiteit(a),  # bij foute invoer past ze niet bij het formulier
            fouten=fouten or {},
            invoer=invoer or domein.invoer_van(a),
            regels=domein.log_van(a) if wijzigbaar else [],
            meldingen=get_flashed_messages(),
            fout=fout,
        ),
        status,
    )


def _na_weigering(activiteit_id, **uitleg):
    """Het scherm van de activiteit na een weigering. Is ze intussen verwijderd, dan 404 in plaats van 500."""
    try:
        return _scherm(domein.vind(activiteit_id), **uitleg)
    except Onbekend:
        abort(404)


@bp.get("/kalender")
def kalender():
    vandaag = ideeen.vandaag()
    return render_template(
        "kalender.html",
        maanden=kal.kalender(vandaag),
        vandaag=vandaag,
        statussen=kal.STATUSSEN,
        meldingen=get_flashed_messages(),
    )


@bp.get("/mogelijkheden")
def mogelijkheden():
    vandaag = ideeen.vandaag()
    return render_template(
        "mogelijkheden.html",
        rijen=kal.mogelijkheden(vandaag),
        wijzigbaar=g.gebruiker.rol in ("bewerker", "beheerder"),
        meldingen=get_flashed_messages(),
    )


@bp.get("/activiteiten/nieuw")
def nieuw():
    return render_template("activiteit_nieuw.html", velden=domein.VELDEN, fouten={}, invoer={})


@bp.get("/activiteiten/waarschuwingen")
def waarschuwingen():
    """De waarschuwingen bij wat het formulier nu toont, als stuk HTML voor `waarschuwing.js` (M3-08)."""
    try:
        lijst = domein.waarschuwingen_bij(request.args.to_dict())
    except ValueError:
        abort(422)
    return render_template("waarschuwingen_deel.html", waarschuwingen=lijst)


@bp.post("/activiteiten/toevoegen")
def toevoegen():
    try:
        a = domein.toevoegen(_actor(), request.form)
    except Ongeldig as fout:
        db.session.rollback()
        return (
            render_template(
                "activiteit_nieuw.html",
                velden=domein.VELDEN,
                fouten=fout.fouten,
                invoer=request.form,
            ),
            422,
        )
    flash("De activiteit is toegevoegd.")
    return redirect(url_for("planning.activiteit", activiteit_id=a.id))


@bp.get("/activiteiten/<int:activiteit_id>")
def activiteit(activiteit_id):
    try:
        return _scherm(domein.vind(activiteit_id))
    except Onbekend:
        abort(404)


@bp.post("/activiteiten/<int:activiteit_id>/opslaan")
def opslaan(activiteit_id):
    if "keuze" not in request.form:  # eerste verzending: vraag eerst of de ideeën meeschuiven
        try:
            a = domein.vind(activiteit_id)
        except Onbekend:
            abort(404)
        verschuivingen = domein.meeschuivers_bij(a, request.form.get("datum", ""))
        if verschuivingen:
            return _scherm(a, invoer=request.form, verschuivingen=verschuivingen)
    try:
        _, verschoven = domein.wijzigen(
            _actor(), activiteit_id, request.form, request.form.get("meeschuiven") == "ja"
        )
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=fout.uitleg, status=409)
    except Ongeldig as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fouten=fout.fouten, invoer=request.form, status=422)
    flash("De activiteit is opgeslagen." + _meegeschoven(verschoven))
    return redirect(url_for("planning.activiteit", activiteit_id=activiteit_id))


def _meegeschoven(verschoven):
    if not verschoven:
        return ""
    return (
        " Meegeschoven: "
        + ", ".join(
            f"{v.idee.naam} naar {kal.dag_tekst(v.datum)} {v.datum.year}" for v in verschoven
        )
        + "."
    )


@bp.get("/activiteiten/<int:activiteit_id>/andere-datum")
def andere_datum(activiteit_id):
    try:
        a, voorstellen = domein.andere_datum(activiteit_id)
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        return _na_weigering(activiteit_id, fout=fout.uitleg, status=409)
    return render_template(
        "andere_datum.html",
        a=a,
        voorstellen=voorstellen,
        meeschuiven_standaard=verzetten.MEESCHUIVEN_STANDAARD,
    )


@bp.post("/activiteiten/<int:activiteit_id>/verzetten")
def verzet(activiteit_id):
    try:
        _, verschoven = domein.verzet(
            _actor(),
            activiteit_id,
            request.form.get("datum", ""),
            request.form.get("meeschuiven") == "ja",
        )
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=fout.uitleg, status=409)
    except Ongeldig as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=" ".join(fout.fouten.values()), status=422)
    flash("De activiteit staat op de nieuwe datum." + _meegeschoven(verschoven))
    return redirect(url_for("planning.activiteit", activiteit_id=activiteit_id))


@bp.post("/activiteiten/<int:activiteit_id>/dit-jaar-niet")
def dit_jaar_niet(activiteit_id):
    try:
        domein.dit_jaar_niet(_actor(), activiteit_id, request.form.get("reden", ""))
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=fout.uitleg, status=409)
    except Ongeldig as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=" ".join(fout.fouten.values()), status=422)
    flash("Het idee staat voor dit jaar niet in de kalender.")
    return redirect(url_for("planning.activiteit", activiteit_id=activiteit_id))


@bp.post("/activiteiten/<int:activiteit_id>/toch-plannen")
def toch_plannen(activiteit_id):
    try:
        a = domein.toch_plannen(_actor(), activiteit_id)
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=fout.uitleg, status=409)
    flash(f"Het idee staat weer in de kalender, op {kal.dag_tekst(a.datum)} {a.datum.year}.")
    return redirect(url_for("planning.activiteit", activiteit_id=activiteit_id))


@bp.post("/activiteiten/<int:activiteit_id>/status")
def status(activiteit_id):
    nieuw = request.form.get("status", "")
    if nieuw not in ("idee", "klaar"):
        abort(422)
    try:
        domein.zet_status(_actor(), activiteit_id, nieuw)
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=fout.uitleg, status=409)
    flash(
        "De activiteit staat nu op klaar."
        if nieuw == "klaar"
        else "De activiteit is terug op idee."
    )
    return redirect(url_for("planning.activiteit", activiteit_id=activiteit_id))


@bp.post("/activiteiten/<int:activiteit_id>/terugzetten")
def terugzetten(activiteit_id):
    """Zet een concept dat blijft liggen terug op klaar (alleen de beheerder, ADR-012)."""
    try:
        concepten.terugzetten(_actor(), activiteit_id)
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=fout.uitleg, status=409)
    flash(
        "De activiteit staat weer op klaar. Kies haar op Klaar voor de site om haar opnieuw te sturen."
    )
    return redirect(url_for("planning.activiteit", activiteit_id=activiteit_id))


@bp.post("/activiteiten/<int:activiteit_id>/verwijderen")
def verwijderen(activiteit_id):
    try:
        domein.verwijderen(_actor(), activiteit_id)
    except Onbekend:
        abort(404)
    except Geweigerd as fout:
        db.session.rollback()
        return _na_weigering(activiteit_id, fout=fout.uitleg, status=409)
    flash("De activiteit is verwijderd.")
    return redirect(url_for("planning.kalender"))


@bp.get("/planningslog")
def planningslog():
    pagina = lees_pagina()
    vaste = request.args.get("filter") == FILTER_VASTE_GEGEVENS
    zoek = select(Logregel).where(Logregel.actie.in_(log.PLANNING))
    if vaste:
        zoek = zoek.where(Logregel.actor_rol == "bewerker", Logregel.actie.in_(log.VASTE_GEGEVENS))
    # Eén regel extra: zo weten we of er een volgende pagina is. Stabiel: tijdstip, dan id.
    regels = db.session.scalars(
        zoek.order_by(Logregel.tijdstip.desc(), Logregel.id.desc())
        .limit(PER_PAGINA + 1)
        .offset((pagina - 1) * PER_PAGINA)
    ).all()
    return render_template(
        "planningslog.html",
        regels=regels[:PER_PAGINA],
        pagina=pagina,
        volgende=len(regels) > PER_PAGINA,
        filter=FILTER_VASTE_GEGEVENS if vaste else None,
    )
