"""Opdrachten voor concepten in WordPress (M4-06, #164, ADR-012, ADR-016).

Wat deze migratie doet:
- Nieuwe tabel `opdracht`: één rij per activiteit, bij een cursus of training één per les (`les` 1 tot en met 4;
  0 is een activiteit zonder lessen). De sleutel `(activiteit_id, les)` is uniek, dus er komt nooit een tweede
  opdracht voor dezelfde activiteit of les. `kenmerk` (16 tekens `0-9a-f`, uniek) is het vaste kenmerk van het
  concept in WordPress (slug `planner-<kenmerk>`). De opdracht bewaart datum en tijden van haar les; de rest van
  het concept komt uit `activiteit`. `uitkomst` is leeg zolang de opdracht open is; `reden` hoort bij `mislukt`
  en `onzeker`; `wp_id` is het id van het concept (het lezen zet `gepubliceerd` als de site het evenement geeft).
  Geen persoonsgegeven: de organisator staat alleen in `activiteit`.
- `activiteit_id` verwijst met RESTRICT: een activiteit met een opdracht kan niet verdwijnen.

Rechten per rol (alleen kolommen, behalve waar het tabelrecht staat):
- `planner_web`: SELECT op de hele tabel. INSERT alleen `activiteit_id, les, kenmerk, datum, einddatum, begin,
  eind`: web zet nooit een `wp_id`, `uitkomst`, `reden` of `gepubliceerd` bij het maken. UPDATE alleen
  `uitkomst, reden`, om een mislukte of onzekere opdracht opnieuw te openen (beide leeg). PostgreSQL kan niet
  beperken welke waarde web daar zet; de CHECK-regels houden de rij samenhangend. Op `leesverzoek`: SELECT en INSERT
  (de beheerder vraagt een lezing aan).
- `planner_api`: SELECT op de hele tabel en UPDATE op `uitkomst, reden, wp_id, gepubliceerd, datum, einddatum,
  begin, eind` (het resultaat van de container en het lezen). Geen INSERT en geen DELETE: de API maakt geen
  opdrachten. SELECT op `keuze`: `GET /site/concepten` laat een keuze weg die niet meer in de lijst staat.
- `planner_taken`: niets.

Downgrade: de tabel en alle opdrachten verdwijnen (dus ook de kenmerken van concepten die al in WordPress staan:
een activiteit die dan opnieuw wordt gestuurd, krijgt een tweede concept) en de rechten gaan terug. Activiteiten met
status `concept` houden die status.

Revision ID: 0020
Revises: 0019
"""

import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

WEB, API = "planner_web", "planner_api"
UITKOMSTEN = ("gelukt", "mislukt", "onzeker")
REDENEN = ("site_onbereikbaar", "site_geweigerd", "site_onleesbaar")
WEB_INSERT = "activiteit_id, les, kenmerk, datum, einddatum, begin, eind"
API_UPDATE = "uitkomst, reden, wp_id, gepubliceerd, datum, einddatum, begin, eind"


def upgrade():
    op.create_table(
        "opdracht",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column(
            "activiteit_id",
            sa.Integer(),
            sa.ForeignKey("activiteit.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("les", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("kenmerk", sa.String(16), nullable=False, unique=True),
        sa.Column("datum", sa.Date(), nullable=False),
        sa.Column("einddatum", sa.Date(), nullable=False),
        sa.Column("begin", sa.Time(), nullable=True),
        sa.Column("eind", sa.Time(), nullable=True),
        sa.Column("uitkomst", sa.String(10), nullable=True),
        sa.Column("reden", sa.String(20), nullable=True),
        sa.Column("wp_id", sa.BigInteger(), nullable=True, unique=True),
        sa.Column("gepubliceerd", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "aangemaakt_op",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("activiteit_id", "les", name="uq_opdracht_activiteit_les"),
        sa.CheckConstraint("les BETWEEN 0 AND 4", name="les"),
        sa.CheckConstraint("kenmerk ~ '^[0-9a-f]{16}$'", name="kenmerk"),
        sa.CheckConstraint("einddatum >= datum", name="periode"),
        sa.CheckConstraint("(begin IS NULL) = (eind IS NULL)", name="tijden"),
        sa.CheckConstraint(f"uitkomst IN {UITKOMSTEN}", name="uitkomst"),
        sa.CheckConstraint(f"reden IN {REDENEN}", name="reden"),
        sa.CheckConstraint(
            "CASE WHEN uitkomst IN ('mislukt', 'onzeker') THEN reden IS NOT NULL "
            "ELSE reden IS NULL END",
            name="uitkomst_reden",
        ),
        sa.CheckConstraint(
            "uitkomst IS DISTINCT FROM 'gelukt' OR wp_id IS NOT NULL", name="gelukt"
        ),
        sa.CheckConstraint("NOT gepubliceerd OR wp_id IS NOT NULL", name="gepubliceerd"),
        sa.CheckConstraint("wp_id >= 1", name="wp_id"),
    )

    op.execute(f"GRANT SELECT ON opdracht TO {WEB}")
    op.execute(f"GRANT INSERT ({WEB_INSERT}) ON opdracht TO {WEB}")
    op.execute(f"GRANT UPDATE (uitkomst, reden) ON opdracht TO {WEB}")
    op.execute(f"GRANT SELECT, INSERT ON leesverzoek TO {WEB}")
    op.execute(f"GRANT SELECT ON opdracht TO {API}")
    op.execute(f"GRANT UPDATE ({API_UPDATE}) ON opdracht TO {API}")
    op.execute(f"GRANT SELECT ON keuze TO {API}")


def downgrade():
    op.execute(f"REVOKE SELECT ON keuze FROM {API}")
    op.execute(f"REVOKE SELECT, INSERT ON leesverzoek FROM {WEB}")
    # De tabel gaat weg en neemt haar rechten mee.
    op.drop_table("opdracht")
