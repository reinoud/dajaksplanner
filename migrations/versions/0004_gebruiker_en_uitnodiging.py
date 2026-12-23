"""Tabellen gebruiker en uitnodiging, met de rechten van planner_web (ADR-001, ADR-015).

planner_web leest, voegt toe en wijzigt accounts en beheert de uitnodigingen; de CLI draait onder
dezelfde rol. Verwijderen van een account komt met M1-05. planner_taken krijgt niets op accounts
(ADR-007).

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

WEB = "planner_web"


def upgrade():
    op.create_table(
        "gebruiker",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("naam", sa.String(100), nullable=False),
        sa.Column("rol", sa.String(10), nullable=False),
        sa.Column("wachtwoordhash", sa.String(200)),
        sa.Column("totp_geheim", sa.LargeBinary()),
        sa.Column("laatste_totp_stap", sa.BigInteger()),
        sa.Column("mislukte_pogingen", sa.Integer(), server_default="0", nullable=False),
        sa.Column("geblokkeerd_tot", sa.DateTime(timezone=True)),
        sa.Column("sessieversie", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint("rol IN ('beheerder', 'bewerker', 'kijker')", name="rol"),
    )
    op.create_index("ux_gebruiker_naam", "gebruiker", [sa.text("lower(naam)")], unique=True)
    op.create_table(
        "uitnodiging",
        sa.Column(
            "gebruiker_id",
            sa.Integer(),
            sa.ForeignKey("gebruiker.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("code_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("verloopt_op", sa.DateTime(timezone=True), nullable=False),
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON gebruiker TO {WEB}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON uitnodiging TO {WEB}")


def downgrade():
    # Het verwijderen van een tabel neemt de rechten erop mee.
    op.drop_table("uitnodiging")
    op.drop_table("gebruiker")
