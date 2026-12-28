"""Rechten van planner_api, de databaserol van de container `api` (ADR-005, ADR-009, ADR-013).

De rol zelf maakt `docker/db-init.sh` (een migratie mag geen rol maken: `planner` heeft geen CREATEROLE).
Ontbreekt ze, dan stopt deze migratie met een duidelijke melding. Alleen wat M3-02 gebruikt:
- `robottoken`: lezen (de controle per aanroep) en alleen `laatst_gebruikt_op` bijwerken (kolomrecht).
- `logregel`: toevoegen voor `api.geweigerd`. SELECT alleen op `id` en `tijdstip`, voor het RETURNING
  van de INSERT; de API leest het log niet.
- `alembic_version`: lezen, voor /health/ready.
Afwijking van de issuetekst en van ADR-012: rechten op `vakantie` en `evenement` komen met de migraties van
M3-03 en M3-05, op `activiteit` en keuzelijsten met milestone 4. Een recht dat nog niemand gebruikt is
ongetoetst.

Downgrade: alle rechten van de rol worden ingetrokken. De rol blijft bestaan; `db-init.sh` beheert haar.

Revision ID: 0014
Revises: 0013
"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

API = "planner_api"


def upgrade():
    bestaat = op.get_bind().exec_driver_sql(f"SELECT 1 FROM pg_roles WHERE rolname = '{API}'")
    if bestaat.scalar() is None:
        raise RuntimeError(
            f"De databaserol {API} bestaat niet. Draai eerst docker/db-init.sh met DB_API_WACHTWOORD "
            "(documentatie/beheer/bijwerken.md)."
        )
    op.execute(f"GRANT USAGE ON SCHEMA public TO {API}")
    op.execute(f"GRANT SELECT ON robottoken TO {API}")
    op.execute(f"GRANT UPDATE (laatst_gebruikt_op) ON robottoken TO {API}")
    op.execute(f"GRANT INSERT ON logregel TO {API}")
    op.execute(f"GRANT SELECT (id, tijdstip) ON logregel TO {API}")
    op.execute(f"GRANT SELECT ON alembic_version TO {API}")


def downgrade():
    op.execute(f"REVOKE SELECT ON alembic_version FROM {API}")
    op.execute(f"REVOKE SELECT (id, tijdstip) ON logregel FROM {API}")
    op.execute(f"REVOKE INSERT ON logregel FROM {API}")
    op.execute(f"REVOKE UPDATE (laatst_gebruikt_op) ON robottoken FROM {API}")
    op.execute(f"REVOKE SELECT ON robottoken FROM {API}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {API}")
