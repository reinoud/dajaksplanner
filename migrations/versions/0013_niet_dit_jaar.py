"""Dit jaar niet (M3-07, ADR-016, ADR-006): wie, wanneer en waarom een idee voor dit jaar vervalt.

Drie kolommen op `activiteit`: `niet_dit_jaar_op` (tijdstip), `niet_dit_jaar_door` (account, ON DELETE
SET NULL) en `niet_dit_jaar_reden` (hooguit 200 tekens). Wie en reden zijn alleen te vullen als het
tijdstip gevuld is; de opschoning (ADR-006, stap 2) maakt wie en reden leeg en laat het tijdstip staan.

Rechten per rol:
- planner_web heeft sinds 0009 SELECT, INSERT, UPDATE en DELETE op de hele tabel; de nieuwe kolommen
  vallen daaronder.
- planner_taken heeft SELECT en INSERT op de tabel. De taak `ideeen` vult de nieuwe kolommen niet
  (NULL). De opschoning krijgt UPDATE alleen op wie en reden.
- planner_api raakt `activiteit` niet.

Downgrade: de kolommen gaan weg, met de check en de kolomrechten. Een idee dat dit jaar niet staat
is dan weer gewoon een idee; de keuze van de bewerker is weg.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

TAKEN = "planner_taken"


def upgrade():
    op.add_column("activiteit", sa.Column("niet_dit_jaar_op", sa.DateTime(timezone=True)))
    op.add_column(
        "activiteit",
        sa.Column(
            "niet_dit_jaar_door",
            sa.Integer(),
            sa.ForeignKey("gebruiker.id", ondelete="SET NULL"),
        ),
    )
    op.add_column("activiteit", sa.Column("niet_dit_jaar_reden", sa.String(200)))
    op.create_check_constraint(
        "niet_dit_jaar",
        "activiteit",
        "niet_dit_jaar_op IS NOT NULL OR "
        "(niet_dit_jaar_door IS NULL AND niet_dit_jaar_reden IS NULL)",
    )
    op.execute(f"GRANT UPDATE (niet_dit_jaar_door, niet_dit_jaar_reden) ON activiteit TO {TAKEN}")


def downgrade():
    op.drop_constraint("niet_dit_jaar", "activiteit")
    op.drop_column("activiteit", "niet_dit_jaar_reden")
    op.drop_column("activiteit", "niet_dit_jaar_door")
    op.drop_column("activiteit", "niet_dit_jaar_op")
