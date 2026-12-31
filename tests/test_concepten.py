"""Klaar voor de site (M4-06, #164, ADR-012): klare activiteiten kiezen, opnieuw openen, terugzetten op klaar,
een lezing aanvragen en het proefconcept, per acceptatiecriterium.

De routes draaien als databaserol planner_web (`web_rol`), dus een ontbrekend recht valt hier op. Namen zijn
verzonnen: beheerder Bram, bewerker Wies, kijker Kees. De klok staat op 2026-12-01. De cursus begint op za
2027-02-06 (lessen op 6, 13, 20 en 27 februari); de proefles is een gewone activiteit van één dag.
"""

import re
import threading
from datetime import date, time

import pytest
from sqlalchemy import create_engine, func, insert, select, text
from sqlalchemy.exc import IntegrityError

from app.domein import activiteiten, concepten, log
from app.domein.vaste_activiteiten import Geweigerd
from app.models import Logregel, Opdracht, db
from app.planregels import lessen
from tests.hulp import post
from tests.test_rollen import ingelogd

PAGINA = "/klaar-voor-de-site"
KENMERK = re.compile(r"[0-9a-f]{16}")
BRAM = log.Actor("account", 1, "Bram", "beheerder")


@pytest.fixture
def bram(web_rol, maak_account, klok):
    web_rol.config["CONCEPTEN_INGESCHAKELD"] = "aan"
    return ingelogd(web_rol, maak_account, klok, "Bram", "beheerder")


@pytest.fixture
def eigenaar(gemigreerde_db):
    """Een verbinding als eigenaar: zet gegevens klaar die een rol zelf niet mag zetten."""
    engine = create_engine(gemigreerde_db)

    def voer_uit(sql, **p):
        with engine.begin() as c:
            r = c.execute(text(sql), p)
            return [dict(x) for x in r.mappings()] if r.returns_rows else None

    yield voer_uit
    engine.dispose()


def maak(eigenaar, naam="Proefles vlakwater", status="klaar", **kw):
    """Een activiteit als de eigenaar; geeft haar id. Standaard één dag, van 10:00 tot 12:00."""
    waarden = {
        "jaar": 2027,
        "naam": naam,
        "commissie": "Testcommissie",
        "soort": "overig",
        "status": status,
        "datum": date(2027, 3, 6),
        "einddatum": date(2027, 3, 6),
        "begin": time(10, 0),
        "eind": time(12, 0),
        **kw,
    }
    kolommen = ", ".join(waarden)
    return eigenaar(
        f"INSERT INTO activiteit ({kolommen}) VALUES ({', '.join(':' + k for k in waarden)}) RETURNING id",
        **waarden,
    )[0]["id"]


def maak_cursus(eigenaar, naam="Kennismakingscursus", **kw):
    return maak(
        eigenaar,
        naam,
        soort="cursus_beginners",
        variant="zaterdag",
        datum=date(2027, 2, 6),
        einddatum=date(2027, 2, 6),
        begin=time(9, 0),
        eind=time(12, 0),
        **kw,
    )


def opdrachten(eigenaar, activiteit_id=None):
    zoek = "SELECT * FROM opdracht" + (" WHERE activiteit_id = :a" if activiteit_id else "")
    return eigenaar(zoek + " ORDER BY id", a=activiteit_id)


def status_van(eigenaar, activiteit_id):
    return eigenaar("SELECT status FROM activiteit WHERE id = :i", i=activiteit_id)[0]["status"]


def regels(web, actie):
    with web.app_context():
        return list(db.session.scalars(select(Logregel).where(Logregel.actie == actie)))


def kies(client, *ids):
    return post(client, f"{PAGINA}/kiezen", {"activiteit": [str(i) for i in ids]}, PAGINA)


# Criterium 1: een cursus en een thema-avond kiezen geeft vijf opdrachten en status concept


def test_een_cursus_en_een_thema_avond_kiezen_geeft_vijf_opdrachten_en_status_concept(
    bram, eigenaar, web_rol
):
    cursus = maak_cursus(eigenaar)
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond", begin=None, eind=None)

    antwoord = kies(bram, cursus, avond)

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith(PAGINA)
    rijen = opdrachten(eigenaar)
    assert len(rijen) == 5
    assert all(KENMERK.fullmatch(r["kenmerk"]) for r in rijen)
    assert len({r["kenmerk"] for r in rijen}) == 5
    assert status_van(eigenaar, cursus) == status_van(eigenaar, avond) == "concept"
    assert all(
        r["uitkomst"] is None and r["wp_id"] is None and not r["gepubliceerd"] for r in rijen
    )
    # Dezelfde lesdatums als de pagina van de activiteit, met begin en eind van de cursus.
    assert [(r["les"], r["datum"], r["einddatum"]) for r in opdrachten(eigenaar, cursus)] == [
        (n, d, d) for n, d in enumerate(lessen(date(2027, 2, 6), "zaterdag"), 1)
    ]
    assert {(r["begin"], r["eind"]) for r in opdrachten(eigenaar, cursus)} == {
        (time(9, 0), time(12, 0))
    }
    (avond_opdracht,) = opdrachten(eigenaar, avond)
    assert (avond_opdracht["les"], avond_opdracht["begin"], avond_opdracht["eind"]) == (
        0,
        None,
        None,
    )
    # De pagina toont de opdrachten met hun kenmerk en stand, en de melding na het kiezen.
    html = bram.get(PAGINA).text
    assert "2 activiteit(en) klaargezet: 5 nieuwe en 0 heropende" in html
    assert all(r["kenmerk"] in html for r in rijen)
    assert html.count("Open, de container pakt haar op") == 5
    # Per activiteit één logregel, zonder titel of omschrijving.
    gelogd = regels(web_rol, "concept.klaargezet")
    assert sorted(r.verwijzingen for r in gelogd) == sorted(
        [[f"activiteit:{cursus}"], [f"activiteit:{avond}"]]
    )
    assert {r.actor_naam for r in gelogd} == {"Bram"}
    assert sorted(r.gegevens["opdrachten"] for r in gelogd) == [1, 4]
    assert "Kennismakingscursus" not in str([r.gegevens for r in gelogd])


# Criterium 2: nog eens kiezen geeft geen tweede opdracht


def test_nog_eens_kiezen_geeft_geen_tweede_opdracht(bram, eigenaar):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    kies(bram, avond)
    (eerste,) = opdrachten(eigenaar)

    antwoord = kies(bram, avond)

    assert antwoord.status_code == 302
    assert opdrachten(eigenaar) == [eerste]
    assert "Overgeslagen: 1." in bram.get(PAGINA).text


def test_een_race_om_dezelfde_activiteit_geeft_een_opdracht(web_rol, bram, eigenaar):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    with web_rol.app_context():  # de eerste beheerder laadt de activiteit als klaar
        db.session.get(concepten.Activiteit, avond)
        with web_rol.app_context():  # de tweede kiest en commit tussen laden en schrijven
            assert concepten.kies(BRAM, [avond])["opdrachten"] == 1
        aantallen = concepten.kies(BRAM, [avond])  # de eerste ziet de nieuwe stand: concept

    assert aantallen == {"activiteiten": 0, "opdrachten": 0, "heropend": 0, "overgeslagen": 1}
    assert len(opdrachten(eigenaar)) == 1


def test_zonder_race_maakt_dezelfde_aanroep_wel_een_opdracht(web_rol, eigenaar):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    with web_rol.app_context():
        assert concepten.kies(BRAM, [avond])["opdrachten"] == 1  # positieve controle voor de race
    assert len(opdrachten(eigenaar)) == 1


def test_de_database_weigert_een_tweede_opdracht_voor_dezelfde_les(web_rol, eigenaar):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    rij = {
        "activiteit_id": avond,
        "les": 0,
        "datum": date(2027, 3, 6),
        "einddatum": date(2027, 3, 6),
    }
    with web_rol.app_context():
        db.session.execute(insert(Opdracht).values({**rij, "kenmerk": "0123456789abcdef"}))
        db.session.commit()
        with pytest.raises(IntegrityError, match="uq_opdracht_activiteit_les"):
            db.session.execute(insert(Opdracht).values({**rij, "kenmerk": "fedcba9876543210"}))
        db.session.rollback()


# Criterium 5: de knop uit, Wies of Kees


def test_met_de_knop_uit_is_de_knop_weg_en_geven_kiezen_en_opnieuw_403(bram, eigenaar, web_rol):
    web_rol.config["CONCEPTEN_INGESCHAKELD"] = "uit"
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    gesloten = maak(eigenaar, "Gesloten", status="concept")
    eigenaar(
        "INSERT INTO opdracht (activiteit_id, kenmerk, datum, einddatum, uitkomst, reden) "
        "VALUES (:a, 'aaaaaaaaaaaaaaaa', '2027-03-06', '2027-03-06', 'mislukt', 'site_geweigerd')",
        a=gesloten,
    )
    (opdracht,) = opdrachten(eigenaar)

    html = bram.get(PAGINA).text

    assert "Concepten klaarzetten staat uit" in html
    assert "Thema-avond veiligheid" in html  # de lijst blijft te lezen
    assert "Zet de gekozen activiteiten klaar" not in html and "Opnieuw openen" not in html
    assert kies(bram, avond).status_code == 403
    assert (
        post(bram, f"{PAGINA}/opdrachten/{opdracht['id']}/opnieuw", {}, PAGINA).status_code == 403
    )
    assert opdrachten(eigenaar) == [opdracht] and status_van(eigenaar, avond) == "klaar"
    assert bram.get(PAGINA).status_code == 200


def test_met_de_knop_aan_staat_de_knop_er(bram, eigenaar):
    maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")

    html = bram.get(PAGINA).text

    assert "Zet de gekozen activiteiten klaar als concept" in html
    assert "Concepten klaarzetten staat uit" not in html


@pytest.mark.parametrize("naam,rol", [("Wies", "bewerker"), ("Kees", "kijker")])
def test_bewerker_en_kijker_krijgen_403_op_de_pagina_en_de_routes(
    web_rol, maak_account, klok, eigenaar, naam, rol
):
    web_rol.config["CONCEPTEN_INGESCHAKELD"] = "aan"
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    concept = maak(eigenaar, "Concept", status="concept")
    client = ingelogd(web_rol, maak_account, klok, naam, rol)
    token = client.get("/").text.split('name="csrf_token" value="')[1].split('"')[0]

    assert client.get(PAGINA).status_code == 403
    for pad, data in (
        (f"{PAGINA}/kiezen", {"activiteit": [str(avond)]}),
        (f"{PAGINA}/opdrachten/1/opnieuw", {}),
        (f"{PAGINA}/lezen", {}),
        (f"/activiteiten/{concept}/terugzetten", {}),
    ):
        antwoord = client.post(pad, data={**data, "csrf_token": token})
        assert antwoord.status_code == 403, pad
    assert opdrachten(eigenaar) == []
    assert status_van(eigenaar, avond) == "klaar" and status_van(eigenaar, concept) == "concept"
    assert eigenaar("SELECT count(*) AS n FROM leesverzoek")[0]["n"] == 0


@pytest.mark.parametrize(
    "waarden",
    [[], ["abc"], ["0"], ["-1"], [str(2**31)], [str(2**63)], ["1", "x"], ["١٢"]],
)
def test_ongeldige_keuzes_geven_422_en_geen_500(bram, eigenaar, waarden):
    maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")

    antwoord = post(bram, f"{PAGINA}/kiezen", {"activiteit": waarden}, PAGINA)

    assert antwoord.status_code == 422
    assert "Kies minstens één activiteit" in antwoord.text
    assert opdrachten(eigenaar) == []


def test_te_veel_keuzes_in_een_keer_geeft_422(bram):
    antwoord = post(
        bram,
        f"{PAGINA}/kiezen",
        {"activiteit": [str(i) for i in range(1, concepten.MAX_KEUZE + 2)]},
        PAGINA,
    )

    assert antwoord.status_code == 422


def test_een_activiteit_die_niet_klaar_is_of_niet_bestaat_wordt_overgeslagen(bram, eigenaar):
    idee = maak(eigenaar, "Nog een idee", status="idee")

    antwoord = kies(bram, idee, 999999)

    assert antwoord.status_code == 302
    assert opdrachten(eigenaar) == [] and status_van(eigenaar, idee) == "idee"
    assert "Overgeslagen: 2." in bram.get(PAGINA).text


# Criterium 4: opnieuw openen en terugzetten op klaar met hetzelfde kenmerk


def test_een_mislukte_opdracht_gaat_opnieuw_open_met_hetzelfde_kenmerk(bram, eigenaar, web_rol):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    kies(bram, avond)
    (opdracht,) = opdrachten(eigenaar)
    eigenaar("UPDATE opdracht SET uitkomst = 'mislukt', reden = 'site_geweigerd'")
    html = bram.get(PAGINA).text
    assert "Mislukt: de site weigerde de inlog of het recht" in html

    antwoord = post(bram, f"{PAGINA}/opdrachten/{opdracht['id']}/opnieuw", {}, PAGINA)

    assert antwoord.status_code == 302
    (daarna,) = opdrachten(eigenaar)
    assert (daarna["kenmerk"], daarna["uitkomst"], daarna["reden"]) == (
        opdracht["kenmerk"],
        None,
        None,
    )
    assert "De opdracht staat weer open, met hetzelfde kenmerk." in bram.get(PAGINA).text
    (regel,) = regels(web_rol, "concept.heropend")
    assert regel.verwijzingen == [f"activiteit:{avond}", f"opdracht:{opdracht['id']}"]
    assert regel.gegevens["uitkomst"] == {"oud": "mislukt", "nieuw": None}
    assert "Thema-avond" not in str(regel.gegevens)


def test_een_onzekere_opdracht_gaat_ook_opnieuw_open(bram, eigenaar):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    kies(bram, avond)
    (opdracht,) = opdrachten(eigenaar)
    eigenaar("UPDATE opdracht SET uitkomst = 'onzeker', reden = 'site_onleesbaar'")

    assert (
        post(bram, f"{PAGINA}/opdrachten/{opdracht['id']}/opnieuw", {}, PAGINA).status_code == 302
    )
    assert opdrachten(eigenaar)[0]["uitkomst"] is None


@pytest.mark.parametrize(
    "zet",
    [
        "uitkomst = NULL",  # al open
        "uitkomst = 'gelukt', wp_id = 7",  # gelukt
    ],
)
def test_een_open_of_gelukte_opdracht_gaat_niet_opnieuw_open(bram, eigenaar, web_rol, zet):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    kies(bram, avond)
    eigenaar(f"UPDATE opdracht SET {zet}")
    (voor,) = opdrachten(eigenaar)

    antwoord = post(bram, f"{PAGINA}/opdrachten/{voor['id']}/opnieuw", {}, PAGINA)

    assert antwoord.status_code == 409
    assert "al open of gelukt" in antwoord.text
    assert opdrachten(eigenaar) == [voor]
    assert regels(web_rol, "concept.heropend") == []


@pytest.mark.parametrize("opdracht_id", [999999, 2**31, 2**63, 2**70])
def test_een_onbekende_opdracht_opnieuw_openen_geeft_404(bram, opdracht_id):
    assert post(bram, f"{PAGINA}/opdrachten/{opdracht_id}/opnieuw", {}, PAGINA).status_code == 404


def maak_concept_cursus(bram, eigenaar):
    """Een cursus op concept: les 1 en 2 gepubliceerd, les 3 gelukt en les 4 mislukt."""
    cursus = maak_cursus(eigenaar)
    kies(bram, cursus)
    eigenaar(
        "UPDATE opdracht SET uitkomst = 'gelukt', wp_id = 100 + les, gepubliceerd = (les <= 2) "
        "WHERE les <= 3"
    )
    eigenaar("UPDATE opdracht SET uitkomst = 'mislukt', reden = 'site_geweigerd' WHERE les = 4")
    return cursus


def test_terugzetten_en_opnieuw_kiezen_opent_alleen_de_lessen_die_nog_niet_gepubliceerd_zijn(
    bram, eigenaar, web_rol
):
    cursus = maak_concept_cursus(bram, eigenaar)
    voor = opdrachten(eigenaar)
    assert "Zet terug op klaar" in bram.get(f"/activiteiten/{cursus}").text

    antwoord = post(bram, f"/activiteiten/{cursus}/terugzetten", {}, f"/activiteiten/{cursus}")

    assert antwoord.status_code == 302
    assert status_van(eigenaar, cursus) == "klaar"
    assert opdrachten(eigenaar) == voor  # terugzetten verandert de opdrachten niet
    (regel,) = regels(web_rol, "concept.terug_op_klaar")
    assert regel.verwijzingen == [f"activiteit:{cursus}"]
    assert (
        "Kies haar op Klaar voor de site om haar opnieuw te sturen."
        in bram.get(f"/activiteiten/{cursus}").text
    )
    assert "(opnieuw sturen, zelfde kenmerk)" in bram.get(PAGINA).text

    kies(bram, cursus)

    na = opdrachten(eigenaar)
    assert [r["kenmerk"] for r in na] == [
        r["kenmerk"] for r in voor
    ]  # hetzelfde kenmerk, geen nieuwe
    assert [(r["les"], r["uitkomst"], r["gepubliceerd"]) for r in na] == [
        (1, "gelukt", True),  # al op de site: blijft
        (2, "gelukt", True),
        (3, None, False),  # gelukt maar nog niet gepubliceerd: opnieuw open
        (4, None, False),  # mislukt: opnieuw open
    ]
    assert [r["datum"] for r in na] == [r["datum"] for r in voor]  # de begindatum blijft vast
    assert status_van(eigenaar, cursus) == "concept"
    (gelogd,) = [r for r in regels(web_rol, "concept.klaargezet") if r.gegevens["heropend"]]
    assert (gelogd.gegevens["opdrachten"], gelogd.gegevens["heropend"]) == (0, 2)


def test_terugzetten_weigert_zolang_de_activiteit_een_open_opdracht_heeft(bram, eigenaar, web_rol):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    kies(bram, avond)  # de opdracht is open: de container pakt haar op
    voor = opdrachten(eigenaar)

    antwoord = post(bram, f"/activiteiten/{avond}/terugzetten", {}, f"/activiteiten/{avond}")

    assert antwoord.status_code == 409 and "nog een open opdracht" in antwoord.text
    assert status_van(eigenaar, avond) == "concept" and opdrachten(eigenaar) == voor
    assert regels(web_rol, "concept.terug_op_klaar") == []
    eigenaar(
        "UPDATE opdracht SET uitkomst = 'mislukt', reden = 'site_geweigerd'"
    )  # gesloten: mag wel
    assert (
        post(bram, f"/activiteiten/{avond}/terugzetten", {}, f"/activiteiten/{avond}").status_code
        == 302
    )


def test_een_opdracht_opnieuw_openen_mag_alleen_als_de_activiteit_op_concept_staat(
    bram, eigenaar, web_rol
):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    kies(bram, avond)
    eigenaar("UPDATE opdracht SET uitkomst = 'mislukt', reden = 'site_geweigerd'")
    eigenaar("UPDATE activiteit SET status = 'klaar' WHERE id = :i", i=avond)
    (voor,) = opdrachten(eigenaar)

    antwoord = post(bram, f"{PAGINA}/opdrachten/{voor['id']}/opnieuw", {}, PAGINA)

    assert antwoord.status_code == 409 and "staat niet op concept" in antwoord.text
    assert opdrachten(eigenaar) == [voor] and regels(web_rol, "concept.heropend") == []


def test_twee_beheerders_die_tegelijk_kiezen_maken_samen_een_opdracht(
    web_rol, eigenaar, gemigreerde_db
):
    """Beheerder A heeft de rij vergrendeld (zoals `kies`) en maakt de opdracht; B moet wachten en overslaan.
    Zonder `with_for_update` leest B de oude status klaar en maakt hij een tweede opdracht of botst hij."""
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    uit = {}

    def b():
        with web_rol.app_context():
            uit["b"] = concepten.kies(log.Actor("account", 2, "Wies", "beheerder"), [avond])

    with create_engine(gemigreerde_db).connect() as c:
        c.execute(text("SELECT id FROM activiteit WHERE id = :i FOR UPDATE"), {"i": avond})
        t = threading.Thread(target=b)
        t.start()
        t.join(1.0)
        assert t.is_alive(), "B wacht niet op het slot van A"
        c.execute(text("UPDATE activiteit SET status = 'concept' WHERE id = :i"), {"i": avond})
        c.execute(
            text(
                "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum) "
                "VALUES (:i, 0, 'abcdefabcdefabcd', '2027-03-06', '2027-03-06')"
            ),
            {"i": avond},
        )
        c.commit()
    t.join(10)

    assert uit["b"]["overgeslagen"] == 1 and uit["b"]["opdrachten"] == 0
    assert len(opdrachten(eigenaar)) == 1


WIES = log.Actor("account", 2, "Wies", "beheerder")


def _gesloten_opdracht(eigenaar, a):
    return eigenaar(
        "INSERT INTO opdracht (activiteit_id, les, kenmerk, datum, einddatum, uitkomst, reden) "
        "VALUES (:a, 0, 'abcdefabcdefabcd', '2027-03-06', '2027-03-06', 'mislukt', 'site_geweigerd') "
        "RETURNING id",
        a=a,
    )[0]["id"]


def test_race_heropen_en_terugzetten(web_rol, eigenaar, monkeypatch):
    """Heropen heeft de activiteit al gelezen (concept), terugzetten slaat er tussendoor. Blijft de invariant
    'klaar heeft geen open opdracht' staan?"""
    a = maak(eigenaar, "Concept", status="concept")
    oid = _gesloten_opdracht(eigenaar, a)
    gelezen, verder = threading.Event(), threading.Event()
    echt = log.schrijf

    def schrijf(actor, actie, *rest):
        if actie == "concept.heropend":
            gelezen.set()
            verder.wait(10)
        return echt(actor, actie, *rest)

    monkeypatch.setattr(concepten.log, "schrijf", schrijf)
    uit = {}

    def heropen():
        with web_rol.app_context():
            try:
                concepten.heropen(BRAM, oid)
                uit["h"] = "ok"
            except Geweigerd:
                uit["h"] = "geweigerd"

    def terug():
        with web_rol.app_context():
            try:
                concepten.terugzetten(WIES, a)
                uit["t"] = "ok"
            except Geweigerd:
                uit["t"] = "geweigerd"

    th = threading.Thread(target=heropen)
    th.start()
    assert gelezen.wait(5)
    tt = threading.Thread(target=terug)
    tt.start()
    tt.join(1.5)
    uit["t_wachtte"] = tt.is_alive()
    verder.set()
    th.join(10)
    tt.join(10)
    status = status_van(eigenaar, a)
    open_ = opdrachten(eigenaar)[0]["uitkomst"] is None
    assert not (status == "klaar" and open_), "klaar met een open opdracht"


def test_terugzetten_mag_alleen_bij_status_concept(bram, eigenaar):
    klaar = maak(eigenaar, "Klaar", status="klaar")
    idee = maak(eigenaar, "Idee", status="idee")
    site = maak(eigenaar, "Op de site", status="op_de_site")

    for activiteit in (klaar, idee, site):
        antwoord = post(
            bram, f"/activiteiten/{activiteit}/terugzetten", {}, f"/activiteiten/{activiteit}"
        )
        assert antwoord.status_code == 409, activiteit
        assert "niet op concept" in antwoord.text
    assert [status_van(eigenaar, a) for a in (klaar, idee, site)] == ["klaar", "idee", "op_de_site"]
    for activiteit in (klaar, idee):  # het paneel staat alleen bij een concept
        assert "Zet terug op klaar" not in bram.get(f"/activiteiten/{activiteit}").text


@pytest.mark.parametrize("activiteit_id", [999999, 2**31, 2**63])
def test_terugzetten_van_een_onbekende_activiteit_geeft_404(bram, activiteit_id):
    pad = f"/activiteiten/{activiteit_id}/terugzetten"

    assert post(bram, pad, {}, PAGINA).status_code == 404


def test_een_activiteit_met_opdrachten_kan_niet_terug_naar_idee(bram, eigenaar, web_rol):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    kies(bram, avond)
    eigenaar(
        "UPDATE opdracht SET uitkomst = 'mislukt', reden = 'site_geweigerd'"
    )  # gesloten: terugzetten mag
    post(bram, f"/activiteiten/{avond}/terugzetten", {}, f"/activiteiten/{avond}")
    assert status_van(eigenaar, avond) == "klaar"
    assert "Terug naar idee" not in bram.get(f"/activiteiten/{avond}").text  # de knop is weg

    antwoord = post(
        bram, f"/activiteiten/{avond}/status", {"status": "idee"}, f"/activiteiten/{avond}"
    )

    assert antwoord.status_code == 409
    assert "staat al een concept in WordPress" in antwoord.text
    assert status_van(eigenaar, avond) == "klaar"


def test_een_klare_activiteit_zonder_opdrachten_kan_nog_terug_naar_idee(bram, eigenaar):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")

    antwoord = post(
        bram, f"/activiteiten/{avond}/status", {"status": "idee"}, f"/activiteiten/{avond}"
    )

    assert antwoord.status_code == 302
    assert status_van(eigenaar, avond) == "idee"


# V7: een lezing aanvragen


def test_een_lezing_aanvragen_zet_een_leesverzoek_klaar_en_een_tweede_komt_er_niet_bij(
    bram, eigenaar, web_rol
):
    web_rol.config["CONCEPTEN_INGESCHAKELD"] = "uit"  # lezen mag altijd

    eerste = post(bram, f"{PAGINA}/lezen", {}, PAGINA)
    tweede = post(bram, f"{PAGINA}/lezen", {}, PAGINA)

    assert eerste.status_code == tweede.status_code == 302
    assert eigenaar("SELECT count(*) AS n FROM leesverzoek")[0]["n"] == 1
    assert len(regels(web_rol, "site.lezen_aangevraagd")) == 1
    assert "Er staat al een leesverzoek klaar." in bram.get(PAGINA).text


# Het proefconcept: flask concepten proef


def proef(app, activiteit_id):
    return app.test_cli_runner().invoke(args=["concepten", "proef", str(activiteit_id)])


@pytest.mark.parametrize("app_naam", ["web", "web_rol"])
def test_proef_maakt_een_opdracht_voor_een_klare_activiteit_ook_met_de_knop_uit(
    request, eigenaar, app_naam
):
    app = request.getfixturevalue(app_naam)  # web_rol toetst de rechten van planner_web
    assert app.config["CONCEPTEN_INGESCHAKELD"] == "uit"
    avond = maak(eigenaar, "Proefles vlakwater")

    uitvoer = proef(app, avond)

    assert uitvoer.exit_code == 0, uitvoer.output
    (opdracht,) = opdrachten(eigenaar)
    assert f"slug planner-{opdracht['kenmerk']}" in uitvoer.output
    assert KENMERK.fullmatch(opdracht["kenmerk"]) and opdracht["les"] == 0
    assert status_van(eigenaar, avond) == "concept"
    (regel,) = regels(app, "concept.proef")
    assert (regel.actor_soort, regel.actor_naam) == ("cli", "cli")
    assert regel.verwijzingen == [f"activiteit:{avond}"]
    assert "Proefles" not in str(regel.gegevens)


@pytest.mark.parametrize(
    "maak_rij,melding",
    [
        (lambda e: maak_cursus(e), "cursus of training"),
        (lambda e: maak(e, status="idee"), "niet de status klaar"),
        (lambda e: maak(e, status="concept"), "niet de status klaar"),
        (lambda e: maak(e, soort="training", variant="zaterdag"), "cursus of training"),
    ],
)
def test_proef_weigert_wat_geen_klare_losse_activiteit_is(web_rol, eigenaar, maak_rij, melding):
    activiteit = maak_rij(eigenaar)

    uitvoer = proef(web_rol, activiteit)

    assert uitvoer.exit_code != 0
    assert melding in uitvoer.output
    assert opdrachten(eigenaar) == []
    assert regels(web_rol, "concept.proef") == []


def test_proef_weigert_als_er_al_een_opdracht_is_en_een_onbekende_activiteit(web_rol, eigenaar):
    avond = maak(eigenaar)
    assert proef(web_rol, avond).exit_code == 0
    eigenaar("UPDATE activiteit SET status = 'klaar'")  # ook als ze weer klaar is

    tweede = proef(web_rol, avond)

    assert tweede.exit_code != 0 and "bestaat al een opdracht" in tweede.output
    assert len(opdrachten(eigenaar)) == 1
    for onbekend in (999999, 2**31, 2**63, 0):
        uitvoer = proef(web_rol, onbekend)
        assert uitvoer.exit_code != 0 and "bestaat niet" in uitvoer.output, onbekend
    assert len(regels(web_rol, "concept.proef")) == 1


# De functies zelf


def test_een_cursus_zonder_variant_telt_als_een_activiteit_zoals_op_de_pagina(web_rol, eigenaar):
    activiteit = maak(eigenaar, "Kennismakingscursus", soort="cursus_beginners")
    with web_rol.app_context():
        concepten.kies(BRAM, [activiteit])

    assert [r["les"] for r in opdrachten(eigenaar)] == [0]


def test_geweigerd_terugzetten_schrijft_geen_logregel(web_rol, eigenaar):
    klaar = maak(eigenaar)
    with web_rol.app_context(), pytest.raises(Geweigerd):
        concepten.terugzetten(BRAM, klaar)
    assert regels(web_rol, "concept.terug_op_klaar") == []


def test_zet_status_naar_idee_met_opdracht_wordt_geweigerd(web_rol, eigenaar):
    avond = maak(eigenaar)
    with web_rol.app_context():
        concepten.kies(BRAM, [avond])
    eigenaar("UPDATE activiteit SET status = 'klaar'")
    with web_rol.app_context():
        with pytest.raises(Geweigerd, match="al een concept in WordPress"):
            activiteiten.zet_status(BRAM, avond, "idee")
        assert db.session.scalar(select(func.count()).select_from(Opdracht)) == 1


# De tijdstippen voor de statuspagina (M4-08, #166): `opdracht.geopend_op` en `activiteit.concept_sinds`

VERS = "SELECT {kolom} > now() - interval '1 minute' AS vers FROM {tabel} WHERE id = :i"


def is_vers(eigenaar, tabel, kolom, id_):
    return eigenaar(VERS.format(kolom=kolom, tabel=tabel), i=id_)[0]["vers"]


def maak_oud(eigenaar, activiteit_id):
    """Zet de tijdstippen een jaar terug, om te zien dat een functie ze vernieuwt."""
    eigenaar(
        "UPDATE opdracht SET geopend_op = now() - interval '365 days' WHERE activiteit_id = :a",
        a=activiteit_id,
    )
    eigenaar(
        "UPDATE activiteit SET concept_sinds = now() - interval '365 days' WHERE id = :a",
        a=activiteit_id,
    )


def test_klaarzetten_zet_geopend_op_en_concept_sinds(bram, eigenaar):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    assert eigenaar("SELECT concept_sinds FROM activiteit WHERE id = :i", i=avond)[0] == {
        "concept_sinds": None
    }

    kies(bram, avond)

    (opdracht,) = opdrachten(eigenaar)
    assert is_vers(eigenaar, "opdracht", "geopend_op", opdracht["id"])
    assert opdracht["geopend_op"] == opdracht["aangemaakt_op"]  # bij het maken zijn ze gelijk
    assert is_vers(eigenaar, "activiteit", "concept_sinds", avond)


def test_opnieuw_openen_vernieuwt_geopend_op_en_laat_aangemaakt_op_staan(bram, eigenaar):
    avond = maak(eigenaar, "Thema-avond veiligheid", soort="thema_avond")
    kies(bram, avond)
    (voor,) = opdrachten(eigenaar)
    eigenaar("UPDATE opdracht SET uitkomst = 'mislukt', reden = 'site_geweigerd'")
    maak_oud(eigenaar, avond)

    post(bram, f"{PAGINA}/opdrachten/{voor['id']}/opnieuw", {}, PAGINA)

    (na,) = opdrachten(eigenaar)
    assert is_vers(eigenaar, "opdracht", "geopend_op", na["id"])
    assert na["aangemaakt_op"] == voor["aangemaakt_op"]
    # De activiteit blijft op concept; haar `concept_sinds` verandert niet door een heropende opdracht.
    assert not is_vers(eigenaar, "activiteit", "concept_sinds", avond)


def test_terugzetten_maakt_concept_sinds_leeg_en_opnieuw_kiezen_vernieuwt_beide_tijdstippen(
    bram, eigenaar
):
    cursus = maak_concept_cursus(bram, eigenaar)
    maak_oud(eigenaar, cursus)

    post(bram, f"/activiteiten/{cursus}/terugzetten", {}, f"/activiteiten/{cursus}")

    assert eigenaar("SELECT concept_sinds FROM activiteit WHERE id = :i", i=cursus) == [
        {"concept_sinds": None}
    ]

    kies(bram, cursus)

    assert is_vers(eigenaar, "activiteit", "concept_sinds", cursus)
    ververst = {
        r["les"]: is_vers(eigenaar, "opdracht", "geopend_op", r["id"])
        for r in opdrachten(eigenaar, cursus)
    }
    # Les 3 en 4 gaan opnieuw open; les 1 en 2 staan op de site en blijven zoals ze waren.
    assert ververst == {1: False, 2: False, 3: True, 4: True}


def test_proef_zet_geopend_op_en_concept_sinds(web_rol, eigenaar):
    avond = maak(eigenaar, "Proefles vlakwater")

    assert proef(web_rol, avond).exit_code == 0

    (opdracht,) = opdrachten(eigenaar)
    assert is_vers(eigenaar, "opdracht", "geopend_op", opdracht["id"])
    assert is_vers(eigenaar, "activiteit", "concept_sinds", avond)
