"""Beheer vanaf de server: `flask gebruiker uitnodigen <naam>` (ADR-001), `seed` (alleen lokaal) en
`flask token robot|intrekken` (ADR-005), `flask planning importeren` (ADR-016) en `flask concepten proef`
(ADR-012)."""

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import func, select

from app.domein import accounts, concepten, importeren, log, tokens
from app.domein.vaste_activiteiten import Geweigerd
from app.domein.vaste_gegevens import Onbekend
from app.models import Gebruiker, db

gebruiker = AppGroup("gebruiker", help="Accounts.")
token = AppGroup("token", help="Robottokens.")
planning = AppGroup("planning", help="De planning.")
concepten_cli = AppGroup("concepten", help="Concepten in WordPress.")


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


@token.command("robot")
@click.argument("naam")
@click.option("--recht", "rechten", multiple=True, help=f"Een van: {', '.join(tokens.RECHTEN)}.")
@click.option("--whitelist", multiple=True, help="Toegestane reeks in CIDR; standaard KOPPELNET.")
@click.option(
    "--dagen", type=int, default=None, help=f"Geldigheid, standaard {tokens.STANDAARD_DAGEN}."
)
def robot(naam, rechten, whitelist, dagen):
    """Maakt een robottoken en toont zijn waarde één keer (ADR-005)."""
    try:
        waarde = tokens.maak(naam, rechten, whitelist, dagen, log.CLI, accounts.nu())
    except tokens.TokenFout as fout:
        db.session.rollback()
        raise click.ClickException(str(fout)) from None
    db.session.commit()
    click.echo("De waarde staat nergens anders. Zet hem nu in het geheim van de container:")
    click.echo(waarde)


@token.command("intrekken")
@click.argument("naam")
def intrekken(naam):
    """Trekt het robottoken met deze naam in, zoals het scherm Tokens (ADR-005)."""
    try:
        tokens.trek_in_op_naam(naam, log.CLI, accounts.nu())
    except tokens.TokenFout as fout:
        db.session.rollback()
        raise click.ClickException(str(fout)) from None
    db.session.commit()
    click.echo(f"Het token {naam} is ingetrokken.")


@planning.command("importeren")
@click.argument("bestand", type=click.Path(exists=True, dir_okay=False, readable=True))
def importeren_planning(bestand):
    """Importeert de bestaande planning uit een JSON-bestand, één keer, na de eerste lezing van WordPress.

    Alleen ideeën worden activiteiten (ADR-016). Bij een fout gebeurt er niets; de melding noemt geen inhoud.
    """
    with open(bestand, "rb") as f:
        inhoud = f.read(importeren.MAX_BYTES + 1)
    try:
        if len(inhoud) > importeren.MAX_BYTES:
            raise importeren.ImportFout("Het bestand is groter dan 2 MiB.")
        aantallen = importeren.importeer(inhoud, log.CLI)
    except importeren.ImportFout as fout:
        db.session.rollback()
        raise click.ClickException(str(fout)) from None
    onbekend = aantallen["onbekend"]
    click.echo(
        f"Geïmporteerd: {aantallen['geimporteerd']}, overgeslagen: {aantallen['overgeslagen']}. "
        f"Onbekende namen, leeg gelaten: categorieën {onbekend['categorieen']}, tags {onbekend['tags']}, "
        f"locaties {onbekend['locaties']}, organisatoren {onbekend['organisatoren']}."
    )
    click.echo("Verwijder het bestand van de server.")


@concepten_cli.command("proef")
@click.argument("activiteit_id", type=int)
def proef(activiteit_id):
    """Zet één klare activiteit als proefconcept klaar, ook met CONCEPTEN_INGESCHAKELD=uit (ADR-012, V6).

    Alleen een activiteit met status klaar die geen cursus of training is en nog geen opdracht heeft.
    De melding noemt het kenmerk: het concept in WordPress heeft de slug planner-<kenmerk>.
    """
    try:
        kenmerk = concepten.proef(log.CLI, activiteit_id)
    except Onbekend:
        db.session.rollback()
        raise click.ClickException("Deze activiteit bestaat niet.") from None
    except Geweigerd as fout:
        db.session.rollback()
        raise click.ClickException(fout.uitleg) from None
    click.echo(
        f"Opdracht gemaakt. De container zet het concept klaar met de slug planner-{kenmerk}."
    )
