"""Rechten van planner_api voor de import van evenementen (M3-05, ADR-017).

Alleen wat `PUT /api/v1/bronnen/evenementen` doet, per kolom, zoals 0015 bij `vakantie`:
- `evenement`: lezen (de bestaande rij van een sleutel, en `RETURNING`), toevoegen met `herkomst` en
  `bron_sleutel`, en alleen `naam`, `van` en `tot` bijwerken. `zeker` krijgt bij een nieuwe rij de
  standaardwaarde `true` en raakt de API niet. `herkomst` en `bron_sleutel` bijwerken mag de API niet; dat een
  rij met herkomst `aangepast` of `verwijderd` buiten de import blijft, regelt het `WHERE` in
  `app/api/bronnen.py`. Verwijderen mag ze niet, en `id` leest ze niet.
- `taakrun`: de rechten van 0015 zijn genoeg.

Downgrade: precies deze rechten gaan terug; die van 0015 blijven.

Revision ID: 0016
Revises: 0015
"""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

API = "planner_api"


def upgrade():
    op.execute(f"GRANT SELECT (naam, van, tot, herkomst, bron_sleutel) ON evenement TO {API}")
    op.execute(f"GRANT INSERT (naam, van, tot, herkomst, bron_sleutel) ON evenement TO {API}")
    op.execute(f"GRANT UPDATE (naam, van, tot) ON evenement TO {API}")


def downgrade():
    op.execute(f"REVOKE UPDATE (naam, van, tot) ON evenement FROM {API}")
    op.execute(f"REVOKE INSERT (naam, van, tot, herkomst, bron_sleutel) ON evenement FROM {API}")
    op.execute(f"REVOKE SELECT (naam, van, tot, herkomst, bron_sleutel) ON evenement FROM {API}")
