"""Andere datum voor een idee en meeschuiven bij `relatief` (M3-06, ADR-016), per acceptatiecriterium.

Verzonnen namen: beheerder Bram, bewerker Wies, kijker Kees; activiteiten "Proefles vlakwater",
"Proeftocht" en "Proefcursus". De routes draaien als databaserol planner_web (`web_rol`). De klok staat
op 2026-12-01. Lange weekenden in het venster van de tests: Pasen 2027 is vr 26 tot en met ma 29 maart,
Hemelvaart 2027 do 6 tot en met zo 9 mei. Een vakantie ver weg (oktober 2028) houdt W7 uit de proef.
"""

import re

import pytest
from sqlalchemy import create_engine, select, text

from app.domein import log
from app.models import Activiteit, Logregel, db
from tests.hulp import post
from tests.test_activiteiten import (
    CURSUS,
    acties,
    formulier_van,
    logregels,
    rij,
    voeg_toe,
    zet_laatste_vakantie,
    zet_vakantie,
)
from tests.test_rollen import ingelogd
from tests.test_vaste_activiteiten import DERDE_DINSDAG, LAATSTE_ZONDAGEN, maak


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
    engine = create_engine(gemigreerde_db)

    def voer_uit(sql, **p):
        with engine.begin() as c:
            return c.execute(text(sql), p)

    yield voer_uit
    engine.dispose()


def idee(web_rol, naam, jaar, volgnummer=1):
    with web_rol.app_context():
        a = db.session.scalars(
            select(Activiteit).where(
                Activiteit.naam == naam,
                Activiteit.jaar == jaar,
                Activiteit.volgnummer == volgnummer,
            )
        ).one()
        db.session.expunge(a)
        return a


def zet_ketting(wies):
    x = maak(wies, **DERDE_DINSDAG)
    y = maak(wies, naam="Proeftocht", vorm="relatief", basis_id=str(x), verschil="3", maand="",
             n="", weekdag="")  # fmt: skip
    maak(wies, naam="Proefcursus", soort="cursus_beginners", variant="zaterdag", begin="",
         eind="", vorm="relatief", basis_id=str(y), verschil="1", weekdag="5", maand="", n="")  # fmt: skip
    return x


def voorstellen_in(html):
    return re.findall(r"<strong>([^<]+)</strong>", html)


def vinkje(html):
    return re.search(r'<input type="checkbox"[^>]*name="meeschuiven"[^>]*>', html)


# 1. Een idee in een lang weekend: drie voorstellen met reden, zonder waarschuwing


def test_een_idee_in_een_lang_weekend_krijgt_drie_voorstellen_met_reden_en_zonder_botsing(
    wies, web_rol, eigenaar
):
    zet_laatste_vakantie(eigenaar)
    activiteit_id = voeg_toe(
        wies, datum="2027-03-27"
    )  # za, in Pasen (vr 26 tot en met ma 29 maart)

    antwoord = wies.get(f"/activiteiten/{activiteit_id}/andere-datum")

    assert antwoord.status_code == 200
    # Za 3 april (+7), za 20 maart (-7), za 10 april (+14): 27 maart zelf en Pasen zijn geen voorstel.
    assert voorstellen_in(antwoord.text) == ["za 3 apr 2027", "za 20 maa 2027", "za 10 apr 2027"]
    assert "zelfde weekdag, een week later, geen botsing" in antwoord.text
    assert "zelfde weekdag, een week eerder, geen botsing" in antwoord.text
    assert "zelfde weekdag, twee weken later, geen botsing" in antwoord.text
    assert "Waarschuwing" not in antwoord.text

    # Een voorstel kiezen zet de datum en logt een gewone wijziging.
    gekozen = post(wies, f"/activiteiten/{activiteit_id}/verzetten", {"datum": "2027-04-03"},
                   f"/activiteiten/{activiteit_id}/andere-datum")  # fmt: skip
    assert gekozen.status_code == 302
    assert str(rij(web_rol, activiteit_id).datum) == "2027-04-03"
    assert acties(web_rol, activiteit_id) == ["activiteit.toegevoegd", "activiteit.gewijzigd"]
    assert "De activiteit staat op de nieuwe datum." in wies.get(gekozen.headers["Location"]).text


def test_een_voorstel_ligt_nooit_in_een_vakantie_of_op_een_dag_met_waarschuwing(
    wies, bram, eigenaar
):
    zet_laatste_vakantie(eigenaar)
    zet_vakantie(eigenaar, "Paaspauze", "2027-04-02", "2027-04-11")
    activiteit_id = voeg_toe(wies, datum="2027-03-27")

    html = bram.get(f"/activiteiten/{activiteit_id}/andere-datum").text  # de beheerder mag ook

    # +7 (3 april) en +14 (10 april) vallen in de pauze; -7 en -14 zijn vrij. Op 21 dagen liggen 6 maart
    # en 17 april even ver weg: de latere datum gaat voor.
    assert voorstellen_in(html) == ["za 20 maa 2027", "za 13 maa 2027", "za 17 apr 2027"]


# 2. Een cursus: de voorwaarden gelden voor alle vier de lessen


def test_een_cursus_krijgt_voorstellen_voor_de_begindatum_waarbij_alle_vier_lessen_vrij_zijn(
    wies, web_rol, eigenaar
):
    zet_laatste_vakantie(eigenaar)
    zet_vakantie(eigenaar, "Voorjaarspauze", "2027-02-27", "2027-02-27")
    activiteit_id = voeg_toe(wies, **CURSUS)  # lessen za 6, 13, 20 en 27 februari 2027

    html = wies.get(f"/activiteiten/{activiteit_id}/andere-datum").text

    # Beginnen op 13 en 20 februari geeft een les in de pauze; 30, 23 en 16 januari niet.
    assert voorstellen_in(html) == ["za 30 jan 2027", "za 23 jan 2027", "za 16 jan 2027"]
    assert "zelfde weekdag, een week eerder, alle vier lessen zonder botsing" in html
    post(wies, f"/activiteiten/{activiteit_id}/verzetten", {"datum": "2027-01-30"},
         f"/activiteiten/{activiteit_id}/andere-datum")  # fmt: skip
    a = rij(web_rol, activiteit_id)
    assert (str(a.datum), str(a.einddatum), a.variant) == ("2027-01-30", "2027-01-30", "zaterdag")
    assert "za 30 jan 2027" in wies.get(f"/activiteiten/{activiteit_id}").text  # de eerste les


# 3. Minder dan drie kandidaten


def test_minder_dan_drie_kandidaten_toont_wat_er_is_met_uitleg(wies, eigenaar):
    zet_laatste_vakantie(eigenaar)
    # Alles tussen 1 april 2027 en 31 december 2027 is dicht, op za 19 juni na.
    zet_vakantie(eigenaar, "Eerste pauze", "2027-04-01", "2027-06-18")
    zet_vakantie(eigenaar, "Tweede pauze", "2027-06-20", "2027-12-31")
    activiteit_id = voeg_toe(wies, datum="2027-06-12")

    html = wies.get(f"/activiteiten/{activiteit_id}/andere-datum").text

    assert voorstellen_in(html) == ["za 19 jun 2027"]
    assert "Meer datums voldoen niet aan de voorwaarden." in html


def test_zonder_kandidaat_staat_er_een_uitleg_en_geen_knop(wies, eigenaar):
    zet_laatste_vakantie(eigenaar)
    zet_vakantie(eigenaar, "Lange pauze", "2027-04-01", "2027-12-31")
    activiteit_id = voeg_toe(wies, datum="2027-06-12")

    html = wies.get(f"/activiteiten/{activiteit_id}/andere-datum").text

    assert (
        "Er is geen datum binnen zes weken zonder vakantie, lang weekend of waarschuwing." in html
    )
    assert voorstellen_in(html) == [] and "Kies " not in html


# 4. Een eigen datum: waarschuwingen verschijnen en het idee is beschermd


def test_een_eigen_datum_geeft_waarschuwingen_en_beschermt_het_idee(wies, web_rol, eigenaar):
    zet_laatste_vakantie(eigenaar)
    maak(wies, **DERDE_DINSDAG)
    x = idee(web_rol, "Proefles vlakwater", 2027)
    pad = f"/activiteiten/{x.id}"

    antwoord = post(wies, f"{pad}/opslaan", formulier_van(web_rol, x.id, datum="2027-03-27"), pad)

    assert antwoord.status_code == 302  # waarschuwingen houden niemand tegen
    html = wies.get(pad).text
    assert "Waarschuwing W6" in html and "het lange weekend Pasen" in html
    a = idee(web_rol, "Proefles vlakwater", 2027)
    assert (str(a.datum), a.eigen_datum) == ("2027-03-27", True)


# 5. Meeschuiven


def test_de_eerste_verzending_slaat_niets_op_en_toont_oude_en_nieuwe_datums_met_het_vinkje_uit(
    wies, web_rol
):
    zet_ketting(wies)
    x = idee(web_rol, "Proefles vlakwater", 2027)
    pad = f"/activiteiten/{x.id}"
    invoer = formulier_van(web_rol, x.id, datum="2027-03-19", beschrijving="Mijn tekst")

    antwoord = post(wies, f"{pad}/opslaan", invoer, pad)

    assert antwoord.status_code == 200
    html = antwoord.text
    assert "checked" not in vinkje(html).group(0)
    # De ideeën van 2027, ook die via een tussenstap hangen, met oude en nieuwe datum; niet die van 2028.
    assert "Proeftocht: vr 19 maa 2027 wordt ma 22 maa 2027" in html
    assert "Proefcursus: za 20 maa 2027 wordt za 27 maa 2027" in html
    assert "2028" not in html.split('id="wijzig-meeschuiven-lijst"', 1)[1].split("</ul>", 1)[0]
    # De ingevulde waarden staan er nog en de keuze gaat mee in de tweede verzending.
    assert 'value="2027-03-19"' in html and "Mijn tekst" in html
    assert 'name="keuze" value="ja"' in html
    assert str(idee(web_rol, "Proefles vlakwater", 2027).datum) == "2027-03-16"
    assert idee(web_rol, "Proefles vlakwater", 2027).eigen_datum is False
    assert acties(web_rol, x.id) == []


def test_de_tweede_verzending_zonder_vinkje_slaat_alleen_het_idee_zelf_op(wies, web_rol):
    zet_ketting(wies)
    x = idee(web_rol, "Proefles vlakwater", 2027)
    pad = f"/activiteiten/{x.id}"

    antwoord = post(
        wies,
        f"{pad}/opslaan",
        {**formulier_van(web_rol, x.id, datum="2027-03-19"), "keuze": "ja"},
        pad,
    )

    assert antwoord.status_code == 302
    assert str(idee(web_rol, "Proefles vlakwater", 2027).datum) == "2027-03-19"
    assert str(idee(web_rol, "Proeftocht", 2027).datum) == "2027-03-19"
    assert logregels(web_rol, Logregel.actie == "activiteit.meegeschoven") == []


def test_zonder_datumwijziging_of_afhankelijke_ideeen_is_opslaan_een_stap(wies, web_rol):
    zet_ketting(wies)
    x, c = (idee(web_rol, n, 2027) for n in ("Proefles vlakwater", "Proefcursus"))

    gelijk = post(
        wies,
        f"/activiteiten/{x.id}/opslaan",
        formulier_van(web_rol, x.id, beschrijving="Tekst"),
        f"/activiteiten/{x.id}",
    )
    geen = post(
        wies,
        f"/activiteiten/{c.id}/opslaan",
        formulier_van(web_rol, c.id, datum="2027-03-27"),
        f"/activiteiten/{c.id}",
    )

    assert (gelijk.status_code, geen.status_code) == (
        302,
        302,
    )  # de cursus heeft zelf niets dat afhangt
    assert str(idee(web_rol, "Proefcursus", 2027).datum) == "2027-03-27"


def test_het_vinkje_aan_schuift_de_hele_keten_evenveel_dagen_en_beschermt_ze(wies, web_rol):
    zet_ketting(wies)
    x, y, c = (idee(web_rol, n, 2027) for n in ("Proefles vlakwater", "Proeftocht", "Proefcursus"))
    pad = f"/activiteiten/{x.id}"

    # X gaat van di 16 naar vr 19 maart: drie dagen later.
    antwoord = post(
        wies, f"{pad}/opslaan",
        {**formulier_van(web_rol, x.id, datum="2027-03-19"), "keuze": "ja", "meeschuiven": "ja"}, pad,
    )  # fmt: skip

    assert antwoord.status_code == 302
    y2, c2 = idee(web_rol, "Proeftocht", 2027), idee(web_rol, "Proefcursus", 2027)
    assert str(y2.datum) == "2027-03-22"  # vr 19 maart plus drie dagen: ma
    # De cursus: za 20 maart plus drie dagen is di 23 maart; dat schuift naar de eerstvolgende zaterdag.
    assert str(c2.datum) == "2027-03-27"
    assert (y2.eigen_datum, c2.eigen_datum) == (True, True)
    assert (y2.einddatum, c2.einddatum) == (y2.datum, c2.datum)
    # 2028 blijft staan en X zelf is beschermd.
    assert idee(web_rol, "Proeftocht", 2028).eigen_datum is False
    assert idee(web_rol, "Proeftocht", 2028).datum.isoformat() == "2028-03-24"
    assert idee(web_rol, "Proefles vlakwater", 2027).eigen_datum is True
    # Een logregel per meegeschoven idee, met verwijzingen naar dat idee en naar X, in dezelfde transactie.
    regels = logregels(web_rol, Logregel.actie == "activiteit.meegeschoven")
    assert {tuple(r.verwijzingen) for r in regels} == {
        (f"activiteit:{y.id}", f"activiteit:{x.id}"),
        (f"activiteit:{c.id}", f"activiteit:{x.id}"),
    }
    assert regels[0].gegevens["datum"] == {"oud": "2027-03-19", "nieuw": "2027-03-22"}
    assert regels[1].gegevens["datum"] == {"oud": "2027-03-20", "nieuw": "2027-03-27"}
    assert regels[1].gegevens["eigen_datum"] == {"oud": False, "nieuw": True}
    assert acties(web_rol, y.id) == ["activiteit.meegeschoven"]
    assert acties(web_rol, x.id).count("activiteit.meegeschoven") == 2  # ook onder X te lezen
    html = wies.get(antwoord.headers["Location"]).text
    assert "Meegeschoven: Proeftocht naar ma 22 maa 2027, Proefcursus naar za 27 maa 2027." in html
    # Beschermd en dus met W6: za 27 maart ligt in Pasen.
    assert "Waarschuwing W6" in wies.get(f"/activiteiten/{c.id}").text


def test_een_voorstel_kiezen_kan_ook_met_meeschuiven_en_de_voorvertoning_toont_de_nieuwe_datums(
    wies, web_rol, eigenaar
):
    zet_laatste_vakantie(eigenaar)
    zet_ketting(wies)
    x = idee(web_rol, "Proefles vlakwater", 2027)

    html = wies.get(f"/activiteiten/{x.id}/andere-datum").text

    # X staat op di 16 maart; het eerste voorstel is di 23 maart (+7): de tocht gaat dan van vr 19 naar vr 26 maart.
    assert voorstellen_in(html)[0] == "di 23 maa 2027"
    assert "Proeftocht: vr 19 maa 2027 wordt vr 26 maa 2027" in html
    assert "checked" not in vinkje(html).group(0)
    post(wies, f"/activiteiten/{x.id}/verzetten", {"datum": "2027-03-23", "meeschuiven": "ja"},
         f"/activiteiten/{x.id}/andere-datum")  # fmt: skip
    assert str(idee(web_rol, "Proeftocht", 2027).datum) == "2027-03-26"
    assert len(logregels(web_rol, Logregel.actie == "activiteit.meegeschoven")) == 2


def test_alleen_ideeen_die_mogen_schuiven_schuiven_mee(wies, web_rol, eigenaar):
    zet_ketting(wies)
    x, y, c = (idee(web_rol, n, 2027) for n in ("Proefles vlakwater", "Proeftocht", "Proefcursus"))
    # Y is al met de hand gewijzigd (beschermd); C staat op klaar.
    post(wies, f"/activiteiten/{y.id}/opslaan", formulier_van(web_rol, y.id, beschrijving="Eigen tekst"),
         f"/activiteiten/{y.id}")  # fmt: skip
    eigenaar("UPDATE activiteit SET status = 'klaar' WHERE id = :i", i=c.id)

    eerste = post(
        wies,
        f"/activiteiten/{x.id}/opslaan",
        formulier_van(web_rol, x.id, datum="2027-03-23"),
        f"/activiteiten/{x.id}",
    )
    assert eerste.status_code == 302  # er is niets dat mee kan schuiven: geen tussenstap
    post(wies, f"/activiteiten/{x.id}/opslaan",
         {**formulier_van(web_rol, x.id, datum="2027-03-23"), "keuze": "ja", "meeschuiven": "ja"}, f"/activiteiten/{x.id}")  # fmt: skip

    assert str(idee(web_rol, "Proeftocht", 2027).datum) == "2027-03-19"
    assert str(idee(web_rol, "Proefcursus", 2027).datum) == "2027-03-20"
    assert logregels(web_rol, Logregel.actie == "activiteit.meegeschoven") == []


def test_alleen_het_idee_met_volgnummer_1_schuift_andere_ideeen_mee(wies, web_rol):
    x = maak(wies, **LAATSTE_ZONDAGEN)  # vier zondagen vanaf de laatste zondag van januari
    maak(wies, naam="Proeftocht", vorm="relatief", basis_id=str(x), verschil="1", maand="", n="",
         weekdag="", aantal="", stap="")  # fmt: skip
    tweede = idee(web_rol, "Zondagtocht", 2027, 2)

    antwoord = post(wies, f"/activiteiten/{tweede.id}/opslaan",
                    {**formulier_van(web_rol, tweede.id, datum="2027-02-08"), "keuze": "ja", "meeschuiven": "ja"},
                    f"/activiteiten/{tweede.id}")  # fmt: skip
    assert antwoord.status_code == 302
    assert logregels(web_rol, Logregel.actie == "activiteit.meegeschoven") == []


def test_een_wijziging_en_het_meeschuiven_slagen_samen_of_mislukken_samen(
    wies, web_rol, monkeypatch
):
    zet_ketting(wies)
    x = idee(web_rol, "Proefles vlakwater", 2027)
    echt = log.schrijf

    def faalt(actor, actie, verwijzingen, gegevens=None):
        if actie == "activiteit.meegeschoven":
            raise RuntimeError("proef")
        return echt(actor, actie, verwijzingen, gegevens)

    monkeypatch.setattr(log, "schrijf", faalt)
    web_rol.config["PROPAGATE_EXCEPTIONS"] = True

    with pytest.raises(RuntimeError, match="proef"):
        post(wies, f"/activiteiten/{x.id}/opslaan",
             {**formulier_van(web_rol, x.id, datum="2027-03-23"), "keuze": "ja", "meeschuiven": "ja"}, f"/activiteiten/{x.id}")  # fmt: skip

    assert str(idee(web_rol, "Proefles vlakwater", 2027).datum) == "2027-03-16"
    assert str(idee(web_rol, "Proeftocht", 2027).datum) == "2027-03-19"
    assert [r.actie for r in logregels(web_rol, Logregel.actie.like("activiteit.%"))] == []


# 6. Kees en andere weigeringen


def test_kees_krijgt_403_op_andere_datum_en_op_het_kiezen(wies, kees, bram, web_rol, eigenaar):
    zet_laatste_vakantie(eigenaar)
    activiteit_id = voeg_toe(wies, datum="2027-03-27")
    pad = f"/activiteiten/{activiteit_id}"

    assert kees.get(f"{pad}/andere-datum").status_code == 403
    antwoord = post(kees, f"{pad}/verzetten", {"datum": "2027-04-03"}, "/kalender")
    assert antwoord.status_code == 403
    assert str(rij(web_rol, activiteit_id).datum) == "2027-03-27"
    assert "Andere datum" not in kees.get(pad).text  # geen knop voor de kijker
    assert bram.get(f"{pad}/andere-datum").status_code == 200
    assert "Andere datum" in wies.get(pad).text


def test_een_activiteit_die_klaar_is_of_niet_bestaat_geeft_409_of_404(wies, web_rol, eigenaar):
    activiteit_id = voeg_toe(wies, datum="2027-03-27")
    pad = f"/activiteiten/{activiteit_id}"
    post(wies, f"{pad}/status", {"status": "klaar"}, pad)

    assert wies.get(f"{pad}/andere-datum").status_code == 409
    antwoord = post(wies, f"{pad}/verzetten", {"datum": "2027-04-03"}, pad)
    assert antwoord.status_code == 409 and "alleen te lezen" in antwoord.text
    assert str(rij(web_rol, activiteit_id).datum) == "2027-03-27"
    for onbekend in (9999, 2**63, 10**30):
        assert wies.get(f"/activiteiten/{onbekend}/andere-datum").status_code == 404
        assert (
            post(
                wies, f"/activiteiten/{onbekend}/verzetten", {"datum": "2027-04-03"}, pad
            ).status_code
            == 404
        )


@pytest.mark.parametrize("datum", ["", "morgen", "2027-02-30", "1900-01-01", "9999-12-31"])
def test_een_ongeldige_datum_geeft_422_met_de_melding_bovenaan_en_bewaart_niets(
    wies, web_rol, datum
):
    activiteit_id = voeg_toe(wies, datum="2027-03-27")
    pad = f"/activiteiten/{activiteit_id}"

    antwoord = post(wies, f"{pad}/verzetten", {"datum": datum}, pad)

    assert antwoord.status_code == 422
    assert 'role="alert"' in antwoord.text
    assert str(rij(web_rol, activiteit_id).datum) == "2027-03-27"
    assert acties(web_rol, activiteit_id) == ["activiteit.toegevoegd"]


def test_een_activiteit_van_meer_dagen_schuift_in_zijn_geheel(wies, web_rol):
    activiteit_id = voeg_toe(wies, datum="2027-06-01", einddatum="2027-06-03", begin="", eind="")
    pad = f"/activiteiten/{activiteit_id}"

    post(wies, f"{pad}/verzetten", {"datum": "2027-06-08"}, pad)

    a = rij(web_rol, activiteit_id)
    assert (str(a.datum), str(a.einddatum)) == ("2027-06-08", "2027-06-10")


def test_een_idee_van_voor_vandaag_schuift_niet_mee(wies, web_rol, eigenaar):
    zet_ketting(wies)
    x, y = (idee(web_rol, n, 2027) for n in ("Proefles vlakwater", "Proeftocht"))
    eigenaar(
        "UPDATE activiteit SET datum = '2026-11-01', einddatum = '2026-11-01' WHERE id = :i", i=y.id
    )

    post(wies, f"/activiteiten/{x.id}/verzetten", {"datum": "2027-03-23", "meeschuiven": "ja"},
         f"/activiteiten/{x.id}")  # fmt: skip

    assert str(idee(web_rol, "Proeftocht", 2027).datum) == "2026-11-01"
    assert str(idee(web_rol, "Proefcursus", 2027).datum) == "2027-03-27"  # de cursus schuift wel
