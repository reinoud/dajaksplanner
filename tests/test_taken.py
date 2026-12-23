"""De hartslag van de worker en de healthcheck die hem leest."""

import os
import time

from app import create_app, taken


def _gezond(omgeving):
    omgeving.setenv("DIENST", "worker")
    return create_app().test_cli_runner().invoke(args=["taken", "gezond"]).exit_code


def test_zonder_hartslag_is_de_worker_ongezond(omgeving, tmp_path):
    omgeving.setattr(taken, "HARTSLAG", tmp_path / "hartslag")
    assert _gezond(omgeving) == 1


def test_verse_hartslag_is_gezond(omgeving, tmp_path):
    hartslag = tmp_path / "hartslag"
    hartslag.touch()
    omgeving.setattr(taken, "HARTSLAG", hartslag)
    assert _gezond(omgeving) == 0


def test_hartslag_ouder_dan_twee_minuten_is_ongezond(omgeving, tmp_path):
    hartslag = tmp_path / "hartslag"
    hartslag.touch()
    oud = time.time() - 121
    os.utime(hartslag, (oud, oud))
    omgeving.setattr(taken, "HARTSLAG", hartslag)
    assert _gezond(omgeving) == 1
