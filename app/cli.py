"""Beheer vanaf de server: `flask gebruiker uitnodigen <naam>` (ADR-001) en `seed` (alleen lokaal)."""

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import func, select

from app.domein import accounts, log
from app.models import Gebruiker, db

gebruiker = AppGroup("gebruiker", help="Accounts.")


@gebruiker.command("uitnodigen")
@click.argument("naam")
def uitnodigen(naam):
    """Maakt een beheerder en toont de eenmalige link, 24 uur geldig."""
    try:
        code = accounts.uitnodigen(naam, "beheerder", log.CLI)
    except accounts.AccountFout as fout:
        raise click.ClickException(str(fout)) from None
    click.echo(f"{current_app.config['BASIS_URL']}/uitnodiging/{code}")


@gebruiker.command("herstellen")
@click.argument("naam")
def herstellen(naam):
    """Trekt de inlogmethodes en sessies van een account in en toont een eenmalige herstellink.

    Voor als geen beheerder meer kan inloggen (ADR-001); anders herstelt een beheerder in de site.
    """
    gevonden = db.session.scalar(
        select(Gebruiker.id).where(func.lower(Gebruiker.naam) == naam.strip().lower())
    )
    if gevonden is None:
        raise click.ClickException("Dit account bestaat niet.")
    try:
        code = accounts.herstellen(gevonden, log.CLI)
    except accounts.AccountFout as fout:
        raise click.ClickException(str(fout)) from None
    click.echo(f"{current_app.config['BASIS_URL']}/uitnodiging/{code}")


# Verzonnen namen voor lokaal gebruik; nooit echte accounts.
SEED = (("Bram", "beheerder"), ("Wies", "bewerker"), ("Kees", "kijker"))


@gebruiker.command("seed")
def seed():
    """Maakt een beheerder, bewerker en kijker met verzonnen namen, om lokaal rollen te proberen."""
    if current_app.config["APP_OMGEVING"] == "productie":  # ADR-009
        raise click.ClickException("seed draait niet in productie.")
    for naam, rol in SEED:
        try:
            code = accounts.uitnodigen(naam, rol, log.CLI)
        except accounts.AccountFout as fout:
            click.echo(f"{naam} ({rol}): overgeslagen, {fout}")
            continue
        click.echo(f"{naam} ({rol}): {current_app.config['BASIS_URL']}/uitnodiging/{code}")
