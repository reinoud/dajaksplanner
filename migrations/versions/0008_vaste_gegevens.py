"""Vakanties, evenementen, feestdagen en wekelijkse tochten, met de rechten van web en taken.

planner_web beheert wekelijkse tochten volledig, en vakanties en evenementen zonder `bron_sleutel`. Bij een feestdag mag het
alleen naam, datum en herkomst bijwerken: een rij wordt nooit verwijderd (herkomst `verwijderd`) en
de sleutel (jaar, soort) staat vast. Ook bij vakantie en evenement blijft `bron_sleutel` buiten bereik
van web; alleen de import van milestone 3 zet hem. planner_taken leest de vaste gegevens en voegt
feestdagen toe (ADR-007). Geen persoonsgegevens, dus de opschoning (ADR-006) raakt de tabellen niet.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

WEB = "planner_web"
TAKEN = "planner_taken"
HERKOMST = "herkomst IN ('hand', 'import', 'aangepast', 'verwijderd')"


def _id():
    return sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True)


def _periode():
    return [
        sa.Column("naam", sa.String(100), nullable=False),
        sa.Column("van", sa.Date(), nullable=False),
        sa.Column("tot", sa.Date(), nullable=False),
    ]


def _herkomst():
    return [
        sa.Column("herkomst", sa.String(10), server_default="hand", nullable=False),
        sa.Column("bron_sleutel", sa.String(200), unique=True),
        sa.CheckConstraint("van <= tot", name="periode"),
        sa.CheckConstraint(HERKOMST, name="herkomst"),
        sa.CheckConstraint("(herkomst = 'hand') = (bron_sleutel IS NULL)", name="sleutel"),
    ]


def upgrade():
    op.create_table("vakantie", _id(), *_periode(), *_herkomst())
    op.create_index("ix_vakantie_tot", "vakantie", ["tot"])
    op.create_table(
        "evenement",
        _id(),
        *_periode(),
        sa.Column("zeker", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *_herkomst(),
    )
    op.create_index("ix_evenement_tot", "evenement", ["tot"])
    op.create_table(
        "feestdag",
        _id(),
        sa.Column("jaar", sa.Integer(), nullable=False),
        sa.Column("soort", sa.String(50), nullable=False),
        sa.Column("naam", sa.String(100), nullable=False),
        sa.Column("datum", sa.Date(), nullable=False),
        sa.Column("herkomst", sa.String(10), server_default="berekend", nullable=False),
        sa.UniqueConstraint("jaar", "soort", name="uq_feestdag_jaar_soort"),
        sa.CheckConstraint("herkomst IN ('berekend', 'aangepast', 'verwijderd')", name="herkomst"),
    )
    op.create_index("ix_feestdag_datum", "feestdag", ["datum"])
    op.create_table(
        "wekelijkse_tocht",
        _id(),
        sa.Column("naam", sa.String(100), nullable=False),
        sa.Column("weekdag", sa.SmallInteger(), nullable=False),
        sa.Column("begin", sa.Time(), nullable=False),
        sa.Column("eind", sa.Time(), nullable=False),
        sa.Column("periode", sa.String(10), nullable=False),
        sa.CheckConstraint("weekdag BETWEEN 0 AND 6", name="weekdag"),
        sa.CheckConstraint("begin < eind", name="tijden"),
        sa.CheckConstraint("periode IN ('hele_jaar', 'zomertijd')", name="periode"),
    )

    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON wekelijkse_tocht TO {WEB}")
    op.execute(f"GRANT SELECT, DELETE ON vakantie, evenement TO {WEB}")
    # INSERT per kolom: zonder bron_sleutel dwingt de check `sleutel` herkomst `hand` af.
    op.execute(f"GRANT INSERT (naam, van, tot, herkomst) ON vakantie TO {WEB}")
    op.execute(f"GRANT INSERT (naam, van, tot, zeker, herkomst) ON evenement TO {WEB}")
    op.execute(f"GRANT UPDATE (naam, van, tot, herkomst) ON vakantie TO {WEB}")
    op.execute(f"GRANT UPDATE (naam, van, tot, zeker, herkomst) ON evenement TO {WEB}")
    op.execute(f"GRANT SELECT ON feestdag TO {WEB}")
    op.execute(f"GRANT UPDATE (naam, datum, herkomst) ON feestdag TO {WEB}")
    op.execute(f"GRANT SELECT ON vakantie, evenement, feestdag, wekelijkse_tocht TO {TAKEN}")
    op.execute(f"GRANT INSERT ON feestdag TO {TAKEN}")


def downgrade():
    # Het verwijderen van een tabel neemt de rechten erop mee.
    op.drop_table("wekelijkse_tocht")
    op.drop_table("feestdag")
    op.drop_table("evenement")
    op.drop_table("vakantie")
