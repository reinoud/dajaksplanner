"""De worker (ADR-007) en de opschoning (ADR-006): grenzen, planning, lock, fouten, hartslag.

De tests draaien als de databaserol planner_taken, zodat ontbrekende rechten opvallen.
"""

import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, event, insert, select, text

from app import create_app, planregels, taken
from app.domein import feestdagen, log
from app.domein.opschoning import grens
from app.models import Feestdag, GebruikteChallenge, Logregel, Taakrun, db

AMSTERDAM = ZoneInfo("Europe/Amsterdam")
NU = datetime(2026, 12, 23, 12, 0, tzinfo=AMSTERDAM)
TIJDSTIP = datetime(2000, 1, 1, 4, 0).time()


def dag(jaar, maand, dag_, uur=12):
    return datetime(jaar, maand, dag_, uur, 0, tzinfo=AMSTERDAM)


@pytest.fixture
def worker(omgeving, gemigreerde_db):
    """De Flask-app als worker, met een database-sessie als planner_taken, binnen een app-context."""
    omgeving.setenv("DIENST", "worker")
    omgeving.setenv("DATABASE_URL", gemigreerde_db)
    omgeving.setenv("TZ", "Europe/Amsterdam")
    omgeving.delenv("OPSCHOON_TIJDSTIP", raising=False)
    app = create_app()
    with app.app_context():

        @event.listens_for(db.engine, "connect")
        def _als_taken(dbapi, _record):
            dbapi.execute("SET ROLE planner_taken")
            dbapi.commit()  # anders draait de pool de rol terug

        yield app
        db.session.remove()
        db.engine.dispose()


def runs(naam):
    return db.session.scalars(select(Taakrun).where(Taakrun.taak == naam)).all()


def logregels(actie):
    return db.session.scalars(select(Logregel).where(Logregel.actie == actie)).all()


def _gezond(app):
    return app.test_cli_runner().invoke(args=["taken", "gezond"]).exit_code


# Grens van 5 jaar (criterium 1)


@pytest.mark.parametrize(
    ("nu", "verwacht"),
    [
        (dag(2026, 12, 23), dag(2021, 12, 23)),
        (dag(2028, 2, 29), dag(2023, 2, 28)),  # 29 februari: 5 jaar eerder bestaat niet
        (dag(2029, 2, 28), dag(2024, 2, 28)),
        (dag(2029, 3, 1), dag(2024, 3, 1)),
    ],
)
def test_grens_is_precies_vijf_jaar_geleden(nu, verwacht):
    assert grens(nu) == verwacht


def test_logregel_van_precies_vijf_jaar_blijft_en_van_vijf_jaar_en_een_dag_gaat_weg(worker):
    for tijdstip in (grens(NU), grens(NU) - timedelta(days=1), grens(NU) + timedelta(days=1)):
        db.session.add(
            Logregel(tijdstip=tijdstip, actor_soort="cli", actor_naam="cli", actie="x.y")
        )
    db.session.flush()
    assert taken.schoon_op(NU)["logregels"] == 1
    over = {r.tijdstip for r in db.session.scalars(select(Logregel).where(Logregel.actie == "x.y"))}
    assert over == {grens(NU), grens(NU) + timedelta(days=1)}


def test_schrikkeldag_een_logregel_van_28_februari_blijft(worker):
    nu = dag(2028, 2, 29)
    for tijdstip in (dag(2023, 2, 28), dag(2023, 2, 27)):
        db.session.add(
            Logregel(tijdstip=tijdstip, actor_soort="cli", actor_naam="cli", actie="x.y")
        )
    db.session.flush()
    assert taken.schoon_op(nu)["logregels"] == 1


def test_challenge_van_zes_minuten_gaat_weg_en_van_vier_minuten_blijft(worker, gemigreerde_db):
    # De worker mag geen challenge toevoegen (alleen web); de eigenaar zet ze klaar.
    eigenaar = create_engine(gemigreerde_db)
    with eigenaar.begin() as c:
        c.execute(
            insert(GebruikteChallenge),
            [
                {"challenge": b"a" * 32, "gebruikt_op": NU - timedelta(minutes=6)},
                {"challenge": b"b" * 32, "gebruikt_op": NU - timedelta(minutes=4)},
            ],
        )
    eigenaar.dispose()
    assert taken.schoon_op(NU)["challenges"] == 1
    assert db.session.scalars(select(GebruikteChallenge.challenge)).all() == [b"b" * 32]


def test_oude_runs_gaan_weg_maar_de_hartslag_blijft(worker):
    oud = grens(NU) - timedelta(days=1)
    db.session.add_all(
        [
            Taakrun(taak="opschoning", status="geslaagd", gestart_op=oud),
            Taakrun(taak="hartslag", status="bezig", gestart_op=oud, bijgewerkt_op=NU),
        ]
    )
    db.session.flush()
    assert taken.schoon_op(NU)["taakruns"] == 1
    assert [r.taak for r in db.session.scalars(select(Taakrun))] == ["hartslag"]


# De lus (criteria 3 en 5)


def test_voor_het_tijdstip_draait_de_opschoning_niet(worker):
    taken.ronde(lambda: dag(2026, 12, 23, 3), TIJDSTIP)
    assert runs("opschoning") == []


def test_na_het_tijdstip_een_run_met_aantallen_en_een_logregel_en_daarna_niet_meer(worker):
    db.session.add(
        Logregel(
            tijdstip=grens(NU) - timedelta(days=1), actor_soort="cli", actor_naam="cli", actie="x.y"
        )
    )
    db.session.commit()
    klok = lambda: NU
    taken.ronde(klok, TIJDSTIP)
    taken.ronde(klok, TIJDSTIP)
    (run,) = runs("opschoning")
    assert (run.status, run.aantallen) == (
        "geslaagd",
        {"logregels": 1, "taakruns": 0, "activiteiten": 0, "challenges": 0},
    )
    assert run.beeindigd_op == NU
    (regel,) = logregels("opschoning.uitgevoerd")
    assert regel.gegevens == run.aantallen
    assert (regel.actor_soort, regel.actor_naam) == ("taak", "opschoning")


def test_de_volgende_dag_draait_de_opschoning_opnieuw(worker):
    taken.ronde(lambda: NU, TIJDSTIP)
    taken.ronde(lambda: NU + timedelta(days=1), TIJDSTIP)
    assert len(runs("opschoning")) == 2


# De lock (criterium 4)


def test_een_tweede_worker_kan_de_taak_niet_tegelijk_draaien(worker):
    with db.engine.connect() as andere:
        andere.execute(text("SELECT pg_advisory_lock(:k)"), {"k": taken.SLEUTEL_OPSCHONING})
        assert (
            taken.draai_taak("opschoning", taken.SLEUTEL_OPSCHONING, taken.schoon_op, lambda: NU)
            is None
        )
        assert runs("opschoning") == []
        andere.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": taken.SLEUTEL_OPSCHONING})
    assert taken.draai_taak("opschoning", taken.SLEUTEL_OPSCHONING, taken.schoon_op, lambda: NU)


def test_wie_de_lock_na_een_andere_run_krijgt_draait_niet_nog_eens(worker):
    taken.ronde(lambda: NU, TIJDSTIP)
    later = taken.draai_taak(
        "opschoning",
        taken.SLEUTEL_OPSCHONING,
        taken.schoon_op,
        lambda: NU,
        lambda: taken.taak_aan_de_beurt("opschoning", NU, TIJDSTIP),
    )
    assert later is None
    assert len(runs("opschoning")) == 1


def test_de_lock_komt_vrij_na_een_fout(worker):
    def kapot(_nu):
        raise RuntimeError

    taken.draai_taak("opschoning", taken.SLEUTEL_OPSCHONING, kapot, lambda: NU)
    with db.engine.connect() as andere:
        assert andere.scalar(
            text("SELECT pg_try_advisory_lock(:k)"), {"k": taken.SLEUTEL_OPSCHONING}
        )


# Fouten (criterium 5)


def test_een_fout_geeft_een_mislukte_run_met_vaste_omschrijving_zonder_de_tekst(worker, caplog):
    geheim = "wachtwoord-hunter2"

    def kapot(nu):
        log.schrijf(log.CLI, "opschoning.uitgevoerd", [])  # moet met de fout terugdraaien
        raise RuntimeError(f"verbinding met postgresql://x:{geheim}@db mislukt")

    with caplog.at_level(logging.INFO):
        run = taken.draai_taak("opschoning", taken.SLEUTEL_OPSCHONING, kapot, lambda: NU)
    assert (run.status, run.foutmelding, run.beeindigd_op) == ("mislukt", taken.FOUT, NU)
    assert run.aantallen == {}
    assert geheim not in caplog.text
    assert "RuntimeError" in caplog.text
    assert logregels("opschoning.uitgevoerd") == []


def test_de_lus_draait_door_na_een_mislukte_taak_en_werkt_de_hartslag_bij(worker, monkeypatch):
    def kapot(_nu):
        raise RuntimeError

    monkeypatch.setattr(taken, "schoon_op", kapot)
    taken.ronde(lambda: NU, TIJDSTIP)
    taken.ronde(lambda: NU + timedelta(minutes=1), TIJDSTIP)
    (run,) = runs("opschoning")  # een mislukte run telt als run van die dag
    assert run.status == "mislukt"
    (hartslag,) = runs("hartslag")
    assert hartslag.bijgewerkt_op == NU + timedelta(minutes=1)


def test_een_fout_buiten_de_taak_stopt_de_ronde_niet(worker, monkeypatch, caplog):
    def kapot(_nu):
        raise RuntimeError("geheim")

    monkeypatch.setattr(taken, "hartslag", kapot)
    taken.ronde(lambda: NU, TIJDSTIP)  # geen uitzondering
    assert "geheim" not in caplog.text


# Hartslag (criterium 6)


def test_de_hartslag_is_een_rij_die_elke_ronde_wordt_bijgewerkt(worker):
    for minuut in range(3):
        taken.ronde(
            lambda minuut=minuut: dag(2026, 12, 23, 3) + timedelta(minutes=minuut), TIJDSTIP
        )
    (rij,) = runs("hartslag")
    assert rij.bijgewerkt_op == dag(2026, 12, 23, 3) + timedelta(minutes=2)


def test_zonder_hartslag_is_de_worker_ongezond(worker):
    assert _gezond(worker) == 1


def _hartslag_van(seconden_geleden):
    taken.hartslag(datetime.now(AMSTERDAM) - timedelta(seconds=seconden_geleden))


def test_verse_hartslag_is_gezond(worker):
    _hartslag_van(5)
    assert _gezond(worker) == 0


@pytest.mark.parametrize(("seconden", "code"), [(100, 0), (121, 1)])
def test_hartslag_ouder_dan_twee_minuten_is_ongezond(worker, seconden, code):
    _hartslag_van(seconden)
    assert _gezond(worker) == code


def test_database_onbereikbaar_is_ongezond(omgeving):
    omgeving.setenv("DIENST", "worker")
    omgeving.setenv("DATABASE_URL", "postgresql+psycopg://niemand:geen@127.0.0.1:1/geen")
    assert _gezond(create_app()) == 1


# De taak ideeen: feestdagen aanvullen (M2-06)

SOORTEN_FEESTDAGEN = {
    "nieuwjaarsdag", "goede_vrijdag", "eerste_paasdag", "tweede_paasdag", "koningsdag",
    "bevrijdingsdag", "hemelvaartsdag", "eerste_pinksterdag", "tweede_pinksterdag",
    "eerste_kerstdag", "tweede_kerstdag",
}  # fmt: skip


def feestdagen_in_db():
    return db.session.scalars(select(Feestdag).order_by(Feestdag.datum)).all()


@pytest.mark.parametrize(
    ("nu", "jaren"),
    [
        (dag(2026, 12, 23), [2026, 2027, 2028]),  # 18 maanden vooruit is 23 juni 2028
        (dag(2026, 1, 1), [2026, 2027]),  # tot 1 juli 2027
        (dag(2026, 6, 30), [2026, 2027]),  # tot 30 december 2027
        (dag(2026, 7, 1), [2026, 2027, 2028]),  # 1 januari 2028 telt mee
    ],
)
def test_de_feestdagen_lopen_van_dit_jaar_tot_18_maanden_vooruit(nu, jaren):
    assert list(feestdagen.jaren(nu)) == jaren


def test_elke_feestdag_heeft_een_eigen_sleutel_per_jaar():
    for jaar in (2026, 2027, 2028):
        assert {feestdagen.soort(f.naam) for f in planregels.feestdagen(jaar)} == SOORTEN_FEESTDAGEN


def test_de_taak_ideeen_vult_feestdagen_aan_en_een_tweede_run_voegt_niets_toe(worker):
    taken.ronde(lambda: NU, TIJDSTIP)
    (run,) = runs("ideeen")
    # 3 jaar van 11 dagen; zonder vaste activiteiten komen er geen ideeën bij
    assert (run.status, run.aantallen) == (
        "geslaagd",
        {"feestdagen": 33, "ideeen": 0, "herrekend": 0},
    )
    assert run.beeindigd_op == NU
    rijen = feestdagen_in_db()
    assert len(rijen) == 33
    assert {r.soort for r in rijen} == SOORTEN_FEESTDAGEN
    assert {r.herkomst for r in rijen} == {"berekend"}
    assert {r.jaar for r in rijen} == {2026, 2027, 2028}
    assert (d := next(r for r in rijen if (r.jaar, r.soort) == (2027, "koningsdag")))
    assert (d.naam, d.datum) == ("Koningsdag", date(2027, 4, 27))

    # Dezelfde dag nog een ronde: geen tweede run. Een eigen run later: geen dubbele rijen.
    taken.ronde(lambda: NU + timedelta(minutes=1), TIJDSTIP)
    assert len(runs("ideeen")) == 1
    tweede = taken.draai_taak("ideeen", taken.SLEUTEL_IDEEEN, taken.vul_aan, lambda: NU)
    assert (tweede.status, tweede.aantallen) == (
        "geslaagd",
        {"feestdagen": 0, "ideeen": 0, "herrekend": 0},
    )
    assert len(feestdagen_in_db()) == 33
    # Eén logregel met aantallen voor de eerste run; de tweede had niets te melden.
    (regel,) = logregels("feestdag.aangevuld")
    assert (regel.actor_soort, regel.actor_naam, regel.gegevens) == (
        "taak", "ideeen", {"feestdagen": 33},
    )  # fmt: skip


def test_de_taak_ideeen_draait_na_de_opschoning_en_pas_na_het_tijdstip(worker):
    taken.ronde(lambda: dag(2026, 12, 23, 3), TIJDSTIP)
    assert runs("ideeen") == []
    taken.ronde(lambda: NU, TIJDSTIP)
    opschoning, ideeen = runs("opschoning")[0], runs("ideeen")[0]
    assert opschoning.gestart_op <= ideeen.gestart_op


def test_de_worker_laat_een_aangepaste_en_een_verwijderde_feestdag_staan(worker, gemigreerde_db):
    taken.draai_taak("ideeen", taken.SLEUTEL_IDEEEN, taken.vul_aan, lambda: NU)
    eigenaar = create_engine(gemigreerde_db)  # de worker mag zelf niet wijzigen
    with eigenaar.begin() as c:
        c.execute(text(
            "UPDATE feestdag SET naam = 'Eigen naam', herkomst = 'aangepast'"
            " WHERE jaar = 2027 AND soort = 'koningsdag'"
        ))  # fmt: skip
        c.execute(text(
            "UPDATE feestdag SET herkomst = 'verwijderd' WHERE jaar = 2027 AND soort = 'nieuwjaarsdag'"
        ))  # fmt: skip
    eigenaar.dispose()

    run = taken.draai_taak("ideeen", taken.SLEUTEL_IDEEEN, taken.vul_aan, lambda: NU)

    assert run.aantallen == {"feestdagen": 0, "ideeen": 0, "herrekend": 0}
    rijen = {(r.jaar, r.soort): r for r in feestdagen_in_db()}
    assert (rijen[2027, "koningsdag"].naam, rijen[2027, "koningsdag"].herkomst) == (
        "Eigen naam",
        "aangepast",
    )
    assert rijen[2027, "nieuwjaarsdag"].herkomst == "verwijderd"
    assert len(rijen) == 33


def test_een_mislukte_opschoning_houdt_de_taak_ideeen_niet_tegen_en_andersom(worker, monkeypatch):
    def kapot(_nu):
        raise RuntimeError

    monkeypatch.setattr(taken, "schoon_op", kapot)
    taken.ronde(lambda: NU, TIJDSTIP)
    assert (runs("opschoning")[0].status, runs("ideeen")[0].status) == ("mislukt", "geslaagd")

    monkeypatch.undo()
    monkeypatch.setattr(taken, "vul_aan", kapot)
    taken.ronde(lambda: NU + timedelta(days=1), TIJDSTIP)
    mislukt = runs("ideeen")[-1]
    assert (mislukt.status, mislukt.foutmelding, mislukt.aantallen) == ("mislukt", taken.FOUT, {})
    assert runs("opschoning")[-1].status == "geslaagd"
