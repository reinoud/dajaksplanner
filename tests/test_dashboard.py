"""Het dashboard (M3-09, ADR-016, ADR-015), per acceptatiecriterium van #96.

Verzonnen namen: beheerder Bram, bewerker Wies, kijker Kees. De klok van de routes staat op di 2026-12-01.
Daaruit volgen de grenzen (gerekend met `app.planregels`, niet uit het hoofd):
- ideeën: tot en met di 2027-01-26 (dag 56); wo 2027-01-27 valt erbuiten;
- waarschuwingen: tot en met di 2027-06-01 (6 maanden, zelfde dag van de maand); wo 2027-06-02 valt erbuiten;
- aantallen: december 2026 tot en met mei 2028 (18 maanden).
Zonder vakanties in de database geeft elke dag W7 ("Er zijn nog geen vakanties bekend"); met één vakantie
in oktober 2028 (`zet_laatste_vakantie`) is een gewone dag zonder waarschuwing. Een cursus op zaterdag
15 mei 2027 geeft lessen op 15, 22 en 29 mei en 5 juni; 14 november 2026 geeft lessen op 14, 21 en 28 november
en 5 december. De domeinfuncties draaien als eigenaar, de routes als planner_web (`web_rol`).
"""

import re
from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine, text

from app.domein import dashboard, ideeen
from app.domein import kalender as kal
from tests.test_activiteiten import zet_laatste_vakantie
from tests.test_rollen import ingelogd

VANDAAG = date(2026, 12, 1)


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
def wies(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Wies", "bewerker")


@pytest.fixture
def bram(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Bram", "beheerder")


@pytest.fixture
def kees(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Kees", "kijker")


def zet(
    eigenaar, naam, datum, status="idee", einddatum=None, soort="overig", variant=None, niet=False
):
    """Zet een activiteit in de database; geeft haar id."""
    return eigenaar(
        "INSERT INTO activiteit (jaar, status, naam, commissie, soort, datum, einddatum, variant, niet_dit_jaar_op)"
        " VALUES (:j, :s, :n, 'Opleidingen', :k, :d, :e, :v, CASE WHEN :niet THEN now() END) RETURNING id",
        j=datum.year, s=status, n=naam, k=soort, d=datum, e=einddatum or datum, v=variant, niet=niet,
    )[0][0]  # fmt: skip


def namen(lijst):
    return [a.naam for a in lijst]


def pagina(client):
    antwoord = client.get("/")
    assert antwoord.status_code == 200
    return antwoord.text


# Criterium 1: de drie blokken. Eerst de grenzen, aan beide kanten.


def test_plus_maanden_houdt_de_dag_en_valt_terug_op_de_laatste_dag():
    assert ideeen.plus_maanden(date(2026, 12, 1), 6) == date(2027, 6, 1)
    assert ideeen.plus_maanden(date(2026, 8, 31), 6) == date(2027, 2, 28)
    assert ideeen.plus_maanden(date(2027, 8, 31), 6) == date(2028, 2, 29)  # schrikkeljaar
    assert ideeen.venster(date(2026, 12, 31)) == (date(2026, 12, 31), date(2028, 6, 30))


def test_ideeen_van_vandaag_tot_en_met_dag_56_en_niets_anders(web, eigenaar):
    zet(eigenaar, "Gisteren", VANDAAG - timedelta(1))
    zet(eigenaar, "Dag 57", VANDAAG + timedelta(57))
    zet(eigenaar, "Dag 56", VANDAAG + timedelta(56))
    zet(eigenaar, "Vandaag", VANDAAG)
    zet(eigenaar, "Dag 3", VANDAAG + timedelta(3))
    zet(eigenaar, "Al klaar", VANDAAG + timedelta(5), status="klaar")
    zet(eigenaar, "Dit jaar niet", VANDAAG + timedelta(6), niet=True)
    with web.app_context():
        assert namen(dashboard.komende_ideeen(VANDAAG)) == ["Vandaag", "Dag 3", "Dag 56"]


def test_waarschuwingen_tot_en_met_dezelfde_dag_zes_maanden_later(web, eigenaar):
    zet(eigenaar, "Eerste juni", date(2027, 6, 1), status="klaar")
    zet(eigenaar, "Tweede juni", date(2027, 6, 2))
    with web.app_context():
        assert [r.tekst for r in dashboard.komende_waarschuwingen(VANDAAG)] == ["Eerste juni"]


def test_een_activiteit_die_voor_vandaag_begint_telt_mee_als_ze_erna_eindigt(web, eigenaar):
    zet(eigenaar, "Loopt door", date(2026, 11, 30), einddatum=VANDAAG)
    zet(eigenaar, "Gisteren afgelopen", date(2026, 11, 29), einddatum=date(2026, 11, 30))
    with web.app_context():
        assert [r.tekst for r in dashboard.komende_waarschuwingen(VANDAAG)] == ["Loopt door"]


def test_waarschuwingen_gelden_voor_elke_status_maar_niet_voor_dit_jaar_niet(web, eigenaar):
    for dag, status in enumerate(("idee", "klaar", "concept", "op_de_site"), 10):
        zet(eigenaar, status, VANDAAG + timedelta(dag), status=status)
    zet(eigenaar, "Dit jaar niet", VANDAAG + timedelta(20), niet=True)
    with web.app_context():
        uit = dashboard.komende_waarschuwingen(VANDAAG)
    assert [(r.tekst, r.status) for r in uit] == [
        (s, s) for s in ("idee", "klaar", "concept", "op_de_site")
    ]


def test_een_activiteit_zonder_waarschuwing_staat_er_niet_op_en_een_met_wel(web, eigenaar):
    zet_laatste_vakantie(eigenaar)
    zet(eigenaar, "Rustig", date(2027, 3, 10))  # woensdag, geen feestdag, geen vakantie
    zet(
        eigenaar, "Open dag in het lange weekend", date(2027, 5, 15), soort="open_dag"
    )  # Pinksteren
    with web.app_context():
        uit = dashboard.komende_waarschuwingen(VANDAAG)
    assert [r.tekst for r in uit] == ["Open dag in het lange weekend"]
    assert {w.code for w in uit[0].waarschuwingen} == {"W1", "W6"}


def test_een_cursus_telt_per_les_en_alleen_de_lessen_in_de_periode(web, eigenaar):
    zet(eigenaar, "Aan het einde", date(2027, 5, 15), soort="cursus_beginners", variant="zaterdag")
    zet(eigenaar, "Bijna klaar", date(2026, 11, 14), soort="cursus_beginners", variant="zaterdag")
    with web.app_context():
        uit = dashboard.komende_waarschuwingen(VANDAAG)
    assert [(r.tekst, r.les, r.van) for r in uit] == [
        ("Bijna klaar", 4, date(2026, 12, 5)),
        ("Aan het einde", 1, date(2027, 5, 15)),
        ("Aan het einde", 2, date(2027, 5, 22)),
        ("Aan het einde", 3, date(2027, 5, 29)),
    ]  # les 4 van 'Aan het einde' valt op 5 juni, erna
    assert all({w.dag for w in r.waarschuwingen} == {r.van} for r in uit)


def test_aantallen_per_status_in_de_maand_van_de_begindatum_over_18_maanden(web, eigenaar):
    dag = date(2026, 12, 15)
    zet(eigenaar, "Voor de periode", date(2026, 11, 30))
    zet(eigenaar, "Begin van de maand", date(2026, 12, 1))  # voor 'vandaag', wel in de maand
    zet(eigenaar, "Klaar", date(2026, 12, 20), status="klaar")
    zet(
        eigenaar, "Over de jaarwisseling", date(2026, 12, 30), einddatum=date(2027, 1, 2)
    )  # telt in december
    zet(eigenaar, "Dit jaar niet", date(2026, 12, 21), niet=True)
    zet(
        eigenaar, "Cursus", date(2027, 1, 30), soort="cursus_beginners", variant="zaterdag"
    )  # lessen in februari
    zet(eigenaar, "Laatste dag", date(2028, 5, 31), status="op_de_site")
    zet(eigenaar, "Na de periode", date(2028, 6, 1))
    with web.app_context():
        uit = dashboard.aantallen(dag)
    assert [m for m, _ in uit] == kal.maanden(date(2026, 12, 1), date(2028, 5, 31))
    assert len(uit) == 18
    per_maand = dict(uit)
    # volgorde: idee, klaar, concept, op de site; de jaarwisseling telt in december
    assert per_maand[date(2026, 12, 1)] == [2, 1, 0, 0]
    assert per_maand[date(2027, 1, 1)] == [1, 0, 0, 0]
    assert per_maand[date(2027, 2, 1)] == [0, 0, 0, 0]
    assert per_maand[date(2028, 5, 1)] == [0, 0, 0, 1]
    assert sum(sum(n) for _, n in uit) == 5


# Criterium 2: wat er niet op staat.


def test_een_wekelijkse_tocht_staat_er_niet_op(kees, eigenaar):
    eigenaar(
        "INSERT INTO wekelijkse_tocht (naam, weekdag, begin, eind, periode)"
        " VALUES ('Dinsdagtocht', 1, '19:00', '21:00', 'hele_jaar')"
    )
    zet(eigenaar, "Proefles vlakwater", date(2026, 12, 8))  # dinsdag: botst met de tocht, W8
    html = pagina(kees)
    assert "Proefles vlakwater" in html
    assert "Waarschuwing W8" in html
    assert html.count("Dinsdagtocht") == 1  # alleen in de tekst van W8, nooit als regel


def test_een_idee_met_dit_jaar_niet_staat_nergens_op(kees, eigenaar):
    zet(eigenaar, "Gekozen als niet", date(2026, 12, 8), niet=True)
    html = pagina(kees)
    assert "Gekozen als niet" not in html
    assert "Er staan geen ideeën" in html
    assert "Er zijn geen waarschuwingen" in html


# Criterium 3: elke rol 200, een kijker ziet geen wijzigknop, en de pagina leest alleen.


@pytest.mark.parametrize("rol", ["bram", "wies", "kees"])
def test_elke_rol_opent_het_dashboard_met_de_drie_blokken_en_de_link_naar_een_activiteit(
    rol, request, eigenaar
):
    client = request.getfixturevalue(rol)
    activiteit_id = zet(eigenaar, "Proefles vlakwater", date(2026, 12, 8))
    html = pagina(client)
    for kop in (
        "Ideeën in de komende 8 weken",
        "Waarschuwingen in de komende 6 maanden",
        "Aantallen per maand",
    ):
        assert kop in html
    assert f'href="/activiteiten/{activiteit_id}"' in html
    assert "Waarschuwing W7" in html
    assert "december 2026" in html and "mei 2028" in html
    assert (
        client.get(f"/activiteiten/{activiteit_id}").status_code == 200
    )  # de link werkt voor elke rol


def test_het_dashboard_heeft_voor_niemand_een_knop_of_formulier_om_te_wijzigen(
    kees, wies, eigenaar
):
    zet(eigenaar, "Proefles vlakwater", date(2026, 12, 8))
    assert "/activiteiten/nieuw" not in pagina(wies)
    assert "/activiteiten/nieuw" not in pagina(kees)
    main = pagina(kees).split("<main")[-1]
    assert "<button" not in main and "<form" not in main and "<input" not in main


def test_het_dashboard_schrijft_niets(kees, eigenaar):
    zet(eigenaar, "Proefles vlakwater", date(2026, 12, 8))
    sql = "SELECT (SELECT count(*) FROM logregel), (SELECT count(*) FROM activiteit)"
    voor = eigenaar(sql)
    pagina(kees)
    assert eigenaar(sql) == voor


# Lege staat


def test_zonder_ideeen_en_waarschuwingen_staat_er_een_zin_en_blijft_de_tabel(kees):
    html = pagina(kees)
    assert "Er staan geen ideeën in de komende 8 weken." in html
    assert "Er zijn geen waarschuwingen in de komende 6 maanden." in html
    assert html.count("<tr>") == 19  # kopregel en 18 maanden
    assert 'class="pl-kal__lijst"' not in html  # geen leeg blok


def test_activiteiten_buiten_de_periodes_geven_nog_steeds_de_lege_zinnen(kees, eigenaar):
    zet_laatste_vakantie(eigenaar)
    zet(eigenaar, "Te ver weg", date(2027, 6, 2))
    zet(eigenaar, "Rustig", date(2027, 3, 10))
    html = pagina(kees)
    assert "Er staan geen ideeën" in html and "Er zijn geen waarschuwingen" in html


# De pagina zelf: getoonde tellingen, lessen, statuslabels en perioden.


def test_de_pagina_toont_de_tellingen_de_lessen_het_statuslabel_en_de_periode(kees, eigenaar):
    zet(eigenaar, "Proefles vlakwater", date(2026, 12, 8))
    zet(
        eigenaar,
        "Kennismakingscursus",
        date(2026, 12, 5),
        soort="cursus_beginners",
        variant="zaterdag",
    )
    zet(eigenaar, "Weekendkamp", date(2026, 12, 10), status="klaar", einddatum=date(2026, 12, 12))
    html = pagina(kees)
    rij = next(r for r in html.split("<tr>") if "december 2026" in r)
    assert re.findall(r"<td>(\d+)</td>", rij) == [
        "2",
        "1",
        "0",
        "0",
    ]  # idee, klaar, concept, op de site
    rij = next(r for r in html.split("<tr>") if "januari 2027" in r)
    assert re.findall(r"<td>(\d+)</td>", rij) == ["0", "0", "0", "0"]
    for les in range(1, 5):
        assert f"Kennismakingscursus, les {les} van 4" in html
    assert "Weekendkamp" in html and "do 10 dec t/m za 12 dec" in html
    kamp = next(r for r in html.split("<li ") if "Weekendkamp" in r)
    assert ">Klaar</span>" in kamp and "pl-status--klaar" in kamp
