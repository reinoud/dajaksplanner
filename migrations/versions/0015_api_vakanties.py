"""Rechten van planner_api voor de import van vakanties (M3-03, ADR-017).

Alleen wat `PUT /api/v1/bronnen/vakanties` en `POST /api/v1/bronnen/<bron>/lezen-mislukt` doen, per kolom:
- `vakantie`: lezen (de bestaande rij van een sleutel, en `RETURNING`), toevoegen met `herkomst` en
  `bron_sleutel`, en alleen `naam`, `van` en `tot` bijwerken. `herkomst` en `bron_sleutel` bijwerken mag de
  API niet. Dat beschermt alleen die twee kolommen; dat een rij met herkomst `aangepast` of `verwijderd`
  buiten de import blijft, regelt het `WHERE` in `app/api/bronnen.py`. Verwijderen mag ze niet, en `id`
  leest ze niet.
- `taakrun`: een run toevoegen (zonder `bijgewerkt_op`) en `id` lezen voor het `RETURNING` van de INSERT.
  Lezen van de rest, bijwerken en verwijderen mag ze niet.
`evenement` volgt met M3-05, `activiteit` en keuzelijsten met milestone 4.

Downgrade: precies deze rechten gaan terug; die van 0014 blijven.

Revision ID: 0015
Revises: 0014
"""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

API = "planner_api"


def upgrade():
    op.execute(f"GRANT SELECT (naam, van, tot, herkomst, bron_sleutel) ON vakantie TO {API}")
    op.execute(f"GRANT INSERT (naam, van, tot, herkomst, bron_sleutel) ON vakantie TO {API}")
    op.execute(f"GRANT UPDATE (naam, van, tot) ON vakantie TO {API}")
    op.execute(
        f"GRANT INSERT (taak, status, gestart_op, beeindigd_op, aantallen, foutmelding) "
        f"ON taakrun TO {API}"
    )
    op.execute(f"GRANT SELECT (id) ON taakrun TO {API}")


def downgrade():
    op.execute(f"REVOKE SELECT (id) ON taakrun FROM {API}")
    op.execute(
        f"REVOKE INSERT (taak, status, gestart_op, beeindigd_op, aantallen, foutmelding) "
        f"ON taakrun FROM {API}"
    )
    op.execute(f"REVOKE UPDATE (naam, van, tot) ON vakantie FROM {API}")
    op.execute(f"REVOKE INSERT (naam, van, tot, herkomst, bron_sleutel) ON vakantie FROM {API}")
    op.execute(f"REVOKE SELECT (naam, van, tot, herkomst, bron_sleutel) ON vakantie FROM {API}")
