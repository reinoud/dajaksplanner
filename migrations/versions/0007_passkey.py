"""Passkeys per account (ADR-001).

planner_web mag passkeys lezen, toevoegen en verwijderen, en alleen `teller` en `laatst_gebruikt_op`
bijwerken bij een inlog. planner_taken krijgt niets (ADR-007). Een passkey is accountgegeven en gaat
mee met het account (ON DELETE CASCADE); de opschoning (ADR-006) raakt de tabel niet.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

WEB = "planner_web"


def upgrade():
    op.create_table(
        "passkey",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column(
            "gebruiker_id",
            sa.Integer(),
            sa.ForeignKey("gebruiker.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("credential_id", sa.LargeBinary(), nullable=False, unique=True),
        sa.Column("publieke_sleutel", sa.LargeBinary(), nullable=False),
        sa.Column("teller", sa.BigInteger(), nullable=False),
        sa.Column("naam", sa.String(100), nullable=False),
        sa.Column(
            "aangemaakt_op",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("laatst_gebruikt_op", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_passkey_gebruiker_id", "passkey", ["gebruiker_id"])
    op.execute(f"GRANT SELECT, INSERT, DELETE ON passkey TO {WEB}")
    op.execute(f"GRANT UPDATE (teller, laatst_gebruikt_op) ON passkey TO {WEB}")


def downgrade():
    # Het verwijderen van de tabel neemt de rechten erop mee.
    op.drop_table("passkey")
