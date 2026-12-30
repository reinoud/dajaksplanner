"""Keuzes voor WordPress bij een activiteit (M4-04, #162, #48, ADR-012, ADR-016, ADR-006).

Wat deze migratie doet:
- `vaste_activiteit` en `activiteit` krijgen `categorieen` en `tags` (lijsten van `wp_id`, standaard leeg),
  `locatie` en `organisator` (elk één `wp_id` of leeg). Geen verwijzende sleutel naar `keuze`: elke lezing
  van de site vervangt die tabel.
- `planner_taken` verliest het leesrecht op `activiteit.organisator` (#48). Het tabelrecht SELECT wordt een
  kolomrecht op alle andere kolommen. De rol houdt het tabelrecht INSERT (een nieuw idee neemt de organisator
  van de vaste activiteit over) en krijgt UPDATE op alleen deze kolom (de opschoning maakt hem leeg, ADR-006,
  zonder hem te lezen). `ON CONFLICT` en `RETURNING` van de taak gebruiken alleen `id` en de sleutelkolommen.
- `planner_web` mag `keuze` lezen (de keuzelijsten van het formulier); de rechten op de twee tabellen gelden
  voor de hele tabel en dekken de nieuwe kolommen.
- `planner_api` leest, voegt toe en werkt bij de vier kolommen van `activiteit` (de lezing bewaart ze). Op
  `vaste_activiteit` heeft ze niets.

Downgrade: de kolommen verdwijnen en `planner_taken` krijgt het tabelrecht SELECT terug, zoals na 0018.

Revision ID: 0019
Revises: 0018
"""

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

WEB, TAKEN, API = "planner_web", "planner_taken", "planner_api"
KEUZES = "categorieen, tags, locatie, organisator"
# Alle kolommen van `activiteit` na 0018 en de nieuwe, behalve `organisator`.
TAKEN_LEZEN = (
    "id, vaste_activiteit_id, jaar, volgnummer, status, naam, commissie, soort, datum, einddatum, begin, "
    "eind, variant, beschrijving, niveau, eigen_datum, niet_dit_jaar_op, niet_dit_jaar_door, "
    "niet_dit_jaar_reden, wp_id, van_site_weg_op, wekelijks, categorieen, tags, locatie"
)


def upgrade():
    for tabel in ("vaste_activiteit", "activiteit"):
        op.execute(
            f"ALTER TABLE {tabel} ADD COLUMN categorieen bigint[] NOT NULL DEFAULT '{{}}', "
            "ADD COLUMN tags bigint[] NOT NULL DEFAULT '{}', "
            "ADD COLUMN locatie bigint, ADD COLUMN organisator bigint"
        )
    op.execute(f"REVOKE SELECT ON activiteit FROM {TAKEN}")
    op.execute(f"GRANT SELECT ({TAKEN_LEZEN}) ON activiteit TO {TAKEN}")
    op.execute(f"GRANT UPDATE (organisator) ON activiteit TO {TAKEN}")
    op.execute(f"GRANT SELECT ON keuze TO {WEB}")
    for recht in ("SELECT", "INSERT", "UPDATE"):
        op.execute(f"GRANT {recht} ({KEUZES}) ON activiteit TO {API}")


def downgrade():
    for recht in ("UPDATE", "INSERT", "SELECT"):
        op.execute(f"REVOKE {recht} ({KEUZES}) ON activiteit FROM {API}")
    op.execute(f"REVOKE SELECT ON keuze FROM {WEB}")
    op.execute(f"REVOKE UPDATE (organisator) ON activiteit FROM {TAKEN}")
    op.execute(f"REVOKE SELECT ({TAKEN_LEZEN}) ON activiteit FROM {TAKEN}")
    for tabel in ("activiteit", "vaste_activiteit"):
        op.execute(
            f"ALTER TABLE {tabel} DROP COLUMN categorieen, DROP COLUMN tags, "
            "DROP COLUMN locatie, DROP COLUMN organisator"
        )
    op.execute(f"GRANT SELECT ON activiteit TO {TAKEN}")
