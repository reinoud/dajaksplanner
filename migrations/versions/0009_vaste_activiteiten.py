"""Vaste activiteiten, hun datums en de activiteiten (ideeën) die de taak `ideeen` maakt.

planner_web leest en wijzigt de drie tabellen volledig: een bewerker beheert vaste activiteiten en
rekent bij het opslaan de ideeën opnieuw uit. planner_taken leest `vaste_activiteit` en
`vaste_activiteit_datum` en voegt ideeën toe aan `activiteit` (INSERT; SELECT voor de unieke sleutel
en RETURNING). `vakantie` kan planner_taken al lezen sinds 0008. Geen persoonsgegevens, dus de
opschoning (ADR-006) raakt de tabellen niet.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

WEB = "planner_web"
TAKEN = "planner_taken"
SOORTEN = (
    "'open_dag', 'cursus_beginners', 'cursus_gevorderden', 'training', 'techniektraining', "
    "'thema_avond', 'overig'"
)


def _id():
    return sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True)


def upgrade():
    op.create_table(
        "vaste_activiteit",
        _id(),
        sa.Column("naam", sa.String(100), nullable=False),
        sa.Column("commissie", sa.String(100), nullable=False),
        sa.Column("soort", sa.String(30), nullable=False),
        sa.Column("vorm", sa.String(10), nullable=False),
        sa.Column("dagen", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("begin", sa.Time()),
        sa.Column("eind", sa.Time()),
        sa.Column("beschrijving", sa.String(2000), server_default="", nullable=False),
        sa.Column("niveau", sa.String(100), server_default="", nullable=False),
        sa.Column("overslaan", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("variant", sa.String(10)),
        sa.Column("maand", sa.SmallInteger()),
        sa.Column("weekdag", sa.SmallInteger()),
        sa.Column("n", sa.SmallInteger()),
        sa.Column("aantal", sa.SmallInteger()),
        sa.Column("stap", sa.SmallInteger()),
        sa.Column(
            "basis_id", sa.Integer(), sa.ForeignKey("vaste_activiteit.id", ondelete="RESTRICT")
        ),
        sa.Column("verschil", sa.SmallInteger()),
        sa.CheckConstraint(f"soort IN ({SOORTEN})", name="soort"),
        sa.CheckConstraint("vorm IN ('maanddag', 'relatief', 'reeks', 'datum')", name="vorm"),
        sa.CheckConstraint("dagen >= 1", name="dagen"),
        sa.CheckConstraint("(begin IS NULL) = (eind IS NULL)", name="tijden"),
        sa.CheckConstraint(
            "variant IS NULL OR variant IN ('zaterdag', 'woensdag')", name="variant"
        ),
        sa.CheckConstraint("maand BETWEEN 1 AND 12", name="maand"),
        sa.CheckConstraint("weekdag BETWEEN 0 AND 6", name="weekdag"),
        sa.CheckConstraint("n IN (1, 2, 3, 4, -1)", name="n"),
        sa.CheckConstraint("aantal >= 1 AND stap >= 1", name="reeks"),
        sa.CheckConstraint("basis_id IS NULL OR basis_id <> id", name="basis"),
        sa.CheckConstraint(
            "CASE vorm WHEN 'maanddag' THEN maand IS NOT NULL AND weekdag IS NOT NULL "
            "AND n IS NOT NULL WHEN 'reeks' THEN maand IS NOT NULL AND weekdag IS NOT NULL "
            "AND n IS NOT NULL AND aantal IS NOT NULL AND stap IS NOT NULL "
            "WHEN 'relatief' THEN basis_id IS NOT NULL AND verschil IS NOT NULL ELSE true END",
            name="parameters",
        ),
        sa.CheckConstraint(
            "soort NOT IN ('cursus_beginners', 'cursus_gevorderden', 'training') "
            "OR variant IS NOT NULL",
            name="les_variant",
        ),
    )
    op.create_table(
        "vaste_activiteit_datum",
        _id(),
        sa.Column(
            "vaste_activiteit_id",
            sa.Integer(),
            sa.ForeignKey("vaste_activiteit.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("jaar", sa.SmallInteger(), nullable=False),
        sa.Column("datum", sa.Date(), nullable=False),
        sa.UniqueConstraint("vaste_activiteit_id", "jaar", name="uq_vaste_activiteit_datum_jaar"),
        sa.CheckConstraint("jaar = EXTRACT(YEAR FROM datum)", name="jaar"),
    )
    op.create_table(
        "activiteit",
        _id(),
        sa.Column(
            "vaste_activiteit_id",
            sa.Integer(),
            sa.ForeignKey("vaste_activiteit.id", ondelete="SET NULL"),
        ),
        sa.Column("jaar", sa.SmallInteger(), nullable=False),
        sa.Column("volgnummer", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("status", sa.String(10), server_default="idee", nullable=False),
        sa.Column("naam", sa.String(100), nullable=False),
        sa.Column("commissie", sa.String(100), nullable=False),
        sa.Column("soort", sa.String(30), nullable=False),
        sa.Column("datum", sa.Date(), nullable=False),
        sa.Column("einddatum", sa.Date(), nullable=False),
        sa.Column("begin", sa.Time()),
        sa.Column("eind", sa.Time()),
        sa.Column("variant", sa.String(10)),
        sa.Column("beschrijving", sa.String(2000), server_default="", nullable=False),
        sa.Column("niveau", sa.String(100), server_default="", nullable=False),
        sa.Column("eigen_datum", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.UniqueConstraint(
            "vaste_activiteit_id", "jaar", "volgnummer", name="uq_activiteit_sleutel"
        ),
        sa.CheckConstraint("status IN ('idee', 'klaar', 'concept', 'op_de_site')", name="status"),
        sa.CheckConstraint("einddatum >= datum", name="periode"),
        sa.CheckConstraint("volgnummer >= 1", name="volgnummer"),
        sa.CheckConstraint("(begin IS NULL) = (eind IS NULL)", name="tijden"),
    )
    op.create_index("ix_activiteit_datum", "activiteit", ["datum"])

    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON vaste_activiteit, vaste_activiteit_datum, "
        f"activiteit TO {WEB}"
    )
    op.execute(f"GRANT SELECT ON vaste_activiteit, vaste_activiteit_datum TO {TAKEN}")
    op.execute(f"GRANT SELECT, INSERT ON activiteit TO {TAKEN}")


def downgrade():
    # Het verwijderen van een tabel neemt de rechten erop mee.
    op.drop_table("activiteit")
    op.drop_table("vaste_activiteit_datum")
    op.drop_table("vaste_activiteit")
