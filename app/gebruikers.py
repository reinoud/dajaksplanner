"""Accounts beheren: het scherm /gebruikers en één POST-route per handeling (ADR-001, ADR-015).

Alleen de beheerder komt hier: geen endpoint staat in een lijst van `app/rollen.py`. Elke
handeling loopt door `_handel`: is de inlog ouder dan 10 minuten, dan onthoudt de sessie de
handeling en volgt eerst een nieuwe inlog (ADR-001). Daarna toont `hervat` de handeling met een
knop om haar uit te voeren. Er is geen terugverwijzing naar een adres uit het verzoek, dus geen
open redirect.
"""

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    get_flashed_messages,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.domein import accounts
from app.domein.vaste_gegevens import MAX_ID
from app.models import Gebruiker, db

bp = Blueprint("gebruikers", __name__, url_prefix="/gebruikers")

RECENT = 600  # seconden: een inlog telt 10 minuten als recent (ADR-001)

# actie -> (functie met actor, id en waarden, tekst na afloop, tekst voor de bevestiging)
ACTIES = {
    "uitnodigen": (
        lambda actor, _id, w: accounts.uitnodigen(w["naam"], w["rol"], actor),
        "",
        "Uitnodigen",
    ),
    "rol": (
        lambda actor, i, w: accounts.rol_wijzigen(i, w["rol"], actor),
        "De rol is gewijzigd.",
        "De rol wijzigen",
    ),
    "blokkeren": (
        lambda actor, i, _w: accounts.blokkeren(i, actor),
        "Het account is geblokkeerd.",
        "Blokkeren",
    ),
    "deblokkeren": (
        lambda actor, i, _w: accounts.deblokkeren(i, actor),
        "De blokkade is opgeheven.",
        "Deblokkeren",
    ),
    "verwijderen": (
        lambda actor, i, _w: accounts.verwijderen(i, actor),
        "Het account is verwijderd.",
        "Verwijderen",
    ),
    "herstellen": (
        lambda actor, i, _w: accounts.herstellen(i, actor),
        "",
        "Herstellen",
    ),
}
MET_LINK = frozenset({"uitnodigen", "herstellen"})


def _status(gebruiker):
    if not gebruiker.actief:
        return "Geblokkeerd"
    if gebruiker.geblokkeerd_tot and gebruiker.geblokkeerd_tot > accounts.nu():
        return "Vergrendeld"
    return "Actief" if accounts.heeft_methode(gebruiker) else "Wacht op instellen"


def _lijst(fout=None, **invul):
    """Het scherm met alle accounts. `invul` zet de waarden van het uitnodigingsformulier terug."""
    rijen = [
        {"id": a.id, "naam": a.naam, "rol": a.rol, "actief": a.actief, "status": _status(a)}
        for a in db.session.scalars(
            select(Gebruiker).options(selectinload(Gebruiker.passkeys)).order_by(Gebruiker.naam)
        )
    ]
    return render_template(
        "gebruikers.html",
        rijen=rijen,
        fout=fout,
        meldingen=get_flashed_messages(),
        rollen=accounts.ROLLEN,
        eigen_id=g.gebruiker.id,
        **invul,
    )


def _uitvoeren(actie, gid, waarden):
    functie, klaar, _ = ACTIES[actie]
    try:
        code = functie(accounts.actor_van(g.gebruiker), gid, waarden)
    except accounts.AccountFout as fout:
        invul = waarden if actie == "uitnodigen" else {}
        return _lijst(fout=str(fout), **invul), 422
    if actie not in MET_LINK:
        flash(klaar)
        return redirect(url_for("gebruikers.lijst"))
    naam = waarden["naam"] if actie == "uitnodigen" else db.session.get(Gebruiker, gid).naam
    link = f"{current_app.config['BASIS_URL']}/uitnodiging/{code}"
    return render_template("gebruiker_link.html", naam=naam, link=link, actie=actie)


def recent():
    """Of de inlog van deze sessie hooguit 10 minuten oud is."""
    return accounts.nu().timestamp() - session["t"] <= RECENT


def wacht_op_inlog(actie, gid=None, waarden=None, terug="gebruikers.hervat"):
    """Onthoudt de handeling en stuurt naar een nieuwe inlog; daarna gaat de gebruiker naar `terug`.

    Het Profiel (app/profiel.py) gebruikt dit ook, met een eigen `terug`.
    """
    nu = int(accounts.nu().timestamp())
    session["wacht"] = {
        "gid": g.gebruiker.id,
        "actie": actie,
        "id": gid,
        "waarden": waarden or {},
        "tot": nu + RECENT,
        "terug": terug,
    }
    return redirect(url_for("inloggen.inloggen"))


def _handel(actie, gid=None, waarden=None):
    """Voert de handeling uit bij een recente inlog, anders onthoudt ze haar en vraagt een inlog."""
    if not recent():
        return wacht_op_inlog(actie, gid, waarden)
    return _uitvoeren(actie, gid, waarden or {})


@bp.get("")
def lijst():
    session.pop("wacht", None)  # wie hier terugkomt, laat een onthouden handeling los
    return _lijst()


@bp.post("/uitnodigen")
def uitnodigen():
    waarden = {"naam": request.form.get("naam", ""), "rol": request.form.get("rol", "")}
    return _handel("uitnodigen", None, waarden)


@bp.post("/<int:gid>/rol")
def rol(gid):
    return _handel("rol", gid, {"rol": request.form.get("rol", "")})


@bp.post("/<int:gid>/blokkeren")
def blokkeren(gid):
    return _handel("blokkeren", gid)


@bp.post("/<int:gid>/deblokkeren")
def deblokkeren(gid):
    return _handel("deblokkeren", gid)


@bp.post("/<int:gid>/verwijderen")
def verwijderen(gid):
    return _handel("verwijderen", gid)


@bp.post("/<int:gid>/herstellen")
def herstellen(gid):
    return _handel("herstellen", gid)


@bp.route("/hervat", methods=["GET", "POST"])
def hervat():
    """Na een nieuwe inlog: toont de onthouden handeling en voert haar op een klik uit."""
    wacht = session.get("wacht")
    if not (
        wacht
        and wacht["gid"] == g.gebruiker.id
        and wacht["actie"] in ACTIES
        and wacht["tot"] > accounts.nu().timestamp()
    ):
        session.pop("wacht", None)
        return redirect(url_for("gebruikers.lijst"))
    if request.method == "POST":
        session.pop("wacht")
        return _handel(wacht["actie"], wacht["id"], wacht["waarden"])
    doel = wacht["waarden"].get("naam")
    if wacht["id"] is not None:
        doel = db.session.get(Gebruiker, wacht["id"]) if 0 < wacht["id"] <= MAX_ID else None
        doel = doel.naam if doel else "een account dat niet meer bestaat"
    return render_template(
        "gebruiker_hervat.html",
        wat=ACTIES[wacht["actie"]][2],
        doel=doel,
        rol=wacht["waarden"].get("rol"),
    )
