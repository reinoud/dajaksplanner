"""Beheer vanaf de server: `flask gebruiker uitnodigen <naam>` (ADR-001) en `seed` (alleen lokaal)."""

import click
from flask import current_app
from flask.cli import AppGroup

from app.domein import accounts, log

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
