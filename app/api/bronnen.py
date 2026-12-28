"""De routes van de kalenderbronnen (ADR-017): de import van vakanties en het melden van een mislukte lezing.

Staat buiten `app/domein`: de import schrijft geen logregel per rij (ADR-006, ADR-017, besluit van de regie);
wat hij verandert, staat als aantallen in `taakrun`. De waarden komen van buiten en zijn niet te vertrouwen:
vorm, datums en lengte worden gecontroleerd, een ongeldige rij wordt geteld en overgeslagen, en de import
voegt alleen toe en werkt alleen bij (herkomst `import`); hij verwijdert niets.
"""

import json
import re
from datetime import date

from flask import abort
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from app.api import bp, lees_body, token_vereist
from app.domein import accounts
from app.models import Taakrun, Vakantie, db

MAX_VAKANTIES = 100  # per aanroep, dus per schooljaar (ADR-017)
MAX_NAAM = 100
MAX_SLEUTEL = 200  # kolomtype van bron_sleutel
SCHOOLJAAR = re.compile(r"[0-9]{4}-[0-9]{4}")
DATUM = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# Per bron: het recht en de taak in `taakrun`. M3-05 voegt `uitdordrecht` toe.
BRONNEN = {"rijksoverheid": ("vakanties:importeren", "lezen_rijksoverheid")}
REDENEN = ("site_onbereikbaar", "site_geweigerd", "site_onleesbaar", "site_leeg")  # ADR-012


def _json():
    """De body als JSON-waarde, of 422; een te grote body geeft 413 (`lees_body`)."""
    data = lees_body()
    try:
        return json.loads(data.decode())
    except ValueError, RecursionError:  # ook ongeldig UTF-8 en een te diepe nesting
        abort(422)


def _datum(waarde):
    """Een datum `JJJJ-MM-DD`, of None. `date.fromisoformat` alleen leest ook andere vormen."""
    if isinstance(waarde, str) and DATUM.fullmatch(waarde):
        try:
            return date.fromisoformat(waarde)
        except ValueError:
            pass
    return None


def _vakantie(rij, schooljaar):
    """(sleutel, naam, van, tot) van een geldige rij, anders None."""
    if not isinstance(rij, dict) or set(rij) != {"naam", "van", "tot"}:
        return None
    naam, van, tot = rij["naam"], _datum(rij["van"]), _datum(rij["tot"])
    if not isinstance(naam, str) or not van or not tot or van > tot:
        return None
    naam = naam.strip()
    sleutel = f"{schooljaar}:{naam.lower()}"  # ADR-017: schooljaar plus naam in kleine letters
    if not naam.isprintable() or not 1 <= len(naam) <= MAX_NAAM or len(sleutel) > MAX_SLEUTEL:
        return None
    return sleutel, naam, van, tot


def _bestaand(sleutels):
    """De rijen met deze sleutels, per sleutel."""
    rijen = db.session.execute(
        select(
            Vakantie.bron_sleutel, Vakantie.herkomst, Vakantie.naam, Vakantie.van, Vakantie.tot
        ).where(Vakantie.bron_sleutel.in_(sleutels))
    )
    return {r.bron_sleutel: r for r in rijen}


def _taakrun(taak, status, aantallen=None, foutmelding=None):
    nu = accounts.nu()
    db.session.execute(
        insert(Taakrun).values(
            taak=taak,
            status=status,
            gestart_op=nu,
            beeindigd_op=nu,
            aantallen=aantallen or {},
            foutmelding=foutmelding,
        )
    )


@bp.put("/bronnen/vakanties")
@token_vereist("vakanties:importeren")
def vakanties_importeren():
    """Neemt de vakanties van één schooljaar over: nieuw toevoegen, een gelezen rij bijwerken.

    Een rij met herkomst `hand`, `aangepast` of `verwijderd` raakt de import niet. Een rij zonder
    verschil telt als overgeslagen: `bijgewerkt` is wat echt veranderde.
    """
    invoer = _json()
    if not isinstance(invoer, dict) or set(invoer) != {"schooljaar", "vakanties"}:
        abort(422)
    schooljaar, lijst = invoer["schooljaar"], invoer["vakanties"]
    if (
        not isinstance(schooljaar, str)
        or not SCHOOLJAAR.fullmatch(schooljaar)
        or int(schooljaar[5:]) != int(schooljaar[:4]) + 1
        or not isinstance(lijst, list)
        or not 1 <= len(lijst) <= MAX_VAKANTIES
    ):
        abort(422)

    tellers = {
        "ontvangen": len(lijst),
        "nieuw": 0,
        "bijgewerkt": 0,
        "overgeslagen": 0,
        "ongeldig": 0,
    }
    geldig = {}
    for rij in lijst:
        gelezen = _vakantie(rij, schooljaar)
        if gelezen is None or gelezen[0] in geldig:  # een tweede met dezelfde sleutel is ongeldig
            tellers["ongeldig"] += 1
        else:
            geldig[gelezen[0]] = gelezen[1:]

    bestaand = _bestaand(list(geldig))
    for sleutel, (naam, van, tot) in geldig.items():
        oud = bestaand.get(sleutel)
        if oud is None:
            gelukt = db.session.execute(
                insert(Vakantie)
                .values(naam=naam, van=van, tot=tot, herkomst="import", bron_sleutel=sleutel)
                .on_conflict_do_nothing(index_elements=["bron_sleutel"])
                .returning(Vakantie.bron_sleutel)
            ).first()
            soort = "nieuw"
        elif oud.herkomst == "import" and (oud.naam, oud.van, oud.tot) != (naam, van, tot):
            # Het WHERE herhaalt de herkomst: een bewerker die tussen lezen en schrijven wijzigt, wint.
            gelukt = db.session.execute(
                update(Vakantie)
                .where(Vakantie.bron_sleutel == sleutel, Vakantie.herkomst == "import")
                .values(naam=naam, van=van, tot=tot)
                .returning(Vakantie.bron_sleutel)
            ).first()
            soort = "bijgewerkt"
        else:
            gelukt = None
        tellers[soort if gelukt else "overgeslagen"] += 1

    _taakrun(BRONNEN["rijksoverheid"][1], "geslaagd", tellers)
    db.session.commit()
    return tellers


def _recht_van_bron(bron):
    # Een onbekende bron krijgt een recht dat geen token heeft: 403, geen toegang voor elk geldig token.
    return BRONNEN[bron][0] if bron in BRONNEN else "bron:onbekend"


@bp.post("/bronnen/<bron>/lezen-mislukt")
@token_vereist(_recht_van_bron)
def lezen_mislukt(bron):
    """Legt een mislukte lezing vast als run in `taakrun`; `/status` toont de reden."""
    invoer = _json()
    if (
        bron not in BRONNEN
        or not isinstance(invoer, dict)
        or set(invoer) != {"reden"}
        or invoer["reden"] not in REDENEN
    ):
        abort(422)
    _taakrun(BRONNEN[bron][1], "mislukt", foutmelding=invoer["reden"])
    db.session.commit()
    return {}, 201
