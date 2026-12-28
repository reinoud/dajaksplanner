"""planner_taken mag de datum van een idee bijwerken (M3-04, #46, ADR-007, ADR-016).

De taak `ideeen` rekent na het aanvullen de ideeën van vaste activiteiten met overslaan opnieuw uit, zodat
een geïmporteerde vakantie doorwerkt. Een idee schuiven is een UPDATE van `datum` en `einddatum`; meer
niet. De andere kolommen van een idee houdt `web` bij het opslaan van de vaste activiteit bij. Verwijderen
mag de taak niet: een idee dat er niet meer hoort, blijft staan. ADR-007 gaf de taak dit recht al op
papier ("activiteit lezen, aanmaken en bijwerken"); de database volgt dat nu voor deze twee kolommen.

Downgrade: het recht gaat terug; de rechten van 0013 (wie en reden) blijven.

Revision ID: 0017
Revises: 0015 (wordt 0016 zodra M3-05 gemerged is)
"""

from alembic import op

revision = "0017"
down_revision = "0015"
branch_labels = None
depends_on = None

TAKEN = "planner_taken"


def upgrade():
    op.execute(f"GRANT UPDATE (datum, einddatum) ON activiteit TO {TAKEN}")


def downgrade():
    op.execute(f"REVOKE UPDATE (datum, einddatum) ON activiteit FROM {TAKEN}")
