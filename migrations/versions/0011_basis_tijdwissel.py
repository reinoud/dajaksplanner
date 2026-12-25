"""Een `relatief` kan ook rekenen vanaf het begin van de zomertijd of de wintertijd (ADR-016, #72).

`vaste_activiteit.basis_wissel` is `zomertijd` of `wintertijd`. De check `parameters` eist bij de vorm
`relatief` precies één basis: `basis_id` of `basis_wissel`. De rechten van planner_web (SELECT, INSERT,
UPDATE, DELETE) en planner_taken (SELECT) uit 0009 gelden voor de hele tabel en dus ook voor de nieuwe
kolom; er zijn geen kolomrechten.

Downgrade: een rij met een tijdwissel als basis heeft geen basis_id en past niet in de oude check; die
rijen worden eerst verwijderd, samen met elke `relatief` die (via andere) vanaf zo'n rij rekent; hun
ideeën blijven als losse activiteit, zonder koppeling.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

CASE = (
    "CASE vorm WHEN 'maanddag' THEN maand IS NOT NULL AND weekdag IS NOT NULL "
    "AND n IS NOT NULL WHEN 'reeks' THEN maand IS NOT NULL AND weekdag IS NOT NULL "
    "AND n IS NOT NULL AND aantal IS NOT NULL AND stap IS NOT NULL "
    "WHEN 'relatief' THEN {relatief} AND verschil IS NOT NULL ELSE true END"
)


def upgrade():
    op.add_column("vaste_activiteit", sa.Column("basis_wissel", sa.String(10)))
    op.create_check_constraint(
        "basis_wissel", "vaste_activiteit", "basis_wissel IN ('zomertijd', 'wintertijd')"
    )
    op.drop_constraint("parameters", "vaste_activiteit")
    op.create_check_constraint(
        "parameters",
        "vaste_activiteit",
        CASE.format(relatief="(basis_id IS NULL) <> (basis_wissel IS NULL)"),
    )


def downgrade():
    op.drop_constraint("parameters", "vaste_activiteit")
    op.execute(
        "WITH RECURSIVE weg(id) AS (SELECT id FROM vaste_activiteit WHERE basis_wissel IS NOT NULL "
        "UNION SELECT v.id FROM vaste_activiteit v JOIN weg ON v.basis_id = weg.id) "
        "DELETE FROM vaste_activiteit WHERE id IN (SELECT id FROM weg)"
    )
    op.create_check_constraint(
        "parameters", "vaste_activiteit", CASE.format(relatief="basis_id IS NOT NULL")
    )
    op.drop_constraint("basis_wissel", "vaste_activiteit")
    op.drop_column("vaste_activiteit", "basis_wissel")
