"""De status van concepten (M4-08, #166, ADR-010, ADR-012): twee tijdstippen voor de waarschuwingen.

Wat deze migratie doet:
- `opdracht.geopend_op` (tijdstip, niet leeg): het moment waarop de opdracht open ging, bij aanmaken, bij opnieuw
  openen en bij opnieuw klaarzetten. `aangemaakt_op` blijft het moment van aanmaken; de waarschuwing "open langer dan
  10 minuten" rekent op `geopend_op`, anders zou een heropende opdracht meteen te laat lijken. Bij de upgrade krijgt
  elke rij `geopend_op = aangemaakt_op`.
- `activiteit.concept_sinds` (tijdstip, leeg toegestaan): sinds wanneer de activiteit op concept staat; leeg bij een
  andere status. De waarschuwing "langer dan 30 dagen op concept" rekent erop. Bij de upgrade krijgt een activiteit op
  concept het vroegste `aangemaakt_op` van haar opdrachten (zonder opdrachten blijft het leeg: geen waarschuwing).
  De kolom is `deferred` in het model: alleen de statuspagina en de schrijvende functies lezen hem, dus
  `planner_taken` en `planner_api` krijgen geen eigen recht erop.
- Geen persoonsgegeven.

Rechten: alleen `planner_web` (de rol die de kolommen schrijft) krijgt UPDATE op `opdracht.geopend_op`. INSERT is niet
nodig: bij het aanmaken geldt de standaardwaarde `now()`. Lezen: `planner_web` en `planner_api` hebben het tabelrecht
SELECT op `opdracht`. Op `activiteit` heeft `planner_web` de hele tabel (0009), dus een eigen recht voor
`concept_sinds` is overbodig; `planner_api` heeft er alleen kolomrechten op en krijgt er geen, en `planner_taken` mist
het kolomrecht SELECT sinds 0019 (de ORM leest de uitgestelde kolom niet). Via het tabelrecht INSERT (0009) mag
`planner_taken` wel een waarde zetten bij een nieuw idee; de code zet NULL.

Downgrade: beide kolommen en hun rechten verdwijnen.

Revision ID: 0021
Revises: 0020
"""

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None

WEB = "planner_web"


def upgrade():
    op.add_column("opdracht", sa.Column("geopend_op", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE opdracht SET geopend_op = aangemaakt_op")
    op.alter_column("opdracht", "geopend_op", nullable=False, server_default=sa.func.now())

    op.add_column(
        "activiteit", sa.Column("concept_sinds", sa.DateTime(timezone=True), nullable=True)
    )
    op.execute(
        "UPDATE activiteit a SET concept_sinds = "
        "(SELECT min(o.aangemaakt_op) FROM opdracht o WHERE o.activiteit_id = a.id) "
        "WHERE a.status = 'concept'"
    )

    op.execute(f"GRANT UPDATE (geopend_op) ON opdracht TO {WEB}")


def downgrade():
    op.execute(f"REVOKE UPDATE (geopend_op) ON opdracht FROM {WEB}")
    op.drop_column("activiteit", "concept_sinds")
    op.drop_column("opdracht", "geopend_op")
