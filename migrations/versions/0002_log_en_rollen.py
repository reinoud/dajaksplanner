"""Tabellen logregel en taakrun, met de rechten van planner_web en planner_taken.

De rollen zelf maakt docker/db-init.sh (ADR-009); de rechten staan hier (ADR-006, ADR-007).
planner_web mag het log alleen lezen en aanvullen, planner_taken mag het ook opschonen. De
identiteitskolommen vragen geen aparte rechten op een reeks. Rechten op tabellen die nog niet
bestaan komen met de migratie van die tabel.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

WEB = "planner_web"
TAKEN = "planner_taken"


def upgrade():
    op.create_table(
        "logregel",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column(
            "tijdstip", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("actor_soort", sa.String(10), nullable=False),
        sa.Column("actor_id", sa.Integer()),
        sa.Column("actor_naam", sa.String(100), nullable=False),
        sa.Column("actie", sa.String(50), nullable=False),
        sa.Column("verwijzingen", ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("gegevens", JSONB(), server_default="{}", nullable=False),
        sa.CheckConstraint(
            "actor_soort IN ('account', 'token', 'taak', 'cli')", name="actor_soort"
        ),
    )
    op.create_index("ix_logregel_tijdstip", "logregel", ["tijdstip"])
    op.create_table(
        "taakrun",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("taak", sa.String(50), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column(
            "gestart_op", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("beeindigd_op", sa.DateTime(timezone=True)),
        sa.Column("aantallen", JSONB(), server_default="{}", nullable=False),
        sa.Column("foutmelding", sa.String(200)),
        sa.CheckConstraint("status IN ('bezig', 'geslaagd', 'mislukt')", name="status"),
    )
    op.create_index("ix_taakrun_gestart_op", "taakrun", ["gestart_op"])

    op.execute(f"GRANT USAGE ON SCHEMA public TO {WEB}, {TAKEN}")
    op.execute(f"GRANT SELECT, INSERT ON logregel TO {WEB}")
    # /health/ready leest de migratieversie.
    op.execute(f"GRANT SELECT ON alembic_version TO {WEB}")
    op.execute(f"GRANT SELECT, INSERT, DELETE ON logregel, taakrun TO {TAKEN}")


def downgrade():
    op.execute(f"REVOKE SELECT ON alembic_version FROM {WEB}")
    # Het verwijderen van een tabel neemt de rechten erop mee.
    op.drop_table("taakrun")
    op.drop_table("logregel")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {WEB}, {TAKEN}")
