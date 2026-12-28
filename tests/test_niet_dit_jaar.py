"""Dit jaar niet en toch plannen (M3-07, ADR-016, ADR-006, ADR-015), per acceptatiecriterium.

Verzonnen namen: beheerder Bram, bewerker Wies, kijker Kees; vaste activiteit "Proefles vlakwater" (derde
dinsdag van maart: di 16 maart 2027 en di 21 maart 2028). De routes draaien als planner_web (`web_rol`),
de taak als planner_taken (`worker`). Klok web 2026-12-01, taak 2026-12-23.

Verwachte datums (gerekend met `app.planregels`, niet uit het hoofd): di 16 maart 2027 is vrij als er
alleen een vakantie in oktober 2028 is (`zet_laatste_vakantie`, houdt W7 weg). Met een voorjaarspauze van
za 13 tot en met zo 21 maart 2027 is het eerste voorstel di 23 maart 2027 (zelfde weekdag, een week
later); daarna volgen di 9 maart en di 30 maart. Lange weekenden: Pasen 2027 vr 26 tot en met ma 29 maart.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, text

from app import taken
from app.domein import ideeen, log, verzetten
from app.domein.opschoning import grens, schoon_op
from app.models import Activiteit, Logregel, db
from tests.hulp import csrf, post
from tests.test_activiteiten import (
    acties,
    logregels,
    rij,
    voeg_toe,
    zet_laatste_vakantie,
    zet_vakantie,
)
from tests.test_andere_datum import idee
from tests.test_rollen import ingelogd
from tests.test_taken import NU, worker  # noqa: F401 - fixture, via usefixtures
from tests.test_vaste_activiteiten import DERDE_DINSDAG, maak, zet_va

AMSTERDAM = ZoneInfo("Europe/Amsterdam")
OUD = date(2027, 3, 16)
EERSTE_VOORSTEL = date(2027, 3, 23)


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
            resultaat = c.execute(text(sql), p)
            return resultaat.all() if resultaat.returns_rows else None

    yield voer_uit
    engine.dispose()


@pytest.fixture
def proefles(wies, web_rol, eigenaar):
    """Het idee van 16 maart 2027 met een rustige kalender; geeft zijn id."""
    zet_laatste_vakantie(eigenaar)
    maak(wies, **DERDE_DINSDAG)
    return idee(web_rol, "Proefles vlakwater", 2027).id


def niet(client, activiteit_id, reden="Geen trainer beschikbaar"):
    return post(client, f"/activiteiten/{activiteit_id}/dit-jaar-niet", {"reden": reden},
                f"/activiteiten/{activiteit_id}")  # fmt: skip


def toch(client, activiteit_id):
    return post(
        client, f"/activiteiten/{activiteit_id}/toch-plannen", {}, f"/activiteiten/{activiteit_id}"
    )


def kalender_regel(client, activiteit_id):
    return f'/activiteiten/{activiteit_id}"' in client.get("/kalender").text


# 1. Dit jaar niet: weg uit de kalender, grijs in de lijst met wie, wanneer en reden, logregel


def test_dit_jaar_niet_haalt_het_idee_uit_de_kalender_en_toont_het_grijs_in_de_lijst(
    wies, bram, kees, web_rol, proefles
):
    assert kalender_regel(wies, proefles)

    antwoord = niet(wies, proefles, "Geen trainer beschikbaar")

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"] == f"/activiteiten/{proefles}"
    assert (
        "Het idee staat voor dit jaar niet in de kalender."
        in wies.get(antwoord.headers["Location"]).text
    )
    assert not kalender_regel(wies, proefles)
    a = rij(web_rol, proefles)
    assert (a.status, a.niet_dit_jaar_reden, a.datum) == ("idee", "Geen trainer beschikbaar", OUD)
    assert a.niet_dit_jaar_op is not None and a.niet_dit_jaar_door is not None
    for client in (wies, kees):  # ook de kijker ziet wie, wanneer en waarom
        lijst = client.get("/mogelijkheden")
        assert lijst.status_code == 200
        assert "pl-mogelijk--niet" in lijst.text
        assert "Dit jaar niet, gekozen door Wies op" in lijst.text
        assert "Reden: Geen trainer beschikbaar" in lijst.text
        assert "di 16 maa 2027" in lijst.text
    assert acties(web_rol, proefles) == ["activiteit.dit_jaar_niet"]
    (regel,) = logregels(web_rol, Logregel.actie == "activiteit.dit_jaar_niet")
    assert (regel.actor_naam, regel.actor_rol) == ("Wies", "bewerker")
    assert regel.verwijzingen == [f"activiteit:{proefles}"]
    assert regel.gegevens == {"reden": "Geen trainer beschikbaar"}


def test_de_lijst_toont_een_gewoon_idee_niet_grijs_en_zonder_reden_staat_er_geen_reden(
    wies, web_rol, proefles
):
    assert "pl-mogelijk--niet" not in wies.get("/mogelijkheden").text

    niet(wies, proefles, "   ")

    html = wies.get("/mogelijkheden").text
    assert "Dit jaar niet, gekozen door Wies op" in html
    assert "Reden:" not in html
    assert rij(web_rol, proefles).niet_dit_jaar_reden is None  # leeg wordt NULL, geen lege tekst


def test_een_nieuw_dit_jaar_niet_op_hetzelfde_idee_geeft_409_en_verandert_niets(
    wies, bram, web_rol, proefles
):
    niet(wies, proefles, "Eerste reden")
    voor = rij(web_rol, proefles)

    antwoord = niet(bram, proefles, "Tweede reden")

    assert antwoord.status_code == 409
    assert "staat op dit jaar niet" in antwoord.text
    na = rij(web_rol, proefles)
    assert (na.niet_dit_jaar_reden, na.niet_dit_jaar_door, na.niet_dit_jaar_op) == (
        voor.niet_dit_jaar_reden, voor.niet_dit_jaar_door, voor.niet_dit_jaar_op)  # fmt: skip
    assert acties(web_rol, proefles) == ["activiteit.dit_jaar_niet"]


@pytest.mark.parametrize("reden", ["x" * 201, "regel\x00een", "a\nb"])
def test_een_ongeldige_reden_geeft_422_met_de_melding_bovenaan_en_bewaart_niets(
    wies, web_rol, proefles, reden
):
    antwoord = niet(wies, proefles, reden)

    assert antwoord.status_code == 422
    assert 'role="alert">De reden is niet bruikbaar' in antwoord.text
    assert rij(web_rol, proefles).niet_dit_jaar_op is None
    assert acties(web_rol, proefles) == []
    assert kalender_regel(wies, proefles)


def test_een_reden_van_precies_200_tekens_mag(wies, web_rol, proefles):
    assert niet(wies, proefles, "x" * 200).status_code == 302
    assert rij(web_rol, proefles).niet_dit_jaar_reden == "x" * 200


def test_een_eigen_activiteit_een_klaar_idee_en_een_onbekend_id_geven_409_of_404(
    wies, web_rol, proefles
):
    eigen = voeg_toe(wies, datum="2027-03-27")
    assert niet(wies, eigen).status_code == 409  # een eigen activiteit kan weg met verwijderen
    assert "eigen activiteit" in niet(wies, eigen).text
    post(wies, f"/activiteiten/{proefles}/status", {"status": "klaar"}, f"/activiteiten/{proefles}")
    assert niet(wies, proefles).status_code == 409  # klaar is alleen te lezen
    assert rij(web_rol, proefles).niet_dit_jaar_op is None


def test_een_idee_dat_dit_jaar_niet_staat_is_niet_te_wijzigen_op_klaar_te_zetten_of_te_verzetten(
    wies, web_rol, proefles
):
    niet(wies, proefles)
    voor = rij(web_rol, proefles)
    formulier = {
        "naam": "Andere naam",
        "commissie": "Opleidingen",
        "soort": "overig",
        "datum": "2027-03-23",
    }

    antwoorden = [
        post(
            wies,
            f"/activiteiten/{proefles}/opslaan",
            {**formulier, "keuze": "ja"},
            f"/activiteiten/{proefles}",
        ),
        post(
            wies,
            f"/activiteiten/{proefles}/status",
            {"status": "klaar"},
            f"/activiteiten/{proefles}",
        ),
        post(
            wies,
            f"/activiteiten/{proefles}/verzetten",
            {"datum": "2027-03-23"},
            f"/activiteiten/{proefles}",
        ),
        wies.get(f"/activiteiten/{proefles}/andere-datum"),
    ]

    assert [a.status_code for a in antwoorden] == [409, 409, 409, 409]
    assert all("Kies eerst Toch plannen" in a.text for a in antwoorden)
    assert "Kies eerst Toch plannen om haar te wijzigen." in antwoorden[0].text
    assert "Kies eerst Toch plannen om haar op klaar te zetten." in antwoorden[1].text
    assert "Kies eerst Toch plannen om haar te wijzigen." in antwoorden[2].text
    assert "Kies eerst Toch plannen om een andere datum te kiezen." in antwoorden[3].text
    na = rij(web_rol, proefles)
    assert (na.naam, na.datum, na.status) == (voor.naam, voor.datum, "idee")


def test_de_pagina_van_een_idee_dat_dit_jaar_niet_staat_toont_wie_en_toch_plannen(
    wies, kees, proefles
):
    niet(wies, proefles, "Geen trainer beschikbaar")

    html = wies.get(f"/activiteiten/{proefles}").text

    assert "Dit jaar niet, gekozen door Wies op" in html
    assert ">Toch plannen</button>" in html
    assert 'name="reden"' not in html  # het formulier voor dit jaar niet is weg
    assert "Zet op klaar" not in html
    assert ">Toch plannen</button>" not in kees.get(f"/activiteiten/{proefles}").text


def test_na_het_verwijderen_van_het_account_staat_er_verwijderd_account(
    wies, bram, web_rol, proefles, eigenaar
):
    niet(wies, proefles)
    eigenaar("DELETE FROM gebruiker WHERE naam = 'Wies'")

    a = rij(web_rol, proefles)
    assert a.niet_dit_jaar_door is None and a.niet_dit_jaar_op is not None  # ON DELETE SET NULL
    for pad in ("/mogelijkheden", f"/activiteiten/{proefles}"):
        assert "gekozen door verwijderd account op" in bram.get(pad).text


# 3 en 4. Toch plannen: de oude datum als die vrij is, anders het eerste voorstel van M3-06


def test_toch_plannen_zet_het_idee_terug_op_de_oude_datum_als_die_vrij_is(wies, web_rol, proefles):
    niet(wies, proefles)

    antwoord = toch(wies, proefles)

    assert antwoord.status_code == 302
    assert (
        "Het idee staat weer in de kalender, op di 16 maa 2027."
        in wies.get(antwoord.headers["Location"]).text
    )
    a = rij(web_rol, proefles)
    assert (a.datum, a.status, a.eigen_datum) == (OUD, "idee", False)  # geen wijziging met de hand
    assert (a.niet_dit_jaar_op, a.niet_dit_jaar_door, a.niet_dit_jaar_reden) == (None, None, None)
    assert kalender_regel(wies, proefles)
    assert "pl-mogelijk--niet" not in wies.get("/mogelijkheden").text
    assert acties(web_rol, proefles) == ["activiteit.dit_jaar_niet", "activiteit.toch_gepland"]
    (regel,) = logregels(web_rol, Logregel.actie == "activiteit.toch_gepland")
    assert regel.gegevens == {
        "niet_dit_jaar": {"oud": True, "nieuw": False}
    }  # de reden staat in het eerste log


def test_toch_plannen_zet_het_idee_op_het_eerste_voorstel_als_de_oude_datum_niet_meer_vrij_is(
    wies, web_rol, proefles, eigenaar
):
    niet(wies, proefles)
    zet_vakantie(
        eigenaar, "Voorjaarspauze", "2027-03-13", "2027-03-21"
    )  # na de keuze, over de oude datum

    antwoord = toch(wies, proefles)

    assert antwoord.status_code == 302
    a = rij(web_rol, proefles)
    assert (a.datum, a.einddatum, a.jaar, a.volgnummer) == (
        EERSTE_VOORSTEL,
        EERSTE_VOORSTEL,
        2027,
        1,
    )
    assert (
        a.eigen_datum is True
    )  # een andere datum dan de planner rekende telt als wijziging met de hand
    assert a.niet_dit_jaar_op is None
    assert "di 23 maa 2027" in wies.get(antwoord.headers["Location"]).text
    (regel,) = logregels(web_rol, Logregel.actie == "activiteit.toch_gepland")
    assert regel.gegevens == {
        "niet_dit_jaar": {"oud": True, "nieuw": False},
        "datum": {"oud": "2027-03-16", "nieuw": "2027-03-23"},
        "einddatum": {"oud": "2027-03-16", "nieuw": "2027-03-23"},
        "eigen_datum": {"oud": False, "nieuw": True},
    }


def test_een_idee_van_voor_vandaag_komt_terug_op_het_eerste_voorstel_vanaf_vandaag(
    wies, web_rol, proefles, eigenaar
):
    eigenaar(
        "UPDATE activiteit SET datum = '2026-11-20', einddatum = '2026-11-20' WHERE id = :i",
        i=proefles,
    )
    niet(wies, proefles)

    assert toch(wies, proefles).status_code == 302

    a = rij(web_rol, proefles)
    # Vr 20 november is voorbij; de eerste vrijdag vanaf vandaag (di 1 december) is vr 4 december.
    assert (a.datum, a.eigen_datum) == (date(2026, 12, 4), True)


def test_een_cursus_komt_terug_op_het_eerste_voorstel_waarbij_alle_vier_de_lessen_vrij_zijn(
    wies, web_rol, eigenaar
):
    zet_laatste_vakantie(eigenaar)
    maak(wies, naam="Proefcursus", soort="cursus_beginners", variant="zaterdag", begin="", eind="",
         vorm="maanddag", maand="3", weekdag="5", n="1")  # fmt: skip
    cursus = idee(
        web_rol, "Proefcursus", 2027
    )  # za 6 maart 2027; de vierde les, 27 maart, valt in Pasen
    niet(wies, cursus.id)

    assert toch(wies, cursus.id).status_code == 302

    a = rij(web_rol, cursus.id)
    assert (a.datum, a.einddatum, a.eigen_datum) == (date(2027, 2, 27), date(2027, 2, 27), True)
    assert a.datum.weekday() == 5  # de cursus blijft op zaterdag; lessen 27 feb, 6, 13 en 20 maart


def test_zonder_enig_voorstel_blijft_het_idee_dit_jaar_niet_met_een_melding(
    wies, web_rol, eigenaar
):
    maak(
        wies, **DERDE_DINSDAG
    )  # geen vakantie in de database: elke datum geeft W7, dus niets is vrij
    a = idee(web_rol, "Proefles vlakwater", 2027)
    niet(wies, a.id)
    voor = rij(web_rol, a.id)

    antwoord = toch(wies, a.id)

    assert antwoord.status_code == 409
    assert (
        "Er is geen datum binnen zes weken zonder vakantie, lang weekend of waarschuwing"
        in antwoord.text
    )
    assert 'role="alert">Er is geen datum' in antwoord.text
    na = rij(web_rol, a.id)
    assert (na.datum, na.niet_dit_jaar_op, na.niet_dit_jaar_reden) == (
        voor.datum, voor.niet_dit_jaar_op, voor.niet_dit_jaar_reden)  # fmt: skip
    assert acties(web_rol, a.id) == ["activiteit.dit_jaar_niet"]  # geen logregel, niets gewijzigd


def test_toch_plannen_op_een_idee_dat_gewoon_in_de_kalender_staat_geeft_409(
    wies, web_rol, proefles
):
    antwoord = toch(wies, proefles)

    assert antwoord.status_code == 409
    assert "staat niet op dit jaar niet" in antwoord.text
    assert acties(web_rol, proefles) == []


@pytest.mark.parametrize("pad", ["dit-jaar-niet", "toch-plannen"])
@pytest.mark.parametrize("activiteit_id", [999999, 2**63])
def test_een_onbekend_id_geeft_404_ook_boven_de_grens_van_bigint(wies, pad, activiteit_id):
    token = csrf(wies, "/activiteiten/nieuw")
    antwoord = wies.post(f"/activiteiten/{activiteit_id}/{pad}", data={"csrf_token": token})
    assert antwoord.status_code == 404


# 2. Het jaar erna: de taak `ideeen` zet een nieuw idee, ook als het oude dit jaar niet staat


@pytest.mark.usefixtures("worker")
def test_het_jaar_erna_maakt_de_taak_een_nieuw_idee_en_laat_het_oude_staan(eigenaar):
    zet_va(eigenaar)
    draai(NU)  # 2026-12-23: di 16 maart 2027 en di 21 maart 2028
    eigenaar(
        "UPDATE activiteit SET niet_dit_jaar_op = now(), niet_dit_jaar_reden = 'Geen trainer' WHERE jaar = 2027"
    )

    tweede = draai(
        datetime(2027, 12, 23, 12, 0, tzinfo=AMSTERDAM)
    )  # een jaar later: venster tot juni 2029

    assert (tweede.status, tweede.aantallen["ideeen"]) == ("geslaagd", 1)
    rijen = eigenaar("SELECT jaar, volgnummer, datum, niet_dit_jaar_op IS NOT NULL, niet_dit_jaar_reden "
                     "FROM activiteit ORDER BY jaar")  # fmt: skip
    assert [tuple(r) for r in rijen] == [
        (
            2027,
            1,
            date(2027, 3, 16),
            True,
            "Geen trainer",
        ),  # geen tweede idee voor dezelfde sleutel
        (2028, 1, date(2028, 3, 21), False, None),
        (2029, 1, date(2029, 3, 20), False, None),  # het nieuwe idee, gewoon in de kalender
    ]


def draai(nu):
    return taken.draai_taak("ideeen", taken.SLEUTEL_IDEEEN, taken.vul_aan, lambda: nu)


@pytest.mark.usefixtures("worker")
def test_een_beschermde_rij_houdt_zijn_sleutel_bezet_als_de_regel_verschuift(eigenaar, web_rol):
    """Verschuift de regel (hier: stap van 1 naar 2 weken), dan houdt het idee dat dit jaar niet staat zijn
    oude sleutel en datum; de planner zet er geen tweede idee voor dezelfde sleutel naast, ook niet na de
    taak. De andere ideeën volgen de nieuwe regel."""
    va = zet_va(
        eigenaar, naam="Zondagtocht", vorm="reeks", maand=1, weekdag=6, n=-1, aantal=4, stap=1
    )
    draai(NU)  # 2027: zo 31 jan, 7 feb, 14 feb en 21 feb (volgnummer 1 tot en met 4)
    eigenaar("UPDATE activiteit SET niet_dit_jaar_op = now() WHERE jaar = 2027 AND volgnummer = 2")
    eigenaar("UPDATE vaste_activiteit SET stap = 2")  # nu 31 jan, 14 feb, 28 feb en 14 maart

    with web_rol.app_context():
        aantallen = ideeen.herreken(log.CLI, {va}, date(2026, 12, 1))
        db.session.commit()
    assert (aantallen["toegevoegd"], aantallen["verwijderd"]) == (
        0,
        0,
    )  # geen tweede rij voor volgnummer 2
    draai(NU)

    rijen = eigenaar("SELECT volgnummer, datum, niet_dit_jaar_op IS NOT NULL FROM activiteit "
                     "WHERE jaar = 2027 ORDER BY volgnummer")  # fmt: skip
    assert [tuple(r) for r in rijen] == [
        (1, date(2027, 1, 31), False),
        (
            2,
            date(2027, 2, 7),
            True,
        ),  # beschermd: blijft op de oude datum, niet verwijderd of dubbel
        (3, date(2027, 2, 28), False),
        (4, date(2027, 3, 14), False),
    ]


# `herreken` en meeschuiven


def test_herreken_laat_een_idee_dat_dit_jaar_niet_staat_ongemoeid(
    wies, web_rol, proefles, eigenaar
):
    niet(wies, proefles)
    eigenaar("UPDATE vaste_activiteit SET maand = 4, n = 2")  # de regel rekent nu di 13 april 2027

    with web_rol.app_context():
        aantallen = ideeen.herreken(log.CLI, {1}, date(2026, 12, 1))
        db.session.commit()

    a = rij(web_rol, proefles)
    assert (a.datum, a.niet_dit_jaar_op is not None) == (OUD, True)
    assert (aantallen["bijgewerkt"], aantallen["verwijderd"], aantallen["toegevoegd"]) == (
        1,
        0,
        0,
    )  # alleen 2028


def test_een_idee_dat_dit_jaar_niet_staat_schuift_niet_mee_en_telt_niet_als_afhankelijke(
    wies, web_rol, eigenaar
):
    zet_laatste_vakantie(eigenaar)
    x = maak(wies, **DERDE_DINSDAG)
    maak(
        wies,
        naam="Proeftocht",
        vorm="relatief",
        basis_id=str(x),
        verschil="3",
        maand="",
        n="",
        weekdag="",
    )
    basis, tocht = idee(web_rol, "Proefles vlakwater", 2027), idee(web_rol, "Proeftocht", 2027)
    with web_rol.app_context():
        assert [
            v.idee.id
            for v in verzetten.meeschuivers(db.session.get(Activiteit, basis.id), date(2027, 3, 23))
        ] == [tocht.id]

    niet(wies, tocht.id)

    with web_rol.app_context():
        assert verzetten.meeschuivers(db.session.get(Activiteit, basis.id), date(2027, 3, 23)) == []
    antwoord = post(wies, f"/activiteiten/{basis.id}/verzetten", {"datum": "2027-03-23", "meeschuiven": "ja"},
                    f"/activiteiten/{basis.id}")  # fmt: skip
    assert antwoord.status_code == 302
    assert (rij(web_rol, tocht.id).datum, rij(web_rol, tocht.id).eigen_datum) == (
        tocht.datum,
        False,
    )


def test_een_idee_dat_dit_jaar_niet_staat_telt_niet_mee_voor_waarschuwingen_van_een_ander(
    wies, web_rol, eigenaar
):
    zet_laatste_vakantie(eigenaar)
    eerste_zaterdag = {"maand": "3", "weekdag": "5", "n": "1"}  # za 6 maart 2027
    maak(wies, naam="Proefdag", soort="open_dag", **eerste_zaterdag)
    maak(wies, naam="Proefcursus", soort="cursus_beginners", variant="zaterdag", begin="", eind="",
         **eerste_zaterdag)  # fmt: skip
    open_dag, cursus = idee(web_rol, "Proefdag", 2027), idee(web_rol, "Proefcursus", 2027)
    assert open_dag.datum == cursus.datum == date(2027, 3, 6)
    assert (
        "Waarschuwing W3" in wies.get(f"/activiteiten/{cursus.id}").text
    )  # een cursus op de dag van een open dag

    niet(wies, open_dag.id)

    assert "Waarschuwing W3" not in wies.get(f"/activiteiten/{cursus.id}").text


def test_de_lijst_toont_alleen_ideeen_van_vandaag_tot_18_maanden_vooruit(
    wies, web_rol, proefles, eigenaar
):
    eigenaar(
        "UPDATE activiteit SET status = 'klaar' WHERE jaar = 2028"
    )  # klaar is geen mogelijkheid meer
    eigenaar("INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum) VALUES "
             "(2026, 'Voorbije proef', 'Opleidingen', 'overig', '2026-11-30', '2026-11-30'), "
             "(2028, 'Verre proef', 'Opleidingen', 'overig', '2028-06-02', '2028-06-02')")  # fmt: skip

    html = wies.get("/mogelijkheden").text

    assert html.count("Proefles vlakwater") == 1  # alleen die van 2027
    assert "Voorbije proef" not in html and "Verre proef" not in html


# 5. Rollen: Kees opent de lijst (200) en mag niet wijzigen (403)


def test_kees_opent_de_lijst_en_krijgt_403_op_dit_jaar_niet_en_toch_plannen(
    wies, kees, web_rol, proefles
):
    niet(wies, proefles)
    token = csrf(kees, "/mogelijkheden")

    assert kees.get("/mogelijkheden").status_code == 200
    assert kees.get(f"/activiteiten/{proefles}").status_code == 200
    for pad in ("toch-plannen", "dit-jaar-niet"):
        antwoord = kees.post(f"/activiteiten/{proefles}/{pad}", data={"csrf_token": token})
        assert antwoord.status_code == 403, pad
    assert rij(web_rol, proefles).niet_dit_jaar_op is not None  # niets veranderd
    assert acties(web_rol, proefles) == ["activiteit.dit_jaar_niet"]


def test_bewerker_en_beheerder_mogen_beide_handelingen_en_zonder_inlog_is_het_dicht(
    wies, bram, web_rol, proefles
):
    assert niet(bram, proefles).status_code == 302
    assert toch(wies, proefles).status_code == 302
    anoniem = web_rol.test_client()
    assert anoniem.get("/mogelijkheden").status_code in (302, 401, 403)
    assert anoniem.post(f"/activiteiten/{proefles}/toch-plannen").status_code in (
        302,
        400,
        401,
        403,
    )


# 4 (ADR-006). De opschoning maakt wie en reden na 5 jaar leeg


@pytest.mark.usefixtures("worker")
def test_de_opschoning_maakt_wie_en_reden_leeg_na_5_jaar_en_laat_de_rest_staan(eigenaar):
    (account,) = eigenaar(
        "INSERT INTO gebruiker (naam, rol) VALUES ('Wies', 'bewerker') RETURNING id"
    )
    grens_dag = grens(NU).date()  # precies 5 jaar geleden: blijft staan
    for naam, einddatum in (
        ("Te oud", grens_dag - timedelta(1)),
        ("Net goed", grens_dag),
        ("Recent", NU.date()),
    ):
        eigenaar(
            "INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum, beschrijving, niet_dit_jaar_op, "
            "niet_dit_jaar_door, niet_dit_jaar_reden) VALUES (2021, :n, 'Opleidingen', 'overig', :d, :d, "
            "'Zie Wies', now(), :a, 'Geen trainer')", n=naam, d=einddatum, a=account[0],
        )  # fmt: skip
    eigenaar("INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum) VALUES "
             "(2021, 'Zonder keuze', 'Opleidingen', 'overig', :d, :d)", d=grens_dag - timedelta(30))  # fmt: skip

    run = taken.draai_taak("opschoning", taken.SLEUTEL_OPSCHONING, schoon_op, lambda: NU)

    assert run.aantallen["activiteiten"] == 1
    rijen = {r[0]: r[1:] for r in eigenaar(
        "SELECT naam, niet_dit_jaar_door IS NOT NULL, niet_dit_jaar_reden, niet_dit_jaar_op IS NOT NULL, beschrijving "
        "FROM activiteit")}  # fmt: skip
    assert rijen["Te oud"] == (False, None, True, "Zie Wies")  # wie en reden weg, de rest blijft
    assert rijen["Net goed"] == (True, "Geen trainer", True, "Zie Wies")
    assert rijen["Recent"] == (True, "Geen trainer", True, "Zie Wies")
    (regel,) = logregels_van(eigenaar, "opschoning.uitgevoerd")
    assert regel["activiteiten"] == 1


def logregels_van(eigenaar, actie):
    return [r[0] for r in eigenaar("SELECT gegevens FROM logregel WHERE actie = :a", a=actie)]


@pytest.mark.usefixtures("worker")
def test_de_opschoning_telt_alleen_rijen_die_iets_kwijtraken(eigenaar):
    grens_dag = grens(NU).date()
    eigenaar("INSERT INTO activiteit (jaar, naam, commissie, soort, datum, einddatum) VALUES "
             "(2021, 'Oud zonder keuze', 'Opleidingen', 'overig', :d, :d)", d=grens_dag - timedelta(30))  # fmt: skip

    run = taken.draai_taak("opschoning", taken.SLEUTEL_OPSCHONING, schoon_op, lambda: NU)

    assert run.aantallen["activiteiten"] == 0
