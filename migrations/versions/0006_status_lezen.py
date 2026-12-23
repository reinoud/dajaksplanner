"""planner_web mag taakrun lezen, voor de statuspagina (ADR-010).

De statuspagina toont de hartslag en de laatste opschoning uit taakrun. Schrijven blijft aan de worker.

Revision ID: 0006
Revises: 0005
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

WEB = "planner_web"


def upgrade():
    op.execute(f"GRANT SELECT ON taakrun TO {WEB}")


def downgrade():
    op.execute(f"REVOKE SELECT ON taakrun FROM {WEB}")
