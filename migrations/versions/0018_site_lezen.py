"""De planner leest dajaks.nl (M4-02, #160, ADR-012, ADR-016).

Wat deze migratie doet:
- `activiteit` krijgt `wp_id` (uniek; het id van het evenement op de site), `van_site_weg_op` (de datum
  waarop een gelezen activiteit niet meer op de site stond) en `wekelijks` (een wekelijkse tocht van de site).
- `niveau` van `activiteit` en `vaste_activiteit` wordt een getal van 0 tot en met 3 (besluit F1,
  2026-12-30). Tekst die na strippen precies 0, 1, 2 of 3 is, wordt dat getal. Andere niet-lege tekst wordt 0
  en komt als regel `Niveau: <oude tekst>` achter de beschrijving. Past dat niet in 2000 tekens, dan stopt
  de migratie vooraf met het aantal rijen, zonder iets te wijzigen. Het aantal omgezette rijen komt in het
  log van alembic.
- Twee nieuwe tabellen: `keuze` (de vier keuzelijsten van de site) en `leesverzoek` (de aanvraag van een
  beheerder voor een lezing; `web` voegt toe met M4-06).

Rechten van `planner_api`, per kolom en alleen wat `PUT /site/activiteiten` en `GET /site/leesverzoek` doen:
- `activiteit`: lezen wat nodig is om te vergelijken, toevoegen en bijwerken van de kolommen die de lezing
  zet. `jaar`, `volgnummer` en `vaste_activiteit_id` werkt ze nooit bij; verwijderen mag ze niet.
- `keuze`: de lijsten vervangen (alles weg en toevoegen); lezen is niet nodig.
- `leesverzoek`: lezen en verwijderen, voor `DELETE ... RETURNING`.
De rechten van `planner_web` en `planner_taken` op `activiteit` gelden voor de hele tabel (0009) en dekken de
nieuwe kolommen al.

Downgrade: `niveau` wordt weer tekst (het getal als tekst; de regel `Niveau: ...` in de beschrijving blijft
staan), de kolommen en tabellen verdwijnen en de rechten gaan terug. Een activiteit van de site blijft als
rij bestaan, zonder `wp_id`.

Revision ID: 0018
Revises: 0017
"""

import logging

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

API = "planner_api"
TABELLEN = ("activiteit", "vaste_activiteit")
CIJFERS = "('0', '1', '2', '3')"
REGEL = "'Niveau: '"
SOORTEN = ("categorie", "tag", "locatie", "organisator")
LOG = logging.getLogger("alembic.runtime.migration")

# Wat een lezing leest, toevoegt en bijwerkt in `activiteit`.
LEZEN = "id, wp_id, status, naam, datum, einddatum, begin, eind, beschrijving, niveau, wekelijks, van_site_weg_op"
TOEVOEGEN = "naam, commissie, soort, datum, einddatum, begin, eind, beschrijving, niveau, status, jaar, wp_id, wekelijks"
BIJWERKEN = (
    "naam, datum, einddatum, begin, eind, beschrijving, niveau, status, wekelijks, van_site_weg_op"
)


def _omzetten_naar_getal(tabel):
    """Zet de tekst van `niveau` om, en geeft het aantal rijen waarvan de tekst in de beschrijving kwam."""
    c = op.get_bind()
    # Een niet-cijfer wordt 0 met een regel; de regel moet in de beschrijving van 2000 tekens passen.
    anders = f"btrim(niveau) <> '' AND btrim(niveau) NOT IN {CIJFERS}"
    te_lang = c.exec_driver_sql(
        f"SELECT count(*) FROM {tabel} WHERE {anders} AND char_length(beschrijving) "
        f"+ (CASE WHEN beschrijving = '' THEN 0 ELSE 1 END) + char_length({REGEL}) "
        f"+ char_length(btrim(niveau)) > 2000"
    ).scalar()
    if te_lang:
        raise RuntimeError(
            f"{te_lang} rij(en) in {tabel} hebben een niveautekst die niet als regel in de beschrijving "
            "past (hooguit 2000 tekens). Kort de beschrijving of het niveau in en draai de migratie opnieuw."
        )
    omgezet = c.exec_driver_sql(
        f"UPDATE {tabel} SET beschrijving = CASE WHEN beschrijving = '' THEN '' "
        f"ELSE beschrijving || E'\\n' END || {REGEL} || btrim(niveau) WHERE {anders}"
    ).rowcount
    op.execute(f"ALTER TABLE {tabel} ALTER COLUMN niveau DROP DEFAULT")
    op.execute(
        f"ALTER TABLE {tabel} ALTER COLUMN niveau TYPE smallint USING "
        f"(CASE WHEN btrim(niveau) IN {CIJFERS} THEN btrim(niveau)::smallint ELSE 0 END)"
    )
    op.execute(f"ALTER TABLE {tabel} ALTER COLUMN niveau SET DEFAULT 0")
    op.execute(f"ALTER TABLE {tabel} ALTER COLUMN niveau SET NOT NULL")
    op.create_check_constraint("niveau", tabel, "niveau BETWEEN 0 AND 3")
    return omgezet


def upgrade():
    omgezet = {tabel: _omzetten_naar_getal(tabel) for tabel in TABELLEN}
    LOG.info("Niveau als regel in de beschrijving gezet: %s", omgezet)

    op.add_column("activiteit", sa.Column("wp_id", sa.BigInteger(), nullable=True, unique=True))
    op.add_column("activiteit", sa.Column("van_site_weg_op", sa.Date(), nullable=True))
    op.add_column(
        "activiteit",
        sa.Column("wekelijks", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )

    op.create_table(
        "keuze",
        sa.Column("soort", sa.String(12), primary_key=True),
        sa.Column("wp_id", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("naam", sa.String(100), nullable=False),
        sa.CheckConstraint(f"soort IN {SOORTEN}", name="soort"),
    )
    op.create_table(
        "leesverzoek",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column(
            "aangevraagd_op",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.execute(f"GRANT SELECT ({LEZEN}) ON activiteit TO {API}")
    op.execute(f"GRANT INSERT ({TOEVOEGEN}) ON activiteit TO {API}")
    op.execute(f"GRANT UPDATE ({BIJWERKEN}) ON activiteit TO {API}")
    op.execute(f"GRANT INSERT, DELETE ON keuze TO {API}")
    op.execute(f"GRANT SELECT, DELETE ON leesverzoek TO {API}")


def downgrade():
    op.execute(f"REVOKE SELECT, DELETE ON leesverzoek FROM {API}")
    op.execute(f"REVOKE INSERT, DELETE ON keuze FROM {API}")
    op.execute(f"REVOKE UPDATE ({BIJWERKEN}) ON activiteit FROM {API}")
    op.execute(f"REVOKE INSERT ({TOEVOEGEN}) ON activiteit FROM {API}")
    op.execute(f"REVOKE SELECT ({LEZEN}) ON activiteit FROM {API}")

    op.drop_table("leesverzoek")
    op.drop_table("keuze")
    op.drop_column("activiteit", "wekelijks")
    op.drop_column("activiteit", "van_site_weg_op")
    op.drop_column("activiteit", "wp_id")

    for tabel in TABELLEN:
        op.drop_constraint("niveau", tabel, type_="check")
        op.execute(f"ALTER TABLE {tabel} ALTER COLUMN niveau DROP DEFAULT")
        op.execute(f"ALTER TABLE {tabel} ALTER COLUMN niveau TYPE varchar(100) USING niveau::text")
        op.execute(f"ALTER TABLE {tabel} ALTER COLUMN niveau SET DEFAULT ''")
