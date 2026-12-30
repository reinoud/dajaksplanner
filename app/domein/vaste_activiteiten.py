"""Vaste activiteiten beheren (ADR-016, ADR-015): lezen van het formulier, opslaan en verwijderen.

Elke functie die schrijft, neemt eerst het slot voor ideeën (`ideeen.slot`, ADR-016) en commit zelf
met haar logregels (actiecodes als letterlijke tekst, zie tests/test_log.py). Opslaan en verwijderen rekenen de ideeën van de vaste activiteit meteen opnieuw
uit (`app.domein.ideeen`). De fouten van het formulier staan per veld in `Ongeldig`.
"""

import re
from dataclasses import dataclass

from sqlalchemy import delete, select

from app.domein import ideeen, keuzes, log
from app.domein.vaste_gegevens import MAX_ID, Onbekend, Ongeldig, _datum, _json, _tijd
from app.models import Activiteit, VasteActiviteit, VasteActiviteitDatum, db
from app.planregels import CURSUSTIJDEN, TIJDWISSELS, VARIANTEN

SOORTEN = {
    "open_dag": "Open dag",
    "cursus_beginners": "Cursus beginners",
    "cursus_gevorderden": "Cursus gevorderden",
    "training": "Zwembadtraining",
    "techniektraining": "Techniektraining",
    "thema_avond": "Themaavond",
    "overig": "Overig",
}
VORMEN = {
    "maanddag": "Maanddag, zoals de derde dinsdag van maart",
    "relatief": "Relatief, een aantal dagen voor of na een andere vaste activiteit of het begin van de zomer- of wintertijd",
    "reeks": "Reeks, een aantal keer dezelfde weekdag",
    "datum": "Eigen datum per jaar",
}
MAANDEN = {
    str(i): m
    for i, m in enumerate(
        (
            "januari",
            "februari",
            "maart",
            "april",
            "mei",
            "juni",
            "juli",
            "augustus",
            "september",
            "oktober",
            "november",
            "december",
        ),
        1,
    )
}
WEEKDAGEN = {
    str(i): d
    for i, d in enumerate(
        ("maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag")
    )
}
NUMMERS = {"1": "eerste", "2": "tweede", "3": "derde", "4": "vierde", "-1": "laatste"}
VARIANT_LABELS = {v: v.capitalize() for v in VARIANTEN}
NIVEAUS = {"0": "0 (geen kano-teken)", "1": "1", "2": "2", "3": "3"}  # ADR-012, ADR-016
MAX_DAGEN, MAX_REEKS, MAX_VERSCHIL, MAX_DATUMS = 60, 26, 366, 50
LESSOORTEN = ideeen.LESSOORTEN
PARAMETERS = ("maand", "weekdag", "n", "aantal", "stap", "basis_id", "basis_wissel", "verschil")
# De kolommen die bij verwijderen in het log staan, naast de lege waarden die we weglaten.
LOG_KOLOMMEN = (
    "naam", "commissie", "soort", "vorm", "dagen", "beschrijving", "niveau", "overslaan",
    "begin", "eind", "variant", *PARAMETERS, *keuzes.KEUZES,
)  # fmt: skip


class Geweigerd(Exception):
    """De handeling mag niet; `uitleg` zegt waarom."""

    def __init__(self, uitleg):
        super().__init__(uitleg)
        self.uitleg = uitleg


@dataclass(frozen=True)
class Veld:
    naam: str
    label: str
    type: str  # text, number, time, textarea, select of checkbox
    opties: dict | None = None
    hulp: str = ""
    verplicht: bool = False  # alleen de velden die elke vorm nodig heeft


VELDEN = (
    Veld("naam", "Naam", "text", verplicht=True),
    Veld("commissie", "Commissie", "text", verplicht=True),
    Veld("soort", "Soort", "select", SOORTEN, verplicht=True),
    Veld("vorm", "Vorm", "select", VORMEN, verplicht=True),
    Veld("dagen", "Aantal dagen", "number", hulp="Een activiteit van een weekend duurt 2 dagen.", verplicht=True),
    Veld("begin", "Begintijd", "time", hulp="Laat begin en eind leeg voor een hele dag."),
    Veld("eind", "Eindtijd", "time", hulp="Bij meer dagen: de tijd op de laatste dag."),
    Veld("beschrijving", "Beschrijving", "textarea"),
    Veld("niveau", "Niveau", "select", NIVEAUS, hulp="Het aantal kano-tekens op de site; 0 is geen teken."),
    Veld("overslaan", "Vakanties en lange weekenden overslaan", "checkbox",
         hulp="Valt de datum erin, dan schuift de activiteit per week op. Geldt niet bij een "
              "cursus, een training en de vorm datum."),
    Veld("variant", "Variant van de cursus", "select", VARIANT_LABELS,
         hulp="Alleen bij een cursus; de tijden volgen de variant. Een training is altijd op zaterdag."),
    Veld("maand", "Maand", "select", MAANDEN, hulp="Bij de vormen maanddag en reeks."),
    Veld("weekdag", "Weekdag", "select", WEEKDAGEN,
         hulp="Bij maanddag en reeks. Bij relatief mag je een weekdag kiezen: de eerstvolgende "
              "dag van die weekdag, op of na de berekende dag."),
    Veld("n", "Welke keer in de maand", "select", NUMMERS, hulp="Bij de vormen maanddag en reeks."),
    Veld("aantal", "Aantal keer", "number", hulp="Bij de vorm reeks."),
    Veld("stap", "Stap in weken", "number", hulp="Bij de vorm reeks: 1 is elke week."),
    Veld("basis_id", "Rekent vanaf", "select",
         hulp="Bij de vorm relatief: het begin van de zomertijd of wintertijd, of een andere vaste activiteit."),
    Veld("verschil", "Dagen erna (of ervoor, met min)", "number", hulp="Bij de vorm relatief."),
    Veld("datums", "Datums", "textarea",
         hulp="Bij de vorm datum: één datum per regel als jjjj-mm-dd, hooguit één per jaar. "
              "Zonder datum voor een jaar komt er in dat jaar geen idee."),
)  # fmt: skip


# Het lezen van een veld: tekst uit het formulier naar een waarde, of een ValueError met uitleg.


def _tekst(invoer, max_lengte, verplicht, meerregelig=False):
    waarde = invoer.strip()
    if not waarde and verplicht:
        raise ValueError("Vul dit veld in.")
    if len(waarde) > max_lengte:
        raise ValueError(f"Gebruik hooguit {max_lengte} tekens.")
    if not all(c.isprintable() or (meerregelig and c in "\r\n") for c in waarde):
        raise ValueError("Gebruik alleen letters, cijfers en leestekens.")
    return waarde


def _niveau(invoer):
    """Het niveau als getal van 0 tot en met 3; een leeg veld is 0."""
    return int(_keuze(invoer or "0", NIVEAUS))


def _getal(invoer, laag, hoog):
    invoer = invoer.strip()
    if not re.fullmatch(r"-?[0-9]{1,6}", invoer) or not laag <= int(invoer) <= hoog:
        raise ValueError(f"Vul een heel getal in van {laag} tot en met {hoog}.")
    return int(invoer)


def _keuze(invoer, opties):
    if invoer not in opties:
        raise ValueError("Kies een van de mogelijkheden.")
    return invoer


def _datums(invoer):
    """De datums per jaar uit één datum per regel; twee in één jaar is een fout."""
    regels = [r.strip() for r in invoer.splitlines() if r.strip()]
    if len(regels) > MAX_DATUMS:
        raise ValueError(f"Vul hooguit {MAX_DATUMS} datums in.")
    uit = {}
    for nummer, regel in enumerate(regels, 1):
        try:
            dag = _datum(regel)
        except ValueError as fout:
            raise ValueError(f"Regel {nummer}: {fout} Gebruik jjjj-mm-dd.") from None
        if dag.year in uit:
            raise ValueError(f"Regel {nummer}: er staat al een datum in {dag.year}.")
        uit[dag.year] = dag
    return uit


def _basis(invoer, eigen_id):
    """Het id van de vaste activiteit waarvan deze afhangt, of de tijdwissel als tekst; een kring, ook
    via een tussenstap, mag niet."""
    if invoer in TIJDWISSELS:
        return invoer
    id_ = int(invoer) if re.fullmatch(r"[0-9]{1,9}", invoer) else 0
    basis = db.session.get(VasteActiviteit, id_) if 0 < id_ <= MAX_ID else None
    if basis is None:
        raise ValueError(
            "Kies het begin van de zomertijd of wintertijd, of een bestaande vaste activiteit."
        )
    gezien = set()
    while basis is not None:
        if basis.id == eigen_id or basis.id in gezien:
            raise ValueError("Een kring: die activiteit rekent zelf (via andere) vanaf deze.")
        gezien.add(basis.id)
        basis = db.session.get(VasteActiviteit, basis.basis_id) if basis.basis_id else None
    return id_


def lees(invoer, eigen_id=None, oud=None):
    """De waarden voor `VasteActiviteit` en de datums per jaar, of `Ongeldig` met een uitleg per veld.

    `oud` is de opgeslagen vaste activiteit bij een wijziging: haar keuzes voor WordPress mogen blijven staan.
    """
    fouten = {}

    def veld(naam, functie, *args):
        try:
            return functie(invoer.get(naam, "").strip(), *args)
        except ValueError as fout:
            fouten[naam] = str(fout)

    waarden = {
        "naam": veld("naam", _tekst, 100, True),
        "commissie": veld("commissie", _tekst, 100, True),
        "soort": veld("soort", _keuze, SOORTEN),
        "vorm": veld("vorm", _keuze, VORMEN),
        "dagen": veld("dagen", _getal, 1, MAX_DAGEN),
        "beschrijving": veld("beschrijving", _tekst, 2000, False, True),
        "niveau": veld("niveau", _niveau),
        "overslaan": invoer.get("overslaan") == "ja",
        "begin": None,
        "eind": None,
        "variant": None,
        **dict.fromkeys(PARAMETERS),
        **keuzes.lees(invoer, oud, fouten),
    }
    soort, vorm = waarden["soort"], waarden["vorm"]
    datums = {}
    if vorm == "datum":  # een eigen datum is een bewuste keuze en schuift nooit (ADR-016 v1.7.0)
        waarden["overslaan"] = False

    if soort in LESSOORTEN:  # vier lessen, één activiteit; de kalender rekent de lessen uit
        if vorm == "reeks":
            fouten["vorm"] = "Een cursus of training is één activiteit en geen reeks."
        if waarden["dagen"] not in (1, None):
            fouten["dagen"] = "Een cursus of training duurt één dag."
        waarden["overslaan"] = False
        waarden["variant"] = (
            "zaterdag" if soort == "training" else veld("variant", _keuze, VARIANTEN)
        )
    if soort in LESSOORTEN - {"training"}:
        if waarden["variant"]:
            waarden["begin"], waarden["eind"] = CURSUSTIJDEN[waarden["variant"]]
    else:
        begin, eind = invoer.get("begin", "").strip(), invoer.get("eind", "").strip()
        if bool(begin) != bool(eind):
            fouten["eind" if begin else "begin"] = "Vul begin en eind in, of laat beide leeg."
        elif begin:
            waarden["begin"], waarden["eind"] = veld("begin", _tijd), veld("eind", _tijd)
            korter = waarden["begin"] and waarden["eind"] and waarden["dagen"] == 1
            if korter and waarden["begin"] >= waarden["eind"]:
                fouten["eind"] = "Het eind ligt niet na het begin."

    def nodig(naam, functie, *args):  # een parameter die de gekozen vorm vraagt
        if not invoer.get(naam, "").strip():
            fouten[naam] = f"Vul dit veld in voor de vorm {vorm}."
        else:
            waarden[naam] = veld(naam, functie, *args)

    if vorm in ("maanddag", "reeks"):
        nodig("maand", _keuze, MAANDEN)
        nodig("weekdag", _keuze, WEEKDAGEN)
        nodig("n", _keuze, NUMMERS)
    if vorm == "reeks":
        nodig("aantal", _getal, 1, MAX_REEKS)
        nodig("stap", _getal, 1, MAX_REEKS)
    if vorm == "relatief":
        nodig("verschil", _getal, -MAX_VERSCHIL, MAX_VERSCHIL)
        basis = veld("basis_id", _basis, eigen_id)
        waarden["basis_wissel" if basis in TIJDWISSELS else "basis_id"] = basis
        if invoer.get("weekdag", "").strip():
            waarden["weekdag"] = veld("weekdag", _keuze, WEEKDAGEN)
    if vorm == "datum":
        datums = veld("datums", _datums) or {}
    for naam in ("maand", "weekdag", "n"):  # de keuzelijsten geven tekst; de database wil getallen
        if isinstance(waarden[naam], str):
            waarden[naam] = int(waarden[naam])
    if fouten:
        raise Ongeldig(fouten)
    return waarden, datums


# Lezen


def vind(va_id, vergrendel=False):
    """De vaste activiteit met dit id, of `Onbekend`; met `vergrendel` tot de commit."""
    va = (
        db.session.get(VasteActiviteit, va_id, with_for_update=vergrendel)
        if 0 < va_id <= MAX_ID
        else None
    )
    if va is None:
        raise Onbekend
    return va


def lijst():
    return db.session.scalars(
        select(VasteActiviteit).order_by(VasteActiviteit.naam, VasteActiviteit.id)
    ).all()


def datums_van(va_id):
    """De ingevoerde datums per jaar van een vaste activiteit met de vorm `datum`."""
    rijen = db.session.scalars(
        select(VasteActiviteitDatum).where(VasteActiviteitDatum.vaste_activiteit_id == va_id)
    )
    return {r.jaar: r.datum for r in rijen}


def komende_ideeen(va_id):
    """De activiteiten van deze vaste activiteit vanaf vandaag, op datum, ter controle in het scherm."""
    return db.session.scalars(
        select(Activiteit)
        .where(Activiteit.vaste_activiteit_id == va_id, Activiteit.datum >= ideeen.vandaag())
        .order_by(Activiteit.datum, Activiteit.id)
        .limit(100)
    ).all()


def afhankelijken(va_id):
    """De vaste activiteiten met de vorm `relatief` die direct vanaf deze rekenen."""
    return db.session.scalars(
        select(VasteActiviteit)
        .where(VasteActiviteit.basis_id == va_id, VasteActiviteit.vorm == "relatief")
        .order_by(VasteActiviteit.naam)
    ).all()


def invoer_van(va):
    """De formulierwaarden van een opgeslagen vaste activiteit."""
    uit = {}
    for v in VELDEN:
        if v.naam == "datums":
            uit[v.naam] = "\n".join(d.isoformat() for _, d in sorted(datums_van(va.id).items()))
            continue
        waarde = (va.basis_wissel or va.basis_id) if v.naam == "basis_id" else getattr(va, v.naam)
        if v.type == "checkbox":
            uit[v.naam] = "ja" if waarde else ""
        elif waarde is None:
            uit[v.naam] = ""
        else:
            uit[v.naam] = waarde.strftime("%H:%M") if v.type == "time" else str(waarde)
    return uit | keuzes.van(va)


def _verwijzing(va):
    return [f"vaste_activiteit:{va.id}"]


def _datums_json(datums):
    return [d.isoformat() for _, d in sorted(datums.items())]


def _zet_datums(va_id, datums):
    db.session.execute(
        delete(VasteActiviteitDatum).where(VasteActiviteitDatum.vaste_activiteit_id == va_id)
    )
    db.session.add_all(
        VasteActiviteitDatum(vaste_activiteit_id=va_id, jaar=j, datum=d) for j, d in datums.items()
    )


# Schrijven


def toevoegen(actor, invoer):
    """Slaat een nieuwe vaste activiteit op en rekent haar ideeën uit. Geeft de rij."""
    ideeen.slot()
    waarden, datums = lees(invoer)
    va = VasteActiviteit(**waarden)
    db.session.add(va)
    db.session.flush()
    _zet_datums(va.id, datums)
    gegevens = {
        n: {"oud": None, "nieuw": _json(w)} for n, w in waarden.items() if w not in (None, [])
    }
    if datums:
        gegevens["datums"] = {"oud": [], "nieuw": _datums_json(datums)}
    log.schrijf(actor, "vaste_activiteit.toegevoegd", _verwijzing(va), gegevens)
    db.session.flush()
    ideeen.herreken(actor, [va.id], ideeen.vandaag())
    db.session.commit()
    return va


def wijzigen(actor, va_id, invoer):
    """Wijzigt een vaste activiteit. Rekent altijd opnieuw uit (ook na een wijziging van een vakantie);
    de logregel `gewijzigd` komt alleen als er iets veranderde."""
    ideeen.slot()
    va = vind(va_id, vergrendel=True)
    waarden, datums = lees(invoer, va.id, va)
    gegevens = {
        n: {"oud": _json(getattr(va, n)), "nieuw": _json(w)}
        for n, w in waarden.items()
        if getattr(va, n) != w
    }
    oud_datums = datums_van(va.id)
    if datums != oud_datums:
        gegevens["datums"] = {"oud": _datums_json(oud_datums), "nieuw": _datums_json(datums)}
        _zet_datums(va.id, datums)
    for n in gegevens.keys() & waarden.keys():
        setattr(va, n, waarden[n])
    if gegevens:
        log.schrijf(actor, "vaste_activiteit.gewijzigd", _verwijzing(va), gegevens)
    db.session.flush()
    ideeen.herreken(actor, [va.id], ideeen.vandaag())
    db.session.commit()


def verwijderen(actor, va_id):
    """Verwijdert een vaste activiteit en haar toekomstige ideeën die nog idee zijn zonder eigen datum.

    Andere activiteiten blijven, zonder koppeling. Hangt een `relatief` van haar af, dan `Geweigerd`.
    """
    ideeen.slot()
    va = vind(va_id, vergrendel=True)
    if hangen := afhankelijken(va.id):
        namen = ", ".join(a.naam for a in hangen)
        raise Geweigerd(
            f"{va.naam} kan niet weg: {namen} rekent vanaf deze activiteit. "
            "Wijzig of verwijder die eerst."
        )
    weg = db.session.execute(
        delete(Activiteit)
        .where(
            Activiteit.vaste_activiteit_id == va.id,
            Activiteit.status == "idee",
            Activiteit.eigen_datum.is_(False),
            Activiteit.datum >= ideeen.vandaag(),
        )
        .returning(Activiteit.id)
    ).all()
    gegevens = {
        n: {"oud": _json(getattr(va, n)), "nieuw": None}
        for n in LOG_KOLOMMEN
        if getattr(va, n) not in (None, [])
    }
    gegevens["ideeen_verwijderd"] = len(weg)
    log.schrijf(actor, "vaste_activiteit.verwijderd", _verwijzing(va), gegevens)
    db.session.delete(va)
    db.session.commit()
