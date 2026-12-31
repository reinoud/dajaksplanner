"""Technisch log en statuspagina (M1-08, ADR-006, ADR-010, ADR-015), per acceptatiecriterium.

Namen en geheimen zijn verzonnen. De statusfunctie draait met een vaste klok; de routes draaien als
databaserol planner_web, zodat een ontbrekend recht in de suite opvalt.
"""

import re
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select, text

from app import beheer, create_app, rollen, taken
from app.domein import log
from app.domein.status import lees_status
from app.inloggen import MISLUKT
from app.models import Logregel, Taakrun, db
from app.web import HEAD
from tests.hulp import log_in, post
from tests.test_web import zonder_inline

NU = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
NEPGEHEIM = "nepgeheim-9f3k2-niet-tonen"


def inloggen_als(web, maak_account, klok, naam, rol):
    account = maak_account(naam, rol)
    klok.vooruit(seconds=60)  # de code van het instellen is gebruikt; een nieuwe tijdstap is nodig
    client = web.test_client()
    log_in(client, account, klok)
    return client


def zet_logregels(web, aantal, actie="opschoning.uitgevoerd", tijdstip=None):
    """Vervangt het log door AANTAL regels; de inlog schreef er zelf al een paar."""
    engine = create_engine(web.config["SQLALCHEMY_DATABASE_URI"])  # eigenaar: web mag niet wissen
    with engine.begin() as c:
        c.execute(text("DELETE FROM logregel"))
    engine.dispose()
    with web.app_context():
        for i in range(aantal):
            db.session.add(
                Logregel(
                    actor_soort="taak",
                    actor_naam=f"actor-{i:03d}",
                    actie=actie,
                    tijdstip=tijdstip or NU - timedelta(minutes=aantal - i),
                )
            )
        db.session.commit()


def zet_run(web, taak, status, gestart_op, **kwargs):
    with web.app_context():
        db.session.add(Taakrun(taak=taak, status=status, gestart_op=gestart_op, **kwargs))
        db.session.commit()


def acties(html):
    return re.findall(r'data-label="Wie">(actor-\d+) ', html)


# 1. Het log: nieuwste 50, bladeren per 50


def test_log_toont_de_nieuwste_50_en_bladert_per_50(web_rol, maak_account, klok):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_logregels(web_rol, 120)

    eerste = acties(client.get("/log").text)
    tweede = acties(client.get("/log?pagina=2").text)
    derde = client.get("/log?pagina=3").text

    assert eerste == [f"actor-{i:03d}" for i in range(119, 69, -1)]  # nieuwste eerst
    assert tweede == [f"actor-{i:03d}" for i in range(69, 19, -1)]
    assert acties(derde) == [f"actor-{i:03d}" for i in range(19, -1, -1)]
    assert "pagina=2" in client.get("/log").text  # Ouder
    assert "pagina=4" not in derde  # geen volgende pagina na de laatste


def test_log_volgorde_is_stabiel_bij_gelijk_tijdstip(web_rol, maak_account, klok):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_logregels(web_rol, 60, tijdstip=NU)  # alle regels op hetzelfde moment

    een = acties(client.get("/log").text)
    twee = acties(client.get("/log?pagina=2").text)

    assert een == [f"actor-{i:03d}" for i in range(59, 9, -1)]  # id bepaalt de volgorde
    assert twee == [f"actor-{i:03d}" for i in range(9, -1, -1)]


@pytest.mark.parametrize("pagina", ["0", "-1", "abc", "", "1.5", "²", "1000000", "9" * 30])
def test_log_valt_bij_een_ongeldige_pagina_terug_op_de_eerste(web_rol, maak_account, klok, pagina):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_logregels(web_rol, 3)

    antwoord = client.get("/log", query_string={"pagina": pagina})

    assert antwoord.status_code == 200
    assert len(acties(antwoord.text)) == 3


def test_log_toont_alleen_technische_acties(web_rol, maak_account, klok):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_logregels(web_rol, 2, actie="activiteit.gewijzigd")  # planningslog, komt later

    assert acties(client.get("/log").text) == []


def test_log_en_status_hebben_geen_inline_script_of_style(web_rol, maak_account, klok):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_logregels(web_rol, 1)

    assert zonder_inline(client.get("/log").text)
    assert zonder_inline(client.get("/status").text)


# 2. Status: één functie voor /status en /status.json


def test_status_en_status_json_komen_uit_dezelfde_functie(web_rol, maak_account, klok, monkeypatch):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    aanroepen = []
    echt = beheer.lees_status
    monkeypatch.setattr(beheer, "lees_status", lambda nu: aanroepen.append(nu) or echt(nu))

    html = client.get("/status")
    json = client.get("/status.json")

    assert len(aanroepen) == 2  # één per verzoek, geen eigen berekening in de route
    assert json.get_json()["concepten_ingeschakeld"] == "uit"
    assert set(json.get_json()) == {
        "applicatieversie",
        "databaseversie",
        "migratieversie",
        "hartslag",
        "laatste_opschoning",
        "laatste_lezing_vakanties",
        "laatste_lezing_evenementen",
        "laatste_lezing_site",
        "concepten_ingeschakeld",
        "concepten",
        "robottokens",
        "waarschuwingen",
    }
    assert "ontwikkeling" in html.text  # APP_VERSIE


def test_status_werkt_als_planner_web(web_rol, worker_app, maak_account, klok):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    with worker_app.app_context():
        taken.hartslag(datetime.now(UTC))
        taken.draai_taak("opschoning", 1, lambda nu: {"logregels": 2}, lambda: datetime.now(UTC))

    gegevens = client.get("/status.json").get_json()

    assert gegevens["waarschuwingen"] == []
    assert gegevens["migratieversie"] == HEAD
    assert gegevens["laatste_opschoning"]["aantallen"] == {"logregels": 2}
    assert gegevens["hartslag"] is not None
    assert "Geen waarschuwingen" in client.get("/status").text


def test_status_zonder_leesrecht_geeft_503_en_een_regel_in_het_containerlog(
    web_rol, maak_account, klok, caplog
):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    eigenaar = create_engine(web_rol.config["SQLALCHEMY_DATABASE_URI"])
    with eigenaar.begin() as c:
        c.execute(text("REVOKE SELECT ON taakrun FROM planner_web"))
    try:
        antwoord = client.get("/status.json")

        assert antwoord.status_code == 503
        assert "niet bereikbaar" in client.get("/status").text
        assert "status niet te lezen: ProgrammingError" in caplog.text
    finally:  # rechten horen bij de database, niet bij één test
        with eigenaar.begin() as c:
            c.execute(text("GRANT SELECT ON taakrun TO planner_web"))
        eigenaar.dispose()


def test_planner_web_leest_taakrun_na_upgrade_en_niet_na_downgrade(alembic_config):
    url = alembic_config.get_main_option("sqlalchemy.url")
    recht = text("SELECT has_table_privilege('planner_web', 'taakrun', 'SELECT')")
    engine = create_engine(url)

    command.upgrade(alembic_config, "head")
    with engine.connect() as c:
        assert c.scalar(recht) is True
    command.downgrade(alembic_config, "0005")  # de migratie 0006 geeft het recht
    with engine.connect() as c:
        assert c.scalar(recht) is False
    engine.dispose()


# 3. Waarschuwingen, met een vaste klok


def test_geen_hartslag_geeft_een_waarschuwing(db_sessie):
    teksten = [w["tekst"] for w in lees_status(NU)["waarschuwingen"]]

    assert teksten == ["De worker heeft langer dan 2 minuten geen hartslag."]


@pytest.mark.parametrize(
    ("leeftijd", "waarschuwing"),
    [
        (timedelta(seconds=119), False),
        (timedelta(minutes=2), False),
        (timedelta(seconds=121), True),
    ],
)
def test_hartslag_ouder_dan_2_minuten_geeft_een_waarschuwing(db_sessie, leeftijd, waarschuwing):
    taken.hartslag(NU - leeftijd)

    teksten = [w["tekst"] for w in lees_status(NU)["waarschuwingen"]]

    assert any("hartslag" in t for t in teksten) is waarschuwing


def test_mislukte_laatste_opschoning_geeft_een_waarschuwing(db_sessie):
    taken.hartslag(NU)
    for status, uur in (("geslaagd", 1), ("mislukt", 2)):
        db_sessie.add(
            Taakrun(taak="opschoning", status=status, gestart_op=NU - timedelta(days=3 - uur))
        )
    db_sessie.commit()

    status = lees_status(NU)

    assert [w["tekst"] for w in status["waarschuwingen"]] == ["De laatste opschoning is mislukt."]
    assert status["laatste_opschoning"]["status"] == "mislukt"


def test_geslaagde_opschoning_na_een_mislukte_geeft_geen_waarschuwing(db_sessie):
    taken.hartslag(NU)
    db_sessie.add(Taakrun(taak="opschoning", status="mislukt", gestart_op=NU - timedelta(days=2)))
    db_sessie.add(Taakrun(taak="opschoning", status="geslaagd", gestart_op=NU - timedelta(days=1)))
    db_sessie.commit()

    assert lees_status(NU)["waarschuwingen"] == []


def test_andere_migratieversie_is_een_fout(db_sessie):
    taken.hartslag(NU)
    db_sessie.execute(text("UPDATE alembic_version SET version_num = '0000'"))

    waarschuwingen = lees_status(NU)["waarschuwingen"]

    assert [w["niveau"] for w in waarschuwingen] == ["fout"]
    assert "0000" in waarschuwingen[0]["tekst"]


def test_status_toont_de_waarschuwing_op_de_pagina(web_rol, worker_app, maak_account, klok):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    with worker_app.app_context():
        taken.hartslag(datetime.now(UTC) - timedelta(minutes=3))

    assert "geen hartslag" in client.get("/status").text
    assert client.get("/status.json").get_json()["waarschuwingen"][0]["niveau"] == "waarschuwing"


# 4. Een nepgeheim staat nergens


def test_nepgeheim_staat_niet_in_status_en_taakrun(
    web_rol, worker_app, maak_account, klok, omgeving
):
    omgeving.setenv("WP_APP_WACHTWOORD", NEPGEHEIM)
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")

    def faalt(_nu):
        raise RuntimeError(f"verbinding mislukt met {NEPGEHEIM}")

    with worker_app.app_context():
        taken.hartslag(datetime.now(UTC))
        run = taken.draai_taak("opschoning", 1, faalt, lambda: datetime.now(UTC))
        assert run.status == "mislukt"
        taakrun = [str((r.foutmelding, r.aantallen)) for r in db.session.scalars(select(Taakrun))]

    uitvoer = [client.get("/status").text, client.get("/status.json").text, *taakrun]
    geheimen = [NEPGEHEIM, web_rol.config["SECRET_KEY"], web_rol.config["TOTP_SLEUTEL"]]
    geheimen.append(web_rol.config["SQLALCHEMY_DATABASE_URI"])
    assert "De laatste opschoning is mislukt" in uitvoer[0]
    for tekst in uitvoer:
        for geheim in geheimen:
            assert geheim not in tekst


# 5. Alleen de beheerder


@pytest.mark.parametrize("pad", ["/log", "/status", "/status.json"])
@pytest.mark.parametrize(("naam", "rol"), [("Wies", "bewerker"), ("Kees", "kijker")])
def test_bewerker_en_kijker_krijgen_403(web, maak_account, klok, pad, naam, rol):
    client = inloggen_als(web, maak_account, klok, naam, rol)

    assert client.get(pad).status_code == 403


def test_beheerder_mag_log_en_status(web, maak_account, klok):
    client = inloggen_als(web, maak_account, klok, "Bram", "beheerder")

    assert [client.get(p).status_code for p in ("/log", "/status", "/status.json")] == [200] * 3


def test_beheerendpoints_staan_in_geen_rollenlijst(omgeving):
    eigen = {
        r.endpoint for r in create_app().url_map.iter_rules() if r.endpoint.startswith("beheer.")
    }

    assert eigen == {"beheer.technisch_log", "beheer.status", "beheer.status_json"}
    assert not eigen & (rollen.KIJKER_TOEGESTAAN | rollen.BEWERKER_TOEGESTAAN)


def test_navigatie_naar_log_en_status_alleen_voor_de_beheerder(web, maak_account, klok):
    bram = inloggen_als(web, maak_account, klok, "Bram", "beheerder")
    kees = inloggen_als(web, maak_account, klok, "Kees", "kijker")

    assert 'href="/log"' in bram.get("/").text
    assert 'href="/log"' not in kees.get("/").text


def test_technische_acties_zijn_een_vaste_verzameling():
    # De log-pagina filtert hierop; een nieuwe technische actie verschijnt dus vanzelf.
    assert "opschoning.uitgevoerd" in log.TECHNISCH


# 6. Onleesbaar TOTP-geheim (M2-04, #19)


def zet_hartslag(worker_app):
    with worker_app.app_context():
        taken.hartslag(datetime.now(UTC))


def wissel_sleutel(web):
    web.config["TOTP_SLEUTEL"] = Fernet.generate_key().decode()


def test_status_meldt_het_aantal_onleesbare_totp_geheimen_zonder_namen(
    web_rol, worker_app, maak_account, klok
):
    zet_hartslag(worker_app)
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    maak_account("Wies", "bewerker")
    klok.vooruit(seconds=60)
    wissel_sleutel(web_rol)

    gegevens = client.get("/status.json").get_json()
    pagina = client.get("/status").text

    assert [w["tekst"] for w in gegevens["waarschuwingen"]] == [
        "2 accounts hebben een TOTP-geheim dat niet past bij de huidige TOTP_SLEUTEL."
    ]
    assert "2 accounts hebben een TOTP-geheim" in pagina
    for lek in ("Bram", "Wies", web_rol.config["TOTP_SLEUTEL"]):
        assert lek not in str(gegevens["waarschuwingen"])


def test_status_zonder_onleesbaar_geheim_geeft_geen_waarschuwing(
    web_rol, worker_app, maak_account, klok
):
    zet_hartslag(worker_app)
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")

    assert client.get("/status.json").get_json()["waarschuwingen"] == []


def test_accounts_zonder_totp_geven_geen_waarschuwing(web, maak_account):
    maak_account("Wies", "bewerker")
    with web.app_context():
        db.session.execute(text("UPDATE gebruiker SET totp_geheim = NULL"))
        wissel_sleutel(web)

        assert all("TOTP" not in w["tekst"] for w in lees_status(NU)["waarschuwingen"])


def test_een_beschadigd_geheim_telt_als_onleesbaar(web, maak_account):
    maak_account("Wies", "bewerker")
    with web.app_context():
        db.session.execute(text("UPDATE gebruiker SET totp_geheim = '\\x6e6965742d666572'::bytea"))

        assert any("1 account heeft" in w["tekst"] for w in lees_status(NU)["waarschuwingen"])


def test_onleesbaar_geheim_laat_inloggen_en_blokkade_ongewijzigd(web_rol, maak_account, klok):
    account = maak_account("Bram", "beheerder")
    klok.vooruit(seconds=60)
    wissel_sleutel(web_rol)
    client = web_rol.test_client()
    gegevens = {"naam": account.naam, "wachtwoord": account.wachtwoord, "code": "000000"}

    antwoorden = [post(client, "/inloggen", gegevens) for _ in range(5)]

    assert {a.status_code for a in antwoorden} == {401}
    assert all(MISLUKT in a.text for a in antwoorden)  # steeds de gewone melding
    with web_rol.app_context():
        rij = db.session.execute(text("SELECT geblokkeerd_tot FROM gebruiker")).one()
    assert rij.geblokkeerd_tot is not None


# Laatste lezing van de vakanties (M3-03, ADR-010): mislukt, of geslaagd langer dan 3 dagen geleden


def _lezing(db_sessie, status, leeftijd, **kwargs):
    taken.hartslag(NU)
    db_sessie.add(
        Taakrun(taak="lezen_rijksoverheid", status=status, gestart_op=NU - leeftijd, **kwargs)
    )
    db_sessie.commit()


def test_zonder_lezing_van_de_vakanties_geen_waarschuwing_en_geen_regel(db_sessie):
    taken.hartslag(NU)

    status = lees_status(NU)

    assert status["laatste_lezing_vakanties"] is None
    assert status["waarschuwingen"] == []


def test_een_mislukte_lezing_geeft_een_waarschuwing_met_de_reden_uit_de_lijst(db_sessie):
    _lezing(db_sessie, "mislukt", timedelta(hours=1), foutmelding="site_onbereikbaar")

    status = lees_status(NU)

    assert [w["tekst"] for w in status["waarschuwingen"]] == [
        "De laatste lezing van de vakanties is mislukt (site_onbereikbaar)."
    ]
    assert status["laatste_lezing_vakanties"] == {
        "gestart_op": (NU - timedelta(hours=1)).isoformat(),
        "status": "mislukt",
        "aantallen": {},
        "reden": "site_onbereikbaar",
    }


@pytest.mark.parametrize(
    ("leeftijd", "waarschuwing"),
    [
        (timedelta(days=3), False),
        (timedelta(days=3, seconds=1), True),
        (timedelta(hours=1), False),
    ],
)
def test_een_geslaagde_lezing_van_meer_dan_3_dagen_geleden_geeft_een_waarschuwing(
    db_sessie, leeftijd, waarschuwing
):
    _lezing(db_sessie, "geslaagd", leeftijd, aantallen={"nieuw": 2})

    status = lees_status(NU)

    teksten = [w["tekst"] for w in status["waarschuwingen"]]
    assert teksten == (
        ["De vakanties zijn langer dan 3 dagen niet gelezen."] if waarschuwing else []
    )
    assert status["laatste_lezing_vakanties"]["aantallen"] == {"nieuw": 2}


def test_alleen_de_laatste_lezing_telt(db_sessie):
    _lezing(db_sessie, "mislukt", timedelta(hours=2), foutmelding="site_leeg")
    _lezing(db_sessie, "geslaagd", timedelta(hours=1))

    assert lees_status(NU)["waarschuwingen"] == []


def test_de_statuspagina_toont_de_lezing_van_de_vakanties_als_planner_web(
    web_rol, worker_app, maak_account, klok
):
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_run(worker_app, "lezen_rijksoverheid", "mislukt", klok.tijd, foutmelding="site_geweigerd")

    html = client.get("/status").text

    assert "Laatste lezing vakanties" in html
    assert "reden site_geweigerd" in html
    assert "De laatste lezing van de vakanties is mislukt (site_geweigerd)." in html


def test_de_statuspagina_toont_beide_lezingen_met_een_eigen_waarschuwing(
    web_rol, worker_app, maak_account, klok
):
    """M3-05: de evenementen hebben een eigen taak en regel; de vakanties zijn nog niet gelezen."""
    client = inloggen_als(web_rol, maak_account, klok, "Bram", "beheerder")
    zet_run(worker_app, "lezen_uitdordrecht", "mislukt", klok.tijd, foutmelding="site_leeg")

    html = client.get("/status").text

    assert "Laatste lezing vakanties</th>\n          <td>Nog niet gelezen" in html
    assert "Laatste lezing evenementen" in html
    assert "reden site_leeg" in html
    assert "De laatste lezing van de evenementen is mislukt (site_leeg)." in html
    assert "lezing van de vakanties is mislukt" not in html
