"""Kalender, activiteiten en het planningslog (M2-08, ADR-002, ADR-006, ADR-015, ADR-016).

Namen zijn verzonnen: beheerder Bram, bewerker Wies, kijker Kees. De routes draaien als databaserol
planner_web (`web_rol`). De klok staat op 2026-12-01: de kalender loopt dan van 2026-12-01 tot en met
2028-05-31.
"""

import re
from datetime import UTC, date, datetime, time

import pytest
from sqlalchemy import any_, create_engine, event, select, text
from sqlalchemy.exc import ProgrammingError

from app.domein import activiteiten, ideeen, log
from app.domein import kalender as kal
from app.models import Activiteit, Logregel, VasteActiviteit, db
from tests.hulp import csrf, post
from tests.test_rollen import ingelogd
from tests.test_vaste_activiteiten import DERDE_DINSDAG, GROOT

EIGEN = {
    "naam": "Proefles vlakwater",
    "commissie": "Opleidingen",
    "soort": "overig",
    "datum": "2027-03-16",
    "einddatum": "",
    "begin": "10:00",
    "eind": "12:00",
    "beschrijving": "Een korte kennismaking.",
    "niveau": "",
}
CURSUS = {
    "naam": "Kennismakingscursus",
    "commissie": "Opleidingen",
    "soort": "cursus_beginners",
    "variant": "zaterdag",
    "datum": "2027-02-06",  # een zaterdag
}


@pytest.fixture
def wies(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Wies", "bewerker")


@pytest.fixture
def bram(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Bram", "beheerder")


@pytest.fixture
def kees(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Kees", "kijker")


@pytest.fixture
def eigenaar(gemigreerde_db):
    """Een verbinding als eigenaar: zet gegevens klaar die een rol zelf niet mag zetten."""
    engine = create_engine(gemigreerde_db)

    def voer_uit(sql, **p):
        with engine.begin() as c:
            return c.execute(text(sql), p)

    yield voer_uit
    engine.dispose()


def voeg_toe(client, **wijziging):
    """Voegt een eigen activiteit toe en geeft haar id."""
    antwoord = post(
        client, "/activiteiten/toevoegen", {**EIGEN, **wijziging}, "/activiteiten/nieuw"
    )
    assert antwoord.status_code == 302, antwoord.text
    return int(antwoord.headers["Location"].rsplit("/", 1)[1])


def rij(web_rol, activiteit_id):
    with web_rol.app_context():
        a = db.session.get(Activiteit, activiteit_id)
        db.session.expunge(a)
        return a


def logregels(web_rol, *voorwaarden):
    with web_rol.app_context():
        zoek = select(Logregel).where(*voorwaarden).order_by(Logregel.id)
        regels = db.session.scalars(zoek).all()
        db.session.expunge_all()
        return regels


def acties(web_rol, activiteit_id):
    regels = logregels(web_rol, any_(Logregel.verwijzingen) == f"activiteit:{activiteit_id}")
    return [r.actie for r in regels]


def vaste_idee(wies, web_rol):
    """Een vaste activiteit (derde dinsdag van maart) en het eerste idee ervan; geeft (va_id, idee_id)."""
    antwoord = post(wies, "/vaste-activiteiten", DERDE_DINSDAG)
    va_id = int(antwoord.headers["Location"].rsplit("/", 1)[1])
    with web_rol.app_context():
        idee = db.session.scalars(
            select(Activiteit)
            .where(Activiteit.vaste_activiteit_id == va_id)
            .order_by(Activiteit.datum)
        ).first()
        return va_id, idee.id


def formulier_van(web_rol, activiteit_id, **wijziging):
    with web_rol.app_context():
        return {**activiteiten.invoer_van(db.session.get(Activiteit, activiteit_id)), **wijziging}


# De kalender zelf, zonder database


def regel(soort, van, tot=None, tekst="x", tijd="", les=None):
    return kal.Regel(soort, van, tot or van, tekst, tijd, 1 if soort == "activiteit" else None,
                     "idee" if soort == "activiteit" else None, les)  # fmt: skip


def test_het_venster_loopt_van_de_eerste_van_de_maand_tot_de_laatste_van_de_18e():
    assert kal.venster(date(2026, 12, 17)) == (date(2026, 12, 1), date(2028, 5, 31))
    assert kal.venster(date(2027, 1, 1)) == (date(2027, 1, 1), date(2028, 6, 30))
    assert len(kal.maanden(*kal.venster(date(2026, 12, 17)))) == 18


def test_een_maand_begint_op_de_juiste_weekdag_en_telt_de_juiste_dagen():
    maanden = kal.bouw(date(2026, 12, 1), date(2027, 2, 28), [])
    assert [len(m.dagen) for m in maanden] == [31, 31, 28]
    # 1 december 2026 is een dinsdag, 1 januari 2027 een vrijdag: de rijen beginnen met lege plaatsen.
    assert maanden[0].weken[0][:2] == [None, maanden[0].dagen[0]]
    assert maanden[1].weken[0][:5] == [None] * 4 + [maanden[1].dagen[0]]
    assert all(len(w) == 7 for m in maanden for w in m.weken)
    assert maanden[1].dagen[0].datum == date(2027, 1, 1)  # de maand over de jaargrens


def test_een_regel_van_meer_dagen_staat_op_elke_dag_en_in_de_lijst_van_elke_maand():
    vakantie = regel("vakantie", date(2026, 12, 28), date(2027, 1, 3))
    activiteit = regel("activiteit", date(2027, 1, 31), date(2027, 2, 1), tekst="kamp")
    dec, jan, feb = kal.bouw(date(2026, 12, 1), date(2027, 2, 28), [vakantie, activiteit])
    assert [d.datum.day for d in dec.dagen if vakantie in d.regels] == [28, 29, 30, 31]
    assert [d.datum.day for d in jan.dagen if vakantie in d.regels] == [1, 2, 3]
    assert vakantie in dec.regels and vakantie in jan.regels and vakantie not in feb.regels
    assert activiteit in jan.regels and activiteit in feb.regels
    assert jan.dagen[30].klassen == ["idee"] and feb.dagen[0].klassen == ["idee"]


def test_tochten_en_lange_weekenden_staan_alleen_in_het_raster():
    regels = [
        regel("tocht", date(2026, 12, 8), tekst="t"),
        regel("lang_weekend", date(2026, 12, 25), date(2026, 12, 27), tekst="l"),
    ]
    (maand,) = kal.bouw(date(2026, 12, 1), date(2026, 12, 31), regels)
    assert maand.regels == []
    assert maand.dagen[7].klassen == ["tocht"]
    assert [d.klassen for d in maand.dagen[24:27]] == [["lang_weekend"]] * 3


def test_regels_buiten_het_venster_vallen_af_en_de_volgorde_in_de_lijst_is_vast():
    dag = date(2026, 12, 25)
    regels = [
        regel("activiteit", dag, tekst="a"),
        regel("feestdag", dag, tekst="f"),
        regel("activiteit", date(2026, 11, 20)),
        regel("activiteit", date(2027, 1, 5)),
    ]
    (maand,) = kal.bouw(date(2026, 12, 1), date(2026, 12, 31), regels)
    assert [r.tekst for r in maand.regels] == ["f", "a"]


def test_een_cursus_geeft_vier_lessen_met_dezelfde_activiteit():
    a = Activiteit(
        id=7, soort="cursus_beginners", variant="zaterdag", datum=date(2027, 2, 6),
        einddatum=date(2027, 2, 6), naam="Kennismakingscursus", status="idee",
        begin=time(9), eind=time(12),
    )  # fmt: skip
    regels = kal.activiteit_regels(a)
    assert [r.van.isoformat() for r in regels] == [
        "2027-02-06",
        "2027-02-13",
        "2027-02-20",
        "2027-02-27",
    ]
    assert {r.activiteit_id for r in regels} == {7}
    assert [r.les for r in regels] == [1, 2, 3, 4]


# De kalender in het scherm


def zet_gegevens_klaar(eigenaar):
    eigenaar(
        "INSERT INTO vakantie (naam, van, tot, herkomst, bron_sleutel) VALUES "
        "('Zomerpauze', '2027-07-03', '2027-09-05', 'hand', NULL), "
        "('Verdwenen pauze', '2027-10-16', '2027-10-24', 'verwijderd', 'bron-1')"
    )
    eigenaar(
        "INSERT INTO feestdag (jaar, soort, naam, datum, herkomst) VALUES "
        "(2027, 'kerst', 'Eerste kerstdag', '2027-12-25', 'berekend'), "
        "(2027, 'oud', 'Verwijderde feestdag', '2027-05-05', 'verwijderd')"
    )
    eigenaar(
        "INSERT INTO evenement (naam, van, tot, herkomst) VALUES "
        "('Stadsfeest', '2027-05-08', '2027-05-09', 'hand')"
    )
    eigenaar(
        "INSERT INTO wekelijkse_tocht (naam, weekdag, begin, eind, periode) VALUES "
        "('Dinsdagtocht', 1, '19:00', '21:00', 'hele_jaar')"
    )


def test_kees_ziet_18_maanden_met_alles_behalve_evenementen_en_verwijderde_rijen(
    wies, kees, web_rol, eigenaar
):
    zet_gegevens_klaar(eigenaar)
    eigen = voeg_toe(wies)
    cursus = voeg_toe(wies, **CURSUS)

    antwoord = kees.get("/kalender")

    assert antwoord.status_code == 200
    html = antwoord.text
    assert len(re.findall(r'href="#maand-\d{4}-\d{2}"', html)) == 18
    assert 'id="maand-2026-12"' in html and 'id="maand-2028-05"' in html
    assert 'id="maand-2028-06"' not in html
    for tekst in ("Proefles vlakwater", "Zomerpauze", "Eerste kerstdag", "Dinsdagtocht", "Pasen"):
        assert tekst in html, tekst
    # Evenementen staan er niet in en rijen met herkomst verwijderd tellen niet mee.
    assert "Stadsfeest" not in html
    assert "Verdwenen pauze" not in html and "Verwijderde feestdag" not in html
    # Een status staat als tekst en als kleurklasse; een cursus staat als vier lessen op één activiteit.
    assert 'class="pl-status pl-status--idee">Idee<' in html
    assert html.count(f'href="/activiteiten/{cursus}"') == 4
    assert [int(n) for n in re.findall(r"les (\d) van 4", html)] == [1, 2, 3, 4]
    assert f'href="/activiteiten/{eigen}"' in html
    # De kijker mag lezen maar niets toevoegen.
    assert "Activiteit toevoegen" not in html
    assert "Activiteit toevoegen" in wies.get("/kalender").text


def test_de_kalender_toont_geen_activiteit_van_voor_deze_maand(wies, kees):
    voeg_toe(wies, naam="Oude proefles", datum="2026-11-17")
    voeg_toe(wies, naam="Nieuwe proefles", datum="2026-12-01")

    html = kees.get("/kalender").text

    assert "Nieuwe proefles" in html and "Oude proefles" not in html


# Een eigen activiteit toevoegen


def test_wies_voegt_een_eigen_activiteit_toe_als_idee_met_een_logregel(wies, web_rol):
    activiteit_id = voeg_toe(wies)

    a = rij(web_rol, activiteit_id)
    assert (a.status, a.vaste_activiteit_id, a.jaar, a.volgnummer) == ("idee", None, 2027, 1)
    assert (a.eigen_datum, a.begin, a.eind) == (False, time(10), time(12))
    assert a.einddatum == a.datum == date(2027, 3, 16)
    [regel] = logregels(web_rol, Logregel.actie == "activiteit.toegevoegd")
    assert (regel.actor_naam, regel.actor_rol, regel.verwijzingen) == (
        "Wies", "bewerker", [f"activiteit:{activiteit_id}"],
    )  # fmt: skip
    assert regel.gegevens["naam"] == {"oud": None, "nieuw": "Proefles vlakwater"}
    assert wies.get(f"/activiteiten/{activiteit_id}").status_code == 200


def test_een_activiteit_van_meer_dagen_en_een_beheerder_mag_ook_toevoegen(bram, web_rol):
    activiteit_id = voeg_toe(bram, datum="2027-06-04", einddatum="2027-06-06", begin="", eind="")

    a = rij(web_rol, activiteit_id)
    assert (a.datum, a.einddatum, a.begin) == (date(2027, 6, 4), date(2027, 6, 6), None)
    [regel] = logregels(web_rol, Logregel.actie == "activiteit.toegevoegd")
    assert regel.actor_rol == "beheerder"


def test_een_cursus_met_de_verkeerde_weekdag_geeft_een_melding_bij_het_veld(wies, web_rol):
    antwoord = post(
        wies, "/activiteiten/toevoegen", {**CURSUS, "datum": "2027-02-07"}, "/activiteiten/nieuw"
    )  # een zondag

    assert antwoord.status_code == 422
    assert 'id="nieuw-datum-fout"' in antwoord.text
    assert "Deze datum is een zondag; de variant zaterdag begint op een zaterdag." in antwoord.text
    assert (
        'value="2027-02-07"' in antwoord.text
    )  # de datum schuift niet stil op en de invoer blijft
    assert logregels(web_rol, Logregel.actie == "activiteit.toegevoegd") == []
    with web_rol.app_context():
        assert db.session.scalars(select(Activiteit)).all() == []


def test_een_cursus_krijgt_de_tijden_van_de_variant_en_een_training_zijn_eigen_tijd(wies, web_rol):
    cursus = voeg_toe(wies, **CURSUS, begin="01:00", eind="02:00")
    training = voeg_toe(wies, naam="Zwemles", soort="training", variant="", datum="2027-02-06")

    assert (rij(web_rol, cursus).begin, rij(web_rol, cursus).eind) == (time(9), time(12))
    assert rij(web_rol, training).variant == "zaterdag"
    assert rij(web_rol, training).begin == time(10)
    html = wies.get(f"/activiteiten/{cursus}").text
    assert [int(d) for d in re.findall(r"(\d+) feb 2027", html)] == [6, 13, 20, 27]


@pytest.mark.parametrize(
    ("wijziging", "veld", "uitleg"),
    [
        ({"naam": ""}, "naam", "Vul dit veld in."),
        ({"commissie": "x" * 101}, "commissie", "Gebruik hooguit 100 tekens."),
        ({"soort": "onzin"}, "soort", "Kies een van de mogelijkheden."),
        ({"datum": "2027-02-30"}, "datum", "Deze datum bestaat niet."),
        ({"datum": ""}, "datum", "Kies een datum."),
        ({"einddatum": "2027-03-15"}, "einddatum", "De einddatum ligt voor de datum."),
        ({"einddatum": "2027-08-01"}, "einddatum", "Een activiteit duurt hooguit 60 dagen."),
        ({"begin": "10:00", "eind": ""}, "eind", "Vul begin en eind in, of laat beide leeg."),
        ({"eind": "09:00"}, "eind", "Het eind ligt niet na het begin."),
        ({"beschrijving": "x" * 2001}, "beschrijving", "Gebruik hooguit 2000 tekens."),
        ({"soort": "cursus_beginners", "variant": ""}, "variant", "Kies een van de mogelijkheden."),
        ({**CURSUS, "einddatum": "2027-02-13"}, "einddatum", "Een cursus of training begint op één datum"),
    ],
)  # fmt: skip
def test_ongeldige_invoer_geeft_422_met_de_melding_bij_het_veld(
    wies, web_rol, wijziging, veld, uitleg
):
    antwoord = post(wies, "/activiteiten/toevoegen", {**EIGEN, **wijziging}, "/activiteiten/nieuw")

    assert antwoord.status_code == 422
    assert f'id="nieuw-{veld}-fout"' in antwoord.text
    assert uitleg in antwoord.text
    with web_rol.app_context():
        assert db.session.scalars(select(Activiteit)).all() == []


def test_kees_mag_de_kalender_en_een_activiteit_lezen_maar_niets_wijzigen(wies, kees, web_rol):
    activiteit_id = voeg_toe(wies)
    pad = f"/activiteiten/{activiteit_id}"
    token = csrf(kees, "/")

    assert kees.get(pad).status_code == 200
    assert kees.get("/activiteiten/nieuw").status_code == 403
    for doel in (
        "/activiteiten/toevoegen",
        f"{pad}/opslaan",
        f"{pad}/status",
        f"{pad}/verwijderen",
    ):
        antwoord = kees.post(doel, data={**EIGEN, "status": "klaar", "csrf_token": token})
        assert antwoord.status_code == 403, doel
    assert rij(web_rol, activiteit_id).status == "idee"
    html = kees.get(pad).text
    assert "Zet op klaar" not in html and "Opslaan" not in html
    assert "Planningslog van deze activiteit" not in html  # de kijker ziet geen log
    assert "Planningslog van deze activiteit" in wies.get(pad).text


# Wijzigen


def test_wies_wijzigt_een_eigen_idee_met_een_logregel_en_het_jaar_volgt_de_datum(wies, web_rol):
    activiteit_id = voeg_toe(wies)
    pad = f"/activiteiten/{activiteit_id}"

    antwoord = post(
        wies,
        f"{pad}/opslaan",
        formulier_van(web_rol, activiteit_id, datum="2028-01-11", naam="Nieuwe naam"),
        pad,
    )

    assert antwoord.status_code == 302
    a = rij(web_rol, activiteit_id)
    assert (a.naam, a.datum, a.einddatum, a.jaar, a.eigen_datum) == (
        "Nieuwe naam", date(2028, 1, 11), date(2028, 1, 11), 2028, False,
    )  # fmt: skip
    regels = logregels(web_rol, Logregel.actie == "activiteit.gewijzigd")
    assert [r.gegevens["naam"] for r in regels] == [
        {"oud": "Proefles vlakwater", "nieuw": "Nieuwe naam"}
    ]
    assert set(regels[0].gegevens) == {"naam", "datum", "einddatum"}
    assert "eigen_datum" not in regels[0].gegevens


def test_opslaan_zonder_wijziging_van_een_eigen_idee_geeft_geen_logregel(wies, web_rol):
    activiteit_id = voeg_toe(wies)
    pad = f"/activiteiten/{activiteit_id}"

    post(wies, f"{pad}/opslaan", formulier_van(web_rol, activiteit_id), pad)

    assert logregels(web_rol, Logregel.actie == "activiteit.gewijzigd") == []


def test_elke_wijziging_aan_een_idee_van_een_vaste_activiteit_beschermt_het_tegen_herrekenen(
    wies, web_rol
):
    va_id, idee_id = vaste_idee(wies, web_rol)
    oud = rij(web_rol, idee_id)
    assert oud.eigen_datum is False
    pad = f"/activiteiten/{idee_id}"

    # Alleen de beschrijving wijzigt, de datum blijft gelijk.
    antwoord = post(
        wies, f"{pad}/opslaan", formulier_van(web_rol, idee_id, beschrijving="Nieuwe tekst"), pad
    )

    assert antwoord.status_code == 302
    a = rij(web_rol, idee_id)
    assert (a.eigen_datum, a.datum, a.jaar, a.volgnummer) == (
        True,
        oud.datum,
        oud.jaar,
        oud.volgnummer,
    )
    assert a.vaste_activiteit_id == va_id
    [regel] = logregels(web_rol, Logregel.actie == "activiteit.gewijzigd")
    assert regel.gegevens["eigen_datum"] == {"oud": False, "nieuw": True}
    # Een andere weekdag voor de vaste activiteit verschuift de andere ideeën, niet dit idee.
    antwoord = post(
        wies,
        f"/vaste-activiteiten/{va_id}",
        {**DERDE_DINSDAG, "weekdag": "2"},
        f"/vaste-activiteiten/{va_id}",
    )
    assert antwoord.status_code == 302
    assert rij(web_rol, idee_id).datum == oud.datum
    with web_rol.app_context():
        anderen = db.session.scalars(
            select(Activiteit).where(
                Activiteit.vaste_activiteit_id == va_id, Activiteit.id != idee_id
            )
        ).all()
        assert anderen and all(a.datum.weekday() == 2 for a in anderen)


def test_opslaan_zonder_verschil_zet_ook_eigen_datum_bij_een_idee_van_een_vaste_activiteit(
    wies, web_rol
):
    _, idee_id = vaste_idee(wies, web_rol)
    pad = f"/activiteiten/{idee_id}"

    post(wies, f"{pad}/opslaan", formulier_van(web_rol, idee_id), pad)

    assert rij(web_rol, idee_id).eigen_datum is True
    [regel] = logregels(web_rol, Logregel.actie == "activiteit.gewijzigd")
    assert set(regel.gegevens) == {"eigen_datum"}


def test_wijzigen_met_foute_invoer_geeft_422_en_bewaart_niets(wies, web_rol):
    _, idee_id = vaste_idee(wies, web_rol)
    pad = f"/activiteiten/{idee_id}"

    antwoord = post(
        wies, f"{pad}/opslaan", formulier_van(web_rol, idee_id, datum="2027-02-30"), pad
    )

    assert antwoord.status_code == 422
    assert 'id="wijzig-datum-fout"' in antwoord.text
    assert rij(web_rol, idee_id).eigen_datum is False
    assert logregels(web_rol, Logregel.actie == "activiteit.gewijzigd") == []


def test_een_cursus_wijzigen_naar_de_verkeerde_weekdag_geeft_422(wies, web_rol):
    cursus = voeg_toe(wies, **CURSUS)
    pad = f"/activiteiten/{cursus}"

    antwoord = post(wies, f"{pad}/opslaan", formulier_van(web_rol, cursus, datum="2027-02-08"), pad)

    assert antwoord.status_code == 422
    assert "Deze datum is een maandag" in antwoord.text
    assert rij(web_rol, cursus).datum == date(2027, 2, 6)


# Klaar, terug en alleen te lezen


def test_wies_zet_een_idee_op_klaar_en_terug_met_een_logregel_per_wissel(wies, web_rol):
    activiteit_id = voeg_toe(wies)
    pad = f"/activiteiten/{activiteit_id}"

    assert post(wies, f"{pad}/status", {"status": "klaar"}, pad).status_code == 302
    assert rij(web_rol, activiteit_id).status == "klaar"
    assert post(wies, f"{pad}/status", {"status": "idee"}, pad).status_code == 302

    assert rij(web_rol, activiteit_id).status == "idee"
    wissels = logregels(web_rol, Logregel.actie == "activiteit.status_gewijzigd")
    assert [r.gegevens["status"] for r in wissels] == [
        {"oud": "idee", "nieuw": "klaar"},
        {"oud": "klaar", "nieuw": "idee"},
    ]


def test_een_activiteit_die_klaar_is_blijft_alleen_te_lezen_tot_ze_terug_is_op_idee(wies, web_rol):
    activiteit_id = voeg_toe(wies)
    pad = f"/activiteiten/{activiteit_id}"
    post(wies, f"{pad}/status", {"status": "klaar"}, pad)

    html = wies.get(pad).text
    assert "alleen te lezen" in html and "Terug naar idee" in html
    assert (
        "Opslaan" not in html and "Zet op klaar" not in html and "verwijderen" not in html.lower()
    )
    nu = post(wies, f"{pad}/opslaan", formulier_van(web_rol, activiteit_id, naam="Anders"), pad)
    assert nu.status_code == 409
    assert "Zet haar eerst terug naar idee" in nu.text
    assert rij(web_rol, activiteit_id).naam == "Proefles vlakwater"
    weg = post(wies, f"{pad}/verwijderen", {}, pad)
    assert weg.status_code == 409 and rij(web_rol, activiteit_id) is not None
    dubbel = post(wies, f"{pad}/status", {"status": "klaar"}, pad)
    assert dubbel.status_code == 409
    assert len(logregels(web_rol, Logregel.actie == "activiteit.status_gewijzigd")) == 1
    # Terug op idee: wijzigen kan weer.
    post(wies, f"{pad}/status", {"status": "idee"}, pad)
    assert (
        post(
            wies, f"{pad}/opslaan", formulier_van(web_rol, activiteit_id, naam="Anders"), pad
        ).status_code
        == 302
    )


STATUSNAMEN = {"concept": "Concept", "op_de_site": "Op de site"}


@pytest.mark.parametrize("status", ["concept", "op_de_site"])
def test_concept_en_op_de_site_zijn_alleen_te_lezen_zonder_knoppen(
    wies, kees, web_rol, eigenaar, status
):
    activiteit_id = voeg_toe(wies)
    eigenaar("UPDATE activiteit SET status = :s WHERE id = :i", s=status, i=activiteit_id)
    pad = f"/activiteiten/{activiteit_id}"

    # De kijker ziet de status en de uitleg, en geen enkel formulier.
    html_kijker = kees.get(pad).text
    assert "De site is leidend" in html_kijker and STATUSNAMEN[status] in html_kijker
    assert "<form" not in html_kijker.split("<main", 1)[-1] and "Opslaan" not in html_kijker

    html = wies.get(pad).text

    assert "De site is leidend" in html
    assert "Terug naar idee" not in html and "Zet op klaar" not in html and "Opslaan" not in html
    for doel, formulier in (
        ("opslaan", EIGEN),
        ("status", {"status": "idee"}),
        ("verwijderen", {}),
    ):
        antwoord = post(wies, f"{pad}/{doel}", formulier, pad)
        assert antwoord.status_code == 409, doel
    assert rij(web_rol, activiteit_id).status == status


def test_een_onbekende_status_geeft_422_en_een_onbekende_activiteit_404(wies, web_rol):
    activiteit_id = voeg_toe(wies)
    pad = f"/activiteiten/{activiteit_id}"

    assert post(wies, f"{pad}/status", {"status": "concept"}, pad).status_code == 422
    assert post(wies, f"{pad}/status", {}, pad).status_code == 422
    assert rij(web_rol, activiteit_id).status == "idee"
    for doel in ("", "/opslaan", "/status", "/verwijderen"):
        for id_ in ("999999", *GROOT):
            if doel == "":
                assert wies.get(f"/activiteiten/{id_}").status_code == 404, id_
            else:
                antwoord = post(
                    wies, f"/activiteiten/{id_}{doel}", {"status": "klaar", **EIGEN}, pad
                )
                assert antwoord.status_code == 404, (doel, id_)


# Verwijderen


def test_wies_verwijdert_een_eigen_idee_met_een_logregel(wies, web_rol):
    activiteit_id = voeg_toe(wies)
    pad = f"/activiteiten/{activiteit_id}"

    antwoord = post(wies, f"{pad}/verwijderen", {}, pad)

    assert antwoord.status_code == 302
    with web_rol.app_context():
        assert db.session.get(Activiteit, activiteit_id) is None
    [regel] = logregels(web_rol, Logregel.actie == "activiteit.verwijderd")
    assert regel.verwijzingen == [f"activiteit:{activiteit_id}"]
    assert regel.gegevens["naam"] == {"oud": "Proefles vlakwater", "nieuw": None}
    assert regel.gegevens["datum"]["oud"] == "2027-03-16"
    assert wies.get(pad).status_code == 404


def test_een_idee_van_een_vaste_activiteit_kan_niet_weg_en_geeft_een_precieze_status(wies, web_rol):
    _, idee_id = vaste_idee(wies, web_rol)
    pad = f"/activiteiten/{idee_id}"

    antwoord = post(wies, f"{pad}/verwijderen", {}, pad)

    assert antwoord.status_code == 409
    assert "is een idee van een vaste activiteit en kan niet weg" in antwoord.text
    assert rij(web_rol, idee_id) is not None
    assert logregels(web_rol, Logregel.actie == "activiteit.verwijderd") == []
    assert "verwijderen</button>" not in wies.get(pad).text


# Het planningslog


def test_het_planningslog_is_voor_bewerker_en_beheerder_en_dicht_voor_de_kijker(
    wies, bram, kees, web_rol
):
    voeg_toe(wies)

    assert wies.get("/planningslog").status_code == 200
    assert bram.get("/planningslog").status_code == 200
    assert kees.get("/planningslog").status_code == 403
    html = wies.get("/planningslog").text
    assert "activiteit.toegevoegd" in html and "Wies (bewerker)" in html


def test_het_planningslog_toont_alleen_planningsacties_en_het_technische_log_alleen_technische(
    wies, bram, web_rol
):
    voeg_toe(wies)  # Wies logt in: dat is een technische actie

    planning = bram.get("/planningslog").text
    technisch = bram.get("/log").text

    assert "gebruiker.ingelogd" not in planning and "activiteit.toegevoegd" in planning
    assert "gebruiker.ingelogd" in technisch and "activiteit.toegevoegd" not in technisch


def test_het_planningslog_toont_de_nieuwste_50_en_bladert_per_50(wies, web_rol, eigenaar):
    for nummer in range(120):
        eigenaar(
            "INSERT INTO logregel (actor_soort, actor_naam, actie, verwijzingen) "
            "VALUES ('taak', 'ideeen', 'idee.aangevuld', :v)",
            v=[f"regel:{nummer}"],
        )

    def nummers(pad):
        return [int(n) for n in re.findall(r"regel:(\d+)", wies.get(pad).text)]

    eerste = nummers("/planningslog")
    assert eerste == list(range(119, 69, -1))
    assert nummers("/planningslog?pagina=2") == list(range(69, 19, -1))
    assert nummers("/planningslog?pagina=3") == list(range(19, -1, -1))
    assert "Ouder" in wies.get("/planningslog?pagina=2").text
    assert "Ouder" not in wies.get("/planningslog?pagina=3").text
    for vreemd in ("0", "-1", "abc", "9" * 30, str(2**63)):
        assert wies.get(f"/planningslog?pagina={vreemd}").status_code == 200, vreemd


def test_het_filter_vaste_gegevens_door_bewerkers_gebruikt_de_rol_bij_het_schrijven(
    wies, bram, web_rol, eigenaar
):
    voeg_toe(wies)  # activiteit.toegevoegd: geen vaste gegevens
    post(wies, "/vaste-activiteiten", DERDE_DINSDAG)
    post(
        wies,
        "/vakanties",
        {"naam": "Herfstpauze", "van": "2027-10-16", "tot": "2027-10-24"},
    )
    post(bram, "/vaste-activiteiten", {**DERDE_DINSDAG, "naam": "Door de beheerder"})
    # Een account dat later beheerder wordt: de regel houdt de rol van het schrijven.
    eigenaar("UPDATE gebruiker SET rol = 'beheerder' WHERE naam = 'Wies'")
    eigenaar(
        "INSERT INTO logregel (actor_soort, actor_naam, actie) VALUES ('taak', 'ideeen', 'idee.aangevuld')"
    )

    html = bram.get("/planningslog?filter=vaste-gegevens").text

    assert "vaste_activiteit.toegevoegd" in html and "vakantie.toegevoegd" in html
    assert html.count("vaste_activiteit.toegevoegd") == 1  # niet die van Bram
    assert "Door de beheerder" not in html
    assert ">activiteit.toegevoegd<" not in html
    assert "idee.aangevuld" not in html
    zonder = bram.get("/planningslog").text
    assert "Door de beheerder" in zonder and "idee.aangevuld" in zonder
    assert 'aria-current="page">Vaste gegevens door bewerkers' in html
    assert "filter=vaste-gegevens" in bram.get("/planningslog?filter=vaste-gegevens&pagina=2").text


def test_het_log_onder_een_activiteit_toont_alleen_haar_regels(wies, web_rol):
    een, twee = voeg_toe(wies), voeg_toe(wies, naam="Andere proefles")
    post(wies, f"/activiteiten/{een}/status", {"status": "klaar"}, f"/activiteiten/{een}")

    html = wies.get(f"/activiteiten/{een}").text.split("Planningslog van deze activiteit")[1]

    assert f"activiteit:{een}" in html and f"activiteit:{twee}" not in html
    assert "activiteit.toegevoegd" in html and "activiteit.status_gewijzigd" in html
    assert acties(web_rol, twee) == ["activiteit.toegevoegd"]


# De rol in het log


def test_log_schrijf_legt_de_rol_van_een_account_vast_en_van_niemand_anders(db_sessie):
    log.schrijf(log.Actor("account", 1, "Wies", "bewerker"), "activiteit.toegevoegd", [])
    log.schrijf(log.Actor("account", 2, "Oud"), "activiteit.toegevoegd", [])  # rol onbekend
    log.schrijf(log.Actor("taak", None, "ideeen", "bewerker"), "idee.aangevuld", [])
    log.schrijf(log.CLI, "opschoning.uitgevoerd", [])
    db_sessie.flush()

    regels = db_sessie.scalars(select(Logregel).order_by(Logregel.id)).all()
    assert [r.actor_rol for r in regels] == ["bewerker", None, None, None]


def test_een_actie_op_vaste_gegevens_hoort_bij_het_filter_en_een_activiteit_niet():
    assert log.VASTE_GEGEVENS >= {
        "vaste_activiteit.gewijzigd",
        "vakantie.verwijderd",
        "feestdag.gewijzigd",
    }
    assert log.VASTE_GEGEVENS >= {"evenement.toegevoegd"}
    assert not log.VASTE_GEGEVENS & {"activiteit.gewijzigd", "tocht.toegevoegd", "idee.aangevuld"}


def test_herrekenen_laat_een_met_de_hand_gewijzigd_idee_staan(wies, web_rol):
    va_id, idee_id = vaste_idee(wies, web_rol)
    pad = f"/activiteiten/{idee_id}"
    post(wies, f"{pad}/opslaan", formulier_van(web_rol, idee_id, begin="", eind=""), pad)

    with web_rol.app_context():
        va = db.session.get(VasteActiviteit, va_id)
        va.begin, va.eind = time(8), time(9)
        ideeen.herreken(log.CLI, [va_id], ideeen.vandaag())
        db.session.commit()

    a = rij(web_rol, idee_id)
    assert (a.begin, a.eind) == (None, None)


def test_idee_naar_ander_jaar_blijft_staan_na_de_taak(wies, web_rol, worker_app):
    """Criterium 5: `jaar` blijft staan, dus `vul_aan` voegt geen tweede idee toe (review sentinel)."""
    va_id, idee_id = vaste_idee(wies, web_rol)
    pad = f"/activiteiten/{idee_id}"
    # Een jaar zonder idee en buiten de 18 maanden: een regressie valt hier pas na `vul_aan` op.
    nieuw = date(2029, 1, 9)
    formulier = formulier_van(web_rol, idee_id, datum=nieuw.isoformat())
    assert post(wies, f"{pad}/opslaan", formulier, pad).status_code == 302

    def alle():
        with web_rol.app_context():
            return len(
                db.session.scalars(
                    select(Activiteit).where(Activiteit.vaste_activiteit_id == va_id)
                ).all()
            )

    voor = alle()
    with worker_app.app_context():
        ideeen.vul_aan(datetime(2026, 12, 1, 10, tzinfo=UTC))
        db.session.commit()
    assert alle() == voor
    assert rij(web_rol, idee_id).datum == nieuw


def test_cursus_van_vorige_maand_toont_de_lessen_in_deze_maand(wies, kees):
    voeg_toe(
        wies, **{**CURSUS, "datum": "2026-11-21"}
    )  # zaterdag; lessen 21-11, 28-11, 5-12, 12-12
    html = kees.get("/kalender").text
    assert "les 3 van 4" in html and "les 4 van 4" in html and "les 1 van 4" not in html


def test_een_onbekende_activiteit_geeft_de_kijker_404(kees):
    assert kees.get("/activiteiten/999999").status_code == 404


def test_web_mag_logregel_niet_wijzigen_of_verwijderen(als_rol):
    assert (
        als_rol(
            "planner_web",
            "INSERT INTO logregel (actor_soort, actor_naam, actor_rol, actie) VALUES ('account', 'x', 'bewerker', 'x')",
        )
        == 1
    )
    for sql in ("UPDATE logregel SET actor_rol = 'beheerder'", "DELETE FROM logregel"):
        with pytest.raises(ProgrammingError, match="permission denied"):
            als_rol("planner_web", sql)


def test_actor_rol_niet_uit_invoer(wies, web_rol):
    voeg_toe(wies, actor_rol="beheerder", actor_naam="Bram", actor_soort="cli")
    [r] = logregels(web_rol, Logregel.actie == "activiteit.toegevoegd")
    assert (r.actor_soort, r.actor_naam, r.actor_rol) == ("account", "Wies", "bewerker")


# Een activiteit die tussen een weigering en het tonen van het scherm verdwijnt (issue #54, punt 4)


@pytest.mark.parametrize(
    ("doel", "formulier", "weigering"),
    [
        ("opslaan", EIGEN, activiteiten.Geweigerd("Alleen te lezen.")),
        ("opslaan", EIGEN, activiteiten.Ongeldig({"naam": "Fout."})),
        ("status", {"status": "klaar"}, activiteiten.Geweigerd("Kan niet.")),
        ("verwijderen", {}, activiteiten.Geweigerd("Kan niet weg.")),
    ],
    ids=["opslaan geweigerd", "opslaan ongeldig", "status geweigerd", "verwijderen geweigerd"],
)
def test_een_activiteit_die_na_de_weigering_verdwijnt_geeft_404_en_geen_500(
    wies, eigenaar, monkeypatch, doel, formulier, weigering
):
    activiteit_id = voeg_toe(wies)
    pad = f"/activiteiten/{activiteit_id}"

    def weiger(*_):
        eigenaar("DELETE FROM activiteit WHERE id = :i", i=activiteit_id)  # de race
        raise weigering

    functie = {"opslaan": "wijzigen", "status": "zet_status", "verwijderen": "verwijderen"}[doel]
    monkeypatch.setattr(activiteiten, functie, weiger)

    assert post(wies, f"{pad}/{doel}", formulier, pad).status_code == 404


# Waarschuwingen W1 tot en met W8 in het scherm (M2-09). De klok staat op 2026-12-01.


def zet_vakantie(eigenaar, naam, van, tot, herkomst="hand"):
    eigenaar(
        "INSERT INTO vakantie (naam, van, tot, herkomst, bron_sleutel) VALUES (:n, :v, :t, :h, :b)",
        n=naam, v=van, t=tot, h=herkomst, b=None if herkomst == "hand" else "bron-9",
    )  # fmt: skip


def zet_laatste_vakantie(eigenaar):
    """Een vakantie ver weg, zodat W7 de proef niet verstoort."""
    zet_vakantie(eigenaar, "Verre pauze", "2028-10-01", "2028-10-08")


def regel_van(html, activiteit_id):
    """De kalenderregel (`<li>`) van een activiteit, voor controles per regel."""
    return next(
        li
        for li in html.split('<li class="pl-kal__regel')
        if f'/activiteiten/{activiteit_id}"' in li
    )


def test_het_formulier_toont_na_het_opslaan_de_waarschuwingen_bij_het_datumveld(
    wies, kees, eigenaar
):
    zet_laatste_vakantie(eigenaar)
    zet_vakantie(eigenaar, "Zomerpauze", "2027-07-03", "2027-09-05")
    eigenaar(
        "INSERT INTO evenement (naam, van, tot, zeker) VALUES ('Havenfeest', '2027-07-10', '2027-07-11', false)"
    )
    activiteit_id = voeg_toe(wies, soort="open_dag", datum="2027-07-10", begin="", eind="")
    pad = f"/activiteiten/{activiteit_id}"

    html = wies.get(pad).text

    # Opslaan ging door (voeg_toe eist een 302); de waarschuwingen staan als tekst bij het datumveld.
    veld = html.split('id="wijzig-datum-waarschuwing"', 1)[1].split("</div>", 1)[0]
    assert "Waarschuwing W1" in veld and "het evenement Havenfeest (geschat)" in veld
    assert "Waarschuwing W6" in veld and "de vakantie Zomerpauze" in veld
    assert 'aria-describedby="wijzig-datum-hulp wijzig-datum-waarschuwing"' in html
    # De kijker ziet ze op dezelfde pagina, zonder formulier.
    assert "Waarschuwing W1" in kees.get(pad).text


def test_een_datum_zonder_botsing_toont_geen_waarschuwing(wies, kees, eigenaar):
    zet_laatste_vakantie(eigenaar)
    activiteit_id = voeg_toe(
        wies, datum="2027-03-16"
    )  # een dinsdag buiten vakantie en lang weekend

    assert "Waarschuwing" not in wies.get(f"/activiteiten/{activiteit_id}").text
    assert "Waarschuwing" not in kees.get("/kalender").text


def test_een_verwijderde_vakantie_of_evenement_geeft_geen_waarschuwing(wies, kees, eigenaar):
    zet_vakantie(eigenaar, "Verdwenen pauze", "2027-07-03", "2027-09-05", "verwijderd")
    eigenaar(
        "INSERT INTO evenement (naam, van, tot, herkomst, bron_sleutel) VALUES ('Verdwenen feest', '2027-07-10', '2027-07-11', 'verwijderd', 'bron-8')"
    )
    activiteit_id = voeg_toe(wies, soort="open_dag", datum="2027-07-10")

    html = wies.get(f"/activiteiten/{activiteit_id}").text

    # "Waarschuwing W1" en geen "W1": een CSRF-token in de HTML bevat "W1" of "W6" bij ongeveer 1 op 100 pagina's.
    assert "Waarschuwing W1" not in html and "Waarschuwing W6" not in html
    # Een verwijderde vakantie telt ook niet als bekende vakantie: W7 meldt dat er geen zijn.
    assert "Waarschuwing W7" in html and "Er zijn nog geen vakanties bekend." in html


def test_de_kalender_toont_de_waarschuwing_per_les_als_tekst_voor_de_kijker(wies, kees, eigenaar):
    zet_laatste_vakantie(eigenaar)
    zet_vakantie(eigenaar, "Zomerpauze", "2027-07-03", "2027-09-05")
    # Lessen op 26 juni, 3, 10 en 17 juli: les 2 tot en met 4 vallen in de vakantie.
    cursus = voeg_toe(wies, **{**CURSUS, "datum": "2027-06-26"})

    html = kees.get("/kalender").text
    lessen = [
        li for li in html.split('<li class="pl-kal__regel') if f'/activiteiten/{cursus}"' in li
    ]

    assert len(lessen) == 4
    assert [("Waarschuwing W6" in li) for li in lessen] == [False, True, True, True]
    assert "de vakantie Zomerpauze" in lessen[1]


def test_de_kalender_geeft_w2_w3_en_w8_aan_beide_kanten(wies, kees, eigenaar):
    zet_laatste_vakantie(eigenaar)
    eigenaar(
        "INSERT INTO wekelijkse_tocht (naam, weekdag, begin, eind, periode) "
        "VALUES ('Dinsdagtocht', 1, '19:00', '21:00', 'hele_jaar')"
    )
    gevorderden = voeg_toe(wies, **{**CURSUS, "soort": "cursus_gevorderden", "datum": "2027-03-06"})
    training = voeg_toe(
        wies,
        naam="Zwemtraining",
        soort="techniektraining",
        datum="2027-03-02",
        begin="20:00",
        eind="21:30",
    )
    open_dag = voeg_toe(
        wies, naam="Open haven", soort="open_dag", datum="2027-03-13", begin="", eind=""
    )

    html = kees.get("/kalender").text

    assert "Waarschuwing W2" in regel_van(html, training) and "Kennismakingscursus" in regel_van(
        html, training
    )
    assert "Waarschuwing W8" in regel_van(html, training)  # dinsdag 2 maart 20:00 tot 21:30
    les_in_week = [
        li for li in html.split('<li class="pl-kal__regel') if f'/activiteiten/{gevorderden}"' in li
    ]
    assert "Waarschuwing W2" in les_in_week[0] and "Waarschuwing W2" not in les_in_week[2]
    assert "Waarschuwing W3" in les_in_week[1] and "Waarschuwing W3" in regel_van(html, open_dag)


def test_een_vaste_activiteit_die_niet_overslaat_krijgt_geen_w6_maar_een_gewijzigd_idee_wel(
    wies, eigenaar, web_rol
):
    zet_laatste_vakantie(eigenaar)
    _, idee_id = vaste_idee(wies, web_rol)  # derde dinsdag van maart, overslaan staat uit
    datum = rij(web_rol, idee_id).datum
    zet_vakantie(eigenaar, "Voorjaarspauze", (datum).isoformat(), datum.isoformat())
    pad = f"/activiteiten/{idee_id}"

    assert "Waarschuwing W6" not in wies.get(pad).text

    post(wies, f"{pad}/opslaan", formulier_van(web_rol, idee_id, naam="Aangepast"), pad)
    assert "Waarschuwing W6" in wies.get(pad).text


def test_de_kalender_haalt_de_waarschuwingen_in_een_vast_aantal_queries_op(wies, web_rol, eigenaar):
    zet_laatste_vakantie(eigenaar)
    aantal = []

    def tel():
        with web_rol.app_context():
            opdrachten = []
            event.listen(db.engine, "before_cursor_execute", lambda *a: opdrachten.append(a[2]))
            kal.kalender(date(2026, 12, 1))
            return len(opdrachten)

    voeg_toe(wies)
    aantal.append(tel())
    for i in range(6):
        voeg_toe(wies, naam=f"Proef {i}", datum=f"2027-04-{10 + i}")
    aantal.append(tel())

    assert aantal[0] == aantal[1]


# Het niveau (0 tot en met 3) en "van de site" (M4-02, #160)


@pytest.mark.parametrize("niveau, verwacht", [("0", 0), ("1", 1), ("2", 2), ("3", 3), ("", 0)])
def test_het_niveau_is_een_keuzelijst_van_0_tot_3_en_een_leeg_veld_is_0(
    wies, kees, web_rol, niveau, verwacht
):
    activiteit_id = voeg_toe(wies, niveau=niveau)

    assert rij(web_rol, activiteit_id).niveau == verwacht
    pad = f"/activiteiten/{activiteit_id}"
    assert f"<dt>Niveau</dt><dd>{verwacht}</dd>" in kees.get(pad).text  # ook 0 staat er
    assert f'<option value="{verwacht}" selected>' in wies.get(pad).text


@pytest.mark.parametrize("niveau", ["4", "-1", "x", "1.5", "01", "٣", "2 3"])
def test_een_ander_niveau_wordt_geweigerd_met_de_melding_bij_het_veld_en_bewaart_niets(
    wies, web_rol, niveau
):
    antwoord = post(
        wies, "/activiteiten/toevoegen", {**EIGEN, "niveau": niveau}, "/activiteiten/nieuw"
    )

    assert antwoord.status_code == 422
    assert 'id="nieuw-niveau-fout"' in antwoord.text
    assert "Kies een van de mogelijkheden." in antwoord.text
    with web_rol.app_context():
        assert db.session.scalars(select(Activiteit)).all() == []


def test_het_formulier_toont_het_niveau_als_keuzelijst_met_de_bewaarde_waarde(wies):
    html = wies.get("/activiteiten/nieuw").text
    assert re.search(r'<select class="dj-select" id="nieuw-niveau" name="niveau"', html)
    assert [
        m for m in re.findall(r'<option value="([0-3])"', html.split('name="niveau"')[1])
    ] == list("0123")


def test_een_activiteit_zonder_commissie_van_de_site_toont_van_de_site(kees, eigenaar):
    activiteit_id = eigenaar(
        "INSERT INTO activiteit (naam, commissie, soort, datum, einddatum, jaar, status, wp_id, niveau) "
        "VALUES ('Proeftocht', '', 'overig', '2027-03-16', '2027-03-16', 2027, 'op_de_site', 5, 2) "
        "RETURNING id"
    ).scalar()

    html = kees.get(f"/activiteiten/{activiteit_id}").text

    assert "<dt>Commissie</dt><dd>van de site</dd>" in html
    assert "<dt>Niveau</dt><dd>2</dd>" in html
