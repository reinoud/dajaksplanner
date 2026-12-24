"""Accountbeheer: kolom `actief` en het recht om een account te verwijderen (ADR-001, ADR-015).

planner_web mag nu ook een account verwijderen (hard, besluit van de stakeholder: open vraag 7 van
de backlog). planner_taken krijgt niets op accounts (ADR-007). De downgrade trekt het recht in.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

WEB = "planner_web"


def upgrade():
    op.add_column(
        "gebruiker",
        sa.Column("actief", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.execute(f"GRANT DELETE ON gebruiker TO {WEB}")


def downgrade():
    op.execute(f"REVOKE DELETE ON gebruiker FROM {WEB}")
    op.drop_column("gebruiker", "actief")
