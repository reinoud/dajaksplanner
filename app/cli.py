"""Beheer vanaf de server: `flask gebruiker uitnodigen <naam>` (ADR-001)."""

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
