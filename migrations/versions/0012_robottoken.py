"""Robottokens voor de integratiecontainers (ADR-005, M3-01).

De tabel bewaart de prefix en de SHA-256 van het token, nooit de waarde. Rechten:
- planner_web leest alles en mag alleen `ingetrokken_op` wijzigen (kolomrecht, ADR-015: intrekken op
  /tokens). INSERT staat toe dat `flask token robot` in de container `web` een token maakt (ADR-005);
  geen route van web voegt iets toe. Geen DELETE.
- planner_taken krijgt niets: de opschoning (ADR-006) raakt geen tokens. De rol van de API
  (`planner_api`, laatst gebruikt bijwerken) volgt met M3-02.

Downgrade: de tabel gaat weg, en met haar de rechten en alle tokens.

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, CIDR

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

WEB = "planner_web"


def upgrade():
    op.create_table(
        "robottoken",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("naam", sa.String(100), nullable=False),
        sa.Column("prefix", sa.String(8), nullable=False, unique=True),
        sa.Column("tokenhash", sa.String(64), nullable=False),
        sa.Column("rechten", ARRAY(sa.Text()), nullable=False),
        sa.Column("whitelist", ARRAY(CIDR()), nullable=False),
        sa.Column(
            "aangemaakt_op",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("verloopt_op", sa.DateTime(timezone=True), nullable=False),
        sa.Column("laatst_gebruikt_op", sa.DateTime(timezone=True)),
        sa.Column("ingetrokken_op", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "cardinality(rechten) >= 1 AND cardinality(whitelist) >= 1", name="niet_leeg"
        ),
        sa.CheckConstraint("verloopt_op > aangemaakt_op", name="geldigheid"),
    )
    op.create_index("ux_robottoken_naam", "robottoken", [sa.text("lower(naam)")], unique=True)
    op.execute(f"GRANT SELECT, INSERT ON robottoken TO {WEB}")
    op.execute(f"GRANT UPDATE (ingetrokken_op) ON robottoken TO {WEB}")


def downgrade():
    op.drop_table("robottoken")  # de rechten gaan mee
