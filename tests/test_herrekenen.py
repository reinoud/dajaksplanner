"""Ideeën herrekenen na een wijziging van vakanties en de races rond vaste activiteiten (M3-04, #46, #47).

ADR-016 v1.12.0, "Herrekenen na een vakantie" en "Eén slot voor ideeën". Namen zijn verzonnen:
bewerker Wies. De klok van web staat op 2026-12-01; de vaste activiteit "Proefles vlakwater" valt op de
derde dinsdag van maart: 2027-03-16 en 2028-03-21. In 2027 is het paasweekend 26 tot en met 29 maart,
in 2028 14 tot en met 17 april; 23 en 24 maart 2027 en 28 maart 2028 zijn vrij.

Een race speelt zich af in één thread: de tweede partij draait in een eigen app-context (een eigen
databaseverbinding) op het moment tussen laden en flush van de eerste. Het wachten van 10 seconden is
`ideeen.SLOT_WACHTEN`; de tests zetten het op 200 ms.
"""

from datetime import date

import pytest
from sqlalchemy import create_engine, select, text

from app.domein import ideeen, log
from app.domein import vaste_activiteiten as domein
from app.models import Activiteit, Vakantie, VasteActiviteit, db
from tests.hulp import csrf, post
from tests.test_gebruikers import regels
from tests.test_rollen import ingelogd
from tests.test_vaste_activiteiten import (
    DERDE_DINSDAG,
    LAATSTE_ZONDAGEN,
    ideeen_van,
    maak,
    zet_va,
)

PROEFLES = {**DERDE_DINSDAG, "overslaan": "ja"}
NABESPREKING = {  # de dag na de proefles, via relatief
    **DERDE_DINSDAG,
    "naam": "Nabespreking",
    "vorm": "relatief",
    "weekdag": "",
    "verschil": "1",
}
BEZET = "De planner werkt op dit moment de ideeën bij."
TEGELIJK = "Iemand anders wijzigde dit tegelijk."


@pytest.fixture
def wies(web_rol, maak_account, klok):
    return ingelogd(web_rol, maak_account, klok, "Wies", "bewerker")


@pytest.fixture
def eigenaar(gemigreerde_db):
    """Een verbinding als eigenaar: zet gegevens klaar die een rol zelf niet mag zetten."""
    engine = create_engine(gemigreerde_db)

    def voer_uit(sql, **parameters):
        with engine.begin() as c:
            resultaat = c.execute(text(sql), parameters)
            return resultaat.all() if resultaat.returns_rows else None

    yield voer_uit
    engine.dispose()


@pytest.fixture
def kort(monkeypatch):
    """Wacht 200 ms op het slot in plaats van 10 seconden."""
    monkeypatch.setattr(ideeen, "SLOT_WACHTEN", "200ms")


@pytest.fixture
def slot_bezet(gemigreerde_db):
    """Houdt het slot vast zoals de worker dat doet: een sessielock op een eigen verbinding."""
    engine = create_engine(gemigreerde_db)
    with engine.connect() as c:
        assert c.scalar(text("SELECT pg_try_advisory_lock(2)"))
        yield
        c.scalar(text("SELECT pg_advisory_unlock(2)"))
    engine.dispose()


def datums(web_rol, naam):
    return sorted(d for _, _, d in ideeen_van(web_rol, naam))


def vakantie_id(web_rol):
    with web_rol.app_context():
        return db.session.scalar(select(Vakantie.id).order_by(Vakantie.id.desc()))


def tussendoor(monkeypatch, module, naam, actie, ervoor=False):
    """Laat `actie` één keer draaien direct na (of vóór) de eerste aanroep van `module.naam`.

    Geeft een lijst die na afloop de uitkomst van `actie` bevat; `actie` mag `module.naam` zelf
    aanroepen."""
    origineel = getattr(module, naam)
    gedaan = []

    def eenmaal():
        if not gedaan:
            gedaan.append(None)
            gedaan[0] = actie()

    def met_actie(*args, **kwargs):
        if ervoor:
            eenmaal()
        uitkomst = origineel(*args, **kwargs)
        eenmaal()
        return uitkomst

    monkeypatch.setattr(module, naam, met_actie)
    return gedaan


def zonder_slot(monkeypatch):
    """Het vangnet los van het slot: zonder slot moet de race 409 geven, nooit 500."""
    monkeypatch.setattr(ideeen, "slot", lambda: None)


# Criterium 1: een vakantie van een bewerker verschuift het idee direct


@pytest.mark.parametrize(
    ("tot", "verwacht"),
    [
        ("2027-03-16", date(2027, 3, 23)),  # de vakantie eindigt op de dag van het idee
        ("2027-03-15", date(2027, 3, 16)),  # een dag eerder: het idee blijft
    ],
)
def test_een_nieuwe_vakantie_van_wies_verschuift_het_idee_met_overslaan_direct(
    web_rol, wies, tot, verwacht
):
    maak(wies, **PROEFLES)
    maak(wies, **{**DERDE_DINSDAG, "naam": "Zonder overslaan"})

    antwoord = post(wies, "/vakanties", {"naam": "Testvakantie", "van": "2027-02-27", "tot": tot})

    assert antwoord.status_code == 302
    assert datums(web_rol, "Proefles vlakwater") == [verwacht, date(2028, 3, 21)]
    assert datums(web_rol, "Zonder overslaan") == [date(2027, 3, 16), date(2028, 3, 21)]


def test_wat_via_relatief_afhangt_schuift_mee_en_er_komt_een_logregel(web_rol, wies):
    proefles = maak(wies, **PROEFLES)
    nabespreking = maak(wies, **NABESPREKING, basis_id=str(proefles))
    maak(wies, **{**DERDE_DINSDAG, "naam": "Zonder overslaan"})  # wordt niet herrekend

    post(wies, "/vakanties", {"naam": "Testvakantie", "van": "2027-03-13", "tot": "2027-03-21"})

    assert datums(web_rol, "Nabespreking") == [date(2027, 3, 24), date(2028, 3, 22)]
    regel = regels(web_rol, "idee.aangevuld")[-1]
    assert regel.gegevens == {"toegevoegd": 0, "bijgewerkt": 2, "verwijderd": 0}
    assert regel.actor == "Wies"
    assert regel.verwijzingen == [
        f"vaste_activiteit:{proefles}",
        f"vaste_activiteit:{nabespreking}",
    ]


def test_web_verwijdert_een_idee_dat_door_een_vakantie_buiten_het_venster_schuift(web_rol, wies):
    """Anders dan de taak verwijdert web wel (ADR-016). Venster van web: tot en met 2028-06-01."""
    maak(
        wies, **{**PROEFLES, "naam": "Meitocht", "maand": "5", "n": "-1"}
    )  # laatste dinsdag van mei
    assert datums(web_rol, "Meitocht") == [date(2027, 5, 25), date(2028, 5, 30)]

    post(wies, "/vakanties", {"naam": "Testvakantie", "van": "2028-05-27", "tot": "2028-06-04"})

    assert datums(web_rol, "Meitocht") == [date(2027, 5, 25)]  # 6 juni valt buiten het venster
    assert regels(web_rol, "idee.aangevuld")[-1].gegevens["verwijderd"] == 1


def test_wijzigen_en_verwijderen_van_de_vakantie_zetten_het_idee_terug(web_rol, wies, eigenaar):
    maak(wies, **PROEFLES)
    post(wies, "/vakanties", {"naam": "Testvakantie", "van": "2027-03-13", "tot": "2027-03-21"})
    v = vakantie_id(web_rol)
    assert datums(web_rol, "Proefles vlakwater")[0] == date(2027, 3, 23)

    post(
        wies, f"/vakanties/{v}", {"naam": "Testvakantie", "van": "2027-04-03", "tot": "2027-04-11"}
    )
    assert datums(web_rol, "Proefles vlakwater")[0] == date(2027, 3, 16)

    post(
        wies, f"/vakanties/{v}", {"naam": "Testvakantie", "van": "2027-03-13", "tot": "2027-03-21"}
    )
    assert datums(web_rol, "Proefles vlakwater")[0] == date(2027, 3, 23)

    post(wies, f"/vakanties/{v}/verwijderen", {}, formpad="/vakanties")
    assert datums(web_rol, "Proefles vlakwater")[0] == date(2027, 3, 16)

    # Een geïmporteerde vakantie gaat bij verwijderen op `verwijderd` en telt dan ook niet meer.
    (rij,) = eigenaar(
        "INSERT INTO vakantie (naam, van, tot, herkomst, bron_sleutel) VALUES ('Testimport',"
        " '2027-03-13', '2027-03-21', 'import', '2026-2027:testimport') RETURNING id"
    )
    post(wies, f"/vakanties/{rij[0]}/verwijderen", {}, formpad="/vakanties")
    assert datums(web_rol, "Proefles vlakwater")[0] == date(2027, 3, 16)


# Criterium 2: met de hand gewijzigd, klaar of verleden blijft staan


def test_een_eigen_datum_klaar_en_het_verleden_blijven_staan_na_een_vakantie(
    web_rol, wies, eigenaar
):
    va_id = maak(wies, **PROEFLES)
    maak(wies, **{**PROEFLES, "naam": "Controle"})
    eigenaar(
        "UPDATE activiteit SET eigen_datum = true WHERE jaar = 2027 AND vaste_activiteit_id = :v",
        v=va_id,
    )
    eigenaar(
        "UPDATE activiteit SET status = 'klaar' WHERE jaar = 2028 AND vaste_activiteit_id = :v",
        v=va_id,
    )
    eigenaar(  # een idee van vorige maand
        "INSERT INTO activiteit (vaste_activiteit_id, jaar, volgnummer, naam, commissie, soort,"
        " datum, einddatum) VALUES (:v, 2026, 1, 'Proefles vlakwater', 'Opleidingen', 'overig',"
        " '2026-11-17', '2026-11-17')", v=va_id,
    )  # fmt: skip

    for van, tot in (("2026-11-14", "2026-11-22"), ("2027-03-13", "2027-03-21"),
                     ("2028-03-18", "2028-03-26")):  # fmt: skip
        post(wies, "/vakanties", {"naam": f"Testvakantie {van}", "van": van, "tot": tot})

    assert datums(web_rol, "Proefles vlakwater") == [
        date(2026, 11, 17), date(2027, 3, 16), date(2028, 3, 21),
    ]  # fmt: skip
    assert datums(web_rol, "Controle") == [date(2027, 3, 23), date(2028, 3, 28)]


# Het slot: wachten, dan 409 (ADR-016, "Eén slot voor ideeën")


def test_het_slot_wacht_standaard_10_seconden(web):
    with web.app_context():
        ideeen.slot()
        assert db.session.scalar(text("SHOW lock_timeout")) == "10s"
        db.session.rollback()


def test_het_slot_laat_de_wachttijd_na_de_commit_los(web):
    """`set_config(..., true)` geldt alleen in de transactie; de verbinding gaat terug naar de pool."""
    with web.app_context():
        standaard = db.session.scalar(text("SHOW lock_timeout"))
        pid = db.session.scalar(text("SELECT pg_backend_pid()"))
        db.session.commit()
        ideeen.slot()
        db.session.commit()
        assert db.session.scalar(text("SELECT pg_backend_pid()")) == pid  # dezelfde verbinding
        assert db.session.scalar(text("SHOW lock_timeout")) == standaard != "10s"
        db.session.rollback()


def test_een_409_komt_in_het_log_met_route_en_soort_zonder_sql(
    web_rol, wies, kort, slot_bezet, caplog
):
    antwoord = post(
        wies, "/vakanties", {"naam": "Testvakantie", "van": "2027-07-03", "tot": "2027-07-11"}
    )

    assert antwoord.status_code == 409
    (regel,) = [r.getMessage() for r in caplog.records if r.getMessage().startswith("409 op")]
    assert regel == "409 op gegevens.vakantie_toevoegen (Bezet)"
    assert "SELECT" not in regel and "lock" not in regel


def schrijfroutes(va_id, idee_id, v):
    return [
        ("/vakanties", "/vakanties"),
        (f"/vakanties/{v}", "/vakanties"),
        (f"/vakanties/{v}/verwijderen", "/vakanties"),
        ("/vaste-activiteiten", "/vaste-activiteiten"),
        (f"/vaste-activiteiten/{va_id}", "/vaste-activiteiten"),
        (f"/vaste-activiteiten/{va_id}/verwijderen", "/vaste-activiteiten"),
        (f"/activiteiten/{idee_id}/opslaan", f"/activiteiten/{idee_id}"),
        (f"/activiteiten/{idee_id}/verzetten", f"/activiteiten/{idee_id}"),
        (f"/activiteiten/{idee_id}/status", f"/activiteiten/{idee_id}"),
        (f"/activiteiten/{idee_id}/dit-jaar-niet", f"/activiteiten/{idee_id}"),
        (f"/activiteiten/{idee_id}/toch-plannen", f"/activiteiten/{idee_id}"),
    ]


def test_elke_schrijfroute_wacht_op_de_taak_en_geeft_dan_409_zonder_iets_op_te_slaan(
    web_rol, wies, eigenaar, kort, request
):
    va_id = maak(wies, **PROEFLES)
    post(wies, "/vakanties", {"naam": "Testvakantie", "van": "2027-07-03", "tot": "2027-07-11"})
    (idee,) = eigenaar("SELECT id FROM activiteit WHERE jaar = 2027")
    routes = schrijfroutes(va_id, idee[0], vakantie_id(web_rol))
    voor = eigenaar("SELECT count(*) FROM logregel")

    request.getfixturevalue("slot_bezet")
    for pad, formpad in routes:
        formulier = {**PROEFLES, "status": "klaar", "keuze": "nee", "datum": "2027-03-17",
                     "naam": "Testvakantie", "van": "2027-07-03", "tot": "2027-07-11"}  # fmt: skip
        antwoord = post(wies, pad, formulier, formpad=formpad)
        assert (pad, antwoord.status_code) == (pad, 409)
        assert BEZET in antwoord.text

    assert eigenaar("SELECT count(*) FROM logregel") == voor


def test_zonder_de_taak_slaat_dezelfde_route_wel_op(web_rol, wies, kort):
    """Positieve controle bij de vorige test."""
    antwoord = post(
        wies, "/vakanties", {"naam": "Testvakantie", "van": "2027-07-03", "tot": "2027-07-11"}
    )

    assert antwoord.status_code == 302


def test_na_het_slot_leest_web_wat_een_ander_net_opsloeg(web_rol, wies, monkeypatch):
    """Wies opent X; een ander hernoemt X en commit vlak voordat Wies het slot krijgt."""
    x = maak(wies, **PROEFLES)

    def ander():
        with web_rol.app_context():
            domein.wijzigen(log.CLI, x, {**PROEFLES, "naam": "Andere naam"})

    tussendoor(monkeypatch, ideeen, "slot", ander, ervoor=True)

    post(wies, f"/vaste-activiteiten/{x}", {**PROEFLES, "begin": "09:00"})

    laatste = regels(web_rol, "vaste_activiteit.gewijzigd")[-1]
    assert laatste.actor == "Wies"
    assert laatste.gegevens["naam"] == {"oud": "Andere naam", "nieuw": "Proefles vlakwater"}


def test_andere_datum_leest_het_formulier_pas_na_het_slot(web_rol, wies, kort, monkeypatch):
    """Een ander wijzigt het idee tussen het lezen van het formulier en het opslaan van Wies."""
    from app.domein import activiteiten

    maak(wies, **PROEFLES)
    with web_rol.app_context():
        idee = db.session.scalar(select(Activiteit.id).where(Activiteit.jaar == 2027))

    def ander():
        with web_rol.app_context():
            try:
                invoer = activiteiten.invoer_van(activiteiten.vind(idee))
                activiteiten.wijzigen(log.CLI, idee, {**invoer, "naam": "Andere naam"})
            except ideeen.Bezet:
                return ideeen.Bezet
        return None

    token = csrf(wies, f"/activiteiten/{idee}")  # het scherm zelf roept invoer_van ook aan
    gedaan = tussendoor(monkeypatch, activiteiten, "invoer_van", ander)

    antwoord = wies.post(
        f"/activiteiten/{idee}/verzetten", data={"datum": "2027-03-23", "csrf_token": token}
    )

    assert (antwoord.status_code, gedaan) == (302, [ideeen.Bezet])


# Race 1 (#47): X verwijderen terwijl Y op relatief naar X gaat


def koppel_y_aan_x(wies, web_rol):
    x = maak(wies, **PROEFLES)
    y = maak(wies, **{**DERDE_DINSDAG, "naam": "Nabespreking"})
    return x, y


def verwijder_x(web_rol, x):
    """Bewerker B verwijdert X in een eigen transactie; geeft de fout of None."""
    with web_rol.app_context():
        try:
            domein.verwijderen(log.CLI, x)
        except (ideeen.Bezet, domein.Geweigerd) as fout:
            return type(fout)
    return None


def test_race_1_met_het_slot_wacht_het_verwijderen_en_wordt_daarna_geweigerd(
    web_rol, wies, kort, monkeypatch
):
    x, y = koppel_y_aan_x(wies, web_rol)
    gedaan = tussendoor(monkeypatch, domein, "lees", lambda: verwijder_x(web_rol, x))

    antwoord = post(wies, f"/vaste-activiteiten/{y}", {**NABESPREKING, "basis_id": str(x)})

    assert gedaan == [ideeen.Bezet]
    assert antwoord.status_code == 302
    assert verwijder_x(web_rol, x) is domein.Geweigerd  # Y rekent nu vanaf X
    assert datums(web_rol, "Nabespreking") == [date(2027, 3, 17), date(2028, 3, 22)]


def test_race_1_zonder_slot_geeft_de_foreign_key_409_en_geen_500(web_rol, wies, monkeypatch):
    x, y = koppel_y_aan_x(wies, web_rol)
    zonder_slot(monkeypatch)
    gedaan = tussendoor(monkeypatch, domein, "lees", lambda: verwijder_x(web_rol, x))

    antwoord = post(wies, f"/vaste-activiteiten/{y}", {**NABESPREKING, "basis_id": str(x)})

    assert gedaan == [None]  # X is weg
    assert antwoord.status_code == 409
    assert TEGELIJK in antwoord.text
    assert va_vorm(web_rol, y) == "maanddag"  # niets opgeslagen


def test_race_1_positieve_controle_zonder_verwijderen_slaat_op(web_rol, wies, monkeypatch):
    x, y = koppel_y_aan_x(wies, web_rol)
    zonder_slot(monkeypatch)

    antwoord = post(wies, f"/vaste-activiteiten/{y}", {**NABESPREKING, "basis_id": str(x)})

    assert antwoord.status_code == 302
    assert va_vorm(web_rol, y) == "relatief"


def va_vorm(web_rol, va_id):
    with web_rol.app_context():
        return db.session.get(VasteActiviteit, va_id).vorm


# Race 2 (#47): de taak zet een idee terug dat web net verwijderde


@pytest.fixture
def taak(wies, omgeving, gemigreerde_db):
    """De worker als planner_taken, na `wies` gemaakt zodat web zijn eigen instellingen houdt."""
    from sqlalchemy import event

    from app import create_app

    omgeving.setenv("DIENST", "worker")
    omgeving.setenv("DATABASE_URL", gemigreerde_db)
    app = create_app()
    omgeving.setenv("DIENST", "web")
    with app.app_context():

        @event.listens_for(db.engine, "connect")
        def _als_taken(dbapi, _record):
            dbapi.execute("SET ROLE planner_taken")
            dbapi.commit()

        db.engine.dispose()
    return app


def draai(taak):
    from app import taken
    from tests.test_taken import NU

    with taak.app_context():
        run = taken.draai_taak("ideeen", taken.SLEUTEL_IDEEEN, taken.vul_aan, lambda: NU)
        return run and run.status


def test_race_2_web_wacht_op_de_taak_en_de_taak_zet_geen_verwijderd_idee_terug(
    web_rol, wies, taak, kort, monkeypatch
):
    va_id = maak(wies, **LAATSTE_ZONDAGEN)
    assert len(ideeen_van(web_rol, "Zondagtocht")) == 8
    korter = {**LAATSTE_ZONDAGEN, "aantal": "2"}
    statussen = tussendoor(  # de taak heeft geladen en voegt zo toe; Wies maakt de reeks korter
        monkeypatch, ideeen, "_voeg_toe",
        lambda: post(wies, f"/vaste-activiteiten/{va_id}", korter).status_code,
    )  # fmt: skip

    assert draai(taak) == "geslaagd"
    assert statussen == [409]
    assert len(ideeen_van(web_rol, "Zondagtocht")) == 8  # niets verwijderd

    assert post(wies, f"/vaste-activiteiten/{va_id}", korter).status_code == 302
    assert draai(taak) == "geslaagd"  # dezelfde dag: aan_de_beurt telt niet in draai_taak
    assert len(ideeen_van(web_rol, "Zondagtocht")) == 4  # de taak zette niets terug


def test_race_2_omgekeerd_de_taak_slaat_een_ronde_over_zolang_web_het_slot_heeft(
    web_rol, wies, taak, monkeypatch
):
    va_id = maak(wies, **LAATSTE_ZONDAGEN)
    runs = tussendoor(monkeypatch, domein, "lees", lambda: draai(taak))

    antwoord = post(wies, f"/vaste-activiteiten/{va_id}", {**LAATSTE_ZONDAGEN, "aantal": "2"})

    assert (antwoord.status_code, runs) == (302, [None])  # geen lock: de taak draait later
    assert len(ideeen_van(web_rol, "Zondagtocht")) == 4


# Race 3 (#47): X opslaan terwijl een bewerker Y verwijdert, die via relatief van X afhangt


def x_en_y(wies):
    x = maak(wies, **PROEFLES)
    y = maak(wies, **NABESPREKING, basis_id=str(x))
    return x, y


def verwijder_y(web_rol, y):
    with web_rol.app_context():
        try:
            domein.verwijderen(log.CLI, y)
        except ideeen.Bezet:
            return ideeen.Bezet
    return None


ANDERE_MAAND = {**PROEFLES, "maand": "4"}  # 2027-04-20 en 2028-04-18


def test_race_3_met_het_slot_wacht_het_verwijderen_van_y(web_rol, wies, kort, monkeypatch):
    x, y = x_en_y(wies)
    gedaan = tussendoor(monkeypatch, ideeen, "gewenst", lambda: verwijder_y(web_rol, y))

    antwoord = post(wies, f"/vaste-activiteiten/{x}", ANDERE_MAAND)

    assert (antwoord.status_code, gedaan) == (302, [ideeen.Bezet])
    assert datums(web_rol, "Nabespreking") == [date(2027, 4, 21), date(2028, 4, 19)]


def test_race_3_zonder_slot_geeft_409_en_geen_500(web_rol, wies, monkeypatch):
    x, y = x_en_y(wies)
    zonder_slot(monkeypatch)
    gedaan = tussendoor(monkeypatch, ideeen, "gewenst", lambda: verwijder_y(web_rol, y))

    antwoord = post(wies, f"/vaste-activiteiten/{x}", ANDERE_MAAND)

    assert gedaan == [None]  # Y is weg
    assert antwoord.status_code == 409
    assert TEGELIJK in antwoord.text
    assert datums(web_rol, "Proefles vlakwater") == [date(2027, 3, 16), date(2028, 3, 21)]


def test_race_3_positieve_controle_zonder_verwijderen_slaat_op(web_rol, wies, monkeypatch):
    x, _ = x_en_y(wies)
    zonder_slot(monkeypatch)

    antwoord = post(wies, f"/vaste-activiteiten/{x}", ANDERE_MAAND)

    assert antwoord.status_code == 302
    assert datums(web_rol, "Nabespreking") == [date(2027, 4, 21), date(2028, 4, 19)]


# Criterium 1 na een import: de taak `ideeen` herrekent, als planner_taken (klok 2026-12-23, venster tot
# en met 2028-06-23)


def importeer(eigenaar, van, tot, naam="Testimport"):
    eigenaar(
        "INSERT INTO vakantie (naam, van, tot, herkomst, bron_sleutel)"
        " VALUES (:n, :van, :tot, 'import', :s)", n=naam, van=van, tot=tot, s=f"test:{naam}",
    )  # fmt: skip


def test_na_een_import_schuift_de_taak_het_idee_bij_haar_volgende_run(web_rol, taak, eigenaar):
    zet_va(eigenaar, overslaan=True)  # derde dinsdag van maart: 2027-03-16 en 2028-03-21
    assert draai(taak) == "geslaagd"
    importeer(eigenaar, "2027-02-27", "2027-03-16")  # begint in februari, eindigt op de dag zelf

    assert draai(taak) == "geslaagd"

    assert datums(web_rol, "Proefles vlakwater") == [date(2027, 3, 23), date(2028, 3, 21)]
    run = eigenaar("SELECT aantallen FROM taakrun WHERE taak = 'ideeen' ORDER BY id DESC LIMIT 1")
    assert run[0][0]["herrekend"] == 1
    (regel,) = eigenaar(
        "SELECT actor_naam, gegevens FROM logregel WHERE actie = 'idee.aangevuld'"
        " AND verwijzingen <> '{}'"
    )
    assert tuple(regel) == ("ideeen", {"toegevoegd": 0, "bijgewerkt": 1, "verwijderd": 0})


def test_de_taak_laat_een_eigen_datum_en_een_klaar_idee_staan(web_rol, taak, eigenaar):
    zet_va(eigenaar, overslaan=True)
    draai(taak)
    eigenaar("UPDATE activiteit SET eigen_datum = true WHERE jaar = 2027")
    eigenaar("UPDATE activiteit SET status = 'klaar' WHERE jaar = 2028")
    importeer(eigenaar, "2027-03-13", "2027-03-21")
    importeer(eigenaar, "2028-03-18", "2028-03-26", naam="Testimport 2028")

    assert draai(taak) == "geslaagd"

    assert datums(web_rol, "Proefles vlakwater") == [date(2027, 3, 16), date(2028, 3, 21)]


def test_de_taak_verwijdert_niets_en_wijzigt_alleen_de_datum(web_rol, taak, eigenaar):
    va_id = zet_va(eigenaar, naam="Slottocht", overslaan=True, maand=6, weekdag=4, n=4)
    draai(taak)  # vierde vrijdag van juni: 2027-06-25 en 2028-06-23, de laatste dag van het venster
    eigenaar("UPDATE vaste_activiteit SET naam = 'Nieuwe naam' WHERE id = :v", v=va_id)
    importeer(eigenaar, "2027-06-19", "2027-06-27")  # 2027-06-25 schuift naar 2027-07-02
    importeer(
        eigenaar, "2028-06-20", "2028-06-25", naam="Testimport 2028"
    )  # 30 juni: buiten het venster

    assert draai(taak) == "geslaagd"  # als planner_taken: geen DELETE, geen UPDATE op naam

    assert sorted(eigenaar("SELECT datum, naam FROM activiteit WHERE vaste_activiteit_id = :v", v=va_id)) == [
        (date(2027, 7, 2), "Slottocht"), (date(2028, 6, 23), "Slottocht"),
    ]  # fmt: skip


def test_migratie_0017_geeft_de_taak_alleen_datum_en_einddatum_en_de_downgrade_neemt_het_terug(
    alembic_config,
):
    from alembic import command
    from alembic.script import ScriptDirectory

    vraag = "SELECT has_column_privilege('planner_taken', 'activiteit', :k, 'UPDATE')"
    kolommen = ("datum", "einddatum", "naam", "status", "eigen_datum", "vaste_activiteit_id")

    def stand(engine):
        with engine.connect() as c:
            uit = {k: c.scalar(text(vraag), {"k": k}) for k in kolommen}
            uit["DELETE"] = c.scalar(
                text("SELECT has_table_privilege('planner_taken', 'activiteit', 'DELETE')")
            )
            return uit

    engine = create_engine(alembic_config.get_main_option("sqlalchemy.url"))
    command.upgrade(alembic_config, "0017")
    assert stand(engine) == {**dict.fromkeys(kolommen, False), "datum": True, "einddatum": True,
                             "DELETE": False}  # fmt: skip

    vorige = ScriptDirectory.from_config(alembic_config).get_revision("0017").down_revision
    command.downgrade(alembic_config, vorige)
    assert not any(stand(engine).values())
    with engine.connect() as c:  # de rechten van 0013 blijven
        assert c.scalar(
            text(
                "SELECT has_column_privilege('planner_taken', 'activiteit', 'niet_dit_jaar_reden', 'UPDATE')"
            )
        )

    command.upgrade(alembic_config, "head")
    assert stand(engine)["datum"]
    engine.dispose()
