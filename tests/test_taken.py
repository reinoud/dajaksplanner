"""De worker (ADR-007) en de opschoning (ADR-006): grenzen, planning, lock, fouten, hartslag.

De tests draaien als de databaserol planner_taken, zodat ontbrekende rechten opvallen.
"""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, event, insert, select, text

from app import create_app, taken
from app.domein import log
from app.domein.opschoning import grens
from app.models import GebruikteChallenge, Logregel, Taakrun, db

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
        {"logregels": 1, "taakruns": 0, "challenges": 0},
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
        lambda: taken.opschoning_aan_de_beurt(NU, TIJDSTIP),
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
