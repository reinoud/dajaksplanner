"""De rol van het account bij het schrijven van een logregel (ADR-006).

`logregel.actor_rol` is leeg voor een token, taak of cli en voor regels van voor deze migratie. Het
planningslog gebruikt de kolom voor het filter "Vaste gegevens door bewerkers". De rechten van
planner_web (SELECT, INSERT) en planner_taken gelden voor de hele tabel en dus ook voor de nieuwe kolom.

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("logregel", sa.Column("actor_rol", sa.String(10)))
    op.create_check_constraint(
        "actor_rol", "logregel", "actor_rol IN ('beheerder', 'bewerker', 'kijker')"
    )


def downgrade():
    op.drop_constraint("actor_rol", "logregel")
    op.drop_column("logregel", "actor_rol")
