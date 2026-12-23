"""Hartslag in taakrun, de tabel gebruikte_challenge en de rechten van planner_taken erop.

De worker werkt een run bij van bezig naar geslaagd of mislukt en houdt zijn hartslag bij als één
rij in taakrun (ADR-007). Daarvoor krijgt planner_taken UPDATE, alleen op de kolommen die een run
verandert. De tabel gebruikte_challenge hoort bij het inloggen (ADR-001): web voegt toe en leest,
de opschoning verwijdert (ADR-006).

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

WEB = "planner_web"
TAKEN = "planner_taken"


def upgrade():
    op.add_column("taakrun", sa.Column("bijgewerkt_op", sa.DateTime(timezone=True)))
    # Hooguit één hartslagrij; de worker werkt die bij met INSERT ... ON CONFLICT.
    op.create_index(
        "uq_taakrun_hartslag",
        "taakrun",
        ["taak"],
        unique=True,
        postgresql_where=sa.text("taak = 'hartslag'"),
    )
    op.create_table(
        "gebruikte_challenge",
        # SHA-256 van de challenge: een tweede gebruik breekt op de sleutel.
        sa.Column("challenge", sa.LargeBinary(32), primary_key=True),
        sa.Column(
            "gebruikt_op", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_gebruikte_challenge_gebruikt_op", "gebruikte_challenge", ["gebruikt_op"])

    op.execute(
        f"GRANT UPDATE (status, beeindigd_op, aantallen, foutmelding, bijgewerkt_op) "
        f"ON taakrun TO {TAKEN}"
    )
    op.execute(f"GRANT SELECT, INSERT ON gebruikte_challenge TO {WEB}")
    op.execute(f"GRANT SELECT, DELETE ON gebruikte_challenge TO {TAKEN}")


def downgrade():
    # Het verwijderen van een tabel neemt de rechten mee; de kolomrechten op taakrun niet.
    op.execute(f"REVOKE UPDATE ON taakrun FROM {TAKEN}")
    op.drop_table("gebruikte_challenge")
    op.execute("DELETE FROM taakrun WHERE taak = 'hartslag'")
    op.drop_index("uq_taakrun_hartslag", table_name="taakrun")
    op.drop_column("taakrun", "bijgewerkt_op")
